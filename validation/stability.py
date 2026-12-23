#!/usr/bin/env python3
"""validation/stability.py — stability across time periods (plan section 5).

  * Decades 1970-1979, 1980-1989, 1990-1999, 2000-2009, 2010-2019,
    2020-2026 and rolling 5-year windows (1970-1974, ..., 2022-2026).
  * Trade counts and trade-based metrics (win rate, profit factor) are
    assigned by the trade's CLOSING date (same convention as the report).
  * P&L by decade is computed from DAILY mark-to-market contributions
    to equity (from the daily ledger): each trading day's equity change
    is credited to the decade that day belongs to; a trade crossing a
    decade boundary is thus spread over the days its P&L actually
    accrued on.
  * Concentration (plan step 3): for a set of contributions c_i,
    G+ = sum of max(c_i, 0), G- = sum of min(c_i, 0), net = G+ + G-.
    A positive contribution's share is c_i / G+.  A negative
    contribution is reported in EUR and as a share of G- (c_i / G-).
    If |net| < 10 % of G+, percentage shares are unstable and the table
    reports EUR amounts with the note "nestabilne, vid EUR".
  * "Without top 3" counterfactual: a NEW CONTINUOUS recomputation via
    the validation engine with the three identified entries skipped
    (top 3 test trades for the test counterfactual, top 3 of the whole
    period for the full-period one — two runs); positions are re-sized
    from the new equity path and limits are evaluated on the new path.
    NEVER a subtraction of P&L.
  * Small sample: a decade/window with < 10 trades is "mala vzorka".
"""

from __future__ import annotations

import pandas as pd

from validation.common import segment_metrics, split_segments_independent
from validation.engine import run_validation_backtest

DECADES = [
    ("1970-1979", "1970-01-01", "1979-12-31"),
    ("1980-1989", "1980-01-01", "1989-12-31"),
    ("1990-1999", "1990-01-01", "1999-12-31"),
    ("2000-2009", "2000-01-01", "2009-12-31"),
    ("2010-2019", "2010-01-01", "2019-12-31"),
    ("2020-2026", "2020-01-01", "2026-12-31"),
]


def rolling_windows(start_year: int = 1970, end_year: int = 2026,
                    width: int = 5) -> list[tuple[str, str, str]]:
    """Rolling 5-year windows: (label, start, end)."""
    out = []
    for y in range(start_year, end_year - width + 2):
        out.append((f"{y}-{y + width - 1}", f"{y}-01-01",
                    f"{y + width - 1}-12-31"))
    return out


def window_metrics(equity: pd.Series, trades: pd.DataFrame,
                   start: str, end: str, initial: float,
                   risk_free_rate: float = 0.0) -> dict:
    """Metrics for one time window from the continuous equity curve.

    The window's equity series starts with the equity at the close of
    the last trading day before the window (or the initial capital for
    the first window), so returns and drawdown are measured from the
    window's starting equity.  Trades are assigned by closing date.
    """
    start_ts, end_ts = pd.Timestamp(start), pd.Timestamp(end)
    window_eq = equity[(equity.index >= start_ts) & (equity.index <= end_ts)]
    before = equity[equity.index < start_ts]
    start_equity = float(before.iloc[-1]) if len(before) else float(initial)
    if len(window_eq):
        if len(before):
            start_idx = before.index[-1]
        else:
            start_idx = window_eq.index[0] - pd.Timedelta(days=1)
        start_point = pd.Series(
            [start_equity],
            index=[start_idx],
            name="equity_eur", dtype=float,
        )
        eq = pd.concat([start_point, window_eq])
    else:
        eq = pd.Series([start_equity], index=[start_ts],
                       name="equity_eur", dtype=float)
    window_trades = trades[
        (trades["exit_date"] >= start_ts) & (trades["exit_date"] <= end_ts)
    ] if len(trades) else trades
    metrics = segment_metrics(eq, window_trades, start_equity,
                              risk_free_rate)
    metrics["start_equity_eur"] = start_equity
    return metrics


def daily_contributions_by_decade(ledger: pd.DataFrame,
                                  initial: float) -> dict:
    """Daily MTM contributions to equity, summed per decade.

    The daily contribution is the day's equity change (mark-to-market,
    including unrealised moves of open positions and that day's costs).
    The first day contributes equity[0] - initial capital.
    """
    equity = ledger["equity_eur"]
    contrib = equity.diff()
    contrib.iloc[0] = equity.iloc[0] - float(initial)
    decades = {}
    for label, start, end in DECADES:
        mask = (ledger.index >= pd.Timestamp(start)) & (
            ledger.index <= pd.Timestamp(end))
        decades[label] = float(contrib[mask].sum())
    return decades


def concentration(contributions) -> dict:
    """G+ / G- / net and per-contribution shares (plan section 5, step 3).

    ``contributions`` is a list of (label, value_eur) pairs.
    """
    values = [v for _label, v in contributions]
    g_pos = float(sum(max(v, 0.0) for v in values))
    g_neg = float(sum(min(v, 0.0) for v in values))
    net = g_pos + g_neg
    stable = abs(net) >= 0.10 * g_pos if g_pos > 0 else False
    rows = []
    for label, v in contributions:
        if v > 0:
            share = (v / g_pos) if g_pos > 0 else 0.0
            rows.append({"label": label, "pnl_eur": float(v),
                         "share_of_g_pos": float(share) if stable else None,
                         "share_stable": bool(stable)})
        else:
            share = (v / g_neg) if g_neg < 0 else 0.0
            rows.append({"label": label, "pnl_eur": float(v),
                         "share_of_g_neg": float(share) if stable else None,
                         "share_stable": bool(stable)})
    return {
        "g_pos": g_pos,
        "g_neg": g_neg,
        "net": net,
        "shares_stable": bool(stable),
        "rows": rows,
    }


def top_trades(trades: pd.DataFrame, n: int = 3) -> pd.DataFrame:
    """The n trades with the highest P&L in EUR."""
    return trades.sort_values("pnl_eur", ascending=False).head(n)


def counterfactual_without_top3(data: pd.DataFrame, config: dict,
                                boundary_idx: int,
                                top3_entry_dates) -> dict:
    """New continuous recomputation with the top-3 entries skipped.

    Returns train/test metrics of the recomputed run.
    """
    result = run_validation_backtest(
        data, config, float(config["initial_capital_eur"]),
        boundary_idx=boundary_idx,
        skip_entry_dates={pd.Timestamp(d) for d in top3_entry_dates},
    )
    train, test = split_segments_independent(
        result["equity"], result["trades"], boundary_idx,
        float(config["spread_usd"]), float(config["slippage_usd"]),
        float(config["commission_usd"]), data,
    )
    rf = float(config["risk_free_rate"])
    return {
        "train": segment_metrics(train["equity"], train["trades"],
                                 train["initial_equity_eur"], rf),
        "test": segment_metrics(test["equity"], test["trades"],
                                test["initial_equity_eur"], rf),
        "skipped_entries": [str(d)[:10] for d in result["skipped_entries"]],
        "n_trades": int(len(result["trades"])),
        "holding_cost_total_eur": result["holding_cost_total_eur"],
    }
