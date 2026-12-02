# Measuring a service (guide for Parts 1–3)

**Tiếng Việt:** [MEASURING.vi.md](MEASURING.vi.md)

All three mechanisms must be measured **the same way**. Follow these steps exactly and change only what step 4 says to change. Tool details: [README.md](README.md).

Values written as `<...>` are decided in the design meeting and recorded in `docs/design/`. Do not pick your own.

## 0. What your service must provide

Everything in the shared contract [docs/design/service-spec.md](../docs/design/service-spec.md), in short:

- `GET /work?cpu_ms=<S>&io_ms=<D>` returns HTTP 200 with `{"cpu_ms": ..., "io_ms": ...}`. Without the query it returns 400.
- `PORT` and `THREADS` come from the environment or `.env`, not hard-coded.
- It prints its PID and its mechanism state (thread count, GIL state, virtual threads) at startup, so you can prove the mechanism is on (step 7).

## 1. Prepare the machine

- Run on Linux or WSL2, not on Windows. Setup: [README.md, Running on WSL2](README.md#running-on-wsl2-ubuntu).
- Use the agreed measurement machine. Close other heavy programs (browser, IDE indexing, updates).
- Laptop: plug in the charger and use the same power mode for every run.
- Decide the core split once and use it for all 3 mechanisms:
  service cores = `<service cores>`, load generator cores = `<loadgen cores>` (no overlap).

## 2. Start the service on its cores

Linux / WSL2:
```bash
ulimit -n $(ulimit -Hn)              # allow many open connections (default 1024 is too low under overload)
taskset -c <service cores> <command that starts your service>
pgrep -f <name of your service>        # PID
```

Windows (PowerShell). `ProcessorAffinity` is a bit mask: bit k = core k, e.g. cores 0–3 = `0x0F`.
```powershell
$p = Start-Process -FilePath <exe> -ArgumentList '<args>' -PassThru
$p.ProcessorAffinity = <mask of service cores>
$p.Id                                    # PID
```

Mechanism notes:
- **Mechanism 1 (Node.js / asyncio):** one process, no `cluster`. With one core given, it still uses only one thread for JavaScript / Python code.
- **Mechanism 2 (Bun Workers / Python 3.13t+):** all workers must live in **one process** so one PID covers them. If your design starts several processes, give every PID with repeated `--service-pid`.
- **Mechanism 3 (Java Loom):** the PID is the `java` process. The JIT needs warm-up, which the `warmup` value covers; do not shorten it for Java only.

## 3. Smoke test (about one minute)

```bash
cd loadgen
python loadgen.py --url "http://127.0.0.1:<port>/work?cpu_ms=<S>&io_ms=<D>" --rate <a low rate> --duration <short> --warmup 0 \
    --timeout <timeout> --out-dir ../data/raw/<mech>/smoke --tag smoke --service-pid <PID> \
    --cpu-interval <cpu interval> --spin-ms <spin ms> --save-body
python summarize.py ../data/raw/<mech>/smoke/smoke
```
Replace every `<...>` with the real value, e.g. `--service-pid 23989`.
**Keep the URL in double quotes.** Without them the shell treats `&` as "run in background", cuts off `io_ms`, and the service answers 400.
`loadgen.py` sends one request first and stops if it does not get HTTP 2xx, so a wrong URL fails in a second instead of after a whole run.
Check: no `WARNING` about the open-file limit, `failed` = 0, the `body` column shows `cpu_ms` and `io_ms`, `cpu_pid<PID>` is not empty.

## 4. Sweep config

Copy `sweep.example.json` to `sweeps/<mech>_<ratio>.json` and set:

| Key | Value |
|---|---|
| `name` | `<mech>_<ratio>`, e.g. `mech1_io40` (mech1 / mech2 / mech3) |
| `url` | your service URL **with the full query**, e.g. `"http://127.0.0.1:<port>/work?cpu_ms=<S>&io_ms=<D>"` (no shell quoting issue inside JSON) |
| `out_dir` | `../data/raw/<mech>/<ratio>` |
| `service_pid` | leave `[]` and pass `--service-pid` on the command line (PID changes every start) |
| `pin_cpus` | `"<loadgen cores>"` |
| everything else | the agreed values: `rates`, `repetitions`, `duration`, `warmup`, `timeout`, `pause`, `base_seed`, `cpu_interval`, `spin_ms` |

`base_seed` is the **same** for all three mechanisms, so all mechanisms receive exactly the same arrival times. Only `name`, `url` and `out_dir` differ between mechanisms. Commit the config file (it is small); it documents what was run.

## 5. Run

```bash
python sweep.py sweeps/<mech>_<ratio>.json --dry-run
python sweep.py sweeps/<mech>_<ratio>.json --service-pid <PID>
```

- Restart the service between CPU/I/O ratios, not between rates (unless the agreed procedure says otherwise).
- If the service crashes during a sweep, note it, restart, and rerun only the missing runs.

## 6. Check every run before handing it over

```bash
python summarize.py ../data/raw/<mech>/<ratio> --csv ../data/processed/<mech>_<ratio>_summary.csv
```

A run is usable only if:
- `gap_sent_cv` is close to `gap_sched_cv`, and `lag_p99` is within the limit for its load: compared with S below saturation, with the mean response time in overload (thresholds in [service-spec.md, Outputs and quality checks](../docs/design/service-spec.md#outputs-and-quality-checks));
- `cpu_loadgen` stays below one full core per pinned core, and the generator did not run on service cores;
- `failed` is 0 below saturation (failures above saturation are expected and are a result, not a bug).

In deep overload (thousands of requests open at once) the generator itself falls behind and the run fails the lag check. Do not use it for numbers; it may only back the statement that the service collapsed. See [README.md, Limit in deep overload](README.md#limit-in-deep-overload).

Write down anything unusual (crash, rerun, background activity) in `data/README.md` next to the data link.

## 7. Hand over

- Raw data: upload `data/raw/<mech>/` to the shared drive, put the link in `data/README.md`.
- Commit: the sweep config, `data/processed/<mech>_<ratio>_summary.csv`, and proof that the mechanism was on (startup log, or the `/health` output where the service has it).
- In your service README, record: runtime version, start command, core mask, and the CPU calibration result.
