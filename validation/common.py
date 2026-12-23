#!/usr/bin/env python3
"""validation/common.py — shared helpers for the Phase 2 validation.

Everything in this module is written fresh for the validation; it does NOT
import ``backtest.py`` or ``metrics.py`` for the *independent* recomputation
(section 1b).  The original Phase 2 modules are used only to *load* the
data and to *run* the reference backtest (the object under validation),
exactly as ``run_phase2.py`` does — the validation never modifies them.

Metric methodology (from ``metrics.py`` / the plan, re-implemented here
independently so the recomputation is a real cross-check):
  - Sharpe from trading-day returns r_i = equity[i]/equity[i-1] - 1:
    Sharpe = (mean(r) - rf/252) / std(r, ddof=1) * sqrt(252), rf = 0.
    No forward-fill onto calendar days.
  - CAGR = (final/initial) ** (1/years) - 1, years = calendar days / 365.25.
  - Max drawdown = largest peak-to-trough fall of the equity curve.
"""

from __future__ import annotations

import json
import math
import os

import numpy as np
import pandas as pd

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SEED = 20261223

DAYS_PER_YEAR = 365.25
TRADING_DAYS_PER_YEAR = 252


# ---------------------------------------------------------------------------
# Loading the Phase 2 pipeline (same steps as run_phase2.py)
# ---------------------------------------------------------------------------

def load_config(path: str | None = None) -> dict:
    """Load config_phase2.json (all Phase 2 parameters, frozen)."""
    if path is None:
        path = os.path.join(PROJECT_ROOT, "config_phase2.json")
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def load_phase2_data(config: dict):
    """Replicate the run_phase2.py data pipeline.

    Returns ``(data, boundary_idx, info)`` where ``data`` is the joined
    frame (indicators + signals + as-of FX), ``boundary_idx`` is the first
    test row (70 % by row count) and ``info`` carries audit numbers.
    Imports the original Phase 2 modules for loading only.
    """
    from data_loader import load_fx, load_prices, merge_prices_fx_asof
    from indicators import add_indicators
    from strategy import generate_signals

    prices_path = os.path.join(PROJECT_ROOT, config["prices_file"])
    fx_path = os.path.join(PROJECT_ROOT, config["fx_file"])
    prices_all = load_prices(prices_path)
    fx = load_fx(fx_path)
    prices_full = prices_all[
        prices_all.index >= pd.Timestamp(str(config["data_start_date"]))
    ].copy()
    prices_full = add_indicators(
        prices_full,
        sma_fast=int(config["sma_fast"]),
        sma_slow=int(config["sma_slow"]),
        atr_window=int(config["atr_window"]),
    )
    prices_full = generate_signals(
        prices_full, fast_col="sma_fast", slow_col="sma_slow"
    )
    data, fx_stats = merge_prices_fx_asof(
        prices_full, fx, max_age_days=int(config["max_fx_age_days"])
    )
    n_records = len(data)
    boundary_idx = int(n_records * float(config["train_frac"]))
    boundary_idx = max(1, min(boundary_idx, n_records - 1))
    info = {
        "n_xau_total": int(len(prices_all)),
        "n_records": int(n_records),
        "start": str(data.index.min().date()),
        "end": str(data.index.max().date()),
        "boundary_idx": int(boundary_idx),
        "boundary_date": str(data.index[boundary_idx].date()),
        "fx_stats": {k: int(v) for k, v in fx_stats.items()},
    }
    return data, boundary_idx, info


def run_phase2_reference(config: dict, data: pd.DataFrame, boundary_idx: int):
    """Run the ORIGINAL backtest (backtest.run_backtest) — the reference.

    Returns the raw result dict and the (train, test) segment dicts from
    the original ``split_segments``.
    """
    from backtest import run_backtest, split_segments

    result = run_backtest(
        data, config, float(config["initial_capital_eur"]),
        boundary_idx=boundary_idx,
    )
    train, test = split_segments(result, boundary_idx)
    return result, train, test


# ---------------------------------------------------------------------------
# Independent metric implementations (fresh code, same methodology)
# ---------------------------------------------------------------------------

