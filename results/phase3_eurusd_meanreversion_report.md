# AI-TRADING-SYSTEM — Fáza 3: backtest EUR/USD — mean reversion (Bollinger)

Backtest je simulácia na historických dátach. Žiadne živé
obchodovanie, žiadny broker, žiadne platené služby.

## Dáta

- Nástroj: EUR/USD (spot)
- Zdroj: Stooq (zadarmo, bez API kľúča)
- Dôveryhodné obchodovateľné obdobie: od 1999-01-04 (prvý riadok 1999-01-04)
- Celá história v súbore EUR/USD: 1950-11-02 až 2026-12-23 (19383 záznamov); pred cutoffom vynechaných 12129 riadkov.
- Rozsah dát po cut offe: 1999-01-04 až 2026-12-23
- Počet záznamov (dni): 7254
- Žiadny FX join: nástrojom je samotný EUR/USD a účet je v EUR, takže prepočtový kurz je samotná cena (stĺpec rate = Close).

### Audit frekvencie dát EUR/USD (Stooq)

Frekvencia bola zmeraná po dekádach z medzier medzi dátumami v súbore:

| Obdobie | Riadkov | Medián medzery | Max medzera | Frekvencia |
|---|---|---|---|---|
| 1950–1960 | 2 290 | 1 deň | 6 dní | denné |
| 1960–1970 | 2 509 | 1 deň | 6 dní | denné |
| 1970–1980 | 2 505 | 1 deň | 5 dní | denné |
| 1980–1990 | 2 509 | 1 deň | 5 dní | denné |
| 1990–1999 | 2 316 | 1 deň | 4 dni | denné |
| 1999–2010 | 2 858 | 1 deň | 4 dni | denné |
| 2010–2020 | 2 591 | 1 deň | 4 dni | denné |
| 2020–2026 | 1 805 | 1 deň | 4 dni | denné |

- Séria je denná od roku 1950 (v každej dekáde medián medzery 1 deň, max 6 dní, ~250 riadkov ročne; v úplnom roku 1950 je 39 riadkov, lebo séria začína 2. 11. 1950). Frekvencia teda cutoff neurčuje.
- Cutoff 1999-01-04 je daný obchodovateľnosťou: euro vzniklo 1. 1. 1999 a staršie EUR/USD dáta sú syntetická rekonštrukcia spred zavedenia eura (ECU), nie obchodovateľný nástroj. Od 1999-01-04 je 7 254 riadkov.
- Od 1999 nie je žiadna medzera dlhšia než 4 dni. Rozdelenie medzier: 1 deň 5 773×, 2 dni 21×, 3 dni 1 436× (víkendy), 4 dni 24× (sviatky). Roky 1999–2002 majú 260, 260, 260 a 259 riadkov.
- Staršie dáta sa nepoužívajú ani na warm-up indikátorov.
- Warm-up: prvých 20 riadkov dennej série (Bollinger je tam NaN, žiadne signály); prvý platný signál je 1999-01-29.
- Tréningová časť: 1999-01-04 až 2018-07-23 (5077 dní)
- Testovacia časť: 2018-07-24 až 2026-12-23 (2177 dní)
- Rozdelenie: chronologické, 70 % tréning / 30 % test

## Hranica train/test — definícia počiatočného stavu testu

Simulácia beží SPOJITO cez celé dáta (jeden beh, nie dva
oddelené behy). Signál z posledného tréningového dňa sa
vykoná na prvom testovacom dni a otvorená pozícia sa
prenáša cez hranicu. Vyhodnocuje sa až po rozdelení:
- Hranica: prvý testovací deň 2018-07-24
- Počiatočné equity testu (equity na konci posledného tréningového dňa): 4744.96 EUR
- Konečné equity tréningu: 4744.96 EUR (rovná sa počiatočnému equity testu)
- Otvorená pozícia prenesená cez hranicu: žiadna
- Peak pre drawdown sa na hranici resetuje na equity hranice; prípadné zastavenie (halt) aj pauza z denného limitu sa na hranici rušia — test je nezávislé vyhodnotenie.
- Obchody sa priraďujú podľa dátumu UZAVRETIA. Obchod
  otvorený v tréningu a uzavretý v teste patrí do testu,
  ale jeho P&L aj náklady sú ROZDELENÉ podľa hranice: časť pred hranicou je už obsiahnutá v počiatočnom equity testu (ako nerealizovaná likvidačná hodnota pozície na konci posledného tréningového dňa), takže v metrikách testu je obchod započítaný len časťou po hranici (riadok so vstupom na prvom testovacom dni za likvidačnú cenu na hranici). Celé P&L, náklady aj rozdelenie sú uvedené v sekcii Cezhraničné obchody.

