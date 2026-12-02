# Part 7 Validation & Analysis Summary (`shared_benchmark`)

- **Generated (UTC):** 2026-12-02 07:09:26 UTC
- **Confidence level:** 95% two-sided Student-t intervals
- **Measured runs ingested:** 126
- **Simulated runs loaded:** 126
- **Matched validation points:** 42

## 1. Measurement Quality Screening

- Total measured runs: **126** (stable $\rho < 1$: **90**, of which **89** pass all severe screening checks; finite-horizon overload $\rho \ge 1$: **36**).
- Runs with severe quality flags (retained transparently, never dropped): **10**.

## 2. Model Validation Verdicts (Stable Regime, $\rho < 1$)

Engineering tolerances (from config): $R_{\text{mean}}$ relative error $\le 15\%$, throughput $X$ $\le 10\%$, CPU use $U_{\text{cpu}}$ $\le 15\%$.

| Mechanism | Verdict | Stable Passed | Mean $|\epsilon_R|$ (%) | Max $|\epsilon_R|$ (%) | Mean $|\epsilon_X|$ (%) | Mean $|\epsilon_U|$ (%) | Sim Conclusions Allowed? |
|---|---|---:|---:|---:|---:|---:|---|
| Mech 1: Single-thread (asyncio) | **PARTIAL** | 4/6 | 13.0 | 23.2 | 0.3 | 3.8 | **No** |
| Mech 2: Kernel threads (Python 3.14t) | **VALIDATED** | 11/12 | 6.3 | 18.0 | 0.0 | 4.6 | Yes |
| Mech 3: Virtual threads (Java Loom) | **PARTIAL** | 7/12 | 10.4 | 34.2 | 0.1 | 8.0 | **No** |

### Limitations & Notes: Mech 1: Single-thread (asyncio)
- Only 4/6 stable points (66.7%) met engineering validation tolerances; restrict simulation commentary strictly to validated points.
- 8 overload point(s) (nominal rho >= 1) describe finite-horizon transient episodes only and are excluded from steady-state validation.
- Largest stable latency mismatch: 23.2% at cpu10_io0, lambda=50 req/s (meas=23.53 ms vs sim=18.07 ms).

### Limitations & Notes: Mech 2: Kernel threads (Python 3.14t)
- 1/12 stable operating point(s) contain runs with severe quality flags (e.g., send lag or CV distortion); inspect run-level flags.
- 2 overload point(s) (nominal rho >= 1) describe finite-horizon transient episodes only and are excluded from steady-state validation.
- Largest stable latency mismatch: 18.0% at cpu10_io0, lambda=20 req/s (meas=11.60 ms vs sim=9.51 ms).

### Limitations & Notes: Mech 3: Virtual threads (Java Loom)
- Only 7/12 stable points (58.3%) met engineering validation tolerances; restrict simulation commentary strictly to validated points.
- 2 overload point(s) (nominal rho >= 1) describe finite-horizon transient episodes only and are excluded from steady-state validation.
- Largest stable latency mismatch: 34.2% at cpu10_io40, lambda=320 req/s (meas=101.75 ms vs sim=66.99 ms).

## 3. Measured Performance Summary (95% Student-t CI)

