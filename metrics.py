#!/usr/bin/env python3
"""metrics.py (Phase 2).

Performance metrics for a backtest, computed from the equity curve
(in EUR, DatetimeIndex) and the closed trades.

Annualization uses the REAL calendar time of the segment, not a fixed
252 trading days per year:
- years = (last_date - first_date).days / 365.25
- total_return_pct: (final - initial) / initial * 100.
- cagr_pct: (final / initial) ** (1 / years) - 1; None when the equity
  curve has fewer than 2 points, years <= 0 or final equity <= 0.
- win_rate_pct: winning trades / all trades * 100 (0.0 with no trades).
- profit_factor: gross profit / |gross loss|; inf when there are wins and
  no losses; 0.0 with no trades.
- max_drawdown_pct: magnitude of the largest peak-to-trough fall of the
  equity curve, as a positive number (e.g. 8.5 means -8.5 %).
- sharpe: the equity curve is first reindexed onto a REGULAR daily
  calendar series (date_range freq='D', forward-fill — the account value
  does not change on a non-trading day, because the position is held and
  valued at the last close). Daily returns r_i are computed on that
  calendar series and annualised with sqrt(365.25):
  sharpe = (mean(r) - rf / 365.25) / std(r, ddof=1) * sqrt(365.25);
  0.0 when there are fewer than 2 returns or std == 0. Irregular
  observation intervals are NEVER annualised as if they were equal time
  steps. The risk-free rate rf is annual (fraction, e.g. 0.0).
- avg_win_eur / avg_loss_eur: mean P&L of winning / losing trades
  (avg_loss_eur is negative); 0.0 when the group is empty.
- avg_holding_days: mean holding time in calendar days; 0.0 with no trades.
- years: calendar years spanned by the equity curve.
- n_returns: number of calendar daily returns (len(calendar series) - 1).
- obs_per_year: 365.25 (one observation per calendar day).
"""

from __future__ import annotations

import math

import pandas as pd

DAYS_PER_YEAR = 365.25


def _calendar_daily_returns(equity: pd.Series) -> pd.Series:
    """Daily returns on a REGULAR calendar series.

    The equity curve is reindexed onto ``date_range(freq='D')`` from the
    first to the last date and forward-filled: on a non-trading day the
    account value is unchanged (the position is held and valued at the
    last close), so the return of that day is 0. Returns are then the
    day-to-day percentage changes of this regular series. This is what
    makes the Sharpe annualization with sqrt(365.25) valid even when the
    raw observations are irregularly spaced (quarterly early data,
    weekends, holidays).
    """
    if len(equity) < 2:
        return pd.Series(dtype=float)
    cal_index = pd.date_range(
        start=equity.index[0], end=equity.index[-1], freq="D"
    )
    cal_equity = equity.reindex(cal_index).ffill()
    return cal_equity.pct_change().dropna()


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

    returns = _calendar_daily_returns(equity)
    n_returns = len(returns)
    obs_per_year = DAYS_PER_YEAR if n_returns > 0 else 0.0
    if n_returns >= 2:
        std = float(returns.std(ddof=1))
        if std > 0:
            sharpe = (
                (float(returns.mean()) - risk_free_rate / DAYS_PER_YEAR)
                / std
                * math.sqrt(DAYS_PER_YEAR)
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
