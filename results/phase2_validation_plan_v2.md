# Validačný plán — stratégia XAU/USD z fázy 2 (verzia 2)

**Stav:** PLÁN v2 (nie implementácia). Vypracované 23. decembra 2026
na Radkov príkaz, ako druhá verzia plánu v1
(`results/phase2_validation_plan.md`, commit `ce19111b`).
Verzia 1 zostáva nedotknutá — tento dokument ju nenahrádza
v histórii, ale je novou, platnou verziou plánu.
Implementácia validácie začne až po Radkovom schválení tejto
verzie 2 a po ďalšej nezávislej kontrole tejto verzie.

**Predmet:** long-only SMA(20)/SMA(50) crossover na spotovom zlate
XAU/USD, uzavretá fáza 2, commit `e5ce03fa`. Detail:
`results/phase2_report.md`, konfigurácia: `config_phase2.json`.

**Žiadne živé obchodovanie, žiadny broker, žiadne API kľúče.**
Tento dokument nič nemení na stratégii, parametroch ani výsledkoch.

## Zoznam zmien voči v1 (11 povinných úprav)

1. **Rizikové limity na hranici** — sekcia 1: kontinuálny prepočet
   bez resetu drawdown peaku ani stavu halt/pauzy; porovnanie
   s resetom.
2. **Bootstrap** — sekcia 7: rozdelený na (a) bootstrap obchodov
   a (b) blokový bootstrap denných výnosov pre CI Sharpe;
   Sharpe rovnakou metodikou ako v reporte.
3. **Permutačný nulový model** — sekcia 7: presná definícia
   generovania náhodných vstupov (jedna pozícia naraz, len long,
   rovnaký stop, náklady, sizing aj equity).
4. **Viacnásobné testovanie** — sekcia 7: Deflated Sharpe Ratio
   (primárne) + Bonferroni korekcia (sekundárne); počet pokusov
   presne definovaný.
5. **Buy & Hold** — sekcia 3: priemerná expozícia stratégie,
   porovnanie na jednotku expozície; Sharpe hotovosti je
   nedefinovaný, nie nula.
6. **Audit dát** — sekcia 2: úrovne, denné výnosy a veľké
   odchýlky sa vyhodnocujú samostatne; fixing vs close nie je
   automaticky chyba.
7. **Náklady** — sekcia 4: oddelené stresové scenáre ETF a CFD
   + kombinovaný stresový scenár (spread 1 USD, sklz 0,20 USD,
   držanie 1 % p.a.).
8. **Koncentrácia zisku** — sekcia 5: podiely voči súčtu KLADNÝCH
   príspevkov; pravidlo pre malé čisté P&L a kontrafaktuál
   „bez top 3 obchodov".
9. **Citlivosť parametrov** — sekcia 6: výslovne diagnostika
   stability, nie dôkaz úspechu; žiadna optimalizácia.
10. **Papierové sledovanie** — záver + sekcia 8: návrh 6–12
    mesiacov sledovania na budúcich dátach bez zmeny stratégie.
11. **Nedostatočné dôkazy** — úvod + sekcie 5 a 7 + rozhodovacia
    tabuľka: kontrola bez dostatočnej vzorky alebo spoľahlivého
    výsledku je NESPLNENÁ / NEDOSTATOČNÉ DÔKAZY, nie úspešná.

**Zmena formulácie cieľa (platí pre celý dokument):**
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

