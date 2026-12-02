"""Open-loop load generator for one load level.

Sends HTTP GET requests to one URL. Request i is scheduled at time
    T_i = T_{i-1} + X_i,  X_i ~ Exponential(rate)        (Poisson arrivals)
or, with --arrivals deterministic, X_i = 1 / rate.
A request is sent at its scheduled time whether or not earlier requests
have been answered (open loop).

Before the run, one request is sent to the URL; the run stops unless it
returns HTTP 2xx (see check_url).

The run has two phases:
    [0, warmup)                 requests flagged phase=warmup
    [warmup, warmup + duration) requests flagged phase=measure
After the last request is sent, the generator waits for every outstanding
request to finish or hit --timeout.

Output files (prefix = --tag, in --out-dir):
    <tag>_requests.csv   one row per request
    <tag>_cpu.csv        CPU samples (only when --cpu-interval is given)
    <tag>_meta.json      all parameters, the seed and the environment
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import platform
import random
import socket
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import aiohttp
import psutil

REQUEST_FIELDS = [
    "req_id",
    "phase",
    "scheduled_s",
    "sent_s",
    "done_s",
    "latency_s",
    "status",
    "error",
    "body",
]
CPU_FIELDS = ["t_s", "target", "cpu_pct", "num_threads", "rss_bytes"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Open-loop Poisson load generator (one load level).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--url", required=True, help="target URL, e.g. http://HOST:PORT/work")
    p.add_argument("--rate", type=float, required=True, help="arrival rate lambda, requests per second")
    p.add_argument("--duration", type=float, required=True, help="length of the measurement window, seconds")
    p.add_argument("--warmup", type=float, required=True, help="length of the warm-up phase before the window, seconds (0 = none)")
    p.add_argument("--timeout", type=float, required=True, help="per-request timeout, seconds")
    p.add_argument("--out-dir", required=True, help="directory for the output files")
    p.add_argument("--tag", required=True, help="run name, used as the output file prefix")
    p.add_argument("--seed", type=int, default=None, help="RNG seed; if omitted a random seed is drawn and recorded in meta.json")
    p.add_argument("--arrivals", choices=["poisson", "deterministic"], default="poisson", help="inter-arrival distribution")
    p.add_argument("--service-pid", type=int, action="append", default=[], help="PID of a service process to sample CPU for (repeatable)")
    p.add_argument("--cpu-interval", type=float, default=None, help="CPU sampling period, seconds (required to record CPU)")
    p.add_argument("--pin-cpus", default=None, help="comma-separated core ids to pin the load generator to, e.g. 6,7 (Linux/Windows only)")
    p.add_argument("--spin-ms", type=float, default=0.0,
                   help="wake this many ms before each scheduled send and wait on the high-resolution clock; "
                        "set it above the OS timer granularity (check send lag with summarize.py). "
                        "Costs CPU on the load generator's core.")
    p.add_argument("--save-body", action="store_true", help="store the response body (first 200 chars) in the CSV")
    return p


def raise_fd_limit() -> list[int] | None:
    """Raise this process's open-file limit to the hard limit (Linux/macOS).

    Every open connection uses one file descriptor. With the common default
    soft limit (1024), an overloaded run can run out of descriptors and the
    failures would come from the limit, not from the service.
    Returns [soft, hard] after the change, or None where not supported (Windows).
    """
    try:
        import resource
    except ImportError:
        return None
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if soft < hard:
        resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
    return list(resource.getrlimit(resource.RLIMIT_NOFILE))


def service_fd_limit(pid: int) -> list[int] | None:
    """Open-file limit [soft, hard] of another process, or None if not readable."""
    try:
        lim = psutil.Process(pid).rlimit(psutil.RLIMIT_NOFILE)
        return list(lim)
    except (AttributeError, psutil.Error, OSError):
        return None


def pin_self(cores: str | None) -> list[int] | None:
    if not cores:
        return None
    ids = [int(c) for c in cores.split(",") if c.strip()]
    psutil.Process().cpu_affinity(ids)
    return ids


async def sample_cpu(t0: float, interval: float, pids: list[int], rows: list[dict], stop: asyncio.Event) -> None:
    """Sample CPU % of each service PID, of this load generator, and of the whole system.

    cpu_pct for a process is summed over cores (2 busy cores = 200).
    cpu_pct for target=system is the average over all cores (0-100).
    """
    procs: dict[str, psutil.Process] = {"loadgen": psutil.Process()}
    for pid in pids:
        procs[str(pid)] = psutil.Process(pid)
    for proc in procs.values():
        proc.cpu_percent(None)  # first call only sets the reference point
    psutil.cpu_percent(None)

    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            pass
        t = time.perf_counter() - t0
        for name, proc in procs.items():
            try:
                with proc.oneshot():
                    rows.append({
                        "t_s": f"{t:.6f}",
                        "target": name,
                        "cpu_pct": proc.cpu_percent(None),
                        "num_threads": proc.num_threads(),
                        "rss_bytes": proc.memory_info().rss,
                    })
            except psutil.NoSuchProcess:
                rows.append({"t_s": f"{t:.6f}", "target": name, "cpu_pct": "", "num_threads": "", "rss_bytes": ""})
        rows.append({"t_s": f"{t:.6f}", "target": "system", "cpu_pct": psutil.cpu_percent(None), "num_threads": "", "rss_bytes": ""})


async def check_url(session: aiohttp.ClientSession, url: str) -> dict:
    """Send one request before the run and stop unless it returns HTTP 2xx.

    Catches a wrong URL, a missing query string (e.g. `&` cut off by an unquoted
    shell argument) or a service that is not running, before a whole run is wasted.
    """
    try:
        async with session.get(url) as resp:
            raw = await resp.read()
            status = resp.status
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
        raise SystemExit(f"pre-check failed: cannot reach {url} ({type(exc).__name__}). Is the service running?")
    body = raw[:200].decode("utf-8", "replace")
    if not 200 <= status < 300:
        raise SystemExit(f"pre-check failed: GET {url} returned HTTP {status}: {body}\n"
                         f"Check the URL and its query string; quote the URL in the shell if it contains '&'.")
    return {"status": status, "body": body}


async def run(args: argparse.Namespace) -> dict:
    if args.rate <= 0 or args.duration <= 0 or args.warmup < 0 or args.timeout <= 0 or args.spin_ms < 0:
        raise SystemExit("rate, duration, timeout must be > 0; warmup, spin-ms must be >= 0")
    if args.service_pid and args.cpu_interval is None:
        raise SystemExit("--service-pid needs --cpu-interval")
    missing = [pid for pid in args.service_pid if not psutil.pid_exists(pid)]
    if missing:
        raise SystemExit(f"no process with PID {missing}; check the PID printed by the service")

    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(2**31)
    rng = random.Random(seed)
    pinned = pin_self(args.pin_cpus)
    fd_limit = raise_fd_limit()
    service_fd_limits = {str(pid): service_fd_limit(pid) for pid in args.service_pid}
    for pid, lim in service_fd_limits.items():
        if lim is not None and lim[0] <= 1024:
            print(f"WARNING: service PID {pid} may open at most {lim[0]} files/connections. "
                  f"Under overload it can fail for this reason. Start it after: ulimit -n $(ulimit -Hn)")
    end_send = args.warmup + args.duration
    spin_s = args.spin_ms / 1000.0

    requests: list[dict] = []
    cpu_rows: list[dict] = []
    tasks: set[asyncio.Task] = set()
    stop_cpu = asyncio.Event()

    connector = aiohttp.TCPConnector(limit=0)  # no cap on open connections: open loop
    client_timeout = aiohttp.ClientTimeout(total=args.timeout)
    started_at = datetime.now(timezone.utc).isoformat()

    async with aiohttp.ClientSession(connector=connector, timeout=client_timeout) as session:

        precheck = await check_url(session, args.url)

        async def one(req_id: int, scheduled: float, phase: str) -> None:
            sent = time.perf_counter() - t0
            status, error, body = "", "", ""
            try:
                async with session.get(args.url) as resp:
                    raw = await resp.read()
                    status = resp.status
                    if args.save_body:
                        body = raw[:200].decode("utf-8", "replace")
            except asyncio.TimeoutError:
                error = "timeout"
            except aiohttp.ClientError as exc:
                error = type(exc).__name__
            except OSError as exc:
                error = type(exc).__name__
            done = time.perf_counter() - t0
            requests.append({
                "req_id": req_id,
                "phase": phase,
                "scheduled_s": f"{scheduled:.6f}",
                "sent_s": f"{sent:.6f}",
                "done_s": f"{done:.6f}",
                "latency_s": f"{done - sent:.6f}",
                "status": status,
                "error": error,
                "body": body,
            })

        t0 = time.perf_counter()
        cpu_task = None
        if args.cpu_interval is not None:
            cpu_task = asyncio.create_task(sample_cpu(t0, args.cpu_interval, args.service_pid, cpu_rows, stop_cpu))

        scheduled = 0.0
        req_id = 0
        while True:
            gap = rng.expovariate(args.rate) if args.arrivals == "poisson" else 1.0 / args.rate
            scheduled += gap
            if scheduled >= end_send:
                break
            # Coarse sleep until spin_s before the scheduled time, then yield to the
            # event loop until the high-resolution clock reaches it. The yield loop
            # never sends early and keeps handling responses while it waits.
            delay = scheduled - (time.perf_counter() - t0)
            if delay > spin_s:
                await asyncio.sleep(delay - spin_s)
            while time.perf_counter() - t0 < scheduled:
                await asyncio.sleep(0)
            phase = "warmup" if scheduled < args.warmup else "measure"
            task = asyncio.create_task(one(req_id, scheduled, phase))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
            req_id += 1

        send_finished = time.perf_counter() - t0
        if tasks:
            await asyncio.gather(*tasks)
        drain_finished = time.perf_counter() - t0
        stop_cpu.set()
        if cpu_task:
            await cpu_task

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    requests.sort(key=lambda r: r["req_id"])
    with open(out_dir / f"{args.tag}_requests.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REQUEST_FIELDS)
        w.writeheader()
        w.writerows(requests)
    if args.cpu_interval is not None:
        with open(out_dir / f"{args.tag}_cpu.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CPU_FIELDS)
            w.writeheader()
            w.writerows(cpu_rows)

    meta = {
        "tag": args.tag,
        "params": {k: v for k, v in vars(args).items()},
        "seed_used": seed,
        "pinned_cpus": pinned,
        "loadgen_fd_limit": fd_limit,
        "service_fd_limits": service_fd_limits,
        "precheck": precheck,
        "started_at_utc": started_at,
        "send_finished_s": send_finished,
        "drain_finished_s": drain_finished,
        "requests_total": len(requests),
        "environment": {
            "host": socket.gethostname(),
            "platform": platform.platform(),
            "python": sys.version,
            "aiohttp": aiohttp.__version__,
            "psutil": psutil.__version__,
            "logical_cpus": psutil.cpu_count(logical=True),
            "physical_cpus": psutil.cpu_count(logical=False),
            "total_memory_bytes": psutil.virtual_memory().total,
        },
    }
    with open(out_dir / f"{args.tag}_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return meta


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    meta = asyncio.run(run(args))
    print(f"[{meta['tag']}] sent {meta['requests_total']} requests, seed {meta['seed_used']}, "
          f"drained at {meta['drain_finished_s']:.2f} s -> {args.out_dir}")


if __name__ == "__main__":
    main()
