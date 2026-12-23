#!/usr/bin/env python3
"""report.py (Phase 2).

Generate the Phase 2 backtest report as Markdown. The report states the
data origin and range, the number of records, the strategy parameters, the
train/test boundary definition, the safety-limit evaluation, and the
results separately for the training and the test part. Trading costs are
labelled as PREDPOKLADY (assumptions), not measured values.
"""

from __future__ import annotations

import os

# Results of the previous run (commit 6a375cdd, series from 1950-12-29,
# indicators from full history incl. quarterly data, calendar-ffill
# Sharpe). Used only for the comparison table in the report.
PREVIOUS_RESULTS = {
    "train": {
        "final_equity_eur": 5481.40,
        "total_return_pct": 9.63,
        "cagr_pct": 0.16,
        "sharpe": 0.13,
        "max_drawdown_pct": 6.92,
        "profit_factor": 1.40,
        "win_rate_pct": 19.66,
        "n_trades": 117,
    },
    "test": {
        "final_equity_eur": 6033.13,
        "total_return_pct": 10.07,
        "cagr_pct": 0.56,
        "sharpe": 0.34,
        "max_drawdown_pct": 4.62,
        "profit_factor": 2.34,
        "win_rate_pct": 25.00,
        "n_trades": 44,
    },
}


def _fmt(value, digits: int = 2) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and value in (float("inf"), float("-inf")):
        return "∞" if value > 0 else "-∞"
    return f"{value:.{digits}f}"


def _metrics_table(metrics: dict, n_rows: int) -> str:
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