## Stratégia

- Typ: mean reversion, Bollingerove pásma SMA(20) ± 2.0σ
- Vstup long: denné zatvorenie POD dolným pásmom; vstup short: zatvorenie NAD horným pásmom.
- Výstup na strednom pásme (SMA(20)): long pri zatvorení >= stredné pásmo, short pri zatvorení <= stredné pásmo.
- ATR(14), stop-loss 1.5× ATR od vstupu — poistka proti trendu, keď sa cena k priemeru nevracia.
- Riziko na obchod: 0.25 % kapitálu
- Signál sa vyhodnotí až po uzavretí dennej sviečky; vykonanie najskôr na otvorení nasledujúceho dňa.
- ATR a stop-loss len z údajov dostupných v čase signálu.
- Pri cenovom gape cez stop-loss aj cez stredné pásmo sa simuluje reálna horšia vykonávacia cena (open dňa), nie ideálna cena stopu / pásma.
- Signál v opačnom smere než otvorená pozícia ju uzavrie a na tom istom opene otvorí pozíciu v opačnom smere (reversal). Signál v rovnakom smere ako otvorená pozícia sa ignoruje (jedna pozícia naraz).
- Veľkosť pozície: kapitál a riziko v EUR, EUR/USD v USD, prepočet kurzom EUR/USD v deň signálu — čo je samotná cena. Plánovaná strata pri normálnom zásahu stop-lossu sa rovná riziku (vrátane spreadu, sklzu aj komisie); gap cez stop môže stratu prekročiť. Cost-aware vzorec ako vo fáze 2 a v stratégii 1: veľkosť = (riziko v USD − 2× komisia) / (|vstup − stop| + spread/2 + sklz), zaokrúhlené nadol na krok 10.0 EUR, minimum 100.0 EUR.

## Náklady — PREDPOKLADY (nie namerané hodnoty)

- Spread: 0.00010 USD (1 pip)
- Sklz: 0.00005 USD na každú stranu (0,5 pipu)
- Komisia: 0.0 USD
- Celkové náklady v tabuľkách výsledkov sú naopak NAMERANÉ zo simulácie: súčet spreadu, sklzu a komisie za všetky obchody daného úseku, v EUR (vstupná noha prepočítaná kurzom v deň vstupu, výstupná noha a komisie kurzom v deň výstupu).
- Náklady na držanie pozície cez noc (swap) sú modelované zvlášť v sekcii nižšie (reálne sadzby ECB DFR a Fed EFFR).

## Bezpečnostné limity (hodnoty z fázy 1)

- Maximálny drawdown: 8.0 % — pri prekročení sa pozícia zlikviduje a obchodovanie sa zastaví do konca úseku.

### Denný limit straty — pauza nových vstupov

- Denný limit straty: 1.0 % — pri prekročení sa na nasledujúci deň nevstupuje do žiadnych nových obchodov (otvorená pozícia zostáva).
- Aktuálna implementácia nezaručuje maximálnu dennú stratu 1 %: strata sa zisťuje až pri close, gap alebo otvorená pozícia môže v jeden deň stratiť viac, a pauza len bráni novým vstupom, nezatvára otvorené pozície.
- Oba limity sa vyhodnocujú v každom úseku zvlášť (peak, zastavenie aj pauza sa na hranici resetujú).
- Equity aj drawdown zahŕňajú otvorené pozície v likvidačnej hodnote (vrátane všetkých nákladov).

### Tréning

- Žiadne prekročenie limitov.

### Test

- Žiadne prekročenie limitov.

## Výsledky — tréningová časť (referencia bez swapov)

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 4744.96 EUR |
| Celkový výnos | -5.10 % |
| CAGR (kalendárne roky) | -0.27 % |
| Obdobie | 19.55 rokov |
| Počet výnosov (obchodné dni) | 5076 |
| Pozorovaní/rok (namerané) | 259.67 |
| Počet obchodov | 270 |
| Win rate | 44.07 % |
| Profit factor | 0.86 |
| Max drawdown | 5.68 % |
| Sharpe (rf=0) | -0.25 |
| Priemerný zisk | 13.23 EUR |
| Priemerná strata | -12.12 EUR |
| Priemerná dĺžka držania | 9.6 dní |
| Celkové náklady (spread + sklz + komisia) | 43.08 EUR |
| Počet dní (riadkov) | 5077 |
| Swap celkom (náklady na držanie) | 0.00 EUR |


