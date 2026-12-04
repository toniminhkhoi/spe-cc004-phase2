# Discrete-Event Queueing Simulation Module (Part 5)

**Bản tiếng Việt:** [README.vi.md](README.vi.md)

This module provides a complete Discrete-Event Simulation (DES) engine built upon the **BkiTevSim** framework for course CO3007. The entire architecture operates natively on coroutine and event loop primitives (`BkSysCoLogicalProcess`, `BkSysCoEventLoop`).

This engine addresses two primary objectives of Phase 2:
1. **Verification (Part 6):** Verifying the numerical correctness of the simulation engine against analytical closed-form solutions for 6 canonical queueing models ($M/M/1$, $M/M/1/K$, $M/M/\infty$, $M/M/n/n$, $M/M/c$, $M/M/c/K$).
2. **Validation (Part 7):** Simulating the end-to-end response dynamics of 3 asynchronous web service mechanisms (Single-thread event loop, Multi kernel thread, Multi virtual thread) parameterized by empirical measurements from Parts 1–4.

---

## 1. Directory Layout

```text
simulation/
├── bkitevsim/                        # Upstream BkiTevSim library (kept unmodified)
│   ├── core/                         # logical_coProcess.py, event.py, simulation.py
│   ├── dispatchers/                  # Sequential and distributed dispatchers
│   └── queues/                       # ladder_queue.py, priority_queue.py
├── configs/
│   ├── verify_6models.example.json   # 60 scenario presets (6 models x 10 seeds) verifying 6 analytical queueing models (Part 6)
│   └── validate_sweep.example.json   # 63-run parametric sweep across 3 service mechanisms (Part 7)
├── co_engine.py                      # Core DES engine: ModelConfig, 4 CoLPs, and Event Loop runner
├── run_sim.py                        # Unified CLI runner supporting --config and --sweep modes
├── test_sim.py                       # Automated test suite containing 9 queueing invariant unit tests
├── README.vi.md                      # Vietnamese documentation
└── README.md                         # English technical documentation (this file)
```

---

## 2. Architecture & Coroutine Event Flow

The simulation models an open-loop web service pipeline using 4 cooperating Logical Processes (`BkSysCoLogicalProcess`). All queueing delays, service executions, I/O waits, and timeout checks progress strictly on **virtual time**, completely decoupled from wall-clock execution time.

```text
                      +-------------------+
                      |   ArrivalSource   |  (LP 0)
                      +-------------------+
                                |  REQ_ARRIVE (stage=1)
                                v
               +-------> +-------------------+ <-------+
               |         |     CpuServer     |         |
               |         +-------------------+         |
REQ_ARRIVE     |            |             |            |
(stage=2)      |   IO_START |             | REQ_DONE   |
               |            v             v            |
               |    +---------------+  +---------------+
               +--- |    IoDelay    |  |  MetricsSink  | (LP 3)
                    +---------------+  +---------------+
                         (LP 2)           ^
                                          | REQ_DROP / REQ_DONE
                                          +---------------------+
```

### 2.1. Logical Process Responsibilities

* **`ArrivalSourceCoLP` (LP 0 - Open Arrival Generator):** Advances virtual time cooperatively via `await self.wait_until(t_scheduled)`. Generates inter-arrival gaps sampled from exponential (Poisson) or deterministic distributions. Requests are tagged into `warmup` or `measure` phases.
* **`CpuServerCoLP` (LP 1 - CPU Processing Station):** Manages $c$ parallel CPU servers ($c = 1, 4, \dots$ or $c = \infty$) with a FIFO queue and optional finite capacity $K$. Integrates server busy area $\int B(t)dt$ and queue length area $\int Q(t)dt$ across the measurement interval $[T_{\text{warmup}}, T_{\text{warmup}} + T_{\text{duration}})$.
* **`IoDelayCoLP` (LP 2 - Delay Station):** Represents non-blocking I/O operations (`asyncio.sleep` or unmounted virtual thread sleep) modeled as an infinite-server station ($G/D/\infty$). Requests complete I/O after $D + \delta_{\text{timer}}$.
* **`MetricsSinkCoLP` (LP 3 - Metrics Aggregator):** Collects completed, dropped, or timed-out requests. Computes throughput, loss rates, and latency percentiles matching the output format of `loadgen/summarize.py`.

