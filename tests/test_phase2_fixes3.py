#!/usr/bin/env python3
"""Tests for the Phase 2 fixes, round 3 (independent ChatGPT review of
commit 6a375cdd): data frequency and Sharpe. Unittest, standard library
only.

Run from the project root:
    python3 -m unittest discover -s tests -v

Coverage:
  (1) the pipeline drops pre-daily history (filter_from_date) before any
      indicator is computed;
  (2) SMA/ATR are computed only from the daily series — quarterly rows
      before the cutoff cannot influence SMA after the cutoff;
  (3) Sharpe on a regular daily (trading-day) series: sqrt(252);
  (4) irregular intervals are NOT annualized as equal: a 90-day gap
      must NOT become 90 calendar observations with invented zero
      returns.
"""

from __future__ import annotations

import math
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from indicators import add_indicators
from metrics import compute_metrics
from run_phase2 import filter_from_date


def _ohlc_frame(dates, closes):
    """Minimal OHLC frame indexed by date (High/Low == Close)."""
    return pd.DataFrame(
        {
            "Open": closes,
            "High": closes,
            "Low": closes,
            "Close": closes,
        },
        index=pd.to_datetime(dates),
    )


class TestFix1DailyCutoff(unittest.TestCase):
    def test_pipeline_drops_data_before_cutoff(self):
        """(1) filter_from_date keeps only rows with date >= cutoff."""
        dates = pd.to_datetime(
            ["1969-12-30", "1969-12-31", "1970-01-01", "1970-01-02"]
        )
        df = _ohlc_frame(dates, [40.0, 40.0, 35.0, 35.0])
        kept = filter_from_date(df, "1970-01-01")
        self.assertEqual(len(kept), 2)
        self.assertEqual(str(kept.index.min().date()), "1970-01-01")
        self.assertTrue((kept.index >= pd.Timestamp("1970-01-01")).all())

    def test_indicators_use_only_daily_series(self):
        """(2) Quarterly rows before the cutoff must not influence SMA
        after the cutoff: SMA(50) on the filtered frame equals the
        rolling mean of the daily closes only."""
        # 4 quarterly rows (huge closes that would skew any SMA that
        # saw them) + 60 daily rows with closes 100..159.
        quarterly_dates = pd.to_datetime(
            ["1969-03-31", "1969-06-30", "1969-09-30", "1969-12-31"]
        )
        daily_dates = pd.bdate_range("1970-01-01", periods=60)
        dates = quarterly_dates.union(daily_dates)
        closes = [10000.0] * 4 + [100.0 + i for i in range(60)]
        df = _ohlc_frame(dates, closes)
        kept = filter_from_date(df, "1970-01-01")
        self.assertEqual(len(kept), 60)
        out = add_indicators(kept, sma_fast=20, sma_slow=50, atr_window=14)
        # Manual SMA(50) from the daily closes only: mean of closes
        # 110..159 at the last row (60 daily rows, last 50 are 110-159).
        expected_sma50 = sum(100.0 + i for i in range(10, 60)) / 50.0
        self.assertAlmostEqual(
            float(out["sma_slow"].iloc[-1]), expected_sma50, places=6
        )
        # And SMA(50) is NaN for the first 49 daily rows (warm-up).
        self.assertTrue(out["sma_slow"].iloc[:49].isna().all())
        self.assertFalse(pd.isna(out["sma_slow"].iloc[49]))


class TestFix3TradingDaySharpe(unittest.TestCase):
    def test_sharpe_on_regular_daily_series(self):
        """(3) Sharpe on trading-day returns with sqrt(252)."""
        # 252 business days, alternating +1 % / -0.5 % returns.
        dates = pd.bdate_range("2020-01-01", periods=253)
        equity_values = [100.0]
        for i in range(252):
            r = 0.01 if i % 2 == 0 else -0.005
            equity_values.append(equity_values[-1] * (1.0 + r))
        equity = pd.Series(equity_values, index=dates)
        m = compute_metrics(
            equity, pd.DataFrame({"pnl_eur": [], "holding_days": []}), 100.0
        )
        returns = equity.pct_change().dropna()
        self.assertEqual(m["n_returns"], 252)
        mean = float(returns.mean())
        std = float(returns.std(ddof=1))
        expected = (mean / std) * math.sqrt(252)
        self.assertAlmostEqual(m["sharpe"], expected, places=6)
        # Measured observations/year is n_returns/years (a consistency
        # check, NOT the annualization factor): 252 returns over 352
        # calendar days is ~261/year — raw business days in a year are
        # ~260, the fixed 252 is the standard trading-day count.
        years = 352 / 365.25
        self.assertAlmostEqual(m["obs_per_year"], 252 / years, places=2)
        self.assertTrue(240.0 < m["obs_per_year"] < 270.0)

    def test_irregular_intervals_not_annualized_as_equal(self):
        """(4) A 90-day gap must NOT become 90 calendar observations
        with invented zero returns: n_returns counts only the real
        observations and Sharpe is built from the raw returns with
        sqrt(252)."""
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
        # No calendar reindexing: 4 points -> exactly 3 returns.
        self.assertEqual(m["n_returns"], 3)
        # obs_per_year is the measured value (3 returns over 121 days),
        # far below 365.25 — nothing was invented.
        self.assertLess(m["obs_per_year"], 20.0)
        returns = [0.10, 105.0 / 110.0 - 1.0, 121.0 / 105.0 - 1.0]
        mean = sum(returns) / 3
        var = sum((r - mean) ** 2 for r in returns) / 2  # ddof=1
        expected = (mean / math.sqrt(var)) * math.sqrt(252)
        self.assertAlmostEqual(m["sharpe"], expected, places=6)


if __name__ == "__main__":
    unittest.main()
