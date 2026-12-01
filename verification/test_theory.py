"""Checks the formulas in theory.py and stats.py before they are used as the reference."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import theory
from stats import mean_ci, t_quantile


class TestTheory(unittest.TestCase):
    def assertResultsClose(self, a, b, keys=("L", "Lq", "W", "Wq", "U", "Pb", "X"), tol=1e-9):
        for k in keys:
            self.assertAlmostEqual(a[k], b[k], delta=tol * max(1.0, abs(b[k])), msg=k)

    def test_mm1_hand_values(self):
        # lam = 50, mu = 100: rho = 0.5, L = 1, Lq = 0.5, W = 20 ms, Wq = 10 ms
        r = theory.mm1(50, 100)
        self.assertAlmostEqual(r["L"], 1.0)
        self.assertAlmostEqual(r["Lq"], 0.5)
        self.assertAlmostEqual(r["W"], 0.020)
        self.assertAlmostEqual(r["Wq"], 0.010)
        self.assertAlmostEqual(r["U"], 0.5)
        self.assertAlmostEqual(r["R_p90"], math.log(10) / 50)

    def test_erlang_b_hand_value(self):
        # a = 3, n = 4: (3^4/4!) / sum_{k=0..4} 3^k/k! = 3.375 / 16.375
        self.assertAlmostEqual(theory.erlang_b(4, 3.0), 3.375 / 16.375, places=12)

    def test_mm1k_equals_mmck_with_one_server(self):
        for lam in (30, 90, 100, 150):
            self.assertResultsClose(theory.mm1k(lam, 100, 10), theory.mmck(lam, 100, 1, 10))

    def test_mmnn_equals_mmck_with_k_equal_c(self):
        for lam in (100, 300, 500):
            self.assertResultsClose(theory.mmnn(lam, 100, 4), theory.mmck(lam, 100, 4, 4))

    def test_large_k_approaches_infinite_buffer(self):
        self.assertResultsClose(theory.mm1k(60, 100, 400), theory.mm1(60, 100), tol=1e-6)
        self.assertResultsClose(theory.mmck(240, 100, 4, 400), theory.mmc(240, 100, 4), tol=1e-6)

    def test_mmc_with_one_server_is_mm1(self):
        self.assertResultsClose(theory.mmc(70, 100, 1), theory.mm1(70, 100))

    def test_littles_law_and_w_equals_wq_plus_s(self):
        cases = [theory.mm1(60, 100), theory.mm1k(120, 100, 10), theory.mminf(200, 100),
                 theory.mmnn(300, 100, 4), theory.mmc(320, 100, 4), theory.mmck(480, 100, 4, 12)]
        for r in cases:
            self.assertAlmostEqual(r["L"], r["X"] * r["W"], places=9)
            self.assertAlmostEqual(r["Lq"], r["X"] * r["Wq"], places=9)
            self.assertAlmostEqual(r["W"], r["Wq"] + 0.010, places=9)

    def test_tandem_shifts_response_time_only(self):
        base = theory.mmc(320, 100, 4)
        t = theory.tandem_mmc_delay(320, 100, 4, 0.040)
        self.assertAlmostEqual(t["W"], base["W"] + 0.040)
        for k in ("L", "Lq", "Wq", "U", "X"):
            self.assertEqual(t[k], base[k])

    def test_unstable_raises(self):
        with self.assertRaises(ValueError):
            theory.mm1(100, 100)
        with self.assertRaises(ValueError):
            theory.mmc(400, 100, 4)


class TestStats(unittest.TestCase):
    def test_t_quantile_table_values(self):
        # Two-sided 95 % values from a standard t table.
        for df, expected in ((2, 4.302653), (9, 2.262157), (29, 2.045230)):
            self.assertAlmostEqual(t_quantile(0.975, df), expected, places=5)

    def test_mean_ci(self):
        m, h, s = mean_ci([1.0, 2.0, 3.0])
        self.assertAlmostEqual(m, 2.0)
        self.assertAlmostEqual(s, 1.0)
        self.assertAlmostEqual(h, 4.302653 / math.sqrt(3), places=5)


if __name__ == "__main__":
    unittest.main()
