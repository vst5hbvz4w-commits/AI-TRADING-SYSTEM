#!/usr/bin/env python3
"""Tests for the Phase 2 fixes, round 2 (independent ChatGPT review of
commit 604c671f). Unittest, standard library only.

Run from the project root:
    python3 -m unittest discover -s tests -v

Coverage, one class per fix:
  (1) backward as-of FX join: missing FX dates filled with the last
      PREVIOUS close, never a future one; max FX age enforced;
  (2) Sharpe on trading-day returns with sqrt(252) annualization
      (round-3 fix; the round-2 calendar forward-fill method is
      superseded — no artificial daily returns are created);
  (3) cross-boundary trade P&L split at the boundary (test metrics only
      see the post-boundary part; pre + post == full P&L).
"""

from __future__ import annotations

import math
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest import run_backtest, split_segments
from data_loader import merge_prices_fx_asof
from metrics import compute_metrics


def _prices(dates, closes):
    return pd.DataFrame(
        {
            "Open": closes,
            "High": [c * 1.001 for c in closes],
            "Low": [c * 0.999 for c in closes],
            "Close": closes,
        },
        index=pd.to_datetime(dates),
    )


def _fx(dates, closes):
    return pd.DataFrame({"eurusd": closes}, index=pd.to_datetime(dates))


def _config(**overrides):
    cfg = {
        "risk_per_trade_pct": 0.25,
        "stop_atr_mult": 1.5,
        "spread_usd": 0.35,
        "slippage_usd": 0.10,
        "commission_usd": 0.0,
        "min_position_oz": 0.01,
        "position_step_oz": 0.01,
        "max_drawdown_pct": 8.0,
        "daily_loss_limit_pct": 1.0,
    }
    cfg.update(overrides)
    return cfg


def _base_df(n: int = 100, start: str = "2020-01-01") -> pd.DataFrame:
    """Flat synthetic frame: price 2000, ATR 10, EURUSD 1.0, no signals."""
    dates = pd.bdate_range(start=start, periods=n)
    df = pd.DataFrame(index=dates)
    df["Open"] = 2000.0
    df["High"] = 2005.0
    df["Low"] = 1999.0
    df["Close"] = 2000.0
    df["eurusd"] = 1.0
    df["atr"] = 10.0
    df["entry_signal"] = False
    df["exit_signal"] = False
    return df


