# AI-TRADING-SYSTEM — Fáza 3: súhrnná dokumentácia

Backtest je simulácia na historických dátach. Žiadne živé
obchodovanie, žiadny broker, žiadne platené služby.

Tento súhrn uzatvára výskum troch stratégií EUR/USD vo fáze 3.
Každá sekcia uvádza svoj zdroj (report + commit) a všetky čísla
sú prevzaté z commitnutých reportov bez zmeny.

## 1. Prehľad fázy 3

Zdroj: `results/phase3_eurusd_report.md` (commit 3392324d),
`results/phase3_eurusd_meanreversion_report.md` (commit f73d9114),
`results/phase3_eurusd_donchian_report.md` (commit 241967e7).

- **Cieľ:** po fáze 2 (backtest spotového zlata XAU/USD, uzavretá
  pri commite e5ce03fa) vyvinúť a otestovať ďalšie obchodné
  stratégie rovnakou metodikou — chronologické rozdelenie
  tréning/test, spojitá simulácia, rovnaké bezpečnostné pravidlá.
- **Nástroj všetkých troch stratégií:** EUR/USD (spot), zdroj
  Stooq (zadarmo, bez API kľúča).
- **Dáta:** dôveryhodné obchodovateľné obdobie od 1999-01-04
  (euro vzniklo 1. 1. 1999; staršie dáta sú syntetická ECU
  rekonštrukcia, nie obchodovateľný nástroj). Rozsah
  1999-01-04 až 2026-12-23, 7 254 obchodných dní.
- **Spoločné pravidlá (z fázy 1, nemenné):**
  - Počiatočný kapitál 5 000 €.
  - Riziko 0,25 % kapitálu na obchod (cost-aware sizing:
    plánovaná strata pri normálnom zásahu stopu vrátane
    nákladov sa rovná riziku; minimum 100 €, krok 10 €).
  - Maximálny drawdown 8 % — pri prekročení sa pozícia
    zlikviduje a obchodovanie sa zastaví do konca úseku.
  - Denný limit straty 1 % — pri prekročení sa na
    nasledujúci deň nevstupuje do žiadnych nových obchodov
    (otvorená pozícia zostáva). **Poznámka: denný limit je
    len pauza nových vstupov a nezaručuje maximálnu dennú
    stratu 1 %** — strata sa zisťuje až pri close, gap alebo
    otvorená pozícia môže v jeden deň stratiť viac.
  - Signál až po zatvorení dennej sviečky, vstup na otvorení
    ďalšieho dňa; gap cez stop alebo výstupnú úroveň sa
    vykoná za horšiu cenu (open dňa). Žiadny lookahead.
  - Equity je likvidačná hodnota vrátane všetkých nákladov.
- **Náklady (predpoklady, rovnaké pre všetky tri stratégie):**
  spread 0,0001 USD (1 pip), sklz 0,00005 USD (0,5 pipu)
  na stranu, komisia 0. Swapové náklady sa modelujú zvlášť
  (sekcia 3).
- **Výsledok fázy 3 v jednej vete:** všetky tri stratégie
  EUR/USD sú neúspešné ako obchodné stratégie; fáza 2
  (XAU/USD) zostáva jedinou kladnou.

## 2. Stratégia 1 — EUR/USD SMA(20/50) crossover

Zdroj: `results/phase3_eurusd_report.md` (commit 3392324d).

- **Logika:** long/short SMA crossover — long, keď SMA(20)
  prekríži SMA(50) zdola; short, keď prekríži zhora.
  Opačný signál počas otvorenej pozície ju uzavrie a na tom
  istom opene otvorí pozíciu v opačnom smere (reversal).
- **Parametre:** SMA(20)/SMA(50), stop-loss 1,5× ATR(14),
  riziko 0,25 % na obchod. Warm-up 50 riadkov, prvá platná
  SMA(50) 1999-03-12.
- **Náklady:** spread 1 pip, sklz 0,5 pipu na stranu,
  komisia 0. Celkové obchodné náklady: tréning 17,02 €,
  test 13,51 €.
- **Rozdelenie:** chronologické 70/30, hranica 2018-07-24
  (tréning 1999-01-04 až 2018-07-23, 5 077 dní; test
  2018-07-24 až 2026-12-23, 2 177 dní). Jedna spojitá
  simulácia, pozícia sa prenáša cez hranicu (1 cezhraničný
  obchod: short, vstup 2018-04-23).
