#!/usr/bin/env python3
"""strategy_meanreversion.py (Phase 3, strategy 2).

Mean-reversion strategy for spot EUR/USD on a sideways market:
Bollinger Bands SMA(20) +/- 2 sigma. The price deviates from its
short-term mean and the strategy bets on the return to the mean —
the exact opposite of the trend-following SMA crossover (strategy 1,
which buys strength and sells weakness; this one buys weakness and
sells strength).

Definitions (all strictly causal, day t uses only data up to day t):
- bb_mid(t)   = SMA(20) of Close over the last 20 days (incl. day t).
- bb_std(t)   = SAMPLE standard deviation (ddof=1) of Close over the
  last 20 days (incl. day t).
- bb_upper(t) = bb_mid(t) + 2 * bb_std(t).
- bb_lower(t) = bb_mid(t) - 2 * bb_std(t).
  All four are NaN until 20 rows of history are available.

Signals (evaluated AFTER the daily close of day t, execution at the
open of day t+1 at the earliest — no lookahead, exactly as strategy 1):
- long_signal[t]  = Close(t) < bb_lower(t)   (oversold -> long).
- short_signal[t] = Close(t) > bb_upper(t)   (overbought -> short).
- exit_long_signal[t]  = Close(t) >= bb_mid(t)  (target exit for a
  long position: the price has returned to the mean).
- exit_short_signal[t] = Close(t) <= bb_mid(t)  (target exit for a
  short position).
  NaN band values never produce a signal. A signal in the same
  direction as an open position is ignored by the engine (one
  position at a time); a signal in the opposite direction closes
  the open position and opens the reversed position at the same
  next open (reversal, as in strategy 1). A target exit closes the
  position WITHOUT opening a new one.

Risk management (identical to strategy 1):
- Stop-loss 1.5 x ATR(14) from the entry price (see
  strategy_eurusd.compute_stop_long / compute_stop_short).
- Risk 0.25 % of the equity per trade, cost-aware sizing
  (strategy_eurusd.position_size_eur): the planned loss at a normal
  stop hit equals the risk, including spread, slippage and
  commission.
- The engine (backtest_eurusd.run_backtest) applies the same
  safety limits as strategy 1 (max drawdown 8 % halt, daily loss
  limit 1 % pause on new entries).

ADX(14) — DIAGNOSTIC ONLY, not a filter. The strategy as tested
has NO regime filter. ADX is computed here (indicators.py is a
Phase 2 file and is not modified) with Wilder's smoothing, the same
convention as indicators.add_atr (exponentially weighted mean with
alpha = 1/window, adjust=False):
  TR(t)  = max(High-Low, |High-Close(t-1)|, |Low-Close(t-1)|)
  +DM(t) = High(t)-High(t-1) if that is > 0 and > Low(t-1)-Low(t),
           else 0
  -DM(t) = Low(t-1)-Low(t) if that is > 0 and > High(t)-High(t-1),
           else 0
  smoothed TR / +DM / -DM = ewm(alpha=1/14, adjust=False) of each
  +DI = 100 * smoothed +DM / smoothed TR
  -DI = 100 * smoothed -DM / smoothed TR
  DX  = 100 * |+DI - -DI| / (+DI + -DI)
  ADX = ewm(alpha=1/14, adjust=False) of DX
Trades are split by the ADX value on their ENTRY date: ADX < 25
(non-trending) vs ADX >= 25 (trending). The split is a diagnostic
to see whether the strategy fails in trends; it does not change
any trade.
"""

from __future__ import annotations

import pandas as pd


def add_bollinger(
    df: pd.DataFrame,
    window: int = 20,
    num_std: float = 2.0,
    column: str = "Close",
) -> pd.DataFrame:
    """Return a copy of ``df`` with ``bb_mid``, ``bb_std``, ``bb_upper`` and ``bb_lower``.

    ``bb_mid`` is the rolling mean of ``column`` over ``window`` days,
    ``bb_std`` the sample standard deviation (ddof=1) over the same
    window, ``bb_upper`` = mid + num_std * std, ``bb_lower`` =
    mid - num_std * std. All four are NaN until ``window`` rows are
    available. Every value at day t uses only rows up to day t.
    """
    if window < 2:
        raise ValueError("Bollinger window must be >= 2")
    if num_std <= 0:
        raise ValueError("Bollinger num_std must be > 0")
    out = df.copy()
    rolling = out[column].rolling(window=window, min_periods=window)
    out["bb_mid"] = rolling.mean()
    out["bb_std"] = rolling.std(ddof=1)
    out["bb_upper"] = out["bb_mid"] + float(num_std) * out["bb_std"]
    out["bb_lower"] = out["bb_mid"] - float(num_std) * out["bb_std"]
    return out


