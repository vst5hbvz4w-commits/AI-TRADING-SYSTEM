# Validačný plán — stratégia XAU/USD z fázy 2

**Stav:** PLÁN (nie implementácia). Vypracované 23. decembra 2026 na Radkov príkaz.
Implementácia validácie začne až po Radkovom schválení tohto plánu.

**Predmet:** long-only SMA(20)/SMA(50) crossover na spotovom zlate XAU/USD,
uzavretá fáza 2, commit `e5ce03fa`. Detail: `results/phase2_report.md`,
konfigurácia: `config_phase2.json`.

**Žiadne živé obchodovanie, žiadny broker, žiadne API kľúče.**
Tento dokument nič nemení na stratégii, parametroch ani výsledkoch.

## Úvod — cieľ, rozsah, čo validácia NIE je

**Cieľ:** nezávisle overiť, či je testovací výsledok stratégie
(+10,17 %, Sharpe 0,34, 44 obchodov) dôveryhodný, alebo či je
náhoda, chyba vo výpočte, chyba v dátach alebo preučenie.
Validácia stratégiu NEMENÍ — ak zlyhá, stratégia sa odmietne,
nie sa doladí.

**Rozsah:** 8 častí v pevnom poradí (1 → 8). Každá časť má
predregistrované kritériá úspechu stanovené v tomto pláne
PRED prvým behom. Kritériá sa po zhliadnutí výsledkov nemenia.
Rozhodnutie (časť 8) sa robí raz, na základe týchto kritérií.

**Čo validácia NIE je:**
- Nie je to ladenie parametrov ani hľadanie lepšej stratégie.
- Nie je to súhlas s reálnym obchodovaním ani s nasadením peňazí.
- Nie je to nový backtest s inými parametrami.
- Nie je to živé obchodovanie ani pripojenie brokera.

> **POVINNÉ UPOZORNENIE — testovacie obdobie už poznáme.**
> Testovacie obdobie je **2010-02-02 až 2026-12-23** (hranica
> train/test je prvý testovací deň **2010-02-02**; tréning je
> 1970-01-05 až 2010-02-01). Toto obdobie už poznáme — stratégia
> na ňom bola vyhodnotená a výsledok (+10,17 %) je známy.
> **Ďalšie rozdelenie TÝCHTO dát (dekády, kĺzavé okná, podskupiny
> obchodov) NIE JE nový nezávislý test** — je to len popis
> stability na už videných dátach. Skutočne nový nezávislý test
> vyžaduje budúce dáta po 23. decembri 2026 (papierové sledovanie
> s živými dátami) alebo iný trh. Toto upozornenie platí pre
> celý plán, najmä pre časti 5 a 6.

**Poznámka k číslam:** v zadaní tohto plánu sa objavili dve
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

---

## 1. Nezávislá kontrola zdrojového kódu a výpočtov

**CIEĽ:** druhý nezávislý kontrolór (ChatGPT cez Radka, rovnako ako
doteraz) prečíta kód pri commite `e5ce03fa` a potvrdí, že logika
a výpočty robia to, čo tvrdí report — alebo nájde chyby skôr,
než sa na výsledkoch čokoľvek stavia.

**VSTUPY:**
- Kód pri commite `e5ce03fa`: `strategy.py`, `backtest.py`,
  `indicators.py`, `data_loader.py`, `metrics.py`, `report.py`,
  `run_phase2.py`, `config_phase2.json`.
- `results/phase2_report.md` (tvrdenia, ktoré sa majú overiť).
- Zoznam obchodov z behu (vstup, výstup, veľkosť, P&L v EUR aj USD,
  dôvod výstupu) — ako vstup pre nezávislé prepočítanie.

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
     forward-fillu na kalendárne dni.
   - CAGR: z kalendárnych rokov a skutočného počtu pozorovaní.
   - Cezhraničný obchod: P&L rozdelené podľa hranice 2010-02-02;
     test nesie len časť po hranici; pre + po = celé v EUR aj USD.
   - Limity: max drawdown 8 % zastaví obchodovanie do konca úseku;
     denný limit 1 % dá pauzu nových vstupov na ďalší deň; oba sa
     vyhodnocujú v každom úseku zvlášť (peak, halt aj pauza sa na
     hranici resetujú).
