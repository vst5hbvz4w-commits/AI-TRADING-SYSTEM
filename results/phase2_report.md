# AI-TRADING-SYSTEM — Fáza 2: backtest zlata (XAU/USD)

Backtest je simulácia na historických dátach. Žiadne živé
obchodovanie, žiadny broker, žiadne platené služby.

## Dáta

- Nástroj: XAU/USD (spot)
- Zdroj: Stooq (zadarmo, bez API kľúča)
- Plná história XAU/USD: 1793-03-29 až 2026-12-23 (15404 záznamov)
- EUR/USD: 1950-11-02 až 2026-12-23 (19383 záznamov)
- Rozsah dát po FX joine: 1950-12-29 až 2026-12-23
- Počet záznamov (dni) po FX joine: 14773
- FX join: backward as-of — každý XAU dátum dostane posledný dostupný PREDCHÁDZAJÚCI kurz EUR/USD (nikdy budúci). Indikátory SMA a ATR aj signály sa počítajú z plnej histórie XAU/USD ešte pred joinom.
- Maximálny povolený vek použitého FX kurzu: 10 kalendárnych dní; maximálny skutočne použitý vek: 5 dní. Voľba 10 dní: najväčšia medzera v samotnej FX sérii je 6 dní (víkendy/sviatky) a najstarší použitý kurz má 5 dní, takže 10 dní pokryje bežné medzery s rezervou a žiadny riadok sa nevyhadzuje pre zastaraný kurz.
- XAU dátumy bez použiteľného FX kurzu (vynechané): 631 pred prvým FX dátumom, 0 pre zastaraný kurz.
- Tréningová časť: 1950-12-29 až 2009-10-22 (10341 dní)
- Testovacia časť: 2009-10-23 až 2026-12-23 (4432 dní)
- Rozdelenie: chronologické, 70 % tréning / 30 % test

## Hranica train/test — definícia počiatočného stavu testu

Simulácia beží SPOJITO cez celé dáta (jeden beh, nie dva
oddelené behy). Signál z posledného tréningového dňa sa
vykoná na prvom testovacom dni a otvorená pozícia sa
prenáša cez hranicu. Vyhodnocuje sa až po rozdelení:
- Hranica: prvý testovací deň 2009-10-23
- Počiatočné equity testu (equity na konci posledného tréningového dňa): 5481.40 EUR
- Konečné equity tréningu: 5481.40 EUR (rovná sa počiatočnému equity testu)
- Otvorená pozícia prenesená cez hranicu: žiadna
- Peak pre drawdown sa na hranici resetuje na equity hranice; prípadné zastavenie (halt) aj pauza z denného limitu sa na hranici rušia — test je nezávislé vyhodnotenie.
- Obchody sa priraďujú podľa dátumu UZAVRETIA. Obchod
  otvorený v tréningu a uzavretý v teste patrí do testu,
  ale jeho P&L je ROZDELENÉ podľa hranice: časť pred
  hranicou je už obsiahnutá v počiatočnom equity testu
  (ako nerealizovaná likvidačná hodnota pozície na konci
  posledného tréningového dňa), takže v metrikách testu
  je obchod započítaný len časťou po hranici (riadok so
  vstupom na prvom testovacom dni za likvidačnú cenu na
  hranici). Celé P&L aj rozdelenie je uvedené v sekcii
  Cezhraničné obchody.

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

### Denný limit straty — pauza nových vstupov

- Denný limit straty: 1.0 % — pri prekročení sa na nasledujúci deň nevstupuje do žiadnych nových obchodov (otvorená pozícia zostáva).
- Aktuálna implementácia nezaručuje maximálnu dennú stratu 1 %: strata sa zisťuje až pri close, gap alebo otvorená pozícia môže v jeden deň stratiť viac, a pauza len bráni novým vstupom, nezatvára otvorené pozície.
- Oba limity sa vyhodnocujú v každom úseku zvlášť (peak, zastavenie aj pauza sa na hranici resetujú).
- Equity aj drawdown zahŕňajú otvorené pozície v likvidačnej hodnote (vrátane všetkých nákladov).

### Tréning

- 1974-02-28: prekročenie denného limitu straty (-1.11 %, equity 5164.82 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1979-10-11: prekročenie denného limitu straty (-1.07 %, equity 5510.23 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1980-01-25: prekročenie denného limitu straty (-1.72 %, equity 5664.58 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1993-08-05: prekročenie denného limitu straty (-1.76 %, equity 5681.91 EUR) — pauza: na nasledujúci deň žiadne nové vstupy

### Test

- 2026-01-30: prekročenie denného limitu straty (-1.94 %, equity 6118.68 EUR) — pauza: na nasledujúci deň žiadne nové vstupy

## Výsledky — tréningová časť

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5481.40 EUR |
| Celkový výnos | 9.63 % |
| CAGR (kalendárne roky) | 0.16 % |
| Obdobie | 58.81 rokov |
| Počet kalendárnych denných výnosov | 21482 |
| Pozorovaní/rok (kalendárne dni) | 365.25 |
| Počet obchodov | 117 |
| Win rate | 19.66 % |
| Profit factor | 1.40 |
| Max drawdown | 6.92 % |
| Sharpe (rf=0) | 0.13 |
| Priemerný zisk | 73.08 EUR |
| Priemerná strata | -12.76 EUR |
| Priemerná dĺžka držania | 28.1 dní |
| Počet dní (riadkov) | 10341 |


## Výsledky — testovacia časť (nezávislý test)

Počas vyhodnocovania testovacej časti sa stratégia ani jej
parametre neupravovali. Parametre sú identické s tréningom.

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5481.40 EUR |
| Konečné equity | 6033.13 EUR |
| Celkový výnos | 10.07 % |
| CAGR (kalendárne roky) | 0.56 % |
| Obdobie | 17.17 rokov |
| Počet kalendárnych denných výnosov | 6271 |
| Pozorovaní/rok (kalendárne dni) | 365.25 |
| Počet obchodov | 44 |
| Win rate | 25.00 % |
| Profit factor | 2.34 |
| Max drawdown | 4.62 % |
| Sharpe (rf=0) | 0.34 |
| Priemerný zisk | 87.62 EUR |
| Priemerná strata | -12.49 EUR |
| Priemerná dĺžka držania | 43.5 dní |
| Počet dní (riadkov) | 4432 |


Poznámka k Sharpe ratio (platí pre obe časti): výnosy sa počítajú na pravidelnej dennej kalendárnej rade (hodnota účtu sa v neobchodný deň nemení — forward-fill) a annualizujú sa odmocninou z 365,25; nepravidelné pozorovania sa neannualizujú ako rovnaké časové intervaly.

## Obchody

- Tréning: 117 obchodov
  - dôvody výstupu: gap_stop: 7, signal: 33, stop: 77
- Test: 44 obchodov
  - dôvody výstupu: signal: 17, stop: 27
