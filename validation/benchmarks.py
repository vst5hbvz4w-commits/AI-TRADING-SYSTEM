#!/usr/bin/env python3
"""validation/benchmarks.py — Buy & Hold, cash and the daily constant-
exposure benchmark (plan section 3).

Definitions (exactly as in the plan):
  * Buy & Hold gold: one purchase at the close of the first day of the
    period; the size is such that the amount spent equals the period's
    initial equity (buy price = close + spread/2 + slippage); no further
    trades; daily equity = liquidation value (close - spread/2 -
    slippage) * size / eurusd; final sale at the last close with one
    spread + slippage (which is exactly the liquidation value).
  * EUR cash (primary): return 0 %, constant equity, max drawdown 0 %,
    Sharpe UNDEFINED (not 0) — cash is excluded from Sharpe comparisons.
  * EUR cash at the ECB deposit facility rate (secondary, informative
    only): daily DFR from data/ecb_rate.csv, accrued on calendar days
    (rate / 365.25 per calendar day, gap_days between trading days).
    Only computed for periods fully inside 1999-2026; before 1999 it is
    not computed and the gap is stated.
  * Average exposure of the strategy: (i) share of trading days with an
    open position; (ii) mean over all days of (open position value in
    EUR / equity), days without a position contributing 0.  The position
    value is size * close / eurusd (market value at the close).
  * Daily benchmark with constant exposure w (per period, w = average
    exposure (ii) of that period): holds a constant share w of capital
    in gold and (1-w) in cash, rebalanced DAILY.
      - Initial allocation: buy gold for w * initial equity at
        close_0 + spread/2 + slippage; E_0 = (1-w)*initial + size *
        close_0 / eurusd_0 (market value of the gold leg, i.e. initial
        minus the purchase cost).
      - Each day t >= 1: the gold leg is revalued by the daily gold
        return g_t = (close_t/eurusd_t)/(close_{t-1}/eurusd_{t-1}) - 1
        (close-to-close in EUR); cash earns 0.
        E_t^pre = w*E_{t-1}*(1+g_t) + (1-w)*E_{t-1}.
        Then the position is rebalanced to w*E_t^pre: traded ounces =
        |w*E_t^pre - w*E_{t-1}*(1+g_t)| / (close_t / eurusd_t) — the
        EUR amount divided by the EUR price per ounce (the plan's
        "/cena_t" read with the price in EUR, otherwise the units do
        not work: EUR / (USD/oz) is not ounces); the traded ounces
        cost spread/2 + slippage each (one side), converted at eurusd_t.
        E_t = E_t^pre - rebalancing costs.
      - On the last day the whole gold position is sold at the last
        close with one spread + slippage (liquidation value).
    Note on interpretation (plan section 3, step 4): at rf = 0 scaling a
    portfolio with cash does not change its Sharpe, so the daily
    benchmark's Sharpe is close to the full B&H Sharpe (minus
    rebalancing costs) with a lower max drawdown; the benchmark tests
    TIMING, not exposure.
    Note on w = 1: with the market-value return g_t the daily benchmark
    is not *exactly* B&H — B&H values the position at its liquidation
    value while the benchmark compounds market returns, and the fixed
    USD cost wedge (spread/2 + slippage) shrinks in relative terms as
    the price rises.  The difference is ~0.02 % of final equity on the
    test period (~0.8 % over the full 1970-2026 period, where the gold
    price rose from $35 to ~$4 300).  A unit test checks w = 1 against
    B&H within 1 % relative.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from validation.common import segment_metrics


def _half_cost(spread: float, slippage: float) -> float:
    return spread / 2.0 + slippage


def buy_and_hold(data: pd.DataFrame, initial: float,
                 spread: float, slippage: float) -> pd.Series:
    """Daily liquidation-value equity curve of Buy & Hold gold."""
    c = _half_cost(spread, slippage)
    closes = data["Close"].to_numpy(dtype=float)
    eurusd = data["eurusd"].to_numpy(dtype=float)
    buy_price = closes[0] + c
    size = initial * eurusd[0] / buy_price
    equity = size * (closes - c) / eurusd
    return pd.Series(equity, index=data.index, name="equity_eur", dtype=float)


def cash_curve(data: pd.DataFrame, initial: float) -> pd.Series:
    """Constant EUR cash curve."""
    return pd.Series(
        np.full(len(data), float(initial)),
        index=data.index, name="equity_eur", dtype=float,
    )


def cash_dfr_curve(data: pd.DataFrame, initial: float,
                   ecb_rates: pd.DataFrame) -> pd.Series | None:
    """Cash accruing the ECB deposit facility rate (secondary variant).

    ``ecb_rates`` is a DataFrame indexed by date with a ``rate`` column
    in percent p.a. (every calendar day).  Interest accrues per calendar
    day (rate / 365.25), with gap_days between consecutive trading days.
    Returns None when the period is not fully covered by the rates
    (before 1999-01-01).
    """
    first, last = data.index.min(), data.index.max()
    if first < ecb_rates.index.min() or last > ecb_rates.index.max():
        return None
    rates = ecb_rates["rate"].reindex(data.index)
    if rates.isna().any():
        return None
    dates = data.index
    gap_days = np.empty(len(data), dtype=float)
    gap_days[0] = 0.0
    gap_days[1:] = (dates[1:] - dates[:-1]).days
    daily_factor = 1.0 + rates.to_numpy(dtype=float) / 100.0 / 365.25 * gap_days
    equity = float(initial) * np.cumprod(daily_factor)
    return pd.Series(equity, index=dates, name="equity_eur", dtype=float)


def average_exposure_from_data(data: pd.DataFrame,
                               ledger: pd.DataFrame) -> dict:
    """Average exposure (i) and (ii) using prices + ledger."""
    closes = data["Close"].to_numpy(dtype=float)
    eurusd = data["eurusd"].to_numpy(dtype=float)
    size = ledger["size_oz"].to_numpy(dtype=float)
    equity = ledger["equity_eur"].to_numpy(dtype=float)
    position_value = size * closes / eurusd
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(equity > 0, position_value / equity, 0.0)
    return {
        "share_days_with_position": float(np.mean(size > 0)),
        "avg_position_value_over_equity": float(np.mean(ratio)),
    }


def daily_constant_exposure_benchmark(data: pd.DataFrame, initial: float,
                                      w: float, spread: float,
                                      slippage: float) -> pd.Series:
    """Daily benchmark holding a constant share w of capital in gold.

    Implements the recurrence from plan section 3, step 4 exactly.
    Returns the daily equity curve (last point = liquidation value
    after the final sale).
    """
    c = _half_cost(spread, slippage)
    closes = data["Close"].to_numpy(dtype=float)
    eurusd = data["eurusd"].to_numpy(dtype=float)
    n = len(data)
    equity = np.empty(n, dtype=float)

    # Day 0: initial purchase of w * initial at close_0 + c.
    buy_price = closes[0] + c
    size = w * initial * eurusd[0] / buy_price
    equity[0] = (1.0 - w) * initial + size * closes[0] / eurusd[0]

    eur_price = closes / eurusd  # gold price in EUR (close-to-close)
    g = np.empty(n, dtype=float)
    g[0] = 0.0
    g[1:] = eur_price[1:] / eur_price[:-1] - 1.0

    for t in range(1, n):
        e_pre = w * equity[t - 1] * (1.0 + g[t]) + (1.0 - w) * equity[t - 1]
        if t == n - 1:
            # Final sale: the whole gold position is sold at the last
            # close with one spread + slippage (liquidation value).
            # The position size in ounces is the gold value in EUR
            # divided by the EUR price per ounce (close_t / eurusd_t).
            gold_value_pre = w * equity[t - 1] * (1.0 + g[t])
            size_now = gold_value_pre * eurusd[t] / closes[t]
            equity[t] = (1.0 - w) * equity[t - 1] + size_now * (
                closes[t] - c) / eurusd[t]
        else:
            gold_value_pre = w * equity[t - 1] * (1.0 + g[t])
            traded_oz = (abs(w * e_pre - gold_value_pre)
                         * eurusd[t] / closes[t])
            cost_eur = traded_oz * c / eurusd[t]
            equity[t] = e_pre - cost_eur
    return pd.Series(equity, index=data.index, name="equity_eur", dtype=float)


def benchmark_table(data: pd.DataFrame, ledger: pd.DataFrame,
                    strategy_metrics: dict, initial: float,
                    spread: float, slippage: float,
                    ecb_rates: pd.DataFrame | None = None) -> dict:
    """All section-3 benchmarks for one period (train / test / full).

    ``data`` is the period's joined frame (its index defines the period);
    ``ledger`` is restricted to the same period; ``strategy_metrics`` are
    the period's strategy metrics (computed independently elsewhere).
    Returns metrics for strategy / B&H / cash / cash-DFR / daily
    benchmark, plus the exposure numbers.
    """
    exposure = average_exposure_from_data(data, ledger)
    w = exposure["avg_position_value_over_equity"]
    bh = buy_and_hold(data, initial, spread, slippage)
    cash = cash_curve(data, initial)
    bench = daily_constant_exposure_benchmark(data, initial, w, spread,
                                              slippage)
    empty_trades = pd.DataFrame({"pnl_eur": [], "holding_days": []})
    out = {
        "exposure": exposure,
        "w": float(w),
        "strategy": strategy_metrics,
        "buy_and_hold": segment_metrics(bh, empty_trades, initial),
        "cash": {
            "total_return_pct": 0.0,
            "cagr_pct": 0.0,
            "sharpe": None,  # UNDEFINED, not 0
            "max_drawdown_pct": 0.0,
            "final_equity_eur": float(initial),
        },
        "daily_benchmark": segment_metrics(bench, empty_trades, initial),
    }
    if ecb_rates is not None:
        dfr = cash_dfr_curve(data, initial, ecb_rates)
        if dfr is not None:
            out["cash_dfr"] = segment_metrics(dfr, pd.DataFrame(
                {"pnl_eur": []}), initial)
        else:
            out["cash_dfr"] = None  # period not covered (before 1999)
    return out