class TestFix1AsofFxJoin(unittest.TestCase):
    def test_missing_fx_dates_filled_with_previous_close(self):
        """(1a) A price date without its own FX row gets the last prior close."""
        prices = _prices(
            ["2020-01-01", "2020-01-02", "2020-01-03"], [1.0, 2.0, 3.0]
        )
        fx = _fx(["2020-01-01", "2020-01-03"], [1.10, 1.12])
        merged, stats = merge_prices_fx_asof(prices, fx, max_age_days=10)
        self.assertEqual(len(merged), 3)
        self.assertEqual(list(merged["eurusd"]), [1.10, 1.10, 1.12])
        self.assertEqual(list(merged["fx_age_days"]), [0, 1, 0])
        self.assertEqual(stats["dropped_no_fx"], 0)
        self.assertEqual(stats["dropped_stale_fx"], 0)
        self.assertEqual(stats["max_fx_age_days_used"], 1)

    def test_dates_before_first_fx_are_dropped(self):
        """(1b) Price dates before the first FX date have no prior rate."""
        prices = _prices(
            ["2019-12-30", "2019-12-31", "2020-01-01", "2020-01-02"],
            [1.0, 2.0, 3.0, 4.0],
        )
        fx = _fx(["2020-01-01", "2020-01-02"], [1.10, 1.11])
        merged, stats = merge_prices_fx_asof(prices, fx, max_age_days=10)
        self.assertEqual(len(merged), 2)
        self.assertEqual([d.strftime("%Y-%m-%d") for d in merged.index],
                         ["2020-01-01", "2020-01-02"])
        self.assertEqual(stats["dropped_no_fx"], 2)
        self.assertEqual(stats["dropped_stale_fx"], 0)

    def test_fx_older_than_max_age_is_dropped(self):
        """(1c) A prior FX close older than max_age_days is unusable."""
        prices = _prices(
            ["2020-01-01", "2020-01-02", "2020-01-03",
             "2020-01-04", "2020-01-05"],
            [1.0, 2.0, 3.0, 4.0, 5.0],
        )
        fx = _fx(["2020-01-01"], [1.10])
        merged, stats = merge_prices_fx_asof(prices, fx, max_age_days=2)
        self.assertEqual(len(merged), 3)  # ages 0, 1, 2 kept
        self.assertEqual(list(merged["fx_age_days"]), [0, 1, 2])
        self.assertEqual(stats["dropped_stale_fx"], 2)
        self.assertEqual(stats["dropped_no_fx"], 0)
        self.assertEqual(stats["max_fx_age_days_used"], 2)

    def test_only_previous_fx_close_is_used(self):
        """(1d) A price date before an FX jump must get the OLD rate,
        never the new one (no lookahead)."""
        prices = _prices(
            ["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"],
            [1.0, 2.0, 3.0, 4.0],
        )
        # FX jumps from 1.10 to 2.00 on 2020-01-03.
        fx = _fx(["2020-01-01", "2020-01-03"], [1.10, 2.00])
        merged, _stats = merge_prices_fx_asof(prices, fx, max_age_days=10)
        self.assertEqual(list(merged["eurusd"]),
                         [1.10, 1.10, 2.00, 2.00])
        # The 2020-01-02 row must be stamped with the 2020-01-01 FX date,
        # not the (future) 2020-01-03 jump.
        self.assertEqual(str(merged.loc["2020-01-02", "fx_date"])[:10],
                         "2020-01-01")
        self.assertEqual(str(merged.loc["2020-01-03", "fx_date"])[:10],
                         "2020-01-03")


class TestFix2TradingDaySharpe(unittest.TestCase):
    def test_sharpe_on_irregular_intervals(self):
        """(2) Equity with 1/30/90-day gaps is NOT reindexed onto calendar
        days: n_returns counts only the 3 real observations, obs_per_year
        is the measured value, and Sharpe uses sqrt(252) on the 3
        trading-day returns. NOTE (round 3): the round-2 calendar
        forward-fill method is superseded — a 90-day gap must NOT
        become 90 daily observations with invented zero returns."""
        equity = pd.Series(
            [100.0, 110.0, 105.0, 121.0],
            index=pd.to_datetime(
                ["2020-01-01", "2020-01-02", "2020-02-01", "2020-05-01"]
            ),
        )
        m = compute_metrics(
            equity,
            pd.DataFrame({"pnl_eur": [], "holding_days": []}),
            100.0,
        )
        # Only 3 real returns exist; no calendar fill.
        self.assertEqual(m["n_returns"], 3)
        years = 121 / 365.25
        self.assertAlmostEqual(m["obs_per_year"], 3 / years, places=2)
        self.assertNotAlmostEqual(m["obs_per_year"], 365.25, places=1)
        returns = [0.10, 105.0 / 110.0 - 1.0, 121.0 / 105.0 - 1.0]
        mean = sum(returns) / 3
        var = sum((r - mean) ** 2 for r in returns) / 2  # ddof=1
        expected = (mean / math.sqrt(var)) * math.sqrt(252)
        self.assertAlmostEqual(m["sharpe"], expected, places=2)
        # The superseded calendar-ffill value (121 daily returns, 118 of
        # them invented zeros, sqrt(365.25)) must be different.
        cal_returns = (
            [0.10]
            + [0.0] * 29
            + [105.0 / 110.0 - 1.0]
            + [0.0] * 89
            + [121.0 / 105.0 - 1.0]
        )
        cal_mean = sum(cal_returns) / 121
        cal_var = sum((r - cal_mean) ** 2 for r in cal_returns) / 120
        cal = (cal_mean / math.sqrt(cal_var)) * math.sqrt(365.25)
        self.assertNotAlmostEqual(m["sharpe"], cal, places=1)

    def test_sharpe_zero_when_no_variance(self):
        """(2) Constant returns -> std == 0 -> Sharpe 0.0."""
        equity = pd.Series(
            [100.0, 110.0, 121.0],
            index=pd.bdate_range("2020-01-01", periods=3),
        )
        m = compute_metrics(
            equity,
            pd.DataFrame({"pnl_eur": [], "holding_days": []}),
            100.0,
        )
        self.assertEqual(m["sharpe"], 0.0)


