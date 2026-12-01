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
| CPU | Sample T_ms ~ Exponential(mean=S_ms), then busy-wait until the **thread running the request has used T_ms of CPU time**. Python: `time.thread_time()`. Java: `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` called through FFM on the carrier thread (`ThreadMXBean.getCurrentThreadCpuTime()` returns -1 on a virtual thread, so it cannot be used). Do not stop on wall time (`perf_counter`, `System.nanoTime`) |
| CPU equal to 0 | Do not sample the exponential distribution |
| Order | CPU first, then the I/O wait, then send the JSON |
| I/O | The wait does not hold a CPU worker; fixed requested duration D_ms |
| Default response | `200 {"cpu_ms": <elapsed CPU-phase ms>, "io_ms": <requested D_ms>}` |
| Missing or invalid input | HTTP 400 with an `error` field; the message text is not compared |
| Other path / method | 404 / 405 |
| Required configuration | `PORT`, `THREADS` via environment or `.env`; the equivalent CLI options are supported as in mechanism 2. Part 1 requires `THREADS=1` and has no default when it is missing |
| Diagnostics | `worker` and `cpu_wait_ms` are off in the shared measurements; `/work` returns only the two agreed fields |

`cpu_ms` in the response is the elapsed (wall) time of the CPU phase, not pure CPU time and not the HTTP response time. The CPU time actually used is reported separately in `/health` (`cpu_work_stats` in Python). Why the stop condition must be thread CPU time: when a thread is paused by the OS (more threads than cores) or by the GIL, wall time keeps running while no work is done, so a request would finish with less than T_ms of real CPU work. With 8 threads on 4 cores, stopping on wall time gave 506.5 req/s, above the physical limit of 400; stopping on CPU time gave 395.1 req/s (mechanism 2, AMD Ryzen 5 5600X, 24/11 and 28/11). This unit and meaning must be used consistently to keep the current workload. A sample T can be shorter or longer than S. I/O is only simulated with a timer; there is no real database, disk or external network operation.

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
| 3 Virtual threads | 4 carrier threads (proposed) | No code yet. Proposed equal to mechanism 2 so both multi-threaded mechanisms have the same core budget |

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

The current pilot screening thresholds are lag p99 ≤ 0.1·S and |CV_sent − CV_scheduled| ≤ 0.1. They must be reported as engineering choices, not as a statistical test given by the assignment. Even when a run passes, the actual offered rate, warm-up, tail sample size and other validation conditions still need checking. CIs for overload cases only describe finite runs of the same length; they do not estimate a steady-state expectation.

## Shared measurement machine

All three mechanisms are measured on **one machine**, the Intel laptop that ran the official 126-run sweep (owner: Part 7). Decided on 01/12/2026: the data, the calibration (`check_mechanism.py`, `check_timer.py`) and the validation were all produced on it, and measuring again on another machine before the deadline is not possible.

| Item | Value |
|---|---|
| CPU | 13th Gen Intel Core i7-13620H: 6 performance cores (P, 2 threads each) + 4 efficiency cores (E, 1 thread each) = 10 physical cores, 16 logical CPUs |
| OS | WSL2 Ubuntu 24.04.2 LTS on Windows 11, kernel 5.15.167.4-microsoft-standard-WSL2, 7.8 GiB memory in WSL |
| Evidence | `data/processed/bench_logs/` on branch `validation`: `lscpu_topology.txt`, `windows_cpu_topology.txt`, `evidence_*.png`, `mech*_saturation_evidence.txt`, `spin_ms_check_intel.csv` |

Topology. Windows reports logical CPUs 0 to 11 as the six P cores (2k and 2k+1 on P core k) and 12 to 15 as four separate E cores (`windows_cpu_topology.txt`). Inside WSL, `lscpu -e=CPU,CORE` shows 8 cores with 2 threads each, so it pairs 12/13 and 14/15 although they are separate E cores. Use the Windows view for the physical layout. Core split:

| Used for | Logical CPUs | Physical cores |
|---|---|---|
| Service (every mechanism) | `taskset -c 0,2,4,6` | P cores 0, 1, 2, 3 (4 cores = c) |
| Left idle | 1, 3, 5, 7 | second thread of the service P cores, so no other thread shares those cores |
| Load generator | `--pin-cpus 8,9,10,11` | P cores 4, 5 |
| Not used | 12, 13, 14, 15 | E cores 6 to 9 |

Checks on this machine (01/12/2026):

| Check | Result |
|---|---|
| Closed-loop saturation, $D = 0$, `check_mechanism.py` | CPUs 0, 2, 4, 6 at 99 to 100%, CPUs 1, 3, 5, 7 and 12 to 15 at about 0% for every mechanism; mech2 four pool threads at 99.3 to 99.9% CPU |
| `--spin-ms` at mech2, λ = 320, 15 s | spin 0: lag p99 1.26 ms (above the 1 ms limit), sent CV 1.012 vs scheduled 0.992; spin 2: lag p99 0.13 ms, CV 0.992 vs 0.992. Keep `"spin_ms": 2` |
| `check_timer.py`, 200 sleeps of 40 ms | mean 40.53 ms, p99 40.91 ms (timer overshoot 0.53 ms) |

The service is limited to 4 CPUs, so its maximum capacity is 4 cores, matching c = 4. Mechanism 1 still has one worker even with 4 cores.

Limitation: `taskset` pins threads to WSL virtual CPUs. Which host core runs a virtual CPU is decided by the Windows hypervisor, so the mapping above is what Windows reports for the logical CPU numbers, not a guarantee for every moment of a run. The per-CPU loads above are the evidence that the split held during the checks.

Earlier test runs (pilot runs, the wall-clock busy-wait bug check, the first `--spin-ms` check) used an AMD Ryzen 5 5600X (6 cores, 12 threads) with the same logical core numbers. Results from that machine may only be cited with the machine named, and never mixed with the official data.

Before each measurement session, check the topology again and record it in the metadata; if the numbering differs, update the tables above.

## Changing the contract

- The official files are `docs/design/service-spec.md` (English) and `service-spec.vi.md` (Vietnamese) on `main`. A change to one must be made in the other too. Mechanism branches read from here and do not keep their own copy.
- To change it: create a branch, edit, open a PR into `main`, and tell the whole group. Changing one item usually affects all three services, the load generator and the Part 5 model.
- Pilot data of each part stays in `data/processed/` on that part's branch and is not mixed into a PR that changes the contract.
