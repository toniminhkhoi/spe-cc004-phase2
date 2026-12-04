# SPE-CC-004, Phase 2 (CO3007)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Repository of group SPE-CC-004, course CO3007 System Performance Evaluation, semester HK261.

> Keep this repository **Private**. The BkiTevSim license only allows personal use for studying CO3007.

## 1. The system we built

An asynchronous HTTP service built on an event loop, implemented with three concurrency
mechanisms, measured with an open-loop load generator, modelled in BkiTevSim, verified against
queueing formulas and validated against the measurements.

```
            open-loop Poisson load                       raw logs              summaries
 loadgen.py ─────────────────────────► service ──────► data/raw/ ──summarize.py──► data/processed/
 (CPUs 8-11)   GET /work?cpu_ms&io_ms  (CPUs 0,2,4,6)  (126 runs)                    │
                                       mech1 / mech2 / mech3                         ▼
 simulation/ (BkiTevSim queueing model) ◄── same arrival seeds ── analysis/run_analysis.py ──► validation
      ▲                                                                                       tables, charts
 verification/ (6 closed-form queueing models)
```

### 1.1 Service (the same contract in all three mechanisms)

Full contract: [docs/design/service-spec.md](docs/design/service-spec.md).

| Item | Value |
|---|---|
| Work request | `GET /work?cpu_ms=<S>&io_ms=<D>`: draw a CPU demand T ~ Exp(mean S), busy-wait until the thread has used T of CPU time, then wait D ms without holding a CPU thread, then reply `{"cpu_ms": ..., "io_ms": ...}` (`cpu_ms` is the wall time of the CPU phase) |
| Health | `GET /health`: mechanism state (threads, GIL or virtual threads, CPU clock) and `cpu_work_stats` (count and sums of the sampled and the consumed CPU time) |
| Configuration | `--port` / `PORT` and `--threads` / `THREADS` (required), `--host`, `--backlog` (default 511), `--extra_fields`; CLI overrides the environment, which overrides `.env` next to the server |
| Errors | 400 for missing or invalid parameters, 404 / 405 for other paths or methods |

### 1.2 Mechanisms

| Mechanism | Implementation | CPU servers c | How the CPU demand is timed | Folder |
|---|---|---|---|---|
| 1 Single thread | Python asyncio, one event loop, no executor | 1 | `time.thread_time()` | [services/mech1-single](services/mech1-single) |
| 2 Multiple kernel threads | Python 3.14t (GIL disabled), event loop + pool of 4 kernel threads | 4 | `time.thread_time()` | [services/mech2-kernel](services/mech2-kernel) |
| 3 Multiple virtual threads | Java 25, Spring Boot 4.2, Project Loom, 4 carrier threads | 4 | `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` through the FFM API | [services/mech3-virtual](services/mech3-virtual) |

The CPU phase stops on **thread CPU time**, not wall time, so a preempted thread still does its
full demand. Each folder has a `check_mechanism.py` (closed-loop saturation test) that shows the
mechanism is really active: GIL state, number of kernel or virtual threads used, cores used,
throughput against 1/S and c/S.

### 1.3 Load generator and measurement (`loadgen/`)

| File | Purpose |
|---|---|
| `loadgen.py` | One load level: Poisson arrivals on an absolute schedule (t_sched,i = t_sched,i-1 + G_i), open loop, `TCPConnector(limit=0)`, warm-up and measurement phases, CPU sampling of the service with psutil |
| `run_official_sweep.py` | The official 126-run protocol: shuffled (rate, repetition) plan, seed = base_seed + i, service pinned with taskset, restart after every overload run, JIT warm-up for mechanism 3 |
| `sweep.py` | Several load levels against one running service (development) |
| `summarize.py` | One summary row per run: R mean and percentiles, X, P_fail, U_cpu, send lag and arrival-gap CV |
| `check_timer.py` | Measures the real length of `asyncio.sleep` on the machine |
| `dev_server.py` | Test server for the scripts, not a measured service |

Official setup: Intel Core i7-13620H, Windows 11 + WSL2 Ubuntu 24.04.2 LTS, service on logical
CPUs 0, 2, 4, 6, load generator on CPUs 8-11; S = 10 ms, D = 0 and 40 ms,
λ = 20, 50, 80, 110, 200, 320, 440 req/s, 3 repetitions, warm-up 3 s, window 15 s, timeout 10 s,
base_seed 1000, `--spin-ms 2`. Details: report Sections 7 and 9.