| Mechanism | Workload | $\lambda$ (req/s) | $\rho_{\text{nom}}$ | Regime | $n$ | $R_{\text{mean}}$ (ms) | $R_{p99}$ (ms) | $X$ (req/s) | $U_{\text{cpu}}$ (cores) | Fail (%) | Flagged |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| mech1_single | cpu10_io0 | 20 | 0.20 | stable | 3 | 13.52 ± 3.18 | 60.95 ± 30.03 | 21.1 ± 3.1 | 0.21 ± 0.01 | 0.0 | 0/3 |
| mech1_single | cpu10_io0 | 50 | 0.50 | stable | 3 | 23.53 ± 7.36 | 103.70 ± 7.71 | 50.4 ± 5.3 | 0.51 ± 0.08 | 0.0 | 0/3 |
| mech1_single | cpu10_io0 | 80 | 0.80 | stable | 3 | 72.33 ± 56.06 | 340.51 ± 415.29 | 79.4 ± 12.0 | 0.82 ± 0.07 | 0.0 | 0/3 |
| mech1_single | cpu10_io0 | 110 | 1.10 | finite_transient_overload | 3 | 1334.95 ± 1400.06 | 3350.82 ± 3324.32 | 94.1 ± 8.2 | 1.00 ± 0.01 | 0.0 | 0/3 |
| mech1_single | cpu10_io0 | 200 | 2.00 | finite_transient_overload | 3 | 6660.67 ± 986.28 | 10180.68 ± 2267.29 | 58.7 ± 34.0 | 1.00 ± 0.01 | 57.7 | 0/3 |
| mech1_single | cpu10_io0 | 320 | 3.20 | finite_transient_overload | 3 | 6900.79 ± 3776.55 | 9230.18 ± 5886.50 | 19.3 ± 11.6 | 1.00 ± 0.01 | 90.6 | 0/3 |
| mech1_single | cpu10_io0 | 440 | 4.40 | finite_transient_overload | 3 | 7251.94 ± 592.38 | 8453.42 ± 3126.04 | 22.4 ± 43.5 | 1.00 ± 0.01 | 93.5 | 3/3 |
| mech1_single | cpu10_io40 | 20 | 0.20 | stable | 3 | 57.01 ± 1.61 | 117.99 ± 34.69 | 21.0 ± 2.8 | 0.21 ± 0.02 | 0.0 | 0/3 |
| mech1_single | cpu10_io40 | 50 | 0.50 | stable | 3 | 74.62 ± 15.20 | 181.66 ± 78.74 | 50.3 ± 5.1 | 0.50 ± 0.03 | 0.0 | 0/3 |
| mech1_single | cpu10_io40 | 80 | 0.80 | stable | 3 | 135.77 ± 23.13 | 445.16 ± 196.04 | 78.9 ± 12.8 | 0.79 ± 0.12 | 0.0 | 0/3 |
| mech1_single | cpu10_io40 | 110 | 1.10 | finite_transient_overload | 3 | 2363.50 ± 1250.49 | 5014.14 ± 2289.97 | 84.2 ± 2.8 | 1.00 ± 0.01 | 0.0 | 0/3 |
| mech1_single | cpu10_io40 | 200 | 2.00 | finite_transient_overload | 3 | 7999.28 ± 3411.89 | 10553.87 ± 486.51 | 37.8 ± 28.1 | 1.00 ± 0.01 | 81.3 | 0/3 |
| mech1_single | cpu10_io40 | 320 | 3.20 | finite_transient_overload | 3 | 8272.37 (n<2) | 8411.68 (n<2) | 2.7 ± 11.6 | 1.00 ± 0.01 | 99.2 | 2/3 |
| mech1_single | cpu10_io40 | 440 | 4.40 | finite_transient_overload | 3 | N/A | N/A | 0.0 ± 0.0 | 1.00 ± 0.00 | 100.0 | 3/3 |
| mech2_kernel | cpu10_io0 | 20 | 0.05 | stable | 3 | 11.60 ± 1.28 | 46.78 ± 8.62 | 21.1 ± 2.7 | 0.23 ± 0.05 | 0.0 | 1/3 |
| mech2_kernel | cpu10_io0 | 50 | 0.12 | stable | 3 | 11.04 ± 0.37 | 51.10 ± 7.84 | 50.4 ± 5.3 | 0.53 ± 0.05 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io0 | 80 | 0.20 | stable | 3 | 10.81 ± 0.44 | 46.03 ± 3.53 | 80.4 ± 9.7 | 0.83 ± 0.09 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io0 | 110 | 0.28 | stable | 3 | 10.95 ± 0.15 | 47.55 ± 4.03 | 109.6 ± 4.6 | 1.12 ± 0.10 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io0 | 200 | 0.50 | stable | 3 | 11.88 ± 0.41 | 49.19 ± 1.88 | 202.0 ± 8.4 | 2.08 ± 0.16 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io0 | 320 | 0.80 | stable | 3 | 18.17 ± 3.11 | 65.22 ± 4.49 | 320.2 ± 6.5 | 3.25 ± 0.16 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io0 | 440 | 1.10 | finite_transient_overload | 3 | 1365.36 ± 178.18 | 2416.89 ± 671.97 | 379.8 ± 8.6 | 3.99 ± 0.06 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io40 | 20 | 0.05 | stable | 3 | 52.53 ± 0.63 | 85.18 ± 15.63 | 21.0 ± 2.8 | 0.23 ± 0.04 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io40 | 50 | 0.12 | stable | 3 | 51.67 ± 1.10 | 86.07 ± 8.32 | 50.4 ± 5.3 | 0.51 ± 0.10 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io40 | 80 | 0.20 | stable | 3 | 51.56 ± 0.44 | 84.23 ± 8.70 | 80.2 ± 9.8 | 0.83 ± 0.10 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io40 | 110 | 0.28 | stable | 3 | 52.00 ± 0.87 | 91.42 ± 7.05 | 109.2 ± 4.8 | 1.17 ± 0.05 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io40 | 200 | 0.50 | stable | 3 | 52.66 ± 0.65 | 90.57 ± 1.56 | 201.3 ± 8.7 | 2.07 ± 0.14 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io40 | 320 | 0.80 | stable | 3 | 60.80 ± 4.16 | 128.57 ± 48.55 | 319.4 ± 7.1 | 3.28 ± 0.05 | 0.0 | 0/3 |
| mech2_kernel | cpu10_io40 | 440 | 1.10 | finite_transient_overload | 3 | 1284.40 ± 255.36 | 2291.93 ± 616.40 | 384.8 ± 11.0 | 4.00 ± 0.05 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io0 | 20 | 0.05 | stable | 3 | 11.90 ± 2.72 | 50.20 ± 19.99 | 21.0 ± 2.8 | 0.25 ± 0.07 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io0 | 50 | 0.12 | stable | 3 | 11.27 ± 2.03 | 47.33 ± 7.38 | 50.4 ± 5.3 | 0.57 ± 0.14 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io0 | 80 | 0.20 | stable | 3 | 10.97 ± 1.02 | 46.42 ± 7.00 | 80.4 ± 9.8 | 0.86 ± 0.09 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io0 | 110 | 0.28 | stable | 3 | 10.77 ± 0.67 | 47.34 ± 3.34 | 109.7 ± 4.3 | 1.15 ± 0.16 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io0 | 200 | 0.50 | stable | 3 | 11.48 ± 0.16 | 47.09 ± 3.10 | 202.0 ± 8.2 | 2.04 ± 0.01 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io0 | 320 | 0.80 | stable | 3 | 24.67 ± 4.28 | 93.81 ± 28.67 | 320.1 ± 6.9 | 3.38 ± 0.17 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io0 | 440 | 1.10 | finite_transient_overload | 3 | 1538.28 ± 537.53 | 2610.40 ± 1157.86 | 375.9 ± 11.7 | 4.00 ± 0.04 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io40 | 20 | 0.05 | stable | 3 | 52.38 ± 2.39 | 88.35 ± 27.21 | 21.0 ± 2.8 | 0.26 ± 0.07 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io40 | 50 | 0.12 | stable | 3 | 51.32 ± 1.57 | 88.17 ± 13.22 | 50.4 ± 5.3 | 0.56 ± 0.08 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io40 | 80 | 0.20 | stable | 3 | 50.91 ± 2.10 | 85.32 ± 8.18 | 80.2 ± 9.7 | 0.84 ± 0.12 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io40 | 110 | 0.28 | stable | 3 | 51.18 ± 1.35 | 86.26 ± 3.33 | 109.2 ± 5.0 | 1.16 ± 0.25 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io40 | 200 | 0.50 | stable | 3 | 53.37 ± 2.60 | 98.68 ± 22.20 | 201.2 ± 8.4 | 2.08 ± 0.20 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io40 | 320 | 0.80 | stable | 3 | 101.75 ± 58.49 | 468.33 ± 412.75 | 319.5 ± 7.2 | 3.34 ± 0.31 | 0.0 | 0/3 |
| mech3_virtual | cpu10_io40 | 440 | 1.10 | finite_transient_overload | 3 | 3678.48 ± 244.84 | 7444.82 ± 3847.64 | 315.5 ± 93.0 | 3.98 ± 0.04 | 0.2 | 1/3 |

