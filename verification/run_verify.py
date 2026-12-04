"""Part 6: compare the Part 5 simulator with closed-form queueing results.

For every scenario in the config, the simulator is run R times with
independent seeds. Each output metric is averaged over the R replications
and a Student t confidence interval is built around that mean. A check
passes when the theoretical value lies inside the interval.

Usage (from the repository root):
    python verification/run_verify.py --config verification/configs/verify.json \
        --out data/processed/verification --jobs 8
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "simulation"))

import theory  # noqa: E402
from stats import binom_tail, mean_ci  # noqa: E402

# Simulator summary column for each metric in theory.py.
SIM_COLUMN = {
    "L": "mean_L_cpu",
    "Lq": "mean_Lq",
    "W": "lat_mean",
    "Wq": "mean_Wq_cpu1",
    "U": "rho",
    "Pb": "drop_prob",
    "X": "throughput_rps",
    "R_p90": "lat_p90",
}

# Metrics compared for each model. Lq and Wq are left out where the theory
# says they are exactly 0; those are checked as exact identities instead.
METRICS = {
    "mm1":    ["L", "Lq", "W", "Wq", "U", "X", "R_p90"],
    "mm1k":   ["L", "Lq", "W", "Wq", "U", "Pb", "X"],
    "mminf":  ["L", "W", "X", "R_p90"],
    "mmnn":   ["L", "W", "U", "Pb", "X"],
    "mmc":    ["L", "Lq", "W", "Wq", "U", "X"],
    "mmck":   ["L", "Lq", "W", "Wq", "U", "Pb", "X"],
    "tandem": ["L", "Lq", "W", "Wq", "U", "X", "R_p90"],
}

# Values that must be exactly zero in every replication.
EXACT_ZERO = {
    "mm1": ["drop_prob"],
    "mminf": ["mean_Lq", "mean_Wq_cpu1", "drop_prob"],
    "mmnn": ["mean_Lq", "mean_Wq_cpu1"],
    "mmc": ["drop_prob"],
    "tandem": ["drop_prob", "mean_Wq_post_io"],
    "feedback": ["drop_prob"],
}


def build_model_config(sc: Dict[str, Any], common: Dict[str, Any], rep: int):
    from co_engine import ModelConfig

    model = sc["model"]
    arrival_seed = int(common["base_seed"]) + 1000 * sc["_index"] + rep
    return ModelConfig(
        mechanism="verify",
        model_label=sc["name"],
        run_tag=f"{sc['name']}_rep{rep + 1}",
        rate=float(sc["rate"]),
        cpu_mean_s=float(sc.get("cpu_mean_s", common["cpu_mean_s"])),
        io_mean_s=float(sc.get("io_mean_s", 0.0)),
        servers_c=sc.get("c"),
        system_capacity_k=sc.get("K"),
        warmup_s=float(common["warmup_s"]),
        duration_s=float(common["duration_s"]),
        timeout_s=None,
        arrival_dist="poisson",
        cpu_dist="exponential",
        io_dist="deterministic",
        post_io_returns_to_cpu=(model == "feedback"),
        arrival_seed=arrival_seed,
        service_seed=arrival_seed + int(common["service_seed_offset"]),
    )


def run_one(args: Tuple[Dict[str, Any], Dict[str, Any], int]) -> Dict[str, Any]:
    logging.getLogger("bkitevsim").setLevel(logging.ERROR)
    from co_engine import run_co_simulation

    sc, common, rep = args
    cfg = build_model_config(sc, common, rep)
    row = run_co_simulation(cfg)
    row["scenario"] = sc["name"]
    row["model"] = sc["model"]
    row["rep"] = rep + 1
    row["duration_s"] = cfg.duration_s
    return row


def r_duration(row: Dict[str, Any]) -> float:
    return float(row["duration_s"])


def theory_values(sc: Dict[str, Any], S: float) -> Dict[str, float]:
    model = sc["model"]
    lam = float(sc["rate"])
    c = sc.get("c")
    if model == "feedback":
        # No closed form for the CPU station with feedback. Only laws that hold
        # for any work-conserving station are checked: utilization law
        # U = lam*S/c and flow balance X = lam (stable, no losses).
        return {"U": lam * S / c, "X": lam}
    return theory.theory_for(model, lam, S, c=c, K=sc.get("K"), D=float(sc.get("io_mean_s", 0.0)))


def compare(sc: Dict[str, Any], rows: List[Dict[str, Any]], S: float, level: float) -> List[Dict[str, Any]]:
    model = sc["model"]
    ref = theory_values(sc, S)
    metrics = ["U", "X"] if model == "feedback" else METRICS[model]
    out = []
    for m in metrics:
        t = ref[m]
        if math.isnan(t):
            continue  # no closed form for this metric (e.g. p90 of M/M/c)
        vals = [float(r[SIM_COLUMN[m]]) for r in rows]
        mean, half, _ = mean_ci(vals, level)
        out.append({
            "scenario": sc["name"], "model": model, "check": m,
            "theory": t, "sim_mean": mean, "ci_half": half,
            "ci_low": mean - half, "ci_high": mean + half,
            "rel_err_pct": 100.0 * (mean - t) / t if t != 0 else math.nan,
            "rel_half_pct": 100.0 * half / abs(mean) if mean != 0 else math.nan,
            "pass": (mean - half) <= t <= (mean + half),
            "kind": "ci",
        })

    # Little's law on the CPU station, using simulator outputs only:
    # L_cpu = lam_obs * T_cpu, with lam_obs = measured arrivals / window and
    # T_cpu = Wq1 + S + Wq2 the mean time spent at the CPU station (stage 2
    # has zero service time in these runs). The per-replication difference
    # should average to 0.
    if model in ("tandem", "feedback"):
        diffs = []
        for r in rows:
            wq2 = float(r["mean_Wq_post_io"]) if model == "feedback" else 0.0
            t_cpu = float(r["mean_Wq_cpu1"]) + S + wq2
            lam_obs = int(r["sent"]) / float(r_duration(r))
            diffs.append(float(r["mean_L_cpu"]) - lam_obs * t_cpu)
        mean, half, _ = mean_ci(diffs, level)
        out.append({
            "scenario": sc["name"], "model": model, "check": "Little_L-XT",
            "theory": 0.0, "sim_mean": mean, "ci_half": half,
            "ci_low": mean - half, "ci_high": mean + half,
            "rel_err_pct": math.nan, "rel_half_pct": math.nan,
            "pass": (mean - half) <= 0.0 <= (mean + half),
            "kind": "ci",
        })

    for col in EXACT_ZERO.get(model, []):
        worst = max(abs(float(r[col])) for r in rows)
        out.append({
            "scenario": sc["name"], "model": model, "check": f"{col}==0",
            "theory": 0.0, "sim_mean": worst, "ci_half": 0.0,
            "ci_low": worst, "ci_high": worst,
            "rel_err_pct": math.nan, "rel_half_pct": math.nan,
            "pass": worst == 0.0,
            "kind": "exact",
        })

    # Every measured arrival must leave as completed or dropped.
    lost = max(int(r["sent"]) - int(r["ok"]) - int(r["dropped"]) for r in rows)
    out.append({
        "scenario": sc["name"], "model": model, "check": "sent==ok+dropped",
        "theory": 0.0, "sim_mean": float(lost), "ci_half": 0.0,
        "ci_low": float(lost), "ci_high": float(lost),
        "rel_err_pct": math.nan, "rel_half_pct": math.nan,
        "pass": lost == 0, "kind": "exact",
    })
    return out


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def fmt(x: float) -> str:
    if isinstance(x, float) and math.isnan(x):
        return "-"
    if x == 0:
        return "0"
    if abs(x) >= 100:
        return f"{x:.2f}"
    if abs(x) >= 0.01:
        return f"{x:.4f}"
    return f"{x:.3e}"


def markdown_report(checks: List[Dict[str, Any]], meta: Dict[str, Any]) -> str:
    ci = [c for c in checks if c["kind"] == "ci"]
    exact = [c for c in checks if c["kind"] == "exact"]
    miss = sum(1 for c in ci if not c["pass"])
    alpha = 1.0 - meta["level"]
    p_tail = binom_tail(miss, len(ci), alpha)

    lines = [
        "# Verification results",
        "",
        f"Generated by `verification/run_verify.py` on {meta['date']}.",
        f"Config: `{meta['config']}`. S = {meta['S'] * 1000:g} ms, warm-up {meta['warmup_s']:g} s, "
        f"window {meta['duration_s']:g} s, R = {meta['replications']} replications, "
        f"{meta['level'] * 100:g} % t-interval. Wall time {meta['wall_s']:.0f} s.",
        "",
        f"- Interval checks: {len(ci) - miss}/{len(ci)} contain the theoretical value "
        f"({miss} outside). With a correct simulator each check misses with probability "
        f"about {alpha:g}; P(at least {miss} misses out of {len(ci)}) = {p_tail:.3f}.",
        f"- Exact checks: {sum(c['pass'] for c in exact)}/{len(exact)} pass.",
        "",
        "| Scenario | Check | Theory | Sim mean | ± half-width | Rel. error % | In CI |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in checks:
        lines.append(
            f"| {c['scenario']} | {c['check']} | {fmt(c['theory'])} | {fmt(c['sim_mean'])} | "
            f"{fmt(c['ci_half'])} | {fmt(c['rel_err_pct'])} | {'yes' if c['pass'] else '**no**'} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--jobs", type=int, default=1, help="parallel worker processes")
    ap.add_argument("--only", nargs="*", help="run only these scenario names")
    args = ap.parse_args(argv)

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    common = cfg["common"]
    scenarios = cfg["scenarios"]
    for i, sc in enumerate(scenarios):
        sc["_index"] = i
    if args.only:
        scenarios = [sc for sc in scenarios if sc["name"] in args.only]
    R = int(common["replications"])
    level = float(common.get("level", 0.95))
    S = float(common["cpu_mean_s"])

    tasks = [(sc, common, rep) for sc in scenarios for rep in range(R)]
    print(f"{len(scenarios)} scenarios x {R} replications = {len(tasks)} runs, {args.jobs} jobs")
    t0 = time.time()
    if args.jobs > 1:
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            raw = list(ex.map(run_one, tasks))
    else:
        raw = [run_one(t) for t in tasks]
    wall = time.time() - t0

    checks: List[Dict[str, Any]] = []
    for sc in scenarios:
        rows = [r for r in raw if r["scenario"] == sc["name"]]
        checks.extend(compare(sc, rows, float(sc.get("cpu_mean_s", S)), level))

    out = Path(args.out)
    write_csv(out / "verify_runs.csv", raw)
    write_csv(out / "verify_checks.csv", checks)
    meta = {
        "config": Path(args.config).as_posix(),
        "date": time.strftime("%Y-%m-%d"),
        "S": S, "warmup_s": common["warmup_s"], "duration_s": common["duration_s"],
        "replications": R, "level": level, "wall_s": wall,
    }
    report = markdown_report(checks, meta)
    (out / "verify_report.md").write_text(report, encoding="utf-8")
    print(report)
    return 0 if all(c["pass"] for c in checks if c["kind"] == "exact") else 1


if __name__ == "__main__":
    raise SystemExit(main())
