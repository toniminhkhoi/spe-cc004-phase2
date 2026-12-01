# Sections 12, 13, 14 & 15.4: Validation, Results, Conclusion and Manual (Part 7)

**Tiếng Việt:** [part7-validation-analysis.vi.md](part7-validation-analysis.vi.md)  
**Drop-in LaTeX for `Spe-Ass-Phase2-DRAFT-CC-004.pdf`:** [part7-validation-analysis.tex](part7-validation-analysis.tex)

Aligned to the exact section numbering, notation, and units of `Spe-Ass-Phase2-DRAFT-CC-004.pdf` ($\lambda, S, D, c, \rho, \bar{R}, R_{p99}, X, U_{\text{cpu}}$ in cores, $P_{\text{fail}}, \ell_{p99}, W, \tau, T_{\text{out}}$).

---

## Drop-in Updates for Earlier `[TODO]` Markers in the Draft

- **Table 0.1 (Group Members):** `8 | Trần Anh Quân | 2353014 | Part 7: validation and analysis`
- **Abstract (`[TODO]`):** On four physical cores with $S = 10\text{ ms}$ and $D = 40\text{ ms}$, mechanism 1 saturates near $100\text{ req/s}$ (peak $X = 84.2\text{ req/s}$), whereas mechanisms 2 and 3 keep up to $320\text{ req/s}$ with zero failures; near saturation ($\lambda = 320\text{ req/s}$) mechanism 2 achieves lower latency ($60.8 \pm 4.2\text{ ms}$, $R_{p99} = 128.6\text{ ms}$) than mechanism 3 ($101.8 \pm 58.5\text{ ms}$, $R_{p99} = 468.3\text{ ms}$) because virtual threads must remount on a busy carrier thread after the I/O wait.
- **Section 5 (`[TODO: number of repetitions]`):** $3 \times 7 \times 2 = 42$ configurations, each repeated $n = 3$ times with different random seeds (**126 runs in total**).
- **Table 7.1 (Wall clock vs CPU time):** Keep existing numbers; note in caption that they were measured on **AMD Ryzen 5 5600X** (24/11 & 28/11) to demonstrate the wall-clock bug independently of the measurement host.
- **Section 9.1, 9.2, 9.3 & 9.5 (Official Intel i7-13620H Machine, Tables 9.1–9.2, Figure 9.1 & Evidence):**
  - **Machine:** 13th Gen Intel Core i7-13620H — **10 physical cores, 16 logical CPUs** (**6 P-cores with SMT** on host logical CPUs `0–11` + **4 E-cores without SMT** on host logical CPUs `12–15`; verified via `GetLogicalProcessorInformationEx` and WSL2 `lscpu -e=CPU,CORE`, see `data/processed/bench_logs/evidence_lscpu.png`). Inside WSL2, Hyper-V exposes the 16 host CPUs uniformly as 8 virtual cores $\times$ 2 threads (`0/1`, `2/3`, ..., `14/15`).
  - **Core split (Table 9.1):** Service on `taskset -c 0,2,4,6` (P-cores 0–3), SMT siblings `1,3,5,7` idle, load generator on `--pin-cpus 8,9,10,11` (P-cores 4–5), E-cores `12–15` unused.
  - **Intel `--spin-ms` check (Table 9.2, Mech 2, $\lambda = 320$, $S=10$, $D=40$, `seed=1000`, `spin_ms_check_intel.csv`):** `--spin-ms 0` → `CV_sched=0.992`, `CV_sent=1.012`, $\ell_{p99} = 1.26\text{ ms}$ (exceeds `1.0 ms`); `--spin-ms 2` → `CV_sched=0.992`, `CV_sent=0.992`, $\ell_{p99} = 0.13\text{ ms}$.
  - **Re-plotted Figure 9.1 (`data/processed/bench_logs/fig9_1_overload_lag_intel.png`):** Official Intel `seed=1010` (`rep2`, $\lambda = 440, D = 40\text{ ms}$): Mech 3 reaches 2,637 open requests with per-second $\ell_{p99}$ spikes to `87.4 ms` (overall $\ell_{p99} = 22.0\text{ ms}$, $|\Delta\text{CV}| = 0.130$, 50 timeouts); Mech 2 stays $\le 883$ open ($\ell_{p99} = 0.16\text{ ms}$).
  - **Live saturation evidence PNGs:** `data/processed/bench_logs/evidence_{lscpu,mech1,mech2,mech3}.png` (startup log, `/health`, per-CPU saturation bars, `top -H` & `ps -L`).
  - **Procedure:** $n = 3$ repetitions, $W = 3\text{ s}$, $\tau = 15\text{ s}$, $T_{\text{out}} = 10\text{ s}$, pause $= 2\text{ s}$, `base_seed = 1000`, `shuffle = true`, `--spin-ms 2`, `--cpu-interval 0.5`, `--save-body`. After any overload run ($\rho \ge 1$), the service is restarted cleanly so leftover server backlog does not contaminate the next run (mechanism 3 runs a 3 s JIT warm-up burst after each start).
  - **Load generator accuracy (90 stable runs):** median $\ell_{p99} = 0.356\text{ ms}$, $\max |\text{CV}_{\text{sent}} - \text{CV}_{\text{sched}}| = 0.0013$, $\max$ loadgen CPU $= 0.41$ cores; **89/90 stable runs (98.9%)** pass every Section 9.4 check. The single borderline exception (`mech2_io0_r20_rep3`, $\ell_{p99} = 1.067\text{ ms}$ vs $1.0\text{ ms}$, $|\Delta\text{CV}| = 0.0001$, zero failures) is retained transparently to preserve $n = 3$ (excluding it via `--exclude-flagged-stable` changes that point's validation error only from $-16.8\%$ to $-16.1\%$ while widening $t_{0.975,n-1}$ from $4.303$ to $12.706$, leaving verdicts unchanged).
- **Appendix B (Code Versions):** Update/add `Simulation | origin/simulation 0b41344 (engine a3342a4)`, `Verification | origin/verification c58aeaf (Part 6)`, and `Validation & analysis | origin/validation (Part 7)`.

---

## 12 Validation (Part 7)

### 12.1 Method and Parameter Estimation

Validation compares the verified Part 5 BkiTevSim model (Sections 10–11) against all 126 real shared-machine measurements. To eliminate arrival-stream noise, `analysis/sim_bridge.py` passes each real run's exact `seed_used` into `simulation/run_sim.py` (**Common Random Numbers** on the Poisson arrival stream via `arrival_seed`; exponential CPU demands $T \sim \text{Exp}(S)$ are drawn independently by each runtime's RNG and BkiTevSim's `service_seed`). For each configuration we compute:
- two-sided 95% Student-$t$ replication CIs ($n = 3$, $t_{0.975,2} = 4.303$): $\bar{Y} \pm 4.303\, s_Y / \sqrt{3}$;
- signed relative error $\epsilon = 100\,(\bar{Y}_{\text{sim}} - \bar{Y}_{\text{meas}}) / \bar{Y}_{\text{meas}}$;
- paired-$t$ 95% CI on seed-matched differences $d_i = Y_{\text{sim}, i} - Y_{\text{meas}, i}$.

Verdicts are evaluated strictly on **stable** operating points ($\rho = \lambda S / c < 1$); overload runs ($\rho \ge 1$) are finite transient episodes and excluded from steady-state verdicts. A stable point passes when $|\epsilon_{\bar{R}}| \le 15\%$, $|\epsilon_X| \le 10\%$, and $|\epsilon_{U_{\text{cpu}}}| \le 15\%$ simultaneously (`VALIDATED`: $\ge 75\%$; `PARTIAL`: $50\%\text{–}74\%$; `NOT_VALIDATED`: $< 50\%$). These tolerances follow standard queueing capacity-planning practice (Jain, 1991): throughput $X$ is conservation-bound ($\le 10\%$), whereas $\bar{R}$ and $U_{\text{cpu}}$ amplify queueing sensitivity near saturation ($\le 15\%$).

We evaluate both an **uncalibrated baseline** (nominal $S = 10\text{ ms}$, zero overhead/timer bias) and an **independently calibrated model** using only pre-sweep measurements from `check_timer.py` and `check_mechanism.py` (no fitting to sweep residuals; since `check_mechanism.py` runs at $D = 0$, it measures total `pre + post` overhead — $0.10$, $0.14$, and $0.42\text{ ms}$ — apportioned $\approx 70/30$ into `0.30 / 0.12 ms` request-parse/response-serialize for Mech 3, while placing Mech 1's $0.10\text{ ms}$ in `pre` changes stable $\bar{R}$ by $< 0.2\text{ ms}$):

| Mechanism | Saturation $X$ (req/s) | $U_{\text{cpu}}$ (cores) | $\bar{S}_{\text{consumed}}$ (ms) | Server overhead (`pre` / `post`, ms) | $\delta_{\text{timer}}$ (ms) |
|---|---:|---:|---:|---:|---:|
| Mechanism 1 ($c = 1$) | 100.2 | 0.995 | 9.826 | 0.10 / 0.00 | 0.53 |
| Mechanism 2 ($c = 4$) | 387.0 | 3.980 | 10.144 | 0.14 / 0.00 | 0.53 |
| Mechanism 3 ($c = 4$) | 361.7 | 3.990 | 10.625 | 0.30 / 0.12 | 0.53 |

### 12.2 Validation Results

| Mechanism | Model | Verdict | Stable Passed | Mean $|\epsilon_{\bar{R}}|$ (%) | Max $|\epsilon_{\bar{R}}|$ (%) | Mean $|\epsilon_X|$ (%) | Mean $|\epsilon_U|$ (%) | Paired-$t$ $0 \in \text{CI}(\Delta\bar{R})$ |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Mech. 1 ($c=1$) | Uncalibrated | **PARTIAL** | 4/6 | 13.0 | 23.2 | 0.3 | 3.8 | 6/6 |
| Mech. 1 ($c=1$) | Calibrated | **PARTIAL** | 4/6 | 12.3 | 22.0 | 0.2 | 3.2 | 6/6 |
| Mech. 2 ($c=4$) | Uncalibrated | **VALIDATED** | 11/12 | 6.3 | 18.0 | 0.0 | 4.6 | 4/12 |
| Mech. 2 ($c=4$) | Calibrated | **VALIDATED** | 11/12 | 5.5 | 16.8 | 0.0 | 3.6 | 6/12 |
| Mech. 3 ($c=4$) | Uncalibrated | **PARTIAL** | 7/12 | 10.4 | 34.2 | 0.1 | 8.0 | 10/12 |
| Mech. 3 ($c=4$) | Calibrated | **PARTIAL** | 8/12 | 6.9 | 27.9 | 0.1 | 6.0 | 12/12 |

**Table 12.1 — Mean response time $\bar{R}$ (ms, mean $\pm$ 95% CI, $n = 3$) for $S = 10\text{ ms}$, $D = 40\text{ ms}$ (calibrated):**

| $\lambda$ | Mech. 1 measured | Mech. 1 simulated | Mech. 2 measured | Mech. 2 simulated | Mech. 3 measured | Mech. 3 simulated |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | $57.0 \pm 1.6$ | $54.8 \pm 3.3$ | $52.5 \pm 0.6$ | $50.2 \pm 1.4$ | $52.4 \pm 2.4$ | $50.5 \pm 1.4$ |
| 50 | $74.6 \pm 15.2$ | $67.5 \pm 2.1$ | $51.7 \pm 1.1$ | $50.2 \pm 0.8$ | $51.3 \pm 1.6$ | $50.5 \pm 0.8$ |
| 80 | $135.8 \pm 23.1$ | $149.0 \pm 109.6$ | $51.6 \pm 0.4$ | $50.8 \pm 1.0$ | $50.9 \pm 2.1$ | $51.1 \pm 1.0$ |
| 110 | $2363.5 \pm 1250.5^\dagger$ | $2641.4 \pm 2081.4^\dagger$ | $52.0 \pm 0.9$ | $50.9 \pm 0.4$ | $51.2 \pm 1.4$ | $51.3 \pm 0.3$ |
| 200 | $7999.3 \pm 3411.9^\dagger$ | $9738.7 \pm 652.3^\dagger$ | $52.7 \pm 0.7$ | $51.8 \pm 0.6$ | $53.4 \pm 2.6$ | $53.3 \pm 0.7$ |
| 320 | $8272.4^\dagger$ | —$^\dagger$ | $60.8 \pm 4.2$ | $60.1 \pm 3.3$ | $101.8 \pm 58.5$ | $73.4 \pm 7.5$ |
| 440 | —$^\dagger$ | —$^\dagger$ | $1284.4 \pm 255.4^\dagger$ | $1288.9 \pm 484.4^\dagger$ | $3678.5 \pm 244.8^\dagger$ | $3133.3 \pm 981.3^\dagger$ |

**Table 12.2 — Mean response time $\bar{R}$ (ms, mean $\pm$ 95% CI, $n = 3$) for $S = 10\text{ ms}$, $D = 0\text{ ms}$ (calibrated):**

| $\lambda$ | Mech. 1 measured | Mech. 1 simulated | Mech. 2 measured | Mech. 2 simulated | Mech. 3 measured | Mech. 3 simulated |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | $13.5 \pm 3.2$ | $12.1 \pm 2.4$ | $11.6 \pm 1.3$ | $9.6 \pm 1.4$ | $11.9 \pm 2.7$ | $9.9 \pm 1.4$ |
| 50 | $23.5 \pm 7.4$ | $18.3 \pm 1.1$ | $11.0 \pm 0.4$ | $9.7 \pm 0.8$ | $11.3 \pm 2.0$ | $10.0 \pm 0.8$ |
| 80 | $72.3 \pm 56.1$ | $59.4 \pm 54.9$ | $10.8 \pm 0.4$ | $10.3 \pm 1.0$ | $11.0 \pm 1.0$ | $10.5 \pm 1.0$ |
| 110 | $1335.0 \pm 1400.1^\dagger$ | $1312.8 \pm 1057.2^\dagger$ | $10.9 \pm 0.2$ | $10.3 \pm 0.4$ | $10.8 \pm 0.7$ | $10.6 \pm 0.4$ |
| 200 | $6660.7 \pm 986.3^\dagger$ | $6625.4 \pm 282.6^\dagger$ | $11.9 \pm 0.4$ | $11.3 \pm 0.6$ | $11.5 \pm 0.2$ | $11.6 \pm 0.6$ |
| 320 | $6900.8 \pm 3776.6^\dagger$ | $8446.8 \pm 1045.8^\dagger$ | $18.2 \pm 3.1$ | $19.5 \pm 3.3$ | $24.7 \pm 4.3$ | $20.9 \pm 3.7$ |
| 440 | $7251.9 \pm 592.4^\dagger$ | —$^\dagger$ | $1365.4 \pm 178.2^\dagger$ | $1248.4 \pm 484.4^\dagger$ | $1538.3 \pm 537.5^\dagger$ | $1432.4 \pm 491.1^\dagger$ |

*($^\dagger$Finite-horizon overload $\rho \ge 1$. Throughput $X$ matched within $0.5\%$ across all stable points.)*

![Validation Dashboard (D=40 ms, calibrated)](../../data/processed/part7-validation-calibrated/charts/04_validation_sim_vs_measured_cpu10_io40.png)

![Validation Relative Error Profile (D=40 ms, calibrated)](../../data/processed/part7-validation-calibrated/charts/05_validation_rel_error_cpu10_io40.png)

### 12.3 Discussion of Validation Discrepancies

Note the distinction between statistical and engineering significance in Section 12.2: mechanism 2's tight measurement variance ($\pm 0.4\text{–}1.1\text{ ms}$) makes its physical $\approx 1.5\text{ ms}$ loopback HTTP/TCP RTT statistically non-zero ($0 \notin \text{CI}$ on 6/12 points) despite only $1\text{–}4\%$ relative error, whereas mechanism 3's larger run-to-run variance ($\pm 2.0\text{–}58.5\text{ ms}$, $t_{0.975,2} = 4.303$) yields wide paired-$t$ CIs covering zero on 12/12 points even at $-27.9\%$ error.

Because Part 6 (`origin/verification` `c58aeaf`) verified the exact Part 5 engine (`origin/simulation` `a3342a4`/`0b41344`) over 220 runs—127/129 interval checks and 49/49 exact checks passing, including both `tandem` (mechanism 2) and `feedback` (mechanisms 1 & 3) at $D = 40\text{ ms}$—the discrepancies below are confirmed modeling abstractions rather than simulator bugs:

- **Mechanism 2 (`VALIDATED`, 11/12 stable points):** Calibrated $D = 40\text{ ms}$ errors stay within $-4.5\%$ to $-1.2\%$ across all six stable rates, and $\lambda = 440$ overload matches within $+0.3\%$ ($1288.9$ vs $1284.4\text{ ms}$). The single stable miss ($D = 0, \lambda = 20$: $-16.8\%$) comes from $\approx 1.5\text{ ms}$ unmodeled loopback HTTP/TCP RTT on a $10\text{ ms}$ baseline.
- **Mechanism 1 (`PARTIAL`, 4/6 stable points):** All 6/6 stable points have $0 \in \text{CI}(\Delta\bar{R})$ and all three $D = 40\text{ ms}$ points pass ($\le 9.8\%$); the two $D = 0$ misses ($\lambda = 50, 80$) reflect loopback HTTP latency plus finite-window variance on a single server.
- **Mechanism 3 (`PARTIAL`, 8/12 stable points):** Adding the independent $0.42\text{ ms}$ Spring Boot/Tomcat CPU overhead from `check_mechanism.py` cuts mean latency error from $10.4\%$ to $6.9\%$ and achieves 12/12 paired-$t$ CI coverage (and matches $D = 40, \lambda = 440$ throughput $314.4$ vs $315.5\text{ req/s}$). Four stable points still miss the $\pm 15\%$ bar: $\lambda = 20$ ($\approx 0.04$ cores background JVM/Tomcat CPU and $\approx 1.5\text{ ms}$ HTTP RTT), $D = 0, \lambda = 320$ ($-15.1\%$), and $D = 40, \lambda = 320$ ($101.8 \pm 58.5\text{ ms}$ measured vs $73.4 \pm 7.5\text{ ms}$ simulated), where Tomcat, GC pauses, and carrier-remount bursts widen tail queueing.

---

## 13 Results and Analysis (Step 9)

Because mechanisms 1 and 3 reached `PARTIAL` validation, all comparisons below use the 126 shared-machine measurements directly (mean $\pm$ 95% Student-$t$ CI, $n = 3$).

**Table 13.1 — Measured performance for $S = 10\text{ ms}$, $D = 40\text{ ms}$ ($X$ in req/s, $\bar{R}$ & $R_{p99}$ in ms, $U_{\text{cpu}}$ in cores):**

| $\lambda$ | M1 $X$ | M1 $\bar{R}$ | M1 $R_{p99}$ | M1 $U_{\text{cpu}}$ | M2 $X$ | M2 $\bar{R}$ | M2 $R_{p99}$ | M2 $U_{\text{cpu}}$ | M3 $X$ | M3 $\bar{R}$ | M3 $R_{p99}$ | M3 $U_{\text{cpu}}$ |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | $21.0 \pm 2.8$ | $57.0 \pm 1.6$ | 118.0 | 0.21 | $21.0 \pm 2.8$ | $52.5 \pm 0.6$ | 85.2 | 0.23 | $21.0 \pm 2.8$ | $52.4 \pm 2.4$ | 88.4 | 0.26 |
| 50 | $50.3 \pm 5.1$ | $74.6 \pm 15.2$ | 181.7 | 0.50 | $50.4 \pm 5.3$ | $51.7 \pm 1.1$ | 86.1 | 0.51 | $50.4 \pm 5.3$ | $51.3 \pm 1.6$ | 88.2 | 0.56 |
| 80 | $78.9 \pm 12.8$ | $135.8 \pm 23.1$ | 445.2 | 0.79 | $80.2 \pm 9.8$ | $51.6 \pm 0.4$ | 84.2 | 0.83 | $80.2 \pm 9.7$ | $50.9 \pm 2.1$ | 85.3 | 0.84 |
| 110 | $84.2 \pm 2.8$ | $2363.5 \pm 1250$ | 5014 | 1.00 | $109.2 \pm 4.8$ | $52.0 \pm 0.9$ | 91.4 | 1.17 | $109.2 \pm 5.0$ | $51.2 \pm 1.4$ | 86.3 | 1.16 |
| 200 | $37.8 \pm 28.1$ | $7999 \pm 3412$ | 10554 | 1.00 | $201.3 \pm 8.7$ | $52.7 \pm 0.7$ | 90.6 | 2.07 | $201.2 \pm 8.4$ | $53.4 \pm 2.6$ | 98.7 | 2.08 |
| 320 | $2.7 \pm 11.6^*$ | $8272^*$ | 8412 | 1.00 | $319.4 \pm 7.1$ | $60.8 \pm 4.2$ | 128.6 | 3.28 | $319.5 \pm 7.2$ | $101.8 \pm 58.5$ | 468.3 | 3.34 |
| 440 | $0.0^*$ | —$^*$ | — | 1.00 | $384.8 \pm 11.0$ | $1284.4 \pm 255$ | 2292 | 4.00 | $315.5 \pm 93^*$ | $3678.5 \pm 245^*$ | 7445$^*$ | 3.98 |

**Table 13.2 — Measured performance for $S = 10\text{ ms}$, $D = 0\text{ ms}$:**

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
- **Low load ($\lambda = 20$):** All three mechanisms stay near $S + D$ plus $\approx 1.5\text{–}2.5\text{ ms}$ HTTP/timer overhead ($11.6\text{–}13.5\text{ ms}$ at $D = 0$; $52.4\text{–}57.0\text{ ms}$ at $D = 40$).
- **Mechanism 1 single-core limit:** Saturates at $U_{\text{cpu}} = 1.00$ core ($X_{\max} = 94.1$ at $D=0$, $84.2\text{ req/s}$ at $D=40$); $P_{\text{fail}}$ climbs from $0.58\text{–}0.81$ at $\lambda = 200$ to $0.94\text{–}1.00$ at $\lambda = 440$.
- **Mechanisms 2 and 3 four-core scaling:** Both sustain $X \approx \lambda$ with $P_{\text{fail}} = 0$ through $\lambda = 320\text{ req/s}$ and reach $U_{\text{cpu}} = 4.00$ cores at $\lambda = 440$. Mechanism 3 uses $0.03\text{–}0.13$ cores more than mechanism 2 due to Spring Boot, Tomcat, and JVM work.
- **Post-I/O contention ($D = 40\text{ ms}$ vs $D = 0\text{ ms}$):** Mechanism 2's decoupled event loop keeps $\bar{R}_{D=40} - \bar{R}_{D=0}$ flat at $40.7\text{–}42.6\text{ ms}$ through $\lambda = 320$ and preserves overload throughput ($384.8$ vs $379.8\text{ req/s}$). Mechanism 1 adds $+23.5\text{ ms}$ beyond $D$ at $\lambda = 80$, and mechanism 3 adds $+37.1\text{ ms}$ beyond $D$ at $\lambda = 320$ ($\bar{R} = 101.8\text{ ms}$, $R_{p99} = 468.3\text{ ms}$ vs mechanism 2's $60.8\text{ ms}$ and $128.6\text{ ms}$) and drops to $315.5\text{ req/s}$ ($\bar{R} = 3678.5\text{ ms}$) at $\lambda = 440$ because virtual threads must remount onto busy carrier threads after `Thread.sleep(40)`.

---

## 14 Conclusion and Limitations (Step 10)

### Conclusions
1. **Mechanism 1 (`asyncio`, $c=1$)** saturates near $1/S = 100\text{ req/s}$ and suffers additional post-I/O delay because callbacks share the single CPU thread.
2. **Mechanism 2 (Python 3.14t, $c=4$)** achieves the best throughput ($380\text{–}385\text{ req/s}$) and lowest tail latency across both workloads because the event loop and CPU workers are decoupled; its BkiTevSim model passed full validation (11/12 stable points, mean latency error $5.5\%$).
3. **Mechanism 3 (Java 25 Loom, $c=4$)** matches mechanism 2 up to $\lambda = 200\text{ req/s}$ ($\rho = 0.5$), but degrades more sharply near and above saturation under $D = 40\text{ ms}$ due to carrier-thread remount contention plus Spring Boot/Tomcat CPU overhead ($+0.42\text{ ms/req}$).

### Limitations
- **Runtime confounding:** Minimal Python HTTP servers (mechs. 1 & 2) versus full Spring Boot + Tomcat on JVM 25 (mech. 3).
- **Partial validation (mechs. 1 & 3):** Loopback HTTP latency, background JVM CPU, and GC pauses are outside the DES model; final comparisons therefore rely on measured data.
- **Replication width near saturation:** $n = 3$ ($t_{0.975,2} = 4.303$) and $\tau = 15\text{ s}$ yield wide intervals at $\rho = 0.8$.
- **Scope:** One WSL2 host (Intel Core i7-13620H), timer-simulated I/O, and load-generator schedule limits in deep overload ($\lambda \ge 320$ for mech. 1).

---

## 15.4 User Manual — Validation and Analysis (Part 7)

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
