#!/usr/bin/env python3
"""run_phase3_eurusd.py (Phase 3) — entry point.

Pipeline (mirrors Phase 2, run_phase2.py):
  1. Load config_phase3_eurusd.json (all Phase 3 parameters).
  2. Load the spot EUR/USD daily OHLC history (Stooq). Keep ONLY the
     tradable daily period: rows with date >= config["data_start_date"]
     (1999-01-04; see the frequency audit in the report). Older data
     (1950-1998) is a synthetic reconstruction from before the euro
     existed (ECU), not a tradable instrument — it is NOT used, not
     even for indicator warm-up. The series is daily all the way back
     to 1950 (median gap 1 day, max gap 6 days), so the cutoff is a
     tradability decision, not a frequency one.
  3. Compute indicators (SMA, ATR) and long/short signals on the
     DAILY series only. (Indicators at day t use only data up to day
     t, so computing them before the split introduces no lookahead.
     SMA(20)/SMA(50)/ATR(14) are 20/50/14 trading-day observations of
     the daily series; the first 50 rows are warm-up, SMA(50) is NaN
     there and produces no signals.)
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
  7. Print the Markdown report to stdout; write it to a file only when
     --output is given (by default nothing is written).

Usage:
  python3 run_phase3_eurusd.py [--config config_phase3_eurusd.json] [--output report.md]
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
from strategy_eurusd import generate_signals_eurusd

REQUIRED_CONFIG_KEYS = [
    "symbol",
    "instrument",
    "source",
    "prices_file",
    "initial_capital_eur",
    "risk_per_trade_pct",
    "sma_fast",
    "sma_slow",
    "atr_window",
    "stop_atr_mult",
    "spread_usd",
    "slippage_usd",
    "commission_usd",
    "min_position_eur",
    "position_step_eur",
    "train_frac",
    "risk_free_rate",
    "max_drawdown_pct",
    "daily_loss_limit_pct",
    "data_start_date",
]

# Phase 2 results (commit e5ce03fa, XAU/USD, series from 1970-01-01).
# Used only for the comparison table in the report.
XAU_RESULTS = {
    "train": {
        "period": "1970-01-05 – 2010-02-01",
        "final_equity_eur": 5534.39,
        "total_return_pct": 10.69,
        "cagr_pct": 0.25,
        "sharpe": 0.17,
        "max_drawdown_pct": 6.93,
        "profit_factor": 1.46,
        "win_rate_pct": 20.18,
        "n_trades": 114,
    },
    "test": {
        "period": "2010-02-02 – 2026-12-23",
        "final_equity_eur": 6097.18,
        "total_return_pct": 10.17,
        "cagr_pct": 0.58,
        "sharpe": 0.34,
        "max_drawdown_pct": 4.63,
        "profit_factor": 2.35,
        "win_rate_pct": 25.00,
        "n_trades": 44,
    },
}


def filter_from_date(df: pd.DataFrame, start_date: str) -> pd.DataFrame:
    """Keep only rows with date >= ``start_date`` (the tradable-era cutoff).

    Used to drop the pre-euro synthetic history BEFORE any indicator is
    computed, so SMA/ATR see only trading days of the tradable pair.
    """
    return df[df.index >= pd.Timestamp(str(start_date))].copy()


def resolve(path: str, base: str) -> str:
    """Resolve ``path`` relative to ``base`` unless it is absolute."""
    return path if os.path.isabs(path) else os.path.join(base, path)


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        config = json.load(handle)
    missing = [k for k in REQUIRED_CONFIG_KEYS if k not in config]
    if missing:
        raise ValueError(f"config {path}: missing keys: {missing}")
    return config


def _fmt(value, digits: int = 2) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and value in (float("inf"), float("-inf")):
        return "∞" if value > 0 else "-∞"
    return f"{value:.{digits}f}"


def _metrics_table(metrics: dict, n_rows: int, costs_eur: float) -> str:
    cagr = _fmt(metrics["cagr_pct"])
    return (
        "| Metrika | Hodnota |\n"
        "|---|---|\n"
        f"| Počiatočný kapitál | {_fmt(metrics['initial_equity_eur'])} EUR |\n"
        f"| Konečné equity | {_fmt(metrics['final_equity_eur'])} EUR |\n"
        f"| Celkový výnos | {_fmt(metrics['total_return_pct'])} % |\n"
        f"| CAGR (kalendárne roky) | {cagr} % |\n"
        f"| Obdobie | {_fmt(metrics['years'])} rokov |\n"
        f"| Počet výnosov (obchodné dni) | {metrics['n_returns']} |\n"
        f"| Pozorovaní/rok (namerané) | {_fmt(metrics['obs_per_year'])} |\n"
        f"| Počet obchodov | {metrics['n_trades']} |\n"
        f"| Win rate | {_fmt(metrics['win_rate_pct'])} % |\n"
        f"| Profit factor | {_fmt(metrics['profit_factor'])} |\n"
        f"| Max drawdown | {_fmt(metrics['max_drawdown_pct'])} % |\n"
        f"| Sharpe (rf=0) | {_fmt(metrics['sharpe'])} |\n"
        f"| Priemerný zisk | {_fmt(metrics['avg_win_eur'])} EUR |\n"
        f"| Priemerná strata | {_fmt(metrics['avg_loss_eur'])} EUR |\n"
        f"| Priemerná dĺžka držania | {_fmt(metrics['avg_holding_days'], 1)} dní |\n"
        f"| Celkové náklady (spread + sklz + komisia) | {_fmt(costs_eur)} EUR |\n"
        f"| Počet dní (riadkov) | {n_rows} |\n"
    )


def _events_lines(events: list[dict]) -> list[str]:
    lines = []
    for event in events:
        date = str(event["date"])[:10]
        if event["kind"] == "max_drawdown":
            lines.append(
                f"- {date}: prekročenie max drawdownu "
                f"({_fmt(event['dd_pct'])} %, equity "
                f"{_fmt(event['equity'])} EUR, peak "
                f"{_fmt(event['peak'])} EUR) — obchodovanie zastavené "
                f"do konca úseku"
            )
        else:
            lines.append(
                f"- {date}: prekročenie denného limitu straty "
                f"({_fmt(event['change_pct'])} %, equity "
                f"{_fmt(event['equity'])} EUR) — pauza: na nasledujúci "
                f"deň žiadne nové vstupy"
            )
    return lines


def _assessment(train_metrics: dict, test_metrics: dict) -> list[str]:
    """Open assessment of the strategy, derived from the numbers.

    A positive result alone does NOT mark the strategy successful.
    The verdict weighs the test Sharpe, the profit factor, the trade
    count and the stability between train and test.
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
                 "tréningom a testom.")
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
    lines.append("")
    if test_ret <= 0 or test_pf < 1.0:
        lines.append("Záver: stratégia v teste nezarába — nie je úspešná. "
                     "SMA crossover na EUR/USD v tejto podobe nefunguje.")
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


