#!/usr/bin/env python3
"""Unit tests for Phase 3, strategy 3 — EUR/USD Donchian breakout
(Turtle: 20-day entry channel / 10-day exit channel, stop 2x ATR)
(unittest, standard library only).

Run from the project root:
    python3 -m unittest discover -s tests -v

Mandatory coverage:
  (a) Donchian math: entry channel = extremes of the PREVIOUS 20
      days, exit channel = extremes of the PREVIOUS 10 days (the
      channel at day t excludes day t itself — otherwise a breakout
      would be impossible); NaN before row 20 (entry) / row 10 (exit).
  (b) signals: close above the 20-day high -> long, below the 20-day
      low -> short, inside the channel -> none, NaN channels (first
      19 rows) -> none.
  (c) target exit on the 10-day channel (long and short), executed at
      the next open, reason 'target', no reversal; reversal on the
      opposite 20-day signal; the opposite signal takes precedence
      over the target exit when both fire on the same day; a signal
      in the same direction as an open position is ignored.
  (d) no lookahead (a signal of day t does not change when the price
      of day t+1 changes; changing day t's own High/Low does not
      change day t's signal, because the channel excludes day t).
  (e) stop-loss 2x ATR for long and short (normal stop and gap
      through the stop).
  (f) sizing: planned loss at a normal stop hit equals the risk
      (0.25 %) with a 2x ATR stop, for long and short.
  (g) the swap variant has the same trades as the no-swap variant
      (same count/dates/directions; sizes may differ only through the
      sizing feedback on equity).
  (h) walk-forward slicing adds up: fold returns compound to the
      aggregated OOS return and fold trade P&L / swap / trade counts
      sum to the aggregated OOS values (synthetic check + the real
      Donchian run, whose headline numbers are locked in).
  (i) REGRESSION: the SMA strategy (strategy 1) still reproduces
      exactly — reference 5 243.89 / 5 290.61 EUR and swap variant
      5 223.60 / 5 294.28 EUR (101/53 trades each).
  (j) REGRESSION: the mean-reversion strategy (strategy 2) still
      reproduces exactly — reference 4 744.96 / 4 839.20 EUR and swap
      variant 4 741.32 / 4 826.05 EUR (270/140 trades each).
  (k) REGRESSION: the Phase 2 gold backtest still reproduces exactly
      — train 5 534.39 EUR, test 6 097.18 EUR (114/44 trades).
"""

from __future__ import annotations

