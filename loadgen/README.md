# Load generator and measurement (Part 4)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Open-loop HTTP load generator with Poisson arrivals, CPU sampling of the service process, a sweep runner over several load levels, and a quick summary script.

**Parts 1–3: follow [MEASURING.md](MEASURING.md) to measure your service.**

| File | Purpose |
|---|---|
| `loadgen.py` | Runs **one** load level and writes the raw results |
| `sweep.py` | Runs several λ levels × repetitions from a JSON config (single fixed service PID) |
| `run_official_sweep.py` | Wrapper for the official 126-run protocol: calls `loadgen.py` per run on the `sweep.py` shuffled schedule, restarts the service after overload ($\rho \ge 1$), and runs Mech 3 JIT warm-up (`--dry-run` supported) |
| `summarize.py` | Prints a summary of one or more runs, checks the arrival process |
| `check_timer.py` | Measures how long `asyncio.sleep` really takes on this machine (run it on the measurement machine) |
| `dev_server.py` | Test server for checking the scripts. **Not** one of the measured services |
| `sweep.example.json` | Example config for a smoke test against `dev_server.py` (values are not experiment decisions) |

## How it works

- Before the run, one request is sent to the URL. If it does not return HTTP 2xx (wrong URL, missing query, service not running), the run stops at once. The result is recorded in `_meta.json` (`precheck`).
- Request *i* is scheduled at T<sub>i</sub> = T<sub>i-1</sub> + X<sub>i</sub>, where X<sub>i</sub> is drawn from an exponential distribution with rate λ (`--rate`). This gives Poisson arrivals.
- Each request is sent at its scheduled time, **without waiting** for earlier responses (open loop). There is no limit on open connections.
- The run is split into a warm-up phase `[0, warmup)` and a measurement window `[warmup, warmup + duration)`. Every request is tagged with its phase so the analysis can drop the warm-up.
- After the last send, the generator waits until every request has finished or reached `--timeout`.
- The random seed is always recorded, so a run can be repeated with exactly the same arrival times.

## Installation

Python 3.10 or later.

```bash
cd loadgen
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Running on WSL2 (Ubuntu)

Real measurements are run on Linux or WSL2, not on Windows (see [Send accuracy](#send-accuracy)).

**One-time setup** (in an Ubuntu terminal):
```bash
sudo apt update && sudo apt install -y python3.12-venv python3-pip
cd ~
git clone https://github.com/toniminhkhoi/spe-cc004-phase2.git
cd spe-cc004-phase2/loadgen
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Keep the clone in the Linux home folder (`~`), not under `/mnt/c` or `/mnt/f`: file access there is slow and it would share `.venv` with Windows.

**Every time:**
```bash
wsl -d Ubuntu                      # from Windows PowerShell / cmd
cd ~/spe-cc004-phase2/loadgen
source .venv/bin/activate
python summarize.py --help         # check that it works
```

- Edit the code with VS Code: run `code ~/spe-cc004-phase2` inside Ubuntu (uses the VS Code WSL extension).
- The Windows copy and the WSL copy of the repo are separate. Commit and push from the one you edited, then `git pull` in the other.
- Run the service **and** the load generator both inside WSL2. Do not mix Windows and WSL2: requests would cross the virtual network between them and add delay.

## Running one load level

```bash
python loadgen.py --url "http://HOST:PORT/work?cpu_ms=S_MS&io_ms=D_MS" --rate LAMBDA --duration D --warmup W \
    --timeout T --out-dir ../data/raw/RUN_DIR --tag RUN_NAME \
    --service-pid SERVICE_PID --cpu-interval S --seed N
```

Under the [service contract](../docs/design/service-spec.md) the URL must include the full query. **Keep the URL in double quotes**: without them the shell treats `&` as "run in background" and cuts off the rest.