def generate_report(config: dict, data_info: dict, train: dict, test: dict,
                    boundary: dict | None, swap_section: str | None = None) -> str:
    """Build the Markdown report.

    ``train`` / ``test`` are segment dicts from backtest_eurusd.split_segments
    (keys: metrics, trades, start, end, n_rows, initial_equity_eur,
    limit_events, halted, halt_date, cross_boundary_trades,
    cross_boundary_detail, total_costs_eur).
    ``boundary`` is the boundary dict from run_backtest.
    ``swap_section`` (optional Markdown) is inserted after the
    assessment and before the trades section; it is used by the swap
    variant runner (run_phase3_eurusd_swap.py). With None the report
    is the reference report without swaps.
    """
    lines = []
    lines.append("# AI-TRADING-SYSTEM — Fáza 3: backtest EUR/USD")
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
    lines.append(f"- Warm-up: prvých 50 riadkov dennej série (SMA(50) je "
                 f"tam NaN, žiadne signály); prvá platná SMA(50) je "
                 f"{data_info['warmup_first_sma50']}.")
    lines.append(f"- Tréningová časť: {train['start']} až {train['end']} "
                 f"({train['n_rows']} dní)")
    lines.append(f"- Testovacia časť: {test['start']} až {test['end']} "
                 f"({test['n_rows']} dní)")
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
                     f"{_fmt(train['metrics']['final_equity_eur'])} EUR "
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
    lines.append(f"- Typ: long/short SMA crossover "
                 f"SMA({config['sma_fast']}) / SMA({config['sma_slow']})")
    lines.append(f"- ATR({config['atr_window']}), stop-loss "
                 f"{config['stop_atr_mult']}× ATR")
    lines.append(f"- Riziko na obchod: {config['risk_per_trade_pct']} % kapitálu")
    lines.append("- Signál sa vyhodnotí až po uzavretí dennej sviečky; "
                 "vykonanie najskôr na otvorení nasledujúceho dňa.")
    lines.append("- ATR a stop-loss len z údajov dostupných v čase signálu.")
    lines.append("- Pri cenovom gape cez stop-loss sa simuluje reálna horšia")
    lines.append("  vykonávacia cena (open dňa), nie ideálna cena stopu.")
    lines.append("- Signál v opačnom smere než otvorená pozícia ju uzavrie "
                 "a na tom istom opene otvorí pozíciu v opačnom smere "
                 "(reversal).")
    lines.append("- Veľkosť pozície: kapitál a riziko v EUR, EUR/USD v USD, "
                 "prepočet kurzom EUR/USD v deň signálu — čo je samotná "
                 "cena. Plánovaná strata pri normálnom zásahu "
                 "stop-lossu sa rovná riziku (vrátane spreadu, sklzu aj "
                 "komisie); gap cez stop môže stratu prekročiť. "
                 "Cost-aware vzorec ako vo fáze 2: veľkosť = (riziko v "
                 "USD − 2× komisia) / (|vstup − stop| + spread/2 + "
                 "sklz), zaokrúhlené nadol na krok "
                 f"{config['position_step_eur']} EUR, minimum "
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
    for label, part in (("Tréning", train), ("Test", test)):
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
    lines.append("## Výsledky — tréningová časť")
    lines.append("")
    train_metrics = dict(train["metrics"])
    train_metrics["initial_equity_eur"] = train["initial_equity_eur"]
    lines.append(_metrics_table(train_metrics, train["n_rows"],
                                train["total_costs_eur"]))
    lines.append("")
    lines.append("## Výsledky — testovacia časť (nezávislý test)")
    lines.append("")
    lines.append("Počas vyhodnocovania testovacej časti sa stratégia ani jej")
    lines.append("parametre neupravovali. Parametre sú identické s tréningom.")
    lines.append("")
    test_metrics = dict(test["metrics"])
    test_metrics["initial_equity_eur"] = test["initial_equity_eur"]
    lines.append(_metrics_table(test_metrics, test["n_rows"],
                                test["total_costs_eur"]))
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
    lines.append("## Porovnanie so stratégiou XAU/USD (fáza 2, commit e5ce03fa)")
    lines.append("")
    lines.append("XAU/USD: long-only SMA(20)/SMA(50), rovnaké rizikové "
                 "pravidlá a limity, séria od 1970-01-01. EUR/USD: "
                 "long/short SMA(20)/SMA(50), rovnaké rizikové pravidlá "
                 "a limity, séria od 1999-01-04.")
    lines.append("")
    lines.append("POZNÁMKA: testovacie obdobia sa neprekrývajú celé "
                 f"(XAU test {XAU_RESULTS['test']['period']} vs EUR test "
                 f"{test['start']} – {test['end']}), takže porovnanie je "
                 f"orientačné, nie head-to-head na rovnakých dátumoch.")
    lines.append("")
    lines.append("| Metrika | XAU tréning | EUR tréning | XAU test | EUR test |")
    lines.append("|---|---|---|---|---|")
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
            f"| {label} | {_fmt(XAU_RESULTS['train'][key])} | "
            f"{_fmt(train['metrics'][key])} | "
            f"{_fmt(XAU_RESULTS['test'][key])} | "
            f"{_fmt(test['metrics'][key])} |"
        )
    lines.append("")
    lines.append(f"| Celkové náklady (EUR) | n/a | "
                 f"{_fmt(train['total_costs_eur'])} | n/a | "
                 f"{_fmt(test['total_costs_eur'])} |")
    lines.append("")
    lines.extend(_assessment(train["metrics"], test["metrics"]))
    if swap_section:
        lines.append(swap_section)
        lines.append("")
    lines.append("## Obchody")
    lines.append("")
    for label, part in (("Tréning", train), ("Test", test)):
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
    cross = test.get("cross_boundary_detail") or []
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


