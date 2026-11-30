from __future__ import annotations

import math
import random
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple

_SIM_DIR = str(Path(__file__).resolve().parent)
if _SIM_DIR not in sys.path:
    sys.path.insert(0, _SIM_DIR)

from bkitevsim.core import (
    BkSysCoLogicalProcess,
    BkSysLogicalProcessState,
    Event,
    Simulation,
    SimulationOptions,
)


# ---------------------------------------------------------------------------
# LP IDs and event type constants
# ---------------------------------------------------------------------------
LP_SOURCE = 0
LP_CPU = 1
LP_IO = 2
LP_SINK = 3

EVT_GEN_NEXT = "GEN_NEXT"
EVT_REQ_ARRIVE = "REQ_ARRIVE"
EVT_CPU_DONE = "CPU_DONE"
EVT_IO_START = "IO_START"
EVT_IO_DONE = "IO_DONE"
EVT_REQ_DONE = "REQ_DONE"
EVT_REQ_DROP = "REQ_DROP"


# ---------------------------------------------------------------------------
# Configuration and per-request record
# ---------------------------------------------------------------------------
@dataclass
class ModelConfig:
    """Parameterized configuration for a single simulation run."""

    mechanism: str                          # "mech1_single" | "mech2_kernel" | "mech3_virtual" | "verify"
    rate: float                             # Arrival rate lambda (req/s)
    cpu_mean_s: float                       # Mean CPU service demand S = 1/mu (seconds)
    io_mean_s: float = 0.0                  # Requested I/O delay D (seconds)
    servers_c: Optional[int] = 1            # Number of CPU servers c (None = infinite servers for M/M/inf)
    system_capacity_k: Optional[int] = None # Max capacity K at CPU station (None = infinite)
    warmup_s: float = 3.0                   # Warm-up duration (seconds)
    duration_s: float = 15.0                # Measurement window duration (seconds)
    timeout_s: Optional[float] = None       # Per-request timeout (seconds); None = no timeout
    arrival_dist: str = "poisson"           # "poisson" | "deterministic"
    cpu_dist: str = "exponential"           # "exponential" | "deterministic" | "gamma"
    cpu_cv: float = 1.0                     # Coefficient of variation for CPU demand (used when cpu_dist="gamma")
    io_dist: str = "deterministic"          # "deterministic" (real services) | "exponential" (verification)
    post_io_returns_to_cpu: bool = False    # True: mech1/mech3 re-enter CPU queue after I/O; False: mech2
    overhead_pre_s: float = 0.0             # Pre-CPU HTTP/framework overhead (seconds)
    overhead_post_s: float = 0.0            # Post-I/O serialize/response overhead (seconds)
    io_timer_bias_s: float = 0.0            # OS sleep timer overshoot measured by check_timer.py (seconds)
    arrival_seed: int = 42                  # RNG seed for arrivals (matches loadgen.py base_seed)
    service_seed: int = 1042                # Independent RNG seed for CPU and I/O sampling
    bucket_width: float = 1e9               # Avoids LadderQueue modulo-1024 bucket wrap-around
    drain: bool = True                      # True: drain in-flight requests after warmup+duration like loadgen.py
    model_label: str = ""                   # Model label (e.g., "mm1", "mmck", "mech1_io40")
    run_tag: str = ""                       # Run identifier (matches summarize.py "run" column)

    def __post_init__(self) -> None:
        if self.rate <= 0:
            raise ValueError("rate (lambda) must be > 0")
        if self.cpu_mean_s < 0 or self.io_mean_s < 0:
            raise ValueError("cpu_mean_s and io_mean_s must be >= 0")
        if self.servers_c is not None and self.servers_c < 1:
            raise ValueError("servers_c must be >= 1 or None (for M/M/inf)")
        if self.system_capacity_k is not None:
            if self.system_capacity_k < 1:
                raise ValueError("system_capacity_k must be >= 1 or None")
            if self.servers_c is not None and self.system_capacity_k < self.servers_c:
                raise ValueError("system_capacity_k must be >= servers_c")
        if self.warmup_s < 0 or self.duration_s <= 0:
            raise ValueError("warmup_s must be >= 0 and duration_s must be > 0")
        if self.timeout_s is not None and self.timeout_s <= 0:
            raise ValueError("timeout_s must be > 0 or None")
        if self.bucket_width <= 0:
            raise ValueError("bucket_width must be > 0")