- **Výsledky — referencia bez swapov:**

  | Metrika | Tréning | Test |
  |---|---|---|
  | Konečné equity (EUR) | 5 243,89 | 5 290,61 |
  | Celkový výnos (%) | +4,88 | +0,89 |
  | Sharpe | 0,16 | 0,08 |
  | Profit factor | 1,20 | 1,10 |
  | Win rate (%) | 26,73 | 28,30 |
  | Max drawdown (%) | 6,39 | 3,31 |
  | Počet obchodov | 101 (51 long / 50 short) | 53 (26 long / 27 short) |
  | Priemerná dĺžka držania (dni) | 35,6 | 35,6 |

  Žiadne prekročenie limitov v tréningu ani v teste.
- **Hodnotenie (z reportu):** výsledok je kladný, ale
  stratégia nie je presvedčivá — Sharpe testu 0,08 je veľmi
  nízky (pod 0,3), profit factor testu 1,10 je slabý.
  Nie je dôvod ju považovať za úspešnú.
- **Stav: dokončená referenčná stratégia, NIE obchodná
  stratégia vhodná na nasadenie.** Schválené Radkom
  23. decembra 2026.

## 3. Swap doplnenie k stratégii 1

Zdroj: `results/phase3_eurusd_report.md`, sekcia
„Náklady na držanie pozície cez noc (swap)"
(commit acae1914).

- **Model:** swap = smer × veľkosť (EUR) ×
  (r_eur − r_usd) / 100 × počet nocí / 360 (ACT/360,
  víkend = 3 noci). Smer +1 long, −1 short. Swap sa
  pripisuje k equity na zatvorení dňa t za noc t → t+1,
  len keď je pozícia po zatvorení stále otvorená.
  Swap NEMENÍ signály, vstupy ani výstupy; mení equity,
  a preto aj veľkosť neskorších pozícií a vyhodnotenie
  limitov.
- **Sadzby — skutočné dáta:** ECB deposit facility rate
  (ECB Data Portal, séria FM.D.U2.EUR.4F.KR.DFR.LEV,
  `data/ecb_rate.csv`) a effective federal funds rate
  (FRED, séria DFF, `data/fed_rate.csv`), denné
  1999–2026, as-of (forward-fill). Kontrolné hodnoty:
  ECB 2,75 % v januári 1999, −0,50 % v rokoch 2019–2022,
  4,00 % v septembri 2023, 2,75 % k 23. 12. 2026;
  Fed 5,04 % na 1999-01-04, 0,05 % v júni 2020,
  4,14 % k 21. 12. 2026.
- **Výsledky so swapmi (stratégia 1):**

  | Metrika | Tréning so swapmi | Test so swapmi |
  |---|---|---|
  | Konečné equity (EUR) | 5 223,60 | 5 294,28 |
  | Celkový výnos (%) | +4,47 | +1,35 |
  | Sharpe | 0,15 | 0,12 |
  | Profit factor | 1,20 | 1,10 |
  | Swap celkom (EUR) | −18,46 | +24,11 |

  Swap spolu +5,65 €. Obchody sú v oboch variantoch
  rovnaké (154, rovnaké dátumy aj smery; najväčší
  rozdiel veľkosti pozície 10,00 € zo sizing feedbacku).
- **Citlivostná analýza** (konštantný diferenciál,
  long platí 0–3 % p.a.): testovací výnos s rastúcim
  diferenciálom RASTIE (0,89 % → 1,17 % → 1,48 % →
  1,76 %), lebo short expozícia v notional-dňoch
  prevažuje — vyšší náklad na držanie pre long stranu
  výsledok nezhoršuje ani pri 3 % p.a.
- **Hodnotenie sa NEMENÍ:** aj so swapmi je výsledok
  kladný, ale nie presvedčivý (Sharpe testu 0,12,
  profit factor 1,10).
