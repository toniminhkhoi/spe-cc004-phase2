# Verification (Part 6)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Checks that the **simulation code is correct** ("build the system right"): the Part 5 simulator (`simulation/co_engine.py`) is run on the six standard queueing models, and its output is compared with closed-form results.

| File | Purpose |
|---|---|
| `theory.py` | Closed-form steady-state values for M/M/1, M/M/1/K, M/M/∞, M/M/n/n, M/M/c, M/M/c/K, plus the M/M/c + fixed delay used by mechanism 2 |
| `stats.py` | Student t quantile and confidence interval (standard library only) |
| `test_theory.py` | Unit tests for `theory.py` and `stats.py` |
| `run_verify.py` | Runs the simulator for every scenario, builds confidence intervals and compares with theory |
| `configs/verify.json` | Scenarios and run lengths |

## Symbols

| Symbol | Meaning | Unit |
|---|---|---|
| λ | arrival rate | req/s |
| S | mean service time of the CPU stage | s |
| μ | service rate of one server, μ = 1/S | req/s |
| c | number of servers | – |
| K | system capacity (waiting + in service) | jobs |
| a | offered load, a = λ/μ | – |
| ρ | load per server, ρ = a/c | – |
| D | fixed I/O delay | s |
| L, L_q | time-average number of jobs in the CPU station, in the queue | jobs |
| W, W_q | mean response time, mean waiting time before service (accepted jobs) | s |
| U | utilization, mean busy servers / c | – |
| P_b | probability that an arriving job is dropped | – |
| X | throughput, jobs completed in the window / window length | req/s |
| R_p90 | 90th percentile of response time | s |
| R | number of independent replications | – |

## Method

### 1. Checking the reference values

`theory.py` is the ruler for the simulator, so it is checked first (`test_theory.py`):

- hand-computed values (M/M/1 with λ = 50, μ = 100; Erlang B with n = 4, a = 3);
- the special-case formulas agree with the general M/M/c/K sum: M/M/1/K = M/M/c/K with c = 1, M/M/n/n = M/M/c/K with K = c;
- M/M/1/K and M/M/c/K approach M/M/1 and M/M/c as K grows;
- Little's law L = X·W and W = W_q + S hold for every model;
- the t quantile matches table values (df = 2, 9, 29).

### 2. Scenarios

Each of the six models is run at three loads: light, medium and heavy (above 1 for the finite-capacity models, where they are still stable). S = 10 ms in all scenarios, the same S as in the service contract; c = 4 and K = 12 match the proposed core budget. The values are listed in [configs/verify.json](configs/verify.json).

Two extra structures check the parts of the engine that the six models do not use:

- **tandem**: CPU station followed by the fixed delay D = 40 ms with `post_io_returns_to_cpu = false` (structure used for mechanism 2). Each job's response time is its M/M/c response time plus exactly D, so W and R_p90 shift by D and every CPU-station metric is unchanged.
- **feedback**: same, with `post_io_returns_to_cpu = true` (mechanisms 1 and 3). There is no closed form, so only laws that hold for any work-conserving station are checked: utilization law U = λS/c, flow balance X = λ, and Little's law L = λ_obs · (W_q1 + S + W_q2) on the simulator's own outputs.

### 3. Run length and replications

- Warm-up 100 s, measurement window 1000 s, R = 10 independent replications per scenario.
- Replication r of scenario i uses arrival seed `base_seed + 1000·i + r` and service seed = arrival seed + 100000, so all streams are distinct.
- Warm-up: the heaviest stable case (M/M/1, ρ = 0.9) has mean response time 100 ms; 100 s is about 1000 times that.
- The window was chosen so that the 95 % half-width of W stays at a few percent of the mean in the heavy cases; the half-widths actually obtained are in the results table.

### 4. Match criterion

For each metric: the mean over the R replications and a two-sided 95 % Student t interval with R − 1 degrees of freedom (replications are independent, so the replication means are i.i.d.). The check passes if the theoretical value lies inside the interval.

Reason for this choice: it is the standard test for "the simulator estimates this expectation without bias". A fixed tolerance such as "within 5 %" would need its own justification and would ignore how noisy each metric is.

Consequence: even with a correct simulator, each interval misses the true value with probability about 5 %. With N interval checks, a few misses are expected. The report therefore also gives P(at least m misses out of N) under a Binomial(N, 0.05) model; a small value (< 0.05) would mean the misses are too many to be chance. This treats the checks as independent, which is approximate because metrics of the same scenario are correlated.

Metrics that the theory gives as exactly 0 (L_q and W_q in M/M/∞ and M/M/n/n, drops without K, post-I/O wait without feedback) and job conservation (sent = ok + dropped) are checked exactly in every replication.

### 5. Limits of this verification

- It shows the engine reproduces the six models and the fixed-delay stage. It does **not** show that any model describes the real services; that is validation (Part 7).
- R_p90 is only compared where a closed form exists (M/M/1, M/M/∞ and tandem with c = 1).
- The feedback structure is checked only through general laws, not a full closed form.

## Running

Python 3.10 or later, standard library only. From the repository root:

```bash
python -m unittest verification/test_theory.py -v
python verification/run_verify.py --config verification/configs/verify.json \
    --out data/processed/verification --jobs 8
```

`--jobs` is the number of parallel processes (one simulation per process). `--only NAME ...` runs a subset of scenarios. The full config is 22 × 10 = 220 runs.

Outputs in `--out`:

| File | Content |
|---|---|
| `verify_runs.csv` | One row per run: the simulator summary row plus `scenario`, `model`, `rep` |
| `verify_checks.csv` | One row per check: theory, simulation mean, CI, relative error, pass |
| `verify_report.md` | The same as a Markdown table, with the summary counts |

The exit code is 1 if an exact check fails.

## Results

Run on 2026-12-01 with the config above (22 scenarios × 10 replications, wall time 1134 s with `--jobs 12`). Full table: [data/processed/verification/verify_report.md](../data/processed/verification/verify_report.md).

| | Result |
|---|---|
| Interval checks | 127 / 129 contain the theoretical value |
| Exact checks (zeros, job conservation) | 49 / 49 pass |
| P(≥ 2 misses out of 129) if the simulator is correct | 0.990 |
| Largest relative error of a mean | 7.3 % (P_b of M/M/1/K at ρ = 0.5, theory 4.9·10⁻⁴; rare event, CI half-width 23 %, theory inside the CI) |
| Largest relative error of the other metrics | < 2 % |

The two misses:

| Scenario | Metric | Theory | Simulation (95 % CI) |
|---|---|---|---|
| M/M/1, ρ = 0.9 | U | 0.9000 | 0.8965 ± 0.0029 |
| M/M/n/n, a = 1 | X | 98.46 | 98.24 ± 0.14 |

Both are below 0.4 % in relative terms, and two misses out of 129 are fewer than the ≈ 6.5 expected at the 95 % level. In each of these two scenarios the other metrics (L, W, P_b...) are inside their intervals. They are read as sampling variation, not as a bug.

Conclusion: for the six models and for the fixed-delay stage, the simulator's estimates are consistent with the closed-form values. The feedback structure satisfies the utilization law, flow balance and Little's law.