**Pravidlo o nedostatočných dôkazoch (Zmena voči v1 č. 11,
platí pre celý plán):** ak niektorá štatistická kontrola nemá dostatočnú
vzorku alebo spoľahlivý výsledok (príliš široký interval
spoľahlivosti, malý počet obchodov, nízka sila testu), označí
sa ako **NESPLNENÁ / NEDOSTATOČNÉ DÔKAZY**, nie ako úspešná.
Nedostatočné dôkazy sú blokujúce zlyhanie: stratégia nemôže
byť schválená na základe dôkazov, ktoré nie sú dostatočné.
Operačné spúšťače tohto pravidla: (a) počet pozorovaní pod
vopred stanoveným minimom pre danú kontrolu (napr. bootstrap
na menej než 30 obchodoch); (b) 95 % interval spoľahlivosti
je širší než dvojnásobok bodového odhadu (|šírka CI| >
2 × |odhad|) a zároveň obsahuje aj výrazne kladné, aj výrazne
záporné hodnoty; (c) štatistická sila testu pri pozorovanom
efekte je pod 0,8. Toto pravidlo sa aplikuje v každej
štatistickej časti (5, 6, 7) a je riadkom v rozhodovacej
tabuľke (časť 8).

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
- **1c (nové vo v2):** Kontinuálny prepočet bez resetu: testový
  výnos zostáva **kladný** a rozdiel konečného equity testu
  oproti verzii s resetom je menší než **1 %**; počet obchodov
  testu sa nelíši. Ak bol pri hranici aktívny halt alebo pauza,
  je to zdokumentované a test bez resetu sa vyhodnotí zvlášť
  s vysvetlením, čo halt/pauza spôsobila. Ak by test bez resetu
  bol záporný, zatiaľ čo test s resetom je kladný, je to
  **blokujúce zlyhanie** (reset testu ulahčil).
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
   (IQR), percentily 1 / 99 a trend pomeru v čase (lineárna
   regresia pomeru voči času — sklon a jeho p-hodnota).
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
  IQR pomeru je do **±1 %**; trend pomeru v čase nie je
  významný (p-hodnota sklonu > 0,05 ALEBO |sklon| < 0,01 %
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

> **Zmena voči v1:** doplnená priemerná expozícia stratégie
> a porovnanie na jednotku expozície; Sharpe hotovosti je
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
4. **Vysvetlenie rozdielu expozícií (nové vo v2).** Buy & Hold
   je investovaný 100 % času s plnou pozíciou; SMA stratégia
   je investovaná len časť času (expozícia z kroku 3) a zvyšok
   času drží hotovosť s nulovým výnosom. Výnos stratégie je
   preto „riedený" hotovostnými obdobiami: rovnaký výnos
   dosiahnutý pri polovičnej expozícii je na jednotku rizika
   a času lepší než výnos B&H, a naopak — hrubé porovnanie
   výnosov bez expozície stratégiu systematicky znevýhodňuje.
   Preto sa povinne uvádza aj porovnanie **na jednotku
   expozície**: výnos stratégie / priemerná expozícia
   (výnos na 100 % investovaný čas) a ako porovnateľný
   benchmark B&H škálovaný na rovnakú priemernú expozíciu
   (t. j. B&H výnos × priemerná expozícia — benchmark, ktorý
   drží zlato len taký podiel času ako stratégia, zvyšok
   v hotovosti). Obe čísla sa uvedú; rozhodujúce kritérium
   nižšie používa neškálované Sharpe a max drawdown, ale
   interpretácia bez expozície je neúplná a v reporte sa
   výslovne uvedie.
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
  Sharpe = nedefinovaný, max DD) | rozdiel Sharpe (stratégia
  − B&H) | rozdiel max DD (stratégia − B&H) | výnos stratégie
  na jednotku expozície | B&H škálovaný na expozíciu stratégie.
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
- **3b (nové vo v2):** Výnos stratégie na jednotku expozície
  je vyšší než výnos B&H (neškálovaný) na teste. Toto kritérium
  je blokujúce spolu s 3a — stratégia musí vyhrať aj vtedy,
  keď sa jej riedenie hotovosťou odstráni.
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
3. **Pomenované stresové scenáre (nové vo v2)** — každý sa
   spustí ako jeden beh so všetkými ostatnými parametrami
   nezmenenými:
   - **ETF scenár:** spread 1,00 USD, sklz 0,20 USD na stranu,
     TER 0,40 % p.a. (účtovaný denne z hodnoty otvorenej
     pozície), žiadne financovanie. Zodpovedá fyzicky krytému
     zlatému ETF/ETC s bežnými nákladmi.
   - **CFD scenár:** spread 1,00 USD, sklz 0,20 USD na stranu,
     overnight financovanie 2,00 % p.a. (účtované denne
     z hodnoty otvorenej pozície; proxy za úrokový diferenciál
     + maržu brokera), žiadny TER.
   - **Kombinovaný stresový scenár:** spread **1,00 USD**,
     sklz **0,20 USD** na stranu, náklady držania **1 % p.a.**
     (účtované denne z hodnoty otvorenej pozície).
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
2. Obchody priradiť do dekády/okna podľa dátumu UZAVRETIA
   (rovnaká konvencia ako v reporte).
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
   **Kontrafaktuál „bez top 3 obchodov":** pre test aj pre
   celé obdobie sa vypočíta výsledok (celkový výnos, Sharpe,
   konečné equity) po odstránení troch obchodov s najvyšším
   P&L — a uvedie sa, či výsledok zostáva kladný.
