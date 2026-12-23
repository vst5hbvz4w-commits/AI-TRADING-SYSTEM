#!/usr/bin/env python3
"""Unit tests for the validation engine (validation/engine.py) and the
independent recomputation (validation/independent.py).

Run from the project root:
    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validation.common import load_config, load_phase2_data, run_phase2_reference
from validation.engine import run_validation_backtest
from validation.independent import (
    independent_recomputation,
    reconstruct_daily_equity,
)


def _load():
    config = load_config()
    data, boundary_idx, _info = load_phase2_data(config)
    return config, data, boundary_idx


class TestEngineReproducesOriginal(unittest.TestCase):
    """At holding_cost_rate_pa == 0 the validation engine must reproduce
    backtest.run_backtest exactly (same trades, same equity)."""

    @classmethod
    def setUpClass(cls):
        cls.config, cls.data, cls.boundary_idx = _load()
        cls.ref, _train, _test = run_phase2_reference(
            cls.config, cls.data, cls.boundary_idx
        )
        cls.val = run_validation_backtest(
            cls.data, cls.config,
            float(cls.config["initial_capital_eur"]),
            boundary_idx=cls.boundary_idx,
        )

    def test_same_number_of_trades(self):
        self.assertEqual(len(self.val["trades"]), len(self.ref["trades"]))
        self.assertEqual(len(self.val["trades"]), 158)

    def test_trades_identical(self):
        for col in [
            "entry_date", "exit_date", "entry_price", "exit_price",
            "stop_price", "size_oz", "pnl_usd", "pnl_eur", "exit_reason",
            "holding_days", "cross_boundary",
        ]:
            a = self.val["trades"][col].to_numpy()
            b = self.ref["trades"][col].to_numpy()
            if a.dtype == object or str(a.dtype).startswith("datetime"):
                self.assertTrue((a == b).all(), f"column {col} differs")
            else:
                np.testing.assert_allclose(a, b, rtol=0, atol=1e-9,
                                           err_msg=f"column {col} differs")

    def test_equity_identical(self):
        np.testing.assert_allclose(
            self.val["equity"].to_numpy(), self.ref["equity"].to_numpy(),
            rtol=0, atol=1e-9,
        )

    def test_boundary_identical(self):
        self.assertEqual(self.val["boundary"]["date"],
                         self.ref["boundary"]["date"])
        self.assertAlmostEqual(self.val["boundary"]["equity"],
                               self.ref["boundary"]["equity"], places=9)
        self.assertEqual(self.val["boundary"]["position"],
                         self.ref["boundary"]["position"])
        self.assertEqual(self.val["boundary"]["halted_before"],
                         self.ref["boundary"]["halted_before"])

    def test_limit_events_identical(self):
        self.assertEqual(len(self.val["limit_events"]),
                         len(self.ref["limit_events"]))
        for a, b in zip(self.val["limit_events"], self.ref["limit_events"]):
            self.assertEqual(a["segment"], b["segment"])
            self.assertEqual(a["date"], b["date"])
            self.assertEqual(a["kind"], b["kind"])

    def test_no_holding_cost_at_zero_rate(self):
        self.assertEqual(self.val["holding_cost_total_eur"], 0.0)
        self.assertEqual(self.val["skipped_entries"], [])


class TestIndependentRecomputation(unittest.TestCase):
    """Section 1b: reconstruct the equity curve from trades + prices only
    (no backtest.py, no metrics.py) and compare with the report."""

    @classmethod
    def setUpClass(cls):
        cls.config, cls.data, cls.boundary_idx = _load()
        cls.ref, _train, _test = run_phase2_reference(
            cls.config, cls.data, cls.boundary_idx
        )
        cls.recon = independent_recomputation(
            cls.data, cls.ref["trades"], cls.config, cls.boundary_idx
        )

    def test_equity_curve_matches_original(self):
        np.testing.assert_allclose(
            self.recon["ledger"]["equity_eur"].to_numpy(),
            self.ref["equity"].to_numpy(), rtol=0, atol=1e-6,
        )

    def test_train_final_equity(self):
        self.assertAlmostEqual(
            self.recon["train_metrics"]["final_equity_eur"], 5534.39, places=2
        )

    def test_test_final_equity(self):
        self.assertAlmostEqual(
            self.recon["test_metrics"]["final_equity_eur"], 6097.18, places=2
        )

    def test_train_metrics_within_tolerance(self):
        m = self.recon["train_metrics"]
        self.assertAlmostEqual(m["total_return_pct"], 10.69, places=2)
        self.assertAlmostEqual(m["sharpe"], 0.17, places=2)
        self.assertAlmostEqual(m["profit_factor"], 1.46, places=2)
        self.assertAlmostEqual(m["win_rate_pct"], 20.18, places=2)
        self.assertAlmostEqual(m["max_drawdown_pct"], 6.93, places=2)
        self.assertEqual(m["n_trades"], 114)

    def test_test_metrics_within_tolerance(self):
        m = self.recon["test_metrics"]
        self.assertAlmostEqual(m["total_return_pct"], 10.17, places=2)
        self.assertAlmostEqual(m["sharpe"], 0.34, places=2)
        self.assertAlmostEqual(m["profit_factor"], 2.35, places=2)
        self.assertAlmostEqual(m["win_rate_pct"], 25.00, places=2)
        self.assertAlmostEqual(m["max_drawdown_pct"], 4.63, places=2)
        self.assertEqual(m["n_trades"], 44)

    def test_ledger_final_costs(self):
        # No commission; spread+slippage paid on 158 round trips.
        ledger = self.recon["ledger"]
        last = ledger.iloc[-1]
        self.assertEqual(last["size_oz"], 0.0)
        self.assertEqual(last["unrealized_pnl_eur"], 0.0)
        self.assertGreater(last["cum_costs_eur"], 0.0)

    def test_ledger_equity_equals_initial_plus_pnl(self):
        ledger = self.recon["ledger"]
        final = ledger["equity_eur"].iloc[-1]
        realised = ledger["realised_pnl_eur"].iloc[-1]
        self.assertAlmostEqual(
            final, float(self.config["initial_capital_eur"]) + realised,
            places=6,
        )


class TestHoldingCostAccrual(unittest.TestCase):
    """Holding costs accrue on real calendar days (incl. weekends)."""

    def test_pre_entry_weekend_gap_not_charged(self):
        # Entry at open of Mon 2020-01-06 (signal Fri 01-03); the Fri->Mon
        # gap of 3 calendar days is BEFORE the entry and must not be
        # charged. Exit at the last close 01-08: holding
        # (exit-entry).days = 2, charged on 01-07 (gap 1) and 01-08
        # (gap 1) = 2 days total.
        dates = pd.to_datetime(
            ["2020-01-03", "2020-01-06", "2020-01-07", "2020-01-08"]
        )
        df = pd.DataFrame(
            {
                "Open": [100.0, 100.0, 100.0, 100.0],
                "High": [101.0, 101.0, 101.0, 101.0],
                "Low": [99.0, 99.0, 99.0, 99.0],
                "Close": [100.0, 100.0, 100.0, 100.0],
                "eurusd": [1.0, 1.0, 1.0, 1.0],
                "atr": [1.0, 1.0, 1.0, 1.0],
                "entry_signal": [True, False, False, False],
                "exit_signal": [False, False, False, True],
            },
            index=dates,
        )
        config = {
            "risk_per_trade_pct": 0.25,
            "stop_atr_mult": 1.5,
            "spread_usd": 0.0,
            "slippage_usd": 0.0,
            "commission_usd": 0.0,
            "min_position_oz": 0.01,
            "position_step_oz": 0.01,
            "max_drawdown_pct": 8.0,
            "daily_loss_limit_pct": 1.0,
        }
        # Entry executes at open of 2020-01-06 (row 1); exit signal at
        # close of 2020-01-08 -> exit at open of... no next day, so the
        # position is force-closed at the last close. Holding days:
        # entry 01-06 -> exit 01-08 = 2 calendar days. Charges: on
        # 01-07 (gap 1) and on 01-08 (gap 1) = 2 days total.
        out = run_validation_backtest(
            df, config, 5000.0, boundary_idx=None, holding_cost_rate_pa=0.36525,
        )
        # rate 36.525 % p.a. -> 0.1 % per calendar day of position value.
        # Position value ~ size * 100; size = risk 12.5 / (1.5*1) = 8.33 oz.
        self.assertEqual(len(out["trades"]), 1)
        size = out["trades"]["size_oz"].iloc[0]
        self.assertAlmostEqual(size, 8.33, places=2)
        # Charged days: 01-07 and 01-08 (2 days), value = size*100 each.
        expected = 2 * size * 100.0 * 0.36525 / 365.25
        self.assertAlmostEqual(
            out["holding_cost_total_eur"], expected, places=6
        )

    def test_entry_day_not_charged(self):
        # Entry and exit on consecutive rows: (exit-entry).days == 1, so
        # exactly one day of holding cost must be charged (the exit day).
        dates = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06"])
        df = pd.DataFrame(
            {
                "Open": [100.0, 100.0, 100.0],
                "High": [101.0, 101.0, 101.0],
                "Low": [99.0, 99.0, 99.0],
                "Close": [100.0, 100.0, 100.0],
                "eurusd": [1.0, 1.0, 1.0],
                "atr": [1.0, 1.0, 1.0],
                "entry_signal": [True, False, False],
                "exit_signal": [False, True, False],
            },
            index=dates,
        )
        config = {
            "risk_per_trade_pct": 0.25,
            "stop_atr_mult": 1.5,
            "spread_usd": 0.0,
            "slippage_usd": 0.0,
            "commission_usd": 0.0,
            "min_position_oz": 0.01,
            "position_step_oz": 0.01,
            "max_drawdown_pct": 8.0,
            "daily_loss_limit_pct": 1.0,
        }
        out = run_validation_backtest(
            df, config, 5000.0, boundary_idx=None, holding_cost_rate_pa=0.36525,
        )
        self.assertEqual(len(out["trades"]), 1)
        size = out["trades"]["size_oz"].iloc[0]
        # Exit signal at close of 01-03 -> exit at open of 01-06.
        # Entry day is 01-03 (row 1), exit day is 01-06 (row 2).
        # (exit-entry).days = 3. The entry-day close (01-03) is not
        # charged; the exit day (01-06) is charged for the interval
        # since the previous trading day: gap = 3 days. Total = 3 days.
        expected = 3 * size * 100.0 * 0.36525 / 365.25
        self.assertAlmostEqual(
            out["holding_cost_total_eur"], expected, places=6
        )


class TestSkipEntries(unittest.TestCase):
    """Top-3 counterfactual: skipped entries never open a position."""

    def test_skip_drops_entry(self):
        config, data, boundary_idx = _load()
        ref = run_validation_backtest(
            data, config, float(config["initial_capital_eur"]),
            boundary_idx=boundary_idx,
        )
        first_entry = ref["trades"]["entry_date"].iloc[0]
        out = run_validation_backtest(
            data, config, float(config["initial_capital_eur"]),
            boundary_idx=boundary_idx,
            skip_entry_dates={pd.Timestamp(first_entry)},
        )
        self.assertEqual(len(out["trades"]), len(ref["trades"]) - 1)
        self.assertEqual(out["skipped_entries"], [pd.Timestamp(first_entry)])
        self.assertNotIn(
            pd.Timestamp(first_entry), set(out["trades"]["entry_date"])
        )


if __name__ == "__main__":
    unittest.main()
