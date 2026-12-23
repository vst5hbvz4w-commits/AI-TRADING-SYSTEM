#!/usr/bin/env python3
"""indicators.py (Phase 2).

SMA and ATR computed strictly causally: the value at day t uses only data
available up to and including day t. No lookahead.

- SMA(n): rolling mean of Close over the last n days (incl. day t).
- ATR(n): Wilder's smoothing of the True Range.
  TR(t) = max(High-Low, |High-Close(t-1)|, |Low-Close(t-1)|)
  ATR(t) = EMA of TR with alpha = 1/n (adjust=False), i.e. Wilder's method.
"""

from __future__ import annotations

import pandas as pd


def add_sma(df: pd.DataFrame, window: int, column: str = "Close") -> pd.Series:
    """Rolling simple moving average of ``column`` over ``window`` days."""
    if window < 1:
        raise ValueError("SMA window must be >= 1")
    return df[column].rolling(window=window, min_periods=window).mean()


def add_atr(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """Average True Range with Wilder's smoothing over ``window`` days."""
    if window < 1:
        raise ValueError("ATR window must be >= 1")
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / window, adjust=False).mean()


def add_indicators(
    df: pd.DataFrame,
    sma_fast: int = 20,
    sma_slow: int = 50,
    atr_window: int = 14,
) -> pd.DataFrame:
    """Return a copy of ``df`` with ``sma_fast``, ``sma_slow`` and ``atr``.

    Values are NaN until enough history is available (e.g. sma_slow needs
    ``sma_slow`` days). Every value at day t uses only rows up to day t.
    """
    out = df.copy()
    out["sma_fast"] = add_sma(out, sma_fast)
    out["sma_slow"] = add_sma(out, sma_slow)
    out["atr"] = add_atr(out, atr_window)
    return out
