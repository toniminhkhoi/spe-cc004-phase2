# Measuring a service (guide for Parts 1–3)

**Tiếng Việt:** [MEASURING.vi.md](MEASURING.vi.md)

All three mechanisms must be measured **the same way**. Follow these steps exactly and change only what step 4 says to change. Tool details: [README.md](README.md).

Values written as `<...>` are decided in the design meeting and recorded in `docs/design/`. Do not pick your own.

## 0. What your service must provide

- `GET /work` returns HTTP 200 with a short JSON body.
- It prints its PID at startup (or you find it with step 2).
- The CPU time and I/O wait time are parameters (environment variable or command line), not hard-coded.
- The JSON body includes the thread name, so you can prove the mechanism is on (step 6).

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
python loadgen.py --url http://127.0.0.1:<port>/work --rate <a low rate> --duration <short> --warmup 0 \
    --timeout <timeout> --out-dir ../data/raw/<mech>/smoke --tag smoke --service-pid <PID> \
    --cpu-interval <cpu interval> --spin-ms <spin ms> --save-body
python summarize.py ../data/raw/<mech>/smoke/smoke
```
Replace every `<...>` with the real value, e.g. `--service-pid 23989`.
Check: no `WARNING` about the open-file limit, `failed` = 0, the `body` column shows the expected thread names, `cpu_pid<PID>` is not empty.

## 4. Sweep config

Copy `sweep.example.json` to `sweeps/<mech>_<ratio>.json` and set:

| Key | Value |
|---|---|
| `name` | `<mech>_<ratio>`, e.g. `mech1_io-heavy` (mech1 / mech2 / mech3) |
| `url` | your service URL |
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
- `gap_sent_cv` is close to `gap_sched_cv`, and `lag_p99` is small compared with the service time;
- `cpu_loadgen` stays below one full core per pinned core, and the generator did not run on service cores;
- `failed` is 0 below saturation (failures above saturation are expected and are a result, not a bug).

Write down anything unusual (crash, rerun, background activity) in `data/README.md` next to the data link.

## 7. Hand over

- Raw data: upload `data/raw/<mech>/` to the shared drive, put the link in `data/README.md`.
- Commit: the sweep config, `data/processed/<mech>_<ratio>_summary.csv`, and proof that the mechanism was on (startup log or a few response bodies).
- In your service README, record: runtime version, start command, core mask, and the CPU calibration result.