- **Obmedzenia modelu swapu** (zdokumentované v docstringu
  `swap.py` aj v reportoch, commit 5f9a1234):
  - Kalendárne noci vs. prax brokera: model účtuje každú
    noc podľa kalendárnych dní (ACT/360, víkend = 3 noci).
    Reálny retailový broker používa pravidlo trojitého
    swapu — zvyčajne v stredu (u niektorých brokerov
    v piatok) sa účtujú 3 noci naraz kvôli víkendovému
    vysporiadaniu T+2. Súčet za celý týždeň je v oboch
    prípadoch 7 nocí, ale rozdelenie po dňoch sa líši.
  - Čistý diferenciál bez marže brokera: reálny broker
    k diferenciálu pridáva maržu (klientovi platí menej
    a účtuje viac) a často aj fixný spread v pipoch.
    Základný variant (marža = 0) je optimistický prípad.
  - DFR a EFFR sú overnight sadzby, nie skutočné tom-next
    swapové sadzby brokera (tie odrážajú aj likviditu,
    funding a vlastné ocenenie brokera).
  - Model neúčtuje zmeny sadzieb počas dňa, sviatky pri
    value-date ani pevný čas rolloveru brokera
    (napr. 17:00 EST).
  - Záver: swap variant je realistická aproximácia —
    smer a rádová veľkosť nákladov sú správne, presné
    eurá nie sú zaručené.

## 4. Stratégia 2 — EUR/USD mean reversion (Bollinger)

Zdroj: `results/phase3_eurusd_meanreversion_report.md`
(commit f73d9114; opravy commit 5f9a1234).

- **Logika:** Bollingerove pásma SMA(20) ± 2σ
  (σ = výberová smerodajná odchýlka close, ddof=1).
  Vstup long pri zatvorení POD dolným pásmom, short pri
  zatvorení NAD horným pásmom — stávka na návrat ceny
  k priemeru, presný opak trendového SMA crossoveru.
  Výstup na strednom pásme (SMA20), stop 1,5× ATR(14)
  ako poistka proti trendu. Opačný signál počas otvorenej
  pozície ju uzavrie a otočí (reversal).
- **Parametre:** Bollinger SMA(20) ± 2σ, stop 1,5× ATR(14),
  riziko 0,25 % na obchod. Warm-up 20 riadkov, prvý
  platný signál 1999-01-29. Rovnaké limity a náklady ako
  stratégia 1 vrátane swap modelu, rovnaké dáta
  1999–2026 a hranica 2018-07-24.
- **Výsledky — variant so swapmi (primárny realistický
  variant):**

  | Metrika | Tréning so swapmi | Test so swapmi |
  |---|---|---|
  | Konečné equity (EUR) | 4 741,32 | 4 826,05 |
  | Celkový výnos (%) | −5,17 | +1,79 |
  | Sharpe | −0,26 | 0,20 |
  | Profit factor | 0,86 | 1,11 |
  | Win rate (%) | 44,07 | 49,29 |
  | Max drawdown (%) | 5,57 | 2,91 |
  | Počet obchodov | 270 | 140 |
  | Priemerná dĺžka držania (dni) | 9,6 | 9,2 |
  | Swap celkom (EUR) | −4,11 | −8,55 |

  Referencia bez swapov: tréning 4 744,96 € (−5,10 %),
  test 4 839,20 € (+1,99 %). Swap spolu −12,65 €.
  Obchody sú v oboch variantoch rovnaké (410, rovnaké
  dátumy aj smery; najväčší rozdiel veľkosti pozície
  10,00 €).
- **Konečné equity 4 826,05 € je POD počiatočným
  kapitálom 5 000 € — stratégia celkovo PRERÁBA.**
  Dôvody výstupu (celé obdobie, 410 obchodov): stop 217,
  target 187, gap_stop 5, end_of_data 1. Smery vyrovnané:
  205 long / 205 short. Stop je zasiahnutý častejšie než
  cieľ — cena sa k priemeru nevracia skôr, než zasiahne
  stop, častejšie, než by stratégia potrebovala. Swap má
  malý vplyv (−12,65 € celkom), lebo priemerné držanie
  je len 9,5 dňa.
- **Diagnostika režimu trhu (ADX(14) pri vstupe):**
  diagnostika, NIE filter — stratégia ako testovaná
  ŽIADNY filter nemá. ADX < 25 = netrendový (bočný) trh,
  ADX >= 25 = trendový trh. Hypotéza, že mean reversion
  funguje v bočnom trhu, sa NEPOTVRDILA — stratégia
  stráca v oboch režimoch (celé obdobie, so swapmi):

  | Režim | Počet obchodov | Win rate (%) | P&L obchodov (EUR) | Swap (EUR) | Celkové P&L (EUR) |
  |---|---|---|---|---|---|
  | ADX < 25 | 236 | 47,03 | −88,63 | −17,79 | −106,42 |
  | ADX >= 25 | 174 | 44,25 | −72,67 | +5,14 | −67,53 |
  | Celkom | 410 | 45,85 | −161,30 | −12,65 | −173,95 |

  V teste je trendový režim dokonca o niečo lepší než
  bočný (ADX >= 25: celkové P&L +51,23 €; ADX < 25:
  +33,50 €).
