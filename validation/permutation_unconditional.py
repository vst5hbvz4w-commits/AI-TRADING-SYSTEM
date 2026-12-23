#!/usr/bin/env python3
"""validation/permutation_unconditional.py — UNCONDITIONAL permutation
null model (fix of the conditional model from validation report v1).

PROBLEM (found by the independent review of the validation results):
the original permutation test (``validation.stats.NullModel.run``)
sampled until 10 000 VALID runs were collected, where VALID meant
>= 40 of 44 test trades. Runs that hit the 8 % drawdown halt in
training (55.4 % of attempts) or had < 40 test trades were
DISCARDED — 13 665 of 23 665 attempts (57.7 %). The reported
p = 0.1478 is therefore CONDITIONAL on surviving training without
a halt and on reaching >= 40 test trades. It must NOT be quoted as
the (unconditional) probability that random entry timing beats the
strategy.

FIX (this module): exactly 10 000 attempts, NO discarding. Every
sampled run counts. The sampling engine is UNCHANGED
(``NullModel.simulate_one`` — same entry sampling, same exits,
same costs, same sizing, same limits, same halt/pause semantics);
the ONLY change is the stopping/validity rule.

PRE-REGISTERED DEFINITIONS (stated here BEFORE the first run):
  * Halt before the test (halt day < boundary_idx): the test
    account stays in cash — test return 0 %, test Sharpe 0.
    (The engine already yields exactly 0.0 / 0.0 in this case,
    because the equity curve is flat after the halt; verified
    by unit test. The definition is applied explicitly anyway.)
  * Halt during the test (halt day >= boundary_idx): the result
    is counted up to liquidation — the open position is closed
    at the halt day's close, equity is frozen at the
    liquidation value — and cash afterwards (no further trades).
    (This is exactly what the engine does: after a halt it
    breaks out of the entry loop and the equity curve stays
    flat at the post-liquidation value.)
  * Zero test trades: test Sharpe = 0 and test return = 0 %
    (flat cash equity, zero mean return). This is a DEFINITION,
    stated here before any computation.
  * p-values from ALL 10 000 runs: p = (k + 1) / (B + 1),
    B = 10 000, k = number of runs with test Sharpe >= the
    observed test Sharpe (0.3408), and analogously for the
    test return (>= +10.17 %).

The original CONDITIONAL result (p = 0.1478) is kept as a separate
DIAGNOSTIC figure in the new report and is clearly labelled
CONDITIONAL — it is not the result of this test.

Fixed seed SEED_UNCONDITIONAL = 20261224 (different from the
original run's seed 20261223, so it is unambiguous that this is a
new test). Deterministic order; no timestamps in the output.
"""

from __future__ import annotations

import math

import numpy as np

SEED_UNCONDITIONAL = 20261224


# ---------------------------------------------------------------------------
# Per-run classification
# ---------------------------------------------------------------------------

def classify_run(res: dict, boundary_idx: int) -> dict:
    """Classify one null run by halt location and test-trade count.

    ``res`` is the dict returned by ``NullModel.simulate_one``.
    The halt trade (if any) is always the last executed trade
    (the engine breaks out of the entry loop on a halt).
    """
    trades = res["trades"]
    halt_location = None
    halt_row = None
    if res["halted"]:
        halt_trade = trades[-1]
        assert halt_trade["exit_reason"] == "halt", (
            "halted run must end with a halt trade, got "
            f"{halt_trade['exit_reason']!r}")
        halt_row = int(halt_trade["exit_row"])
        halt_location = "train" if halt_row < boundary_idx else "test"
    n_test = int(res["n_test_trades"])
    return {
        "halted": bool(res["halted"]),
        "halt_location": halt_location,
        "halt_row": halt_row,
        "n_test_trades": n_test,
        "zero_test_trades": n_test == 0,
        "lt40_test_trades": n_test < 40,
        "ge40_test_trades": n_test >= 40,
    }


def test_metrics(res: dict) -> tuple[float, float]:
    """Test Sharpe / test return of one run, by the pre-registered
    definition: with zero test trades the test account is flat cash,
    so Sharpe = 0.0 and return = 0.0. Otherwise the engine's values
    (liquidation-value equity, same Sharpe methodology as the report:
    daily returns, sqrt(252), rf = 0, ddof = 1).
    """
    if int(res["n_test_trades"]) == 0:
        return 0.0, 0.0
    return float(res["test_sharpe"]), float(res["test_return"])


# ---------------------------------------------------------------------------
# Unconditional run: exactly ``runs`` attempts, zero discarded
# ---------------------------------------------------------------------------