@dataclass
class RequestRecord:
    """Lifecycle timestamps and status for a single simulated request."""

    req_id: int
    phase: str
    t_arrive: float
    stage: int = 1
    cpu_wait_1: float = 0.0
    cpu_service_1: float = 0.0
    io_delay: float = 0.0
    cpu_wait_2: float = 0.0
    cpu_service_2: float = 0.0
    t_done: float = math.nan
    status: str = ""  # "ok" | "timeout" | "dropped"


def _sample_duration(rng: random.Random, dist: str, mean_s: float, cv: float = 1.0) -> float:
    if mean_s <= 0.0:
        return 0.0
    if dist == "exponential":
        return rng.expovariate(1.0 / mean_s)
    if dist == "deterministic":
        return mean_s
    if dist == "gamma":
        if cv <= 1e-6:
            return mean_s
        alpha = 1.0 / (cv * cv)
        theta = mean_s / alpha
        return rng.gammavariate(alpha, theta)
    raise ValueError(f"Unsupported distribution: {dist}")


def _nearest_rank(sorted_vals: List[float], q: float) -> float:
    if not sorted_vals:
        return math.nan
    k = max(1, math.ceil(q * len(sorted_vals)))
    return sorted_vals[k - 1]


def _mean_cv(vals: List[float]) -> Tuple[float, float]:
    n = len(vals)
    if n < 2:
        return math.nan, math.nan
    m = sum(vals) / n
    var = sum((v - m) ** 2 for v in vals) / (n - 1)
    return m, (math.sqrt(var) / m if m > 0 else math.nan)


# ---------------------------------------------------------------------------
# LP State definitions
# ---------------------------------------------------------------------------
@dataclass
class SourceState(BkSysLogicalProcessState):
    next_req_id: int = 0
    generated_warmup: int = 0
    generated_measure: int = 0
    measure_arrival_times: List[float] = field(default_factory=list)


@dataclass
class CpuState(BkSysLogicalProcessState):
    busy: int = 0
    queue: Deque[Tuple[RequestRecord, float]] = field(default_factory=deque)
    last_stat_t: float = 0.0
    busy_area: float = 0.0
    queue_area: float = 0.0
    arrivals_measure: int = 0
    dropped_measure: int = 0


@dataclass
class IoState(BkSysLogicalProcessState):
    active_io: int = 0
    max_active_io: int = 0


@dataclass
class SinkState(BkSysLogicalProcessState):
    measure_records: List[RequestRecord] = field(default_factory=list)


# ---------------------------------------------------------------------------
# LP 0: ArrivalSourceCoLP (open-loop arrival generator via await wait_until)
# ---------------------------------------------------------------------------
class ArrivalSourceCoLP(BkSysCoLogicalProcess):
    def __init__(self, lp_id: int, cfg: ModelConfig):
        super().__init__(lp_id, SourceState())
        self.cfg = cfg
        self.rng = random.Random(cfg.arrival_seed)
        self.end_send = cfg.warmup_s + cfg.duration_s

    def _next_gap(self) -> float:
        if self.cfg.arrival_dist == "poisson":
            return self.rng.expovariate(self.cfg.rate)
        if self.cfg.arrival_dist == "deterministic":
            return 1.0 / self.cfg.rate
        raise ValueError(f"Unsupported arrival_dist: {self.cfg.arrival_dist}")

    def _emit_request(self, t_now: float) -> None:
        phase = "warmup" if t_now < self.cfg.warmup_s else "measure"
        req = RequestRecord(
            req_id=self.state.next_req_id,
            phase=phase,
            t_arrive=t_now,
            stage=1,
        )
        self.state.next_req_id += 1
        if phase == "warmup":
            self.state.generated_warmup += 1
        else:
            self.state.generated_measure += 1
            self.state.measure_arrival_times.append(t_now)

        self.send_event(Event(
            timestamp=t_now,
            sender_id=self.lp_id,
            receiver_id=LP_CPU,
            event_type=EVT_REQ_ARRIVE,
            payload=req,
        ))

    async def coroutine_run(self) -> None:
        t_scheduled = self._next_gap()
        while t_scheduled < self.end_send:
            await self.wait_until(t_scheduled)
            self.set_local_virt_time(t_scheduled)
            self._emit_request(t_scheduled)
            t_scheduled += self._next_gap()

    def get_statistics(self) -> Dict[str, Any]:
        times = self.state.measure_arrival_times
        gaps = [b - a for a, b in zip(times, times[1:])]
        gap_mean, gap_cv = _mean_cv(gaps)
        return {
            "generated_warmup": self.state.generated_warmup,
            "generated_measure": self.state.generated_measure,
            "gap_sched_mean": gap_mean,
            "gap_sched_cv": gap_cv,
        }


