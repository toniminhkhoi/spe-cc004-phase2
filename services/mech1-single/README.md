# Mechanism 1 Single thread

**Vietnamese manual:** [README.vi.md](README.vi.md)

Python 3.10+ standard-library service: one process, one asyncio event loop, no CPU executor or child worker. CPU work samples an exponential demand and stops on `time.thread_time()`. I/O waits use `asyncio.sleep`. The default work response is exactly `cpu_ms` and `io_ms`; response `cpu_ms` is elapsed wall time of the CPU phase, not consumed CPU demand or HTTP latency. [Group contract](../../docs/design/service-spec.md).

## Run and check

```bash
python3 services/mech1-single/server.py --port 8081 --threads 1
curl 'http://127.0.0.1:8081/work?cpu_ms=10&io_ms=40'
python3 services/mech1-single/check_mechanism.py --port 8081 --cpu_ms 10 --duration 10
```

`PORT` and `THREADS` are mandatory via environment/.env or CLI; mechanism 1 accepts THREADS=1 only. CLI overrides the environment, which overrides `.env` beside the server. `.env.example` lists settings. Host/backlog/seed are configurable; extra fields are disabled for shared measurements. `--threads` belongs only to the server, never to diagnostic clients.

Health includes CPU-work moments for calibration. `cpu_service_ms` is consumed thread CPU time; `cpu_phase_ms` is elapsed wall time. I/O-only roundtrip includes network/scheduling overhead. Polling/clock accounting can overshoot sampled demand, so calibrate the actual runtime/machine.

## Measurement pipeline on Linux or WSL

Install aiohttp and psutil for the shared load generator, fetch origin, and choose disjoint service/client CPU masks using topology:

```bash
git fetch origin
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/smoke.example.json --dry-run
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/smoke.example.json
```

The smoke config runs 8 short functional cases and writes `data/raw/mech1-smoke-v1` plus `data/processed/mech1-smoke-v1`. `pilot.example.json` is a longer development experiment writing `mech1-thread-cpu-v1`. Neither is an approved final comparison. Output already exists: choose a new config name/out_dir; the runner refuses overwrite. It uses the Part 4 scripts unchanged at a recorded commit or from `--loadgen-dir`; source snapshots exclude private `.env` files. Failures identify a log file.

## Analysis and tests

Use a separate environment with `requirements-analysis.txt`:

```bash
python3 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r services/mech1-single/requirements-analysis.txt
.venv-analysis/bin/python services/mech1-single/analyze_pilot.py data/processed/mech1-smoke-v1 --plot
python3 -m unittest discover -s services/mech1-single -v
MECH1_RUN_INTEGRATION=1 python3 -m unittest discover -s services/mech1-single -v
```

Windows analysis uses `.venv-analysis\Scripts\python.exe`; measurement remains on Linux. The opt-in integration test requires aiohttp/psutil/scipy, chooses a fresh output and free port, and checks the real runner, calibration, checker, sweep, schema, hashes, overwrite refusal and analyzer. Matplotlib additionally exercises plot export. Default tests skip this longer Linux test explicitly.

Analysis retains failed runs, flags timing/data problems and computes per-replication CIs. Undefined latency produces `nan` and an absent CI, not a fabricated estimate. Overload describes a finite horizon, not a stationary M/M/1 mean. Historical wall-clock-busy-wait data in mech1-pilot/mech1-revised does not validate the new CPU-time workload. See the [Part 1 report](../../docs/report/mech1-report.vi.md) and Vietnamese manual for the handoff and data status.
