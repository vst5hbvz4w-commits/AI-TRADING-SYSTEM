#!/usr/bin/env python3
"""run_phase2.py (Phase 2) — entry point.

Pipeline:
  1. Load config_phase2.json (all Phase 2 parameters).
  2. Load the spot XAU/USD daily OHLC history and the EUR/USD daily
     closes. Keep ONLY the consistent daily period: XAU rows with date
     >= config["data_start_date"] (1970-01-01; see the frequency audit
     in the report). Older data (quarterly 1793-1967, monthly 1968,
     transitional 1969) is NOT used — not even for indicator warm-up.
  3. Compute indicators (SMA, ATR) and signals on the DAILY series
     only, before any FX join. (Indicators at day t use only data up to
     day t, so computing them before the split introduces no lookahead.
     SMA(20)/SMA(50)/ATR(14) are 20/50/14 trading-day observations of
     the daily series; the first 50 rows are warm-up, SMA(50) is NaN
     there and produces no signals.)
  4. Attach EUR/USD with a BACKWARD as-of join: each XAU date gets the
     last available PREVIOUS FX close (never a future one), at most
     max_fx_age_days old. XAU dates without a usable FX rate are dropped
     and counted. The backtest then runs on the joined subset.
  5. ONE continuous backtest over the joined series with boundary_idx =
     the first test row (70 % train / 30 % test by row count). A signal
     from the last train day executes on the first test day and a position
     carries across the boundary; only the evaluation (drawdown peak,
     halt, daily-loss pause) resets there.
  6. Split the continuous run into train/test segments for evaluation
     (trades by exit date; a cross-boundary trade's P&L is split at the
     boundary so test metrics only see the post-boundary part; test
     initial equity == train final equity).
  7. Print the Markdown report to stdout; write it to a file only when
     --output is given (by default nothing is written).

Usage:
  python3 run_phase2.py [--config config_phase2.json] [--output report.md]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backtest import run_backtest, split_segments
from data_loader import load_fx, load_prices, merge_prices_fx_asof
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
    "max_fx_age_days",
    "data_start_date",
]


def filter_from_date(df: pd.DataFrame, start_date: str) -> pd.DataFrame:
    """Keep only rows with date >= ``start_date`` (the daily-era cutoff).

    Used to drop the pre-daily history (quarterly/monthly observations)
    BEFORE any indicator is computed, so SMA/ATR see only trading days.
    """
    return df[df.index >= pd.Timestamp(str(start_date))].copy()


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

    # 1. XAU history, cut to the consistent daily period FIRST, then
    #    indicators + signals on the DAILY series only.
    prices_all = load_prices(prices_path)
    fx = load_fx(fx_path)
    n_xau_total = len(prices_all)
    prices_full = filter_from_date(prices_all, str(config["data_start_date"]))
    n_dropped_cutoff = n_xau_total - len(prices_full)
    prices_full = add_indicators(
        prices_full,
        sma_fast=int(config["sma_fast"]),
        sma_slow=int(config["sma_slow"]),
        atr_window=int(config["atr_window"]),
    )
    prices_full = generate_signals(
        prices_full, fast_col="sma_fast", slow_col="sma_slow"
    )
    first_sma50 = prices_full["sma_slow"].first_valid_index()

    # 2. Backward as-of FX join (last PREVIOUS close, max age enforced).
    data, fx_stats = merge_prices_fx_asof(
        prices_full, fx, max_age_days=int(config["max_fx_age_days"])
    )
    n_records = len(data)
    print(
        f"Loaded {n_xau_total} XAU rows "
        f"({prices_all.index.min().date()} to "
        f"{prices_all.index.max().date()}), kept {len(prices_full)} rows "
        f"from {config['data_start_date']} (dropped {n_dropped_cutoff} "
        f"pre-daily rows), joined {n_records} rows "
        f"({data.index.min().date()} to {data.index.max().date()}); "
        f"dropped no-FX={fx_stats['dropped_no_fx']}, "
        f"stale-FX={fx_stats['dropped_stale_fx']}, "
        f"max FX age used={fx_stats['max_fx_age_days_used']}d",
        file=sys.stderr,
    )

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
        "data_start_date": str(config["data_start_date"]),
        "xau_rows_total": int(n_xau_total),
        "xau_rows_before_cutoff": int(n_dropped_cutoff),
        "warmup_first_sma50": (
            str(first_sma50.date()) if first_sma50 is not None else "n/a"
        ),
        "full_xau_start": str(prices_all.index.min().date()),
        "full_xau_end": str(prices_all.index.max().date()),
        "full_xau_rows": int(len(prices_full)),
        "fx_start": str(fx.index.min().date()),
        "fx_end": str(fx.index.max().date()),
        "fx_rows": int(len(fx)),
        "dropped_no_fx": int(fx_stats["dropped_no_fx"]),
        "dropped_stale_fx": int(fx_stats["dropped_stale_fx"]),
        "max_fx_age_days": int(fx_stats["max_fx_age_days"]),
        "max_fx_age_days_used": int(fx_stats["max_fx_age_days_used"]),
    }

    text = generate_report(config, data_info, train, test, result["boundary"])
    if args.output:
        write_report(args.output, text)
        print(f"Report written to {args.output}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