- **Nezávislá kontrola a opravy (commit 5f9a1234):**
  kontrola potvrdila, že stratégia nie je úspešná, a
  našla dve nedôslednosti na zdokumentovanie (bez zmeny
  parametrov a výsledkov):
  1. ADX diagnostika bola označená ako výsledok so
     swapmi, ale P&L v režimoch swap nezahŕňal.
     Oprava — možnosť B: presná atribúcia swapu podľa
     ADX režimu (swapová noha datovaná dňom t patrí
     obchodu otvorenému po zatvorení dňa t;
     vstup ≤ t < výstup). Overené: 410 obchodov,
     2 775 nôh, 0 nepriradených nôh; súčet swapov po
     režimoch sa rovná celkovému swapu (−12,65 €).
  2. Swap model používa kalendárne noci a čistý
     diferenciál bez marže brokera — obmedzenie je
     zdokumentované v docstringu `swap.py` aj v oboch
     reportoch (pozri sekciu 3).
- **Hodnotenie (z reportu):** v teste je o niečo lepšia
  než SMA na rovnakom období (Sharpe 0,20 vs 0,12),
  ale to ju nerobí dobrou. Tréning má profit factor 0,86
  a Sharpe −0,26; test je kladný len +1,79 % pri Sharpe
  0,20.
- **Stav: archivovaná ako neúspešný experiment, nie
  ako obchodná stratégia.** Potvrdené nezávislou
  kontrolou aj Radkom 23. decembra 2026.

## 5. Stratégia 3 — EUR/USD Donchian breakout (Turtle)

Zdroj: `results/phase3_eurusd_donchian_report.md`
(commit 241967e7).

- **Logika:** volatility breakout — cena prelomí kanál
  nedávnych extrémov a stratégia staví na pokračovanie
  trendu (presný opak mean reversion).
- **Vstup:** Donchian kanál 20 dní — long, keď denné
  zatvorenie prelomí najvyššie maximum za posledných
  20 dní; short, keď prelomí najnižšie minimum za
  posledných 20 dní. Signál po zatvorení, vstup na
  otvorení ďalšieho dňa.
- **Definícia kanála:** kanál tvoria extrémy
  PREDCHÁDZAJÚCICH N dní BEZ dňa t
  (rolling(N).max().shift(1)) — štandardná Turtle
  definícia. Keby sa do kanála počítalo aj High dňa t,
  long breakout by bol nemožný už z definície
  (Close(t) nikdy nie je nad High(t)). Signál v deň t
  používa zatvorenie dňa t a High/Low do dňa t−1 —
  žiadny lookahead. Prvý platný vstupný signál
  1999-02-01.
- **Výstup:** Donchian kanál 10 dní na opačnej strane
  (long vystúpi pri prelomení 10-dňového minima, short
  pri prelomení 10-dňového maxima), plus stop-loss
  2× ATR(14). Opačný 20-dňový breakout pozíciu otočí
  (reversal); opačný signál má prednosť pred 10-dňovým
  výstupom.
- **Parametre:** Donchian 20/10, stop 2× ATR(14),
  riziko 0,25 % na obchod. Stop 2× ATR je ZÁMERNÁ
  odchýlka od 1,5× ATR v stratégiách 1–2 (klasické
  Turtle pravidlo: breakout vstupuje na extréme a
  potrebuje priestor na bežný šum okolo breakoutovej
  úrovne). Rovnaké limity a náklady ako stratégie 1–2
  vrátane swap modelu od začiatku (oba varianty).