### 1.4 Simulation (`simulation/`)

A discrete-event model on BkiTevSim (`bkitevsim/`, upstream, unmodified) with four logical
processes: arrival source, CPU station (c servers, FIFO, optional capacity K), I/O delay station
(infinite servers, fixed delay D) and metrics sink. After the I/O wait, a request goes back to
the CPU station in mechanisms 1 and 3 (the loop or a carrier must resume it) and leaves directly
in mechanism 2. Main files: `co_engine.py` (engine), `run_sim.py` (CLI), `test_sim.py` (9 tests).

### 1.5 Verification (`verification/`)

The simulator is run on M/M/1, M/M/1/K, M/M/∞, M/M/n/n, M/M/c, M/M/c/K and on the
CPU station + fixed delay structures, 10 replications each, and every 95% Student-t interval is
compared with the closed form (`theory.py`). Result: 127 of 129 interval checks and 49 of 49
exact checks pass (report Section 11).

### 1.6 Validation and analysis (`analysis/`)

`run_analysis.py` reads the raw runs (`ingest.py`, with quality flags for send lag and ΔCV),
runs the simulator with the same arrival seeds (`sim_bridge.py`), compares simulation with
measurement on the stable points (`validate.py`) and draws the charts (`charts.py`).
Pass rates of the calibrated model: mechanism 1 66.7%, mechanism 2 91.7%, mechanism 3 58.3%
(report Sections 12 to 14).

## 2. Repository structure

```
.
├── docs/
│   ├── design/service-spec.md   shared service contract and measurement machine
│   └── report/latex/            the Phase 2 report (main.tex, one file per section in sections/)
├── services/      mech1-single, mech2-kernel, mech3-virtual                    (Parts 1, 2, 3)
├── loadgen/       load generator, official sweep, summaries, MEASURING.md      (Part 4)
├── simulation/    BkiTevSim queueing model                                     (Part 5)
├── verification/  closed-form queueing models compared with the simulator      (Part 6)
├── analysis/      validation against measurements, statistics, charts          (Part 7)
└── data/
    ├── raw/<mech>/io<D>/   126 runs × 3 files: _requests.csv, _cpu.csv, _meta.json
    └── processed/          mech{1,2,3}_io{0,40}_summary.csv, bench_logs/ (calibration,
                            sweep configs, startup and restart logs), verification/,
                            part7-validation/ (uncalibrated), part7-validation-calibrated/ (official)
```

## 3. User manual

All commands run from the repository root. Measurements must run on Linux or WSL2 (on Windows
the thread CPU clock and `asyncio.sleep` have a resolution of about 15.6 ms). Keep the WSL2 clone
in the Linux home folder, not under `/mnt/c`.

### 3.1 Requirements

| Part | Needs |
|---|---|
| Mechanism 1, load generator | Python 3.10+; `pip install -r loadgen/requirements.txt` (aiohttp, psutil) |
| Mechanism 2 | free-threaded Python 3.14t (`uv python install 3.14t`); `python3.14t -c "import sys; print(sys._is_gil_enabled())"` must print `False` |
| Mechanism 3 | JDK 25; Maven Wrapper included (`./mvnw`, `mvnw.cmd` on Windows) |
| Simulation, verification | Python 3.10+, standard library only |
| Analysis charts | `pip install -r analysis/requirements.txt` (matplotlib) |
| Report | pdfLaTeX (MiKTeX or TeX Live) |

### 3.2 Start and check a service

```bash
# mechanism 1
taskset -c 0,2,4,6 python3 services/mech1-single/server.py --port 8081 --threads 1
# mechanism 2
taskset -c 0,2,4,6 python3.14t services/mech2-kernel/server.py --port 8082 --threads 4
# mechanism 3
(cd services/mech3-virtual && ./mvnw -q package -DskipTests)
taskset -c 0,2,4,6 java --enable-native-access=ALL-UNNAMED \
    -jar services/mech3-virtual/target/mech3-0.0.1-SNAPSHOT.jar --port 8083 --threads 4

curl "http://127.0.0.1:8081/work?cpu_ms=10&io_ms=40"
curl http://127.0.0.1:8081/health
taskset -c 8,9,10,11 python3 services/mech1-single/check_mechanism.py --port 8081 --cpu_ms 10 --duration 5
```

