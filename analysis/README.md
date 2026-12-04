# Validation and Analysis (Part 7)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Part 7 checks **model validity** ("build the right system"): comparing the verified Part 5 BkiTevSim discrete-event simulator against real shared-machine measurements of **each** mechanism, computing 95% Student-$t$ confidence intervals across replications, and generating 3-mechanism comparison and validation charts.

---

## 1. Directory Layout

```text
analysis/
├── configs/
│   ├── analysis.json              # Parameterized experiment, screening & validation config
│   └── calibrated_overrides.json  # Independent pre-sweep calibration (check_timer + check_mechanism)
├── stats_utils.py                 # Pure-Python Student-t quantile (t_ppf), replication CIs,
│                                  # paired-t (CRN) and Welch-Satterthwaite difference CIs
├── ingest.py                      # Part 4 raw & summary CSV ingestion, quality screening,
│                                  # warm-up stationarity check, calibration extraction, aggregation
├── sim_bridge.py                  # Builds seed-matched Part 5 --config JSON (Common Random Numbers),
│                                  # invokes simulation/run_sim.py, loads simulation summary CSV
├── validate.py                    # Pointwise Sim vs Measured comparison + per-mechanism verdicts
├── charts.py                      # Matplotlib PNG chart generator (optional SVG/PDF via config)
├── run_analysis.py                # Unified CLI orchestrating the full Part 7 pipeline
├── test_analysis.py               # Automated unit and integration tests (10 tests)
├── requirements.txt               # matplotlib for PNG chart export (stats/tables use Python stdlib)
├── README.md                      # English manual (this file)
└── README.vi.md                   # Vietnamese manual
```

---

## 2. Requirements

- **Python 3.10+** (standard library only for all statistics and validation tables).
- **`matplotlib`** (`pip install -r analysis/requirements.txt`) to export `.png` figures for the report.

---

## 3. Running Tests and Reproducing Part 7

From the repository root:

```bash
# Run automated unit and integration tests
python3 -m unittest analysis/test_analysis.py -v
```

### Option A: From raw Part 4 measurements + automatic seed-matched Part 5 simulation (recommended)

```bash
# Uncalibrated baseline (nominal S = 10 ms, zero overhead/timer bias)
python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --raw-dir data/raw --run-sim --sim-dir simulation \
  --out-dir data/processed/part7-validation

# Independently calibrated (check_timer.py + check_mechanism.py)
python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --raw-dir data/raw --run-sim --sim-dir simulation \
  --sim-overrides analysis/configs/calibrated_overrides.json \
  --out-dir data/processed/part7-validation-calibrated
```

### Option B: From committed summary CSVs (no `data/raw/` required)

```bash
python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --measured-csv data/processed/mech1_io0_summary.csv \
  --measured-csv data/processed/mech1_io40_summary.csv \
  --measured-csv data/processed/mech2_io0_summary.csv \
  --measured-csv data/processed/mech2_io40_summary.csv \
  --measured-csv data/processed/mech3_io0_summary.csv \
  --measured-csv data/processed/mech3_io40_summary.csv \
  --sim-csv data/processed/part7-validation-calibrated/sim_matched_summary.csv \
  --sim-overrides analysis/configs/calibrated_overrides.json \
  --out-dir data/processed/part7-repro
```

`--sim-overrides` is required: it adds the fixed non-CPU delay of the calibrated model (Calibrated A+B). Without it the results are those of Calibrated A (mechanism 3 passes 9/12 instead of 7/12). The output goes to a separate folder so that the official results in `part7-validation-calibrated/` are not overwritten; compare the two folders to check the reproduction. The summary CSVs do not contain every field of the raw logs, so the column `runs_with_any_flags` of `aggregate_measured.csv` (non-severe flags) can differ; the pass rates and `validation_comparison.csv` match. Option A reproduces every file exactly.

---

## 4. Outputs Produced

