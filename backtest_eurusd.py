#!/usr/bin/env python3
"""backtest_eurusd.py (Phase 3).

Chronological backtest engine for the long/short SMA crossover
strategy on spot EUR/USD.

This engine is a generalization of Phase 2 ``backtest.py`` (long-only
XAU/USD). The rules are copied from there and made symmetric for long
and short positions; the Phase 2 file itself is NOT modified. The
only structural differences are:
- a position carries a ``direction`` (+1 long, -1 short);
- signals are ``long_signal`` / ``short_signal`` instead of
  ``entry_signal`` / ``exit_signal``;
- a signal in the opposite direction of an open position closes it
  and opens the reversed position at the same next open;
- OPTIONAL target exit (mean reversion, Phase 3 strategy 2): when
  the frame has boolean columns ``exit_long_signal`` /
  ``exit_short_signal`` (default all False when absent), a target
  signal schedules a PLAIN exit at the next open (reason 'target',
  no reversal). A signal in the opposite direction takes precedence
  over a target exit (it exits AND reverses). Without those columns
  the engine behaves exactly as before (SMA strategy);
- the conversion rate is the EUR/USD price itself (column ``rate``,
  equal to Close), because the account is in EUR and the instrument
  is quoted in USD per 1 EUR;
- every closed trade carries ``cost_eur`` (spread + slippage +
  commission actually paid, in EUR) and ``direction``;
- ``long_only=True`` reproduces the Phase 2 long-only behaviour
  exactly (short signals only exit a long position, never open a
  short). The cross-check in tests/test_phase3_eurusd.py verifies
  that in long-only mode on the XAU/USD data with the Phase 2
  configuration this engine reproduces the Phase 2 results.

Execution rules (exactly as in Phase 2, made symmetric):
- Signals are evaluated after the close of day t; execution at the open of
  day t+1 at the earliest.
- Entry:  long  -> price = open(t+1) + spread/2 + slippage.
           short -> price = open(t+1) - spread/2 - slippage.
- Signal exit:  long  -> price = open(t+1) - spread/2 - slippage.
                short -> price = open(t+1) + spread/2 + slippage.
  (A target exit uses the same open execution price; the trade's
  exit reason is 'target' instead of 'signal'.)
- Stop-loss: checked every day after entry (including the entry day)
  using that day's Low (long) / High (short).
  Long, low <= stop:
    - gap through the stop (open < stop): exit = open - spread/2 - slippage
      (realistic worse price, NOT the stop price), reason 'gap_stop'.
    - otherwise: exit = stop - spread/2 - slippage, reason 'stop'.
  Short, high >= stop:
    - gap through the stop (open > stop): exit = open + spread/2 + slippage,
      reason 'gap_stop'.
    - otherwise: exit = stop + spread/2 + slippage, reason 'stop'.
- Only one position at a time; a new entry only when flat.
- Position size is cost-aware (see strategy_eurusd.position_size_eur):
  capital and risk in EUR, EUR/USD in USD per 1 EUR, converted with
  the EUR/USD close of the signal day t (== the price). The stop uses
  ATR(t) only. The planned loss at a NORMAL stop hit equals the risk
  (0.25 %); a gap through the stop can lose more.
- A position still open at the last bar is closed at the last close
  (long: close - spread/2 - slippage; short: close + spread/2 +
  slippage), reason 'end_of_data'.

Costs of one trade (in EUR, stored as ``cost_eur`` on the trade):
  entry leg  = size_eur * (spread/2 + slippage) / rate(entry day)
  exit leg   = size_eur * (spread/2 + slippage) / rate(exit day)
  commission = 2 * commission_usd / rate(exit day)
  (both commissions are converted at the exit rate, exactly as the
  P&L does in Phase 2: pnl_usd -= 2 * commission, then / rate(exit)).
  The entry leg is charged at the entry-day rate, the exit leg and
  the commissions at the exit-day rate.

Train/test boundary (one continuous simulation) — as in Phase 2:
- run_backtest runs ONCE over the whole frame with ``boundary_idx`` =
  the index of the first test row. A signal from the last train day
  executes on the first test day and a position carries across the
  boundary.
- At the boundary the test's initial state is recorded: the boundary
  date, the equity at the end of the last train day (this is the
  test's starting equity, so train final equity == test initial
  equity), and the open position (or none). The drawdown peak is
  reset to the boundary equity and any halt / daily-loss pause is
  cancelled — the test is an independent evaluation. Trades are
  assigned to a segment by their EXIT date; a trade opened in train
  and closed in test belongs to the test and is flagged
  ``cross_boundary`` (its full P&L is listed with the trade, but only
  the part after the boundary is inside the test's equity move — the
  part before the boundary is already inside the test's starting
  equity). The trade's COST is split the same way: the test row
  carries only the exit-leg cost (the entry leg and the commissions
  are already inside the test's starting equity through the
  liquidation value at the boundary); pre + post == full cost.

Equity curve (EUR, liquidation value):
  equity(d) = initial_capital + realized_pnl_eur + unrealized_pnl_eur(d)
  long:  unrealized = ((close - spread/2 - slippage) - entry) * size
                      / rate(d) - 2 * commission / rate(d)
  short: unrealized = (entry - (close + spread/2 + slippage)) * size
                      / rate(d) - 2 * commission / rate(d)
  i.e. the equity on any day is exactly what the account would hold
  after immediately closing the position at that day's close (both
  commissions are charged at close, so they are also charged in the
  unrealized part). The drawdown and the daily-loss limit are
  computed from this equity.

Safety limits (values from Phase 1, per segment, peak reset at boundary):
- Max drawdown (default 8 %): at every close, dd = (peak - equity) / peak
  on the equity above. If dd >= 8 %, an event is recorded, an open
  position is liquidated at the close liquidation price (reason 'halt',
  the flat per-trade commission is charged in the P&L as for every exit),
  the day's equity is recomputed after the liquidation and trading is
  halted until the end of the segment (no new entries).
- Daily loss limit (default 1 %): if the day's equity change vs the
  previous close is <= -1 %, an event is recorded and no new entries are
  allowed on the next day (an open position stays open). A drawdown halt
  takes priority over the pause.
  The daily-loss rule is a PAUSE ON NEW ENTRIES, not a guaranteed maximum
  daily loss: the loss is only detected at the close, a gap or an open
  position can lose more than 1 % in a single day, and the pause does not
  close open positions. The implementation therefore does NOT guarantee a
  maximum daily loss of 1 %.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from strategy_eurusd import (
    compute_stop_long,
    compute_stop_short,
    position_size_eur,
)
from swap import daily_swap_eur

REQUIRED_COLUMNS = [
    "Open",
    "High",
    "Low",
    "Close",
    "rate",
    "atr",
    "long_signal",
    "short_signal",
]

REQUIRED_CONFIG = [
    "risk_per_trade_pct",
    "stop_atr_mult",
    "spread_usd",
    "slippage_usd",
    "commission_usd",
    "min_position_eur",
    "position_step_eur",
    "max_drawdown_pct",
    "daily_loss_limit_pct",
]

TRADE_COLUMNS = [
    "entry_date",
    "exit_date",
    "entry_price",
    "exit_price",
    "stop_price",
    "size_eur",
    "direction",
    "pnl_usd",
    "pnl_eur",
    "cost_eur",
    "entry_rate",
    "exit_rate",
    "exit_reason",
    "holding_days",
    "cross_boundary",
]


def chronological_split(df: pd.DataFrame, train_frac: float = 0.7):
    """Split rows chronologically: first ``train_frac`` rows = train.

    Copied from Phase 2 ``backtest.chronological_split`` (unchanged):
    the split is by row count on the already date-sorted frame, so
    max(train dates) < min(test dates) by construction.
    """
    if not 0.0 < train_frac < 1.0:
        raise ValueError("train_frac must be between 0 and 1")
    if len(df) < 2:
        raise ValueError("need at least 2 rows to split")
    n_train = int(len(df) * train_frac)
    n_train = max(1, min(n_train, len(df) - 1))
    return df.iloc[:n_train].copy(), df.iloc[n_train:].copy()


def _entry_price(direction: int, open_price: float, spread: float, slippage: float) -> float:
    """Execution price of an entry at the open (long pays the ask)."""
    if direction > 0:
        return float(open_price) + spread / 2.0 + slippage
    return float(open_price) - spread / 2.0 - slippage


def _exit_price_at_open(direction: int, open_price: float, spread: float, slippage: float) -> float:
    """Execution price of a signal exit at the open (long sells the bid)."""
    if direction > 0:
        return float(open_price) - spread / 2.0 - slippage
    return float(open_price) + spread / 2.0 + slippage


def _liquidation_price(direction: int, close_price: float, spread: float, slippage: float) -> float:
    """Price at which the position could be closed at the close."""
    if direction > 0:
        return float(close_price) - spread / 2.0 - slippage
    return float(close_price) + spread / 2.0 + slippage


def run_backtest(
    df: pd.DataFrame,
    config: dict,
    initial_capital_eur: float,
    boundary_idx: int | None = None,
    long_only: bool = False,
    swap_provider=None,
) -> dict:
    """Run ONE continuous backtest over ``df`` (date-sorted, indicators+signals).

    ``boundary_idx`` is the positional index of the first test row (or None
    for a single segment with no boundary). The simulation runs through the
    boundary without interruption; only the evaluation (peak, halt, pause)
    resets there. ``long_only=True`` reproduces the Phase 2 long-only
    behaviour exactly (short signals only exit a long position, never
    open a short); it exists for the cross-check against Phase 2.

    ``swap_provider`` (a ``swap.SwapProvider`` or None) adds overnight
    financing: for every night a position is held, the swap leg for
    that night is added to the equity at the close of day i (only
    while the position is still open after the halt check — a
    halt-liquidated position pays no further financing). The swap
    NEVER changes signals, entries or exits (those depend on price,
    not on equity); it changes the equity, and therefore the size of
    later positions and the limit evaluation. With
    ``swap_provider=None`` (default) the run is byte-identical to the
    reference run without swaps.

    Returns a dict with:
      - "equity": pd.Series of daily equity in EUR (one value per row).
      - "trades": pd.DataFrame with one row per closed trade (column
        ``cross_boundary`` flags trades opened in train, closed in test;
        ``direction`` is "long" or "short"; ``cost_eur`` is the spread +
        slippage + commission actually paid, in EUR).
      - "initial_capital_eur": the starting capital.
      - "boundary": None, or a dict with index, date, equity (equity at the
        end of the last train day), position (open position crossing the
        boundary, or None), halted_before (was train halted at the end),
        last_train_date, and — when a position is open at the boundary —
        liquidation_price (liquidation price at the last train close),
        boundary_close, boundary_rate, unrealized_eur and unrealized_usd
        (the position's unrealized P&L at the boundary, i.e. the part of
        its P&L that belongs to the train side; split_segments uses it to
        split a cross-boundary trade).
      - "limit_events": list of dicts {segment, date, kind, ...} with kind
        'max_drawdown' or 'daily_loss'.
      - "spread_usd" / "slippage_usd" / "commission_usd": the cost
        parameters (needed by split_segments for the cost split).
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
    min_size = float(config["min_position_eur"])
    step = float(config["position_step_eur"])
    max_dd = float(config["max_drawdown_pct"]) / 100.0
    daily_limit = float(config["daily_loss_limit_pct"]) / 100.0

    opens = df["Open"].to_numpy(dtype=float)
    highs = df["High"].to_numpy(dtype=float)
    lows = df["Low"].to_numpy(dtype=float)
    closes = df["Close"].to_numpy(dtype=float)
    rates = df["rate"].to_numpy(dtype=float)
    atr = df["atr"].to_numpy(dtype=float)
    long_sig = df["long_signal"].fillna(False).to_numpy(dtype=bool)
    short_sig = df["short_signal"].fillna(False).to_numpy(dtype=bool)
    dates = df.index
    n = len(df)
    # Optional target-exit columns (mean reversion): absent = all False,
    # so strategies without them (SMA) behave exactly as before.
    exit_long_sig = (
        df["exit_long_signal"].fillna(False).to_numpy(dtype=bool)
        if "exit_long_signal" in df.columns
        else np.zeros(n, dtype=bool)
    )
    exit_short_sig = (
        df["exit_short_signal"].fillna(False).to_numpy(dtype=bool)
        if "exit_short_signal" in df.columns
        else np.zeros(n, dtype=bool)
    )

    if boundary_idx is not None and not 0 < boundary_idx < n:
        raise ValueError("boundary_idx must be between 1 and len(df) - 1")

    def segment_of(i: int) -> str:
        if boundary_idx is None:
            return "full"
        return "train" if i < boundary_idx else "test"

    trades: list[dict] = []
    equity_values: list[float] = []
    limit_events: list[dict] = []
    swap_legs: list[dict] = []
    realized_eur = 0.0
    swap_total_eur = 0.0
    last_equity = float(initial_capital_eur)
    position = None  # dict(entry_price, stop, size_eur, direction, entry_date, entry_row)
    pending_exit = False
    pending_exit_reason = "signal"  # "signal" (exit+maybe reversal) or "target" (plain exit)
    pending_entry_dir = 0  # 0 = none, +1 = long, -1 = short
    boundary = None
    segment_peak = float(initial_capital_eur)
    segment_halted = False
    pause_row: int | None = None

    def close_position(
        exit_price: float, exit_date, reason: str, exit_row: int
    ) -> None:
        nonlocal realized_eur, position
        direction = int(position["direction"])
        pnl_usd = (
            direction
            * (float(exit_price) - position["entry_price"])
            * position["size_eur"]
        )
        pnl_usd -= 2.0 * commission  # commission per side: entry + exit
        pnl_eur = pnl_usd / float(rates[exit_row])
        realized_eur += pnl_eur
        leg_usd = position["size_eur"] * (spread / 2.0 + slippage)
        cost_eur = (
            leg_usd / float(rates[position["entry_row"]])
            + (leg_usd + 2.0 * commission) / float(rates[exit_row])
        )
        cross = bool(
            boundary_idx is not None
            and position["entry_row"] < boundary_idx <= exit_row
        )
        trades.append(
            {
                "entry_date": position["entry_date"],
                "exit_date": exit_date,
                "entry_price": position["entry_price"],
                "exit_price": float(exit_price),
                "stop_price": position["stop"],
                "size_eur": position["size_eur"],
                "direction": "long" if direction > 0 else "short",
                "pnl_usd": float(pnl_usd),
                "pnl_eur": float(pnl_eur),
                "cost_eur": float(cost_eur),
                "entry_rate": float(rates[position["entry_row"]]),
                "exit_rate": float(rates[exit_row]),
                "exit_reason": reason,
                "holding_days": (exit_date - position["entry_date"]).days,
                "cross_boundary": cross,
            }
        )
        position = None

    for i in range(n):
        # 0. Train/test boundary: record the test's initial state and reset
        #    the per-segment evaluation state (peak, halt, pause). Pending
        #    entry/exit signals are NOT cancelled: a signal from the last
        #    train day executes on the first test day.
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
                "boundary_rate": None,
                "unrealized_eur": None,
                "unrealized_usd": None,
            }
            if position is not None:
                # Liquidation value of the open position at the close of
                # the last train day (same formula as the equity curve):
                # this is the part of the trade's P&L that belongs to the
                # TRAIN side of the boundary. The test side gets the rest
                # (see split_segments).
                b_close = float(closes[i - 1])
                b_rate = float(rates[i - 1])
                direction = int(position["direction"])
                liq_price = _liquidation_price(
                    direction, b_close, spread, slippage
                )
                boundary["liquidation_price"] = float(liq_price)
                boundary["boundary_close"] = b_close
                boundary["boundary_rate"] = b_rate
                boundary["unrealized_eur"] = float(
                    direction
                    * (liq_price - position["entry_price"])
                    * position["size_eur"]
                    / b_rate
                    - 2.0 * commission / b_rate
                )
                boundary["unrealized_usd"] = float(
                    direction
                    * (liq_price - position["entry_price"])
                    * position["size_eur"]
                    - 2.0 * commission
                )
            segment_peak = float(equity_values[i - 1])
            segment_halted = False
            pause_row = None

        if pause_row is not None and i > pause_row:
            pause_row = None

        # 1. Pending signal exit: execute at today's open.
        if position is not None and pending_exit:
            pending_exit = False
            reason = pending_exit_reason
            pending_exit_reason = "signal"
            close_position(
                _exit_price_at_open(
                    int(position["direction"]), opens[i], spread, slippage
                ),
                dates[i],
                reason,
                i,
            )

        # 2. Pending entry: execute at today's open (uses signal day i-1).
        #    Blocked while halted or on a daily-loss pause day.
        if position is None and pending_entry_dir != 0 and not segment_halted and i != pause_row:
            direction = int(pending_entry_dir)
            pending_entry_dir = 0
            if i > 0:
                atr_sig = atr[i - 1]
                rate_sig = rates[i - 1]
                if atr_sig == atr_sig and atr_sig > 0:  # not NaN
                    entry_price = _entry_price(direction, opens[i], spread, slippage)
                    if direction > 0:
                        stop = compute_stop_long(entry_price, atr_sig, stop_mult)
                    else:
                        stop = compute_stop_short(entry_price, atr_sig, stop_mult)
                    size = position_size_eur(
                        last_equity, risk_frac, rate_sig,
                        entry_price, stop, spread, slippage, commission,
                        min_size, step,
                    )
                    if size >= min_size:
                        position = {
                            "entry_price": float(entry_price),
                            "stop": float(stop),
                            "size_eur": float(size),
                            "direction": direction,
                            "entry_date": dates[i],
                            "entry_row": int(i),
                        }
        elif position is None and pending_entry_dir != 0 and (segment_halted or i == pause_row):
            # Entry blocked by halt/pause: drop the pending signal.
            pending_entry_dir = 0

        # 3. Stop-loss check on today's low/high (also on the entry day).
        if position is not None:
            direction = int(position["direction"])
            if direction > 0 and lows[i] <= position["stop"]:
                if opens[i] < position["stop"]:
                    # Gap through the stop: realistic worse execution price.
                    close_position(
                        opens[i] - spread / 2.0 - slippage, dates[i], "gap_stop", i
                    )
                else:
                    close_position(
                        position["stop"] - spread / 2.0 - slippage, dates[i], "stop", i
                    )
            elif direction < 0 and highs[i] >= position["stop"]:
                if opens[i] > position["stop"]:
                    close_position(
                        opens[i] + spread / 2.0 + slippage, dates[i], "gap_stop", i
                    )
                else:
                    close_position(
                        position["stop"] + spread / 2.0 + slippage, dates[i], "stop", i
                    )

        # 4. Close of day: liquidation-value equity, limits, then signals.
        if position is not None:
            direction = int(position["direction"])
            liq_price = _liquidation_price(
                direction, closes[i], spread, slippage
            )
            unrealized_eur = (
                direction
                * (liq_price - position["entry_price"])
                * position["size_eur"]
                / rates[i]
                - 2.0 * commission / rates[i]
            )
        else:
            unrealized_eur = 0.0
        equity = (
            float(initial_capital_eur)
            + realized_eur
            + unrealized_eur
            + swap_total_eur
        )

        # 4a. Max-drawdown limit (peak resets at the boundary).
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
                    _liquidation_price(
                        int(position["direction"]), closes[i], spread, slippage
                    ),
                    dates[i],
                    "halt",
                    i,
                )
                equity = (
                    float(initial_capital_eur) + realized_eur + swap_total_eur
                )
            segment_halted = True
            pending_exit = False
            pending_exit_reason = "signal"
            pending_entry_dir = 0

        # 4a2. Overnight financing (swap): charged at the close of day i
        #     for the night i -> i+1, only while the position is still
        #     open after the halt check above (a halt-liquidated
        #     position pays no further financing). Added to the equity
        #     before the signal evaluation and the daily-loss check
        #     below, so later position sizes and the limits see it.
        if swap_provider is not None and position is not None and i + 1 < n:
            direction = int(position["direction"])
            nights = int((dates[i + 1] - dates[i]).days)
            r_eur, r_usd = swap_provider.rates_for(dates[i])
            leg = daily_swap_eur(
                direction, float(position["size_eur"]), r_eur, r_usd, nights
            )
            swap_total_eur += leg
            equity += leg
            swap_legs.append(
                {
                    "date": dates[i],
                    "nights": nights,
                    "direction": "long" if direction > 0 else "short",
                    "size_eur": float(position["size_eur"]),
                    "r_eur_pct": float(r_eur),
                    "r_usd_pct": float(r_usd),
                    "swap_eur": float(leg),
                }
            )

        # 4b. Signal evaluation at the close (blocked while halted).
        if not segment_halted:
            if position is not None:
                direction = int(position["direction"])
                if direction > 0 and short_sig[i]:
                    pending_exit = True
                    pending_exit_reason = "signal"
                    if not long_only:
                        pending_entry_dir = -1  # reversal into short
                elif direction < 0 and long_sig[i]:
                    pending_exit = True
                    pending_exit_reason = "signal"
                    pending_entry_dir = 1  # reversal into long
                elif direction > 0 and exit_long_sig[i]:
                    # Target exit (mean reversion): plain exit at the
                    # next open, no reversal. The opposite-direction
                    # signal above takes precedence (it exits AND
                    # reverses).
                    pending_exit = True
                    pending_exit_reason = "target"
                elif direction < 0 and exit_short_sig[i]:
                    pending_exit = True
                    pending_exit_reason = "target"
            else:
                if long_sig[i]:
                    pending_entry_dir = 1
                elif short_sig[i] and not long_only:
                    pending_entry_dir = -1

        # 4c. Daily-loss limit: change vs the previous close.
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
                pending_entry_dir = 0

        equity_values.append(equity)
        last_equity = equity

    # Force-close an open position at the last close.
    if position is not None:
        close_position(
            _liquidation_price(
                int(position["direction"]), closes[n - 1], spread, slippage
            ),
            dates[n - 1],
            "end_of_data",
            n - 1,
        )
        # Final equity after the forced close (no unrealized part left;
        # swap accrued so far stays in the account).
        equity_values[-1] = (
            float(initial_capital_eur) + realized_eur + swap_total_eur
        )

    equity = pd.Series(equity_values, index=dates, name="equity_eur", dtype=float)
    trades_df = pd.DataFrame(trades, columns=TRADE_COLUMNS)
    return {
        "equity": equity,
        "trades": trades_df,
        "swap_legs": swap_legs,
        "swap_total_eur": float(swap_total_eur),
        "initial_capital_eur": float(initial_capital_eur),
        "boundary": boundary,
        "limit_events": limit_events,
        # Cost parameters, needed by split_segments for the cost split of
        # a cross-boundary trade (exit leg only goes to the test side).
        "spread_usd": float(spread),
        "slippage_usd": float(slippage),
        "commission_usd": float(commission),
    }


