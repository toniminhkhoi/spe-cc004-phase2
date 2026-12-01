"""Ingestion, quality screening, and replication aggregation for Part 7.

Reads either:
  1. Raw Part 4 load generator outputs (*_meta.json, *_requests.csv, *_cpu.csv)
     under data/raw/, OR
  2. Pre-summarized CSV files produced by loadgen/summarize.py.

Never silently drops failed or quality-flagged runs: every run is preserved in
the per-run table with explicit quality flags and regime labels so the analyst
can make transparent decisions (per docs/design/service-spec.md).
"""

from __future__ import annotations

import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import parse_qs, urlsplit

try:
    from .stats_utils import mean_ci, mean_cv, nearest_rank, sample_mean_std
except ImportError:
    from stats_utils import mean_ci, mean_cv, nearest_rank, sample_mean_std


# ---------------------------------------------------------------------------
# Helpers for parsing tags, URLs, and CSV fields
# ---------------------------------------------------------------------------
def _to_float(val: Any, default: float = math.nan) -> float:
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _to_int(val: Any, default: int = 0) -> int:
    if val is None or val == "":
        return default
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def resolve_mechanism(
    hint_texts: Sequence[str],
    mechanisms_cfg: Dict[str, Dict[str, Any]],
) -> str:
    """Resolve canonical mechanism key from tag/path/metadata hints."""
    combined = " ".join(t.lower() for t in hint_texts if t)
    # Exact key or longest alias match first to avoid partial collisions
    candidates: List[Tuple[int, str, str]] = []
    for canonical, info in mechanisms_cfg.items():
        aliases = [canonical] + list(info.get("aliases", []))
        for alias in aliases:
            a = alias.lower()
            if a in combined:
                candidates.append((len(a), canonical, a))
    if candidates:
        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0][1]
    return "unknown"


def parse_workload_from_tag(
    tag: str,
    default_cpu_ms: float = 10.0,
    default_io_ms: float = 0.0,
) -> Tuple[float, float, Optional[int]]:
    """Extract (cpu_ms, io_ms, rep) from standard tags like mech1_io40_r80_rep1."""
    cpu_ms = default_cpu_ms
    io_ms = default_io_ms
    rep: Optional[int] = None

    m_cpu = re.search(r"(?:^|[_-])cpu(\d+(?:[p.]\d+)?)", tag, re.IGNORECASE)
    if m_cpu:
        cpu_ms = float(m_cpu.group(1).replace("p", "."))

    m_io = re.search(r"(?:^|[_-])io(\d+(?:[p.]\d+)?)", tag, re.IGNORECASE)
    if m_io:
        io_ms = float(m_io.group(1).replace("p", "."))

    m_rep = re.search(r"(?:^|[_-])rep(\d+)", tag, re.IGNORECASE)
    if m_rep:
        rep = int(m_rep.group(1))

    return cpu_ms, io_ms, rep


def parse_workload_from_url(url: str) -> Tuple[Optional[float], Optional[float]]:
    """Extract (cpu_ms, io_ms) from GET /work?cpu_ms=S&io_ms=D."""
    if not url:
        return None, None
    query = parse_qs(urlsplit(url).query)
    cpu_ms = _to_float(query["cpu_ms"][0], math.nan) if "cpu_ms" in query else math.nan
    io_ms = _to_float(query["io_ms"][0], math.nan) if "io_ms" in query else math.nan
    return (
        cpu_ms if math.isfinite(cpu_ms) else None,
        io_ms if math.isfinite(io_ms) else None,
    )


def _gaps(times: Sequence[float]) -> List[float]:
    s = sorted(times)
    return [b - a for a, b in zip(s, s[1:])]


def workload_label(cpu_ms: float, io_ms: float) -> str:
    """Canonical workload tag, e.g., cpu10_io40."""
    return f"cpu{cpu_ms:g}_io{io_ms:g}"


