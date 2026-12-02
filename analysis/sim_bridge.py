"""Bridge between Part 7 analysis and Part 5 BkiTevSim simulation (simulation/run_sim.py).

Capabilities:
  1. Generate a matched Part 5 --config JSON from measured runs using exact
     per-run arrival seeds (Common Random Numbers) and measured/calibrated parameters.
  2. Optionally invoke Part 5 simulation/run_sim.py as a subprocess.
  3. Load and normalize Part 5 summary CSV outputs (--config or --sweep mode)
     into the same schema used by validate.py.
"""

from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from .ingest import (
        _to_float,
        _to_int,
        parse_workload_from_tag,
        resolve_mechanism,
        workload_label,
    )
except ImportError:
    from ingest import (
        _to_float,
        _to_int,
        parse_workload_from_tag,
        resolve_mechanism,
        workload_label,
    )


def build_matched_sim_configs(
    measured_runs: Sequence[Dict[str, Any]],
    cfg: Dict[str, Any],
    calibration: Optional[Dict[Tuple[str, float, float], Dict[str, Any]]] = None,
    use_empirical_cpu: bool = False,
    use_empirical_cv: bool = False,
    mechanism_param_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Build exact Part 5 run_sim.py --config entries matched 1-to-1 to measured runs.

    Every simulated run receives the exact arrival_seed recorded in the matching
    real run's metadata (Common Random Numbers), preserving paired comparisons
    even when loadgen/sweep.py ran with shuffle=true.
    """
    wdefaults = cfg.get("workload_defaults", {})
    mechs_cfg = cfg.get("mechanisms", {})
    service_seed_offset = int(wdefaults.get("service_seed_offset", 100000))
    overrides = mechanism_param_overrides or {}

    sim_entries: List[Dict[str, Any]] = []
    for r in measured_runs:
        mech = str(r["mechanism"])
        if mech not in mechs_cfg:
            continue
        m_info = mechs_cfg[mech]
        m_ov = overrides.get(mech, {})

        cpu_ms_req = float(r["cpu_ms"])
        io_ms_req = float(r["io_ms"])
        cal_key = (mech, cpu_ms_req, io_ms_req)
        cal_info = (calibration or {}).get(cal_key, {})

        if "cpu_mean_s" in m_ov:
            cpu_mean_s = float(m_ov["cpu_mean_s"])
        elif use_empirical_cpu and cal_info.get("empirical_cpu_mean_ms"):
            cpu_mean_s = float(cal_info["empirical_cpu_mean_ms"]) / 1000.0
        else:
            cpu_mean_s = cpu_ms_req / 1000.0

        cpu_cv = float(m_ov.get("cpu_cv", cal_info.get("empirical_cpu_cv", 1.0)))
        cpu_dist = str(
            m_ov.get(
                "cpu_dist",
                "gamma" if (use_empirical_cv and abs(cpu_cv - 1.0) > 0.05) else "exponential",
            )
        )

        arrival_seed = int(r["seed"]) if r.get("seed") else int(wdefaults.get("base_seed", 1000))
        timeout_s = _to_float(r.get("timeout_s"))
        timeout_val: Optional[float] = timeout_s if (math.isfinite(timeout_s) and timeout_s > 0) else None

        wl = workload_label(cpu_ms_req, io_ms_req)
        model_label = f"{mech}_{wl}"
        rep = int(r.get("rep") or 0)
        rate = float(r["rate"])
        run_tag = (
            f"{model_label}_r{rate:g}_rep{rep}"
            if rep > 0
            else f"{model_label}_r{rate:g}_s{arrival_seed}"
        )

        entry: Dict[str, Any] = {
            "mechanism": mech,
            "model_label": model_label,
            "run_tag": run_tag,
            "rate": rate,
            "cpu_mean_s": cpu_mean_s,
            "io_mean_s": io_ms_req / 1000.0,
            "servers_c": int(m_ov.get("servers_c", m_info.get("servers_c", 1))),
            "system_capacity_k": m_ov.get("system_capacity_k", None),
            "warmup_s": float(r.get("warmup_s", wdefaults.get("warmup_s", 3.0))),
            "duration_s": float(r.get("duration_s", wdefaults.get("duration_s", 15.0))),
            "timeout_s": timeout_val,
            "arrival_dist": str(m_ov.get("arrival_dist", "poisson")),
            "cpu_dist": cpu_dist,
            "cpu_cv": cpu_cv,
            "io_dist": str(m_ov.get("io_dist", "deterministic")),
            "post_io_returns_to_cpu": bool(
                m_ov.get("post_io_returns_to_cpu", m_info.get("post_io_returns_to_cpu", False))
            ),
            "overhead_pre_s": float(m_ov.get("overhead_pre_s", m_info.get("overhead_pre_s", 0.0))),
            "overhead_post_s": float(m_ov.get("overhead_post_s", m_info.get("overhead_post_s", 0.0))),
            "io_timer_bias_s": float(m_ov.get("io_timer_bias_s", m_info.get("io_timer_bias_s", 0.0))),
            "arrival_seed": arrival_seed,
            "service_seed": arrival_seed + service_seed_offset,
            "drain": True,
        }
        sim_entries.append(entry)

    return sim_entries


def write_sim_config(path: Path, entries: Sequence[Dict[str, Any]]) -> Path:
    """Persist matched simulation config JSON for Part 5 run_sim.py --config."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(list(entries), indent=2) + "\n", encoding="utf-8")
    return path


def run_part5_simulation(
    sim_config_path: Path,
    out_csv_path: Path,
    simulation_dir: Path,
    python_executable: str = sys.executable,
    save_requests_dir: Optional[Path] = None,
) -> Path:
    """Invoke Part 5 simulation/run_sim.py --config to generate simulation summary CSV."""
    run_sim_py = simulation_dir / "run_sim.py"
    if not run_sim_py.exists():
        raise FileNotFoundError(
            f"Part 5 simulator script not found at {run_sim_py}. "
            "Merge/checkout the simulation branch or pass --sim-dir / --sim-csv."
        )

    cmd = [
        python_executable,
        str(run_sim_py),
        "--config",
        str(sim_config_path),
        "--csv",
        str(out_csv_path),
    ]
    if save_requests_dir is not None:
        cmd += ["--save-requests", str(save_requests_dir)]

    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Part 5 simulation failed (exit {proc.returncode}) while running: {' '.join(cmd)}"
        )
    return out_csv_path


