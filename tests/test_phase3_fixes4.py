#!/usr/bin/env python3
"""Unit tests for the fixes from the independent review of commit
f73d9114 (mean reversion, Phase 3 strategy 2) — unittest, standard
library only.

Run from the project root:
    python3 -m unittest discover -s tests -v

Fix 1 — ADX diagnostic vs. swap costs: the regime tables were
labelled "(so swapmi)" but their P&L was trade P&L only. Fix B
(used): swap legs are attributed to trades (entry_date <= leg date
< exit_date) and the tables now show trade P&L, swap and total P&L
(trades + swap). Fallback A (pre-financing labels) exists for the
case the attribution is not exact.
Fix 2 — swap model limitations are documented (swap.py docstring
and both Phase 3 reports): calendar nights vs. triple swap, pure
differential without broker margin, overnight vs. tom-next rates,
timing simplifications.

No strategy parameter or backtest result is changed by these fixes.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from run_phase3_eurusd_swap import main as sma_swap_main
from run_phase3_eurusd_swap import _trade_identity
from run_phase3_meanreversion import (
    generate_report,
    load_config,
    main as mr_main,
    run_pipeline,
)
from strategy_meanreversion import adx_diagnostic, adx_diagnostic_with_swap
from swap import (
    SwapProvider,
    attribute_swap_legs,
    swap_limitations_md,
)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Float reassociation noise when the same legs are summed in a
# different order (a hundredth of a cent is far below any displayed
# value, which has 2 decimals).
SUM_TOLERANCE_EUR = 1e-4


class TestAttributeSwapLegsSynthetic(unittest.TestCase):
    """The half-open attribution rule on hand-made trades and legs."""

    def test_half_open_interval(self):
        trades = pd.DataFrame(
            [
                {
                    "entry_date": pd.Timestamp("2020-01-02"),
                    "exit_date": pd.Timestamp("2020-01-06"),
                    "pnl_eur": 10.0,
                },
                {
                    "entry_date": pd.Timestamp("2020-01-06"),
                    "exit_date": pd.Timestamp("2020-01-09"),
                    "pnl_eur": -5.0,
                },
            ]
        )
        legs = [
            {"date": pd.Timestamp("2020-01-01"), "swap_eur": 1.0},
            {"date": pd.Timestamp("2020-01-02"), "swap_eur": 2.0},
            {"date": pd.Timestamp("2020-01-03"), "swap_eur": 3.0},
            {"date": pd.Timestamp("2020-01-05"), "swap_eur": 4.0},
            {"date": pd.Timestamp("2020-01-06"), "swap_eur": 5.0},
            {"date": pd.Timestamp("2020-01-08"), "swap_eur": 6.0},
            {"date": pd.Timestamp("2020-01-09"), "swap_eur": 7.0},
        ]
        per_trade, unattributed = attribute_swap_legs(trades, legs)
        # Trade 1: legs of 01-02, 01-03, 01-05 (its last night is
        # 01-05 -> 01-06). Trade 2: legs of 01-06 (its entry day) and
        # 01-08. The leg of 01-06 belongs to trade 2, not trade 1:
        # it is trade 1's exit date and trade 2's entry date.
        self.assertEqual(list(per_trade), [9.0, 11.0])
        # The leg before all trades and the leg on trade 2's exit
        # date match no trade and are reported, not assigned.
        self.assertEqual(len(unattributed), 2)
        self.assertEqual(
            [leg["swap_eur"] for leg in unattributed], [1.0, 7.0]
        )

    def test_overlapping_trades_are_unattributed(self):
        # Two trades open at once cannot happen in this engine; if it
        # did, the leg would be ambiguous and must NOT be assigned.
        trades = pd.DataFrame(
            [
                {
                    "entry_date": pd.Timestamp("2020-01-02"),
                    "exit_date": pd.Timestamp("2020-01-08"),
                    "pnl_eur": 1.0,
                },
                {
                    "entry_date": pd.Timestamp("2020-01-05"),
                    "exit_date": pd.Timestamp("2020-01-10"),
                    "pnl_eur": 1.0,
                },
            ]
        )
        legs = [{"date": pd.Timestamp("2020-01-06"), "swap_eur": 3.0}]
        per_trade, unattributed = attribute_swap_legs(trades, legs)
        self.assertEqual(list(per_trade), [0.0, 0.0])
        self.assertEqual(len(unattributed), 1)

    def test_empty_inputs(self):
        empty_trades = pd.DataFrame(columns=["entry_date", "exit_date"])
        per_trade, unattributed = attribute_swap_legs(
            empty_trades,
            [{"date": pd.Timestamp("2020-01-02"), "swap_eur": 1.0}],
        )
        self.assertEqual(len(per_trade), 0)
        self.assertEqual(len(unattributed), 1)
        trades = pd.DataFrame(
            [
                {
                    "entry_date": pd.Timestamp("2020-01-02"),
                    "exit_date": pd.Timestamp("2020-01-06"),
                    "pnl_eur": 1.0,
                }
            ]
        )
        per_trade, unattributed = attribute_swap_legs(trades, [])
        self.assertEqual(list(per_trade), [0.0])
        self.assertEqual(unattributed, [])


class TestAttributionRealMR(unittest.TestCase):
    """Attribution on the real mean-reversion backtest (swap variant)."""

    @classmethod
    def setUpClass(cls):
        config = load_config(os.path.join(HERE, "config_phase3_meanreversion.json"))
        provider = SwapProvider.from_files(
            os.path.join(HERE, "data", "ecb_rate.csv"),
            os.path.join(HERE, "data", "fed_rate.csv"),
        )
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            (cls.info, cls.train, cls.test, cls.boundary, cls.result,
             cls.adx) = run_pipeline(config, swap_provider=provider)
        cls.boundary_date = cls.result["boundary"]["date"]

    def test_no_unattributed_legs_whole_period(self):
        per_trade, unattributed = attribute_swap_legs(
            self.result["trades"], self.result["swap_legs"]
        )
        self.assertEqual(unattributed, [])
        self.assertAlmostEqual(
            per_trade.sum(), self.result["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        self.assertAlmostEqual(
            per_trade.sum(),
            self.train["swap_total_eur"] + self.test["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )

    def test_segments_reconcile_separately(self):
        trades = self.result["trades"]
        legs = self.result["swap_legs"]
        train_trades = trades[
            pd.to_datetime(trades["exit_date"]) < self.boundary_date
        ]
        train_legs = [
            leg for leg in legs if pd.Timestamp(leg["date"]) < self.boundary_date
        ]
        per_train, unattributed_train = attribute_swap_legs(
            train_trades, train_legs
        )
        self.assertEqual(unattributed_train, [])
        self.assertAlmostEqual(
            per_train.sum(), self.train["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        test_trades = trades[
            pd.to_datetime(trades["exit_date"]) >= self.boundary_date
        ]
        test_legs = [
            leg for leg in legs if pd.Timestamp(leg["date"]) >= self.boundary_date
        ]
        per_test, unattributed_test = attribute_swap_legs(
            test_trades, test_legs
        )
        self.assertEqual(unattributed_test, [])
        self.assertAlmostEqual(
            per_test.sum(), self.test["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )

    def test_diagnostic_sums_whole_period(self):
        per_trade, _ = attribute_swap_legs(
            self.result["trades"], self.result["swap_legs"]
        )
        rows = adx_diagnostic_with_swap(
            self.result["trades"], self.adx, per_trade, 25.0
        )
        buckets = [row for row in rows if row["bucket"] != "Celkom"]
        total = [row for row in rows if row["bucket"] == "Celkom"][0]
        self.assertAlmostEqual(
            sum(row["swap_eur"] for row in buckets), total["swap_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        self.assertAlmostEqual(
            sum(row["total_pnl_eur"] for row in buckets),
            total["total_pnl_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        self.assertAlmostEqual(
            total["swap_eur"], self.result["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        self.assertAlmostEqual(
            total["total_pnl_eur"],
            float(self.result["trades"]["pnl_eur"].sum())
            + self.result["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )

    def test_diagnostic_sums_test_segment(self):
        trades = self.result["trades"]
        legs = self.result["swap_legs"]
        test_trades = trades[
            pd.to_datetime(trades["exit_date"]) >= self.boundary_date
        ]
        test_legs = [
            leg for leg in legs if pd.Timestamp(leg["date"]) >= self.boundary_date
        ]
        per_test, _ = attribute_swap_legs(test_trades, test_legs)
        rows = adx_diagnostic_with_swap(test_trades, self.adx, per_test, 25.0)
        buckets = [row for row in rows if row["bucket"] != "Celkom"]
        total = [row for row in rows if row["bucket"] == "Celkom"][0]
        self.assertAlmostEqual(
            sum(row["swap_eur"] for row in buckets), total["swap_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        self.assertAlmostEqual(
            sum(row["total_pnl_eur"] for row in buckets),
            total["total_pnl_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        self.assertAlmostEqual(
            total["swap_eur"], self.test["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )
        self.assertAlmostEqual(
            total["total_pnl_eur"],
            float(test_trades["pnl_eur"].sum()) + self.test["swap_total_eur"],
            delta=SUM_TOLERANCE_EUR,
        )

    def test_old_diagnostic_unchanged(self):
        # adx_diagnostic keeps its old shape: no swap keys.
        rows = adx_diagnostic(self.result["trades"], self.adx, 25.0)
        self.assertEqual(
            set(rows[0].keys()),
            {"bucket", "n_trades", "win_rate_pct", "total_pnl_eur",
             "avg_pnl_eur"},
        )


class TestAdxDiagnosticWithSwapSynthetic(unittest.TestCase):
    """The extended diagnostic rows on hand-made trades."""

    def test_rows(self):
        trades = pd.DataFrame(
            [
                {
                    "entry_date": pd.Timestamp("2020-01-02"),
                    "exit_date": pd.Timestamp("2020-01-06"),
                    "pnl_eur": 10.0,
                },
                {
                    "entry_date": pd.Timestamp("2020-01-06"),
                    "exit_date": pd.Timestamp("2020-01-09"),
                    "pnl_eur": -4.0,
                },
                {
                    "entry_date": pd.Timestamp("2020-01-09"),
                    "exit_date": pd.Timestamp("2020-01-12"),
                    "pnl_eur": 6.0,
                },
            ]
        )
        adx = pd.Series(
            [10.0, 20.0, 30.0],
            index=[
                pd.Timestamp("2020-01-02"),
                pd.Timestamp("2020-01-06"),
                pd.Timestamp("2020-01-09"),
            ],
        )
        swap_per_trade = pd.Series([1.0, -2.0, 0.5], index=trades.index)
        rows = adx_diagnostic_with_swap(trades, adx, swap_per_trade, 25.0)
        by_bucket = {row["bucket"]: row for row in rows}
        # ADX < 25: trades 1 and 2 (ADX 10 and 20 at entry).
        low = by_bucket["ADX < 25"]
        self.assertEqual(low["n_trades"], 2)
        self.assertAlmostEqual(low["trade_pnl_eur"], 6.0)
        self.assertAlmostEqual(low["swap_eur"], -1.0)
        self.assertAlmostEqual(low["total_pnl_eur"], 5.0)
        self.assertAlmostEqual(low["avg_total_pnl_eur"], 2.5)
        # ADX >= 25: trade 3.
        high = by_bucket["ADX >= 25"]
        self.assertEqual(high["n_trades"], 1)
        self.assertAlmostEqual(high["trade_pnl_eur"], 6.0)
        self.assertAlmostEqual(high["swap_eur"], 0.5)
        self.assertAlmostEqual(high["total_pnl_eur"], 6.5)
        # Total row reconciles.
        total = by_bucket["Celkom"]
        self.assertEqual(total["n_trades"], 3)
        self.assertAlmostEqual(total["trade_pnl_eur"], 12.0)
        self.assertAlmostEqual(total["swap_eur"], -0.5)
        self.assertAlmostEqual(total["total_pnl_eur"], 11.5)


class TestReportLabels(unittest.TestCase):
    """The regenerated reports say what they contain (fix B labels)."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.mr_path = os.path.join(cls._tmp.name, "mr.md")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            mr_main(["--output", cls.mr_path])
        with open(cls.mr_path, encoding="utf-8") as handle:
            cls.mr_text = handle.read()
        cls.sma_path = os.path.join(cls._tmp.name, "sma.md")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            sma_swap_main(["--output", cls.sma_path])
        with open(cls.sma_path, encoding="utf-8") as handle:
            cls.sma_text = handle.read()

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def _adx_section(self, text):
        return text.split("## Diagnostika režimu trhu")[1].split("## Hodnotenie")[0]

    def test_mr_adx_table_has_swap_columns(self):
        section = self._adx_section(self.mr_text)
        self.assertIn("| Swap (EUR) |", section)
        self.assertIn("P&L obchodov (EUR)", section)
        self.assertIn("Celkové P&L (EUR)", section)
        # Totals of the diagnostic tables (whole period / test).
        # Note: the test total is 84.73, not 84.72 — the raw sums
        # (93.27... + -8.5469...) round to 84.73, not to the sum of
        # the two rounded values.
        self.assertIn("-12.65", section)
        self.assertIn("-173.95", section)
        self.assertIn("-8.55", section)
        self.assertIn("84.73", section)
        # The fallback label must NOT appear: fix B is in use.
        self.assertNotIn("pred financovaním", self.mr_text)

    def test_mr_limitations_present(self):
        self.assertIn("### Obmedzenia modelu swapu", self.mr_text)
        for phrase in ("trojitého swapu", "marže", "tom-next", "17:00 EST"):
            self.assertIn(phrase, self.mr_text)

    def test_sma_limitations_present(self):
        self.assertIn("### Obmedzenia modelu swapu", self.sma_text)
        for phrase in ("trojitého swapu", "marže", "tom-next", "17:00 EST"):
            self.assertIn(phrase, self.sma_text)

    def test_swap_limitations_text(self):
        for include_sensitivity in (True, False):
            text = "\n".join(swap_limitations_md(include_sensitivity))
            self.assertIn("### Obmedzenia modelu swapu", text)
            for phrase in (
                "trojitého swapu",
                "marže",
                "tom-next",
                "17:00 EST",
                "smer a rádová",
            ):
                self.assertIn(phrase, text)
        self.assertIn(
            "Citlivostná analýza (konštantný diferenciál 0–3 % p.a.)",
            "\n".join(swap_limitations_md(True)),
        )
        self.assertNotIn(
            "Citlivostná analýza (konštantný diferenciál 0–3 % p.a.)",
            "\n".join(swap_limitations_md(False)),
        )


