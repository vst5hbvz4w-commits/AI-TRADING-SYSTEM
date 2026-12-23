#!/usr/bin/env python3
"""Tests for the UNCONDITIONAL permutation test
(validation/permutation_unconditional.py).

Covers: the pre-registered definitions (halt before test -> cash,
halt during test -> liquidation + cash, zero test trades ->
Sharpe 0 / return 0 %), the engine semantics behind them, the
p-value / Bonferroni formulas, the 7c/7e/7f verdict logic, and the
structural property "exactly N attempts, zero discarded".
"""

import unittest

import numpy as np

from validation.common import load_config, load_phase2_data
from validation.permutation_unconditional import (
    SEED_UNCONDITIONAL,
    bonferroni_p_adj,
    classify_run,
    p_value,
    run_unconditional,
    test_metrics,
    verdict_7c,
    verdict_7e,
    verdict_7f,
)
from validation.stats import NullModel


def _synthetic_res(halted, halt_exit_row, n_test, sharpe, ret):
    """A minimal simulate_one-like result dict for classification."""
    trades = []
    if halted:
        trades.append({"entry_row": 0, "exit_row": halt_exit_row,
                       "exit_reason": "halt"})
    return {"halted": halted, "n_test_trades": n_test,
            "test_sharpe": sharpe, "test_return": ret,
            "trades": trades}


class TestClassifyRun(unittest.TestCase):
    BOUNDARY = 10178

    def test_halt_in_train(self):
        res = _synthetic_res(True, 5000, 0, 0.0, 0.0)
        cls = classify_run(res, self.BOUNDARY)
        self.assertEqual(cls["halt_location"], "train")
        self.assertEqual(cls["halt_row"], 5000)
        self.assertTrue(cls["zero_test_trades"])
        self.assertTrue(cls["lt40_test_trades"])
        self.assertFalse(cls["ge40_test_trades"])

    def test_halt_in_test(self):
        res = _synthetic_res(True, 12000, 8, -0.39, -0.02)
        cls = classify_run(res, self.BOUNDARY)
        self.assertEqual(cls["halt_location"], "test")
        self.assertEqual(cls["halt_row"], 12000)
        self.assertFalse(cls["zero_test_trades"])
        self.assertTrue(cls["lt40_test_trades"])

    def test_halt_exactly_on_boundary_is_test_halt(self):
        res = _synthetic_res(True, self.BOUNDARY, 1, 0.1, 0.01)
        cls = classify_run(res, self.BOUNDARY)
        self.assertEqual(cls["halt_location"], "test")

    def test_no_halt(self):
        res = _synthetic_res(False, None, 47, 0.19, 0.05)
        cls = classify_run(res, self.BOUNDARY)
        self.assertIsNone(cls["halt_location"])
        self.assertIsNone(cls["halt_row"])
        self.assertFalse(cls["zero_test_trades"])
        self.assertTrue(cls["ge40_test_trades"])


class TestZeroTradeDefinition(unittest.TestCase):
    def test_zero_test_trades_is_cash(self):
        # Even if the engine returned something else, the pre-registered
        # definition says: zero test trades -> Sharpe 0, return 0 %.
        res = _synthetic_res(True, 5000, 0, 99.0, 99.0)
        self.assertEqual(test_metrics(res), (0.0, 0.0))

    def test_positive_test_trades_use_engine_values(self):
        res = _synthetic_res(False, None, 47, 0.19, 0.05)
        self.assertEqual(test_metrics(res), (0.19, 0.05))


class TestPValueAndBonferroni(unittest.TestCase):
    def test_p_value_correction(self):
        self.assertAlmostEqual(p_value(0, 10000), 1.0 / 10001)
        # Original conditional result reproduces exactly.
        self.assertAlmostEqual(p_value(1477, 10000), 0.14778522147785222)
        self.assertAlmostEqual(p_value(1356, 10000), 0.1356864313568643)

    def test_bonferroni(self):
        self.assertAlmostEqual(bonferroni_p_adj(0.14778522147785222, 4),
                               0.5911408859114089)
        self.assertEqual(bonferroni_p_adj(0.5, 4), 1.0)
        self.assertAlmostEqual(bonferroni_p_adj(0.01, 7), 0.07)


