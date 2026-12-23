#!/usr/bin/env python3
"""Unit tests for Phase 3 — EUR/USD long/short SMA crossover (unittest,
standard library only).

Run from the project root:
    python3 -m unittest discover -s tests -v

Mandatory coverage:
  (a) long/short signals (crossover up -> long, down -> short, no signal
      on NaN);
  (b) no lookahead (a signal of day t does not change when the price of
      day t+1 changes);
  (c) sizing long and short: planned loss at a normal stop hit equals
      the risk (0.25 %);
  (d) correct P&L sign of a short (price down -> short wins);
  (e) gap through the stop executes at the open (worse price);
  (f) safety limits work for shorts (drawdown halt, daily-loss pause);
  (g) total costs are computed correctly (spread + slippage + commission);
  (h) CROSS-CHECK: in long-only mode on the XAU/USD data with the Phase 2
      configuration this engine reproduces the Phase 2 results exactly
      (train 5 534.39 EUR, test 6 097.18 EUR, 114/44 trades).
"""

from __future__ import annotations

import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest_eurusd import (
    chronological_split,
    run_backtest,
    split_segments,
    total_costs_eur,
)
from data_loader import load_fx, load_prices, merge_prices_fx_asof
from indicators import add_indicators
from metrics import compute_metrics
from strategy import generate_signals
from strategy_eurusd import (
    compute_stop_long,
    compute_stop_short,
    generate_signals_eurusd,
    position_size_eur,
)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _config(**overrides):
    cfg = {
        "risk_per_trade_pct": 0.25,
        "stop_atr_mult": 1.5,
        "spread_usd": 0.0001,
        "slippage_usd": 0.00005,
        "commission_usd": 0.0,
        "min_position_eur": 100.0,
        "position_step_eur": 10.0,
        "max_drawdown_pct": 8.0,
        "daily_loss_limit_pct": 1.0,
    }
    cfg.update(overrides)
    return cfg


def _base_df(n: int = 60, start: str = "2020-01-01", price: float = 1.10,
             atr: float = 0.006) -> pd.DataFrame:
    """Flat synthetic EUR/USD frame: price, ATR, rate, no signals."""
    dates = pd.bdate_range(start=start, periods=n)
    df = pd.DataFrame(index=dates)
    df["Open"] = price
    df["High"] = price + 0.001
    df["Low"] = price - 0.001
    df["Close"] = price
    df["rate"] = price
    df["atr"] = atr
    df["long_signal"] = False
    df["short_signal"] = False
    return df


class TestSignals(unittest.TestCase):
    def test_crossover_signals_long_and_short(self):
        """(a) Crossover up -> long signal, down -> short signal."""
        df = pd.DataFrame(
            {
                "sma_fast": [1.0, 1.0, 1.0, 2.0, 2.0, 2.0, 1.0, 1.0],
                "sma_slow": [1.5] * 8,
            }
        )
        out = generate_signals_eurusd(df)
        self.assertEqual(out["long_signal"].tolist(),
                         [False, False, False, True, False, False, False, False])
        self.assertEqual(out["short_signal"].tolist(),
                         [False, False, False, False, False, False, True, False])

    def test_no_signal_on_nan(self):
        """(a) NaN indicator values never produce a signal."""
        df = pd.DataFrame(
            {
                "sma_fast": [float("nan")] * 4 + [2.0, 2.0],
                "sma_slow": [1.5] * 6,
            }
        )
        out = generate_signals_eurusd(df)
        self.assertFalse(out["long_signal"].any())
        self.assertFalse(out["short_signal"].any())

    def test_stops_long_and_short(self):
        self.assertAlmostEqual(compute_stop_long(1.10, 0.006, 1.5), 1.091)
        self.assertAlmostEqual(compute_stop_short(1.10, 0.006, 1.5), 1.109)


