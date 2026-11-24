"""Check that mechanism 2 really runs CPU work in parallel. Run BEFORE measuring.

Client script, runs on regular Python (no 3.14t needed):
  1. /health: GIL state and C.
  2. Saturation test: K client threads send requests back-to-back (closed-loop),
     io_ms = 0, so CPU threads always have work. Measures throughput X.
  3. /health again: average cores used, and number of distinct kernel threads.

Expected: parallel -> X ≈ C/S, cores ≈ C (if C <= cores given). GIL on -> X ≈ 1/S, cores ≈ 1.
Closed-loop is only for maximum throughput; measure R with the open-loop loadgen.

Run: python check_mechanism.py --port <port> --cpu_ms <S> --duration <s> [--concurrency K]
"""
import argparse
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
            except Exception as e:  # record, reconnect, continue
                errors.append(repr(e))
                conn.close()
                conn = http.client.HTTPConnection(host, port, timeout=60)
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description="Check that mechanism 2 really runs CPU work in parallel")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--cpu_ms", type=float, required=True, help="mean CPU time S per request (ms)")
    ap.add_argument("--duration", type=float, required=True, help="test duration (s)")
    ap.add_argument("--concurrency", type=int, default=None,
                    help="number of client threads K; default 2*C so the C CPU threads never starve")
    a = ap.parse_args()

    h0 = get_json(a.host, a.port, "/health")
    c = h0["threads"]
    k = a.concurrency or 2 * c
    print(f"Server: {h0['mechanism']}, python {h0['python'].split()[0]}, "
          f"free-threaded build = {h0['free_threaded_build']}")
    print(f"  sys._is_gil_enabled() = {h0['gil_enabled']}   (must be False for mechanism 2)")
    print(f"  THREADS (C) = {c}")
    print(f"\nSaturation test: {k} client threads, cpu_ms = {a.cpu_ms}, io_ms = 0, {a.duration} s ...")

    path = f"/work?cpu_ms={a.cpu_ms}&io_ms=0"
    results, errors = [], []
    t0 = time.perf_counter()
    deadline = t0 + a.duration
    workers = [threading.Thread(target=client_loop, args=(a.host, a.port, path, deadline, results, errors))
               for _ in range(k)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    elapsed = time.perf_counter() - t0

    h1 = get_json(a.host, a.port, "/health")
    if not results:
        print("No successful request. Errors:", errors[:5])
        return

    x = len(results) / elapsed                    # throughput, req/s
    s_ms = statistics.mean(results)               # mean S measured by the server, ms
    cores = (h1["process_cpu_s"] - h0["process_cpu_s"]) / (h1["wall_s"] - h0["wall_s"])
    before = {int(t): n for t, n in h0["requests_per_thread"].items()}
    per_thread = {int(t): n - before.get(int(t), 0) for t, n in h1["requests_per_thread"].items()}
    per_thread = {t: n for t, n in per_thread.items() if n > 0}

    print(f"\nRequests OK: {len(results)}, errors: {len(errors)}")
    print(f"  mean server cpu_ms (S)         = {s_ms:.3f} ms")
    print(f"  throughput X                   = {x:.1f} req/s")
    print(f"  single-thread limit 1/S        = {1000 / s_ms:.1f} req/s")
    print(f"  C-thread limit C/S             = {c * 1000 / s_ms:.1f} req/s")
    print(f"  X / (1/S)  (speed-up vs 1 thr) = {x * s_ms / 1000:.2f}")
    print(f"  avg cores used by the process  = {cores:.2f}")
    print(f"  distinct kernel threads used   = {len(per_thread)}")
    for t, n in sorted(per_thread.items()):
        print(f"    native id {t}: {n} requests")
    if errors:
        print(f"  first errors: {errors[:3]}")
    print("\nReading: parallel => speed-up and cores close to C (if C <= cores given to the server);"
          "\n         GIL on   => speed-up and cores close to 1.")


if __name__ == "__main__":
    main()
