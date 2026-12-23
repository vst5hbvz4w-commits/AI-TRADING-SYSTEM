#!/usr/bin/env python3
"""strategy_eurusd.py (Phase 3).

Long/short SMA crossover strategy for spot EUR/USD, daily bars.

Same logic as Phase 2 (strategy.py, XAU/USD), made symmetric:
- long_signal[t]  = SMA_fast crosses above SMA_slow at close t
  (Phase 2 ``entry_signal``).
- short_signal[t] = SMA_fast crosses below SMA_slow at close t
  (Phase 2 ``exit_signal``).

A long signal opens a long position, a short signal opens a short
position; a signal in the opposite direction of an open position
closes it and opens the reversed position at the next open. EUR/USD
has no secular uptrend (unlike gold), so a long-only version would be
a bet on the regime; the symmetric version is the standard way to
trade a currency pair.

Execution timing (no lookahead) — identical to Phase 2:
- A signal is evaluated AFTER the daily close of day t, using only
  data available up to day t (SMA/ATR values of day t and earlier).
- The trade is executed at the OPEN of day t+1 at the earliest.

Stop-loss:
- long:  stop = entry_price - stop_atr_mult * ATR(t).
- short: stop = entry_price + stop_atr_mult * ATR(t),
  where ATR(t) is the ATR value as of the signal day t.

Position sizing (FX-aware, cost-aware) — mirrors Phase 2
``strategy.position_size`` with the size in EUR notional instead of
ounces. Capital and risk are in EUR; EUR/USD is quoted in USD per
1 EUR, so the conversion rate IS the price itself:
- risk_eur = risk_pct * equity_eur (equity at close of signal day t).
- risk_usd = risk_eur * rate(t), where rate(t) is the EUR/USD close
  of day t (== the price).
- The executed entry price is open(t+1) +/- (spread/2 + slippage)
  (+ for long, - for short); the stop level is entry -/+ stop_atr_mult
  * ATR(t). The planned loss per unit of EUR notional at a NORMAL
  stop hit is therefore:
      loss_per_unit = |entry - stop| + spread/2 + slippage
                    = stop_atr_mult * ATR(t) + spread/2 + slippage.
- Commission is a flat amount per side, so a round trip costs
  2 * commission. The position size is:
      size_eur = (risk_usd - 2 * commission) / loss_per_unit,
  rounded DOWN to the position step (10 EUR). If the numerator is
  <= 0 or the result is below the minimum size (100 EUR) the trade
  is skipped (size 0.0). After rounding down, the planned loss at a
  normal stop hit is <= the risk (never above it).
- A GAP through the stop can make the realized loss larger than the
  planned risk: the exit then happens at the (worse) open price.
  That is unavoidable and is NOT covered by this sizing.

NOTE on the sizing formula in the Phase 3 assignment ("size =
risk_eur * price / stop distance"): that is the pre-cost version.
The cost-aware version used here (identical to Phase 2) divides by
the stop distance PLUS spread/2 + slippage and subtracts the
commission budget first. With the Phase 3 costs (spread 0.0001,
slippage 0.00005) the difference is about 1 % of the size; the
cost-aware version is the correct one because the spread and the
slippage are really paid on entry and on exit.
"""

from __future__ import annotations

import math

import pandas as pd

from strategy import compute_stop, generate_signals


def generate_signals_eurusd(
    df: pd.DataFrame,
    fast_col: str = "sma_fast",
    slow_col: str = "sma_slow",
) -> pd.DataFrame:
    """Add boolean ``long_signal`` / ``short_signal`` columns (close of day t).

    Thin wrapper over Phase 2 :func:`strategy.generate_signals`: a
    crossover up is a long signal, a crossover down is a short signal.
    NaN indicator values never produce a signal.
    """
    out = generate_signals(df, fast_col=fast_col, slow_col=slow_col)
    out["long_signal"] = out["entry_signal"]
    out["short_signal"] = out["exit_signal"]
    out = out.drop(columns=["entry_signal", "exit_signal"])
    return out


def compute_stop_long(entry_price: float, atr: float, multiplier: float = 1.5) -> float:
    """Stop-loss price for a long position: entry minus multiplier * ATR."""
    return compute_stop(entry_price, atr, multiplier)


def compute_stop_short(entry_price: float, atr: float, multiplier: float = 1.5) -> float:
    """Stop-loss price for a short position: entry plus multiplier * ATR."""
    return float(entry_price) + float(multiplier) * float(atr)


def position_size_eur(
    equity_eur: float,
    risk_pct: float,
    rate: float,
    entry_price: float,
    stop_price: float,
    spread: float = 0.0,
    slippage: float = 0.0,
    commission: float = 0.0,
    min_size: float = 100.0,
    step: float = 10.0,
) -> float:
    """Position size in EUR notional, FX-aware and cost-aware, rounded down to ``step``.

    ``risk_pct`` is a fraction (0.0025 = 0.25 %). ``rate`` is the EUR/USD
    close of the signal day (USD per 1 EUR). ``spread``/``slippage`` are
    in USD per 1 EUR, ``commission`` is a flat USD amount per side. The
    planned loss at a NORMAL stop hit equals the risk (up to rounding
    down to ``step``):
    size = (risk_usd - 2 * commission) / (|entry - stop| + spread/2 + slippage).
    Returns 0.0 when the numerator is <= 0 or the computed size is below
    ``min_size`` (trade is skipped). A gap through the stop can still lose
    more than the planned risk.
    """
    risk_eur = float(equity_eur) * float(risk_pct)
    risk_usd = risk_eur * float(rate)
    loss_per_unit = (
        abs(float(entry_price) - float(stop_price))
        + float(spread) / 2.0
        + float(slippage)
    )
    budget_usd = risk_usd - 2.0 * float(commission)
    if loss_per_unit <= 0 or budget_usd <= 0:
        return 0.0
    raw = budget_usd / loss_per_unit
    size = math.floor(raw / step) * step
    size = round(size, 2)
    if size < min_size:
        return 0.0
    return size