class TestSignalsNoLookahead(unittest.TestCase):
    def test_signals_identical_on_truncated_series(self):
        """(b) Future data must not change signals/indicators of earlier days."""
        dates = pd.bdate_range(start="2020-01-01", periods=120)
        price = [1.10] * 100 + [1.20] * 20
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
        full = generate_signals_eurusd(full)

        trunc = add_indicators(full.iloc[:100][
            ["Open", "High", "Low", "Close"]], sma_fast=20, sma_slow=50,
            atr_window=14)
        trunc = generate_signals_eurusd(trunc)

        for col in ("sma_fast", "sma_slow", "atr", "long_signal", "short_signal"):
            pd.testing.assert_series_equal(
                full[col].iloc[:100], trunc[col], check_names=False
            )
        # And the flat part must produce no signal at all.
        self.assertFalse(full["long_signal"].iloc[:100].any())
        self.assertFalse(full["short_signal"].iloc[:100].any())


class TestPositionSizing(unittest.TestCase):
    def test_planned_loss_equals_risk_long(self):
        """(c) Long: planned loss at a normal stop hit == risk 0.25 %."""
        # equity 5000, risk 12.50 EUR, rate 1.10 -> risk_usd 13.75.
        # ATR 0.006 -> stop distance 0.009; loss/unit = 0.009 + 0.0001
        # = 0.0091; size = floor(13.75 / 0.0091 / 10) * 10 = 1510 EUR.
        size = position_size_eur(5000.0, 0.0025, 1.10, 1.1000, 1.0910,
                                 spread=0.0001, slippage=0.00005)
        self.assertEqual(size, 1510.0)
        planned_loss_eur = size * 0.0091 / 1.10
        self.assertLessEqual(planned_loss_eur, 12.50)
        self.assertGreater(planned_loss_eur, 12.40)

    def test_planned_loss_equals_risk_short(self):
        """(c) Short: same sizing, mirror image (stop above entry)."""
        size = position_size_eur(5000.0, 0.0025, 1.10, 1.1000, 1.1090,
                                 spread=0.0001, slippage=0.00005)
        self.assertEqual(size, 1510.0)
        planned_loss_eur = size * 0.0091 / 1.10
        self.assertLessEqual(planned_loss_eur, 12.50)
        self.assertGreater(planned_loss_eur, 12.40)

    def test_position_below_minimum_is_skipped(self):
        """Size < 100 EUR -> no trade at all."""
        df = _base_df(60)
        df["atr"] = 10.0  # stop distance 15 -> size ~0 EUR
        df.iloc[50, df.columns.get_loc("long_signal")] = True
        result = run_backtest(df, _config(), 5000.0)
        self.assertEqual(len(result["trades"]), 0)
        self.assertTrue((result["equity"] == 5000.0).all())

    def test_position_size_function_edge_cases(self):
        self.assertEqual(position_size_eur(5000.0, 0.0025, 1.10, 1.10, 1.10), 0.0)
        # Huge stop distance -> size below the 100 EUR minimum -> skip.
        self.assertEqual(position_size_eur(5000.0, 0.0025, 1.10, 1.10, 0.10), 0.0)


