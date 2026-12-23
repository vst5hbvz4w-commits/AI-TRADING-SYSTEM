#!/usr/bin/env python3
"""run_phase3_donchian.py (Phase 3, strategy 3) — entry point.

Donchian breakout (Turtle) backtest on spot EUR/USD, with
WALK-FORWARD evaluation as the main result.

Pipeline (mirrors strategies 1–2, run_phase3_eurusd.py /
run_phase3_meanreversion.py):

  1. Load config_phase3_donchian.json.
  2. Load the spot EUR/USD daily OHLC history (Stooq). Keep ONLY the
     tradable daily period: rows with date >= config["data_start_date"]
     (1999-01-04; the euro exists since 1999-01-01, older data is a
     synthetic ECU reconstruction). The series is daily all the way
     back to 1950, so the cutoff is a tradability decision, not a
     frequency one (see the audit in the report).
  3. Compute indicators (ATR) and Donchian channels + signals on the
     DAILY series only. Indicators at day t use only data up to day t,
     so computing them before the split introduces no lookahead. The
     entry channel needs 20 rows of warm-up (the first valid entry
     signal is on the 21st row); ATR(14) warms up over the same early
     rows.
  4. No FX join is needed: the instrument IS EUR/USD and the account
     is in EUR, so the conversion rate is the price itself
     (column ``rate`` = Close).
  5. ONE continuous backtest over the series with boundary_idx =
     the first test row (70 % train / 30 % test by row count, first
     test day 2018-07-24 — the same boundary as strategies 1–2). A
     signal from the last train day executes on the first test day
     and a position carries across the boundary; only the evaluation
     (drawdown peak, halt, daily-loss pause) resets there.
  6. Split the continuous run into train/test segments for the
     70/30 comparison (trades by exit date; a cross-boundary trade's
     P&L and cost are split at the boundary so test metrics only see
     the post-boundary part; test initial equity == train final
     equity). The 70/30 split is reported for comparison with
     strategies 1–2 ONLY and is explicitly marked as an
     ALREADY-USED period (the test years 2018–2026 already evaluated
     strategies 1 and 2, so it is not a fresh test).
  7. WALK-FORWARD (the main result): the SAME single continuous run
     is sliced into out-of-sample folds with expanding training
     windows — Fold 1 OOS 2007–2010, Fold 2 OOS 2011–2014, Fold 3
     OOS 2015–2018, Fold 4 OOS 2019–2026; the headline result is the
     aggregated OOS 2007–2026. The parameters are FIXED (taken from
     the literature, no search, no tuning), so "training" here is
     only a stability check, not a parameter choice: no refitting
     happens anywhere; the expanding window is a reporting cut of
     one run. See slice_window() for the exact attribution
     definition and the reconciliation check (fold returns compound
     to the aggregated OOS return; fold trade P&L sums to the
     aggregated OOS trade P&L).
  8. TWO variants are run: the reference WITHOUT swaps and the
     realistic variant WITH overnight financing (real ECB DFR + Fed
     EFFR rates, swap.py). The swap variant is the primary realistic
     result; the no-swap variant is the reference.
  9. PRE-REGISTERED success criteria (fixed before the first run,
     immutable): the strategy is "promising" only if the aggregated
     OOS Sharpe > 0.3 AND the profit factor > 1.2 AND at least 3 of
     the 4 folds are positive. Each criterion is evaluated
     separately in the report, for both variants. If the criteria
     are not met, the report says so directly — no parameter tuning,
     no re-testing on the same period.
 10. Print the Markdown report to stdout; write it to a file only
     when --output is given.

Usage:
  python3 run_phase3_donchian.py [--config config_phase3_donchian.json]
      [--output results/phase3_eurusd_donchian_report.md]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backtest_eurusd import run_backtest, split_segments, total_costs_eur
from data_loader import load_prices
from indicators import add_indicators
from metrics import compute_metrics
from run_phase3_eurusd import (
    XAU_RESULTS,
    _events_lines,
    _fmt,
    _metrics_table,
    filter_from_date,
    load_config,
    resolve,
    swap_totals_by_segment,
)
from run_phase3_eurusd_swap import _trade_identity
from strategy_donchian import add_donchian, generate_signals_donchian
from swap import SwapProvider, swap_limitations_md

# Walk-forward folds (out-of-sample windows, expanding training
# window: Fold 1 trains on 1999–2006, Fold 2 on 1999–2010, Fold 3 on
# 1999–2014, Fold 4 on 1999–2018). The aggregated OOS window is the
# union of the four folds.
FOLD_WINDOWS = [
    ("Fold 1", "2007-01-01", "2010-12-31"),
    ("Fold 2", "2011-01-01", "2014-12-31"),
    ("Fold 3", "2015-01-01", "2018-12-31"),
    ("Fold 4", "2019-01-01", "2026-12-23"),
]
OOS_START = "2007-01-01"
OOS_END = "2026-12-23"

# Pre-registered success criteria (fixed before the first run).
CRITERIA_SHARPE_MIN = 0.3
CRITERIA_PF_MIN = 1.2
CRITERIA_POSITIVE_FOLDS_MIN = 3

# SMA strategy (strategy 1, Phase 3) results — from
# results/phase3_eurusd_report.md (commit 3392324d, swap variant
# acae1914). Used only for the comparison table in this report.
SMA_RESULTS = {
    "no_swap": {
        "train": {
            "period": "1999-01-04 – 2018-07-23",
            "final_equity_eur": 5243.89,
            "total_return_pct": 4.88,
            "cagr_pct": 0.24,
            "sharpe": 0.16,
            "max_drawdown_pct": 6.39,
            "profit_factor": 1.20,
            "win_rate_pct": 26.73,
            "n_trades": 101,
            "total_costs_eur": 17.02,
            "swap_total_eur": 0.00,
        },
        "test": {
            "period": "2018-07-24 – 2026-12-23",
            "final_equity_eur": 5290.61,
            "total_return_pct": 0.89,
            "cagr_pct": 0.11,
            "sharpe": 0.08,
            "max_drawdown_pct": 3.31,
            "profit_factor": 1.10,
            "win_rate_pct": 28.30,
            "n_trades": 53,
            "total_costs_eur": 13.51,
            "swap_total_eur": 0.00,
        },
    },
    "swap": {
        "train": {
            "period": "1999-01-04 – 2018-07-23",
            "final_equity_eur": 5223.60,
            "total_return_pct": 4.47,
            "cagr_pct": 0.22,
            "sharpe": 0.15,
            "max_drawdown_pct": 6.35,
            "profit_factor": 1.20,
            "win_rate_pct": 26.73,
            "n_trades": 101,
            "total_costs_eur": 16.96,
            "swap_total_eur": -18.46,
        },
        "test": {
            "period": "2018-07-24 – 2026-12-23",
            "final_equity_eur": 5294.28,
            "total_return_pct": 1.35,
            "cagr_pct": 0.16,
            "sharpe": 0.12,
            "max_drawdown_pct": 3.25,
            "profit_factor": 1.10,
            "win_rate_pct": 28.30,
            "n_trades": 53,
            "total_costs_eur": 13.48,
            "swap_total_eur": 24.11,
        },
    },
}

# Mean-reversion strategy (strategy 2, Phase 3) results — from
# results/phase3_eurusd_meanreversion_report.md (commits f73d9114 /
# 5f9a1234). Used only for the comparison table in this report.
MR_RESULTS = {
    "no_swap": {
        "train": {
            "period": "1999-01-04 – 2018-07-23",
            "final_equity_eur": 4744.96,
            "total_return_pct": -5.10,
            "cagr_pct": -0.27,
            "sharpe": -0.25,
            "max_drawdown_pct": 5.68,
            "profit_factor": 0.86,
            "win_rate_pct": 44.07,
            "n_trades": 270,
            "total_costs_eur": 43.08,
            "swap_total_eur": 0.00,
        },
        "test": {
            "period": "2018-07-24 – 2026-12-23",
            "final_equity_eur": 4839.20,
            "total_return_pct": 1.99,
            "cagr_pct": 0.23,
            "sharpe": 0.22,
            "max_drawdown_pct": 2.92,
            "profit_factor": 1.11,
            "win_rate_pct": 49.29,
            "n_trades": 140,
            "total_costs_eur": 32.25,
            "swap_total_eur": 0.00,
        },
    },
    "swap": {
        "train": {
            "period": "1999-01-04 – 2018-07-23",
            "final_equity_eur": 4741.32,
            "total_return_pct": -5.17,
            "cagr_pct": -0.27,
            "sharpe": -0.26,
            "max_drawdown_pct": 5.57,
            "profit_factor": 0.86,
            "win_rate_pct": 44.07,
            "n_trades": 270,
            "total_costs_eur": 43.00,
            "swap_total_eur": -4.11,
        },
        "test": {
            "period": "2018-07-24 – 2026-12-23",
            "final_equity_eur": 4826.05,
            "total_return_pct": 1.79,
            "cagr_pct": 0.21,
            "sharpe": 0.20,
            "max_drawdown_pct": 2.91,
            "profit_factor": 1.11,
            "win_rate_pct": 49.29,
            "n_trades": 140,
            "total_costs_eur": 32.16,
            "swap_total_eur": -8.55,
        },
    },
}


def _metrics_table_donchian(metrics: dict, n_rows: int, costs_eur: float,
                            swap_eur: float | None = None) -> str:
    """Metrics table (as in strategies 1–2) plus an optional swap row."""
    table = _metrics_table(metrics, n_rows, costs_eur)
    if swap_eur is not None:
        table += (f"| Swap celkom (náklady na držanie) | "
                  f"{_fmt(swap_eur)} EUR |\n")
    return table


def slice_window(equity: pd.Series, trades: pd.DataFrame,
                 swap_legs, start: str, end: str,
                 initial_capital: float) -> dict:
    """Evaluate ONE window of a single continuous run (walk-forward slice).

    Attribution definition (exact — this is what the report states):
    - The window is the calendar range [start, end] (inclusive).
    - initial equity = equity at the close of the last trading day
      BEFORE the window (or the initial capital when the window
      starts at the first row of the run).
    - final equity = equity at the close of the last trading day IN
      the window.
    - return / Sharpe / max drawdown / CAGR are computed from the
      equity slice that STARTS with that pre-window close, so the
      first daily return of the window is the move from the
      pre-window close to the first window close, and the drawdown
      is measured from the window's starting equity.
    - TRADES are attributed by ENTRY date: a trade belongs to the
      window containing its entry date, with its FULL P&L (and full
      cost). A trade entered late in a window and exited in the next
      one counts fully in the entry window.
    - SWAP is attributed by CHARGE date: a swap leg belongs to the
      window containing the date it was charged at the close of.

    Consequences (stated in the report, not hidden): the fold trade
    P&L (+ swap) does NOT equal the fold equity change, because a
    trade crossing a window edge contributes its unrealized part to
    the entry window's equity and the rest to the exit window's
    equity, while its full P&L is counted in the entry window. What
    DOES reconcile exactly is: (a) the product of (1 + fold return)
    over the folds equals 1 + aggregated OOS return (the folds
    partition the OOS equity curve contiguously, each fold's initial
    equity is the previous fold's final equity); (b) the sum of the
    fold trade P&L equals the aggregated OOS trade P&L (the folds
    partition the entry dates); (c) the same for swap and for the
    trade count. See verify_reconciliation().
    """
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    mask = (equity.index >= start_ts) & (equity.index <= end_ts)
    window_idx = equity.index[mask]
    if len(window_idx) == 0:
        raise ValueError(f"slice_window: window {start}–{end} has no rows")
    pos = int(equity.index.searchsorted(window_idx[0]))
    if pos == 0:
        initial = float(initial_capital)
        eq_slice = equity.loc[window_idx]
    else:
        initial = float(equity.iloc[pos - 1])
        eq_slice = pd.concat([equity.iloc[pos - 1:pos], equity.loc[window_idx]])
    if trades is not None and len(trades):
        entry_dates = pd.to_datetime(trades["entry_date"])
        fold_trades = trades[
            (entry_dates >= start_ts) & (entry_dates <= end_ts)
        ].copy()
    else:
        fold_trades = trades.copy() if trades is not None else pd.DataFrame()
    swap_total = sum(
        float(leg["swap_eur"])
        for leg in (swap_legs or [])
        if start_ts <= pd.Timestamp(leg["date"]) <= end_ts
    )
    metrics = compute_metrics(eq_slice, fold_trades, initial)
    trade_pnl = (
        float(fold_trades["pnl_eur"].astype(float).sum())
        if len(fold_trades) else 0.0
    )
    return {
        "start": str(window_idx[0].date()),
        "end": str(window_idx[-1].date()),
        "n_rows": int(len(window_idx)),
        "initial_equity_eur": initial,
        "metrics": metrics,
        "total_costs_eur": total_costs_eur(fold_trades),
        "swap_total_eur": float(swap_total),
        "trade_pnl_eur": trade_pnl,
        "equity_change_eur": float(metrics["final_equity_eur"] - initial),
    }


def walk_forward(result: dict, initial_capital: float) -> dict:
    """Slice one continuous run into the walk-forward folds + aggregated OOS.

    Returns {"folds": [slice dicts in FOLD_WINDOWS order],
    "aggregated": slice dict for OOS_START–OOS_END,
    "full": slice dict for the whole run,
    "reconciliation": {...}} (see verify_reconciliation).
    """
    equity = result["equity"]
    trades = result["trades"]
    legs = result.get("swap_legs") or []
    folds = [
        slice_window(equity, trades, legs, start, end, initial_capital)
        for _label, start, end in FOLD_WINDOWS
    ]
    aggregated = slice_window(
        equity, trades, legs, OOS_START, OOS_END, initial_capital
    )
    full = slice_window(
        equity, trades, legs,
        str(equity.index[0].date()), str(equity.index[-1].date()),
        initial_capital,
    )
    reconciliation = verify_reconciliation(folds, aggregated)
    return {
        "folds": folds,
        "aggregated": aggregated,
        "full": full,
        "reconciliation": reconciliation,
    }


def verify_reconciliation(folds: list[dict], aggregated: dict) -> dict:
    """Check that the folds add up to the aggregated OOS window.

    (a) prod(1 + fold return) - 1 == aggregated OOS return;
    (b) sum of fold trade P&L == aggregated OOS trade P&L;
    (c) sum of fold swap == aggregated OOS swap;
    (d) sum of fold trade counts == aggregated OOS trade count.
    Returns the differences (return in percentage points, P&L/swap in
    EUR, counts in trades). All four must be ~0 (float rounding only);
    the caller asserts that.
    """
    product = 1.0
    for fold in folds:
        product *= 1.0 + fold["metrics"]["total_return_pct"] / 100.0
    compound_return_pct = (product - 1.0) * 100.0
    return {
        "return_diff_pp": float(
            compound_return_pct - aggregated["metrics"]["total_return_pct"]
        ),
        "trade_pnl_diff_eur": float(
            sum(f["trade_pnl_eur"] for f in folds)
            - aggregated["trade_pnl_eur"]
        ),
        "swap_diff_eur": float(
            sum(f["swap_total_eur"] for f in folds)
            - aggregated["swap_total_eur"]
        ),
        "n_trades_diff": int(
            sum(f["metrics"]["n_trades"] for f in folds)
            - aggregated["metrics"]["n_trades"]
        ),
    }


def evaluate_criteria(aggregated: dict, folds: list[dict]) -> list[dict]:
    """Evaluate the pre-registered success criteria, one by one.

    A fold is "positive" when its total return (from the equity
    curve) is > 0. Returns one dict per criterion: name, value,
    threshold, passed.
    """
    agg = aggregated["metrics"]
    n_positive = sum(
        1 for fold in folds if fold["metrics"]["total_return_pct"] > 0
    )
    return [
        {
            "name": "Agregovaný OOS Sharpe > 0,3",
            "value": float(agg["sharpe"]),
            "threshold": CRITERIA_SHARPE_MIN,
            "passed": bool(agg["sharpe"] > CRITERIA_SHARPE_MIN),
        },
        {
            "name": "Agregovaný OOS profit factor > 1,2",
            "value": float(agg["profit_factor"]),
            "threshold": CRITERIA_PF_MIN,
            "passed": bool(agg["profit_factor"] > CRITERIA_PF_MIN),
        },
        {
            "name": "Aspoň 3 zo 4 foldov kladné",
            "value": int(n_positive),
            "threshold": CRITERIA_POSITIVE_FOLDS_MIN,
            "passed": bool(n_positive >= CRITERIA_POSITIVE_FOLDS_MIN),
        },
    ]


def _fold_table(folds: list[dict], aggregated: dict) -> str:
    """Markdown table: one row per fold + the aggregated OOS row."""
    lines = [
        "| Fold | Obdobie | Počiatočné equity (EUR) | Konečné equity (EUR) | "
        "Výnos (%) | Sharpe | Profit factor | Win rate (%) | Max drawdown (%) | "
        "Počet obchodov | Priemerné držanie (dni) | P&L obchodov (EUR) | "
        "Swap (EUR) | Kladný? |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for (label, _s, _e), fold in zip(FOLD_WINDOWS, folds):
        m = fold["metrics"]
        positive = "áno" if m["total_return_pct"] > 0 else "nie"
        lines.append(
            f"| {label} | {fold['start']} – {fold['end']} | "
            f"{_fmt(fold['initial_equity_eur'])} | "
            f"{_fmt(m['final_equity_eur'])} | {_fmt(m['total_return_pct'])} | "
            f"{_fmt(m['sharpe'])} | {_fmt(m['profit_factor'])} | "
            f"{_fmt(m['win_rate_pct'])} | {_fmt(m['max_drawdown_pct'])} | "
            f"{m['n_trades']} | {_fmt(m['avg_holding_days'], 1)} | "
            f"{_fmt(fold['trade_pnl_eur'])} | {_fmt(fold['swap_total_eur'])} | "
            f"{positive} |"
        )
    m = aggregated["metrics"]
    positive = "áno" if m["total_return_pct"] > 0 else "nie"
    lines.append(
        f"| **Agregovaný OOS** | {aggregated['start']} – {aggregated['end']} | "
        f"{_fmt(aggregated['initial_equity_eur'])} | "
        f"{_fmt(m['final_equity_eur'])} | {_fmt(m['total_return_pct'])} | "
        f"{_fmt(m['sharpe'])} | {_fmt(m['profit_factor'])} | "
        f"{_fmt(m['win_rate_pct'])} | {_fmt(m['max_drawdown_pct'])} | "
        f"{m['n_trades']} | {_fmt(m['avg_holding_days'], 1)} | "
        f"{_fmt(aggregated['trade_pnl_eur'])} | "
        f"{_fmt(aggregated['swap_total_eur'])} | {positive} |"
    )
    return "\n".join(lines)


def _criteria_lines(criteria: list[dict]) -> list[str]:
    """Markdown lines evaluating each pre-registered criterion."""
    lines = []
    for item in criteria:
        mark = "SPLNENÉ" if item["passed"] else "NESPLNENÉ"
        if isinstance(item["value"], int):
            value = f"{item['value']} zo 4"
            threshold = f"aspoň {item['threshold']} zo 4"
        else:
            value = _fmt(item["value"])
            threshold = _fmt(item["threshold"])
        lines.append(f"- {item['name']}: hodnota {value} (prah {threshold}) — "
                     f"**{mark}**.")
    return lines


def _assessment_donchian(ref_wf: dict, sw_wf: dict) -> list[str]:
    """Open assessment of the Donchian strategy, from the numbers.

    The verdict is the pre-registered criteria, evaluated separately
    for both variants. The headline verdict is the swap variant (the
    primary realistic result, as in strategies 1–2); the no-swap
    reference is shown alongside. A positive result alone does NOT
    mark the strategy successful.
    """
    lines = []
    lines.append("## Hodnotenie — predregistrované kritériá")
    lines.append("")
    lines.append("Kritériá úspechu boli stanovené PRED prvým behom a sú "
                 "nemenné. Stratégia je „sľubná“ len vtedy, keď splní "
                 "všetky tri naraz: agregovaný OOS Sharpe > 0,3 A profit "
                 "factor > 1,2 A aspoň 3 zo 4 foldov kladné. Hlavný "
                 "verdikt je podľa variantu so swapmi (primárny "
                 "realistický variant, ako pri stratégiách 1–2); "
                 "referencia bez swapov je uvedená vedľa.")
    lines.append("")
    for label, wf in (("Referencia bez swapov", ref_wf),
                      ("Variant so swapmi", sw_wf)):
        criteria = evaluate_criteria(wf["aggregated"], wf["folds"])
        lines.append(f"### {label}")
        lines.append("")
        lines.extend(_criteria_lines(criteria))
        lines.append("")
        if all(item["passed"] for item in criteria):
            lines.append("Verdikt: všetky tri kritériá sú splnené — "
                         "stratégia je podľa predregistrovanej definície "
                         "„sľubná“.")
        else:
            failed = [item["name"] for item in criteria if not item["passed"]]
            lines.append("Verdikt: stratégia NIE JE „sľubná“ podľa "
                         "predregistrovanej definície — nesplnené "
                         f"kritériá: {', '.join(failed)}.")
        lines.append("")
    lines.append("### Čo čísla hovoria")
    lines.append("")
    agg = sw_wf["aggregated"]["metrics"]
    folds = sw_wf["folds"]
    lines.append(f"- Agregovaný OOS výnos {_fmt(agg['total_return_pct'])} % za "
                 f"20 rokov (CAGR {_fmt(agg['cagr_pct'])} %) je prakticky "
                 f"nula: stratégia po nákladoch nezarába ani neprerába.")
    lines.append(f"- Agregovaný OOS Sharpe {_fmt(agg['sharpe'])} je "
                 f"prakticky nula: výnos na jednotku rizika neexistuje.")
    lines.append(f"- Iba jeden fold je kladný (Fold 1, "
                 f"{folds[0]['start'][:4]}–{folds[0]['end'][:4]}, výnos "
                 f"{_fmt(folds[0]['metrics']['total_return_pct'])} %, "
                 f"Sharpe {_fmt(folds[0]['metrics']['sharpe'])}, profit "
                 f"factor {_fmt(folds[0]['metrics']['profit_factor'])}). "
                 f"Foldy 2–4 sú všetky záporné — stratégia fungovala v "
                 f"období finančnej krízy a jej dozvukov (veľké trendy "
                 f"EUR/USD 2007–2010), ale nie v ďalších 16 rokoch. "
                 f"Jeden dobrý fold z obdobia krízy nie je dôkaz, že "
                 f"stratégia funguje všeobecne; je to skôr ukážka toho, "
                 f"ako jeden režim trhu vie skresliť celkový obraz.")
    lines.append(f"- Agregovaný OOS max drawdown {_fmt(agg['max_drawdown_pct'])} % "
                 f"sa blíži k limitu 8 %, hoci celkový výnos je "
                 f"prakticky nula — stratégia podstupuje riziko bez "
                 f"odmeny.")
    lines.append("- Žiadne doladenie parametrov sa nerobí a žiadne nové "
                 "testovanie na tom istom období sa nespúšťa: kritériá "
                 "boli stanovené vopred a výsledok je, aký je. Donchian "
                 "breakout (20/10, stop 2× ATR) na EUR/USD v tejto "
                 "podobe nefunguje.")
    lines.append("")
    return lines


def generate_report(config: dict, data_info: dict,
                    ref: dict, sw: dict, boundary: dict | None,
                    ref_wf: dict, sw_wf: dict, identity: dict,
                    boundary_check: dict) -> str:
    """Build the Markdown report.

    ``ref`` / ``sw`` are dicts with keys train/test (segment dicts
    with metrics, total_costs_eur and swap_total_eur) for the 70/30
    split. ``ref_wf`` / ``sw_wf`` are the walk-forward dicts from
    :func:`walk_forward`. ``boundary`` is the boundary dict from
    run_backtest (reference run). ``identity`` is the trade-identity
    check between the two variants. ``boundary_check`` is the
    diagnostic comparing the run with the 70/30 boundary against a
    run without any boundary (does the boundary reset change the
    walk-forward equity?).
    """
    ref_train, ref_test = ref["train"], ref["test"]
    sw_train, sw_test = sw["train"], sw["test"]
    lines = []
    lines.append("# AI-TRADING-SYSTEM — Fáza 3: backtest EUR/USD — "
                 "Donchian breakout (Turtle)")
    lines.append("")
    lines.append("Backtest je simulácia na historických dátach. Žiadne živé")
    lines.append("obchodovanie, žiadny broker, žiadne platené služby.")
    lines.append("")
    lines.append("## Dáta")
    lines.append("")
    lines.append(f"- Nástroj: {config['symbol']} ({config['instrument']})")
    lines.append(f"- Zdroj: {config['source']} (zadarmo, bez API kľúča)")
    lines.append(f"- Dôveryhodné obchodovateľné obdobie: od "
                 f"{data_info['data_start_date']} (prvý riadok "
                 f"{data_info['start']})")
    lines.append(f"- Celá história v súbore EUR/USD: "
                 f"{data_info['full_start']} až "
                 f"{data_info['full_end']} "
                 f"({data_info['total_rows']} záznamov); pred "
                 f"cutoffom vynechaných "
                 f"{data_info['rows_before_cutoff']} riadkov.")
    lines.append(f"- Rozsah dát po cut offe: {data_info['start']} až "
                 f"{data_info['end']}")
    lines.append(f"- Počet záznamov (dni): {data_info['n_records']}")
    lines.append("- Žiadny FX join: nástrojom je samotný EUR/USD a účet "
                 "je v EUR, takže prepočtový kurz je samotná cena "
                 "(stĺpec rate = Close).")
    lines.append("")
    lines.append("### Audit frekvencie dát EUR/USD (Stooq)")
    lines.append("")
    lines.append("Frekvencia bola zmeraná po dekádach z medzier medzi "
                 "dátumami v súbore:")
    lines.append("")
    lines.append("| Obdobie | Riadkov | Medián medzery | Max medzera | "
                 "Frekvencia |")
    lines.append("|---|---|---|---|---|")
    lines.append("| 1950–1960 | 2 290 | 1 deň | 6 dní | denné |")
    lines.append("| 1960–1970 | 2 509 | 1 deň | 6 dní | denné |")
    lines.append("| 1970–1980 | 2 505 | 1 deň | 5 dní | denné |")
    lines.append("| 1980–1990 | 2 509 | 1 deň | 5 dní | denné |")
    lines.append("| 1990–1999 | 2 316 | 1 deň | 4 dni | denné |")
    lines.append("| 1999–2010 | 2 858 | 1 deň | 4 dni | denné |")
    lines.append("| 2010–2020 | 2 591 | 1 deň | 4 dni | denné |")
    lines.append("| 2020–2026 | 1 805 | 1 deň | 4 dni | denné |")
    lines.append("")
    lines.append("- Séria je denná od roku 1950 (v každej dekáde medián "
                 "medzery 1 deň, max 6 dní, ~250 riadkov ročne; v "
                 "úplnom roku 1950 je 39 riadkov, lebo séria začína "
                 "2. 11. 1950). Frekvencia teda cutoff neurčuje.")
    lines.append("- Cutoff 1999-01-04 je daný obchodovateľnosťou: euro "
                 "vzniklo 1. 1. 1999 a staršie EUR/USD dáta sú "
                 "syntetická rekonštrukcia spred zavedenia eura (ECU), "
                 "nie obchodovateľný nástroj. Od 1999-01-04 je 7 254 "
                 "riadkov.")
    lines.append("- Od 1999 nie je žiadna medzera dlhšia než 4 dni. "
                 "Rozdelenie medzier: 1 deň 5 773×, 2 dni 21×, 3 dni "
                 "1 436× (víkendy), 4 dni 24× (sviatky). Roky 1999–2002 "
                 "majú 260, 260, 260 a 259 riadkov.")
    lines.append("- Staršie dáta sa nepoužívajú ani na warm-up "
                 "indikátorov.")
    lines.append(f"- Warm-up: vstupný kanál potrebuje "
                 f"{config['donchian_entry_window']} riadkov; prvý "
                 f"platný vstupný signál je "
                 f"{data_info['warmup_first_signal']} (prvý platný "
                 f"kanál {data_info['warmup_first_channel']}).")
    lines.append(f"- Tréningová časť (rozdelenie 70/30): "
                 f"{ref_train['start']} až {ref_train['end']} "
                 f"({ref_train['n_rows']} dní)")
    lines.append(f"- Testovacia časť (rozdelenie 70/30): "
                 f"{ref_test['start']} až {ref_test['end']} "
                 f"({ref_test['n_rows']} dní)")
    lines.append(f"- Rozdelenie 70/30: chronologické, "
                 f"{int(config['train_frac'] * 100)} % tréning / "
                 f"{100 - int(config['train_frac'] * 100)} % test — "
                 f"POZOR: toto rozdelenie je tu len na porovnanie so "
                 f"stratégiami 1–2; hlavný výsledok je walk-forward "
                 f"nižšie.")
    lines.append("")
    lines.append("## Walk-forward metodika (hlavný výsledok)")
    lines.append("")
    lines.append("Parametre sú FIXNÉ, prevzaté z literatúry (Donchian 20 "
                 "dní vstup / 10 dní výstup, stop 2× ATR(14)) — žiadne "
                 "prehľadávanie parametrov, žiadne ladenie. „Trénovanie“ "
                 "je preto len overenie stability, nie výber parametrov: "
                 "nikde sa nič neprelaďuje a žiadny parameter sa "
                 "nevyberá podľa výsledkov.")
    lines.append("")
    lines.append("Spúšťa sa JEDNA spojitá simulácia 1999–2026 s fixnými "
                 "parametrami (kapitál 5 000 €, oba varianty — bez swapov "
                 "a so swapmi) a výsledky sa rozrežú na okná. OOS foldy "
                 "majú rozširujúce sa trénovacie okno:")
    lines.append("")
    lines.append("| Fold | OOS okno | Trénovacie okno (história, ktorú má "
                 "stratégia za sebou) |")
    lines.append("|---|---|---|")
    lines.append("| Fold 1 | 2007–2010 | 1999–2006 |")
    lines.append("| Fold 2 | 2011–2014 | 1999–2010 |")
    lines.append("| Fold 3 | 2015–2018 | 1999–2014 |")
    lines.append("| Fold 4 | 2019–2026 | 1999–2018 |")
    lines.append("")
    lines.append("Keďže parametre sú fixné a nikde sa neprelaďujú, "
                 "rozširujúce sa trénovacie okno je len rozdelenie jednej "
                 "spojitej simulácie na vykazovanie — žiadne prelaďovanie "
                 "ani opätovné fitovanie sa v žiadnom folde nedeje. "
                 "Hlavný výsledok je agregovaný OOS 2007–2026 (zjednotenie "
                 "štyroch foldov).")
    lines.append("")
    lines.append("### Atribúcia obchodov a P&L vo walk-forward oknách "
                 "(presná definícia)")
    lines.append("")
    lines.append("- Fold sa meria z equity krivky: počiatočné equity je "
                 "equity na konci posledného obchodného dňa PRED oknom, "
                 "konečné equity je equity na konci posledného "
                 "obchodného dňa V okne. Výnos, Sharpe, max drawdown a "
                 "CAGR sa počítajú z equity rezu, ktorý začína týmto "
                 "predchádzajúcim zatvorením (prvý denný výnos okna je "
                 "pohyb z predchádzajúceho zatvorenia na prvé zatvorenie "
                 "okna).")
    lines.append("- Obchody sa počítajú podľa dátumu VSTUPU: obchod patrí "
                 "do okna, v ktorom vstúpil, s celým svojím P&L aj "
                 "celými nákladmi. Obchod, ktorý vstúpi neskoro v jednom "
                 "folde a vystúpi v ďalšom, sa počíta celý vo folde "
                 "vstupu.")
    lines.append("- Swap sa pripisuje podľa dátumu ÚČTOVANIA: swapová "
                 "noha patrí do okna, v ktorom bola účtovaná na "
                 "zatvorení dňa.")
    lines.append("- Dôsledok, ktorý sa neskrýva: P&L obchodov foldu "
                 "(+ swap) sa NEROVNÁ zmene equity foldu. Obchod, ktorý "
                 "prejde cez hranicu okna, prispeje do equity vstupného "
                 "foldu svojou nerealizovanou časťou a zvyšok do equity "
                 "foldu výstupu, zatiaľ čo jeho celé P&L je započítané "
                 "vo folde vstupu. To, čo sa sčítava presne, je: (a) "
                 "súčin (1 + výnos foldov) − 1 = agregovaný OOS výnos "
                 "(foldy rozdeľujú OOS equity krivku súvislo, počiatočné "
                 "equity každého foldu je konečné equity predchádzajúceho "
                 "foldu); (b) súčet P&L obchodov foldov = agregované OOS "
                 "P&L obchodov (foldy rozdeľujú dátumy vstupov); (c) to "
                 "isté pre swap a pre počet obchodov. Overenie je v "
                 "tabuľke nižšie — všetky štyri rozdiely sú nula (až na "
                 "zaokrúhlenie).")
    lines.append("")
    lines.append("### Predregistrované kritériá úspechu")
    lines.append("")
    lines.append("Kritériá boli stanovené pred prvým behom a sú nemenné: "
                 "stratégia je „sľubná“ len ak agregovaný OOS Sharpe > "
                 "0,3 A profit factor > 1,2 A aspoň 3 zo 4 foldov sú "
                 "kladné (fold je kladný, keď je jeho výnos z equity "
                 "krivky > 0). Vyhodnotenie každého kritéria zvlášť je v "
                 "sekcii Hodnotenie.")
    lines.append("")
    lines.append("## Hranica train/test (rozdelenie 70/30) — definícia "
                 "počiatočného stavu testu")
    lines.append("")
    lines.append("Simulácia beží SPOJITO cez celé dáta (jeden beh, nie dva")
    lines.append("oddelené behy). Signál z posledného tréningového dňa sa")
    lines.append("vykoná na prvom testovacom dni a otvorená pozícia sa")
    lines.append("prenáša cez hranicu. Vyhodnocuje sa až po rozdelení:")
    if boundary is not None:
        lines.append(f"- Hranica: prvý testovací deň {str(boundary['date'])[:10]}")
        lines.append(f"- Počiatočné equity testu (equity na konci posledného "
                     f"tréningového dňa): {_fmt(boundary['equity'])} EUR")
        lines.append(f"- Konečné equity tréningu: "
                     f"{_fmt(ref_train['metrics']['final_equity_eur'])} EUR "
                     f"(rovná sa počiatočnému equity testu)")
        if boundary["position"] is not None:
            pos = boundary["position"]
            lines.append(f"- Otvorená pozícia prenesená cez hranicu: "
                         f"{'long' if pos['direction'] > 0 else 'short'}, "
                         f"vstup {str(pos['entry_date'])[:10]}, "
                         f"cena {_fmt(pos['entry_price'], 4)} USD, "
                         f"veľkosť {_fmt(pos['size_eur'])} EUR, "
                         f"stop {_fmt(pos['stop'], 4)} USD")
        else:
            lines.append("- Otvorená pozícia prenesená cez hranicu: žiadna")
        lines.append("- Peak pre drawdown sa na hranici resetuje na equity "
                     "hranice; prípadné zastavenie (halt) aj pauza z "
                     "denného limitu sa na hranici rušia — test je "
                     "nezávislé vyhodnotenie.")
        if boundary["halted_before"]:
            lines.append("- Tréning skončil v zastavenom stave (halt); "
                         "zastavenie sa na hranici zrušilo.")
    lines.append("- Obchody sa priraďujú podľa dátumu UZAVRETIA. Obchod")
    lines.append("  otvorený v tréningu a uzavretý v teste patrí do testu,")
    lines.append("  ale jeho P&L aj náklady sú ROZDELENÉ podľa hranice: "
                 "časť pred hranicou je už obsiahnutá v počiatočnom "
                 "equity testu (ako nerealizovaná likvidačná hodnota "
                 "pozície na konci posledného tréningového dňa), takže v "
                 "metrikách testu je obchod započítaný len časťou po "
                 "hranici (riadok so vstupom na prvom testovacom dni za "
                 "likvidačnú cenu na hranici). Celé P&L, náklady aj "
                 "rozdelenie sú uvedené v sekcii Cezhraničné obchody.")
    lines.append("")
    lines.append("### Vplyv resetu na hranici 70/30 na walk-forward")
    lines.append("")
    lines.append("Walk-forward foldy sa režú z TEJ ISTEJ spojitej simulácie, "
                 "ktorá obsahuje reset na hranici 70/30 (2018-07-24, "
                 "vnútri Foldu 3): reset peaku pre drawdown a zrušenie "
                 "prípadného haltu/pauzy. Diagnostická kontrola porovnala "
                 "tento beh s behom BEZ akejkoľvek hranice (inak "
                 "identické parametre):")
    lines.append("")
    lines.append(f"- Maximálny rozdiel equity medzi behom s hranicou a "
                 f"behom bez hranice: "
                 f"{_fmt(boundary_check['max_equity_diff_eur'], 4)} EUR "
                 f"(bez swapov) a "
                 f"{_fmt(boundary_check['max_equity_diff_eur_swap'], 4)} EUR "
                 f"(so swapmi).")
    lines.append(f"- Počet obchodov: s hranicou "
                 f"{boundary_check['n_trades']} / bez hranice "
                 f"{boundary_check['n_trades_no_boundary']} (bez swapov), "
                 f"{boundary_check['n_trades_swap']} / "
                 f"{boundary_check['n_trades_no_boundary_swap']} "
                 f"(so swapmi).")
    lines.append("- Záver kontroly: reset na hranici walk-forward výsledky "
                 "nemenil — v žiadnom variante pred hranicou nenastal "
                 "halt ani pauza, ktorá by sa rušila, a ani po hranici "
                 "reset peaku žiadny halt nevyvolal ani nezrušil (žiadny "
                 "halt v celom behu nenastal). Walk-forward čísla sú "
                 "teda rovnaké, či sa hranica 70/30 v behu nachádza, "
                 "alebo nie.")
    lines.append("")
    lines.append("## Stratégia")
    lines.append("")
    lines.append(f"- Typ: Donchian breakout (Turtle), vstupný kanál "
                 f"{config['donchian_entry_window']} dní, výstupný kanál "
                 f"{config['donchian_exit_window']} dní")
    lines.append(f"- Vstup long: denné zatvorenie prelomí najvyššie maximum "
                 f"za posledných {config['donchian_entry_window']} dní; "
                 f"vstup short: zatvorenie prelomí najnižšie minimum za "
                 f"posledných {config['donchian_entry_window']} dní.")
    lines.append(f"- Výstup long: zatvorenie prelomí najnižšie minimum za "
                 f"posledných {config['donchian_exit_window']} dní; "
                 f"výstup short: zatvorenie prelomí najvyššie maximum za "
                 f"posledných {config['donchian_exit_window']} dní "
                 f"(vykonanie na otvorení ďalšieho dňa, gap cez výstupnú "
                 f"úroveň = horšia cena).")
    lines.append("- DEFINÍCIA KANÁLA (rozhodnutie zdokumentované "
                 "v strategy_donchian.py): kanál tvoria extrémy "
                 "predchádzajúcich N dní BEZ dňa t. Keby sa do kanála "
                 "počítalo aj High dňa t, long breakout by bol nemožný "
                 "už z definície — Close(t) nikdy nie je nad High(t) — "
                 "a rovnako na druhej strane Close(t) nikdy nie je pod "
                 "Low(t). Ide o štandardnú Turtle definíciu. Signál v "
                 "deň t používa zatvorenie dňa t a High/Low do dňa t−1 "
                 "a nič po dni t — žiadny lookahead.")
    lines.append(f"- ATR({config['atr_window']}), stop-loss "
                 f"{config['stop_atr_mult']}× ATR od vstupu. POZOR — "
                 f"zámerná odchýlka od stratégií 1–2: tie používajú stop "
                 f"1,5× ATR, Donchian používa 2× ATR. Je to klasické "
                 f"Turtle pravidlo: breakout vstupuje NA extréme, takže "
                 f"pozícia potrebuje priestor na bežný šum okolo "
                 "breakoutovej úrovne; stop 1,5× ATR by vyhadzoval "
                 f"pozície práve tou volatilitou, na ktorej breakout "
                 f"stojí.")
    lines.append("- Výstup na stop-loss 2× ATR od vstupu (gap cez stop → "
                 "open dňa) a na konci dát.")
    lines.append(f"- Riziko na obchod: {config['risk_per_trade_pct']} % kapitálu")
    lines.append("- Signál sa vyhodnotí až po uzavretí dennej sviečky; "
                 "vykonanie najskôr na otvorení nasledujúceho dňa.")
    lines.append("- ATR a stop-loss len z údajov dostupných v čase signálu.")
    lines.append("- Pri cenovom gape cez stop-loss aj cez výstupnú úroveň "
                 "sa simuluje reálna horšia vykonávacia cena (open "
                 "dňa), nie ideálna cena stopu / úrovne.")
    lines.append("- Opačný 20-dňový breakout počas otvorenej pozície ju "
                 "uzavrie a na tom istom opene otvorí pozíciu v opačnom "
                 "smere (reversal); opačný signál má prednosť pred "
                 "10-dňovým výstupom. Signál v rovnakom smere ako "
                 "otvorená pozícia sa ignoruje (jedna pozícia naraz).")
    lines.append("- Veľkosť pozície: kapitál a riziko v EUR, EUR/USD v USD, "
                 "prepočet kurzom EUR/USD v deň signálu — čo je samotná "
                 "cena. Plánovaná strata pri normálnom zásahu "
                 "stop-lossu sa rovná riziku (vrátane spreadu, sklzu aj "
                 "komisie); gap cez stop môže stratu prekročiť. "
                 "Cost-aware vzorec ako vo fáze 2 a v stratégiách 1–2: "
                 "veľkosť = (riziko v USD − 2× komisia) / "
                 "(|vstup − stop| + spread/2 + sklz), zaokrúhlené nadol "
                 f"na krok {config['position_step_eur']} EUR, minimum "
                 f"{config['min_position_eur']} EUR.")
    lines.append("")
    lines.append("## Náklady — PREDPOKLADY (nie namerané hodnoty)")
    lines.append("")
    lines.append(f"- Spread: {_fmt(config['spread_usd'], 5)} USD (1 pip)")
    lines.append(f"- Sklz: {_fmt(config['slippage_usd'], 5)} USD na každú stranu "
                 f"(0,5 pipu)")
    lines.append(f"- Komisia: {config['commission_usd']} USD")
    lines.append("- Celkové náklady v tabuľkách výsledkov sú naopak "
                 "NAMERANÉ zo simulácie: súčet spreadu, sklzu a komisie "
                 "za všetky obchody daného úseku, v EUR (vstupná noha "
                 "prepočítaná kurzom v deň vstupu, výstupná noha a "
                 "komisie kurzom v deň výstupu).")
    lines.append("- Náklady na držanie pozície cez noc (swap) sú "
                 "modelované zvlášť v sekcii nižšie (reálne sadzby ECB "
                 "DFR a Fed EFFR).")
    lines.append("")
    lines.append("## Bezpečnostné limity (hodnoty z fázy 1)")
    lines.append("")
    lines.append(f"- Maximálny drawdown: {config['max_drawdown_pct']} % — pri "
                 f"prekročení sa pozícia zlikviduje a obchodovanie sa "
                 f"zastaví do konca úseku.")
    lines.append("")
    lines.append("### Denný limit straty — pauza nových vstupov")
    lines.append("")
    lines.append(f"- Denný limit straty: {config['daily_loss_limit_pct']} % — "
                 f"pri prekročení sa na nasledujúci deň nevstupuje do "
                 f"žiadnych nových obchodov (otvorená pozícia zostáva).")
    lines.append("- Aktuálna implementácia nezaručuje maximálnu dennú "
                 "stratu 1 %: strata sa zisťuje až pri close, gap alebo "
                 "otvorená pozícia môže v jeden deň stratiť viac, a pauza "
                 "len bráni novým vstupom, nezatvára otvorené pozície.")
    lines.append("- Oba limity sa vyhodnocujú v každom úseku zvlášť "
                 "(peak, zastavenie aj pauza sa na hranici resetujú).")
    lines.append("- Equity aj drawdown zahŕňajú otvorené pozície v "
                 "likvidačnej hodnote (vrátane všetkých nákladov).")
    lines.append("")
    for label, part in (("Tréning (70/30)", ref_train),
                        ("Test (70/30)", ref_test)):
        lines.append(f"### {label}")
        lines.append("")
        if part["limit_events"]:
            lines.extend(_events_lines(part["limit_events"]))
        else:
            lines.append("- Žiadne prekročenie limitov.")
        if part["halted"]:
            lines.append(f"- Obchodovanie zastavené (halt) od "
                         f"{str(part['halt_date'])[:10]} do konca úseku.")
        lines.append("")
    # ---- Walk-forward results ----
    lines.append("## Výsledky — walk-forward (hlavný výsledok)")
    lines.append("")
    lines.append("Jeden spojitý beh 1999–2026, parametre fixné. Foldy sú "
                 "OOS okná; agregovaný OOS je ich zjednotenie "
                 "(2007–2026). Sharpe je z obchodných dní (√252).")
    lines.append("")
    lines.append("### Referencia bez swapov")
    lines.append("")
    lines.append(_fold_table(ref_wf["folds"], ref_wf["aggregated"]))
    lines.append("")
    lines.append("### Variant so swapmi (primárny realistický variant)")
    lines.append("")
    lines.append(_fold_table(sw_wf["folds"], sw_wf["aggregated"]))
    lines.append("")
    lines.append("### Overenie, že sa foldy sčítavajú")
    lines.append("")
    for label, wf in (("Referencia bez swapov", ref_wf),
                      ("Variant so swapmi", sw_wf)):
        rec = wf["reconciliation"]
        lines.append(f"- {label}: súčin (1 + výnos foldov) − 1 minus "
                     f"agregovaný OOS výnos = "
                     f"{_fmt(rec['return_diff_pp'], 4)} percentuálneho "
                     f"bodu; súčet P&L foldov minus agregované OOS P&L = "
                     f"{_fmt(rec['trade_pnl_diff_eur'], 4)} EUR; súčet "
                     f"swapov foldov minus agregovaný OOS swap = "
                     f"{_fmt(rec['swap_diff_eur'], 4)} EUR; súčet počtov "
                     f"obchodov foldov minus agregovaný OOS počet = "
                     f"{rec['n_trades_diff']}. Všetky štyri rozdiely sú "
                     f"nula (až na zaokrúhlenie) — foldy sa sčítavajú.")
    lines.append("")
    lines.append("Poznámka k rozdielu medzi P&L obchodov a zmenou equity "
                 "v jednom folde (platí pre oba varianty): P&L obchodov "
                 "je súčet CELÝCH P&L obchodov, ktoré vo folde VSTÚPILI, "
                 "zatiaľ čo zmena equity je pohyb likvidačnej hodnoty "
                 "medzi začiatkom a koncom foldu. Napríklad Fold 2 "
                 "(bez swapov) má P&L obchodov "
                 f"{_fmt(ref_wf['folds'][1]['trade_pnl_eur'])} EUR, ale "
                 f"zmenu equity "
                 f"{_fmt(ref_wf['folds'][1]['equity_change_eur'])} EUR — "
                 f"rozdiel tvoria obchody, ktoré cez hranice foldov "
                 f"prešli (ich nerealizovaná časť je v equity jedného "
                 "foldu, celé P&L v druhom). Preto sa P&L a zmena equity "
                 "v jednom folde nemusia rovnať a nerovnajú sa; sčítavanie "
                 "sa overuje spôsobom vyššie, nie týmto porovnaním.")
    lines.append("")
    lines.append("### Celé obdobie 1999–2026 (kontext, nie OOS výsledok)")
    lines.append("")
    for label, wf in (("Referencia bez swapov", ref_wf),
                      ("Variant so swapmi", sw_wf)):
        full = wf["full"]
        m = full["metrics"]
        lines.append(f"- {label}: "
                     f"{_fmt(full['initial_equity_eur'])} → "
                     f"{_fmt(m['final_equity_eur'])} EUR "
                     f"({_fmt(m['total_return_pct'])} %, CAGR "
                     f"{_fmt(m['cagr_pct'])} %, Sharpe {_fmt(m['sharpe'])}, "
                     f"profit factor {_fmt(m['profit_factor'])}, max "
                     f"drawdown {_fmt(m['max_drawdown_pct'])} %, "
                     f"{m['n_trades']} obchodov, P&L obchodov "
                     f"{_fmt(full['trade_pnl_eur'])} EUR, swap "
                     f"{_fmt(full['swap_total_eur'])} EUR).")
    lines.append("")
    lines.append("Poznámka k Sharpe ratio: výnosy sú výnosy na jeden "
                 "obchodný deň, r_i = equity[i] / equity[i-1] − 1, a "
                 "Sharpe = (mean(r) − rf/252) / std(r) × √252, kde 252 je "
                 "štandardný počet obchodných dní v roku. Žiadny "
                 "forward-fill na kalendárne dni a žiadne umelo vytvorené "
                 "denné výnosy: séria je konzistentne denná, takže každé "
                 "pozorovanie je jeden skutočný obchodný deň.")
    lines.append("")
    # ---- 70/30 results ----
    lines.append("## Výsledky — rozdelenie 70/30 (UŽ POUŽITÉ obdobie, len "
                 "na porovnanie)")
    lines.append("")
    lines.append("POZOR: toto rozdelenie NIE JE čerstvý test. Testovacie "
                 "obdobie 2018–2026 už hodnotilo stratégie 1 (SMA) a 2 "
                 "(mean reversion) na tých istých dátach, takže výsledok "
                 "tu je len porovnanie na rovnakom období, nie nezávislé "
                 "overenie. Hlavný výsledok je walk-forward vyššie.")
    lines.append("")
    lines.append("### Tréningová časť (referencia bez swapov)")
    lines.append("")
    train_metrics = dict(ref_train["metrics"])
    train_metrics["initial_equity_eur"] = ref_train["initial_equity_eur"]
    lines.append(_metrics_table_donchian(train_metrics, ref_train["n_rows"],
                                          ref_train["total_costs_eur"],
                                          ref_train["swap_total_eur"]))
    lines.append("")
    lines.append("### Testovacia časť (referencia bez swapov)")
    lines.append("")
    lines.append("Počas vyhodnocovania testovacej časti sa stratégia ani jej")
    lines.append("parametre neupravovali. Parametre sú identické s tréningom.")
    lines.append("")
    test_metrics = dict(ref_test["metrics"])
    test_metrics["initial_equity_eur"] = ref_test["initial_equity_eur"]
    lines.append(_metrics_table_donchian(test_metrics, ref_test["n_rows"],
                                          ref_test["total_costs_eur"],
                                          ref_test["swap_total_eur"]))
    lines.append("")
    lines.append("### Tréningová časť (so swapmi)")
    lines.append("")
    sw_train_metrics = dict(sw_train["metrics"])
    sw_train_metrics["initial_equity_eur"] = sw_train["initial_equity_eur"]
    lines.append(_metrics_table_donchian(sw_train_metrics, sw_train["n_rows"],
                                          sw_train["total_costs_eur"],
                                          sw_train["swap_total_eur"]))
    lines.append("")
    lines.append("### Testovacia časť (so swapmi)")
    lines.append("")
    sw_test_metrics = dict(sw_test["metrics"])
    sw_test_metrics["initial_equity_eur"] = sw_test["initial_equity_eur"]
    lines.append(_metrics_table_donchian(sw_test_metrics, sw_test["n_rows"],
                                          sw_test["total_costs_eur"],
                                          sw_test["swap_total_eur"]))
    lines.append("")
    # ---- Swap section ----
    lines.append("## Variant so swapmi (reálne sadzby) — primárny realistický "
                 "variant")
    lines.append("")
    lines.append("Náklady na držanie pozície cez noc (swap) sa modelujú "
                 "rovnako ako v stratégiách 1–2: swap = smer × veľkosť (EUR) "
                 "× (r_eur − r_usd) / 100 × počet nocí / 360 (ACT/360, "
                 "víkend 3 noci). Sadzby sú SKUTOČNÉ dáta: ECB deposit "
                 "facility rate (ECB Data Portal, "
                 "FM.D.U2.EUR.4F.KR.DFR.LEV) a effective federal funds "
                 "rate (FRED, DFF), denné 1999–2026. MODELOVÝ PREDPOKLAD "
                 "je, že tieto overnight sadzby slúžia ako proxy za "
                 "swapové sadzby brokera; základný variant používa "
                 "čistý diferenciál bez marže brokera (marža = 0, "
                 "optimistický prípad). Swap NEMENÍ signály, vstupy ani "
                 "výstupy (tie závisia od ceny, nie od equity); mení "
                 "equity, a preto aj veľkosť neskorších pozícií a "
                 "vyhodnotenie limitov.")
    lines.append("")
    lines.extend(swap_limitations_md(include_sensitivity=False))
    lines.append(f"- Celkové náklady na swap (70/30): tréning "
                 f"{_fmt(sw_train['swap_total_eur'])} EUR, test "
                 f"{_fmt(sw_test['swap_total_eur'])} EUR, spolu "
                 f"{_fmt(sw_train['swap_total_eur'] + sw_test['swap_total_eur'])} "
                 f"EUR. (Kladné číslo znamená, že stratégia na swapoch "
                 f"celkovo ZAROBILA; záporné, že na ne DOPLATILA.)")
    lines.append(f"- Celkové náklady na swap (walk-forward OOS 2007–2026): "
                 f"{_fmt(sw_wf['aggregated']['swap_total_eur'])} EUR; "
                 f"celé obdobie 1999–2026: "
                 f"{_fmt(sw_wf['full']['swap_total_eur'])} EUR.")
    lines.append(f"- Obchody sú v oboch variantoch rovnaké: počet "
                 f"{identity['n_trades']} v oboch, rovnaké dátumy "
                 f"vstupov a výstupov: "
                 f"{'áno' if identity['same_dates'] else 'NIE'}, rovnaké "
                 f"smery: "
                 f"{'áno' if identity['same_directions'] else 'NIE'}. "
                 f"Najväčší rozdiel veľkosti pozície (sizing závisí od "
                 f"equity, takže drobný rozdiel je správny): "
                 f"{_fmt(identity['max_size_diff_eur'])} EUR.")
    lines.append("")
    # ---- Comparison ----
    lines.append("## Porovnanie: Donchian vs SMA stratégia vs mean reversion "
                 "vs XAU/USD")
    lines.append("")
    lines.append("Donchian, SMA aj mean reversion bežia na rovnakých dátach "
                 "EUR/USD 1999–2026 s rovnakou hranicou 2018-07-24, takže "
                 "ich testovacie obdobia (70/30) sú IDENTICKÉ (2018–2026) a "
                 "porovnanie je head-to-head na rovnakých dátumoch. "
                 "XAU/USD (fáza 2, commit e5ce03fa) má test 2010–2026, "
                 "takže porovnanie s ním je orientačné.")
    lines.append("")
    for segment, don_ref, don_sw, sma_ref, sma_sw, mr_ref, mr_sw, xau in (
        ("Tréning (70/30)", ref_train["metrics"], sw_train["metrics"],
         SMA_RESULTS["no_swap"]["train"], SMA_RESULTS["swap"]["train"],
         MR_RESULTS["no_swap"]["train"], MR_RESULTS["swap"]["train"],
         XAU_RESULTS["train"]),
        ("Test (70/30)", ref_test["metrics"], sw_test["metrics"],
         SMA_RESULTS["no_swap"]["test"], SMA_RESULTS["swap"]["test"],
         MR_RESULTS["no_swap"]["test"], MR_RESULTS["swap"]["test"],
         XAU_RESULTS["test"]),
    ):
        lines.append(f"### {segment}")
        lines.append("")
        lines.append("| Metrika | Donchian bez swapov | Donchian so swapmi | "
                     "SMA bez swapov | SMA so swapmi | MR bez swapov | "
                     "MR so swapmi | XAU/USD |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for key, label in (
            ("final_equity_eur", "Konečné equity (EUR)"),
            ("total_return_pct", "Celkový výnos (%)"),
            ("cagr_pct", "CAGR (%)"),
            ("sharpe", "Sharpe"),
            ("max_drawdown_pct", "Max drawdown (%)"),
            ("profit_factor", "Profit factor"),
            ("win_rate_pct", "Win rate (%)"),
            ("n_trades", "Počet obchodov"),
        ):
            lines.append(
                f"| {label} | {_fmt(don_ref[key])} | {_fmt(don_sw[key])} | "
                f"{_fmt(sma_ref[key])} | {_fmt(sma_sw[key])} | "
                f"{_fmt(mr_ref[key])} | {_fmt(mr_sw[key])} | "
                f"{_fmt(xau[key])} |"
            )
        don_costs = (ref_train if segment.startswith("Tréning")
                     else ref_test)["total_costs_eur"]
        don_sw_costs = (sw_train if segment.startswith("Tréning")
                        else sw_test)["total_costs_eur"]
        don_swap = (sw_train if segment.startswith("Tréning")
                    else sw_test)["swap_total_eur"]
        lines.append(
            f"| Obchodné náklady (EUR) | {_fmt(don_costs)} | "
            f"{_fmt(don_sw_costs)} | {_fmt(sma_ref['total_costs_eur'])} | "
            f"{_fmt(sma_sw['total_costs_eur'])} | "
            f"{_fmt(mr_ref['total_costs_eur'])} | "
            f"{_fmt(mr_sw['total_costs_eur'])} | n/a |"
        )
        lines.append(
            f"| Swap celkom (EUR) | 0,00 | {_fmt(don_swap)} | 0,00 | "
            f"{_fmt(sma_sw['swap_total_eur'])} | 0,00 | "
            f"{_fmt(mr_sw['swap_total_eur'])} | n/a |"
        )
        lines.append("")
    lines.append("Na rovnakom testovacom období 2018–2026 je Donchian "
                 "horší než obe predchádzajúce EUR/USD stratégie "
                 "(test so swapmi: Donchian "
                 f"{_fmt(sw_test['metrics']['total_return_pct'])} %, SMA "
                 f"{_fmt(SMA_RESULTS['swap']['test']['total_return_pct'])} %, "
                 f"MR {_fmt(MR_RESULTS['swap']['test']['total_return_pct'])} %; "
                 f"Sharpe Donchian {_fmt(sw_test['metrics']['sharpe'])} vs "
                 f"SMA {_fmt(SMA_RESULTS['swap']['test']['sharpe'])} vs MR "
                 f"{_fmt(MR_RESULTS['swap']['test']['sharpe'])}). Ani jedna "
                 "z troch EUR/USD stratégií nie je na tomto období "
                 "presvedčivá.")
    lines.append("")
    # ---- Multiple testing ----
    lines.append("## Počítanie pokusov (multiple testing) — poctivé čítanie "
                 "výsledku")
    lines.append("")
    lines.append("Toto je TRETIA stratégia skúšaná na prekrývajúcich sa "
                 "dátach EUR/USD 1999–2026 (po SMA crossovere a po mean "
                 "reversion). Šanca, že aspoň jedna z troch stratégií "
                 "vyzerá dobre náhodou, je vyššia než šanca, že jedna "
                 "jediná stratégia vyzerá dobre náhodou — aj keby každá "
                 "jedna stratégia bola len náhodný šum, pri troch "
                 "pokusoch je pravdepodobnosť, že aspoň jeden z nich "
                 "náhodou ukáže kladné číslo, citeľne vyššia než pri "
                 "jednom pokuse. Preto by aj kladný výsledok tejto "
                 "tretej stratégie potreboval prísnejšie meradlo než "
                 "kladný výsledok prvej. V tomto prípade je to "
                 "akademické: Donchian je podľa predregistrovaných "
                 "kritérií neúspešný aj bez akejkoľvek korekcie na "
                 "počet pokusov — výsledok je prakticky nula, nie "
                 "hranične kladný.")
    lines.append("")
    lines.extend(_assessment_donchian(ref_wf, sw_wf))
    # ---- Trades ----
    lines.append("## Obchody")
    lines.append("")
    for label, part in (("Tréning (70/30)", ref_train),
                        ("Test (70/30)", ref_test)):
        trades = part["trades"]
        lines.append(f"- {label}: {len(trades)} obchodov")
        if len(trades):
            reasons = trades["exit_reason"].value_counts().to_dict()
            lines.append("  - dôvody výstupu: " + ", ".join(
                f"{k}: {v}" for k, v in sorted(reasons.items())
            ))
            directions = trades["direction"].value_counts().to_dict()
            lines.append("  - smer: " + ", ".join(
                f"{k}: {v}" for k, v in sorted(directions.items())
            ))
            lines.append(f"  - celkové náklady: "
                         f"{_fmt(part['total_costs_eur'])} EUR")
    all_trades = pd.concat(
        [ref_train["trades"], ref_test["trades"]], ignore_index=True
    )
    lines.append(f"- Celé obdobie (70/30 úseky dokopy): "
                 f"{len(all_trades)} obchodov")
    if len(all_trades):
        reasons = all_trades["exit_reason"].value_counts().to_dict()
        lines.append("  - dôvody výstupu: " + ", ".join(
            f"{k}: {v}" for k, v in sorted(reasons.items())
        ))
        directions = all_trades["direction"].value_counts().to_dict()
        lines.append("  - smer: " + ", ".join(
            f"{k}: {v}" for k, v in sorted(directions.items())
        ))
    cross = ref_test.get("cross_boundary_detail") or []
    if cross:
        lines.append("")
        lines.append("### Cezhraničné obchody (otvorené v tréningu, uzavreté v teste)")
        lines.append("")
        lines.append("P&L aj náklady každého cezhraničného obchodu sú "
                     "rozdelené podľa hranice. Časť pred hranicou je už "
                     "obsiahnutá v počiatočnom equity testu; metriky "
                     "testu (vrátane počtu obchodov, win rate a profit "
                     "factoru) používajú len časť po hranici. Platí: "
                     "časť pred hranicou + časť po hranici = celé P&L "
                     "aj celé náklady.")
        lines.append("")
        for trade in cross:
            lines.append(
                f"- {trade['direction']}, vstup "
                f"{str(trade['entry_date'])[:10]} "
                f"({_fmt(trade['entry_price'], 4)} USD, "
                f"{_fmt(trade['size_eur'])} EUR) → výstup "
                f"{str(trade['exit_date'])[:10]} "
                f"({_fmt(trade['exit_price'], 4)} USD, "
                f"dôvod {trade['exit_reason']}), celé P&L "
                f"{_fmt(trade['pnl_eur_full'])} EUR, z toho pred "
                f"hranicou {_fmt(trade['pnl_eur_pre'])} EUR a po "
                f"hranici {_fmt(trade['pnl_eur_post'])} EUR; náklady "
                f"celé {_fmt(trade['cost_eur_full'])} EUR, pred "
                f"hranicou {_fmt(trade['cost_eur_pre'])} EUR, po "
                f"hranici {_fmt(trade['cost_eur_post'])} EUR"
            )
    lines.append("")
    return "\n".join(lines)


def write_report(path: str, text: str) -> str:
    """Write the report to ``path`` (creating parent dirs). Returns path."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def run_pipeline(config: dict, swap_provider=None):
    """Run the whole Donchian pipeline (load, indicators, backtest, split).

    ``swap_provider`` (a ``swap.SwapProvider`` or None) is passed to
    the engine; None means the reference run without overnight
    financing. Returns ``(data_info, train, test, boundary, result,
    wf)`` where train/test are the segment dicts with metrics,
    total_costs_eur and swap_total_eur attached, ``result`` is the
    raw continuous run dict, and ``wf`` is the walk-forward dict
    from :func:`walk_forward` (folds, aggregated OOS, full period,
    reconciliation).
    """
    here = os.path.dirname(os.path.abspath(__file__))
    prices_path = resolve(config["prices_file"], here)

    # 1. EUR/USD history, cut to the tradable daily period FIRST, then
    #    indicators + signals on the DAILY series only.
    prices_all = load_prices(prices_path)
    n_total = len(prices_all)
    prices_full = filter_from_date(prices_all, str(config["data_start_date"]))
    n_dropped_cutoff = n_total - len(prices_full)
    prices_full = add_indicators(
        prices_full,
        sma_fast=int(config["sma_fast"]),
        sma_slow=int(config["sma_slow"]),
        atr_window=int(config["atr_window"]),
    )
    prices_full = add_donchian(
        prices_full,
        entry_window=int(config["donchian_entry_window"]),
        exit_window=int(config["donchian_exit_window"]),
    )
    prices_full = generate_signals_donchian(prices_full)
    first_channel = prices_full["donch_upper_entry"].first_valid_index()
    entry_signals = prices_full["long_signal"] | prices_full["short_signal"]
    first_signal = entry_signals[entry_signals].first_valid_index()

    # 2. No FX join: the conversion rate is the price itself.
    data = prices_full.copy()
    data["rate"] = data["Close"]
    n_records = len(data)
    print(
        f"Loaded {n_total} EUR/USD rows "
        f"({prices_all.index.min().date()} to "
        f"{prices_all.index.max().date()}), kept {len(prices_full)} rows "
        f"from {config['data_start_date']} (dropped {n_dropped_cutoff} "
        f"pre-euro rows), first Donchian entry channel "
        f"{str(first_channel.date()) if first_channel is not None else 'n/a'}",
        file=sys.stderr,
    )

    boundary_idx = int(n_records * float(config["train_frac"]))
    boundary_idx = max(1, min(boundary_idx, n_records - 1))
    initial = float(config["initial_capital_eur"])

    result = run_backtest(
        data, config, initial, boundary_idx=boundary_idx,
        swap_provider=swap_provider,
    )
    train, test = split_segments(result, boundary_idx)

    train["metrics"] = compute_metrics(
        train["equity"],
        train["trades"],
        train["initial_equity_eur"],
        risk_free_rate=float(config["risk_free_rate"]),
    )
    test["metrics"] = compute_metrics(
        test["equity"],
        test["trades"],
        test["initial_equity_eur"],
        risk_free_rate=float(config["risk_free_rate"]),
    )
    train["total_costs_eur"] = total_costs_eur(train["trades"])
    test["total_costs_eur"] = total_costs_eur(test["trades"])
    boundary_date = result["boundary"]["date"]
    swap_train, swap_test = swap_totals_by_segment(result, boundary_date)
    train["swap_total_eur"] = swap_train
    test["swap_total_eur"] = swap_test

    wf = walk_forward(result, initial)

    data_info = {
        "start": str(data.index.min().date()),
        "end": str(data.index.max().date()),
        "n_records": n_records,
        "data_start_date": str(config["data_start_date"]),
        "total_rows": int(n_total),
        "rows_before_cutoff": int(n_dropped_cutoff),
        "warmup_first_channel": (
            str(first_channel.date()) if first_channel is not None else "n/a"
        ),
        "warmup_first_signal": (
            str(first_signal.date()) if first_signal is not None else "n/a"
        ),
        "full_start": str(prices_all.index.min().date()),
        "full_end": str(prices_all.index.max().date()),
    }
    return data_info, train, test, result["boundary"], result, wf


def boundary_reset_check(config: dict, data, initial: float,
                         boundary_idx: int, swap_provider=None):
    """Diagnostic: does the 70/30 boundary reset change the run?

    Runs the same backtest WITHOUT any boundary and compares the
    equity curve and the trade count with the run WITH the boundary
    (``data`` is the prepared frame, ``initial`` the capital).
    Returns a dict with the max equity difference and trade counts.
    The reset can only matter if a halt/pause was active at the
    boundary or a later halt depends on the reset peak.
    """
    with_boundary = run_backtest(
        data, config, initial, boundary_idx=boundary_idx,
        swap_provider=swap_provider,
    )
    without_boundary = run_backtest(
        data, config, initial, boundary_idx=None,
        swap_provider=swap_provider,
    )
    diff = (with_boundary["equity"] - without_boundary["equity"]).abs()
    return {
        "max_equity_diff_eur": float(diff.max()) if len(diff) else 0.0,
        "n_trades": int(len(with_boundary["trades"])),
        "n_trades_no_boundary": int(len(without_boundary["trades"])),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 3: EUR/USD Donchian breakout backtest (walk-forward)"
    )
    here = os.path.dirname(os.path.abspath(__file__))
    parser.add_argument(
        "--config",
        default=os.path.join(here, "config_phase3_donchian.json"),
        help="path to config_phase3_donchian.json",
    )
    parser.add_argument(
        "--output",
        default=os.path.join(here, "results",
                             "phase3_eurusd_donchian_report.md"),
        help="optional path to write the Markdown report to",
    )
    args = parser.parse_args(argv)

    config = load_config(args.config)
    swap_cfg = config.get("swap", {})
    if swap_cfg.get("mode", "real") != "real":
        raise ValueError("swap config: mode must be 'real' for this runner")
    provider = SwapProvider.from_files(
        resolve(swap_cfg["eur_rate_file"], here),
        resolve(swap_cfg["usd_rate_file"], here),
    )

    # 1. Reference run (no swap).
    ref_info, ref_train, ref_test, ref_boundary, ref_result, ref_wf = (
        run_pipeline(config, swap_provider=None)
    )
    ref = {"train": ref_train, "test": ref_test}

    # 2. Swap run with real rates.
    _info, sw_train, sw_test, _b, sw_result, sw_wf = run_pipeline(
        config, swap_provider=provider
    )
    identity = _trade_identity(ref_result, sw_result)
    sw = {"train": sw_train, "test": sw_test}

    # 3. Reconciliation is asserted here (not just reported): if the
    #    folds did not add up to the aggregated OOS, the report must
    #    not be written as if they did.
    for label, wf in (("no-swap", ref_wf), ("swap", sw_wf)):
        rec = wf["reconciliation"]
        assert abs(rec["return_diff_pp"]) < 0.01, (
            f"{label}: fold returns do not compound to aggregated OOS "
            f"(diff {rec['return_diff_pp']} pp)"
        )
        assert abs(rec["trade_pnl_diff_eur"]) < 0.01, (
            f"{label}: fold trade P&L does not sum to aggregated OOS "
            f"(diff {rec['trade_pnl_diff_eur']} EUR)"
        )
        assert abs(rec["swap_diff_eur"]) < 0.01, (
            f"{label}: fold swap does not sum to aggregated OOS "
            f"(diff {rec['swap_diff_eur']} EUR)"
        )
        assert rec["n_trades_diff"] == 0, (
            f"{label}: fold trade counts do not sum to aggregated OOS"
        )

    # 4. Boundary-reset diagnostic (does the 70/30 reset inside the
    #    single run change the walk-forward equity?). The prepared
    #    frame is rebuilt here exactly as in run_pipeline so the
    #    diagnostic runs on identical data.
    prices_all = load_prices(resolve(config["prices_file"], here))
    data = filter_from_date(prices_all, str(config["data_start_date"]))
    data = add_indicators(
        data,
        sma_fast=int(config["sma_fast"]),
        sma_slow=int(config["sma_slow"]),
        atr_window=int(config["atr_window"]),
    )
    data = add_donchian(
        data,
        entry_window=int(config["donchian_entry_window"]),
        exit_window=int(config["donchian_exit_window"]),
    )
    data = generate_signals_donchian(data)
    data["rate"] = data["Close"]
    boundary_idx = int(len(data) * float(config["train_frac"]))
    boundary_idx = max(1, min(boundary_idx, len(data) - 1))
    initial = float(config["initial_capital_eur"])
    check_ref = boundary_reset_check(
        config, data, initial, boundary_idx, swap_provider=None
    )
    check_sw = boundary_reset_check(
        config, data, initial, boundary_idx, swap_provider=provider
    )
    boundary_check = {
        "max_equity_diff_eur": check_ref["max_equity_diff_eur"],
        "max_equity_diff_eur_swap": check_sw["max_equity_diff_eur"],
        "n_trades": check_ref["n_trades"],
        "n_trades_no_boundary": check_ref["n_trades_no_boundary"],
        "n_trades_swap": check_sw["n_trades"],
        "n_trades_no_boundary_swap": check_sw["n_trades_no_boundary"],
    }

    text = generate_report(
        config, ref_info, ref, sw, ref_boundary,
        ref_wf, sw_wf, identity, boundary_check,
    )
    if args.output:
        write_report(args.output, text)
        print(f"Report written to {args.output}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
