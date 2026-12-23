#!/usr/bin/env python3
"""validation/independent.py — independent recomputation (plan section 1b)
and the daily equity/position ledger (plan section 1, inputs).

This module uses NEITHER ``backtest.py`` NOR ``metrics.py``.  Its only
inputs are the trade list produced by the original run (data, not code)
and the daily price / FX series.  From those it reconstructs the daily
equity curve as

    equity(d) = initial + realised P&L(d) + unrealised MTM(d),

where realised P&L(d) is the sum of ``pnl_eur`` of trades closed on or
before day d (each trade's P&L already converted at its exit-day FX),
and unrealised MTM(d) is the liquidation value of the position open at
the close of day d:

    ((close(d) - spread/2 - slippage) - entry_price) * size / eurusd(d)
        - 2 * commission / eurusd(d).

A position entered on day e and exited on day x is open at the closes
of days e .. x-1 (on day x it is closed and its P&L is realised; a
same-day entry+exit is realised on that day and never open at a close).

Ledger columns (plan section 1):
  date, equity_eur (liquidation value), size_oz (open position, 0 if
  flat), entry_price_usd, unrealized_pnl_eur, cum_costs_eur,
  realised_pnl_eur.
``cum_costs_eur`` accumulates spread + slippage + commission actually
paid: at entry (spread/2 + slippage) * size / eurusd(entry day) plus
commission / eurusd(entry day); at exit the same terms at the exit-day
FX.  (FX for the cost conversion is a definitional choice — entry-day FX
for entry costs, exit-day FX for exit costs — documented in the report.)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from validation.common import segment_metrics, split_segments_independent


def trade_row_indices(trades: pd.DataFrame, index: pd.DatetimeIndex):
    """Positional row indices of each trade's entry / exit date."""
    entry_idx = index.get_indexer(pd.DatetimeIndex(trades["entry_date"]))
    exit_idx = index.get_indexer(pd.DatetimeIndex(trades["exit_date"]))
    return entry_idx, exit_idx


def reconstruct_daily_equity(data: pd.DataFrame, trades: pd.DataFrame,
                             initial: float, spread: float, slippage: float,
                             commission: float) -> pd.DataFrame:
    """Reconstruct the daily equity curve + ledger from trades and prices.

    Returns a DataFrame indexed by date with columns:
    equity_eur, size_oz, entry_price_usd, unrealized_pnl_eur,
    cum_costs_eur, realised_pnl_eur.
    """
    index = data.index
    n = len(data)
    closes = data["Close"].to_numpy(dtype=float)
    eurusd = data["eurusd"].to_numpy(dtype=float)
    half_cost = spread / 2.0 + slippage  # USD/oz charged on each side

    entry_idx, exit_idx = trade_row_indices(trades, index)
    pnl_eur = trades["pnl_eur"].to_numpy(dtype=float)
    entry_price = trades["entry_price"].to_numpy(dtype=float)
    size_oz = trades["size_oz"].to_numpy(dtype=float)

    # Realised P&L cumulated by exit day.
    realised_daily = np.zeros(n, dtype=float)
    np.add.at(realised_daily, exit_idx, pnl_eur)
    realised_cum = np.cumsum(realised_daily)

    # Costs paid: entry cost at entry-day FX, exit cost at exit-day FX.
    entry_cost_eur = half_cost * size_oz / eurusd[np.maximum(entry_idx, 0)] \
        + commission / eurusd[np.maximum(entry_idx, 0)]
    exit_cost_eur = half_cost * size_oz / eurusd[np.maximum(exit_idx, 0)] \
        + commission / eurusd[np.maximum(exit_idx, 0)]
    cost_daily = np.zeros(n, dtype=float)
    np.add.at(cost_daily, entry_idx, entry_cost_eur)
    np.add.at(cost_daily, exit_idx, exit_cost_eur)
    cum_costs = np.cumsum(cost_daily)

    # Open position at each close: entry_idx <= i < exit_idx.
    size_open = np.zeros(n, dtype=float)
    entry_open = np.full(n, np.nan, dtype=float)
    unrealized = np.zeros(n, dtype=float)
    for k in range(len(trades)):
        e, x = int(entry_idx[k]), int(exit_idx[k])
        if e < 0 or x < 0:
            continue
        if x > e:  # open at closes e .. x-1
            size_open[e:x] = size_oz[k]
            entry_open[e:x] = entry_price[k]
            seg = slice(e, x)
            unrealized[seg] = (
                ((closes[seg] - half_cost) - entry_price[k])
                * size_oz[k] / eurusd[seg]
                - 2.0 * commission / eurusd[seg]
            )

    equity = initial + realised_cum + unrealized
    return pd.DataFrame(
        {
            "equity_eur": equity,
            "size_oz": size_open,
            "entry_price_usd": entry_open,
            "unrealized_pnl_eur": unrealized,
            "cum_costs_eur": cum_costs,
            "realised_pnl_eur": realised_cum,
        },
        index=index,
    )


def independent_recomputation(data: pd.DataFrame, trades: pd.DataFrame,
                              config: dict, boundary_idx: int) -> dict:
    """Full independent recomputation (1b) for train / test / full period.

    Reconstructs the daily equity curve from trades + prices, splits it
    into segments with the independent split, and computes all metrics
    with the independent implementations in ``validation.common``.
    Returns a dict with the ledger DataFrame and per-segment metrics.
    """
    spread = float(config["spread_usd"])
    slippage = float(config["slippage_usd"])
    commission = float(config["commission_usd"])
    initial = float(config["initial_capital_eur"])
    rf = float(config["risk_free_rate"])

    ledger = reconstruct_daily_equity(
        data, trades, initial, spread, slippage, commission
    )
    equity = ledger["equity_eur"]
    train, test = split_segments_independent(
        equity, trades, boundary_idx, spread, slippage, commission, data
    )
    train_metrics = segment_metrics(
        train["equity"], train["trades"], train["initial_equity_eur"], rf
    )
    test_metrics = segment_metrics(
        test["equity"], test["trades"], test["initial_equity_eur"], rf
    )
    full_metrics = segment_metrics(equity, trades, initial, rf)
    return {
        "ledger": ledger,
        "train": train,
        "test": test,
        "train_metrics": train_metrics,
        "test_metrics": test_metrics,
        "full_metrics": full_metrics,
    }
