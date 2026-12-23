# Validačný plán — stratégia XAU/USD z fázy 2 (verzia 2.1.3)

**Stav:** PLÁN v2.1.3 (nie implementácia). Vypracované 23. decembra 2026
na Radkov príkaz, ako šiesta verzia plánu — verzia 2.1.3 = verzia 2.1.2
(`results/phase2_validation_plan_v2_1_2.md`, commit `8fecbecc`)
+ 3 cielené spresnenia z nezávislej kontroly verzie 2.1.2.
Verzie 1, 2, 2.1, 2.1.1 aj 2.1.2 zostávajú nedotknuté — tento dokument ich
nenahrádza v histórii, ale je novou, platnou verziou plánu.
Implementácia validácie začne až po Radkovom schválení tejto
verzie 2.1.3 a po ďalšej nezávislej kontrole tejto verzie.

**Predmet:** long-only SMA(20)/SMA(50) crossover na spotovom zlate
XAU/USD, uzavretá fáza 2, commit `e5ce03fa`. Detail:
`results/phase2_report.md`, konfigurácia: `config_phase2.json`.

**Žiadne živé obchodovanie, žiadny broker, žiadne API kľúče.**
Tento dokument nič nemení na stratégii, parametroch ani výsledkoch.

## Zoznam zmien voči v2.1.1 (3 cielené opravy z nezávislej kontroly plánu v2.1.1)

1. **Theil-Sen blokový bootstrap** — sekcia 2, krok 3: starý
   postup (náhodné spájanie blokov dvojíc (čas, pomer) s novým
   súvislým časovým indexom) je NAHRADENÝ blokovým bootstrapom
   detrendovaných rezíduí: odhad trendu, rezíduá, prevzorkovanie
   rezíduí v blokoch po 20 dňoch, pripočítanie k pôvodnej
   trendovej línii na pôvodnom časovom indexe, nanovo
   Theil-Senov sklon pri každom z 10 000 opakovaní.
2. **Štatistická sila — jednotky** — úvod a časť 7f: výslovne
   doplnený prevod dennej SE na anualizovanú SE
   (SE_annual = SE_daily × √252) pred výpočtom sily;
   ilustračný výpočet skontrolovaný a zosúladený
   (SE_daily ≈ 0,0151 → SE_annual ≈ 0,24, sila ≈ 0,35).
3. **DSR a závislosť stratégií** — sekcia 7, bod (d): tvrdenie,
   že nominálne N = 4 je automaticky konzervatívne, je
   UPRAVENÉ — N = 4 je nominálny počet pokusov a závislosť
   stratégií je obmedzením interpretácie DSR; prah DSR 0,95
   ani ostatné kritériá sa nemenia.

## Zoznam zmien voči v2.1.2 (3 cielené spresnenia z nezávislej kontroly plánu v2.1.2)

1. **Theil-Sen bootstrap — centrovanie rezíduí** — sekcia 2,
   krok 3: pred blokovým prevzorkovaním sa rezíduá centrujú
   (εᶜ_t = ε_t − mean(ε)); pri 10 000 bootstrapových
   opakovaniach sa používajú centrované rezíduá.
2. **HAC rozptyl — smer** — sekcia 7, bod (d): opravené
   tvrdenie, že HAC rozptyl musí byť pri autokorelácii
   väčší než IID rozptyl; skutočný HAC rozptyl môže byť
   vyšší alebo nižší a jeho smer sa určí až z dát.
3. **DSR a nedostatočné dôkazy — rozhodovacie pravidlo pre 7d**
   — kritérium 7d, riadok 7d v tabuľke, pravidlo v úvode
   aj v časti 7f: DSR ≥ 0,95 je podmienka úspechu,
   DSR < 0,95 znamená nesplnenie kritéria DSR; DSR (7d)
   a permutačná p-hodnota (7c) sú samostatné kritériá;
   spúšťač nízkej sily nepremieňa DSR < 0,95 na úspech.

## Zoznam zmien voči v2.1 (5 cielených opráv z nezávislej kontroly plánu v2.1)

1. **DSR — autokorelačne robustný odhad rozptylu Sharpe** — sekcia 7,
   bod (d): náhrada T za T_eff NIE JE to isté ako Lo (2002);
   implementovaná korektná GMM/delta metóda s Newey-West HAC
   odhadom dlhodobej kovariančnej matice momentového vektora
   (lag 20); IID vzorec je jej špeciálnym prípadom; prah DSR
   0,95 sa nemení.
2. **Nízka štatistická sila — rozsah spúšťača** — úvod a časť 7f:
   podmienený spúšťač (c) sa vzťahuje len na kontroly založené
   na Sharpe (7b, 7c, 7d); sila pre Sharpe nerozhoduje o
   bootstrapovom intervale celkového výnosu (7a) ani o inej
   metrike.
3. **Rozhodovacia tabuľka** — sekcia 8, riadok 2a: doplnená
   alternatívna podmienka zo sekcie 2 (CI obsahuje 0 ALEBO
   |sklon| < 0,01 % za rok).
4. **Sekcia 5** — opravený chybný odkaz na kritérium 5b pri
   pravidle malej vzorky na správne označenie 5d.
5. **Theil-Sen** — sekcia 2, krok 3: presný popis konštrukcie
   blokového bootstrapového intervala trendu (bloky dvojíc
   (čas, pomer), časový index 1..n v prevzorkovanom poradí).

## Zoznam zmien voči v2 (10 povinných opráv z nezávislej kontroly — prevzaté z v2.1 bez zmeny)

1. **DSR — jednotky Sharpe** — sekcia 7: vo vzorci sa používa
   DENNÝ Sharpe (0,34 / √252 ≈ 0,0214), nie anualizovaný;
   variant T = 44 obchodov dosadený do vzorca pre denný Sharpe
   je ODSTRÁNENÝ; efektívna vzorka sa zohľadňuje korekciou
   T_eff na autokoreláciu denných výnosov.
2. **Buy & Hold** — sekcia 3: odstránené výpočty „výnos /
   priemerná expozícia" a „B&H výnos × expozícia"; namiesto
   toho DENNÝ benchmark s konštantným podielom w v zlate
   (w = priemerná expozícia stratégie) a zvyškom v hotovosti.
3. **Top 3 obchody** — sekcia 5: kontrafaktuál „bez top 3" je
   NOVÝ KONTINUÁLNY PREPOČET s preskočenými vstupmi
   a nanovo dimenzovanými pozíciami; dekádové P&L podľa
   denného príspevku do equity (mark-to-market).
4. **Permutačný model** — sekcia 7: p-hodnota
   p = (k + 1) / (B + 1), B = 10 000 platných behov; presné
   pravidlá pre platné a zahodené simulácie.
5. **Nedostatočné dôkazy** — úvod a časť 7f: pravidlo
   ZJEDNOTENÉ do doslovne rovnakého znenia; presná definícia
   štatistickej sily, primárnej hypotézy, minimálneho efektu
   (anualizovaný Sharpe ≥ 0,3) a hladiny významnosti (α = 0,05).
6. **Náklady držania** — sekcia 4: ETF TER a CFD financovanie
   sa počítajú zo SKUTOČNÝCH KALENDÁRNYCH DNÍ držania
   vrátane víkendov a sviatkov.
7. **Kontinuálny risk test** — sekcia 1, kritérium 1c: v
   kontinuálnom behu nesmie byť dosiahnutý drawdown halt 8 %.
8. **Audit dát** — sekcia 2: trend pomeru Stooq/LBMA robustnou
   metódou (Theil-Sen + blokový bootstrap CI); IQR presne
   definované.
9. **Vstupy nezávislého prepočtu** — sekcia 1: výslovne doplnený
   DENNÝ equity/position ledger s likvidačnou hodnotou, nielen
   zoznam uzavretých obchodov.
10. **Rozhodovacia tabuľka** — sekcia 8: zosúladenie všetkých
    nových kritérií s tabuľkou; jednoznačné jednotky
    (percentuálny bod = p. b. pre rozdiely percent).

**Zmena formulácie cieľa (platí pre celý dokument, prevzaté
z v2 bez zmeny):**
validácia **nemôže dokázať, že výsledok nie je náhoda**.
Jej úlohou je **posúdiť, či historické dôkazy podporujú
existenciu stabilnej obchodnej výhody**. V tomto dokumente sa
nikde nepoužíva formulácia „dokázať, že to nie je náhoda"
ani jej ekvivalenty — kde v1 takú formuláciu mala, v2 ju
nahrádza novou.

## Úvod — cieľ, rozsah, čo validácia NIE je

**Cieľ (verzia 2):** nezávisle posúdiť, či historické dôkazy
podporujú existenciu stabilnej obchodnej výhody stratégie
XAU/USD z fázy 2. Konkrétne: či sú výpočty správne, dáta
správne, výsledok robustný voči nákladom a parametrom,
porovnateľný s pasívnymi benchmarkami a štatisticky
podložený vzhľadom na počet pokusov, ktoré projekt urobil.
Validácia stratégiu NEMENÍ — ak dôkazy výhodu nepodporujú,
stratégia sa odmietne, nie sa doladí.

**Rozsah:** 8 častí v pevnom poradí (1 → 8). Každá časť má
predregistrované kritériá úspechu stanovené v tomto pláne
PRED prvým behom. Kritériá sa po zhliadnutí výsledkov nemenia.
Rozhodnutie (časť 8) sa robí raz, na základe týchto kritérií.

**Pravidlo o nedostatočných dôkazoch (Zmena voči v2 č. 5,
platí pre celý plán) — doslovné znenie, rovnaké aj v časti 7f:**

**Pravidlo o nedostatočných dôkazoch:** ak niektorá štatistická
kontrola nemá dostatočnú vzorku alebo spoľahlivý výsledok,
označí sa ako **NESPLNENÁ / NEDOSTATOČNÉ DÔKAZY**, nie ako
úspešná, a počíta sa ako blokujúce zlyhanie. Primárna hypotéza:
H0: stratégia nemá výhodu (anualizovaný Sharpe ≤ 0);
H1: anualizovaný Sharpe > 0. Minimálny ekonomicky významný
efekt (predregistrovaný): anualizovaný Sharpe ≥ 0,3 —
rovnaký prah, aký projekt používa ako hranicu „sľubnej"
stratégie (predregistrované kritériá fázy 3, Donchian);
efekt sa nevyberá dodatočne podľa výsledkov. Hladina
významnosti: α = 0,05 (jednostranný test). Štatistická sila
sa počíta ako sila testu na detekciu minimálneho efektu
δ = 0,3 pri α = 0,05: sila = Φ(δ/SE − z_{1−α}), kde SE je
štandardná chyba odhadu Sharpe podľa Lo (2002) — delta-metóda
(GMM) s Newey-West HAC odhadom dlhodobej kovariančnej matice
momentového vektora (rovnaká metodika ako pri DSR v časti 7,
bod (d)), z_{1−α} = 1,645. **PREVOD JEDNOTIEK (Zmena voči
v2.1.1 č. 2):** minimálny efekt δ = 0,3 je ANUALIZOVANÝ
Sharpe, zatiaľ čo GMM/HAC rozptyl v časti 7, bod (d), je
v DENNÝCH jednotkách. Pred výpočtom sily sa preto denná SE
prevedie na anualizovanú SE: SE_annual = SE_daily × √252.
Až potom sa použije Φ(0,3 / SE_annual − 1,645). Operačné
spúšťače:
(a) počet pozorovaní pod vopred stanoveným minimom pre danú
kontrolu (napr. bootstrap na menej než 30 obchodoch);
(b) 95 % interval spoľahlivosti je širší než dvojnásobok
bodového odhadu (|šírka CI| > 2 × |odhad|) a zároveň obsahuje
aj výrazne kladné, aj výrazne záporné hodnoty; (c) kontrola
NEDOSIAHNE významnosť (p ≥ 0,05 alebo CI obsahuje 0)
A ZÁROVEŇ štatistická sila na detekciu minimálneho efektu 0,3
je pod 0,8 — vtedy výsledok nerozlišuje „žiadna výhoda" od
„výhoda prítomná, ale nezistená". Významný výsledok
(p < 0,05) sa nízkou ex ante silou neruší — jeho
dôveryhodnosť pri výbere spomedzi viacerých stratégií
posudzuje DSR (časť 7, bod (d)). Toto pravidlo sa aplikuje
v každej štatistickej časti (5, 6, 7) a je riadkom
v rozhodovacej tabuľke (časť 8).

**Rozhodovacie pravidlo pre 7d a zosúladenie so spúšťačom
sily (Zmena voči v2.1.2 č. 3):** DSR ≥ 0,95 je PODMIENKA
ÚSPECHU kritéria 7d; DSR < 0,95 znamená NESPLNENIE
kritéria 7d (blokujúce zlyhanie). DSR (7d) a permutačná
p-hodnota (7c) sú SAMOSTATNÉ kritériá, každé sa posudzuje
podľa vlastného prahu: DSR ≥ 0,95 nenahrádza zlyhanú
p-hodnotu (7c) a naopak, p < 0,05 nenahrádza DSR < 0,95.
Spúšťač nízkej štatistickej sily (c) nepremieňa
DSR < 0,95 na úspech — verdict 7d určuje výlučne prah
DSR — a DSR ≥ 0,95 neospravedlňuje nízku silu inde
(nesignifikantný výsledok 7b alebo 7c pri nízkej sile
zostáva nedostatočným dôkazom aj vtedy, keď 7d prejde).
Nesignifikantný výsledok pri nízkej sile znamená
NEDOSTATOČNÉ DÔKAZY — nie úspech a nie dôkaz, že
stratégia výhodu nemá; je to blokujúce zlyhanie
(kritérium zostáva nesplnené), nie zamietnutie
stratégie ako takej.

**Rozsah spúšťača (c) — Zmena voči v2.1 č. 2; rozsah pre 7d
  spresnený vo v2.1.3 (Zmena voči v2.1.2 č. 3):** podmienený
  spúšťač (c) sa vzťahuje LEN na kontroly, ktorých sila bola
  vypočítaná pre danú metriku — v tomto pláne sú to kontroly
  založené na Sharpe: blokový bootstrap CI Sharpe (7b)
  a permutačný model (7c), s minimálnym efektom
  anualizovaný Sharpe ≥ 0,3. Pre DSR (7d) sa spúšťač (c)
  ako mechanizmus meniaci verdict NEUPLATŇUJE: verdict 7d
  určuje výlučne prah DSR (DSR ≥ 0,95 úspech, DSR < 0,95
  nesplnenie kritéria) a nízka sila ho nemení ani jedným
  smerom. Sila vypočítaná pre Sharpe NESMIE
  automaticky rozhodovať o bootstrapovom intervale celkového
  výnosu (7a) ani o inej metrike (stabilita v dekádach
  a koncentrácia v časti 5, citlivosť parametrov v časti 6) —
  pre 7a platia spúšťače (a) a (b) (vzorka, šírka CI), nie (c).
  Ak sa má pravidlo v budúcnosti aplikovať na inú metriku,
  treba pre ňu vopred (pred prvým behom) definovať vlastný
  výpočet sily a vlastný minimálny efekt; v tejto verzii plánu
  taký výpočet pre inú metriku neexistuje. Princíp zostáva:
  nízka sila sama osebe neruší významný výsledok, ale
  nesignifikantný výsledok pri nízkej sile znamená nedostatočné
  dôkazy — len tam, kde bola sila pre danú metriku vypočítaná.

> Ilustračný výpočet sily (nie je to výsledok validácie,
> len ukážka toho, čo pravidlo znamená): pri T = 4 362
> denných výnosoch a i.i.d. predpoklade je SE_daily
> ≈ 0,0151 (Var(SR̂) ≈ 0,0002293), takže po prevode
> SE_annual = SE_daily × √252 ≈ 0,0151 × 15,8745 ≈ 0,24
> a sila na detekciu minimálneho efektu 0,3 je
> Φ(0,3 / 0,24 − 1,645) = Φ(−0,40) ≈ 0,35 — teda pod 0,8.
> Testový segment je preto na
> detekciu efektu 0,3 ex ante slabo vybavený; nesignifikantný
> výsledok na teste sám osebe nevylučuje výhodu 0,3
> a označí sa ako nedostatočný dôkaz (spúšťač (c)).