- **Walk-forward metodika (hlavný výsledok):**
  parametre sú FIXNÉ vopred z literatúry (Donchian
  20/10, stop 2× ATR) — žiadne prehľadávanie
  parametrov, žiadne ladenie. Spúšťa sa JEDNA spojitá
  simulácia 1999–2026 s fixnými parametrami a výsledky
  sa rozrežú na okná. OOS foldy s rozširujúcim sa
  trénovacím oknom: Fold 1 OOS 2007–2010, Fold 2 OOS
  2011–2014, Fold 3 OOS 2015–2018, Fold 4 OOS
  2019–2026. Hlavný výsledok = agregovaný OOS
  2007–2026 (zjednotenie foldov). Rozdelenie 70/30
  (hranica 2018-07-24) sa uvádza len na porovnanie so
  stratégiami 1–2 a je OZNAČENÉ ako už použité obdobie.

  > **POVINNÉ UPOZORNENIE: Nejde o klasický walk-forward
  > s priebežným prelaďovaním parametrov, ale o test
  > stability stratégie s fixnými parametrami.** Keďže sa
  > parametre nikde neprelaďujú a žiadny parameter sa
  > nevyberá podľa výsledkov, rozširujúce sa trénovacie
  > okno je len rozdelenie jednej spojitej simulácie na
  > vykazovanie — žiadne prelaďovanie ani opätovné
  > fitovanie sa v žiadnom folde nedeje.

  Atribúcia vo walk-forward oknách: fold sa meria
  z equity krivky (počiatočné equity = equity na konci
  posledného dňa PRED oknom); obchody sa počítajú
  podľa dátumu vstupu s celým P&L; swap sa pripisuje
  podľa dátumu účtovania. P&L obchodov foldu (+ swap)
  sa NEROVNÁ zmene equity foldu (obchody prechádzajúce
  cez hranice foldov). Overenie sčítavania: súčin
  (1 + výnos foldov) − 1 = agregovaný OOS výnos,
  súčet P&L aj swapov foldov = agregovaný OOS
  (všetky rozdiely 0,0000). Reset na hranici 70/30
  walk-forward čísla nemenil (max. rozdiel equity
  0,0000 €).
- **Predregistrované kritériá úspechu** (stanovené pred
  prvým behom, nemenné): stratégia je „sľubná" len ak
  agregovaný OOS Sharpe > 0,3 A profit factor > 1,2 A
  aspoň 3 zo 4 foldov sú kladné. Vyhodnotenie (oba
  varianty rovnako):
  1. Agregovaný OOS Sharpe > 0,3: hodnota **0,03** —
     **NESPLNENÉ**.
  2. Agregovaný OOS profit factor > 1,2: hodnota
     **1,02** — **NESPLNENÉ**.
  3. Aspoň 3 zo 4 foldov kladné: hodnota **1 zo 4** —
     **NESPLNENÉ**.
- **Výsledky — agregovaný OOS 2007–2026 (hlavný
  výsledok):**

  | Variant | Equity (EUR) | Výnos (%) | Sharpe | Profit factor | Win rate (%) | Max DD (%) | Obchody | Priem. držanie (dni) | Swap (EUR) |
  |---|---|---|---|---|---|---|---|---|---|
  | Bez swapov | 5 127,42 → 5 152,96 | +0,50 | 0,03 | 1,02 | 34,66 | 7,07 | 176 | 29,1 | 0 |
  | So swapmi | 5 142,20 → 5 175,33 | +0,64 | 0,03 | 1,02 | 34,66 | 6,95 | 176 | 29,1 | +7,27 |

  Foldy (bez swapov / so swapmi): Fold 1 (2007–2010)
  +3,70 % / +3,56 %, Sharpe 0,78 / 0,75, profit factor
  2,30, 30 obchodov — **jediný kladný fold** (kríza
  2007–2010, veľké trendy EUR/USD); Fold 2 (2011–2014)
  −0,66 % / −0,65 %, Sharpe −0,13, profit factor 1,18,
  36 obchodov; Fold 3 (2015–2018) −0,48 % / −0,45 %,
  Sharpe −0,10 / −0,09, profit factor 0,52, 35 obchodov;
  Fold 4 (2019–2026) −1,98 % / −1,74 %, Sharpe
  −0,21 / −0,19, profit factor 0,82, 75 obchodov.
- **Celé obdobie 1999–2026:** bez swapov 5 000 →
  5 152,96 € (+3,06 %, Sharpe 0,10, profit factor 1,10,
  max drawdown 7,07 %, 236 obchodov); so swapmi
  5 175,33 € (+3,51 %, Sharpe 0,11, profit factor 1,10,
  max drawdown 6,95 %, swap +20,98 €). Dôvody výstupu:
  target 122, stop 86, signál/reversal 24, gap_stop 3,
  end_of_data 1. Smery: 120 long / 116 short. Žiadne
  prekročenie limitov, žiadny halt.