import datetime
import json
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest_eurusd import run_backtest
from indicators import add_indicators
from strategy_donchian import add_donchian, generate_signals_donchian
from strategy_eurusd import (
    compute_stop_long,
    compute_stop_short,
    position_size_eur,
)
from swap import SwapProvider

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _config(**overrides):
    cfg = {
        "risk_per_trade_pct": 0.25,
        "stop_atr_mult": 2.0,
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


def _frame(rows):
    """Build a DatetimeIndex OHLC frame from (open, high, low, close) tuples."""
    base = datetime.date(2020, 1, 1)
    dates = [base + datetime.timedelta(days=i) for i in range(len(rows))]
    df = pd.DataFrame(
        rows, columns=["Open", "High", "Low", "Close"],
        index=pd.to_datetime(dates),
    )
    return df


def _flat_frame(n=40, close=1.1000):
    return _frame([(close, close + 0.001, close - 0.001, close)] * n)


def _donchian_frame(df):
    """Add indicators, Donchian channels and signals + rate."""
    out = add_indicators(df, sma_fast=20, sma_slow=50, atr_window=14)
    out = add_donchian(out, entry_window=20, exit_window=10)
    out = generate_signals_donchian(out)
    out["rate"] = out["Close"]
    return out


def _long_path():
    """Synthetic path: flat, deep lows early, then a long breakout,
    then a 10-day-low break (target exit, no 20-day reversal)."""
    rows = [(1.1000, 1.1010, 1.0950, 1.1000)] * 10  # deep lows
    rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15  # shallow lows
    rows.append((1.1000, 1.1020, 1.1000, 1.1020))  # row 25: long signal
    rows.append((1.1020, 1.1030, 1.1010, 1.1020))  # row 26: entry day
    rows.append((1.1020, 1.1020, 1.0985, 1.0985))  # row 27: target exit day
    rows.append((1.0985, 1.0995, 1.0980, 1.0990))  # row 28: exit executes
    rows += [(1.0990, 1.1000, 1.0980, 1.0990)] * 12
    return _donchian_frame(_frame(rows))


def _short_path():
    """Mirror image of _long_path: a short breakout, then a 10-day-high
    break (target exit, no 20-day reversal)."""
    rows = [(1.1000, 1.1050, 1.0990, 1.1000)] * 10  # deep highs
    rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15  # shallow highs
    rows.append((1.1000, 1.1000, 1.0980, 1.0980))  # row 25: short signal
    rows.append((1.0980, 1.0990, 1.0970, 1.0980))  # row 26: entry day
    rows.append((1.0980, 1.1020, 1.0980, 1.1015))  # row 27: target exit day
    rows.append((1.1015, 1.1025, 1.1010, 1.1020))  # row 28: exit executes
    rows += [(1.1020, 1.1030, 1.1010, 1.1020)] * 12
    return _donchian_frame(_frame(rows))


def _reversal_path():
    """Long breakout, price rises and stays high for 20 days (the deep
    pre-entry lows roll out of the 20-day window), then a drop breaks
    the 20-day low AND the 10-day low on the same day: the opposite
    signal must win (reversal, reason 'signal')."""
    rows = [(1.1000, 1.1010, 1.0950, 1.1000)] * 10
    rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15
    rows.append((1.1000, 1.1020, 1.1000, 1.1020))  # row 25: long signal
    rows.append((1.1020, 1.1030, 1.1010, 1.1020))  # row 26: entry day
    rows += [(1.1100, 1.1110, 1.1090, 1.1100)] * 20  # rows 27-46: plateau
    rows.append((1.1100, 1.1100, 1.1080, 1.1080))  # row 47: reversal day
    rows.append((1.1080, 1.1090, 1.1070, 1.1080))  # row 48: short entry
    rows += [(1.1080, 1.1090, 1.1070, 1.1080)] * 12
    return _donchian_frame(_frame(rows))


class TestDonchianMath(unittest.TestCase):
    def test_channels_match_prior_window_extremes(self):
        """(a) Entry channel = extremes of the previous 20 days,
        exit channel = extremes of the previous 10 days."""
        closes = [1.1000 + 0.001 * ((i * 7) % 11 - 5) for i in range(40)]
        df = _frame([(c, c + 0.001, c - 0.001, c) for c in closes])
        out = add_donchian(df, entry_window=20, exit_window=10)
        pd.testing.assert_series_equal(
            out["donch_upper_entry"],
            df["High"].rolling(20).max().shift(1), check_names=False,
        )
        pd.testing.assert_series_equal(
            out["donch_lower_entry"],
            df["Low"].rolling(20).min().shift(1), check_names=False,
        )
        pd.testing.assert_series_equal(
            out["donch_upper_exit"],
            df["High"].rolling(10).max().shift(1), check_names=False,
        )
        pd.testing.assert_series_equal(
            out["donch_lower_exit"],
            df["Low"].rolling(10).min().shift(1), check_names=False,
        )

    def test_channel_excludes_today(self):
        """(a) A spike in today's High is NOT in today's channel — it
        only enters the channel tomorrow. Otherwise a breakout
        through today's own High would be impossible."""
        rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
        rows.append((1.1000, 1.1050, 1.0990, 1.1000))  # row 25: High spike
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 5
        out = add_donchian(_frame(rows), entry_window=20, exit_window=10)
        self.assertAlmostEqual(out["donch_upper_entry"].iloc[25], 1.1010)
        self.assertAlmostEqual(out["donch_upper_entry"].iloc[26], 1.1050)
        self.assertAlmostEqual(out["donch_upper_exit"].iloc[25], 1.1010)
        self.assertAlmostEqual(out["donch_upper_exit"].iloc[26], 1.1050)

    def test_nan_before_window(self):
        """(a) Entry channel NaN for the first 20 rows (first valid at
        row 20), exit channel NaN for the first 10 rows."""
        out = add_donchian(_flat_frame(40), entry_window=20, exit_window=10)
        for col in ("donch_upper_entry", "donch_lower_entry"):
            self.assertTrue(out[col].iloc[:20].isna().all())
            self.assertFalse(pd.isna(out[col].iloc[20]))
        for col in ("donch_upper_exit", "donch_lower_exit"):
            self.assertTrue(out[col].iloc[:10].isna().all())
            self.assertFalse(pd.isna(out[col].iloc[10]))

    def test_flat_series_channels_equal_extremes(self):
        """(a) On a flat series the channels equal the flat High/Low."""
        out = add_donchian(_flat_frame(30), entry_window=20, exit_window=10)
        row = out.iloc[25]
        self.assertAlmostEqual(row["donch_upper_entry"], 1.1010)
        self.assertAlmostEqual(row["donch_lower_entry"], 1.0990)
        self.assertAlmostEqual(row["donch_upper_exit"], 1.1010)
        self.assertAlmostEqual(row["donch_lower_exit"], 1.0990)

    def test_bad_parameters_rejected(self):
        with self.assertRaises(ValueError):
            add_donchian(_flat_frame(30), entry_window=0)
        with self.assertRaises(ValueError):
            add_donchian(_flat_frame(30), exit_window=0)

    def test_missing_channel_columns_rejected(self):
        with self.assertRaises(ValueError):
            generate_signals_donchian(_flat_frame(30))


class TestDonchianSignals(unittest.TestCase):
    def test_long_breakout_signal(self):
        """(b) Close above the 20-day high -> long signal."""
        df = _long_path()
        self.assertTrue(df["long_signal"].iloc[25])
        self.assertFalse(df["short_signal"].iloc[25])
        self.assertFalse(df["long_signal"].iloc[24])
        self.assertFalse(df["short_signal"].iloc[24])

    def test_short_breakout_signal(self):
        """(b) Close below the 20-day low -> short signal."""
        df = _short_path()
        self.assertTrue(df["short_signal"].iloc[25])
        self.assertFalse(df["long_signal"].iloc[25])

    def test_no_signal_inside_channel(self):
        """(b) Close inside the channel -> no entry signal."""
        df = _donchian_frame(_flat_frame(40))
        self.assertFalse(df["long_signal"].any())
        self.assertFalse(df["short_signal"].any())

    def test_no_signal_on_nan_channels(self):
        """(b) NaN channels (first 19 rows) never produce a signal."""
        df = _donchian_frame(_flat_frame(40))
        for col in ("long_signal", "short_signal",
                    "exit_long_signal", "exit_short_signal"):
            self.assertFalse(df[col].iloc[:19].any())

    def test_first_signal_only_after_20_rows(self):
        """(b) The first valid entry signal is at row 20 at the
        earliest (after 20 rows of history)."""
        df = _long_path()
        for col in ("long_signal", "short_signal"):
            self.assertFalse(df[col].iloc[:20].any())

    def test_target_exit_signals(self):
        """(c) Target exit: long at close < 10-day low, short at close
        > 10-day high."""
        long_df = _long_path()
        self.assertTrue(long_df["exit_long_signal"].iloc[27])
        self.assertFalse(long_df["exit_short_signal"].iloc[27])
        # Row 25 (breakout day) is NOT a target exit for the long side.
        self.assertFalse(long_df["exit_long_signal"].iloc[25])
        short_df = _short_path()
        self.assertTrue(short_df["exit_short_signal"].iloc[27])
        self.assertFalse(short_df["exit_long_signal"].iloc[27])
        self.assertFalse(short_df["exit_short_signal"].iloc[25])

    def test_entry_and_same_direction_exit_never_coincide(self):
        """(b/c) A long entry and a long target exit cannot coincide
        on one day (and the same for short) — on the real EUR/USD
        series as well as on synthetic paths."""
        for df in (_long_path(), _short_path()):
            self.assertFalse((df["long_signal"] & df["exit_long_signal"]).any())
            self.assertFalse((df["short_signal"] & df["exit_short_signal"]).any())
        from data_loader import load_prices
        real = load_prices(os.path.join(HERE, "data", "eurusd_daily.csv"))
        real = real[real.index >= pd.Timestamp("1999-01-04")]
        real = add_indicators(real, sma_fast=20, sma_slow=50, atr_window=14)
        real = add_donchian(real, entry_window=20, exit_window=10)
        real = generate_signals_donchian(real)
        self.assertFalse((real["long_signal"] & real["exit_long_signal"]).any())
        self.assertFalse((real["short_signal"] & real["exit_short_signal"]).any())


class TestNoLookahead(unittest.TestCase):
    def test_signal_day_t_unchanged_by_day_t_plus_1(self):
        """(d) Signals up to day t do not change when the price of
        day t+1 changes."""
        rows = [(1.1000, 1.1010, 1.0950, 1.1000)] * 10
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15
        rows.append((1.1000, 1.1020, 1.1000, 1.1020))
        rows += [(1.1020, 1.1030, 1.1010, 1.1020)] * 5
        base = _donchian_frame(_frame(rows))
        changed = [list(r) for r in rows]
        changed[-1] = (1.2000, 1.2010, 1.1990, 1.2000)  # last day jumps
        other = _donchian_frame(_frame(changed))
        for col in ("long_signal", "short_signal",
                    "exit_long_signal", "exit_short_signal"):
            pd.testing.assert_series_equal(
                base[col].iloc[:-1], other[col].iloc[:-1], check_names=False
            )

    def test_signal_day_t_unchanged_by_day_t_high_low(self):
        """(d) Changing day t's OWN High/Low does not change day t's
        signal: the channel at day t is built from days before t."""
        rows = [(1.1000, 1.1010, 1.0950, 1.1000)] * 10
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15
        rows.append((1.1000, 1.1020, 1.1000, 1.1020))  # row 25: breakout
        rows += [(1.1020, 1.1030, 1.1010, 1.1020)] * 5
        base = _donchian_frame(_frame(rows))
        changed = [list(r) for r in rows]
        changed[25] = (1.1000, 1.1050, 1.0900, 1.1020)  # wilder High/Low
        other = _donchian_frame(_frame(changed))
        for col in ("long_signal", "short_signal",
                    "exit_long_signal", "exit_short_signal"):
            pd.testing.assert_series_equal(
                base[col].iloc[:26], other[col].iloc[:26], check_names=False
            )


class TestTargetExitAndReversal(unittest.TestCase):
    def test_long_exits_at_target_without_reversal(self):
        """(c) Long entered on the breakout exits on the 10-day-low
        break at the next open, reason 'target', no new position."""
        result = run_backtest(_long_path(), _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        self.assertEqual(trade["direction"], "long")
        self.assertEqual(trade["exit_reason"], "target")
        self.assertEqual(str(trade["entry_date"])[:10], "2020-01-27")
        self.assertEqual(str(trade["exit_date"])[:10], "2020-01-29")
        # The target exit is below the entry here: a 10-day-low break
        # after a breakout is a loss, not a win.
        self.assertLess(trade["pnl_eur"], 0.0)

    def test_short_exits_at_target_without_reversal(self):
        """(c) Short entered on the breakout exits on the 10-day-high
        break at the next open, reason 'target', no new position."""
        result = run_backtest(_short_path(), _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        self.assertEqual(trade["direction"], "short")
        self.assertEqual(trade["exit_reason"], "target")
        self.assertEqual(str(trade["entry_date"])[:10], "2020-01-27")
        self.assertEqual(str(trade["exit_date"])[:10], "2020-01-29")
        self.assertLess(trade["pnl_eur"], 0.0)

    def test_opposite_signal_reverses_instead_of_target(self):
        """(c) When the close breaks the OPPOSITE 20-day extreme AND
        the 10-day exit level on the same day, the opposite signal
        wins: exit reason 'signal' and a reversed position opens at
        the same open."""
        frame = _reversal_path()
        self.assertTrue(frame["short_signal"].iloc[47])
        self.assertTrue(frame["exit_long_signal"].iloc[47])
        result = run_backtest(frame, _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 2)
        first, second = trades.iloc[0], trades.iloc[1]
        self.assertEqual(first["direction"], "long")
        self.assertEqual(first["exit_reason"], "signal")
        self.assertEqual(str(first["exit_date"])[:10], "2020-02-18")
        self.assertEqual(second["direction"], "short")
        self.assertEqual(str(second["entry_date"])[:10], "2020-02-18")
        self.assertEqual(second["exit_reason"], "end_of_data")

    def test_same_direction_signal_is_ignored(self):
        """(c) A long signal while a long position is open (row 27 of
        the reversal path: the plateau close breaks the 20-day high)
        opens no second position — exactly 2 trades in total."""
        result = run_backtest(_reversal_path(), _config(), 5000.0)
        self.assertEqual(len(result["trades"]), 2)


class TestStopLoss(unittest.TestCase):
    def test_stop_levels_long_and_short(self):
        """(e) Stop = entry -/+ 2.0 x ATR (the Donchian stop, not the
        1.5x stop of strategies 1-2)."""
        self.assertAlmostEqual(compute_stop_long(1.1000, 0.0020, 2.0), 1.0960)
        self.assertAlmostEqual(compute_stop_short(1.1000, 0.0020, 2.0), 1.1040)

    def test_normal_stop_exit_long(self):
        """(e) A low through the stop exits at the stop (minus costs)."""
        rows = [(1.1000, 1.1010, 1.0950, 1.1000)] * 10
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15
        rows.append((1.1000, 1.1020, 1.1000, 1.1020))  # row 25: long signal
        rows.append((1.1020, 1.1030, 1.0940, 1.1000))  # row 26: low thru stop
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 12
        frame = _donchian_frame(_frame(rows))
        result = run_backtest(frame, _config(), 5000.0)
        first = result["trades"].iloc[0]
        self.assertEqual(first["exit_reason"], "stop")
        atr_sig = float(frame["atr"].iloc[25])
        entry_price = 1.1020 + 0.00005 + 0.00005
        expected_stop = entry_price - 2.0 * atr_sig
        self.assertAlmostEqual(first["stop_price"], expected_stop, places=9)
        self.assertAlmostEqual(
            first["exit_price"], expected_stop - 0.00005 - 0.00005, places=9
        )
        self.assertLess(first["pnl_eur"], 0.0)
        self.assertGreaterEqual(first["pnl_eur"], -13.0)  # ~planned risk

    def test_gap_through_stop_executes_at_open_long(self):
        """(e) A gap through the stop exits at the (worse) open price."""
        rows = [(1.1000, 1.1010, 1.0950, 1.1000)] * 10
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15
        rows.append((1.1000, 1.1020, 1.1000, 1.1020))  # row 25: long signal
        rows.append((1.1020, 1.1030, 1.1010, 1.1020))  # row 26: entry day
        rows.append((1.0900, 1.0910, 1.0890, 1.0900))  # row 27: gap below stop
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 12
        result = run_backtest(_donchian_frame(_frame(rows)), _config(), 5000.0)
        first = result["trades"].iloc[0]
        self.assertEqual(first["exit_reason"], "gap_stop")
        self.assertAlmostEqual(first["exit_price"], 1.0900 - 0.0001, places=9)
        self.assertLess(first["pnl_eur"], -12.50)  # gap loss > planned risk

    def test_normal_stop_exit_short(self):
        """(e) Short: a high through the stop exits at the stop (plus
        costs)."""
        rows = [(1.1000, 1.1050, 1.0990, 1.1000)] * 10
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15
        rows.append((1.1000, 1.1000, 1.0980, 1.0980))  # row 25: short signal
        rows.append((1.0980, 1.1060, 1.0970, 1.1000))  # row 26: high thru stop
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 12
        frame = _donchian_frame(_frame(rows))
        result = run_backtest(frame, _config(), 5000.0)
        first = result["trades"].iloc[0]
        self.assertEqual(first["exit_reason"], "stop")
        atr_sig = float(frame["atr"].iloc[25])
        entry_price = 1.0980 - 0.00005 - 0.00005
        expected_stop = entry_price + 2.0 * atr_sig
        self.assertAlmostEqual(first["stop_price"], expected_stop, places=9)
        self.assertAlmostEqual(
            first["exit_price"], expected_stop + 0.00005 + 0.00005, places=9
        )
        self.assertLess(first["pnl_eur"], 0.0)

    def test_gap_through_stop_executes_at_open_short(self):
        """(e) Short: a gap through the stop exits at the (worse) open."""
        rows = [(1.1000, 1.1050, 1.0990, 1.1000)] * 10
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 15
        rows.append((1.1000, 1.1000, 1.0980, 1.0980))  # row 25: short signal
        rows.append((1.0980, 1.0990, 1.0970, 1.0980))  # row 26: entry day
        rows.append((1.1100, 1.1110, 1.1090, 1.1100))  # row 27: gap above stop
        rows += [(1.1000, 1.1010, 1.0990, 1.1000)] * 12
        result = run_backtest(_donchian_frame(_frame(rows)), _config(), 5000.0)
        first = result["trades"].iloc[0]
        self.assertEqual(first["exit_reason"], "gap_stop")
        self.assertAlmostEqual(first["exit_price"], 1.1100 + 0.0001, places=9)
        self.assertLess(first["pnl_eur"], -12.50)  # gap loss > planned risk


class TestSizing(unittest.TestCase):
    def test_planned_loss_equals_risk_long_2x_atr(self):
        """(f) Long with a 2x ATR stop (ATR 0.01 -> stop distance
        0.02): planned loss at a normal stop hit = risk 0.25 %."""
        size = position_size_eur(
            5000.0, 0.0025, 1.10, 1.1000, 1.0800,
            spread=0.0001, slippage=0.00005, commission=0.0,
        )
        self.assertEqual(size, 680.0)
        loss_per_unit = abs(1.1000 - 1.0800) + 0.00005 + 0.00005
        planned_loss_eur = size * loss_per_unit / 1.10
        self.assertLessEqual(planned_loss_eur, 12.50)
        self.assertGreater(planned_loss_eur, 12.00)

    def test_planned_loss_equals_risk_short_2x_atr(self):
        """(f) Short with a 2x ATR stop: same sizing, mirrored stop."""
        size = position_size_eur(
            5000.0, 0.0025, 1.10, 1.1000, 1.1200,
            spread=0.0001, slippage=0.00005, commission=0.0,
        )
        self.assertEqual(size, 680.0)
        loss_per_unit = abs(1.1000 - 1.1200) + 0.00005 + 0.00005
        planned_loss_eur = size * loss_per_unit / 1.10
        self.assertLessEqual(planned_loss_eur, 12.50)
        self.assertGreater(planned_loss_eur, 12.00)

    def test_too_small_position_is_skipped(self):
        """(f) A computed size below the minimum (100 EUR) is 0.0."""
        tiny = position_size_eur(
            10.0, 0.0025, 1.10, 1.1000, 1.0800,
            spread=0.0001, slippage=0.00005, commission=0.0,
        )
        self.assertEqual(tiny, 0.0)


class TestSwapIdentity(unittest.TestCase):
    def test_swap_variant_same_trades(self):
        """(g) The swap variant has the same trades (count, dates,
        directions) as the no-swap variant; only sizes may differ
        slightly through the sizing feedback on equity."""
        frame = _long_path()
        ref = run_backtest(frame, _config(), 5000.0)
        sw = run_backtest(
            frame, _config(), 5000.0,
            swap_provider=SwapProvider.constant(2.0),
        )
        self.assertEqual(len(ref["trades"]), len(sw["trades"]))
        self.assertTrue(
            (ref["trades"]["entry_date"].values
             == sw["trades"]["entry_date"].values).all()
        )
        self.assertTrue(
            (ref["trades"]["exit_date"].values
             == sw["trades"]["exit_date"].values).all()
        )
        self.assertTrue(
            (ref["trades"]["direction"].values
             == sw["trades"]["direction"].values).all()
        )
        self.assertEqual(ref["swap_total_eur"], 0.0)
        self.assertNotEqual(sw["swap_total_eur"], 0.0)


class TestWalkForwardSlicing(unittest.TestCase):
    def test_slicing_sums_on_synthetic_run(self):
        """(h) On a synthetic run the folds add up: fold returns
        compound to the aggregated return, fold P&L / swap / counts
        sum to the aggregated values."""
        from run_phase3_donchian import (
            slice_window,
            verify_reconciliation,
        )

        dates = pd.to_datetime([
            "2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04",
            "2020-01-05", "2020-01-06", "2020-01-07", "2020-01-08",
            "2020-01-09", "2020-01-10",
        ])
        equity = pd.Series(
            [5000.0, 5010.0, 4990.0, 5030.0, 5020.0,
             5050.0, 5040.0, 5060.0, 5055.0, 5080.0],
            index=dates, name="equity_eur", dtype=float,
        )
        trades = pd.DataFrame({
            "entry_date": pd.to_datetime(["2020-01-02", "2020-01-05",
                                          "2020-01-08"]),
            "exit_date": pd.to_datetime(["2020-01-04", "2020-01-07",
                                         "2020-01-10"]),
            "pnl_eur": [20.0, -10.0, 15.0],
            "cost_eur": [1.0, 1.0, 1.0],
            "holding_days": [2, 2, 2],
        })
        legs = [
            {"date": pd.Timestamp("2020-01-03"), "swap_eur": 2.0},
            {"date": pd.Timestamp("2020-01-06"), "swap_eur": -1.0},
            {"date": pd.Timestamp("2020-01-09"), "swap_eur": 3.0},
        ]
        fold_a = slice_window(
            equity, trades, legs, "2020-01-02", "2020-01-05", 5000.0
        )
        fold_b = slice_window(
            equity, trades, legs, "2020-01-06", "2020-01-10", 5000.0
        )
        agg = slice_window(
            equity, trades, legs, "2020-01-02", "2020-01-10", 5000.0
        )
        # Attribution: initial equity is the close before the window.
        self.assertAlmostEqual(fold_a["initial_equity_eur"], 5000.0)
        self.assertAlmostEqual(fold_a["metrics"]["final_equity_eur"], 5020.0)
        self.assertAlmostEqual(fold_b["initial_equity_eur"], 5020.0)
        self.assertAlmostEqual(fold_b["metrics"]["final_equity_eur"], 5080.0)
        self.assertAlmostEqual(agg["initial_equity_eur"], 5000.0)
        # Trades by ENTRY date: fold A has the first two, fold B the third.
        self.assertEqual(fold_a["metrics"]["n_trades"], 2)
        self.assertEqual(fold_b["metrics"]["n_trades"], 1)
        self.assertAlmostEqual(fold_a["trade_pnl_eur"], 10.0)
        self.assertAlmostEqual(fold_b["trade_pnl_eur"], 15.0)
        self.assertAlmostEqual(fold_a["swap_total_eur"], 2.0)
        self.assertAlmostEqual(fold_b["swap_total_eur"], 2.0)
        rec = verify_reconciliation([fold_a, fold_b], agg)
        self.assertAlmostEqual(rec["return_diff_pp"], 0.0, places=9)
        self.assertAlmostEqual(rec["trade_pnl_diff_eur"], 0.0, places=9)
        self.assertAlmostEqual(rec["swap_diff_eur"], 0.0, places=9)
        self.assertEqual(rec["n_trades_diff"], 0)

    def test_real_run_reconciliation_and_headline_numbers(self):
        """(h) The real Donchian run: folds add up exactly, and the
        headline walk-forward numbers are the ones in the report
        (aggregated OOS no-swap 5 152.96 EUR, swap 5 175.33 EUR)."""
        from run_phase3_donchian import (
            evaluate_criteria,
            load_config,
            run_pipeline,
        )
        from run_phase3_eurusd_swap import _trade_identity

        cfg = load_config(
            os.path.join(HERE, "config_phase3_donchian.json")
        )
        _info, _rt, _re, _b, ref_result, ref_wf = run_pipeline(
            cfg, swap_provider=None
        )
        rec = ref_wf["reconciliation"]
        self.assertAlmostEqual(rec["return_diff_pp"], 0.0, places=6)
        self.assertAlmostEqual(rec["trade_pnl_diff_eur"], 0.0, places=6)
        self.assertAlmostEqual(rec["swap_diff_eur"], 0.0, places=6)
        self.assertEqual(rec["n_trades_diff"], 0)
        agg = ref_wf["aggregated"]["metrics"]
        self.assertAlmostEqual(agg["final_equity_eur"], 5152.96, places=2)
        self.assertAlmostEqual(agg["total_return_pct"], 0.50, places=2)
        self.assertAlmostEqual(agg["sharpe"], 0.03, places=2)
        self.assertAlmostEqual(agg["profit_factor"], 1.02, places=2)
        self.assertEqual(agg["n_trades"], 176)
        fold_returns = [
            f["metrics"]["total_return_pct"] for f in ref_wf["folds"]
        ]
        for actual, expected in zip(
            fold_returns, (3.70, -0.66, -0.48, -1.98)
        ):
            self.assertAlmostEqual(actual, expected, places=2)
        self.assertEqual(
            sum(1 for r in fold_returns if r > 0), 1
        )
        # Pre-registered criteria: NONE of the three is met.
        for wf in (ref_wf,):
            criteria = evaluate_criteria(wf["aggregated"], wf["folds"])
            self.assertEqual(len(criteria), 3)
            self.assertTrue(all(not item["passed"] for item in criteria))

        # Swap variant: same trades, aggregated OOS 5 175.33 EUR.
        swap_cfg = json.load(
            open(os.path.join(HERE, "config_phase3_donchian.json"),
                 encoding="utf-8")
        )
        provider = SwapProvider.from_files(
            os.path.join(HERE, swap_cfg["swap"]["eur_rate_file"]),
            os.path.join(HERE, swap_cfg["swap"]["usd_rate_file"]),
        )
        _i, _st, _se, _b2, sw_result, sw_wf = run_pipeline(
            cfg, swap_provider=provider
        )
        identity = _trade_identity(ref_result, sw_result)
        self.assertTrue(identity["same_dates"])
        self.assertTrue(identity["same_directions"])
        self.assertEqual(identity["n_trades"], 236)
        sw_agg = sw_wf["aggregated"]["metrics"]
        self.assertAlmostEqual(sw_agg["final_equity_eur"], 5175.33, places=2)
        self.assertAlmostEqual(sw_agg["sharpe"], 0.03, places=2)
        self.assertAlmostEqual(sw_agg["profit_factor"], 1.02, places=2)
        criteria = evaluate_criteria(sw_wf["aggregated"], sw_wf["folds"])
        self.assertTrue(all(not item["passed"] for item in criteria))
        rec_sw = sw_wf["reconciliation"]
        self.assertAlmostEqual(rec_sw["return_diff_pp"], 0.0, places=6)
        self.assertAlmostEqual(rec_sw["trade_pnl_diff_eur"], 0.0, places=6)
        self.assertEqual(rec_sw["n_trades_diff"], 0)

    def test_70_30_split_numbers(self):
        """(h) The 70/30 split from the same continuous run (reference
        numbers for the comparison with strategies 1-2)."""
        from run_phase3_donchian import load_config, run_pipeline

        cfg = load_config(
            os.path.join(HERE, "config_phase3_donchian.json")
        )
        _info, ref_train, ref_test, _b, _r, _wf = run_pipeline(
            cfg, swap_provider=None
        )
        self.assertAlmostEqual(
            ref_train["metrics"]["final_equity_eur"], 5271.67, places=2
        )
        self.assertAlmostEqual(
            ref_test["metrics"]["final_equity_eur"], 5152.96, places=2
        )
        self.assertEqual(ref_train["metrics"]["n_trades"], 157)
        self.assertEqual(ref_test["metrics"]["n_trades"], 79)


class TestSmaRegression(unittest.TestCase):
    def test_sma_strategy_still_reproduces(self):
        """(i) REGRESSION: the SMA strategy (strategy 1) still
        reproduces exactly — reference 5 243.89 / 5 290.61 EUR and
        swap variant 5 223.60 / 5 294.28 EUR (101/53 trades each)."""
        from run_phase3_eurusd import load_config, run_pipeline
        from swap import SwapProvider as SP

        cfg = load_config(os.path.join(HERE, "config_phase3_eurusd.json"))
        _info, ref_train, ref_test, _b, _r = run_pipeline(cfg)
        self.assertAlmostEqual(
            ref_train["metrics"]["final_equity_eur"], 5243.89, places=2
        )
        self.assertAlmostEqual(
            ref_test["metrics"]["final_equity_eur"], 5290.61, places=2
        )
        self.assertEqual(ref_train["metrics"]["n_trades"], 101)
        self.assertEqual(ref_test["metrics"]["n_trades"], 53)

        swap_cfg = json.load(
            open(os.path.join(HERE, "config_phase3_eurusd_swap.json"),
                 encoding="utf-8")
        )
        provider = SP.from_files(
            os.path.join(HERE, swap_cfg["swap"]["eur_rate_file"]),
            os.path.join(HERE, swap_cfg["swap"]["usd_rate_file"]),
        )
        _i, sw_train, sw_test, _b2, _r2 = run_pipeline(cfg, swap_provider=provider)
        self.assertAlmostEqual(
            sw_train["metrics"]["final_equity_eur"], 5223.60, places=2
        )
        self.assertAlmostEqual(
            sw_test["metrics"]["final_equity_eur"], 5294.28, places=2
        )
        self.assertEqual(sw_train["metrics"]["n_trades"], 101)
        self.assertEqual(sw_test["metrics"]["n_trades"], 53)


class TestMeanReversionRegression(unittest.TestCase):
    def test_meanreversion_strategy_still_reproduces(self):
        """(j) REGRESSION: the mean-reversion strategy (strategy 2)
        still reproduces exactly — reference 4 744.96 / 4 839.20 EUR
        and swap variant 4 741.32 / 4 826.05 EUR (270/140 trades)."""
        from run_phase3_meanreversion import load_config, run_pipeline
        from swap import SwapProvider as SP

        cfg = load_config(
            os.path.join(HERE, "config_phase3_meanreversion.json")
        )
        _info, ref_train, ref_test, _b, _r, _adx = run_pipeline(cfg)
        self.assertAlmostEqual(
            ref_train["metrics"]["final_equity_eur"], 4744.96, places=2
        )
        self.assertAlmostEqual(
            ref_test["metrics"]["final_equity_eur"], 4839.20, places=2
        )
        self.assertEqual(ref_train["metrics"]["n_trades"], 270)
        self.assertEqual(ref_test["metrics"]["n_trades"], 140)

        swap_cfg = json.load(
            open(os.path.join(HERE, "config_phase3_meanreversion.json"),
                 encoding="utf-8")
        )
        provider = SP.from_files(
            os.path.join(HERE, swap_cfg["swap"]["eur_rate_file"]),
            os.path.join(HERE, swap_cfg["swap"]["usd_rate_file"]),
        )
        _i, sw_train, sw_test, _b2, _r2, _a2 = run_pipeline(
            cfg, swap_provider=provider
        )
        self.assertAlmostEqual(
            sw_train["metrics"]["final_equity_eur"], 4741.32, places=2
        )
        self.assertAlmostEqual(
            sw_test["metrics"]["final_equity_eur"], 4826.05, places=2
        )
        self.assertEqual(sw_train["metrics"]["n_trades"], 270)
        self.assertEqual(sw_test["metrics"]["n_trades"], 140)


class TestPhase2Regression(unittest.TestCase):
    def test_phase2_gold_still_reproduces(self):
        """(k) REGRESSION: the Phase 2 gold backtest still reproduces
        exactly — train 5 534.39 EUR, test 6 097.18 EUR
        (114/44 trades). The pipeline is replicated here step by
        step from run_phase2.main (no report is generated)."""
        from backtest import (
            run_backtest as run_backtest_p2,
        )
        from backtest import split_segments as split_p2
        from data_loader import load_fx, load_prices, merge_prices_fx_asof
        from metrics import compute_metrics
        from run_phase2 import filter_from_date, load_config as load_p2
        from strategy import generate_signals

        cfg = load_p2(os.path.join(HERE, "config_phase2.json"))
        prices_all = load_prices(
            os.path.join(HERE, cfg["prices_file"])
        )
        fx = load_fx(os.path.join(HERE, cfg["fx_file"]))
        prices_full = filter_from_date(
            prices_all, str(cfg["data_start_date"])
        )
        prices_full = add_indicators(
            prices_full,
            sma_fast=int(cfg["sma_fast"]),
            sma_slow=int(cfg["sma_slow"]),
            atr_window=int(cfg["atr_window"]),
        )
        prices_full = generate_signals(
            prices_full, fast_col="sma_fast", slow_col="sma_slow"
        )
        data, _stats = merge_prices_fx_asof(
            prices_full, fx, max_age_days=int(cfg["max_fx_age_days"])
        )
        n_records = len(data)
        boundary_idx = int(n_records * float(cfg["train_frac"]))
        boundary_idx = max(1, min(boundary_idx, n_records - 1))
        result = run_backtest_p2(
            data, cfg, float(cfg["initial_capital_eur"]),
            boundary_idx=boundary_idx,
        )
        train, test = split_p2(result, boundary_idx)
        train_m = compute_metrics(
            train["equity"], train["trades"], train["initial_equity_eur"],
            risk_free_rate=float(cfg["risk_free_rate"]),
        )
        test_m = compute_metrics(
            test["equity"], test["trades"], test["initial_equity_eur"],
            risk_free_rate=float(cfg["risk_free_rate"]),
        )
        self.assertAlmostEqual(train_m["final_equity_eur"], 5534.39, places=2)
        self.assertAlmostEqual(test_m["final_equity_eur"], 6097.18, places=2)
        self.assertEqual(train_m["n_trades"], 114)
        self.assertEqual(test_m["n_trades"], 44)


if __name__ == "__main__":
    unittest.main()
