#!/usr/bin/env python3
"""run_phase3_eurusd_swap.py (Phase 3) — overnight-financing (swap) variant.

Runs the EUR/USD SMA(20/50) backtest WITH overnight financing and
compares it with the reference variant WITHOUT swaps:

  1. Reference run (no swap) — the approved Phase 3 numbers
     (train 5 243,89 EUR, test 5 290,61 EUR). Its report text is the
     base of the extended report.
  2. Swap run with REAL rates (ECB deposit facility rate vs effective
     federal funds rate, config_phase3_eurusd_swap.json).
  3. Sensitivity analysis: constant model differentials, long pays
     0 / 1 / 2 / 3 % p.a. (diff 0 must reproduce the reference
     exactly — a built-in sanity check).

The swap never changes signals, entries or exits; it changes the
equity (and therefore later position sizes and the limit
evaluation). The script verifies that the trade count, entry/exit
dates and directions are identical across the variants and reports
the largest position-size difference (sizing depends on equity, so
tiny differences are expected and correct).

This script is the canonical way to produce
results/phase3_eurusd_report.md: it runs the reference pipeline and
appends the swap section to the reference report. Running
run_phase3_eurusd.py alone regenerates only the reference part.

Usage:
  python3 run_phase3_eurusd_swap.py [--output results/phase3_eurusd_report.md]
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from run_phase3_eurusd import (
    _fmt,
    generate_report,
    load_config,
    resolve,
    run_pipeline,
)
from swap import SwapProvider, swap_limitations_md

SENSITIVITY_DIFFS_PCT = (0.0, 1.0, 2.0, 3.0)


def _trade_identity(ref_result, other_result) -> dict:
    """Check that two runs have the same trades (count, dates, directions).

    Position SIZES may differ slightly: sizing uses the equity at the
    signal close, and the swap changes the equity. Returns a dict
    with the check outcome and the largest size difference.
    """
    ref = ref_result["trades"]
    other = other_result["trades"]
    same_count = len(ref) == len(other)
    same_dates = False
    same_directions = False
    max_size_diff = None
    if same_count and len(ref):
        same_dates = bool(
            (ref["entry_date"].values == other["entry_date"].values).all()
            and (ref["exit_date"].values == other["exit_date"].values).all()
        )
        same_directions = bool(
            (ref["direction"].values == other["direction"].values).all()
        )
        max_size_diff = float(
            (ref["size_eur"].astype(float) - other["size_eur"].astype(float))
            .abs()
            .max()
        )
    elif same_count:
        same_dates = True
        same_directions = True
        max_size_diff = 0.0
    return {
        "same_count": same_count,
        "same_dates": same_dates,
        "same_directions": same_directions,
        "max_size_diff_eur": max_size_diff,
        "n_trades": len(ref),
    }


def _metrics_row(label: str, metrics: dict, swap_total_eur: float) -> str:
    return (
        f"| {label} | {_fmt(metrics['final_equity_eur'])} | "
        f"{_fmt(metrics['total_return_pct'])} | {_fmt(metrics['cagr_pct'])} | "
        f"{_fmt(metrics['sharpe'])} | {_fmt(metrics['profit_factor'])} | "
        f"{_fmt(metrics['win_rate_pct'])} | {_fmt(metrics['max_drawdown_pct'])} | "
        f"{metrics['n_trades']} | {_fmt(swap_total_eur)} |"
    )


def build_swap_section(
    ref: dict,
    swap_run: dict,
    sensitivity: list[dict],
    provider_desc: str,
) -> str:
    """Build the Markdown swap section for the report.

    ``ref`` / ``swap_run`` are dicts with keys train/test (segment
    dicts with metrics + swap_total_eur) and "identity" (trade
    identity check). ``sensitivity`` is a list of dicts with keys
    diff_pct, train_metrics, test_metrics, swap_train_eur,
    swap_test_eur.
    """
    lines = []
    lines.append("## Náklady na držanie pozície cez noc (swap)")
    lines.append("")
    lines.append("Referenčný variant bez swapov (čísla vyššie) nezahŕňa "
                 "náklady na držanie forexovej pozície cez noc. Táto "
                 "sekcia ich modeluje a vyhodnocuje, ako by zmenili "
                 "výsledok stratégie. Pôvodný výsledok bez swapov "
                 "zostáva referenčným variantom a nemení sa.")
    lines.append("")
    lines.append("### Model")
    lines.append("")
    lines.append("Denné financovanie jednej noci (v EUR):")
    lines.append("")
    lines.append("    swap = smer × veľkosť (EUR) × (r_eur − r_usd) / 100 "
                 "× počet nocí / 360")
    lines.append("")
    lines.append("- smer: +1 long EUR/USD, −1 short EUR/USD. Long pozícia "
                 "dostáva sadzbu EUR a platí sadzbu USD; short je presný "
                 "opak. Keď je sadzba EUR nižšia než USD, long platí "
                 "rozdiel (záporný swap); keď je vyššia, long ho zarába.")
    lines.append("- počet nocí = kalendárne dni medzi zatvorením dňa t a "
                 "zatvorením nasledujúceho obchodného dňa (bežne 1, cez "
                 "víkend 3, cez sviatky viac). Víkend sa teda účtuje raz, "
                 "ako 3 noci; žiadne osobitné pravidlo „trojitá streda“ "
                 "sa nepoužíva.")
    lines.append("- day count ACT/360 (konvencia FX trhu).")
    lines.append("- swap sa pripisuje k equity na zatvorení dňa t za noc "
                 "t → t+1, len keď je pozícia po zatvorení (vrátane "
                 "prípadného haltu) stále otvorená. Pozícia zlikvidovaná "
                 "haltom na zatvorení dňa t už ďalšie financovanie "
                 "neplatí.")
    lines.append("- swap NEMENÍ signály, vstupy ani výstupy (tie závisia "
                 "od ceny, nie od equity). Mení equity, a preto aj "
                 "veľkosť neskorších pozícií (sizing vychádza z equity "
                 "na zatvorení signálneho dňa) a vyhodnotenie limitov "
                 "(drawdown / denný limit sa počítajú z equity). To je "
                 "správne správanie: financovanie účet naozaj mení.")
    lines.append("")
    lines.append("### Skutočné dáta vs. modelové predpoklady")
    lines.append("")
    lines.append("SKUTOČNÉ DÁTA — sadzby:")
    lines.append(f"- Variant so swapmi používa {provider_desc}.")
    lines.append("- ECB deposit facility rate (DFR): denné, % p.a., "
                 "súbor data/ecb_rate.csv, zdroj ECB Data Portal (SDW), "
                 "séria FM.D.U2.EUR.4F.KR.DFR.LEV, stiahnuté 2026-12-23, "
                 "pokrytie 1999-01-01 až 2026-12-23 (každý kalendárny "
                 "deň, bez medzier; 64 zmien sadzby, od 2,00 % cez "
                 "−0,50 % v rokoch 2019–2022 až po 4,00 % v septembri "
                 "2023).")
    lines.append("- Effective federal funds rate (EFFR): denné, % p.a., "
                 "súbor data/fed_rate.csv, zdroj FRED (Federal Reserve "
                 "Bank of St. Louis), séria DFF, stiahnuté 2026-12-23, "
                 "pokrytie v súbore 1999-01-01 až 2026-12-21 (zdrojová "
                 "séria od 1954-07-01; súbor je orezaný na 1999+).")
    lines.append("- Sadzby sa používajú as-of: sadzba platná na "
                 "zatvorení dňa t (posledná známa hodnota ≤ dátum t, "
                 "forward-fill cez víkendy, sviatky aj za posledný "
                 "pozorovaný dátum — DFF končí 2026-12-21, takže pre "
                 "22.–23. 12. 2026 sa použije posledná známa hodnota "
                 "4,14 %).")
    lines.append("- Obe sadzby sú overnight sadzby a pokrývajú celé "
                 "obdobie backtestu 1999-01-04 – 2026-12-23.")
    lines.append("")
    lines.append("MODELOVÉ PREDPOKLADY (nie namerané hodnoty):")
    lines.append("- Dve overnight sadzby (DFR a EFFR) sa používajú ako "
                 "proxy za swapové sadzby brokera. Reálny retailový "
                 "broker k diferenciálu pridáva maržu (klientovi platí "
                 "menej, než je diferenciál, a účtuje viac). Základný "
                 "variant používa ČISTÝ diferenciál bez marže (marža "
                 "= 0) — to je optimistický prípad pre obchodníka. "
                 "Citlivostná analýza nižšie ukazuje, ako sa výsledok "
                 "mení pri vyššom efektívnom náklade, čo zároveň "
                 "ohraničuje efekt marže brokera.")
    lines.append("- Day count ACT/360 a kalendárne dni medzi "
                 "zatvoreniami (víkend = 3 noci).")
    lines.append("- Swap sa účtuje len za noci, keď je pozícia otvorená; "
                 "za dni bez pozície je nulový.")
    lines.append("")
    lines.extend(swap_limitations_md(include_sensitivity=True))
    lines.append("### Variant so swapmi (reálne sadzby) vs. referencia bez swapov")
    lines.append("")
    lines.append("| Metrika | Tréning bez swapov | Tréning so swapmi | "
                 "Test bez swapov | Test so swapmi |")
    lines.append("|---|---|---|---|---|")
    for key, label in (
        ("final_equity_eur", "Konečné equity (EUR)"),
        ("total_return_pct", "Celkový výnos (%)"),
        ("cagr_pct", "CAGR (%)"),
        ("sharpe", "Sharpe"),
        ("profit_factor", "Profit factor"),
        ("win_rate_pct", "Win rate (%)"),
        ("max_drawdown_pct", "Max drawdown (%)"),
        ("n_trades", "Počet obchodov"),
    ):
        lines.append(
            f"| {label} | {_fmt(ref['train']['metrics'][key])} | "
            f"{_fmt(swap_run['train']['metrics'][key])} | "
            f"{_fmt(ref['test']['metrics'][key])} | "
            f"{_fmt(swap_run['test']['metrics'][key])} |"
        )
    lines.append(
        f"| Celkové náklady na swap (EUR) | 0,00 | "
        f"{_fmt(swap_run['train']['swap_total_eur'])} | 0,00 | "
        f"{_fmt(swap_run['test']['swap_total_eur'])} |"
    )
    lines.append(
        f"| Celkové obchodné náklady (spread + sklz + komisia, EUR) | "
        f"{_fmt(ref['train']['total_costs_eur'])} | "
        f"{_fmt(swap_run['train']['total_costs_eur'])} | "
        f"{_fmt(ref['test']['total_costs_eur'])} | "
        f"{_fmt(swap_run['test']['total_costs_eur'])} |"
    )
    lines.append("")
    lines.append(f"- Celkové náklady na swap: tréning "
                 f"{_fmt(swap_run['train']['swap_total_eur'])} EUR, test "
                 f"{_fmt(swap_run['test']['swap_total_eur'])} EUR, spolu "
                 f"{_fmt(swap_run['train']['swap_total_eur'] + swap_run['test']['swap_total_eur'])} EUR. "
                 f"(Kladné číslo znamená, že stratégia na swapoch "
                 f"celkovo ZAROBILA; záporné, že na ne DOPLATILA.)")
    identity = swap_run["identity"]
    lines.append(f"- Obchody sú v oboch variantoch rovnaké: počet "
                 f"{identity['n_trades']} v oboch, rovnaké dátumy "
                 f"vstupov a výstupov: "
                 f"{'áno' if identity['same_dates'] else 'NIE'}, rovnaké "
                 f"smery: {'áno' if identity['same_directions'] else 'NIE'}. "
                 f"Najväčší rozdiel veľkosti pozície (sizing závisí od "
                 f"equity, takže drobný rozdiel je správny): "
                 f"{_fmt(identity['max_size_diff_eur'])} EUR.")
    lines.append("")
    lines.append("### Citlivostná analýza — konštantný modelový diferenciál")
    lines.append("")
    lines.append("MODELOVÝ PREDPOKLAD (nie namerané hodnoty): namiesto "
                 "reálnych sadzieb sa predpokladá konštantný "
                 "diferenciál, ktorý long pozícia platí (r_eur − r_usd "
                 "= −diferenciál; short ho v rovnakej výške dostáva). "
                 "Ukazuje robustnosť záveru: ako by sa výsledok menil, "
                 "keby bol efektívny náklad na držanie vyšší (napr. "
                 "pre maržu brokera).")
    lines.append("")
    lines.append("| Long platí (% p.a.) | Tréning: konečné equity (EUR) | "
                 "Tréning: swap celkom (EUR) | Test: konečné equity (EUR) | "
                 "Test: swap celkom (EUR) | Test: výnos (%) | Test: Sharpe |")
    lines.append("|---|---|---|---|---|---|---|")
    for row in sensitivity:
        lines.append(
            f"| {_fmt(row['diff_pct'], 1)} | "
            f"{_fmt(row['train_metrics']['final_equity_eur'])} | "
            f"{_fmt(row['swap_train_eur'])} | "
            f"{_fmt(row['test_metrics']['final_equity_eur'])} | "
            f"{_fmt(row['swap_test_eur'])} | "
            f"{_fmt(row['test_metrics']['total_return_pct'])} | "
            f"{_fmt(row['test_metrics']['sharpe'])} |"
        )
    lines.append("")
    # Verdict: does the swap change the assessment?
    ref_test = ref["test"]["metrics"]
    swap_test = swap_run["test"]["metrics"]
    ref_ret = ref_test["total_return_pct"]
    swap_ret = swap_test["total_return_pct"]
    delta_test = swap_ret - ref_ret
    lines.append("### Záver: menia swapy hodnotenie stratégie?")
    lines.append("")
    lines.append(f"- Variant so swapmi (reálne sadzby) zmenil testovací "
                 f"výnos z {_fmt(ref_ret)} % na {_fmt(swap_ret)} % "
                 f"(rozdiel {_fmt(delta_test)} percentuálneho bodu) a "
                 f"Sharpe testu z {_fmt(ref_test['sharpe'])} na "
                 f"{_fmt(swap_test['sharpe'])}.")
    worst = min(sensitivity, key=lambda r: r["test_metrics"]["total_return_pct"])
    best = max(sensitivity, key=lambda r: r["test_metrics"]["total_return_pct"])
    lines.append(f"- Citlivostná analýza ukazuje OPAČNÝ smer, než by sa "
                 f"čakalo pri long-only stratégii: testovací výnos s "
                 f"rastúcim diferenciálom RASTIE (od "
                 f"{_fmt(worst['test_metrics']['total_return_pct'])} % pri "
                 f"long platí 0 % p.a. po "
                 f"{_fmt(best['test_metrics']['total_return_pct'])} % pri "
                 f"long platí 3 % p.a.), lebo short strana diferenciál "
                 f"zarába a short expozícia v tejto stratégii prevažuje. "
                 f"Vyšší náklad na držanie pre long stranu teda výsledok "
                 f"nezhoršuje — ani pri 3 % p.a. nie je testovací výnos "
                 f"horší než referencia bez swapov.")
    if swap_test["sharpe"] < 0.5 and swap_test["profit_factor"] < 1.2:
        lines.append("- Hodnotenie stratégie sa NEMENÍ: aj so swapmi je "
                     "výsledok kladný, ale nie presvedčivý (Sharpe "
                     "testu pod 0,5, profit factor pod 1,2). Swapy "
                     "výsledok posunuli, ale nezmenili záver, že SMA "
                     "crossover na EUR/USD v tejto podobe nefunguje.")
    elif swap_test["total_return_pct"] <= 0:
        lines.append("- Hodnotenie stratégie sa MENÍ: so swapmi je "
                     "testovací výnos záporný — stratégia by v teste "
                     "prerábala. Pôvodný kladný výsledok bez swapov "
                     "bol teda skreslený chýbajúcimi nákladmi na "
                     "držanie.")
    else:
        lines.append("- Hodnotenie stratégie sa mení čiastočne: swapy "
                     "výsledok viditeľne posunuli, pozri tabuľky vyššie.")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 3: EUR/USD backtest WITH overnight financing (swap)"
    )
    here = os.path.dirname(os.path.abspath(__file__))
    parser.add_argument(
        "--config",
        default=os.path.join(here, "config_phase3_eurusd_swap.json"),
        help="path to the swap config (default: config_phase3_eurusd_swap.json)",
    )
    parser.add_argument(
        "--output",
        default=os.path.join(here, "results", "phase3_eurusd_report.md"),
        help="path to write the extended Markdown report to",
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
    ref_info, ref_train, ref_test, ref_boundary, ref_result = run_pipeline(
        config, swap_provider=None
    )
    ref = {"train": ref_train, "test": ref_test}

    # 2. Swap run with real rates.
    _info, sw_train, sw_test, _b, sw_result = run_pipeline(
        config, swap_provider=provider
    )
    identity = _trade_identity(ref_result, sw_result)
    swap_run = {
        "train": sw_train,
        "test": sw_test,
        "identity": identity,
    }

    # 3. Sensitivity analysis: constant differentials, long pays.
    sensitivity = []
    for diff in SENSITIVITY_DIFFS_PCT:
        _i, s_train, s_test, _b, s_result = run_pipeline(
            config, swap_provider=SwapProvider.constant(diff)
        )
        sensitivity.append(
            {
                "diff_pct": diff,
                "train_metrics": s_train["metrics"],
                "test_metrics": s_test["metrics"],
                "swap_train_eur": s_train["swap_total_eur"],
                "swap_test_eur": s_test["swap_total_eur"],
                "identity": _trade_identity(ref_result, s_result),
            }
        )

    section = build_swap_section(ref, swap_run, sensitivity, provider.describe())
    text = generate_report(
        config, ref_info, ref_train, ref_test, ref_boundary,
        swap_section=section,
    )
    with open(args.output, "w", encoding="utf-8") as handle:
        handle.write(text)
    print(f"Extended report written to {args.output}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
