#!/usr/bin/env python3
"""Unit tests for the statistics module (validation/stats.py) and the
benchmarks (validation/benchmarks.py).

Run from the project root:
    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import math
import os
import sys
import unittest

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validation.benchmarks import (
    buy_and_hold,
    daily_constant_exposure_benchmark,
)
from validation.common import load_config, load_phase2_data
from validation.stats import (
    block_bootstrap_sharpe,
    deflated_sharpe_ratio,
    hac_sharpe_variance,
    statistical_power,
    trade_bootstrap,
)


class TestHacDsr(unittest.TestCase):
    """HAC/DSR formula, including the IID special case."""

    def test_iid_normal_returns_match_plan_illustration(self):
        # Plan illustration: T = 4 362, IID normal returns, daily Sharpe
        # 0.0214 -> Var ~ 0.0002293, SE ~ 0.01514, SR0(N=4) ~ 0.0160,
        # DSR ~ 0.64.
        rng = np.random.default_rng(0)
        # Construct returns with the target daily Sharpe exactly.
        n = 4362
        z = rng.standard_normal(n)
        z = (z - z.mean()) / z.std(ddof=1)
        sr_daily = 0.34 / math.sqrt(252)
        r = z * 0.01 + sr_daily * 0.01  # mean/sd = sr_daily
        out = hac_sharpe_variance(r, lag=20)
        self.assertAlmostEqual(out["sr_daily"], sr_daily, places=3)
        # IID variance from the closed form.
        self.assertAlmostEqual(out["var_iid"], 1.0 / n
                               * (1 + 0.5 * sr_daily ** 2), places=6)
        self.assertAlmostEqual(out["se_iid"], 0.01514, places=3)
        # HAC variance on (near-)IID data must be close to the IID one.
        self.assertAlmostEqual(out["var_hac"], out["var_iid"],
                               delta=0.15 * out["var_iid"])
        dsr = deflated_sharpe_ratio(out["sr_daily"], out["se_daily"], 4)
        self.assertAlmostEqual(dsr["dsr"], 0.64, places=1)
        self.assertAlmostEqual(dsr["sr0"], 0.0160, places=3)

    def test_hac_reduces_to_iid_without_autocorrelation(self):
        rng = np.random.default_rng(1)
        r = rng.standard_normal(2000) * 0.01 + 0.0002
        out = hac_sharpe_variance(r, lag=20)
        # With lag 0 the HAC estimate is exactly the concurrent covariance.
        out0 = hac_sharpe_variance(r, lag=0)
        self.assertAlmostEqual(out0["var_hac"], out0["var_iid"], places=8)

    def test_power_illustration(self):
        # Plan illustration: SE_daily ~ 0.0151 -> SE_annual ~ 0.24,
        # power ~ 0.35.
        p = statistical_power(0.0151)
        self.assertAlmostEqual(p["se_annual"], 0.24, places=2)
        self.assertAlmostEqual(p["power"], 0.35, places=1)


class TestTradeBootstrap(unittest.TestCase):
    def test_deterministic_and_sane(self):
        rng = np.random.default_rng(0)
        pnl = rng.normal(5, 50, 44)
        eq = np.full(44, 5500.0)
        a = trade_bootstrap(pnl, eq, reps=1000, seed=20261223)
        b = trade_bootstrap(pnl, eq, reps=1000, seed=20261223)
        self.assertEqual(a["total_return_ci"], b["total_return_ci"])
        lo, hi = a["total_return_ci"]
        self.assertLess(lo, hi)
        self.assertLess(lo, float(np.mean(pnl) / 5500 * 44))
        self.assertGreater(hi, float(np.mean(pnl) / 5500 * 44))


class TestBlockBootstrapSharpe(unittest.TestCase):
    def test_positive_returns_give_positive_ci(self):
        rng = np.random.default_rng(0)
        r = rng.normal(0.002, 0.01, 2000)
        out = block_bootstrap_sharpe(r, block=20, reps=500, seed=20261223)
        self.assertGreater(out["sharpe_ci"][0], 0.0)
        # Direct Sharpe of the sample, for reference.
        direct = r.mean() / r.std(ddof=1) * math.sqrt(252)
        self.assertAlmostEqual(out["sharpe_pct"]["50"], direct, delta=0.3)

    def test_block_robustness_runs(self):
        rng = np.random.default_rng(0)
        r = rng.normal(0.0, 0.01, 500)
        for block in (10, 20, 40):
            out = block_bootstrap_sharpe(r, block=block, reps=200,
                                         seed=20261223)
            self.assertEqual(out["block"], block)
            self.assertLess(out["sharpe_ci"][0], out["sharpe_ci"][1])


class TestDailyBenchmarkW1(unittest.TestCase):
    """Daily benchmark with w = 1 equals Buy & Hold (within 1 %)."""

    def test_w1_equals_buy_and_hold(self):
        config = load_config()
        data, _boundary, _info = load_phase2_data(config)
        spread = float(config["spread_usd"])
        slippage = float(config["slippage_usd"])
        initial = float(config["initial_capital_eur"])
        for label, frame in (("full", data),
                             ("test", data.iloc[10178:])):
            bh = buy_and_hold(frame, initial, spread, slippage)
            bench = daily_constant_exposure_benchmark(
                frame, initial, 1.0, spread, slippage)
            rel = abs(bench.iloc[-1] / bh.iloc[-1] - 1.0)
            self.assertLess(rel, 0.01, f"{label}: rel diff {rel}")
            np.testing.assert_allclose(
                bench.to_numpy(), bh.to_numpy(), rtol=0.01, atol=1.0)


if __name__ == "__main__":
    unittest.main()
