#!/usr/bin/env python3
"""validation/params.py — parameter sensitivity (plan section 6).

Six neighbouring variants, exactly one parameter changed at a time,
everything else at the original values.  Indicators / signals are
recomputed with the existing modules (add_indicators, generate_signals)
and the runs use the original backtest.run_backtest.  No optimisation,
no best-variant selection; the frozen parameters stay (20, 50) and
1.5x ATR whatever the outcome.

Variants:
  SMA (15, 40), (25, 60), (10, 30), (30, 60) — original (20, 50);
  stop 1.0x ATR, 2.0x ATR — original 1.5x ATR.
Risk per trade (0.25 %) never changes — it is a risk budget, not a
strategy parameter.
"""

from __future__ import annotations

import copy

import pandas as pd

from validation.common import segment_metrics, split_segments_independent

VARIANTS = [
    {"name": "SMA(15,40)", "sma_fast": 15, "sma_slow": 40, "stop_atr_mult": 1.5},
    {"name": "SMA(25,60)", "sma_fast": 25, "sma_slow": 60, "stop_atr_mult": 1.5},
    {"name": "SMA(10,30)", "sma_fast": 10, "sma_slow": 30, "stop_atr_mult": 1.5},
    {"name": "SMA(30,60)", "sma_fast": 30, "sma_slow": 60, "stop_atr_mult": 1.5},
    {"name": "stop 1,0x ATR", "sma_fast": 20, "sma_slow": 50, "stop_atr_mult": 1.0},
    {"name": "stop 2,0x ATR", "sma_fast": 20, "sma_slow": 50, "stop_atr_mult": 2.0},
]

ORIGINAL = {"name": "povodne (20,50), 1,5x ATR", "sma_fast": 20,
            "sma_slow": 50, "stop_atr_mult": 1.5}


def run_variant(data: pd.DataFrame, config: dict, boundary_idx: int,
                variant: dict) -> dict:
    """One variant run: recompute indicators/signals, run the original
    backtest, split and compute metrics with the independent code."""
    from backtest import run_backtest
    from indicators import add_indicators
    from strategy import generate_signals

    frame = add_indicators(
        data, sma_fast=int(variant["sma_fast"]),
        sma_slow=int(variant["sma_slow"]),
        atr_window=int(config["atr_window"]),
    )
    frame = generate_signals(frame, fast_col="sma_fast", slow_col="sma_slow")
    cfg = copy.deepcopy(config)
    cfg["stop_atr_mult"] = float(variant["stop_atr_mult"])
    result = run_backtest(
        frame, cfg, float(config["initial_capital_eur"]),
        boundary_idx=boundary_idx,
    )
    train, test = split_segments_independent(
        result["equity"], result["trades"], boundary_idx,
        float(config["spread_usd"]), float(config["slippage_usd"]),
        float(config["commission_usd"]), frame,
    )
    rf = float(config["risk_free_rate"])
    return {
        "name": variant["name"],
        "sma_fast": int(variant["sma_fast"]),
        "sma_slow": int(variant["sma_slow"]),
        "stop_atr_mult": float(variant["stop_atr_mult"]),
        "train": segment_metrics(train["equity"], train["trades"],
                                 train["initial_equity_eur"], rf),
        "test": segment_metrics(test["equity"], test["trades"],
                                test["initial_equity_eur"], rf),
    }


def run_all_variants(data: pd.DataFrame, config: dict,
                     boundary_idx: int) -> list[dict]:
    """Original + 6 neighbouring variants (7 runs)."""
    rows = [run_variant(data, config, boundary_idx, ORIGINAL)]
    for variant in VARIANTS:
        rows.append(run_variant(data, config, boundary_idx, variant))
    return rows
