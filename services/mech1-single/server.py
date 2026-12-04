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
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

@dataclass
class Config:
    host: str
    port: int
    backlog: int
    extra_fields: bool
    seed: int | None = None
    threads: int = 1

def _read_param(query, name):
    values = query.get(name)
    if not values:
        raise ValueError(f"missing query parameter '{name}'")
    if len(values) != 1:
        raise ValueError(f"'{name}' must occur once")
    value = float(values[0])
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"'{name}' must be a finite number >= 0")
    return value

async def route(method, target, cfg):
    try:
        url = urlsplit(target)
    except ValueError:
        return 400, {'error': 'invalid request target'}
    if method != 'GET':
        return (405, {'error': 'method not allowed'})
    if url.path == '/work':
        return await handle_work(parse_qs(url.query, keep_blank_values=True), cfg)
    if url.path == '/health':
        return (200, handle_health(cfg))
    return (404, {'error': 'not found'})
REASONS = {200: 'OK', 400: 'Bad Request', 404: 'Not Found', 405: 'Method Not Allowed'}

def build_response(status, body, keep_alive):
    payload = json.dumps(body).encode()
    head = f"HTTP/1.1 {status} {REASONS.get(status, 'Error')}\r\nContent-Type: application/json\r\nContent-Length: {len(payload)}\r\nConnection: {('keep-alive' if keep_alive else 'close')}\r\n\r\n".encode()
    return head + payload

async def handle_connection(reader, writer, cfg):
    try:
        while True:
            try:
                head = await reader.readuntil(b'\r\n\r\n')
            except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionError):
                break
            lines = head.decode('latin-1').split('\r\n')
            parts = lines[0].split(' ')
            if len(parts) != 3:
                writer.write(build_response(400, {'error': 'bad request line'}, False))
                await writer.drain()
                break
            method, target, version = parts
            headers = {}
            for line in lines[1:]:
                if ':' in line:
                    key, value = line.split(':', 1)
                    headers[key.strip().lower()] = value.strip()
            conn_header = headers.get('connection', '').lower()
            keep_alive = version == 'HTTP/1.1' and conn_header != 'close' or (version == 'HTTP/1.0' and conn_header == 'keep-alive')
            try:
                body_len = int(headers.get('content-length', '0') or '0')
            except ValueError:
                body_len = -1
            if body_len < 0 or 'transfer-encoding' in headers:
                writer.write(build_response(400, {'error': 'unsupported request framing'}, False))
                await writer.drain()
                break
            if body_len > 0:
                await reader.readexactly(body_len)
            status, body = await route(method, target, cfg)
            writer.write(build_response(status, body, keep_alive))
            await writer.drain()
            if not keep_alive:
                break
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except ConnectionError:
            pass

async def serve(cfg):
    server = await asyncio.start_server(lambda r, w: handle_connection(r, w, cfg), cfg.host, cfg.port, backlog=cfg.backlog)
    print(f'[mech1] listening on http://{cfg.host}:{cfg.port}  (Ctrl+C to stop)', flush=True)
    async with server:
        await server.serve_forever()

def load_env_file(path):
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip())

DEFAULT_ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')

