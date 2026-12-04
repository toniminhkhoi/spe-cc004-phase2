"""Run the load generator over several load levels and repetitions.

Reads a JSON config (see sweep.example.json) and calls loadgen.py once per
(rate, repetition). Run order can be shuffled with a fixed seed so that slow
drift of the machine (heat, background jobs) does not line up with the rate.

Run i gets seed = base_seed + i, so every run is reproducible.
Output tag: <name>_r<rate>_rep<k>

Usage:
  python sweep.py CONFIG.json [--service-pid PID ...] [--dry-run]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import time
from pathlib import Path

import loadgen

REQUIRED = ["name", "url", "rates", "repetitions", "duration", "warmup", "timeout", "pause", "base_seed", "out_dir"]


def rate_label(rate: float) -> str:
    return f"{rate:g}".replace(".", "p")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--service-pid", type=int, action="append", default=None, help="overrides service_pid in the config")
    ap.add_argument("--dry-run", action="store_true", help="print the run plan only")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if k not in cfg]
    if missing:
        raise SystemExit(f"config is missing: {', '.join(missing)}")

    plan = [(rate, rep) for rate in cfg["rates"] for rep in range(1, cfg["repetitions"] + 1)]
    if cfg.get("shuffle", False):
        random.Random(cfg["base_seed"]).shuffle(plan)

    pids = args.service_pid if args.service_pid is not None else cfg.get("service_pid", [])
    print(f"{len(plan)} runs, each about {cfg['warmup'] + cfg['duration']:g} s + drain + {cfg['pause']:g} s pause")

    for i, (rate, rep) in enumerate(plan):
        tag = f"{cfg['name']}_r{rate_label(rate)}_rep{rep}"
        argv = [
            "--url", cfg["url"],
            "--rate", str(rate),
            "--duration", str(cfg["duration"]),
            "--warmup", str(cfg["warmup"]),
            "--timeout", str(cfg["timeout"]),
            "--out-dir", cfg["out_dir"],
            "--tag", tag,
            "--seed", str(cfg["base_seed"] + i),
            "--arrivals", cfg.get("arrivals", "poisson"),
        ]
        if cfg.get("cpu_interval") is not None:
            argv += ["--cpu-interval", str(cfg["cpu_interval"])]
        for pid in pids:
            argv += ["--service-pid", str(pid)]
        if cfg.get("pin_cpus"):
            argv += ["--pin-cpus", cfg["pin_cpus"]]
        if cfg.get("spin_ms"):
            argv += ["--spin-ms", str(cfg["spin_ms"])]
        if cfg.get("save_body"):
            argv += ["--save-body"]

        print(f"[{i + 1}/{len(plan)}] {tag}")
        if args.dry_run:
            print("   loadgen.py " + " ".join(argv))
            continue
        loadgen.main(argv)
        if i < len(plan) - 1:
            time.sleep(cfg["pause"])


if __name__ == "__main__":
    main()
