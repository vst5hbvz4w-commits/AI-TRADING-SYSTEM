# AI-TRADING-SYSTEM — Fáza 3: backtest EUR/USD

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
- Warm-up: prvých 50 riadkov dennej série (SMA(50) je tam NaN, žiadne signály); prvá platná SMA(50) je 1999-03-12.
- Tréningová časť: 1999-01-04 až 2018-07-23 (5077 dní)
- Testovacia časť: 2018-07-24 až 2026-12-23 (2177 dní)
- Rozdelenie: chronologické, 70 % tréning / 30 % test

## Hranica train/test — definícia počiatočného stavu testu

Simulácia beží SPOJITO cez celé dáta (jeden beh, nie dva
oddelené behy). Signál z posledného tréningového dňa sa
vykoná na prvom testovacom dni a otvorená pozícia sa
prenáša cez hranicu. Vyhodnocuje sa až po rozdelení:
- Hranica: prvý testovací deň 2018-07-24
- Počiatočné equity testu (equity na konci posledného tréningového dňa): 5243.89 EUR
- Konečné equity tréningu: 5243.89 EUR (rovná sa počiatočnému equity testu)
- Otvorená pozícia prenesená cez hranicu: short, vstup 2018-04-23, cena 1.2282 USD, veľkosť 1390.00 EUR, stop 1.2395 USD
- Peak pre drawdown sa na hranici resetuje na equity hranice; prípadné zastavenie (halt) aj pauza z denného limitu sa na hranici rušia — test je nezávislé vyhodnotenie.
- Obchody sa priraďujú podľa dátumu UZAVRETIA. Obchod
  otvorený v tréningu a uzavretý v teste patrí do testu,
  ale jeho P&L aj náklady sú ROZDELENÉ podľa hranice: časť pred hranicou je už obsiahnutá v počiatočnom equity testu (ako nerealizovaná likvidačná hodnota pozície na konci posledného tréningového dňa), takže v metrikách testu je obchod započítaný len časťou po hranici (riadok so vstupom na prvom testovacom dni za likvidačnú cenu na hranici). Celé P&L, náklady aj rozdelenie sú uvedené v sekcii Cezhraničné obchody.

## Stratégia

- Typ: long/short SMA crossover SMA(20) / SMA(50)
- ATR(14), stop-loss 1.5× ATR
- Riziko na obchod: 0.25 % kapitálu
- Signál sa vyhodnotí až po uzavretí dennej sviečky; vykonanie najskôr na otvorení nasledujúceho dňa.
- ATR a stop-loss len z údajov dostupných v čase signálu.
- Pri cenovom gape cez stop-loss sa simuluje reálna horšia
  vykonávacia cena (open dňa), nie ideálna cena stopu.
- Signál v opačnom smere než otvorená pozícia ju uzavrie a na tom istom opene otvorí pozíciu v opačnom smere (reversal).
- Veľkosť pozície: kapitál a riziko v EUR, EUR/USD v USD, prepočet kurzom EUR/USD v deň signálu — čo je samotná cena. Plánovaná strata pri normálnom zásahu stop-lossu sa rovná riziku (vrátane spreadu, sklzu aj komisie); gap cez stop môže stratu prekročiť. Cost-aware vzorec ako vo fáze 2: veľkosť = (riziko v USD − 2× komisia) / (|vstup − stop| + spread/2 + sklz), zaokrúhlené nadol na krok 10.0 EUR, minimum 100.0 EUR.

## Náklady — PREDPOKLADY (nie namerané hodnoty)

- Spread: 0.00010 USD (1 pip)
- Sklz: 0.00005 USD na každú stranu (0,5 pipu)
- Komisia: 0.0 USD
- Celkové náklady v tabuľkách výsledkov sú naopak NAMERANÉ zo simulácie: súčet spreadu, sklzu a komisie za všetky obchody daného úseku, v EUR (vstupná noha prepočítaná kurzom v deň vstupu, výstupná noha a komisie kurzom v deň výstupu).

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

