"""Measure how long asyncio.sleep(d) really takes on this machine.

The services simulate I/O waits with an asynchronous sleep, and the load
generator schedules sends with it. If the OS timer is coarse, a sleep of d
lasts noticeably longer than d. Run this on the measurement machine and keep
the output as evidence for the chosen platform.

Usage:
  python check_timer.py --sleep-ms 1 5 10 --samples N
"""

from __future__ import annotations

import argparse
import asyncio
import math
import platform
import sys
import time


def nearest_rank(vals: list[float], q: float) -> float:
    return vals[max(1, math.ceil(q * len(vals))) - 1]


async def measure(d_s: float, n: int) -> list[float]:
    out = []
    for _ in range(n):
        t = time.perf_counter()
        await asyncio.sleep(d_s)
        out.append(time.perf_counter() - t)
    return sorted(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sleep-ms", type=float, nargs="+", required=True, help="requested sleep durations, ms")
    ap.add_argument("--samples", type=int, required=True, help="sleeps per duration")
    args = ap.parse_args()

    print(f"{platform.platform()} | Python {sys.version.split()[0]}")
    print(f"{'requested_ms':>12} {'mean_ms':>9} {'p50_ms':>9} {'p99_ms':>9} {'max_ms':>9}")
    for d in args.sleep_ms:
        v = [x * 1000 for x in asyncio.run(measure(d / 1000, args.samples))]
        print(f"{d:12.3f} {sum(v) / len(v):9.3f} {nearest_rank(v, 0.5):9.3f} {nearest_rank(v, 0.99):9.3f} {v[-1]:9.3f}")


if __name__ == "__main__":
    main()