def generate_report(config: dict, data_info: dict, train: dict, test: dict,
                    boundary: dict | None) -> str:
    """Build the Markdown report.

    ``train`` / ``test`` are segment dicts from backtest.split_segments
    (keys: metrics, trades, start, end, n_rows, initial_equity_eur,
    limit_events, halted, halt_date, cross_boundary_trades).
    ``boundary`` is the boundary dict from run_backtest.
    """
    lines = []
    lines.append("# AI-TRADING-SYSTEM — Fáza 2: backtest zlata (XAU/USD)")
    lines.append("")
    lines.append("Backtest je simulácia na historických dátach. Žiadne živé")
    lines.append("obchodovanie, žiadny broker, žiadne platené služby.")
    lines.append("")
    lines.append("## Dáta")
    lines.append("")
    lines.append(f"- Nástroj: {config['symbol']} ({config['instrument']})")
    lines.append(f"- Zdroj: {config['source']} (zadarmo, bez API kľúča)")
    lines.append(f"- Dôveryhodné denné obdobie: od "
                 f"{data_info['data_start_date']} (prvý denný riadok "
                 f"{data_info['start']})")
    lines.append(f"- Celá história v súbore XAU/USD: "
                 f"{data_info['full_xau_start']} až "
                 f"{data_info['full_xau_end']} "
                 f"({data_info['xau_rows_total']} záznamov); pred "
                 f"cutoffom vynechaných "
                 f"{data_info['xau_rows_before_cutoff']} riadkov.")
    lines.append(f"- EUR/USD: {data_info['fx_start']} až "
                 f"{data_info['fx_end']} ({data_info['fx_rows']} záznamov)")
    lines.append(f"- Rozsah dát po FX joine: {data_info['start']} až "
                 f"{data_info['end']}")
    lines.append(f"- Počet záznamov (dni) po FX joine: "
                 f"{data_info['n_records']}")
    lines.append("- FX join: backward as-of — každý XAU dátum dostane "
                 "posledný dostupný PREDCHÁDZAJÚCI kurz EUR/USD (nikdy "
                 "budúci). Indikátory SMA a ATR aj signály sa počítajú "
                 "LEN z dennej série od cutoffu, ešte pred joinom.")
    lines.append(f"- Maximálny povolený vek použitého FX kurzu: "
                 f"{data_info['max_fx_age_days']} kalendárnych dní; "
                 f"maximálny skutočne použitý vek: "
                 f"{data_info['max_fx_age_days_used']} dní.")
    lines.append(f"- XAU dátumy bez použiteľného FX kurzu (vynechané): "
                 f"{data_info['dropped_no_fx']} pred prvým FX dátumom, "
                 f"{data_info['dropped_stale_fx']} pre zastaraný kurz.")
    lines.append("")
    lines.append("### Audit frekvencie dát XAU/USD (Stooq)")
    lines.append("")
    lines.append("Frekvencia bola zmeraná po rokoch a dekádach z medzier "
                 "medzi dátumami v súbore:")
    lines.append("")
    lines.append("| Obdobie | Riadkov | Medián medzery | Max medzera | "
                 "Frekvencia |")
    lines.append("|---|---|---|---|---|")
    lines.append("| 1793–1967 | 700 | 91–92 dní | 94 dní | kvartálne |")
    lines.append("| 1968 | 12 | 31 dní | 33 dní | mesačné |")
    lines.append("| 1969 | 152 | 1 deň | 31 dní | prechodné |")
    lines.append("| 1970–2026 | 14 540 | 1 deň | 6 dní | denné |")
    lines.append("")
    lines.append("- 1793–1967: 4 riadky ročne, kvartálne (cena zlata bola "
                 "vtedy fixná, 19,39–35 USD/oz).")
    lines.append("- 1968: 12 riadkov, mesačné (konce mesiacov).")
    lines.append("- 1969: prechodné — január až máj ešte mesačné (medzery "
                 "28–31 dní), od júna 1969 denné, ale celý rok má len "
                 "152 riadkov namiesto očakávaných ~250, takže nie je "
                 "úplný.")
    lines.append("- 1970–2026: pravidelné denné údaje, 247–260 riadkov "
                 "ročne, medián medzery 1 deň, ŽIADNA medzera dlhšia než "
                 "6 dní. Rozdelenie medzier: 1 deň 11 479×, 2 dni 87×, "
                 "3 dni 2 756× (víkendy), 4 dni 201×, 5 dní 16×, 6 dní "
                 "1×.")
    lines.append("- Nezvyčajné medzery: v dennom období žiadna medzera "
                 "> 6 dní; jediná 6-dňová medzera je 29. 12. 2003 "
                 "(Vianoce/Nový rok), 5-dňové medzery (16×) sú sviatky. "
                 "Známa 94-dňová medzera patrí do kvartálneho obdobia "
                 "(do 1967), nie je to diera v denných dátach.")
    lines.append(f"- Cutoff {data_info['data_start_date']} je konzervatívny: "
                 f"je až po poslednej dlhej medzere (máj 1969) a po "
                 f"neúplnom roku 1969. Staršie dáta sa nepoužívajú ani "
                 f"na warm-up indikátorov.")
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
            lines.append(f"- Otvorená pozícia prenesená cez hranicu: vstup "
                         f"{str(pos['entry_date'])[:10]}, "
                         f"cena {_fmt(pos['entry_price'])} USD/oz, "
                         f"veľkosť {_fmt(pos['size_oz'])} oz, "
                         f"stop {_fmt(pos['stop'])} USD/oz")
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
    lines.append("  ale jeho P&L je ROZDELENÉ podľa hranice: časť pred")
    lines.append("  hranicou je už obsiahnutá v počiatočnom equity testu")
    lines.append("  (ako nerealizovaná likvidačná hodnota pozície na konci")
    lines.append("  posledného tréningového dňa), takže v metrikách testu")
    lines.append("  je obchod započítaný len časťou po hranici (riadok so")
    lines.append("  vstupom na prvom testovacom dni za likvidačnú cenu na")
    lines.append("  hranici). Celé P&L aj rozdelenie je uvedené v sekcii")
    lines.append("  Cezhraničné obchody.")
    lines.append("")
    lines.append("## Stratégia")
    lines.append("")
    lines.append(f"- Typ: long-only SMA crossover "
                 f"SMA({config['sma_fast']}) / SMA({config['sma_slow']})")
    lines.append(f"- ATR({config['atr_window']}), stop-loss "
                 f"{config['stop_atr_mult']}× ATR")
    lines.append(f"- Riziko na obchod: {config['risk_per_trade_pct']} % kapitálu")
    lines.append("- Signál sa vyhodnotí až po uzavretí dennej sviečky; "
                 "vykonanie najskôr na otvorení nasledujúceho dňa.")
    lines.append("- ATR a stop-loss len z údajov dostupných v čase signálu.")
    lines.append("- Pri cenovom gape cez stop-loss sa simuluje reálna horšia")
    lines.append("  vykonávacia cena (open dňa), nie ideálna cena stopu.")
    lines.append("- Veľkosť pozície: kapitál a riziko v EUR, XAU/USD v USD/oz,")
    lines.append("  prepočet kurzom EUR/USD v deň signálu. Plánovaná strata")
    lines.append("  pri normálnom zásahu stop-lossu sa rovná riziku (vrátane")
    lines.append("  spreadu, sklzu aj komisie); gap cez stop môže stratu")
    lines.append("  prekročiť.")
    lines.append("")
    lines.append("## Náklady — PREDPOKLADY (nie namerané hodnoty)")
    lines.append("")
    lines.append(f"- Spread: {config['spread_usd']} USD/oz")
    lines.append(f"- Sklz: {config['slippage_usd']} USD/oz na každú stranu")
    lines.append(f"- Komisia: {config['commission_usd']} USD")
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
    lines.append(_metrics_table(train_metrics, train["n_rows"]))
    lines.append("")
    lines.append("## Výsledky — testovacia časť (nezávislý test)")
    lines.append("")
    lines.append("Počas vyhodnocovania testovacej časti sa stratégia ani jej")
    lines.append("parametre neupravovali. Parametre sú identické s tréningom.")
    lines.append("")
    test_metrics = dict(test["metrics"])
    test_metrics["initial_equity_eur"] = test["initial_equity_eur"]
    lines.append(_metrics_table(test_metrics, test["n_rows"]))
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
    lines.append("## Porovnanie s predchádzajúcim behom (commit 6a375cdd)")
    lines.append("")
    lines.append("Predchádzajúci beh používal sériu od 1950-12-29 (14 773 "
                 "dní, indikátory z plnej histórie vrátane kvartálnych "
                 "dát) a Sharpe z kalendárnej ffill rady. Nový beh "
                 "používa len konzistentné denné dáta od 1970-01-01 a "
                 "Sharpe z obchodných dní (√252).")
    lines.append("")
    lines.append("| Metrika | Tréning predtým | Tréning teraz | Test predtým "
                 "| Test teraz |")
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
        prev_train = PREVIOUS_RESULTS["train"][key]
        prev_test = PREVIOUS_RESULTS["test"][key]
        new_train = train["metrics"][key]
        new_test = test["metrics"][key]
        lines.append(
            f"| {label} | {_fmt(prev_train)} | {_fmt(new_train)} | "
            f"{_fmt(prev_test)} | {_fmt(new_test)} |"
        )
    lines.append("")
    train_delta = (
        train["metrics"]["total_return_pct"]
        - PREVIOUS_RESULTS["train"]["total_return_pct"]
    )
    test_delta = (
        test["metrics"]["total_return_pct"]
        - PREVIOUS_RESULTS["test"]["total_return_pct"]
    )
    verdict = (
        "výrazne" if max(abs(train_delta), abs(test_delta)) > 5.0 else "mierne"
    )
    lines.append(
        f"Výsledky sa po skrátení histórie zmenili {verdict}: tréningový "
        f"výnos sa posunul o {train_delta:+.2f} percentuálneho bodu a "
        f"testovací o {test_delta:+.2f} percentuálneho bodu. Zmenu "
        f"spôsobilo: (1) kratšia história — 20 rokov dát (1950–1969) "
        f"je preč; priamo to odstránilo len 2 obchody so vstupom pred "
        f"1970 (oba stratové, spolu −26,41 €), (2) hranica train/test "
        f"sa posunula, lebo 70 % sa počíta z kratšej série, (3) warm-up "
        f"indikátorov je len z dennej série (prvá SMA(50) až "
        f"{data_info['warmup_first_sma50']}), takže prvé signály padnú "
        f"inak, (4) signály a veľkosti pozícií sa zmenili, lebo SMA/ATR "
        f"sa počítajú z iných pozorovaní. Metodika je teraz "
        f"dôveryhodnejšia, aj keď čísla nie sú krajšie."
    )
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
    cross = test.get("cross_boundary_detail") or []
    if cross:
        lines.append("")
        lines.append("### Cezhraničné obchody (otvorené v tréningu, uzavreté v teste)")
        lines.append("")
        lines.append("P&L každého cezhraničného obchodu je rozdelené podľa "
                     "hranice. Časť pred hranicou je už obsiahnutá v "
                     "počiatočnom equity testu; metriky testu (vrátane "
                     "počtu obchodov, win rate a profit factoru) používajú "
                     "len časť po hranici. Platí: časť pred hranicou + "
                     "časť po hranici = celé P&L.")
        lines.append("")
        for trade in cross:
            lines.append(
                f"- Vstup {str(trade['entry_date'])[:10]} "
                f"({_fmt(trade['entry_price'])} USD/oz, "
                f"{_fmt(trade['size_oz'])} oz) → výstup "
                f"{str(trade['exit_date'])[:10]} "
                f"({_fmt(trade['exit_price'])} USD/oz, "
                f"dôvod {trade['exit_reason']}), celé P&L "
                f"{_fmt(trade['pnl_eur_full'])} EUR, z toho pred "
                f"hranicou {_fmt(trade['pnl_eur_pre'])} EUR a po "
                f"hranici {_fmt(trade['pnl_eur_post'])} EUR"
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
