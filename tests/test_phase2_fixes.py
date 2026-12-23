#!/usr/bin/env python3
"""Tests for the Phase 2 fixes from the independent ChatGPT review
(unittest, standard library only).

Run from the project root:
    python3 -m unittest discover -s tests -v

Coverage, one class per fix:
  (1) cost-aware position sizing (strategy.position_size, backtest);
  (2) train/test boundary: continuous simulation, signal from the last
      train day executes on the first test day, equity continuity,
      cross-boundary trade belongs to the test;
  (3) CAGR and Sharpe from real calendar time (metrics);
  (4) safety limits: max-drawdown halt, daily-loss pause, reset at the
      boundary (backtest);
  (5) equity / drawdown include open positions at liquidation value
      (backtest, metrics).
"""

from __future__ import annotations

import math
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest import run_backtest, split_segments
from metrics import compute_metrics
from strategy import position_size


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


class TestFix1CostAwareSizing(unittest.TestCase):
    def test_planned_loss_at_normal_stop_equals_risk(self):
        """(1) Planned loss at a normal stop hit == risk, incl. all costs."""
        # equity 5000, risk 0.25 % -> 12.50 USD; ATR 10 -> stop distance 15;
        # spread 0.35, slippage 0.10, commission 2.00/side.
        # loss/oz = 15 + 0.175 + 0.10 = 15.275; budget = 12.50 - 4.00 = 8.50.
        size = position_size(
            5000.0, 0.0025, 1.0, 2000.0, 1985.0,
            spread=0.35, slippage=0.10, commission=2.0,
        )
        self.assertAlmostEqual(size, 0.55)  # 8.50 / 15.275 = 0.5565 -> 0.55
        planned_loss = size * 15.275 + 2.0 * 2.0
        self.assertLessEqual(planned_loss, 12.50)
        # Rounding down to 0.01 oz may only undershoot by one step.
        self.assertGreaterEqual(planned_loss, 12.50 - 0.01 * 15.275)

    def test_old_formula_without_costs_would_exceed_risk(self):
        """(1) The old size (costs ignored) loses MORE than the risk."""
        old_size = position_size(5000.0, 0.0025, 1.0, 2000.0, 1985.0)
        self.assertAlmostEqual(old_size, 0.83)  # 12.50 / 15
        old_planned_loss = old_size * 15.275 + 2.0 * 2.0  # with real costs
        self.assertGreater(old_planned_loss, 12.50)

    def test_realized_loss_at_normal_stop_within_risk(self):
        """(1) End-to-end: a normal stop hit loses ~risk, never more."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        df.iloc[52, df.columns.get_loc("Open")] = 1990.0
        df.iloc[52, df.columns.get_loc("High")] = 1992.0
        df.iloc[52, df.columns.get_loc("Low")] = 1980.0
        df.iloc[52, df.columns.get_loc("Close")] = 1988.0

        result = run_backtest(df, _config(commission_usd=2.0), 5000.0)
        trade = result["trades"].iloc[0]
        self.assertEqual(trade["exit_reason"], "stop")
        # entry 2000.275, stop exit 1985.0 -> loss/oz 15.275, size 0.55.
        self.assertAlmostEqual(trade["size_oz"], 0.55)
        self.assertAlmostEqual(trade["pnl_eur"], -12.40125, places=3)
        self.assertGreaterEqual(trade["pnl_eur"], -12.50)

    def test_zero_budget_skips_trade(self):
        """(1) Commission alone eating the whole risk -> no trade."""
        size = position_size(
            5000.0, 0.0025, 1.0, 2000.0, 1985.0,
            spread=0.35, slippage=0.10, commission=10.0,
        )
        self.assertEqual(size, 0.0)  # 12.50 - 20.00 < 0


class TestFix2Boundary(unittest.TestCase):
    def _run_with_boundary(self, df, boundary_idx=70):
        result = run_backtest(df, _config(), 5000.0, boundary_idx=boundary_idx)
        train, test = split_segments(result, boundary_idx)
        return result, train, test

    def test_signal_from_last_train_day_executes_on_first_test_day(self):
        """(2) Signal on the last train day is NOT dropped."""
        df = _base_df(100)
        df.iloc[69, df.columns.get_loc("entry_signal")] = True  # last train day
        df.iloc[75, df.columns.get_loc("exit_signal")] = True
        df.iloc[76, df.columns.get_loc("Open")] = 2010.0

        result, train, test = self._run_with_boundary(df)
        self.assertEqual(len(result["trades"]), 1)
        trade = result["trades"].iloc[0]
        self.assertEqual(trade["entry_date"], df.index[70])  # first test day
        self.assertEqual(trade["exit_date"], df.index[76])
        # Executed on the first test day, so it is NOT cross-boundary
        # (cross-boundary means opened in train); it still belongs to the
        # test by exit date, and the signal was not dropped.
        self.assertFalse(trade["cross_boundary"])
        self.assertEqual(len(train["trades"]), 0)
        self.assertEqual(len(test["trades"]), 1)

    def test_equity_continuity_at_boundary(self):
        """(2) Test initial equity == train final equity."""
        df = _base_df(100)
        df.iloc[69, df.columns.get_loc("entry_signal")] = True
        df.iloc[75, df.columns.get_loc("exit_signal")] = True
        df.iloc[76, df.columns.get_loc("Open")] = 2010.0

        result, train, test = self._run_with_boundary(df)
        self.assertAlmostEqual(
            test["initial_equity_eur"], float(train["equity"].iloc[-1])
        )
        self.assertAlmostEqual(
            test["initial_equity_eur"], float(result["boundary"]["equity"])
        )
        self.assertIsNone(result["boundary"]["position"])  # opened on day 70

    def test_open_position_carries_across_boundary(self):
        """(2) A position open at the boundary is recorded and carried over."""
        df = _base_df(100)
        df.iloc[60, df.columns.get_loc("entry_signal")] = True
        df.iloc[75, df.columns.get_loc("exit_signal")] = True
        df.iloc[76, df.columns.get_loc("Open")] = 2010.0

        result, train, test = self._run_with_boundary(df)
        pos = result["boundary"]["position"]
        self.assertIsNotNone(pos)
        self.assertEqual(pos["entry_date"], df.index[61])
        self.assertAlmostEqual(pos["entry_price"], 2000.275)
        trade = result["trades"].iloc[0]
        self.assertTrue(trade["cross_boundary"])
        self.assertEqual(len(test["trades"]), 1)
        self.assertEqual(len(train["trades"]), 0)
        # Test initial equity already contains the position's unrealized
        # P&L at the boundary (close 2000 -> -0.55 * 0.81 = -0.4455).
        self.assertAlmostEqual(test["initial_equity_eur"], 5000.0 - 0.4455,
                               places=3)
        self.assertAlmostEqual(float(train["equity"].iloc[-1]),
                               test["initial_equity_eur"])


class TestFix3CalendarAnnualization(unittest.TestCase):
    def test_cagr_uses_real_calendar_years(self):
        """(3) CAGR from (last-first).days/365.25, not 252/n_rows."""
        equity = pd.Series(
            [1000.0, 1100.0, 1210.0],
            index=pd.to_datetime(["2020-01-01", "2020-07-01", "2021-01-01"]),
        )
        m = compute_metrics(equity, pd.DataFrame(
            {"pnl_eur": [], "holding_days": []}), 1000.0)
        years = 366 / 365.25  # 2020 is a leap year
        self.assertAlmostEqual(m["years"], years, places=5)
        expected_cagr = ((1210.0 / 1000.0) ** (1.0 / years) - 1.0) * 100.0
        self.assertAlmostEqual(m["cagr_pct"], expected_cagr, places=2)
        # The old 252/n_rows formula would give ~6.9e6 %, not ~21 %.
        self.assertLess(m["cagr_pct"], 100.0)

    def test_sharpe_with_obs_per_year(self):
        """(3) Sharpe from TRADING-DAY returns (round-3 fix): one
        observation = one real trading day, annualization sqrt(252).
        NOTE (round 3): the round-2 calendar forward-fill method is
        superseded — no artificial daily returns are created, so
        n_returns counts only the actual observations and obs_per_year
        is the MEASURED observations/year (a consistency check vs 252),
        not 365.25."""
        dates = pd.bdate_range("2020-01-01", periods=4)  # Jan 1,2,3,6
        equity = pd.Series([100.0, 110.0, 110.0, 121.0], index=dates)
        m = compute_metrics(equity, pd.DataFrame(
            {"pnl_eur": [], "holding_days": []}), 100.0)
        # Only the 3 real trading-day returns exist: +10 %, 0 %, +10 %.
        # No forward-filled weekend returns are invented.
        returns = [0.10, 0.0, 0.10]
        self.assertEqual(m["n_returns"], 3)
        years = 5 / 365.25
        self.assertAlmostEqual(m["obs_per_year"], 3 / years, places=2)
        self.assertNotAlmostEqual(m["obs_per_year"], 365.25, places=1)
        mean = sum(returns) / 3
        var = sum((r - mean) ** 2 for r in returns) / 2  # ddof=1
        expected = (mean / math.sqrt(var)) * math.sqrt(252)
        self.assertAlmostEqual(m["sharpe"], expected, places=1)
        # It must NOT equal the superseded calendar-ffill value (5 daily
        # returns incl. two invented zero weekend returns, sqrt(365.25)).
        cal_returns = [0.10, 0.0, 0.0, 0.0, 0.10]
        cal_mean = sum(cal_returns) / 5
        cal_var = sum((r - cal_mean) ** 2 for r in cal_returns) / 4
        cal = (cal_mean / math.sqrt(cal_var)) * math.sqrt(365.25)
        self.assertNotAlmostEqual(m["sharpe"], cal, places=1)

    def test_sharpe_zero_when_no_variance(self):
        """(3) Constant returns -> std == 0 -> Sharpe 0.0."""
        equity = pd.Series(
            [100.0, 110.0, 121.0],
            index=pd.bdate_range("2020-01-01", periods=3),
        )
        m = compute_metrics(equity, pd.DataFrame(
            {"pnl_eur": [], "holding_days": []}), 100.0)
        self.assertEqual(m["sharpe"], 0.0)


class TestFix4SafetyLimits(unittest.TestCase):
    def test_drawdown_halt_stops_trading(self):
        """(4) DD >= 8 % records an event, halts trading, no new trades."""
        df = _base_df(100)
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        # Day 52 gaps far below the stop: open 1900.
        df.iloc[52, df.columns.get_loc("Open")] = 1900.0
        df.iloc[52, df.columns.get_loc("High")] = 1901.0
        df.iloc[52, df.columns.get_loc("Low")] = 1899.0
        df.iloc[52, df.columns.get_loc("Close")] = 1905.0
        df.iloc[60, df.columns.get_loc("entry_signal")] = True  # after halt

        result = run_backtest(df, _config(risk_per_trade_pct=5.0), 5000.0)
        self.assertEqual(len(result["trades"]), 1)  # no trade after the halt
        dd_events = [e for e in result["limit_events"]
                     if e["kind"] == "max_drawdown"]
        self.assertEqual(len(dd_events), 1)
        self.assertGreaterEqual(dd_events[0]["dd_pct"], 8.0)
        self.assertEqual(dd_events[0]["segment"], "full")
        self.assertEqual(dd_events[0]["date"], df.index[52])
        # Equity stays flat after the halt (no open positions, no trades).
        self.assertAlmostEqual(result["equity"].iloc[-1],
                               result["equity"].iloc[52], places=2)

    def test_daily_loss_limit_records_and_pauses_one_day(self):
        """(4) Daily loss <= -1 % is recorded; next day has no new entries."""
        df = _base_df(100)
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        # Day 52 falls to the stop (open 1990 above the stop 1985.275):
        # loss ~5 %, below the 8 % halt, above the 1 % daily limit.
        df.iloc[52, df.columns.get_loc("Open")] = 1990.0
        df.iloc[52, df.columns.get_loc("High")] = 1991.0
        df.iloc[52, df.columns.get_loc("Low")] = 1980.0  # below the stop
        df.iloc[52, df.columns.get_loc("Close")] = 1992.0
        df.iloc[52, df.columns.get_loc("entry_signal")] = True  # pause day 53
        df.iloc[54, df.columns.get_loc("entry_signal")] = True  # resume day 55

        result = run_backtest(df, _config(risk_per_trade_pct=5.0), 5000.0)
        daily = [e for e in result["limit_events"]
                 if e["kind"] == "daily_loss"]
        self.assertEqual(len(daily), 1)
        self.assertLessEqual(daily[0]["change_pct"], -1.0)
        self.assertEqual(daily[0]["date"], df.index[52])
        self.assertEqual(
            [e for e in result["limit_events"]
             if e["kind"] == "max_drawdown"], [])
        # Two trades: the gap trade and the resumed one (entry day 55).
        self.assertEqual(len(result["trades"]), 2)
        self.assertEqual(result["trades"].iloc[1]["entry_date"], df.index[55])

    def test_limits_reset_at_boundary(self):
        """(4) A train halt does not block test trading."""
        df = _base_df(100)
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        df.iloc[52, df.columns.get_loc("Open")] = 1900.0
        df.iloc[52, df.columns.get_loc("High")] = 1901.0
        df.iloc[52, df.columns.get_loc("Low")] = 1899.0
        df.iloc[52, df.columns.get_loc("Close")] = 1905.0
        df.iloc[75, df.columns.get_loc("entry_signal")] = True  # test day

        result = run_backtest(df, _config(risk_per_trade_pct=5.0), 5000.0,
                              boundary_idx=70)
        self.assertTrue(result["boundary"]["halted_before"])
        train, test = split_segments(result, 70)
        self.assertTrue(train["halted"])
        self.assertFalse(test["halted"])
        self.assertEqual(len(test["trades"]), 1)
        self.assertEqual(test["trades"].iloc[0]["entry_date"], df.index[76])


class TestFix5LiquidationEquity(unittest.TestCase):
    def test_equity_equals_liquidation_value(self):
        """(5) Equity with an open position == value after closing at close."""
        df_a = _base_df(60)
        df_a.iloc[50, df_a.columns.get_loc("entry_signal")] = True
        df_a.iloc[55, df_a.columns.get_loc("Close")] = 2050.0
        result_a = run_backtest(df_a, _config(commission_usd=2.0), 5000.0)
        # Entry 2000.275, size (12.50-4)/15.275 = 0.55 oz.
        expected = 5000.0 + (49.45 * 0.55 - 4.0)
        self.assertAlmostEqual(result_a["equity"].iloc[55], expected, places=2)

        # Same frame, but the position is actually closed at day 55's close
        # (exit signal day 55, next open == close 2050): final equity must
        # match the open-position equity of run A on day 55.
        df_b = _base_df(60)
        df_b.iloc[50, df_b.columns.get_loc("entry_signal")] = True
        df_b.iloc[55, df_b.columns.get_loc("exit_signal")] = True
        df_b.iloc[55, df_b.columns.get_loc("Close")] = 2050.0
        df_b.iloc[56, df_b.columns.get_loc("Open")] = 2050.0
        result_b = run_backtest(df_b, _config(commission_usd=2.0), 5000.0)
        self.assertAlmostEqual(result_b["equity"].iloc[-1],
                               result_a["equity"].iloc[55], places=2)

    def test_drawdown_includes_open_position(self):
        """(5) Max drawdown reflects an open position's unrealized loss."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        df.iloc[55, df.columns.get_loc("Close")] = 1990.0
        df.iloc[55, df.columns.get_loc("Low")] = 1989.0  # above the stop
        result = run_backtest(df, _config(commission_usd=2.0), 5000.0)
        m = compute_metrics(result["equity"], result["trades"], 5000.0)
        # Unrealized at day 55: ((1990-0.275)-2000.275)*0.55 - 4 = -9.8025.
        self.assertAlmostEqual(m["max_drawdown_pct"], 9.8025 / 5000.0 * 100.0,
                               places=2)


if __name__ == "__main__":
    unittest.main()