def sharpe_from_returns(returns, risk_free_rate: float = 0.0) -> float:
    """Annualised Sharpe from a 1-D array of trading-day returns."""
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 2:
        return 0.0
    std = float(np.std(r, ddof=1))
    if std <= 0:
        return 0.0
    return float(
        (float(np.mean(r)) - risk_free_rate / TRADING_DAYS_PER_YEAR)
        / std
        * math.sqrt(TRADING_DAYS_PER_YEAR)
    )


def sharpe_from_equity(equity: pd.Series, risk_free_rate: float = 0.0) -> float:
    """Sharpe from an equity curve (trading-day returns, no ffill)."""
    returns = equity.pct_change().dropna().to_numpy(dtype=float)
    return sharpe_from_returns(returns, risk_free_rate)


def cagr_from_equity(equity: pd.Series, initial: float) -> float | None:
    """CAGR from calendar days / 365.25, in PERCENT (as in metrics.py)."""
    if len(equity) < 2:
        return None
    years = (equity.index[-1] - equity.index[0]).days / DAYS_PER_YEAR
    final = float(equity.iloc[-1])
    if years <= 0 or final <= 0 or initial <= 0:
        return None
    return float(((final / initial) ** (1.0 / years) - 1.0) * 100.0)


def max_drawdown_pct(equity: pd.Series) -> float:
    """Largest peak-to-trough fall, as a positive percent number."""
    if len(equity) == 0:
        return 0.0
    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max
    return float(-drawdown.min() * 100.0)


def trade_stats(trades: pd.DataFrame) -> dict:
    """Win rate / profit factor / avg win-loss / avg holding from trades."""
    if trades is None or len(trades) == 0:
        return {
            "n_trades": 0,
            "win_rate_pct": 0.0,
            "profit_factor": 0.0,
            "avg_win_eur": 0.0,
            "avg_loss_eur": 0.0,
            "avg_holding_days": 0.0,
            "gross_profit_eur": 0.0,
            "gross_loss_eur": 0.0,
        }
    pnls = trades["pnl_eur"].astype(float)
    wins = pnls[pnls > 0]
    losses = pnls[pnls < 0]
    gross_profit = float(wins.sum())
    gross_loss = float(losses.sum())
    if gross_loss == 0.0:
        profit_factor = float("inf") if gross_profit > 0 else 0.0
    else:
        profit_factor = gross_profit / abs(gross_loss)
    return {
        "n_trades": int(len(trades)),
        "win_rate_pct": float(len(wins) / len(trades) * 100.0),
        "profit_factor": float(profit_factor),
        "avg_win_eur": float(wins.mean()) if len(wins) else 0.0,
        "avg_loss_eur": float(losses.mean()) if len(losses) else 0.0,
        "avg_holding_days": float(trades["holding_days"].astype(float).mean()),
        "gross_profit_eur": gross_profit,
        "gross_loss_eur": gross_loss,
    }


def segment_metrics(equity: pd.Series, trades: pd.DataFrame,
                    initial: float, risk_free_rate: float = 0.0) -> dict:
    """All segment metrics, computed independently (no metrics.py)."""
    final = float(equity.iloc[-1]) if len(equity) else float(initial)
    if len(equity) >= 2:
        years = (equity.index[-1] - equity.index[0]).days / DAYS_PER_YEAR
    else:
        years = 0.0
    out = {
        "initial_equity_eur": float(initial),
        "final_equity_eur": final,
        "total_return_pct": (final - initial) / initial * 100.0,
        "cagr_pct": cagr_from_equity(equity, initial),
        "sharpe": sharpe_from_equity(equity, risk_free_rate),
        "max_drawdown_pct": max_drawdown_pct(equity),
        "n_days": int(len(equity)),
        "years": float(years),
        "n_returns": int(len(equity) - 1) if len(equity) else 0,
    }
    out.update(trade_stats(trades))
    return out


# ---------------------------------------------------------------------------
# Independent train/test split (fresh code, same conventions as the report)
# ---------------------------------------------------------------------------