## Výsledky — tréningová časť

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5243.89 EUR |
| Celkový výnos | 4.88 % |
| CAGR (kalendárne roky) | 0.24 % |
| Obdobie | 19.55 rokov |
| Počet výnosov (obchodné dni) | 5076 |
| Pozorovaní/rok (namerané) | 259.67 |
| Počet obchodov | 101 |
| Win rate | 26.73 % |
| Profit factor | 1.20 |
| Max drawdown | 6.39 % |
| Sharpe (rf=0) | 0.16 |
| Priemerný zisk | 38.59 EUR |
| Priemerná strata | -11.73 EUR |
| Priemerná dĺžka držania | 35.6 dní |
| Celkové náklady (spread + sklz + komisia) | 17.02 EUR |
| Počet dní (riadkov) | 5077 |


## Výsledky — testovacia časť (nezávislý test)

Počas vyhodnocovania testovacej časti sa stratégia ani jej
parametre neupravovali. Parametre sú identické s tréningom.

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5243.89 EUR |
| Konečné equity | 5290.61 EUR |
| Celkový výnos | 0.89 % |
| CAGR (kalendárne roky) | 0.11 % |
| Obdobie | 8.42 rokov |
| Počet výnosov (obchodné dni) | 2177 |
| Pozorovaní/rok (namerané) | 258.59 |
| Počet obchodov | 53 |
| Win rate | 28.30 % |
| Profit factor | 1.10 |
| Max drawdown | 3.31 % |
| Sharpe (rf=0) | 0.08 |
| Priemerný zisk | 33.91 EUR |
| Priemerná strata | -12.16 EUR |
| Priemerná dĺžka držania | 35.6 dní |
| Celkové náklady (spread + sklz + komisia) | 13.51 EUR |
| Počet dní (riadkov) | 2177 |


Poznámka k Sharpe ratio (platí pre obe časti): výnosy sú výnosy na jeden obchodný deň, r_i = equity[i] / equity[i-1] − 1, a Sharpe = (mean(r) − rf/252) / std(r) × √252, kde 252 je štandardný počet obchodných dní v roku. Žiadny forward-fill na kalendárne dni a žiadne umelo vytvorené denné výnosy: séria je konzistentne denná, takže každé pozorovanie je jeden skutočný obchodný deň. Namerané pozorovania/rok (v tabuľke) sú kontrola súladu s 252.

## Porovnanie so stratégiou XAU/USD (fáza 2, commit e5ce03fa)

XAU/USD: long-only SMA(20)/SMA(50), rovnaké rizikové pravidlá a limity, séria od 1970-01-01. EUR/USD: long/short SMA(20)/SMA(50), rovnaké rizikové pravidlá a limity, séria od 1999-01-04.

POZNÁMKA: testovacie obdobia sa neprekrývajú celé (XAU test 2010-02-02 – 2026-12-23 vs EUR test 2018-07-24 – 2026-12-23), takže porovnanie je orientačné, nie head-to-head na rovnakých dátumoch.

| Metrika | XAU tréning | EUR tréning | XAU test | EUR test |
|---|---|---|---|---|
| Konečné equity (EUR) | 5534.39 | 5243.89 | 6097.18 | 5290.61 |
| Celkový výnos (%) | 10.69 | 4.88 | 10.17 | 0.89 |
| CAGR (%) | 0.25 | 0.24 | 0.58 | 0.11 |
| Sharpe | 0.17 | 0.16 | 0.34 | 0.08 |
| Max drawdown (%) | 6.93 | 6.39 | 4.63 | 3.31 |
| Profit factor | 1.46 | 1.20 | 2.35 | 1.10 |
| Win rate (%) | 20.18 | 26.73 | 25.00 | 28.30 |
| Počet obchodov | 114.00 | 101.00 | 44.00 | 53.00 |

| Celkové náklady (EUR) | n/a | 17.02 | n/a | 13.51 |

## Hodnotenie

Kladný výsledok sám o sebe stratégiu za úspešnú neoznačuje. Posúdenie vychádza zo Sharpe ratio, profit factoru, počtu obchodov a stability medzi tréningom a testom.