class TestFallbackReport(unittest.TestCase):
    """Fallback A: pre-financing labels when attribution is not exact."""

    @classmethod
    def setUpClass(cls):
        config = load_config(os.path.join(HERE, "config_phase3_meanreversion.json"))
        provider = SwapProvider.from_files(
            os.path.join(HERE, "data", "ecb_rate.csv"),
            os.path.join(HERE, "data", "fed_rate.csv"),
        )
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            (cls.info, cls.ref_train, cls.ref_test, cls.ref_boundary,
             cls.ref_result, cls.adx) = run_pipeline(config, swap_provider=None)
            (_i, cls.sw_train, cls.sw_test, _b, cls.sw_result,
             _a) = run_pipeline(config, swap_provider=provider)
        cls.identity = _trade_identity(cls.ref_result, cls.sw_result)
        cls.boundary_date = cls.ref_result["boundary"]["date"]
        cls.ref = {"train": cls.ref_train, "test": cls.ref_test}
        cls.sw = {"train": cls.sw_train, "test": cls.sw_test}

    def test_fallback_labels(self):
        rows_all = adx_diagnostic(self.sw_result["trades"], self.adx, 25.0)
        rows_test = adx_diagnostic(
            self.sw_result["trades"][
                self.sw_result["trades"]["exit_date"] >= self.boundary_date
            ],
            self.adx,
            25.0,
        )
        text = generate_report(
            load_config(os.path.join(HERE, "config_phase3_meanreversion.json")),
            self.info, self.ref, self.sw, self.ref_boundary,
            rows_all, rows_test, self.identity, adx_with_swap=False,
        )
        section = text.split("## Diagnostika režimu trhu")[1].split(
            "## Hodnotenie"
        )[0]
        self.assertIn("pred financovaním", section)
        self.assertNotIn("| Swap (EUR) |", section)
        # The swap section itself still documents the swap variant.
        self.assertIn("### Obmedzenia modelu swapu", text)


if __name__ == "__main__":
    unittest.main()