def split_segments_independent(equity: pd.Series, trades: pd.DataFrame,
                               boundary_idx: int, spread: float,
                               slippage: float, commission: float,
                               data: pd.DataFrame) -> tuple[dict, dict]:
    """Split a continuous run into train/test segments.

    Mirrors the report conventions without importing backtest.py:
    test equity starts with the boundary point (equity at the end of the
    last train day); trades are assigned by exit date; a cross-boundary
    trade's P&L is split at the boundary (pre-boundary part = unrealised
    liquidation value at the last train close, post-boundary part = rest).
    Returns ``(train, test)`` dicts with keys equity / trades / initial.
    """
    boundary_date = equity.index[boundary_idx]
    boundary_equity = float(equity.iloc[boundary_idx - 1])
    initial = float(equity.iloc[0]) if len(equity) else 0.0

    train_equity = equity.iloc[:boundary_idx]
    test_equity = pd.concat([
        pd.Series([boundary_equity], index=[equity.index[boundary_idx - 1]],
                  name="equity_eur", dtype=float),
        equity.iloc[boundary_idx:],
    ])

    if len(trades):
        train_trades = trades[trades["exit_date"] < boundary_date].copy()
        test_trades = trades[trades["exit_date"] >= boundary_date].copy()
    else:
        train_trades = trades.copy()
        test_trades = trades.copy()

    cross_detail: list[dict] = []
    if len(test_trades):
        cross_mask = test_trades["cross_boundary"].astype(bool) \
            if "cross_boundary" in test_trades.columns \
            else pd.Series(False, index=test_trades.index)
        for j in test_trades.index[cross_mask]:
            orig = trades.loc[j]
            b_close = float(data["Close"].iloc[boundary_idx - 1])
            b_fx = float(data["eurusd"].iloc[boundary_idx - 1])
            liq_price = b_close - spread / 2.0 - slippage
            unreal_eur = float(
                (liq_price - float(orig["entry_price"]))
                * float(orig["size_oz"]) / b_fx
                - 2.0 * commission / b_fx
            )
            unreal_usd = float(
                (liq_price - float(orig["entry_price"]))
                * float(orig["size_oz"]) - 2.0 * commission
            )
            post_eur = float(orig["pnl_eur"]) - unreal_eur
            post_usd = float(orig["pnl_usd"]) - unreal_usd
            test_trades.loc[j, "entry_date"] = boundary_date
            test_trades.loc[j, "entry_price"] = liq_price
            test_trades.loc[j, "pnl_eur"] = post_eur
            test_trades.loc[j, "pnl_usd"] = post_usd
            test_trades.loc[j, "holding_days"] = int(
                (orig["exit_date"] - boundary_date).days
            )
            cross_detail.append({
                "entry_date": orig["entry_date"],
                "exit_date": orig["exit_date"],
                "pnl_eur_full": float(orig["pnl_eur"]),
                "pnl_eur_pre": unreal_eur,
                "pnl_eur_post": post_eur,
                "pnl_usd_full": float(orig["pnl_usd"]),
                "pnl_usd_pre": unreal_usd,
                "pnl_usd_post": post_usd,
            })

    train = {
        "equity": train_equity,
        "trades": train_trades,
        "initial_equity_eur": initial,
        "start": str(train_equity.index.min().date()),
        "end": str(train_equity.index.max().date()),
        "n_rows": int(boundary_idx),
        "cross_boundary_detail": cross_detail,
    }
    test = {
        "equity": test_equity,
        "trades": test_trades,
        "initial_equity_eur": boundary_equity,
        "start": str(equity.index[boundary_idx].date()),
        "end": str(equity.index[-1].date()),
        "n_rows": int(len(equity) - boundary_idx),
        "cross_boundary_detail": cross_detail,
    }
    return train, test


def equity_at_entry(equity: pd.Series, entry_dates) -> np.ndarray:
    """Equity at the close of the signal day (last trading day before entry).

    ``entry_dates`` are trade entry dates; returns the equity value at the
    close of the trading day immediately before each entry date (the
    signal-day close the sizing used). For an entry on the first row the
    initial capital is returned.
    """
    idx = equity.index
    pos = idx.searchsorted(pd.DatetimeIndex(entry_dates), side="left") - 1
    values = np.empty(len(pos), dtype=float)
    for k, p in enumerate(pos):
        values[k] = float(equity.iloc[0]) if p < 0 else float(equity.iloc[p])
    return values