## Výsledky — testovacia časť (referencia bez swapov, nezávislý test)

Počas vyhodnocovania testovacej časti sa stratégia ani jej
parametre neupravovali. Parametre sú identické s tréningom.

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 4744.96 EUR |
| Konečné equity | 4839.20 EUR |
| Celkový výnos | 1.99 % |
| CAGR (kalendárne roky) | 0.23 % |
| Obdobie | 8.42 rokov |
| Počet výnosov (obchodné dni) | 2177 |
| Pozorovaní/rok (namerané) | 258.59 |
| Počet obchodov | 140 |
| Win rate | 49.29 % |
| Profit factor | 1.11 |
| Max drawdown | 2.92 % |
| Sharpe (rf=0) | 0.22 |
| Priemerný zisk | 13.97 EUR |
| Priemerná strata | -12.25 EUR |
| Priemerná dĺžka držania | 9.2 dní |
| Celkové náklady (spread + sklz + komisia) | 32.25 EUR |
| Počet dní (riadkov) | 2177 |
| Swap celkom (náklady na držanie) | 0.00 EUR |


Poznámka k Sharpe ratio (platí pre obe časti): výnosy sú výnosy na jeden obchodný deň, r_i = equity[i] / equity[i-1] − 1, a Sharpe = (mean(r) − rf/252) / std(r) × √252, kde 252 je štandardný počet obchodných dní v roku. Žiadny forward-fill na kalendárne dni a žiadne umelo vytvorené denné výnosy: séria je konzistentne denná, takže každé pozorovanie je jeden skutočný obchodný deň. Namerané pozorovania/rok (v tabuľke) sú kontrola súladu s 252.

## Variant so swapmi (reálne sadzby) — primárny realistický variant

Náklady na držanie pozície cez noc (swap) sa modelujú rovnako ako v stratégii 1: swap = smer × veľkosť (EUR) × (r_eur − r_usd) / 100 × počet nocí / 360 (ACT/360, víkend 3 noci). Sadzby sú SKUTOČNÉ dáta: ECB deposit facility rate (ECB Data Portal, FM.D.U2.EUR.4F.KR.DFR.LEV) a effective federal funds rate (FRED, DFF), denné 1999–2026. MODELOVÝ PREDPOKLAD je, že tieto overnight sadzby slúžia ako proxy za swapové sadzby brokera; základný variant používa čistý diferenciál bez marže brokera (marža = 0, optimistický prípad). Swap NEMENÍ signály, vstupy ani výstupy (tie závisia od ceny, nie od equity); mení equity, a preto aj veľkosť neskorších pozícií a vyhodnotenie limitov.

### Obmedzenia modelu swapu

Swap variant je realistická aproximácia, nie presný náklad brokera:

- Kalendárne noci vs. prax brokera: model účtuje každú noc podľa kalendárnych dní medzi zatvoreniami (ACT/360, víkend = 3 noci). Reálny retailový broker používa pravidlo trojitého swapu — zvyčajne v stredu (u niektorých brokerov v piatok) sa účtujú 3 noci naraz kvôli víkendovému vysporiadaniu T+2, ostatné noci po 1. Súčet za celý týždeň je v oboch prípadoch 7 nocí, ale rozdelenie po dňoch sa líši a deň trojitého swapu závisí od brokera a od menového páru. Model preto správne zachytáva týždenný súčet, ale nie denné rozdelenie.
- Čistý diferenciál bez marže: model používa čistý rozdiel overnight sadzieb (ECB DFR vs. Fed EFFR) bez marže brokera. Reálny retailový broker k diferenciálu pridáva maržu — klientovi platí menej, než je diferenciál, a účtuje viac — a často aj fixný spread v pipoch. Základný variant (marža = 0) je optimistický prípad. Reálne náklady na držanie by preto boli vyššie než modelované.
- Overnight sadzby nie sú tom-next swapové sadzby: DFR a EFFR sú overnight sadzby, nie skutočné tom-next swapové sadzby brokera. Tie navyše odrážajú likviditu, funding a vlastné ocenenie brokera, takže sa od diferenciálu policy sadzieb môžu líšiť.
- Zjednodušenia časovania: model neúčtuje zmeny sadzieb počas dňa, sviatky pri value-date ani pevný čas rolloveru brokera (napr. 17:00 EST) — swap sa účtuje pri dennom close za noc do ďalšieho obchodného dňa.

Záver: swap variant je realistická aproximácia — smer a rádová veľkosť nákladov sú správne, presné eurá nie sú zaručené.

