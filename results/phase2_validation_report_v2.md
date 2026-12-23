# AI-TRADING-SYSTEM — Validácia fázy 2: backtest zlata (XAU/USD)

Validačný report podľa schváleného plánu
`results/phase2_validation_plan_v2_1_3.md` (verzia 2.1.3, schválená
Radkom 23. decembra 2026). Implementácia: 23. decembra 2026.
Stratégia: long-only SMA(20)/SMA(50) crossover, stop 1,5× ATR(14),
riziko 0,25 % na obchod, kapitál 5 000 €, náklady spread 0,35 USD,
sklz 0,10 USD, komisia 0. Hranica train/test: 2010-02-02
(70 % / 30 % podľa počtu riadkov).

**VERZIA 2 tohto reportu (oprava permutačného modelu).** Pôvodný report `results/phase2_validation_report.md` (commit 96792a92) zostáva nedotknutý. Táto verzia mení LEN permutačný nulový model v časti 7 (7c, 7e, 7f) a rozhodovaciu tabuľku: pôvodný test bol PODMIENENÝ (losoval do 10 000 platných behov a zahodil 57,7 % pokusov), nový test je NEPODMIENENÝ (presne 10 000 pokusov, 0 zahodených). Všetky ostatné čísla, verdikty a časti sú prevzaté z v1 reportu bez zmeny. Nový commit: `18729a89` (oprava permutačného modelu; report v2).

## Rozhodnutie

**Stratégia je ODMIETNUTÁ, lebo zlyhala v blokujúcich kritériách
2a/2b/2c (LBMA referencia nie je dostupná — nedostatočné dôkazy),
3a/3b (Sharpe testu 0,34 je pod B&H 0,60 aj pod denným benchmarkom
0,60), 5a/5b (test stojí na troch obchodoch a jedna dekáda tvorí
50,7 % z G+) a 7a/7b/7c/7d/7e/7f (štatistické dôkazy nestačia:
DSR 0,65 < 0,95; nepodmienené p = 0,074; sila 0,35).**