3. Kontrolór nezávisle prepočíta zo zoznamu obchodov (BEZ použitia
   pôvodného kódu, vlastným výpočtom — napr. v tabuľke alebo
   v samostatnom skripte, ktorý nepoužíva `backtest.py` ani
   `metrics.py`): konečné equity tréningu a testu, celkový výnos,
   CAGR, Sharpe, profit factor, win rate, max drawdown, počet
   obchodov a priemernú dĺžku držania.

**VÝSTUPY:**
- Písomná kontrola s nálezmi, každý klasifikovaný ako
  **blokujúci** (mení výsledok alebo metodiku) / **neblokujúci**
  (chyba v texte, nejasnosť, drobnosť bez vplyvu na čísla) /
  **poznámka** (odporúčanie do budúcnosti).
- Tabuľka nezávislého prepočítania: metrika | hodnota z reportu |
  hodnota z nezávislého prepočtu | rozdiel.

**KRITÉRIÁ ÚSPECHU (blokujúce):**
- **0 blokujúcich nálezov.**
- Nezávislé prepočítanie sa zhoduje s reportom v rámci tolerancie:
  konečné equity do **0,01 €**, Sharpe do **0,01**, profit factor
  do **0,01**, win rate do **0,1 percentuálneho bodu**, max drawdown
  do **0,01 percentuálneho bodu**, počet obchodov presne.
- Každý neblokujúci nález je zdokumentovaný; ak mení text reportu,
  oprava sa urobí ako samostatný commit s poznámkou (bez zmeny
  parametrov a výsledkov).

---

## 2. Audit historických dát a porovnanie s druhým zdrojom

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
   EUR/USD): spojiť podľa dátumu a porovnať denné ceny.
3. Vypočítať: koreláciu denných cien; koreláciu denných log
   výnosov; maximálnu percentuálnu odchýlku close; podiel dní
   s odchýlkou nad 0,5 % a nad 1 %; systematickú odchýlku
   (priemer odchýlok — očakáva sa malá nenulová hodnota kvôli
   rozdielu fixing vs close).
4. Skontrolovať pokrytie: zoznam dní, ktoré má Stooq a druhý
   zdroj nemá (a naopak); medzery v Stooq sérii od 1970 dlhšie
   než 6 dní; chýbajúce dni okolo známych udalostí (napr.
   zatvorenie trhov).
5. Overiť zdôvodnenie cutoffu 1970: potvrdiť z dát, že pred
   1970 sú dáta kvartálne/mesačné/neúplné (audit frekvencie
   z reportu prepočítať z raw súboru) a že od 1970 nie je
   medzera dlhšia než 6 dní.
6. Každý nesúlad (deň s odchýlkou nad 1 %, chýbajúci deň,
   medzera) jednotlivo zdokumentovať s vysvetlením alebo
   označením „nevysvetlené".

**VÝSTUPY:**
- Tabuľka porovnania: zdroj | obdobie | počet prekrývajúcich sa
  dní | korelácia cien | korelácia výnosov | max. odchýlka |
  podiel dní nad 0,5 % | podiel dní nad 1 % | systematická
  odchýlka.
- Zoznam všetkých nesúladov s vysvetlením.
- Potvrdenie alebo vyvrátenie cutoffu 1970 s číslami.

**KRITÉRIÁ ÚSPECHU (blokujúce):**
- Aspoň **99 %** prekrývajúcich sa close XAU/USD je do **0,5 %**
  od druhého zdroja (po započítaní rozdielu fixing vs close);
  pre EUR/USD (ECB, od 1999) aspoň **99,5 %** do **0,2 %**.
- **Žiadna nevysvetlená medzera dlhšia než 6 dní** v XAU/USD
  od 1970; každá medzera nad 3 dni je vysvetlená (víkend/sviatok).
- **0 nevysvetlených nesúladov** nad 1 % odchýlky.
- Cutoff 1970 potvrdený z dát (pred 1970 nie je súvislá denná
  séria; od 1970 je).

---

## 3. Porovnanie s Buy & Hold zlata a držaním EUR hotovosti

**CIEĽ:** zistiť, či stratégia vôbec pridáva hodnotu oproti
pasívnemu držaniu — ak nie, nemá zmysel ju ďalej skúmať.

**VSTUPY:**
- Výsledky stratégie z `results/phase2_report.md` (tréning/test).
- Ceny XAU/USD a EUR/USD z `data/xauusd_daily.csv` a
  `data/eurusd_daily.csv`.