## 4. Simulation vs Real Measurement Comparison (95% CI)

| Mechanism | Workload | $\lambda$ | Regime | $R_{\text{meas}}$ (ms) | $R_{\text{sim}}$ (ms) | $\Delta R$ (ms) | $\epsilon_R$ (%) | Diff CI ($0 \in \text{CI}$?) | $X_{\text{meas}}$ | $X_{\text{sim}}$ | $\epsilon_X$ (%) | Pass? |
|---|---|---:|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| mech1_single | cpu10_io0 | 20 | stable | 13.52 ± 3.18 | 11.93 ± 2.43 | -1.59 | -11.8 | Yes (paired_t) | 21.1 | 21.1 | 0.1 | PASS |
| mech1_single | cpu10_io0 | 50 | stable | 23.53 ± 7.36 | 18.07 ± 1.14 | -5.46 | -23.2 | Yes (paired_t) | 50.4 | 50.4 | -0.0 | FAIL |
| mech1_single | cpu10_io0 | 80 | stable | 72.33 ± 56.06 | 56.94 ± 52.03 | -15.39 | -21.3 | Yes (paired_t) | 79.4 | 80.0 | 0.7 | FAIL |
| mech1_single | cpu10_io0 | 110 | finite_transient_overload | 1334.95 ± 1400.06 | 1210.79 ± 1006.27 | -124.16 | -9.3 | Yes (paired_t) | 94.1 | 96.2 | 2.2 | PASS |
| mech1_single | cpu10_io0 | 200 | finite_transient_overload | 6660.67 ± 986.28 | 6566.35 ± 281.72 | -94.31 | -1.4 | Yes (paired_t) | 58.7 | 78.3 | 33.5 | FAIL |
| mech1_single | cpu10_io0 | 320 | finite_transient_overload | 6900.79 ± 3776.55 | 8394.44 ± 1009.35 | 1493.65 | 21.6 | Yes (paired_t) | 19.3 | 30.4 | 57.8 | FAIL |
| mech1_single | cpu10_io0 | 440 | finite_transient_overload | 7251.94 ± 592.38 | 9945.61 (n<2) | 2693.66 | 37.1 | N/A (insufficient) | 22.4 | 0.2 | -99.2 | FAIL |
| mech1_single | cpu10_io40 | 20 | stable | 57.01 ± 1.61 | 54.09 ± 3.29 | -2.92 | -5.1 | Yes (paired_t) | 21.0 | 21.0 | 0.1 | PASS |
| mech1_single | cpu10_io40 | 50 | stable | 74.62 ± 15.20 | 66.53 ± 2.22 | -8.10 | -10.8 | Yes (paired_t) | 50.3 | 50.4 | 0.0 | PASS |
| mech1_single | cpu10_io40 | 80 | stable | 135.77 ± 23.13 | 143.60 ± 103.60 | 7.83 | 5.8 | Yes (paired_t) | 78.9 | 79.3 | 0.5 | PASS |
| mech1_single | cpu10_io40 | 110 | finite_transient_overload | 2363.50 ± 1250.49 | 2438.52 ± 1982.04 | 75.02 | 3.2 | Yes (paired_t) | 84.2 | 84.5 | 0.3 | PASS |
| mech1_single | cpu10_io40 | 200 | finite_transient_overload | 7999.28 ± 3411.89 | 9627.77 ± 685.59 | 1628.49 | 20.4 | Yes (paired_t) | 37.8 | 3.6 | -90.6 | FAIL |
| mech1_single | cpu10_io40 | 320 | finite_transient_overload | 8272.37 (n<2) | N/A | N/A | N/A | N/A (insufficient) | 2.7 | 0.0 | -100.0 | FAIL |
| mech1_single | cpu10_io40 | 440 | finite_transient_overload | N/A | N/A | N/A | N/A | N/A (insufficient) | 0.0 | 0.0 | N/A | FAIL |
| mech2_kernel | cpu10_io0 | 20 | stable | 11.60 ± 1.28 | 9.51 ± 1.40 | -2.09 | -18.0 | No (paired_t) | 21.1 | 21.1 | 0.1 | FAIL |
| mech2_kernel | cpu10_io0 | 50 | stable | 11.04 ± 0.37 | 9.58 ± 0.82 | -1.46 | -13.2 | No (paired_t) | 50.4 | 50.4 | -0.0 | PASS |
| mech2_kernel | cpu10_io0 | 80 | stable | 10.81 ± 0.44 | 10.11 ± 0.95 | -0.69 | -6.4 | Yes (paired_t) | 80.4 | 80.4 | 0.0 | PASS |
| mech2_kernel | cpu10_io0 | 110 | stable | 10.95 ± 0.15 | 10.20 ± 0.38 | -0.74 | -6.8 | No (paired_t) | 109.6 | 109.6 | 0.0 | PASS |
| mech2_kernel | cpu10_io0 | 200 | stable | 11.88 ± 0.41 | 11.09 ± 0.63 | -0.79 | -6.6 | Yes (paired_t) | 202.0 | 202.0 | 0.0 | PASS |
| mech2_kernel | cpu10_io0 | 320 | stable | 18.17 ± 3.11 | 18.56 ± 3.16 | 0.40 | 2.2 | Yes (paired_t) | 320.2 | 320.2 | -0.0 | PASS |
| mech2_kernel | cpu10_io0 | 440 | finite_transient_overload | 1365.36 ± 178.18 | 1087.45 ± 478.36 | -277.91 | -20.4 | Yes (paired_t) | 379.8 | 394.4 | 3.8 | FAIL |
| mech2_kernel | cpu10_io40 | 20 | stable | 52.53 ± 0.63 | 49.51 ± 1.40 | -3.02 | -5.8 | No (paired_t) | 21.0 | 21.0 | 0.1 | PASS |
| mech2_kernel | cpu10_io40 | 50 | stable | 51.67 ± 1.10 | 49.58 ± 0.82 | -2.09 | -4.1 | No (paired_t) | 50.4 | 50.4 | 0.0 | PASS |
| mech2_kernel | cpu10_io40 | 80 | stable | 51.56 ± 0.44 | 50.11 ± 0.95 | -1.44 | -2.8 | No (paired_t) | 80.2 | 80.1 | -0.0 | PASS |
| mech2_kernel | cpu10_io40 | 110 | stable | 52.00 ± 0.87 | 50.20 ± 0.38 | -1.80 | -3.5 | No (paired_t) | 109.2 | 109.3 | 0.1 | PASS |
| mech2_kernel | cpu10_io40 | 200 | stable | 52.66 ± 0.65 | 51.09 ± 0.63 | -1.57 | -3.0 | No (paired_t) | 201.3 | 201.4 | 0.0 | PASS |
| mech2_kernel | cpu10_io40 | 320 | stable | 60.80 ± 4.16 | 58.56 ± 3.16 | -2.24 | -3.7 | Yes (paired_t) | 319.4 | 319.6 | 0.0 | PASS |
| mech2_kernel | cpu10_io40 | 440 | finite_transient_overload | 1284.40 ± 255.36 | 1127.45 ± 478.36 | -156.95 | -12.2 | Yes (paired_t) | 384.8 | 393.3 | 2.2 | PASS |
| mech3_virtual | cpu10_io0 | 20 | stable | 11.90 ± 2.72 | 9.51 ± 1.40 | -2.39 | -20.1 | Yes (paired_t) | 21.0 | 21.1 | 0.2 | FAIL |
| mech3_virtual | cpu10_io0 | 50 | stable | 11.27 ± 2.03 | 9.58 ± 0.82 | -1.69 | -15.0 | Yes (paired_t) | 50.4 | 50.4 | -0.0 | FAIL |
| mech3_virtual | cpu10_io0 | 80 | stable | 10.97 ± 1.02 | 10.11 ± 0.95 | -0.86 | -7.8 | Yes (paired_t) | 80.4 | 80.4 | -0.0 | PASS |
| mech3_virtual | cpu10_io0 | 110 | stable | 10.77 ± 0.67 | 10.20 ± 0.38 | -0.57 | -5.3 | Yes (paired_t) | 109.7 | 109.6 | -0.1 | PASS |
| mech3_virtual | cpu10_io0 | 200 | stable | 11.48 ± 0.16 | 11.09 ± 0.63 | -0.40 | -3.4 | Yes (paired_t) | 202.0 | 202.0 | 0.0 | PASS |
| mech3_virtual | cpu10_io0 | 320 | stable | 24.67 ± 4.28 | 18.56 ± 3.16 | -6.10 | -24.7 | No (paired_t) | 320.1 | 320.2 | 0.0 | FAIL |
| mech3_virtual | cpu10_io0 | 440 | finite_transient_overload | 1538.28 ± 537.53 | 1087.45 ± 478.36 | -450.83 | -29.3 | Yes (paired_t) | 375.9 | 394.4 | 4.9 | FAIL |
| mech3_virtual | cpu10_io40 | 20 | stable | 52.38 ± 2.39 | 49.51 ± 1.40 | -2.87 | -5.5 | No (paired_t) | 21.0 | 21.0 | 0.1 | FAIL |
| mech3_virtual | cpu10_io40 | 50 | stable | 51.32 ± 1.57 | 49.59 ± 0.83 | -1.74 | -3.4 | Yes (paired_t) | 50.4 | 50.4 | 0.0 | PASS |
| mech3_virtual | cpu10_io40 | 80 | stable | 50.91 ± 2.10 | 50.15 ± 0.94 | -0.76 | -1.5 | Yes (paired_t) | 80.2 | 80.1 | -0.0 | PASS |
| mech3_virtual | cpu10_io40 | 110 | stable | 51.18 ± 1.35 | 50.30 ± 0.31 | -0.88 | -1.7 | Yes (paired_t) | 109.2 | 109.3 | 0.1 | PASS |
| mech3_virtual | cpu10_io40 | 200 | stable | 53.37 ± 2.60 | 52.05 ± 0.72 | -1.32 | -2.5 | Yes (paired_t) | 201.2 | 201.3 | 0.0 | PASS |
| mech3_virtual | cpu10_io40 | 320 | stable | 101.75 ± 58.49 | 66.99 ± 5.90 | -34.76 | -34.2 | Yes (paired_t) | 319.5 | 319.5 | 0.0 | FAIL |
| mech3_virtual | cpu10_io40 | 440 | finite_transient_overload | 3678.48 ± 244.84 | 2203.79 ± 956.85 | -1474.69 | -40.1 | No (paired_t) | 315.5 | 347.5 | 10.2 | FAIL |