class TestShortPnL(unittest.TestCase):
    def _short_trade(self, exit_price_level: float):
        """Short entered at row 51, closed by a long signal at row 55.

        The price moves to ``exit_price_level`` from row 52 on.
        Returns the trades DataFrame.
        """
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("short_signal")] = True
        df.iloc[55, df.columns.get_loc("long_signal")] = True
        for i in range(52, 60):
            df.iloc[i, df.columns.get_loc("Open")] = exit_price_level
            df.iloc[i, df.columns.get_loc("High")] = exit_price_level
            df.iloc[i, df.columns.get_loc("Low")] = exit_price_level
            df.iloc[i, df.columns.get_loc("Close")] = exit_price_level
            df.iloc[i, df.columns.get_loc("rate")] = exit_price_level
        return run_backtest(df, _config(), 5000.0)["trades"]

    def test_short_wins_when_price_falls(self):
        """(d) Price 1.10 -> 1.08: the short earns money."""
        trades = self._short_trade(1.08)
        self.assertEqual(len(trades), 2)  # short, then the reversal long
        trade = trades.iloc[0]
        self.assertEqual(trade["direction"], "short")
        self.assertEqual(trade["exit_reason"], "signal")
        # Entry 1.0999, exit 1.0801, size 1510 EUR:
        # pnl_usd = (1.0999 - 1.0801) * 1510 = 29.898; / 1.08 = 27.68 EUR.
        self.assertAlmostEqual(trade["entry_price"], 1.0999)
        self.assertAlmostEqual(trade["exit_price"], 1.0801)
        self.assertAlmostEqual(trade["pnl_eur"], 29.898 / 1.08, places=2)
        self.assertGreater(trade["pnl_eur"], 0.0)

    def test_short_loses_when_price_rises(self):
        """(d) Price 1.10 -> 1.105: the short loses money (below the stop)."""
        trades = self._short_trade(1.105)
        trade = trades.iloc[0]
        self.assertEqual(trade["direction"], "short")
        # pnl_usd = (1.0999 - 1.1051) * 1510 = -7.852; / 1.105 = -7.11 EUR.
        self.assertAlmostEqual(trade["pnl_eur"], -7.852 / 1.105, places=2)
        self.assertLess(trade["pnl_eur"], 0.0)

    def test_long_wins_when_price_rises(self):
        """Mirror check: a long earns when the price rises."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("long_signal")] = True
        df.iloc[55, df.columns.get_loc("short_signal")] = True
        for i in range(52, 60):
            df.iloc[i, df.columns.get_loc("Open")] = 1.12
            df.iloc[i, df.columns.get_loc("High")] = 1.12
            df.iloc[i, df.columns.get_loc("Low")] = 1.12
            df.iloc[i, df.columns.get_loc("Close")] = 1.12
            df.iloc[i, df.columns.get_loc("rate")] = 1.12
        trades = run_backtest(df, _config(), 5000.0)["trades"]
        trade = trades.iloc[0]
        self.assertEqual(trade["direction"], "long")
        # Entry 1.1001, exit 1.1199, size 1510 EUR:
        # pnl_usd = (1.1199 - 1.1001) * 1510 = 29.898; / 1.12 = 26.69 EUR.
        self.assertAlmostEqual(trade["pnl_eur"], 29.898 / 1.12, places=2)
        self.assertGreater(trade["pnl_eur"], 0.0)


class TestReversal(unittest.TestCase):
    def test_reversal_closes_and_reopens_at_same_open(self):
        """A short signal while long closes the long and opens a short
        at the same next open."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("long_signal")] = True
        df.iloc[55, df.columns.get_loc("short_signal")] = True
        trades = run_backtest(df, _config(), 5000.0)["trades"]
        self.assertEqual(len(trades), 2)
        self.assertEqual(trades.iloc[0]["direction"], "long")
        self.assertEqual(trades.iloc[0]["exit_reason"], "signal")
        self.assertEqual(trades.iloc[1]["direction"], "short")
        self.assertEqual(trades.iloc[0]["exit_date"],
                         trades.iloc[1]["entry_date"])
        self.assertEqual(trades.iloc[1]["entry_date"], df.index[56])


