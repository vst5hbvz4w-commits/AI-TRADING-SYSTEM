#!/usr/bin/env python3
"""run_phase3_meanreversion.py (Phase 3, strategy 2) — entry point.

Mean-reversion backtest on spot EUR/USD: Bollinger Bands
SMA(20) +/- 2 sigma. Pipeline mirrors the SMA strategy
(run_phase3_eurusd.py):

  1. Load config_phase3_meanreversion.json.
  2. Load the spot EUR/USD daily OHLC history (Stooq). Keep ONLY the
     tradable daily period: rows with date >= config["data_start_date"]
     (1999-01-04; the euro exists since 1999-01-01, older data is a
     synthetic ECU reconstruction). The series is daily all the way
     back to 1950, so the cutoff is a tradability decision, not a
     frequency one (see the audit in the report).
  3. Compute indicators (SMA, ATR, Bollinger Bands, ADX) and
     mean-reversion signals on the DAILY series only. Indicators at
     day t use only data up to day t, so computing them before the
     split introduces no lookahead. Bollinger needs 20 rows of
     warm-up (the first 20 rows have NaN bands and no signals);
     ATR(14) and ADX(14) warm up over the same early rows.
  4. No FX join is needed: the instrument IS EUR/USD and the account
     is in EUR, so the conversion rate is the price itself
     (column ``rate`` = Close).
  5. ONE continuous backtest over the series with boundary_idx =
     the first test row (70 % train / 30 % test by row count). A signal
     from the last train day executes on the first test day and a
     position carries across the boundary; only the evaluation
     (drawdown peak, halt, daily-loss pause) resets there.
  6. Split the continuous run into train/test segments for evaluation
     (trades by exit date; a cross-boundary trade's P&L and cost are
     split at the boundary so test metrics only see the post-boundary
     part; test initial equity == train final equity).
  7. TWO variants are run: the reference WITHOUT swaps and the
     realistic variant WITH overnight financing (real ECB DFR + Fed
     EFFR rates, swap.py). The swap variant is the primary realistic
     result; the no-swap variant is the reference.
  8. Regime diagnostic (ADX(14) at entry date, diagnostic only, NOT
     a filter): trades split into non-trending (ADX < 25) and
     trending (ADX >= 25), with the attributed swap per trade
     (trade P&L, swap, total P&L); if the attribution were not
     exact, the diagnostic would fall back to trade P&L before
     financing (no estimates).
  9. Print the Markdown report to stdout; write it to a file only
     when --output is given.

Usage:
  python3 run_phase3_meanreversion.py [--config config_phase3_meanreversion.json]
      [--output results/phase3_eurusd_meanreversion_report.md]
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
from strategy_meanreversion import (
    add_bollinger,
    adx_diagnostic,
    adx_diagnostic_with_swap,
    compute_adx,
    generate_signals_meanreversion,
)
from swap import SwapProvider, attribute_swap_legs, swap_limitations_md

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


def _metrics_table_mr(metrics: dict, n_rows: int, costs_eur: float,
                      swap_eur: float | None = None) -> str:
    """Metrics table (as in strategy 1) plus an optional swap row."""
    table = _metrics_table(metrics, n_rows, costs_eur)
    if swap_eur is not None:
        table += (f"| Swap celkom (náklady na držanie) | "
                  f"{_fmt(swap_eur)} EUR |\n")
    return table


def _adx_table(rows: list[dict], with_swap: bool = True) -> str:
    """Markdown table for one ADX diagnostic split.

    With swap attribution (``with_swap=True``) the table has one
    column per P&L component: trade P&L, attributed swap and total
    P&L (trades + swap), plus the average total P&L per trade.
    Without it (fallback) the table is the original one: trade P&L
    only, labelled as pre-financing.
    """
    if with_swap:
        lines = [
            "| Režim pri vstupe | Počet obchodov | Win rate (%) | "
            "P&L obchodov (EUR) | Swap (EUR) | Celkové P&L (EUR) | "
            "Priemerné celkové P&L na obchod (EUR) |",
            "|---|---|---|---|---|---|---|",
        ]
        for row in rows:
            lines.append(
                f"| {row['bucket']} | {row['n_trades']} | "
                f"{_fmt(row['win_rate_pct'])} | "
                f"{_fmt(row['trade_pnl_eur'])} | "
                f"{_fmt(row['swap_eur'])} | "
                f"{_fmt(row['total_pnl_eur'])} | "
                f"{_fmt(row['avg_total_pnl_eur'])} |"
            )
        return "\n".join(lines)
    lines = [
        "| Režim pri vstupe | Počet obchodov | Win rate (%) | "
        "P&L obchodov pred financovaním (EUR) | "
        "Priemerné P&L na obchod (EUR) |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['bucket']} | {row['n_trades']} | "
            f"{_fmt(row['win_rate_pct'])} | "
            f"{_fmt(row['total_pnl_eur'])} | "
            f"{_fmt(row['avg_pnl_eur'])} |"
        )
    return "\n".join(lines)


def _assessment_mr(train_metrics: dict, test_metrics: dict,
                   sma_test: dict) -> list[str]:
    """Open assessment of the mean-reversion strategy, from the numbers.

    A positive result alone does NOT mark the strategy successful.
    The verdict weighs the test Sharpe, the profit factor, the trade
    count, the stability between train and test, and the comparison
    with the SMA strategy on the identical test period (2018-2026).
    """
    train_ret = train_metrics["total_return_pct"]
    test_ret = test_metrics["total_return_pct"]
    test_sharpe = test_metrics["sharpe"]
    test_pf = test_metrics["profit_factor"]
    test_dd = test_metrics["max_drawdown_pct"]
    test_trades = test_metrics["n_trades"]
    stability = abs(test_ret - train_ret)

    lines = []
    lines.append("## Hodnotenie")
    lines.append("")
    lines.append("Kladný výsledok sám o sebe stratégiu za úspešnú "
                 "neoznačuje. Posúdenie vychádza zo Sharpe ratio, "
                 "profit factoru, počtu obchodov a stability medzi "
                 "tréningom a testom, a z porovnania so stratégiou "
                 "SMA(20/50) na rovnakom testovacom období "
                 "(2018–2026).")
    lines.append("")
    if test_ret > 0:
        lines.append(f"- Testovací výnos je kladný ({_fmt(test_ret)} %).")
    else:
        lines.append(f"- Testovací výnos je záporný ({_fmt(test_ret)} %) — "
                     f"stratégia v teste prerába.")
    if test_sharpe < 0.3:
        lines.append(f"- Sharpe ratio testu {_fmt(test_sharpe)} je veľmi "
                     f"nízke (pod 0,3): výnos na jednotku rizika je "
                     f"slabý.")
    elif test_sharpe < 0.5:
        lines.append(f"- Sharpe ratio testu {_fmt(test_sharpe)} je nízke "
                     f"(pod 0,5): výnos na jednotku rizika je slabý.")
    elif test_sharpe < 1.0:
        lines.append(f"- Sharpe ratio testu {_fmt(test_sharpe)} je "
                     f"primerané (0,5–1,0).")
    else:
        lines.append(f"- Sharpe ratio testu {_fmt(test_sharpe)} je dobré "
                     f"(nad 1,0).")
    if test_pf < 1.0:
        lines.append(f"- Profit factor testu {_fmt(test_pf)} je pod 1: "
                     f"straty prevyšujú zisky.")
    elif test_pf < 1.2:
        lines.append(f"- Profit factor testu {_fmt(test_pf)} je slabý "
                     f"(1,0–1,2): zisky len tesne prevyšujú straty.")
    elif test_pf < 1.5:
        lines.append(f"- Profit factor testu {_fmt(test_pf)} je "
                     f"primeraný (1,2–1,5).")
    else:
        lines.append(f"- Profit factor testu {_fmt(test_pf)} je dobrý "
                     f"(nad 1,5).")
    if test_trades < 20:
        lines.append(f"- Počet obchodov v teste ({test_trades}) je malý — "
                     f"štatistika je slabá a výsledok môže byť náhoda.")
    else:
        lines.append(f"- Počet obchodov v teste ({test_trades}) je "
                     f"dostatočný na základné posúdenie.")
    if stability <= 3.0:
        lines.append(f"- Výsledky sú stabilné medzi tréningom a testom "
                     f"(rozdiel výnosov {_fmt(stability)} percentuálneho "
                     f"bodu).")
    elif stability <= 8.0:
        lines.append(f"- Výsledky sú mierne rozdielne medzi tréningom a "
                     f"testom (rozdiel výnosov {_fmt(stability)} "
                     f"percentuálneho bodu).")
    else:
        lines.append(f"- Výsledky sú nestabilné medzi tréningom a testom "
                     f"(rozdiel výnosov {_fmt(stability)} percentuálneho "
                     f"bodu) — stratégia sa správa v teste inak než v "
                     f"tréningu.")
    if test_dd > 6.0:
        lines.append(f"- Max drawdown testu {_fmt(test_dd)} % sa blíži k "
                     f"limitu 8 %.")
    else:
        lines.append(f"- Max drawdown testu {_fmt(test_dd)} % je vzdialený "
                     f"od limitu 8 %.")
    sma_sharpe = sma_test["sharpe"]
    sma_pf = sma_test["profit_factor"]
    sma_ret = sma_test["total_return_pct"]
    if test_sharpe > sma_sharpe and test_pf > sma_pf:
        lines.append(f"- Na rovnakom testovacom období je mean reversion "
                     f"lepšia než SMA stratégia (Sharpe "
                     f"{_fmt(test_sharpe)} vs {_fmt(sma_sharpe)}, profit "
                     f"factor {_fmt(test_pf)} vs {_fmt(sma_pf)}, výnos "
                     f"{_fmt(test_ret)} % vs {_fmt(sma_ret)} %).")
    elif test_sharpe < sma_sharpe and test_pf < sma_pf:
        lines.append(f"- Na rovnakom testovacom období je mean reversion "
                     f"horšia než SMA stratégia (Sharpe "
                     f"{_fmt(test_sharpe)} vs {_fmt(sma_sharpe)}, profit "
                     f"factor {_fmt(test_pf)} vs {_fmt(sma_pf)}, výnos "
                     f"{_fmt(test_ret)} % vs {_fmt(sma_ret)} %).")
    else:
        lines.append(f"- Na rovnakom testovacom období je mean reversion "
                     f"porovnateľná so SMA stratégiou (Sharpe "
                     f"{_fmt(test_sharpe)} vs {_fmt(sma_sharpe)}, profit "
                     f"factor {_fmt(test_pf)} vs {_fmt(sma_pf)}, výnos "
                     f"{_fmt(test_ret)} % vs {_fmt(sma_ret)} %).")
    lines.append("")
    if test_ret <= 0 or test_pf < 1.0:
        lines.append("Záver: stratégia v teste nezarába — nie je úspešná. "
                     "Mean reversion (Bollinger) na EUR/USD v tejto "
                     "podobe nefunguje.")
    elif test_sharpe < 0.5 or stability > 5.0:
        lines.append("Záver: výsledok je kladný, ale stratégia nie je "
                     "presvedčivá — výnos na jednotku rizika je nízky "
                     "a/alebo sa výsledky medzi tréningom a testom "
                     "rozchádzajú. Nie je dôvod ju považovať za "
                     "úspešnú.")
    else:
        lines.append("Záver: výsledok je kladný a metriky sú primerané, "
                     "ale ide o jeden backtest na jednej mene — "
                     "úspešnosť sa z jedného behu vyhlásiť nedá. "
                     "Stratégia by potrebovala ďalšie overenie "
                     "(napr. iné obdobie alebo iný menový pár).")
    lines.append("")
    return lines


def generate_report(config: dict, data_info: dict,
                    ref: dict, sw: dict, boundary: dict | None,
                    adx_rows_all: list[dict], adx_rows_test: list[dict],
                    identity: dict, adx_with_swap: bool = True) -> str:
    """Build the Markdown report.

    ``ref`` / ``sw`` are dicts with keys train/test (segment dicts
    with metrics, total_costs_eur and swap_total_eur). ``boundary``
    is the boundary dict from run_backtest (reference run).
    ``adx_rows_all`` / ``adx_rows_test`` are the ADX diagnostic rows
    (whole period / test only, swap variant). ``adx_with_swap``
    selects the table shape: True = rows from
    ``adx_diagnostic_with_swap`` (trade P&L, swap, total P&L),
    False = fallback rows from ``adx_diagnostic`` (trade P&L only,
    labelled as pre-financing). ``identity`` is the
    trade-identity check between the two variants.
    """
    ref_train, ref_test = ref["train"], ref["test"]
    sw_train, sw_test = sw["train"], sw["test"]
    lines = []
    lines.append("# AI-TRADING-SYSTEM — Fáza 3: backtest EUR/USD — "
                 "mean reversion (Bollinger)")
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
    lines.append(f"- Warm-up: prvých {config['bollinger_window']} riadkov "
                 f"dennej série (Bollinger je tam NaN, žiadne signály); "
                 f"prvý platný signál je "
                 f"{data_info['warmup_first_bollinger']}.")
    lines.append(f"- Tréningová časť: {ref_train['start']} až "
                 f"{ref_train['end']} ({ref_train['n_rows']} dní)")
    lines.append(f"- Testovacia časť: {ref_test['start']} až "
                 f"{ref_test['end']} ({ref_test['n_rows']} dní)")
    lines.append(f"- Rozdelenie: chronologické, "
                 f"{int(config['train_frac'] * 100)} % tréning / "
                 f"{100 - int(config['train_frac'] * 100)} % test")
    lines.append("")
    lines.append("## Hranica train/test — definícia počiatočného stavu testu")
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
    lines.append("## Stratégia")
    lines.append("")
    lines.append(f"- Typ: mean reversion, Bollingerove pásma "
                 f"SMA({config['bollinger_window']}) ± "
                 f"{config['bollinger_std']}σ")
    lines.append(f"- Vstup long: denné zatvorenie POD dolným pásmom; "
                 f"vstup short: zatvorenie NAD horným pásmom.")
    lines.append(f"- Výstup na strednom pásme (SMA({config['bollinger_window']})): "
                 f"long pri zatvorení >= stredné pásmo, short pri "
                 f"zatvorení <= stredné pásmo.")
    lines.append(f"- ATR({config['atr_window']}), stop-loss "
                 f"{config['stop_atr_mult']}× ATR od vstupu — poistka "
                 f"proti trendu, keď sa cena k priemeru nevracia.")
    lines.append(f"- Riziko na obchod: {config['risk_per_trade_pct']} % kapitálu")
    lines.append("- Signál sa vyhodnotí až po uzavretí dennej sviečky; "
                 "vykonanie najskôr na otvorení nasledujúceho dňa.")
    lines.append("- ATR a stop-loss len z údajov dostupných v čase signálu.")
    lines.append("- Pri cenovom gape cez stop-loss aj cez stredné pásmo "
                 "sa simuluje reálna horšia vykonávacia cena (open "
                 "dňa), nie ideálna cena stopu / pásma.")
    lines.append("- Signál v opačnom smere než otvorená pozícia ju uzavrie "
                 "a na tom istom opene otvorí pozíciu v opačnom smere "
                 "(reversal). Signál v rovnakom smere ako otvorená "
                 "pozícia sa ignoruje (jedna pozícia naraz).")
    lines.append("- Veľkosť pozície: kapitál a riziko v EUR, EUR/USD v USD, "
                 "prepočet kurzom EUR/USD v deň signálu — čo je samotná "
                 "cena. Plánovaná strata pri normálnom zásahu "
                 "stop-lossu sa rovná riziku (vrátane spreadu, sklzu aj "
                 "komisie); gap cez stop môže stratu prekročiť. "
                 "Cost-aware vzorec ako vo fáze 2 a v stratégii 1: "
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
    for label, part in (("Tréning", ref_train), ("Test", ref_test)):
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
    lines.append("## Výsledky — tréningová časť (referencia bez swapov)")
    lines.append("")
    train_metrics = dict(ref_train["metrics"])
    train_metrics["initial_equity_eur"] = ref_train["initial_equity_eur"]
    lines.append(_metrics_table_mr(train_metrics, ref_train["n_rows"],
                                    ref_train["total_costs_eur"],
                                    ref_train["swap_total_eur"]))
    lines.append("")
    lines.append("## Výsledky — testovacia časť (referencia bez swapov, "
                 "nezávislý test)")
    lines.append("")
    lines.append("Počas vyhodnocovania testovacej časti sa stratégia ani jej")
    lines.append("parametre neupravovali. Parametre sú identické s tréningom.")
    lines.append("")
    test_metrics = dict(ref_test["metrics"])
    test_metrics["initial_equity_eur"] = ref_test["initial_equity_eur"]
    lines.append(_metrics_table_mr(test_metrics, ref_test["n_rows"],
                                    ref_test["total_costs_eur"],
                                    ref_test["swap_total_eur"]))
    lines.append("")
    lines.append("Poznámka k Sharpe ratio (platí pre obe časti): výnosy sú "
                 "výnosy na jeden obchodný deň, r_i = equity[i] / "
                 "equity[i-1] − 1, a Sharpe = (mean(r) − rf/252) / std(r) "
                 "× √252, kde 252 je štandardný počet obchodných dní v "
                 "roku. Žiadny forward-fill na kalendárne dni a žiadne "
                 "umelo vytvorené denné výnosy: séria je konzistentne "
                 "denná, takže každé pozorovanie je jeden skutočný "
                 "obchodný deň. Namerané pozorovania/rok (v tabuľke) sú "
                 "kontrola súladu s 252.")
    lines.append("")
    lines.append("## Variant so swapmi (reálne sadzby) — primárny realistický "
                 "variant")
    lines.append("")
    lines.append("Náklady na držanie pozície cez noc (swap) sa modelujú "
                 "rovnako ako v stratégii 1: swap = smer × veľkosť (EUR) "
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
    lines.append("### Tréningová časť (so swapmi)")
    lines.append("")
    sw_train_metrics = dict(sw_train["metrics"])
    sw_train_metrics["initial_equity_eur"] = sw_train["initial_equity_eur"]
    lines.append(_metrics_table_mr(sw_train_metrics, sw_train["n_rows"],
                                    sw_train["total_costs_eur"],
                                    sw_train["swap_total_eur"]))
    lines.append("")
    lines.append("### Testovacia časť (so swapmi)")
    lines.append("")
    sw_test_metrics = dict(sw_test["metrics"])
    sw_test_metrics["initial_equity_eur"] = sw_test["initial_equity_eur"]
    lines.append(_metrics_table_mr(sw_test_metrics, sw_test["n_rows"],
                                    sw_test["total_costs_eur"],
                                    sw_test["swap_total_eur"]))
    lines.append("")
    lines.append(f"- Celkové náklady na swap: tréning "
                 f"{_fmt(sw_train['swap_total_eur'])} EUR, test "
                 f"{_fmt(sw_test['swap_total_eur'])} EUR, spolu "
                 f"{_fmt(sw_train['swap_total_eur'] + sw_test['swap_total_eur'])} "
                 f"EUR. (Kladné číslo znamená, že stratégia na swapoch "
                 f"celkovo ZAROBILA; záporné, že na ne DOPLATILA.)")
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
    lines.append("## Porovnanie: mean reversion vs SMA stratégia vs XAU/USD")
    lines.append("")
    lines.append("Mean reversion aj SMA stratégia bežia na rovnakých dátach "
                 "EUR/USD 1999–2026 s rovnakou hranicou 2018-07-24, takže "
                 "ich testovacie obdobia sú IDENTICKÉ (2018–2026) a "
                 "porovnanie je head-to-head na rovnakých dátumoch. "
                 "XAU/USD (fáza 2, commit e5ce03fa) má test 2010–2026, "
                 "takže porovnanie s ním je orientačné.")
    lines.append("")
    for segment, mr_ref, mr_sw, sma_ref, sma_sw, xau in (
        ("Tréning", ref_train["metrics"], sw_train["metrics"],
         SMA_RESULTS["no_swap"]["train"], SMA_RESULTS["swap"]["train"],
         XAU_RESULTS["train"]),
        ("Test", ref_test["metrics"], sw_test["metrics"],
         SMA_RESULTS["no_swap"]["test"], SMA_RESULTS["swap"]["test"],
         XAU_RESULTS["test"]),
    ):
        lines.append(f"### {segment}")
        lines.append("")
        lines.append("| Metrika | MR bez swapov | MR so swapmi | "
                     "SMA bez swapov | SMA so swapmi | XAU/USD |")
        lines.append("|---|---|---|---|---|---|")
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
                f"| {label} | {_fmt(mr_ref[key])} | {_fmt(mr_sw[key])} | "
                f"{_fmt(sma_ref[key])} | {_fmt(sma_sw[key])} | "
                f"{_fmt(xau[key])} |"
            )
        mr_costs = (ref_train if segment == "Tréning" else ref_test)["total_costs_eur"]
        mr_sw_costs = (sw_train if segment == "Tréning" else sw_test)["total_costs_eur"]
        mr_swap = (sw_train if segment == "Tréning" else sw_test)["swap_total_eur"]
        lines.append(
            f"| Obchodné náklady (EUR) | {_fmt(mr_costs)} | "
            f"{_fmt(mr_sw_costs)} | {_fmt(sma_ref['total_costs_eur'])} | "
            f"{_fmt(sma_sw['total_costs_eur'])} | n/a |"
        )
        lines.append(
            f"| Swap celkom (EUR) | 0,00 | {_fmt(mr_swap)} | 0,00 | "
            f"{_fmt(sma_sw['swap_total_eur'])} | n/a |"
        )
        lines.append("")
    lines.append("## Diagnostika režimu trhu (ADX(14) pri vstupe)")
    lines.append("")
    lines.append("Diagnostika, NIE filter — stratégia ako testovaná ŽIADNY "
                 "filter nemá. Obchody sú rozdelené podľa ADX(14) v deň "
                 "vstupu: ADX < 25 = netrendový (bočný) trh, ADX >= 25 = "
                 "trendový trh. ADX je Wilderovo vyhladenie (ewm, "
                 "alpha = 1/14, adjust=False) z TR a smerových pohybov "
                 "(pozri strategy_meanreversion.compute_adx). Ak by "
                 "stratégia zlyhávala práve v trendoch, ukáže sa to tu.")
    if adx_with_swap:
        lines.append("P&L obchodov je súčet P&L uzavretých obchodov bez "
                     "financovania. Stĺpec Swap je swap atribuovaný "
                     "jednotlivým obchodom: swapová noha datovaná dňom t "
                     "patrí obchodu, ktorý bol otvorený po zatvorení dňa "
                     "t (vstup ≤ t < výstup). Celkové P&L = P&L obchodov "
                     "+ swap. Súčet swapov po režimoch sa rovná celkovému "
                     "swapu a súčet celkových P&L po režimoch sa rovná "
                     "celkovému P&L.")
        lines.append("")
        lines.append("### Celé obdobie (so swapmi)")
        lines.append("")
        lines.append(_adx_table(adx_rows_all, with_swap=True))
        lines.append("")
        lines.append("### Test (so swapmi)")
        lines.append("")
        lines.append(_adx_table(adx_rows_test, with_swap=True))
    else:
        lines.append("Swap sa podľa režimu nerozdeľuje: atribúcia "
                     "swapových nôh k jednotlivým obchodom nebola "
                     "jednoznačná, takže sa žiadny odhad nepoužil. P&L v "
                     "tabuľkách je preto P&L obchodov pred financovaním "
                     "(bez swapových nákladov); celkové náklady na swap "
                     "sú uvedené v sekcii Variant so swapmi.")
        lines.append("")
        lines.append("### Celé obdobie (P&L obchodov pred financovaním)")
        lines.append("")
        lines.append(_adx_table(adx_rows_all, with_swap=False))
        lines.append("")
        lines.append("### Test (P&L obchodov pred financovaním)")
        lines.append("")
        lines.append(_adx_table(adx_rows_test, with_swap=False))
    lines.append("")
    lines.extend(_assessment_mr(sw_train["metrics"], sw_test["metrics"],
                                 SMA_RESULTS["swap"]["test"]))
    lines.append("## Obchody")
    lines.append("")
    for label, part in (("Tréning", ref_train), ("Test", ref_test)):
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
    """Run the whole mean-reversion pipeline (load, indicators, backtest, split).

    ``swap_provider`` (a ``swap.SwapProvider`` or None) is passed to
    the engine; None means the reference run without overnight
    financing. Returns ``(data_info, train, test, boundary, result,
    adx)`` where train/test are the segment dicts with metrics,
    total_costs_eur and swap_total_eur attached, and ``adx`` is the
    ADX(14) series on the filtered daily frame (for the regime
    diagnostic).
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
    prices_full = add_bollinger(
        prices_full,
        window=int(config["bollinger_window"]),
        num_std=float(config["bollinger_std"]),
    )
    prices_full = generate_signals_meanreversion(prices_full)
    first_bb = prices_full["bb_mid"].first_valid_index()
    adx = compute_adx(prices_full, window=int(config["adx_window"]))

    # 2. No FX join: the conversion rate is the price itself.
    data = prices_full.copy()
    data["rate"] = data["Close"]
    n_records = len(data)
    print(
        f"Loaded {n_total} EUR/USD rows "
        f"({prices_all.index.min().date()} to "
        f"{prices_all.index.max().date()}), kept {len(prices_full)} rows "
        f"from {config['data_start_date']} (dropped {n_dropped_cutoff} "
        f"pre-euro rows), first Bollinger {str(first_bb.date())}",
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

    data_info = {
        "start": str(data.index.min().date()),
        "end": str(data.index.max().date()),
        "n_records": n_records,
        "data_start_date": str(config["data_start_date"]),
        "total_rows": int(n_total),
        "rows_before_cutoff": int(n_dropped_cutoff),
        "warmup_first_bollinger": (
            str(first_bb.date()) if first_bb is not None else "n/a"
        ),
        "full_start": str(prices_all.index.min().date()),
        "full_end": str(prices_all.index.max().date()),
    }
    return data_info, train, test, result["boundary"], result, adx


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 3: EUR/USD mean reversion (Bollinger) backtest"
    )
    here = os.path.dirname(os.path.abspath(__file__))
    parser.add_argument(
        "--config",
        default=os.path.join(here, "config_phase3_meanreversion.json"),
        help="path to config_phase3_meanreversion.json",
    )
    parser.add_argument(
        "--output",
        default=os.path.join(here, "results",
                             "phase3_eurusd_meanreversion_report.md"),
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
    ref_info, ref_train, ref_test, ref_boundary, ref_result, adx = run_pipeline(
        config, swap_provider=None
    )
    ref = {"train": ref_train, "test": ref_test}

    # 2. Swap run with real rates.
    _info, sw_train, sw_test, _b, sw_result, _adx = run_pipeline(
        config, swap_provider=provider
    )
    identity = _trade_identity(ref_result, sw_result)
    sw = {"train": sw_train, "test": sw_test}

    # 3. Regime diagnostic (swap variant, original entry dates).
    # Swap legs are attributed to trades by the half-open rule
    # entry_date <= leg date < exit_date (see swap.attribute_swap_legs).
    # If any leg cannot be attributed exactly, fall back to the
    # pre-financing diagnostic (no estimates are used).
    boundary_date = ref_result["boundary"]["date"]
    threshold = float(config["adx_trend_threshold"])
    sw_per_trade, unattributed_all = attribute_swap_legs(
        sw_result["trades"], sw_result["swap_legs"]
    )
    test_trades = sw_result["trades"][
        sw_result["trades"]["exit_date"] >= boundary_date
    ]
    test_legs = [
        leg for leg in sw_result["swap_legs"] if leg["date"] >= boundary_date
    ]
    sw_per_trade_test, unattributed_test = attribute_swap_legs(
        test_trades, test_legs
    )
    if not unattributed_all and not unattributed_test:
        adx_rows_all = adx_diagnostic_with_swap(
            sw_result["trades"], adx, sw_per_trade, threshold
        )
        adx_rows_test = adx_diagnostic_with_swap(
            test_trades, adx, sw_per_trade_test, threshold
        )
        adx_with_swap = True
    else:
        print(
            "WARNING: swap attribution has unattributed legs "
            f"(whole: {len(unattributed_all)}, "
            f"test: {len(unattributed_test)}); falling back to the "
            "pre-financing ADX diagnostic.",
            file=sys.stderr,
        )
        adx_rows_all = adx_diagnostic(sw_result["trades"], adx, threshold)
        adx_rows_test = adx_diagnostic(test_trades, adx, threshold)
        adx_with_swap = False

    text = generate_report(
        config, ref_info, ref, sw, ref_boundary,
        adx_rows_all, adx_rows_test, identity,
        adx_with_swap=adx_with_swap,
    )
    if args.output:
        write_report(args.output, text)
        print(f"Report written to {args.output}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
