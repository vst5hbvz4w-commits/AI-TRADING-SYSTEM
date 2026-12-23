#!/usr/bin/env python3
"""validation/sensitivity.py — cost sensitivity (plan section 4).

Fixed grid (no points added after seeing results):
  spread:  0.35 / 0.70 / 1.00 / 2.00 USD
  slippage: 0.10 / 0.20 / 0.50 USD per side
  holding cost: 0 / 0.5 % / 1 % / 2 % p.a. (calendar days, incl. weekends)
  -> 4 x 3 x 4 = 48 runs.
Named scenarios (each one run, all other parameters unchanged):
  ETF:       spread 1.00, slippage 0.20, TER 0.40 % p.a.
  CFD:       spread 1.00, slippage 0.20, financing 2.00 % p.a.
  Combined:  spread 1.00, slippage 0.20, holding 1.00 % p.a.
             (model scenario, not a model of a specific broker).
All runs use the validation engine (validation/engine.py), which at
zero holding cost reproduces the original backtest exactly.
Holding costs are the ETF TER / CFD financing approximation: 0.5 % p.a.
~ a cheap ETF, 1-2 % p.a. ~ a CFD with margin.
"""

from __future__ import annotations

import copy

import pandas as pd

from validation.common import segment_metrics, split_segments_independent
from validation.engine import run_validation_backtest

SPREADS = [0.35, 0.70, 1.00, 2.00]
SLIPPAGES = [0.10, 0.20, 0.50]
HOLDING_RATES = [0.0, 0.005, 0.01, 0.02]

NAMED_SCENARIOS = {
    "ETF": {"spread": 1.00, "slippage": 0.20, "holding_rate": 0.004},
    "CFD": {"spread": 1.00, "slippage": 0.20, "holding_rate": 0.02},
    "Kombinovany": {"spread": 1.00, "slippage": 0.20, "holding_rate": 0.01},
}


def _run_one(data: pd.DataFrame, config: dict, boundary_idx: int,
             spread: float, slippage: float, holding_rate: float) -> dict:
    cfg = copy.deepcopy(config)
    cfg["spread_usd"] = float(spread)
    cfg["slippage_usd"] = float(slippage)
    result = run_validation_backtest(
        data, cfg, float(config["initial_capital_eur"]),
        boundary_idx=boundary_idx, holding_cost_rate_pa=float(holding_rate),
    )
    train, test = split_segments_independent(
        result["equity"], result["trades"], boundary_idx,
        float(spread), float(slippage), float(config["commission_usd"]), data,
    )
    rf = float(config["risk_free_rate"])
    train_m = segment_metrics(train["equity"], train["trades"],
                              train["initial_equity_eur"], rf)
    test_m = segment_metrics(test["equity"], test["trades"],
                            test["initial_equity_eur"], rf)
    return {
        "spread": float(spread),
        "slippage": float(slippage),
        "holding_rate_pa": float(holding_rate),
        "train": train_m,
        "test": test_m,
        "holding_cost_total_eur": result["holding_cost_total_eur"],
        "n_trades": int(len(result["trades"])),
        "halted_train": any(
            e["kind"] == "max_drawdown" and e["segment"] == "train"
            for e in result["limit_events"]),
        "halted_test": any(
            e["kind"] == "max_drawdown" and e["segment"] == "test"
            for e in result["limit_events"]),
    }


def run_cost_grid(data: pd.DataFrame, config: dict,
                  boundary_idx: int) -> list[dict]:
    """All 48 grid runs (spread x slippage x holding cost)."""
    rows = []
    for spread in SPREADS:
        for slippage in SLIPPAGES:
            for rate in HOLDING_RATES:
                rows.append(_run_one(data, config, boundary_idx,
                                     spread, slippage, rate))
    return rows


def run_named_scenarios(data: pd.DataFrame, config: dict,
                        boundary_idx: int) -> dict[str, dict]:
    """The three named stress scenarios."""
    return {
        name: _run_one(data, config, boundary_idx, spec["spread"],
                       spec["slippage"], spec["holding_rate"])
        for name, spec in NAMED_SCENARIOS.items()
    }


def breakeven(rows: list[dict], dim: str, base: dict) -> dict:
    """First grid value in one dimension (others at base) where the test
    return turns negative; a bracket when it happens between two grid
    points, or 'above grid' when the test stays positive throughout."""
    values = sorted({r[dim] for r in rows})
    prev = None
    for value in values:
        match = [r for r in rows
                 if r[dim] == value
                 and all(r[k] == base[k] for k in base if k != dim)]
        if not match:
            continue
        ret = match[0]["test"]["total_return_pct"]
        if ret < 0:
            return {
                "dimension": dim,
                "breakeven_below": float(value),
                "last_positive": (float(prev) if prev is not None else None),
                "test_return_at_breakeven": float(ret),
            }
        prev = value
    return {
        "dimension": dim,
        "breakeven_below": None,
        "last_positive": float(prev) if prev is not None else None,
        "test_return_at_breakeven": None,
        "note": "test stays positive across the whole grid",
    }