4. Zaznamenať, v ktorých dekádach je stratégia kladná
   a v ktorých záporná, a či je vzor vysvetliteľný
   (napr. trendové vs bočné obdobia zlata) — bez dodatočného
   hľadania vysvetlení, ktoré by menili stratégiu.
5. **Nedostatočné dôkazy (nové vo v2):** dekáda alebo okno
   s menej než 10 obchodmi sa označí ako „malá vzorka —
   nedá sa z nej usudzovať" a nepočíta sa do kritéria
   o podiele kladných dekád; ak je takých dekád viac než
   polovica, celé kritérium 5b sa označí ako
   NEDOSTATOČNÉ DÔKAZY (blokujúce, pozri úvod).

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
  kontrafaktuál „bez top 3 obchodov" (výnos, Sharpe,
  konečné equity testu a celého obdobia).

**KRITÉRIÁ ÚSPECHU (podľa definície z kroku 3):**
- **5a (blokujúce):** žiadna dekáda netvorí viac než **50 %**
  z G+ celkového P&L (tréning + test); **top 3 obchody testu
  netvoria viac než 50 %** z G+ P&L testu.
- **5b (blokujúce, nové vo v2):** **kontrafaktuál — test bez
  top 3 obchodov zostáva kladný** (celkový výnos testu po
  odstránení troch najlepších obchodov je > 0). Ak celý
  testový výsledok stojí na troch obchodoch, nejde o stabilnú
  výhodu.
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
     dni. Dosiahnutý počet sa zaznamená; ak je pod 90 %
     cieľa, beh sa zahodí a losuje sa znova (s poznámkou
     v reporte, koľkokrát sa to stalo).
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
   - **Opakovania:** 10 000 behov (počet fixný pred prvým
     behom). Pre každý beh Sharpe testu (rovnaká metodika
     ako v reporte) a celkový výnos testu.
   - **p-hodnota = podiel behov so Sharpe testu ≥ 0,34**
     (pozorovaná hodnota testu). Sekundárne: p-hodnota
     pre celkový výnos testu ≥ +10,17 %.
4. **(d) Viacnásobné testovanie — Deflated Sharpe Ratio.**
   Projekt netestoval jednu stratégiu, ale štyri — a len
   zlato vyzerá dobre. Pravdepodobnosť, že aspoň jedna
   zo štyroch stratégií vyjde dobre náhodou, je vyššia než
   pri jednej. **Deflated Sharpe Ratio (DSR, Bailey
   & López de Prado, 2014)** túto selekciu zohľadňuje:
   DSR = Φ((SR̂ − SR₀) / √Var(SR̂)), kde Φ je distribučná
   funkcia štandardného normálneho rozdelenia, SR̂ je
   pozorovaný Sharpe testu (0,34), Var(SR̂) je rozptyl
   odhadu Sharpe, SR₀ je očakávané maximum Sharpe pri
   N pokusoch za nulovej hypotézy:
   SR₀ = √Var(SR̂) × [(1−γ)·Φ⁻¹(1−1/N) + γ·Φ⁻¹(1−1/(N·e))],
   γ ≈ 0,5772 (Eulerova–Mascheroniho konštanta),
   e ≈ 2,71828. Rozptyl odhadu:
   Var(SR̂) = (1/T) × [1 − γ₃·SR̂ + (γ₄−1)/4·SR̂²],
   kde T je počet pozorovaní, γ₃ je šikmosť a γ₄ špicatosť
   výnosov. **Predpoklady DSR (vysvetlené v reporte):**
   (i) odhady Sharpe sú približne normálne rozdelené —
   vyžaduje dostatok pozorovaní; (ii) pokusy sú nezávislé —
   tu je predpoklad **porušený**: tri stratégie EUR/USD
   zdieľajú tie isté dáta a obdobie, takže efektívny počet
   nezávislých pokusov je menší než nominálny; použitie
   nominálneho N je preto **konzervatívne** (nadhodnocuje
   SR₀, podhodnocuje DSR — je ťažšie prejsť);
   (iii) počet pokusov N je známy a správne definovaný —
   neformálne pokusy (nápady, ktoré sa nikdy nespustili)
   sa nepočítajú, ale ak existovali, N je podhodnotené
   a DSR je optimistický — v reporte sa výslovne uvedie,
   čo sa počítalo a čo nie; (iv) šikmosť a špicatosť sú
   odhadnuté z dát a sú zašumené, najmä pri malom počte
   obchodov. **Definícia pokusu v tomto projekte:**
   jeden pokus = jedna odlišná stratégia vyhodnotená na
   prekrývajúcich sa dátach. **N = 4** (XAU/USD SMA,
   EUR/USD SMA, EUR/USD mean reversion, EUR/USD Donchian).
   Tri kolá opráv fázy 2 sa ako samostatné pokusy
   NEPOČÍTAJÚ (boli to opravy tej istej stratégie, nie nové
   stratégie), ale ako robustnostná kontrola sa DSR
   vypočíta aj pre **N = 7** (4 stratégie + 3 kolá opráv
   ako samostatné vyhodnotenia) a uvedie sa vedľa
   primárneho výsledku. **Dve varianty T:** (i) štandardný
   DSR s T = počet denných výnosov testu (4 362) —
   primárna metodika podľa Baileyho a López de Prada;
   (ii) konzervatívny DSR s T = počet obchodov testu (44)
   ako efektívna veľkosť vzorky — stratégia obchoduje
   zriedka, takže denné výnosy nadhodnocujú efektívnu
   vzorku; kritérium sa vzťahuje na konzervatívny variant.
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
  (a sekundárne p-hodnota výnosu +10,17 %); dosiahnuté počty
  obchodov na beh (medián, minimum); počet zahodených behov.
