# Sections 12, 13, 14 & 15.4: Validation, Results, Conclusion and Manual (Part 7)

**Tiếng Việt:** [part7-validation-analysis.vi.md](part7-validation-analysis.vi.md)  
**Drop-in LaTeX for `Spe-Ass-Phase2-DRAFT-CC-004.pdf` / `origin/report`:** [part7-validation-analysis.tex](part7-validation-analysis.tex)

Aligned to the exact section numbering, notation, and units of the team report ($\lambda, S, D, c$, nominal offered CPU load per thread $\rho = \lambda S / c$, $\bar{R}, R_{p99}, X, U_{\text{cpu}}$ in cores, $P_{\text{fail}}, \ell_{p99}, W, \tau, T_{\text{out}}, \delta_{\text{timer}}, \delta_{\text{rtt}}$).

---

## Drop-in Updates for Earlier Sections / `origin/report` Integration

- **Table 0.1 (Group Members):** `8 | Trần Anh Quân | 2353014 | Part 7: validation and analysis`
- **Abstract (`main.tex`):** On four physical cores with $S = 10\text{ ms}$ and $D = 40\text{ ms}$, mechanism 1 saturates near $100\text{ req/s}$ (peak $X = 84.2\text{ req/s}$), whereas mechanisms 2 and 3 sustain $320\text{ req/s}$ with zero failures. At $\lambda = 320\text{ req/s}$ ($D = 40\text{ ms}$), mechanism 2 records a lower sample mean ($60.8 \pm 4.2\text{ ms}$, $R_{p99} = 128.6\text{ ms}$) than mechanism 3 ($101.8 \pm 58.5\text{ ms}$, $R_{p99} = 468.3\text{ ms}$), though their 95% confidence intervals overlap at $n = 3$ ($[43.3, 160.3]\text{ ms}$ for mechanism 3); in overload ($\lambda = 440\text{ req/s}$), mechanism 2 sustains clearly lower latency ($1284.4 \pm 255.4$ vs $3678.5 \pm 244.8\text{ ms}$) and higher throughput ($384.8$ vs $315.5\text{ req/s}$), consistent with the hypothesis that post-I/O carrier-thread remount contention and higher framework CPU overhead slow mechanism 3 under heavy load.
- **References (`main.tex`):** Remove unused `\bibitem{jain}` (no section cites Jain, 1991 for tolerances).
- **Section 5:** $3 \times 7 \times 2 = 42$ configurations, each repeated $n = 3$ times with different random seeds (**126 runs in total**).
- **Table 7.1 (Wall clock vs CPU time):** Keep existing numbers; note in caption that they were measured on **AMD Ryzen 5 5600X** (24/11 & 28/11) to demonstrate the wall-clock bug independently of the measurement host.
- **Section 9.1, 9.2, 9.3 & 9.5 (Official Intel i7-13620H Machine, Tables 9.1–9.2, Figure 9.1 & Evidence):**
  - **Machine:** 13th Gen Intel Core i7-13620H (**10 physical cores, 16 logical CPUs**: **6 P-cores with SMT** on host logical CPUs `0–11` + **4 E-cores without SMT** on host logical CPUs `12–15`; verified via `GetLogicalProcessorInformationEx` and WSL2 `lscpu -e=CPU,CORE`, see `data/processed/bench_logs/evidence_lscpu.png`). Inside WSL2, Hyper-V exposes the 16 host CPUs uniformly as 8 virtual cores $\times$ 2 threads (`0/1`, `2/3`, ..., `14/15`).
  - **Core split (Table 9.1):** Service on `taskset -c 0,2,4,6` (P-cores 0–3), SMT siblings `1,3,5,7` idle, load generator on `--pin-cpus 8,9,10,11` (P-cores 4–5), E-cores `12–15` unused.
  - **Intel `--spin-ms` check (Table 9.2, Mech 2, $\lambda = 320$, $S=10$, $D=40$, `seed=1000`, `spin_ms_check_intel.csv`):** `--spin-ms 0` -> `CV_sched=0.992`, `CV_sent=1.012`, $\ell_{p99} = 1.26\text{ ms}$ (exceeds `1.0 ms`); `--spin-ms 2` -> `CV_sched=0.992`, `CV_sent=0.992`, $\ell_{p99} = 0.13\text{ ms}$.
  - **Re-plotted Figure 9.1 (`data/processed/bench_logs/fig9_1_overload_lag_intel.png`):** Official Intel `seed=1010` (`rep2`, $\lambda = 440, D = 40\text{ ms}$): Mech 3 reaches 2,637 open requests with per-second $\ell_{p99}$ spikes to `87.4 ms` (overall $\ell_{p99} = 22.0\text{ ms}$, $|\Delta\text{CV}| = 0.130$, 50 timeouts); Mech 2 stays $\le 883$ open ($\ell_{p99} = 0.16\text{ ms}$).
  - **Live saturation evidence PNGs:** `data/processed/bench_logs/evidence_{lscpu,mech1,mech2,mech3}.png` (startup log, `/health`, per-CPU saturation bars, `top -H` & `ps -L`).
  - **Procedure:** $n = 3$ repetitions, $W = 3\text{ s}$, $\tau = 15\text{ s}$, $T_{\text{out}} = 10\text{ s}$, pause $= 2\text{ s}$, `base_seed = 1000`, `shuffle = true`, `--spin-ms 2`, `--cpu-interval 0.5`, `--save-body`. After any overload run (nominal $\rho \ge 1$), the service is restarted cleanly so leftover server backlog does not contaminate the next run (mechanism 3 runs a 3 s JIT warm-up burst after each start).
  - **Load generator accuracy (90 stable runs):** median $\ell_{p99} = 0.356\text{ ms}$, $\max |\text{CV}_{\text{sent}} - \text{CV}_{\text{sched}}| = 0.0013$, $\max$ loadgen CPU $= 0.41$ cores; **89/90 stable runs (98.9%)** pass every Section 9.4 check. The single borderline exception (`mech2_io0_r20_rep3`, $\ell_{p99} = 1.067\text{ ms}$ vs $1.0\text{ ms}$, $|\Delta\text{CV}| = 0.0001$, zero failures) is retained transparently to preserve $n = 3$ (excluding it via `--exclude-flagged-stable` changes that point's error from $-1.4\%$ to $-0.4\%$ in Calibrated A+B, or $-16.8\%$ to $-16.1\%$ in Calibrated A, leaving verdicts unchanged).
- **Appendix A (Symbols):** Clarify $\rho$ as **nominal** offered CPU load per thread ($\lambda S / c$), and add $\delta_{\text{rtt}}$ (measured low-load non-CPU round-trip delay, ms).
- **Appendix B (Code Versions):** `Mechanism 1 | origin/mech1 2ec5439 (sweeps), 17372be (latest)`, `Mechanism 2 | origin/mech2 6d48c0a`, `Mechanism 3 | origin/mech3 896646c (sweeps), d480e00 (CPU-time calibration check)`, `Load generator | origin/loadgen b91be35`, `Simulation | origin/simulation 122a01f (engine a3342a4)`, `Verification | origin/verification c58aeaf (Part 6)`, `Validation & analysis | origin/validation (Part 7)`.

---

## 12 Validation (Part 7)

### 12.1 Method and Parameter Estimation

Validation compares the verified Part 5 BkiTevSim model (`origin/simulation` `122a01f`) against all 126 real shared-machine measurements. To eliminate arrival-stream noise, `analysis/sim_bridge.py` passes each real run's exact `seed_used` into `simulation/run_sim.py` (**Common Random Numbers** on the Poisson arrival stream via `arrival_seed`; exponential CPU demands $T \sim \text{Exp}(S)$ are drawn independently by each runtime's RNG and BkiTevSim's `service_seed`). For each configuration we compute:
- two-sided 95% Student-$t$ replication CIs ($n = 3$, $t_{0.975,2} = 4.303$): $\bar{Y} \pm 4.303\, s_Y / \sqrt{3}$;
- signed absolute error $\Delta\bar{Y} = \bar{Y}_{\text{sim}} - \bar{Y}_{\text{meas}}$ and signed relative error $\epsilon = 100\,\Delta\bar{Y} / \bar{Y}_{\text{meas}}$;
- paired-$t$ 95% CI on seed-matched differences $d_i = Y_{\text{sim}, i} - Y_{\text{meas}, i}$.

Verdicts are evaluated strictly on **stable** operating points defined by **nominal** offered CPU load per thread $\rho = \lambda S / c < 1$; overload runs (nominal $\rho \ge 1$) are finite transient episodes and excluded from steady-state verdicts. A stable point passes when $|\epsilon_{\bar{R}}| \le 15\%$, $|\epsilon_X| \le 10\%$, and $|\epsilon_{U_{\text{cpu}}}| \le 15\%$ simultaneously (`VALIDATED`: $\ge 75\%$; `PARTIAL`: $50\%\text{–}74\%$; `NOT_VALIDATED`: $< 50\%$). These thresholds and pass-rate cutoffs are engineering criteria chosen by the group rather than prescribed by a textbook or the assignment: throughput $X$ is bounded directly by request conservation ($\le 10\%$), whereas $\bar{R}$ and $U_{\text{cpu}}$ amplify queueing sensitivity near saturation and absorb unmodeled loopback HTTP/runtime overhead ($\le 15\%$).

We evaluate three parameterizations (all keeping nominal $S = 10\text{ ms}$, with zero tuning to the 126 sweep residuals):
1. **Uncalibrated baseline:** zero HTTP/runtime overhead, zero timer bias, zero loopback delay.
2. **Calibrated A (CPU overhead + timer bias):** adds WSL2 sleep overshoot $\delta_{\text{timer}} = 0.53\text{ ms}$ (`check_timer.py`) and true per-request server CPU overhead $\Delta S_{\text{cpu}} = U_{\text{cpu}} / X - \bar{S}_{\text{consumed}}$ (`check_mechanism.py`). For Mech 3, `check_mechanism.py` was re-run on `origin/mech3` `d480e00` (15 s, 5,509 OK requests, `data/processed/bench_logs/mech3_check.txt`), which separates true thread CPU time $\bar{S}_{\text{consumed}} = 10.131\text{ ms}$ ($\text{CV} = 0.987$) from wall-clock CPU phase ($10.543\text{ ms}$, $+0.412\text{ ms}$ carrier core-wait), revising Mech 3 server CPU overhead from the earlier $0.42\text{ ms}$ wall-time lower bound to **$0.59\text{ ms/req}$** (apportioned $\approx 70/30$ into `0.41 / 0.18 ms`).
3. **Calibrated A+B (+ independent low-load fixed non-CPU delay $\delta_{\text{rtt}}$):** adds a non-CPU loopback round-trip delay in series (`analysis/sim_bridge.py`), measured in a dedicated run at $\lambda = 5\text{ req/s}$ ($W = 3\text{ s}$, $\tau = 30\text{ s}$, $D = 0$, seeds `9000..9002`, `data/processed/bench_logs/fixed_delay_check_intel.csv`). Strictly isolated requests (zero other requests in flight $\implies W_q = 0$) give mean $R - T$ of $0.995\text{ ms}$ ($n=129$, Mech 1), $1.927\text{ ms}$ ($n=126$, Mech 2), and $2.211\text{ ms}$ ($n=122$, Mech 3); subtracting $\Delta S_{\text{cpu}}$ yields $\delta_{\text{rtt}} = 0.90$, $1.79$, and $1.62\text{ ms}$.

| Mechanism | Saturation $X$ (req/s) | $U_{\text{cpu}}$ (cores) | $\bar{S}_{\text{consumed}}$ (ms) | Server CPU overhead (`pre` / `post`, ms) | $\delta_{\text{timer}}$ (ms) | $\delta_{\text{rtt}}$ ($\lambda=5$, ms) |
|---|---:|---:|---:|---:|---:|---:|
| Mechanism 1 ($c = 1$) | 100.2 | 0.995 | 9.826 | 0.10 / 0.00 | 0.53 | 0.90 |
| Mechanism 2 ($c = 4$) | 387.0 | 3.980 | 10.144 | 0.14 / 0.00 | 0.53 | 1.79 |
| Mechanism 3 ($c = 4$) | 366.4 | 3.930 | 10.131 | 0.41 / 0.18 | 0.53 | 1.62 |

### 12.2 Validation Results

Across all 30 stable points, throughput $X$ passes **30/30** (mean $|\epsilon_X| \le 0.24\%$, max $0.67\%$ vs $10\%$ tolerance) and $U_{\text{cpu}}$ passes **28/30** (failing only on Mech 3 at $\lambda = 20$, where a $\approx 0.04$-core idle JVM background floor causes $-15.7\%$ / $-16.4\%$ relative error on a $0.25\text{–}0.26$-core denominator; all 24 points at $\lambda \ge 50$ pass within $11.0\%$). Pass/fail verdicts are therefore effectively driven by $\bar{R}$.

| Mechanism | Model | Verdict | Stable Passed | Mean $|\epsilon_{\bar{R}}|$ (%) | Max $|\epsilon_{\bar{R}}|$ (%) | Mean $|\Delta\bar{R}|$ (ms) | Mean $|\epsilon_X|$ (%) | Mean $|\epsilon_U|$ (%) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Mech. 1 ($c=1$) | Uncalibrated | **PARTIAL** | 4/6 | 13.0 | 23.2 | 6.88 | 0.25 | 3.8 |
| Mech. 1 ($c=1$) | Calibrated A | **PARTIAL** | 4/6 | 12.3 | 22.0 | 7.03 | 0.24 | 3.2 |
| Mech. 1 ($c=1$) | Calibrated A+B | **PARTIAL** | 4/6 | 10.0 | 18.2 | 6.43 | 0.24 | 3.2 |
| Mech. 2 ($c=4$) | Uncalibrated | **VALIDATED** | 11/12 | 6.3 | 18.0 | 1.53 | 0.04 | 4.6 |
| Mech. 2 ($c=4$) | Calibrated A | **VALIDATED** | 11/12 | 5.5 | 16.8 | 1.14 | 0.04 | 3.6 |
| Mech. 2 ($c=4$) | Calibrated A+B | **VALIDATED** | 11/12 | 5.3 | 17.5 | 1.00 | 0.04 | 3.6 |
| Mech. 3 ($c=4$) | Uncalibrated | **PARTIAL** | 7/12 | 10.4 | 34.2 | 4.53 | 0.06 | 8.0 |
| Mech. 3 ($c=4$) | Calibrated A | **VALIDATED** | 9/12 | 6.0 | 24.7 | 2.88 | 0.05 | 5.8 |
| Mech. 3 ($c=4$) | Calibrated A+B | **PARTIAL** | 7/12 | 7.6 | 23.1 | 3.09 | 0.05 | 5.8 |

*Diagnostic note on paired-$t$ coverage ($0 \in \text{CI}(\Delta\bar{R})$):* Paired-$t$ 95% CIs contain zero on `6/6` stable points for Mech 1 across all models, `4/12` (Uncalibrated), `6/12` (Calibrated A), and `8/12` (Calibrated A+B) for Mech 2, and `10/12`, `12/12`, and `9/12` for Mech 3. With $n = 3$ ($t_{0.975,2} = 4.303$), statistical power is weak and $0 \in \text{CI}$ is **not** proof of model match (for example, Mech 3 at $D = 40, \lambda = 320$ misses by $-23.5\text{ ms}$ / $-23.1\%$ yet still covers zero), whereas tight variance on Mech 2 flags $0.7\text{–}1.2\text{ ms}$ ($1.3\text{–}2.0\%$) differences as non-zero. Therefore `0 in CI` is omitted as a quality column from the verdict table and decisions follow the relative and absolute error tolerances.

**Table 12.3: Mean response time $\bar{R}$ (ms, mean $\pm$ 95% CI, $n = 3$) for $S = 10\text{ ms}$, $D = 40\text{ ms}$ (Calibrated A+B):**

| $\lambda$ | Mech. 1 measured | Mech. 1 simulated | Mech. 2 measured | Mech. 2 simulated | Mech. 3 measured | Mech. 3 simulated |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | $57.0 \pm 1.6$ | $55.7 \pm 3.3$ | $52.5 \pm 0.6$ | $52.0 \pm 1.4$ | $52.4 \pm 2.4$ | $52.3 \pm 1.4$ |
| 50 | $74.6 \pm 15.2$ | $68.4 \pm 2.1$ | $51.7 \pm 1.1$ | $52.0 \pm 0.8$ | $51.3 \pm 1.6$ | $52.3 \pm 0.8$ |
| 80 | $135.8 \pm 23.1$ | $149.9 \pm 109.6$ | $51.6 \pm 0.4$ | $52.6 \pm 1.0$ | $50.9 \pm 2.1$ | $52.9 \pm 1.0$ |
| 110 | $2363.5 \pm 1250.5^\dagger$ | $2642.3 \pm 2081.4^\dagger$ | $52.0 \pm 0.9$ | $52.7 \pm 0.4$ | $51.2 \pm 1.4$ | $53.1 \pm 0.3$ |
| 200 | $7999.3 \pm 3411.9^\dagger$ | $9739.6 \pm 652.3^\dagger$ | $52.7 \pm 0.7$ | $53.6 \pm 0.6$ | $53.4 \pm 2.6$ | $55.2 \pm 0.7$ |
| 320 | $8272.4^\dagger$ | --$^\dagger$ | $60.8 \pm 4.2$ | $61.9 \pm 3.3$ | $101.8 \pm 58.5$ | $78.3 \pm 8.3$ |
| 440 | --$^\dagger$ | --$^\dagger$ | $1284.4 \pm 255.4^\dagger$ | $1290.7 \pm 484.4^\dagger$ | $3678.5 \pm 244.8^\dagger$ | $3502.4 \pm 989.5^\dagger$ |

**Table 12.4: Mean response time $\bar{R}$ (ms, mean $\pm$ 95% CI, $n = 3$) for $S = 10\text{ ms}$, $D = 0\text{ ms}$ (Calibrated A+B):**

| $\lambda$ | Mech. 1 measured | Mech. 1 simulated | Mech. 2 measured | Mech. 2 simulated | Mech. 3 measured | Mech. 3 simulated |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | $13.5 \pm 3.2$ | $13.0 \pm 2.4$ | $11.6 \pm 1.3$ | $11.4 \pm 1.4$ | $11.9 \pm 2.7$ | $11.7 \pm 1.4$ |
| 50 | $23.5 \pm 7.4$ | $19.2 \pm 1.1$ | $11.0 \pm 0.4$ | $11.5 \pm 0.8$ | $11.3 \pm 2.0$ | $11.8 \pm 0.8$ |
| 80 | $72.3 \pm 56.1$ | $60.3 \pm 54.9$ | $10.8 \pm 0.4$ | $12.1 \pm 1.0$ | $11.0 \pm 1.0$ | $12.3 \pm 1.0$ |
| 110 | $1335.0 \pm 1400.1^\dagger$ | $1313.7 \pm 1057.2^\dagger$ | $10.9 \pm 0.2$ | $12.1 \pm 0.4$ | $10.8 \pm 0.7$ | $12.4 \pm 0.4$ |
| 200 | $6660.7 \pm 986.3^\dagger$ | $6626.4 \pm 282.6^\dagger$ | $11.9 \pm 0.4$ | $13.1 \pm 0.6$ | $11.5 \pm 0.2$ | $13.5 \pm 0.6$ |
| 320 | $6900.8 \pm 3776.6^\dagger$ | $8447.7 \pm 1045.9^\dagger$ | $18.2 \pm 3.1$ | $21.3 \pm 3.3$ | $24.7 \pm 4.3$ | $23.6 \pm 4.0$ |
| 440 | $7251.9 \pm 592.4^\dagger$ | --$^\dagger$ | $1365.4 \pm 178.2^\dagger$ | $1250.1 \pm 484.4^\dagger$ | $1538.3 \pm 537.5^\dagger$ | $1560.6 \pm 495.7^\dagger$ |

*($^\dagger$Finite-horizon overload, nominal $\rho \ge 1$. Subtracting $\delta_{\text{rtt}} = 0.90, 1.79, 1.62\text{ ms}$ recovers Calibrated A. Throughput $X$ matched within $0.67\%$ across all 30 stable points.)*

![Validation Dashboard (D=40 ms, calibrated)](../../data/processed/part7-validation-calibrated/charts/04_validation_sim_vs_measured_cpu10_io40.png)

![Validation Relative Error Profile (D=40 ms, calibrated)](../../data/processed/part7-validation-calibrated/charts/05_validation_rel_error_cpu10_io40.png)

### 12.3 Discussion of Validation Discrepancies

Because Part 6 (`origin/verification` `c58aeaf`) verified the exact Part 5 engine (`origin/simulation` `a3342a4`/`122a01f`) over 220 runs (127/129 interval checks and 49/49 exact checks passing, including both `tandem` for mechanism 2 and `feedback` for mechanisms 1 and 3 at $D = 40\text{ ms}$), the discrepancies below are confirmed modeling abstractions rather than simulator bugs:

- **True mechanism 3 CPU overhead (Experiment A):** Re-running `check_mechanism.py` on `origin/mech3` `d480e00` separated wall-clock CPU phase ($10.543\text{ ms}$) from true thread CPU time ($10.131\text{ ms}$), raising server CPU overhead from $0.42$ to $0.59\text{ ms/req}$. Under Calibrated A alone, this fixes Mech 3's $D = 0, \lambda = 320$ miss (from $-24.7\%$ to $-10.9\%$ PASS), shrinks $D = 40, \lambda = 320$ from $-34.2\%$ ($-34.8\text{ ms}$) to $-24.7\%$ ($-25.1\text{ ms}$), brings $D = 40, \lambda = 440$ overload latency within $-4.8\%$ ($3500.8$ vs $3678.5\text{ ms}$), and lifts Mech 3 to **9/12 (`VALIDATED`, mean $6.0\%$ / $2.88\text{ ms}$)**.
- **Load-dependent loopback RTT from CPU C-states/DVFS (Experiment B):** Adding the independent $\lambda = 5$ fixed delay ($\delta_{\text{rtt}} = 0.90, 1.79, 1.62\text{ ms}$) eliminates the systematic low-load negative bias: at $D = 0, \lambda = 20$, error drops from $-16.8\%$ to $-1.4\%$ ($-0.16\text{ ms}$) on Mech 2 and from $-15.1\%$ to $-1.5\%$ ($-0.18\text{ ms}$) on Mech 3, and on $D = 40$ Mech 2 matches within $-0.56$ to $+1.07\text{ ms}$ ($-1.1\%$ to $+2.0\%$, overall mean $|\Delta\bar{R}| = 1.00\text{ ms}$, `11/12 VALIDATED`). However, adding that idle-measured constant overshoots warm-core $D = 0$ points at $\lambda = 110\text{–}320$ by $+1.2\text{ to }+3.2\text{ ms}$ (`Mech 2, λ = 320`: $+17.5\%$; `Mech 3, λ = 110, 200`: $+15.3\%$ and $+17.2\%$). Inspecting strictly isolated ($W_q = 0$) requests across the official $D = 0$ sweeps reveals that mean $R - T$ shrinks monotonically with arrival rate on this Windows 11/WSL2 host: from $1.927 \to 1.470 \to 1.126 \to 0.858 \to 0.686 \to 0.492\text{ ms}$ on Mech 2 (**3.9x smaller**) and from $2.211 \to 1.810 \to 1.227 \to 0.856 \to 0.702 \to 0.414\text{ ms}$ on Mech 3 (**5.3x smaller**) as $\lambda$ increases from $5 \to 200\text{ req/s}$ and P-cores exit power-saving C-states / raise DVFS frequency.
- **Remaining per-mechanism notes:** Mech 1 (`PARTIAL`, `4/6` in all models) passes all 3 $D = 40$ points ($-2.3\%, -8.3\%, +10.4\%$) and misses $D = 0$ at $\lambda = 50, 80$ ($-4.29\text{ ms}$ / $-18.2\%$ and $-12.03\text{ ms}$ / $-16.6\%$) under high single-server variance. Mech 2 (`VALIDATED`, `11/12` in all models) reaches $1.00\text{ ms}$ mean absolute error and matches $D = 40, \lambda = 440$ overload within $+0.5\%$. Mech 3 retains its $0.04$-core idle JVM background floor at $\lambda = 20$ ($U_{\text{cpu}}$ error $-15.7\% / -16.4\%$) and elevated variance at $D = 40, \lambda = 320$ ($101.8 \pm 58.5\text{ ms}$ measured vs $78.3 \pm 8.3\text{ ms}$ simulated, $-23.5\text{ ms}$ / $-23.1\%$).

---

## 13 Results and Analysis (Step 9)

Because mechanisms 1 and 3 do not reach `VALIDATED` across every calibration model, all comparisons below use the 126 shared-machine measurements directly (mean $\pm$ 95% Student-$t$ CI, $n = 3$).

**Table 13.1: Measured performance for $S = 10\text{ ms}$, $D = 40\text{ ms}$ ($X$ in req/s, $\bar{R}$ & $R_{p99}$ in ms, $U_{\text{cpu}}$ in cores):**

| $\lambda$ | M1 $X$ | M1 $\bar{R}$ | M1 $R_{p99}$ | M1 $U_{\text{cpu}}$ | M2 $X$ | M2 $\bar{R}$ | M2 $R_{p99}$ | M2 $U_{\text{cpu}}$ | M3 $X$ | M3 $\bar{R}$ | M3 $R_{p99}$ | M3 $U_{\text{cpu}}$ |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | $21.0 \pm 2.8$ | $57.0 \pm 1.6$ | 118.0 | 0.21 | $21.0 \pm 2.8$ | $52.5 \pm 0.6$ | 85.2 | 0.23 | $21.0 \pm 2.8$ | $52.4 \pm 2.4$ | 88.4 | 0.26 |
| 50 | $50.3 \pm 5.1$ | $74.6 \pm 15.2$ | 181.7 | 0.50 | $50.4 \pm 5.3$ | $51.7 \pm 1.1$ | 86.1 | 0.51 | $50.4 \pm 5.3$ | $51.3 \pm 1.6$ | 88.2 | 0.56 |
| 80 | $78.9 \pm 12.8$ | $135.8 \pm 23.1$ | 445.2 | 0.79 | $80.2 \pm 9.8$ | $51.6 \pm 0.4$ | 84.2 | 0.83 | $80.2 \pm 9.7$ | $50.9 \pm 2.1$ | 85.3 | 0.84 |
| 110 | $84.2 \pm 2.8$ | $2363.5 \pm 1250$ | 5014 | 1.00 | $109.2 \pm 4.8$ | $52.0 \pm 0.9$ | 91.4 | 1.17 | $109.2 \pm 5.0$ | $51.2 \pm 1.4$ | 86.3 | 1.16 |
| 200 | $37.8 \pm 28.1$ | $7999 \pm 3412$ | 10554 | 1.00 | $201.3 \pm 8.7$ | $52.7 \pm 0.7$ | 90.6 | 2.07 | $201.2 \pm 8.4$ | $53.4 \pm 2.6$ | 98.7 | 2.08 |
| 320 | $2.7 \pm 11.6^*$ | $8272^*$ | 8412 | 1.00 | $319.4 \pm 7.1$ | $60.8 \pm 4.2$ | 128.6 | 3.28 | $319.5 \pm 7.2$ | $101.8 \pm 58.5$ | 468.3 | 3.34 |
| 440 | $0.0^*$ | --$^*$ | -- | 1.00 | $384.8 \pm 11.0$ | $1284.4 \pm 255$ | 2292 | 4.00 | $315.5 \pm 93^*$ | $3678.5 \pm 245^*$ | 7445$^*$ | 3.98 |

**Table 13.2: Measured performance for $S = 10\text{ ms}$, $D = 0\text{ ms}$:**

| $\lambda$ | M1 $X$ | M1 $\bar{R}$ | M1 $R_{p99}$ | M1 $U_{\text{cpu}}$ | M2 $X$ | M2 $\bar{R}$ | M2 $R_{p99}$ | M2 $U_{\text{cpu}}$ | M3 $X$ | M3 $\bar{R}$ | M3 $R_{p99}$ | M3 $U_{\text{cpu}}$ |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | $21.1 \pm 3.1$ | $13.5 \pm 3.2$ | 61.0 | 0.21 | $21.1 \pm 2.7$ | $11.6 \pm 1.3$ | 46.8 | 0.23 | $21.0 \pm 2.8$ | $11.9 \pm 2.7$ | 50.2 | 0.25 |
| 50 | $50.4 \pm 5.3$ | $23.5 \pm 7.4$ | 103.7 | 0.51 | $50.4 \pm 5.3$ | $11.0 \pm 0.4$ | 51.1 | 0.53 | $50.4 \pm 5.3$ | $11.3 \pm 2.0$ | 47.3 | 0.57 |
| 80 | $79.4 \pm 12.0$ | $72.3 \pm 56.1$ | 340.5 | 0.82 | $80.4 \pm 9.7$ | $10.8 \pm 0.4$ | 46.0 | 0.83 | $80.4 \pm 9.8$ | $11.0 \pm 1.0$ | 46.4 | 0.86 |
| 110 | $94.1 \pm 8.2$ | $1335.0 \pm 1400$ | 3351 | 1.00 | $109.6 \pm 4.6$ | $10.9 \pm 0.2$ | 47.6 | 1.12 | $109.7 \pm 4.3$ | $10.8 \pm 0.7$ | 47.3 | 1.15 |
| 200 | $58.7 \pm 34.0$ | $6661 \pm 986$ | 10181 | 1.00 | $202.0 \pm 8.4$ | $11.9 \pm 0.4$ | 49.2 | 2.08 | $202.0 \pm 8.2$ | $11.5 \pm 0.2$ | 47.1 | 2.04 |
| 320 | $19.3 \pm 11.6$ | $6901 \pm 3777$ | 9230 | 1.00 | $320.2 \pm 6.5$ | $18.2 \pm 3.1$ | 65.2 | 3.25 | $320.1 \pm 6.9$ | $24.7 \pm 4.3$ | 93.8 | 3.38 |
| 440 | $22.4 \pm 43.5^*$ | $7252 \pm 592^*$ | 8453$^*$ | 1.00 | $379.8 \pm 8.6$ | $1365.4 \pm 178$ | 2417 | 3.99 | $375.9 \pm 11.7$ | $1538.3 \pm 538$ | 2610 | 4.00 |

*(Note on overload tables: under high timeout rates $P_{\text{fail}} = 0.58\text{–}0.99$, $\bar{R}$ is right-censored at $T_{\text{out}} = 10\text{ s}$ over surviving completions only, and $R_{p99}$ can slightly exceed $10{,}000\text{ ms}$ when read timeouts fire per I/O operation after headers arrive. Symmetric Student-$t$ intervals on high-variance overload rows are clamped to physical bounds $R, X \ge 0$ and $P_{\text{fail}} \in [0, 1]$ in the charts. Mechanism 2 at $D = 0, \lambda = 20$ retains borderline run `mech2_io0_r20_rep3` transparently.)*

![Response Time Comparison (D=40 ms)](../../data/processed/part7-validation/charts/01_compare_latency_cpu10_io40.png)

![Throughput & Failures Comparison (D=40 ms)](../../data/processed/part7-validation/charts/02_compare_throughput_failures_cpu10_io40.png)

![CPU Cores Used U_cpu (D=40 ms)](../../data/processed/part7-validation/charts/03_compare_cpu_cpu10_io40.png)

![Workload Effect: CPU-Only vs I/O-Heavy](../../data/processed/part7-validation/charts/06_workload_effect_cpu_vs_io.png)

### Key Observations
- **Low and moderate load ($\lambda \le 200$):** At $\lambda = 20$, all three mechanisms stay near $S + D$ plus $\approx 1.5\text{–}2.5\text{ ms}$ HTTP/timer overhead ($11.6\text{–}13.5\text{ ms}$ at $D = 0$; $52.4\text{–}57.0\text{ ms}$ at $D = 40$). Through $\lambda = 200$, mechanisms 2 and 3 match closely in $\bar{R}$ and $R_{p99}$ (mechanism 3 has slightly lower sample $R_{p99}$ at four points: $D = 0$ at $\lambda \in \{50, 110, 200\}$ and $D = 40$ at $\lambda = 110$, all with overlapping CIs).
- **Mechanism 1 single-core limit:** Saturates at $U_{\text{cpu}} = 1.00$ core ($X_{\max} = 94.1$ at $D=0$, $84.2\text{ req/s}$ at $D=40$); $P_{\text{fail}}$ climbs from $0.58\text{–}0.81$ at $\lambda = 200$ to $0.94\text{–}1.00$ at $\lambda = 440$.
- **Mechanisms 2 and 3 four-core scaling:** Both sustain $X \approx \lambda$ with $P_{\text{fail}} = 0$ through $\lambda = 320\text{ req/s}$ and reach $U_{\text{cpu}} = 4.00$ cores at $\lambda = 440$. Mechanism 3 uses $0.03\text{–}0.13$ cores more than mechanism 2 due to Spring Boot, Tomcat, and JVM work ($+0.59$ vs $+0.14\text{ ms/req}$).
- **Post-I/O contention ($D = 40\text{ ms}$ vs $D = 0\text{ ms}$):** Mechanism 2's decoupled event loop keeps $\bar{R}_{D=40} - \bar{R}_{D=0}$ flat at $40.7\text{–}42.6\text{ ms}$ through $\lambda = 320$ and preserves overload throughput ($384.8$ vs $379.8\text{ req/s}$). Mechanism 1 adds $+23.5\text{ ms}$ beyond $D$ at $\lambda = 80$. For mechanism 3, at $D = 0, \lambda = 320$ it is significantly slower than mechanism 2 ($24.7 \pm 4.3$ vs $18.2 \pm 3.1\text{ ms}$, paired difference $+6.50 \pm 1.18\text{ ms}$); at $D = 40, \lambda = 320$ its sample mean ($101.8 \pm 58.5\text{ ms}$, $R_{p99} = 468.3\text{ ms}$) exceeds mechanism 2 ($60.8 \pm 4.2\text{ ms}$, $R_{p99} = 128.6\text{ ms}$) but their 95% CIs overlap at $n = 3$ ($[43.3, 160.3]\text{ ms}$, paired difference $+41.0 \pm 62.6\text{ ms}$, not statistically different); in overload ($D = 40, \lambda = 440$), the gap is statistically clear ($3678.5 \pm 244.8$ vs $1284.4 \pm 255.4\text{ ms}$, $X = 315.5$ vs $384.8\text{ req/s}$). This high-load divergence is consistent with the architectural hypothesis that virtual threads must remount onto busy carrier threads after `Thread.sleep(40)`, compounding higher Spring Boot/Tomcat CPU overhead, though carrier scheduling was not directly profiled.

---

## 14 Conclusion and Limitations (Step 10)

### Conclusions
1. **Mechanism 1 (`asyncio`, $c=1$)** saturates near $1/S = 100\text{ req/s}$ and suffers additional post-I/O delay because callbacks share the single CPU thread.
2. **Mechanism 2 (Python 3.14t, $c=4$)** achieves lower latency and higher throughput at high load ($\lambda \ge 320\text{ req/s}$, with statistically clear separation at $D = 0, \lambda = 320$ and $D = 40, \lambda = 440$, while matching mechanism 3 through $\lambda = 200$) because the event loop and CPU workers are decoupled; its BkiTevSim model passed full validation across every calibration (11/12 stable points, mean $|\epsilon_{\bar{R}}| = 5.3\%$, mean $|\Delta\bar{R}| = 1.00\text{ ms}$ in Calibrated A+B).
3. **Mechanism 3 (Java 25 Loom, $c=4$)** matches mechanism 2 up to $\lambda = 200\text{ req/s}$ (nominal $\rho = 0.5$) and records slightly lower sample $R_{p99}$ at four lower-load points, but degrades more sharply at $\lambda \ge 320$ under $D = 40\text{ ms}$ ($3678.5$ vs $1284.4\text{ ms}$ at $\lambda = 440$; $101.8 \pm 58.5$ vs $60.8 \pm 4.2\text{ ms}$ at $\lambda = 320$, overlapping at $n = 3$), consistent with the carrier-remount hypothesis plus Spring Boot/Tomcat CPU overhead ($+0.59\text{ ms/req}$).

### Limitations
- **Runtime confounding:** Minimal Python HTTP servers (mechs. 1 & 2) versus full Spring Boot + Tomcat on JVM 25 (mech. 3); carrier-thread remounting was not directly profiled.
- **Validation scope and C-state RTT shift:** Only mechanism 2 stayed `VALIDATED` across all models; mechanism 3 reached `VALIDATED` (9/12) in Calibrated A but `PARTIAL` (7/12) in Calibrated A+B because idle-measured loopback RTT ($1.62\text{–}1.79\text{ ms}$) drops $4\text{–}5\times$ under warm-core load, while background JVM CPU and GC pauses remain unmodeled.
- **Replication width near saturation:** $n = 3$ ($t_{0.975,2} = 4.303$) and $\tau = 15\text{ s}$ yield wide intervals at nominal $\rho = 0.8$ (overlapping CIs between mechs. 2 and 3 at $D = 40, \lambda = 320$).
- **Scope:** One WSL2 host (Intel Core i7-13620H), timer-simulated I/O, and load-generator schedule limits in deep overload ($\lambda \ge 320$ for mech. 1).

---

## 15.4 User Manual: Validation and Analysis (Part 7)

```bash
python3 -m unittest analysis/test_analysis.py -v

python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --raw-dir data/raw --run-sim --sim-dir simulation \
  --out-dir data/processed/part7-validation

python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --raw-dir data/raw --run-sim --sim-dir simulation \
  --sim-overrides analysis/configs/calibrated_overrides.json \
  --out-dir data/processed/part7-validation-calibrated
```