def load_simulation_csv(
    csv_path: Path,
    cfg: Dict[str, Any],
    mechanism_param_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Load Part 5 simulation summary CSV and normalize columns for validation.

    If a mechanism specifies a non-CPU fixed round-trip delay (fixed_delay_s,
    measured independently at low load), it is added in series to simulated
    response-time statistics without altering CPU utilization or queueing.
    """
    mechs_cfg = cfg.get("mechanisms", {})
    wdefaults = cfg.get("workload_defaults", {})
    overrides = mechanism_param_overrides or {}
    rows: List[Dict[str, Any]] = []

    with csv_path.open("r", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            tag = str(r.get("run", "")).strip()
            mech = resolve_mechanism(
                [str(r.get("mechanism", "")), str(r.get("model_label", "")), tag],
                mechs_cfg,
            )
            tag_cpu, tag_io, rep = parse_workload_from_tag(
                tag,
                default_cpu_ms=float(wdefaults.get("cpu_mean_ms", 10.0)),
                default_io_ms=0.0,
            )
            cpu_ms = _to_float(r.get("cpu_ms"), tag_cpu)
            io_ms = _to_float(r.get("io_ms"), tag_io)
            rate = _to_float(r.get("rate"))

            raw_c = str(r.get("servers_c", "")).strip().lower()
            if raw_c in ("", "inf", "none"):
                servers_c = int(mechs_cfg.get(mech, {}).get("servers_c", 1))
            else:
                servers_c = _to_int(raw_c, int(mechs_cfg.get(mech, {}).get("servers_c", 1)))

            sent = _to_int(r.get("sent"))
            ok = _to_int(r.get("ok"))
            failed = _to_int(r.get("failed"))
            nominal_rho = (rate * (cpu_ms / 1000.0) / servers_c) if (servers_c > 0 and cpu_ms > 0) else 0.0
            regime = "finite_transient_overload" if nominal_rho >= 1.0 else "stable"

            m_ov = overrides.get(mech, {})
            m_info = mechs_cfg.get(mech, {})
            fixed_delay_s = float(m_ov.get("fixed_delay_s", m_info.get("fixed_delay_s", 0.0)))

            def _shift_lat(val: float) -> float:
                return (val + fixed_delay_s) if math.isfinite(val) else val

            rows.append({
                "source_type": "simulation",
                "source_path": str(csv_path),
                "run": tag,
                "engine": str(r.get("engine", "coroutine")),
                "mechanism": mech,
                "workload": workload_label(cpu_ms, io_ms),
                "cpu_ms": cpu_ms,
                "io_ms": io_ms,
                "servers_c": servers_c,
                "rate": rate,
                "rep": rep if rep is not None else 0,
                "seed": _to_int(r.get("seed")),
                "nominal_rho": nominal_rho,
                "regime": regime,
                "sent": sent,
                "ok": ok,
                "failed": failed,
                "timeouts": _to_int(r.get("timeouts"), 0),
                "dropped": _to_int(r.get("dropped"), 0),
                "fail_rate_pct": (100.0 * failed / sent) if sent > 0 else math.nan,
                "throughput_rps": _to_float(r.get("throughput_rps")),
                "lat_mean": _shift_lat(_to_float(r.get("lat_mean"))),
                "lat_p50": _shift_lat(_to_float(r.get("lat_p50"))),
                "lat_p90": _shift_lat(_to_float(r.get("lat_p90"))),
                "lat_p99": _shift_lat(_to_float(r.get("lat_p99"))),
                "lat_max": _shift_lat(_to_float(r.get("lat_max"))),
                "fixed_delay_s": fixed_delay_s,
                "mean_Wq_cpu1": _to_float(r.get("mean_Wq_cpu1")),
                "mean_Wq_post_io": _to_float(r.get("mean_Wq_post_io")),
                "mean_Lq": _to_float(r.get("mean_Lq")),
                "rho_sim": _to_float(r.get("rho")),
                "cpu_service": _to_float(r.get("cpu_service")),
                "max_active_io": _to_int(r.get("max_active_io"), 0),
            })
    return rows