# ---------------------------------------------------------------------------
# LP 1: CpuServerCoLP (c CPU servers, FIFO queue, optional capacity K & feedback)
# ---------------------------------------------------------------------------
class CpuServerCoLP(BkSysCoLogicalProcess):
    def __init__(self, lp_id: int, cfg: ModelConfig):
        super().__init__(lp_id, CpuState())
        self.cfg = cfg
        self.rng = random.Random(cfg.service_seed)
        self.w_start = cfg.warmup_s
        self.w_end = cfg.warmup_s + cfg.duration_s

    async def coroutine_run(self) -> None:
        # Push-based LP: events are delivered directly to handle_event()
        return

    def _accumulate_areas(self, t_now: float) -> None:
        t_prev = self.state.last_stat_t
        if t_now > t_prev:
            ov_start = max(t_prev, self.w_start)
            ov_end = min(t_now, self.w_end)
            if ov_end > ov_start:
                dt = ov_end - ov_start
                self.state.busy_area += self.state.busy * dt
                self.state.queue_area += len(self.state.queue) * dt
            self.state.last_stat_t = t_now

    def _start_service(self, req: RequestRecord, t_now: float, wait_s: float) -> None:
        if req.stage == 1:
            req.cpu_wait_1 = wait_s
            s_cpu = _sample_duration(self.rng, self.cfg.cpu_dist, self.cfg.cpu_mean_s, self.cfg.cpu_cv)
            service_s = s_cpu + self.cfg.overhead_pre_s
            req.cpu_service_1 = service_s
        else:
            # Stage 2: post-I/O callback returning to the event loop or carrier pool
            req.cpu_wait_2 = wait_s
            service_s = self.cfg.overhead_post_s
            req.cpu_service_2 = service_s

        self.send_event(Event(
            timestamp=t_now + service_s,
            sender_id=self.lp_id,
            receiver_id=self.lp_id,
            event_type=EVT_CPU_DONE,
            payload=req,
        ))

    def handle_event(self, event: Event) -> None:
        t_now = event.timestamp
        self._accumulate_areas(t_now)

        if event.event_type == EVT_REQ_ARRIVE:
            req: RequestRecord = event.payload
            if req.stage == 1 and req.phase == "measure":
                self.state.arrivals_measure += 1

            in_cpu_station = self.state.busy + len(self.state.queue)
            if (
                req.stage == 1
                and self.cfg.system_capacity_k is not None
                and in_cpu_station >= self.cfg.system_capacity_k
            ):
                if req.phase == "measure":
                    self.state.dropped_measure += 1
                self.send_event(Event(
                    timestamp=t_now,
                    sender_id=self.lp_id,
                    receiver_id=LP_SINK,
                    event_type=EVT_REQ_DROP,
                    payload=req,
                ))
                return

            if self.cfg.servers_c is None or self.state.busy < self.cfg.servers_c:
                self.state.busy += 1
                self._start_service(req, t_now, wait_s=0.0)
            else:
                self.state.queue.append((req, t_now))

        elif event.event_type == EVT_CPU_DONE:
            req: RequestRecord = event.payload
            if req.stage == 1 and self.cfg.io_mean_s > 0.0:
                self.send_event(Event(
                    timestamp=t_now,
                    sender_id=self.lp_id,
                    receiver_id=LP_IO,
                    event_type=EVT_IO_START,
                    payload=req,
                ))
            else:
                post_delay = self.cfg.overhead_post_s if req.stage == 1 else 0.0
                self.send_event(Event(
                    timestamp=t_now + post_delay,
                    sender_id=self.lp_id,
                    receiver_id=LP_SINK,
                    event_type=EVT_REQ_DONE,
                    payload=req,
                ))

            if self.state.queue:
                next_req, t_enq = self.state.queue.popleft()
                self._start_service(next_req, t_now, wait_s=t_now - t_enq)
            else:
                self.state.busy -= 1

    def finalize(self) -> None:
        self._accumulate_areas(self.w_end)

    def get_statistics(self) -> Dict[str, Any]:
        dur = self.cfg.duration_s
        avg_busy = self.state.busy_area / dur if dur > 0 else math.nan
        avg_q = self.state.queue_area / dur if dur > 0 else math.nan
        rho = (
            avg_busy / self.cfg.servers_c
            if (self.cfg.servers_c is not None and self.cfg.servers_c > 0)
            else math.nan
        )
        drop_prob = (
            self.state.dropped_measure / self.state.arrivals_measure
            if self.state.arrivals_measure > 0 else 0.0
        )
        return {
            "cpu_pct": avg_busy * 100.0,     # Matches loadgen.py scale (4 busy cores = 400%)
            "rho": rho,                      # Normalized utilization in [0, 1]
            "mean_Lq": avg_q,                # Time-average CPU queue length
            "mean_L_cpu": avg_q + avg_busy,  # Time-average jobs at CPU station
            "dropped_measure": self.state.dropped_measure,
            "drop_prob": drop_prob,
        }