- Náklady stratégie (spread 0,35 USD, sklz 0,10 USD na stranu).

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
   výnos 0 %, equity konštantná, Sharpe nedefinovaný (0),
   max drawdown 0 %. Sekundárny variant (len informatívne):
   hotovosť úročená sadzbou ECB deposit facility (denné sadzby
   z `data/ecb_rate.csv`, ktoré pokrývajú len 1999–2026 — pre
   obdobie pred 1999 sa sekundárny variant nepočíta a táto
   medzera sa v reporte výslovne uvedie).
3. Pre stratégiu aj pre oba benchmarky vypočítať na tréningu,
   teste a celom období: celkový výnos, CAGR, Sharpe (√252,
   rf = 0, rovnaká metodika ako v reporte), max drawdown,
   počet obchodov (stratégia) / 1 nákup (B&H).
4. Porovnať: stratégia vs B&H zlata na teste (aj na celom
   období) v Sharpe aj v max drawdowne.

**VÝSTUPY:**
- Tabuľka: obdobie | stratégia (výnos, CAGR, Sharpe, max DD) |
  B&H zlato (výnos, CAGR, Sharpe, max DD) | EUR hotovosť
  (výnos, CAGR, Sharpe, max DD) | rozdiel Sharpe (stratégia
  − B&H) | rozdiel max DD (stratégia − B&H).
- Graf equity kriviek (stratégia vs B&H vs hotovosť) na teste
  a na celom období — ako obrázok alebo ako tabuľka ročných
  hodnôt, ak sa graf negeneruje.

**KRITÉRIÁ ÚSPECHU (blokujúce):**
- Na **teste** platí SÚČASNE: **Sharpe stratégie > Sharpe B&H
  zlata** AJ **max drawdown stratégie < max drawdown B&H zlata**.
  Ak stratégia neprekoná pasívne držanie zlata na rizikovo
  upravenej báze alebo má väčší drawdown, **nepridáva hodnotu
  oproti pasívnemu držaniu** a je to blokujúce zlyhanie.
- Na celom období platí to isté ako varovanie (nie blokujúce):
  ak stratégia neprekoná B&H na celom období, uvedie sa to
  v závere s vysvetlením, ktoré obdobie ju ťahá nadol.

---

## 4. Citlivosť na spread, sklz a náklady financovania zlata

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
     z hodnoty otvorenej pozície, účtované denne
     (hodnota pozície × sadzba / 365,25 za každý deň držania).
2. Náklady držania — zdôvodnenie: backtest fázy 2 žiadne
   náklady držania nemal, lebo modeluje spotové zlato bez
   financovania (fyzické zlato nemá funding). Reálna
   implementácia by však išla cez ETF (TER typicky 0,15–0,40 %
   p.a.) alebo CFD (financovanie = úrokový diferenciál + marža
   brokera, bežne 1–3 % p.a.). Náklady držania v mriežke sú
   preto aproximácia týchto reálnych nákladov; 0,5 % p.a.
   zodpovedá lacnému ETF, 1–2 % p.a. zodpovedá CFD
   s maržou. Táto aproximácia sa v reporte výslovne uvedie.
3. Spustiť backtest pre každú kombináciu mriežky (4 × 3 × 4 =
   48 behov) so všetkými ostatnými parametrami nezmenenými
   a zaznamenať pre tréning aj test: konečné equity, výnos,
   Sharpe, profit factor, počet obchodov.
4. Nájsť bod zvratu: najnižšie náklady (v každej dimenzii
   zvlášť, ostatné na pôvodných hodnotách), pri ktorých sa
   testový výnos otočí do záporu.

**VÝSTUPY:**
- Tabuľka citlivosti: pre každú kombináciu mriežky konečné
  equity a Sharpe testu (a tréningu ako referencia).
- Bod zvratu: spread, pri ktorom test padne pod 0 (ostatné
  náklady pôvodné); sklz, pri ktorom test padne pod 0;
  náklady držania, pri ktorých test padne pod 0.
- Krátke vysvetlenie, čo bod zvratu znamená pre reálnu
  implementáciu (ETF vs CFD).

