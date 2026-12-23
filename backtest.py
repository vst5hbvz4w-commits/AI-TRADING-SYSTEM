#!/usr/bin/env python3
"""backtest.py (Phase 2).

Chronological backtest engine for the long-only SMA crossover strategy.

Execution rules (exactly as specified):
- Signals are evaluated after the close of day t; execution at the open of
  day t+1 at the earliest.
- Entry:  price = open(t+1) + spread/2 + slippage.
- Signal exit: price = open(t+1) - spread/2 - slippage.
- Stop-loss: checked every day after entry (including the entry day) using
  that day's Low. If low <= stop:
    - gap through the stop (open < stop): exit = open - spread/2 - slippage
      (realistic worse price, NOT the stop price), reason 'gap_stop'.
    - otherwise: exit = stop - spread/2 - slippage, reason 'stop'.
- Only one position at a time; a new entry only when flat.
- Position size is FX-aware (see strategy.position_size): capital and risk
  in EUR, XAU/USD in USD/oz, converted with the EUR/USD close of the
  signal day t. The stop uses ATR(t) only.
- A position still open at the last bar is closed at the last close
  (minus spread/2 + slippage), reason 'end_of_data'.

Equity curve (EUR, daily mark-to-market):
  equity(d) = initial_capital + realized_pnl_eur
              + unrealized_pnl_eur(d)
  unrealized_pnl_eur(d) = (close(d) - entry_price) * size_oz / eurusd(d)
  A trade's P&L in USD is (exit - entry) * size_oz minus commission
  (per side, on entry and exit); it is converted to EUR with the EUR/USD
  close of the exit day.
"""

from __future__ import annotations

import pandas as pd

from strategy import compute_stop, position_size

REQUIRED_COLUMNS = [
    "Open",
    "High",
    "Low",
    "Close",
    "eurusd",
    "atr",
    "entry_signal",
    "exit_signal",
]

REQUIRED_CONFIG = [
    "risk_per_trade_pct",
    "stop_atr_mult",
    "spread_usd",
    "slippage_usd",
    "commission_usd",
    "min_position_oz",
    "position_step_oz",
]

TRADE_COLUMNS = [
    "entry_date",
    "exit_date",
    "entry_price",
    "exit_price",
    "stop_price",
    "size_oz",
    "pnl_usd",
    "pnl_eur",
    "exit_reason",
    "holding_days",
]


def chronological_split(df: pd.DataFrame, train_frac: float = 0.7):
    """Split rows chronologically: first ``train_frac`` rows = train.

    The split is by row count on the already date-sorted frame, so
    max(train dates) < min(test dates) by construction.
    """
    if not 0.0 < train_frac < 1.0:
        raise ValueError("train_frac must be between 0 and 1")
    if len(df) < 2:
        raise ValueError("need at least 2 rows to split")
    n_train = int(len(df) * train_frac)
    n_train = max(1, min(n_train, len(df) - 1))
    return df.iloc[:n_train].copy(), df.iloc[n_train:].copy()