Stratégia ide do archívu ako neúspešný experiment — rovnako ako tri
stratégie EUR/USD z fázy 3. Papierové sledovanie sa nespúšťa (pozri
časť „Papierové sledovanie" nižšie).

## Reprodukovateľnosť

- Python 3.12.3, numpy 1.26.4, pandas 2.1.4, scipy 1.11.4.
- Pevný seed 20261223 pre všetky RNG (numpy Generator).
- Oprava permutačného modelu (v2 reportu): pevný seed 20261224, spúšťač `python3 run_permutation_fix.py`; výstupy v `results/phase2_validation_permutation_fix.json` a v tomto reporte.
- Spúšťač: `python3 run_validation.py` (v koreňovom adresári projektu).
  Všetky výpočty bežia z neho; výsledky sú v
  `results/phase2_validation_results.json`.
- sha256 vstupných dát:
  - `data/xauusd_daily.csv`:
    `a9fdca5bf89e49f956c7410bfb17df3f7f310815bf3ad58c2b21f2dbb342d685`
  - `data/eurusd_daily.csv`:
    `d3a56a0499f700e548a40fd16d3f5e6572ea2ce852054e98ec2450cde4267118`
  - `data/ecb_rate.csv`:
    `b9917f8477ef749dfc4496113d3c6ab926d7d9b329ca372ad7e714d6b931f919`
  - `data/fed_rate.csv`:
    `5f433ad2995007efc38a55f04694d7b26ad1917894092127c88a1703ada0a3e5`
  - `data/ecb_eurusd_reference.csv`:
    `7ebee8406a55a703cb089fbca6113b1983e09fdf337268585f54e69c8cab26a8`
- Metodika metrík (prevzatá z `metrics.py` / plánu): Sharpe z denných
  výnosov obchodných dní, √252, rf = 0, ddof = 1, bez forward-fillu;
  CAGR z kalendárnych dní / 365,25.
- Fáza 2 sa pred validáciou reprodukovala presne existujúcim kódom
  (`python3 run_phase2.py`): výstup je identický s
  `results/phase2_report.md`.

## Súhrn výsledkov fázy 2 (referenčné hodnoty z reportu)

| | Tréning | Test |
|---|---|---|
| Obdobie | 1970-01-05 až 2010-02-01 (10 178 dní) | 2010-02-02 až 2026-12-23 (4 362 dní) |
| Počiatočné equity | 5 000,00 € | 5 534,39 € |
| Konečné equity | 5 534,39 € | 6 097,18 € |
| Celkový výnos | +10,69 % | +10,17 % |
| CAGR | 0,25 % | 0,58 % |
| Sharpe (rf = 0) | 0,17 | 0,34 |
| Profit factor | 1,46 | 2,35 |
| Win rate | 20,18 % | 25,00 % |
| Max drawdown | 6,93 % | 4,63 % |
| Počet obchodov | 114 | 44 |
| Priemerná dĺžka držania | 28,1 dňa | 43,5 dňa |
| Dôvody výstupu | stop 76, signal 33, gap_stop 5 | stop 27, signal 17 |
| Prekročenia denného limitu (1 %) | 4× (1974-02-28; 1979-10-11; 1980-01-25; 1993-08-05) | 1× (2026-01-30, −1,98 %) |
| Drawdown halt (8 %) | žiadny | žiadny |
| Otvorená pozícia cez hranicu | žiadna | — |

Celé obdobie: 5 000,00 → 6 097,18 € (+21,94 %, Sharpe 0,23,
profit factor 1,69, win rate 21,52 %, max drawdown 6,93 %,
158 obchodov).

---

## 1. Nezávislá kontrola zdrojového kódu a výpočtov

### 1a. Kontrola kódu

Kontrolované súbory (commit `e5ce03fa`): `strategy.py`,
`backtest.py`, `indicators.py`, `data_loader.py`, `metrics.py`,
`report.py`, `run_phase2.py`, `config_phase2.json`.

| Kontrolný bod | Výsledok | Kde presne |
|---|---|---|
| Signál po close dňa t; vstup najskôr na open t+1; žiadny lookahead | OK | `strategy.py:generate_signals` (l. 50–68): crossover z close t a t−1; `indicators.py:add_sma` (l. 18–22), `add_atr` (l. 25–38): len dáta do dňa t; `backtest.py:run_backtest` (l. 126): signál sa vyhodnotí na close (krok 4b), vstup na open nasledujúceho dňa s ATR a FX zo signalného dňa (krok 2) |
| Cost-aware sizing: plánovaná strata pri normálnom stope = riziko 0,25 %; min. 0,01 oz, krok 0,01 oz | OK | `strategy.py:position_size` (l. 76–113): `size = (risk_usd − 2 × komisia) / ((entry − stop) + spread/2 + sklz)`, zaokrúhlené nadol na krok 0,01 oz; po zaokrúhlení je plánovaná strata ≤ riziku |
| Stop 1,5× ATR(14) od vstupu; gap cez stop za open (horšia cena) | OK | `strategy.py:compute_stop` (l. 71–73); `backtest.py` (krok 3): `low ≤ stop` → gap (`open < stop`) za open − náklady, dôvod `gap_stop`, inak za stop − náklady, dôvod `stop` |
| Equity = likvidačná hodnota vrátane všetkých nákladov | OK | `backtest.py` (krok 4): `unrealized = ((close − spread/2 − sklz) − entry) × size / eurusd − 2 × komisia / eurusd`; obe komisie sú započítané aj v nerealizovanej časti |
| FX as-of join: len predchádzajúci kurz, nikdy budúci; max vek 10 dní | OK | `data_loader.py:merge_prices_fx_asof` (l. 104–164): `pd.merge_asof(direction="backward", tolerance=10 dní)`; výsledok behu: vynechaných 0 riadkov pre chýbajúci aj pre zastaraný kurz, max skutočne použitý vek 4 dni |
| Indikátory len z dennej série od 1970-01-01; warm-up 50; staršie dáta sa nepoužívajú ani na warm-up | OK | `run_phase2.py:filter_from_date` (l. 79, 126): cutoff sa aplikuje PRED `add_indicators`; prvá platná SMA(50) je 1970-03-16 (50. riadok dennej série) |
| Sharpe: denné výnosy obchodných dní, √252, rf = 0, ddof = 1, bez forward-fillu | OK | `metrics.py:compute_metrics` (l. 49–83): `returns = equity.pct_change().dropna()`, `sharpe = (mean − rf/252) / std(ddof=1) × √252` |
| CAGR: kalendárne roky a skutočný počet pozorovaní | OK | `metrics.py` (l. ~60): `years = (last − first).days / 365,25` |
| Cezhraničný obchod: P&L rozdelené podľa hranice; pre + po = celé v EUR aj USD | OK | `backtest.py:split_segments` (l. 415–547): priradenie podľa dátumu uzavretia, rozdelenie cez likvidačnú hodnotu na hranici; v tomto behu žiadny cezhraničný obchod nebol (žiadna otvorená pozícia na hranici); mechanizmus je pokrytý existujúcimi testami (`test_phase2_fixes.py`, `test_phase2_fixes2.py`) |
| Limity: max drawdown 8 % halt do konca úseku; denný limit 1 % pauza na ďalší deň; reset na hranici | OK — reset overený v kóde | `backtest.py` (l. 277–279): na hranici `segment_peak = equity hranice`, `segment_halted = False`, `pause_row = None`; halt (krok 4a) a pauza (krok 4c) sa vyhodnocujú v každom úseku zvlášť |

**Nálezy — blokujúce: 0.**

Neblokujúci nález (1):
- `report.py`: veta o warm-upe hovorí „prvých 50 riadkov (SMA(50) je
  tam NaN)" — v skutočnosti je SMA(50) NaN v prvých 49 riadkoch,
  prvá platná SMA(50) je 50. riadok (1970-03-16). Nepesnosť textu,
  bez vplyvu na čísla.

Poznámky (4):
- `report.py`: tvrdenie o predchadzajúcom behu (len 2 obchody so
  vstupom pred 1970, oba stratové, spolu −26,41 €) sa nedá overiť
  z aktuálneho kódu a dát — týka sa behu pri commite `6a375cdd`.
- `strategy.py:position_size` / `backtest.py:run_backtest`: sizing
  používa equity na close signálneho dňa aj vtedy, keď bola pozícia
  uzavretá na tom istom opene (overnight gap sa neodrazí) — podľa
  dokumentovanej špecifikácie („equity at close of signal day t").
- `backtest.py:run_backtest`: stop sa kontroluje aj v deň vstupu
  (same-day stop-out je možný) — dokumentované v docstringu modulu.
- `backtest.py:run_backtest`: signálový exit má prednosť pred stopom
  v ten istý deň (pending exit sa vykoná na opene skôr než kontrola
  stopu) — modelovacia voľba, v súlade s „signal exit na opene".
- Tabuľka auditu frekvencie v `report.py` je hardcodovaná, ale jej
  čísla boli overené presne voči raw dátam (700/12/152/14 540 riadkov,
  rozdelenie medzier 11 479/87/2 756/201/16/1).

**Kritérium 1a: SPLNENÉ (0 blokujúcich nálezov).**

### 1b. Nezávislé prepočítanie

Vlastný kód bez použitia `backtest.py` ani `metrics.py`:
rekonstrukcia dennej equity krivky zo zoznamu obchodov a denných cien
(realizované P&L + nerealizované MTM otvorenej pozície v likvidačnej
hodnote). Maximálna odchýlka zrekonštruovanej equity krivky od
originálu: **9,09×10⁻¹³ €**.

| Metrika (test) | Report | Nezávislý prepočet | Rozdiel | Tolerancia |
|---|---|---|---|---|
| Konečné equity | 6 097,18 € | 6 097,18 € | 0,00 € | 0,01 € |
| Celkový výnos | +10,17 % | +10,17 % | 0,00 p. b. | — |
| CAGR | 0,58 % | 0,58 % | 0,00 p. b. | — |
| Sharpe | 0,34 | 0,34 | 0,00 | 0,01 |
| Profit factor | 2,35 | 2,35 | 0,00 | 0,01 |
| Win rate | 25,00 % | 25,00 % | 0,00 p. b. | 0,1 p. b. |
| Max drawdown | 4,63 % | 4,63 % | 0,00 p. b. | 0,01 p. b. |
| Počet obchodov | 44 | 44 | 0 | presne |
| Priemerná dĺžka držania | 43,5 dňa | 43,5 dňa | 0,0 dňa | — |

Tréning: rovnaká zhoda (konečné equity 5 534,39 €, Sharpe 0,17,
profit factor 1,46, win rate 20,18 %, max drawdown 6,93 %,
114 obchodov — všetky rozdiely 0,00).

**Kritérium 1b: SPLNENÉ.**

Denný equity/position ledger: `results/phase2_validation_ledger.csv`
(14 540 riadkov; stĺpce: equity na zatvorení v likvidačnej hodnote,
veľkosť otvorenej pozície v unciach, vstupná cena, nerealizované P&L
v EUR, naakumulované náklady, realizované P&L). Celkové náklady
(spread + sklz; komisia je 0) za celé obdobie: 218,59 €.

Konvencia `cum_costs_eur` v ledgeri: vstupný náklad sa pripočíta pri
FX dňa vstupu, výstupný pri FX dňa výstupu (definičná voľba).

### 1c. Kontinuálny prepočet bez resetu

Jeden spojitý beh cez celé obdobie 1970–2026 bez resetu peaku, haltu
ani pauzy na hranici:

| Testová metrika | S resetom (report) | Bez resetu (kontinuálne) | Rozdiel |
|---|---|---|---|
| Konečné equity testu | 6 097,18 € | 6 097,18 € | 0,00 % |
| Celkový výnos testu | +10,17 % | +10,17 % | 0,00 p. b. |
| Sharpe testu | 0,34 | 0,34 | 0,00 |
| Max drawdown testu (od kontinuálneho peaku) | 4,63 % | 4,63 % | 0,00 p. b. |
| Počet obchodov testu | 44 | 44 | 0 |

- Kontinuálny beh je **identický** s pôvodným (rovnaké obchody,
  maximálna odchýlka equity 0,00 €).
- Drawdown halt 8 % v kontinuálnom behu **nedosiahnutý** (žiadny
  `max_drawdown` event v celom behu).
- Pri hranici nebol aktívny halt ani pauza (vypočítané z
  `limit_events`, nie predpokladané): tréning nebol zastavený
  (`halted_before = False`) a posledné prekročenie denného limitu
  v tréningu bolo 1993-08-05, teda 17 rokov pred hranicou.

**Kritérium 1c: SPLNENÉ.** Reset na hranici testu neulahčil — rozdiel
je nulový.

---

## 2. Audit historických dát a porovnanie s druhým zdrojom

### Frekvencia a integrita (Stooq, raw súbor `data/xauusd_daily.csv`)

| Obdobie | Riadkov | Medián medzery | Max medzera | Frekvencia |
|---|---|---|---|---|
| 1793–1967 | 700 | 91 dní | 94 dní | kvartálne |
| 1968 | 12 | 31 dní | 33 dní | mesačné |
| 1969 | 152 | 1 deň | 31 dní | prechodné |
| 1970–2026 | 14 540 | 1 deň | 6 dní | denné |

Rozdelenie medzier v dennom období: 1 deň 11 479×, 2 dni 87×,
3 dni 2 756× (víkendy), 4 dni 201×, 5 dní 16×, 6 dní 1×
(29. 12. 2003). **Žiadna medzera dlhšia než 6 dní.**
Prvá „medzera" 5 dní (1970-01-05) je prechod z posledného riadka
1969 na prvý denný riadok, nie diera v denných dátach.

Integrita raw súboru (15 404 riadkov): duplicitné dátumy 0,
chýbajúce hodnoty (NaN) 0, nekladné ceny 0, High < Low 0,
High pod Open/Close 0, Low nad Open/Close 0.

FX join: 14 540 riadkov po joine; vynechaných 0 pre chýbajúci kurz
a 0 pre zastaraný kurz; maximálny skutočne použitý vek FX kurzu
4 dni (limit 10 dní).

### 2a/2b/2c — zlato vs LBMA: NEDOSTATOČNÉ DÔKAZY

Voľná LBMA referencia nie je dostupná z ničoho:

1. FRED séria GOLDAMGBD228NLBM bola zrušená v januári 2022 (404).
2. LBMA presunula historické tabuľky do Members' Portal — treba
   prihlásenie a licenciu IBA (účet nemáme, samocertifikáciu
   nerobíme).
3. World Gold Council odstránil historické LBMA dáta 18. marca 2025
   na žiadosť IBA; zostali len priemery za loginom.

Kontrola `find ~/workspace -iname '*lbma*'` vrátila prázdny výsledok.
Auditný modul bol implementovaný kompletne vrátane testov (Theil-Sen
+ blokový bootstrap detrendovaných centrovaných rezíduí aj porovnávacie
funkcie voči LBMA s testami na syntetických dátach), ale porovnanie
sa nedá vykonať — nie je s čím porovnať. Zlatá časť kritérií 2a, 2b
a 2c je preto označená ako **NEDOSTATOČNÉ DÔKAZY** (blokujúce
zlyhanie podľa pravidla z plánu).

### 2a/2b/2c — EUR/USD vs ECB (informácia, nie súčasť verdiktu riadka)

Druhý zdroj: ECB referenčné kurzy EUR/USD
(`data/ecb_eurusd_reference.csv`, 7 163 riadkov, 1999-01-04 až
2026-12-22, zdroj
https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml).
Prekrytie so Stooq: 7 161 dní. (Stooq má 12 222 dátumov pred 1999,
ktoré ECB nemá; ECB má 2 dátumy, ktoré Stooq nemá.)

**2a — úrovne:** medián pomeru Stooq/ECB **1,000139** (0,014 % od 1,0;
prah 0,2 % — splnené), IQR (Q3−Q1, percentily typ 7) **0,004307**
(0,43 %; prah ±1 % — splnené), percentily 1/99: 0,988897 / 1,012055.
Theil-Senov sklon **−0,001393 %/rok**, 95 % CI z blokového bootstrapu
detrendovaných centrovaných rezíduí (blok 20 dní, 10 000 opakovaní)
**[−0,002831; +0,000062] %/rok — obsahuje 0** (splnené). Úrovne
EUR/USD teda s ECB súhlasia.

**2b — denné výnosy:** Pearsonova korelácia denných log výnosov
**0,4497** (prah ≥ 0,995 — nesplnené), priemerná |odchýlka|
**0,4481 p. b.** (prah < 0,05 p. b. — nesplnené), podiel dní nad
0,5 p. b. **33,81 %**. Čísla prah výrazne nespĺňajú.

Vysvetlenie — nejde o chybu dát ani o posun dátumov, ale o **rozdielny
čas merania**: ECB referenčný kurz je fixing o 14:10 CET, zatiaľ čo
Stooq close je kurz na konci dňa. Pomer Stooq/ECB je stacionárny
intradenný gap (std 0,43 %; denná zmena pomeru std 0,61 % ≈
0,43 % × √2; autokorelácia úrovne pomeru −0,02; autokorelácia dennej
zmeny pomeru −0,50 — presne ako rozdiel iid gapu). Korelácia výnosov
pri posune o ±1 deň je nižšia (lag −1: 0,53; lag +1: −0,01) než pri
lagu 0, takže nejde o systematický posun dátumov. Korelácia úrovní
je 0,9994. Dôsledok: prah 2b pre EUR/USD, ako je napísaný v pláne
(„rovnaký typ ceny"), nie je pre porovnanie fixingu s close
dosiahnuteľný žiadnymi správnymi dátami — pozri ODCHÝLKY.

**2c — veľké odchýlky:** dní s |rozdielom výnosov| > 2 p. b.: **58**
(max. 4,84 p. b.). Všetkých 58 je na volatilných dňoch, keď aspoň
jedna zo sérií mala |výnos| > 1 % (napr. 2000-09-22 intervencia G7,
2001-01-03 prekvapivé zníženie sadzieb Fedu, 2001-09-11) — teda
vysvetlené veľkým intradenným pohybom medzi fixingom 14:10 CET
a close, nie chybou dát. Zoznam všetkých 58 dní:
`results/phase2_validation_fx_big_days.csv`. Nevysvetlených ako chyba
dát: 0.

**Obmedzenie pred 1999:** Stooq EUR/USD pred 1999 je syntetická ECU
rekonštrukcia bez druhého zdroja (ECB referenčné kurzy existujú až
od 1999-01-04). Backtest používa FX kurzy od 1950, ale overiť ich
voči druhému zdroju sa dá len od 1999.

### 2d — pokrytie: SPLNENÉ

Žiadna nevysvetlená medzera > 6 dní od 1970 (max. 6 dní,
29. 12. 2003, Vianoce/Nový rok; 5-dňové medzery sú sviatky).
Cutoff 1970 potvrdený: je až po poslednej dlhej medzere (máj 1969)
a po neúplnom roku 1969; staršie dáta sa nepoužívajú ani na warm-up.

**Verdikty časti 2: 2a NEDOSTATOČNÉ DÔKAZY, 2b NEDOSTATOČNÉ DÔKAZY,
2c NEDOSTATOČNÉ DÔKAZY, 2d SPLNENÉ.**

---

## 3. Porovnanie s Buy & Hold zlata a držaním EUR hotovosti

Priemerná expozícia stratégie: podiel dní s otvorenou pozíciou
**31,20 %** na teste (24,69 % na celom období); priemerná veľkosť
pozície voči equity **w = 0,0461** na teste (0,0350 na celom období;
0,0303 na tréningu). Stratégia je teda v priemere investovaná len
z cca 3–5 % kapitálu — to vysvetľuje aj nízky drawdown, aj malý
vplyv nákladov držania (časť 4).

### Test (2010-02-02 až 2026-12-23)

| Benchmark | Konečné equity | Výnos | Sharpe | Max drawdown |
|---|---|---|---|---|
| Stratégia | 6 097,18 € | +10,17 % | 0,34 | 4,63 % |
| Buy & Hold zlata | 23 353,59 € | +321,97 % | 0,60 | 37,04 % |
| Denný benchmark (w = 0,0461) | 5 970,99 € | +7,89 % | 0,60 | 2,01 % |
| EUR hotovosť | 5 534,39 € | 0,00 % | nedefinovaný (nie 0) | 0,00 % |
| Hotovosť s ECB DFR | 6 085,30 € | +9,95 % | 5,46 | 3,14 % |

- **3a: NESPLNENÉ.** Podmienka je Sharpe stratégie > Sharpe B&H AJ
  max DD stratégie < max DD B&H. Sharpe 0,34 < 0,60 — zlyháva prvá
  časť (drawdown 4,63 % < 37,04 % by prešiel). Zlato malo v teste
  obrovský býčí trh (z ~1 100 na ~4 300 USD/oz), takže B&H
  s plnou expozíciou dosiahol +322 %; stratégia s priemernou
  expozíciou 4,6 % z toho zachytila len zlomok.
- **3b: NESPLNENÉ.** Denný benchmark s konštantnou expozíciou w má
  Sharpe 0,60 > 0,34 (max DD 2,01 % < 4,63 % by tiež neprešiel).
  Sharpe je pre konštantný mix takmer nezávislý od w (bez nákladov
  by bol rovnaký ako B&H), takže benchmark s malým w má rovnaký
  Sharpe ako B&H, ale oveľa menší drawdown aj výnos.
- Pozorovanie: stratégia na teste **sotva prekonala hotovosť
  s ECB sadzbou** (+10,17 % vs +9,95 %; 6 097,18 € vs 6 085,30 €).
  Sharpe hotovosti s DFR (5,46) nie je porovnateľný — ide o takmer
  bezrizikovú akrualizáciu; jej max drawdown 3,14 % pochádza
  z obdobia záporných sadzieb ECB (2014–2022). Pre tréning a celé
  obdobie sa hotovosť s DFR nepočíta (sadzby existujú až od 1999).

### Tréning a celé obdobie

| Obdobie | Stratégia Sharpe / max DD | B&H Sharpe / max DD | Denný benchmark Sharpe / max DD |
|---|---|---|---|
| Tréning | 0,17 / 6,93 % | 0,46 / 63,02 % | 0,45 / 2,10 % |
| Celé obdobie | 0,23 / 6,93 % | 0,49 / 63,02 % | 0,48 / 2,43 % |

- **3c (varovanie): NESPLNENÉ.** Na celom období je Sharpe stratégie
  (0,23) pod B&H (0,49), hoci max drawdown je oveľa nižší.

### Ročné hodnoty equity (namiesto grafu)

Hodnoty na konci roka; B&H a denný benchmark sú pre celé obdobie
(nákup na začiatku 1970). Stratégia končí rok 2026 na 6 097,18 €,
B&H na 481 108,41 €, denný benchmark na 6 085,22 €.

| Rok | Stratégia | B&H | Denný benchmark |
|---|---|---|---|
| 1970 | 4 979,04 | 5 203,40 | 5 007,97 |
| 1971 | 4 937,61 | 5 628,28 | 5 021,15 |
| 1972 | 4 939,81 | 8 416,25 | 5 093,58 |
| 1973 | 4 969,26 | 13 825,58 | 5 190,18 |
| 1974 | 5 342,56 | 21 078,81 | 5 276,61 |
| 1975 | 5 240,44 | 18 217,07 | 5 253,76 |
| 1976 | 5 214,41 | 17 382,17 | 5 249,25 |
| 1977 | 5 223,21 | 19 509,51 | 5 274,02 |
| 1978 | 5 243,50 | 23 742,59 | 5 316,38 |
| 1979 | 5 639,49 | 53 729,59 | 5 479,29 |
| 1980 | 5 730,79 | 65 398,54 | 5 540,58 |
| 1981 | 5 721,83 | 53 015,13 | 5 507,24 |
| 1982 | 5 679,49 | 66 701,37 | 5 556,63 |
| 1983 | 5 636,66 | 66 976,90 | 5 568,97 |
| 1984 | 5 604,41 | 62 386,01 | 5 558,92 |
| 1985 | 5 592,76 | 53 253,85 | 5 531,97 |
| 1986 | 5 529,03 | 54 295,61 | 5 539,40 |
| 1987 | 5 541,98 | 53 581,48 | 5 540,03 |
| 1988 | 5 500,79 | 50 221,59 | 5 530,19 |
| 1989 | 5 565,46 | 48 350,08 | 5 525,64 |
| 1990 | 5 624,15 | 41 508,62 | 5 499,40 |
| 1991 | 5 567,92 | 37 831,80 | 5 484,59 |
| 1992 | 5 540,76 | 39 284,79 | 5 493,90 |
| 1993 | 5 697,86 | 49 990,15 | 5 543,10 |
| 1994 | 5 655,28 | 44 426,73 | 5 521,55 |
| 1995 | 5 621,08 | 42 042,55 | 5 511,96 |
| 1996 | 5 607,05 | 42 111,24 | 5 512,82 |
| 1997 | 5 577,84 | 37 346,72 | 5 491,15 |
| 1998 | 5 536,61 | 35 278,68 | 5 481,77 |
| 1999 | 5 624,53 | 40 873,52 | 5 512,97 |
| 2000 | 5 598,19 | 41 257,48 | 5 517,45 |
| 2001 | 5 560,07 | 44 743,22 | 5 534,86 |
| 2002 | 5 715,36 | 46 636,06 | 5 544,50 |
| 2003 | 5 711,20 | 47 352,08 | 5 549,88 |
| 2004 | 5 668,45 | 46 124,02 | 5 546,50 |
| 2005 | 5 623,74 | 62 285,09 | 5 606,31 |
| 2006 | 5 623,67 | 68 834,25 | 5 630,58 |
| 2007 | 5 559,14 | 81 574,05 | 5 665,88 |
| 2008 | 5 548,84 | 89 901,51 | 5 691,72 |
| 2009 | 5 534,39 | 109 355,39 | 5 734,90 |
| 2010 | 5 632,03 | 151 648,60 | 5 804,22 |
| 2011 | 5 612,58 | 172 542,88 | 5 835,46 |
| 2012 | 5 610,42 | 181 529,81 | 5 847,50 |
| 2013 | 5 596,67 | 125 063,92 | 5 775,68 |
| 2014 | 5 614,67 | 139 706,04 | 5 799,90 |
| 2015 | 5 599,49 | 139 655,50 | 5 802,15 |
| 2016 | 5 670,68 | 156 257,37 | 5 827,21 |
| 2017 | 5 646,55 | 155 193,29 | 5 826,60 |
| 2018 | 5 604,27 | 159 824,72 | 5 833,22 |
| 2019 | 5 763,99 | 193 368,29 | 5 873,33 |
| 2020 | 5 733,93 | 222 117,27 | 5 905,35 |
| 2021 | 5 695,64 | 229 821,42 | 5 913,82 |
| 2022 | 5 653,27 | 243 427,51 | 5 927,68 |
| 2023 | 5 621,21 | 267 054,05 | 5 948,35 |
| 2024 | 5 680,12 | 362 280,30 | 6 014,29 |
| 2025 | 6 057,90 | 525 466,21 | 6 096,52 |
| 2026 | 6 097,18 | 481 108,41 | 6 085,22 |

---

## 4. Citlivosť na spread, sklz a náklady financovania zlata

Mriežka 4 × 3 × 4 = 48 behov (všetky hodnoty sú výnos testu):

| | Spread 0,35 | Spread 0,70 | Spread 1,00 | Spread 2,00 |
|---|---|---|---|---|
| Sklz 0,10, držanie 0 % | +10,17 % | +9,89 % | +9,76 % | +9,36 % |
| Sklz 0,20, držanie 0 % | +9,97 % | — | — | — |
| Sklz 0,50, držanie 0 % | +9,66 % | — | — | — |

| Držanie (spread 0,35, sklz 0,10) | Výnos testu | Náklady držania celkom |
|---|---|---|
| 0 % p.a. | +10,17 % | 0,00 € |
| 0,5 % p.a. | +9,61 % | 55,54 € |
| 1 % p.a. | +9,26 % | 110,64 € |
| 2 % p.a. | +8,52 % | 219,18 € |

Najhoršia bunka mriežky (spread 2,00, sklz 0,50, držanie 2 % p.a.):
test **+7,31 %** — stále kladný. Kompletná mriežka:
`results/phase2_validation_cost_grid.csv`.

**Bod zvratu (interval z fixnej mriežky, bez bisekcie):** v žiadnej
dimenzii test neotočí do záporu — spread: nad mriežkou (pri 2,00 USD
stále +9,36 %); sklz: nad mriežkou (pri 0,50 USD stále +9,66 %);
držanie: nad mriežkou (pri 2 % p.a. stále +8,52 %).

Pomenované scenáre (test):

| Scenár | Parametre | Výnos testu | Konečné equity | Sharpe | Obchodov |
|---|---|---|---|---|---|
| ETF | spread 1,00, sklz 0,20, TER 0,40 % p.a. | +9,36 % | 5 781,15 € | 0,32 | 44 |
| CFD | spread 1,00, sklz 0,20, financovanie 2,00 % p.a. | +8,15 % | 5 700,05 € | 0,28 | 44 |
| Kombinovaný | spread 1,00, sklz 0,20, držanie 1 % p.a. | +8,86 % | 5 748,96 € | 0,31 | 44 |

(Kombinovaný je modelový scenár, nie model konkrétneho brokera.)
V žiadnom behu mriežky ani scenárov nebol dosiahnutý drawdown halt.

**Verdikty: 4a SPLNENÉ** (test kladný pri držaní 1 % p.a.
+9,26 % aj pri spreade 1,00 USD +9,76 %), **4b SPLNENÉ** (ETF
+9,36 %), **4c SPLNENÉ** (kombinovaný +8,86 %), **4d SPLNENÉ**
(CFD +8,15 %; varovanie — prešlo).

Náklady na výsledok takmer nemajú vplyv, lebo stratégia je
investovaná len z ~5 % kapitálu a obchoduje zriedka (44 obchodov
za 17 rokov): aj financovanie 2 % p.a. stojí na teste spolu len
219,18 €. Citlivosť na náklady teda nie je slabinou stratégie —
slabinou je malá expozícia a malý počet obchodov (časti 3, 5, 7).

---

## 5. Stabilita výsledkov v rôznych časových obdobiach

> **Povinné upozornenie — toto nie je nový nezávislý test.**
> Testovacie obdobie 2010-02-02 až 2026-12-23 už poznáme. Rozdelenie
> týchto dát na dekády 2010–2019 a 2020–2026 (a kĺzavé okná, ktoré do
> testu zasahujú) je len popis stability na už videných dátach —
> výsledok týchto podskupín nemôže stratégiu „potvrdiť" ani „vyvrátiť"
> ako nezávislý test. Skutočne nový nezávislý test vyžaduje budúce
> dáta po 23. decembri 2026 alebo iný trh.

### Dekády (P&L z denných mark-to-market príspevkov)

| Dekáda | Výnos | Sharpe | Profit factor | Obchodov | Max DD | Príspevok | Podiel z G+ |
|---|---|---|---|---|---|---|---|
| 1970–1979 | +12,79 % | 0,66 | 3,90 | 20 | 3,29 % | +639,49 € | 50,70 % |
| 1980–1989 | −1,31 % | −0,09 | 0,79 | 34 | 6,93 % | −74,03 € | (45,10 % z G−) |
| 1990–1999 | +1,06 % | 0,07 | 1,46 | 32 | 6,12 % | +59,07 € | 4,68 % |
| 2000–2009 | −1,60 % | −0,12 | 0,72 | 28 | 4,75 % | −90,14 € | (54,90 % z G−) |
| 2010–2019 | +4,15 % | 0,31 | 1,98 | 26 | 3,01 % | +229,60 € | 18,20 % |
| 2020–2026 | +5,78 % | 0,38 | 2,83 | 18 | 4,63 % | +333,18 € | 26,41 % |

G+ (súčet kladných príspevkov) = 1 261,35 €; G− = −164,17 €;
čisté P&L = 1 097,18 €; podiely sú stabilné (|čisté| = 87 % z G+).
Vzor: stratégia zarába v silných trendoch zlata (70. roky, 2010–2026)
a stráca v bočných/klesajúcich obdobiach (80. a 90. roky, 2000–2009).

### Kĺzavé 5-ročné okná

53 okien (1970–1974 až 2022–2026): **35 kladných**, 18 záporných;
1 okno s malou vzorkou (1970–1974, 7 obchodov). Najhoršie okno
1982–1986: −3,37 % (Sharpe −0,86, 19 obchodov); najlepšie okno
1977–1981: +9,73 % (Sharpe 0,84, 11 obchodov). Kompletná tabuľka:
`results/phase2_validation_decades.csv`.

### Koncentrácia a kontrafaktuál „bez top 3"

Top 3 obchody testu (podiel z G+ P&L testu, G+ = 979,51 €):

| Vstup → výstup | P&L | Podiel z G+ testu |
|---|---|---|
| 2025-08-26 → 2026-03-26 | +289,43 € | 29,55 % |
| 2019-06-05 → 2019-10-07 | +158,20 € | 16,15 % |
| 2025-01-20 → 2025-07-31 | +155,54 € | 15,88 % |
| **Top 3 spolu** | **+603,17 €** | **61,58 %** |

Top 3 obchody celého obdobia: 1979-05-11 → 1979-11-23 (+294,83 €),
1973-12-17 → 1974-05-10 (+291,29 €), 2025-08-26 → 2026-03-26
(+289,43 €) — spolu 32,72 % z G+ celého obdobia.

Kontrafaktuál ako **nový kontinuálny prepočet** s preskočenými
tromi vstupmi a nanovo dimenzovanými pozíciami (nie odpočítanie P&L):

| Kontrafaktuál | Výnos testu | Konečné equity testu | Sharpe testu | Obchodov testu |
|---|---|---|---|---|
| Bez top 3 testu | **−0,65 %** | 5 498,49 € | −0,03 | 41 |
| Bez top 3 celého obdobia | +4,95 % (test); tréning −1,01 % | — | — | — |

- **5a: NESPLNENÉ.** Dekáda 1970–1979 tvorí **50,70 %** z G+
  (prah 50 % — prekročené o 0,7 p. b.) AJ top 3 obchody testu tvoria
  **61,58 %** z G+ P&L testu (prah 50 %).
- **5b: NESPLNENÉ.** Test bez top 3 obchodov je záporný (−0,65 %).
  Celý testový výsledok stojí na troch obchodoch — a najväčší
  z nich (+289,43 €) je obchod z roku 2025–2026, teda z posledného
  roka testu.
- **5c (varovanie): SPLNENÉ.** 4 zo 6 dekád s dostatočnou vzorkou
  sú kladné (≥ polovica).
- **5d: SPLNENÉ.** Žiadna dekáda nemá malú vzorku (všetky majú
  18–34 obchodov), takže žiadna časť 5 nie je označená ako
  NEDOSTATOČNÉ DÔKAZY z dôvodu malej vzorky.

---

## 6. Citlivostná analýza okolitých parametrov bez ich optimalizácie

Diagnostika stability, nie dôkaz úspechu. Vždy len jeden parameter
zmenený, ostatné pôvodné; riziko 0,25 % sa nemení.

| Variant | Tréning výnos / Sharpe | Test výnos | Test Sharpe | Test PF | Test obchodov |
|---|---|---|---|---|---|
| Pôvodné (20,50), 1,5× ATR | +10,69 % / 0,17 | +10,17 % | 0,34 | 2,35 | 44 |
| SMA(15,40) | +10,27 % / 0,17 | +3,32 % | 0,15 | 1,30 | 57 |
| SMA(25,60) | +22,64 % / 0,32 | +13,53 % | 0,46 | 3,36 | 35 |
| SMA(10,30) | +26,50 % / 0,35 | +14,06 % | 0,51 | 2,14 | 82 |
| SMA(30,60) | +2,54 % / 0,05 | +12,89 % | 0,44 | 3,25 | 34 |
| Stop 1,0× ATR | +11,81 % / 0,15 | +16,47 % | 0,38 | 2,93 | 44 |
| Stop 2,0× ATR | +19,80 % / 0,32 | +11,05 % | 0,46 | 2,94 | 44 |

- **6a: SPLNENÉ (žiadny útes).** Žiadny sused neotočí znamienko
  testového výnosu (všetky sú kladné) a Sharpe žiadneho suseda
  neklesne pod 0,04 (najnižší je 0,15 pri SMA(15,40)).
- **6b (varovanie): SPLNENÉ.** 6 zo 6 okolitých variantov je na
  teste kladných (≥ 4 zo 6).
- Pozorovanie, ktoré sa výslovne uvádza: **pôvodný bod nie je
  lokálne optimum** — viacerí susedia sú na teste aj na tréningu
  lepší (SMA(10,30): test +14,06 %, Sharpe 0,51; stop 1,0× ATR:
  test +16,47 %). To je tiež informácia: výsledok nie je izolovaný
  bod, ale parametre zostávajú zmrazené na (20, 50) a 1,5× ATR —
  žiadny variant sa nestáva novým nastavením. Vzorec
  tréning/test je naprieč variantmi nestabilný (napr. SMA(30,60):
  tréning len +2,54 %, test +12,89 %; SMA(10,30): tréning +26,50 %,
  test +14,06 %) — čo je samo o sebe varovaním pred
  preceňovaním jedného bodu v priestore parametrov.

Kompletná tabuľka: `results/phase2_validation_param_sensitivity.csv`.

---

## 7. Bootstrap/Monte Carlo a štatistická neistota

H0: stratégia nemá výhodu (anualizovaný Sharpe ≤ 0). Minimálny
ekonomicky významný efekt (predregistrovaný): anualizovaný Sharpe
≥ 0,3. Hladina významnosti α = 0,05 (jednostranný test).
Seed 20261223 pre všetky RNG.

### 7a. Bootstrap obchodov (10 000 opakovaní, s náhradou)

r_i = P&L_i / equity pri vstupe; celok Π(1+r_i) − 1. Sekundárne
R-multiples (R_i = P&L_i / plánované riziko 0,25 % equity pri vstupe).

| | Test (44 obchodov) | Celé obdobie (158 obchodov) |
|---|---|---|
| 95 % CI celkového výnosu | **[−1,87 %; +27,34 %]** | [−1,72 %; +57,17 %] |
| 95 % CI celkového R | [−7,3; +98,6] | [−5,3; +186,1] |

- **7a: NEDOSTATOČNÉ DÔKAZY.** Dolná hranica CI testového výnosu
  (−1,87 %) nie je > 0, takže kritérium „CI neobsahuje 0" nie je
  splnené; navyše sa uplatnil spúšťač (b) pravidla o nedostatočných
  dôkazoch: šírka CI (29,22 p. b.) je väčšia než dvojnásobok
  bodového odhadu (2 × 10,17 % = 20,34 p. b.) a zároveň CI obsahuje
  aj výrazne kladné, aj výrazne záporné hodnoty. Spúšťač (a)
  (menej než 30 obchodov) sa neuplatnil — test má 44 obchodov.

### 7b. Blokový bootstrap denných výnosov (10 000 opakovaní)

Moving block, cyklické zavinutie; Sharpe rovnakou metodikou
(√252, rf = 0, ddof = 1).

| Blok | 95 % CI Sharpe testu | 95 % CI Sharpe celého obdobia |
|---|---|---|
| 20 dní (primárny) | **[−0,12; +0,82]** | [−0,03; +0,48] |
| 10 dní (robustnosť) | [−0,12; +0,82] | [−0,03; +0,48] |
| 40 dní (robustnosť) | [−0,13; +0,80] | [−0,03; +0,48] |

- **7b: NEDOSTATOČNÉ DÔKAZY.** Dolná hranica CI Sharpe testu
  (−0,12) nie je > 0; uplatnil sa spúšťač (c): kontrola nedosiahla
  významnosť (CI obsahuje 0) A ZÁROVEŇ je štatistická sila na
  detekciu minimálneho efektu 0,3 pod 0,8 (sila = 0,35, pozri
  7e nižšie).

### 7c. Permutačný nulový model — NEPODMIENENÝ test (presne 10 000 pokusov, 0 zahodených)

OPRAVA VOČI V1 REPORU (nezávislá kontrola implementácie validácie): pôvodný permutačný test bol PODMIENENÝ — losoval, až kým nebolo 10 000 PLATNÝCH behov (≥ 40 zo 44 testových obchodov), a zahodil 13 665 z 23 665 pokusov (57,7 %). Behy, ktoré haltujú už v tréningu (55,4 % pokusov), nemajú žiadne testové obchody a boli vyhodené — p-hodnota p = 0,1478 bola preto počítaná len z behov, ktoré prežili tréning bez haltu. Nový test je NEPODMIENENÝ: presne 10 000 pokusov, 0 zahodených. Vzorkovanie (náhodné vstupné dni bez náhrady, cieľ 158 obchodov), výstupy (stop 1,5× ATR alebo SMA exit signál), náklady, sizing aj limity (halt 8 % do konca, pauza po dni so stratou ≤ −1 %) sú rovnaké ako v pôvodnom teste; zmenilo sa LEN pravidlo platnosti. Nový seed 20261224 (iný než pôvodný 20261223).

PRE-REGISTROVANÉ DEFINÍCIE (pred prvým behom):
- Halt pred testom (deň haltu < 2010-02-02): testový účet zostáva v hotovosti — testový výnos 0 %, testový Sharpe 0.
- Halt počas testu (deň haltu ≥ 2010-02-02): výsledok sa započíta do likvidácie (pozícia sa uzavrie na close dňa haltu, equity sa zmrazí na likvidačnej hodnote) a následne hotovosť (žiadne ďalšie obchody).
- Nulový počet testových obchodov: testový Sharpe = 0 a testový výnos = 0 % (plochá hotovostná equity, nulový priemerný výnos). Engine tieto hodnoty vracia sám (overené unit testami); definícia sa uplatňuje explicitne.

| | Hodnota |
|---|---|
| Pokusy / zahodené | 10 000 / 0 |
| Zastavené v tréningu (halt pred testom) | 5224 (52,2 %) |
| Zastavené v teste (halt počas testu) | 309 (3,1 %) |
| Dokončené bez haltu | 4467 (44,7 %) |
| S nulovým počtom testových obchodov | 5224 (52,2 %) |
| S < 40 testovými obchodmi | 5776 (57,8 %) |
| S ≥ 40 testovými obchodmi | 4224 (42,2 %) |
| p (Sharpe testu ≥ 0,34), p = (k+1)/(B+1), k = 738 | **0,0739** |
| p (výnos testu ≥ +10,17 %), k = 632 | 0,0633 |
| Nulový model — medián Sharpe testu | +0,00 |
| Nulový model — p95 Sharpe testu | +0,37 |
| Nulový model — medián výnosu testu | 0,00 % |
| Nulový model — testové obchody: medián / min / max | 0 / 0 / 67 |

- **7c: NEDOSTATOČNÉ DÔKAZY.** Nepodmienené p = 0,0739 ≥ 0,05 — kontrola nedosiahla významnosť A ZÁROVEŇ je štatistická sila 0,35 pod 0,8 (spúšťač (c)). Pôvodný spúšťač z v1 (57,7 % behov pod 90 % cieľa) patril k podmienenému dizajnu; v nepodmienenom teste sa neuplatňuje, lebo sa nič nevyhadzuje — verdikt vyplýva zo spúšťača (c), nie zo shortfallu.
- Pôvodný PODMIENENÝ výsledok ako diagnostika: p = 0,1478 (k = 1 477/10 000 platných behov; 23 665 pokusov, 13 665 zahodených, 57,7 %) — PODMIENENÝ prežitím tréningu bez haltu a ≥ 40 testovými obchodmi; nesmie sa zamieňať s novým nepodmieneným výsledkom.
- Prečo je nulový model taký „kladný": náhodné vstupy v býčom trhu zlata 2010–2026 (B&H Sharpe 0,60) zarábajú samy o sebe. V nepodmienenom teste je medián Sharpe +0,00 (väčšina behov haltuje v tréningu a má Sharpe 0); pozorovaný Sharpe stratégie 0,34 je na ~92,6 % nepodmieneného nulového rozdelenia.

### 7d. Deflated Sharpe Ratio (DSR)

Denný Sharpe 0,34/√252 ≈ **0,0215** (presne 0,02147 z denných
výnosov testu), T = 4 362, GMM/delta HAC rozptyl (Newey-West,
Bartlettovo jadro, lag 20), N = 4.

| | Hodnota |
|---|---|
| SE_daily (HAC) / SE_daily (IID) | 0,01488 / 0,01549 |
| Šikmosť γ₃ / špicatosť γ₄ denných výnosov | −1,91 / 50,46 |
| SR0 (N = 4) | 0,01566 (denný) |
| **DSR (N = 4, primárny)** | **0,6518** |
| DSR (N = 7, robustnosť) | 0,5222 |
| DSR (IID špeciálny prípad, N = 4) | 0,6307 |

- **7d: NESPLNENÉ.** DSR 0,6518 < 0,95 (prah). Hodnota je blízko
  ilustračného DSR ≈ 0,64 z plánu (IID, normálne výnosy) — rozdiel
  je v HAC korekcii a v reálnych, extrémne ne-normálnych výnosoch
  (γ₄ = 50,46: denné výnosy stratégie sú väčšinou drobné a občas
  s veľkým skokom — typické pre stratégiu s 25 % win rate a
  dlhými držaniami). Spúšťač sily (c) sa na 7d neuplatňuje:
  verdict určuje výlučne prah DSR.

### 7e. Bonferroni a štatistická sila

- Bonferroni: p_adj = min(1; 4 × p) = min(1; 4 × 0,0739) =
  **0,2956** (robustnosť N = 7: 0,5172). **7e: NESPLNENE** (prah p_adj < 0,05).
  (p_adj je počítané z NOVEJ nepodmienenej p-hodnoty z 7c.)
- Štatistická sila: SE_annual = SE_daily × √252 = 0,01488 × 15,8745
  = **0,2363**; sila na detekciu efektu 0,3 pri α = 0,05 je
  Φ(0,3/0,2363 − 1,645) = **0,3537** — zhoduje sa s ilustračným
  výpočtom v pláne (0,35; SE_annual ≈ 0,24). Test je ex ante
  slabo vybavený na detekciu efektu 0,3 (sila pod 0,8).
  44 obchodov znamená široké intervaly: 95 % CI výnosu testu je
  [−1,87 %; +27,34 %], teda ±cca 15 p. b. okolo bodového odhadu.

### 7f. Pravidlo o nedostatočných dôkazoch

- **7f: NEDOSTATOCNE DOKAZY.** Kontroly 7a, 7b, 7c sú označené
  ako NEDOSTATOČNÉ DÔKAZY (pozri vyššie); celá časť 7 sa preto
  považuje za nesplnenú. Spúšťač (c) bol aplikovaný len na 7b
  a 7c (Sharpe); pre 7d rozhodol výlučne prah DSR; pre 7a len
  spúšťače (a) a (b).

---

## 8. Rozhodovacia tabuľka

Jednotky: % = relatívna hodnota alebo podiel; p. b. = rozdiel dvoch
percentuálnych hodnôt; Sharpe = čisté číslo; p-hodnota / DSR =
čisté číslo 0–1. NEDOSTATOČNÉ DÔKAZY sa počíta ako NESPLNENÉ
(blokujúce).

| # | Kritérium | Typ | Prah | Výsledok |
|---|---|---|---|---|
| 1a | Kontrola kódu: blokujúce nálezy | blokujúce | 0 | **SPLNENÉ** (0) |
| 1b | Nezávislé prepočítanie: equity do 0,01 €, Sharpe do 0,01, PF do 0,01, win rate do 0,1 pb, max DD do 0,01 pb, počet obchodov presne | blokujúce | zhoda v tolerancii | **SPLNENÉ** (všetky rozdiely 0,00) |
| 1c | Kontinuálny prepočet bez resetu: testový výnos kladný; rozdiel konečného equity testu < 1 %; počet obchodov testu rovnaký; drawdown halt 8 % v kontinuálnom behu NEDOSIAHNUTÝ | blokujúce | viď prah | **SPLNENÉ** (rozdiel 0,00 %; halt nedosiahnutý) |
| 2a | Audit dát — úrovne: medián pomeru Stooq/LBMA do 0,5 % od 1,0; IQR do ±1 %; trend nesignifikantný; EUR/USD medián do 0,2 % | blokujúce | viď prah | **NEDOSTATOČNÉ DÔKAZY** (LBMA chýba; EUR/USD časť: medián 1,000139, IQR 0,43 %, trend nesignifikantný) |
| 2b | Audit dát — výnosy: korelácia XAU ≥ 0,98; priemerná \|odchýlka\| < 0,3 pb; EUR/USD ≥ 0,995 a < 0,05 pb | blokujúce | viď prah | **NEDOSTATOČNÉ DÔKAZY** (LBMA chýba; EUR/USD časť: korelácia 0,45, priemerná \|odchýlka\| 0,45 pb — fixing vs close) |
| 2c | Audit dát — veľké odchýlky: 0 nevysvetlených dní s \|rozdielom výnosov\| > 2 pb | blokujúce | 0 | **NEDOSTATOČNÉ DÔKAZY** (LBMA chýba; EUR/USD časť: 58 dní, všetky vysvetlené, 0 nevysvetlených ako chyba dát) |
| 2d | Audit dát — pokrytie: žiadna nevysvetlená medzera > 6 dní od 1970; cutoff 1970 potvrdený | blokujúce | 0 | **SPLNENÉ** |
| 3a | B&H: Sharpe stratégie > Sharpe B&H AJ max DD stratégie < max DD B&H (na teste) | blokujúce | obe naraz | **NESPLNENÉ** (Sharpe 0,34 < 0,60; max DD 4,63 % < 37,04 %) |
| 3b | B&H — denný benchmark: Sharpe stratégie > Sharpe denného benchmarku AJ max DD stratégie < max DD benchmarku (na teste) | blokujúce | obe naraz | **NESPLNENÉ** (Sharpe 0,34 < 0,60; max DD 4,63 % > 2,01 %) |
| 3c | B&H na celom období (obe podmienky ako v 3a) | varovanie | obe naraz | **NESPLNENÉ** (Sharpe 0,23 < 0,49) |
| 4a | Citlivosť nákladov: test kladný pri nákladoch držania 1 % p.a. AJ pri spreade 1,00 USD | blokujúce | obe naraz | **SPLNENÉ** (+9,26 %; +9,76 %) |
| 4b | ETF scenár: test kladný | blokujúce | > 0 | **SPLNENÉ** (+9,36 %) |
| 4c | Kombinovaný stresový scenár: test kladný | blokujúce | > 0 | **SPLNENÉ** (+8,86 %) |
| 4d | CFD scenár: test kladný | varovanie | > 0 | **SPLNENÉ** (+8,15 %) |
| 5a | Stabilita: žiadna dekáda > 50 % z G+; top 3 obchody testu ≤ 50 % z G+ P&L testu | blokujúce | viď prah | **NESPLNENÉ** (dekáda 50,70 %; top 3 testu 61,58 %) |
| 5b | Stabilita: test bez top 3 obchodov z nového kontinuálneho prepočtu zostáva kladný | blokujúce | > 0 | **NESPLNENÉ** (−0,65 %) |
| 5c | Stabilita: aspoň polovica dekád s dostatočnou vzorkou je kladná | varovanie | ≥ polovica | **SPLNENÉ** (4 zo 6) |
| 5d | Stabilita: žiadna časť 5 nie je označená ako NEDOSTATOČNÉ DÔKAZY z dôvodu malej vzorky | blokujúce | 0 takých | **SPLNENÉ** (0 dekád s malou vzorkou) |
| 6a | Citlivosť parametrov: žiadny útes (žiadny sused neotočí znamienko výnosu testu; Sharpe žiadneho suseda neklesne pod 0,04) | blokujúce | viď prah | **SPLNENÉ** (všetci susedia kladní; min. Sharpe 0,15) |
| 6b | Citlivosť parametrov: aspoň 2/3 okolitých variantov kladné na teste | varovanie | ≥ 4 zo 6 | **SPLNENÉ** (6 zo 6) |
| 7a | Bootstrap obchodov: 95 % CI testového výnosu neobsahuje 0 | blokujúce | dolná hranica > 0 | **NEDOSTATOČNÉ DÔKAZY** (CI [−1,87 %; +27,34 %]; spúšťač (b)) |
| 7b | Blokový bootstrap: dolná hranica 95 % CI Sharpe testu > 0 | blokujúce | > 0 | **NEDOSTATOČNÉ DÔKAZY** (CI [−0,12; +0,82]; spúšťač (c)) |
| 7c | Permutačný nulový model (NEPODMIENENÝ): p < 0,05 (Sharpe testu), p = (k+1)/(B+1), B = 10 000 pokusov, 0 zahodených | blokujúce | p < 0,05 | **NEDOSTATOCNE DOKAZY** (p = 0,0739) |
| 7d | DSR (primárny, denný Sharpe ≈ 0,0214, T = 4 362, HAC lag 20, N = 4) ≥ 0,95 | blokujúce | ≥ 0,95 | **NESPLNENÉ** (DSR 0,65) |
| 7e | Bonferroni upravená p-hodnota p_adj < 0,05 (N = 4) | blokujúce | p_adj < 0,05 | **NESPLNENE** (p_adj 0,30) |
| 7f | Žiadna štatistická kontrola v časti 7 nie je označená ako NEDOSTATOČNÉ DÔKAZY | blokujúce | 0 takých | **NEDOSTATOCNE DOKAZY** (7a, 7b, 7c) |
| 8a | Papierové sledovanie: návrh je súčasťou záveru; vyhodnotenie až po 6–12 mesiacoch na budúcich dátach | budúci krok | N/A teraz | N/A — budúci krok (nespúšťa sa, stratégia bola odmietnutá) |
| 8b | Pravidlo o nedostatočných dôkazoch: žiadna kontrola nebola označená ako úspešná pri nedostatočných dôkazoch | blokujúce | 0 takých | **SPLNENÉ** |

Zhrnutie: blokujúce kritériá — splnených 10 (1a, 1b, 1c, 2d, 4a, 4b, 4c, 5d, 6a, 8b), nesplnených alebo s nedostatočnými dôkazmi 13 (2a, 2b, 2c, 3a, 3b, 5a, 5b, 7a, 7b, 7c, 7d, 7e, 7f). Varovania — splnené 3 zo 4 (4d, 5c, 6b), nesplnené 1 (3c).

---

## ODCHÝLKY OD PLÁNU

1. **LBMA referencia nie je dostupná.** Plán počíta s porovnaním
   Stooq zlata s LBMA (kritériá 2a/2b/2c, zlatá časť). FRED séria
   bola zrušená v januári 2022, LBMA dáta sú len v Members' Portal
   s licenciou IBA a World Gold Council ich odstránil 18. marca 2025.
   Auditný modul bol implementovaný kompletne vrátane testov, ale
   porovnanie sa nedá vykonať. Zlatá časť 2a/2b/2c je označená ako
   NEDOSTATOČNÉ DÔKAZY (blokujúce). EUR/USD časť bola vypočítaná
   normálne a je uvedená zvlášť ako informácia.
2. **Kontrola kódu (časť 1) robí implementujúci agent, nie ChatGPT
   cez Radka.** Plán určuje ako kontrolóra ChatGPT cez Radka; túto
   implementáciu a kontrolu robí implementujúci agent. Vonkajšia
   nezávislá kontrola výsledkov je naplánovaná až po odovzdaní.
3. **Permutačný model — interpretácia vzorkovaného dňa.** Plán
   explicitne neurčuje, čo je vzorkovaný deň. Použitá interpretácia:
   vzorkovaný deň = VSTUPNÝ deň (vstup na jeho open), signálny deň
   = predchádzajúci deň (ATR, FX a sizing z predchádzajúceho dňa —
   zrkadlí časovanie pôvodného enginu). Oprávnené vstupné dni: od
   dňa po prvej platnej SMA(50) (1970-03-16) do posledného riadka
   (14 490 dní). Cieľový počet 158 obchodov celkom; platnosť podľa
   testových obchodov (≥ 40 zo 44).
4. **Denný benchmark — jednotky pri `/cena_t`.** Plán píše
   obchodované množstvo = |…| / cena_t; implementované ako delenie
   EUR cenou za uncu (close_t / eurusd_t), inak jednotky
   nevychádzajú (EUR / (USD/oz) nie sú unce). Bez tejto opravy bol
   záverečný predaj o 6,6 % nesprávny; po oprave test w = 1 ≡ B&H
   prechádza (rozdiel ~0,02 % na teste, ~0,8 % na celom období —
   B&H oceňuje pozíciu likvidačnou hodnotou, benchmark kompaunduje
   trhové výnosy; fixný USD nákladový klin sa s rastom ceny
   relatívne zmenšuje).
5. **Bod zvratu (časť 4) sa uvádza ako interval z fixnej mriežky,**
   bez bisekcie — plán zakazuje pridávať body po zhliadnutí
   výsledkov. V tomto prípade je bod zvratu vo všetkých dimenziách
   nad mriežkou.
6. **Prah 2b pre EUR/USD nie je dosiahnuteľný porovnaním fixingu
   s close.** Plán predpokladá, že ECB referenčný kurz a Stooq close
   sú „rovnaký typ ceny". V skutočnosti je ECB kurz fixing o 14:10
   CET a Stooq close kurz na konci dňa; denné výnosy preto korelujú
   len 0,45 a priemerná |odchýlka| je 0,45 p. b. — nie pre chybu dát
   (pomer je stacionárny intradenný gap, žiadny posun dátumov),
   ale pre rozdielny čas merania. Kritérium, ako je napísané, by
   nespĺňali žiadne správne dáta. Riadok 2b je aj tak označený ako
   NEDOSTATOČNÉ DÔKAZY pre chýbajúcu zlatú časť.
7. **Chyba nájdená počas implementácie (opravená, výsledky
   prepočítané).** Vo validačnom module `validation/common.py`
   funkcia `cagr_from_equity` vracala CAGR ako zlomok (0,0058)
   namiesto percent (0,58 %), ako ho vracia pôvodný `metrics.py`.
   Chyba bola nájdená pri porovnaní 1b (rozdiel CAGR −0,57 p. b.),
   opravená (×100) a celý validačný beh bol spustený znova:
   po oprave je rozdiel CAGR v 1b 0,00 a všetky ostatné výsledky
   sú identické (nulový model: p = 0,14778522147785222 v oboch
   behoch; DSR 0,6518190634719406; sila 0,35374569802863987).
   Na verdikty chyba nemala vplyv (CAGR sa v žiadnom kritériu
   nepoužíva).

8. **Oprava permutačného modelu (v2 reportu).** Nezávislá kontrola implementácie validácie odhalila, že pôvodný permutačný test bol PODMIENENÝ: losoval do 10 000 platných behov (≥ 40 zo 44 testových obchodov) a zahodil 13 665 z 23 665 pokusov (57,7 %). Plán v2.1.3 tento dizajn predpisoval (pravidlá platnosti v časti 7, bod (c)); nezávislá kontrola ho označila za zásadný problém, lebo p-hodnota bola počítaná len z behov, ktoré prežili tréning bez haltu. Oprava: nový NEPODMIENENÝ test (presne 10 000 pokusov, 0 zahodených, nový seed 20261224) s pre-registrovanými definíciami (halt pred testom = hotovosť, halt počas testu = likvidácia + hotovosť, Sharpe pri 0 obchodoch = 0). Podstata kritéria 7c (p < 0,05) sa nemení; mení sa len nulový model. Pôvodné podmienené p = 0,1478 zostáva v reporte ako označená diagnostika.

## Papierové sledovanie — budúci krok po schválení

Pripravené podľa plánu, ale **NESPÚŠŤA SA**:

- **Zmrazené parametre:** SMA(20)/SMA(50), stop 1,5× ATR(14),
  riziko 0,25 %, náklady a limity presne ako vo fáze 2 — žiadna
  zmena stratégie počas sledovania.
- **Predregistrácia:** každý signál a každý obchod by sa zaznamenal
  vopred (dátum signálu, vstupná cena, veľkosť, stop) hneď, ako
  vznikne — nie spätne po zhliadnutí výsledku.
- **Trvanie:** minimálne 6–12 mesiacov od schválenia (cieľ 12,
  minimum 6 mesiacov), na budúcich dátach po 23. decembri 2026.
- **Priebežné vyhodnotenie:** mesačný záznam (signály, obchody,
  equity), bez zásahov do pravidiel; vyhodnotenie po 6 mesiacoch
  len informatívne (malá vzorka).
- **Záverečné vyhodnotenie po 12 mesiacoch** (alebo po 6 mesiacoch,
  ak je výsledok už rozhodujúci: spustený drawdown halt alebo
  kumulatívny výnos pod −8 %): (a) kumulatívny výnos sledovania ≥ 0,
  (b) žiadny spustený drawdown halt, (c) signály vykonané presne
  podľa zmrazených pravidiel.
- **Dôvod nespustenia:** stratégia bola touto validáciou
  **ODMIETNUTÁ** (rozhodovacia tabuľka vyššie), takže papierové
  sledovanie ako ďalší krok nenasleduje; navyše sa čaká na
  nezávislú kontrolu týchto výsledkov. Po sledovaní by pri splnení
  kritérií nasledovalo až ďalšie rozhodnutie (predĺžené sledovanie
  alebo nové rozhodnutie; NIE automaticky živé obchodovanie).

## Záver

**Stratégia je ODMIETNUTÁ, lebo zlyhala v blokujúcich kritériách
2a/2b/2c (LBMA referencia nie je dostupná — nedostatočné dôkazy),
3a/3b (Sharpe testu 0,34 je pod B&H 0,60 aj pod denným benchmarkom
0,60), 5a/5b (test stojí na troch obchodoch a jedna dekáda tvorí
50,7 % z G+) a 7a/7b/7c/7d/7e/7f (štatistické dôkazy nestačia:
DSR 0,65 < 0,95; nepodmienené p = 0,074; sila 0,35).**

Čo validácia potvrdila a čo nie: kód fázy 2 robí presne to, čo tvrdí
report (1a, 1b, 1c prešli s nulovými rozdielmi) a stratégia je
necitlivá na náklady (časť 4 prešla celá) aj na malé zmeny
parametrov (časť 6 prešla celá). To ale nestačí: testový výsledok
+10,17 % stojí na troch obchodoch (bez nich −0,65 %), na jedinej
dekáde (70. roky, 50,7 % z G+) a na Sharpe 0,34, ktorý je pod
Buy & Hold aj pod denným benchmarkom s rovnakou expozíciou (0,60)
a ktorý je štatisticky nerozlíšiteľný od náhody (nepodmienené p = 0,0739;
DSR 0,65; sila 0,35; 95 % CI výnosu [−1,87 %; +27,34 %]).
Dátová časť sa nedala uzavrieť, lebo voľná LBMA referencia
neexistuje.

## POTVRDENIE

- Neobchodovalo sa naživo; nepoužil sa žiadny broker ani reálne
  peniaze; nepoužili sa žiadne API kľúče.
- Obchodná stratégia ani jej parametre sa nemenili.
- `main.py` nebol menený (git blob sha1
  `f4582b03bf5b2f51fd65412be532166fc5c4c889` — overené pred
  začiatkom aj na konci).
- Žiadny existujúci súbor fázy 2 ani fázy 3 nebol menený (overené
  porovnaním s baseline md5 z `/tmp/baseline_md5.txt`).
- Papierové obchodovanie nebolo spustené.

## Artefakty

- `results/phase2_validation_report.md` — tento report.
- `results/phase2_validation_results.json` — všetky kľúčové čísla
  (strojovo čitateľné).
- `results/phase2_validation_ledger.csv` — denný equity/position
  ledger (14 540 riadkov).
- `results/phase2_validation_cost_grid.csv` — mriežka nákladov
  (48 behov).
- `results/phase2_validation_decades.csv` — dekády a kĺzavé 5-ročné
  okná.
- `results/phase2_validation_param_sensitivity.csv` — pôvodný
  beh + 6 okolitých variantov.
- `results/phase2_validation_fx_big_days.csv` — 58 dní EUR/USD
  s |rozdielom výnosov| > 2 p. b.
- Nový kód: `validation/` (balík), `run_validation.py` (spúšťač),
  `tests/test_validation_engine.py`, `tests/test_validation_audit.py`,
  `tests/test_validation_stats.py`.
- Oprava permutačného modelu (v2 reportu): `validation/permutation_unconditional.py`, `run_permutation_fix.py`, `tests/test_validation_permutation_fix.py`, `results/phase2_validation_permutation_fix.json`, `results/phase2_validation_report_v2.md` (tento report).
