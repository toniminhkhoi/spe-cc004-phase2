"""Mechanism 2 (multiple kernel threads) on free-threaded Python 3.14t

- Main thread: asyncio event loop, handles HTTP and the I/O wait
- CPU part: ThreadPoolExecutor with THREADS threads (c = THREADS)

GET /work?cpu_ms=<float>&io_ms=<float> -> {"cpu_ms": <measured CPU time>, "io_ms": <io_ms>}
GET /health                            -> status used by check_mechanism.py

Run: python3.14t server.py   (reads .env next to this file; or --port <port> --threads <C>)
"""
import argparse
import asyncio
import json
import math
import os
import random
import sys
import sysconfig
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

MECHANISM = "mech2_python"


# ---------- CPU part (runs in thread-pool threads) ----------

_thread_local = threading.local()


def _thread_rng():
    # One RNG per thread, so threads don't contend on a shared one
    rng = getattr(_thread_local, "rng", None)
    if rng is None:
        rng = _thread_local.rng = random.Random()
    return rng


class CpuWorkStats:
    """Per-thread request counts and CPU work totals (same keys as mech1's CPU_WORK_STATS)

    Many threads write at once and there is no GIL, so every update holds the lock
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._per_thread = {}  # native thread id -> requests
        self._totals = {"count": 0, "target_ms_sum": 0.0, "target_ms_sq_sum": 0.0,
                        "cpu_ms_sum": 0.0, "cpu_ms_sq_sum": 0.0}

    def record(self, native_id, target_ms, consumed_ms):
        with self._lock:
            self._per_thread[native_id] = self._per_thread.get(native_id, 0) + 1
            t = self._totals
            t["count"] += 1
            t["target_ms_sum"] += target_ms
            t["target_ms_sq_sum"] += target_ms * target_ms
            t["cpu_ms_sum"] += consumed_ms
            t["cpu_ms_sq_sum"] += consumed_ms * consumed_ms

    def snapshot(self):
        with self._lock:
            return dict(self._per_thread), dict(self._totals)


CPU_WORK_STATS = CpuWorkStats()


def cpu_work(cpu_mean_ms):
    """S ~ Exp(mu), mu = 1/cpu_mean_ms"""

    t_start = time.perf_counter()
    s_ms = _thread_rng().expovariate(1.0 / cpu_mean_ms) if cpu_mean_ms > 0 else 0.0
    cpu_start = time.thread_time()
    cpu_deadline = cpu_start + s_ms / 1000.0
    while time.thread_time() < cpu_deadline:  # burns real CPU
        pass
    consumed_ms = (time.thread_time() - cpu_start) * 1000.0
    t_end = time.perf_counter()

    native_id = threading.get_native_id()  # OS (kernel) thread id
    CPU_WORK_STATS.record(native_id, s_ms, consumed_ms)
    return (t_end - t_start) * 1000.0, t_start, native_id


def measure_thread_time_step_ms(samples=5):
    """Smallest observed tick of thread_time()

    Will only be correct if run on Linux
    Windows will return false values (GetThreadTimes() advances in ~15.6 ms ticks)
    """
    steps = []
    last = time.thread_time()
    while len(steps) < samples:
        now = time.thread_time()
        if now != last:
            steps.append(now - last)
            last = now
    return min(steps) * 1000.0


# ---------- Event loop part (main thread) ----------

@dataclass
class Config:
    host: str
    port: int
    threads: int
    backlog: int
    extra_fields: bool
    executor: ThreadPoolExecutor = None
    thread_time_step_ms: float = None


def _read_param(query, name):
    values = query.get(name)
    if not values:
        raise ValueError(f"missing query parameter '{name}'")
    value = float(values[0])
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"'{name}' must be a finite number >= 0")
    return value


async def handle_work(query, cfg):
    try:
        cpu_ms = _read_param(query, "cpu_ms")
        io_ms = _read_param(query, "io_ms")
    except ValueError as e:
        return 400, {"error": str(e)}

    loop = asyncio.get_running_loop()
    t_submit = time.perf_counter()

    # CPU part: if all threads are busy, the job waits in the M/M/c queue
    # The event loop is not blocked meanwhile
    cpu_ms_measured, t_cpu_start, native_id = await loop.run_in_executor(
        cfg.executor, cpu_work, cpu_ms)

    # I/O part: waits on the event loop, holds no CPU thread
    await asyncio.sleep(io_ms / 1000.0)

    body = {"cpu_ms": cpu_ms_measured, "io_ms": io_ms}
    if cfg.extra_fields:  # proposed fields, enable only once the group agrees
        body["cpu_wait_ms"] = (t_cpu_start - t_submit) * 1000.0
        body["worker"] = native_id
    return 200, body


def handle_health(cfg):
    per_thread, totals = CPU_WORK_STATS.snapshot()
    return {
        "status": "ok",
        "mechanism": MECHANISM,
        "python": sys.version,
        "free_threaded_build": sysconfig.get_config_var("Py_GIL_DISABLED") == 1,
        "gil_enabled": sys._is_gil_enabled(),
        "threads": cfg.threads,
        "process_cpu_s": time.process_time(),
        "wall_s": time.perf_counter(),
        "thread_time_step_ms": cfg.thread_time_step_ms,
        "requests_per_thread": {str(k): v for k, v in per_thread.items()},
        "cpu_work_stats": totals,
    }


async def route(method, target, cfg):
    url = urlsplit(target)
    if method != "GET":
        return 405, {"error": "method not allowed"}
    if url.path == "/work":
        return await handle_work(parse_qs(url.query), cfg)
    if url.path == "/health":
        return 200, handle_health(cfg)
    return 404, {"error": "not found"}


REASONS = {200: "OK", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed"}


def build_response(status, body, keep_alive):
    payload = json.dumps(body).encode()
    head = (
        f"HTTP/1.1 {status} {REASONS.get(status, 'Error')}\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        f"Connection: {'keep-alive' if keep_alive else 'close'}\r\n"
        f"\r\n"
    ).encode()
    return head + payload


async def handle_connection(reader, writer, cfg):
    """Minimal HTTP/1.1 with keep-alive. No chunked encoding, no pipelining."""
    try:
        while True:
            try:
                head = await reader.readuntil(b"\r\n\r\n")
            except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionError):
                break  # client closed, or headers too long

            lines = head.decode("latin-1").split("\r\n")
            parts = lines[0].split(" ")
            if len(parts) != 3:
                writer.write(build_response(400, {"error": "bad request line"}, False))
                await writer.drain()
                break
            method, target, version = parts

            headers = {}
            for line in lines[1:]:
                if ":" in line:
                    key, value = line.split(":", 1)
                    headers[key.strip().lower()] = value.strip()

            # HTTP/1.1 keeps the connection open
            conn_header = headers.get("connection", "").lower()
            keep_alive = (version == "HTTP/1.1" and conn_header != "close") or \
                         (version == "HTTP/1.0" and conn_header == "keep-alive")

            try:
                body_len = int(headers.get("content-length", "0") or "0")
            except ValueError:
                body_len = 0
            if body_len > 0:
                await reader.readexactly(body_len)

            status, body = await route(method, target, cfg)
            writer.write(build_response(status, body, keep_alive))
            await writer.drain()
            if not keep_alive:
                break
    except ConnectionError:
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except ConnectionError:
            pass


async def serve(cfg):
    server = await asyncio.start_server(
        lambda r, w: handle_connection(r, w, cfg), cfg.host, cfg.port, backlog=cfg.backlog)
    print(f"[mech2] listening on http://{cfg.host}:{cfg.port}  (Ctrl+C to stop)", flush=True)
    async with server:
        await server.serve_forever()


# ---------- Startup ----------

def load_env_file(path):
    """Load KEY=VALUE lines into os.environ. Variables already set in the shell win."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def _env_int(name):
    value = os.environ.get(name)
    return int(value) if value else None


