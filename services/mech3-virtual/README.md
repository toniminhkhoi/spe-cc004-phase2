# Mechanism 3: Multiple virtual threads (Part 3)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Platform: **Java 25 + Spring Boot 4.2 + Project Loom** (`spring.threads.virtual.enabled=true`).

| File | Role |
|---|---|
| `src/main/java/com/spe/mech3/Mech3Application.java` | Startup, CLI / env / `.env` config, Loom carrier parallelism (`THREADS`) |
| `src/main/java/com/spe/mech3/WorkController.java` | `GET /work`, `GET /health`, JSON error handling (`400`/`404`/`405`) |
| `src/test/java/com/spe/mech3/WorkControllerTest.java` | Contract & config unit/integration tests |
| `check_mechanism.py` | Closed-loop saturation & virtual-thread verification |

## Interface (same as all mechanisms)

| Request | Response |
|---|---|
| `GET /work?cpu_ms=<float>&io_ms=<float>` | `200 {"cpu_ms": <elapsed CPU-phase wall ms via System.nanoTime()>, "io_ms": <io_ms>}` |
| missing or invalid `cpu_ms` / `io_ms` | `400 {"error": ...}` |
| `GET /health` | `200` + JSON: runtime, `virtual_threads_enabled`, `threads`, `process_cpu_s`, `wall_s` (`System.nanoTime()`), virtual-thread counts, `cpu_work_stats` (count and sums of the sampled target and of the CPU time actually used, in ms; same keys as mechanisms 1 and 2) |

With `--extra_fields` / `EXTRA_FIELDS=1`, `/work` also returns `worker` (virtual thread id) and `is_virtual`. **Off by default** in shared measurements.

## Parameters

| Parameter | Passed via | Meaning |
|---|---|---|
| `--port` / `PORT` | CLI / env | HTTP port (`1..65535`). Required, no default |
| `--threads` / `THREADS` | CLI / env | `c`, Loom carrier-thread parallelism (`jdk.virtualThreadScheduler.parallelism`). Required, no default |
| `--host` / `HOST` | CLI / env | Bind address, default `127.0.0.1` |
| `--backlog` / `BACKLOG` | CLI / env | TCP listen backlog (`server.tomcat.accept-count`), default `511` |
| `--extra_fields` / `EXTRA_FIELDS=1` | CLI / env | Enable diagnostic fields on `/work` (default off) |
| `--seed` / `SEED` | CLI / env | Optional RNG seed for exponential CPU sampling |
| `--env_file` | CLI | Load `KEY=VALUE` lines from this file (default: `.env` if present; template: [.env.example](.env.example)) |

Priority order: CLI argument > shell environment variable > `.env` file.

## Installation

- **JDK**: Java 25 (tested on OpenJDK `25.0.5.1`).
- **Build tool**: Maven Wrapper (`./mvnw`, included in this directory; no global `mvn` required).

Run automated tests:
```bash
cd services/mech3-virtual
./mvnw test
```

## Running

```bash
cd services/mech3-virtual
./mvnw spring-boot:run -Dspring-boot.run.arguments="--port 8080 --threads 4"
# or copy .env.example to .env, edit PORT/THREADS, and run:
./mvnw spring-boot:run
```

With core pinning on Linux (using the shared `c = 4` core layout):
```bash
taskset -c 0,2,4,6 ./mvnw spring-boot:run -Dspring-boot.run.arguments="--port 8080 --threads 4"
```

> **Windows local dev:** use `mvnw.cmd` instead of `./mvnw` (note that `clock_gettime` is POSIX-only, so Windows local dev falls back to `System.nanoTime()`; run official measurements on Linux/WSL2).

## Checking the mechanism (do this before measuring)

```bash
python3 check_mechanism.py --port 8080 --cpu_ms 10 --duration 5 --warmup 2
```

This runs a JIT warm-up followed by a closed-loop saturation test (`K = 2*C` concurrent clients, `io_ms = 0`) and reports throughput `X` against `1/S` and `C/S`, average cores used, virtual-thread request counts, and S with its CV. S is the CPU time actually used per request, from `cpu_work_stats` in `/health`. The mean of the `cpu_ms` replies is printed only for reference: it is wall time, so it is larger than S whenever carriers wait for a core (for example more carriers than cores).

### Sample check (local dev machine, NOT the official measurement machine)

Java `25.0.5.1`, Spring Boot `4.2.0`, `THREADS = 4`, `cpu_ms = 10`, `io_ms = 0`, `K = 8`, `warmup = 2 s`, `duration = 5 s` (taken with the earlier script, which used the mean of `cpu_ms` as S):

- `virtual_threads_enabled`: `True` (`1798` virtual-thread requests, `0` non-virtual)
- `mean server cpu_ms (S)`: `10.351 ms` (`CV = 0.981`, expected `~ 1.0` for exponential)
- `throughput X`: `358.3 req/s` (`1/S = 96.6`, `C/S = 386.4`, speed-up `3.71x`)
- `avg cores used`: `4.14`

## Warm-up

The JVM JIT compiler optimizes hot paths during the first 1–2 seconds of load. Both `check_mechanism.py` (`--warmup 2`) and the shared Part 4 load generator (`--warmup`) tag and exclude the warm-up window from measurement summaries.

## Calibrating the CPU part

In OpenJDK, `ThreadMXBean.getCurrentThreadCpuTime()` returns `-1` on virtual threads. `WorkController` therefore reads `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` via Java 25's FFM API (`java.lang.foreign`, with `--enable-native-access=ALL-UNNAMED` configured in `pom.xml`) so the busy-wait measures actual OS carrier-thread CPU time rather than wall time, while `System.nanoTime()` (Java's equivalent of Python `time.perf_counter()`) records the elapsed wall time returned in `cpu_ms` and `/health` (`wall_s`), and `check_mechanism.py` reports `perf_counter` wall time alongside process CPU time. Calibration checks that the mean CPU time used per request (`cpu_work_stats`) matches `S` and `CV ≈ 1.0`. With 4 carriers on 4 cores the wall-time mean of `cpu_ms` is close to it (`10.351 ms`, `CV = 0.981` above); with 8 carriers on 4 cores the wall-time mean was 18.7 ms while the CPU time used stayed at 9.9 ms, so only the CPU-time value is S.