def generate_signals_meanreversion(df: pd.DataFrame) -> pd.DataFrame:
    """Add mean-reversion signal columns (close of day t).

    Requires ``bb_mid``, ``bb_upper`` and ``bb_lower`` (see
    :func:`add_bollinger`) and ``Close``. Returns a copy with:
    - ``long_signal``: Close < bb_lower (oversold -> long).
    - ``short_signal``: Close > bb_upper (overbought -> short).
    - ``exit_long_signal``: Close >= bb_mid (target exit for long).
    - ``exit_short_signal``: Close <= bb_mid (target exit for short).
    NaN band values never produce a signal (all four are False).
    Entry and target-exit signals for the same direction are
    mutually exclusive (Close cannot be both below the lower band
    and at/above the middle band on the same day).
    """
    for col in ("bb_mid", "bb_upper", "bb_lower", "Close"):
        if col not in df.columns:
            raise ValueError(f"generate_signals_meanreversion: missing column: {col}")
    out = df.copy()
    close = out["Close"]
    out["long_signal"] = (close < out["bb_lower"]).fillna(False)
    out["short_signal"] = (close > out["bb_upper"]).fillna(False)
    out["exit_long_signal"] = (close >= out["bb_mid"]).fillna(False)
    out["exit_short_signal"] = (close <= out["bb_mid"]).fillna(False)
    return out


