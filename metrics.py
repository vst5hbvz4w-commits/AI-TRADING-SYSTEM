#!/usr/bin/env python3
"""metrics.py (Phase 2).

Performance metrics for a backtest, computed from the daily equity curve
(in EUR) and the closed trades.

- total_return_pct: (final - initial) / initial * 100.
- cagr_pct: annualized return with 252 trading days/year; None when the
  equity curve is empty or final equity <= 0.
- win_rate_pct: winning trades / all trades * 100 (0.0 with no trades).
- profit_factor: gross profit / |gross loss|; inf when there are wins and
  no losses; 0.0 with no trades.
- max_drawdown_pct: magnitude of the largest peak-to-trough fall of the
  equity curve, as a positive number (e.g. 8.5 means -8.5 %).
- sharpe: mean(daily returns) / std(daily returns) * sqrt(252), rf = 0;
  0.0 when there are fewer than 2 returns or std == 0.
- avg_win_eur / avg_loss_eur: mean P&L of winning / losing trades
  (avg_loss_eur is negative); 0.0 when the group is empty.
- avg_holding_days: mean holding time in calendar days; 0.0 with no trades.
"""

from __future__ import annotations

import math

import pandas as pd

TRADING_DAYS_PER_YEAR = 252


def compute_metrics(
    equity: pd.Series,
    trades: pd.DataFrame,
    initial_capital: float,
    trading_days_per_year: int = TRADING_DAYS_PER_YEAR,
    risk_free_rate: float = 0.0,
) -> dict:
    """Compute all metrics. ``equity`` is a daily EUR series, one value/row."""
    if initial_capital <= 0:
        raise ValueError("initial capital must be > 0")
    n_days = len(equity)
    final = float(equity.iloc[-1]) if n_days else float(initial_capital)
    total_return_pct = (final - initial_capital) / initial_capital * 100.0

    if n_days > 0 and final > 0:
        cagr_pct = (
            (final / initial_capital) ** (trading_days_per_year / n_days) - 1.0
        ) * 100.0
    else:
        cagr_pct = None

    returns = equity.pct_change().dropna()
    if len(returns) >= 2 and float(returns.std()) > 0:
        sharpe = (
            (float(returns.mean()) - risk_free_rate / trading_days_per_year)
            / float(returns.std())
            * math.sqrt(trading_days_per_year)
        )
    else:
        sharpe = 0.0

    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max
    max_drawdown_pct = float(-drawdown.min() * 100.0) if n_days else 0.0

    n_trades = len(trades)
    if n_trades:
        pnls = trades["pnl_eur"].astype(float)
        wins = pnls[pnls > 0]
        losses = pnls[pnls < 0]
        win_rate_pct = float(len(wins) / n_trades * 100.0)
        gross_profit = float(wins.sum())
        gross_loss = float(losses.sum())  # negative or zero
        if gross_loss == 0.0:
            profit_factor = float("inf") if gross_profit > 0 else 0.0
        else:
            profit_factor = gross_profit / abs(gross_loss)
        avg_win_eur = float(wins.mean()) if len(wins) else 0.0
        avg_loss_eur = float(losses.mean()) if len(losses) else 0.0
        avg_holding_days = float(trades["holding_days"].astype(float).mean())
    else:
        win_rate_pct = 0.0
        profit_factor = 0.0
        avg_win_eur = 0.0
        avg_loss_eur = 0.0
        avg_holding_days = 0.0

    return {
        "total_return_pct": float(total_return_pct),
        "cagr_pct": cagr_pct,
        "win_rate_pct": float(win_rate_pct),
        "profit_factor": float(profit_factor),
        "max_drawdown_pct": float(max_drawdown_pct),
        "sharpe": float(sharpe),
        "n_trades": int(n_trades),
        "avg_win_eur": float(avg_win_eur),
        "avg_loss_eur": float(avg_loss_eur),
        "avg_holding_days": float(avg_holding_days),
        "final_equity_eur": float(final),
        "n_days": int(n_days),
    }