def run_backtest(
    df: pd.DataFrame, config: dict, initial_capital_eur: float
) -> dict:
    """Run the backtest over ``df`` (date-sorted, with indicators+signals).

    Returns a dict with:
      - "equity": pd.Series of daily equity in EUR (one value per row).
      - "trades": pd.DataFrame with one row per closed trade.
      - "initial_capital_eur": the starting capital.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"run_backtest: missing columns: {missing}")
    missing_cfg = [k for k in REQUIRED_CONFIG if k not in config]
    if missing_cfg:
        raise ValueError(f"run_backtest: missing config keys: {missing_cfg}")
    if initial_capital_eur <= 0:
        raise ValueError("initial capital must be > 0")

    risk_frac = float(config["risk_per_trade_pct"]) / 100.0
    stop_mult = float(config["stop_atr_mult"])
    spread = float(config["spread_usd"])
    slippage = float(config["slippage_usd"])
    commission = float(config["commission_usd"])
    min_size = float(config["min_position_oz"])
    step = float(config["position_step_oz"])

    opens = df["Open"].to_numpy(dtype=float)
    lows = df["Low"].to_numpy(dtype=float)
    closes = df["Close"].to_numpy(dtype=float)
    eurusd = df["eurusd"].to_numpy(dtype=float)
    atr = df["atr"].to_numpy(dtype=float)
    entry_sig = df["entry_signal"].fillna(False).to_numpy(dtype=bool)
    exit_sig = df["exit_signal"].fillna(False).to_numpy(dtype=bool)
    dates = df.index
    n = len(df)

    trades: list[dict] = []
    equity_values: list[float] = []
    realized_eur = 0.0
    last_equity = float(initial_capital_eur)
    position = None  # dict(entry_price, stop, size_oz, entry_date)
    pending_entry = False
    pending_exit = False

    def close_position(
        exit_price: float, exit_date, reason: str, exit_row: int
    ) -> None:
        nonlocal realized_eur, position
        pnl_usd = (exit_price - position["entry_price"]) * position["size_oz"]
        pnl_usd -= 2.0 * commission  # commission per side: entry + exit
        pnl_eur = pnl_usd / float(eurusd[exit_row])
        realized_eur += pnl_eur
        trades.append(
            {
                "entry_date": position["entry_date"],
                "exit_date": exit_date,
                "entry_price": position["entry_price"],
                "exit_price": float(exit_price),
                "stop_price": position["stop"],
                "size_oz": position["size_oz"],
                "pnl_usd": float(pnl_usd),
                "pnl_eur": float(pnl_eur),
                "exit_reason": reason,
                "holding_days": (exit_date - position["entry_date"]).days,
            }
        )
        position = None

    for i in range(n):
        # 1. Pending signal exit: execute at today's open.
        if position is not None and pending_exit:
            pending_exit = False
            close_position(opens[i] - spread / 2.0 - slippage, dates[i], "signal", i)

        # 2. Pending entry: execute at today's open (uses signal day i-1).
        if position is None and pending_entry:
            pending_entry = False
            if i > 0:
                atr_sig = atr[i - 1]
                fx_sig = eurusd[i - 1]
                if atr_sig == atr_sig and atr_sig > 0:  # not NaN
                    entry_price = opens[i] + spread / 2.0 + slippage
                    stop = compute_stop(entry_price, atr_sig, stop_mult)
                    size = position_size(
                        last_equity, risk_frac, fx_sig,
                        entry_price, stop, min_size, step,
                    )
                    if size >= min_size:
                        position = {
                            "entry_price": float(entry_price),
                            "stop": float(stop),
                            "size_oz": float(size),
                            "entry_date": dates[i],
                        }

        # 3. Stop-loss check on today's low (also on the entry day).
        if position is not None and lows[i] <= position["stop"]:
            if opens[i] < position["stop"]:
                # Gap through the stop: realistic worse execution price.
                close_position(
                    opens[i] - spread / 2.0 - slippage, dates[i], "gap_stop", i
                )
            else:
                close_position(
                    position["stop"] - spread / 2.0 - slippage, dates[i], "stop", i
                )

        # 4. Close of day: mark-to-market equity, then evaluate signals.
        if position is not None:
            unrealized_eur = (
                (closes[i] - position["entry_price"])
                * position["size_oz"]
                / eurusd[i]
            )
        else:
            unrealized_eur = 0.0
        equity = float(initial_capital_eur) + realized_eur + unrealized_eur
        equity_values.append(equity)
        last_equity = equity

        if position is not None and exit_sig[i]:
            pending_exit = True
        elif position is None and entry_sig[i]:
            pending_entry = True

    # Force-close an open position at the last close.
    if position is not None:
        close_position(
            closes[n - 1] - spread / 2.0 - slippage,
            dates[n - 1],
            "end_of_data",
            n - 1,
        )
        # Final equity after the forced close (no unrealized part left).
        equity_values[-1] = float(initial_capital_eur) + realized_eur

    equity = pd.Series(equity_values, index=dates, name="equity_eur", dtype=float)
    trades_df = pd.DataFrame(trades, columns=TRADE_COLUMNS)
    return {
        "equity": equity,
        "trades": trades_df,
        "initial_capital_eur": float(initial_capital_eur),
    }
