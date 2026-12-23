#!/usr/bin/env python3
"""Unit tests for Phase 3, strategy 2 — EUR/USD mean reversion
(Bollinger Bands SMA(20) +/- 2 sigma) (unittest, standard library only).

Run from the project root:
    python3 -m unittest discover -s tests -v

Mandatory coverage:
  (a) Bollinger math: upper = SMA + 2*sigma, lower = SMA - 2*sigma,
      middle = SMA; NaN before the 20th row.
  (b) signals: close below the lower band -> long, above the upper
      band -> short, inside the bands -> none, NaN bands -> none.
  (c) target exit at the middle band (long at close >= SMA20, short
      at close <= SMA20), executed at the next open, reason 'target',
      no reversal.
  (d) no lookahead (a signal of day t does not change when the price
      of day t+1 changes).
  (e) stop-loss 1.5x ATR for long and short (normal stop and gap
      through the stop).
  (f) sizing: planned loss at a normal stop hit equals the risk
      (0.25 %) for long and short.
  (g) the swap variant has the same trades as the no-swap variant
      (same count/dates/directions; sizes may differ only through the
      sizing feedback on equity).
  (h) the ADX diagnostic split sums to the total counts and P&L.
  (i) REGRESSION: the SMA strategy (strategy 1) still reproduces
      exactly after the additive engine extension for the target
      exit — reference 5 243.89 / 5 290.61 EUR and swap variant
      5 223.60 / 5 294.28 EUR (101/53 trades each).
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
from strategy_eurusd import (
    compute_stop_long,
    compute_stop_short,
    position_size_eur,
)
from strategy_meanreversion import (
    add_bollinger,
    adx_diagnostic,
    compute_adx,
    generate_signals_meanreversion,
)
from swap import SwapProvider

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


def _mr_frame(df):
    """Add indicators, Bollinger bands and mean-reversion signals + rate."""
    out = add_indicators(df, sma_fast=20, sma_slow=50, atr_window=14)
    out = add_bollinger(out, window=20, num_std=2.0)
    out = generate_signals_meanreversion(out)
    out["rate"] = out["Close"]
    return out


def _target_path():
    """Synthetic path: flat, then a dip below the lower band, then a
    return to the middle band. One long trade, target exit."""
    rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
    rows.append((1.1000, 1.1000, 1.0850, 1.0850))  # dip day: long signal
    rows.append((1.0850, 1.0910, 1.0840, 1.0900))  # entry day
    rows.append((1.0900, 1.1000, 1.0890, 1.0990))  # close >= mid: target
    rows.extend([(1.1000, 1.1010, 1.0990, 1.1000)] * 12)
    return _mr_frame(_frame(rows))


class TestBollingerMath(unittest.TestCase):
    def test_bands_match_rolling_stats(self):
        """(a) upper = SMA + 2*sigma, lower = SMA - 2*sigma, middle = SMA."""
        closes = [1.1000 + 0.001 * ((i * 7) % 11 - 5) for i in range(40)]
        df = _frame([(c, c + 0.001, c - 0.001, c) for c in closes])
        out = add_bollinger(df, window=20, num_std=2.0)
        expected_mid = df["Close"].rolling(20).mean()
        expected_std = df["Close"].rolling(20).std(ddof=1)
        pd.testing.assert_series_equal(
            out["bb_mid"], expected_mid, check_names=False
        )
        pd.testing.assert_series_equal(
            out["bb_std"], expected_std, check_names=False
        )
        pd.testing.assert_series_equal(
            out["bb_upper"], expected_mid + 2.0 * expected_std,
            check_names=False,
        )
        pd.testing.assert_series_equal(
            out["bb_lower"], expected_mid - 2.0 * expected_std,
            check_names=False,
        )

    def test_nan_before_window(self):
        """(a) NaN bands before the 20th row, defined from row 20 on."""
        df = _flat_frame(40)
        out = add_bollinger(df, window=20, num_std=2.0)
        self.assertTrue(out["bb_mid"].iloc[:19].isna().all())
        self.assertTrue(out["bb_upper"].iloc[:19].isna().all())
        self.assertTrue(out["bb_lower"].iloc[:19].isna().all())
        self.assertFalse(pd.isna(out["bb_mid"].iloc[19]))
        self.assertFalse(pd.isna(out["bb_upper"].iloc[19]))
        self.assertFalse(pd.isna(out["bb_lower"].iloc[19]))

    def test_flat_series_bands_collapse(self):
        """(a) On a flat series sigma is 0 and all bands equal the SMA."""
        out = add_bollinger(_flat_frame(30), window=20, num_std=2.0)
        row = out.iloc[25]
        self.assertAlmostEqual(row["bb_mid"], 1.1000)
        self.assertAlmostEqual(row["bb_std"], 0.0)
        self.assertAlmostEqual(row["bb_upper"], 1.1000)
        self.assertAlmostEqual(row["bb_lower"], 1.1000)

    def test_bad_parameters_rejected(self):
        with self.assertRaises(ValueError):
            add_bollinger(_flat_frame(30), window=1)
        with self.assertRaises(ValueError):
            add_bollinger(_flat_frame(30), num_std=0.0)


class TestMeanReversionSignals(unittest.TestCase):
    def test_entry_signals(self):
        """(b) Close below the lower band -> long, above upper -> short."""
        df = _target_path()
        self.assertTrue(df["long_signal"].iloc[25])
        self.assertFalse(df["short_signal"].iloc[25])
        self.assertFalse(df["long_signal"].iloc[24])
        self.assertFalse(df["short_signal"].iloc[24])

    def test_short_signal_above_upper_band(self):
        """(b) Close above the upper band -> short signal."""
        rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
        rows.append((1.1000, 1.1150, 1.1000, 1.1150))  # spike day
        rows.extend([(1.1000, 1.1010, 1.0990, 1.1000)] * 10)
        df = _mr_frame(_frame(rows))
        self.assertTrue(df["short_signal"].iloc[25])
        self.assertFalse(df["long_signal"].iloc[25])

    def test_no_signal_inside_bands(self):
        """(b) Close inside the bands -> no entry signal."""
        df = _mr_frame(_flat_frame(40))
        self.assertFalse(df["long_signal"].any())
        self.assertFalse(df["short_signal"].any())

    def test_no_signal_on_nan_bands(self):
        """(b) NaN bands (first 19 rows) never produce a signal."""
        df = _mr_frame(_flat_frame(40))
        for col in ("long_signal", "short_signal",
                    "exit_long_signal", "exit_short_signal"):
            self.assertFalse(df[col].iloc[:19].any())

    def test_target_exit_signals(self):
        """(c) Target exit: long at close >= mid, short at close <= mid."""
        df = _target_path()
        # Row 27 (close 1.099) is at/above the middle band.
        self.assertTrue(df["exit_long_signal"].iloc[27])
        self.assertFalse(df["exit_short_signal"].iloc[27])
        # Row 25 (dip day) is below the middle band: no target exit.
        self.assertFalse(df["exit_long_signal"].iloc[25])
        self.assertTrue(df["exit_short_signal"].iloc[25])

    def test_entry_and_target_are_mutually_exclusive(self):
        """(b/c) A day cannot be both an entry and a target exit for
        the same direction (below lower band vs at/above mid)."""
        df = _mr_frame(_flat_frame(40))
        self.assertFalse((df["long_signal"] & df["exit_long_signal"]).any())
        self.assertFalse((df["short_signal"] & df["exit_short_signal"]).any())

    def test_missing_band_columns_rejected(self):
        with self.assertRaises(ValueError):
            generate_signals_meanreversion(_flat_frame(30))


class TestNoLookahead(unittest.TestCase):
    def test_signal_day_t_unchanged_by_day_t_plus_1(self):
        """(d) Signals up to day t do not change when the price of
        day t+1 changes."""
        rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
        rows.append((1.1000, 1.1000, 1.0850, 1.0850))
        rows.extend([(1.1000, 1.1010, 1.0990, 1.1000)] * 5)
        base = _mr_frame(_frame(rows))
        changed = [list(r) for r in rows]
        changed[-1] = (1.2000, 1.2010, 1.1990, 1.2000)  # last day jumps
        other = _mr_frame(_frame(changed))
        for col in ("long_signal", "short_signal",
                    "exit_long_signal", "exit_short_signal"):
            pd.testing.assert_series_equal(
                base[col].iloc[:-1], other[col].iloc[:-1], check_names=False
            )


class TestTargetExitEngine(unittest.TestCase):
    def test_long_exits_at_target_without_reversal(self):
        """(c) Long entered on the dip exits at the middle band at the
        next open, reason 'target', and no new position opens."""
        result = run_backtest(_target_path(), _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        trade = trades.iloc[0]
        self.assertEqual(trade["direction"], "long")
        self.assertEqual(trade["exit_reason"], "target")
        self.assertEqual(str(trade["entry_date"])[:10], "2020-01-27")
        self.assertEqual(str(trade["exit_date"])[:10], "2020-01-29")
        self.assertGreater(trade["pnl_eur"], 0.0)

    def test_short_exits_at_target(self):
        """(c) Short entered on a spike exits at the middle band."""
        rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
        rows.append((1.1000, 1.1150, 1.1000, 1.1150))  # spike: short signal
        rows.append((1.1150, 1.1160, 1.1090, 1.1100))  # entry day
        rows.append((1.1100, 1.1110, 1.1000, 1.1010))  # close <= mid: target
        rows.extend([(1.1000, 1.1010, 1.0990, 1.1000)] * 12)
        result = run_backtest(_mr_frame(_frame(rows)), _config(), 5000.0)
        trades = result["trades"]
        self.assertEqual(len(trades), 1)
        self.assertEqual(trades.iloc[0]["direction"], "short")
        self.assertEqual(trades.iloc[0]["exit_reason"], "target")
        self.assertGreater(trades.iloc[0]["pnl_eur"], 0.0)

    def test_opposite_signal_reverses_instead_of_target(self):
        """(c) A close beyond the OPPOSITE band exits AND reverses
        (target exit does not apply when a reversal signal exists)."""
        rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
        rows.append((1.1000, 1.1000, 1.0850, 1.0850))  # dip: long signal
        rows.append((1.0850, 1.0910, 1.0840, 1.0900))  # entry day (long)
        # Next close jumps ABOVE the upper band: short signal -> reversal.
        rows.append((1.0900, 1.1200, 1.0900, 1.1180))
        rows.extend([(1.1180, 1.1190, 1.1170, 1.1180)] * 12)
        result = run_backtest(_mr_frame(_frame(rows)), _config(), 5000.0)
        trades = result["trades"]
        self.assertGreaterEqual(len(trades), 1)
        self.assertEqual(trades.iloc[0]["direction"], "long")
        self.assertEqual(trades.iloc[0]["exit_reason"], "signal")
        if len(trades) > 1:
            self.assertEqual(trades.iloc[1]["direction"], "short")


class TestStopLoss(unittest.TestCase):
    def test_stop_levels_long_and_short(self):
        """(e) Stop = entry -/+ 1.5 x ATR."""
        self.assertAlmostEqual(compute_stop_long(1.1000, 0.0020, 1.5), 1.0970)
        self.assertAlmostEqual(compute_stop_short(1.1000, 0.0020, 1.5), 1.1030)

    def test_normal_stop_exit(self):
        """(e) A low through the stop exits at the stop (minus costs)."""
        rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
        rows.append((1.1000, 1.1000, 1.0850, 1.0850))  # dip: long signal
        rows.append((1.0850, 1.0910, 1.0750, 1.0900))  # low through stop
        rows.extend([(1.1000, 1.1010, 1.0990, 1.1000)] * 12)
        result = run_backtest(_mr_frame(_frame(rows)), _config(), 5000.0)
        first = result["trades"].iloc[0]
        self.assertEqual(first["exit_reason"], "stop")
        self.assertAlmostEqual(
            first["exit_price"],
            first["stop_price"] - 0.00005 - 0.00005, places=9,
        )
        self.assertLess(first["pnl_eur"], 0.0)
        self.assertGreaterEqual(first["pnl_eur"], -13.0)  # ~planned risk

    def test_gap_through_stop_executes_at_open(self):
        """(e) A gap through the stop exits at the (worse) open price."""
        rows = [(1.1000, 1.1010, 1.0990, 1.1000)] * 25
        rows.append((1.1000, 1.1000, 1.0850, 1.0850))  # dip: long signal
        rows.append((1.0850, 1.0910, 1.0840, 1.0900))  # entry day
        rows.append((1.0700, 1.0750, 1.0700, 1.0750))  # gap below stop
        rows.extend([(1.1000, 1.1010, 1.0990, 1.1000)] * 12)
        result = run_backtest(_mr_frame(_frame(rows)), _config(), 5000.0)
        first = result["trades"].iloc[0]
        self.assertEqual(first["exit_reason"], "gap_stop")
        self.assertAlmostEqual(first["exit_price"], 1.0700 - 0.0001, places=9)
        self.assertLess(first["pnl_eur"], -12.50)  # gap loss > planned risk


class TestSizing(unittest.TestCase):
    def test_planned_loss_equals_risk_long(self):
        """(f) Long: planned loss at a normal stop hit = risk 0.25 %."""
        size = position_size_eur(
            5000.0, 0.0025, 1.10, 1.1000, 1.0850,
            spread=0.0001, slippage=0.00005, commission=0.0,
        )
        self.assertEqual(size, 910.0)
        loss_per_unit = abs(1.1000 - 1.0850) + 0.00005 + 0.00005
        planned_loss_eur = size * loss_per_unit / 1.10
        self.assertLessEqual(planned_loss_eur, 12.50)
        self.assertGreater(planned_loss_eur, 12.00)

    def test_planned_loss_equals_risk_short(self):
        """(f) Short: same sizing, mirrored stop."""
        size = position_size_eur(
            5000.0, 0.0025, 1.10, 1.1000, 1.1150,
            spread=0.0001, slippage=0.00005, commission=0.0,
        )
        self.assertEqual(size, 910.0)
        loss_per_unit = abs(1.1000 - 1.1150) + 0.00005 + 0.00005
        planned_loss_eur = size * loss_per_unit / 1.10
        self.assertLessEqual(planned_loss_eur, 12.50)
        self.assertGreater(planned_loss_eur, 12.00)

    def test_too_small_position_is_skipped(self):
        """(f) A computed size below the minimum (100 EUR) is 0.0."""
        tiny = position_size_eur(
            10.0, 0.0025, 1.10, 1.1000, 1.0850,
            spread=0.0001, slippage=0.00005, commission=0.0,
        )
        self.assertEqual(tiny, 0.0)


class TestSwapIdentity(unittest.TestCase):
    def test_swap_variant_same_trades(self):
        """(g) The swap variant has the same trades (count, dates,
        directions) as the no-swap variant; only sizes may differ
        slightly through the sizing feedback on equity."""
        frame = _target_path()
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


class TestAdx(unittest.TestCase):
    def test_adx_high_on_trend(self):
        """ADX is high (> 25) on a sustained trend."""
        rows = []
        price = 1.1000
        for _ in range(60):
            price += 0.001
            rows.append((price - 0.001, price + 0.0005, price - 0.0015, price))
        adx = compute_adx(_frame(rows), window=14)
        self.assertGreater(adx.iloc[-1], 25.0)

    def test_adx_low_or_nan_on_flat_series(self):
        """ADX is NaN (no directional movement) on a flat series."""
        adx = compute_adx(_flat_frame(40), window=14)
        self.assertTrue(adx.isna().all())

    def test_adx_diagnostic_sums(self):
        """(h) The ADX split sums to the total counts and P&L."""
        trades = pd.DataFrame({
            "entry_date": pd.to_datetime([
                "2020-01-02", "2020-01-03", "2020-01-04", "2020-01-05",
            ]),
            "pnl_eur": [10.0, -5.0, 20.0, -2.0],
            "direction": ["long", "short", "long", "short"],
        })
        adx = pd.Series(
            [10.0, 30.0, 20.0, 40.0],
            index=pd.to_datetime([
                "2020-01-02", "2020-01-03", "2020-01-04", "2020-01-05",
            ]),
        )
        rows = adx_diagnostic(trades, adx, threshold=25.0)
        by_bucket = {r["bucket"]: r for r in rows}
        self.assertEqual(by_bucket["ADX < 25"]["n_trades"], 2)
        self.assertEqual(by_bucket["ADX >= 25"]["n_trades"], 2)
        self.assertEqual(by_bucket["Celkom"]["n_trades"], 4)
        self.assertAlmostEqual(by_bucket["ADX < 25"]["total_pnl_eur"], 30.0)
        self.assertAlmostEqual(by_bucket["ADX >= 25"]["total_pnl_eur"], -7.0)
        self.assertAlmostEqual(by_bucket["Celkom"]["total_pnl_eur"], 23.0)
        self.assertAlmostEqual(by_bucket["ADX < 25"]["win_rate_pct"], 100.0)
        self.assertAlmostEqual(by_bucket["ADX >= 25"]["win_rate_pct"], 0.0)
        self.assertAlmostEqual(by_bucket["Celkom"]["win_rate_pct"], 50.0)

    def test_adx_diagnostic_empty_trades(self):
        rows = adx_diagnostic(
            pd.DataFrame(columns=["entry_date", "pnl_eur"]),
            pd.Series(dtype=float),
        )
        self.assertEqual(sum(r["n_trades"] for r in rows), 0)


class TestSmaRegression(unittest.TestCase):
    def test_sma_strategy_still_reproduces(self):
        """(i) REGRESSION: after the additive engine extension for the
        target exit, the SMA strategy (strategy 1) still reproduces
        exactly — reference 5 243.89 / 5 290.61 EUR and swap variant
        5 223.60 / 5 294.28 EUR (101/53 trades each)."""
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


if __name__ == "__main__":
    unittest.main()