**KRITÉRIÁ ÚSPECHU (blokujúce):**
- Test zostáva kladný pri **nákladoch držania 1 % p.a.**
  (ostatné náklady pôvodné) AJ pri **spreade 1,00 USD**
  (ostatné náklady pôvodné).
- Bod zvratu je zdokumentovaný v každej dimenzii; ak je bod
  zvratu pod 1 % p.a. nákladov držania alebo pod spreadom
  1,00 USD, je to blokujúce zlyhanie.

---

## 5. Stabilita výsledkov v rôznych časových obdobiach

**CIEĽ:** zistiť, či výsledok nestojí na jednom období alebo
na pár obchodoch — a či stratégia funguje aj mimo obdobia,
na ktorom bola testovaná.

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
2. Obchody priradiť do dekády/okna podľa dátumu UZAVRETIA
   (rovnaká konvencia ako v reporte).
3. Koncentrácia: podiel top 3 obchodov (podľa P&L v EUR) na
   celkovom P&L tréningu, testu a celého obdobia; podiel
   najlepšej dekády na celkovom P&L.
4. Zaznamenať, v ktorých dekádach je stratégia kladná
   a v ktorých záporná, a či je vzor vysvetliteľný
   (napr. trendové vs bočné obdobia zlata) — bez dodatočného
   hľadania vysvetlení, ktoré by menili stratégiu.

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
  factor | počet obchodov | max drawdown | podiel na
  celkovom P&L.
- Tabuľka kĺzavých 5-ročných okien (výnos, Sharpe, počet
  obchodov).
- Tabuľka koncentrácie: top 3 obchody testu (dátum, P&L,
  podiel na P&L testu); top 3 obchody celého obdobia.

**KRITÉRIÁ ÚSPECHU:**
- **Blokujúce:** žiadna dekáda netvorí viac než **50 %**
  celkového P&L (tréning + test); **top 3 obchody netvoria
  viac než 50 %** celkového P&L testu.
- **Varovanie (nie blokujúce):** menej než polovica dekád je
  kladná — uvedie sa v závere, ale samotné to stratégiu
  neodmietne.

---

## 6. Citlivostná analýza okolitých parametrov bez ich optimalizácie

**CIEĽ:** kontrola „útesu" — overiť, či pôvodné parametre nie sú
náhodný výkyv, pri ktorom malá zmena všetko zrúti. Výsledky sa
majú pri malej zmene parametrov zhoršovať plynulo, nie skokovo.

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
   Účelom je kontrola stability, nie hľadanie lepších
   parametrov. Ak by niektorý variant vyšiel lepšie, NESMIE
   sa stať novým nastavením stratégie — uvedie sa len ako
   pozorovanie.
4. Porovnať: ako sa testový Sharpe a testový výnos menia
   s parametrami; či je zmena plynulá alebo skoková.

**VÝSTUPY:**
- Tabuľka: variant | tréning (výnos, Sharpe) | test (výnos,
  Sharpe, profit factor, počet obchodov) | rozdiel testového
  Sharpe oproti pôvodnému.
- Jedna veta hodnotenia: „plynulé zhoršovanie" / „útes"
  s číslami.

**KRITÉRIÁ ÚSPECHU:**
- **Blokujúce — žiadny útes:** žiadny okolitý variant
  **neotočí znamienko testového výnosu** oproti pôvodnému
  (pôvodný test +10,17 % je kladný → žiadny susedný variant
  nesmie byť záporný) AJ testový Sharpe žiadneho susedného
  variantu **neklesne o viac než 0,3** pod pôvodný
  (t. j. neklesne pod 0,34 − 0,30 = **0,04**).
- **Varovanie (nie blokujúce):** menej než **2/3 okolitých
  variantov** (t. j. menej než 4 zo 6) zostávajú na teste
  kladné — uvedie sa v závere.

---

## 7. Bootstrap/Monte Carlo a štatistická neistota

**CIEĽ:** vyčísliť, aká je štatistická neistota výsledku —
či je +10,17 % na 44 obchodoch vôbec rozlíšiteľné od náhody.

**VSTUPY:**
- Zoznam obchodov testu (44) a celého obdobia (158) s P&L
  v EUR a dátumami z behu pri commite `e5ce03fa`.
- Denná equity krivka a denné výnosy.
- Kód backtestu (len na generovanie nulového modelu;
  stratégia a parametre sa nemenia).