**Čo validácia NIE je:**
- Nie je to ladenie parametrov ani hľadanie lepšej stratégie.
- Nie je to súhlas s reálnym obchodovaním ani s nasadením peňazí.
- Nie je to nový backtest s inými parametrami.
- Nie je to živé obchodovanie ani pripojenie brokera.
- Nie je to dôkaz, že výsledok nie je náhoda — taký dôkaz
  z historických dát neexistuje; validácia len posudzuje
  silu historických dôkazov.

> **POVINNÉ UPOZORNENIE — testovacie obdobie už poznáme.**
> Testovacie obdobie je **2010-02-02 až 2026-12-23** (hranica
> train/test je prvý testovací deň **2010-02-02**; tréning je
> 1970-01-05 až 2010-02-01). Toto obdobie už poznáme — stratégia
> na ňom bola vyhodnotená a výsledok (+10,17 %) je známy.
> **Ďalšie rozdelenie TÝCHTO dát (dekády, kĺzavé okná, podskupiny
> obchodov) NIE JE nový nezávislý test** — je to len popis
> stability na už videných dátach. Skutočne nový nezávislý test
> vyžaduje budúce dáta po 23. decembri 2026 (papierové sledovanie
> s živými dátami — pozri záver plánu) alebo iný trh. Toto
> upozornenie platí pre celý plán, najmä pre časti 5 a 6.

**Poznámka k číslam:** v zadaní plánu v1 sa objavili dve
zastarané hodnoty z predchádzajúceho behu (commit `6a375cdd`):
hranica 2009-10-23 a profit factor testu 2,34. Autoritatívne sú
hodnoty z `results/phase2_report.md` pri commite `e5ce03fa`:
**hranica 2010-02-02, profit factor testu 2,35.** Celý plán
používa hodnoty z reportu; zoznam je v prílohe A.

**Referenčné čísla fázy 2 (zdroj: `results/phase2_report.md`,
`config_phase2.json`, commit `e5ce03fa`):**

| Položka | Hodnota |
|---|---|
| Stratégia | long-only SMA(20)/SMA(50) crossover, XAU/USD spot |
| Stop-loss | 1,5× ATR(14) |
| Riziko na obchod | 0,25 % kapitálu |
| Kapitál | 5 000 € |
| Náklady | spread 0,35 USD/oz, sklz 0,10 USD/oz na stranu, komisia 0 |
| Limity | max drawdown 8 % (halt do konca úseku), denný limit straty 1 % (pauza nových vstupov; nezaručuje maximálnu dennú stratu 1 %) |
| Dáta XAU/USD | Stooq, `data/xauusd_daily.csv`, denné obdobie od 1970-01-01 (prvý riadok 1970-01-05), 14 540 riadkov po FX joine |
| Dáta EUR/USD | Stooq, `data/eurusd_daily.csv`, 1950-11-02 až 2026-12-23, 19 383 riadkov |
| FX join | backward as-of, max povolený vek 10 dní, max skutočne použitý vek 4 dni, 0 vynechaných dátumov |
| Hranica train/test | prvý testovací deň 2010-02-02 |
| Tréning | 1970-01-05 až 2010-02-01, 10 178 dní, 5 000 → 5 534,39 € (+10,69 %, CAGR 0,25 %, 114 obchodov, win rate 20,18 %, profit factor 1,46, max drawdown 6,93 %, Sharpe 0,17) |
| Test | 2010-02-02 až 2026-12-23, 4 362 dní, 5 534,39 → 6 097,18 € (+10,17 %, CAGR 0,58 %, 44 obchodov, win rate 25,00 %, profit factor 2,35, max drawdown 4,63 %, Sharpe 0,34) |
| Dôvody výstupu (test) | signal 17, stop 27, gap_stop 0 |
| Prekročenia denného limitu | tréning 4× (1974-02-28 −1,11 %, 1979-10-11 −1,07 %, 1980-01-25 −1,72 %, 1993-08-05 −1,76 %), test 1× (2026-01-30 −1,98 %), žiadny drawdown halt |
| Testy | 42/42 prechádzajú |
| Predchádzajúce kontroly | 3 kolá nezávislej kontroly ChatGPT s opravami (commity `604c671f`, `6a375cdd`, `e5ce03fa`) |

**Metodika metrík (zdroj: `metrics.py`, `results/phase2_report.md`
— platí pre celý plán vrátane bootstrapu a nulového modelu):**
Sharpe sa počíta z denných výnosov obchodných dní,
r_i = equity[i] / equity[i−1] − 1, ako
Sharpe = (mean(r) − rf/252) / std(r, ddof=1) × √252,
kde rf = 0,0 (podľa `config_phase2.json`), 252 je štandardný
počet obchodných dní v roku; žiadny forward-fill na kalendárne
dni, žiadne umelo vytvorené denné výnosy. CAGR je
(final/initial)^(1/roky) − 1, kde roky = počet kalendárnych
dní / 365,25. Max drawdown je najväčší pokles od bežiaceho
maxima (peak) equity krivky. Všade, kde plán hovorí „Sharpe",
myslí sa tento Sharpe — vrátane intervalov spoľahlivosti
a nulového modelu v časti 7.

---

## 1. Nezávislá kontrola zdrojového kódu a výpočtov

> **Zmena voči v1:** nový kontrolný bod — kontinuálny prepočet
> bez resetu rizikových limitov na hranici (bod 4 postupu
> a nové kritérium 1c). Ostatné body sú prevzaté z v1 bez zmeny.

**CIEĽ:** druhý nezávislý kontrolór (ChatGPT cez Radka, rovnako ako
doteraz) prečíta kód pri commite `e5ce03fa` a potvrdí, že logika
a výpočty robia to, čo tvrdí report — alebo nájde chyby skôr,
než sa na výsledkoch čokoľvek stavia. Súčasťou je overenie,
či reset rizikových limitov na hranici testu neulahčil.

**VSTUPY:**
- Kód pri commite `e5ce03fa`: `strategy.py`, `backtest.py`,
  `indicators.py`, `data_loader.py`, `metrics.py`, `report.py`,
  `run_phase2.py`, `config_phase2.json`.
- `results/phase2_report.md` (tvrdenia, ktoré sa majú overiť).
- Zoznam obchodov z behu (vstup, výstup, veľkosť, P&L v EUR aj USD,
  dôvod výstupu) — ako vstup pre nezávislé prepočítanie.
- **Denný equity/position ledger s likvidačnou hodnotou
  (Zmena voči v2 č. 9) — ako vstup pre nezávislé prepočítanie:**
  pre každý obchodný deň obdobia: equity na zatvorení
  (likvidačná hodnota vrátane všetkých nákladov), veľkosť
  otvorenej pozície v unciach (0, ak žiadna), vstupná cena
  otvorenej pozície, nerealizované P&L otvorenej pozície
  v EUR, naakumulované náklady k danému dňu (zaplatený spread,
  sklz a komisia spolu, v EUR). Ledger sa vytvorí z behu pri
  commite `e5ce03fa` (z dennej equity krivky a zoznamu obchodov)
  ako samostatný artefakt validácie; samotný zoznam uzavretých
  obchodov NESTAČÍ, pretože neobsahuje denný priebeh equity,
  nerealizované P&L ani presný okamih vzniku nákladov. Ledger
  sa používa aj v častiach 3 (expozícia), 4 (kalendárne dni
  držania) a 5 (denné príspevky do equity).

**POSTUP:**
1. Kontrolór prečíta každý súbor a ku každému bodu nižšie napíše,
   či kód robí to, čo tvrdí report, a kde presne (názov súboru,
   funkcia, riadok).
