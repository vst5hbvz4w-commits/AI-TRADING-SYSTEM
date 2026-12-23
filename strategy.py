#!/usr/bin/env python3
"""strategy.py (Phase 2).

Long-only SMA crossover strategy for spot XAU/USD, daily bars.

Execution timing (no lookahead):
- A signal is evaluated AFTER the daily close of day t, using only data
  available up to day t (SMA/ATR values of day t and earlier).
- The trade is executed at the OPEN of day t+1 at the earliest.

Signals (computed on closes):
- entry_signal[t] = True when SMA_fast crosses above SMA_slow at close t:
  fast[t] > slow[t] and fast[t-1] <= slow[t-1].
- exit_signal[t] = True when SMA_fast crosses below SMA_slow at close t:
  fast[t] < slow[t] and fast[t-1] >= slow[t-1].

Stop-loss:
- stop = entry_price - stop_atr_mult * ATR(t), where ATR(t) is the ATR
  value as of the signal day t (data up to day t inclusive).

Position sizing (FX-aware, cost-aware):
- Capital and risk are in EUR; XAU/USD is quoted in USD per ounce.
- risk_eur = risk_pct * equity_eur (equity at close of signal day t).
- risk_usd = risk_eur * EURUSD(t)   [EURUSD = USD per 1 EUR, close of day t]
- The executed entry price is open(t+1) + spread/2 + slippage; the stop
  level is entry - stop_atr_mult * ATR(t); a normal stop exit executes at
  stop - spread/2 - slippage. The planned loss per ounce at a NORMAL
  stop hit is therefore:
      loss_per_oz = (entry - stop) + spread/2 + slippage
                  = stop_atr_mult * ATR(t) + spread/2 + slippage.
- Commission is a flat amount per side (see config: commission_usd), so a
  round trip costs 2 * commission. The position size is:
      size_oz = (risk_usd - 2 * commission) / loss_per_oz,
  rounded DOWN to the position step (0.01 oz). If the numerator is <= 0
  or the result is below the minimum size (0.01 oz) the trade is skipped
  (size 0.0). After rounding down, the planned loss at a normal stop hit
  is <= the risk (never above it).
- A GAP through the stop can make the realized loss larger than the
  planned risk: the exit then happens at the (worse) open price. That
  is unavoidable and is NOT covered by this sizing.
"""

from __future__ import annotations

import math

import pandas as pd


def generate_signals(
    df: pd.DataFrame,
    fast_col: str = "sma_fast",
    slow_col: str = "sma_slow",
) -> pd.DataFrame:
    """Add boolean ``entry_signal`` / ``exit_signal`` columns (close of day t).

    NaN indicator values never produce a signal.
    """
    out = df.copy()
    fast = out[fast_col]
    slow = out[slow_col]
    prev_fast = fast.shift(1)
    prev_slow = slow.shift(1)
    entry = (fast > slow) & (prev_fast <= prev_slow)
    exit_ = (fast < slow) & (prev_fast >= prev_slow)
    out["entry_signal"] = entry.fillna(False).astype(bool)
    out["exit_signal"] = exit_.fillna(False).astype(bool)
    return out


def compute_stop(entry_price: float, atr: float, multiplier: float = 1.5) -> float:
    """Stop-loss price: entry minus multiplier * ATR (ATR as of signal day)."""
    return float(entry_price) - float(multiplier) * float(atr)


def position_size(
    equity_eur: float,
    risk_pct: float,
    eurusd: float,
    entry_price: float,
    stop_price: float,
    spread: float = 0.0,
    slippage: float = 0.0,
    commission: float = 0.0,
    min_size: float = 0.01,
    step: float = 0.01,
) -> float:
    """Position size in ounces, FX-aware and cost-aware, rounded down to ``step``.

    ``risk_pct`` is a fraction (0.0025 = 0.25 %). ``eurusd`` is USD per 1 EUR
    at the close of the signal day. ``spread``/``slippage`` are USD/oz,
    ``commission`` is a flat USD amount per side. The planned loss at a
    NORMAL stop hit equals the risk (up to rounding down to ``step``):
    size = (risk_usd - 2 * commission) / ((entry - stop) + spread/2 + slippage).
    Returns 0.0 when the numerator is <= 0 or the computed size is below
    ``min_size`` (trade is skipped). A gap through the stop can still lose
    more than the planned risk.
    """
    risk_eur = float(equity_eur) * float(risk_pct)
    risk_usd = risk_eur * float(eurusd)
    loss_per_oz = (
        float(entry_price) - float(stop_price)
        + float(spread) / 2.0
        + float(slippage)
    )
    budget_usd = risk_usd - 2.0 * float(commission)
    if loss_per_oz <= 0 or budget_usd <= 0:
        return 0.0
    raw = budget_usd / loss_per_oz
    size = math.floor(raw / step) * step
    size = round(size, 2)
    if size < min_size:
        return 0.0
    return size
