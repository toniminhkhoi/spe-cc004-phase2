"""Automated unit and integration tests for Part 7 (analysis/).

Run from repository root:
    python -m unittest analysis/test_analysis.py -v
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

_ANALYSIS_DIR = str(Path(__file__).resolve().parent)
if _ANALYSIS_DIR not in sys.path:
    sys.path.insert(0, _ANALYSIS_DIR)

from charts import _has_matplotlib, generate_all_charts
from ingest import aggregate_runs, ingest_raw_directory, ingest_summary_csv, screen_run
from run_analysis import run_pipeline
from sim_bridge import build_matched_sim_configs, load_simulation_csv
from stats_utils import (
    intervals_overlap,
    mean_ci,
    paired_diff_ci,
    relative_error_pct,
    t_cdf,
    t_ppf,
    welch_diff_ci,
)
from validate import compare_sim_vs_measured, evaluate_mechanism_verdicts


def _load_default_cfg() -> dict:
    cfg_path = Path(__file__).resolve().parent / "configs" / "analysis.json"
    return json.loads(cfg_path.read_text(encoding="utf-8"))


class TestStatsUtils(unittest.TestCase):
    def test_t_ppf_against_reference_table(self) -> None:
        # Reference two-sided 95% (p=0.975) critical values from SciPy / standard t-tables
        refs = [
            (1.0, 12.706204736432095),
            (2.0, 4.302652729911275),
            (3.0, 3.182446305284263),
            (5.0, 2.5705818366147395),
            (10.0, 2.2281388519649385),
            (30.0, 2.0422724563012373),
            (1000.0, 1.9623390808264074),
        ]
        for df, expected in refs:
            actual = t_ppf(0.975, df)
            self.assertAlmostEqual(actual, expected, places=7, msg=f"df={df}")
            # Round-trip CDF check
            self.assertAlmostEqual(t_cdf(actual, df), 0.975, places=7, msg=f"cdf df={df}")

    def test_t_ppf_non_integer_df(self) -> None:
        # Welch-Satterthwaite frequently yields fractional df (e.g., df=3.5)
        val = t_ppf(0.975, 3.5)
        self.assertAlmostEqual(t_cdf(val, 3.5), 0.975, places=7)
        self.assertGreater(val, t_ppf(0.975, 4.0))
        self.assertLess(val, t_ppf(0.975, 3.0))

    def test_mean_ci_matches_exact_formula(self) -> None:
        # n = 3 => t_{0.975, 2} = 4.3026527299
        vals = [10.0, 12.0, 14.0]  # mean=12, std=2
        res = mean_ci(vals, confidence=0.95)
        expected_hw = 4.302652729911275 * 2.0 / math.sqrt(3.0)
        self.assertEqual(res.n, 3)
        self.assertAlmostEqual(res.mean, 12.0, places=9)
        self.assertAlmostEqual(res.ci_halfwidth, expected_hw, places=7)
        self.assertAlmostEqual(res.ci_low, 12.0 - expected_hw, places=7)
        self.assertAlmostEqual(res.ci_high, 12.0 + expected_hw, places=7)

    def test_mean_ci_single_sample_returns_none_hw(self) -> None:
        res = mean_ci([42.0], confidence=0.95)
        self.assertEqual(res.n, 1)
        self.assertEqual(res.mean, 42.0)
        self.assertIsNone(res.ci_halfwidth)

    def test_paired_and_welch_diff_ci(self) -> None:
        sim = [50.2, 51.1, 49.8]
        meas = [50.0, 51.0, 50.0]
        p_res = paired_diff_ci(sim, meas, confidence=0.95)
        self.assertEqual(p_res.method, "paired_t")
        self.assertTrue(p_res.zero_in_ci)

        # Clearly shifted simulation -> 0 must NOT be in CI
        sim_bad = [80.0, 81.0, 79.0]
        w_res = welch_diff_ci(sim_bad, meas, confidence=0.95)
        self.assertEqual(w_res.method, "welch_t")
        self.assertFalse(w_res.zero_in_ci)
        self.assertLess(w_res.p_value, 0.01)

        self.assertTrue(intervals_overlap(1.0, 5.0, 4.0, 8.0))
        self.assertFalse(intervals_overlap(1.0, 3.0, 4.0, 8.0))
        signed, abs_e = relative_error_pct(90.0, 100.0)
        self.assertAlmostEqual(signed, -10.0, places=9)
        self.assertAlmostEqual(abs_e, 10.0, places=9)


class TestQualityScreeningAndVerdicts(unittest.TestCase):
    def test_load_dependent_lag_screening(self) -> None:
        cfg = _load_default_cfg()
        # Below saturation: lag_p99 = 0.002s > 0.1 * 0.010s -> flagged
        stable_bad = {
            "mechanism": "mech1_single",
            "cpu_ms": 10.0,
            "rate": 50.0,
            "lat_mean": 0.020,
            "lag_p99": 0.002,
            "gap_sched_cv": 1.0,
            "gap_sent_cv": 1.01,
            "sent": 750,
            "ok": 750,
            "failed": 0,
        }
        screened = screen_run(stable_bad, cfg)
        self.assertEqual(screened["regime"], "stable")
        self.assertIn("send_lag_stable", screened["quality_flags"])
        self.assertFalse(screened["usable_for_validation"])

        # Overload: lag_p99 = 0.002s <= 0.01 * 1.8s -> passes lag check, tagged transient overload
        overload_ok = {
            "mechanism": "mech2_kernel",
            "cpu_ms": 10.0,
            "rate": 440.0,
            "lat_mean": 1.80,
            "lag_p99": 0.002,
            "gap_sched_cv": 1.0,
            "gap_sent_cv": 1.02,
            "sent": 6600,
            "ok": 6500,
            "failed": 100,
        }
        screened_ov = screen_run(overload_ok, cfg)
        self.assertEqual(screened_ov["regime"], "finite_transient_overload")
        self.assertNotIn("deep_overload_generator_lag", screened_ov["quality_flags"])
        self.assertFalse(screened_ov["has_severe_flag"])

    def test_verdict_blocks_unvalidated_mechanism(self) -> None:
        cfg = _load_default_cfg()
        # Mech 1 matches closely; Mech 2 has 45% latency mismatch -> NOT_VALIDATED
        meas = []
        sim = []
        for rate in (20.0, 50.0, 80.0):
            for rep, seed in enumerate((1001, 1002, 1003), start=1):
                meas.append({
                    "mechanism": "mech1_single", "cpu_ms": 10.0, "io_ms": 0.0, "servers_c": 1,
                    "rate": rate, "seed": seed, "nominal_rho": rate * 0.01, "regime": "stable",
                    "usable_for_validation": True, "has_severe_flag": False,
                    "lat_mean": 0.020 + 0.0005 * rep, "lat_p50": 0.015, "lat_p90": 0.04, "lat_p99": 0.08,
                    "throughput_rps": rate, "cpu_service": rate, "fail_rate_pct": 0.0,
                })
                sim.append({
                    "mechanism": "mech1_single", "cpu_ms": 10.0, "io_ms": 0.0, "servers_c": 1,
                    "rate": rate, "seed": seed, "nominal_rho": rate * 0.01, "regime": "stable",
                    "lat_mean": 0.0205 + 0.0005 * rep, "lat_p50": 0.015, "lat_p90": 0.04, "lat_p99": 0.08,
                    "throughput_rps": rate * 0.99, "cpu_service": rate * 0.99, "fail_rate_pct": 0.0,
                })
                meas.append({
                    "mechanism": "mech2_kernel", "cpu_ms": 10.0, "io_ms": 0.0, "servers_c": 4,
                    "rate": rate, "seed": seed, "nominal_rho": rate * 0.01 / 4, "regime": "stable",
                    "usable_for_validation": True, "has_severe_flag": False,
                    "lat_mean": 0.020 + 0.0002 * rep, "lat_p50": 0.015, "lat_p90": 0.04, "lat_p99": 0.08,
                    "throughput_rps": rate, "cpu_service": rate, "fail_rate_pct": 0.0,
                })
                sim.append({
                    "mechanism": "mech2_kernel", "cpu_ms": 10.0, "io_ms": 0.0, "servers_c": 4,
                    "rate": rate, "seed": seed, "nominal_rho": rate * 0.01 / 4, "regime": "stable",
                    "lat_mean": 0.010 + 0.0002 * rep, "lat_p50": 0.008, "lat_p90": 0.02, "lat_p99": 0.04,
                    "throughput_rps": rate, "cpu_service": rate, "fail_rate_pct": 0.0,
                })

        cmp_rows = compare_sim_vs_measured(meas, sim, cfg)
        verdicts = evaluate_mechanism_verdicts(cmp_rows, cfg)
        self.assertEqual(verdicts["mech1_single"]["verdict"], "VALIDATED")
        self.assertTrue(verdicts["mech1_single"]["allow_simulation_conclusions"])
        self.assertEqual(verdicts["mech2_kernel"]["verdict"], "NOT_VALIDATED")
        self.assertFalse(verdicts["mech2_kernel"]["allow_simulation_conclusions"])
        self.assertTrue(any("do NOT use simulation" in lim for lim in verdicts["mech2_kernel"]["limitations"]))
        # Verify paired_t was used since arrival seeds matched
        m1_row = [r for r in cmp_rows if r["mechanism"] == "mech1_single"][0]
        self.assertEqual(m1_row["lat_mean_diff_method"], "paired_t")


def _write_minimal_raw_run(
    out_dir: Path,
    tag: str,
    url: str,
    rate: float,
    seed: int,
    lat_s: float,
    cpu_pct: float,
    n_reqs: int = 30,
) -> None:
    """Create minimal Part 4 raw run files (*_meta.json, *_requests.csv, *_cpu.csv) for tests."""
    out_dir.mkdir(parents=True, exist_ok=True)
    warmup_s = 1.0
    duration_s = 3.0
    meta = {
        "tag": tag,
        "seed_used": seed,
        "params": {
            "url": url,
            "rate": rate,
            "duration": duration_s,
            "warmup": warmup_s,
            "timeout": 10.0,
            "service_pid": 9999,
            "cpu_interval": 0.5,
        },
    }
    (out_dir / f"{tag}_meta.json").write_text(json.dumps(meta), encoding="utf-8")

    req_lines = ["req_id,phase,scheduled_s,sent_s,done_s,latency_s,status,error,body"]
    step = duration_s / n_reqs
    for i in range(n_reqs):
        t_sched = warmup_s + (i + 0.5) * step
        t_sent = t_sched + 0.0002
        t_done = t_sent + lat_s
        req_lines.append(
            f"{i},measure,{t_sched:.6f},{t_sent:.6f},{t_done:.6f},{lat_s:.6f},200,,"
            '"{\\"cpu_ms\\": 10.0, \\"io_ms\\": 40.0}"'
        )
    (out_dir / f"{tag}_requests.csv").write_text("\n".join(req_lines) + "\n", encoding="utf-8")

    # Match real loadgen.py long-format _cpu.csv schema (t_s,target,cpu_pct,num_threads,rss_bytes)
    cpu_lines = ["t_s,target,cpu_pct,num_threads,rss_bytes"]
    for j in range(6):
        t_s = warmup_s + 0.25 + j * 0.5
        cpu_lines.append(f"{t_s:.2f},pid9999,{cpu_pct:.2f},4,41943040")
        cpu_lines.append(f"{t_s:.2f},loadgen,5.00,1,20971520")
        cpu_lines.append(f"{t_s:.2f},system,10.00,,")
    (out_dir / f"{tag}_cpu.csv").write_text("\n".join(cpu_lines) + "\n", encoding="utf-8")


class TestEndToEndPipeline(unittest.TestCase):
    def test_raw_ingestion_crn_matching_and_charts(self) -> None:
        cfg = _load_default_cfg()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_dir = tmp_path / "raw_fixture"
            out_dir = tmp_path / "processed_fixture"

            seed = 1000
            for mech, port, c in (("mech1", 8081, 1), ("mech2", 8082, 4), ("mech3", 8083, 4)):
                for io_ms in (0, 40):
                    for rate in (20.0, 80.0):
                        for rep in (1, 2):
                            tag = f"{mech}_io{io_ms}_r{int(rate)}_rep{rep}"
                            url = f"http://127.0.0.1:{port}/work?cpu_ms=10&io_ms={io_ms}"
                            lat_s = (0.012 + io_ms / 1000.0) + 0.0004 * rep
                            _write_minimal_raw_run(
                                raw_dir / mech / f"io{io_ms}",
                                tag=tag,
                                url=url,
                                rate=rate,
                                seed=seed,
                                lat_s=lat_s,
                                cpu_pct=min(100.0 * c, rate),
                            )
                            seed += 1

            runs = ingest_raw_directory(raw_dir, cfg)
            self.assertEqual(len(runs), 3 * 2 * 2 * 2)
            # Ensure long-format _cpu.csv was parsed into finite CPU metrics (never NaN)
            self.assertTrue(all(math.isfinite(r["cpu_service"]) and r["cpu_service"] > 0 for r in runs))
            self.assertTrue(all(math.isfinite(r["cpu_loadgen"]) and r["cpu_loadgen"] > 0 for r in runs))
            self.assertTrue(all(math.isfinite(r["cpu_system"]) and r["cpu_system"] > 0 for r in runs))

            matched_cfgs = build_matched_sim_configs(runs, cfg)
            self.assertEqual(len(matched_cfgs), len(runs))
            self.assertEqual(matched_cfgs[0]["arrival_seed"], runs[0]["seed"])

            sim_csv = tmp_path / "sim_summary.csv"
            with sim_csv.open("w", encoding="utf-8") as f:
                f.write("run,engine,model_label,mechanism,rate,servers_c,system_capacity_k,cpu_ms,io_ms,post_io_feedback,seed,service_seed,sent,ok,failed,timeouts,dropped,drop_prob,throughput_rps,completed_rate_rps,lat_mean,lat_p50,lat_p90,lat_p99,lat_max,mean_Wq_cpu1,mean_Wq_post_io,mean_Lq,mean_L_cpu,rho,cpu_service,max_active_io,gap_sched_mean,gap_sched_cv,events_processed,wall_time_s\n")
                for r in runs:
                    f.write(
                        f"{r['run']},coroutine,{r['mechanism']},{r['mechanism']},{r['rate']},{r['servers_c']},inf,"
                        f"{r['cpu_ms']},{r['io_ms']},True,{r['seed']},{r['seed']+100000},"
                        f"{r['sent']},{r['ok']},{r['failed']},0,0,0.0,{r['throughput_rps']},{r['throughput_rps']},"
                        f"{r['lat_mean']*0.97},{r['lat_p50']*0.97},{r['lat_p90']*0.97},{r['lat_p99']*0.97},{r['lat_max']*0.97},"
                        f"0.005,0.001,0.5,1.0,0.5,{r['cpu_service']*0.98},5,0.05,1.0,1000,0.01\n"
                    )

            ext = "png" if _has_matplotlib() else "svg"
            cfg["outputs"]["formats"] = [ext]
            payload = run_pipeline(
                cfg=cfg,
                base_dir=tmp_path,
                raw_dir=raw_dir,
                sim_csv=sim_csv,
                out_dir=out_dir,
            )
            self.assertEqual(payload["measured_runs_count"], len(runs))
            self.assertEqual(payload["simulated_runs_count"], len(runs))
            self.assertTrue((out_dir / "aggregate_measured.csv").exists())
            self.assertTrue((out_dir / "validation_comparison.csv").exists())
            self.assertTrue((out_dir / "validation_summary.md").exists())
            self.assertTrue((out_dir / "matched_sim_config.json").exists())

            # Verify CPU validation check actually ran and passed on finite values
            import csv as _csv
            with (out_dir / "validation_comparison.csv").open("r", encoding="utf-8") as cf_in:
                cmp_rows = list(_csv.DictReader(cf_in))
            self.assertGreater(len(cmp_rows), 0)
            for crow in cmp_rows:
                self.assertTrue(math.isfinite(float(crow["cpu_service_meas_mean"])))
                self.assertTrue(math.isfinite(float(crow["cpu_service_sim_mean"])))
                self.assertEqual(crow["cpu_service_within_tol"], "True")
                self.assertEqual(crow["point_primary_pass"], "True")

            # Verify optional --exclude-flagged-stable filtering works cleanly
            runs_flagged = [dict(r) for r in runs]
            runs_flagged[0]["usable_for_validation"] = False
            runs_flagged[0]["has_severe_flag"] = True
            agg_filtered = aggregate_runs(runs_flagged, exclude_flagged_stable=True)
            key0 = (runs_flagged[0]["mechanism"], runs_flagged[0]["cpu_ms"], runs_flagged[0]["io_ms"], runs_flagged[0]["rate"])
            matched_agg0 = [a for a in agg_filtered if (a["mechanism"], a["cpu_ms"], a["io_ms"], a["rate"]) == key0][0]
            self.assertEqual(matched_agg0["replications"], 1)

            # Verify non-CPU fixed_delay_s shifts simulated latency without altering CPU%
            from sim_bridge import load_simulation_csv
            base_sim = load_simulation_csv(sim_csv, cfg)
            shifted_sim = load_simulation_csv(
                sim_csv, cfg, mechanism_param_overrides={"mech2_kernel": {"fixed_delay_s": 0.002}}
            )
            m2_base = [x for x in base_sim if x["mechanism"] == "mech2_kernel"][0]
            m2_shift = [x for x in shifted_sim if x["mechanism"] == "mech2_kernel"][0]
            self.assertAlmostEqual(m2_shift["lat_mean"] - m2_base["lat_mean"], 0.002, places=9)
            self.assertAlmostEqual(m2_shift["cpu_service"], m2_base["cpu_service"], places=9)

            chart_files = list((out_dir / "charts").glob(f"*.{ext}"))
            self.assertGreaterEqual(len(chart_files), 11)
            for cf in chart_files:
                self.assertGreater(cf.stat().st_size, 100)

    def test_summary_csv_ingestion(self) -> None:
        cfg = _load_default_cfg()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mech1_io40_summary.csv"
            p.write_text(
                "run,rate,seed,sent,ok,failed,throughput_rps,lat_mean,lat_p50,lat_p90,lat_p99,lat_max,"
                "gap_sched_mean,gap_sched_cv,gap_sent_mean,gap_sent_cv,lag_mean,lag_p99,lag_max,cpu_pid123,cpu_loadgen,cpu_system\n"
                "mech1_io40_r20_rep1,20.0,1000,300,300,0,20.0,0.052,0.049,0.068,0.095,0.120,0.05,0.99,0.05,0.99,0.0002,0.0005,0.0008,21.5,2.0,5.0\n"
                "mech1_io40_r20_rep2,20.0,1001,310,310,0,20.5,0.054,0.050,0.070,0.098,0.130,0.05,1.01,0.05,1.01,0.0002,0.0006,0.0009,22.0,2.1,5.2\n",
                encoding="utf-8",
            )
            rows = ingest_summary_csv(p, cfg)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["mechanism"], "mech1_single")
            self.assertEqual(rows[0]["io_ms"], 40.0)
            self.assertAlmostEqual(rows[0]["cpu_service"], 21.5)
            agg = aggregate_runs(rows, confidence=0.95)
            self.assertEqual(len(agg), 1)
            self.assertEqual(agg[0]["replications"], 2)
            self.assertIsNotNone(agg[0]["lat_mean_ci_hw"])

    def test_simulation_only_mode(self) -> None:
        cfg = _load_default_cfg()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sim_csv = tmp_path / "sim_only.csv"
            sim_csv.write_text(
                "run,engine,model_label,mechanism,rate,servers_c,system_capacity_k,cpu_ms,io_ms,post_io_feedback,seed,service_seed,"
                "sent,ok,failed,timeouts,dropped,drop_prob,throughput_rps,completed_rate_rps,lat_mean,lat_p50,lat_p90,lat_p99,lat_max,"
                "mean_Wq_cpu1,mean_Wq_post_io,mean_Lq,mean_L_cpu,rho,cpu_service,max_active_io,gap_sched_mean,gap_sched_cv,events_processed,wall_time_s\n"
                "mech1_io40_r20_rep1,coroutine,mech1_io40,mech1_single,20.0,1,inf,10.0,40.0,True,1000,101000,300,300,0,0,0,0.0,20.0,20.0,0.053,0.050,0.070,0.100,0.140,0.002,0.001,0.05,0.25,0.2,20.0,2,0.05,1.0,1200,0.01\n"
                "mech1_io40_r20_rep2,coroutine,mech1_io40,mech1_single,20.0,1,inf,10.0,40.0,True,1001,101001,310,310,0,0,0,0.0,20.5,20.5,0.055,0.051,0.072,0.105,0.150,0.003,0.001,0.06,0.26,0.21,21.0,3,0.049,1.0,1240,0.01\n",
                encoding="utf-8",
            )
            ext = "png" if _has_matplotlib() else "svg"
            cfg["outputs"]["formats"] = [ext]
            out_dir = tmp_path / "sim_only_out"
            payload = run_pipeline(
                cfg=cfg,
                base_dir=tmp_path,
                sim_csv=sim_csv,
                out_dir=out_dir,
            )
            self.assertEqual(payload["mode"], "simulation_only_unvalidated")
            self.assertEqual(payload["simulated_runs_count"], 2)
            self.assertTrue((out_dir / "aggregate_simulated.csv").exists())
            self.assertGreaterEqual(len(list((out_dir / "charts").glob(f"*.{ext}"))), 3)


if __name__ == "__main__":
    unittest.main()
