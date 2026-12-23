# AI-TRADING-SYSTEM — Fáza 2: backtest zlata (XAU/USD)

Backtest je simulácia na historických dátach. Žiadne živé
obchodovanie, žiadny broker, žiadne platené služby.

## Dáta

- Nástroj: XAU/USD (spot)
- Zdroj: Stooq (zadarmo, bez API kľúča)
- Dôveryhodné denné obdobie: od 1970-01-01 (prvý denný riadok 1970-01-05)
- Celá história v súbore XAU/USD: 1793-03-29 až 2026-12-23 (15404 záznamov); pred cutoffom vynechaných 864 riadkov.
- EUR/USD: 1950-11-02 až 2026-12-23 (19383 záznamov)
- Rozsah dát po FX joine: 1970-01-05 až 2026-12-23
- Počet záznamov (dni) po FX joine: 14540
- FX join: backward as-of — každý XAU dátum dostane posledný dostupný PREDCHÁDZAJÚCI kurz EUR/USD (nikdy budúci). Indikátory SMA a ATR aj signály sa počítajú LEN z dennej série od cutoffu, ešte pred joinom.
- Maximálny povolený vek použitého FX kurzu: 10 kalendárnych dní; maximálny skutočne použitý vek: 4 dní.
- XAU dátumy bez použiteľného FX kurzu (vynechané): 0 pred prvým FX dátumom, 0 pre zastaraný kurz.

### Audit frekvencie dát XAU/USD (Stooq)

Frekvencia bola zmeraná po rokoch a dekádach z medzier medzi dátumami v súbore:

| Obdobie | Riadkov | Medián medzery | Max medzera | Frekvencia |
|---|---|---|---|---|
| 1793–1967 | 700 | 91–92 dní | 94 dní | kvartálne |
| 1968 | 12 | 31 dní | 33 dní | mesačné |
| 1969 | 152 | 1 deň | 31 dní | prechodné |
| 1970–2026 | 14 540 | 1 deň | 6 dní | denné |

- 1793–1967: 4 riadky ročne, kvartálne (cena zlata bola vtedy fixná, 19,39–35 USD/oz).
- 1968: 12 riadkov, mesačné (konce mesiacov).
- 1969: prechodné — január až máj ešte mesačné (medzery 28–31 dní), od júna 1969 denné, ale celý rok má len 152 riadkov namiesto očakávaných ~250, takže nie je úplný.
- 1970–2026: pravidelné denné údaje, 247–260 riadkov ročne, medián medzery 1 deň, ŽIADNA medzera dlhšia než 6 dní. Rozdelenie medzier: 1 deň 11 479×, 2 dni 87×, 3 dni 2 756× (víkendy), 4 dni 201×, 5 dní 16×, 6 dní 1×.
- Nezvyčajné medzery: v dennom období žiadna medzera > 6 dní; jediná 6-dňová medzera je 29. 12. 2003 (Vianoce/Nový rok), 5-dňové medzery (16×) sú sviatky. Známa 94-dňová medzera patrí do kvartálneho obdobia (do 1967), nie je to diera v denných dátach.
- Cutoff 1970-01-01 je konzervatívny: je až po poslednej dlhej medzere (máj 1969) a po neúplnom roku 1969. Staršie dáta sa nepoužívajú ani na warm-up indikátorov.
- Warm-up: prvých 50 riadkov dennej série (SMA(50) je tam NaN, žiadne signály); prvá platná SMA(50) je 1970-03-16.
- Tréningová časť: 1970-01-05 až 2010-02-01 (10178 dní)
- Testovacia časť: 2010-02-02 až 2026-12-23 (4362 dní)
- Rozdelenie: chronologické, 70 % tréning / 30 % test

## Hranica train/test — definícia počiatočného stavu testu

Simulácia beží SPOJITO cez celé dáta (jeden beh, nie dva
oddelené behy). Signál z posledného tréningového dňa sa
vykoná na prvom testovacom dni a otvorená pozícia sa
prenáša cez hranicu. Vyhodnocuje sa až po rozdelení:
- Hranica: prvý testovací deň 2010-02-02
- Počiatočné equity testu (equity na konci posledného tréningového dňa): 5534.39 EUR
- Konečné equity tréningu: 5534.39 EUR (rovná sa počiatočnému equity testu)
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

