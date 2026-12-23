#!/usr/bin/env python3
"""validation/engine.py — faithful port of the Phase 2 backtest engine
(``backtest.run_backtest``) with two validation-only extensions:

  * ``holding_cost_rate_pa`` — cost of holding gold, fraction p.a. of the
    open position's value, accrued on REAL CALENDAR DAYS including
    weekends (divisor 365.25), exactly as specified in plan section 4:
    for each trading day on which a position is open, the charge is
    size_oz * close / eurusd * rate / 365.25 * gap_days, where gap_days
    = (date[i] - date[i-1]).days (1 normally, 3 Friday -> Monday).
    The entry day is NOT charged for the gap before entry; the exit day
    IS charged for the interval since the previous trading day; the
    charges therefore sum to exactly (exit - entry).days of holding.
    The charge reduces equity continuously (it affects sizing and the
    safety limits, like any other cost).
  * ``skip_entry_dates`` — a set of dates on which a pending entry is
    dropped (used for the "without top 3 trades" counterfactual, plan
    section 5).  The signal sequence is otherwise unchanged.

At ``holding_cost_rate_pa == 0`` and empty ``skip_entry_dates`` this
engine MUST reproduce ``backtest.run_backtest`` exactly (same trades,
same equity) — that is verified by a unit test.

Everything else (signals after close, entry at next open, cost-aware
sizing, stop 1.5x ATR, gap execution at open, liquidation-value equity,
per-segment peak/halt/pause with reset at the boundary) is ported
line-for-line from the original engine.  This module never imports
``backtest.py``.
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
    "max_drawdown_pct",
    "daily_loss_limit_pct",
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
    "cross_boundary",
]

DAYS_PER_YEAR = 365.25


def run_validation_backtest(
    df: pd.DataFrame,
    config: dict,
    initial_capital_eur: float,
    boundary_idx: int | None = None,
    holding_cost_rate_pa: float = 0.0,
    skip_entry_dates=None,
) -> dict:
    """Port of ``backtest.run_backtest`` + holding costs + entry skipping.

    Returns the same dict keys as the original (equity, trades,
    initial_capital_eur, boundary, limit_events) plus
    ``holding_cost_total_eur`` and ``skipped_entries`` (list of dates).
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"run_validation_backtest: missing columns: {missing}")
    missing_cfg = [k for k in REQUIRED_CONFIG if k not in config]
    if missing_cfg:
        raise ValueError(
            f"run_validation_backtest: missing config keys: {missing_cfg}"
        )
    if initial_capital_eur <= 0:
        raise ValueError("initial capital must be > 0")

    risk_frac = float(config["risk_per_trade_pct"]) / 100.0
    stop_mult = float(config["stop_atr_mult"])
    spread = float(config["spread_usd"])
    slippage = float(config["slippage_usd"])
    commission = float(config["commission_usd"])
    min_size = float(config["min_position_oz"])
    step = float(config["position_step_oz"])
    max_dd = float(config["max_drawdown_pct"]) / 100.0
    daily_limit = float(config["daily_loss_limit_pct"]) / 100.0
    holding_rate = float(holding_cost_rate_pa)
    skip_dates = set() if skip_entry_dates is None else set(skip_entry_dates)

    opens = df["Open"].to_numpy(dtype=float)
    lows = df["Low"].to_numpy(dtype=float)
    closes = df["Close"].to_numpy(dtype=float)
    eurusd = df["eurusd"].to_numpy(dtype=float)
    atr = df["atr"].to_numpy(dtype=float)
    entry_sig = df["entry_signal"].fillna(False).to_numpy(dtype=bool)
    exit_sig = df["exit_signal"].fillna(False).to_numpy(dtype=bool)
    dates = df.index
    n = len(df)

    if boundary_idx is not None and not 0 < boundary_idx < n:
        raise ValueError("boundary_idx must be between 1 and len(df) - 1")

    def segment_of(i: int) -> str:
        if boundary_idx is None:
            return "full"
        return "train" if i < boundary_idx else "test"

    trades: list[dict] = []
    equity_values: list[float] = []
    limit_events: list[dict] = []
    skipped_entries: list = []
    realized_eur = 0.0
    holding_cost_accrued = 0.0
    last_equity = float(initial_capital_eur)
    position = None
    pending_entry = False
    pending_exit = False
    boundary = None
    segment_peak = float(initial_capital_eur)
    segment_halted = False
    pause_row: int | None = None
    closed_today: list[dict] = []

    def close_position(
        exit_price: float, exit_date, reason: str, exit_row: int
    ) -> None:
        nonlocal realized_eur, position
        pnl_usd = (exit_price - position["entry_price"]) * position["size_oz"]
        pnl_usd -= 2.0 * commission
        pnl_eur = pnl_usd / float(eurusd[exit_row])
        realized_eur += pnl_eur
        cross = bool(
            boundary_idx is not None
            and position["entry_row"] < boundary_idx <= exit_row
        )
        closed_today.append(
            {"size_oz": position["size_oz"], "entry_row": position["entry_row"]}
        )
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
                "cross_boundary": cross,
            }
        )
        position = None

    for i in range(n):
        # 0. Train/test boundary: record the test's initial state and reset
        #    the per-segment evaluation state (peak, halt, pause).
        if boundary_idx is not None and i == boundary_idx:
            boundary = {
                "index": int(i),
                "date": dates[i],
                "equity": float(equity_values[i - 1]),
                "position": dict(position) if position is not None else None,
                "halted_before": bool(segment_halted),
                "last_train_date": dates[i - 1],
                "liquidation_price": None,
                "boundary_close": None,
                "boundary_eurusd": None,
                "unrealized_eur": None,
                "unrealized_usd": None,
            }
            if position is not None:
                b_close = float(closes[i - 1])
                b_fx = float(eurusd[i - 1])
                liq_price = b_close - spread / 2.0 - slippage
                boundary["liquidation_price"] = float(liq_price)
                boundary["boundary_close"] = b_close
                boundary["boundary_eurusd"] = b_fx
                boundary["unrealized_eur"] = float(
                    (liq_price - position["entry_price"])
                    * position["size_oz"]
                    / b_fx
                    - 2.0 * commission / b_fx
                )
                boundary["unrealized_usd"] = float(
                    (liq_price - position["entry_price"])
                    * position["size_oz"]
                    - 2.0 * commission
                )
            segment_peak = float(equity_values[i - 1])
            segment_halted = False
            pause_row = None

        if pause_row is not None and i > pause_row:
            pause_row = None

        closed_today = []

        # 1. Pending signal exit: execute at today's open.
        if position is not None and pending_exit:
            pending_exit = False
            close_position(opens[i] - spread / 2.0 - slippage, dates[i], "signal", i)

        # 2. Pending entry: execute at today's open (uses signal day i-1).
        #    Blocked while halted, on a daily-loss pause day, or when the
        #    entry date is in the skip set (top-3 counterfactual).
        if position is None and pending_entry and not segment_halted and i != pause_row:
            pending_entry = False
            if dates[i] in skip_dates:
                skipped_entries.append(dates[i])
            elif i > 0:
                atr_sig = atr[i - 1]
                fx_sig = eurusd[i - 1]
                if atr_sig == atr_sig and atr_sig > 0:  # not NaN
                    entry_price = opens[i] + spread / 2.0 + slippage
                    stop = compute_stop(entry_price, atr_sig, stop_mult)
                    size = position_size(
                        last_equity, risk_frac, fx_sig,
                        entry_price, stop, spread, slippage, commission,
                        min_size, step,
                    )
                    if size >= min_size:
                        position = {
                            "entry_price": float(entry_price),
                            "stop": float(stop),
                            "size_oz": float(size),
                            "entry_date": dates[i],
                            "entry_row": int(i),
                        }
        elif position is None and pending_entry and (segment_halted or i == pause_row):
            # Entry blocked by halt/pause: drop the pending signal.
            pending_entry = False

        # 3. Stop-loss check on today's low (also on the entry day).
        if position is not None and lows[i] <= position["stop"]:
            if opens[i] < position["stop"]:
                close_position(
                    opens[i] - spread / 2.0 - slippage, dates[i], "gap_stop", i
                )
            else:
                close_position(
                    position["stop"] - spread / 2.0 - slippage, dates[i], "stop", i
                )

        # 4. Holding-cost accrual for calendar days (plan section 4).
        #    Charged once per day for every position open during the day
        #    whose entry was before today: the interval since the previous
        #    trading day.  The entry day itself is never charged (its
        #    entry_row == i); the exit day is charged.  The day's charge
        #    uses the day's close and FX.
        if holding_rate != 0.0 and i > 0:
            gap_days = (dates[i] - dates[i - 1]).days
            day_charge = 0.0
            active = list(closed_today)
            if position is not None:
                active.append(
                    {"size_oz": position["size_oz"],
                     "entry_row": position["entry_row"]}
                )
            for pos in active:
                if pos["entry_row"] < i:
                    day_charge += (
                        pos["size_oz"] * closes[i] / eurusd[i]
                        * holding_rate / DAYS_PER_YEAR * gap_days
                    )
            holding_cost_accrued += day_charge

        # 5. Close of day: liquidation-value equity (net of holding costs),
        #    limits, then signals.
        if position is not None:
            unrealized_eur = (
                ((closes[i] - spread / 2.0 - slippage) - position["entry_price"])
                * position["size_oz"]
                / eurusd[i]
                - 2.0 * commission / eurusd[i]
            )
        else:
            unrealized_eur = 0.0
        equity = float(
            initial_capital_eur + realized_eur - holding_cost_accrued
            + unrealized_eur
        )

        # 5a. Max-drawdown limit (peak resets at the boundary).
        if equity > segment_peak:
            segment_peak = equity
        if segment_peak > 0:
            dd = (segment_peak - equity) / segment_peak
        else:
            dd = 0.0
        if dd >= max_dd and not segment_halted:
            limit_events.append(
                {
                    "segment": segment_of(i),
                    "date": dates[i],
                    "kind": "max_drawdown",
                    "dd_pct": float(dd * 100.0),
                    "equity": float(equity),
                    "peak": float(segment_peak),
                }
            )
            if position is not None:
                close_position(
                    closes[i] - spread / 2.0 - slippage, dates[i], "halt", i
                )
                equity = float(
                    initial_capital_eur + realized_eur - holding_cost_accrued
                )
            segment_halted = True
            pending_entry = False
            pending_exit = False

        # 5b. Signal evaluation at the close (blocked while halted).
        if not segment_halted:
            if position is not None and exit_sig[i]:
                pending_exit = True
            elif position is None and entry_sig[i]:
                pending_entry = True

        # 5c. Daily-loss limit: change vs the previous close.
        if i > 0 and equity_values[i - 1] > 0:
            change = equity / equity_values[i - 1] - 1.0
            if change <= -daily_limit:
                limit_events.append(
                    {
                        "segment": segment_of(i),
                        "date": dates[i],
                        "kind": "daily_loss",
                        "change_pct": float(change * 100.0),
                        "equity": float(equity),
                    }
                )
                pause_row = i + 1
                pending_entry = False

        equity_values.append(equity)
        last_equity = equity

    # Force-close an open position at the last close.
    if position is not None:
        close_position(
            closes[n - 1] - spread / 2.0 - slippage,
            dates[n - 1],
            "end_of_data",
            n - 1,
        )
        # Final equity after the forced close (no unrealized part left).
        equity_values[-1] = float(
            initial_capital_eur + realized_eur - holding_cost_accrued
        )

    equity = pd.Series(equity_values, index=dates, name="equity_eur", dtype=float)
    trades_df = pd.DataFrame(trades, columns=TRADE_COLUMNS)
    return {
        "equity": equity,
        "trades": trades_df,
        "initial_capital_eur": float(initial_capital_eur),
        "boundary": boundary,
        "limit_events": limit_events,
        "holding_cost_total_eur": float(holding_cost_accrued),
        "skipped_entries": skipped_entries,
    }
