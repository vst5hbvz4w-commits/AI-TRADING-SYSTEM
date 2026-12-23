#!/usr/bin/env python3
"""tests/test_phase3_swap.py (Phase 3) — overnight financing (swap).

Tests for swap.py and the additive swap support in
backtest_eurusd.run_backtest:
(a) sign of the swap for long vs short at a given differential;
(b) weekend = 3 nights;
(c) zero differential -> zero swap;
(d) swap does not change signals or trades (count/dates/directions),
    only the equity (integration test on a short synthetic series);
(e) the sensitivity variant is monotone in the differential;
(f) the reference variant without swaps still reproduces exactly
    (train 5 243,89 EUR, test 5 290,61 EUR, 101/53 trades).
"""

from __future__ import annotations

import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest_eurusd import run_backtest
from run_phase3_eurusd import load_config, run_pipeline
from swap import SwapProvider, daily_swap_eur, load_rate_series, nights_between

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CONFIG_PATH = os.path.join(ROOT, "config_phase3_eurusd.json")

BASE_CONFIG = {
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


def _synthetic_frame(n_days: int = 40, long_signal_row: int = 5) -> pd.DataFrame:
    """Flat-price frame (1.10) with one long signal, for swap tests.

    Business days from 2020-01-01 (a Wednesday), so weekends are
    inside the series and the Friday -> Monday gap is 3 nights.
    ATR is a constant 0.005, so the stop is 1.5 * 0.005 = 0.0075 away
    and the position size is deterministic.
    """
    dates = pd.bdate_range("2020-01-01", periods=n_days)
    df = pd.DataFrame(
        {
            "Open": 1.10,
            "High": 1.10,
            "Low": 1.10,
            "Close": 1.10,
            "rate": 1.10,
            "atr": 0.005,
            "long_signal": False,
            "short_signal": False,
        },
        index=dates,
    )
    df.loc[dates[long_signal_row], "long_signal"] = True
    return df


class TestSwapFormula(unittest.TestCase):
    def test_sign_long_pays_when_eur_rate_below_usd(self):
        # Long EUR/USD receives r_eur and pays r_usd: 1 % vs 3 % -> pays.
        leg = daily_swap_eur(+1, 10_000.0, 1.0, 3.0, 1)
        self.assertAlmostEqual(leg, -10_000.0 * 0.02 / 360.0, places=8)
        self.assertLess(leg, 0.0)

    def test_sign_long_earns_when_eur_rate_above_usd(self):
        leg = daily_swap_eur(+1, 10_000.0, 3.0, 1.0, 1)
        self.assertAlmostEqual(leg, +10_000.0 * 0.02 / 360.0, places=8)
        self.assertGreater(leg, 0.0)

    def test_sign_short_is_mirror_image(self):
        long_leg = daily_swap_eur(+1, 10_000.0, 1.0, 3.0, 1)
        short_leg = daily_swap_eur(-1, 10_000.0, 1.0, 3.0, 1)
        self.assertAlmostEqual(short_leg, -long_leg, places=8)
        self.assertGreater(short_leg, 0.0)

    def test_zero_differential_is_zero_swap(self):
        self.assertEqual(daily_swap_eur(+1, 10_000.0, 2.0, 2.0, 3), 0.0)
        self.assertEqual(daily_swap_eur(-1, 10_000.0, 2.0, 2.0, 3), 0.0)

    def test_weekend_is_three_nights(self):
        self.assertEqual(nights_between("2020-01-03", "2020-01-06"), 3)
        self.assertEqual(nights_between("2020-01-06", "2020-01-07"), 1)

    def test_swap_scales_with_nights_and_size(self):
        one = daily_swap_eur(+1, 10_000.0, 1.0, 3.0, 1)
        three = daily_swap_eur(+1, 10_000.0, 1.0, 3.0, 3)
        self.assertAlmostEqual(three, 3.0 * one, places=8)
        double_size = daily_swap_eur(+1, 20_000.0, 1.0, 3.0, 1)
        self.assertAlmostEqual(double_size, 2.0 * one, places=8)


class TestSwapProvider(unittest.TestCase):
    def test_constant_provider_long_pays_diff(self):
        provider = SwapProvider.constant(2.0)
        r_eur, r_usd = provider.rates_for("2020-01-02")
        self.assertEqual((r_eur, r_usd), (0.0, 2.0))
        # long pays 2 % p.a. -> negative leg
        self.assertLess(daily_swap_eur(+1, 10_000.0, r_eur, r_usd, 1), 0.0)

    def test_constant_zero_is_no_swap(self):
        provider = SwapProvider.constant(0.0)
        r_eur, r_usd = provider.rates_for("2020-01-02")
        self.assertEqual(daily_swap_eur(+1, 10_000.0, r_eur, r_usd, 5), 0.0)

    def test_real_rate_files_load_and_asof(self):
        eur = load_rate_series(os.path.join(ROOT, "data", "ecb_rate.csv"))
        usd = load_rate_series(os.path.join(ROOT, "data", "fed_rate.csv"))
        self.assertGreater(len(eur), 10_000)
        self.assertGreater(len(usd), 10_000)
        # First tradable day: DFR 2.75 % (transitional narrow corridor),
        # EFFR 5.04 % (1999-01-01 was 4.07 %; 1999-01-04 is a Monday).
        provider = SwapProvider(eur_rates=eur, usd_rates=usd)
        r_eur, r_usd = provider.rates_for("1999-01-04")
        self.assertAlmostEqual(r_eur, 2.75, places=6)
        self.assertAlmostEqual(r_usd, 5.04, places=2)
        r_eur0, r_usd0 = provider.rates_for("1999-01-01")
        self.assertAlmostEqual(r_eur0, 2.00, places=6)
        self.assertAlmostEqual(r_usd0, 4.07, places=2)
        # Weekend forward-fill: Saturday uses Friday's rate.
        fri = provider.rates_for("2026-12-18")
        sat = provider.rates_for("2026-12-19")
        self.assertEqual(fri, sat)
        # Past the last observed FRED date (2026-12-21): last known value.
        self.assertEqual(
            provider.rates_for("2026-12-23")[1],
            provider.rates_for("2026-12-21")[1],
        )


class TestSwapInEngine(unittest.TestCase):
    def test_swap_does_not_change_trades_only_equity(self):
        """(d) One long trade on a synthetic flat series.

        The entry happens before any swap accrues, so the size is
        identical in both runs; the trade is therefore byte-identical
        and the final equity differs by exactly the swap total.
        """
        df = _synthetic_frame()
        ref = run_backtest(df, BASE_CONFIG, 5_000.0)
        provider = SwapProvider.constant(2.0)  # long pays 2 % p.a.
        sw = run_backtest(df, BASE_CONFIG, 5_000.0, swap_provider=provider)
        self.assertEqual(len(ref["trades"]), 1)
        self.assertEqual(len(sw["trades"]), 1)
        ref_trade = ref["trades"].iloc[0]
        sw_trade = sw["trades"].iloc[0]
        self.assertEqual(ref_trade["entry_date"], sw_trade["entry_date"])
        self.assertEqual(ref_trade["exit_date"], sw_trade["exit_date"])
        self.assertEqual(ref_trade["direction"], sw_trade["direction"])
        self.assertEqual(ref_trade["size_eur"], sw_trade["size_eur"])
        # The long position pays: total swap is negative.
        self.assertLess(sw["swap_total_eur"], 0.0)
        # Sum of legs == total, and the equity difference is exactly
        # the swap total (same trades, same P&L).
        legs = sw["swap_legs"]
        self.assertGreater(len(legs), 0)
        self.assertAlmostEqual(
            sum(leg["swap_eur"] for leg in legs),
            sw["swap_total_eur"],
            places=8,
        )
        self.assertAlmostEqual(
            float(sw["equity"].iloc[-1]),
            float(ref["equity"].iloc[-1]) + sw["swap_total_eur"],
            places=8,
        )
        # Weekend legs carry 3 nights.
        self.assertTrue(any(leg["nights"] == 3 for leg in legs))
        # Every leg matches the formula recomputed from its own fields.
        for leg in legs:
            direction = 1 if leg["direction"] == "long" else -1
            expected = daily_swap_eur(
                direction,
                leg["size_eur"],
                leg["r_eur_pct"],
                leg["r_usd_pct"],
                leg["nights"],
            )
            self.assertAlmostEqual(leg["swap_eur"], expected, places=8)

    def test_no_swap_provider_is_reference(self):
        """Without a provider there are no legs and no swap total."""
        df = _synthetic_frame()
        result = run_backtest(df, BASE_CONFIG, 5_000.0)
        self.assertEqual(result["swap_legs"], [])
        self.assertEqual(result["swap_total_eur"], 0.0)


class TestSwapOnRealData(unittest.TestCase):
    def test_reference_reproduces_exactly(self):
        """(f) The reference variant without swaps is unchanged."""
        config = load_config(CONFIG_PATH)
        _info, train, test, _boundary, _result = run_pipeline(
            config, swap_provider=None
        )
        self.assertAlmostEqual(
            train["metrics"]["final_equity_eur"], 5243.89, places=2
        )
        self.assertAlmostEqual(
            test["metrics"]["final_equity_eur"], 5290.61, places=2
        )
        self.assertEqual(train["metrics"]["n_trades"], 101)
        self.assertEqual(test["metrics"]["n_trades"], 53)
        self.assertEqual(train["swap_total_eur"], 0.0)
        self.assertEqual(test["swap_total_eur"], 0.0)

    def test_sensitivity_is_monotone_in_differential(self):
        """(e) The sensitivity variant is regular in the differential.

        NOTE on the direction: a naive "the more the long side pays,
        the worse the result" does NOT hold for a symmetric long/short
        strategy — the short side EARNS the same differential. On the
        real EUR/USD run the short exposure dominates, so the total
        swap is POSITIVE and grows with the differential, and the
        final equity RISES with it. What must hold (and is tested
        here) is regularity: the swap total is proportional to the
        differential (up to the small sizing feedback), and the final
        equity moves monotonically in one consistent direction.
        """
        config = load_config(CONFIG_PATH)
        rows = []
        for diff in (0.0, 1.0, 2.0, 3.0):
            _i, train, test, _b, _r = run_pipeline(
                config, swap_provider=SwapProvider.constant(diff)
            )
            rows.append(
                {
                    "diff": diff,
                    "train_final": train["metrics"]["final_equity_eur"],
                    "test_final": test["metrics"]["final_equity_eur"],
                    "train_swap": train["swap_total_eur"],
                    "test_swap": test["swap_total_eur"],
                }
            )
        # diff 0 reproduces the reference exactly.
        self.assertAlmostEqual(rows[0]["train_final"], 5243.89, places=2)
        self.assertAlmostEqual(rows[0]["test_final"], 5290.61, places=2)
        self.assertEqual(rows[0]["train_swap"], 0.0)
        self.assertEqual(rows[0]["test_swap"], 0.0)
        # Swap totals are proportional to the differential (linear in
        # d; the small deviation comes from the sizing feedback, as
        # sizes depend on the equity). Check within 5 %.
        for row in rows[1:]:
            expected_train = row["diff"] * rows[1]["train_swap"]
            expected_test = row["diff"] * rows[1]["test_swap"]
            self.assertAlmostEqual(
                row["train_swap"], expected_train,
                delta=0.05 * abs(expected_train) + 0.01,
            )
            self.assertAlmostEqual(
                row["test_swap"], expected_test,
                delta=0.05 * abs(expected_test) + 0.01,
            )
        # Final equity moves monotonically in ONE consistent direction
        # (here increasing: the short side earns the differential).
        for key in ("train_final", "test_final"):
            diffs = [
                rows[j][key] - rows[j - 1][key] for j in range(1, len(rows))
            ]
            self.assertTrue(
                all(d > 0 for d in diffs) or all(d < 0 for d in diffs),
                f"{key} is not monotone: {diffs}",
            )


if __name__ == "__main__":
    unittest.main()
