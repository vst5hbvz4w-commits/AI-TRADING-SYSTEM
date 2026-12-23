#!/usr/bin/env python3
"""Unit tests for Phase 2 (unittest, standard library only).

Run from the project root:
    python3 -m unittest discover -s tests -v

Mandatory coverage:
  (1) spread and slippage are charged on entry and exit;
  (2) a signal of day t uses only data up to day t (no lookahead);
  (3) the train/test split is chronological;
  (4) a gap through the stop-loss executes below the stop price;
  (5) FX conversion: with EURUSD = 2.0 the USD risk is twice the EUR risk
      and the position size matches;
  (6) the stop-loss uses ATR only from data up to the signal day t.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest import chronological_split, run_backtest
from data_loader import load_data, load_fx, load_prices
from indicators import add_indicators
from metrics import compute_metrics
from strategy import compute_stop, generate_signals, position_size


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


def _base_df(n: int = 60, start: str = "2020-01-01") -> pd.DataFrame:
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


class TestExecutionCosts(unittest.TestCase):
    def test_spread_and_slippage_on_entry_and_exit(self):
        """(1) Entry = open + spread/2 + slippage; exit = open - spread/2 - slippage."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("Close")] = 1900.0  # close of signal day
        df.iloc[51, df.columns.get_loc("Open")] = 2000.0
        df.iloc[56, df.columns.get_loc("Open")] = 2010.0
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        df.iloc[55, df.columns.get_loc("exit_signal")] = True

        result = run_backtest(df, _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        # Entry must use the open of day t+1 (2000), not the close of day t (1900).
        self.assertAlmostEqual(trade["entry_price"], 2000.0 + 0.175 + 0.10)
        self.assertAlmostEqual(trade["exit_price"], 2010.0 - 0.175 - 0.10)
        self.assertEqual(trade["exit_reason"], "signal")
        # Size (cost-aware): loss/oz = 15 + 0.175 + 0.10 = 15.275;
        # 12.50 / 15.275 = 0.8183 -> 0.81 oz.
        self.assertAlmostEqual(trade["size_oz"], 0.81)
        self.assertAlmostEqual(trade["pnl_usd"], 9.45 * 0.81)
        self.assertAlmostEqual(trade["pnl_eur"], 9.45 * 0.81)
        self.assertAlmostEqual(result["equity"].iloc[-1], 5000.0 + 9.45 * 0.81)

    def test_stop_exit_uses_stop_price(self):
        """Non-gap stop: exit = stop - spread/2 - slippage."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        # Day 52: open above the stop (1985.275), low below it.
        df.iloc[52, df.columns.get_loc("Open")] = 1990.0
        df.iloc[52, df.columns.get_loc("High")] = 1992.0
        df.iloc[52, df.columns.get_loc("Low")] = 1980.0
        df.iloc[52, df.columns.get_loc("Close")] = 1988.0

        result = run_backtest(df, _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        self.assertAlmostEqual(trade["stop_price"], 2000.275 - 15.0)
        self.assertAlmostEqual(trade["exit_price"], 1985.275 - 0.275)
        self.assertEqual(trade["exit_reason"], "stop")
        self.assertLess(trade["pnl_eur"], 0.0)

    def test_gap_through_stop_executes_below_stop(self):
        """(4) Gap: open < stop -> exit at open - costs, worse than the stop."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        # Day 52 gaps below the stop (1985.275): open 1980.
        df.iloc[52, df.columns.get_loc("Open")] = 1980.0
        df.iloc[52, df.columns.get_loc("High")] = 1981.0
        df.iloc[52, df.columns.get_loc("Low")] = 1979.0
        df.iloc[52, df.columns.get_loc("Close")] = 1982.0

        result = run_backtest(df, _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        self.assertAlmostEqual(trade["exit_price"], 1980.0 - 0.275)
        self.assertLess(trade["exit_price"], trade["stop_price"])
        self.assertEqual(trade["exit_reason"], "gap_stop")


class TestPositionSizing(unittest.TestCase):
    def test_fx_conversion_doubles_risk_in_usd(self):
        """(5) EURUSD = 2.0 -> risk_usd is 2x risk_eur; size matches."""
        df = _base_df(60)
        df["eurusd"] = 2.0
        df.iloc[50, df.columns.get_loc("entry_signal")] = True
        df.iloc[55, df.columns.get_loc("exit_signal")] = True
        df.iloc[56, df.columns.get_loc("Open")] = 2010.0

        result = run_backtest(df, _config(), 5000.0)
        trade = result["trades"].iloc[0]
        # risk_eur 12.50 -> risk_usd 25.00; loss/oz = 15.275;
        # 25/15.275 = 1.6367 -> 1.63 oz.
        self.assertAlmostEqual(trade["size_oz"], 1.63)
        # EUR P&L is the same as in the EURUSD=1.0 case up to one 0.01 oz
        # rounding step (9.45 USD/oz * 0.01 oz = 0.0945 EUR).
        self.assertAlmostEqual(trade["pnl_eur"], 9.45 * 0.81, delta=0.10)

        df1 = _base_df(60)
        df1.iloc[50, df1.columns.get_loc("entry_signal")] = True
        df1.iloc[55, df1.columns.get_loc("exit_signal")] = True
        df1.iloc[56, df1.columns.get_loc("Open")] = 2010.0
        trade1 = run_backtest(df1, _config(), 5000.0)["trades"].iloc[0]
        # Size doubles with EURUSD up to one rounding step (0.01 oz).
        self.assertAlmostEqual(trade["size_oz"], 2.0 * trade1["size_oz"],
                                delta=0.01)

    def test_position_below_minimum_is_skipped(self):
        """Size < 0.01 oz -> no trade at all."""
        df = _base_df(60)
        df["atr"] = 10000.0  # risk distance 15000 USD -> size ~0.0008 oz
        df.iloc[50, df.columns.get_loc("entry_signal")] = True

        result = run_backtest(df, _config(), 5000.0)
        self.assertEqual(len(result["trades"]), 0)
        self.assertTrue((result["equity"] == 5000.0).all())

    def test_stop_uses_atr_as_of_signal_day(self):
        """(6) ATR jumps after the signal day; the stop must use ATR(t)."""
        df = _base_df(60)
        df.iloc[51:, df.columns.get_loc("atr")] = 50.0  # ATR after signal day
        df.iloc[50, df.columns.get_loc("entry_signal")] = True

        result = run_backtest(df, _config(), 5000.0)
        trade = result["trades"].iloc[0]
        # Stop from ATR(t)=10: 2000.275 - 15 = 1985.275 (NOT 2000.275 - 75).
        self.assertAlmostEqual(trade["stop_price"], 1985.275)
        self.assertAlmostEqual(compute_stop(2000.0, 10.0, 1.5), 1985.0)

    def test_position_size_function(self):
        self.assertAlmostEqual(
            position_size(5000.0, 0.0025, 1.0, 2000.0, 1985.0), 0.83
        )
        self.assertAlmostEqual(
            position_size(5000.0, 0.0025, 2.0, 2000.0, 1985.0), 1.66
        )
        self.assertEqual(position_size(5000.0, 0.0025, 1.0, 2000.0, 2000.0), 0.0)
        # Huge stop distance (1500 USD) -> raw size 0.0083 oz < 0.01 -> skip.
        self.assertEqual(position_size(5000.0, 0.0025, 1.0, 2000.0, 500.0), 0.0)


class TestSignalsNoLookahead(unittest.TestCase):
    def test_signals_identical_on_truncated_series(self):
        """(2) Future data must not change signals/indicators of earlier days."""
        dates = pd.bdate_range(start="2020-01-01", periods=120)
        price = [100.0] * 100 + [200.0] * 20
        full = pd.DataFrame(
            {
                "Open": price,
                "High": [p * 1.001 for p in price],
                "Low": [p * 0.999 for p in price],
                "Close": price,
            },
            index=dates,
        )
        full = add_indicators(full, sma_fast=20, sma_slow=50, atr_window=14)
        full = generate_signals(full)

        trunc = add_indicators(full.iloc[:100][
            ["Open", "High", "Low", "Close"]], sma_fast=20, sma_slow=50,
            atr_window=14)
        trunc = generate_signals(trunc)

        for col in ("sma_fast", "sma_slow", "atr", "entry_signal", "exit_signal"):
            pd.testing.assert_series_equal(
                full[col].iloc[:100], trunc[col], check_names=False
            )
        # And the flat part must produce no signal at all.
        self.assertFalse(full["entry_signal"].iloc[:100].any())
        self.assertFalse(full["exit_signal"].iloc[:100].any())

    def test_crossover_signals(self):
        df = pd.DataFrame(
            {
                "sma_fast": [1.0, 1.0, 1.0, 2.0, 2.0, 2.0, 1.0, 1.0],
                "sma_slow": [1.5] * 8,
            }
        )
        out = generate_signals(df)
        self.assertEqual(out["entry_signal"].tolist(),
                         [False, False, False, True, False, False, False, False])
        self.assertEqual(out["exit_signal"].tolist(),
                         [False, False, False, False, False, False, True, False])


class TestSplit(unittest.TestCase):
    def test_chronological_split(self):
        """(3) max(train dates) < min(test dates); 70/30 by row count."""
        df = _base_df(100)
        train, test = chronological_split(df, 0.7)
        self.assertEqual(len(train), 70)
        self.assertEqual(len(test), 30)
        self.assertLess(train.index.max(), test.index.min())


class TestLoader(unittest.TestCase):
    def _write_csv(self, directory, name, text):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_load_prices_sorts_and_dedupes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_csv(
                tmp, "p.csv",
                "Date,Open,High,Low,Close\n"
                "2020-01-03,3,3.1,2.9,3.0\n"
                "2020-01-01,1,1.1,0.9,1.0\n"
                "2020-01-02,2,2.1,1.9,2.0\n"
                "2020-01-02,2,2.1,1.9,2.0\n",
            )
            df = load_prices(path)
            self.assertEqual(len(df), 3)
            self.assertTrue(df.index.is_monotonic_increasing)
            self.assertEqual(list(df["Close"]), [1.0, 2.0, 3.0])

    def test_load_prices_rejects_missing_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_csv(
                tmp, "p.csv",
                "Date,Open,High,Low,Close\n2020-01-01,1,1.1,0.9,\n",
            )
            with self.assertRaises(ValueError):
                load_prices(path)

    def test_load_prices_rejects_non_positive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_csv(
                tmp, "p.csv",
                "Date,Open,High,Low,Close\n2020-01-01,1,1.1,0.9,0\n",
            )
            with self.assertRaises(ValueError):
                load_prices(path)

    def test_load_fx_and_merge(self):
        """As-of FX join: a price date without its own FX row gets the
        last PREVIOUS close; no price date is dropped while a prior FX
        close exists."""
        with tempfile.TemporaryDirectory() as tmp:
            prices = self._write_csv(
                tmp, "p.csv",
                "Date,Open,High,Low,Close\n"
                "2020-01-01,1,1.1,0.9,1.0\n"
                "2020-01-02,2,2.1,1.9,2.0\n"
                "2020-01-03,3,3.1,2.9,3.0\n",
            )
            fx = self._write_csv(
                tmp, "f.csv",
                "Date,Close\n2020-01-01,1.10\n2020-01-02,1.11\n",
            )
            merged = load_data(prices, fx)
            self.assertEqual(len(merged), 3)  # 2020-01-03 keeps 1.11
            self.assertEqual(list(merged["eurusd"]), [1.10, 1.11, 1.11])
            fx_df = load_fx(fx)
            self.assertEqual(list(fx_df.columns), ["eurusd"])


class TestMetrics(unittest.TestCase):
    def test_metrics_basic(self):
        equity = pd.Series(
            [5000.0, 5100.0, 5050.0, 5200.0],
            index=pd.bdate_range("2020-01-01", periods=4),
        )
        trades = pd.DataFrame(
            {
                "pnl_eur": [100.0, -50.0],
                "holding_days": [3, 5],
            }
        )
        m = compute_metrics(equity, trades, 5000.0)
        self.assertAlmostEqual(m["total_return_pct"], 4.0)
        self.assertAlmostEqual(m["win_rate_pct"], 50.0)
        self.assertAlmostEqual(m["profit_factor"], 2.0)
        self.assertAlmostEqual(m["max_drawdown_pct"], 50.0 / 5100.0 * 100.0)
        self.assertAlmostEqual(m["avg_win_eur"], 100.0)
        self.assertAlmostEqual(m["avg_loss_eur"], -50.0)
        self.assertAlmostEqual(m["avg_holding_days"], 4.0)
        self.assertEqual(m["n_trades"], 2)

    def test_metrics_no_trades(self):
        equity = pd.Series(
            [5000.0, 5000.0], index=pd.bdate_range("2020-01-01", periods=2)
        )
        m = compute_metrics(equity, pd.DataFrame(columns=["pnl_eur", "holding_days"]),
                            5000.0)
        self.assertEqual(m["n_trades"], 0)
        self.assertEqual(m["total_return_pct"], 0.0)
        self.assertEqual(m["profit_factor"], 0.0)


if __name__ == "__main__":
    unittest.main()
