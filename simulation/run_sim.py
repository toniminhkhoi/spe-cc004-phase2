from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

_SIM_DIR = str(Path(__file__).resolve().parent)
if _SIM_DIR not in sys.path:
    sys.path.insert(0, _SIM_DIR)

from co_engine import ModelConfig, RequestRecord, run_co_simulation

REQUEST_CSV_FIELDS = [
    "req_id",
    "phase",
    "scheduled_s",
    "done_s",
    "latency_s",
    "status",
    "cpu_wait_1_s",
    "cpu_service_1_s",
    "io_delay_s",
    "cpu_wait_2_s",
    "cpu_service_2_s",
]


def _write_requests_csv(path: Path, records: List[RequestRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REQUEST_CSV_FIELDS)
        w.writeheader()
        for r in records:
            w.writerow({
                "req_id": r.req_id,
                "phase": r.phase,
                "scheduled_s": f"{r.t_arrive:.6f}",
                "done_s": f"{r.t_done:.6f}",
                "latency_s": f"{r.t_done - r.t_arrive:.6f}",
                "status": r.status,
                "cpu_wait_1_s": f"{r.cpu_wait_1:.6f}",
                "cpu_service_1_s": f"{r.cpu_service_1:.6f}",
                "io_delay_s": f"{r.io_delay:.6f}",
                "cpu_wait_2_s": f"{r.cpu_wait_2:.6f}",
                "cpu_service_2_s": f"{r.cpu_service_2:.6f}",
            })


def load_config_runs(config_path: Path) -> List[ModelConfig]:
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("runs", [raw])
    elif isinstance(raw, list):
        items = raw
    else:
        raise ValueError("Config JSON must be a list of dicts or an object containing 'runs'")

    configs: List[ModelConfig] = []
    for item in items:
        entry = dict(item)
        entry.pop("comment", None)
        seeds = entry.pop("seeds", None)
        service_seed_offset = int(entry.pop("service_seed_offset", 100000))

        if seeds is not None:
            base_label = entry.get("model_label") or entry.get("mechanism", "run")
            for idx, seed in enumerate(seeds, start=1):
                sub = dict(entry)
                sub["arrival_seed"] = int(seed)
                sub["service_seed"] = int(seed) + service_seed_offset
                sub["run_tag"] = f"{base_label}_r{sub['rate']:g}_rep{idx}_s{seed}"
                configs.append(ModelConfig(**sub))
        else:
            configs.append(ModelConfig(**entry))
    return configs


def load_sweep_runs(sweep_path: Path) -> List[ModelConfig]:
    raw = json.loads(sweep_path.read_text(encoding="utf-8"))
    common: Dict[str, Any] = dict(raw.get("common", {}))
    common.pop("comment", None)

    rates = common.pop("rates")
    repetitions = int(common.pop("repetitions", 1))
    base_seed = int(common.pop("base_seed", 1000))
    service_seed_offset = int(common.pop("service_seed_offset", 100000))
    mechanisms = raw.get("mechanisms", [])
    if not mechanisms:
        raise ValueError("Sweep JSON must contain a non-empty 'mechanisms' list")

    configs: List[ModelConfig] = []
    for mech_entry in mechanisms:
        mech = dict(mech_entry)
        mech.pop("comment", None)
        mech_rates = mech.pop("rates", rates)
        mech_reps = int(mech.pop("repetitions", repetitions))
        mech_base_seed = int(mech.pop("base_seed", base_seed))

        # Preserve seed = base_seed + i so all mechanisms receive identical arrival streams
        seed_idx = 0
        for rate in mech_rates:
            for rep in range(1, mech_reps + 1):
                merged = dict(common)
                merged.update(mech)
                arrival_seed = mech_base_seed + seed_idx
                seed_idx += 1

                label = merged.get("model_label") or merged["mechanism"]
                merged["rate"] = float(rate)
                merged["arrival_seed"] = arrival_seed
                merged["service_seed"] = arrival_seed + service_seed_offset
                merged["run_tag"] = f"{label}_r{float(rate):g}_rep{rep}"
                configs.append(ModelConfig(**merged))
    return configs


def main(argv: List[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description="Run BkiTevSim simulations (BkSysCoEventLoop) from JSON configs and export CSV summaries."
    )
    src_group = ap.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--config", help="JSON file with standalone scenario list (Part 6 verification)")
    src_group.add_argument("--sweep", help="JSON file with multi-mechanism sweep matrix (Part 7 validation)")
    ap.add_argument("--csv", required=True, help="Output summary CSV file path")
    ap.add_argument(
        "--save-requests",
        default=None,
        help="Optional directory to export per-request <run>_requests.csv files",
    )
    args = ap.parse_args(argv)

    configs = (
        load_config_runs(Path(args.config))
        if args.config
        else load_sweep_runs(Path(args.sweep))
    )
    if not configs:
        raise SystemExit("No simulation scenarios found in input config.")

    req_dir = Path(args.save_requests) if args.save_requests else None
    results: List[Dict[str, Any]] = []

    print(f"Running {len(configs)} scenarios with BkSysCoEventLoop...")
    for idx, cfg in enumerate(configs, start=1):
        if req_dir is not None:
            summary, records = run_co_simulation(cfg, return_requests=True)
            _write_requests_csv(req_dir / f"{summary['run']}_requests.csv", records)
        else:
            summary = run_co_simulation(cfg, return_requests=False)
        results.append(summary)
        print(
            f"[{idx}/{len(configs)}] {summary['run']}: "
            f"sent={summary['sent']} ok={summary['ok']} failed={summary['failed']} "
            f"X={summary['throughput_rps']:.2f} rps, "
            f"R_mean={summary['lat_mean'] * 1000:.2f} ms, "
            f"cpu={summary['cpu_service']:.1f}%"
        )

    out_path = Path(args.csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print(f"Wrote {len(results)} summary rows -> {out_path}")


if __name__ == "__main__":
    main()