- **Rozdelenie 70/30 (už použité obdobie, len na
  porovnanie):** bez swapov tréning 5 000 → 5 271,67 €
  (+5,43 %, Sharpe 0,24, profit factor 1,27, 157
  obchodov), test 5 271,67 → 5 152,96 € (−2,25 %,
  Sharpe −0,23, profit factor 0,77, 79 obchodov);
  so swapmi tréning 5 276,43 € (swap +3,88 €), test
  5 175,33 € (−1,92 %, Sharpe −0,19, profit factor
  0,78, swap +17,11 €).
- **Nezávislá kontrola commitu 241967e7** (5 záverov):
  1. Definícia Donchianovho kanála 20/10 s shift(1)
     je správna.
  2. Signály neobsahujú zjavný lookahead.
  3. Walk-forward rozdelenie jednej spojitej simulácie
     je metodicky správne pre testovanie stability
     stratégie s fixnými parametrami. V dokumentácii
     zostáva upozornenie, že nejde o klasický
     walk-forward s priebežným prelaďovaním.
  4. Súhlas s vyhodnotením predregistrovaných kritérií:
     stratégia nesplnila ani jedno z troch kritérií.
  5. Súhlas so záverom, že stratégia nie je sľubná.
  Kontrolór zároveň požiadal, aby sa už nespúšťalo
  ďalšie ladenie ani ďalšie testovanie tejto stratégie
  na rovnakom historickom období.
- **Stav: dokončený experiment, NIE obchodná stratégia
  vhodná na nasadenie. Žiadne ďalšie ladenie ani
  testovanie na rovnakom historickom období.**
  Schválené Radkom 23. decembra 2026.

## 6. Porovnávacia tabuľka troch stratégií na rovnakom teste 2018–2026 (so swapmi)

Zdroj: `results/phase3_eurusd_report.md` (commit 3392324d +
acae1914), `results/phase3_eurusd_meanreversion_report.md`
(commit f73d9114), `results/phase3_eurusd_donchian_report.md`
(commit 241967e7).

| Metrika (test 2018–2026, so swapmi) | SMA | Mean reversion | Donchian |
|---|---|---|---|
| Počiatočné equity testu (EUR) | 5 223,60 | 4 741,32 | 5 276,43 |
| Konečné equity (EUR) | 5 294,28 | 4 826,05 | 5 175,33 |
| Celkový výnos (%) | +1,35 | +1,79 | −1,92 |
| Sharpe | 0,12 | 0,20 | −0,19 |
| Profit factor | 1,10 | 1,11 | 0,78 |
| Win rate (%) | 28,30 | 49,29 | 36,71 |
| Max drawdown (%) | 3,25 | 2,91 | 5,05 |
| Počet obchodov | 53 | 140 | 79 |
| Swap celkom (EUR) | +24,11 | −8,55 | +17,11 |

> **Poznámka: test 2018–2026 bol použitý pri všetkých
> troch stratégiách, takže ide o porovnanie na už videnom
> období, nie o čerstvý test.** Každá stratégia má navyše
> iné počiatočné equity testu (svoje vlastné konečné
> equity tréningu), takže výnosy v percentách sú
> porovnateľné, ale absolútne equity nie. Donchian je na
> tomto období horší než obe predchádzajúce stratégie
> (test so swapmi: Donchian −1,92 %, SMA +1,35 %,
> MR +1,79 %; Sharpe −0,19 vs 0,12 vs 0,20). Ani jedna
> z troch stratégií nie je na tomto období presvedčivá.
> Mean reversion má síce najlepší test (+1,79 %,
> Sharpe 0,20), ale celkovo PRERÁBA — jej konečné
> equity 4 826,05 € je pod počiatočným kapitálom
> 5 000 €.

Pre úplnosť — celé obdobie 1999–2026 (so swapmi):
SMA 5 000 → 5 294,28 €; mean reversion 5 000 →
4 826,05 €; Donchian 5 000 → 5 175,33 €.

