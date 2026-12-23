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
- Position size is FX-aware and cost-aware (see strategy.position_size):
  capital and risk in EUR, XAU/USD in USD/oz, converted with the EUR/USD
  close of the signal day t. The stop uses ATR(t) only. The planned loss
  at a NORMAL stop hit equals the risk (0.25 %); a gap through the stop
  can lose more.
- A position still open at the last bar is closed at the last close
  (minus spread/2 + slippage), reason 'end_of_data'.

Train/test boundary (one continuous simulation):
- run_backtest runs ONCE over the whole frame with ``boundary_idx`` = the
  index of the first test row. A signal from the last train day executes
  on the first test day and a position carries across the boundary.
- At the boundary the test's initial state is recorded: the boundary date,
  the equity at the end of the last train day (this is the test's starting
  equity, so train final equity == test initial equity), and the open
  position (or none). The drawdown peak is reset to the boundary equity
  and any halt / daily-loss pause is cancelled — the test is an independent
  evaluation. Trades are assigned to a segment by their EXIT date; a trade
  opened in train and closed in test belongs to the test and is flagged
  ``cross_boundary`` (its full P&L is listed with the trade, but only the
  part after the boundary is inside the test's equity move — the part
  before the boundary is already inside the test's starting equity).

Equity curve (EUR, liquidation value):
  equity(d) = initial_capital + realized_pnl_eur + unrealized_pnl_eur(d)
  unrealized_pnl_eur(d) = ((close(d) - spread/2 - slippage) - entry_price)
                          * size_oz / eurusd(d) - 2 * commission / eurusd(d)
  i.e. the equity on any day is exactly what the account would hold after
  immediately closing the position at that day's close (both commissions
  are charged at close, so they are also charged in the unrealized part).
  The drawdown and the daily-loss limit are computed from this equity.