### 2.2. Event Lifecycle

1. **`REQ_ARRIVE` (LP 0 $\to$ LP 1, `stage = 1`):** If the station is full ($K$ requests currently in service or queue), a `REQ_DROP` event is forwarded to LP 3. If a CPU server is idle, it begins service and schedules `CPU_DONE`; otherwise, the request is appended to the FIFO queue.
2. **`CPU_DONE` (LP 1 $\to$ LP 1):** After completing stage 1 CPU service: if $D > 0$, forwards `IO_START` to LP 2; if $D = 0$, forwards `REQ_DONE` to LP 3. Concurrently, the next waiting request in the queue is dispatched to the newly freed server.
3. **`IO_START` $\to$ `IO_DONE` (LP 2 $\to$ LP 2):** Holds the request in the delay station. Upon timer expiration:
   * If `post_io_returns_to_cpu = True`: Sets `stage = 2` and dispatches `REQ_ARRIVE` back to LP 1.
   * If `post_io_returns_to_cpu = False`: Bypasses LP 1 and sends `REQ_DONE` directly to LP 3.
4. **`REQ_DONE` / `REQ_DROP` ($\to$ LP 3):** Finalizes the request record. If overall latency $R = t_{\text{done}} - t_{\text{arrive}} > T_{\text{timeout}}$, it is classified as `timeout`; otherwise, it is tagged as `ok`.

---

## 3. Mapping Empirical Asynchronous Architectures

Mapped directly from the empirical web service implementations created in Parts 1–3:

| Simulation Parameter | Mechanism 1: Single-thread Event Loop | Mechanism 2: Multi Kernel Thread | Mechanism 3: Multi Virtual Thread |
| :--- | :---: | :---: | :---: |
| **Technology** | Python `asyncio` (1 thread) | Python 3.14t (free-threaded, GIL off) | Java 25 Spring Boot + Loom |
| **CPU Servers (`servers_c`)** | `1` | `4` | `4` |
| **I/O Station (`io_dist`)** | `deterministic` ($G/D/\infty$) | `deterministic` ($G/D/\infty$) | `deterministic` ($G/D/\infty$) |
| **Post-I/O Feedback (`post_io_returns_to_cpu`)** | `True` | `False` | `True` |
| **Architectural Rationale** | Busy CPU work executes directly on the event loop; callbacks resuming from `sleep` must compete for the single loop thread. | CPU work is dispatched to a 4-worker `ThreadPoolExecutor`; the main `asyncio` loop handles I/O callbacks independently without re-entering the thread pool. | Virtual threads unmount during `sleep`; upon I/O completion, they must re-mount onto one of the 4 carrier threads to format and return the response. |

---

## 4. Technical Notes & Library Mitigations

* **Mitigating the `LadderQueue` Modulo Wrap-Around:** In `bkitevsim/queues/ladder_queue.py`, the bucket index is computed as `int(timestamp / bucket_width) % 1024`. When simulation virtual time exceeds $1024 \times \text{bucket\_width}$, future events wrap around into lower bucket indices, violating causality. The simulation configuration sets `bucket_width = 1e9` by default, eliminating wrap-around errors without modifying the upstream library.
* **Cooperative Coroutine Design Bypassing `wait_for`:** The engine avoids `wait_for(timeout)` in `logical_coProcess.py` due to its wall-clock dependency and an undefined symbol error. `ArrivalSourceCoLP` uses native `await self.wait_until(t)` over virtual time, while server stations use event-driven `handle_event()` callbacks.
* **End-of-Simulation Area Integration:** `BkSysCoEventLoop` does not automatically invoke `lp.finalize()` upon event exhaustion. The runner function `run_co_simulation()` explicitly iterates through all LPs to call `finalize()`, ensuring area integrals are flushed through to the end of the observation window.
* **Benign Termination Warning:** The log line `No events or timers left before end_time; stranded LPs: {}` is emitted due to an inverted branch condition in `bkitevsim`. It indicates that all LPs have terminated cleanly and has no impact on statistical results.

