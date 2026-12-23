#!/usr/bin/env python3
"""metrics.py (Phase 2).

Performance metrics for a backtest, computed from the equity curve
(in EUR, DatetimeIndex) and the closed trades.

Annualization:
- CAGR uses the REAL calendar time of the segment:
  years = (last_date - first_date).days / 365.25.
- Sharpe uses the standard 252 trading days per year (see below).
- total_return_pct: (final - initial) / initial * 100.
- cagr_pct: (final / initial) ** (1 / years) - 1; None when the equity
  curve has fewer than 2 points, years <= 0 or final equity <= 0.
- win_rate_pct: winning trades / all trades * 100 (0.0 with no trades).
- profit_factor: gross profit / |gross loss|; inf when there are wins and
  no losses; 0.0 with no trades.
- max_drawdown_pct: magnitude of the largest peak-to-trough fall of the
  equity curve, as a positive number (e.g. 8.5 means -8.5 %).
- sharpe: computed from the per-observation returns of the (trading-day)
  equity curve, r_i = equity[i] / equity[i-1] - 1, annualised with the
  standard 252 trading days per year:
  sharpe = (mean(r) - rf / 252) / std(r, ddof=1) * sqrt(252);
  0.0 when there are fewer than 2 returns or std == 0. NO forward-fill
  onto a calendar series and NO artificial daily returns are created:
  the series used here is a consistent daily (trading-day) series, so
  each observation is one real trading day. The risk-free rate rf is
  annual (fraction, e.g. 0.0).
- avg_win_eur / avg_loss_eur: mean P&L of winning / losing trades
  (avg_loss_eur is negative); 0.0 when the group is empty.
- avg_holding_days: mean holding time in calendar days; 0.0 with no trades.
- years: calendar years spanned by the equity curve.
- n_returns: number of trading-day returns (len(equity) - 1).
- obs_per_year: MEASURED number of observations per year
  (n_returns / years) — a consistency check against the 252 trading
  days per year used for the Sharpe annualization; it is NOT used as
  the annualization factor.
"""

from __future__ import annotations

import math

import pandas as pd

DAYS_PER_YEAR = 365.25
TRADING_DAYS_PER_YEAR = 252


def compute_metrics(
    equity: pd.Series,
    trades: pd.DataFrame,
    initial_capital: float,
    risk_free_rate: float = 0.0,
) -> dict:
    """Compute all metrics. ``equity`` is a EUR series with DatetimeIndex."""
    if initial_capital <= 0:
        raise ValueError("initial capital must be > 0")
    n_points = len(equity)
    final = float(equity.iloc[-1]) if n_points else float(initial_capital)
    total_return_pct = (final - initial_capital) / initial_capital * 100.0

    if n_points >= 2:
        years = (equity.index[-1] - equity.index[0]).days / DAYS_PER_YEAR
    else:
        years = 0.0

    if years > 0 and final > 0:
        cagr_pct = ((final / initial_capital) ** (1.0 / years) - 1.0) * 100.0
    else:
        cagr_pct = None

    # Trading-day returns: one observation = one real trading day.
    # No calendar reindexing, no forward-fill, no artificial returns.
    returns = equity.pct_change().dropna()
    n_returns = len(returns)
    obs_per_year = (n_returns / years) if years > 0 and n_returns > 0 else 0.0
    if n_returns >= 2:
        std = float(returns.std(ddof=1))
        if std > 0:
            sharpe = (
                (float(returns.mean()) - risk_free_rate / TRADING_DAYS_PER_YEAR)
                / std
                * math.sqrt(TRADING_DAYS_PER_YEAR)
            )
        else:
            sharpe = 0.0
    else:
        sharpe = 0.0

    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max
    max_drawdown_pct = float(-drawdown.min() * 100.0) if n_points else 0.0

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
        "n_days": int(n_points),
        "years": float(years),
        "n_returns": int(n_returns),
        "obs_per_year": float(obs_per_year),
    }