class TestGapThroughStop(unittest.TestCase):
    def test_gap_through_stop_long(self):
        """(e) Long, open gaps below the stop -> exit at the open, worse
        than the stop price."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("long_signal")] = True
        # Entry 1.1001, stop 1.0911. Day 52 gaps below the stop: open 1.085.
        df.iloc[52, df.columns.get_loc("Open")] = 1.085
        df.iloc[52, df.columns.get_loc("High")] = 1.086
        df.iloc[52, df.columns.get_loc("Low")] = 1.084
        df.iloc[52, df.columns.get_loc("Close")] = 1.085
        trades = run_backtest(df, _config(), 5000.0)["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        self.assertAlmostEqual(trade["stop_price"], 1.0911)
        self.assertAlmostEqual(trade["exit_price"], 1.085 - 0.0001)
        self.assertLess(trade["exit_price"], trade["stop_price"])
        self.assertEqual(trade["exit_reason"], "gap_stop")

    def test_gap_through_stop_short(self):
        """(e) Short, open gaps above the stop -> exit at the open, worse
        than the stop price."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("short_signal")] = True
        # Entry 1.0999, stop 1.1089. Day 52 gaps above the stop: open 1.115.
        df.iloc[52, df.columns.get_loc("Open")] = 1.115
        df.iloc[52, df.columns.get_loc("High")] = 1.116
        df.iloc[52, df.columns.get_loc("Low")] = 1.114
        df.iloc[52, df.columns.get_loc("Close")] = 1.115
        trades = run_backtest(df, _config(), 5000.0)["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        self.assertAlmostEqual(trade["stop_price"], 1.1089)
        self.assertAlmostEqual(trade["exit_price"], 1.115 + 0.0001)
        self.assertGreater(trade["exit_price"], trade["stop_price"])
        self.assertEqual(trade["exit_reason"], "gap_stop")


class TestLimitsForShorts(unittest.TestCase):
    def test_drawdown_halt_on_short(self):
        """(f) A short caught by a huge upward gap loses >> 8 % -> halt,
        no further entries."""
        df = _base_df(60, atr=0.0001)
        # ATR 0.0001 -> stop distance 0.00015, loss/unit 0.00025,
        # size = floor(13.75 / 0.00025 / 10) * 10 = 55000 EUR.
        df.iloc[50, df.columns.get_loc("short_signal")] = True
        # Rows 51-52 flat at 1.10 (High 1.10 < stop 1.10005, no stop-out).
        for i in (51, 52):
            df.iloc[i, df.columns.get_loc("High")] = 1.10
            df.iloc[i, df.columns.get_loc("Low")] = 1.10
        # Row 53: price jumps to 1.15 (gap through the stop).
        for col, val in (("Open", 1.15), ("High", 1.15),
                         ("Low", 1.149), ("Close", 1.15), ("rate", 1.15)):
            df.iloc[53, df.columns.get_loc(col)] = val
        # A long signal after the jump must NOT produce a trade (halted).
        df.iloc[54, df.columns.get_loc("long_signal")] = True
        result = run_backtest(df, _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        self.assertEqual(trades.iloc[0]["direction"], "short")
        self.assertEqual(trades.iloc[0]["exit_reason"], "gap_stop")
        kinds = [e["kind"] for e in result["limit_events"]]
        self.assertIn("max_drawdown", kinds)
        # Equity fell by ~48 % (loss ~2400 EUR on 5000 EUR).
        self.assertLess(result["equity"].iloc[-1], 3000.0)

    def test_daily_loss_pause_on_short(self):
        """(f) A short losing ~1.27 % in one day pauses new entries on
        the next day, but a signal from the pause day itself executes
        the day after."""
        df = _base_df(60, atr=0.001)
        # ATR 0.001 -> stop distance 0.0015, loss/unit 0.0016,
        # size = floor(13.75 / 0.0016 / 10) * 10 = 8590 EUR.
        df.iloc[50, df.columns.get_loc("short_signal")] = True
        # Row 51 flat (High 1.1005 < stop 1.1014, no stop-out).
        df.iloc[51, df.columns.get_loc("High")] = 1.1005
        df.iloc[51, df.columns.get_loc("Low")] = 1.0995
        # Row 52: open gaps above the stop (1.108 > 1.1014).
        for col, val in (("Open", 1.108), ("High", 1.108),
                         ("Low", 1.107), ("Close", 1.108), ("rate", 1.108)):
            df.iloc[52, df.columns.get_loc(col)] = val
        # Long signal at the close of the loss day (row 52) -> entry
        # would be row 53, but row 53 is the pause day: dropped.
        df.iloc[52, df.columns.get_loc("long_signal")] = True
        # Long signal at the close of the pause day (row 53) -> entry row 54.
        df.iloc[53, df.columns.get_loc("long_signal")] = True
        result = run_backtest(df, _config(), 5000.0)
        trades = result["trades"]
        kinds = [e["kind"] for e in result["limit_events"]]
        self.assertIn("daily_loss", kinds)
        self.assertEqual(len(trades), 2)
        self.assertEqual(trades.iloc[0]["direction"], "short")
        self.assertEqual(trades.iloc[0]["exit_reason"], "gap_stop")
        # No trade entered on the pause day (row 53); the second trade
        # entered on row 54.
        self.assertEqual(trades.iloc[1]["entry_date"], df.index[54])
        self.assertEqual(trades.iloc[1]["direction"], "long")


class TestCosts(unittest.TestCase):
    def test_total_costs_spread_slippage(self):
        """(g) cost_eur = entry leg / entry rate + exit leg / exit rate."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("short_signal")] = True
        df.iloc[55, df.columns.get_loc("long_signal")] = True
        for i in range(52, 60):
            df.iloc[i, df.columns.get_loc("Open")] = 1.08
            df.iloc[i, df.columns.get_loc("High")] = 1.08
            df.iloc[i, df.columns.get_loc("Low")] = 1.08
            df.iloc[i, df.columns.get_loc("Close")] = 1.08
            df.iloc[i, df.columns.get_loc("rate")] = 1.08
        trades = run_backtest(df, _config(), 5000.0)["trades"]
        # Size 1510 EUR; one leg = 1510 * (0.00005 + 0.00005) = 0.151 USD.
        # cost = 0.151 / 1.10 + 0.151 / 1.08 = 0.2771 EUR.
        self.assertAlmostEqual(trades.iloc[0]["cost_eur"], 0.2771, places=3)
        self.assertAlmostEqual(total_costs_eur(trades),
                               trades["cost_eur"].sum(), places=6)

    def test_total_costs_with_commission(self):
        """(g) Commission is charged per side and converted at the exit rate."""
        df = _base_df(60)
        df.iloc[50, df.columns.get_loc("long_signal")] = True
        df.iloc[55, df.columns.get_loc("short_signal")] = True
        cfg = _config(commission_usd=1.0)
        trades = run_backtest(df, cfg, 5000.0)["trades"]
        # Size 1510 EUR (commission 2 USD barely changes it: budget
        # 13.75 - 2 = 11.75 -> floor(11.75/0.0091/10)*10 = 1290 EUR).
        # legs: 1290 * 0.0001 = 0.129 USD each; commission 2 USD.
        # cost = 0.129/1.10 + (0.129 + 2.0)/1.10 = 2.0527 EUR.
        self.assertAlmostEqual(trades.iloc[0]["size_eur"], 1290.0)
        self.assertAlmostEqual(trades.iloc[0]["cost_eur"], 2.0527, places=3)


class TestSplit(unittest.TestCase):
    def test_chronological_split(self):
        """Split is chronological: 70/30 by row count."""
        df = _base_df(100)
        train, test = chronological_split(df, 0.7)
        self.assertEqual(len(train), 70)
        self.assertEqual(len(test), 30)
        self.assertLess(train.index.max(), test.index.min())


class TestCrossCheckPhase2(unittest.TestCase):
    def test_long_only_reproduces_phase2(self):
        """(h) CROSS-CHECK: long-only mode on XAU/USD with the Phase 2
        configuration must reproduce the Phase 2 results exactly
        (train 5 534.39 EUR, test 6 097.18 EUR, 114/44 trades,
        commit e5ce03fa). If it does not, THIS engine is wrong."""
        prices = load_prices(os.path.join(HERE, "data", "xauusd_daily.csv"))
        fx = load_fx(os.path.join(HERE, "data", "eurusd_daily.csv"))
        prices = prices[prices.index >= pd.Timestamp("1970-01-01")]
        prices = add_indicators(prices, sma_fast=20, sma_slow=50, atr_window=14)
        prices = generate_signals(prices)
        prices = prices.rename(columns={
            "entry_signal": "long_signal",
            "exit_signal": "short_signal",
        })
        merged, _stats = merge_prices_fx_asof(prices, fx, max_age_days=10)
        merged["rate"] = merged["eurusd"]

        cfg = {
            "risk_per_trade_pct": 0.25,
            "stop_atr_mult": 1.5,
            "spread_usd": 0.35,
            "slippage_usd": 0.10,
            "commission_usd": 0.0,
            "min_position_eur": 0.01,
            "position_step_eur": 0.01,
            "max_drawdown_pct": 8.0,
            "daily_loss_limit_pct": 1.0,
        }
        boundary_idx = int(len(merged) * 0.7)
        result = run_backtest(merged, cfg, 5000.0,
                              boundary_idx=boundary_idx, long_only=True)
        train, test = split_segments(result, boundary_idx)
        train_m = compute_metrics(train["equity"], train["trades"],
                                  train["initial_equity_eur"])
        test_m = compute_metrics(test["equity"], test["trades"],
                                 test["initial_equity_eur"])
        # No short trades may exist in long-only mode.
        self.assertTrue((result["trades"]["direction"] == "long").all())
        self.assertAlmostEqual(train_m["final_equity_eur"], 5534.39, places=2)
        self.assertAlmostEqual(test_m["final_equity_eur"], 6097.18, places=2)
        self.assertEqual(train_m["n_trades"], 114)
        self.assertEqual(test_m["n_trades"], 44)


if __name__ == "__main__":
    unittest.main()
