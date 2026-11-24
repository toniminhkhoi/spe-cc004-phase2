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
| `GET /work?cpu_ms=<float>&io_ms=<float>` | `200 {"cpu_ms": <CPU time measured in the CPU thread, ms>, "io_ms": <io_ms>}` |
| missing or invalid `cpu_ms` / `io_ms` | `400 {"error": ...}` |
| `GET /health` | `200` + JSON: GIL state, C, process CPU time, requests per thread (used by `check_mechanism.py`) |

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
python check_mechanism.py --port <port> --cpu_ms <S> --duration <s> [--concurrency K]
```
This is a closed-loop saturation test: K client threads (default 2·C), `io_ms = 0`. It reports:
- the throughput X against the limits 1/S and C/S;
- the average number of cores the process used, (process CPU time) / (wall time);
- how many distinct kernel threads served requests.

**GIL-on control run**: run the same code with the GIL forced on. Without the GIL, X should be close to C/S and cores close to C (when C ≤ cores given). With the GIL, both should drop to about 1/S and 1 core.
```bash
PYTHON_GIL=1 python3.14t server.py --port <port> --threads <C>          # Linux
$env:PYTHON_GIL=1; python3.14t server.py --port <port> --threads <C>    # PowerShell
```

### Sample check (dev machine, NOT the official measurement machine)

Machine: Windows 10, Xeon X5650 (6 cores / 12 threads), Python 3.14.10 free-threaded, no core pinning. C = 4 and `cpu_ms` = 5 are test values only, not group decisions. Duration 5 s, K = 8.

| | GIL off | GIL on (`PYTHON_GIL=1`) |
|---|---|---|
| `sys._is_gil_enabled()` | False | True |
| mean server `cpu_ms` | 5.002 ms | 4.796 ms |
| throughput X | 767.3 req/s | 193.0 req/s |
| limit 1/S, C/S | 199.9, 799.7 req/s | 208.5, 833.9 req/s |
| speed-up X/(1/S) | 3.84 | 0.93 |
| avg cores used | 4.26 | 1.00 |
| distinct kernel threads | 4 | 4 |

With the GIL on there are still 4 OS threads, but only one runs Python code at a time.

**Note for the control run:** `cpu_ms` is wall-clock time measured inside the CPU thread. With the GIL on, it also counts time spent waiting for the GIL. In a GIL-on test with `cpu_ms=10`, the mean measured `cpu_ms` was 10.92 ms. So with the GIL on, `cpu_ms` is not a clean service time.

## Calibrating the CPU part

The CPU part is sized by **time**: a busy-wait on `time.perf_counter()` until S ms have passed. There is no loop count to tune. Calibration therefore means checking that the mean `cpu_ms` reported by the server matches the requested `cpu_ms`, and that its coefficient of variation is close to 1 (exponential distribution). `check_mechanism.py` reports the mean. In the sample check above, it was 5.002 ms for `cpu_ms=5`.

_(Fill in calibration results on the official measurement machine.)_
