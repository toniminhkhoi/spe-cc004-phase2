# Mechanism 2: Multiple kernel threads (Part 2)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Platform: **free-threaded Python 3.14** (`python3.14t`, no GIL, PEP 779). Standard library only.

| File | Role |
|---|---|
| `server.py` | The service |
| `check_mechanism.py` | Checks that the mechanism really runs in parallel (GIL state, cores used, throughput at saturation) |

## Interface (same as all mechanisms)

| Request | Response |
|---|---|
| `GET /work?cpu_ms=<float>&io_ms=<float>` | `200 {"cpu_ms": <wall-clock duration of the CPU part, ms>, "io_ms": <io_ms>}` |
| missing or invalid `cpu_ms` / `io_ms` | `400 {"error": ...}` |
| `GET /health` | `200` + JSON: GIL state, C, `thread_time()` tick, process CPU time, requests per thread, `cpu_work_stats` (used by `check_mechanism.py`) |

### How the CPU part works

Each request draws S ~ Exp(`cpu_ms`) and busy-waits until **its thread has consumed S ms of CPU time** (`time.thread_time()`). This makes S a fixed amount of work (service demand). If the thread is preempted, it keeps working until it has really done S ms of work. Stopping on the wall clock (`perf_counter`) instead would let preempted threads "finish" early, so throughput could exceed the physical limit when C > cores.

The `cpu_ms` returned is the **wall-clock** duration of the CPU part (`perf_counter`), same as mechanism 1. It equals S when the thread is never preempted, and is larger when the thread had to wait for a core. The CPU time actually consumed is summed in `/health` → `cpu_work_stats` (same keys as mechanism 1: `count`, `target_ms_sum`, `target_ms_sq_sum`, `cpu_ms_sum`, `cpu_ms_sq_sum`).

**Linux only for measurements.** On Windows, `thread_time()` advances in ~15.6 ms ticks, so every busy-wait is rounded up to a whole tick and S is no longer exponential. The service measures the tick at startup and prints a warning when it is 1 ms or more.

With `--extra_fields`, `/work` also returns `cpu_wait_ms` (time waiting for a free CPU thread) and `worker` (native thread id). These fields are a proposal. **Off by default** until the group agrees.

## Parameters

| Parameter | Passed via | Meaning |
|---|---|---|
| `--port` / `PORT` | CLI / env | HTTP port. Required, no default |
| `--threads` / `THREADS` | CLI / env | C, the number of CPU kernel threads. Required, no default |
| `--host` / `HOST` | CLI / env | Bind address, default `127.0.0.1`. Use `0.0.0.0` if the load generator runs on another machine |
| `--backlog` / `BACKLOG` | CLI / env | TCP listen backlog, default 511 (same as Node.js `http`, mechanism 1) |
| `--extra_fields` / `EXTRA_FIELDS=1` | CLI / env | See above |
| `--env_file` | CLI | Load `KEY=VALUE` lines from this file. Default: `.env` next to `server.py`, if it exists (template: [.env.example](.env.example)) |
| `cpu_ms`, `io_ms` | query string | Mean CPU time S and I/O wait D_io, in ms |

## Installation

Python 3.14 free-threaded build:

- **Windows:** `pymanager install 3.14t`, then run `python3.14t`.
- **Linux / WSL:** `uv python install 3.14t`. Run it with `uv run --python 3.14t python ...`, or call the path printed by `uv python find 3.14t`.

Check the install:
```bash
python3.14t -c "import sys; print(sys.version); print(sys._is_gil_enabled())"   # must print False
```

## Running

```bash
python3.14t server.py --port <port> --threads <C>
# or: copy .env.example to .env (next to server.py), fill it in and execute:
python3.14t server.py
```
Priority order: CLI argument, then a variable already set in the shell, then the `.env` file. `PYTHON_GIL` cannot go in `.env`, because Python reads it before `server.py` runs. Set it in the shell instead.

At startup the service prints `sys._is_gil_enabled()`, after all imports. It must be `False`. If a C extension re-enables the GIL, the service prints a warning.

