"""Unified CLI runner for Part 7: Validation and 3-mechanism performance analysis.

Pipeline stages:
  1. Ingest measured data from raw Part 4 directories (--raw-dir) and/or
     pre-summarized CSVs (--measured-csv).
  2. Apply load-dependent quality screening (service-spec.md) without dropping
     flagged or failed runs.
  3. Aggregate replications per (mechanism, workload, rate) with exact Student-t CIs.
  4. Generate matched Part 5 simulation config JSON (Common Random Numbers using
     each real run's arrival seed), optionally run simulation/run_sim.py (--run-sim),
     or load an existing Part 5 summary CSV (--sim-csv).
  5. Compute quantitative validation metrics (relative error, CI overlap,
     paired-t / Welch-t difference CI) and per-mechanism validation verdicts.
  6. Generate comparison & validation charts (SVG always + PNG/PDF if matplotlib is installed).
  7. Write structured CSVs, JSON verdicts, and a human-readable validation_summary.md.

Usage examples:
  # Run on real raw data + existing simulation CSV:
  python analysis/run_analysis.py --config analysis/configs/analysis.json \\
      --raw-dir data/raw --sim-csv data/processed/sim_validate_summary.csv

  # Run on real raw data and auto-run Part 5 BkiTevSim simulator with matched seeds:
  python analysis/run_analysis.py --config analysis/configs/analysis.json \\
      --raw-dir data/raw --run-sim --sim-dir simulation
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_ANALYSIS_DIR = str(Path(__file__).resolve().parent)
if _ANALYSIS_DIR not in sys.path:
    sys.path.insert(0, _ANALYSIS_DIR)

from charts import generate_all_charts
from ingest import (
    _to_float,
    aggregate_runs,
    extract_calibration_estimates,
    ingest_raw_directory,
    ingest_summary_csv,
    write_csv,
)
from sim_bridge import (
    build_matched_sim_configs,
    load_simulation_csv,
    run_part5_simulation,
    write_sim_config,
)
from validate import compare_sim_vs_measured, evaluate_mechanism_verdicts


def _fmt_num(val: Optional[float], digits: int = 2, scale: float = 1.0) -> str:
    if val is None or not math.isfinite(val):
        return "N/A"
    return f"{val * scale:.{digits}f}"


def _fmt_ci(mean: Optional[float], hw: Optional[float], digits: int = 2, scale: float = 1.0) -> str:
    if mean is None or not math.isfinite(mean):
        return "N/A"
    if hw is None or not math.isfinite(hw):
        return f"{mean * scale:.{digits}f} (n<2)"
    return f"{mean * scale:.{digits}f} ± {hw * scale:.{digits}f}"


def write_markdown_summary(
    out_path: Path,
    cfg: Dict[str, Any],
    measured_runs: Sequence[Dict[str, Any]],
    measured_agg: Sequence[Dict[str, Any]],
    sim_runs: Sequence[Dict[str, Any]],
    comparison_rows: Sequence[Dict[str, Any]],
    verdicts: Dict[str, Dict[str, Any]],
    calibration: Dict[Any, Dict[str, Any]],
    chart_paths: Sequence[Path],
    is_synthetic: bool,
) -> Path:
    """Render a transparent Markdown summary of Part 7 validation and comparison."""
    conf_pct = int(round(float(cfg.get("confidence", 0.95)) * 100))
    vc = cfg.get("validation_criteria", {})
    lines: List[str] = []

    if is_synthetic:
        lines.append("> **WARNING: SYNTHETIC DEMO DATA (PIPELINE VERIFICATION ONLY).**")
        lines.append("> The numbers below were generated synthetically to verify the Part 7 scripts before")
        lines.append("> shared-machine measurements are finalized. **DO NOT copy these numbers into the final report.**")
        lines.append("")

    lines.append(f"# Part 7 Validation & Analysis Summary (`{cfg.get('experiment_name', 'unnamed')}`)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    lines.append(f"- **Confidence level:** {conf_pct}% two-sided Student-t intervals")
    lines.append(f"- **Measured runs ingested:** {len(measured_runs)}")
    lines.append(f"- **Simulated runs loaded:** {len(sim_runs)}")
    lines.append(f"- **Matched validation points:** {len(comparison_rows)}")
    lines.append("")

    # 1. Quality screening summary
    total_runs = len(measured_runs)
    severe_flagged = sum(1 for r in measured_runs if r.get("has_severe_flag"))
    stable_runs = [r for r in measured_runs if r.get("regime") == "stable"]
    stable_usable = sum(1 for r in stable_runs if r.get("usable_for_validation"))
    overload_runs = [r for r in measured_runs if r.get("regime") != "stable"]

    lines.append("## 1. Measurement Quality Screening")
    lines.append("")
    lines.append(
        f"- Total measured runs: **{total_runs}** "
        f"(stable $\\rho < 1$: **{len(stable_runs)}**, of which **{stable_usable}** pass all severe screening checks; "
        f"finite-horizon overload $\\rho \\ge 1$: **{len(overload_runs)}**)."
    )
    lines.append(f"- Runs with severe quality flags (retained transparently, never dropped): **{severe_flagged}**.")
    lines.append("")

    # 2. Per-mechanism validation verdicts
    lines.append("## 2. Model Validation Verdicts (Stable Regime, $\\rho < 1$)")
    lines.append("")
    lines.append(
        f"Engineering tolerances (from config): "
        f"$R_{{\\text{{mean}}}}$ relative error $\\le {vc.get('max_lat_mean_rel_err_pct', 15.0):g}\\%$, "
        f"throughput $X$ $\\le {vc.get('max_throughput_rel_err_pct', 10.0):g}\\%$, "
        f"CPU use $U_{{\\text{{cpu}}}}$ $\\le {vc.get('max_cpu_rel_err_pct', 15.0):g}\\%$."
    )
    lines.append("")
    if verdicts:
        lines.append("| Mechanism | Verdict | Stable Passed | Mean $|\\epsilon_R|$ (%) | Max $|\\epsilon_R|$ (%) | Mean $|\\epsilon_X|$ (%) | Mean $|\\epsilon_U|$ (%) | Sim Conclusions Allowed? |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---|")
        for mech, v in verdicts.items():
            lines.append(
                f"| {v['label']} | **{v['verdict']}** | "
                f"{v['stable_points_passed']}/{v['stable_points_evaluated']} | "
                f"{_fmt_num(v['lat_mean_rel_err_avg_pct'], 1)} | "
                f"{_fmt_num(v['lat_mean_rel_err_max_pct'], 1)} | "
                f"{_fmt_num(v['throughput_rel_err_avg_pct'], 1)} | "
                f"{_fmt_num(v['cpu_rel_err_avg_pct'], 1)} | "
                f"{'Yes' if v['allow_simulation_conclusions'] else '**No**'} |"
            )
        lines.append("")
        for mech, v in verdicts.items():
            if v["limitations"]:
                lines.append(f"### Limitations & Notes: {v['label']}")
                for lim in v["limitations"]:
                    lines.append(f"- {lim}")
                lines.append("")
    else:
        lines.append("_No matched simulation data provided yet. Run with `--sim-csv` or `--run-sim` to populate validation verdicts._")
        lines.append("")

    # 3. Measured (or simulation-only) replication summary with CIs
    if measured_runs:
        lines.append(f"## 3. Measured Performance Summary ({conf_pct}% Student-t CI)")
    else:
        lines.append(f"## 3. Part 5 BkiTevSim Simulation Summary ({conf_pct}% Student-t CI; Unvalidated, Pending Real Measurements)")
    lines.append("")
    lines.append("| Mechanism | Workload | $\\lambda$ (req/s) | $\\rho_{\\text{nom}}$ | Regime | $n$ | $R_{\\text{mean}}$ (ms) | $R_{p99}$ (ms) | $X$ (req/s) | $U_{\\text{cpu}}$ (cores) | Fail (%) | Flagged |")
    lines.append("|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in measured_agg:
        lines.append(
            f"| {r['mechanism']} | {r['workload']} | {r['rate']:g} | {r['nominal_rho']:.2f} | "
            f"{r['regime']} | {r['replications']} | "
            f"{_fmt_ci(r['lat_mean_mean'], r['lat_mean_ci_hw'], 2, 1000.0)} | "
            f"{_fmt_ci(r['lat_p99_mean'], r['lat_p99_ci_hw'], 2, 1000.0)} | "
            f"{_fmt_ci(r['throughput_rps_mean'], r['throughput_rps_ci_hw'], 1)} | "
            f"{_fmt_ci(r['cpu_service_mean'], r['cpu_service_ci_hw'], 2, 0.01)} | "
            f"{_fmt_num(r['fail_rate_pct_mean'], 1)} | "
            f"{r['runs_with_severe_flags']}/{r['replications']} |"
        )
    lines.append("")

    # 4. Point-by-point Simulation vs Measured table
    if comparison_rows:
        lines.append(f"## 4. Simulation vs Real Measurement Comparison ({conf_pct}% CI)")
        lines.append("")
        lines.append("| Mechanism | Workload | $\\lambda$ | Regime | $R_{\\text{meas}}$ (ms) | $R_{\\text{sim}}$ (ms) | $\\Delta R$ (ms) | $\\epsilon_R$ (%) | Diff CI ($0 \\in \\text{CI}$?) | $X_{\\text{meas}}$ | $X_{\\text{sim}}$ | $\\epsilon_X$ (%) | Pass? |")
        lines.append("|---|---|---:|---|---:|---:|---:|---:|---|---:|---:|---:|---|")
        for r in comparison_rows:
            z_in = r.get("lat_mean_diff_zero_in_ci")
            z_str = "Yes" if z_in is True else ("No" if z_in is False else "N/A")
            d_meth = r.get("lat_mean_diff_method", "")
            lines.append(
                f"| {r['mechanism']} | {r['workload']} | {r['rate']:g} | {r['regime']} | "
                f"{_fmt_ci(r['lat_mean_meas_mean'], r['lat_mean_meas_ci_hw'], 2, 1000.0)} | "
                f"{_fmt_ci(r['lat_mean_sim_mean'], r['lat_mean_sim_ci_hw'], 2, 1000.0)} | "
                f"{_fmt_num(r['lat_mean_diff'], 2, 1000.0)} | "
                f"{_fmt_num(r['lat_mean_rel_err_signed_pct'], 1)} | "
                f"{z_str} ({d_meth}) | "
                f"{_fmt_num(r['throughput_rps_meas_mean'], 1)} | "
                f"{_fmt_num(r['throughput_rps_sim_mean'], 1)} | "
                f"{_fmt_num(r['throughput_rps_rel_err_signed_pct'], 1)} | "
                f"{'PASS' if r['point_primary_pass'] else 'FAIL'} |"
            )
        lines.append("")

    # 5. Calibration summary
    if calibration:
        lines.append("## 5. Empirical Calibration Inputs Extracted")
        lines.append("")
        lines.append("| Mechanism | Requested $S$ (ms) | Requested $D$ (ms) | Empirical $S$ (ms) | Empirical $\\text{CV}_S$ | Source |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for _, cinfo in sorted(calibration.items()):
            lines.append(
                f"| {cinfo['mechanism']} | {cinfo['requested_cpu_ms']:g} | {cinfo['requested_io_ms']:g} | "
                f"{cinfo['empirical_cpu_mean_ms']:.3f} | {cinfo['empirical_cpu_cv']:.3f} | "
                f"{cinfo['calibration_source']} |"
            )
        lines.append("")

    # 6. Charts generated
    lines.append("## 6. Generated Charts")
    lines.append("")
    if chart_paths:
        for cp in chart_paths:
            lines.append(f"- `{cp.name}`")
    else:
        lines.append("_No charts generated._")
    lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def run_pipeline(
    cfg: Dict[str, Any],
    base_dir: Path,
    raw_dir: Optional[Path] = None,
    measured_csvs: Sequence[Path] = (),
    sim_csv: Optional[Path] = None,
    sim_dir: Optional[Path] = None,
    do_run_sim: bool = False,
    use_empirical_cpu: bool = False,
    use_empirical_cv: bool = False,
    sim_param_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    out_dir: Optional[Path] = None,
    charts_dir: Optional[Path] = None,
    include_smoke: bool = False,
    exclude_flagged_stable: bool = False,
    is_synthetic: bool = False,
) -> Dict[str, Any]:
    """Execute the full Part 7 analysis and validation workflow."""
    inputs_cfg = cfg.get("inputs", {})
    outputs_cfg = cfg.get("outputs", {})

    resolved_out = out_dir or (base_dir / outputs_cfg.get("processed_dir", "../data/processed/part7-validation")).resolve()
    resolved_charts = charts_dir or (resolved_out / "charts")
    resolved_out.mkdir(parents=True, exist_ok=True)
    resolved_charts.mkdir(parents=True, exist_ok=True)

    # 1. Ingest measured runs
    measured_runs: List[Dict[str, Any]] = []
    if raw_dir is not None:
        measured_runs.extend(ingest_raw_directory(raw_dir, cfg, include_smoke=include_smoke))
    elif inputs_cfg.get("raw_root") and not measured_csvs:
        default_raw = (base_dir / inputs_cfg["raw_root"]).resolve()
        measured_runs.extend(ingest_raw_directory(default_raw, cfg, include_smoke=include_smoke))

    csv_list = list(measured_csvs) or [
        (base_dir / p).resolve() for p in inputs_cfg.get("measured_summary_csvs", [])
    ]
    for cp in csv_list:
        measured_runs.extend(ingest_summary_csv(cp, cfg))

    if not measured_runs:
        if sim_csv is None and not inputs_cfg.get("simulation_summary_csv"):
            raise ValueError(
                "No measured runs found. Provide --raw-dir pointing to Part 4 raw outputs, "
                "--measured-csv pointing to loadgen/summarize.py CSV(s), or --sim-csv for simulation-only analysis."
            )
        resolved_sim_csv = sim_csv or (base_dir / inputs_cfg["simulation_summary_csv"]).resolve()
        if not resolved_sim_csv.exists():
            raise FileNotFoundError(f"Simulation CSV not found: {resolved_sim_csv}")
        confidence = float(cfg.get("confidence", 0.95))
        sim_runs = load_simulation_csv(resolved_sim_csv, cfg)
        if not sim_runs:
            raise ValueError(f"No simulation rows found in {resolved_sim_csv}")
        for r in sim_runs:
            r["usable_for_validation"] = (r["regime"] == "stable")
            r["has_severe_flag"] = False
            r["quality_flags"] = "finite_transient_overload" if r["regime"] != "stable" else ""
            r["lag_p99"] = math.nan
        sim_agg = aggregate_runs(sim_runs, confidence=confidence)
        write_csv(resolved_out / "runs_simulated.csv", sim_runs)
        write_csv(resolved_out / "aggregate_simulated.csv", sim_agg)
        chart_paths = generate_all_charts(
            measured_agg=sim_agg,
            comparison_rows=[],
            verdicts={},
            cfg=cfg,
            charts_dir=resolved_charts,
            is_synthetic=is_synthetic,
        )
        summary_payload = {
            "experiment_name": cfg.get("experiment_name", "unnamed"),
            "mode": "simulation_only_unvalidated",
            "is_synthetic_demo": is_synthetic,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "confidence": confidence,
            "measured_runs_count": 0,
            "simulated_runs_count": len(sim_runs),
            "comparison_points_count": 0,
            "verdicts": {},
            "charts": [str(p) for p in chart_paths],
        }
        (resolved_out / "validation_summary.json").write_text(
            json.dumps(summary_payload, indent=2) + "\n", encoding="utf-8"
        )
        write_markdown_summary(
            out_path=resolved_out / "validation_summary.md",
            cfg=cfg,
            measured_runs=[],
            measured_agg=sim_agg,
            sim_runs=sim_runs,
            comparison_rows=[],
            verdicts={},
            calibration={},
            chart_paths=chart_paths,
            is_synthetic=is_synthetic,
        )
        return summary_payload

    confidence = float(cfg.get("confidence", 0.95))
    measured_agg = aggregate_runs(
        measured_runs,
        confidence=confidence,
        exclude_flagged_stable=exclude_flagged_stable,
    )
    calibration = extract_calibration_estimates(measured_runs)

    # Persist measured per-run & aggregated CSVs
    write_csv(resolved_out / "runs_measured.csv", measured_runs)
    write_csv(resolved_out / "aggregate_measured.csv", measured_agg)

    # Always export matched Part 5 simulation config JSON for exact CRN reproducibility
    sim_entries = build_matched_sim_configs(
        measured_runs,
        cfg,
        calibration=calibration,
        use_empirical_cpu=use_empirical_cpu,
        use_empirical_cv=use_empirical_cv,
        mechanism_param_overrides=sim_param_overrides,
    )
    matched_sim_cfg_path = write_sim_config(resolved_out / "matched_sim_config.json", sim_entries)

    # 2. Load or execute Part 5 simulation
    sim_runs: List[Dict[str, Any]] = []
    resolved_sim_csv: Optional[Path] = sim_csv
    if do_run_sim:
        sdir = sim_dir or (base_dir / inputs_cfg.get("simulation_dir", "../simulation")).resolve()
        resolved_sim_csv = run_part5_simulation(
            matched_sim_cfg_path,
            resolved_out / "sim_matched_summary.csv",
            simulation_dir=sdir,
        )
    elif resolved_sim_csv is None and inputs_cfg.get("simulation_summary_csv"):
        resolved_sim_csv = (base_dir / inputs_cfg["simulation_summary_csv"]).resolve()

    if resolved_sim_csv is not None and resolved_sim_csv.exists():
        sim_runs = load_simulation_csv(
            resolved_sim_csv,
            cfg,
            mechanism_param_overrides=sim_param_overrides,
        )
        write_csv(resolved_out / "runs_simulated.csv", sim_runs)
        sim_agg = aggregate_runs(sim_runs, confidence=confidence, metrics=[
            "lat_mean", "lat_p50", "lat_p90", "lat_p99", "lat_max",
            "throughput_rps", "cpu_service", "fail_rate_pct",
        ])
        write_csv(resolved_out / "aggregate_simulated.csv", sim_agg)

    # 3. Validate Simulation vs Real Measurements
    comparison_rows: List[Dict[str, Any]] = []
    verdicts: Dict[str, Dict[str, Any]] = {}
    if sim_runs:
        comparison_rows = compare_sim_vs_measured(
            measured_runs,
            sim_runs,
            cfg,
            exclude_flagged_stable=exclude_flagged_stable,
        )
        verdicts = evaluate_mechanism_verdicts(comparison_rows, cfg)
        write_csv(resolved_out / "validation_comparison.csv", comparison_rows)

    # 4. Generate Charts
    chart_paths = generate_all_charts(
        measured_agg=measured_agg,
        comparison_rows=comparison_rows,
        verdicts=verdicts,
        cfg=cfg,
        charts_dir=resolved_charts,
        is_synthetic=is_synthetic,
    )

    # 5. Export JSON & Markdown summaries
    summary_payload = {
        "experiment_name": cfg.get("experiment_name", "unnamed"),
        "is_synthetic_demo": is_synthetic,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "confidence": confidence,
        "measured_runs_count": len(measured_runs),
        "simulated_runs_count": len(sim_runs),
        "comparison_points_count": len(comparison_rows),
        "matched_sim_config": str(matched_sim_cfg_path),
        "calibration": {f"{k[0]}_cpu{k[1]:g}_io{k[2]:g}": v for k, v in calibration.items()},
        "verdicts": verdicts,
        "charts": [str(p) for p in chart_paths],
    }
    (resolved_out / "validation_summary.json").write_text(
        json.dumps(summary_payload, indent=2) + "\n", encoding="utf-8"
    )
    write_markdown_summary(
        out_path=resolved_out / "validation_summary.md",
        cfg=cfg,
        measured_runs=measured_runs,
        measured_agg=measured_agg,
        sim_runs=sim_runs,
        comparison_rows=comparison_rows,
        verdicts=verdicts,
        calibration=calibration,
        chart_paths=chart_paths,
        is_synthetic=is_synthetic,
    )
    return summary_payload


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Part 7 Validation & Analysis pipeline (CI, Sim vs Measured, 3-Mechanism Charts)."
    )
    p.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parent / "configs" / "analysis.json",
        help="Path to parameterized analysis JSON config",
    )
    p.add_argument("--raw-dir", type=Path, default=None, help="Directory with Part 4 raw runs (*_meta.json)")
    p.add_argument(
        "--measured-csv",
        type=Path,
        action="append",
        default=[],
        help="Pre-summarized CSV(s) from loadgen/summarize.py (repeatable)",
    )
    p.add_argument("--sim-csv", type=Path, default=None, help="Part 5 simulation summary CSV")
    p.add_argument("--sim-dir", type=Path, default=None, help="Directory containing Part 5 simulation/run_sim.py")
    p.add_argument("--run-sim", action="store_true", help="Automatically invoke Part 5 run_sim.py with matched seeds")
    p.add_argument("--use-empirical-cpu", action="store_true", help="Use observed response-body cpu_ms mean for matched sim config")
    p.add_argument("--use-empirical-cv", action="store_true", help="Use gamma CPU distribution if observed CV differs from 1.0")
    p.add_argument("--sim-overrides", type=Path, default=None, help="Optional JSON file with per-mechanism calibrated Part 5 parameters (e.g., overhead_pre_s, overhead_post_s, io_timer_bias_s)")
    p.add_argument("--out-dir", type=Path, default=None, help="Output directory for processed tables and report")
    p.add_argument("--charts-dir", type=Path, default=None, help="Output directory for charts (default: <out-dir>/charts)")
    p.add_argument("--confidence", type=float, default=None, help="Override confidence level (e.g., 0.95)")
    p.add_argument("--include-smoke", action="store_true", help="Include folders named 'smoke' when scanning --raw-dir")
    p.add_argument(
        "--exclude-flagged-stable",
        action="store_true",
        help="Exclude stable runs with severe screening flags from steady-state aggregation and validation (still retained in runs_measured.csv)",
    )
    return p


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if args.confidence is not None:
        cfg["confidence"] = args.confidence

    sim_overrides = (
        json.loads(args.sim_overrides.read_text(encoding="utf-8"))
        if args.sim_overrides is not None
        else None
    )

    payload = run_pipeline(
        cfg=cfg,
        base_dir=args.config.resolve().parent,
        raw_dir=args.raw_dir,
        measured_csvs=args.measured_csv,
        sim_csv=args.sim_csv,
        sim_dir=args.sim_dir,
        do_run_sim=args.run_sim,
        use_empirical_cpu=args.use_empirical_cpu,
        use_empirical_cv=args.use_empirical_cv,
        sim_param_overrides=sim_overrides,
        out_dir=args.out_dir,
        charts_dir=args.charts_dir,
        include_smoke=args.include_smoke,
        exclude_flagged_stable=args.exclude_flagged_stable,
    )
    print(f"[Part 7] Ingested {payload['measured_runs_count']} measured runs, "
          f"{payload['simulated_runs_count']} simulated runs, "
          f"{payload['comparison_points_count']} matched points.")
    for mech, v in payload["verdicts"].items():
        print(f"  - {mech}: {v['verdict']} "
              f"(stable passed {v['stable_points_passed']}/{v['stable_points_evaluated']}, "
              f"sim_conclusions={'ALLOWED' if v['allow_simulation_conclusions'] else 'BLOCKED'})")
    print(f"[Part 7] Generated {len(payload['charts'])} chart files -> {args.out_dir or 'config out_dir'}")


if __name__ == "__main__":
    main()
