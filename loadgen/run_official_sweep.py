#!/usr/bin/env python3
"""Official sweep wrapper for Mechanism 1, Mechanism 2, and Mechanism 3 (Linux/WSL2).

Reproduces the 126-run measurement protocol described in Section 9 of the report:
- Generates the exact shuffled (rate, repetition) schedule and per-run arrival seeds
  used by loadgen/sweep.py (random.Random(base_seed).shuffle(plan), seed = base_seed + i).
- Invokes loadgen/loadgen.py one run at a time with the live service PID from /health.
- Restarts the service cleanly between workloads and after every overload run
  (nominal rho = rate * (cpu_ms / 1000) / c >= 1.0) or unresponsive /health check so
  orphaned server-side backlog cannot contaminate the next replication.
- Runs a short JIT warm-up burst on Mechanism 3 after every JVM start.
- Summarizes each workload with loadgen/summarize.py and saves event/health logs.

All paths and experiment parameters are configurable via CLI flags (no hardcoded
machine-specific paths). Use --dry-run to inspect the exact schedule and restart
points without starting any service.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple


DEFAULT_REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RATES = [20.0, 50.0, 80.0, 110.0, 200.0, 320.0, 440.0]
DEFAULT_IO_MS = [0.0, 40.0]
DEFAULT_PORTS = {"mech1": 8081, "mech2": 8082, "mech3": 8083}


def fmt_num(val: float) -> str:
    return f"{val:g}"


def rate_label(rate: float) -> str:
    return f"{rate:g}".replace(".", "p")


def default_loadgen_python(repo_root: Path) -> str:
    for candidate in (
        repo_root / "loadgen" / ".venv" / "bin" / "python",
        repo_root / "loadgen" / ".venv" / "Scripts" / "python.exe",
    ):
        if candidate.exists():
            return str(candidate)
    return sys.executable


def resolve_mech1_python(explicit: Optional[str]) -> str:
    if explicit:
        return explicit
    return shutil.which("python3") or sys.executable


def resolve_mech2_python(explicit: Optional[str]) -> str:
    if explicit:
        return explicit
    uv_bin = shutil.which("uv")
    if uv_bin:
        try:
            found = subprocess.check_output(
                [uv_bin, "python", "find", "3.14t"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if found:
                return found
        except Exception:
            pass
    for name in ("python3.14t", "python3.14"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError(
        "Could not locate free-threaded Python 3.14t. Pass --mech2-python explicitly."
    )


def resolve_java(explicit: Optional[str]) -> str:
    if explicit:
        return explicit
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        candidate = Path(java_home) / "bin" / "java"
        if candidate.exists():
            return str(candidate)
    found = shutil.which("java")
    if found:
        return found
    raise RuntimeError("Could not locate Java 25 runtime. Pass --java explicitly.")


def wait_health(port: int, timeout_s: float = 25.0) -> dict:
    deadline = time.monotonic() + timeout_s
    url = f"http://127.0.0.1:{port}/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8"))
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Service on port {port} did not become healthy within {timeout_s}s")


def health_quick_check(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def build_service_command(
    mech: str,
    port: int,
    threads: int,
    args: argparse.Namespace,
) -> str:
    repo = args.repo_root
    if mech == "mech1":
        py = resolve_mech1_python(args.mech1_python)
        srv = repo / "services" / "mech1-single" / "server.py"
        argv = [py, str(srv), "--port", str(port), "--threads", str(threads)]
    elif mech == "mech2":
        py = resolve_mech2_python(args.mech2_python)
        srv = repo / "services" / "mech2-kernel" / "server.py"
        argv = [py, str(srv), "--port", str(port), "--threads", str(threads)]
    elif mech == "mech3":
        java_bin = resolve_java(args.java)
        jar = args.mech3_jar or (
            repo / "services" / "mech3-virtual" / "target" / "mech3-0.0.1-SNAPSHOT.jar"
        )
        argv = [
            java_bin,
            "--enable-native-access=ALL-UNNAMED",
            "-jar",
            str(jar),
            "--port",
            str(port),
            "--threads",
            str(threads),
        ]
    else:
        raise ValueError(f"Unknown mechanism: {mech}")

    pin_prefix = (
        f"taskset -c {shlex.quote(args.service_cpus)} " if args.service_cpus else ""
    )
    joined = " ".join(shlex.quote(a) for a in argv)
    return f"ulimit -n $(ulimit -Hn); exec {pin_prefix}{joined}"


def start_service(
    mech: str,
    port: int,
    threads: int,
    log_path: Path,
    args: argparse.Namespace,
) -> subprocess.Popen:
    cmd_inner = build_service_command(mech, port, threads, args)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_f = log_path.open("ab")
    proc = subprocess.Popen(
        ["bash", "-lc", cmd_inner],
        stdout=log_f,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    proc._log_handle = log_f  # type: ignore[attr-defined]
    wait_health(port, timeout_s=args.health_timeout)
    return proc


def stop_service(proc: Optional[subprocess.Popen]) -> None:
    if proc is None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except Exception:
        try:
            proc.terminate()
        except Exception:
            pass
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            proc.kill()
        proc.wait(timeout=3.0)
    lh = getattr(proc, "_log_handle", None)
    if lh is not None:
        lh.close()


def jit_warmup_java(port: int, io_ms: float, args: argparse.Namespace) -> None:
    tmp_dir = Path(args.server_logs_dir) / "jit_warm"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        args.loadgen_python,
        str(args.repo_root / "loadgen" / "loadgen.py"),
        "--url",
        f"http://127.0.0.1:{port}/work?cpu_ms={fmt_num(args.cpu_ms)}&io_ms={fmt_num(io_ms)}",
        "--rate",
        fmt_num(args.jit_warmup_rate),
        "--duration",
        fmt_num(args.jit_warmup_duration),
        "--warmup",
        "0",
        "--timeout",
        fmt_num(args.timeout),
        "--out-dir",
        str(tmp_dir),
        "--tag",
        f"jit_io{fmt_num(io_ms)}",
        "--spin-ms",
        fmt_num(args.spin_ms),
    ]
    if args.loadgen_cpus:
        cmd += ["--pin-cpus", args.loadgen_cpus]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def build_plan(rates: List[float], repetitions: int, base_seed: int, shuffle: bool) -> List[Tuple[float, int]]:
    plan = [(rate, rep) for rate in rates for rep in range(1, repetitions + 1)]
    if shuffle:
        random.Random(base_seed).shuffle(plan)
    return plan


def run_workload(mech: str, port: int, io_ms: float, args: argparse.Namespace) -> None:
    ratio = f"io{fmt_num(io_ms)}"
    name = f"{mech}_{ratio}"
    c_serv = args.threads_mech1 if mech == "mech1" else args.threads_multi
    url = f"http://127.0.0.1:{port}/work?cpu_ms={fmt_num(args.cpu_ms)}&io_ms={fmt_num(io_ms)}"
    out_dir = args.raw_dir / mech / ratio
    plan = build_plan(args.rates, args.repetitions, args.base_seed, not args.no_shuffle)

    if args.dry_run:
        print(f"=== DRY RUN: {name} ({len(plan)} runs, S={fmt_num(args.cpu_ms)} ms, D={fmt_num(io_ms)} ms, c={c_serv}) ===")
        if mech == "mech3":
            print(f"  [startup] start {mech} on port {port} (threads={c_serv}) + JIT warmup ({fmt_num(args.jit_warmup_rate)} req/s, {fmt_num(args.jit_warmup_duration)} s)")
        else:
            print(f"  [startup] start {mech} on port {port} (threads={c_serv})")
        restarts = 0
        for i, (rate, rep) in enumerate(plan):
            tag = f"{name}_r{rate_label(rate)}_rep{rep}"
            seed = args.base_seed + i
            nominal_rho = rate * (args.cpu_ms / 1000.0) / c_serv
            will_restart = (i < len(plan) - 1) and (nominal_rho >= 1.0)
            note = f"  -> restart service after {fmt_num(args.pause)} s pause (rho={nominal_rho:.2f})" if will_restart else ""
            if will_restart:
                restarts += 1
            print(f"  [{i + 1:2d}/{len(plan)}] {tag:24s} rate={fmt_num(rate):>4s} seed={seed} rho={nominal_rho:.2f}{note}")
        print(f"  Total planned post-overload restarts: {restarts} (total PIDs: {restarts + 1})")
        return

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    args.processed_dir.mkdir(parents=True, exist_ok=True)
    args.logs_dir.mkdir(parents=True, exist_ok=True)

    sweep_cfg = {
        "name": name,
        "url": url,
        "rates": args.rates,
        "repetitions": args.repetitions,
        "duration": args.duration,
        "warmup": args.warmup,
        "timeout": args.timeout,
        "pause": args.pause,
        "base_seed": args.base_seed,
        "shuffle": not args.no_shuffle,
        "arrivals": "poisson",
        "cpu_interval": args.cpu_interval,
        "service_pid": [],
        "pin_cpus": args.loadgen_cpus,
        "spin_ms": args.spin_ms,
        "save_body": not args.no_save_body,
        "out_dir": str(out_dir),
    }
    (args.logs_dir / f"{name}_sweep.json").write_text(
        json.dumps(sweep_cfg, indent=2) + "\n", encoding="utf-8"
    )

    events: List[str] = []
    srv_log = Path(args.server_logs_dir) / f"{name}_server.log"
    if srv_log.exists():
        srv_log.unlink()

    print("=" * 60, flush=True)
    print(f"Starting {name} ({len(plan)} runs, S={fmt_num(args.cpu_ms)}ms, D={fmt_num(io_ms)}ms, c={c_serv})", flush=True)
    print("=" * 60, flush=True)

    proc = start_service(mech, port, c_serv, srv_log, args)
    try:
        if mech == "mech3":
            jit_warmup_java(port, io_ms, args)
        h_before = wait_health(port, timeout_s=args.health_timeout)
        (args.logs_dir / f"{name}_health_before.json").write_text(
            json.dumps(h_before, indent=2) + "\n", encoding="utf-8"
        )
        svc_pid = int(h_before.get("pid") or proc.pid)
        events.append(f"Initial start PID={svc_pid}")

        for i, (rate, rep) in enumerate(plan):
            tag = f"{name}_r{rate_label(rate)}_rep{rep}"
            seed = args.base_seed + i
            print(f"[{i + 1}/{len(plan)}] {tag} (seed={seed}, pid={svc_pid})", flush=True)

            cmd = [
                args.loadgen_python,
                "-u",
                str(args.repo_root / "loadgen" / "loadgen.py"),
                "--url", url,
                "--rate", fmt_num(rate),
                "--duration", fmt_num(args.duration),
                "--warmup", fmt_num(args.warmup),
                "--timeout", fmt_num(args.timeout),
                "--out-dir", str(out_dir),
                "--tag", tag,
                "--seed", str(seed),
                "--arrivals", "poisson",
                "--cpu-interval", fmt_num(args.cpu_interval),
                "--service-pid", str(svc_pid),
                "--spin-ms", fmt_num(args.spin_ms),
            ]
            if args.loadgen_cpus:
                cmd += ["--pin-cpus", args.loadgen_cpus]
            if not args.no_save_body:
                cmd += ["--save-body"]
            subprocess.run(cmd, check=True)

            if i < len(plan) - 1:
                time.sleep(args.pause)
                nominal_rho = rate * (args.cpu_ms / 1000.0) / c_serv
                if nominal_rho >= 1.0 or not health_quick_check(port):
                    reason = f"overload rho={nominal_rho:.2f}" if nominal_rho >= 1.0 else "health check slow"
                    events.append(f"Restart after {tag} ({reason}) to clear orphaned server backlog")
                    print(f"   -> restarting {mech} cleanly ({reason})", flush=True)
                    stop_service(proc)
                    time.sleep(0.5)
                    proc = start_service(mech, port, c_serv, srv_log, args)
                    if mech == "mech3":
                        jit_warmup_java(port, io_ms, args)
                    h_now = wait_health(port, timeout_s=args.health_timeout)
                    svc_pid = int(h_now.get("pid") or proc.pid)

        h_after = wait_health(port, timeout_s=args.health_timeout) if health_quick_check(port) else {"note": "busy_at_end"}
        (args.logs_dir / f"{name}_health_after.json").write_text(
            json.dumps(h_after, indent=2) + "\n", encoding="utf-8"
        )
    finally:
        stop_service(proc)

    sum_csv = args.processed_dir / f"{name}_summary.csv"
    subprocess.run(
        [
            args.loadgen_python,
            str(args.repo_root / "loadgen" / "summarize.py"),
            str(out_dir),
            "--csv",
            str(sum_csv),
        ],
        check=True,
    )
    (args.logs_dir / f"{name}_events.log").write_text(
        "\n".join(events) + "\n", encoding="utf-8"
    )
    print(f"Finished {name}: {len(plan)} runs -> {out_dir} and {sum_csv}", flush=True)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("mechanism", choices=["mech1", "mech2", "mech3", "all"], help="mechanism(s) to measure")
    ap.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT, help="repository root directory")
    ap.add_argument("--cpu-ms", type=float, default=10.0, help="mean exponential CPU demand S in ms")
    ap.add_argument("--io-ms", type=float, nargs="+", default=DEFAULT_IO_MS, help="fixed I/O delay values D in ms")
    ap.add_argument("--rates", type=float, nargs="+", default=DEFAULT_RATES, help="offered arrival rates (req/s)")
    ap.add_argument("--repetitions", type=int, default=3, help="repetitions per arrival rate")
    ap.add_argument("--duration", type=float, default=15.0, help="measurement window tau (s)")
    ap.add_argument("--warmup", type=float, default=3.0, help="warm-up window W (s)")
    ap.add_argument("--timeout", type=float, default=10.0, help="client timeout (s)")
    ap.add_argument("--pause", type=float, default=2.0, help="pause between runs (s)")
    ap.add_argument("--base-seed", type=int, default=1000, help="base RNG seed for shuffle and run seeds")
    ap.add_argument("--cpu-interval", type=float, default=0.5, help="CPU sampling interval (s)")
    ap.add_argument("--spin-ms", type=float, default=2.0, help="loadgen busy-wait tail (ms)")
    ap.add_argument("--no-shuffle", action="store_true", help="run rates in input order instead of shuffling")
    ap.add_argument("--no-save-body", action="store_true", help="do not save JSON response bodies")
    ap.add_argument("--service-cpus", default="0,2,4,6", help="CPU list for taskset on the service process")
    ap.add_argument("--loadgen-cpus", default="8,9,10,11", help="CPU list for loadgen --pin-cpus")
    ap.add_argument("--threads-mech1", type=int, default=1, help="worker threads for mech1")
    ap.add_argument("--threads-multi", type=int, default=4, help="worker/carrier threads for mech2 and mech3")
    ap.add_argument("--port-mech1", type=int, default=DEFAULT_PORTS["mech1"], help="HTTP port for mech1")
    ap.add_argument("--port-mech2", type=int, default=DEFAULT_PORTS["mech2"], help="HTTP port for mech2")
    ap.add_argument("--port-mech3", type=int, default=DEFAULT_PORTS["mech3"], help="HTTP port for mech3")
    ap.add_argument("--loadgen-python", default=None, help="Python executable for loadgen.py / summarize.py")
    ap.add_argument("--mech1-python", default=None, help="Python executable for mech1 service")
    ap.add_argument("--mech2-python", default=None, help="Free-threaded Python 3.14t executable for mech2")
    ap.add_argument("--java", default=None, help="Java 25 executable for mech3")
    ap.add_argument("--mech3-jar", type=Path, default=None, help="path to mech3 fat JAR")
    ap.add_argument("--jit-warmup-rate", type=float, default=60.0, help="Mech 3 JIT warm-up rate (req/s)")
    ap.add_argument("--jit-warmup-duration", type=float, default=3.0, help="Mech 3 JIT warm-up duration (s)")
    ap.add_argument("--health-timeout", type=float, default=25.0, help="service startup health timeout (s)")
    ap.add_argument("--raw-dir", type=Path, default=None, help="output directory for raw runs (default: <repo>/data/raw)")
    ap.add_argument("--processed-dir", type=Path, default=None, help="output directory for summaries (default: <repo>/data/processed)")
    ap.add_argument("--logs-dir", type=Path, default=None, help="output directory for health/events/sweep logs")
    ap.add_argument("--server-logs-dir", type=Path, default=None, help="temporary directory for raw server stdout/stderr")
    ap.add_argument("--dry-run", action="store_true", help="print exact shuffled schedule and restart points only")
    args = ap.parse_args(argv)

    args.repo_root = args.repo_root.resolve()
    if args.loadgen_python is None:
        args.loadgen_python = default_loadgen_python(args.repo_root)
    if args.raw_dir is None:
        args.raw_dir = args.repo_root / "data" / "raw"
    if args.processed_dir is None:
        args.processed_dir = args.repo_root / "data" / "processed"
    if args.logs_dir is None:
        args.logs_dir = args.processed_dir / "bench_logs"
    if args.server_logs_dir is None:
        args.server_logs_dir = Path(tempfile.gettempdir()) / "spe-bench-logs"
    return args


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)
    ports: Dict[str, int] = {
        "mech1": args.port_mech1,
        "mech2": args.port_mech2,
        "mech3": args.port_mech3,
    }
    mechs = ["mech1", "mech2", "mech3"] if args.mechanism == "all" else [args.mechanism]
    for mech in mechs:
        for io_ms in args.io_ms:
            run_workload(mech, ports[mech], io_ms, args)
            if not args.dry_run:
                time.sleep(args.pause)


if __name__ == "__main__":
    main()