> **Oprava po nezávislej kontrole súhrnu (23. decembra 2026):**
> kontrola našla v porovnávacej tabuľke jednu chybu —
> počiatočné equity testu SMA so swapmi bolo uvedené
> 5 243,89 € (to je konečné equity tréningu BEZ swapov),
> správne je **5 223,60 €** (konečné equity tréningu SO
> swapmi, zdroj: `results/phase3_eurusd_report.md`,
> riadok 221). Výnos testu +1,35 % bol uvedený správne
> (5 294,28 / 5 223,60 − 1 = +1,35 %); chybná bola len
> bunka počiatočného equity. Pri oprave bola nájdená
> a opravená aj druhá chyba rovnakého druhu v riadku
> pod tabuľkou: celé obdobie SMA so swapmi bolo uvedené
> „5 223,60 → 5 294,28 €", správne je
> **„5 000 → 5 294,28 €"** (počiatočný kapitál 5 000 €).
> Po oprave boli všetky čísla porovnávacej tabuľky
> znovu skontrolované proti zdrojovým reportom:
> výnosy (+1,35 % / +1,79 % / −1,92 %) sedia s opravenými
> počiatočnými equity. Pôvodná kontrola čísel pri tvorbe
> súhrnu (20 hodnôt, 0 nezrovnalostí) túto chybu
> nezachytila, lebo porovnávala len konečné equity.

## 7. Záver fázy 3

Zdroj: všetky reporty fázy 3 (commity 3392324d, acae1914,
f73d9114, 5f9a1234, 241967e7).

- **Všetky tri stratégie EUR/USD sú neúspešné ako
  obchodné stratégie:**
  - SMA(20/50): kladná, ale nepresvedčivá (test +1,35 %,
    Sharpe 0,12) — dokončená referenčná stratégia, nie
    na nasadenie.
  - Mean reversion (Bollinger): celkovo prerába
    (konečné equity pod počiatočným kapitálom) —
    archivovaná ako neúspešný experiment.
  - Donchian breakout: nesplnila ani jedno z troch
    predregistrovaných kritérií (agregovaný OOS Sharpe
    0,03, profit factor 1,02, 1 zo 4 foldov kladných) —
    dokončený experiment, nie na nasadenie, bez ďalšieho
    ladenia a testovania na rovnakom období.
- **Fáza 2 (XAU/USD, commit e5ce03fa) zostáva jedinou
  kladnou stratégiou projektu:** long-only SMA(20)/SMA(50),
  stop 1,5× ATR, dáta od 1970-01-01. Tréning 5 000 →
  5 534,39 € (+10,69 %, Sharpe 0,17, profit factor 1,46,
  114 obchodov, max drawdown 6,93 %); test 5 534,39 →
  6 097,18 € (+10,17 %, Sharpe 0,34, profit factor 2,35,
  44 obchodov, max drawdown 4,63 %, win rate 25 %).
  Testovacie obdobie XAU/USD je 2010-02-02 – 2026-12-23,
  takže porovnanie s EUR/USD stratégiami (test
  2018–2026) je orientačné, nie head-to-head na rovnakých
  dátumoch.
- **Poctivé počítanie pokusov:** tri stratégie na
  prekrývajúcich sa dátach EUR/USD 1999–2026. Šanca, že
  aspoň jedna z troch stratégií vyzerá dobre náhodou, je
  vyššia než pri jednej stratégii — aj keby každá bola
  len náhodný šum. V tomto prípade je to akademické:
  ani jedna z troch nie je presvedčivá ani bez korekcie
  na počet pokusov.
- **Výskum troch stratégií EUR/USD je týmto súhrnom
  uzavretý.** Rozhodnuté Radkom 23. decembra 2026.

## 8. Ďalší smer projektu

Ďalší smer projektu bude **nezávislá validácia stratégie
XAU/USD z fázy 2**. Zatiaľ bez zmeny stratégie, bez živého
obchodovania a bez brokera. Detaily validácie zatiaľ nie
sú zadané ani navrhnuté — táto sekcia je len záznam
rozhodnutia, nie návrh ani implementácia.

## 9. Register súborov fázy 3

### Stratégie a spoločný kód

| Súbor | Obsah | Commit |
|---|---|---|
| `strategy_eurusd.py` | Stratégia 1: SMA(20/50) crossover | 3392324d |
| `backtest_eurusd.py` | Backtest engine pre EUR/USD stratégie (rozšírený aditívne pre mean reversion a Donchian) | 3392324d, acae1914, f73d9114 |
| `strategy_meanreversion.py` | Stratégia 2: Bollinger mean reversion + ADX diagnostika | f73d9114, 5f9a1234 |
| `strategy_donchian.py` | Stratégia 3: Donchian breakout 20/10 | 241967e7 |
| `swap.py` | Swap model (ECB DFR + Fed EFFR), atribúcia swapových nôh, text obmedzení modelu | acae1914, 5f9a1234 |
| `indicators.py`, `metrics.py`, `data_loader.py` | Znovu použité z fázy 2, bez zmien v stratégiách | — |

