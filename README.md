# AI-TRADING-SYSTEM
Automated AI Trading System

## Fáza 1 — základ (main.py)
Počiatočný kapitál 5 000 €, riziko 0,25 % na obchod, denný limit straty 1 %, varovný drawdown 5 % a maximálny 8 %, obchodovanie vypnuté. Žiadne živé obchodovanie, žiadny broker, žiadne API kľúče.

## Fáza 2 — backtest zlata XAU/USD (uzavretá, commit e5ce03fa)
Long-only SMA(20)/SMA(50) crossover, stop-loss 1,5× ATR(14), riziko 0,25 %. Dáta Stooq, len denné obdobie od 1970-01-01, Sharpe z obchodných dní (√252). Výsledky: tréning 5 000 → 5 534,39 € (+10,69 %, 114 obchodov), test 5 534,39 → 6 097,18 € (+10,17 %, 44 obchodov). Detail: `results/phase2_report.md`.

## Fáza 3 — ďalšie stratégie
Prvá stratégia: EUR/USD, long/short SMA(20)/SMA(50) crossover, rovnaké bezpečnostné pravidlá a metodika ako fáza 2, dáta od 1999-01-04 (euro existuje od 1. 1. 1999; staršie dáta sú syntetická rekonštrukcia). Výsledky: tréning 5 000 → 5 243,89 € (+4,88 %, 101 obchodov), test 5 243,89 → 5 290,61 € (+0,89 %, 53 obchodov) — kladné, ale nie presvedčivé (Sharpe testu 0,08, profit factor 1,10). Detail: `results/phase3_eurusd_report.md`.

Doplnenie — náklady na držanie cez noc (swap): variant s reálnymi sadzbami (ECB deposit facility rate vs. effective federal funds rate, denné, 1999–2026) a citlivostná analýza (konštantný diferenciál, long platí 0/1/2/3 % p.a.). Swapy: tréning −18,46 €, test +24,11 €, spolu +5,65 €; test so swapmi 5 294,28 € (+1,35 %, Sharpe 0,12). Hodnotenie stratégie sa nemení — stále nie je presvedčivá. Detail je v novej sekcii reportu; model je v `swap.py`, beh v `run_phase3_eurusd_swap.py`.