Start a service after `ulimit -n $(ulimit -Hn)` so that overload is not limited by file
descriptors. For mechanism 2, `PYTHON_GIL=1` gives the GIL-on control run. Find the service PID
with `/health` (field `pid`, mechanism 1), `pgrep -f mech2-kernel/server.py` or
`pgrep -f "java.*mech3"`.

### 3.3 Measure

One load level (keep the URL in double quotes):

```bash
python3 loadgen/loadgen.py --url "http://127.0.0.1:8082/work?cpu_ms=10&io_ms=40" \
    --rate 200 --duration 15 --warmup 3 --timeout 10 --seed 1000 --spin-ms 2 \
    --service-pid <PID> --cpu-interval 0.5 --pin-cpus 8,9,10,11 \
    --out-dir data/raw/test --tag mech2_io40_r200_rep1
python3 loadgen/summarize.py data/raw/test --csv data/raw/test/summary.csv
```

The official sweep (starts, pins and restarts the services itself):

```bash
python3 loadgen/run_official_sweep.py all --dry-run   # print the shuffled plan and restart points
python3 loadgen/run_official_sweep.py mech2           # or mech1, mech3, all
```

A run is usable when `gap_sent_cv` is close to `gap_sched_cv` and `lag_p99` is small compared
with the service time. Step-by-step protocol for the three mechanisms: [loadgen/MEASURING.md](loadgen/MEASURING.md).

### 3.4 Simulate and verify

```bash
python3 -m unittest simulation/test_sim.py -v
python3 simulation/run_sim.py --sweep simulation/configs/validate_sweep.example.json \
    --csv data/processed/sim_validate_summary.csv

python3 -m unittest verification/test_theory.py -v
python3 verification/run_verify.py --config verification/configs/verify.json \
    --out data/processed/verification --jobs 8
```

### 3.5 Validate

```bash
python3 -m unittest analysis/test_analysis.py -v
python3 analysis/run_analysis.py --config analysis/configs/analysis.json \
    --raw-dir data/raw --run-sim --sim-dir simulation \
    --sim-overrides analysis/configs/calibrated_overrides.json \
    --out-dir data/processed/part7-validation-calibrated
```

Without `--sim-overrides` and with `--out-dir data/processed/part7-validation` the same command
gives the uncalibrated results. To check the official results without running the simulator,
use the committed simulation output and write to a separate folder:

```bash
python3 analysis/run_analysis.py --config analysis/configs/analysis.json --raw-dir data/raw \
    --sim-csv data/processed/part7-validation-calibrated/sim_matched_summary.csv \
    --sim-overrides analysis/configs/calibrated_overrides.json \
    --out-dir data/processed/part7-repro
```

Main outputs: `runs_measured.csv` (126 runs with quality flags), `aggregate_measured.csv`
(95% CIs), `validation_comparison.csv`, `validation_summary.md`, `charts/`.

### 3.6 Other tests

```bash
python3 -m unittest discover -s services/mech1-single -v
(cd services/mech3-virtual && ./mvnw test)
```

### 3.7 Build the report

```bash
cd docs/report/latex
pdflatex main.tex && pdflatex main.tex     # twice, so references are filled
```

Use pdfLaTeX, not XeLaTeX (Vietnamese names use the T5 font encoding).

## 4. Where the required items are

| Required item (assignment Section 6.2) | Where |
|---|---|
| Architecture and class diagrams | report Section 8 |
| Workload description | report Section 7 |
| Experiment description | report Section 9 |
| Verification | report Section 11 |
| Validation and evaluation | report Sections 12 to 14 |
| User manual | report Section 15 and Section 3 of this README |

## 5. Members

| No. | Member | Student ID | Part |
|---|---|---|---|
| 1 | Nguyễn Tuấn Ngọc | 2352815 | Phase 1 design; Phase 2 final review |
| 2 | Nguyễn Lê Khải Tú | 2453384 | Phase 1 design; Phase 2 final review |
| 3 | Bế Nguyễn Đăng Khoa | 2352548 | Part 2: mechanism 2 |
| 4 | Huỳnh Vỹ Quốc | 2353025 | Part 1: mechanism 1 |
| 5 | Phạm Lê Minh Khôi | 2352622 | Part 4: load generator and measurement |
| 6 | Trịnh Võ Minh Tuấn | 2453370 | Part 3: mechanism 3 |
| 7 | Nguyễn Tuấn Kiệt | 2352652 | Part 6: verification |
| 8 | Trần Anh Quân | 2353014 | Part 7: validation and analysis |
| 9 | Trần Đức Phú | 2452971 | Part 5: simulation model |