### Konfigurácie a runnery

| Súbor | Obsah | Commit |
|---|---|---|
| `config_phase3_eurusd.json` | Konfigurácia stratégie 1 | 3392324d |
| `config_phase3_eurusd_swap.json` | Konfigurácia variantu so swapmi (stratégia 1) | acae1914 |
| `config_phase3_meanreversion.json` | Konfigurácia stratégie 2 | f73d9114 |
| `config_phase3_donchian.json` | Konfigurácia stratégie 3 | 241967e7 |
| `run_phase3_eurusd.py` | Beh stratégie 1 | 3392324d, acae1914 |
| `run_phase3_eurusd_swap.py` | Beh variantu so swapmi (stratégia 1) | acae1914, 5f9a1234 |
| `run_phase3_meanreversion.py` | Beh stratégie 2 | f73d9114, 5f9a1234 |
| `run_phase3_donchian.py` | Beh stratégie 3 (walk-forward) | 241967e7 |

### Dáta

| Súbor | Obsah |
|---|---|
| `data/eurusd_daily.csv` | EUR/USD denné, 1950-11-02 – 2026-12-23 (19 383 riadkov; použité od 1999-01-04, 7 254 riadkov) |
| `data/ecb_rate.csv` | ECB deposit facility rate, denné 1999–2026 |
| `data/fed_rate.csv` | Effective federal funds rate (FRED DFF), denné 1999–2026 |

### Testy

| Súbor | Obsah | Commit |
|---|---|---|
| `tests/test_phase3_eurusd.py` | Testy stratégie 1 (20 testov) | 3392324d |
| `tests/test_phase3_swap.py` | Testy swap modelu | acae1914 |
| `tests/test_phase3_meanreversion.py` | Testy stratégie 2 (27 testov) | f73d9114 |
| `tests/test_phase3_fixes4.py` | Testy opráv z kontroly (14 testov: atribúcia swapu, obmedzenia modelu) | 5f9a1234 |
| `tests/test_phase3_donchian.py` | Testy stratégie 3 (34 testov) | 241967e7 |

**Stav testov: 150/150 prechádza**
(`python3 -m unittest discover -s tests -v` — 42 testov
fázy 2 + 108 testov fázy 3).

### Reporty

| Súbor | Obsah | Commit |
|---|---|---|
| `results/phase3_eurusd_report.md` | Report stratégie 1 + swap doplnenie | 3392324d, acae1914, 5f9a1234 |
| `results/phase3_eurusd_meanreversion_report.md` | Report stratégie 2 | f73d9114, 5f9a1234 |
| `results/phase3_eurusd_donchian_report.md` | Report stratégie 3 (walk-forward) | 241967e7 |
| `results/phase3_summary.md` | Tento súhrn — uzatvorenie fázy 3 | (nový súbor, na push) |
| `results/phase2_report.md` | Report fázy 2 (len na porovnanie) | e5ce03fa |

### Commity fázy 3 (vetva `feature/bootstrap-core`)

| Commit | Obsah |
|---|---|
| 3392324d | Stratégia 1: EUR/USD SMA(20/50) |
| acae1914 | Swap doplnenie (reálne sadzby ECB DFR + Fed EFFR) |
| f73d9114 | Stratégia 2: EUR/USD mean reversion (Bollinger) |
| 5f9a1234 | Opravy z nezávislej kontroly: ADX atribúcia swapu, obmedzenia swap modelu |
| 241967e7 | Stratégia 3: EUR/USD Donchian breakout (walk-forward) |

### Čo sa vo fáze 3 nemenilo

- `main.py` — nezmenený počas celej fázy 3 (git blob
  sha1 `f4582b03bf5b2f51fd65412be532166fc5c4c889`,
  overený pred aj po každom kroku).
- Bezpečnostné limity z fázy 1 (riziko 0,25 %, denný
  limit 1 %, varovný drawdown 5 %, maximálny 8 %) —
  nemenné, obchodovanie vypnuté.
- Súbory fázy 2 — nedotknuté; backtest fázy 2 sa po
  každom kroku reprodukuje presne (5 534,39 /
  6 097,18 €).
- Pôvodné výsledky uzavretých experimentov — nemenné;
  opravy z kontroly (commit 5f9a1234) menili len
  označenie a dokumentáciu, nie čísla stratégií.