## 5. Empirical Calibration Inputs Extracted

| Mechanism | Requested $S$ (ms) | Requested $D$ (ms) | Empirical $S$ (ms) | Empirical $\text{CV}_S$ | Source |
|---|---:|---:|---:|---:|---|
| mech1_single | 10 | 0 | 9.731 | 1.018 | response_body_cpu_ms |
| mech1_single | 10 | 40 | 9.570 | 1.061 | response_body_cpu_ms |
| mech2_kernel | 10 | 0 | 10.099 | 0.998 | response_body_cpu_ms |
| mech2_kernel | 10 | 40 | 10.023 | 0.985 | response_body_cpu_ms |
| mech3_virtual | 10 | 0 | 10.133 | 1.004 | response_body_cpu_ms |
| mech3_virtual | 10 | 40 | 9.855 | 0.997 | response_body_cpu_ms |

## 6. Generated Charts

- `01_compare_latency_cpu10_io0.png`
- `02_compare_throughput_failures_cpu10_io0.png`
- `03_compare_cpu_cpu10_io0.png`
- `04_validation_sim_vs_measured_cpu10_io0.png`
- `05_validation_rel_error_cpu10_io0.png`
- `01_compare_latency_cpu10_io40.png`
- `02_compare_throughput_failures_cpu10_io40.png`
- `03_compare_cpu_cpu10_io40.png`
- `04_validation_sim_vs_measured_cpu10_io40.png`
- `05_validation_rel_error_cpu10_io40.png`
- `06_workload_effect_cpu_vs_io.png`
