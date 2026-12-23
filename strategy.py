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

Position sizing (FX-aware):
- Capital and risk are in EUR; XAU/USD is quoted in USD per ounce.
- risk_eur = risk_pct * equity_eur (equity at close of signal day t).
- risk_usd = risk_eur * EURUSD(t)   [EURUSD = USD per 1 EUR, close of day t]
- size_oz = risk_usd / (entry_price - stop), rounded DOWN to the position
  step (0.01 oz). If the result is below the minimum size (0.01 oz) the
  trade is skipped (size 0.0).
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
    min_size: float = 0.01,
    step: float = 0.01,
) -> float:
    """Position size in ounces, FX-aware, rounded down to ``step``.

    ``risk_pct`` is a fraction (0.0025 = 0.25 %). ``eurusd`` is USD per 1 EUR
    at the close of the signal day. Returns 0.0 when the computed size is
    below ``min_size`` (trade is skipped).
    """
    risk_eur = float(equity_eur) * float(risk_pct)
    risk_usd = risk_eur * float(eurusd)
    distance = float(entry_price) - float(stop_price)
    if distance <= 0 or risk_usd <= 0:
        return 0.0
    raw = risk_usd / distance
    size = math.floor(raw / step) * step
    size = round(size, 2)
    if size < min_size:
        return 0.0
    return size
