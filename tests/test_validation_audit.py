#!/usr/bin/env python3
"""Unit tests for the data audit (validation/audit.py): Theil-Sen slope
and the residual moving-block bootstrap on synthetic data, plus the
frequency audit on synthetic files.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validation.audit import (
    compare_fx_sources,
    frequency_audit,
    theil_sen_bootstrap,
    theil_sen_point,
)


class TestTheilSen(unittest.TestCase):
    """Theil-Sen point estimate matches scipy; bootstrap CI behaves."""

    def test_point_matches_scipy(self):
        from scipy.stats import theilslopes

        rng = np.random.default_rng(7)
        n = 300
        t = np.arange(1, n + 1)
        y = 1.0 + 0.002 * t + rng.normal(0, 0.05, n)
        beta, alpha = theil_sen_point(y)
        ref = theilslopes(y, t)
        self.assertAlmostEqual(beta, ref.slope, places=9)
        # alpha follows the plan's definition: median(y - beta*t).
        self.assertAlmostEqual(alpha, float(np.median(y - beta * t)), places=12)

    def test_bootstrap_ci_covers_true_slope(self):
        rng = np.random.default_rng(11)
        n = 400
        t = np.arange(1, n + 1)
        y = 1.0 + 0.001 * t + rng.normal(0, 0.02, n)
        out = theil_sen_bootstrap(y, block=20, reps=500, seed=20261223)
        # True slope is 0.001/day; the CI should contain it.
        self.assertLess(out["ci_low"], 0.001)
        self.assertGreater(out["ci_high"], 0.001)
        self.assertEqual(len(out["slopes"]), 500)

    def test_bootstrap_ci_excludes_zero_for_strong_trend(self):
        rng = np.random.default_rng(3)
        n = 400
        t = np.arange(1, n + 1)
        y = 1.0 + 0.01 * t + rng.normal(0, 0.02, n)
        out = theil_sen_bootstrap(y, block=20, reps=500, seed=20261223)
        self.assertGreater(out["ci_low"], 0.0)

    def test_flat_series_ci_contains_zero(self):
        rng = np.random.default_rng(5)
        n = 400
        y = 1.0 + rng.normal(0, 0.02, n)
        out = theil_sen_bootstrap(y, block=20, reps=500, seed=20261223)
        self.assertLess(out["ci_low"], 0.0)
        self.assertGreater(out["ci_high"], 0.0)

    def test_deterministic_seed(self):
        rng = np.random.default_rng(9)
        y = 1.0 + rng.normal(0, 0.02, 200)
        a = theil_sen_bootstrap(y, block=20, reps=100, seed=20261223)
        b = theil_sen_bootstrap(y, block=20, reps=100, seed=20261223)
        np.testing.assert_array_equal(a["slopes"], b["slopes"])


class TestFrequencyAudit(unittest.TestCase):
    def test_synthetic_daily_series(self):
        dates = pd.date_range("2020-01-01", periods=10, freq="D")
        df = pd.DataFrame(
            {
                "Date": dates,
                "Open": 100.0,
                "High": 101.0,
                "Low": 99.0,
                "Close": 100.5,
            }
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False
        ) as fh:
            df.to_csv(fh, index=False)
            path = fh.name
        try:
            out = frequency_audit(path)
        finally:
            os.unlink(path)
        self.assertEqual(out["n_rows"], 10)
        self.assertEqual(out["daily_max_gap"], 1.0)
        self.assertEqual(out["daily_gaps_over_6d"], [])
        self.assertEqual(out["nan_Close"], 0)
        self.assertEqual(out["nonpositive_Close"], 0)
        self.assertEqual(out["high_below_low"], 0)


class TestCompareFxSources(unittest.TestCase):
    """compare_fx_sources on synthetic near-identical series."""

    def test_identical_series(self):
        dates = pd.date_range("2020-01-01", periods=300, freq="D")
        rng = np.random.default_rng(2)
        rates = 1.10 * np.exp(np.cumsum(rng.normal(0, 0.002, 300)))
        stooq = pd.DataFrame({"eurusd_stooq": rates}, index=dates)
        ecb = pd.DataFrame({"eurusd_ecb": rates}, index=dates)
        out = compare_fx_sources(stooq, ecb, block=20, reps=200,
                                 seed=20261223)
        self.assertEqual(out["n_overlap"], 300)
        self.assertAlmostEqual(out["ratio_median"], 1.0, places=9)
        self.assertAlmostEqual(out["ratio_iqr"], 0.0, places=9)
        self.assertAlmostEqual(out["corr_log_returns"], 1.0, places=9)
        self.assertAlmostEqual(out["mean_abs_dev_pp"], 0.0, places=9)
        self.assertEqual(out["n_over_2pp"], 0)
        self.assertAlmostEqual(out["slope_pct_per_year"], 0.0, places=6)

    def test_small_level_shift(self):
        dates = pd.date_range("2020-01-01", periods=300, freq="D")
        rng = np.random.default_rng(4)
        rates = 1.10 * np.exp(np.cumsum(rng.normal(0, 0.002, 300)))
        stooq = pd.DataFrame({"eurusd_stooq": rates * 1.001}, index=dates)
        ecb = pd.DataFrame({"eurusd_ecb": rates}, index=dates)
        out = compare_fx_sources(stooq, ecb, block=20, reps=200,
                                 seed=20261223)
        # Median ratio 0.1 % off 1.0; returns identical.
        self.assertAlmostEqual(out["ratio_median"], 1.001, places=9)
        self.assertAlmostEqual(out["corr_log_returns"], 1.0, places=9)
        self.assertAlmostEqual(out["mean_abs_dev_pp"], 0.0, places=9)


if __name__ == "__main__":
    unittest.main()
