"""Quantitative validation comparing Part 5 DES simulation vs real measurements.

Implements:
  - Per-(mechanism, workload, rate) metric comparison:
      * Measured mean & (1 - alpha) Student-t CI
      * Simulated mean & (1 - alpha) Student-t CI
      * Absolute error: Delta = Y_sim - Y_meas
      * Relative error: eps_rel = |Y_sim - Y_meas| / |Y_meas| * 100%
      * CI overlap check
      * Difference CI on (Y_sim - Y_meas): paired-t when arrival seeds match
        (Common Random Numbers), otherwise Welch-Satterthwaite two-sample t-CI
  - Per-mechanism validation verdict (VALIDATED / PARTIAL / NOT_VALIDATED /
    INSUFFICIENT_DATA) strictly over stable operating points (nominal rho < 1),
    enforcing the project rule: if a mechanism cannot be validated, do NOT use
    the simulation to draw conclusions about it and state the limitation clearly.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from .ingest import _to_float, workload_label
    from .stats_utils import (
        DiffCIResult,
        intervals_overlap,
        mean_ci,
        paired_diff_ci,
        relative_error_pct,
        welch_diff_ci,
    )
except ImportError:
    from ingest import _to_float, workload_label
    from stats_utils import (
        DiffCIResult,
        intervals_overlap,
        mean_ci,
        paired_diff_ci,
        relative_error_pct,
        welch_diff_ci,
    )


VALIDATION_METRICS = [
    ("lat_mean", "max_lat_mean_rel_err_pct", True),
    ("throughput_rps", "max_throughput_rel_err_pct", True),
    ("cpu_service", "max_cpu_rel_err_pct", True),
    ("lat_p50", "max_lat_mean_rel_err_pct", False),
    ("lat_p90", "max_lat_mean_rel_err_pct", False),
    ("lat_p99", "max_lat_mean_rel_err_pct", False),
    ("fail_rate_pct", None, False),
]


def _compute_diff_ci(
    sim_group: Sequence[Dict[str, Any]],
    meas_group: Sequence[Dict[str, Any]],
    metric: str,
    confidence: float,
    use_paired_if_matched: bool,
) -> DiffCIResult:
    """Compute paired-t CI if arrival seeds align cleanly, else Welch two-sample t-CI."""
    if use_paired_if_matched:
        sim_by_seed = {
            int(r["seed"]): _to_float(r.get(metric))
            for r in sim_group
            if r.get("seed") not in (None, "", 0)
        }
        meas_by_seed = {
            int(r["seed"]): _to_float(r.get(metric))
            for r in meas_group
            if r.get("seed") not in (None, "", 0)
        }
        common_seeds = sorted(set(sim_by_seed) & set(meas_by_seed))
        if len(common_seeds) >= 2 and len(common_seeds) == len(meas_group) == len(sim_group):
            sv = [sim_by_seed[s] for s in common_seeds]
            mv = [meas_by_seed[s] for s in common_seeds]
            return paired_diff_ci(sv, mv, confidence=confidence)

    return welch_diff_ci(
        [_to_float(r.get(metric)) for r in sim_group],
        [_to_float(r.get(metric)) for r in meas_group],
        confidence=confidence,
    )


def compare_sim_vs_measured(
    measured_runs: Sequence[Dict[str, Any]],
    sim_runs: Sequence[Dict[str, Any]],
    cfg: Dict[str, Any],
    exclude_flagged_stable: bool = False,
) -> List[Dict[str, Any]]:
    """Build detailed per-(mechanism, workload, rate) validation comparison table.

    When exclude_flagged_stable=True, flagged stable measured runs (and their
    seed-matched simulated counterparts) are excluded from steady-state comparison.
    """
    confidence = float(cfg.get("confidence", 0.95))
    vc = cfg.get("validation_criteria", {})
    use_paired = bool(vc.get("use_paired_ci_when_seeds_match", True))

    meas_groups: Dict[Tuple[str, float, float, float], List[Dict[str, Any]]] = defaultdict(list)
    sim_groups: Dict[Tuple[str, float, float, float], List[Dict[str, Any]]] = defaultdict(list)
    excluded_seeds: set = set()

    for r in measured_runs:
        key = (str(r["mechanism"]), float(r["cpu_ms"]), float(r["io_ms"]), float(r["rate"]))
        if (
            exclude_flagged_stable
            and str(r.get("regime")) == "stable"
            and not r.get("usable_for_validation", True)
        ):
            if r.get("seed") is not None:
                excluded_seeds.add((key, int(r["seed"])))
            continue
        meas_groups[key].append(r)
    for r in sim_runs:
        key = (str(r["mechanism"]), float(r["cpu_ms"]), float(r["io_ms"]), float(r["rate"]))
        if exclude_flagged_stable and r.get("seed") is not None and (key, int(r["seed"])) in excluded_seeds:
            continue
        sim_groups[key].append(r)

    all_keys = sorted(set(meas_groups) & set(sim_groups))
    rows: List[Dict[str, Any]] = []

    for key in all_keys:
        mech, cpu_ms, io_ms, rate = key
        mg = meas_groups[key]
        sg = sim_groups[key]
        servers_c = int(mg[0]["servers_c"])
        nominal_rho = float(mg[0]["nominal_rho"])
        regime = str(mg[0]["regime"])
        usable_runs = sum(1 for r in mg if r.get("usable_for_validation"))
        flagged_runs = sum(1 for r in mg if r.get("has_severe_flag"))

        row: Dict[str, Any] = {
            "mechanism": mech,
            "workload": workload_label(cpu_ms, io_ms),
            "cpu_ms": cpu_ms,
            "io_ms": io_ms,
            "servers_c": servers_c,
            "rate": rate,
            "nominal_rho": nominal_rho,
            "regime": regime,
            "n_meas": len(mg),
            "n_sim": len(sg),
            "meas_usable_runs": usable_runs,
            "meas_severe_flagged_runs": flagged_runs,
            "confidence": confidence,
        }

        primary_checks: List[bool] = []
        primary_stat_checks: List[bool] = []

        for metric, tol_key, is_primary in VALIDATION_METRICS:
            m_ci = mean_ci([_to_float(r.get(metric)) for r in mg], confidence=confidence)
            s_ci = mean_ci([_to_float(r.get(metric)) for r in sg], confidence=confidence)
            diff_ci = _compute_diff_ci(sg, mg, metric, confidence, use_paired)

            abs_err = (s_ci.mean - m_ci.mean) if (math.isfinite(s_ci.mean) and math.isfinite(m_ci.mean)) else math.nan
            signed_rel, abs_rel = relative_error_pct(s_ci.mean, m_ci.mean)
            overlap = intervals_overlap(m_ci.ci_low, m_ci.ci_high, s_ci.ci_low, s_ci.ci_high)

            row[f"{metric}_meas_mean"] = m_ci.mean
            row[f"{metric}_meas_ci_hw"] = m_ci.ci_halfwidth
            row[f"{metric}_sim_mean"] = s_ci.mean
            row[f"{metric}_sim_ci_hw"] = s_ci.ci_halfwidth
            row[f"{metric}_diff"] = abs_err
            row[f"{metric}_rel_err_signed_pct"] = signed_rel
            row[f"{metric}_rel_err_pct"] = abs_rel
            row[f"{metric}_ci_overlap"] = overlap
            row[f"{metric}_diff_method"] = diff_ci.method
            row[f"{metric}_diff_ci_hw"] = diff_ci.ci_halfwidth
            row[f"{metric}_diff_zero_in_ci"] = diff_ci.zero_in_ci
            row[f"{metric}_diff_p_value"] = diff_ci.p_value

            if tol_key is not None:
                tol = float(vc.get(tol_key, 15.0))
                within_tol = bool(math.isfinite(abs_rel) and abs_rel <= tol)
                row[f"{metric}_within_tol"] = within_tol
                if is_primary:
                    # Only enforce CPU tolerance if CPU was actually measured in the real run
                    if metric == "cpu_service" and not math.isfinite(m_ci.mean):
                        row[f"{metric}_within_tol"] = None
                    else:
                        primary_checks.append(within_tol)
                        if diff_ci.zero_in_ci is not None:
                            primary_stat_checks.append(bool(diff_ci.zero_in_ci))

        row["point_primary_pass"] = bool(primary_checks) and all(primary_checks)
        row["point_all_diff_zero_in_ci"] = (
            all(primary_stat_checks) if primary_stat_checks else None
        )
        rows.append(row)

    return rows


def evaluate_mechanism_verdicts(
    comparison_rows: Sequence[Dict[str, Any]],
    cfg: Dict[str, Any],
) -> Dict[str, Dict[str, Any]]:
    """Compute per-mechanism validation verdicts strictly over stable (rho < 1) points.

    Enforces the validation rule (report Section 12):
      If a mechanism cannot be validated, do NOT use the simulation to draw
      conclusions about it; record explicit limitations instead.
    """
    vc = cfg.get("validation_criteria", {})
    mechs_cfg = cfg.get("mechanisms", {})
    min_pts = int(vc.get("min_stable_points_required", 2))
    val_thresh = float(vc.get("min_pass_fraction_for_validated", 0.75))
    part_thresh = float(vc.get("min_pass_fraction_for_partial", 0.50))

    by_mech: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in comparison_rows:
        by_mech[str(row["mechanism"])].append(row)

    verdicts: Dict[str, Dict[str, Any]] = {}
    mech_order = list(mechs_cfg.keys()) + [m for m in sorted(by_mech) if m not in mechs_cfg]

    for mech in mech_order:
        rows = by_mech.get(mech, [])
        stable = [r for r in rows if r["regime"] == "stable"]
        overload = [r for r in rows if r["regime"] != "stable"]
        usable_stable = [r for r in stable if r.get("meas_severe_flagged_runs", 0) == 0]

        def _agg_err(subset: Sequence[Dict[str, Any]], col: str) -> Tuple[Optional[float], Optional[float]]:
            vals = [_to_float(r.get(col)) for r in subset]
            vals = [v for v in vals if math.isfinite(v)]
            if not vals:
                return None, None
            return sum(vals) / len(vals), max(vals)

        lat_mean_avg, lat_mean_max = _agg_err(stable, "lat_mean_rel_err_pct")
        p99_avg, p99_max = _agg_err(stable, "lat_p99_rel_err_pct")
        x_avg, x_max = _agg_err(stable, "throughput_rps_rel_err_pct")
        cpu_avg, cpu_max = _agg_err(stable, "cpu_service_rel_err_pct")

        passed_pts = [r for r in stable if r.get("point_primary_pass")]
        pass_frac = (len(passed_pts) / len(stable)) if stable else 0.0

        stat_pts = [r for r in stable if r.get("lat_mean_diff_zero_in_ci") is not None]
        lat_stat_pass_frac = (
            sum(1 for r in stat_pts if r.get("lat_mean_diff_zero_in_ci")) / len(stat_pts)
            if stat_pts
            else None
        )

        limitations: List[str] = []
        if len(stable) < min_pts:
            verdict = "INSUFFICIENT_DATA"
            can_use_sim = False
            limitations.append(
                f"Only {len(stable)} matched stable operating point(s) available (minimum required: {min_pts})."
            )
        elif pass_frac >= val_thresh:
            verdict = "VALIDATED"
            can_use_sim = True
        elif pass_frac >= part_thresh:
            verdict = "PARTIAL"
            can_use_sim = False
            limitations.append(
                f"Only {len(passed_pts)}/{len(stable)} stable points ({pass_frac*100:.1f}%) met engineering "
                f"validation tolerances; restrict simulation commentary strictly to validated points."
            )
        else:
            verdict = "NOT_VALIDATED"
            can_use_sim = False
            limitations.append(
                f"Only {len(passed_pts)}/{len(stable)} stable points ({pass_frac*100:.1f}%) met engineering "
                f"validation tolerances. Per project rules, do NOT use simulation results to draw conclusions "
                f"for {mech}; rely on real measurements and report model mismatch causes."
            )

        if stable and len(usable_stable) < len(stable):
            limitations.append(
                f"{len(stable) - len(usable_stable)}/{len(stable)} stable operating point(s) contain runs "
                "with severe quality flags (e.g., send lag or CV distortion); inspect run-level flags."
            )
        if overload:
            limitations.append(
                f"{len(overload)} overload point(s) (nominal rho >= 1) describe finite-horizon transient "
                "episodes only and are excluded from steady-state validation."
            )
        if lat_mean_max is not None and lat_mean_max > float(vc.get("max_lat_mean_rel_err_pct", 15.0)):
            worst = max(
                (r for r in stable if math.isfinite(_to_float(r.get("lat_mean_rel_err_pct")))),
                key=lambda r: _to_float(r.get("lat_mean_rel_err_pct"), -1.0),
            )
            limitations.append(
                f"Largest stable latency mismatch: {lat_mean_max:.1f}% at "
                f"{worst['workload']}, lambda={worst['rate']:g} req/s "
                f"(meas={worst['lat_mean_meas_mean']*1000:.2f} ms vs sim={worst['lat_mean_sim_mean']*1000:.2f} ms)."
            )

        verdicts[mech] = {
            "mechanism": mech,
            "label": mechs_cfg.get(mech, {}).get("label", mech),
            "verdict": verdict,
            "allow_simulation_conclusions": can_use_sim,
            "stable_points_evaluated": len(stable),
            "stable_points_passed": len(passed_pts),
            "stable_pass_fraction": pass_frac,
            "stable_points_without_severe_flags": len(usable_stable),
            "overload_points_observed": len(overload),
            "lat_mean_rel_err_avg_pct": lat_mean_avg,
            "lat_mean_rel_err_max_pct": lat_mean_max,
            "lat_p99_rel_err_avg_pct": p99_avg,
            "lat_p99_rel_err_max_pct": p99_max,
            "throughput_rel_err_avg_pct": x_avg,
            "throughput_rel_err_max_pct": x_max,
            "cpu_rel_err_avg_pct": cpu_avg,
            "cpu_rel_err_max_pct": cpu_max,
            "lat_mean_diff_ci_zero_fraction": lat_stat_pass_frac,
            "limitations": limitations,
        }

    return verdicts