# ---------------------------------------------------------------------------
# Quality screening (service-spec.md load-dependent engineering rules)
# ---------------------------------------------------------------------------
def screen_run(
    run_row: Dict[str, Any],
    cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """Attach nominal rho, regime, quality flags, and usability indicator to a run row."""
    qcfg = cfg.get("quality_screening", {})
    mechs = cfg.get("mechanisms", {})

    mech = run_row["mechanism"]
    servers_c = int(run_row.get("servers_c") or mechs.get(mech, {}).get("servers_c", 1))
    cpu_ms = float(run_row["cpu_ms"])
    rate = float(run_row["rate"])
    lat_mean = _to_float(run_row.get("lat_mean"))
    lag_p99 = _to_float(run_row.get("lag_p99"))
    cv_sched = _to_float(run_row.get("gap_sched_cv"))
    cv_sent = _to_float(run_row.get("gap_sent_cv"))
    ok = _to_int(run_row.get("ok"))
    sent = _to_int(run_row.get("sent"))
    failed = _to_int(run_row.get("failed"))
    cpu_loadgen = _to_float(run_row.get("cpu_loadgen"))
    warmup_shift = _to_float(run_row.get("warmup_half_shift_frac"))
    offered_drift = _to_float(run_row.get("offered_rate_drift_frac"))

    cpu_s = cpu_ms / 1000.0
    nominal_rho = (rate * cpu_s / servers_c) if (servers_c > 0 and cpu_s > 0) else 0.0
    is_overload = nominal_rho >= 1.0
    regime = "finite_transient_overload" if is_overload else "stable"

    flags: List[str] = []
    severe_flags: List[str] = []

    if is_overload:
        flags.append("finite_transient_overload")

    if ok == 0 or not math.isfinite(lat_mean):
        flags.append("no_successful_requests")
        severe_flags.append("no_successful_requests")

    # 1. Arrival send-lag check (load-dependent per service-spec.md)
    lag_limit_stable = float(qcfg.get("max_lag_p99_fraction_of_cpu_stable", 0.10)) * cpu_s
    lag_limit_overload = (
        float(qcfg.get("max_lag_p99_fraction_of_lat_overload", 0.01)) * lat_mean
        if math.isfinite(lat_mean) and lat_mean > 0
        else math.nan
    )
    if math.isfinite(lag_p99):
        if not is_overload:
            if cpu_s > 0 and lag_p99 > lag_limit_stable:
                flags.append("send_lag_stable")
                severe_flags.append("send_lag_stable")
        else:
            if math.isfinite(lag_limit_overload) and lag_p99 > lag_limit_overload:
                flags.append("deep_overload_generator_lag")
                severe_flags.append("deep_overload_generator_lag")
    else:
        flags.append("missing_lag_stats")

    # 2. Inter-arrival CV distortion check
    cv_diff = abs(cv_sent - cv_sched) if (math.isfinite(cv_sent) and math.isfinite(cv_sched)) else math.nan
    max_cv_diff = float(qcfg.get("max_gap_cv_diff", 0.10))
    if math.isfinite(cv_diff):
        if cv_diff > max_cv_diff:
            flags.append("arrival_cv_distortion")
            severe_flags.append("arrival_cv_distortion")
    else:
        flags.append("missing_arrival_cv")

    # 3. Request failures below saturation
    if failed > 0:
        if not is_overload:
            flags.append("failures_below_saturation")
            severe_flags.append("failures_below_saturation")
        else:
            flags.append("overload_failures")

    # 4. Load generator CPU saturation check
    lg_cores = float(qcfg.get("loadgen_pinned_cores", 2))
    lg_cap_pct = 100.0 * lg_cores * float(qcfg.get("max_loadgen_cpu_fraction", 0.85))
    if math.isfinite(cpu_loadgen) and cpu_loadgen > lg_cap_pct:
        flags.append("loadgen_cpu_saturated")
        severe_flags.append("loadgen_cpu_saturated")

    # 5. Tail sample size diagnostic for p99 reliability
    min_ok_p99 = int(qcfg.get("min_ok_for_p99", 100))
    if 0 < ok < min_ok_p99:
        flags.append("small_tail_sample")

    # 6. Warm-up stationarity diagnostic (stable regime only)
    max_shift = float(qcfg.get("max_warmup_half_shift_fraction", 0.25))
    if not is_overload and math.isfinite(warmup_shift) and warmup_shift > max_shift:
        flags.append("possible_warmup_transient")

    # 7. Offered arrival rate realization check
    max_drift = float(qcfg.get("max_offered_rate_drift_fraction", 0.20))
    if math.isfinite(offered_drift) and offered_drift > max_drift:
        flags.append("offered_rate_drift")

    run_row["servers_c"] = servers_c
    run_row["nominal_rho"] = nominal_rho
    run_row["regime"] = regime
    run_row["fail_rate_pct"] = (100.0 * failed / sent) if sent > 0 else math.nan
    run_row["gap_cv_diff"] = cv_diff
    run_row["lag_p99_over_cpu"] = (lag_p99 / cpu_s) if (math.isfinite(lag_p99) and cpu_s > 0) else math.nan
    run_row["lag_p99_over_lat"] = (
        (lag_p99 / lat_mean) if (math.isfinite(lag_p99) and math.isfinite(lat_mean) and lat_mean > 0) else math.nan
    )
    run_row["quality_flags"] = ";".join(flags)
    run_row["has_severe_flag"] = len(severe_flags) > 0
    run_row["usable_for_validation"] = (not is_overload) and (len(severe_flags) == 0)
    return run_row


# ---------------------------------------------------------------------------
# Raw loadgen run ingestion
# ---------------------------------------------------------------------------
def ingest_raw_run(meta_path: Path, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Read one Part 4 loadgen run (<tag>_meta.json, _requests.csv, _cpu.csv)."""
    prefix = str(meta_path)[: -len("_meta.json")]
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    params = meta.get("params", {})
    tag = str(meta.get("tag") or meta_path.stem.replace("_meta", ""))

    wdefaults = cfg.get("workload_defaults", {})
    mechs = cfg.get("mechanisms", {})

    url_cpu, url_io = parse_workload_from_url(str(params.get("url", "")))
    tag_cpu, tag_io, rep = parse_workload_from_tag(
        tag,
        default_cpu_ms=float(wdefaults.get("cpu_mean_ms", 10.0)),
        default_io_ms=0.0,
    )
    cpu_ms = url_cpu if url_cpu is not None else tag_cpu
    io_ms = url_io if url_io is not None else tag_io

    mech = resolve_mechanism(
        [
            str(meta.get("mechanism", "")),
            tag,
            str(meta_path.parent),
            str(params.get("out_dir", "")),
        ],
        mechs,
    )

    rate = float(params["rate"])
    warmup = float(params["warmup"])
    duration = float(params["duration"])
    timeout = _to_float(params.get("timeout"))
    w_start, w_end = warmup, warmup + duration
    w_mid = warmup + 0.5 * duration

    req_path = Path(prefix + "_requests.csv")
    measure_rows: List[Dict[str, str]] = []
    with req_path.open("r", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r.get("phase") == "measure":
                measure_rows.append(r)

    ok_rows: List[Dict[str, str]] = []
    timeout_count = 0
    conn_error_count = 0
    http_error_count = 0
    obs_cpu_ms: List[float] = []

    for r in measure_rows:
        status_str = (r.get("status") or "").strip()
        err_str = (r.get("error") or "").strip().lower()
        is_ok = False
        if status_str:
            try:
                code = int(status_str)
                if 200 <= code < 300:
                    is_ok = True
                else:
                    http_error_count += 1
            except ValueError:
                conn_error_count += 1
        else:
            if "timeout" in err_str:
                timeout_count += 1
            else:
                conn_error_count += 1

        if is_ok:
            ok_rows.append(r)
            body_str = (r.get("body") or "").strip()
            if body_str.startswith("{"):
                try:
                    body = json.loads(body_str)
                    if "cpu_ms" in body:
                        v = float(body["cpu_ms"])
                        if math.isfinite(v) and v >= 0.0:
                            obs_cpu_ms.append(v)
                except (json.JSONDecodeError, TypeError, ValueError):
                    pass

    lats = sorted(float(r["latency_s"]) for r in ok_rows)
    done_in_window = sum(1 for r in ok_rows if w_start <= float(r["done_s"]) < w_end)

    # First-half vs second-half warm-up stationarity diagnostic
    lat_h1 = [float(r["latency_s"]) for r in ok_rows if w_start <= float(r["scheduled_s"]) < w_mid]
    lat_h2 = [float(r["latency_s"]) for r in ok_rows if w_mid <= float(r["scheduled_s"]) < w_end]
    m_h1 = (sum(lat_h1) / len(lat_h1)) if lat_h1 else math.nan
    m_h2 = (sum(lat_h2) / len(lat_h2)) if lat_h2 else math.nan
    if math.isfinite(m_h1) and math.isfinite(m_h2) and (m_h1 + m_h2) > 0:
        warmup_shift = abs(m_h2 - m_h1) / (0.5 * (m_h1 + m_h2))
    else:
        warmup_shift = math.nan

    sched_times = [float(r["scheduled_s"]) for r in measure_rows]
    sent_times = [float(r["sent_s"]) for r in measure_rows]
    sched_mean, sched_cv = mean_cv(_gaps(sched_times))
    sent_mean, sent_cv = mean_cv(_gaps(sent_times))
    lags = sorted(float(r["sent_s"]) - float(r["scheduled_s"]) for r in measure_rows)

    offered_rate = (len(measure_rows) / duration) if duration > 0 else math.nan
    offered_drift = abs(offered_rate - rate) / rate if (math.isfinite(offered_rate) and rate > 0) else math.nan

    obs_cpu_mean, obs_cpu_cv = mean_cv(obs_cpu_ms) if len(obs_cpu_ms) >= 2 else (
        (obs_cpu_ms[0] if obs_cpu_ms else math.nan),
        math.nan,
    )

    # CPU samples inside measurement window
    cpu_service = math.nan
    cpu_loadgen = math.nan
    cpu_system = math.nan
    rss_mb_service = math.nan
    num_threads_service = math.nan

    cpu_path = Path(prefix + "_cpu.csv")
    if cpu_path.exists():
        per_target_cpu: Dict[str, List[float]] = defaultdict(list)
        per_target_rss: Dict[str, List[float]] = defaultdict(list)
        per_target_thr: Dict[str, List[float]] = defaultdict(list)
        with cpu_path.open("r", newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                t_s = _to_float(r.get("t_s"))
                if not (w_start <= t_s < w_end):
                    continue
                target = str(r.get("target", "")).strip()
                cval = _to_float(r.get("cpu_pct"))
                if math.isfinite(cval):
                    per_target_cpu[target].append(cval)
                rval = _to_float(r.get("rss_bytes"))
                if math.isfinite(rval):
                    per_target_rss[target].append(rval)
                tval = _to_float(r.get("num_threads"))
                if math.isfinite(tval):
                    per_target_thr[target].append(tval)

        if "loadgen" in per_target_cpu:
            cpu_loadgen = sum(per_target_cpu["loadgen"]) / len(per_target_cpu["loadgen"])
        if "system" in per_target_cpu:
            cpu_system = sum(per_target_cpu["system"]) / len(per_target_cpu["system"])

        svc_targets = [t for t in per_target_cpu if t not in ("loadgen", "system")]
        if svc_targets:
            cpu_service = sum(sum(per_target_cpu[t]) / len(per_target_cpu[t]) for t in svc_targets)
            rss_vals = [
                sum(per_target_rss[t]) / len(per_target_rss[t])
                for t in svc_targets
                if t in per_target_rss and per_target_rss[t]
            ]
            if rss_vals:
                rss_mb_service = sum(rss_vals) / (1024.0 * 1024.0)
            thr_vals = [
                sum(per_target_thr[t]) / len(per_target_thr[t])
                for t in svc_targets
                if t in per_target_thr and per_target_thr[t]
            ]
            if thr_vals:
                num_threads_service = sum(thr_vals)

    row: Dict[str, Any] = {
        "source_type": "raw",
        "source_path": str(meta_path),
        "run": tag,
        "mechanism": mech,
        "workload": workload_label(cpu_ms, io_ms),
        "cpu_ms": cpu_ms,
        "io_ms": io_ms,
        "rate": rate,
        "rep": rep if rep is not None else 0,
        "seed": _to_int(meta.get("seed_used")),
        "warmup_s": warmup,
        "duration_s": duration,
        "timeout_s": timeout,
        "sent": len(measure_rows),
        "ok": len(ok_rows),
        "failed": len(measure_rows) - len(ok_rows),
        "timeout_count": timeout_count,
        "conn_error_count": conn_error_count,
        "http_error_count": http_error_count,
        "offered_rate_rps": offered_rate,
        "offered_rate_drift_frac": offered_drift,
        "throughput_rps": (done_in_window / duration) if duration > 0 else math.nan,
        "lat_mean": (sum(lats) / len(lats)) if lats else math.nan,
        "lat_p50": nearest_rank(lats, 0.50),
        "lat_p90": nearest_rank(lats, 0.90),
        "lat_p99": nearest_rank(lats, 0.99),
        "lat_max": lats[-1] if lats else math.nan,
        "lat_mean_first_half": m_h1,
        "lat_mean_second_half": m_h2,
        "warmup_half_shift_frac": warmup_shift,
        "gap_sched_mean": sched_mean,
        "gap_sched_cv": sched_cv,
        "gap_sent_mean": sent_mean,
        "gap_sent_cv": sent_cv,
        "lag_mean": (sum(lags) / len(lags)) if lags else math.nan,
        "lag_p99": nearest_rank(lags, 0.99),
        "lag_max": lags[-1] if lags else math.nan,
        "cpu_service": cpu_service,
        "cpu_loadgen": cpu_loadgen,
        "cpu_system": cpu_system,
        "rss_mb_service": rss_mb_service,
        "num_threads_service": num_threads_service,
        "obs_cpu_phase_mean_ms": obs_cpu_mean,
        "obs_cpu_phase_cv": obs_cpu_cv,
        "obs_cpu_samples": len(obs_cpu_ms),
    }
    return screen_run(row, cfg)


def ingest_raw_directory(
    raw_root: Path,
    cfg: Dict[str, Any],
    include_smoke: bool = False,
) -> List[Dict[str, Any]]:
    """Recursively ingest all Part 4 loadgen runs under raw_root."""
    if not raw_root.exists():
        return []
    meta_files = sorted(raw_root.rglob("*_meta.json"))
    rows: List[Dict[str, Any]] = []
    for mp in meta_files:
        if not include_smoke and any("smoke" in part.lower() for part in mp.parts):
            continue
        req_file = Path(str(mp)[: -len("_meta.json")] + "_requests.csv")
        if not req_file.exists():
            continue
        rows.append(ingest_raw_run(mp, cfg))
    return rows


# ---------------------------------------------------------------------------
# Pre-summarized CSV ingestion (loadgen/summarize.py format)
# ---------------------------------------------------------------------------
def ingest_summary_csv(
    csv_path: Path,
    cfg: Dict[str, Any],
    mechanism_override: Optional[str] = None,
    cpu_ms_override: Optional[float] = None,
    io_ms_override: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Read runs from a CSV written by loadgen/summarize.py."""
    wdefaults = cfg.get("workload_defaults", {})
    mechs = cfg.get("mechanisms", {})
    rows: List[Dict[str, Any]] = []

    with csv_path.open("r", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            tag = str(r.get("run", "")).strip()
            if not tag:
                continue
            mech = mechanism_override or resolve_mechanism(
                [str(r.get("mechanism", "")), tag, str(csv_path)],
                mechs,
            )
            tag_cpu, tag_io, rep = parse_workload_from_tag(
                tag,
                default_cpu_ms=float(wdefaults.get("cpu_mean_ms", 10.0)),
                default_io_ms=0.0,
            )
            cpu_ms = (
                cpu_ms_override
                if cpu_ms_override is not None
                else _to_float(r.get("cpu_ms") or r.get("cpu_mean_requested_ms"), tag_cpu)
            )
            io_ms = (
                io_ms_override
                if io_ms_override is not None
                else _to_float(r.get("io_ms") or r.get("io_requested_ms"), tag_io)
            )

            # Collect service CPU% from cpu_service or any cpu_pid* columns
            if "cpu_service" in r and r["cpu_service"] != "":
                cpu_service = _to_float(r["cpu_service"])
            else:
                pid_vals = [
                    _to_float(v)
                    for k, v in r.items()
                    if k.startswith("cpu_pid") and v not in (None, "")
                ]
                pid_vals = [v for v in pid_vals if math.isfinite(v)]
                cpu_service = sum(pid_vals) if pid_vals else math.nan

            row: Dict[str, Any] = {
                "source_type": "summary_csv",
                "source_path": str(csv_path),
                "run": tag,
                "mechanism": mech,
                "workload": workload_label(cpu_ms, io_ms),
                "cpu_ms": cpu_ms,
                "io_ms": io_ms,
                "rate": _to_float(r.get("rate")),
                "rep": rep if rep is not None else _to_int(r.get("rep"), 0),
                "seed": _to_int(r.get("seed")),
                "warmup_s": _to_float(r.get("warmup_s"), float(wdefaults.get("warmup_s", 3.0))),
                "duration_s": _to_float(r.get("duration_s"), float(wdefaults.get("duration_s", 15.0))),
                "timeout_s": _to_float(r.get("timeout_s"), float(wdefaults.get("timeout_s", 10.0))),
                "sent": _to_int(r.get("sent")),
                "ok": _to_int(r.get("ok")),
                "failed": _to_int(r.get("failed")),
                "timeout_count": _to_int(r.get("timeout_count") or r.get("timeouts"), 0),
                "conn_error_count": _to_int(r.get("conn_error_count"), 0),
                "http_error_count": _to_int(r.get("http_error_count"), 0),
                "offered_rate_rps": math.nan,
                "offered_rate_drift_frac": math.nan,
                "throughput_rps": _to_float(r.get("throughput_rps")),
                "lat_mean": _to_float(r.get("lat_mean")),
                "lat_p50": _to_float(r.get("lat_p50")),
                "lat_p90": _to_float(r.get("lat_p90")),
                "lat_p99": _to_float(r.get("lat_p99")),
                "lat_max": _to_float(r.get("lat_max")),
                "lat_mean_first_half": math.nan,
                "lat_mean_second_half": math.nan,
                "warmup_half_shift_frac": math.nan,
                "gap_sched_mean": _to_float(r.get("gap_sched_mean")),
                "gap_sched_cv": _to_float(r.get("gap_sched_cv")),
                "gap_sent_mean": _to_float(r.get("gap_sent_mean")),
                "gap_sent_cv": _to_float(r.get("gap_sent_cv")),
                "lag_mean": _to_float(r.get("lag_mean")),
                "lag_p99": _to_float(r.get("lag_p99")),
                "lag_max": _to_float(r.get("lag_max")),
                "cpu_service": cpu_service,
                "cpu_loadgen": _to_float(r.get("cpu_loadgen")),
                "cpu_system": _to_float(r.get("cpu_system")),
                "rss_mb_service": math.nan,
                "num_threads_service": math.nan,
                "obs_cpu_phase_mean_ms": _to_float(r.get("cpu_phase_observed_mean_ms")),
                "obs_cpu_phase_cv": _to_float(r.get("cpu_phase_observed_cv")),
                "obs_cpu_samples": _to_int(r.get("cpu_observations"), 0),
            }
            rows.append(screen_run(row, cfg))
    return rows


# ---------------------------------------------------------------------------
# Aggregation across replications with Student-t Confidence Intervals
# ---------------------------------------------------------------------------
AGG_METRICS = [
    "lat_mean",
    "lat_p50",
    "lat_p90",
    "lat_p99",
    "lat_max",
    "throughput_rps",
    "cpu_service",
    "fail_rate_pct",
    "lag_p99",
]


def aggregate_runs(
    run_rows: Sequence[Dict[str, Any]],
    confidence: float = 0.95,
    metrics: Sequence[str] = AGG_METRICS,
    exclude_flagged_stable: bool = False,
) -> List[Dict[str, Any]]:
    """Aggregate per-run rows by (mechanism, cpu_ms, io_ms, rate) with Student-t CIs.

    When exclude_flagged_stable=True, stable runs (regime == 'stable') that failed
    severe screening checks (usable_for_validation == False) are omitted from the
    aggregated steady-state averages while remaining in runs_measured.csv.
    """
    groups: Dict[Tuple[str, float, float, float], List[Dict[str, Any]]] = defaultdict(list)
    for row in run_rows:
        if (
            exclude_flagged_stable
            and str(row.get("regime")) == "stable"
            and not row.get("usable_for_validation", True)
        ):
            continue
        key = (
            str(row["mechanism"]),
            float(row["cpu_ms"]),
            float(row["io_ms"]),
            float(row["rate"]),
        )
        groups[key].append(row)

    agg_rows: List[Dict[str, Any]] = []
    for (mech, cpu_ms, io_ms, rate), group in sorted(groups.items()):
        first = group[0]
        servers_c = int(first["servers_c"])
        nominal_rho = float(first["nominal_rho"])
        regime = str(first["regime"])

        out: Dict[str, Any] = {
            "mechanism": mech,
            "workload": workload_label(cpu_ms, io_ms),
            "cpu_ms": cpu_ms,
            "io_ms": io_ms,
            "servers_c": servers_c,
            "rate": rate,
            "nominal_rho": nominal_rho,
            "regime": regime,
            "replications": len(group),
            "usable_runs": sum(1 for r in group if r.get("usable_for_validation")),
            "runs_with_severe_flags": sum(1 for r in group if r.get("has_severe_flag")),
            "runs_with_any_flags": sum(1 for r in group if r.get("quality_flags")),
            "sent_total": sum(_to_int(r.get("sent")) for r in group),
            "ok_total": sum(_to_int(r.get("ok")) for r in group),
            "failed_total": sum(_to_int(r.get("failed")) for r in group),
            "confidence": confidence,
            "ci_interpretation": (
                "steady_state_candidate"
                if regime == "stable"
                else "finite_horizon_descriptive_only"
            ),
        }

        for m in metrics:
            ci = mean_ci([_to_float(r.get(m)) for r in group], confidence=confidence)
            out[f"{m}_n"] = ci.n
            out[f"{m}_mean"] = ci.mean
            out[f"{m}_std"] = ci.std
            out[f"{m}_ci_hw"] = ci.ci_halfwidth
            out[f"{m}_ci_low"] = ci.ci_low
            out[f"{m}_ci_high"] = ci.ci_high
            out[f"{m}_ci_rhw"] = ci.rel_halfwidth

        agg_rows.append(out)
    return agg_rows


def extract_calibration_estimates(
    run_rows: Sequence[Dict[str, Any]],
) -> Dict[Tuple[str, float, float], Dict[str, Any]]:
    """Estimate empirical CPU phase mean/CV and low-load overhead per (mechanism, cpu_ms, io_ms)."""
    grouped: Dict[Tuple[str, float, float], List[Dict[str, Any]]] = defaultdict(list)
    for r in run_rows:
        grouped[(str(r["mechanism"]), float(r["cpu_ms"]), float(r["io_ms"]))].append(r)

    cal: Dict[Tuple[str, float, float], Dict[str, Any]] = {}
    for key, rows in sorted(grouped.items()):
        mech, cpu_ms, io_ms = key
        # Prefer low-load stable runs (nominal_rho <= 0.3) for empirical calibration
        low_load = [r for r in rows if float(r.get("nominal_rho", 1.0)) <= 0.35 and r.get("ok", 0) > 0]
        stable = [r for r in rows if float(r.get("nominal_rho", 1.0)) < 1.0 and r.get("ok", 0) > 0]
        pool = low_load or stable or rows

        obs_means = [
            _to_float(r.get("obs_cpu_phase_mean_ms"))
            for r in pool
            if math.isfinite(_to_float(r.get("obs_cpu_phase_mean_ms")))
        ]
        obs_cvs = [
            _to_float(r.get("obs_cpu_phase_cv"))
            for r in pool
            if math.isfinite(_to_float(r.get("obs_cpu_phase_cv")))
        ]
        emp_cpu_ms = (sum(obs_means) / len(obs_means)) if obs_means else cpu_ms
        emp_cpu_cv = (sum(obs_cvs) / len(obs_cvs)) if obs_cvs else 1.0

        cal[key] = {
            "mechanism": mech,
            "requested_cpu_ms": cpu_ms,
            "requested_io_ms": io_ms,
            "empirical_cpu_mean_ms": emp_cpu_ms,
            "empirical_cpu_cv": emp_cpu_cv,
            "calibration_source": "response_body_cpu_ms" if obs_means else "requested_contract_S",
            "calibration_runs_used": len(obs_means) if obs_means else 0,
        }
    return cal


def write_csv(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    """Write list of dicts to CSV, preserving key order and formatting None/NaN cleanly."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(dict.fromkeys(k for row in rows for k in row.keys()))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            clean = {}
            for k in fieldnames:
                v = row.get(k)
                if v is None or (isinstance(v, float) and not math.isfinite(v)):
                    clean[k] = ""
                else:
                    clean[k] = v
            writer.writerow(clean)
