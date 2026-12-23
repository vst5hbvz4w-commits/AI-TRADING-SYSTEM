#!/usr/bin/env python3
"""report.py (Phase 2).

Generate the Phase 2 backtest report as Markdown. The report states the
data origin and range, the number of records, the strategy parameters, and
the results separately for the training and the test part. Trading costs
are labelled as PREDPOKLADY (assumptions), not measured values.
"""

from __future__ import annotations

import os


def _fmt(value, digits: int = 2) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and value in (float("inf"), float("-inf")):
        return "∞" if value > 0 else "-∞"
    return f"{value:.{digits}f}"


def _metrics_table(metrics: dict) -> str:
    cagr = _fmt(metrics["cagr_pct"])
    return (
        "| Metrika | Hodnota |\n"
        "|---|---|\n"
        f"| Počiatočný kapitál | {_fmt(metrics.get('initial_equity_eur', 0.0))} EUR |\n"
        f"| Konečné equity | {_fmt(metrics['final_equity_eur'])} EUR |\n"
        f"| Celkový výnos | {_fmt(metrics['total_return_pct'])} % |\n"
        f"| CAGR (252 dní) | {cagr} % |\n"
        f"| Počet obchodov | {metrics['n_trades']} |\n"
        f"| Win rate | {_fmt(metrics['win_rate_pct'])} % |\n"
        f"| Profit factor | {_fmt(metrics['profit_factor'])} |\n"
        f"| Max drawdown | {_fmt(metrics['max_drawdown_pct'])} % |\n"
        f"| Sharpe (rf=0) | {_fmt(metrics['sharpe'])} |\n"
        f"| Priemerný zisk | {_fmt(metrics['avg_win_eur'])} EUR |\n"
        f"| Priemerná strata | {_fmt(metrics['avg_loss_eur'])} EUR |\n"
        f"| Priemerná dĺžka držania | {_fmt(metrics['avg_holding_days'], 1)} dní |\n"
        f"| Počet dní | {metrics['n_days']} |\n"
    )


def generate_report(config: dict, data_info: dict, train: dict, test: dict) -> str:
    """Build the Markdown report.

    ``train`` / ``test`` are dicts with keys: metrics, trades (DataFrame),
    start, end, n_rows.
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
    lines.append("  prepočet kurzom EUR/USD v deň signálu.")
    lines.append("")
    lines.append("## Náklady — PREDPOKLADY (nie namerané hodnoty)")
    lines.append("")
    lines.append(f"- Spread: {config['spread_usd']} USD/oz")
    lines.append(f"- Sklz: {config['slippage_usd']} USD/oz na každú stranu")
    lines.append(f"- Komisia: {config['commission_usd']} USD")
    lines.append("")
    lines.append("## Výsledky — tréningová časť")
    lines.append("")
    train_metrics = dict(train["metrics"])
    train_metrics["initial_equity_eur"] = config["initial_capital_eur"]
    lines.append(_metrics_table(train_metrics))
    lines.append("")
    lines.append("## Výsledky — testovacia časť (nezávislý test)")
    lines.append("")
    lines.append("Počas vyhodnocovania testovacej časti sa stratégia ani jej")
    lines.append("parametre neupravovali. Parametre sú identické s tréningom.")
    lines.append("")
    test_metrics = dict(test["metrics"])
    test_metrics["initial_equity_eur"] = config["initial_capital_eur"]
    lines.append(_metrics_table(test_metrics))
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
    lines.append("")
    return "\n".join(lines)


def write_report(path: str, text: str) -> str:
    """Write the report to ``path`` (creating parent dirs). Returns path."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path