# ---------------------------------------------------------------------------
# LP 2: IoDelayCoLP (infinite-server delay station: G/D/inf or M/M/inf)
# ---------------------------------------------------------------------------
class IoDelayCoLP(BkSysCoLogicalProcess):
    def __init__(self, lp_id: int, cfg: ModelConfig):
        super().__init__(lp_id, IoState())
        self.cfg = cfg
        self.rng = random.Random(cfg.service_seed + 99991)

    async def coroutine_run(self) -> None:
        return

    def handle_event(self, event: Event) -> None:
        t_now = event.timestamp
        req: RequestRecord = event.payload

        if event.event_type == EVT_IO_START:
            self.state.active_io += 1
            if self.state.active_io > self.state.max_active_io:
                self.state.max_active_io = self.state.active_io
            d_io = _sample_duration(self.rng, self.cfg.io_dist, self.cfg.io_mean_s) + self.cfg.io_timer_bias_s
            req.io_delay = max(0.0, d_io)
            self.send_event(Event(
                timestamp=t_now + req.io_delay,
                sender_id=self.lp_id,
                receiver_id=self.lp_id,
                event_type=EVT_IO_DONE,
                payload=req,
            ))

        elif event.event_type == EVT_IO_DONE:
            self.state.active_io -= 1
            if self.cfg.post_io_returns_to_cpu:
                req.stage = 2
                self.send_event(Event(
                    timestamp=t_now,
                    sender_id=self.lp_id,
                    receiver_id=LP_CPU,
                    event_type=EVT_REQ_ARRIVE,
                    payload=req,
                ))
            else:
                self.send_event(Event(
                    timestamp=t_now + self.cfg.overhead_post_s,
                    sender_id=self.lp_id,
                    receiver_id=LP_SINK,
                    event_type=EVT_REQ_DONE,
                    payload=req,
                ))

    def get_statistics(self) -> Dict[str, Any]:
        return {"max_active_io": self.state.max_active_io}