Safety limits (values from Phase 1, per segment, peak reset at boundary):
- Max drawdown (default 8 %): at every close, dd = (peak - equity) / peak
  on the equity above. If dd >= 8 %, an event is recorded, an open
  position is liquidated at close - spread/2 - slippage (reason 'halt',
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
    df: pd.DataFrame,
    config: dict,
    initial_capital_eur: float,
    boundary_idx: int | None = None,
) -> dict:
    """Run ONE continuous backtest over ``df`` (date-sorted, indicators+signals).

    ``boundary_idx`` is the positional index of the first test row (or None
    for a single segment with no boundary). The simulation runs through the
    boundary without interruption; only the evaluation (peak, halt, pause)
    resets there. See the module docstring for the full rule set.

    Returns a dict with:
      - "equity": pd.Series of daily equity in EUR (one value per row).
      - "trades": pd.DataFrame with one row per closed trade (column
        ``cross_boundary`` flags trades opened in train, closed in test).
      - "initial_capital_eur": the starting capital.
      - "boundary": None, or a dict with index, date, equity (equity at the
        end of the last train day), position (open position crossing the
        boundary, or None), halted_before (was train halted at the end),
        last_train_date, and — when a position is open at the boundary —
        liquidation_price (liquidation price at the last train close),
        boundary_close, boundary_eurusd, unrealized_eur and unrealized_usd
        (the position's unrealized P&L at the boundary, i.e. the part of
        its P&L that belongs to the train side; split_segments uses it to
        split a cross-boundary trade).
      - "limit_events": list of dicts {segment, date, kind, ...} with kind
        'max_drawdown' or 'daily_loss'.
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
    max_dd = float(config["max_drawdown_pct"]) / 100.0
    daily_limit = float(config["daily_loss_limit_pct"]) / 100.0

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
    realized_eur = 0.0
    last_equity = float(initial_capital_eur)
    position = None  # dict(entry_price, stop, size_oz, entry_date, entry_row)
    pending_entry = False
    pending_exit = False
    boundary = None
    segment_peak = float(initial_capital_eur)
    segment_halted = False
    pause_row: int | None = None

    def close_position(
        exit_price: float, exit_date, reason: str, exit_row: int
    ) -> None:
        nonlocal realized_eur, position
        pnl_usd = (exit_price - position["entry_price"]) * position["size_oz"]
        pnl_usd -= 2.0 * commission  # commission per side: entry + exit
        pnl_eur = pnl_usd / float(eurusd[exit_row])
        realized_eur += pnl_eur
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
                "boundary_eurusd": None,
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

        # 1. Pending signal exit: execute at today's open.
        if position is not None and pending_exit:
            pending_exit = False
            close_position(opens[i] - spread / 2.0 - slippage, dates[i], "signal", i)

        # 2. Pending entry: execute at today's open (uses signal day i-1).
        #    Blocked while halted or on a daily-loss pause day.
        if position is None and pending_entry and not segment_halted and i != pause_row:
            pending_entry = False
            if i > 0:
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
                # Gap through the stop: realistic worse execution price.
                close_position(
                    opens[i] - spread / 2.0 - slippage, dates[i], "gap_stop", i
                )
            else:
                close_position(
                    position["stop"] - spread / 2.0 - slippage, dates[i], "stop", i
                )

        # 4. Close of day: liquidation-value equity, limits, then signals.
        if position is not None:
            unrealized_eur = (
                ((closes[i] - spread / 2.0 - slippage) - position["entry_price"])
                * position["size_oz"]
                / eurusd[i]
                - 2.0 * commission / eurusd[i]
            )
        else:
            unrealized_eur = 0.0
        equity = float(initial_capital_eur) + realized_eur + unrealized_eur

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
                    closes[i] - spread / 2.0 - slippage, dates[i], "halt", i
                )
                equity = float(initial_capital_eur) + realized_eur
            segment_halted = True
            pending_entry = False
            pending_exit = False

        # 4b. Signal evaluation at the close (blocked while halted).
        if not segment_halted:
            if position is not None and exit_sig[i]:
                pending_exit = True
            elif position is None and entry_sig[i]:
                pending_entry = True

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
        equity_values[-1] = float(initial_capital_eur) + realized_eur

    equity = pd.Series(equity_values, index=dates, name="equity_eur", dtype=float)
    trades_df = pd.DataFrame(trades, columns=TRADE_COLUMNS)
    return {
        "equity": equity,
        "trades": trades_df,
        "initial_capital_eur": float(initial_capital_eur),
        "boundary": boundary,
        "limit_events": limit_events,
    }


def split_segments(result: dict, boundary_idx: int) -> tuple[dict, dict]:
    """Split a continuous run into train/test segment dicts for evaluation.

    ``result`` is the dict returned by :func:`run_backtest` with the same
    ``boundary_idx``. Train equity is the curve up to the boundary (initial
    capital = the run's initial capital). Test equity starts with the
    boundary point (equity at the end of the last train day) so the first
    test return and the test drawdown are measured from the boundary
    equity; test initial equity == train final equity by construction.
    Trades are assigned by exit date; a trade opened in train and closed
    in test belongs to the test. Its P&L is SPLIT at the boundary: the
    part before the boundary is already inside the test's starting equity
    (as the position's unrealized liquidation value at the last train
    close), so the test trade row carries only the part AFTER the boundary
    (entry_date = first test day, entry_price = liquidation price at the
    boundary). The full trade with its split (full / pre-boundary / post-
    boundary P&L, in EUR and USD) is returned separately as
    ``cross_boundary_detail`` for the report. pre + post == full, in both
    currencies. Limit events are split by their date.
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

    # Split a cross-boundary trade's P&L at the boundary so the test
    # segment's metrics only see the part after the boundary.
    cross_detail: list[dict] = []
    if len(test_trades) and boundary.get("liquidation_price") is not None:
        cross_idx = test_trades.index[test_trades["cross_boundary"]]
        for j in cross_idx:
            orig = trades.loc[j]
            post_eur = float(orig["pnl_eur"]) - float(boundary["unrealized_eur"])
            post_usd = float(orig["pnl_usd"]) - float(boundary["unrealized_usd"])
            test_trades.loc[j, "entry_date"] = boundary_date
            test_trades.loc[j, "entry_price"] = float(
                boundary["liquidation_price"]
            )
            test_trades.loc[j, "pnl_eur"] = post_eur
            test_trades.loc[j, "pnl_usd"] = post_usd
            test_trades.loc[j, "holding_days"] = int(
                (orig["exit_date"] - boundary_date).days
            )
            cross_detail.append(
                {
                    "entry_date": orig["entry_date"],
                    "exit_date": orig["exit_date"],
                    "entry_price": float(orig["entry_price"]),
                    "exit_price": float(orig["exit_price"]),
                    "size_oz": float(orig["size_oz"]),
                    "exit_reason": orig["exit_reason"],
                    "pnl_eur_full": float(orig["pnl_eur"]),
                    "pnl_eur_pre": float(boundary["unrealized_eur"]),
                    "pnl_eur_post": post_eur,
                    "pnl_usd_full": float(orig["pnl_usd"]),
                    "pnl_usd_pre": float(boundary["unrealized_usd"]),
                    "pnl_usd_post": post_usd,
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