class TestFix3CrossBoundarySplit(unittest.TestCase):
    def test_cross_boundary_pnl_split(self):
        """(3) Test metrics use only the post-boundary part; pre + post
        == full P&L (EUR and USD)."""
        df = _base_df(100)
        df.iloc[60, df.columns.get_loc("entry_signal")] = True
        df.iloc[75, df.columns.get_loc("exit_signal")] = True
        df.iloc[76, df.columns.get_loc("Open")] = 2010.0

        result = run_backtest(df, _config(), 5000.0, boundary_idx=70)
        train, test = split_segments(result, 70)
        full = result["trades"].iloc[0]
        # Full trade: entry 2000.275, exit 2009.725, size 0.81 oz.
        self.assertAlmostEqual(full["pnl_eur"], 9.45 * 0.81, places=3)
        self.assertTrue(full["cross_boundary"])
        self.assertEqual(len(train["trades"]), 0)
        self.assertEqual(len(test["trades"]), 1)

        split = test["trades"].iloc[0]
        # Boundary close (last train day) = 2000 -> liquidation price
        # 2000 - 0.175 - 0.10 = 1999.725; unrealized pre-boundary
        # (1999.725 - 2000.275) * 0.81 = -0.4455 EUR.
        self.assertEqual(split["entry_date"], df.index[70])
        self.assertAlmostEqual(split["entry_price"], 1999.725)
        self.assertAlmostEqual(split["pnl_eur"], 8.10, places=3)
        self.assertAlmostEqual(split["pnl_usd"], 8.10, places=3)
        self.assertTrue(split["cross_boundary"])

        detail = test["cross_boundary_detail"]
        self.assertEqual(len(detail), 1)
        self.assertAlmostEqual(detail[0]["pnl_eur_full"], 7.6545, places=3)
        self.assertAlmostEqual(detail[0]["pnl_eur_pre"], -0.4455, places=3)
        self.assertAlmostEqual(detail[0]["pnl_eur_post"], 8.10, places=3)
        self.assertAlmostEqual(detail[0]["pnl_usd_full"], 7.6545, places=3)
        self.assertAlmostEqual(detail[0]["pnl_usd_pre"], -0.4455, places=3)
        self.assertAlmostEqual(detail[0]["pnl_usd_post"], 8.10, places=3)
        self.assertAlmostEqual(
            detail[0]["pnl_eur_pre"] + detail[0]["pnl_eur_post"],
            detail[0]["pnl_eur_full"], places=6)
        self.assertAlmostEqual(
            detail[0]["pnl_usd_pre"] + detail[0]["pnl_usd_post"],
            detail[0]["pnl_usd_full"], places=6)

        # Test segment P&L reconciles with the equity curve: the test
        # trades' P&L sum == test final equity - test initial equity.
        test_final = float(test["equity"].iloc[-1])
        test_initial = float(test["initial_equity_eur"])
        self.assertAlmostEqual(
            float(test["trades"]["pnl_eur"].sum()),
            test_final - test_initial, places=3)


if __name__ == "__main__":
    unittest.main()
