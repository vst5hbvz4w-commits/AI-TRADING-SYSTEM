#!/usr/bin/env python3
"""strategy_donchian.py (Phase 3, strategy 3).

Donchian breakout (Turtle) strategy for spot EUR/USD, daily bars.

Entry — Donchian channel of 20 days:
- long_signal[t]  = Close(t) > highest High of the previous 20 days.
- short_signal[t] = Close(t) < lowest Low of the previous 20 days.

Exit — Donchian channel of 10 days on the opposite side:
- exit_long_signal[t]  = Close(t) < lowest Low of the previous 10 days.
- exit_short_signal[t] = Close(t) > highest High of the previous 10 days.

WHY THE CHANNEL USES THE PREVIOUS N DAYS (NOT INCLUDING DAY t):
a breakout is defined as the close breaking THROUGH the extreme of
the last N days. If day t's own High were included in the channel,
a long breakout would be impossible by construction: Close(t) is
never above High(t), so Close(t) could never exceed a maximum that
already contains High(t). The same holds for the low side (Close(t)
is never below Low(t)) and for the 10-day exit channel. The channel
is therefore computed from the N days BEFORE day t — the standard
Turtle definition. The specification's "channel is computed only
from data up to and including day t" is satisfied in the
no-lookahead sense: the signal at day t uses the close of day t and
Highs/Lows up to day t-1, and nothing after day t.

Warm-up: the entry channel needs 20 rows of history, so the first
valid entry signal is at row index 20 (the 21st row — after 20 rows
of data). The exit channel needs 10 rows (first valid at row
index 10). NaN channel values never produce a signal.

Signals are evaluated AFTER the daily close of day t and execute at
the open of day t+1 at the earliest — no lookahead, exactly as
strategies 1 and 2. The engine (backtest_eurusd.run_backtest) already
supports the exit_long_signal / exit_short_signal mechanism from
strategy 2 (mean reversion) and it is reused here unchanged:
- a target exit closes the position WITHOUT opening a new one
  (reason 'target');
- a signal in the opposite direction of an open position takes
  PRECEDENCE over the target exit: it closes the position and opens
  the reversed position at the same next open (reversal, reason
  'signal');
- a signal in the same direction as an open position is ignored by
  the engine (one position at a time).

Risk management (identical to strategies 1–2, except the stop):
- Stop-loss 2 x ATR(14) from the entry price (see
  strategy_eurusd.compute_stop_long / compute_stop_short). This is
  a DELIBERATE deviation from the 1.5 x ATR stop of strategies 1–2:
  it is the classic Turtle rule. A breakout enters AT an extreme, so
  the position needs room for the normal noise around the breakout
  level; a 1.5 x ATR stop would be hit by the very volatility the
  breakout is riding on.
- Risk 0.25 % of the equity per trade, cost-aware sizing
  (strategy_eurusd.position_size_eur): the planned loss at a normal
  stop hit equals the risk, including spread, slippage and
  commission.
- The engine (backtest_eurusd.run_backtest) applies the same safety
  limits as strategies 1–2 (max drawdown 8 % halt, daily loss limit
  1 % pause on new entries). The daily-loss rule is a PAUSE ON NEW
  ENTRIES, not a guaranteed maximum daily loss (see the engine
  docstring).
"""

from __future__ import annotations

import pandas as pd


def add_donchian(
    df: pd.DataFrame,
    entry_window: int = 20,
    exit_window: int = 10,
    high_col: str = "High",
    low_col: str = "Low",
) -> pd.DataFrame:
    """Return a copy of ``df`` with the Donchian channel columns.

    - ``donch_upper_entry``: highest High of the previous
      ``entry_window`` days (rolling max shifted by 1 day).
    - ``donch_lower_entry``: lowest Low of the previous
      ``entry_window`` days (rolling min shifted by 1 day).
    - ``donch_upper_exit`` / ``donch_lower_exit``: the same over the
      previous ``exit_window`` days.

    The shift by one day is the whole point: the channel at day t is
    built only from days t-N .. t-1, so the close of day t can
    actually break through it, and no data after day t is used.
    ``donch_upper_entry`` / ``donch_lower_entry`` are NaN for the
    first ``entry_window`` rows (first valid value at row index
    ``entry_window``); the exit columns are NaN for the first
    ``exit_window`` rows.
    """
    if entry_window < 1:
        raise ValueError("Donchian entry_window must be >= 1")
    if exit_window < 1:
        raise ValueError("Donchian exit_window must be >= 1")
    out = df.copy()
    out["donch_upper_entry"] = (
        out[high_col].rolling(window=entry_window, min_periods=entry_window)
        .max()
        .shift(1)
    )
    out["donch_lower_entry"] = (
        out[low_col].rolling(window=entry_window, min_periods=entry_window)
        .min()
        .shift(1)
    )
    out["donch_upper_exit"] = (
        out[high_col].rolling(window=exit_window, min_periods=exit_window)
        .max()
        .shift(1)
    )
    out["donch_lower_exit"] = (
        out[low_col].rolling(window=exit_window, min_periods=exit_window)
        .min()
        .shift(1)
    )
    return out


def generate_signals_donchian(df: pd.DataFrame) -> pd.DataFrame:
    """Add Donchian signal columns (close of day t).

    Requires ``donch_upper_entry``, ``donch_lower_entry``,
    ``donch_upper_exit``, ``donch_lower_exit`` (see
    :func:`add_donchian`) and ``Close``. Returns a copy with:
    - ``long_signal``: Close > highest High of the previous 20 days.
    - ``short_signal``: Close < lowest Low of the previous 20 days.
    - ``exit_long_signal``: Close < lowest Low of the previous
      10 days (target exit for a long position).
    - ``exit_short_signal``: Close > highest High of the previous
      10 days (target exit for a short position).
    NaN channel values never produce a signal (all four are False).
    An entry signal and the target exit for the SAME direction can
    never coincide on one day: a long entry needs Close above the
    20-day high, while a long target exit needs Close below the
    10-day low — and the 10-day low is at most the 20-day high (the
    low of any of the last 10 days is below that day's high, which
    is at most the 20-day high), so the two conditions contradict
    each other. The same holds for the short side. An entry signal
    and the target exit for the OPPOSITE direction CAN coincide
    (e.g. a long position is open, the close breaks the 20-day low
    AND the 10-day low on the same day); the engine resolves that
    by precedence — the opposite entry signal wins and the position
    reverses instead of plainly exiting.
    """
    for col in (
        "donch_upper_entry",
        "donch_lower_entry",
        "donch_upper_exit",
        "donch_lower_exit",
        "Close",
    ):
        if col not in df.columns:
            raise ValueError(f"generate_signals_donchian: missing column: {col}")
    out = df.copy()
    close = out["Close"]
    out["long_signal"] = (close > out["donch_upper_entry"]).fillna(False)
    out["short_signal"] = (close < out["donch_lower_entry"]).fillna(False)
    out["exit_long_signal"] = (close < out["donch_lower_exit"]).fillna(False)
    out["exit_short_signal"] = (close > out["donch_upper_exit"]).fillna(False)
    return out
