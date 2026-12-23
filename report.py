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
        f"| Počet pozorovaní (výnosy) | {metrics['n_returns']} |\n"
        f"| Pozorovaní/rok | {_fmt(metrics['obs_per_year'], 1)} |\n"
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
    lines.append(f"- Rozsah dát: {data_info['start']} až {data_info['end']}")
    lines.append(f"- Počet záznamov (dni): {data_info['n_records']}")
    lines.append(f"- Tréningová časť: {train['start']} až {train['end']} "
                 f"({train['n_rows']} dní)")
    lines.append(f"- Testovacia časť: {test['start']} až {test['end']} "
                 f"({test['n_rows']} dní)")
    lines.append(f"- Rozdelenie: chronologické, "
                 f"{int(config['train_frac'] * 100)} % tréning / "
                 f"{100 - int(config['train_frac'] * 100)} % test")
    if data_info.get("dropped_fx_dates"):
        lines.append(f"- Dátumy bez EUR/USD kurzu (vynechané): "
                     f"{data_info['dropped_fx_dates']}")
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
    lines.append("  otvorený v tréningu a uzavretý v teste patrí do testu.")
    lines.append("  Jeho celé P&L je uvedené pri obchode, ale do výnosu")
    lines.append("  testu sa započítava len časť po hranici — časť pred")
    lines.append("  hranicou je už obsiahnutá v počiatočnom equity testu.")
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
    lines.append(f"- Denný limit straty: {config['daily_loss_limit_pct']} % — "
                 f"pri prekročení sa na nasledujúci deň nevstupuje do "
                 f"žiadnych nových obchodov (otvorená pozícia zostáva).")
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
    cross = test["cross_boundary_trades"]
    if len(cross):
        lines.append("")
        lines.append("### Cezhraničné obchody (otvorené v tréningu, uzavreté v teste)")
        lines.append("")
        for _, trade in cross.iterrows():
            lines.append(
                f"- Vstup {str(trade['entry_date'])[:10]} "
                f"({ _fmt(trade['entry_price'])} USD/oz, "
                f"{_fmt(trade['size_oz'])} oz) → výstup "
                f"{str(trade['exit_date'])[:10]} "
                f"({_fmt(trade['exit_price'])} USD/oz, "
                f"dôvod {trade['exit_reason']}), P&L "
                f"{_fmt(trade['pnl_eur'])} EUR"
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