- Testovací výnos je kladný (0.89 %).
- Sharpe ratio testu 0.08 je veľmi nízke (pod 0,3): výnos na jednotku rizika je slabý.
- Profit factor testu 1.10 je slabý (1,0–1,2): zisky len tesne prevyšujú straty.
- Počet obchodov v teste (53) je dostatočný na základné posúdenie.
- Výsledky sú mierne rozdielne medzi tréningom a testom (rozdiel výnosov 3.99 percentuálneho bodu).
- Max drawdown testu 3.31 % je vzdialený od limitu 8 %.

Záver: výsledok je kladný, ale stratégia nie je presvedčivá — výnos na jednotku rizika je nízky a/alebo sa výsledky medzi tréningom a testom rozchádzajú. Nie je dôvod ju považovať za úspešnú.

## Náklady na držanie pozície cez noc (swap)

Referenčný variant bez swapov (čísla vyššie) nezahŕňa náklady na držanie forexovej pozície cez noc. Táto sekcia ich modeluje a vyhodnocuje, ako by zmenili výsledok stratégie. Pôvodný výsledok bez swapov zostáva referenčným variantom a nemení sa.

### Model

Denné financovanie jednej noci (v EUR):

    swap = smer × veľkosť (EUR) × (r_eur − r_usd) / 100 × počet nocí / 360

- smer: +1 long EUR/USD, −1 short EUR/USD. Long pozícia dostáva sadzbu EUR a platí sadzbu USD; short je presný opak. Keď je sadzba EUR nižšia než USD, long platí rozdiel (záporný swap); keď je vyššia, long ho zarába.
- počet nocí = kalendárne dni medzi zatvorením dňa t a zatvorením nasledujúceho obchodného dňa (bežne 1, cez víkend 3, cez sviatky viac). Víkend sa teda účtuje raz, ako 3 noci; žiadne osobitné pravidlo „trojitá streda“ sa nepoužíva.
- day count ACT/360 (konvencia FX trhu).
- swap sa pripisuje k equity na zatvorení dňa t za noc t → t+1, len keď je pozícia po zatvorení (vrátane prípadného haltu) stále otvorená. Pozícia zlikvidovaná haltom na zatvorení dňa t už ďalšie financovanie neplatí.
- swap NEMENÍ signály, vstupy ani výstupy (tie závisia od ceny, nie od equity). Mení equity, a preto aj veľkosť neskorších pozícií (sizing vychádza z equity na zatvorení signálneho dňa) a vyhodnotenie limitov (drawdown / denný limit sa počítajú z equity). To je správne správanie: financovanie účet naozaj mení.

### Skutočné dáta vs. modelové predpoklady

SKUTOČNÉ DÁTA — sadzby:
- Variant so swapmi používa reálne sadzby: ECB deposit facility rate (ECB Data Portal, FM.D.U2.EUR.4F.KR.DFR.LEV) a effective federal funds rate (FRED, DFF); denné, % p.a., as-of (forward-fill).
- ECB deposit facility rate (DFR): denné, % p.a., súbor data/ecb_rate.csv, zdroj ECB Data Portal (SDW), séria FM.D.U2.EUR.4F.KR.DFR.LEV, stiahnuté 2026-12-23, pokrytie 1999-01-01 až 2026-12-23 (každý kalendárny deň, bez medzier; 64 zmien sadzby, od 2,00 % cez −0,50 % v rokoch 2019–2022 až po 4,00 % v septembri 2023).
- Effective federal funds rate (EFFR): denné, % p.a., súbor data/fed_rate.csv, zdroj FRED (Federal Reserve Bank of St. Louis), séria DFF, stiahnuté 2026-12-23, pokrytie v súbore 1999-01-01 až 2026-12-21 (zdrojová séria od 1954-07-01; súbor je orezaný na 1999+).
- Sadzby sa používajú as-of: sadzba platná na zatvorení dňa t (posledná známa hodnota ≤ dátum t, forward-fill cez víkendy, sviatky aj za posledný pozorovaný dátum — DFF končí 2026-12-21, takže pre 22.–23. 12. 2026 sa použije posledná známa hodnota 4,14 %).
- Obe sadzby sú overnight sadzby a pokrývajú celé obdobie backtestu 1999-01-04 – 2026-12-23.