class TestVerdicts(unittest.TestCase):
    def test_7c_significant_passes(self):
        self.assertEqual(verdict_7c(0.04, 0.35), "SPLNENE")

    def test_7c_nonsignificant_low_power_is_insufficient(self):
        self.assertEqual(verdict_7c(0.06, 0.35), "NEDOSTATOCNE DOKAZY")
        self.assertEqual(verdict_7c(0.1478, 0.3537), "NEDOSTATOCNE DOKAZY")

    def test_7c_nonsignificant_high_power_fails(self):
        self.assertEqual(verdict_7c(0.06, 0.9), "NESPLNENE")

    def test_7e_threshold(self):
        self.assertEqual(verdict_7e(0.049), "SPLNENE")
        self.assertEqual(verdict_7e(0.5911), "NESPLNENE")

    def test_7f_any_insufficient(self):
        self.assertEqual(
            verdict_7f({"7a": "NEDOSTATOCNE DOKAZY", "7b": "SPLNENE",
                        "7c": "SPLNENE", "7d": "NESPLNENE",
                        "7e": "NESPLNENE"}),
            "NEDOSTATOCNE DOKAZY")
        self.assertEqual(
            verdict_7f({"7a": "NESPLNENE", "7b": "NESPLNENE",
                        "7c": "SPLNENE", "7d": "NESPLNENE",
                        "7e": "NESPLNENE"}),
            "SPLNENE")


class TestEngineSemantics(unittest.TestCase):
    """Real NullModel, fixed seed: the engine must already behave as
    the pre-registered definitions say (flat cash after a halt)."""

    @classmethod
    def setUpClass(cls):
        cfg = load_config()
        cls.data, cls.boundary, _ = load_phase2_data(cfg)
        cls.null = NullModel(cls.data, cfg)
        cls.rng = np.random.default_rng(1)

    def _scan(self, predicate, cap=300):
        for _ in range(cap):
            res = self.null.simulate_one(self.rng, 158, self.boundary)
            if predicate(res):
                return res
        self.fail("no run of the required type found in the scan")

    def test_halt_in_train_is_flat_cash(self):
        res = self._scan(lambda r: r["halted"]
                         and r["trades"][-1]["exit_row"] < self.boundary)
        self.assertEqual(res["n_test_trades"], 0)
        self.assertEqual(res["test_sharpe"], 0.0)
        self.assertEqual(res["test_return"], 0.0)
        eq = res["equity"]
        # Flat from the last train day onward (cash, no open position).
        self.assertTrue(np.all(eq[self.boundary - 1:] == eq[self.boundary - 1]))

    def test_halt_in_test_is_liquidation_then_cash(self):
        res = self._scan(lambda r: r["halted"]
                         and r["trades"][-1]["exit_row"] >= self.boundary)
        halt_row = int(res["trades"][-1]["exit_row"])
        self.assertGreaterEqual(res["n_test_trades"], 1)
        eq = res["equity"]
        # Flat after the halt day: liquidation value, then cash.
        self.assertTrue(np.all(eq[halt_row:] == eq[halt_row]))
        b_eq = float(eq[self.boundary - 1])
        self.assertAlmostEqual(res["test_return"], eq[-1] / b_eq - 1.0)

    def test_zero_test_trades_means_flat_test_equity(self):
        res = self._scan(lambda r: r["n_test_trades"] == 0)
        self.assertEqual(res["test_sharpe"], 0.0)
        self.assertEqual(res["test_return"], 0.0)


class TestRunUnconditionalSmall(unittest.TestCase):
    """Structural property: exactly N attempts, zero discarded."""

    @classmethod
    def setUpClass(cls):
        cfg = load_config()
        cls.data, cls.boundary, _ = load_phase2_data(cfg)
        cls.null = NullModel(cls.data, cfg)

    def test_exactly_n_attempts_zero_discarded(self):
        out = run_unconditional(self.null, 158, self.boundary,
                                runs=20, seed=SEED_UNCONDITIONAL)
        c = out["counts"]
        self.assertEqual(c["total_runs"], 20)
        self.assertEqual(c["discarded"], 0)
        self.assertEqual(c["halted_train"] + c["halted_test"]
                         + c["completed_no_halt"], 20)
        self.assertEqual(c["lt40_test_trades"] + c["ge40_test_trades"], 20)
        self.assertEqual(len(out["sharpes"]), 20)
        self.assertEqual(len(out["returns"]), 20)
        self.assertEqual(len(out["test_trades"]), 20)
        # Zero-test-trade runs are exactly the runs with Sharpe 0
        # AND return 0 (flat cash by the pre-registered definition).
        zero_mask = out["test_trades"] == 0
        self.assertEqual(c["zero_test_trades"], int(np.sum(zero_mask)))
        self.assertTrue(np.all(out["sharpes"][zero_mask] == 0.0))
        self.assertTrue(np.all(out["returns"][zero_mask] == 0.0))
        self.assertEqual(c["zero_trade_engine_mismatch"], 0)

    def test_deterministic_small(self):
        a = run_unconditional(self.null, 158, self.boundary,
                              runs=50, seed=SEED_UNCONDITIONAL)
        b = run_unconditional(self.null, 158, self.boundary,
                              runs=50, seed=SEED_UNCONDITIONAL)
        np.testing.assert_array_equal(a["sharpes"], b["sharpes"])
        np.testing.assert_array_equal(a["returns"], b["returns"])
        self.assertEqual(a["counts"], b["counts"])


if __name__ == "__main__":
    unittest.main()
