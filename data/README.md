# Data

**Tiếng Việt:** [README.vi.md](README.vi.md)

All official measurements: 3 mechanisms × 2 workloads ($D$ = 0 and 40 ms) × 7 rates × 3
repetitions = 126 runs, on the Intel i7-13620H machine (see the report, Section 9).

## raw/ (committed)

One folder per mechanism and workload, `raw/<mech>/io<D>/`, and per run the three files
written by `loadgen.py`: `<mech>_io<D>_r<rate>_rep<k>_requests.csv`, `_cpu.csv` and
`_meta.json` (126 runs × 3 files = 378 files, ~36 MB total). Collected with
[loadgen/run_official_sweep.py](../loadgen/run_official_sweep.py).

## processed/ (committed)

| Path | Content |
|---|---|
| `mech{1,2,3}_io{0,40}_summary.csv` | `loadgen/summarize.py` output, one row per run (126 runs) |
| `bench_logs/` | calibration and evidence: `check_mechanism.py` and `check_timer.py` logs, `/health` snapshots, service startup and post-overload restart event logs (`*_startup.log`, `*_events.log`), CPU topology, `--spin-ms` check, fixed-delay run, the six sweep configurations |
| `part7-validation/` | validation against the uncalibrated model, with charts |
| `part7-validation-calibrated/` | validation against the calibrated model (official), with charts |
| `verification/` | Part 6 verification runs and checks |