MODELOVÉ PREDPOKLADY (nie namerané hodnoty):
- Dve overnight sadzby (DFR a EFFR) sa používajú ako proxy za swapové sadzby brokera. Reálny retailový broker k diferenciálu pridáva maržu (klientovi platí menej, než je diferenciál, a účtuje viac). Základný variant používa ČISTÝ diferenciál bez marže (marža = 0) — to je optimistický prípad pre obchodníka. Citlivostná analýza nižšie ukazuje, ako sa výsledok mení pri vyššom efektívnom náklade, čo zároveň ohraničuje efekt marže brokera.
- Day count ACT/360 a kalendárne dni medzi zatvoreniami (víkend = 3 noci).
- Swap sa účtuje len za noci, keď je pozícia otvorená; za dni bez pozície je nulový.

### Obmedzenia modelu swapu

Swap variant je realistická aproximácia, nie presný náklad brokera:

- Kalendárne noci vs. prax brokera: model účtuje každú noc podľa kalendárnych dní medzi zatvoreniami (ACT/360, víkend = 3 noci). Reálny retailový broker používa pravidlo trojitého swapu — zvyčajne v stredu (u niektorých brokerov v piatok) sa účtujú 3 noci naraz kvôli víkendovému vysporiadaniu T+2, ostatné noci po 1. Súčet za celý týždeň je v oboch prípadoch 7 nocí, ale rozdelenie po dňoch sa líši a deň trojitého swapu závisí od brokera a od menového páru. Model preto správne zachytáva týždenný súčet, ale nie denné rozdelenie.
- Čistý diferenciál bez marže: model používa čistý rozdiel overnight sadzieb (ECB DFR vs. Fed EFFR) bez marže brokera. Reálny retailový broker k diferenciálu pridáva maržu — klientovi platí menej, než je diferenciál, a účtuje viac — a často aj fixný spread v pipoch. Základný variant (marža = 0) je optimistický prípad. Citlivostná analýza (konštantný diferenciál 0–3 % p.a.) ohraničuje efekt vyšších nákladov.
- Overnight sadzby nie sú tom-next swapové sadzby: DFR a EFFR sú overnight sadzby, nie skutočné tom-next swapové sadzby brokera. Tie navyše odrážajú likviditu, funding a vlastné ocenenie brokera, takže sa od diferenciálu policy sadzieb môžu líšiť.
- Zjednodušenia časovania: model neúčtuje zmeny sadzieb počas dňa, sviatky pri value-date ani pevný čas rolloveru brokera (napr. 17:00 EST) — swap sa účtuje pri dennom close za noc do ďalšieho obchodného dňa.

Záver: swap variant je realistická aproximácia — smer a rádová veľkosť nákladov sú správne, presné eurá nie sú zaručené.

### Variant so swapmi (reálne sadzby) vs. referencia bez swapov

| Metrika | Tréning bez swapov | Tréning so swapmi | Test bez swapov | Test so swapmi |
|---|---|---|---|---|
| Konečné equity (EUR) | 5243.89 | 5223.60 | 5290.61 | 5294.28 |
| Celkový výnos (%) | 4.88 | 4.47 | 0.89 | 1.35 |
| CAGR (%) | 0.24 | 0.22 | 0.11 | 0.16 |
| Sharpe | 0.16 | 0.15 | 0.08 | 0.12 |
| Profit factor | 1.20 | 1.20 | 1.10 | 1.10 |
| Win rate (%) | 26.73 | 26.73 | 28.30 | 28.30 |
| Max drawdown (%) | 6.39 | 6.35 | 3.31 | 3.25 |
| Počet obchodov | 101.00 | 101.00 | 53.00 | 53.00 |
| Celkové náklady na swap (EUR) | 0,00 | -18.46 | 0,00 | 24.11 |
| Celkové obchodné náklady (spread + sklz + komisia, EUR) | 17.02 | 16.96 | 13.51 | 13.48 |