- 1974-02-28: prekročenie denného limitu straty (-1.11 %, equity 5215.40 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1979-10-11: prekročenie denného limitu straty (-1.07 %, equity 5564.37 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1980-01-25: prekročenie denného limitu straty (-1.72 %, equity 5720.33 EUR) — pauza: na nasledujúci deň žiadne nové vstupy
- 1993-08-05: prekročenie denného limitu straty (-1.76 %, equity 5737.63 EUR) — pauza: na nasledujúci deň žiadne nové vstupy

### Test

- 2026-01-30: prekročenie denného limitu straty (-1.98 %, equity 6185.25 EUR) — pauza: na nasledujúci deň žiadne nové vstupy

## Výsledky — tréningová časť

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5534.39 EUR |
| Celkový výnos | 10.69 % |
| CAGR (kalendárne roky) | 0.25 % |
| Obdobie | 40.07 rokov |
| Počet výnosov (obchodné dni) | 10177 |
| Pozorovaní/rok (namerané) | 253.96 |
| Počet obchodov | 114 |
| Win rate | 20.18 % |
| Profit factor | 1.46 |
| Max drawdown | 6.93 % |
| Sharpe (rf=0) | 0.17 |
| Priemerný zisk | 73.77 EUR |
| Priemerná strata | -12.77 EUR |
| Priemerná dĺžka držania | 28.1 dní |
| Počet dní (riadkov) | 10178 |


## Výsledky — testovacia časť (nezávislý test)

Počas vyhodnocovania testovacej časti sa stratégia ani jej
parametre neupravovali. Parametre sú identické s tréningom.

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5534.39 EUR |
| Konečné equity | 6097.18 EUR |
| Celkový výnos | 10.17 % |
| CAGR (kalendárne roky) | 0.58 % |
| Obdobie | 16.89 rokov |
| Počet výnosov (obchodné dni) | 4362 |
| Pozorovaní/rok (namerané) | 258.26 |
| Počet obchodov | 44 |
| Win rate | 25.00 % |
| Profit factor | 2.35 |
| Max drawdown | 4.63 % |
| Sharpe (rf=0) | 0.34 |
| Priemerný zisk | 89.05 EUR |
| Priemerná strata | -12.63 EUR |
| Priemerná dĺžka držania | 43.5 dní |
| Počet dní (riadkov) | 4362 |


Poznámka k Sharpe ratio (platí pre obe časti): výnosy sú výnosy na jeden obchodný deň, r_i = equity[i] / equity[i-1] − 1, a Sharpe = (mean(r) − rf/252) / std(r) × √252, kde 252 je štandardný počet obchodných dní v roku. Žiadny forward-fill na kalendárne dni a žiadne umelo vytvorené denné výnosy: séria je konzistentne denná, takže každé pozorovanie je jeden skutočný obchodný deň. Namerané pozorovania/rok (v tabuľke) sú kontrola súladu s 252.

## Porovnanie s predchádzajúcim behom (commit 6a375cdd)

Predchádzajúci beh používal sériu od 1950-12-29 (14 773 dní, indikátory z plnej histórie vrátane kvartálnych dát) a Sharpe z kalendárnej ffill rady. Nový beh používa len konzistentné denné dáta od 1970-01-01 a Sharpe z obchodných dní (√252).

| Metrika | Tréning predtým | Tréning teraz | Test predtým | Test teraz |
|---|---|---|---|---|
| Konečné equity (EUR) | 5481.40 | 5534.39 | 6033.13 | 6097.18 |
| Celkový výnos (%) | 9.63 | 10.69 | 10.07 | 10.17 |
| CAGR (%) | 0.16 | 0.25 | 0.56 | 0.58 |
| Sharpe | 0.13 | 0.17 | 0.34 | 0.34 |
| Max drawdown (%) | 6.92 | 6.93 | 4.62 | 4.63 |
| Profit factor | 1.40 | 1.46 | 2.34 | 2.35 |
| Win rate (%) | 19.66 | 20.18 | 25.00 | 25.00 |
| Počet obchodov | 117.00 | 114.00 | 44.00 | 44.00 |

Výsledky sa po skrátení histórie zmenili mierne: tréningový výnos sa posunul o +1.06 percentuálneho bodu a testovací o +0.10 percentuálneho bodu. Zmenu spôsobilo: (1) kratšia história — 20 rokov dát (1950–1969) je preč; priamo to odstránilo len 2 obchody so vstupom pred 1970 (oba stratové, spolu −26,41 €), (2) hranica train/test sa posunula, lebo 70 % sa počíta z kratšej série, (3) warm-up indikátorov je len z dennej série (prvá SMA(50) až 1970-03-16), takže prvé signály padnú inak, (4) signály a veľkosti pozícií sa zmenili, lebo SMA/ATR sa počítajú z iných pozorovaní. Metodika je teraz dôveryhodnejšia, aj keď čísla nie sú krajšie.

## Obchody

- Tréning: 114 obchodov
  - dôvody výstupu: gap_stop: 5, signal: 33, stop: 76
- Test: 44 obchodov
  - dôvody výstupu: signal: 17, stop: 27
