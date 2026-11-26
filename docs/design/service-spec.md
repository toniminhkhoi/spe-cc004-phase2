# Service contract and handoff between parts

**Tiếng Việt:** [service-spec.vi.md](service-spec.vi.md)

Status: **service contract as provided by the group**, based on `origin/mech2` commit `16ef18b` and `origin/mech1` commit `5bb8e4e`. Mechanisms 1 and 2 use Python, mechanism 3 uses Java. CPU, I/O, endpoint and JSON follow the group announcement. The values of S, D, λ, the measurement machine and run lengths are still proposals, not parameters the group has approved. The Part 1 branch does not change the source of mechanisms 2 or 3.

This file lives on `main` so all three mechanisms and the load generator use one copy. See [Changing the contract](#changing-the-contract).

## Scope and basis in the assignment

PDF `hk261_BKsyspeEvsim.pdf`, section 2.1 page 2, requires six queueing models. Section 5.1 pages 8–9 requires event control, causality and simulation time. Section 6.2 page 9 requires architecture, class diagrams, workload, experiments, validation/evaluation and a manual. The three HTTP services are the group's design for collecting measured data for validation. They do not replace the simulator.

Goal: compare latency, throughput and CPU when the same kind of work runs under the three mechanisms. The HTTP measurement boundary covers client/OS/socket waiting, the execution queue, the CPU phase, the I/O wait and sending the response. Runtime and HTTP overhead differ between languages. This is a confounding factor that must be reported: the same API does not guarantee that only the mechanism differs.

## Required contract for the comparison

| Property | Service contract from the group |
|---|---|
| Work endpoint | `GET /work?cpu_ms=<S_ms>&io_ms=<D_ms>` |
| Health check | `GET /health` returns HTTP 200; the JSON may differ by runtime |
| HTTP | HTTP/1.1, keep-alive, GET without a request body |
| Input | Two finite non-negative numbers; same names and units |
| CPU | Sample T_ms ~ Exponential(mean=S_ms), busy-wait until **the thread has used T_ms of CPU time** (Python `time.thread_time()`, Java must verify a CPU clock supported on virtual threads; see the note below). Do not stop on wall time: while a thread is paused by the OS or the GIL, wall time keeps running but the work is not done |
| CPU equal to 0 | Do not sample the exponential distribution |
| Order | CPU first, then the I/O wait, then send the JSON |
| I/O | The wait does not hold a CPU worker; fixed requested duration D_ms |
| Default response | `200 {"cpu_ms": <elapsed CPU-phase ms>, "io_ms": <requested D_ms>}` |
| Missing or invalid input | HTTP 400 with an `error` field; the message text is not compared |
| Other path / method | 404 / 405 |
| Required configuration | `PORT`, `THREADS` via environment or `.env`; the equivalent CLI options are supported as in mechanism 2. Part 1 requires `THREADS=1` and has no default when it is missing |
| Diagnostics | `worker` and `cpu_wait_ms` are off in the shared measurements; `/work` returns only the two agreed fields |

`cpu_ms` in the response is the elapsed (wall) time of the CPU phase, not pure CPU time and not the HTTP response time. Without descheduling it approximates T up to clock resolution and polling overhead; the difference shows how long the thread waited for a core or the GIL during the CPU phase. This unit and meaning must be used consistently to keep the current workload. A sample T can be shorter or longer than S. I/O is only simulated with a timer; there is no real database, disk or external network operation.

`cpu_wait_ms` is not a shared field yet: mechanism 2 measures it from submission to the executor, while mechanism 1 cannot observe the whole event-loop wait with a timestamp at the start of the handler. A missing field means "not measured" and must not be filled with 0. Part 1 rejects repeated parameters and invalid framing more strictly than mechanism 2; valid benchmark requests are not affected. The compatibility test only checks the work path and the core schema. It does not prove the HTTP stacks are fully equivalent.

## Workload proposed by Part 1

| Parameter | Value and reason |
|---|---|
| S | 10 ms; increases the margin over the millisecond jitter seen in the 5 ms pilot |
| D | 0 ms to isolate CPU; 40 ms for a case where the I/O wait is four times S |
| λ for Part 1 | 20, 50, 80, 110 requests/s; nominal ρ 0.2, 0.5, 0.8, 1.1 |
| Development run length | Warm-up 3 s, measure 15 s, 3 repetitions; convergence near saturation is not yet shown |
| Arrivals | Open-loop Poisson, using `loadgen.py`/`sweep.py` from Part 4 unchanged |
| Arrival seed | `base_seed + i` in the original sweep order; same base_seed/rates/repetitions/shuffle for all three mechanisms |
| CPU seed | Configurable, but the sequence is not guaranteed to match across runtimes; report the measured distribution |
| λ ≥ 1/S | Finite overload runs for Part 1; no steady-state M/M/1 confidence interval |

Once a machine with c cores for CPU work is chosen, the group should use one set of absolute λ values that covers both the region near 1/S and near c/S, so that not only mechanism 1 saturates. Do not use a separate λ set per mechanism and then compare points at different loads directly. Choose c from the shared number of physical cores and the workload, not from the number of virtual threads created. Part 1 keeps one worker even when given several cores. Every run must record affinity, topology, runtime, GIL/carrier state where relevant, and the source of the configuration.

## CPU thread count c and shared λ levels

c is taken from the current code of each mechanism:

| Mechanism | c | Source |
|---|---|---|
| 1 Single thread | 1 | `THREADS=1` required in the Part 1 code (`origin/mech1`) |
| 2 Kernel threads | 4 | `THREADS=4` in `services/mech2-kernel/.env.example` and the sample check with C = 4 (`origin/mech2`) |
| 3 Virtual threads | 4 carrier threads (proposed) | Code exists on origin/mech3; confirm the carrier budget. Proposed equal to mechanism 2 so both multi-threaded mechanisms have the same core budget |

With S = 10 ms, the nominal saturation point is 1/S = 100 req/s for mechanism 1 and c/S = 400 req/s for mechanisms 2 and 3.

Shared λ levels (proposed): apply the ρ levels already used by Part 1 (0.2, 0.5, 0.8, 1.1) to both capacities, then merge:

| Capacity | λ (req/s) |
|---|---|
| 1/S = 100 | 20, 50, 80, 110 |
| c/S = 400 | 80, 200, 320, 440 |
| **Shared levels** | **20, 50, 80, 110, 200, 320, 440** |

All three mechanisms run the full set with the same `base_seed`, `repetitions` and `shuffle`. At λ ≥ 200, mechanism 1 is heavily overloaded (ρ from 2 to 4.4): the results only describe finite runs and there will be many timeouts. Set `--timeout` and `ulimit -n` high enough (see `loadgen/MEASURING.md`).

If the group changes c, S or the ρ levels, recompute this table.

## Mapping for Part 5 (simulation)

- Arrivals: the planned Poisson schedule and the actual send times can differ; check jitter before assuming Poisson arrivals at the server.
- CPU: one non-preemptive server per request in Part 1; c workers in Part 2, but throughput is also limited by cores and scheduling. Do not assume the worker count equals the effective capacity.
- The fixed I/O wait is a deterministic delay station, which can be described as M/D/∞ if its input meets the M assumption; it is not M/M/∞. In a composed system the internal arrivals are not necessarily Poisson, so the Kendall name of each station is an assumption to check.
- Part 1: CPU work blocks the event loop, so the callback that sends the response after I/O can also wait for another request's CPU work. A model that only adds `R_CPU + D` can miss this delay.
- The TCP backlog is the queue of connections waiting to be accepted, not the capacity K of the job queue. None of the three services has a job limit K in the contract; the finite models in the assignment need separate tests with clearly defined admission/drop.
- The six standard queueing models are verified independently. Do not force the real services into all six models just because the assignment requires them in the simulator.
- The DES uses timestamps/virtual time managed by the dispatcher; do not insert busy-waits or real `asyncio.sleep` calls to advance simulation time.

## Handoff by role

| Part | Receives from Part 1 | Must return or agree on |
|---|---|---|
| 2 Kernel threads | API, workload, metadata and measurement rules | Confirm the clock, GIL off, c and the same client settings; replace the old `node loadgen.js` example with the Part 4 tools when integrating |
| 3 Virtual threads | Same endpoint, CPU/I/O distributions and default schema | Check that virtual threads are really used and the carrier/core budget; do not treat the number of virtual threads as the number of CPU servers |
| 4 Load generation | Sweep config in the existing schema, PID, URL with the full query, optional worker | Agree on the arrival schedule, seed, keep-alive, timer, lag/CV and how X is computed; never send `/work` without its parameters |
| 5 Simulation | CPU calibration, requested D, per-request R and health/timer information | A causal model that reflects the event loop; time and unit mapping; virtual clock |
| 6 Verification | CPU-only baseline assumptions and the scope of the service tests | Verify all six models against formulas/traces; HTTP unit tests do not replace this |
| 7 Validation and analysis | Raw CSV, metadata, summary, per-run CI, quality flags | Check convergence, comparison conditions, timeouts, simulation error and the three-mechanism plots |
| Report assembly | Part 1 diagrams, workload, results and user manual | Combine with Phase 1, simulator class diagrams, validation and group documents; do not present pilot data as final results |

## Outputs and quality checks

Request/CPU CSVs and `_meta.json` keep the Part 4 schema unchanged. Each Part 1 package adds `plan.json`, the sweep JSON, calibration, evidence of a single worker, source hashes, a raw manifest, a per-run table, CIs and quality flags. Theoretical values are recorded separately and never replace measurements. Errors and failed runs stay in the tables and are not silently dropped.

Run screening thresholds (engineering choices, not a statistical test given by the assignment). ρ = λ·S/c is the nominal load from the planned λ:

| Load | `lag_p99` | \|CV_sent − CV_scheduled\| |
|---|---|---|
| ρ < 1 (below saturation) | ≤ 0.1·S | ≤ 0.1 |
| ρ ≥ 1 (overload) | ≤ 0.01·R_mean (proposed, group to confirm) | ≤ 0.1 |

Why two rules: in overload the generator keeps hundreds of connections open (N = λ·R), and handling bursts of responses delays some sends by a millisecond or two. Compared with S this fails 0.1·S, but compared with the response time it is negligible, so it does not change the result. Measured on the proposed machine (mechanism 2, c = 4, S = 10 ms, D = 40 ms, `--spin-ms 2`, 24/11/2026):

| λ | ρ | `lag_p99` | R_mean | lag / R |
|---|---|---|---|---|
| 320 | 0.8 | 0.15 ms | 62 ms | 0.2% |
| 440 | 1.1 | 1.59 ms | 1879 ms | 0.08% |

Without `--spin-ms`, λ = 320 gave `lag_p99` 1.21 ms (fails 0.1·S), because the WSL2 timer was coarser that day. Use `"spin_ms": 2` in the shared sweep config and recheck it on the measurement machine before each session. Even when a run passes, the actual offered rate, warm-up, tail sample size and other validation conditions still need checking. CIs for overload cases only describe finite runs of the same length; they do not estimate a steady-state expectation.

## Shared measurement machine

The Part 1 test machine reports only two physical cores in its WSL topology. With one core reserved for the load generator, the service has one core left, which cannot demonstrate CPU parallelism with c > 1. The final comparison needs a machine with at least c + 1 physical cores.

Proposal: measure **all three mechanisms on the same machine**:

| Item | Value |
|---|---|
| CPU | AMD Ryzen 5 5600X, 6 physical cores / 12 threads (`lscpu`) |
| OS | WSL2 Ubuntu 24.04 on Windows 11 |
| Load generator | Tested on this machine: λ = 100, lag p99 0.11 ms, sent CV = scheduled CV = 0.96 |

In WSL on this machine, logical CPUs 2k and 2k+1 are the same physical core k (`lscpu -e=CPU,CORE`). Core split:

| Used for | Logical CPUs | Physical cores |
|---|---|---|
| Service (every mechanism) | `taskset -c 0,2,4,6` | 0, 1, 2, 3 (4 cores = c) |
| Left idle | 1, 3, 5, 7 | SMT siblings of the service cores, so no other thread shares those cores |
| Load generator | `--pin-cpus 8,9,10,11` | 4, 5 |

The service is limited to exactly 4 CPUs, so its maximum capacity is 4 cores, matching c = 4. Mechanism 1 still has one worker even with 4 cores.

Before each measurement session, check `lscpu -e=CPU,CORE` again and record it in the metadata; if the numbering differs, update the table above.

## Changing the contract

- The official files are `docs/design/service-spec.md` (English) and `service-spec.vi.md` (Vietnamese) on `main`. A change to one must be made in the other too. Mechanism branches read from here and do not keep their own copy.
- To change it: create a branch, edit, open a PR into `main`, and tell the whole group. Changing one item usually affects all three services, the load generator and the Part 5 model.
- Pilot data of each part stays in `data/processed/` on that part's branch and is not mixed into a PR that changes the contract.

## Virtual-thread CPU clock caveat

Java SE 25 ThreadMXBean.getCurrentThreadCpuTime() returns -1 on a virtual thread. The current origin/mech3 implementation contains a native CLOCK_THREAD_CPUTIME_ID path and a wall-clock fallback. The mechanism 3 owner must verify the active CPU-clock path; wall-clock fallback does not implement the CPU-demand workload. Mechanism 3 source is not modified on the Part 1 branch.

Part 1 exposes cpu_work_stats in /health for CPU-demand calibration without changing /work. Response cpu_ms remains elapsed CPU-phase ms and must not be used as S under CPU contention.

Sources: https://docs.python.org/3/library/time.html#time.thread_time ; https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html#getCurrentThreadCpuTime().
