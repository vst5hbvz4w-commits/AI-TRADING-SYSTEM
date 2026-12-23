#!/usr/bin/env python3
"""run_phase2.py (Phase 2) — entry point.

Pipeline:
  1. Load config_phase2.json (all Phase 2 parameters).
  2. Load spot XAU/USD daily OHLC + EUR/USD daily closes, merge by date.
  3. Compute indicators (SMA, ATR) on the FULL series, then signals.
     (Indicators at day t use only data up to day t, so computing them
     before the split introduces no lookahead.)
  4. Chronological split: 70 % train / 30 % test by row count.
  5. Backtest both parts with IDENTICAL parameters (no tuning on test).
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

from backtest import chronological_split, run_backtest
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
    "trading_days_per_year",
    "risk_free_rate",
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

    train_df, test_df = chronological_split(data, float(config["train_frac"]))
    initial = float(config["initial_capital_eur"])

    train_result = run_backtest(train_df, config, initial)
    test_result = run_backtest(test_df, config, initial)

    train_metrics = compute_metrics(
        train_result["equity"],
        train_result["trades"],
        initial,
        trading_days_per_year=int(config["trading_days_per_year"]),
        risk_free_rate=float(config["risk_free_rate"]),
    )
    test_metrics = compute_metrics(
        test_result["equity"],
        test_result["trades"],
        initial,
        trading_days_per_year=int(config["trading_days_per_year"]),
        risk_free_rate=float(config["risk_free_rate"]),
    )

    data_info = {
        "start": str(data.index.min().date()),
        "end": str(data.index.max().date()),
        "n_records": n_records,
        "dropped_fx_dates": int(dropped_fx_dates),
    }
    train = {
        "metrics": train_metrics,
        "trades": train_result["trades"],
        "start": str(train_df.index.min().date()),
        "end": str(train_df.index.max().date()),
        "n_rows": len(train_df),
    }
    test = {
        "metrics": test_metrics,
        "trades": test_result["trades"],
        "start": str(test_df.index.min().date()),
        "end": str(test_df.index.max().date()),
        "n_rows": len(test_df),
    }

    text = generate_report(config, data_info, train, test)
    if args.output:
        write_report(args.output, text)
        print(f"Report written to {args.output}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