- (d) DSR: tabuľka pre N = 4 a N = 7, pre T = denné výnosy
  aj T = obchody (SR̂, Var(SR̂), SR₀, DSR); Bonferroni
  p_adj; jedna veta o predpokladoch a ich porušení.
- (e) Odsek o štatistickej sile: čo 44 obchodov znamená pre
  šírku intervalov.

**KRITÉRIÁ ÚSPECHU (blokujúce, ak nie je uvedené inak):**
- **7a:** **95 % CI testového výnosu z bootstrapu obchodov
  neobsahuje 0** (dolná hranica > 0).
- **7b:** **Dolná hranica 95 % CI Sharpe testu z blokového
  bootstrapu > 0.**
- **7c:** **p < 0,05** voči permutačnému nulovému modelu
  (Sharpe testu).
- **7d (nové vo v2):** **DSR ≥ 0,95** na konzervatívnom
  variante (T = počet obchodov, N = 4). Štandardný variant
  (T = denné výnosy) sa uvádza pre porovnanie; kritérium
  sa naň nevzťahuje.
- **7e (nové vo v2, sekundárne):** **Bonferroni upravená
  p-hodnota p_adj < 0,05** (N = 4).
- **7f (blokujúce, pravidlo o nedostatočných dôkazoch):**
  ak je ktorákoľvek z kontrol 7a–7e založená na nedostatočnej
  vzorke alebo má nespoľahlivý výsledok (CI širší než
  dvojnásobok bodového odhadu; sila testu < 0,8; dosiahnutý
  počet obchodov v nulovom modeli pod 90 % cieľa vo viac
  než 5 % behov), označí sa ako **NESPLNENÁ /
  NEDOSTATOČNÉ DÔKAZY** — nie ako úspešná — a celá časť 7
  sa považuje za nesplnenú.

---

## 8. Pravidlá schválenia alebo odmietnutia

> **Zmena voči v1:** rozhodovacia tabuľka je rozšírená
> o nové kritériá (kontinuálny prepočet bez resetu, DSR,
> Bonferroni, kombinovaný stresový scenár, ETF scenár,
> pravidlo o nedostatočných dôkazoch, papierové sledovanie
> ako budúci krok). Schválenie je len na papierové sledovanie.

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