### Tréningová časť (so swapmi)

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 4741.32 EUR |
| Celkový výnos | -5.17 % |
| CAGR (kalendárne roky) | -0.27 % |
| Obdobie | 19.55 rokov |
| Počet výnosov (obchodné dni) | 5076 |
| Pozorovaní/rok (namerané) | 259.67 |
| Počet obchodov | 270 |
| Win rate | 44.07 % |
| Profit factor | 0.86 |
| Max drawdown | 5.57 % |
| Sharpe (rf=0) | -0.26 |
| Priemerný zisk | 13.21 EUR |
| Priemerná strata | -12.10 EUR |
| Priemerná dĺžka držania | 9.6 dní |
| Celkové náklady (spread + sklz + komisia) | 43.00 EUR |
| Počet dní (riadkov) | 5077 |
| Swap celkom (náklady na držanie) | -4.11 EUR |


### Testovacia časť (so swapmi)

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 4741.32 EUR |
| Konečné equity | 4826.05 EUR |
| Celkový výnos | 1.79 % |
| CAGR (kalendárne roky) | 0.21 % |
| Obdobie | 8.42 rokov |
| Počet výnosov (obchodné dni) | 2177 |
| Pozorovaní/rok (namerané) | 258.59 |
| Počet obchodov | 140 |
| Win rate | 49.29 % |
| Profit factor | 1.11 |
| Max drawdown | 2.91 % |
| Sharpe (rf=0) | 0.20 |
| Priemerný zisk | 13.93 EUR |
| Priemerná strata | -12.22 EUR |
| Priemerná dĺžka držania | 9.2 dní |
| Celkové náklady (spread + sklz + komisia) | 32.16 EUR |
| Počet dní (riadkov) | 2177 |
| Swap celkom (náklady na držanie) | -8.55 EUR |


- Celkové náklady na swap: tréning -4.11 EUR, test -8.55 EUR, spolu -12.65 EUR. (Kladné číslo znamená, že stratégia na swapoch celkovo ZAROBILA; záporné, že na ne DOPLATILA.)
- Obchody sú v oboch variantoch rovnaké: počet 410 v oboch, rovnaké dátumy vstupov a výstupov: áno, rovnaké smery: áno. Najväčší rozdiel veľkosti pozície (sizing závisí od equity, takže drobný rozdiel je správny): 10.00 EUR.

## Porovnanie: mean reversion vs SMA stratégia vs XAU/USD

Mean reversion aj SMA stratégia bežia na rovnakých dátach EUR/USD 1999–2026 s rovnakou hranicou 2018-07-24, takže ich testovacie obdobia sú IDENTICKÉ (2018–2026) a porovnanie je head-to-head na rovnakých dátumoch. XAU/USD (fáza 2, commit e5ce03fa) má test 2010–2026, takže porovnanie s ním je orientačné.

### Tréning

| Metrika | MR bez swapov | MR so swapmi | SMA bez swapov | SMA so swapmi | XAU/USD |
|---|---|---|---|---|---|
| Konečné equity (EUR) | 4744.96 | 4741.32 | 5243.89 | 5223.60 | 5534.39 |
| Celkový výnos (%) | -5.10 | -5.17 | 4.88 | 4.47 | 10.69 |
| CAGR (%) | -0.27 | -0.27 | 0.24 | 0.22 | 0.25 |
| Sharpe | -0.25 | -0.26 | 0.16 | 0.15 | 0.17 |
| Max drawdown (%) | 5.68 | 5.57 | 6.39 | 6.35 | 6.93 |
| Profit factor | 0.86 | 0.86 | 1.20 | 1.20 | 1.46 |
| Win rate (%) | 44.07 | 44.07 | 26.73 | 26.73 | 20.18 |
| Počet obchodov | 270.00 | 270.00 | 101.00 | 101.00 | 114.00 |
| Obchodné náklady (EUR) | 43.08 | 43.00 | 17.02 | 16.96 | n/a |
| Swap celkom (EUR) | 0,00 | -4.11 | 0,00 | -18.46 | n/a |

### Test

| Metrika | MR bez swapov | MR so swapmi | SMA bez swapov | SMA so swapmi | XAU/USD |
|---|---|---|---|---|---|
| Konečné equity (EUR) | 4839.20 | 4826.05 | 5290.61 | 5294.28 | 6097.18 |
| Celkový výnos (%) | 1.99 | 1.79 | 0.89 | 1.35 | 10.17 |
| CAGR (%) | 0.23 | 0.21 | 0.11 | 0.16 | 0.58 |
| Sharpe | 0.22 | 0.20 | 0.08 | 0.12 | 0.34 |
| Max drawdown (%) | 2.92 | 2.91 | 3.31 | 3.25 | 4.63 |
| Profit factor | 1.11 | 1.11 | 1.10 | 1.10 | 2.35 |
| Win rate (%) | 49.29 | 49.29 | 28.30 | 28.30 | 25.00 |
| Počet obchodov | 140.00 | 140.00 | 53.00 | 53.00 | 44.00 |
| Obchodné náklady (EUR) | 32.25 | 32.16 | 13.51 | 13.48 | n/a |
| Swap celkom (EUR) | 0,00 | -8.55 | 0,00 | 24.11 | n/a |