DEFAULT_ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def parse_args():
    # Load the env file for default values
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--env_file", help="env file to load (default: .env next to server.py, if it exists)")
    known, _ = pre.parse_known_args()
    env_file = known.env_file or (DEFAULT_ENV_FILE if os.path.isfile(DEFAULT_ENV_FILE) else None)
    if env_file:
        load_env_file(env_file)
        print(f"[mech2] loaded env file: {env_file}", flush=True)

    ap = argparse.ArgumentParser(description="Mechanism 2 service (free-threaded Python)",
                                 parents=[pre])
    ap.add_argument("--port", type=int, default=_env_int("PORT"),
                    help="HTTP port (or env PORT)")
    ap.add_argument("--threads", type=int, default=_env_int("THREADS"),
                    help="number of CPU kernel threads C (or env THREADS)")
    ap.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"),
                    help="bind address (or env HOST); 0.0.0.0 to accept remote loadgen")
    ap.add_argument("--backlog", type=int, default=_env_int("BACKLOG") or 511,
                    help="TCP listen backlog (or env BACKLOG); default 511 = Node.js http default")
    ap.add_argument("--extra_fields", action="store_true",
                    default=os.environ.get("EXTRA_FIELDS", "0") == "1",
                    help="add cpu_wait_ms and worker to /work (or env EXTRA_FIELDS=1)")
    a = ap.parse_args()

    if a.port is None:
        ap.error("port is required: --port or env PORT")
    if a.threads is None or a.threads < 1:
        ap.error("threads is required and must be >= 1: --threads or env THREADS")
    return Config(a.host, a.port, a.threads, a.backlog, a.extra_fields)


def report_gil():
    build = sysconfig.get_config_var("Py_GIL_DISABLED") == 1
    enabled = sys._is_gil_enabled() if hasattr(sys, "_is_gil_enabled") else True
    print(f"[mech2] python {sys.version}", flush=True)
    print(f"[mech2] free-threaded build: {build}", flush=True)
    print(f"[mech2] sys._is_gil_enabled() = {enabled}", flush=True)
    if enabled:
        print("[mech2] WARNING: GIL is ENABLED -> CPU threads will NOT run in parallel. "
              "Expected only for the GIL-on control run (PYTHON_GIL=1).", flush=True)


def report_thread_time(cfg):
    cfg.thread_time_step_ms = measure_thread_time_step_ms()
    print(f"[mech2] thread_time() tick = {cfg.thread_time_step_ms:.6f} ms", flush=True)
    if cfg.thread_time_step_ms >= 1.0:
        print("[mech2] WARNING: thread_time() is too coarse on this OS -> every busy-wait is "
              "rounded up to a whole tick and S is NOT exponential. Do not measure here; use Linux.",
              flush=True)


def main():
    cfg = parse_args()
    report_gil()
    report_thread_time(cfg)
    cfg.executor = ThreadPoolExecutor(max_workers=cfg.threads, thread_name_prefix="cpu")
    print(f"[mech2] THREADS (C) = {cfg.threads}, pid = {os.getpid()}", flush=True)
    try:
        asyncio.run(serve(cfg))
    except KeyboardInterrupt:
        print("[mech2] stopped", flush=True)
    finally:
        cfg.executor.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    main()