def total_costs_eur(trades: pd.DataFrame) -> float:
    """Total trading costs in EUR (spread + slippage + commission) of the trades."""
    if trades is None or len(trades) == 0:
        return 0.0
    return float(trades["cost_eur"].astype(float).sum())


def split_segments(result: dict, boundary_idx: int) -> tuple[dict, dict]:
    """Split a continuous run into train/test segment dicts for evaluation.

    Adapted from Phase 2 ``backtest.split_segments`` (same rules, plus
    the trade ``direction`` and the cost split): train equity is the
    curve up to the boundary (initial capital = the run's initial
    capital). Test equity starts with the boundary point (equity at the
    end of the last train day) so the first test return and the test
    drawdown are measured from the boundary equity; test initial equity
    == train final equity by construction. Trades are assigned by exit
    date; a trade opened in train and closed in test belongs to the
    test. Its P&L is SPLIT at the boundary: the part before the
    boundary is already inside the test's starting equity (as the
    position's unrealized liquidation value at the last train close),
    so the test trade row carries only the part AFTER the boundary
    (entry_date = first test day, entry_price = liquidation price at
    the boundary). The same split applies to the trade's COST: the
    test row carries only the exit-leg cost; the entry leg and the
    commissions are already inside the test's starting equity. The
    full trade with its split (full / pre-boundary / post-boundary
    P&L and cost, in EUR and USD) is returned separately as
    ``cross_boundary_detail`` for the report. pre + post == full, in
    both currencies and for the cost. Limit events are split by their
    date.
    """
    equity = result["equity"]
    trades = result["trades"]
    boundary = result["boundary"]
    if boundary is None or boundary["index"] != boundary_idx:
        raise ValueError("split_segments: result has no matching boundary")
    boundary_date = boundary["date"]
    boundary_equity = float(boundary["equity"])
    initial = float(result["initial_capital_eur"])
    dates = equity.index

    train_equity = equity.iloc[:boundary_idx]
    test_equity = pd.concat(
        [
            pd.Series(
                [boundary_equity],
                index=[dates[boundary_idx - 1]],
                name="equity_eur",
                dtype=float,
            ),
            equity.iloc[boundary_idx:],
        ]
    )

    if len(trades):
        train_trades = trades[trades["exit_date"] < boundary_date].copy()
        test_trades = trades[trades["exit_date"] >= boundary_date].copy()
    else:
        train_trades = trades.copy()
        test_trades = trades.copy()

    # Split a cross-boundary trade's P&L and cost at the boundary so the
    # test segment's metrics only see the part after the boundary.
    cross_detail: list[dict] = []
    if len(test_trades) and boundary.get("liquidation_price") is not None:
        cross_idx = test_trades.index[test_trades["cross_boundary"]]
        for j in cross_idx:
            orig = trades.loc[j]
            post_eur = float(orig["pnl_eur"]) - float(boundary["unrealized_eur"])
            post_usd = float(orig["pnl_usd"]) - float(boundary["unrealized_usd"])
            # Cost split: the test side carries only the exit-leg cost;
            # the entry leg + commissions are already in the boundary
            # equity. pre = full - post by construction.
            leg_per_unit = (
                float(result["spread_usd"]) / 2.0
                + float(result["slippage_usd"])
            )
            post_cost_eur = (
                float(orig["size_eur"]) * leg_per_unit / float(orig["exit_rate"])
            )
            pre_cost_eur = float(orig["cost_eur"]) - post_cost_eur
            test_trades.loc[j, "entry_date"] = boundary_date
            test_trades.loc[j, "entry_price"] = float(
                boundary["liquidation_price"]
            )
            test_trades.loc[j, "pnl_eur"] = post_eur
            test_trades.loc[j, "pnl_usd"] = post_usd
            test_trades.loc[j, "cost_eur"] = post_cost_eur
            test_trades.loc[j, "holding_days"] = int(
                (orig["exit_date"] - boundary_date).days
            )
            cross_detail.append(
                {
                    "entry_date": orig["entry_date"],
                    "exit_date": orig["exit_date"],
                    "entry_price": float(orig["entry_price"]),
                    "exit_price": float(orig["exit_price"]),
                    "size_eur": float(orig["size_eur"]),
                    "direction": str(orig["direction"]),
                    "exit_reason": orig["exit_reason"],
                    "pnl_eur_full": float(orig["pnl_eur"]),
                    "pnl_eur_pre": float(boundary["unrealized_eur"]),
                    "pnl_eur_post": post_eur,
                    "pnl_usd_full": float(orig["pnl_usd"]),
                    "pnl_usd_pre": float(boundary["unrealized_usd"]),
                    "pnl_usd_post": post_usd,
                    "cost_eur_full": float(orig["cost_eur"]),
                    "cost_eur_pre": float(pre_cost_eur),
                    "cost_eur_post": float(post_cost_eur),
                }
            )

    if len(test_trades):
        cross = test_trades[test_trades["cross_boundary"]].copy()
    else:
        cross = test_trades.copy()

    train_events = [
        e for e in result["limit_events"] if e["segment"] == "train"
    ]
    test_events = [
        e for e in result["limit_events"] if e["segment"] == "test"
    ]

    def _halted(events: list[dict]) -> tuple[bool, object]:
        for event in events:
            if event["kind"] == "max_drawdown":
                return True, event["date"]
        return False, None

    train_halted, train_halt_date = _halted(train_events)
    test_halted, test_halt_date = _halted(test_events)

    train = {
        "equity": train_equity,
        "trades": train_trades,
        "initial_equity_eur": initial,
        "start": str(train_equity.index.min().date()),
        "end": str(train_equity.index.max().date()),
        "n_rows": int(boundary_idx),
        "limit_events": train_events,
        "halted": train_halted,
        "halt_date": train_halt_date,
        "cross_boundary_trades": cross,
        "cross_boundary_detail": cross_detail,
    }
    test = {
        "equity": test_equity,
        "trades": test_trades,
        "initial_equity_eur": boundary_equity,
        "start": str(dates[boundary_idx].date()),
        "end": str(dates[-1].date()),
        "n_rows": int(len(dates) - boundary_idx),
        "limit_events": test_events,
        "halted": test_halted,
        "halt_date": test_halt_date,
        "cross_boundary_trades": cross,
        "cross_boundary_detail": cross_detail,
    }
    return train, test