def compute_adx(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """Average Directional Index, Wilder's smoothing (see module docstring).

    Returns a Series indexed like ``df`` (NaN until a directional
    movement is observed; in practice defined well before the first
    possible trade). Uses the same ewm(alpha=1/window, adjust=False)
    convention as indicators.add_atr.
    """
    if window < 1:
        raise ValueError("ADX window must be >= 1")
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    prev_high = high.shift(1)
    prev_low = low.shift(1)
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    up = high - prev_high
    down = prev_low - low
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    alpha = 1.0 / window
    smoothed_tr = tr.ewm(alpha=alpha, adjust=False).mean()
    plus_di = 100.0 * plus_dm.ewm(alpha=alpha, adjust=False).mean() / smoothed_tr
    minus_di = 100.0 * minus_dm.ewm(alpha=alpha, adjust=False).mean() / smoothed_tr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    adx = dx.ewm(alpha=alpha, adjust=False).mean()
    adx.name = "adx"
    return adx


def adx_diagnostic(
    trades: pd.DataFrame,
    adx: pd.Series,
    threshold: float = 25.0,
) -> list[dict]:
    """Split trades by ADX(14) at their ENTRY date (diagnostic only).

    ``trades`` needs ``entry_date`` and ``pnl_eur``; ``adx`` is a
    Series indexed by date (the ADX value is looked up as-of the
    entry date). Returns one row per bucket: "ADX < 25"
    (non-trending), "ADX >= 25" (trending), "ADX n/a" (only when a
    trade has no defined ADX at entry), and "Celkom". Each row has
    n_trades, win_rate_pct (trades with pnl_eur > 0), total_pnl_eur
    and avg_pnl_eur. The bucket counts and P&L sum to the total row.
    """
    if trades is None or len(trades) == 0:
        return [
            {"bucket": "ADX < 25", "n_trades": 0, "win_rate_pct": 0.0,
             "total_pnl_eur": 0.0, "avg_pnl_eur": 0.0},
            {"bucket": "ADX >= 25", "n_trades": 0, "win_rate_pct": 0.0,
             "total_pnl_eur": 0.0, "avg_pnl_eur": 0.0},
            {"bucket": "Celkom", "n_trades": 0, "win_rate_pct": 0.0,
             "total_pnl_eur": 0.0, "avg_pnl_eur": 0.0},
        ]

    def _row(frame: pd.DataFrame, label: str) -> dict:
        n = len(frame)
        if n == 0:
            return {
                "bucket": label, "n_trades": 0, "win_rate_pct": 0.0,
                "total_pnl_eur": 0.0, "avg_pnl_eur": 0.0,
            }
        pnl = frame["pnl_eur"].astype(float)
        wins = int((pnl > 0).sum())
        return {
            "bucket": label,
            "n_trades": int(n),
            "win_rate_pct": float(wins / n * 100.0),
            "total_pnl_eur": float(pnl.sum()),
            "avg_pnl_eur": float(pnl.mean()),
        }

    values = []
    for date in trades["entry_date"]:
        try:
            values.append(float(adx.asof(pd.Timestamp(date))))
        except (KeyError, TypeError, ValueError):
            values.append(float("nan"))
    frame = trades.copy()
    frame["_adx"] = pd.Series(values, index=frame.index)
    rows = [
        _row(frame[frame["_adx"] < threshold], f"ADX < {threshold:g}"),
        _row(frame[frame["_adx"] >= threshold], f"ADX >= {threshold:g}"),
    ]
    na_frame = frame[frame["_adx"].isna()]
    if len(na_frame):
        rows.append(_row(na_frame, "ADX n/a"))
    rows.append(_row(frame, "Celkom"))
    return rows


def adx_diagnostic_with_swap(
    trades: pd.DataFrame,
    adx: pd.Series,
    swap_per_trade,
    threshold: float = 25.0,
) -> list[dict]:
    """Split trades by ADX(14) at their ENTRY date, with swap attributed.

    Like :func:`adx_diagnostic`, but each trade also carries its
    attributed overnight financing (``swap_per_trade``, a Series
    indexed like ``trades`` in EUR, as returned by
    ``swap.attribute_swap_legs``). Each row reports the trade P&L
    (``trade_pnl_eur``, the same meaning as ``total_pnl_eur`` in
    :func:`adx_diagnostic`), the attributed swap (``swap_eur``), the
    total P&L (``total_pnl_eur`` = trade P&L + swap) and the average
    total P&L per trade (``avg_total_pnl_eur``). Win rate is still
    computed from the trade P&L (``pnl_eur > 0``), unchanged from
    :func:`adx_diagnostic`.

    Bucket sums reconcile exactly (up to float rounding): the sum of
    ``swap_eur`` over the buckets equals the total attributed swap
    and the sum of ``total_pnl_eur`` over the buckets equals the
    total trade P&L plus the total swap.
    """
    empty_row = {
        "bucket": "",
        "n_trades": 0,
        "win_rate_pct": 0.0,
        "trade_pnl_eur": 0.0,
        "avg_trade_pnl_eur": 0.0,
        "swap_eur": 0.0,
        "total_pnl_eur": 0.0,
        "avg_total_pnl_eur": 0.0,
    }
    if trades is None or len(trades) == 0:
        rows = []
        for label in (f"ADX < {threshold:g}", f"ADX >= {threshold:g}", "Celkom"):
            row = dict(empty_row)
            row["bucket"] = label
            rows.append(row)
        return rows

    def _row(frame: pd.DataFrame, label: str) -> dict:
        n = len(frame)
        if n == 0:
            row = dict(empty_row)
            row["bucket"] = label
            return row
        pnl = frame["pnl_eur"].astype(float)
        swap = frame["_swap"].astype(float)
        total = pnl + swap
        wins = int((pnl > 0).sum())
        return {
            "bucket": label,
            "n_trades": int(n),
            "win_rate_pct": float(wins / n * 100.0),
            "trade_pnl_eur": float(pnl.sum()),
            "avg_trade_pnl_eur": float(pnl.mean()),
            "swap_eur": float(swap.sum()),
            "total_pnl_eur": float(total.sum()),
            "avg_total_pnl_eur": float(total.mean()),
        }

    values = []
    for date in trades["entry_date"]:
        try:
            values.append(float(adx.asof(pd.Timestamp(date))))
        except (KeyError, TypeError, ValueError):
            values.append(float("nan"))
    frame = trades.copy()
    frame["_adx"] = pd.Series(values, index=frame.index)
    frame["_swap"] = (
        pd.Series(swap_per_trade).reindex(frame.index).fillna(0.0).astype(float)
    )
    rows = [
        _row(frame[frame["_adx"] < threshold], f"ADX < {threshold:g}"),
        _row(frame[frame["_adx"] >= threshold], f"ADX >= {threshold:g}"),
    ]
    na_frame = frame[frame["_adx"].isna()]
    if len(na_frame):
        rows.append(_row(na_frame, "ADX n/a"))
    rows.append(_row(frame, "Celkom"))
    return rows