Inside `--out-dir` (`data/processed/part7-validation/` and `data/processed/part7-validation-calibrated/`):

| File | Description |
|---|---|
| `runs_measured.csv` | All 126 measured runs with nominal $\rho$, regime (`stable` / `finite_transient_overload`), failure breakdown, warm-up shift, and quality flags (no run silently dropped) |
| `aggregate_measured.csv` | Replication mean, std, and 95% Student-$t$ CI per `(mechanism, workload, rate)` |
| `matched_sim_config.json` | Exact seed-matched Part 5 `run_sim.py --config` input (Common Random Numbers) |
| `sim_matched_summary.csv` / `runs_simulated.csv` / `aggregate_simulated.csv` | Per-run and aggregated Part 5 BkiTevSim simulation outputs |
| `validation_comparison.csv` | Pointwise Sim vs Measured $\Delta$, signed/absolute relative error, CI overlap, paired-$t$/Welch-$t$ difference CI, and $p$-value |
| `validation_summary.json` / `validation_summary.md` | Machine-readable and Markdown validation summary with per-mechanism verdicts |
| `charts/` | 6 chart families in `.png`: latency ($\bar{R}, R_{p99}$), throughput & failures, CPU cores ($U_{\text{cpu}}$ vs $\lambda S$), validation dashboard, stable relative error profile, and workload effect ($D=0$ vs $D=40\text{ ms}$) |

Additional committed evidence:
- `data/processed/mech{1,2,3}_{io0,io40}_summary.csv`: Part 4 `summarize.py` CSVs for all 126 runs.
- `data/processed/bench_logs/`: pre-sweep `check_timer.txt`, `mech{1,2,3}_check.txt`, `/health` snapshots, and sweep configs used for independent calibration.
- `docs/report/latex/sections/12-validation.tex`, `13-results.tex`, `14-conclusion.tex`, `15d-manual-analysis.tex`: the report sections of Part 7.

---

## 5. Summary of Results (126 Real Shared-Machine Runs)

Evaluated strictly on stable operating points ($\rho = \lambda S / c < 1$) with simultaneous tolerances $|\epsilon_{\bar{R}}| \le 15\%$, $|\epsilon_X| \le 10\%$, $|\epsilon_{U_{\text{cpu}}}| \le 15\%$ (`VALIDATED`: $\ge 75\%$; `PARTIAL`: $50\text{–}74\%$; `NOT_VALIDATED`: $< 50\%$):

| Mechanism | Parameterization | Verdict | Stable Passed | Mean $|\epsilon_{\bar{R}}|$ | Mean $|\epsilon_X|$ | Mean $|\epsilon_U|$ | Paired-$t$ $0 \in \text{CI}(\Delta\bar{R})$ |
|---|---|---|---:|---:|---:|---:|---:|
| Mech 1 ($c=1$) | Uncalibrated | **PARTIAL** | 4/6 | 13.0% | 0.3% | 3.8% | 6/6 |
| Mech 1 ($c=1$) | Calibrated | **PARTIAL** | 4/6 | 12.3% | 0.2% | 3.2% | 6/6 |
| Mech 2 ($c=4$) | Uncalibrated | **VALIDATED** | 11/12 | 6.3% | 0.0% | 4.6% | 4/12 |
| Mech 2 ($c=4$) | Calibrated | **VALIDATED** | 11/12 | 5.5% | 0.0% | 3.6% | 6/12 |
| Mech 3 ($c=4$) | Uncalibrated | **PARTIAL** | 7/12 | 10.4% | 0.1% | 8.0% | 10/12 |
| Mech 3 ($c=4$) | Calibrated | **PARTIAL** | 8/12 | 6.9% | 0.1% | 6.0% | 12/12 |

Because Mechanisms 1 and 3 reached `PARTIAL` validation (`allow_simulation_conclusions = false`), cross-mechanism conclusions in the report rely directly on the 126 shared-machine measurements.