| Parameter | Meaning | Required |
|---|---|---|
| `--url` | Target URL | yes |
| `--rate` | λ, requests per second | yes |
| `--duration` | Length of the measurement window, seconds | yes |
| `--warmup` | Length of the warm-up phase before the window, seconds (0 = none) | yes |
| `--timeout` | Per-request timeout, seconds. A request that takes longer is recorded as failed | yes |
| `--out-dir`, `--tag` | Output directory and file prefix | yes |
| `--seed` | RNG seed. If omitted, a random one is drawn and saved in `_meta.json` | no |
| `--arrivals` | `poisson` (default) or `deterministic` (constant gap 1/λ, for debugging) | no |
| `--service-pid` | PID of the service process to sample CPU for. Repeatable | no |
| `--cpu-interval` | CPU sampling period, seconds. Needed to record CPU | no |
| `--pin-cpus` | Pin the load generator to these cores, e.g. `6,7` (Linux, Windows) | no |
| `--spin-ms` | See [Send accuracy](#send-accuracy) | no (default 0) |
| `--save-body` | Store the first 200 characters of each response body (e.g. to check that it has `cpu_ms` and `io_ms`) | no |

Find the service PID: Linux `pgrep -f <name>`, Windows `Get-Process <name>` in PowerShell.

## Running several load levels

Copy `sweep.example.json`, fill in the values the group decided, then:

```bash
python sweep.py my_sweep.json --dry-run          # print the plan only
python sweep.py my_sweep.json --service-pid PID  # run it
```

- One run per (rate, repetition). Run *i* uses seed `base_seed + i`.
- `"shuffle": true` runs the levels in random (seeded) order, so slow drift of the machine does not line up with λ.
- `pause` is the idle time between runs, so the service can drain.
- Output tag: `<name>_r<rate>_rep<k>` (a dot in the rate becomes `p`, e.g. `r12p5`).

## Output files

Written to `--out-dir`, normally under `data/raw/` (not committed to git).

**`<tag>_requests.csv`**: one row per request. All times are seconds since the start of the run (high-resolution clock).

| Column | Meaning |
|---|---|
| `req_id` | Sequence number |
| `phase` | `warmup` or `measure` |
| `scheduled_s` | Scheduled send time |
| `sent_s` | Actual time the request was handed to the HTTP client |
| `done_s` | Time the full response was received, or the error occurred |
| `latency_s` | `done_s - sent_s` (response time seen by the client) |
| `status` | HTTP status code, empty on error |
| `error` | Empty, `timeout`, or the connection error type |
| `body` | Response body, only with `--save-body` |

**`<tag>_cpu.csv`**: one row per sample per target.

| Column | Meaning |
|---|---|
| `t_s` | Sample time |
| `target` | Service PID, `loadgen` (this generator) or `system` |
| `cpu_pct` | For a process: CPU % summed over cores (2 fully busy cores = 200). For `system`: average over all cores (0–100) |
| `num_threads`, `rss_bytes` | Thread count and resident memory of the process |

**`<tag>_meta.json`**: all parameters, the seed used, start time, and machine information (OS, CPU count, memory, library versions).

## Checking a run

```bash
python summarize.py ../data/raw/RUN_DIR [more paths...] [--csv summary.csv]
```

A path can be a directory (all runs in it), a run prefix, or any output file of a run.

Only `measure` requests are used. It prints counts (sent, ok = HTTP 2xx, failed), throughput, latency mean / p50 / p90 / p99 / max (nearest-rank), CPU means, and:

- `gap_sched_*`, `gap_sent_*`: mean and coefficient of variation (CV = standard deviation / mean) of the gaps between scheduled and actual send times. For Poisson arrivals the mean gap should be close to 1/λ and CV close to 1.
- `lag_*`: `sent_s - scheduled_s`, how late requests left the generator.

If `gap_sent_cv` is far from `gap_sched_cv` or `lag_p99` is large compared with the service time, the generator did not keep to its schedule and the run should not be used.

## Send accuracy

The OS timer behind `asyncio.sleep` can be coarse (on Windows it is commonly around 15.6 ms). Requests then leave in bursts instead of at their scheduled times. `--spin-ms X` makes the generator sleep until X ms before each send and then wait on the high-resolution clock. This costs up to one CPU core on the generator side.

Check on our machine (Windows 11, Python 3.11, 22/11/2026, against `dev_server.py`, λ = 100):

| `--spin-ms` | `gap_sched_cv` | `gap_sent_cv` | `lag_p99` |
|---|---|---|---|
| 0 | 0.960 | 1.185 | 22.0 ms |
| 20 | 0.960 | 0.961 | 3.4 ms |

Same check for the sleep itself (`python check_timer.py --sleep-ms 1 5 10 --samples 200`, same machine and date):

| Requested | Windows 11, Python 3.11 (mean / p99) | WSL2 Ubuntu 24.04, Python 3.12 (mean / p99) |
|---|---|---|
| 1 ms | 15.70 / 16.59 ms | 1.11 / 1.15 ms |
| 5 ms | 15.60 / 16.64 ms | 5.13 / 5.21 ms |
| 10 ms | 15.67 / 16.62 ms | 10.14 / 10.21 ms |

The value of `--spin-ms` must be chosen and checked on the measurement machine with `summarize.py`.

## Limit in deep overload

The generator is one process with one event loop. It keeps to its schedule while a few hundred requests are open at once. When the service has collapsed and thousands of requests are waiting, the loop also has to handle the responses that come back in bursts, and sends start to leave late.

Check on our machine (WSL2, 28/11/2026, `cpu_ms=10&io_ms=40`, c = 4, `--spin-ms 2`, seed 42). `lag_p99` per 2 s of the run:

| Service, λ = 440 | Requests open at once | `lag_p99` | Whole run: `gap_sent_cv` / `gap_sched_cv`, `lag_p99` |
|---|---|---|---|
| mech2 (X = 393, all OK) | rises to about 720 | at most 4.9 ms | 1.011 / 1.001, 0.88 ms |
| mech3 (X = 145, 82% OK) | up to about 720 | 0.2–0.7 ms | 1.466 / 1.001, 53 ms |
| | 1,400–4,200 | 16–143 ms in some windows | |

At λ ≤ 320 every run of both mechanisms had `lag_p99` ≤ 0.21 ms.

How to use such runs:

- A run that fails the screening rule is not used for numbers (R, X in the model fit), as for any other run.
- It can still support the qualitative result "the service collapses here": the send delay (tens of ms) is far below the response time (seconds) and cannot explain a drop in throughput.
- Report it with the number of open requests, so the reader can see where the generator stops being exact.

## Rules for real measurements

- Same machine, same load generator settings, same number of service cores for all 3 mechanisms.
- The generator must not share CPU cores with the service: use `--pin-cpus` and limit the service to other cores (`taskset` on Linux, `start /affinity` on Windows), or run the generator on another machine. Check `cpu_loadgen` and `cpu_system` in the summary.
- The same timer issue affects **asynchronous sleeps inside the services** (the simulated I/O wait) on Windows. Prefer Linux for measurements, or measure the real sleep time and use that value in the model.
- Each open connection uses one file descriptor. On Linux the default limit is often 1024 per process, so an overloaded service fails because of the limit, not because of queueing. Start the service after `ulimit -n $(ulimit -Hn)`. `loadgen.py` raises its own limit, warns if the service's limit is 1024 or lower, and records both in `_meta.json`.
- `latency_s` is measured by the client, so it includes network time and any delay inside the generator.