def swap_totals_by_segment(result: dict, boundary_date) -> tuple[float, float]:
    """Total overnight financing (EUR) split into train / test by charge date.

    A swap leg charged at the close of date d belongs to the segment
    containing d (train dates are < boundary_date). The leg charged
    at the close of the last train day is therefore train: the
    boundary equity (the test's starting equity) already contains it,
    exactly like the unrealized P&L of a cross-boundary position.
    """
    legs = result.get("swap_legs") or []
    train_total = sum(
        float(leg["swap_eur"]) for leg in legs if leg["date"] < boundary_date
    )
    test_total = sum(
        float(leg["swap_eur"]) for leg in legs if leg["date"] >= boundary_date
    )
    return train_total, test_total


def run_pipeline(config: dict, swap_provider=None):
    """Run the whole EUR/USD pipeline (load, indicators, backtest, split).

    ``swap_provider`` (a ``swap.SwapProvider`` or None) is passed to
    the engine; None means the reference run without overnight
    financing. Returns ``(data_info, train, test, boundary, result)``
    where train/test are the segment dicts with metrics and
    total_costs_eur attached, plus ``swap_train_eur`` /
    ``swap_test_eur`` (total overnight financing per segment, 0.0
    without a provider).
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
    prices_full = generate_signals_eurusd(
        prices_full, fast_col="sma_fast", slow_col="sma_slow"
    )
    first_sma50 = prices_full["sma_slow"].first_valid_index()

    # 2. No FX join: the conversion rate is the price itself.
    data = prices_full.copy()
    data["rate"] = data["Close"]
    n_records = len(data)
    print(
        f"Loaded {n_total} EUR/USD rows "
        f"({prices_all.index.min().date()} to "
        f"{prices_all.index.max().date()}), kept {len(prices_full)} rows "
        f"from {config['data_start_date']} (dropped {n_dropped_cutoff} "
        f"pre-euro rows)",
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
        "warmup_first_sma50": (
            str(first_sma50.date()) if first_sma50 is not None else "n/a"
        ),
        "full_start": str(prices_all.index.min().date()),
        "full_end": str(prices_all.index.max().date()),
    }
    return data_info, train, test, result["boundary"], result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Phase 3: EUR/USD backtest")
    here = os.path.dirname(os.path.abspath(__file__))
    parser.add_argument(
        "--config",
        default=os.path.join(here, "config_phase3_eurusd.json"),
        help="path to config_phase3_eurusd.json",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="optional path to write the Markdown report to",
    )
    args = parser.parse_args(argv)

    config = load_config(args.config)
    data_info, train, test, boundary, _result = run_pipeline(config)

    text = generate_report(config, data_info, train, test, boundary)
    if args.output:
        write_report(args.output, text)
        print(f"Report written to {args.output}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
