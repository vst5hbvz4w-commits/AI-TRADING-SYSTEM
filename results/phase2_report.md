# AI-TRADING-SYSTEM — Fáza 2: backtest zlata (XAU/USD)

Backtest je simulácia na historických dátach. Žiadne živé
obchodovanie, žiadny broker, žiadne platené služby.

## Dáta

- Nástroj: XAU/USD (spot)
- Zdroj: Stooq (zadarmo, bez API kľúča)
- Rozsah dát: 1950-12-29 až 2026-12-23
- Počet záznamov (dni): 14677
- Tréningová časť: 1950-12-29 až 2009-12-01 (10273 dní)
- Testovacia časť: 2009-12-02 až 2026-12-23 (4404 dní)
- Rozdelenie: chronologické, 70 % tréning / 30 % test
- Dátumy bez EUR/USD kurzu (vynechané): 727

## Stratégia

- Typ: long-only SMA crossover SMA(20) / SMA(50)
- ATR(14), stop-loss 1.5× ATR
- Riziko na obchod: 0.25 % kapitálu
- Signál sa vyhodnotí až po uzavretí dennej sviečky; vykonanie najskôr na otvorení nasledujúceho dňa.
- ATR a stop-loss len z údajov dostupných v čase signálu.
- Pri cenovom gape cez stop-loss sa simuluje reálna horšia
  vykonávacia cena (open dňa), nie ideálna cena stopu.
- Veľkosť pozície: kapitál a riziko v EUR, XAU/USD v USD/oz,
  prepočet kurzom EUR/USD v deň signálu.

## Náklady — PREDPOKLADY (nie namerané hodnoty)

- Spread: 0.35 USD/oz
- Sklz: 0.1 USD/oz na každú stranu
- Komisia: 0.0 USD

## Výsledky — tréningová časť

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5181.70 EUR |
| Celkový výnos | 3.63 % |
| CAGR (252 dní) | 0.09 % |
| Počet obchodov | 115 |
| Win rate | 19.13 % |
| Profit factor | 1.12 |
| Max drawdown | 9.25 % |
| Sharpe (rf=0) | 0.06 |
| Priemerný zisk | 76.59 EUR |
| Priemerná strata | -16.16 EUR |
| Priemerná dĺžka držania | 28.4 dní |
| Počet dní | 10273 |


## Výsledky — testovacia časť (nezávislý test)

Počas vyhodnocovania testovacej časti sa stratégia ani jej
parametre neupravovali. Parametre sú identické s tréningom.

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5506.93 EUR |
| Celkový výnos | 10.14 % |
| CAGR (252 dní) | 0.55 % |
| Počet obchodov | 44 |
| Win rate | 25.00 % |
| Profit factor | 2.33 |
| Max drawdown | 4.70 % |
| Sharpe (rf=0) | 0.34 |
| Priemerný zisk | 80.63 EUR |
| Priemerná strata | -11.52 EUR |
| Priemerná dĺžka držania | 43.5 dní |
| Počet dní | 4404 |


## Obchody

- Tréning: 115 obchodov
  - dôvody výstupu: gap_stop: 5, signal: 31, stop: 79
- Test: 44 obchodov
  - dôvody výstupu: signal: 17, stop: 27
