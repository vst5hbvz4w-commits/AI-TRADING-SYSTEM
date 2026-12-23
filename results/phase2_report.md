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

## Hranica train/test — definícia počiatočného stavu testu

Simulácia beží SPOJITO cez celé dáta (jeden beh, nie dva
oddelené behy). Signál z posledného tréningového dňa sa
vykoná na prvom testovacom dni a otvorená pozícia sa
prenáša cez hranicu. Vyhodnocuje sa až po rozdelení:
- Hranica: prvý testovací deň 2009-12-02
- Počiatočné equity testu (equity na konci posledného tréningového dňa): 5483.13 EUR
- Konečné equity tréningu: 5483.13 EUR (rovná sa počiatočnému equity testu)
- Otvorená pozícia prenesená cez hranicu: žiadna
- Peak pre drawdown sa na hranici resetuje na equity hranice; prípadné zastavenie (halt) aj pauza z denného limitu sa na hranici rušia — test je nezávislé vyhodnotenie.
- Obchody sa priraďujú podľa dátumu UZAVRETIA. Obchod
  otvorený v tréningu a uzavretý v teste patrí do testu.
  Jeho celé P&L je uvedené pri obchode, ale do výnosu
  testu sa započítava len časť po hranici — časť pred
  hranicou je už obsiahnutá v počiatočnom equity testu.

## Stratégia

- Typ: long-only SMA crossover SMA(20) / SMA(50)
- ATR(14), stop-loss 1.5× ATR
- Riziko na obchod: 0.25 % kapitálu
- Signál sa vyhodnotí až po uzavretí dennej sviečky; vykonanie najskôr na otvorení nasledujúceho dňa.
- ATR a stop-loss len z údajov dostupných v čase signálu.
- Pri cenovom gape cez stop-loss sa simuluje reálna horšia
  vykonávacia cena (open dňa), nie ideálna cena stopu.
- Veľkosť pozície: kapitál a riziko v EUR, XAU/USD v USD/oz,
  prepočet kurzom EUR/USD v deň signálu. Plánovaná strata
  pri normálnom zásahu stop-lossu sa rovná riziku (vrátane
  spreadu, sklzu aj komisie); gap cez stop môže stratu
  prekročiť.

## Náklady — PREDPOKLADY (nie namerané hodnoty)

- Spread: 0.35 USD/oz
- Sklz: 0.1 USD/oz na každú stranu
- Komisia: 0.0 USD

## Bezpečnostné limity (hodnoty z fázy 1)

- Maximálny drawdown: 8.0 % — pri prekročení sa pozícia zlikviduje a obchodovanie sa zastaví do konca úseku.
- Denný limit straty: 1.0 % — pri prekročení sa na nasledujúci deň nevstupuje do žiadnych nových obchodov (otvorená pozícia zostáva).
- Oba limity sa vyhodnocujú v každom úseku zvlášť (peak, zastavenie aj pauza sa na hranici resetujú).
- Equity aj drawdown zahŕňajú otvorené pozície v likvidačnej hodnote (vrátane všetkých nákladov).

### Tréning

- 1974-02-28: prekročenie denného limitu straty (-1.09 %, equity 5173.40 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1979-10-11: prekročenie denného limitu straty (-1.07 %, equity 5465.35 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1980-01-25: prekročenie denného limitu straty (-1.69 %, equity 5643.84 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1993-08-05: prekročenie denného limitu straty (-1.76 %, equity 5678.74 EUR) — pauza: na nasledujúci deň žiadne nové vstupy

### Test

- 2026-01-30: prekročenie denného limitu straty (-1.94 %, equity 6120.41 EUR) — pauza: na nasledujúci deň žiadne nové vstupy

## Výsledky — tréningová časť

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5483.13 EUR |
| Celkový výnos | 9.66 % |
| CAGR (kalendárne roky) | 0.16 % |
| Obdobie | 58.92 rokov |
| Počet pozorovaní (výnosy) | 10272 |
| Pozorovaní/rok | 174.3 |
| Počet obchodov | 115 |
| Win rate | 19.13 % |
| Profit factor | 1.41 |
| Max drawdown | 6.80 % |
| Sharpe (rf=0) | 0.13 |
| Priemerný zisk | 76.15 EUR |
| Priemerná strata | -12.82 EUR |
| Priemerná dĺžka držania | 28.4 dní |
| Počet dní (riadkov) | 10273 |


## Výsledky — testovacia časť (nezávislý test)

Počas vyhodnocovania testovacej časti sa stratégia ani jej
parametre neupravovali. Parametre sú identické s tréningom.

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5483.13 EUR |
| Konečné equity | 6034.85 EUR |
| Celkový výnos | 10.06 % |
| CAGR (kalendárne roky) | 0.56 % |
| Obdobie | 17.06 rokov |
| Počet pozorovaní (výnosy) | 4404 |
| Pozorovaní/rok | 258.2 |
| Počet obchodov | 44 |
| Win rate | 25.00 % |
| Profit factor | 2.34 |
| Max drawdown | 4.62 % |
| Sharpe (rf=0) | 0.34 |
| Priemerný zisk | 87.62 EUR |
| Priemerná strata | -12.49 EUR |
| Priemerná dĺžka držania | 43.5 dní |
| Počet dní (riadkov) | 4404 |


## Obchody

- Tréning: 115 obchodov
  - dôvody výstupu: gap_stop: 5, signal: 31, stop: 79
- Test: 44 obchodov
  - dôvody výstupu: signal: 17, stop: 27
