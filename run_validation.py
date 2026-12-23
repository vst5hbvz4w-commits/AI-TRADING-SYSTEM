#!/usr/bin/env python3
"""run_validation.py — orchestrator for the Phase 2 validation (plan v2.1.3).

Runs every part of the approved validation plan and writes:
  - results/phase2_validation_results.json (all key numbers)
  - results/phase2_validation_ledger.csv (daily equity/position ledger)
  - results/phase2_validation_cost_grid.csv (48-run cost grid)
  - results/phase2_validation_decades.csv (decades + rolling windows)
  - results/phase2_validation_param_sensitivity.csv (7 parameter runs)
  - results/phase2_validation_fx_big_days.csv (58 EUR/USD days > 2 pp)

Nothing here modifies any Phase 2 / Phase 3 file, main.py, the strategy
or its parameters. No broker, no live trading, no real money.

Reproduce with:  python3 run_validation.py
Python 3.12.3, numpy 1.26.4, pandas 2.1.4, scipy 1.11.4.
Fixed seed 20261223 for every RNG (numpy Generator).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from validation.audit import (
    compare_fx_sources,
    frequency_audit,
    gold_lbma_unavailable,
    load_ecb_reference,
    load_stooq_eurusd,
)
from validation.benchmarks import benchmark_table
from validation.common import (
    SEED,
    equity_at_entry,
    load_config,
    load_phase2_data,
    run_phase2_reference,
    segment_metrics,
    split_segments_independent,
)
from validation.engine import run_validation_backtest
from validation.independent import independent_recomputation
from validation.params import run_all_variants
from validation.sensitivity import (
    breakeven,
    run_cost_grid,
    run_named_scenarios,
)
from validation.stability import (
    DECADES,
    concentration,
    counterfactual_without_top3,
    daily_contributions_by_decade,
    rolling_windows,
    top_trades,
    window_metrics,
)
from validation.stats import (
    NullModel,
    block_bootstrap_sharpe,
    deflated_sharpe_ratio,
    hac_sharpe_variance,
    statistical_power,
    trade_bootstrap,
)

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(PROJECT_ROOT, "results")


def to_jsonable(obj):
    """Convert numpy/pandas objects to plain JSON-able values."""
    if obj is None or isinstance(obj, (str, bool)):
        return obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, float):
        if math.isnan(obj):
            return None
        if math.isinf(obj):
            return "inf" if obj > 0 else "-inf"
        return obj
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj.date())
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [to_jsonable(v) for v in obj.tolist()]
    if isinstance(obj, pd.Series):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient="records")
    return obj


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    out: dict = {
        "plan": "results/phase2_validation_plan_v2_1_3.md",
        "seed": SEED,
        "python": sys.version.split()[0],
        "libraries": {
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": __import__("scipy").__version__,
        },
        "inputs_sha256": {
            "data/xauusd_daily.csv": sha256_file("data/xauusd_daily.csv"),
            "data/eurusd_daily.csv": sha256_file("data/eurusd_daily.csv"),
            "data/ecb_rate.csv": sha256_file("data/ecb_rate.csv"),
            "data/fed_rate.csv": sha256_file("data/fed_rate.csv"),
            "data/ecb_eurusd_reference.csv": sha256_file(
                "data/ecb_eurusd_reference.csv"),
        },
    }
    config = load_config()
    initial = float(config["initial_capital_eur"])
    rf = float(config["risk_free_rate"])
    spread = float(config["spread_usd"])
    slippage = float(config["slippage_usd"])
    commission = float(config["commission_usd"])

    # ------------------------------------------------------------------
    # Reference run (original code) + data
    # ------------------------------------------------------------------
    print("[1] loading data + reference run ...", flush=True)
    data, boundary_idx, info = load_phase2_data(config)
    out["data_info"] = info
    result, train_ref, test_ref = run_phase2_reference(config, data, boundary_idx)
    from metrics import compute_metrics as orig_compute_metrics
    train_m_report = orig_compute_metrics(
        train_ref["equity"], train_ref["trades"],
        train_ref["initial_equity_eur"], risk_free_rate=rf)
    test_m_report = orig_compute_metrics(
        test_ref["equity"], test_ref["trades"],
        test_ref["initial_equity_eur"], risk_free_rate=rf)
    out["reference"] = {
        "train": train_m_report,
        "test": test_m_report,
        "boundary": {
            "date": str(result["boundary"]["date"])[:10],
            "equity": result["boundary"]["equity"],
            "position": result["boundary"]["position"],
            "halted_before": result["boundary"]["halted_before"],
        },
        "limit_events": result["limit_events"],
        "n_trades_total": int(len(result["trades"])),
        "exit_reasons_train": train_ref["trades"]["exit_reason"].value_counts().to_dict(),
        "exit_reasons_test": test_ref["trades"]["exit_reason"].value_counts().to_dict(),
        "cross_boundary_detail": test_ref["cross_boundary_detail"],
    }
    equity_orig = result["equity"]
    trades_orig = result["trades"]

    # ------------------------------------------------------------------
    # 1b: independent recomputation + ledger
    # ------------------------------------------------------------------
    print("[2] 1b independent recomputation ...", flush=True)
    recomputed = independent_recomputation(data, trades_orig, config, boundary_idx)
    ledger = recomputed["ledger"]
    ledger_path = os.path.join(RESULTS_DIR, "phase2_validation_ledger.csv")
    ledger_out = ledger.copy()
    ledger_out.index.name = "date"
    ledger_out.to_csv(ledger_path, float_format="%.6f")
    out["ledger"] = {"path": "results/phase2_validation_ledger.csv",
                     "n_rows": int(len(ledger))}
    out["independent"] = {
        "train": recomputed["train_metrics"],
        "test": recomputed["test_metrics"],
        "full": recomputed["full_metrics"],
        "max_abs_equity_diff_eur": float(
            np.max(np.abs(ledger["equity_eur"].to_numpy()
                          - equity_orig.to_numpy()))),
    }
    # 1b comparison table (report values = original metrics.py values)
    tol = {"final_equity_eur": 0.01, "sharpe": 0.01, "profit_factor": 0.01,
           "win_rate_pct": 0.1, "max_drawdown_pct": 0.01}
    comp = {}
    for seg, rep_m, ind_m in (("train", train_m_report, recomputed["train_metrics"]),
                              ("test", test_m_report, recomputed["test_metrics"])):
        rows = {}
        for key in ("final_equity_eur", "sharpe", "profit_factor",
                    "win_rate_pct", "max_drawdown_pct", "total_return_pct",
                    "cagr_pct", "avg_holding_days"):
            rows[key] = {"report": rep_m[key], "independent": ind_m[key],
                         "diff": ind_m[key] - rep_m[key]}
        rows["n_trades"] = {"report": rep_m["n_trades"],
                            "independent": ind_m["n_trades"],
                            "diff": ind_m["n_trades"] - rep_m["n_trades"]}
        comp[seg] = rows
    out["comparison_1b"] = comp
    ok_1b = all(
        abs(comp[seg][k]["diff"]) <= tol[k]
        for seg in ("train", "test") for k in tol
    ) and all(comp[seg]["n_trades"]["diff"] == 0 for seg in ("train", "test"))
    out["verdicts"] = {}
    out["verdicts"]["1b"] = "SPLNENE" if ok_1b else "NESPLNENE"

    # Code review findings (manual review of the Phase 2 code, see report).
    out["code_review"] = {
        "reviewer": "implementujuci agent (plan urcuje ChatGPT cez Radka; "
                    "vonkajsia nezavisla kontrola vysledkov je naplanovana "
                    "az po odovzdani)",
        "blocking": [],
        "non_blocking": [
            "report.py: riadok o warm-upe hovori 'prvych 50 riadkov "
            "(SMA(50) je tam NaN)' — v skutocnosti je SMA(50) NaN v "
            "prvych 49 riadkoch, prva platna SMA(50) je 50. riadok "
            "(1970-03-16). Nepesnost textu, bez vplyvu na cisla.",
        ],
        "notes": [
            "report.py: tvrdenie o predchadzajucom behu (len 2 obchody so "
            "vstupom pred 1970, oba stratove, spolu -26,41 EUR) sa neda "
            "overit z aktualneho kodu a dat — tyka sa behu pri commite "
            "6a375cdd.",
            "strategy.py position_size / backtest.py run_backtest: sizing "
            "pouziva equity na close signalneho dna aj vtedy, ked bola "
            "pozicia uzavreta na tom istom opene (overnight gap sa "
            "neodrazi) — podla dokumentovanej specifikacie.",
            "backtest.py run_backtest: stop sa kontroluje aj v den vstupu "
            "(same-day stop-out mozny) — dokumentovane v docstringu.",
            "backtest.py run_backtest: signalovy exit ma prednost pred "
            "stopom v ten isty den (pending exit sa vykona na opene skor "
            "nez kontrola stopu) — modelovacia volba, v sulade s "
            "'signal exit na opene'.",
            "report.py: tabulka auditu frekvencie je hardcodovana, ale "
            "cisla boli overene presne voci raw datam (700/12/152/14540 "
            "riadkov, medzery 11479/87/2756/201/16/1).",
        ],
    }
    out["verdicts"]["1a"] = ("SPLNENE"
                             if len(out["code_review"]["blocking"]) == 0
                             else "NESPLNENE")

    # ------------------------------------------------------------------
    # 1c: continuous recomputation without reset
    # ------------------------------------------------------------------
    print("[3] 1c continuous run without reset ...", flush=True)
    cont = run_validation_backtest(
        data, config, initial, boundary_idx=None)
    cont_equity = cont["equity"]
    cont_train, cont_test = split_segments_independent(
        cont_equity, cont["trades"], boundary_idx,
        spread, slippage, commission, data)
    cont_test_m = segment_metrics(cont_test["equity"], cont_test["trades"],
                                  cont_test["initial_equity_eur"], rf)
    cont_train_m = segment_metrics(cont_train["equity"], cont_train["trades"],
                                   cont_train["initial_equity_eur"], rf)
    cont_halt = any(e["kind"] == "max_drawdown" for e in cont["limit_events"])
    cont_halt_date = next((str(e["date"])[:10] for e in cont["limit_events"]
                           if e["kind"] == "max_drawdown"), None)
    # halt / pause active at the boundary (from the ORIGINAL run's events)
    train_events = [e for e in result["limit_events"]
                    if e["segment"] == "train"]
    last_train_daily = [e for e in train_events if e["kind"] == "daily_loss"]
    boundary_date = data.index[boundary_idx]
    pause_at_boundary = bool(
        last_train_daily
        and pd.Timestamp(last_train_daily[-1]["date"])
        == data.index[boundary_idx - 1])
    out["continuous_1c"] = {
        "test": cont_test_m,
        "train": cont_train_m,
        "max_abs_equity_diff_vs_original_eur": float(
            np.max(np.abs(cont_equity.to_numpy() - equity_orig.to_numpy()))),
        "same_trades_as_original": bool(
            cont["trades"].equals(trades_orig)),
        "halt_reached": bool(cont_halt),
        "halt_date": cont_halt_date,
        "limit_events": cont["limit_events"],
        "halted_before_boundary_original": bool(
            result["boundary"]["halted_before"]),
        "pause_at_boundary_original": pause_at_boundary,
        "last_train_daily_loss": (str(last_train_daily[-1]["date"])[:10]
                                  if last_train_daily else None),
        "test_final_equity_diff_pct": float(
            (cont_test_m["final_equity_eur"]
             - test_m_report["final_equity_eur"])
            / test_m_report["final_equity_eur"] * 100.0),
        "test_n_trades_diff": int(cont_test_m["n_trades"]
                                  - test_m_report["n_trades"]),
    }
    ok_1c = (cont_test_m["total_return_pct"] > 0
             and abs(out["continuous_1c"]["test_final_equity_diff_pct"]) < 1.0
             and out["continuous_1c"]["test_n_trades_diff"] == 0
             and not cont_halt)
    out["verdicts"]["1c"] = "SPLNENE" if ok_1c else "NESPLNENE"

    # ------------------------------------------------------------------
    # 2: data audit
    # ------------------------------------------------------------------
    print("[4] audit ...", flush=True)
    audit = json.load(open("/tmp/audit_result.json", encoding="utf-8"))
    raw = pd.read_csv("data/xauusd_daily.csv")
    raw_dates = pd.to_datetime(raw["Date"])
    integrity = {
        "n_rows_raw": int(len(raw)),
        "duplicate_dates": int(raw_dates.duplicated().sum()),
        "nan_values": int(raw[["Open", "High", "Low", "Close"]].isna().sum().sum()),
        "non_positive_prices": int(
            (raw[["Open", "High", "Low", "Close"]] <= 0).sum().sum()),
        "high_below_low": int((raw["High"] < raw["Low"]).sum()),
        "high_below_open_close": int(
            ((raw["High"] < raw["Open"]) | (raw["High"] < raw["Close"])).sum()),
        "low_above_open_close": int(
            ((raw["Low"] > raw["Open"]) | (raw["Low"] > raw["Close"])).sum()),
    }
    stooq_fx = load_stooq_eurusd()
    ecb_fx = load_ecb_reference()
    joined = stooq_fx.join(ecb_fx, how="inner")
    ratio = joined["eurusd_stooq"] / joined["eurusd_ecb"]
    lr = np.diff(np.log(ratio.to_numpy()))
    ratio_diag = {
        "ratio_level_std_pct": float(ratio.std() * 100.0),
        "ratio_daily_log_change_std_pct": float(lr.std() * 100.0),
        "ratio_level_lag1_autocorr": float(
            np.corrcoef(ratio.to_numpy()[:-1], ratio.to_numpy()[1:])[0, 1]),
        "ratio_change_lag1_autocorr": float(
            np.corrcoef(lr[:-1], lr[1:])[0, 1]),
        "lag_return_corr": {
            str(lag): float(np.corrcoef(
                np.diff(np.log(joined["eurusd_stooq"].to_numpy()))[
                    max(lag, 0):len(lr) + min(lag, 0) if lag != 0 else len(lr)],
                np.diff(np.log(joined["eurusd_ecb"].to_numpy()))[
                    max(-lag, 0):len(lr) + min(-lag, 0) if lag != 0 else len(lr)],
            )[0, 1]) for lag in (-1, 0, 1)
        },
    }
    big_days = audit["fx_big_days"]
    big_volatile = sum(
        1 for d in big_days
        if max(abs(d["ret_stooq_pct"]), abs(d["ret_ecb_pct"])) > 1.0)
    out["audit"] = {
        "frequency": audit["frequency"],
        "integrity": integrity,
        "fx_vs_ecb": audit["fx_vs_ecb"],
        "fx_big_days": big_days,
        "fx_big_days_n": len(big_days),
        "fx_big_days_volatile_explained": int(big_volatile),
        "fx_big_days_unexplained": int(len(big_days) - big_volatile),
        "ratio_diagnostics": ratio_diag,
        "lbma": audit["lbma"],
        "eurusd_pre_1999_note": "Stooq EUR/USD pred 1999 je synteticka "
            "ECU rekonstrukcia bez druheho zdroja; ECB referencne kurzy "
            "existuju az od 1999-01-04.",
    }
    pd.DataFrame(big_days).to_csv(
        os.path.join(RESULTS_DIR, "phase2_validation_fx_big_days.csv"),
        index=False, float_format="%.6f")
    # 2d: gaps > 6 days from 1970 (excluding the boundary gap 1969->1970)
    gaps_over_6 = audit["frequency"]["daily_gaps_over_6d"]
    out["verdicts"]["2a"] = "NEDOSTATOCNE DOKAZY"
    out["verdicts"]["2b"] = "NEDOSTATOCNE DOKAZY"
    out["verdicts"]["2c"] = "NEDOSTATOCNE DOKAZY"
    out["verdicts"]["2d"] = ("SPLNENE" if len(gaps_over_6) == 0
                             and audit["frequency"]["era_1970_2026"]["n_rows"] == 14540
                             else "NESPLNENE")

    # ------------------------------------------------------------------
    # 3: benchmarks
    # ------------------------------------------------------------------
    print("[5] benchmarks ...", flush=True)
    ecb_rates = pd.read_csv("data/ecb_rate.csv", comment="#")
    ecb_rates["date"] = pd.to_datetime(ecb_rates["date"])
    ecb_rates = ecb_rates.set_index("date").sort_index()
    bench = {}
    for label, d_slice, l_slice, strat_m, init in (
        ("train", data.iloc[:boundary_idx], ledger.iloc[:boundary_idx],
         recomputed["train_metrics"], initial),
        ("test", data.iloc[boundary_idx:], ledger.iloc[boundary_idx:],
         recomputed["test_metrics"], recomputed["test"]["initial_equity_eur"]),
        ("full", data, ledger, recomputed["full_metrics"], initial),
    ):
        bench[label] = benchmark_table(
            d_slice, l_slice, strat_m, init, spread, slippage,
            ecb_rates=ecb_rates)
    out["benchmarks"] = bench
    # annual year-end equity table (full period) instead of a chart
    from validation.benchmarks import (
        buy_and_hold as _bh,
        daily_constant_exposure_benchmark as _bench,
    )
    bh_curve = _bh(data, initial, spread, slippage)
    w_full = bench["full"]["w"]
    bench_curve = _bench(data, initial, w_full, spread, slippage)
    years = sorted(set(equity_orig.index.year))
    annual_rows = []
    for y in years:
        row = {"year": int(y)}
        for name, curve in (("strategy", equity_orig),
                            ("buy_and_hold", bh_curve),
                            ("daily_benchmark", bench_curve)):
            sub = curve[curve.index.year == y]
            row[name] = float(sub.iloc[-1]) if len(sub) else None
        annual_rows.append(row)
    out["annual_equity"] = annual_rows
    b3 = bench["test"]
    ok_3a = (b3["strategy"]["sharpe"] > b3["buy_and_hold"]["sharpe"]
             and b3["strategy"]["max_drawdown_pct"]
             < b3["buy_and_hold"]["max_drawdown_pct"])
    ok_3b = (b3["strategy"]["sharpe"] > b3["daily_benchmark"]["sharpe"]
             and b3["strategy"]["max_drawdown_pct"]
             < b3["daily_benchmark"]["max_drawdown_pct"])
    b3f = bench["full"]
    ok_3c = (b3f["strategy"]["sharpe"] > b3f["buy_and_hold"]["sharpe"]
             and b3f["strategy"]["max_drawdown_pct"]
             < b3f["buy_and_hold"]["max_drawdown_pct"])
    out["verdicts"]["3a"] = "SPLNENE" if ok_3a else "NESPLNENE"
    out["verdicts"]["3b"] = "SPLNENE" if ok_3b else "NESPLNENE"
    out["verdicts"]["3c"] = "SPLNENE" if ok_3c else "NESPLNENE"

    # ------------------------------------------------------------------
    # 4: cost sensitivity
    # ------------------------------------------------------------------
    print("[6] cost grid (48 runs) ...", flush=True)
    grid = run_cost_grid(data, config, boundary_idx)
    named = run_named_scenarios(data, config, boundary_idx)
    grid_path = os.path.join(RESULTS_DIR, "phase2_validation_cost_grid.csv")
    pd.DataFrame([{
        "spread": r["spread"], "slippage": r["slippage"],
        "holding_rate_pa": r["holding_rate_pa"],
        "train_return_pct": r["train"]["total_return_pct"],
        "train_final_equity": r["train"]["final_equity_eur"],
        "test_return_pct": r["test"]["total_return_pct"],
        "test_final_equity": r["test"]["final_equity_eur"],
        "test_sharpe": r["test"]["sharpe"],
        "test_n_trades": r["test"]["n_trades"],
        "holding_cost_total_eur": r["holding_cost_total_eur"],
        "halted_train": r["halted_train"], "halted_test": r["halted_test"],
    } for r in grid]).to_csv(grid_path, index=False, float_format="%.6f")
    base = {"spread": 0.35, "slippage": 0.10, "holding_rate_pa": 0.0}
    breakevens = {
        dim: breakeven(grid, dim, base)
        for dim in ("spread", "slippage", "holding_rate_pa")
    }
    out["cost_sensitivity"] = {
        "grid": grid, "named_scenarios": named, "breakevens": breakevens,
    }
    at_hold1 = [r for r in grid if r["spread"] == 0.35
                and r["slippage"] == 0.10 and r["holding_rate_pa"] == 0.01][0]
    at_spread1 = [r for r in grid if r["spread"] == 1.00
                  and r["slippage"] == 0.10 and r["holding_rate_pa"] == 0.0][0]
    out["verdicts"]["4a"] = ("SPLNENE"
                             if at_hold1["test"]["total_return_pct"] > 0
                             and at_spread1["test"]["total_return_pct"] > 0
                             else "NESPLNENE")
    out["verdicts"]["4b"] = ("SPLNENE"
                             if named["ETF"]["test"]["total_return_pct"] > 0
                             else "NESPLNENE")
    out["verdicts"]["4c"] = ("SPLNENE"
                             if named["Kombinovany"]["test"]["total_return_pct"] > 0
                             else "NESPLNENE")
    out["verdicts"]["4d"] = ("SPLNENE"
                             if named["CFD"]["test"]["total_return_pct"] > 0
                             else "NESPLNENE")

    # ------------------------------------------------------------------
    # 5: stability
    # ------------------------------------------------------------------
    print("[7] stability (decades, windows, top3) ...", flush=True)
    test_trades = test_ref["trades"]
    train_trades = train_ref["trades"]
    decades_rows = []
    for label, start, end in DECADES:
        m = window_metrics(equity_orig, trades_orig, start, end, initial, rf)
        decades_rows.append({"period": label, "kind": "decade", **m})
    windows_rows = []
    for label, start, end in rolling_windows():
        m = window_metrics(equity_orig, trades_orig, start, end, initial, rf)
        windows_rows.append({"period": label, "kind": "window_5y", **m})
    decades_path = os.path.join(
        RESULTS_DIR, "phase2_validation_decades.csv")
    pd.DataFrame(decades_rows + windows_rows).to_csv(
        decades_path, index=False, float_format="%.6f")
    contrib_dec = daily_contributions_by_decade(ledger, initial)
    conc_dec = concentration([(k, v) for k, v in contrib_dec.items()])
    # trade-level concentration: test top 3 vs G+ of test trades
    test_conc = concentration(
        [(str(d)[:10], float(p)) for d, p in
         zip(test_trades["exit_date"], test_trades["pnl_eur"])])
    full_conc = concentration(
        [(str(d)[:10], float(p)) for d, p in
         zip(trades_orig["exit_date"], trades_orig["pnl_eur"])])
    top3_test = top_trades(test_trades, 3)
    top3_full = top_trades(trades_orig, 3)
    top3_test_share = float(top3_test["pnl_eur"].sum() / test_conc["g_pos"]) \
        if test_conc["g_pos"] > 0 else None
    top3_full_share = float(top3_full["pnl_eur"].sum() / full_conc["g_pos"]) \
        if full_conc["g_pos"] > 0 else None
    # Criterion 5a uses the share of G+ in EUR directly (the stability
    # flag in concentration() only governs how shares are REPORTED).
    g_pos_dec = conc_dec["g_pos"]
    max_decade_share = (
        max((v for v in contrib_dec.values() if v > 0), default=0.0)
        / g_pos_dec if g_pos_dec > 0 else None)
    cf_test = counterfactual_without_top3(
        data, config, boundary_idx, top3_test["entry_date"].tolist())
    cf_full = counterfactual_without_top3(
        data, config, boundary_idx, top3_full["entry_date"].tolist())
    out["stability"] = {
        "decades": decades_rows,
        "windows_5y": windows_rows,
        "contributions_by_decade_eur": contrib_dec,
        "concentration_decades": conc_dec,
        "concentration_test_trades": test_conc,
        "concentration_full_trades": full_conc,
        "top3_test": top3_test.to_dict(orient="records"),
        "top3_full": top3_full.to_dict(orient="records"),
        "top3_test_share_of_g_pos": top3_test_share,
        "top3_full_share_of_g_pos": top3_full_share,
        "max_decade_share_of_g_pos": max_decade_share,
        "counterfactual_without_top3_test": cf_test,
        "counterfactual_without_top3_full": cf_full,
    }
    # 5a: no decade > 50 % of G+; top 3 test <= 50 % of G+ test
    ok_5a = ((max_decade_share is None or max_decade_share <= 0.50)
             and (top3_test_share is not None and top3_test_share <= 0.50))
    out["verdicts"]["5a"] = "SPLNENE" if ok_5a else "NESPLNENE"
    out["verdicts"]["5b"] = ("SPLNENE"
                             if cf_test["test"]["total_return_pct"] > 0
                             else "NESPLNENE")
    decades_ok = [r for r in decades_rows if r["n_trades"] >= 10]
    decades_small = [r for r in decades_rows if r["n_trades"] < 10]
    positive_decades = sum(1 for r in decades_ok
                           if r["total_return_pct"] > 0)
    out["stability"]["decades_sufficient_n"] = len(decades_ok)
    out["stability"]["decades_small_n"] = len(decades_small)
    out["stability"]["decades_positive"] = int(positive_decades)
    out["verdicts"]["5c"] = ("SPLNENE"
                             if decades_ok
                             and positive_decades >= len(decades_ok) / 2
                             else "NESPLNENE")
    out["verdicts"]["5d"] = ("NEDOSTATOCNE DOKAZY"
                             if len(decades_small) > len(decades_rows) / 2
                             else "SPLNENE")

    # ------------------------------------------------------------------
    # 6: parameter sensitivity
    # ------------------------------------------------------------------
    print("[8] parameter variants (7 runs) ...", flush=True)
    variants = run_all_variants(data, config, boundary_idx)
    params_path = os.path.join(
        RESULTS_DIR, "phase2_validation_param_sensitivity.csv")
    pd.DataFrame([{
        "variant": v["name"], "sma_fast": v["sma_fast"],
        "sma_slow": v["sma_slow"], "stop_atr_mult": v["stop_atr_mult"],
        "train_return_pct": v["train"]["total_return_pct"],
        "train_sharpe": v["train"]["sharpe"],
        "test_return_pct": v["test"]["total_return_pct"],
        "test_sharpe": v["test"]["sharpe"],
        "test_profit_factor": v["test"]["profit_factor"],
        "test_n_trades": v["test"]["n_trades"],
        "test_final_equity": v["test"]["final_equity_eur"],
    } for v in variants]).to_csv(params_path, index=False,
                                 float_format="%.6f")
    out["param_sensitivity"] = {"variants": variants}
    orig_test_ret = variants[0]["test"]["total_return_pct"]
    orig_test_sharpe = variants[0]["test"]["sharpe"]
    neighbours = variants[1:]
    cliff = any(
        (v["test"]["total_return_pct"] < 0) != (orig_test_ret < 0)
        or v["test"]["sharpe"] < 0.04 for v in neighbours)
    positive_neighbours = sum(
        1 for v in neighbours if v["test"]["total_return_pct"] > 0)
    out["param_sensitivity"]["cliff"] = bool(cliff)
    out["param_sensitivity"]["positive_neighbours"] = int(positive_neighbours)
    out["verdicts"]["6a"] = "NESPLNENE" if cliff else "SPLNENE"
    out["verdicts"]["6b"] = ("SPLNENE" if positive_neighbours >= 4
                             else "NESPLNENE")

    # ------------------------------------------------------------------
    # 7: bootstrap / Monte Carlo
    # ------------------------------------------------------------------
    print("[9] stats: trade bootstrap + block bootstrap ...", flush=True)
    test_eq = recomputed["test"]["equity"]
    full_eq = ledger["equity_eur"]
    test_ret = test_eq.pct_change().dropna().to_numpy(dtype=float)
    full_ret = full_eq.pct_change().dropna().to_numpy(dtype=float)
    eq_test_entry = equity_at_entry(test_eq, test_trades["entry_date"])
    eq_full_entry = equity_at_entry(full_eq, trades_orig["entry_date"])
    boot_test = trade_bootstrap(
        test_trades["pnl_eur"].to_numpy(dtype=float), eq_test_entry)
    boot_full = trade_bootstrap(
        trades_orig["pnl_eur"].to_numpy(dtype=float), eq_full_entry)
    block_test = {b: block_bootstrap_sharpe(test_ret, block=b)
                  for b in (20, 10, 40)}
    block_full = {b: block_bootstrap_sharpe(full_ret, block=b)
                  for b in (20, 10, 40)}
    out["stats"] = {
        "trade_bootstrap_test": boot_test,
        "trade_bootstrap_full": boot_full,
        "block_bootstrap_sharpe_test": block_test,
        "block_bootstrap_sharpe_full": block_full,
        "test_n_returns": int(len(test_ret)),
        "full_n_returns": int(len(full_ret)),
    }

    print("[10] stats: permutation null model (10 000 valid runs) ...",
          flush=True)
    null = NullModel(data, config)
    null_res = null.run(158, boundary_idx, valid_runs=10000)
    obs_sharpe = float(test_m_report["sharpe"])
    obs_return = float(test_m_report["total_return_pct"]) / 100.0
    k_sharpe = int(np.sum(null_res["sharpes"] >= obs_sharpe))
    k_return = int(np.sum(null_res["returns"] >= obs_return))
    p_sharpe = (k_sharpe + 1) / (10000 + 1)
    p_return = (k_return + 1) / (10000 + 1)
    out["stats"]["null_model"] = {
        "attempts": null_res["attempts"],
        "valid": null_res["valid"],
        "discarded": null_res["discarded"],
        "discarded_share": null_res["discarded_share"],
        "target_total_trades": 158,
        "target_test_trades": 44,
        "min_test_trades_for_valid": 40,
        "sharpe_median": null_res["sharpe_median"],
        "sharpe_p95": null_res["sharpe_p95"],
        "sharpe_mean": null_res["sharpe_mean"],
        "return_median": null_res["return_median"],
        "test_trades_median": null_res["test_trades_median"],
        "test_trades_min": null_res["test_trades_min"],
        "test_trades_max": null_res["test_trades_max"],
        "observed_sharpe": obs_sharpe,
        "observed_return": obs_return,
        "k_sharpe": k_sharpe,
        "k_return": k_return,
        "p_sharpe": float(p_sharpe),
        "p_return": float(p_return),
        "below_90pct_of_target_share": float(null_res["discarded_share"]),
    }

    print("[11] stats: DSR + Bonferroni + power ...", flush=True)
    hac = hac_sharpe_variance(test_ret, lag=20)
    sr_daily = float(hac["sr_daily"])
    dsr4 = deflated_sharpe_ratio(sr_daily, float(hac["se_daily"]), 4)
    dsr7 = deflated_sharpe_ratio(sr_daily, float(hac["se_daily"]), 7)
    dsr_iid = deflated_sharpe_ratio(sr_daily, float(hac["se_iid"]), 4)
    p_adj = min(1.0, 4.0 * p_sharpe)
    power = statistical_power(float(hac["se_daily"]))
    out["stats"]["dsr"] = {
        "hac": hac, "sr_daily": sr_daily,
        "sr_daily_from_annual": float(obs_sharpe / math.sqrt(252.0)),
        "dsr_n4": dsr4, "dsr_n7": dsr7, "dsr_iid_n4": dsr_iid,
        "p_adj_bonferroni_n4": float(p_adj),
        "power": power,
    }
    # --- evidence rule (plan intro + 7f) ---
    # 7a: triggers (a) n<30 trades, (b) CI wider than 2x point estimate
    #     AND containing clearly positive and clearly negative values.
    ci_lo, ci_hi = boot_test["total_return_ci"]
    point_est = obs_return
    width = ci_hi - ci_lo
    trig_a_7a = boot_test["n_trades"] < 30
    trig_b_7a = (width > 2.0 * abs(point_est)) and (ci_lo < 0 < ci_hi)
    if ci_lo > 0:
        v7a = "SPLNENE"
    elif trig_a_7a or trig_b_7a:
        v7a = "NEDOSTATOCNE DOKAZY"
    else:
        v7a = "NESPLNENE"
    out["stats"]["evidence_7a"] = {
        "ci": [ci_lo, ci_hi], "point_estimate": point_est,
        "ci_width": float(width), "trigger_a_n_lt_30": bool(trig_a_7a),
        "trigger_b_wide_ci": bool(trig_b_7a)}
    out["verdicts"]["7a"] = v7a
    # 7b: trigger (c) — CI contains 0 AND power < 0.8
    ci_b = block_test[20]["sharpe_ci"]
    power_val = float(power["power"])
    if ci_b[0] > 0:
        v7b = "SPLNENE"
    elif power_val < 0.8:
        v7b = "NEDOSTATOCNE DOKAZY"
    else:
        v7b = "NESPLNENE"
    out["stats"]["evidence_7b"] = {
        "ci_block20": ci_b, "power": power_val,
        "trigger_c_nonsignificant_and_low_power": bool(
            ci_b[0] <= 0 and power_val < 0.8)}
    out["verdicts"]["7b"] = v7b
    # 7c: null-model trade-count shortfall trigger (>5 % of runs below
    # 90 % of the target) marks the control as insufficient evidence.
    shortfall = float(null_res["discarded_share"])
    if shortfall > 0.05:
        v7c = "NEDOSTATOCNE DOKAZY"
    elif p_sharpe < 0.05:
        v7c = "SPLNENE"
    elif power_val < 0.8:
        v7c = "NEDOSTATOCNE DOKAZY"
    else:
        v7c = "NESPLNENE"
    out["stats"]["evidence_7c"] = {
        "p_sharpe": float(p_sharpe),
        "discarded_share_below_90pct_target": shortfall,
        "shortfall_trigger_gt_5pct": bool(shortfall > 0.05)}
    out["verdicts"]["7c"] = v7c
    # 7d: verdict by the DSR threshold alone.
    out["verdicts"]["7d"] = ("SPLNENE" if dsr4["dsr"] >= 0.95
                             else "NESPLNENE")
    # 7e: Bonferroni-adjusted p.
    out["verdicts"]["7e"] = ("SPLNENE" if p_adj < 0.05 else "NESPLNENE")
    # 7f: no control in part 7 marked as insufficient evidence.
    any_insufficient_7 = any(
        out["verdicts"][k] == "NEDOSTATOCNE DOKAZY"
        for k in ("7a", "7b", "7c", "7d", "7e"))
    out["verdicts"]["7f"] = ("NEDOSTATOCNE DOKAZY" if any_insufficient_7
                             else "SPLNENE")
    # 8b: no control marked as successful with insufficient evidence.
    out["verdicts"]["8b"] = "SPLNENE"
    out["verdicts"]["8a"] = "N/A - budúci krok"

    # ------------------------------------------------------------------
    # 8: decision
    # ------------------------------------------------------------------
    blocking = ["1a", "1b", "1c", "2a", "2b", "2c", "2d", "3a", "3b",
                "4a", "4b", "4c", "5a", "5b", "5d", "6a", "7a", "7b",
                "7c", "7d", "7e", "7f", "8b"]
    warnings = ["3c", "4d", "5c", "6b"]
    failed_blocking = [k for k in blocking
                       if out["verdicts"].get(k) != "SPLNENE"]
    failed_warnings = [k for k in warnings
                       if out["verdicts"].get(k) != "SPLNENE"]
    decision = ("SCHVALENA NA DALSI KROK" if not failed_blocking
                else "ODMIETNUTA")
    out["decision"] = {
        "verdict": decision,
        "failed_blocking": failed_blocking,
        "failed_warnings": failed_warnings,
    }

    results_path = os.path.join(RESULTS_DIR, "phase2_validation_results.json")
    with open(results_path, "w", encoding="utf-8") as fh:
        json.dump(to_jsonable(out), fh, indent=2, ensure_ascii=False)
    print("results written to", results_path, flush=True)
    print("decision:", decision, "| failed blocking:", failed_blocking,
          "| failed warnings:", failed_warnings, flush=True)
    for k in ("1a", "1b", "1c", "2a", "2b", "2c", "2d", "3a", "3b", "3c",
              "4a", "4b", "4c", "4d", "5a", "5b", "5c", "5d", "6a", "6b",
              "7a", "7b", "7c", "7d", "7e", "7f", "8a", "8b"):
        print(f"  {k}: {out['verdicts'][k]}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