def parse_args():
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument('--env_file', help='env file to load (default: .env next to server.py, if it exists)')
    known, _ = pre.parse_known_args()
    env_file = known.env_file or (DEFAULT_ENV_FILE if os.path.isfile(DEFAULT_ENV_FILE) else None)
    if env_file:
        load_env_file(env_file)
        print(f'[mech1] loaded env file: {env_file}', flush=True)
    ap = argparse.ArgumentParser(description='Mechanism 1 service (single asyncio thread)', parents=[pre])
    ap.add_argument('--port', type=int, default=os.environ.get('PORT'), help='HTTP port (or env PORT)')
    ap.add_argument('--threads', type=int, default=os.environ.get('THREADS'), help='required CPU thread count; mechanism 1 accepts only 1 (or env THREADS)')
    ap.add_argument('--host', default=os.environ.get('HOST', '127.0.0.1'), help='bind address (or env HOST); 0.0.0.0 to accept remote loadgen')
    ap.add_argument('--backlog', type=int, default=os.environ.get('BACKLOG', '511'), help='TCP listen backlog (or env BACKLOG); default 511 = Node.js http default')
    ap.add_argument('--extra_fields', '--extra-fields', action=argparse.BooleanOptionalAction, default=os.environ.get('EXTRA_FIELDS', '0') == '1', help='add native worker identity to /work')
    ap.add_argument('--seed', type=int, default=os.environ.get('SEED'), help='CPU sampling seed (or env SEED)')
    a = ap.parse_args()
    RNG.seed(a.seed)
    if a.port is None or not 1 <= a.port <= 65535:
        ap.error('port must be between 1 and 65535: --port or env PORT')
    if a.threads != 1:
        ap.error('THREADS is required and must equal 1 for the single-thread mechanism')
    if a.backlog < 1:
        ap.error("backlog must be positive")
    return Config(a.host, a.port, a.backlog, a.extra_fields, a.seed, a.threads)

MECHANISM = "mech1_python"
RNG = random.Random()
REQUESTS_PER_THREAD = {}
CPU_WORK_STATS = {'count': 0, 'target_ms_sum': 0.0, 'target_ms_sq_sum': 0.0,
                  'cpu_ms_sum': 0.0, 'cpu_ms_sq_sum': 0.0}

async def handle_work(query, cfg):
    try:
        mean_ms = _read_param(query, "cpu_ms")
        io_ms = _read_param(query, "io_ms")
    except (ValueError, OverflowError) as exc:
        return 400, {"error": str(exc)}
    start = time.perf_counter()
    sampled_ms = RNG.expovariate(1.0 / mean_ms) if mean_ms > 0 else 0.0
    cpu_start = time.thread_time()
    cpu_deadline = cpu_start + sampled_ms / 1000.0
    while time.thread_time() < cpu_deadline:
        pass
    consumed_ms = (time.thread_time() - cpu_start) * 1000.0
    measured_ms = (time.perf_counter() - start) * 1000.0
    CPU_WORK_STATS['count'] += 1
    CPU_WORK_STATS['target_ms_sum'] += sampled_ms
    CPU_WORK_STATS['target_ms_sq_sum'] += sampled_ms * sampled_ms
    CPU_WORK_STATS['cpu_ms_sum'] += consumed_ms
    CPU_WORK_STATS['cpu_ms_sq_sum'] += consumed_ms * consumed_ms
    worker = threading.get_native_id()
    REQUESTS_PER_THREAD[worker] = REQUESTS_PER_THREAD.get(worker, 0) + 1
    await asyncio.sleep(io_ms / 1000.0)
    body = {"cpu_ms": measured_ms, "io_ms": io_ms}
    if cfg.extra_fields:
        body.update(worker=worker)
    return 200, body

def handle_health(cfg):
    return {
        "status": "ok", "mechanism": MECHANISM, "python": sys.version,
        "free_threaded_build": sysconfig.get_config_var("Py_GIL_DISABLED") == 1,
        "gil_enabled": sys._is_gil_enabled() if hasattr(sys, "_is_gil_enabled") else True,
        "threads": cfg.threads, "pid": os.getpid(), "seed": cfg.seed,
        "cpu_distribution": "exponential", "cpu_clock": "thread_time",
        "cpu_ms_response_clock": "perf_counter", "cpu_work_stats": dict(CPU_WORK_STATS),
        "cpu_clock_resolution_s": time.get_clock_info('thread_time').resolution,
        "io_distribution": "deterministic", "active_python_threads": threading.active_count(),
        "process_cpu_s": time.process_time(), "wall_s": time.perf_counter(),
        "requests_per_thread": {str(k): v for k, v in REQUESTS_PER_THREAD.items()},
    }

def main():
    cfg = parse_args()
    print(json.dumps(handle_health(cfg)), flush=True)
    try:
        asyncio.run(serve(cfg))
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