# ---------------------------------------------------------------------------
# LP 3: MetricsSinkCoLP (summary metrics aligned with loadgen/summarize.py)
# ---------------------------------------------------------------------------
class MetricsSinkCoLP(BkSysCoLogicalProcess):
    def __init__(self, lp_id: int, cfg: ModelConfig):
        super().__init__(lp_id, SinkState())
        self.cfg = cfg
        self.w_start = cfg.warmup_s
        self.w_end = cfg.warmup_s + cfg.duration_s

    async def coroutine_run(self) -> None:
        return

    def handle_event(self, event: Event) -> None:
        t_now = event.timestamp
        req: RequestRecord = event.payload

        if event.event_type == EVT_REQ_DROP:
            req.t_done = t_now
            req.status = "dropped"
        elif event.event_type == EVT_REQ_DONE:
            latency = t_now - req.t_arrive
            if self.cfg.timeout_s is not None and latency > self.cfg.timeout_s:
                req.t_done = req.t_arrive + self.cfg.timeout_s
                req.status = "timeout"
            else:
                req.t_done = t_now
                req.status = "ok"
        else:
            return

        if req.phase == "measure":
            self.state.measure_records.append(req)

    def get_statistics(self) -> Dict[str, Any]:
        recs = self.state.measure_records
        ok_recs = [r for r in recs if r.status == "ok"]
        lats = sorted(r.t_done - r.t_arrive for r in ok_recs)
        wait_1 = [r.cpu_wait_1 for r in ok_recs]
        wait_2 = [r.cpu_wait_2 for r in ok_recs]
        done_in_window = sum(1 for r in ok_recs if self.w_start <= r.t_done < self.w_end)

        return {
            "completed_records": len(recs),
            "ok": len(ok_recs),
            "failed": len(recs) - len(ok_recs),
            "timeouts": sum(1 for r in recs if r.status == "timeout"),
            "throughput_rps": done_in_window / self.cfg.duration_s if self.cfg.duration_s > 0 else math.nan,
            "completed_rate_rps": len(ok_recs) / self.cfg.duration_s if self.cfg.duration_s > 0 else math.nan,
            "lat_mean": sum(lats) / len(lats) if lats else math.nan,
            "lat_p50": _nearest_rank(lats, 0.50),
            "lat_p90": _nearest_rank(lats, 0.90),
            "lat_p99": _nearest_rank(lats, 0.99),
            "lat_max": lats[-1] if lats else math.nan,
            "mean_Wq_cpu1": sum(wait_1) / len(wait_1) if wait_1 else math.nan,
            "mean_Wq_post_io": sum(wait_2) / len(wait_2) if wait_2 else math.nan,
        }


# ---------------------------------------------------------------------------
# Summary row assembly and primary BkSysCoEventLoop runner
# ---------------------------------------------------------------------------
def build_summary_row(
    cfg: ModelConfig,
    sim_stats: Dict[str, Any],
    lp_stats: Dict[int, Dict[str, Any]],
    engine_name: str = "coroutine",
) -> Dict[str, Any]:
    src = lp_stats[LP_SOURCE]
    cpu = lp_stats[LP_CPU]
    io = lp_stats[LP_IO]
    sink = lp_stats[LP_SINK]
    run_name = cfg.run_tag or (
        f"{cfg.model_label or cfg.mechanism}_r{cfg.rate:g}_s{cfg.arrival_seed}"
    )

    return {
        "run": run_name,
        "engine": engine_name,
        "model_label": cfg.model_label or cfg.mechanism,
        "mechanism": cfg.mechanism,
        "rate": cfg.rate,
        "servers_c": "inf" if cfg.servers_c is None else cfg.servers_c,
        "system_capacity_k": "inf" if cfg.system_capacity_k is None else cfg.system_capacity_k,
        "cpu_ms": cfg.cpu_mean_s * 1000.0,
        "io_ms": cfg.io_mean_s * 1000.0,
        "post_io_feedback": cfg.post_io_returns_to_cpu,
        "seed": cfg.arrival_seed,
        "service_seed": cfg.service_seed,
        "sent": src["generated_measure"],
        "ok": sink["ok"],
        "failed": sink["failed"],
        "timeouts": sink["timeouts"],
        "dropped": cpu["dropped_measure"],
        "drop_prob": cpu["drop_prob"],
        "throughput_rps": sink["throughput_rps"],
        "completed_rate_rps": sink["completed_rate_rps"],
        "lat_mean": sink["lat_mean"],
        "lat_p50": sink["lat_p50"],
        "lat_p90": sink["lat_p90"],
        "lat_p99": sink["lat_p99"],
        "lat_max": sink["lat_max"],
        "mean_Wq_cpu1": sink["mean_Wq_cpu1"],
        "mean_Wq_post_io": sink["mean_Wq_post_io"],
        "mean_Lq": cpu["mean_Lq"],
        "mean_L_cpu": cpu["mean_L_cpu"],
        "rho": cpu["rho"],
        "cpu_service": cpu["cpu_pct"],
        "max_active_io": io["max_active_io"],
        "gap_sched_mean": src["gap_sched_mean"],
        "gap_sched_cv": src["gap_sched_cv"],
        "events_processed": sim_stats["events_processed"],
        "wall_time_s": sim_stats["wall_time"],
    }


