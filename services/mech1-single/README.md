# Mechanism 1 Single thread

**Vietnamese manual:** [README.vi.md](README.vi.md)

Python 3.10+ standard-library HTTP service. A single asyncio event loop executes the CPU phase inline, followed by asynchronous I/O waiting. No CPU executor, process pool, or background worker is created by the service.

```bash
python3 services/mech1-single/server.py --port 8081 --threads 1
curl 'http://127.0.0.1:8081/work?cpu_ms=10&io_ms=40'
python3 -m unittest discover -s services/mech1-single -v
python3 services/mech1-single/check_mechanism.py --port 8081 --cpu_ms 10 --duration 10
```

The CPU parameter is the mean of an exponential duration distribution, matching mechanism 2. The response reports elapsed CPU-phase wall time, not consumed processor time. The default response contains only `cpu_ms` and `io_ms`; `--extra_fields` adds the native `worker` identity. No CPU queue-time field is fabricated for the event loop.

Configuration: required `--port`/`PORT`, optional `--host`/`HOST`, `--backlog`/`BACKLOG`, `--extra_fields`/`EXTRA_FIELDS`, `--env_file`, and CPU RNG `--seed`. CLI overrides environment, which overrides the optional `.env` file beside the server. HTTP/1.1 keep-alive is supported; chunked request bodies are rejected.

On Linux/WSL, install aiohttp and psutil for the shared load generator, fetch `origin/loadgen`, and run `python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/pilot.example.json`. Use `--dry-run` first and choose CPU masks for your topology. This runs a development pilot, not an approved final experiment. Existing pilot outputs must be archived before rerunning. See the Vietnamese manual for the full protocol, affinity setup, data locations, assumptions and limitations.

The runner uses the unmodified Part 4 sweep and records immutable source snapshots and metadata. Optional `calibrate.py` records low-load CPU-phase mean/CV and I/O-only HTTP roundtrip. Analysis accepts an experiment directory and uses its actual workload/replication metadata: `analyze_pilot.py data/processed/mech1-revised --plot` with dependencies from `requirements-analysis.txt`. Overload results describe a finite horizon, not a stationary M/M/1 mean. See the [integration proposal](../../docs/design/service-spec.md) and Vietnamese manual for the full handoff.

Group contract: PORT and THREADS are required (environment/.env or equivalent CLI); mechanism 1 accepts THREADS=1 only. The measurement config disables extra_fields and writes to mech1-contract-v1. Historical mech1-revised measurements had diagnostics enabled and do not certify the finalized two-field benchmark contract. Numeric workload settings are still proposals.
