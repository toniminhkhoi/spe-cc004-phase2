"""Quick summary of load generator runs, to check a run before analysis.

Only requests with phase=measure are used. For each run it reports:
  sent, ok, failed       ok = HTTP status 2xx; failed = other status, timeout or connection error
  throughput_rps         ok requests whose done_s falls inside the measurement window, divided by its length
  latency (s)            mean and nearest-rank percentiles p50, p90, p99, and max, over ok requests
  arrivals               mean and coefficient of variation (CV = std / mean) of the gaps between
                         scheduled times and between actual send times.
                         For Poisson arrivals the mean gap should be close to 1/rate and CV close to 1.
  send lag (s)           sent_s - scheduled_s: how late requests left the generator
  cpu                    mean cpu_pct per target over samples inside the measurement window

Usage:
  python summarize.py PATH [PATH ...] [--csv OUT.csv]
PATH can be a directory (all runs in it), a run prefix such as
../data/raw/mech1/x/mech1_x_r50_rep1, or any output file of a run.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


def nearest_rank(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return math.nan
    k = max(1, math.ceil(q * len(sorted_vals)))
    return sorted_vals[k - 1]


def mean_cv(vals: list[float]) -> tuple[float, float]:
    n = len(vals)
    if n < 2:
        return math.nan, math.nan
    m = sum(vals) / n
    var = sum((v - m) ** 2 for v in vals) / (n - 1)
    return m, (math.sqrt(var) / m if m > 0 else math.nan)


def gaps(times: list[float]) -> list[float]:
    times = sorted(times)
    return [b - a for a, b in zip(times, times[1:])]


def summarize(prefix: str) -> dict:
    meta = json.loads(Path(prefix + "_meta.json").read_text(encoding="utf-8"))
    p = meta["params"]
    w_start, w_end = p["warmup"], p["warmup"] + p["duration"]

    with open(prefix + "_requests.csv", newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["phase"] == "measure"]

    ok = [r for r in rows if r["status"] and 200 <= int(r["status"]) < 300]
    lat = sorted(float(r["latency_s"]) for r in ok)
    done_in_window = sum(1 for r in ok if w_start <= float(r["done_s"]) < w_end)
    sched_mean, sched_cv = mean_cv(gaps([float(r["scheduled_s"]) for r in rows]))
    sent_mean, sent_cv = mean_cv(gaps([float(r["sent_s"]) for r in rows]))
    lag = sorted(float(r["sent_s"]) - float(r["scheduled_s"]) for r in rows)

    out = {
        "run": meta["tag"],
        "rate": p["rate"],
        "seed": meta["seed_used"],
        "sent": len(rows),
        "ok": len(ok),
        "failed": len(rows) - len(ok),
        "throughput_rps": done_in_window / p["duration"],
        "lat_mean": sum(lat) / len(lat) if lat else math.nan,
        "lat_p50": nearest_rank(lat, 0.50),
        "lat_p90": nearest_rank(lat, 0.90),
        "lat_p99": nearest_rank(lat, 0.99),
        "lat_max": lat[-1] if lat else math.nan,
        "gap_sched_mean": sched_mean,
        "gap_sched_cv": sched_cv,
        "gap_sent_mean": sent_mean,
        "gap_sent_cv": sent_cv,
        "lag_mean": sum(lag) / len(lag) if lag else math.nan,
        "lag_p99": nearest_rank(lag, 0.99),
        "lag_max": lag[-1] if lag else math.nan,
    }

    cpu_path = Path(prefix + "_cpu.csv")
    if cpu_path.exists():
        per_target: dict[str, list[float]] = {}
        with open(cpu_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["cpu_pct"] != "" and w_start <= float(r["t_s"]) < w_end:
                    per_target.setdefault(r["target"], []).append(float(r["cpu_pct"]))
        for target, vals in sorted(per_target.items()):
            key = f"cpu_{target}" if target in ("loadgen", "system") else f"cpu_pid{target}"
            out[key] = sum(vals) / len(vals)
    return out


SUFFIXES = ("_meta.json", "_requests.csv", "_cpu.csv")


def expand(paths: list[str]) -> list[str]:
    """Accept run prefixes, output files of a run, or directories of runs."""
    prefixes: list[str] = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            found = [str(m)[: -len("_meta.json")] for m in sorted(path.glob("*_meta.json"))]
        else:
            found = [next((p[: -len(s)] for s in SUFFIXES if p.endswith(s)), p)]
        prefixes += [f for f in found if f not in prefixes]
    return prefixes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="run prefixes, run output files, or directories")
    ap.add_argument("--csv", help="also write the summaries to this CSV file")
    args = ap.parse_args()

    prefixes = expand(args.paths)
    if not prefixes:
        raise SystemExit("no runs found")
    results = [summarize(pfx) for pfx in prefixes]
    for r in results:
        print(f"\n== {r['run']} ==")
        for k, v in r.items():
            if k == "run":
                continue
            print(f"  {k:16s} {v:.6g}" if isinstance(v, float) else f"  {k:16s} {v}")

    if args.csv:
        fields = sorted({k for r in results for k in r}, key=lambda k: list(results[0]).index(k) if k in results[0] else 999)
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(results)
        print(f"\nwrote {args.csv}")


if __name__ == "__main__":
    main()