2. Kontrolné body:
   - Signál: crossover SMA(20)/SMA(50) vyhodnotený až po zatvorení
     sviečky dňa t; vstup najskôr na otvorení dňa t+1; žiadny
     lookahead (žiadny indikátor ani signál nepoužíva dáta po dni t).
   - Veľkosť pozície: cost-aware sizing — plánovaná strata pri
     normálnom zásahu stopu vrátane spreadu, sklzu aj komisie sa
     rovná riziku 0,25 % kapitálu; min. 0,01 oz, krok 0,01 oz.
   - Stop: 1,5× ATR(14) od vstupu; gap cez stop sa vykoná za open
     dňa (horšia cena), nie za ideálnu cenu stopu.
   - Equity: likvidačná hodnota otvorenej pozície vrátane všetkých
     nákladov (nie len close cena × veľkosť).
   - FX as-of join: každý XAU dátum dostane len predchádzajúci kurz
     EUR/USD, nikdy budúci; max povolený vek 10 dní.
   - Dáta: indikátory SMA/ATR aj signály len z dennej série od
     cutoffu 1970-01-01; warm-up 50 riadkov; skoršie kvartálne
     a mesačné dáta sa nepoužívajú ani na warm-up.
   - Sharpe: z denných výnosov obchodných dní, √252, rf = 0, bez
     forward-fillu na kalendárne dni (presný vzorec je v úvode
     tohto plánu, časť „Metodika metrík").
   - CAGR: z kalendárnych rokov a skutočného počtu pozorovaní.
   - Cezhraničný obchod: P&L rozdelené podľa hranice 2010-02-02;
     test nesie len časť po hranici; pre + po = celé v EUR aj USD.
   - Limity: max drawdown 8 % zastaví obchodovanie do konca úseku;
     denný limit 1 % dá pauzu nových vstupov na ďalší deň; oba sa
     vyhodnocujú v každom úseku zvlášť (peak, halt aj pauza sa na
     hranici resetujú) — kontrolór OVERÍ, že kód tento reset
     naozaj robí tak, ako tvrdí report.
3. Kontrolór nezávisle prepočíta zo zoznamu obchodov (BEZ použitia
   pôvodného kódu, vlastným výpočtom — napr. v tabuľke alebo
   v samostatnom skripte, ktorý nepoužíva `backtest.py` ani
   `metrics.py`): konečné equity tréningu a testu, celkový výnos,
   CAGR, Sharpe, profit factor, win rate, max drawdown, počet
   obchodov a priemernú dĺžku držania.
4. **Kontinuálny prepočet bez resetu (nové vo v2).** Pôvodný
   report pri `e5ce03fa` na hranici resetuje drawdown peak aj
   stav halt/pauzy: „Peak pre drawdown sa na hranici resetuje
   na equity hranice; prípadné zastavenie (halt) aj pauza
   z denného limitu sa na hranici rušia — test je nezávislé
   vyhodnotenie." a „Oba limity sa vyhodnocujú v každom úseku
   zvlášť." Reálne nasadenie však riziko k ľubovoľnému dátumu
   neresetuje — ak by pri hranici bol aktívny halt alebo bola
   equity pod bežiacim maximom, test by v pôvodnom reporte
   začal „čistý". Preto validácia urobí **nezávislý kontinuálny
   prepočet**: tá istá stratégia a parametre, jeden spojitý beh
   cez celé obdobie 1970–2026, v ktorom sa drawdown peak ani
   stav risk halt / dennej pauzy na hranici **NERESETUJÚ** —
   rizikový stav pokračuje cez hranicu bez prerušenia.
   Rozdelenie výsledkov na tréning a test je v tomto prepočte
   len **vykazovanie** (metriky po segmentoch zo spojitej
   simulácie), nie reset rizikového stavu. Tento prepočet sa
   robí samostatným validačným skriptom, ktorý NEMENÍ pôvodný
   `backtest.py` ani žiadny súbor projektu — pôvodný kód
   a pôvodné výsledky zostávajú nedotknuté. Výstupom je
   porovnanie: testové metriky s resetom (ako v reporte) vs
   bez resetu (kontinuálne) — konečné equity testu, výnos,
   Sharpe, max drawdown testu meraný od kontinuálneho peaku,
   počet obchodov testu a údaj, či bol pri hranici aktívny
   halt alebo pauza (podľa záznamov v reporte: v tréningu
   4 prekročenia denného limitu, posledné 1993-08-05, a žiadny
   drawdown halt — očakáva sa, že rozdiel bude nulový, ale to
   sa musí **vypočítať a zdokumentovať, nie predpokladať**).

**VÝSTUPY:**
- Písomná kontrola s nálezmi, každý klasifikovaný ako
  **blokujúci** (mení výsledok alebo metodiku) / **neblokujúci**
  (chyba v texte, nejasnosť, drobnosť bez vplyvu na čísla) /
  **poznámka** (odporúčanie do budúcnosti).
- Tabuľka nezávislého prepočítania: metrika | hodnota z reportu |
  hodnota z nezávislého prepočtu | rozdiel.
- Tabuľka reset vs bez resetu: testová metrika | s resetom
  (report) | bez resetu (kontinuálne) | rozdiel; plus údaj,
  či bol pri hranici aktívny halt alebo pauza.

**KRITÉRIÁ ÚSPECHU (blokujúce):**
- **1a: 0 blokujúcich nálezov.**
- **1b:** Nezávislé prepočítanie sa zhoduje s reportom v rámci
  tolerancie: konečné equity do **0,01 €**, Sharpe do **0,01**,
  profit factor do **0,01**, win rate do **0,1 percentuálneho
  bodu**, max drawdown do **0,01 percentuálneho bodu**, počet
  obchodov presne.
- **1c (nové vo v2, doplnené vo v2.1 — Zmena voči v2 č. 7):**
  Kontinuálny prepočet bez resetu: testový
  výnos zostáva **kladný** a rozdiel konečného equity testu
  oproti verzii s resetom je menší než **1 %**; počet obchodov
  testu sa nelíši. **V kontinuálnom behu (bez resetu na hranici)
  navyše nesmie byť dosiahnutý drawdown halt 8 %** — ak sa halt
  dosiahne, je to blokujúce zlyhanie bez ohľadu na to, ako by
  dopadol test s resetom. Ak bol pri hranici aktívny halt alebo
  pauza, je to zdokumentované a test bez resetu sa vyhodnotí
  zvlášť s vysvetlením, čo halt/pauza spôsobila. Ak by test
  bez resetu bol záporný, zatiaľ čo test s resetom je kladný,
  je to **blokujúce zlyhanie** (reset testu ulahčil).
- Každý neblokujúci nález je zdokumentovaný; ak mení text reportu,
  oprava sa urobí ako samostatný commit s poznámkou (bez zmeny
  parametrov a výsledkov).

---

## 2. Audit historických dát a porovnanie s druhým zdrojom

> **Zmena voči v1:** kritérium porovnania Stooq vs LBMA je
> rozdelené na tri samostatné zložky (úrovne, denné výnosy,
> veľké odchýlky). Rozdiel AM fixingu a denného close NIE JE
> automaticky chyba — je to štrukturálny rozdiel.

**CIEĽ:** overiť, že dáta Stooq, na ktorých stojí celý backtest,
sú správne — porovnaním s nezávislým druhým zdrojom a kontrolou
pokrytia, medzier a zdôvodnenia cutoffu 1970.

**VSTUPY:**
- `data/xauusd_daily.csv` (Stooq, 15 404 riadkov, 1793-03-29 až
  2026-12-23) a `data/eurusd_daily.csv` (Stooq, 19 383 riadkov,
  1950-11-02 až 2026-12-23).
- Druhý zdroj pre zlato (primárny): **FRED, séria
  GOLDAMGBD228NLBM** — LBMA Gold Price, AM fixing, USD za trójsku
  uncu, denné od 1968-04-01, zadarmo, bez kľúča.
  Zdôvodnenie výberu: nezávislý poskytovateľ (LBMA cez FRED,
  nie Stooq), denná frekvencia, pokrytie od 1968 (pokrýva celé
  denné obdobie backtestu od 1970), voľne dostupný.
  Obmedzenie, ktoré sa musí v audite zohľadniť: LBMA séria je
  **AM fixing** (cena o 10:30 londýnskeho času), kým Stooq
  uvádza denný **close** — nejde o tú istú cenu v ten istý deň,
  takže porovnanie je o zhode v úrovni a v pohyboch, nie o
  presnej rovnosti.
- Druhý zdroj pre EUR/USD (primárny): **referenčné kurzy ECB**
  (denné, od 1999-01-04). Zdôvodnenie: oficiálny referenčný kurz
  centrálnej banky. Obmedzenie: pred rokom 1999 ECB referenčné
  kurzy neexistujú — EUR/USD pred 1999 je syntetická ECU
  rekonštrukcia; audit to výslovne označí a pre obdobie
  1970–1998 overí aspoň metodiku a konzistentnosť Stooq série
  (bez druhého zdroja, s poznámkou o tomto obmedzení).
- Audit frekvencie z `results/phase2_report.md` (kvartálne
  1793–1967, mesačné 1968, prechodné 1969, denné od 1970).

**POSTUP:**
1. Stiahnuť druhý zdroj (FRED GOLDAMGBD228NLBM; ECB referenčné
   kurzy EUR/USD) a uložiť ako nové dátové súbory s uvedením
   zdroja, dátumu stiahnutia a licencie.
2. Prekrývajúce sa obdobie (1970–2026 pre zlato; 1999–2026 pre
   EUR/USD): spojiť podľa dátumu.
3. **(a) Cenové úrovne — samostatne.** Vypočítať pomer
   Stooq/LBMA pre každý deň: medián, medzikvartilové rozpätie
   (IQR), percentily 1 / 99 a trend pomeru v čase.
   **IQR je presne definované (Zmena voči v2 č. 8):**
   IQR = Q3 − Q1, kde Q1 a Q3 sú 25. a 75. percentil
   denného pomeru počítané lineárnou interpoláciou
   (metóda typu 7 — predvolená v R a v numpy, `linear`).
   **Trend sa vyhodnocuje robustnou metódou zohľadňujúcou
   časovú závislosť (Zmena voči v2 č. 8):** Theil-Senov
   sklon (medián zo všetkých párových sklonov pomeru voči
   času — robustný voči odľahlým dňom) s 95 % intervalom
   spoľahlivosti z blokového bootstrapu detrendovaných
   rezíduí (moving block, blok 20 obchodných dní,
   10 000 opakovaní — presný popis nižšie).
   **Konštrukcia blokového bootstrapového intervalu
   (Zmena voči v2.1.1 č. 1 — blokový bootstrap detrendovaných
   rezíduí, starý postup nahradený):** starý postup z v2.1.1
   (náhodné spájanie blokov pôvodných dvojíc (čas, pomer)
   s novým súvislým časovým indexom) je NAHRADENÝ, pretože
   rozbíja pôvodný dlhodobý trend a vytvára umelé skoky
   úrovne na hraniciach blokov, ktoré skresľujú rozdelenie
   prevzorkovaných sklonov. Nový postup — blokový bootstrap
   detrendovaných rezíduí:
   (a) odhadni pôvodný trend Theil-Senovou metódou na
   pôvodnej sérii (t, y_t), t = 1..n: sklon β̂ = medián
   párových sklonov (y_j − y_i)/(t_j − t_i), intercept
   α̂ = medián(y_t − β̂·t);
   (b) vypočítaj rezíduá ε_t = y_t − (α̂ + β̂·t) na
   pôvodnom časovom indexe t;
   (b′) CENTROVANIE REZÍDUÍ (Zmena voči v2.1.2 č. 1): pred
   prevzorkovaním centrovať rezíduá:
   εᶜ_t = ε_t − mean(ε), kde mean(ε) je priemer všetkých
   n rezíduí. Intercept Theil-Sen trendu je určený
   MEDIÁNOM rezíduí (α̂ = medián(y_t − β̂·t)), preto ich
   priemer nemusí byť presne nula; necentrované rezíduá
   by do bootstrapovej série vniesli nenulový priemer
   a posunuli by bootstrapovú trendovú líniu. Pri všetkých
   10 000 bootstrapových opakovaniach sa používajú
   CENTROVANÉ rezíduá εᶜ. Centrovanie (odčítanie konštanty)
   nemení vnútroblokovú autokoreláciu, takže bloková
   štruktúra rezíduí zostáva zachovaná;
   (c) prevzorkuj CENTROVANÉ rezíduá εᶜ moving block
   bootstrapom: bloky po 20 po sebe idúcich dňoch sa
   losujú s náhradou a spájajú do série dĺžky aspoň n,
   ktorá sa skráti na n (n = počet dní v prekrývajúcom
   sa období) — vznikne prevzorkovaná séria centrovaných
   rezíduí εᶜ*_t;
   (d) zostroj bootstrapovú sériu y*_t = α̂ + β̂·t + εᶜ*_t
   na PÔVODNOM časovom indexe t (trendová línia je
   v každom opakovaní tá istá pôvodná);
   (e) pri každom z 10 000 opakovaní nanovo vypočítaj
   Theil-Senov sklon série (t, y*_t);
   (f) 95 % CI = 2,5. a 97,5. percentil z 10 000
   prevzorkovaných sklonov.
   **Zdôvodnenie:** pôvodná trendová línia zostáva
   nedotknutá (žiadne rozbitie dlhodobého trendu),
   lokálna časová štruktúra sa zachováva (autokorelácia
   vnútri blokov rezíduí), a nevznikajú umelé skoky
   trendu na hraniciach blokov — skoky na hraniciach
   blokov sú len v reziduálnej zložke, čo je podstatou
   prevzorkovania rezíduí (modelovaná neistota je
   v rezíduách, nie v trende). Blok 20 dní je rovnaký
   ako pri ostatných blokových bootstrapov v tomto pláne
   (časť 7, bod (b)).
   Trend je významný, ak 95 % CI sklonu NEOBSAHUJE 0.
   Obyčajná OLS regresia bez korekcie na autokoreláciu sa
   NEPOUŽÍVA (denný pomer je autokorelovaný, takže OLS
   p-hodnota by bola zavádzajúca).
   Očakáva sa malá nenulová systematická odchýlka, pretože
   fixing je ranná cena a close je večerná cena; intradenný
   pohyb medzi 10:30 a close je reálny pohyb ceny, nie chyba
   dát. Preto sa úrovne hodnotia v pásme a bez driftu, nie
   presnou rovnosťou.
4. **(b) Denné výnosy — samostatne.** Vypočítať denné log
   výnosy z oboch sérií a porovnať: Pearsonova korelácia
   výnosov, priemerná absolútna odchýlka výnosov
   (v percentuálnych bodoch) a podiel dní s |rozdielom
   výnosov| nad 0,5 percentuálneho bodu. Výnosy sa majú
   zhodovať tesne aj pri rozdielnych úrovniach, pretože
   rozdiel fixing vs close je z veľkej časti posun úrovne,
   nie zmena denného pohybu — ale pozor: výnos z fixingu
   na fixing a výnos z close na close merajú pohyb medzi
   dvoma rôznymi časmi dňa, takže aj tu zostáva zvyškový
   šum z intradenného pohybu; prahy nižšie to zohľadňujú.
5. **(c) Veľké odchýlky — samostatne.** Vypísať všetky dni,
   kde |rozdiel denných výnosov| presiahne 2 percentuálne
   body, a každý jednotlivo preveriť (chyba v dátach?
   extrémny intradenný pohyb? sviatok s riedkym obchodovaním?
   rozdielny kalendár sviatkov medzi zdrojmi?).
6. Skontrolovať pokrytie: zoznam dní, ktoré má Stooq a druhý
   zdroj nemá (a naopak); medzery v Stooq sérii od 1970 dlhšie
   než 6 dní; chýbajúce dni okolo známych udalostí (napr.
   zatvorenie trhov).
7. Overiť zdôvodnenie cutoffu 1970: potvrdiť z dát, že pred
   1970 sú dáta kvartálne/mesačné/neúplné (audit frekvencie
   z reportu prepočítať z raw súboru) a že od 1970 nie je
   medzera dlhšia než 6 dní.
8. Každý nesúlad (deň s odchýlkou nad prahom, chýbajúci deň,
   medzera) jednotlivo zdokumentovať s vysvetlením alebo
   označením „nevysvetlené".

**VÝSTUPY:**
- Tabuľka porovnania: zdroj | obdobie | počet prekrývajúcich sa
  dní | (a) medián pomeru, IQR pomeru, sklon trendu pomeru |
  (b) korelácia výnosov, priemerná |odchýlka| výnosov, podiel
  dní nad 0,5 pb | (c) počet dní nad 2 pb.
- Zoznam všetkých veľkých odchýlok s vysvetlením.
- Potvrdenie alebo vyvrátenie cutoffu 1970 s číslami.

**KRITÉRIÁ ÚSPECHU (blokujúce) — každá zložka zvlášť:**
- **2a (úrovne):** medián pomeru Stooq/LBMA je do **0,5 %** od 1,0;
  IQR pomeru je do **±1 %** (IQR = Q3 − Q1, percentily
  lineárnou interpoláciou, typ 7); trend pomeru v čase nie je
  významný (95 % blokovo-bootstrapový CI Theil-Senovho sklonu
  obsahuje 0 ALEBO |sklon| < 0,01 %
  za rok). Pre EUR/USD (ECB, od 1999): medián pomeru do 0,2 %
  od 1,0 (tu ide o rovnaký typ ceny — denný referenčný kurz
  vs close — takže pásmo je užšie).
- **2b (výnosy):** Pearsonova korelácia denných log výnosov
  XAU/USD je aspoň **0,98**; priemerná absolútna odchýlka
  výnosov je menšia než **0,3 percentuálneho bodu**; pre
  EUR/USD korelácia aspoň **0,995** a priemerná |odchýlka|
  menšia než **0,05 percentuálneho bodu**.
- **2c (veľké odchýlky):** **0 nevysvetlených** dní
  s |rozdielom výnosov| nad 2 percentuálne body; každý taký
  deň má vysvetlenie (intradenný pohyb, sviatok, rozdielny
  kalendár).
- **2d (pokrytie):** žiadna nevysvetlená medzera dlhšia než
  6 dní v XAU/USD od 1970; každá medzera nad 3 dni je
  vysvetlená (víkend/sviatok); cutoff 1970 potvrdený z dát
  (pred 1970 nie je súvislá denná séria; od 1970 je).

---

## 3. Porovnanie s Buy & Hold zlata a držaním EUR hotovosti

> **Zmena voči v2 č. 2:** porovnanie „na jednotku expozície"
> z v2 je ODSTRÁNENÉ a nahradené denným benchmarkom
> s konštantnou expozíciou w. Priemerná expozícia stratégie
> (nové vo v2) zostáva — z nej sa počíta w. Sharpe hotovosti je
> **nedefinovaný**, nie nula.

**CIEĽ:** zistiť, či stratégia vôbec pridáva hodnotu oproti
pasívnemu držaniu — ak nie, nemá zmysel ju ďalej skúmať.
Porovnanie musí zohľadniť, že stratégia nie je investovaná
nepretržite, kým Buy & Hold je.

**VSTUPY:**
- Výsledky stratégie z `results/phase2_report.md` (tréning/test).
- Ceny XAU/USD a EUR/USD z `data/xauusd_daily.csv` a
  `data/eurusd_daily.csv`.
- Náklady stratégie (spread 0,35 USD, sklz 0,10 USD na stranu).
- Zoznam obchodov s dátumami vstupu/výstupu a veľkosťami
  pozícií (na výpočet expozície).

**POSTUP:**
1. Benchmark (a) — **Buy & Hold zlata, prepočítaný do EUR.**
   Presná definícia: jeden nákup na začiatku obdobia za close
   prvého dňa obdobia (tréning: close 1970-01-05; test: close
   2010-02-02; celé obdobie: close 1970-01-05), veľkosť pozície
   taká, aby počiatočná hodnota v EUR bola presne počiatočné
   equity obdobia (5 000 € / 5 534,39 € / 5 000 €); pri nákupe
   jeden spread 0,35 USD a sklz 0,10 USD (rovnaké náklady ako
   jeden vstup stratégie); žiadne ďalšie obchody; denná equity
   krivka = likvidačná hodnota pozície v EUR (close XAU/USD
   prepočítaný kurzom EUR/USD daného dňa, mínus spread pri
   predaji na konci); predaj na konci obdobia za close
   posledného dňa (2026-12-23 pre test a celé obdobie;
   2010-02-01 pre tréning) s jedným spreadom a sklzom.
2. Benchmark (b) — **držanie EUR hotovosti (primárny variant):**
   výnos 0 %, equity konštantná, max drawdown 0 %. **Sharpe
   hotovosti je NEDEFINOVANÝ** (volatilita výnosov je 0,
   Sharpe by znamenal delenie nulou) — v tabuľkách sa uvádza
   ako „nedefinovaný", NIE ako 0, a hotovosť sa z porovnaní
   Sharpe vylučuje; porovnáva sa len výnos a max drawdown.
   Sekundárny variant (len informatívne): hotovosť úročená
   sadzbou ECB deposit facility (denné sadzby
   z `data/ecb_rate.csv`, ktoré pokrývajú len 1999–2026 — pre
   obdobie pred 1999 sa sekundárny variant nepočíta a táto
   medzera sa v reporte výslovne uvedie).
3. **Priemerná expozícia stratégie (nové vo v2).** Vypočítať
   pre tréning, test aj celé obdobie: (i) podiel dní
   s otvorenou pozíciou = (súčet dní držania všetkých obchodov)
   / (počet dní obdobia); (ii) priemerná veľkosť pozície voči
   equity = priemer cez všetky dni obdobia z (hodnota otvorenej
   pozície v EUR / equity daného dňa), pričom dni bez pozície
   prispievajú 0. Obe čísla sa uvedú v tabuľke.
4. **Denný benchmark s konštantnou expozíciou (Zmena voči v2 č. 2
   — nahrádza porovnanie „na jednotku expozície" z v2, ktoré sa
   ODSTRAŇUJE: výpočty „výnos stratégie / priemerná expozícia"
   a „B&H výnos × expozícia" sa nepoužívajú).** Buy & Hold je
   investovaný 100 % času s plnou pozíciou; SMA stratégia je
   investovaná len časť času (expozícia z kroku 3) a zvyšok
   času drží hotovosť s nulovým výnosom. Namiesto delenia
   a násobenia výnosov expozíciou sa vytvorí **denný benchmark**,
   ktorý každý deň drží konštantný podiel w kapitálu v zlate,
   kde w = priemerná expozícia stratégie z kroku 3 (ii)
   pre dané obdobie (tréning / test / celé obdobie — pre každé
   obdobie sa w počíta zvlášť), a zvyšok (1 − w) v hotovosti:
   - Počiatočná alokácia: na začiatku obdobia sa nakúpi zlato
     za w × počiatočné equity; pri nákupe jeden spread 0,35 USD
     a sklz 0,10 USD (rovnaké náklady ako jeden vstup stratégie).
   - Každý deň t: zlatá pozícia z predchádzajúceho dňa sa
     prehodnotí denným výnosom zlata g_t (close-to-close
     v EUR, rovnaký prepočet EUR/USD ako stratégia);
     hotovosť (1 − w) × equity zarobí 0. Predbežné equity
     E_t^pre = w × E_{t−1} × (1 + g_t) + (1 − w) × E_{t−1}.
     Potom sa pozícia **denne rebalansuje** na cieľ
     w × E_t^pre: obchodované množstvo je
     |w × E_t^pre − w × E_{t−1} × (1 + g_t)| / cena_t
     uncí; na obchodované unce sa účtuje spread 0,35 USD
     a sklz 0,10 USD na stranu. Konečné equity dňa je
     E_t = E_t^pre − náklady rebalansovania daného dňa.
   - Na konci obdobia sa celá zlatá pozícia predá za close
     posledného dňa s jedným spreadom a sklzom (likvidačná
     hodnota, rovnako ako equity stratégie).
   - Denný výnos benchmarku r_t = E_t / E_{t−1} − 1;
     celkový výnos = Π(1 + r_t) − 1 (zložením denných
     výnosov); Sharpe a max drawdown sa počítajú z dennej
     equity krivky benchmarku rovnakou metodikou ako
     v reporte (√252, rf = 0).
   - Poznámka k interpretácii: pri rf = 0 škálovanie portfólia
     hotovosťou Sharpe nemení (priemerný výnos aj volatilita
     sa škálujú rovnakým faktorom w) — denný benchmark má
     preto Sharpe blízky Sharpe plného B&H (mínus rebalansačné
     náklady) a nižší max drawdown. Benchmark teda netestuje
     expozíciu, ale **načasovanie**: či dynamické vstupy
     a výstupy SMA stratégie pridávajú hodnotu oproti
     mechanickému držaniu rovnakého priemerného podielu
     v zlate.
5. Pre stratégiu aj pre oba benchmarky vypočítať na tréningu,
   teste a celom období: celkový výnos, CAGR, Sharpe (√252,
   rf = 0, rovnaká metodika ako v reporte — pre hotovosť
   nedefinovaný, pozri krok 2), max drawdown, počet obchodov
   (stratégia) / 1 nákup (B&H), priemernú expozíciu
   (stratégia; B&H = 100 %).
6. Porovnať: stratégia vs B&H zlata na teste (aj na celom
   období) v Sharpe aj v max drawdowne, a to aj po
   zohľadnení expozície z kroku 4.

**VÝSTUPY:**
- Tabuľka: obdobie | stratégia (výnos, CAGR, Sharpe, max DD,
  priemerná expozícia) | B&H zlato (výnos, CAGR, Sharpe,
  max DD, expozícia 100 %) | EUR hotovosť (výnos, CAGR,
  Sharpe = nedefinovaný, max DD) | denný benchmark
  s konštantnou expozíciou w (výnos, CAGR, Sharpe, max DD, w) |
  rozdiel Sharpe (stratégia − B&H) | rozdiel max DD (stratégia
  − B&H) | rozdiel Sharpe (stratégia − benchmark) | rozdiel
  max DD (stratégia − benchmark).
- Graf equity kriviek (stratégia vs B&H vs hotovosť) na teste
  a na celom období — ako obrázok alebo ako tabuľka ročných
  hodnôt, ak sa graf negeneruje.
- Jeden odsek vysvetlenia rozdielu expozícií s číslami.

**KRITÉRIÁ ÚSPECHU (blokujúce):**
- **3a:** Na **teste** platí SÚČASNE: **Sharpe stratégie >
  Sharpe B&H zlata** AJ **max drawdown stratégie < max drawdown
  B&H zlata**. Ak stratégia neprekoná pasívne držanie zlata
  na rizikovo upravenej báze alebo má väčší drawdown,
  **nepridáva hodnotu oproti pasívnemu držaniu** a je to
  blokujúce zlyhanie.
- **3b (zmenené vo v2.1 — Zmena voči v2 č. 2):** Na **teste**
  platí SÚČASNE: **Sharpe stratégie > Sharpe denného
  benchmarku s konštantnou expozíciou** AJ **max drawdown
  stratégie < max drawdown denného benchmarku**. Toto kritérium
  je blokujúce spolu s 3a — stratégia musí vyhrať aj proti
  benchmarku, ktorý drží rovnaký priemerný podiel kapitálu
  v zlate, a teda testuje hodnotu jej načasovania, nie jej
  nižšiu expozíciu.
- Na celom období platí to isté ako varovanie (nie blokujúce):
  ak stratégia neprekoná B&H na celom období, uvedie sa to
  v závere s vysvetlením, ktoré obdobie ju ťahá nadol.

---

## 4. Citlivosť na spread, sklz a náklady financovania zlata

> **Zmena voči v1:** stresové náklady sú rozdelené na scenár
> ETF a scenár CFD; pridaný kombinovaný stresový scenár
> (spread 1 USD, sklz 0,20 USD, držanie 1 % p.a.) s výslovným
> označením, že ide o modelový scenár, nie presný model
> konkrétneho brokera. Kritériá sú uvedené pre každý scenár
> zvlášť.

**CIEĽ:** zistiť, pri akých nákladoch stratégia prestane
fungovať — a či prežije realistické náklady implementácie
(ETF alebo CFD), nie len predpoklady backtestu.

**VSTUPY:**
- Kód backtestu pri commite `e5ce03fa` (len s upravenými
  nákladovými parametrami; stratégia a ostatné parametre
  sa nemenia).
- Pôvodné náklady: spread 0,35 USD, sklz 0,10 USD na stranu,
  komisia 0, náklady držania 0.
- Sadzby ECB DFR a Fed EFFR z fázy 3 (`data/ecb_rate.csv`,
  `data/fed_rate.csv`) — len ako kontext pre to, čo by
  financovanie mohlo stáť; nepoužívajú sa na zmenu stratégie.

**POSTUP:**
1. Mriežka je v tomto pláne FIXNÁ pred prvým behom (žiadne
   pridávanie bodov po zhliadnutí výsledkov):
   - spread: **0,35 / 0,70 / 1,00 / 2,00 USD** (0,35 je pôvodný);
   - sklz: **0,10 / 0,20 / 0,50 USD** na stranu (0,10 je pôvodný);
   - náklady držania zlata: **0 / 0,5 % / 1 % / 2 % p.a.**
     z hodnoty otvorenej pozície, účtované za každý
     **kalendárny deň** držania vrátane víkendov a sviatkov
     (Zmena voči v2 č. 6): počet dní držania = (dátum výstupu
     − dátum vstupu) v kalendárnych dňoch; pozícia držaná
     z piatka do pondelka sa účtuje za 3 kalendárne dni;
     denný náklad = hodnota pozície × sadzba / 365,25 za
     každý kalendárny deň držania. Zosúladené s kalendárnym
     počítaním nocí v swap modeli (ACT/360 — tam je deliteľ
     360 z money-market konvencie, tu 365,25; princíp
     počítania kalendárnych dní je rovnaký a rozdiel
     deliteľov je v reporte výslovne uvedený). Vo v2 sa
     náklady počítali len za denné riadky cenovej série —
     to víkendy a sviatky vynechávalo a náklady podhodnocovalo.
2. Náklady držania — zdôvodnenie: backtest fázy 2 žiadne
   náklady držania nemal, lebo modeluje spotové zlato bez
   financovania (fyzické zlato nemá funding). Reálna
   implementácia by však išla cez ETF (TER typicky 0,15–0,40 %
   p.a.) alebo CFD (financovanie = úrokový diferenciál + marža
   brokera, bežne 1–3 % p.a.). Náklady držania v mriežke sú
   preto aproximácia týchto reálnych nákladov; 0,5 % p.a.
   zodpovedá lacnému ETF, 1–2 % p.a. zodpovedá CFD
   s maržou. Táto aproximácia sa v reporte výslovne uvedie.
3. **Pomenované stresové scenáre (nové vo v2)** — každý sa
   spustí ako jeden beh so všetkými ostatnými parametrami
   nezmenenými:
   - **ETF scenár:** spread 1,00 USD, sklz 0,20 USD na stranu,
     TER 0,40 % p.a. (účtovaný za každý kalendárny deň
     držania vrátane víkendov a sviatkov, z hodnoty otvorenej
     pozície), žiadne financovanie. Zodpovedá fyzicky krytému
     zlatému ETF/ETC s bežnými nákladmi.
   - **CFD scenár:** spread 1,00 USD, sklz 0,20 USD na stranu,
     overnight financovanie 2,00 % p.a. (účtované za každý
     kalendárny deň držania vrátane víkendov a sviatkov,
     z hodnoty otvorenej pozície; proxy za úrokový diferenciál
     + maržu brokera), žiadny TER.
   - **Kombinovaný stresový scenár:** spread **1,00 USD**,
     sklz **0,20 USD** na stranu, náklady držania **1 % p.a.**
     (účtované za každý kalendárny deň držania vrátane
     víkendov a sviatkov, z hodnoty otvorenej pozície).
     **Toto je modelový scenár, nie presný model konkrétneho
     brokera** — žiadny konkrétny broker ani produkt nemá
     presne tieto náklady; scenár je zvolený tak, aby bol
     prísnejší než pôvodné predpoklady vo všetkých troch
     dimenziách naraz, a jeho výsledok sa interpretuje ako
     „stratégia prežije aj súbežné zhoršenie všetkých nákladov",
     nie ako „stratégia by u brokera X zarobila Y".
4. Spustiť backtest pre každú kombináciu mriežky (4 × 3 × 4 =
   48 behov) aj pre tri pomenované scenáre, so všetkými
   ostatnými parametrami nezmenenými, a zaznamenať pre tréning
   aj test: konečné equity, výnos, Sharpe, profit factor,
   počet obchodov.
5. Nájsť bod zvratu: najnižšie náklady (v každej dimenzii
   zvlášť, ostatné na pôvodných hodnotách), pri ktorých sa
   testový výnos otočí do záporu.

**VÝSTUPY:**
- Tabuľka citlivosti: pre každú kombináciu mriežky konečné
  equity a Sharpe testu (a tréningu ako referencia).
- Tabuľka pomenovaných scenárov: scenár | test (výnos, Sharpe,
  konečné equity) | tréning (výnos, Sharpe).
- Bod zvratu: spread, pri ktorom test padne pod 0 (ostatné
  náklady pôvodné); sklz, pri ktorom test padne pod 0;
  náklady držania, pri ktorých test padne pod 0.
- Krátke vysvetlenie, čo bod zvratu znamená pre reálnu
  implementáciu (ETF vs CFD).

**KRITÉRIÁ ÚSPECHU — pre každý scenár zvlášť (nové vo v2):**
- **4a (blokujúce):** Test zostáva kladný pri **nákladoch
  držania 1 % p.a.** (ostatné náklady pôvodné) AJ pri
  **spreade 1,00 USD** (ostatné náklady pôvodné).
- **4b (blokujúce):** **ETF scenár** — test zostáva kladný.
- **4c (blokujúce):** **Kombinovaný stresový scenár** (spread
  1 USD, sklz 0,20 USD, držanie 1 % p.a.) — test zostáva
  kladný.
- **4d (varovanie, nie blokujúce):** **CFD scenár** — ak je
  test záporný, stratégia sa neodmietne, ale v závere sa
  uvedie, že implementácia cez CFD s financovaním 2 % p.a.
  nie je životaschopná a prípadná budúca implementácia by
  musela ísť cestou ETF/fyzického zlata. Dôvod: stratégia
  bola navrhnutá pre spotové zlato bez financovania; zlyhanie
  najdrahšej implementačnej cesty samotné výhodu nevyvracia.
- Bod zvratu je zdokumentovaný v každej dimenzii; ak je bod
  zvratu pod 1 % p.a. nákladov držania alebo pod spreadom
  1,00 USD, je to blokujúce zlyhanie (súčasť 4a).

---

## 5. Stabilita výsledkov v rôznych časových obdobiach

> **Zmena voči v1:** výpočet podielov je presne definovaný
> (voči súčtu KLADNÝCH príspevkov, nie voči čistému P&L),
> vrátane pravidla pre záporné príspevky, malé čisté P&L
> a kontrafaktuálu „bez top 3 obchodov". Pridané uplatnenie
> pravidla o nedostatočných dôkazoch.

**CIEĽ:** zistiť, či výsledok nestojí na jednom období alebo
na pár obchodoch — a či historické dôkazy podporujú stabilnú
výhodu aj mimo obdobia, na ktorom bola stratégia testovaná.

**VSTUPY:**
- Zoznam obchodov a denná equity krivka z behu pri commite
  `e5ce03fa` (tréning aj test).
- Rozdelenie: dekády **1970–1979, 1980–1989, 1990–1999,
  2000–2009, 2010–2019, 2020–2026**; kĺzavé 5-ročné okná
  (1970–1974, 1971–1975, …, 2022–2026).

**POSTUP:**
1. Pre každú dekádu a každé 5-ročné okno vypočítať z equity
   krivky a zoznamu obchodov: výnos, Sharpe, profit factor,
   počet obchodov, max drawdown v okne.
2. Priradenie do dekád/okien — dve rôzne konvencie podľa toho,
   čo sa meria (Zmena voči v2 č. 3): (a) POČTY obchodov
   a trade-based metriky (win rate, profit factor) sa priraďujú
   podľa dátumu UZAVRETIA obchodu (rovnaká konvencia ako
   v reporte). (b) P&L po dekádach sa počíta z DENNÝCH
   PRÍSPEVKOV do equity: pre každý obchodný deň sa denná
   zmena equity (mark-to-market — vrátane nerealizovaných
   zmien hodnoty otvorených pozícií a po odpočítaní nákladov
   daného dňa, z denného ledgeru z časti 1) pripíše dekáde,
   do ktorej ten deň patrí; P&L dekády = súčet denných
   príspevkov jej dní. Obchod prechádzajúci cez hranicu
   dekády sa tak nerozdelí celý k dátumu uzavretia — jeho
   zisk/strata sa rozloží po dňoch, keď skutočne vznikala.
3. **Koncentrácia — presná definícia (nové vo v2).** Pre danú
   množinu príspevkov c_i (P&L v EUR po dekádach, resp. po
   jednotlivých obchodoch) sa definuje: hrubý kladný súčet
   G+ = Σ max(c_i, 0), hrubý záporný súčet G− = Σ min(c_i, 0),
   čisté P&L = G+ + G−. **Podiel kladného príspevku** je
   c_i / G+ (len pre c_i > 0). **Záporný príspevok** sa
   neuvádza ako percento z čistého P&L — uvádza sa v EUR
   so znamienkom a ako podiel z G− (c_i / G−, kde G− je
   záporné, takže podiel je kladné číslo vyjadrujúce, akú
   časť celkových strát príspevok tvorí). Dôvod: podiel
   voči čistému P&L je nedefinovaný alebo zavádzajúci, keď
   je čisté P&L blízko nuly alebo záporné (podiel môže
   presiahnuť 100 % alebo byť záporný bez zmyslu).
   **Pravidlo pre malé čisté P&L:** ak |čisté P&L| < 10 %
   z G+ (čisté je malé voči hrubému), percentuálne podiely
   sú nestabilné — vtedy sa v tabuľke uvedú sumy v EUR
   a podiely sa označia ako „nestabilné, viď EUR".
   **Kontrafaktuál „bez top 3 obchodov" (Zmena voči v2 č. 3):**
   vo v2 sa kontrafaktuál počítal ODSTRÁNENÍM P&L troch
   najlepších obchodov z celkového výsledku — táto metóda je
   **NESPRÁVNA a nahrádza sa**: odpočítanie P&L ignoruje,
   že bez týchto obchodov by bola iná dráha equity, a teda
   iné veľkosti všetkých neskorších pozícií aj iné
   vyhodnocovanie limitov. Správny postup je **NOVÝ
   KONTINUÁLNY PREPOČET** stratégie: tá istá stratégia
   a parametre, jeden spojitý beh cez celé obdobie, v ktorom
   sa tri identifikované vstupy (tri obchody s najvyšším P&L
   v teste, resp. v celom období — pre každý segment zvlášť)
   **preskočia** (signál na ich vstupný deň sa nevykoná),
   a všetky ďalšie pozície sa **nanovo dimenzujú podľa
   aktuálneho equity** novej dráhy (cost-aware sizing
   z equity, ktoré sa zmenilo vynechaním obchodov); limity
   (8 % halt, 1 % pauza) sa vyhodnocujú na novej dráhe
   equity. Signálna sekvencia sa inak nemení (signály sú
   cenové, nie závislé od equity). Prepočet sa robí
   samostatným validačným skriptom, ktorý NEMENÍ pôvodný
   `backtest.py` ani žiadny súbor projektu. Výstupom je
   výsledok prepočtu (celkový výnos, Sharpe, konečné equity
   testu a celého obdobia) a údaj, či zostáva kladný.
4. Zaznamenať, v ktorých dekádach je stratégia kladná
   a v ktorých záporná, a či je vzor vysvetliteľný
   (napr. trendové vs bočné obdobia zlata) — bez dodatočného
   hľadania vysvetlení, ktoré by menili stratégiu.
5. **Nedostatočné dôkazy (nové vo v2):** dekáda alebo okno
   s menej než 10 obchodmi sa označí ako „malá vzorka —
   nedá sa z nej usudzovať" a nepočíta sa do kritéria
   o podiele kladných dekád; ak je takých dekád viac než
   polovica, uplatní sa kritérium 5d a celá časť 5 sa označí
   ako NEDOSTATOČNÉ DÔKAZY (blokujúce, pozri úvod).
   (Zmena voči v2.1 č. 4: opravený chybný odkaz na kritérium
   5b na správne označenie 5d.)

> **POVINNÉ UPOZORNENIE — toto nie je nový nezávislý test.**
> Testovacie obdobie 2010-02-02 až 2026-12-23 už poznáme.
> Rozdelenie týchto dát na dekády 2010–2019 a 2020–2026
> (a kĺzavé okná, ktoré do testu zasahujú) je len popis
> stability na už videných dátach — výsledok týchto podskupín
> nemôže stratégiu „potvrdiť" ani „vyvrátiť" ako nezávislý
> test. Skutočne nový nezávislý test vyžaduje budúce dáta
> po 23. decembri 2026 alebo iný trh.

**VÝSTUPY:**
- Tabuľka po dekádach: dekáda | výnos | Sharpe | profit
  factor | počet obchodov | max drawdown | príspevok v EUR |
  podiel z G+ (alebo „nestabilné, viď EUR").
- Tabuľka kĺzavých 5-ročných okien (výnos, Sharpe, počet
  obchodov).
- Tabuľka koncentrácie: top 3 obchody testu (dátum, P&L,
  podiel z G+ testu); top 3 obchody celého obdobia;
  kontrafaktuál „bez top 3 obchodov" z nového kontinuálneho
  prepočtu (výnos, Sharpe, konečné equity testu a celého
  obdobia).

**KRITÉRIÁ ÚSPECHU (podľa definície z kroku 3):**
- **5a (blokujúce):** žiadna dekáda netvorí viac než **50 %**
  z G+ celkového P&L (tréning + test); **top 3 obchody testu
  netvoria viac než 50 %** z G+ P&L testu.
- **5b (blokujúce, zmenené vo v2.1 — Zmena voči v2 č. 3):**
  **kontrafaktuál — test bez top 3 obchodov zostáva kladný**
  (celkový výnos testu z NOVÉHO KONTINUÁLNEHO PREPOČTU
  s preskočenými tromi vstupmi a nanovo dimenzovanými
  pozíciami je > 0). Ak celý testový výsledok stojí na troch
  obchodoch, nejde o stabilnú výhodu.
- **5c (varovanie, nie blokujúce):** menej než polovica dekád
  s dostatočnou vzorkou (aspoň 10 obchodov) je kladná — uvedie
  sa v závere, ale samotné to stratégiu neodmietne.
- **5d (blokujúce, pravidlo o nedostatočných dôkazoch):** ak
  je viac než polovica dekád s malou vzorkou (< 10 obchodov),
  kritérium 5c sa označí ako NEDOSTATOČNÉ DÔKAZY a celá
  časť 5 sa považuje za nesplnenú z dôvodu nedostatočných
  dôkazov (nie za úspešnú).

---

## 6. Citlivostná analýza okolitých parametrov bez ich optimalizácie

> **Zmena voči v1:** výslovné vysvetlenie, že ide o
> **diagnostiku stability, nie o dôkaz úspechu** — výsledky
> sa vykazujú tak, ako vyjdú, a neoptimalizujú sa. Šesť
> variantov je zachovaných bez zmeny.

**CIEĽ:** diagnostika stability — overiť, či pôvodné parametre
nie sú náhodný výkyv, pri ktorom malá zmena všetko zrúti.
Výsledky sa majú pri malej zmene parametrov zhoršovať plynulo,
nie skokovo. **Táto časť nie je dôkaz úspechu:** ani keby
všetky okolité varianty vyšli kladné, nedokazuje to, že
stratégia má výhodu — dokazuje to len to, že výsledok nie je
izolovaný bod v priestore parametrov. A naopak, ani keby
niektorý susedný variant vyšiel lepšie, NESMIE sa stať novým
nastavením stratégie.

**VSTUPY:**
- Kód backtestu pri commite `e5ce03fa`.
- Pôvodné parametre: SMA(20)/SMA(50), stop 1,5× ATR(14),
  riziko 0,25 % (riziko sa NEMENÍ — je to rozpočet rizika,
  nie parameter stratégie).

**POSTUP:**
1. Mriežka je v tomto pláne FIXNÁ pred prvým behom. Mení sa
   vždy len JEDEN parameter, ostatné zostávajú pôvodné:
   - SMA rýchla/pomalá: **(15, 40), (25, 60), (10, 30),
     (30, 60)** — pôvodné (20, 50);
   - stop: **1,0× ATR, 2,0× ATR** — pôvodný 1,5× ATR.
   Spolu 6 okolitých variantov + pôvodný = 7 behov.
2. Pre každý variant zaznamenať pre tréning aj test: konečné
   equity, výnos, Sharpe, profit factor, počet obchodov.
3. **Žiadne prehľadávanie mriežky, žiadny výber najlepšieho
   variantu, žiadne ďalšie varianty po zhliadnutí výsledkov.**
   Účelom je diagnostika stability, nie hľadanie lepších
   parametrov. Ak by niektorý variant vyšiel lepšie, NESMIE
   sa stať novým nastavením stratégie — uvedie sa len ako
   pozorovanie a parametre zostávajú zmrazené na (20, 50)
   a 1,5× ATR. Výsledky sa vykazujú tak, ako vyjdú —
   vrátane prípadu, že všetky varianty vyjdú horšie než
   pôvodný (to je tiež informácia: pôvodný bod je lokálne
   optimum, čo je pri 6 variantoch možné aj náhodou
   a v interpretácii sa to výslovne uvedie).
4. Porovnať: ako sa testový Sharpe a testový výnos menia
   s parametrami; či je zmena plynulá alebo skoková.

**VÝSTUPY:**
- Tabuľka: variant | tréning (výnos, Sharpe) | test (výnos,
  Sharpe, profit factor, počet obchodov) | rozdiel testového
  Sharpe oproti pôvodnému.
- Jedna veta hodnotenia: „plynulé zhoršovanie" / „útes"
  s číslami — a výslovná veta, že nejde o dôkaz úspechu,
  len o diagnostiku stability.

**KRITÉRIÁ ÚSPECHU:**
- **6a (blokujúce — žiadny útes):** žiadny okolitý variant
  **neotočí znamienko testového výnosu** oproti pôvodnému
  (pôvodný test +10,17 % je kladný → žiadny susedný variant
  nesmie byť záporný) AJ testový Sharpe žiadneho susedného
  variantu **neklesne o viac než 0,3** pod pôvodný
  (t. j. neklesne pod 0,34 − 0,30 = **0,04**).
- **6b (varovanie, nie blokujúce):** menej než **2/3 okolitých
  variantov** (t. j. menej než 4 zo 6) zostávajú na teste
  kladné — uvedie sa v závere.

---

## 7. Bootstrap/Monte Carlo a štatistická neistota

> **Zmena voči v1:** bootstrap je rozdelený na dva oddelené
> bootstrapy — (a) bootstrap obchodov a (b) blokový bootstrap
> denných výnosov pre CI Sharpe, pričom Sharpe sa počíta
> rovnakou metodikou ako v reporte. Permutačný nulový model
> je presne definovaný (jedna pozícia naraz, len long, rovnaký
> stop, náklady, sizing aj equity). Pridané viacnásobné
> testovanie: Deflated Sharpe Ratio (primárne) a Bonferroni
> korekcia (sekundárne). Všetky tri kontroly majú pravidlo
> o nedostatočných dôkazoch.

**CIEĽ:** vyčísliť štatistickú neistotu výsledku — či historické
dôkazy podporujú existenciu stabilnej výhody, alebo či je
pozorovaný výsledok v súlade s náhodou pri počte pokusov,
ktoré projekt urobil. Táto časť **nedokazuje, že výsledok
nie je náhoda** — posudzuje silu dôkazov.

**VSTUPY:**
- Zoznam obchodov testu (44) a celého obdobia (158) s P&L
  v EUR, dátumami a equity pri vstupe, z behu pri commite
  `e5ce03fa`.
- Denná equity krivka a denné výnosy (obchodné dni).
- Kód backtestu (len na generovanie nulového modelu;
  stratégia a parametre sa nemenia).
- Zoznam všetkých stratégií, ktoré projekt testoval
  (na časť o viacnásobnom testovaní): XAU/USD SMA (fáza 2),
  EUR/USD SMA, EUR/USD mean reversion, EUR/USD Donchian
  (fáza 3) — spolu 4 odlišné stratégie; plus 3 kolá opráv
  fázy 2 (commity `604c671f`, `6a375cdd`, `e5ce03fa`).

**POSTUP:**
1. **(a) Bootstrap obchodov.** Prevzorkovanie obchodov
   s náhradou: 10 000 opakovaní (počet fixný v tomto pláne
   pred prvým behom). V každom opakovaní sa náhodne vyberie
   s náhradou rovnaký počet obchodov ako v pôvodnom súbore
   (44 pre test, 158 pre celé obdobie). Každý obchod sa
   vyjadruje dvoma spôsobmi:
   - **percentá kapitálu:** r_i = P&L_i / equity pri vstupe
     obchodu i; celkový výnos prevzorkovaného súboru sa
     počíta zložením: Π(1 + r_i) − 1 — toto je primárny
     výstup (rozdelenie celkového výnosu a jeho 95 % CI).
   - **R-multiples:** R_i = P&L_i / plánované riziko obchodu i,
     kde plánované riziko = 0,25 % equity pri vstupe
     (riziková suma použitá pri sizingu); súčet R_i je
     celkový R prevzorkovaného súboru — sekundárny výstup
     (očakávaná hodnota R a jej 95 % CI).
   Výstup: 95 % intervaly spoľahlivosti (2,5. a 97,5.
   percentil) celkového výnosu a celkového R pre test aj pre
   celé obdobie. Poznámka: bootstrap obchodov ignoruje časovú
   štruktúru (obchody sa neprekrývajú, ale ich poradie
   a načasovanie sa stráca) a predpokladá, že obchody sú
   nezávislé rovnako rozdelené pozorovania — toto obmedzenie
   sa v reporte výslovne uvedie. Bootstrap obchodov odpovedá
   na otázku „aká je neistota celkového výnosu pri danom
   súbore obchodov", nie na otázku „aká je neistota Sharpe".
2. **(b) Blokový bootstrap denných výnosov — pre CI Sharpe.**
   Prevzorkovanie BLOKOV po sebe idúcich denných výnosov
   equity krivky, aby sa zachovala autokorelácia výnosov:
   metóda moving block bootstrap s pevnou dĺžkou bloku
   **20 obchodných dní** (primárne; robustnostná kontrola
   s dĺžkou 10 a 40 dní), bloky sa losujú s náhradou
   a skladajú sa (s cyklickým zavinutím na konci série),
   kým rekonštruovaná séria nemá rovnaký počet výnosov ako
   pôvodný segment. Pre každú rekonštruovanú sériu sa Sharpe
   počíta **ROVNAKOU metodikou ako v pôvodnom reporte**:
   (mean(r) − rf/252) / std(r, ddof=1) × √252, rf = 0,0,
   r_i sú denné výnosy obchodných dní (presný vzorec je
   v úvode tohto plánu, časť „Metodika metrík"). 10 000
   opakovaní (počet fixný pred prvým behom). Výstup: 95 % CI
   Sharpe testu a celého obdobia. Blokový bootstrap odpovedá
   na otázku „aká je neistota Sharpe pri zachovanej časovej
   štruktúre výnosov" — je to iná otázka než v bode (a)
   a výsledky sa **nesmú miešať** (CI výnosu z (a) a CI Sharpe
   z (b) sú dva rôzne intervaly pre dve rôzne veličiny).
   Obmedzenie: autokorelácia sa zachováva vnútri blokov,
   ale láme sa na hraniciach blokov — uvedie sa v reporte.
3. **(c) Permutačný nulový model — presná definícia.**
   Nulový model: náhodné načasovanie vstupov, všetko ostatné
   rovnaké ako stratégia. Generovanie:
   - **Oprávnené dni:** obchodné dni po warm-upe (od prvej
     platnej SMA(50), 1970-03-16), pričom vstup na otvorení
     ďalšieho dňa musí existovať (posledný deň série nie je
     oprávnený ako signálny deň).
   - **Losovanie:** cieľový počet obchodov je rovnaký ako
     stratégia v danom segmente (tréning 114, test 44).
     Vstupné dni sa losujú **rovnomerne bez náhrady z voľných
     dní** — voľný deň je oprávnený deň, ktorý neleží vnútri
     intervalu žiadneho už prijatého obchodu (od vstupu po
     výstup). Losuje sa postupne: vyberie sa náhodný voľný
     deň, obchod sa simuluje (výstup podľa pravidla nižšie),
     jeho interval sa označí ako obsadený a losuje sa ďalej,
     až kým sa nedosiahne cieľový počet alebo sa neminú voľné
     dni. Dosiahnutý počet sa zaznamená; ak je počet obchodov
     v testovom segmente pod 90 % cieľa (menej než 40 zo 44),
     beh je NEPLATNÝ a zahodí sa (pozri pravidlá platnosti
     nižšie).
   - **Smer:** len long (rovnako ako stratégia).
   - **Výstup:** stop-loss 1,5× ATR(14) od vstupu ALEBO
     výstupný signál SMA crossoveru (SMA(20) prekríži SMA(50)
     zhora — rovnaké pravidlo ako stratégia), podľa toho, čo
     nastane skôr; gap cez stop alebo cez signál sa vykoná
     za open dňa (rovnako ako stratégia).
   - **Náklady:** spread 0,35 USD, sklz 0,10 USD na stranu,
     komisia 0 (rovnaké ako stratégia).
   - **Veľkosť pozície:** rovnaký cost-aware sizing —
     riziko 0,25 % aktuálneho equity, plánovaná strata pri
     normálnom zásahu stopu vrátane nákladov = riziko.
   - **Equity:** likvidačná hodnota vrátane všetkých nákladov
     (rovnaký výpočet ako stratégia).
   - **Limity:** max drawdown 8 % (halt do konca úseku)
     a denný limit 1 % (pauza nových vstupov) — rovnaké ako
     stratégia; **bez resetu na hranici** (kontinuálny beh,
     pozri časť 1, bod 4).
   - **Rozdelenie na segmenty:** jeden spojitý beh cez celé
     obdobie; obchody sa priraďujú podľa dátumu UZAVRETIA
     a P&L obchodu prechádzajúceho cez hranicu sa delí
     podľa hranice (rovnaká konvencia ako v reporte).
   - **Náhodné je LEN načasovanie vstupu.** Všetko ostatné
     (smer, stop, náklady, sizing, equity, limity, dáta,
     obdobie) je identické so stratégiou — preto je nulový
     model porovnateľný: meria hodnotu **načasovania vstupov**
     (SMA signálu) a nič iné.
   - **Opakovania a p-hodnota (Zmena voči v2 č. 4):** 10 000
     PLATNÝCH behov (B = 10 000; počet fixný pred prvým
     behom). Pre každý beh Sharpe testu (rovnaká metodika
     ako v reporte) a celkový výnos testu.
     **p-hodnota = (k + 1) / (B + 1)**, kde k = počet platných
     behov so Sharpe testu ≥ 0,34 (pozorovaná hodnota testu)
     a B = 10 000 (korekcia konečného počtu simulácií —
     p-hodnota nikdy nie je presne 0). Sekundárne: p-hodnota
     pre celkový výnos testu ≥ +10,17 % rovnakým vzorcom.
   - **Platné a zahodené simulácie — presné pravidlá (Zmena
     voči v2 č. 4):** beh je PLATNÝ, ak dosiahne aspoň 90 %
     cieľového počtu obchodov v testovom segmente (aspoň 40
     zo 44). Beh, ktorý tento počet nedosiahne, je NEPLATNÝ
     (konštrukčné zlyhanie — náhodný výber nedokázal
     umiestniť dosť neprekrývajúcich sa obchodov) a ZAHODÍ
     sa. Beh, ktorý dosiahne drawdown halt 8 % alebo dennú
     pauzu, je PLATNÝ — halt je legitímny výsledok náhodnej
     stratégie, nie dôvod na vyhodenie (vyhadzovanie
     haltovaných behov by nulový model systematicky
     vylepšovalo). Losuje sa, až kým nie je 10 000 platných
     behov; vykazuje sa: počet pokusov (všetky pokusy
     vrátane zahodených), počet platných behov (B = 10 000),
     počet zahodených behov a ich podiel z pokusov.
     **Žiadne dodatočné vyhadzovanie po zhliadnutí
     výsledkov** — pravidlá platnosti sú dané týmto plánom
     pred prvým behom; akékoľvek vyhadzovanie nad rámec
     týchto pravidiel by vytvorilo výberové skreslenie.
4. **(d) Viacnásobné testovanie — Deflated Sharpe Ratio
   (Zmena voči v2 č. 1 — oprava jednotiek Sharpe).**
   Projekt netestoval jednu stratégiu, ale štyri — a len
   zlato vyzerá dobre. Pravdepodobnosť, že aspoň jedna
   zo štyroch stratégií vyjde dobre náhodou, je vyššia než
   pri jednej. **Deflated Sharpe Ratio (DSR, Bailey
   & López de Prado, 2014)** túto selekciu zohľadňuje:
   DSR = Φ((SR̂ − SR₀) / √Var(SR̂)), kde Φ je distribučná
   funkcia štandardného normálneho rozdelenia, SR̂ je
   pozorovaný Sharpe testu, Var(SR̂) je rozptyl
   odhadu Sharpe, SR₀ je očakávané maximum Sharpe pri
   N pokusoch za nulovej hypotézy:
   SR₀ = √Var(SR̂) × [(1−γ)·Φ⁻¹(1−1/N) + γ·Φ⁻¹(1−1/(N·e))],
   γ ≈ 0,5772 (Eulerova–Mascheroniho konštanta),
   e ≈ 2,71828. Rozptyl odhadu — korektná autokorelačne
   robustná metóda (Zmena voči v2.1 č. 1, možnosť (a)):
   Var(SR̂) = (1/T) × ∇ĝ′ Ω̂ ∇ĝ,
   kde ∇ĝ je gradient Sharpeho funkcie a Ω̂ je Newey-West
   HAC odhad dlhodobej kovariančnej matice momentového
   vektora (definícia nižšie). γ₃ je šikmosť a γ₄ špicatosť
   výnosov (vystupujú len v IID špeciálnom prípade).
   **JEDNOTKY — oprava voči v2 (kritická):** SR̂ a T musia
   byť v rovnakých jednotkách. Vo v2 bol do vzorca dosadený
   ANUALIZOVANÝ Sharpe 0,34 pri T = 4 362 denných výnosov —
   to je chyba jednotiek, ktorá DSR nafúkla takmer na 1,0
   (pozri ilustračný výpočet nižšie). Správne: pri
   T = 4 362 denných výnosov sa použije **DENNÝ Sharpe
   SR̂ = 0,34 / √252 ≈ 0,0214**. Všetky čísla vo vzorci
   aj v kritériu sú prepočítané v denných jednotkách.
   **Rozptyl odhadu Sharpe — korektná autokorelačne robustná
   metóda (Zmena voči v2.1 č. 1, možnosť (a)).** V2.1 používala
   štandardný IID vzorec Var(SR̂) = (1/T)·[1 − γ₃·SR̂ +
   (γ₄−1)/4·SR̂²] s náhradou T za T_eff = T / VIF, kde VIF
   je Bartlettov faktor z autokorelácií denných výnosov.
   **To NIE JE to isté ako Lo (2002).** Náhrada T za T_eff je
   len heuristická úprava efektívnej vzorky: škáluje rozptyl
   podľa autokorelácie prvého momentu (strednej hodnoty
   výnosov), ale nezachytáva plnú kovariančnú štruktúru —
   najmä autokoreláciu štvorcových výnosov (ktorá určuje
   neistotu odhadu rozptylu) ani kovarianciu medzi odhadom
   strednej hodnoty a odhadom rozptylu. Lo (2002) odvodzuje
   asymptotický rozptyl odhadu Sharpe delta-metódou
   (GMM) na momentových podmienkach — a táto metóda sa
   v tejto verzii plánu IMPLEMENTUJE:
   - **Momentové podmienky:** pre denné výnosy r_t
     (t = 1..T, T = 4 362) platí E[r_t − μ] = 0
     a E[r_t² − ν] = 0, kde ν = E[r_t²] = μ² + σ².
     Momentový vektor je m_t = (r_t, r_t²)′.
   - **Sharpeho funkcia:** SR = g(μ, ν) = μ / √(ν − μ²),
     t.j. g(a, b) = a / √(b − a²).
   - **Gradient:** ∂g/∂μ = (σ² + μ²) / σ³,
     ∂g/∂ν = −μ / (2σ³), kde σ² = ν − μ²; gradient sa
     vyhodnotí v odhadoch (μ̂, ν̂) z denných výnosov testu.
   - **Dlhodobá kovariančná matica Ω** momentového vektora
     sa odhadne Newey-West (HAC) odhadom s Bartlettovým
     jadrom a lagom L = 20 (predregistrovaný, rovnaký lag
     ako v ostatných HAC výpočtoch plánu):
     Ω̂ = Γ̂₀ + Σ_{j=1}^{20} (1 − j/21)·(Γ̂_j + Γ̂_j′),
     kde Γ̂_j je výberová autokovariančná matica vektora
     m_t pri lagu j.
   - **Rozptyl odhadu:** Var(SR̂) = (1/T)·∇ĝ′ Ω̂ ∇ĝ
     (delta-metóda; SE = √Var(SR̂)). Všetky veličiny sú
     v DENNÝCH jednotkách (SR̂ denný ≈ 0,0214).
   - **IID špeciálny prípad:** pri nezávislých výnosoch sa
     Ω redukuje na súbežnú kovarianciu Cov(m_t) a vzorec
     prejde presne do IID tvaru Lo (2002):
     Var(SR̂) = (1/T)·[1 − γ₃·SR̂ + (γ₄−1)/4·SR̂²],
     kde γ₃ je šikmosť a γ₄ špicatosť (nie exces) výnosov.
     Starý postup s T_eff sa preto RUŠÍ a nahrádza sa
     touto metódou; T_eff sa už pre DSR nepoužíva.
     γ₃ a γ₄ sa odhadnú z denných výnosov testu pri
     implementácii (vystupujú len v IID špeciálnom prípade,
     nie v HAC výpočte). **Variant T = 44 obchodov
   dosadený do vzorca pre denný Sharpe je ODSTRÁNENÝ:**
   mieša jednotky (počet obchodov nie je počet denných
   pozorovaní) a je metodicky nesprávny. Samostatný DSR
   z obchodných výnosov sa nevytvára: obchody netvoria
   sériu s pevnou frekvenciou, takže predpoklady DSR
   o časovej rade by boli nedefinované; obava z malej
   vzorky 44 obchodov sa namiesto toho rieši HAC rozptylom
   a kontrolami 7a (bootstrap obchodov) a 7c
   (permutačný model), ktoré používajú obchody ako jednotku.
   **Predpoklady DSR (vysvetlené v reporte):**
   (i) odhady Sharpe sú približne normálne rozdelené —
   vyžaduje dostatok pozorovaní; (ii) pokusy sú nezávislé —
   tu je predpoklad **porušený**: tri stratégie EUR/USD
   (SMA, mean reversion, Donchian) sú na rovnakom trhu
   EUR/USD a sú korelované, takže efektívny počet
   nezávislých pokusov je menší než nominálny.
   **N = 4 sa preto uvádza ako NOMINÁLNY počet pokusov
   a závislosť stratégií je OBMEDZENÍM INTERPRETÁCIE DSR
   (Zmena voči v2.1.1 č. 3):** tvrdenie, že použitie
   nominálneho N je automaticky konzervatívne
   (nadhodnocuje SR₀, podhodnocuje DSR — je ťažšie
   prejsť), pri závislých stratégiách NIE JE bez ďalšieho
   dokázané — smer skreslenia závisí od štruktúry
   závislosti a v tomto pláne nie je odvodený. DSR sa
   preto interpretuje s týmto obmedzením; robustnosť
   N = 7 zostáva v platnosti. Prah DSR 0,95 ani ostatné
   kritériá sa nemenia;
   (iii) počet pokusov N je známy a správne definovaný —
   neformálne pokusy (nápady, ktoré sa nikdy nespustili)
   sa nepočítajú, ale ak existovali, N je podhodnotené
   a DSR je optimistický — v reporte sa výslovne uvedie,
   čo sa počítalo a čo nie; (iv) šikmosť a špicatosť sú
   odhadnuté z dát a sú zašumené, najmä pri malom počte
   obchodov; (v) autokorelácia je zohľadnená cez HAC odhad
   dlhodobej kovariančnej matice (GMM/delta metóda, lag 20).
   **SMER HAC KOREKCIE (Zmena voči v2.1.2 č. 2):** tvrdenie,
   že HAC rozptyl musí byť pri autokorelácii väčší než IID
   rozptyl, je NESPRÁVNE a v tejto verzii sa opravuje.
   Nie je to všeobecne zaručené: kladná autokorelácia
   rozptyl zväčšuje, záporná ho môže zmenšiť a kovariančné
   členy medzi odhadom strednej hodnoty a rozptylu môžu ísť
   oboma smermi. Skutočný HAC rozptyl preto môže byť VYŠŠÍ
   ALEBO NIŽŠÍ než IID rozptyl a jeho smer sa určí až z dát
   (z odhadnutej HAC matice Ω̂). Bez HAC korekcie by bol
   rozptyl nesprávny (nie nevyhnutne podhodnotený) a DSR
   by bol skreslený (nie nevyhnutne nadhodnotený).
   **Definícia pokusu v tomto projekte:**
   jeden pokus = jedna odlišná stratégia vyhodnotená na
   prekrývajúcich sa dátach. **N = 4** (XAU/USD SMA,
   EUR/USD SMA, EUR/USD mean reversion, EUR/USD Donchian).
   Tri kolá opráv fázy 2 sa ako samostatné pokusy
   NEPOČÍTAJÚ (boli to opravy tej istej stratégie, nie nové
   stratégie), ale ako robustnostná kontrola sa DSR
   vypočíta aj pre **N = 7** (4 stratégie + 3 kolá opráv
   ako samostatné vyhodnotenia) a uvedie sa vedľa
   primárneho výsledku.
   **Ilustračný výpočet (nie je to výsledok validácie —
   Ω̂ sa odhadne až pri implementácii):**
   pri normálnych výnosoch (γ₃ = 0, γ₄ = 3) a bez
   autokorelácie (HAC odhad = súbežná kovariancia):
   Var(SR̂) = (1/4 362)·[1 + 0,5×0,0214²] ≈ 0,0002293,
   √Var(SR̂) ≈ 0,01514; SR₀ (N = 4) ≈ 0,01514 × 1,0551
   ≈ 0,0160; DSR = Φ((0,0214 − 0,0160)/0,01514)
   = Φ(0,36) ≈ **0,64**. Za týchto ilustračných predpokladov
   (IID, normálne výnosy) dáva aj korektná GMM/HAC metóda
   rovnakú hodnotu — HAC odhad sa redukuje na súbežnú
   kovarianciu a vzorec prejde do IID tvaru; rozdiel oproti
   starej T_eff metóde sa prejaví až pri autokorelácii
   a nenormalite. Pre porovnanie: nesprávny výpočet
   z v2 (anualizovaný Sharpe 0,34 dosadený do denného
   vzorca) dáva DSR ≈ 1,0 — chyba jednotiek DSR nafúkla
   takmer na istotu. Opravený DSR je za normality ≈ 0,64
   a s autokoreláciou môže byť vyšší alebo nižší než 0,64
   (Zmena voči v2.1.2 č. 2: HAC rozptyl môže byť vyšší
   alebo nižší než IID rozptyl; smer sa určí až z dát);
   skutočná hodnota závisí od odhadnutého Ω̂.
   Prah DSR ≥ 0,95 je preto náročný a zostáva v platnosti —
   jeho prípadné nesplnenie je nález, nie dôvod na zmenu
   prahu.
   **Alternatíva (sekundárna):** Bonferroniho korekcia
   p-hodnoty z permutačného modelu: p_adj = min(1, N·p),
   N = 4; Holmova korekcia sa nepoužíva, lebo sa testuje
   jedna primárna hypotéza (stratégia zlata), nie rodina
   hypotéz. Haircut Sharpe a minimálna dĺžka histórie
   (MinTRL) sa v reporte spomenú ako alternatívy, ktoré
   sa nepoužili, s jednou vetou zdôvodnenia.
5. **(e) Štatistická sila.** Výslovne vyčísliť, čo znamená
   44 obchodov v teste: šírka 95 % CI výnosu a Sharpe
   z bodov (a) a (b), a že intervaly sú zo svojej podstaty
   široké; porovnať šírku CI testu (44 obchodov) s CI
   celého obdobia (158 obchodov). Ak je šírka CI výnosu
   testu väčšia než dvojnásobok bodového odhadu, uplatní
   sa pravidlo o nedostatočných dôkazoch z úvodu.

**VÝSTUPY:**
- (a) Bootstrap obchodov: 95 % CI celkového výnosu testu
  a celého obdobia; 95 % CI celkového R; tabuľka percentilov
  2,5 / 25 / 50 / 75 / 97,5.
- (b) Blokový bootstrap: 95 % CI Sharpe testu a celého
  obdobia (primárne blok 20 dní; robustnosť blok 10 a 40);
  tabuľka percentilov.
- (c) Permutačný nulový model: rozdelenie Sharpe testu
  (medián, 95. percentil), p-hodnota pozorovanej Sharpe 0,34
  ako p = (k + 1) / (B + 1), B = 10 000 platných behov
  (a sekundárne p-hodnota výnosu +10,17 % rovnakým vzorcom);
  dosiahnuté počty obchodov na beh (medián, minimum);
  počet pokusov, počet platných behov a počet aj podiel
  zahodených behov.
- (d) DSR: tabuľka pre N = 4 a N = 7 (SR̂ denný ≈ 0,0214,
  T = 4 362, Ω̂ (HAC, lag 20), ∇ĝ, γ₃, γ₄, Var(SR̂), SR₀, DSR);
  variant T = 44 obchodov ODSTRÁNENÝ (pozri bod (d));
  Bonferroni p_adj; jedna veta o predpokladoch a ich porušení.
- (e) Odsek o štatistickej sile: čo 44 obchodov znamená pre
  šírku intervalov.

**KRITÉRIÁ ÚSPECHU (blokujúce, ak nie je uvedené inak):**
- **7a:** **95 % CI testového výnosu z bootstrapu obchodov
  neobsahuje 0** (dolná hranica > 0).
- **7b:** **Dolná hranica 95 % CI Sharpe testu z blokového
  bootstrapu > 0.**
- **7c (zmenené vo v2.1 — Zmena voči v2 č. 4):** **p < 0,05**
  voči permutačnému nulovému modelu (Sharpe testu), kde
  p = (k + 1) / (B + 1), B = 10 000 platných behov.
- **7d (zmenené vo v2.1.1 — Zmena voči v2.1 č. 1;
  rozhodovacie pravidlo spresnené vo v2.1.3 — Zmena voči
  v2.1.2 č. 3):** **DSR ≥ 0,95** na primárnom variante
  (denný Sharpe ≈ 0,0214, T = 4 362,
  HAC rozptyl (GMM/delta, lag 20), N = 4). Variant N = 7
  sa uvádza pre porovnanie; kritérium sa naň nevzťahuje.
  **Rozhodovacie pravidlo: DSR ≥ 0,95 je PODMIENKA ÚSPECHU
  kritéria 7d; DSR < 0,95 znamená NESPLNENIE kritéria 7d
  (blokujúce zlyhanie).** DSR (7d) a permutačná p-hodnota
  (7c) sú SAMOSTATNÉ kritériá, každé sa posudzuje podľa
  vlastného prahu: DSR ≥ 0,95 nenahrádza zlyhanú p-hodnotu
  (7c) a naopak, p < 0,05 nenahrádza DSR < 0,95. Spúšťač
  nízkej štatistickej sily (c) nepremieňa DSR < 0,95 na
  úspech — verdict 7d určuje výlučne prah DSR — a DSR ≥ 0,95
  neospravedlňuje nízku silu inde (nesignifikantný výsledok
  7b alebo 7c pri nízkej sile zostáva nedostatočným dôkazom
  aj vtedy, keď 7d prejde).
- **7e (nové vo v2, sekundárne):** **Bonferroni upravená
  p-hodnota p_adj < 0,05** (N = 4).
- **7f (blokujúce, pravidlo o nedostatočných dôkazoch —
  Zmena voči v2 č. 5: znenie pravidla je ZJEDNOTENÉ
  s úvodom, doslovne rovnaké):**

  **Pravidlo o nedostatočných dôkazoch:** ak niektorá štatistická
  kontrola nemá dostatočnú vzorku alebo spoľahlivý výsledok,
  označí sa ako **NESPLNENÁ / NEDOSTATOČNÉ DÔKAZY**, nie ako
  úspešná, a počíta sa ako blokujúce zlyhanie. Primárna hypotéza:
  H0: stratégia nemá výhodu (anualizovaný Sharpe ≤ 0);
  H1: anualizovaný Sharpe > 0. Minimálny ekonomicky významný
  efekt (predregistrovaný): anualizovaný Sharpe ≥ 0,3 —
  rovnaký prah, aký projekt používa ako hranicu „sľubnej"
  stratégie (predregistrované kritériá fázy 3, Donchian);
  efekt sa nevyberá dodatočne podľa výsledkov. Hladina
  významnosti: α = 0,05 (jednostranný test). Štatistická sila
  sa počíta ako sila testu na detekciu minimálneho efektu
  δ = 0,3 pri α = 0,05: sila = Φ(δ/SE − z_{1−α}), kde SE je
  štandardná chyba odhadu Sharpe podľa Lo (2002) — delta-metóda
  (GMM) s Newey-West HAC odhadom dlhodobej kovariančnej matice
  momentového vektora (rovnaká metodika ako pri DSR v časti 7,
  bod (d)), z_{1−α} = 1,645. **PREVOD JEDNOTIEK (Zmena voči
  v2.1.1 č. 2):** minimálny efekt δ = 0,3 je ANUALIZOVANÝ
  Sharpe, zatiaľ čo GMM/HAC rozptyl v časti 7, bod (d), je
  v DENNÝCH jednotkách. Pred výpočtom sily sa preto denná SE
  prevedie na anualizovanú SE: SE_annual = SE_daily × √252.
  Až potom sa použije Φ(0,3 / SE_annual − 1,645). Operačné
  spúšťače:
  (a) počet pozorovaní pod vopred stanoveným minimom pre danú
  kontrolu (napr. bootstrap na menej než 30 obchodoch);
  (b) 95 % interval spoľahlivosti je širší než dvojnásobok
  bodového odhadu (|šírka CI| > 2 × |odhad|) a zároveň obsahuje
  aj výrazne kladné, aj výrazne záporné hodnoty; (c) kontrola
  NEDOSIAHNE významnosť (p ≥ 0,05 alebo CI obsahuje 0)
  A ZÁROVEŇ štatistická sila na detekciu minimálneho efektu 0,3
  je pod 0,8 — vtedy výsledok nerozlišuje „žiadna výhoda" od
  „výhoda prítomná, ale nezistená". Významný výsledok
  (p < 0,05) sa nízkou ex ante silou neruší — jeho
  dôveryhodnosť pri výbere spomedzi viacerých stratégií
  posudzuje DSR (časť 7, bod (d)). Toto pravidlo sa aplikuje
  v každej štatistickej časti (5, 6, 7) a je riadkom
  v rozhodovacej tabuľke (časť 8).

  **Rozhodovacie pravidlo pre 7d a zosúladenie so spúšťačom
  sily (Zmena voči v2.1.2 č. 3):** DSR ≥ 0,95 je PODMIENKA
  ÚSPECHU kritéria 7d; DSR < 0,95 znamená NESPLNENIE
  kritéria 7d (blokujúce zlyhanie). DSR (7d) a permutačná
  p-hodnota (7c) sú SAMOSTATNÉ kritériá, každé sa posudzuje
  podľa vlastného prahu: DSR ≥ 0,95 nenahrádza zlyhanú
  p-hodnotu (7c) a naopak, p < 0,05 nenahrádza DSR < 0,95.
  Spúšťač nízkej štatistickej sily (c) nepremieňa
  DSR < 0,95 na úspech — verdict 7d určuje výlučne prah
  DSR — a DSR ≥ 0,95 neospravedlňuje nízku silu inde
  (nesignifikantný výsledok 7b alebo 7c pri nízkej sile
  zostáva nedostatočným dôkazom aj vtedy, keď 7d prejde).
  Nesignifikantný výsledok pri nízkej sile znamená
  NEDOSTATOČNÉ DÔKAZY — nie úspech a nie dôkaz, že
  stratégia výhodu nemá; je to blokujúce zlyhanie
  (kritérium zostáva nesplnené), nie zamietnutie
  stratégie ako takej.

**Rozsah spúšťača (c) — Zmena voči v2.1 č. 2; rozsah pre 7d
  spresnený vo v2.1.3 (Zmena voči v2.1.2 č. 3):** podmienený
  spúšťač (c) sa vzťahuje LEN na kontroly, ktorých sila bola
  vypočítaná pre danú metriku — v tomto pláne sú to kontroly
  založené na Sharpe: blokový bootstrap CI Sharpe (7b)
  a permutačný model (7c), s minimálnym efektom
  anualizovaný Sharpe ≥ 0,3. Pre DSR (7d) sa spúšťač (c)
  ako mechanizmus meniaci verdict NEUPLATŇUJE: verdict 7d
  určuje výlučne prah DSR (DSR ≥ 0,95 úspech, DSR < 0,95
  nesplnenie kritéria) a nízka sila ho nemení ani jedným
  smerom. Sila vypočítaná pre Sharpe NESMIE
  automaticky rozhodovať o bootstrapovom intervale celkového
  výnosu (7a) ani o inej metrike (stabilita v dekádach
  a koncentrácia v časti 5, citlivosť parametrov v časti 6) —
  pre 7a platia spúšťače (a) a (b) (vzorka, šírka CI), nie (c).
  Ak sa má pravidlo v budúcnosti aplikovať na inú metriku,
  treba pre ňu vopred (pred prvým behom) definovať vlastný
  výpočet sily a vlastný minimálny efekt; v tejto verzii plánu
  taký výpočet pre inú metriku neexistuje. Princíp zostáva:
  nízka sila sama osebe neruší významný výsledok, ale
  nesignifikantný výsledok pri nízkej sile znamená nedostatočné
  dôkazy — len tam, kde bola sila pre danú metriku vypočítaná.

  Aplikácia v časti 7: ak je ktorákoľvek z kontrol 7a–7e
  označená podľa tohto pravidla ako NESPLNENÁ /
  NEDOSTATOČNÉ DÔKAZY (vrátane prípadu, že dosiahnutý
  počet obchodov v nulovom modeli je pod 90 % cieľa vo viac
  než 5 % behov), celá časť 7 sa považuje za nesplnenú.
  Spúšťač (c) sa tu aplikuje len na kontroly 7b a 7c
  (Sharpe); pre 7d rozhoduje výlučne prah DSR (DSR ≥ 0,95
  úspech, DSR < 0,95 nesplnenie kritéria) a spúšťač (c) ho
  nemení (Zmena voči v2.1.2 č. 3); pre 7a (bootstrap
  celkového výnosu) platia spúšťače (a) a (b), nie (c) —
  sila pre Sharpe o ňom nerozhoduje (Zmena voči v2.1 č. 2).
  Ilustračný výpočet sily — pozri úvod.

---

## 8. Pravidlá schválenia alebo odmietnutia

> **Zmena voči v2 č. 10:** rozhodovacia tabuľka je zosúladená
> s novými kritériami z opráv 1–9 (1c halt, 2a Theil-Sen,
> 3b denný benchmark, 5b prepočet, 7c (k+1)/(B+1), 7d denný
> DSR, 7f zjednotené pravidlo) a jednotky sú zjednotené
> (p. b. pre rozdiely percent).

**CIEĽ:** jednoznačné, vopred dané rozhodnutie — bez priestoru
na dodatočné prekrúcanie kritérií po zhliadnutí výsledkov.

**VSTUPY:**
- Výsledky častí 1–7 s vyhodnotením ich kritérií.

**POSTUP:**
1. Vyplniť rozhodovaciu tabuľku nižšie — každé kritérium
   sa označí SPLNENÉ / NESPLNENÉ / NEDOSTATOČNÉ DÔKAZY
   na základe čísel z častí 1–7. Tretia hodnota
   (NEDOSTATOČNÉ DÔKAZY) sa používa tam, kde to povoľuje
   pravidlo z úvodu, a počíta sa ako NESPLNENÉ.
2. Rozhodnutie sa robí **raz**, na predregistrovaných
   kritériách z tohto plánu. Žiadne opätovné behy s upravenými
   kritériami, žiadne „ešte jeden test, aby to vyšlo".
3. Ak stratégia zlyhá v ktoromkoľvek blokujúcom kritériu,
   je **ODMIETNUTÁ** ako obchodná stratégia (aj keby ostatné
   kritériá prešli) a ide do archívu ako neúspešný experiment
   — rovnako ako tri stratégie EUR/USD z fázy 3.
4. Ak prejde všetkými blokujúcimi kritériami, je
   **SCHVÁLENÁ NA ĎALŠÍ KROK** — a len na ten: papierové
   sledovanie s živými dátami po 23. decembri 2026
   (skutočne nové dáta, ktoré stratégia nevidela — pozri
   záver plánu) a/alebo ďalší výskum. Varovania sa
   v schvaľovacom rozhodnutí uvedú a sledujú sa pri
   papierovom sledovaní.

**VÝSTUPY:**
- Vyplnená rozhodovacia tabuľka (nižšie).
- Jedna veta rozhodnutia: SCHVÁLENÁ NA ĎALŠÍ KROK /
  ODMIETNUTÁ, s uvedením, ktoré kritérium rozhodlo.

### Rozhodovacia tabuľka

**Jednotky v tabuľke (Zmena voči v2 č. 10):** **%** = relatívna
hodnota alebo podiel (napr. výnos, podiel z G+); **p. b.
(percentuálny bod)** = rozdiel dvoch percentuálnych hodnôt
(napr. rozdiel výnosov, rozdiel sadzieb, odchýlka výnosov);
**Sharpe** = čisté číslo (rozdiely Sharpe sa uvádzajú ako
čísla s označením „Sharpe", nie v % ani v p. b.);
**pravdepodobnosť / p-hodnota / DSR** = čisté číslo 0–1.
Všetky kritériá z opráv 1–9 majú v tabuľke svoj riadok
s rovnakým znením a rovnakým prahom ako v príslušnej časti.

| # | Kritérium | Typ | Prah | Výsledok |
|---|---|---|---|---|
| 1a | Kontrola kódu: blokujúce nálezy | blokujúce | 0 | |
| 1b | Nezávislé prepočítanie: equity do 0,01 €, Sharpe do 0,01, PF do 0,01, win rate do 0,1 pb, max DD do 0,01 pb, počet obchodov presne | blokujúce | zhoda v tolerancii | |
| 1c | Kontinuálny prepočet bez resetu: testový výnos kladný; rozdiel konečného equity testu oproti verzii s resetom < 1 %; počet obchodov testu rovnaký; drawdown halt 8 % v kontinuálnom behu NEDOSIAHNUTÝ | blokujúce | viď prah | |
| 2a | Audit dát — úrovne: medián pomeru Stooq/LBMA do 0,5 % od 1,0; IQR (Q3 − Q1, percentily typ 7) do ±1 %; trend nesignifikantný (95 % CI Theil-Senovho sklonu z blokového bootstrapu obsahuje 0 ALEBO |sklon| < 0,01 % za rok); EUR/USD medián do 0,2 % | blokujúce | viď prah | |
| 2b | Audit dát — výnosy: korelácia výnosov XAU ≥ 0,98; priemerná \|odchýlka\| < 0,3 pb; EUR/USD ≥ 0,995 a < 0,05 pb | blokujúce | viď prah | |
| 2c | Audit dát — veľké odchýlky: 0 nevysvetlených dní s \|rozdielom výnosov\| > 2 pb | blokujúce | 0 | |
| 2d | Audit dát — pokrytie: žiadna nevysvetlená medzera > 6 dní od 1970; cutoff 1970 potvrdený | blokujúce | 0 | |
| 3a | B&H: Sharpe stratégie > Sharpe B&H AJ max DD stratégie < max DD B&H (na teste) | blokujúce | obe naraz | |
| 3b | B&H — denný benchmark: Sharpe stratégie > Sharpe denného benchmarku s konštantnou expozíciou w AJ max DD stratégie < max DD benchmarku (na teste) | blokujúce | obe naraz | |
| 3c | B&H na celom období (obe podmienky ako v 3a) | varovanie | obe naraz | |
| 4a | Citlivosť nákladov: test kladný pri nákladoch držania 1 % p.a. AJ pri spreade 1,00 USD | blokujúce | obe naraz | |
| 4b | ETF scenár: test kladný | blokujúce | > 0 | |
| 4c | Kombinovaný stresový scenár (spread 1 USD, sklz 0,20 USD, držanie 1 % p.a.): test kladný | blokujúce | > 0 | |
| 4d | CFD scenár: test kladný | varovanie | > 0 | |
| 5a | Stabilita: žiadna dekáda > 50 % z G+ celkového P&L; top 3 obchody testu ≤ 50 % z G+ P&L testu | blokujúce | viď prah | |
| 5b | Stabilita: test bez top 3 obchodov z nového kontinuálneho prepočtu (preskočené vstupy, nanovo dimenzované pozície) zostáva kladný | blokujúce | > 0 | |
| 5c | Stabilita: aspoň polovica dekád s dostatočnou vzorkou je kladná | varovanie | ≥ polovica | |
| 5d | Stabilita: žiadna časť 5 nie je označená ako NEDOSTATOČNÉ DÔKAZY z dôvodu malej vzorky | blokujúce | 0 takých | |
| 6a | Citlivosť parametrov: žiadny útes (žiadny sused neotočí znamienko výnosu testu; Sharpe žiadneho suseda neklesne pod 0,04) | blokujúce | viď prah | |
| 6b | Citlivosť parametrov: aspoň 2/3 okolitých variantov kladné na teste | varovanie | ≥ 4 zo 6 | |
| 7a | Bootstrap obchodov: 95 % CI testového výnosu neobsahuje 0 | blokujúce | dolná hranica > 0 | |
| 7b | Blokový bootstrap: dolná hranica 95 % CI Sharpe testu > 0 | blokujúce | > 0 | |
| 7c | Permutačný nulový model: p < 0,05 (Sharpe testu), p = (k + 1) / (B + 1), B = 10 000 platných behov | blokujúce | p < 0,05 | |
| 7d | DSR (primárny, denný Sharpe ≈ 0,0214, T = 4 362, HAC (GMM/delta, lag 20), N = 4) ≥ 0,95; DSR < 0,95 = nesplnenie kritéria (samostatné kritérium voči 7c; spúšťač sily ho nemení) | blokujúce | ≥ 0,95 | |
| 7e | Bonferroni upravená p-hodnota p_adj < 0,05 (N = 4) | blokujúce | p_adj < 0,05 | |
| 7f | Žiadna štatistická kontrola v časti 7 nie je označená ako NEDOSTATOČNÉ DÔKAZY (pravidlo zjednotené s úvodom: H0 Sharpe ≤ 0, minimálny efekt Sharpe ≥ 0,3, α = 0,05) | blokujúce | 0 takých | |
| 8a | Papierové sledovanie: návrh je súčasťou záveru; vyhodnotenie až po 6–12 mesiacoch na budúcich dátach | budúci krok | N/A teraz | |
| 8b | Pravidlo o nedostatočných dôkazoch: žiadna kontrola nebola označená ako úspešná pri nedostatočných dôkazoch | blokujúce | 0 takých | |

**Čo schválenie NEZNAMENÁ (výslovne):**
- Nie je to súhlas s reálnym obchodovaním.
- Nie je to súhlas s nasadením peňazí (ani malých).
- Nie je to súhlas s pripojením brokera.
- Nie je to vyhlásenie, že stratégia bude zarábať v budúcnosti.
- **Nie je to dôkaz, že výsledok nie je náhoda** — je to len
  posúdenie, že historické dôkazy podporujú existenciu
  stabilnej obchodnej výhody.
- Je to len: „stratégia prešla predregistrovanou validáciou
  a má zmysel ju ďalej papierovo sledovať na nových dátach".

---

## Záver plánu

> **Zmena voči v1:** doplnený návrh papierového sledovania
> (minimálne 6–12 mesiacov na budúcich dátach bez zmeny
> stratégie) ako budúci krok po schválení.

**Výstupy validácie (čo vznikne):**
1. Jeden súhrnný validačný report
   (`results/phase2_validation_report.md`): výsledky častí 1–8,
   vyplnená rozhodovacia tabuľka, rozhodnutie jednou vetou.
2. Podkladové tabuľky a dáta: porovnanie s druhým zdrojom
   (časť 2, vrátane troch samostatných zložiek), benchmarky B&H
   a denný benchmark s konštantnou expozíciou (časť 3), tabuľka
   citlivosti nákladov s bodom zvratu a tromi pomenovanými
   scenármi (časť 4, náklady držania za kalendárne dni),
   tabuľky po dekádach a 5-ročných oknách s kontrafaktuálom
   bez top 3 obchodov z nového kontinuálneho prepočtu
   (časť 5), tabuľka okolitých variantov (časť 6),
   bootstrap a Monte Carlo rozdelenia s p-hodnotou
   p = (k + 1) / (B + 1), DSR s denným Sharpe a Bonferroni
   korekciou (časť 7), tabuľka reset vs bez resetu (časť 1),
   denný equity/position ledger (časť 1).
3. Zoznam nálezov kontroly kódu (časť 1) s klasifikáciou
   blokujúce / neblokujúce / poznámka; prípadné opravy textu
   reportu ako samostatný commit (bez zmeny parametrov
   a výsledkov).

**Odhadované poradie krokov:**
1. Časť 1 (kontrola kódu vrátane kontinuálneho prepočtu bez
   resetu) + časť 2 (audit dát) — nezávislé od seba, môžu
   bežať paralelne; ak ktorákoľvek z nich nájde blokujúci
   problém, zvyšné časti sa nespúšťajú, kým sa nerozhodne
   o ďalšom postupe.
2. Časť 3 (benchmarky s expozíciou) + časť 5 (stabilita) — len
   z existujúcich výsledkov, žiadne nové behy backtestu.
3. Časť 4 (citlivosť nákladov vrátane pomenovaných scenárov)
   + časť 6 (citlivosť parametrov) — nové behy backtestu
   s fixnými mriežkami z tohto plánu.
4. Časť 7 (bootstrap obchodov, blokový bootstrap, permutačný
   nulový model, DSR, Bonferroni).
5. Časť 8 (rozhodnutie) a súhrnný validačný report.

### Papierové sledovanie — budúci krok po schválení (nové vo v2)

Ak je stratégia schválená na ďalší krok, nasleduje **papierové
sledovanie na budúcich dátach** — toto je skutočne nový
nezávislý test (na rozdiel od rozdelenia už známych dát):
- **Trvanie:** minimálne **6–12 mesiacov** od schválenia;
  cieľové trvanie 12 mesiacov, minimálne 6 mesiacov.
- **Zmrazené parametre:** SMA(20)/SMA(50), stop 1,5× ATR(14),
  riziko 0,25 %, náklady a limity presne ako vo fáze 2 —
  **žiadna zmena stratégie počas sledovania**.
- **Predregistrácia:** každý signál a každý obchod sa
  zaznamená vopred (dátum signálu, vstupná cena, veľkosť,
  stop) hneď, ako vznikne — nie spätne po zhliadnutí výsledku.
- **Priebežné vyhodnotenie:** mesačný záznam (signály, obchody,
  equity), bez zásahov do pravidiel; priebežné vyhodnotenie
  po 6 mesiacoch je len informatívne (malá vzorka — pravidlo
  o nedostatočných dôkazoch sa naň vzťahuje).
- **Záverečné vyhodnotenie po 12 mesiacoch** (alebo po 6
  mesiacoch, ak je výsledok už rozhodujúci podľa
  vopred daného pravidla: spustený drawdown halt alebo
  kumulatívny výnos pod −8 % — potom sa sledovanie ukončí
  predčasne s verdiktom ODMIETNUTÁ): (a) kumulatívny výnos
  sledovania ≥ 0, (b) žiadny spustený drawdown halt,
  (c) signály boli vykonané presne podľa zmrazených pravidiel
  (implementačná vernosť). 6–12 mesiacov je príliš krátkych
  na štatistické potvrdenie výhody (očakávane len ~5–10
  obchodov) — sledovanie je preto predovšetkým kontrolou
  živej implementácie a prvým skutočne novým testom, nie
  dôkazom.
- **Po sledovaní:** pri splnení kritérií → ďalší krok sa
  rozhodne až vtedy (predĺžené sledovanie alebo nové
  rozhodnutie; NIE automaticky živé obchodovanie). Pri
  nesplnení → stop, stratégia ide do archívu.

**Implementácia validácie začne až po Radkovom schválení
tejto verzie 2.1.3 a po ďalšej nezávislej kontrole tejto verzie.**
Do schválenia sa nič neprogramuje, nič nespúšťa a nič nemení.

---

## Zoznam vykonaných úprav voči v2.1.2 (3 body)

1. **Theil-Sen bootstrap — centrovanie rezíduí** — sekcia 2,
   krok 3: pred blokovým prevzorkovaním sa rezíduá centrujú
   (εᶜ_t = ε_t − mean(ε)); intercept je určený mediánom
   rezíduí, preto ich priemer nemusí byť presne nula;
   pri 10 000 bootstrapových opakovaniach sa používajú
   centrované rezíduá (y*_t = α̂ + β̂·t + εᶜ*_t); centrovanie
   nemení vnútroblokovú autokoreláciu.
2. **HAC rozptyl — smer** — sekcia 7, bod (d): opravené
   tvrdenie, že HAC rozptyl musí byť pri autokorelácii
   väčší než IID rozptyl (predpoklad (v) a ilustračný
   výpočet); skutočný HAC rozptyl môže byť vyšší alebo
   nižší než IID rozptyl a jeho smer sa určí až z dát.
3. **DSR a nedostatočné dôkazy — rozhodovacie pravidlo pre 7d**
   — kritérium 7d, riadok 7d v tabuľke, pravidlo v úvode
   aj v časti 7f (doslovne identické): DSR ≥ 0,95 je
   podmienka úspechu, DSR < 0,95 znamená nesplnenie
   kritéria DSR; DSR (7d) a permutačná p-hodnota (7c) sú
   samostatné kritériá; spúšťač nízkej sily nepremieňa
   DSR < 0,95 na úspech; rozsah spúšťača (c) spresnený
   (7b a 7c; pre 7d rozhoduje výlučne prah DSR).

Ostatné časti plánu (úvod okrem pravidla z bodu 3, sekcie 1,
3, 4, 5, 6, rozhodovacia tabuľka okrem riadka 7d, papierové
sledovanie, príloha A) zostali bez zmien.

## Zoznam vykonaných úprav voči v2.1.1 (3 body)

1. **Theil-Sen blokový bootstrap** — sekcia 2, krok 3:
   starý postup (náhodné spájanie blokov dvojíc (čas, pomer)
   s novým súvislým časovým indexom) NAHRADENÝ blokovým
   bootstrapom detrendovaných rezíduí: odhad trendu
   (sklon β̂, intercept α̂ = medián(y_t − β̂·t)), rezíduá
   ε_t = y_t − (α̂ + β̂·t), prevzorkovanie rezíduí
   v blokoch po 20 dňoch, bootstrapová séria
   y*_t = α̂ + β̂·t + ε*_t na pôvodnom časovom indexe,
   nanovo Theil-Senov sklon pri každom z 10 000 opakovaní,
   95 % CI = 2,5. a 97,5. percentil; zdôvodnenie (trend
   nedotknutý, lokálna časová štruktúra zachovaná, žiadne
   umelé skoky trendu na hraniciach blokov).
2. **Štatistická sila — jednotky** — úvod a časť 7f:
   výslovne doplnený prevod dennej SE na anualizovanú SE
   (SE_annual = SE_daily × √252) pred výpočtom sily;
   ilustračný výpočet skontrolovaný a zosúladený
   (SE_daily ≈ 0,0151 → SE_annual ≈ 0,24, sila ≈ 0,35);
   pravidlo zostáva doslovne identické v úvode aj v 7f.
3. **DSR a závislosť stratégií** — sekcia 7, bod (d):
   tvrdenie, že nominálne N = 4 je automaticky
   konzervatívne, UPRAVENÉ — N = 4 je nominálny počet
   pokusov a závislosť stratégií (SMA, mean reversion,
   Donchian na rovnakom trhu EUR/USD) je obmedzením
   interpretácie DSR; prah DSR 0,95 ani ostatné kritériá
   sa nemenia.

Ostatné časti plánu (úvod okrem pravidla z bodu 2, sekcie 1,
3, 4, 5, 6, rozhodovacia tabuľka, papierové sledovanie,
príloha A) zostali bez zmien.

## Zoznam vykonaných úprav voči v2.1 (5 bodov)

1. **DSR — autokorelačne robustný rozptyl** — sekcia 7, bod (d):
   vysvetlené, že náhrada T za T_eff NIE JE Lo (2002);
   implementovaná GMM/delta metóda s Newey-West HAC odhadom
   dlhodobej kovariančnej matice momentového vektora (lag 20);
   IID vzorec je jej špeciálnym prípadom; prah DSR 0,95
   nezmenený; kritérium 7d a riadok 7d v tabuľke.
2. **Nízka štatistická sila — rozsah spúšťača** — úvod a časť 7f:
   spúšťač (c) len pre Sharpe-kontroly (7b, 7c, 7d); pre 7a
   platia len spúšťače (a) a (b); spresnená aplikácia
   v časti 7.
3. **Rozhodovacia tabuľka** — sekcia 8, riadok 2a: doplnená
   alternatívna podmienka (CI obsahuje 0 ALEBO |sklon| <
   0,01 % za rok), zosúladená so sekciou 2.
4. **Sekcia 5** — krok 5: opravený chybný odkaz na kritérium
   5b na správne označenie 5d; ostatné odkazy na kritériá
   v sekcii 5 a v tabuľke skontrolované a sedia.
5. **Theil-Sen** — sekcia 2, krok 3: presný popis konštrukcie
   blokového bootstrapového intervalu (bloky dvojíc
   (čas, pomer), časový index 1..n v prevzorkovanom poradí).

Ostatné časti plánu (úvod okrem pravidla z bodu 2, sekcie 1, 3,
4, 6, papierové sledovanie, príloha A) zostali bez zmien.

## Zoznam vykonaných úprav voči v2 (10 bodov)

1. **DSR — jednotky Sharpe** — sekcia 7, bod (d): denný Sharpe
   ≈ 0,0214 pri T = 4 362; variant T = 44 ODSTRÁNENÝ;
   T_eff s korekciou na autokoreláciu; ilustračný výpočet
   DSR ≈ 0,64; kritérium 7d a riadok 7d v tabuľke.
2. **Buy & Hold — denný benchmark** — sekcia 3, krok 4,
   kritérium 3b, výstupy a riadok 3b v tabuľke: odstránené
   výpočty „výnos / expozícia" a „B&H × expozícia"; denný
   benchmark s konštantným podielom w a denným
   rebalansovaním.
3. **Top 3 obchody** — sekcia 5, kroky 2–3, kritérium 5b
   a riadok 5b v tabuľke: kontrafaktuál ako nový kontinuálny
   prepočet; dekádové P&L z denných príspevkov do equity.
4. **Permutačný model** — sekcia 7, bod (c): p-hodnota
   p = (k + 1) / (B + 1), B = 10 000 platných behov; presné
   pravidlá platných/zahodených simulácií; kritérium 7c
   a riadok 7c v tabuľke.
5. **Nedostatočné dôkazy** — úvod a časť 7f: pravidlo
   ZJEDNOTENÉ do doslovne rovnakého znenia; definícia
   štatistickej sily, H0/H1, minimálny efekt Sharpe ≥ 0,3,
   α = 0,05; riadok 7f v tabuľke.
6. **Náklady držania** — sekcia 4, krok 1 a stresové scenáre:
   počítanie zo skutočných kalendárnych dní držania
   vrátane víkendov a sviatkov.
7. **Kontinuálny risk test** — sekcia 1, kritérium 1c
   a riadok 1c v tabuľke: v kontinuálnom behu nesmie byť
   dosiahnutý drawdown halt 8 %.
8. **Audit dát** — sekcia 2, krok 3 a kritérium 2a
   a riadok 2a v tabuľke: trend Theil-Sen + blokový bootstrap
   CI; IQR presne definované (Q3 − Q1, percentily typ 7).
9. **Vstupy nezávislého prepočtu** — sekcia 1, VSTUPY: výslovne
   doplnený denný equity/position ledger s likvidačnou
   hodnotou.
10. **Rozhodovacia tabuľka** — sekcia 8: zosúladenie všetkých
    nových kritérií s tabuľkou; poznámka o jednotkách
    (%, p. b., Sharpe, pravdepodobnosť).

Ostatné časti plánu (úvod okrem pravidla z bodu 5, sekcia 6
citlivosť parametrov, papierové sledovanie, príloha A)
zostali bez zmien.

## Potvrdenie: tento dokument je stále iba plán bez implementácie

- Žiadny kód nebol napísaný ani zmenený; žiadny súbor `.py`,
  config ani dáta sa nemenili.
- Žiadne obchodné simulácie ani backtesty sa nespustili —
  všetky čísla v tomto dokumente sú prevzaté z reportu fázy 2
  pri commite `e5ce03fa` alebo sú ilustračné výpočty
  označené ako také (DSR ≈ 0,64; sila ≈ 0,35).
- Stratégia, jej parametre, dátové obdobia ani výsledky
  fázy 2 sa nemenili.
- Nevznikli nové obchodné stratégie ani ďalšie varianty
  stratégie.
- Implementácia validácie začne až po Radkovom schválení
  tejto verzie 2.1.3 a po ďalšej nezávislej kontrole.

---

## Príloha A — referenčné čísla fázy 2 a ich zdroje

| Číslo | Hodnota | Zdroj |
|---|---|---|
| Tréning: konečné equity | 5 534,39 € | `results/phase2_report.md`, tabuľka tréningu |
| Tréning: výnos / CAGR | +10,69 % / 0,25 % | `results/phase2_report.md` |
| Tréning: obchody / win rate / PF | 114 / 20,18 % / 1,46 | `results/phase2_report.md` |
| Tréning: max DD / Sharpe | 6,93 % / 0,17 | `results/phase2_report.md` |
| Test: konečné equity | 6 097,18 € | `results/phase2_report.md`, tabuľka testu |
| Test: výnos / CAGR | +10,17 % / 0,58 % | `results/phase2_report.md` |
| Test: obchody / win rate / PF | 44 / 25,00 % / 2,35 | `results/phase2_report.md` |
| Test: max DD / Sharpe | 4,63 % / 0,34 | `results/phase2_report.md` |
| Hranica train/test | prvý testovací deň 2010-02-02 | `results/phase2_report.md`, sekcia o hranici |
| Dáta XAU: 14 540 riadkov po joine | 1970-01-05 až 2026-12-23 | `results/phase2_report.md`, sekcia Dáta |
| FX join: max vek 4 dni, 0 vynechaných | as-of, limit 10 dní | `results/phase2_report.md` |
| Parametre (SMA, ATR, stop, riziko) | 20/50, 14, 1,5×, 0,25 % | `config_phase2.json` |
| Náklady | spread 0,35, sklz 0,10, komisia 0 | `config_phase2.json` |
| Limity | DD 8 %, denný limit 1 % | `config_phase2.json` |
| Sharpe: metodika | denné výnosy, √252, rf = 0, ddof=1, bez ffill | `metrics.py`, `results/phase2_report.md` |
| Testy | 42/42 | stav projektu (MEMORY.md) |
| Commity | b7a311df, 604c671f, 6a375cdd, e5ce03fa | stav projektu (MEMORY.md) |
