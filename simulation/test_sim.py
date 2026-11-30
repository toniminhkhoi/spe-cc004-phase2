from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

_SIM_DIR = str(Path(__file__).resolve().parent)
if _SIM_DIR not in sys.path:
    sys.path.insert(0, _SIM_DIR)

from co_engine import ModelConfig, check_conservation, run_co_simulation
from run_sim import load_config_runs, load_sweep_runs


class TestCoSimulationEngine(unittest.TestCase):
    def test_conservation_and_determinism(self) -> None:
        cfg = ModelConfig(
            mechanism="mech1_single",
            rate=50.0,
            cpu_mean_s=0.010,
            io_mean_s=0.040,
            servers_c=1,
            warmup_s=2.0,
            duration_s=10.0,
            post_io_returns_to_cpu=True,
            arrival_seed=123,
            service_seed=456,
        )
        r1 = run_co_simulation(cfg)
        r2 = run_co_simulation(cfg)

        self.assertEqual(r1["engine"], "coroutine")
        self.assertEqual(r1["sent"], r1["ok"] + r1["failed"])
        self.assertEqual(r1["failed"], r1["timeouts"] + r1["dropped"])
        for k in ["sent", "ok", "throughput_rps", "lat_mean", "lat_p99", "mean_Lq", "cpu_service"]:
            self.assertEqual(r1[k], r2[k], f"Mismatch on key '{k}'")

    def test_conservation_check_rejects_lost_requests(self) -> None:
        cfg = ModelConfig(mechanism="verify", rate=10.0, cpu_mean_s=0.010)
        good = {"run": "x", "sent": 10, "ok": 8, "failed": 2, "timeouts": 1, "dropped": 1}
        check_conservation(cfg, good)
        with self.assertRaises(RuntimeError):
            check_conservation(cfg, dict(good, ok=7))       # one request lost
        with self.assertRaises(RuntimeError):
            check_conservation(cfg, dict(good, timeouts=0))  # failure types do not add up

    def test_mm_inf_zero_queue_and_wait(self) -> None:
        cfg = ModelConfig(
            mechanism="verify",
            model_label="mminf",
            rate=80.0,
            cpu_mean_s=0.010,
            io_mean_s=0.0,
            servers_c=None,
            system_capacity_k=None,
            warmup_s=10.0,
            duration_s=100.0,
            arrival_seed=11,
            service_seed=1011,
        )
        res = run_co_simulation(cfg)
        self.assertEqual(res["dropped"], 0)
        self.assertEqual(res["mean_Lq"], 0.0)
        self.assertEqual(res["mean_Wq_cpu1"], 0.0)
        self.assertTrue(math.isnan(res["rho"]))
        # Theoretical expectation: L = lambda * S = 0.8, R = S = 0.010 s
        self.assertAlmostEqual(res["mean_L_cpu"], 0.8, delta=0.1)
        self.assertAlmostEqual(res["lat_mean"], 0.010, delta=0.001)

    def test_mmnn_erlang_loss_no_waiting(self) -> None:
        cfg = ModelConfig(
            mechanism="verify",
            model_label="mmnn",
            rate=400.0,
            cpu_mean_s=0.010,
            io_mean_s=0.0,
            servers_c=4,
            system_capacity_k=4,
            warmup_s=5.0,
            duration_s=50.0,
            arrival_seed=22,
            service_seed=1022,
        )
        res = run_co_simulation(cfg)
        self.assertEqual(res["mean_Lq"], 0.0)
        self.assertEqual(res["mean_Wq_cpu1"], 0.0)
        self.assertGreater(res["dropped"], 0)
        self.assertGreater(res["drop_prob"], 0.1)

    def test_finite_capacity_bound_mmck(self) -> None:
        cfg = ModelConfig(
            mechanism="verify",
            model_label="mmck",
            rate=500.0,
            cpu_mean_s=0.010,
            io_mean_s=0.0,
            servers_c=4,
            system_capacity_k=10,
            warmup_s=5.0,
            duration_s=50.0,
            arrival_seed=33,
            service_seed=1033,
        )
        res = run_co_simulation(cfg)
        self.assertLessEqual(res["mean_L_cpu"], 10.0 + 1e-9)
        self.assertGreater(res["dropped"], 0)

    def test_post_io_feedback_mech1_vs_mech2(self) -> None:
        common = dict(
            rate=85.0,
            cpu_mean_s=0.010,
            io_mean_s=0.040,
            servers_c=1,
            warmup_s=2.0,
            duration_s=15.0,
            io_dist="deterministic",
            arrival_seed=77,
            service_seed=1077,
        )
        r_feedback = run_co_simulation(
            ModelConfig(mechanism="mech1_single", post_io_returns_to_cpu=True, **common)
        )
        r_no_feedback = run_co_simulation(
            ModelConfig(mechanism="mech2_kernel", post_io_returns_to_cpu=False, **common)
        )

        self.assertEqual(r_no_feedback["mean_Wq_post_io"], 0.0)
        self.assertGreater(r_feedback["mean_Wq_post_io"], 0.0)
        self.assertGreater(r_feedback["lat_mean"], r_no_feedback["lat_mean"])

    def test_timeout_classification(self) -> None:
        cfg = ModelConfig(
            mechanism="mech1_single",
            rate=20.0,
            cpu_mean_s=0.010,
            io_mean_s=0.050,
            servers_c=1,
            warmup_s=1.0,
            duration_s=5.0,
            timeout_s=0.020,  # Smaller than io_mean_s = 0.050 s, so all requests must time out
            arrival_seed=99,
            service_seed=1099,
        )
        res = run_co_simulation(cfg)
        self.assertEqual(res["ok"], 0)
        self.assertEqual(res["timeouts"], res["sent"])
        self.assertEqual(res["failed"], res["sent"])

    def test_mm1_sanity_against_analytical(self) -> None:
        # M/M/1: lambda = 50, mu = 100 => rho = 0.5, R = 0.020 s, Wq = 0.010 s, L = 1.0
        cfg = ModelConfig(
            mechanism="verify",
            model_label="mm1",
            rate=50.0,
            cpu_mean_s=0.010,
            io_mean_s=0.0,
            servers_c=1,
            warmup_s=20.0,
            duration_s=200.0,
            arrival_seed=2026,
            service_seed=12026,
        )
        res = run_co_simulation(cfg)
        self.assertAlmostEqual(res["rho"], 0.5, delta=0.05)
        self.assertAlmostEqual(res["lat_mean"], 0.020, delta=0.003)
        self.assertAlmostEqual(res["mean_L_cpu"], 1.0, delta=0.2)

    def test_example_configs_parse_and_return_requests(self) -> None:
        cfg_dir = Path(__file__).resolve().parent / "configs"
        verify_runs = load_config_runs(cfg_dir / "verify_6models.example.json")
        sweep_runs = load_sweep_runs(cfg_dir / "validate_sweep.example.json")
        self.assertGreaterEqual(len(verify_runs), 6)
        self.assertEqual(len(sweep_runs), 3 * 7 * 3)  # 3 mechanisms x 7 rates x 3 reps

        # Run a shortened copy of the first verify preset to check per-request export quickly
        short_cfg = ModelConfig(
            mechanism=verify_runs[0].mechanism,
            model_label=verify_runs[0].model_label,
            rate=verify_runs[0].rate,
            cpu_mean_s=verify_runs[0].cpu_mean_s,
            io_mean_s=verify_runs[0].io_mean_s,
            servers_c=verify_runs[0].servers_c,
            system_capacity_k=verify_runs[0].system_capacity_k,
            warmup_s=2.0,
            duration_s=10.0,
            arrival_seed=verify_runs[0].arrival_seed,
            service_seed=verify_runs[0].service_seed,
        )
        summary, records = run_co_simulation(short_cfg, return_requests=True)
        self.assertEqual(len(records), summary["sent"])


if __name__ == "__main__":
    unittest.main()