def check_conservation(cfg: ModelConfig, summary: Dict[str, Any]) -> None:
    """Fail loudly if requests went missing.

    BkiTevSim logs and swallows exceptions raised inside handle_event(), so a bug in an
    LP would silently lose requests. With drain=True every measured request must end as
    ok, timeout or dropped.
    """
    sent, ok, failed = summary["sent"], summary["ok"], summary["failed"]
    problems = []
    if failed != summary["timeouts"] + summary["dropped"]:
        problems.append(f"failed={failed} != timeouts={summary['timeouts']} + dropped={summary['dropped']}")
    if cfg.drain and sent != ok + failed:
        problems.append(f"sent={sent} != ok={ok} + failed={failed}")
    if not cfg.drain and sent < ok + failed:
        problems.append(f"sent={sent} < ok={ok} + failed={failed}")
    if problems:
        raise RuntimeError(f"Request conservation check failed for run {summary['run']}: " + "; ".join(problems))


def run_co_simulation(
    cfg: ModelConfig,
    return_requests: bool = False,
) -> Dict[str, Any] | Tuple[Dict[str, Any], List[RequestRecord]]:
    """Run one simulation on the primary BkSysCoEventLoop dispatcher."""
    end_time = float("inf") if cfg.drain else (cfg.warmup_s + cfg.duration_s)
    options = SimulationOptions(
        end_time=end_time,
        dispatcher="auto",          # Simulation detects BkSysCoLogicalProcess -> BkSysCoEventLoop
        bucket_width=cfg.bucket_width,
        log_level="WARNING",
    )
    sim = Simulation(
        options=options,
        models={
            "CoSource": ArrivalSourceCoLP,
            "CoCpu": CpuServerCoLP,
            "CoIo": IoDelayCoLP,
            "CoSink": MetricsSinkCoLP,
        },
    )
    sim.create_lp(LP_SOURCE, "CoSource", cfg=cfg)
    sim.create_lp(LP_CPU, "CoCpu", cfg=cfg)
    sim.create_lp(LP_IO, "CoIo", cfg=cfg)
    sink_lp = sim.create_lp(LP_SINK, "CoSink", cfg=cfg)

    sim_stats = sim.run()

    for lp in sim.get_all_lps():
        lp.finalize()

    lp_stats = sim.get_statistics()["lp_statistics"]
    summary = build_summary_row(cfg, sim_stats, lp_stats, engine_name="coroutine")
    check_conservation(cfg, summary)

    if return_requests:
        records = sorted(sink_lp.state.measure_records, key=lambda r: r.req_id)
        return summary, records
    return summary


# Default simulation entry point uses BkSysCoEventLoop
run_simulation = run_co_simulation


def main() -> None:
    cfg = ModelConfig(
        mechanism="mech1_single",
        model_label="co_engine_smoke",
        rate=50.0,
        cpu_mean_s=0.010,
        io_mean_s=0.040,
        servers_c=1,
        warmup_s=2.0,
        duration_s=10.0,
        io_dist="deterministic",
        post_io_returns_to_cpu=True,
        arrival_seed=42,
        service_seed=1042,
    )
    res = run_co_simulation(cfg)
    print(
        f"[BkSysCoEventLoop] {res['run']}: "
        f"sent={res['sent']} ok={res['ok']} failed={res['failed']} "
        f"X={res['throughput_rps']:.2f} rps, "
        f"R_mean={res['lat_mean'] * 1000:.2f} ms, "
        f"cpu={res['cpu_service']:.1f}%, "
        f"wall={res['wall_time_s']:.4f}s"
    )


if __name__ == "__main__":
    main()