- Celkové náklady na swap: tréning -18.46 EUR, test 24.11 EUR, spolu 5.65 EUR. (Kladné číslo znamená, že stratégia na swapoch celkovo ZAROBILA; záporné, že na ne DOPLATILA.)
- Obchody sú v oboch variantoch rovnaké: počet 154 v oboch, rovnaké dátumy vstupov a výstupov: áno, rovnaké smery: áno. Najväčší rozdiel veľkosti pozície (sizing závisí od equity, takže drobný rozdiel je správny): 10.00 EUR.

### Citlivostná analýza — konštantný modelový diferenciál

MODELOVÝ PREDPOKLAD (nie namerané hodnoty): namiesto reálnych sadzieb sa predpokladá konštantný diferenciál, ktorý long pozícia platí (r_eur − r_usd = −diferenciál; short ho v rovnakej výške dostáva). Ukazuje robustnosť záveru: ako by sa výsledok menil, keby bol efektívny náklad na držanie vyšší (napr. pre maržu brokera).

| Long platí (% p.a.) | Tréning: konečné equity (EUR) | Tréning: swap celkom (EUR) | Test: konečné equity (EUR) | Test: swap celkom (EUR) | Test: výnos (%) | Test: Sharpe |
|---|---|---|---|---|---|---|
| 0.0 | 5243.89 | 0.00 | 5290.61 | 0.00 | 0.89 | 0.08 |
| 1.0 | 5248.78 | 4.81 | 5310.45 | 15.66 | 1.17 | 0.10 |
| 2.0 | 5251.17 | 9.34 | 5328.84 | 31.42 | 1.48 | 0.13 |
| 3.0 | 5254.21 | 13.89 | 5346.88 | 47.17 | 1.76 | 0.15 |

### Záver: menia swapy hodnotenie stratégie?

- Variant so swapmi (reálne sadzby) zmenil testovací výnos z 0.89 % na 1.35 % (rozdiel 0.46 percentuálneho bodu) a Sharpe testu z 0.08 na 0.12.
- Citlivostná analýza ukazuje OPAČNÝ smer, než by sa čakalo pri long-only stratégii: testovací výnos s rastúcim diferenciálom RASTIE (od 0.89 % pri long platí 0 % p.a. po 1.76 % pri long platí 3 % p.a.), lebo short strana diferenciál zarába a short expozícia v tejto stratégii prevažuje. Vyšší náklad na držanie pre long stranu teda výsledok nezhoršuje — ani pri 3 % p.a. nie je testovací výnos horší než referencia bez swapov.
- Hodnotenie stratégie sa NEMENÍ: aj so swapmi je výsledok kladný, ale nie presvedčivý (Sharpe testu pod 0,5, profit factor pod 1,2). Swapy výsledok posunuli, ale nezmenili záver, že SMA crossover na EUR/USD v tejto podobe nefunguje.

## Obchody

- Tréning: 101 obchodov
  - dôvody výstupu: signal: 36, stop: 65
  - smer: long: 51, short: 50
  - celkové náklady: 17.02 EUR
- Test: 53 obchodov
  - dôvody výstupu: end_of_data: 1, signal: 18, stop: 34
  - smer: long: 26, short: 27
  - celkové náklady: 13.51 EUR

### Cezhraničné obchody (otvorené v tréningu, uzavreté v teste)

P&L aj náklady každého cezhraničného obchodu sú rozdelené podľa hranice. Časť pred hranicou je už obsiahnutá v počiatočnom equity testu; metriky testu (vrátane počtu obchodov, win rate a profit factoru) používajú len časť po hranici. Platí: časť pred hranicou + časť po hranici = celé P&L aj celé náklady.

- short, vstup 2018-04-23 (1.2282 USD, 1390.00 EUR) → výstup 2018-07-27 (1.1640 USD, dôvod signal), celé P&L 76.49 EUR, z toho pred hranicou 70.37 EUR a po hranici 6.11 EUR; náklady celé 0.23 EUR, pred hranicou 0.11 EUR, po hranici 0.12 EUR