---

## 5. Configuration and Output Schemas

### 5.1. Model Configuration Parameters (`ModelConfig`)

* `rate` ($\lambda$): Mean arrival rate for the Poisson or deterministic arrival stream (req/s).
* `cpu_mean_s` ($S$): Mean CPU execution time demand per request (seconds).
* `io_mean_s` ($D$): Target non-blocking I/O delay (seconds).
* `servers_c` ($c$): Number of parallel CPU servers (`null` denotes infinite servers).
* `system_capacity_k` ($K$): Station capacity limit including jobs in service (`null` denotes infinite buffer).
* `warmup_s`, `duration_s`: Durations for the warm-up and steady-state observation windows (seconds).
* `timeout_s`: Request timeout threshold (seconds).
* `arrival_seed`, `service_seed`: Independent RNG seeds for arrival and service sampling.
* `post_io_returns_to_cpu`: Boolean flag indicating whether completed I/O tasks re-enter the CPU station.

### 5.2. Summary CSV Columns

* **Run Metadata:** `run`, `engine`, `model_label`, `mechanism`, `rate`, `servers_c`, `system_capacity_k`, `cpu_ms`, `io_ms`, `post_io_feedback`, `seed`, `service_seed`.
* **Counters & Throughput:** `sent`, `ok`, `failed`, `timeouts`, `dropped`, `drop_prob`, `throughput_rps`, `completed_rate_rps`.
* **Latency (Evaluated over `ok` requests):** `lat_mean`, `lat_p50`, `lat_p90`, `lat_p99`, `lat_max`.
* **Queueing & Utilization:** `mean_Wq_cpu1`, `mean_Wq_post_io`, `mean_Lq`, `mean_L_cpu`, `rho`, `cpu_service` (normalized to total core capacity), `max_active_io`.
* **Simulation Diagnostics:** `gap_sched_mean`, `gap_sched_cv`, `events_processed`, `wall_time_s`.

---

## 6. User Manual

### 6.1. Environment Requirements

* Linux (Ubuntu 22.04 LTS / 24.04 LTS or compatible) / macOS.
* Python 3.10 or higher (`python3 --version`).
* Standard Python libraries only; no external dependencies (`pip`) required.

### 6.2. Running the Unit Test Suite

Execute the 9 automated invariant unit tests from the repository root:

```bash
python3 -m unittest simulation/test_sim.py -v
```

*Expected output:*
```text
Ran 9 tests in ...s
OK
```

### 6.3. Running Analytical Verification (Part 6)

Execute all 60 canonical queueing verification presets ($M/M/1$, $M/M/1/K$, $M/M/\infty$, $M/M/n/n$, $M/M/c$, $M/M/c/K$):

```bash
python3 simulation/run_sim.py \
  --config simulation/configs/verify_6models.example.json \
  --csv data/processed/sim_verify_6models.csv
```

The CLI prints progress tracking from `[1/60]` to `[60/60]` and exports the aggregated validation metrics to the target CSV.

### 6.4. Running Empirical Validation Matrix Sweep (Part 7)

Execute the full parametric sweep matrix ($7 \text{ rates} \times 3 \text{ repetitions} \times 3 \text{ mechanisms} = 63 \text{ runs}$):

```bash
python3 simulation/run_sim.py \
  --sweep simulation/configs/validate_sweep.example.json \
  --csv data/processed/sim_validate_summary.csv
```

### 6.5. Exporting Per-Request Latency Traces (`--save-requests`)

To export detailed per-request timestamp logs for trace-driven analysis in Part 7, provide the `--save-requests` argument:

```bash
python3 simulation/run_sim.py \
  --sweep simulation/configs/validate_sweep.example.json \
  --csv data/processed/sim_validate_summary.csv \
  --save-requests data/processed/sim_validate_requests/
```

Each run generates a dedicated CSV file (e.g., `mech1_io40_r80_rep1_requests.csv`) recording scheduled timestamps, completion timestamps, service stage durations, and final request status.