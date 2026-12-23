# AI-TRADING-SYSTEM
Automated AI Trading System

## STAV PROJEKTU (23. december 2026)

**Validácia fázy 2 je UZAVRETÁ s verdiktom ODMIETNUTÁ.**
Stratégia XAU/USD SMA(20/50) je **NEÚSPEŠNÝ EXPERIMENT –
ARCHIVOVANÉ** (backtest bol kladný, ale validácia obchodnú
výhodu nepotvrdila: DSR 0,65 < 0,95; nepodmienené p = 0,0739;
p_adj = 0,2956). **Papierové obchodovanie sa NESPÚŠŤA** a
žiadna zmena stratégie sa nerobí. Žiadna stratégia v projekte
nie je vhodná na nasadenie. Akýkoľvek ďalší krok vznikne len
na základe nového návrhu a Radkovho súhlasu. Detail:
`results/phase2_validation_closure.md`.

## Fáza 1 — základ (main.py)
Počiatočný kapitál 5 000 €, riziko 0,25 % na obchod, denný limit straty 1 %, varovný drawdown 5 % a maximálny 8 %, obchodovanie vypnuté. Žiadne živé obchodovanie, žiadny broker, žiadne API kľúče.

## Fáza 2 — backtest zlata XAU/USD (uzavretá, commit e5ce03fa)
Long-only SMA(20)/SMA(50) crossover, stop-loss 1,5× ATR(14), riziko 0,25 %. Dáta Stooq, len denné obdobie od 1970-01-01, Sharpe z obchodných dní (√252). Výsledky: tréning 5 000 → 5 534,39 € (+10,69 %, 114 obchodov), test 5 534,39 → 6 097,18 € (+10,17 %, 44 obchodov). Detail: `results/phase2_report.md`.

**Validácia fázy 2 je UZAVRETÁ s verdiktom ODMIETNUTÁ** (stratégia je neúspešný experiment – archivované, papierové obchodovanie sa nespúšťa). Pôvodný report: `results/phase2_validation_report.md` (commit `96792a92`); report po schválenej oprave permutačného modelu: `results/phase2_validation_report_v2.md` (commit `18729a89`); záverečné uzavretie: `results/phase2_validation_closure.md`.

## Fáza 3 — ďalšie stratégie
Prvá stratégia: EUR/USD, long/short SMA(20)/SMA(50) crossover, rovnaké bezpečnostné pravidlá a metodika ako fáza 2, dáta od 1999-01-04 (euro existuje od 1. 1. 1999; staršie dáta sú syntetická rekonštrukcia). Výsledky: tréning 5 000 → 5 243,89 € (+4,88 %, 101 obchodov), test 5 243,89 → 5 290,61 € (+0,89 %, 53 obchodov) — kladné, ale nie presvedčivé (Sharpe testu 0,08, profit factor 1,10). Detail: `results/phase3_eurusd_report.md`.

Doplnenie — náklady na držanie cez noc (swap): variant s reálnymi sadzbami (ECB deposit facility rate vs. effective federal funds rate, denné, 1999–2026) a citlivostná analýza (konštantný diferenciál, long platí 0/1/2/3 % p.a.). Swapy: tréning −18,46 €, test +24,11 €, spolu +5,65 €; test so swapmi 5 294,28 € (+1,35 %, Sharpe 0,12). Hodnotenie stratégie sa nemení — stále nie je presvedčivá. Detail je v novej sekcii reportu; model je v `swap.py`, beh v `run_phase3_eurusd_swap.py`.

Druhá stratégia: EUR/USD mean reversion, Bollingerove pásma SMA(20) ± 2σ (vstup pri zatvorení mimo pásma, výstup na strednom pásme, stop 1,5× ATR), rovnaké pravidlá, limity aj náklady ako stratégia 1 vrátane swap modelu, rovnaké dáta a hranica 2018-07-24. Výsledky — referencia bez swapov: tréning 5 000 → 4 744,96 € (−5,10 %, 270 obchodov, profit factor 0,86), test 4 744,96 → 4 839,20 € (+1,99 %, 140 obchodov, Sharpe 0,22); so swapmi: tréning 4 741,32 €, test 4 826,05 € (swap spolu −12,65 €). Stratégia celkovo prerába (konečné equity pod počiatočným kapitálom) — v teste je o niečo lepšia než SMA stratégia na rovnakom období, ale nie je presvedčivá. Diagnostika ADX ukazuje, že stráca aj v netrendovom, aj v trendovom režime. Detail: `results/phase3_eurusd_meanreversion_report.md`.

Tretia stratégia: EUR/USD Donchian breakout (Turtle), vstupný kanál 20 dní, výstupný kanál 10 dní, stop 2× ATR (zámerná odchýlka od 1,5× ATR v stratégiách 1–2), rovnaké pravidlá, limity aj náklady ako stratégie 1–2 vrátane swap modelu, rovnaké dáta 1999–2026. Hlavný výsledok je walk-forward s fixnými parametrami (žiadne ladenie): agregovaný OOS 2007–2026 bez swapov 5 127,42 → 5 152,96 € (+0,50 %, Sharpe 0,03, profit factor 1,02, 176 obchodov), so swapmi 5 142,20 → 5 175,33 € (+0,64 %, Sharpe 0,03, profit factor 1,02, swap +7,27 €). Predregistrované kritériá úspechu (Sharpe > 0,3 A profit factor > 1,2 A aspoň 3 zo 4 foldov kladné) nesplnilo ani jedno — kladný je len Fold 1 (2007–2010, +3,70 %), foldy 2–4 sú záporné. Stratégia NIE JE „sľubná" a žiadne doladenie sa nerobí. Rozdelenie 70/30 (už použité obdobie, len na porovnanie): tréning 5 000 → 5 271,67 € (+5,43 %, 157 obchodov), test 5 271,67 → 5 152,96 € (−2,25 %, 79 obchodov); so swapmi tréning 5 276,43 €, test 5 175,33 € (swap spolu +20,98 €). Detail: `results/phase3_eurusd_donchian_report.md`.

## Súhrn fázy 3 (uzavretie výskumu troch stratégií EUR/USD)
Všetky tri stratégie EUR/USD sú neúspešné ako obchodné stratégie; backtest fázy 2 (XAU/USD) bol kladný, ale validácia stratégiu odmietla (verdikt ODMIETNUTÁ), takže žiadna stratégia nie je vhodná na nasadenie. Súhrn: `results/phase3_summary.md`.