| # | Kritérium | Typ | Prah | Výsledok |
|---|---|---|---|---|
| 1a | Kontrola kódu: blokujúce nálezy | blokujúce | 0 | |
| 1b | Nezávislé prepočítanie: equity do 0,01 €, Sharpe do 0,01, PF do 0,01, win rate do 0,1 pb, max DD do 0,01 pb, počet obchodov presne | blokujúce | zhoda v tolerancii | |
| 1c | Kontinuálny prepočet bez resetu: testový výnos kladný; rozdiel konečného equity testu oproti verzii s resetom < 1 %; počet obchodov testu rovnaký | blokujúce | viď prah | |
| 2a | Audit dát — úrovne: medián pomeru Stooq/LBMA do 0,5 % od 1,0; IQR do ±1 %; trend nesignifikantný; EUR/USD medián do 0,2 % | blokujúce | viď prah | |
| 2b | Audit dát — výnosy: korelácia výnosov XAU ≥ 0,98; priemerná \|odchýlka\| < 0,3 pb; EUR/USD ≥ 0,995 a < 0,05 pb | blokujúce | viď prah | |
| 2c | Audit dát — veľké odchýlky: 0 nevysvetlených dní s \|rozdielom výnosov\| > 2 pb | blokujúce | 0 | |
| 2d | Audit dát — pokrytie: žiadna nevysvetlená medzera > 6 dní od 1970; cutoff 1970 potvrdený | blokujúce | 0 | |
| 3a | B&H: Sharpe stratégie > Sharpe B&H AJ max DD stratégie < max DD B&H (na teste) | blokujúce | obe naraz | |
| 3b | B&H na jednotku expozície: výnos stratégie / priemerná expozícia > výnos B&H (na teste) | blokujúce | > | |
| 3c | B&H na celom období (obe podmienky ako v 3a) | varovanie | obe naraz | |
| 4a | Citlivosť nákladov: test kladný pri nákladoch držania 1 % p.a. AJ pri spreade 1,00 USD | blokujúce | obe naraz | |
| 4b | ETF scenár: test kladný | blokujúce | > 0 | |
| 4c | Kombinovaný stresový scenár (spread 1 USD, sklz 0,20 USD, držanie 1 % p.a.): test kladný | blokujúce | > 0 | |
| 4d | CFD scenár: test kladný | varovanie | > 0 | |
| 5a | Stabilita: žiadna dekáda > 50 % z G+ celkového P&L; top 3 obchody testu ≤ 50 % z G+ P&L testu | blokujúce | viď prah | |
| 5b | Stabilita: test bez top 3 obchodov zostáva kladný | blokujúce | > 0 | |
| 5c | Stabilita: aspoň polovica dekád s dostatočnou vzorkou je kladná | varovanie | ≥ polovica | |
| 5d | Stabilita: žiadna časť 5 nie je označená ako NEDOSTATOČNÉ DÔKAZY z dôvodu malej vzorky | blokujúce | 0 takých | |
| 6a | Citlivosť parametrov: žiadny útes (žiadny sused neotočí znamienko výnosu testu; Sharpe žiadneho suseda neklesne pod 0,04) | blokujúce | viď prah | |
| 6b | Citlivosť parametrov: aspoň 2/3 okolitých variantov kladné na teste | varovanie | ≥ 4 zo 6 | |
| 7a | Bootstrap obchodov: 95 % CI testového výnosu neobsahuje 0 | blokujúce | dolná hranica > 0 | |
| 7b | Blokový bootstrap: dolná hranica 95 % CI Sharpe testu > 0 | blokujúce | > 0 | |
| 7c | Permutačný nulový model: p < 0,05 (Sharpe testu) | blokujúce | p < 0,05 | |
| 7d | DSR (konzervatívny, T = počet obchodov, N = 4) ≥ 0,95 | blokujúce | ≥ 0,95 | |
| 7e | Bonferroni upravená p-hodnota p_adj < 0,05 (N = 4) | blokujúce | p_adj < 0,05 | |
| 7f | Žiadna štatistická kontrola v časti 7 nie je označená ako NEDOSTATOČNÉ DÔKAZY | blokujúce | 0 takých | |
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
   s expozíciou (časť 3), tabuľka citlivosti nákladov s bodom
   zvratu a tromi pomenovanými scenármi (časť 4), tabuľky po
   dekádach a 5-ročných oknách s kontrafaktuálom bez top 3
   obchodov (časť 5), tabuľka okolitých variantov (časť 6),
   bootstrap a Monte Carlo rozdelenia s p-hodnotou, DSR
   a Bonferroni korekciou (časť 7), tabuľka reset vs bez resetu
   (časť 1).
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
tejto verzie 2 a po ďalšej nezávislej kontrole tejto verzie.**
Do schválenia sa nič neprogramuje, nič nespúšťa a nič nemení.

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