## Diagnostika režimu trhu (ADX(14) pri vstupe)

Diagnostika, NIE filter — stratégia ako testovaná ŽIADNY filter nemá. Obchody sú rozdelené podľa ADX(14) v deň vstupu: ADX < 25 = netrendový (bočný) trh, ADX >= 25 = trendový trh. ADX je Wilderovo vyhladenie (ewm, alpha = 1/14, adjust=False) z TR a smerových pohybov (pozri strategy_meanreversion.compute_adx). Ak by stratégia zlyhávala práve v trendoch, ukáže sa to tu.
P&L obchodov je súčet P&L uzavretých obchodov bez financovania. Stĺpec Swap je swap atribuovaný jednotlivým obchodom: swapová noha datovaná dňom t patrí obchodu, ktorý bol otvorený po zatvorení dňa t (vstup ≤ t < výstup). Celkové P&L = P&L obchodov + swap. Súčet swapov po režimoch sa rovná celkovému swapu a súčet celkových P&L po režimoch sa rovná celkovému P&L.

### Celé obdobie (so swapmi)

| Režim pri vstupe | Počet obchodov | Win rate (%) | P&L obchodov (EUR) | Swap (EUR) | Celkové P&L (EUR) | Priemerné celkové P&L na obchod (EUR) |
|---|---|---|---|---|---|---|
| ADX < 25 | 236 | 47.03 | -88.63 | -17.79 | -106.42 | -0.45 |
| ADX >= 25 | 174 | 44.25 | -72.67 | 5.14 | -67.53 | -0.39 |
| Celkom | 410 | 45.85 | -161.30 | -12.65 | -173.95 | -0.42 |

### Test (so swapmi)

| Režim pri vstupe | Počet obchodov | Win rate (%) | P&L obchodov (EUR) | Swap (EUR) | Celkové P&L (EUR) | Priemerné celkové P&L na obchod (EUR) |
|---|---|---|---|---|---|---|
| ADX < 25 | 85 | 48.24 | 44.36 | -10.87 | 33.50 | 0.39 |
| ADX >= 25 | 55 | 50.91 | 48.91 | 2.32 | 51.23 | 0.93 |
| Celkom | 140 | 49.29 | 93.27 | -8.55 | 84.73 | 0.61 |

## Hodnotenie

Kladný výsledok sám o sebe stratégiu za úspešnú neoznačuje. Posúdenie vychádza zo Sharpe ratio, profit factoru, počtu obchodov a stability medzi tréningom a testom, a z porovnania so stratégiou SMA(20/50) na rovnakom testovacom období (2018–2026).

- Testovací výnos je kladný (1.79 %).
- Sharpe ratio testu 0.20 je veľmi nízke (pod 0,3): výnos na jednotku rizika je slabý.
- Profit factor testu 1.11 je slabý (1,0–1,2): zisky len tesne prevyšujú straty.
- Počet obchodov v teste (140) je dostatočný na základné posúdenie.
- Výsledky sú mierne rozdielne medzi tréningom a testom (rozdiel výnosov 6.96 percentuálneho bodu).
- Max drawdown testu 2.91 % je vzdialený od limitu 8 %.
- Na rovnakom testovacom období je mean reversion lepšia než SMA stratégia (Sharpe 0.20 vs 0.12, profit factor 1.11 vs 1.10, výnos 1.79 % vs 1.35 %).

Záver: výsledok je kladný, ale stratégia nie je presvedčivá — výnos na jednotku rizika je nízky a/alebo sa výsledky medzi tréningom a testom rozchádzajú. Nie je dôvod ju považovať za úspešnú.

## Obchody

- Tréning: 270 obchodov
  - dôvody výstupu: gap_stop: 5, stop: 146, target: 119
  - smer: long: 129, short: 141
  - celkové náklady: 43.08 EUR
- Test: 140 obchodov
  - dôvody výstupu: end_of_data: 1, stop: 71, target: 68
  - smer: long: 76, short: 64
  - celkové náklady: 32.25 EUR