def run_unconditional(null_model, target_total: int, boundary_idx: int,
                      runs: int = 10000,
                      seed: int = SEED_UNCONDITIONAL) -> dict:
    """Run the unconditional permutation test.

    Returns counts (and shares) for every run type, the p-values
    against the observed test Sharpe / return, and distribution
    summaries. ``runs`` is the EXACT number of attempts; nothing
    is discarded.
    """
    rng = np.random.default_rng(seed)
    sharpes = np.empty(runs, dtype=float)
    returns = np.empty(runs, dtype=float)
    counts = {
        "total_runs": int(runs),
        "discarded": 0,
        "halted_train": 0,
        "halted_test": 0,
        "completed_no_halt": 0,
        "zero_test_trades": 0,
        "lt40_test_trades": 0,
        "ge40_test_trades": 0,
        "halted_train_zero_test_trades": 0,
        "halted_test_lt40_test_trades": 0,
        "zero_trade_engine_mismatch": 0,
    }
    test_counts = np.empty(runs, dtype=int)
    for i in range(runs):
        res = null_model.simulate_one(rng, target_total, boundary_idx)
        cls = classify_run(res, boundary_idx)
        if cls["halted"]:
            if cls["halt_location"] == "train":
                counts["halted_train"] += 1
                if cls["zero_test_trades"]:
                    counts["halted_train_zero_test_trades"] += 1
            else:
                counts["halted_test"] += 1
                if cls["lt40_test_trades"]:
                    counts["halted_test_lt40_test_trades"] += 1
        else:
            counts["completed_no_halt"] += 1
        if cls["zero_test_trades"]:
            counts["zero_test_trades"] += 1
            # The engine must already yield 0.0 / 0.0 here; the
            # definition in test_metrics() is applied regardless.
            if float(res["test_sharpe"]) != 0.0 \
                    or float(res["test_return"]) != 0.0:
                counts["zero_trade_engine_mismatch"] += 1
        if cls["lt40_test_trades"]:
            counts["lt40_test_trades"] += 1
        else:
            counts["ge40_test_trades"] += 1
        test_counts[i] = cls["n_test_trades"]
        s, r = test_metrics(res)
        sharpes[i] = s
        returns[i] = r
    return {
        "counts": counts,
        "shares": {k: (v / runs if isinstance(v, int) else v)
                   for k, v in counts.items() if k != "total_runs"},
        "test_trades_median": float(np.median(test_counts)),
        "test_trades_min": int(np.min(test_counts)),
        "test_trades_max": int(np.max(test_counts)),
        "test_trades_mean": float(np.mean(test_counts)),
        "sharpe_median": float(np.median(sharpes)),
        "sharpe_mean": float(np.mean(sharpes)),
        "sharpe_p95": float(np.percentile(sharpes, 95)),
        "sharpe_min": float(np.min(sharpes)),
        "sharpe_max": float(np.max(sharpes)),
        "return_median": float(np.median(returns)),
        "return_mean": float(np.mean(returns)),
        "return_p95": float(np.percentile(returns, 95)),
        "return_min": float(np.min(returns)),
        "return_max": float(np.max(returns)),
        "test_trades": test_counts,
        "sharpes": sharpes,
        "returns": returns,
    }


def p_value(k: int, b: int) -> float:
    """Finite-simulation correction: p = (k + 1) / (B + 1)."""
    return float((int(k) + 1) / (int(b) + 1))


def bonferroni_p_adj(p: float, n_trials: int) -> float:
    """Bonferroni: p_adj = min(1, N * p)."""
    return float(min(1.0, float(n_trials) * float(p)))


# ---------------------------------------------------------------------------
# Verdicts for 7c / 7e / 7f under the unconditional test
# ---------------------------------------------------------------------------

def verdict_7c(p_sharpe: float, power: float) -> str:
    """7c: p < 0.05 -> SPLNENE. Otherwise the low-power trigger (c)
    applies (non-significant result at power < 0.8 ->
    NEDOSTATOCNE DOKAZY). The old shortfall trigger (> 5 % of runs
    below 90 % of the target) belonged to the CONDITIONAL design
    (it flagged the validity rule); in the unconditional design
    there is no discarding and no shortfall, so it does not apply.
    """
    if p_sharpe < 0.05:
        return "SPLNENE"
    if power < 0.8:
        return "NEDOSTATOCNE DOKAZY"
    return "NESPLNENE"


def verdict_7e(p_adj: float) -> str:
    """7e: straight threshold check, p_adj < 0.05."""
    return "SPLNENE" if p_adj < 0.05 else "NESPLNENE"


def verdict_7f(verdicts_7a_to_7e: dict) -> str:
    """7f: NEDOSTATOCNE DOKAZY if any control in part 7 is marked
    NEDOSTATOCNE DOKAZY, else SPLNENE."""
    if any(v == "NEDOSTATOCNE DOKAZY"
           for v in verdicts_7a_to_7e.values()):
        return "NEDOSTATOCNE DOKAZY"
    return "SPLNENE"