With core pinning (the same core layout must be used for all 3 mechanisms):
```bash
# Linux: service on cores 0..k-1, load generator on the other cores
taskset -c 0-<k-1> python3.14t server.py --port <port> --threads <C>
```
On Windows, use `cmd /c start "mech2" /affinity <hex mask> python3.14t server.py ...` instead. The machine has Hyper-Threading, so logical CPUs 2i and 2i+1 are usually the same physical core.

Measure with the shared load generator, for example the demo one:
```bash
node loadgen.js --lambda <λ> --duration <s> --cpu_ms <S> --io_ms <D_io> --mechanism mech2_python --port <port> --out <csv>
```

## Checking the mechanism (do this before measuring)

```bash
python check_mechanism.py --port <port> --cpu_ms <S> --duration <s> [--concurrency K] [--cores k]
```
This is a closed-loop saturation test: K client threads (default 2·C), `io_ms = 0`. It reports:
- S = mean CPU time actually consumed per request, its coefficient of variation (≈ 1 for exponential), and the mean wall-clock `cpu_ms`;
- the throughput X against the limits 1/S, C/S and, with `--cores`, min(C, cores)/S;
- the average number of cores the process used, (process CPU time) / (wall time);
- how many distinct kernel threads served requests.

X must never exceed min(C, cores)/S.

**GIL-on control run**: run the same code with the GIL forced on. Without the GIL, X should be close to min(C, cores)/S. With the GIL, X should drop to about 1/S and cores used to about 1.
```bash
PYTHON_GIL=1 python3.14t server.py --port <port> --threads <C>          # Linux
```

### Sample check (dev machine, NOT the official measurement machine)

Machine: WSL 2 Ubuntu 26.04 on Windows 10, Xeon X5650 (6 cores / 12 threads, Hyper-Threading on), Python 3.14 free-threaded via uv. Service pinned with `taskset -c 0-3` (4 virtual CPUs), client on CPUs 4–11. `cpu_ms` = 10 and the C values are test values only, not group decisions. Duration 8 s, K = 2·C.

| | A: C = 4, GIL off | B: C = 8, GIL off | C: C = 4, GIL on |
|---|---|---|---|
| `sys._is_gil_enabled()` | False | False | True |
| `thread_time()` tick | 0.0011 ms | 0.0011 ms | 0.0010 ms |
| S (CPU consumed), CV | 10.028 ms, 0.993 | 9.858 ms, 1.008 | 9.944 ms, 1.008 |
| mean wall `cpu_ms` | 10.279 ms | 19.936 ms | 20.716 ms |
| throughput X | 381.7 req/s | 388.2 req/s | 94.7 req/s |
| limit min(C, cores)/S | 398.9 req/s | 405.8 req/s | 402.3 req/s |
| speed-up X/(1/S) | 3.83 | 3.83 | 0.94 |
| avg cores used | 3.99 | 3.99 | 1.02 |
| distinct kernel threads | 4 | 8 | 4 |

- A: 4 threads on 4 cores run in parallel. Wall `cpu_ms` ≈ S because threads are rarely preempted.
- B: 8 threads share 4 cores. Each thread gets about half a core, so wall `cpu_ms` ≈ 2·S, and X stays at the 4-core limit, not 8/S.
- C: with the GIL on there are still 4 OS threads, but only one runs Python code at a time, so X ≈ 1/S.

## Calibrating the CPU part

The CPU part is sized by **CPU time**: a busy-wait on `time.thread_time()` until S ms of CPU have been consumed. There is no loop count to tune. Calibration means checking, with `check_mechanism.py` on the measurement machine:
- the `thread_time()` tick is far below 1 ms;
- the mean CPU consumed matches the requested `cpu_ms`;
- its coefficient of variation is close to 1 (exponential distribution).

In the sample check above: 10.028 ms consumed for `cpu_ms=10`, CV = 0.993.

_(Fill in calibration results on the official measurement machine.)_
