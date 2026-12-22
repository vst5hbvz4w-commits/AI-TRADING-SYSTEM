#!/usr/bin/env python3
"""AI-TRADING-SYSTEM - main.py (bootstrap core, Phase 1).

Riadiaca kostra projektu: načíta projektovú konfiguráciu, vypočíta
finančné limity v eurách a vypíše stav systému a bezpečnostné nastavenia.

Bezpečnostné pravidlá (fáza 1):
- Žiadne skutočné obchodovanie: TRADING_ENABLED je False a každá cesta,
  ktorá by zadala obchod, odmietne.
- Žiadne API kľúče ani heslá v zdrojovom kóde.
- Žiadne pripájanie k brokerovi.
- Žiadne platené služby. Režim je len papierový/bezpečnostný.
"""

from __future__ import annotations

import json
import os
import sys

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

# Predvolená projektová konfigurácia. Ak vedľa main.py existuje config.json,
# jeho hodnoty predvolené nastavenia prepíšu (funkcia load_config).
DEFAULT_CONFIG = {
    "initial_capital_eur": 5000.0,
    "risk_per_trade_pct": 0.25,
    "daily_loss_limit_pct": 1.0,
    "warning_drawdown_pct": 5.0,
    "max_drawdown_pct": 8.0,
    "trading_enabled": False,
    "mode": "paper",
}


def load_config(path: str = CONFIG_FILE) -> dict:
    """Načítaj projektovú konfiguráciu.

    Ak existuje config.json vedľa main.py, použije sa a prepíše predvolené
    hodnoty; inak sa použije DEFAULT_CONFIG. Vracia vždy úplnú konfiguráciu.
    """
    config = dict(DEFAULT_CONFIG)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("config.json musí obsahovať JSON objekt")
        config.update(loaded)
    return config


def validate_config(config: dict) -> None:
    """Skontroluj, že konfigurácia dáva zmysel; inak skonči s chybou."""
    capital = config["initial_capital_eur"]
    if capital <= 0:
        raise ValueError("initial_capital_eur musí byť väčší ako 0")

    for key in (
        "risk_per_trade_pct",
        "daily_loss_limit_pct",
        "warning_drawdown_pct",
        "max_drawdown_pct",
    ):
        value = config[key]
        if not 0 < value <= 100:
            raise ValueError(f"{key} musí byť v rozsahu (0, 100], je {value}")

    if config["warning_drawdown_pct"] >= config["max_drawdown_pct"]:
        raise ValueError("warning_drawdown_pct musí byť menší ako max_drawdown_pct")

    if config["daily_loss_limit_pct"] > config["max_drawdown_pct"]:
        raise ValueError("daily_loss_limit_pct nesmie byť väčší ako max_drawdown_pct")


def compute_limits(config: dict) -> dict:
    """Vypočítaj finančné limity v eurách z percentuálnych nastavení."""
    capital = float(config["initial_capital_eur"])
    risk = capital * float(config["risk_per_trade_pct"]) / 100.0
    daily_loss = capital * float(config["daily_loss_limit_pct"]) / 100.0
    warning_dd = capital * float(config["warning_drawdown_pct"]) / 100.0
    max_dd = capital * float(config["max_drawdown_pct"]) / 100.0
    return {
        "initial_capital_eur": capital,
        "risk_per_trade_eur": risk,
        "daily_loss_limit_eur": daily_loss,
        "warning_drawdown_eur": warning_dd,
        "max_drawdown_eur": max_dd,
        "equity_at_warning_drawdown_eur": capital - warning_dd,
        "equity_at_max_drawdown_eur": capital - max_dd,
    }


def place_order(*args, **kwargs):
    """Zadanie obchodu — vo fáze 1 vždy odmietnuté.

    Obchodovanie je vypnuté. Táto funkcia existuje len preto, aby bolo
    explicitné, že žiadna cesta v kóde obchod nezadá.
    """
    raise RuntimeError("Obchodovanie je vypnuté (TRADING_ENABLED=False).")


def print_status(config: dict, limits: dict) -> None:
    """Vypíš stav systému a bezpečnostné nastavenia."""
    print("AI-TRADING-SYSTEM - stav systému")
    print("=" * 40)
    print(f"Režim:              {config['mode']}")
    print(f"Obchodovanie:      {'ZAPNUTÉ' if config['trading_enabled'] else 'VYPNUTÉ'}")
    print(f"Počiatočný kapitál: {limits['initial_capital_eur']:,.2f} EUR")
    print()
    print("Bezpečnostné nastavenia")
    print("-" * 40)
    print(f"Riziko na obchod:      {config['risk_per_trade_pct']:.2f} %"
          f"  = {limits['risk_per_trade_eur']:,.2f} EUR")
    print(f"Denný limit straty:   {config['daily_loss_limit_pct']:.2f} %"
          f"  = {limits['daily_loss_limit_eur']:,.2f} EUR")
    print(f"Varovný drawdown:     {config['warning_drawdown_pct']:.2f} %"
          f"  = {limits['warning_drawdown_eur']:,.2f} EUR"
          f"  (kapitál {limits['equity_at_warning_drawdown_eur']:,.2f} EUR)")
    print(f"Maximálny drawdown:   {config['max_drawdown_pct']:.2f} %"
          f"  = {limits['max_drawdown_eur']:,.2f} EUR"
          f"  (kapitál {limits['equity_at_max_drawdown_eur']:,.2f} EUR)")
    print()
    print("Bezpečnosť: žiadne skutočné obchodovanie, žiadny broker,")
    print("žiadne API kľúče ani heslá v kóde, žiadne platené služby.")


def main() -> int:
    config = load_config()
    validate_config(config)
    limits = compute_limits(config)

    if config["trading_enabled"]:
        print("CHYBA: obchodovanie je zapnuté, ale fáza 1 ho nepovoľuje.",
              file=sys.stderr)
        return 1

    print_status(config, limits)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