**POSTUP:**
1. **(a) Bootstrap výnosov obchodov.** Prevzorkovanie obchodov
   s náhradou: 10 000 opakovaní (počet fixný v tomto pláne
   pred prvým behom). V každom opakovaní sa náhodne vyberie
   s náhradou rovnaký počet obchodov ako v pôvodnom súbore
   (44 pre test, 158 pre celé obdobie) a vypočíta sa celkový
   výnos a Sharpe prevzorkovaného súboru. Výstup: rozdelenie
   celkového výnosu a Sharpe, **95 % interval spoľahlivosti**
   (2,5. a 97,5. percentil) pre test aj pre celé obdobie.
   Poznámka: bootstrap obchodov ignoruje časovú štruktúru
   (obchody sa neprekrývajú, ale ich poradie a načasovanie
   sa stráca) — toto obmedzenie sa v reporte výslovne uvedie.
2. **(b) Monte Carlo nulový model — permutácia vstupov.**
   Nulový model: rovnaký počet obchodov a rovnaké dĺžky
   držania ako stratégia, ale vstupné dátumy náhodne
   premiešané (uniformne po celom období); rovnaké riadenie
   rizika (0,25 % na obchod), rovnaký stop 1,5× ATR, rovnaké
   náklady (spread 0,35, sklz 0,10). 10 000 permutácií
   (počet fixný v tomto pláne). Pre každú permutáciu Sharpe
   testu. **p-hodnota = podiel permutácií so Sharpe ≥ 0,34**
   (pozorovaná hodnota testu). Alternatívny nulový model
   (len informatívne): náhodné vstupné dni s rovnakou
   frekvenciou vstupov ako stratégia — ak sa použije, uvedie
   sa zvlášť a p-hodnota sa uvedie pre oba modely.
3. **(c) Štatistická sila.** Výslovne vyčísliť, čo znamená
   44 obchodov v teste: šírka 95 % CI výnosu a Sharpe,
   a že intervaly sú zo svojej podstaty široké; porovnať
   šírku CI testu (44 obchodov) s CI celého obdobia
   (158 obchodov).

**VÝSTUPY:**
- Bootstrap: 95 % CI celkového výnosu testu a celého obdobia;
  95 % CI Sharpe testu a celého obdobia; histogramy (alebo
  tabuľka percentilov 2,5 / 25 / 50 / 75 / 97,5).
- Monte Carlo: rozdelenie Sharpe nulového modelu (medián,
  95. percentil), p-hodnota pozorovanej Sharpe 0,34.
- Odsek o štatistickej sile: čo 44 obchodov znamená pre
  šírku intervalov.

**KRITÉRIÁ ÚSPECHU (blokujúce):**
- **95 % CI testového výnosu neobsahuje 0** (dolná hranica > 0).
- **p < 0,05** voči permutačnému nulovému modelu.
- **Dolná hranica 95 % CI Sharpe testu > 0.**

---

## 8. Pravidlá schválenia alebo odmietnutia

**CIEĽ:** jednoznačné, vopred dané rozhodnutie — bez priestoru
na dodatočné prekrúcanie kritérií po zhliadnutí výsledkov.

**VSTUPY:**
- Výsledky častí 1–7 s vyhodnotením ich kritérií.

**POSTUP:**
1. Vyplniť rozhodovaciu tabuľku nižšie — každé kritérium
   sa označí SPLNENÉ / NESPLNENÉ na základe čísel z častí 1–7.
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
   (skutočne nové dáta, ktoré stratégia nevidela) a/alebo
   ďalší výskum. Varovania sa v schvaľovacom rozhodnutí
   uvedú a sledujú sa pri papierovom sledovaní.

**VÝSTUPY:**
- Vyplnená rozhodovacia tabuľka (nižšie).
- Jedna veta rozhodnutia: SCHVÁLENÁ NA ĎALŠÍ KROK /
  ODMIETNUTÁ, s uvedením, ktoré kritérium rozhodlo.

### Rozhodovacia tabuľka

