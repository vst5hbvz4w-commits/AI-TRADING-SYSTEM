#!/usr/bin/env python3
"""run_phase2.py (Phase 2) — entry point.

Pipeline:
  1. Load config_phase2.json (all Phase 2 parameters).
  2. Load spot XAU/USD daily OHLC + EUR/USD daily closes, merge by date.
  3. Compute indicators (SMA, ATR) on the FULL series, then signals.
     (Indicators at day t use only data up to day t, so computing them
     before the split introduces no lookahead.)
  4. ONE continuous backtest over the whole series with boundary_idx =
     the first test row (70 % train / 30 % test by row count). A signal
     from the last train day executes on the first test day and a position
     carries across the boundary; only the evaluation (drawdown peak,
     halt, daily-loss pause) resets there.
  5. Split the continuous run into train/test segments for evaluation
     (trades by exit date; test initial equity == train final equity).
  6. Print the Markdown report to stdout; write it to a file only when
     --output is given (by default nothing is written).

Usage:
  python3 run_phase2.py [--config config_phase2.json] [--output report.md]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backtest import run_backtest, split_segments
from data_loader import load_fx, load_prices, merge_prices_fx
from indicators import add_indicators
from metrics import compute_metrics
from report import generate_report, write_report
from strategy import generate_signals

REQUIRED_CONFIG_KEYS = [
    "symbol",
    "instrument",
    "source",
    "prices_file",
    "fx_file",
    "initial_capital_eur",
    "risk_per_trade_pct",
    "sma_fast",
    "sma_slow",
    "atr_window",
    "stop_atr_mult",
    "spread_usd",
    "slippage_usd",
    "commission_usd",
    "train_frac",
    "risk_free_rate",
    "max_drawdown_pct",
    "daily_loss_limit_pct",
]


def resolve(path: str, base: str) -> str:
    """Resolve ``path`` relative to ``base`` unless it is absolute."""
    return path if os.path.isabs(path) else os.path.join(base, path)


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        config = json.load(handle)
    missing = [k for k in REQUIRED_CONFIG_KEYS if k not in config]
    if missing:
        raise ValueError(f"config {path}: missing keys: {missing}")
    return config


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Phase 2: gold backtest")
    here = os.path.dirname(os.path.abspath(__file__))
    parser.add_argument(
        "--config",
        default=os.path.join(here, "config_phase2.json"),
        help="path to config_phase2.json",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="optional path to write the Markdown report to",
    )
    args = parser.parse_args(argv)

    config = load_config(args.config)
    prices_path = resolve(config["prices_file"], here)
    fx_path = resolve(config["fx_file"], here)

    prices = load_prices(prices_path)
    fx = load_fx(fx_path)
    dropped_fx_dates = len(prices) - len(prices.index.intersection(fx.index))
    data = merge_prices_fx(prices, fx)
    n_records = len(data)
    print(f"Loaded {n_records} merged rows "
          f"({data.index.min().date()} to {data.index.max().date()})",
          file=sys.stderr)

    data = add_indicators(
        data,
        sma_fast=int(config["sma_fast"]),
        sma_slow=int(config["sma_slow"]),
        atr_window=int(config["atr_window"]),
    )
    data = generate_signals(data, fast_col="sma_fast", slow_col="sma_slow")

    boundary_idx = int(n_records * float(config["train_frac"]))
    boundary_idx = max(1, min(boundary_idx, n_records - 1))
    initial = float(config["initial_capital_eur"])

    result = run_backtest(data, config, initial, boundary_idx=boundary_idx)
    train, test = split_segments(result, boundary_idx)

    train["metrics"] = compute_metrics(
        train["equity"],
        train["trades"],
        train["initial_equity_eur"],
        risk_free_rate=float(config["risk_free_rate"]),
    )
    test["metrics"] = compute_metrics(
        test["equity"],
        test["trades"],
        test["initial_equity_eur"],
        risk_free_rate=float(config["risk_free_rate"]),
    )

    data_info = {
        "start": str(data.index.min().date()),
        "end": str(data.index.max().date()),
        "n_records": n_records,
        "dropped_fx_dates": int(dropped_fx_dates),
    }

    text = generate_report(config, data_info, train, test, result["boundary"])
    if args.output:
        write_report(args.output, text)
        print(f"Report written to {args.output}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
