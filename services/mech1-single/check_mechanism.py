import argparse
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
import math
from pathlib import Path
import statistics
import time

def get_json(host, port, path, conn=None):
    own = conn is None
    conn = conn or http.client.HTTPConnection(host, port, timeout=30)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        data = response.read()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}: {data!r}")
        return json.loads(data)
    finally:
        if own:
            conn.close()

def check(host, port, cpu_ms, duration, concurrency):
    before = get_json(host, port, "/health")
    start = time.perf_counter()
    deadline = start + duration
    def client(_):
        samples, errors = [], []
        conn = http.client.HTTPConnection(host, port, timeout=30)
        try:
            while time.perf_counter() < deadline:
                try:
                    body = get_json(host, port, f"/work?cpu_ms={cpu_ms}&io_ms=0", conn)
                    samples.append(body["cpu_ms"])
                except Exception as exc:
                    errors.append(repr(exc))
                    break
        finally:
            conn.close()
        return samples, errors
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        batches = list(pool.map(client, range(concurrency)))
    elapsed = time.perf_counter() - start
    after = get_json(host, port, "/health")
    samples = [x for values, _ in batches for x in values]
    errors = [e for _, batch in batches for e in batch]
    counts = {k: v - before['requests_per_thread'].get(k, 0)
              for k, v in after['requests_per_thread'].items()}
    active = {k: v for k, v in counts.items() if v > 0}
    mean = statistics.mean(samples) if samples else 0
    cores = (after['process_cpu_s'] - before['process_cpu_s']) / (after['wall_s'] - before['wall_s'])
    def io_client(_):
        return get_json(host, port, "/work?cpu_ms=0&io_ms=100")
    io_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(io_client, range(concurrency)))
    io_elapsed = time.perf_counter() - io_start
    return {
        "health_before": before, "health_after": after,
        "parameters": {"cpu_ms": cpu_ms, "duration_s": duration, "concurrency": concurrency},
        "requests_ok": len(samples), "errors": errors, "elapsed_s": elapsed,
        "mean_cpu_phase_ms": mean,
        "cpu_phase_cv": statistics.stdev(samples) / mean if len(samples) > 1 and mean else None,
        "throughput_rps": len(samples) / elapsed,
        "speedup_vs_measured_single_server": len(samples) / elapsed * mean / 1000,
        "average_cores": cores, "requests_per_worker": active,
        "io_batch_elapsed_s": io_elapsed, "io_serial_reference_s": concurrency * 0.1,
        "single_worker_observed": len(active) == 1 and after['threads'] == 1,
    }

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--host', default='127.0.0.1')
    p.add_argument('--port', type=int, required=True)
    p.add_argument('--cpu_ms', type=float, required=True)
    p.add_argument('--duration', type=float, required=True)
    p.add_argument('--concurrency', type=int, default=8)
    p.add_argument('--out')
    a = p.parse_args()
    if not math.isfinite(a.cpu_ms) or a.cpu_ms <= 0 or not math.isfinite(a.duration) or a.duration <= 0 or a.concurrency < 1:
        p.error('cpu_ms and duration must be finite and positive; concurrency >= 1')
    result = check(a.host, a.port, a.cpu_ms, a.duration, a.concurrency)
    body = json.dumps(result, indent=2)
    print(body)
    if a.out:
        Path(a.out).write_text(body + '\n', encoding='utf-8')
    if not result['single_worker_observed'] or result['errors']:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