| # | Kritérium | Typ | Prah | Výsledok |
|---|---|---|---|---|
| 1a | Kontrola kódu: blokujúce nálezy | blokujúce | 0 | |
| 1b | Nezávislé prepočítanie: equity do 0,01 €, Sharpe do 0,01, PF do 0,01, win rate do 0,1 pb, max DD do 0,01 pb, počet obchodov presne | blokujúce | zhoda v tolerancii | |
| 2a | Audit dát: ≥ 99 % close XAU do 0,5 % od FRED LBMA; ≥ 99,5 % EUR/USD do 0,2 % od ECB | blokujúce | viď prah | |
| 2b | Audit dát: žiadna nevysvetlená medzera > 6 dní od 1970; 0 nevysvetlených nesúladov nad 1 % | blokujúce | 0 | |
| 3 | B&H: Sharpe stratégie > Sharpe B&H AJ max DD stratégie < max DD B&H (na teste) | blokujúce | obe naraz | |
| 4 | Citlivosť nákladov: test kladný pri nákladoch držania 1 % p.a. AJ pri spreade 1,00 USD | blokujúce | obe naraz | |
| 5a | Stabilita: žiadna dekáda > 50 % celkového P&L; top 3 obchody testu ≤ 50 % P&L testu | blokujúce | viď prah | |
| 5b | Stabilita: aspoň polovica dekád kladná | varovanie | ≥ 3 zo 6 dekád | |
| 6a | Citlivosť parametrov: žiadny útes (žiadny sused neotočí znamienko výnosu testu; Sharpe žiadneho suseda neklesne pod 0,04) | blokujúce | viď prah | |
| 6b | Citlivosť parametrov: aspoň 2/3 okolitých variantov kladné na teste | varovanie | ≥ 4 zo 6 | |
| 7a | Bootstrap: 95 % CI testového výnosu neobsahuje 0 | blokujúce | dolná hranica > 0 | |
| 7b | Monte Carlo: p < 0,05 voči nulovému modelu | blokujúce | p < 0,05 | |
| 7c | Bootstrap: dolná hranica 95 % CI Sharpe testu > 0 | blokujúce | > 0 | |

**Čo schválenie NEZNAMENÁ (výslovne):**
- Nie je to súhlas s reálnym obchodovaním.
- Nie je to súhlas s nasadením peňazí (ani malých).
- Nie je to súhlas s pripojením brokera.
- Nie je to vyhlásenie, že stratégia bude zarábať v budúcnosti.
- Je to len: „stratégia prešla predregistrovanou validáciou
  a má zmysel ju ďalej papierovo sledovať na nových dátach".

---

## Záver plánu

**Výstupy validácie (čo vznikne):**
1. Jeden súhrnný validačný report
   (`results/phase2_validation_report.md`): výsledky častí 1–8,
   vyplnená rozhodovacia tabuľka, rozhodnutie jednou vetou.
2. Podkladové tabuľky a dáta: porovnanie s druhým zdrojom
   (časť 2), benchmarky B&H (časť 3), tabuľka citlivosti
   nákladov s bodom zvratu (časť 4), tabuľky po dekádach
   a 5-ročných oknách (časť 5), tabuľka okolitých variantov
   (časť 6), bootstrap a Monte Carlo rozdelenia s p-hodnotou
   (časť 7).
3. Zoznam nálezov kontroly kódu (časť 1) s klasifikáciou
   blokujúce / neblokujúce / poznámka; prípadné opravy textu
   reportu ako samostatný commit (bez zmeny parametrov
   a výsledkov).

**Odhadované poradie krokov:**
1. Časť 1 (kontrola kódu) + časť 2 (audit dát) — nezávislé
   od seba, môžu bežať paralelne; ak ktorákoľvek z nich
   nájde blokujúci problém, zvyšné časti sa nespúšťajú,
   kým sa nerozhodne o ďalšom postupe.
2. Časť 3 (benchmarky) + časť 5 (stabilita) — len
   z existujúcich výsledkov, žiadne nové behy backtestu.
3. Časť 4 (citlivosť nákladov) + časť 6 (citlivosť
   parametrov) — nové behy backtestu s fixnými mriežkami
   z tohto plánu.
4. Časť 7 (bootstrap/Monte Carlo).
5. Časť 8 (rozhodnutie) a súhrnný validačný report.

**Implementácia validácie začne až po Radkovom schválení
tohto plánu.** Do schválenia sa nič neprogramuje, nič
nespúšťa a nič nemení.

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
| Testy | 42/42 | stav projektu (MEMORY.md) |
| Commity | b7a311df, 604c671f, 6a375cdd, e5ce03fa | stav projektu (MEMORY.md) |
