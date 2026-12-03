"""Check that Mechanism 3 (Java + Project Loom) runs on virtual threads with C carrier threads.

Run BEFORE measuring:
  1. GET /health: confirms virtual threads and carrier parallelism C.
  2. Optional JIT warm-up (--warmup, default 2 s).
  3. Closed-loop saturation test: K client threads send GET /work?cpu_ms=S&io_ms=0
     back-to-back, so carrier threads always have CPU work.
  4. GET /health again: reports throughput X vs 1/S and C/S, avg cores used,
     and virtual vs non-virtual request counts.

S is the CPU time actually used per request, taken from cpu_work_stats in /health.
The cpu_ms field of each reply is wall time: when there are more carriers than
cores it also contains the time a carrier waited for a core, so it is printed
only for reference and never used as S.

Run: python3 check_mechanism.py --port <port> --cpu_ms <S> --duration <s> [--warmup <s>] [--concurrency K]
"""
import argparse
import math
import http.client
import json
import statistics
import threading
import time


def get_json(host, port, path, conn=None):
    own = conn is None
    if own:
        conn = http.client.HTTPConnection(host, port, timeout=60)
    conn.request("GET", path)
    resp = conn.getresponse()
    data = resp.read()
    if own:
        conn.close()
    if resp.status != 200:
        raise RuntimeError(f"GET {path} -> {resp.status}: {data[:200]!r}")
    return json.loads(data)


def client_loop(host, port, path, deadline, results, errors):
    """One client thread: one keep-alive connection, sends until the deadline."""
    conn = http.client.HTTPConnection(host, port, timeout=60)
    try:
        while time.perf_counter() < deadline:
            try:
                body = get_json(host, port, path, conn)
                results.append(body["cpu_ms"])
            except Exception as e:
                errors.append(repr(e))
                conn.close()
                conn = http.client.HTTPConnection(host, port, timeout=60)
    finally:
        conn.close()


def run_phase(host, port, path, k, duration):
    results, errors = [], []
    t0 = time.perf_counter()
    deadline = t0 + duration
    workers = [
        threading.Thread(target=client_loop, args=(host, port, path, deadline, results, errors))
        for _ in range(k)
    ]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    elapsed = time.perf_counter() - t0
    return results, errors, elapsed


def main():
    ap = argparse.ArgumentParser(description="Check Mechanism 3 (Java Spring + Project Loom)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--cpu_ms", type=float, required=True, help="mean CPU time S per request (ms)")
    ap.add_argument("--duration", type=float, required=True, help="measurement duration (s)")
    ap.add_argument("--warmup", type=float, default=2.0, help="JIT warm-up duration (s, default 2)")
    ap.add_argument("--concurrency", type=int, default=None,
                    help="number of client threads K; default 2*C so the C carriers never starve")
    a = ap.parse_args()

    h_init = get_json(a.host, a.port, "/health")
    c = h_init["threads"]
    k = a.concurrency or 2 * c
    path = f"/work?cpu_ms={a.cpu_ms}&io_ms=0"

    print(f"Server: {h_init['mechanism']}, Java {h_init['java_version']}, "
          f"virtual_threads_enabled = {h_init['virtual_threads_enabled']}")
    print(f"  cpu_clock = {h_init['cpu_clock']}")
    print(f"  THREADS (carrier parallelism C) = {c}")

    if a.warmup > 0:
        print(f"\nJIT warm-up: {k} client threads, {a.warmup} s ...")
        run_phase(a.host, a.port, path, k, a.warmup)

    h0 = get_json(a.host, a.port, "/health")
    print(f"\nSaturation test: {k} client threads, cpu_ms = {a.cpu_ms}, io_ms = 0, {a.duration} s ...")
    results, errors, elapsed = run_phase(a.host, a.port, path, k, a.duration)
    h1 = get_json(a.host, a.port, "/health")

    if not results:
        print("No successful request. Errors:", errors[:5])
        return

    x = len(results) / elapsed
    wall_ms = statistics.mean(results)  # wall time of the CPU phase, includes waits for a core

    # S = CPU time actually used per request, from the server's totals over this test only.
    s0, s1 = h0.get("cpu_work_stats"), h1.get("cpu_work_stats")
    if not s0 or not s1:
        print("Server has no cpu_work_stats in /health; rebuild mech3 with the current code.")
        return
    n = s1["count"] - s0["count"]
    s_ms = (s1["cpu_ms_sum"] - s0["cpu_ms_sum"]) / n
    target_ms = (s1["target_ms_sum"] - s0["target_ms_sum"]) / n
    var = (s1["cpu_ms_sq_sum"] - s0["cpu_ms_sq_sum"]) / n - s_ms * s_ms
    cv = math.sqrt(max(var, 0.0)) / s_ms if s_ms > 0 else 0.0
    proc_cpu_s = h1["process_cpu_s"] - h0["process_cpu_s"]
    cores = proc_cpu_s / (h1["wall_s"] - h0["wall_s"])
    v_reqs = h1["virtual_thread_requests"] - h0["virtual_thread_requests"]
    nv_reqs = h1["non_virtual_thread_requests"] - h0["non_virtual_thread_requests"]

    print(f"\nRequests OK: {len(results)}, errors: {len(errors)}")
    print(f"  wall time (perf_counter)       = {elapsed:.3f} s  (process CPU = {proc_cpu_s:.3f} s)")
    print(f"  virtual thread requests        = {v_reqs} (non-virtual = {nv_reqs})")
    print(f"  mean sampled target            = {target_ms:.3f} ms")
    print(f"  mean CPU time used (S)         = {s_ms:.3f} ms  (CV = {cv:.3f}, Exp expected ~ 1.0)")
    print(f"  mean cpu_ms returned (wall)    = {wall_ms:.3f} ms  (> S means carriers waited for a core)")
    print(f"  throughput X                   = {x:.1f} req/s")
    print(f"  single-thread limit 1/S        = {1000 / s_ms:.1f} req/s")
    print(f"  C-carrier limit C/S            = {c * 1000 / s_ms:.1f} req/s")
    print(f"  X / (1/S)  (speed-up vs 1 thr) = {x * s_ms / 1000:.2f}")
    print(f"  avg cores used by the process  = {cores:.2f}")
    if errors:
        print(f"  first errors: {errors[:3]}")


if __name__ == "__main__":
    main()
