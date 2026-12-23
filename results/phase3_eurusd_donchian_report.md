# AI-TRADING-SYSTEM — Fáza 3: backtest EUR/USD — Donchian breakout (Turtle)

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
- Warm-up: vstupný kanál potrebuje 20 riadkov; prvý platný vstupný signál je 1999-02-01 (prvý platný kanál 1999-02-01).
- Tréningová časť (rozdelenie 70/30): 1999-01-04 až 2018-07-23 (5077 dní)
- Testovacia časť (rozdelenie 70/30): 2018-07-24 až 2026-12-23 (2177 dní)
- Rozdelenie 70/30: chronologické, 70 % tréning / 30 % test — POZOR: toto rozdelenie je tu len na porovnanie so stratégiami 1–2; hlavný výsledok je walk-forward nižšie.

## Walk-forward metodika (hlavný výsledok)

Parametre sú FIXNÉ, prevzaté z literatúry (Donchian 20 dní vstup / 10 dní výstup, stop 2× ATR(14)) — žiadne prehľadávanie parametrov, žiadne ladenie. „Trénovanie“ je preto len overenie stability, nie výber parametrov: nikde sa nič neprelaďuje a žiadny parameter sa nevyberá podľa výsledkov.

Spúšťa sa JEDNA spojitá simulácia 1999–2026 s fixnými parametrami (kapitál 5 000 €, oba varianty — bez swapov a so swapmi) a výsledky sa rozrežú na okná. OOS foldy majú rozširujúce sa trénovacie okno:

| Fold | OOS okno | Trénovacie okno (história, ktorú má stratégia za sebou) |
|---|---|---|
| Fold 1 | 2007–2010 | 1999–2006 |
| Fold 2 | 2011–2014 | 1999–2010 |
| Fold 3 | 2015–2018 | 1999–2014 |
| Fold 4 | 2019–2026 | 1999–2018 |

Keďže parametre sú fixné a nikde sa neprelaďujú, rozširujúce sa trénovacie okno je len rozdelenie jednej spojitej simulácie na vykazovanie — žiadne prelaďovanie ani opätovné fitovanie sa v žiadnom folde nedeje. Hlavný výsledok je agregovaný OOS 2007–2026 (zjednotenie štyroch foldov).

### Atribúcia obchodov a P&L vo walk-forward oknách (presná definícia)

- Fold sa meria z equity krivky: počiatočné equity je equity na konci posledného obchodného dňa PRED oknom, konečné equity je equity na konci posledného obchodného dňa V okne. Výnos, Sharpe, max drawdown a CAGR sa počítajú z equity rezu, ktorý začína týmto predchádzajúcim zatvorením (prvý denný výnos okna je pohyb z predchádzajúceho zatvorenia na prvé zatvorenie okna).
- Obchody sa počítajú podľa dátumu VSTUPU: obchod patrí do okna, v ktorom vstúpil, s celým svojím P&L aj celými nákladmi. Obchod, ktorý vstúpi neskoro v jednom folde a vystúpi v ďalšom, sa počíta celý vo folde vstupu.
- Swap sa pripisuje podľa dátumu ÚČTOVANIA: swapová noha patrí do okna, v ktorom bola účtovaná na zatvorení dňa.
- Dôsledok, ktorý sa neskrýva: P&L obchodov foldu (+ swap) sa NEROVNÁ zmene equity foldu. Obchod, ktorý prejde cez hranicu okna, prispeje do equity vstupného foldu svojou nerealizovanou časťou a zvyšok do equity foldu výstupu, zatiaľ čo jeho celé P&L je započítané vo folde vstupu. To, čo sa sčítava presne, je: (a) súčin (1 + výnos foldov) − 1 = agregovaný OOS výnos (foldy rozdeľujú OOS equity krivku súvislo, počiatočné equity každého foldu je konečné equity predchádzajúceho foldu); (b) súčet P&L obchodov foldov = agregované OOS P&L obchodov (foldy rozdeľujú dátumy vstupov); (c) to isté pre swap a pre počet obchodov. Overenie je v tabuľke nižšie — všetky štyri rozdiely sú nula (až na zaokrúhlenie).

### Predregistrované kritériá úspechu

Kritériá boli stanovené pred prvým behom a sú nemenné: stratégia je „sľubná“ len ak agregovaný OOS Sharpe > 0,3 A profit factor > 1,2 A aspoň 3 zo 4 foldov sú kladné (fold je kladný, keď je jeho výnos z equity krivky > 0). Vyhodnotenie každého kritéria zvlášť je v sekcii Hodnotenie.

## Hranica train/test (rozdelenie 70/30) — definícia počiatočného stavu testu

Simulácia beží SPOJITO cez celé dáta (jeden beh, nie dva
oddelené behy). Signál z posledného tréningového dňa sa
vykoná na prvom testovacom dni a otvorená pozícia sa
prenáša cez hranicu. Vyhodnocuje sa až po rozdelení:
- Hranica: prvý testovací deň 2018-07-24
- Počiatočné equity testu (equity na konci posledného tréningového dňa): 5271.67 EUR
- Konečné equity tréningu: 5271.67 EUR (rovná sa počiatočnému equity testu)
- Otvorená pozícia prenesená cez hranicu: žiadna
- Peak pre drawdown sa na hranici resetuje na equity hranice; prípadné zastavenie (halt) aj pauza z denného limitu sa na hranici rušia — test je nezávislé vyhodnotenie.
- Obchody sa priraďujú podľa dátumu UZAVRETIA. Obchod
  otvorený v tréningu a uzavretý v teste patrí do testu,
  ale jeho P&L aj náklady sú ROZDELENÉ podľa hranice: časť pred hranicou je už obsiahnutá v počiatočnom equity testu (ako nerealizovaná likvidačná hodnota pozície na konci posledného tréningového dňa), takže v metrikách testu je obchod započítaný len časťou po hranici (riadok so vstupom na prvom testovacom dni za likvidačnú cenu na hranici). Celé P&L, náklady aj rozdelenie sú uvedené v sekcii Cezhraničné obchody.

### Vplyv resetu na hranici 70/30 na walk-forward

Walk-forward foldy sa režú z TEJ ISTEJ spojitej simulácie, ktorá obsahuje reset na hranici 70/30 (2018-07-24, vnútri Foldu 3): reset peaku pre drawdown a zrušenie prípadného haltu/pauzy. Diagnostická kontrola porovnala tento beh s behom BEZ akejkoľvek hranice (inak identické parametre):

- Maximálny rozdiel equity medzi behom s hranicou a behom bez hranice: 0.0000 EUR (bez swapov) a 0.0000 EUR (so swapmi).
- Počet obchodov: s hranicou 236 / bez hranice 236 (bez swapov), 236 / 236 (so swapmi).
- Záver kontroly: reset na hranici walk-forward výsledky nemenil — v žiadnom variante pred hranicou nenastal halt ani pauza, ktorá by sa rušila, a ani po hranici reset peaku žiadny halt nevyvolal ani nezrušil (žiadny halt v celom behu nenastal). Walk-forward čísla sú teda rovnaké, či sa hranica 70/30 v behu nachádza, alebo nie.

## Stratégia

- Typ: Donchian breakout (Turtle), vstupný kanál 20 dní, výstupný kanál 10 dní
- Vstup long: denné zatvorenie prelomí najvyššie maximum za posledných 20 dní; vstup short: zatvorenie prelomí najnižšie minimum za posledných 20 dní.
- Výstup long: zatvorenie prelomí najnižšie minimum za posledných 10 dní; výstup short: zatvorenie prelomí najvyššie maximum za posledných 10 dní (vykonanie na otvorení ďalšieho dňa, gap cez výstupnú úroveň = horšia cena).
- DEFINÍCIA KANÁLA (rozhodnutie zdokumentované v strategy_donchian.py): kanál tvoria extrémy predchádzajúcich N dní BEZ dňa t. Keby sa do kanála počítalo aj High dňa t, long breakout by bol nemožný už z definície — Close(t) nikdy nie je nad High(t) — a rovnako na druhej strane Close(t) nikdy nie je pod Low(t). Ide o štandardnú Turtle definíciu. Signál v deň t používa zatvorenie dňa t a High/Low do dňa t−1 a nič po dni t — žiadny lookahead.
- ATR(14), stop-loss 2.0× ATR od vstupu. POZOR — zámerná odchýlka od stratégií 1–2: tie používajú stop 1,5× ATR, Donchian používa 2× ATR. Je to klasické Turtle pravidlo: breakout vstupuje NA extréme, takže pozícia potrebuje priestor na bežný šum okolo breakoutovej úrovne; stop 1,5× ATR by vyhadzoval pozície práve tou volatilitou, na ktorej breakout stojí.
- Výstup na stop-loss 2× ATR od vstupu (gap cez stop → open dňa) a na konci dát.
- Riziko na obchod: 0.25 % kapitálu
- Signál sa vyhodnotí až po uzavretí dennej sviečky; vykonanie najskôr na otvorení nasledujúceho dňa.
- ATR a stop-loss len z údajov dostupných v čase signálu.
- Pri cenovom gape cez stop-loss aj cez výstupnú úroveň sa simuluje reálna horšia vykonávacia cena (open dňa), nie ideálna cena stopu / úrovne.
- Opačný 20-dňový breakout počas otvorenej pozície ju uzavrie a na tom istom opene otvorí pozíciu v opačnom smere (reversal); opačný signál má prednosť pred 10-dňovým výstupom. Signál v rovnakom smere ako otvorená pozícia sa ignoruje (jedna pozícia naraz).
- Veľkosť pozície: kapitál a riziko v EUR, EUR/USD v USD, prepočet kurzom EUR/USD v deň signálu — čo je samotná cena. Plánovaná strata pri normálnom zásahu stop-lossu sa rovná riziku (vrátane spreadu, sklzu aj komisie); gap cez stop môže stratu prekročiť. Cost-aware vzorec ako vo fáze 2 a v stratégiách 1–2: veľkosť = (riziko v USD − 2× komisia) / (|vstup − stop| + spread/2 + sklz), zaokrúhlené nadol na krok 10.0 EUR, minimum 100.0 EUR.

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

### Tréning (70/30)

- Žiadne prekročenie limitov.

### Test (70/30)

- Žiadne prekročenie limitov.

## Výsledky — walk-forward (hlavný výsledok)

Jeden spojitý beh 1999–2026, parametre fixné. Foldy sú OOS okná; agregovaný OOS je ich zjednotenie (2007–2026). Sharpe je z obchodných dní (√252).

### Referencia bez swapov

| Fold | Obdobie | Počiatočné equity (EUR) | Konečné equity (EUR) | Výnos (%) | Sharpe | Profit factor | Win rate (%) | Max drawdown (%) | Počet obchodov | Priemerné držanie (dni) | P&L obchodov (EUR) | Swap (EUR) | Kladný? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Fold 1 | 2007-01-02 – 2010-12-31 | 5127.42 | 5317.35 | 3.70 | 0.78 | 2.30 | 53.33 | 1.01 | 30 | 35.2 | 191.60 | 0.00 | áno |
| Fold 2 | 2011-01-03 – 2014-12-31 | 5317.35 | 5282.31 | -0.66 | -0.13 | 1.18 | 27.78 | 3.19 | 36 | 31.6 | 47.93 | 0.00 | nie |
| Fold 3 | 2015-01-02 – 2018-12-31 | 5282.31 | 5256.98 | -0.48 | -0.10 | 0.52 | 20.00 | 3.31 | 35 | 24.9 | -124.57 | 0.00 | nie |
| Fold 4 | 2019-01-02 – 2026-12-23 | 5256.98 | 5152.96 | -1.98 | -0.21 | 0.82 | 37.33 | 4.73 | 75 | 27.4 | -89.43 | 0.00 | nie |
| **Agregovaný OOS** | 2007-01-02 – 2026-12-23 | 5127.42 | 5152.96 | 0.50 | 0.03 | 1.02 | 34.66 | 7.07 | 176 | 29.1 | 25.54 | 0.00 | áno |

### Variant so swapmi (primárny realistický variant)

| Fold | Obdobie | Počiatočné equity (EUR) | Konečné equity (EUR) | Výnos (%) | Sharpe | Profit factor | Win rate (%) | Max drawdown (%) | Počet obchodov | Priemerné držanie (dni) | P&L obchodov (EUR) | Swap (EUR) | Kladný? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Fold 1 | 2007-01-02 – 2010-12-31 | 5142.20 | 5325.07 | 3.56 | 0.75 | 2.30 | 53.33 | 1.01 | 30 | 35.2 | 192.17 | -7.63 | áno |
| Fold 2 | 2011-01-03 – 2014-12-31 | 5325.07 | 5290.50 | -0.65 | -0.13 | 1.18 | 27.78 | 3.20 | 36 | 31.6 | 47.68 | 0.72 | nie |
| Fold 3 | 2015-01-02 – 2018-12-31 | 5290.50 | 5266.83 | -0.45 | -0.09 | 0.52 | 20.00 | 3.31 | 35 | 24.9 | -125.07 | 2.16 | nie |
| Fold 4 | 2019-01-02 – 2026-12-23 | 5266.83 | 5175.33 | -1.74 | -0.19 | 0.82 | 37.33 | 4.62 | 75 | 27.4 | -88.92 | 12.02 | nie |
| **Agregovaný OOS** | 2007-01-02 – 2026-12-23 | 5142.20 | 5175.33 | 0.64 | 0.03 | 1.02 | 34.66 | 6.95 | 176 | 29.1 | 25.86 | 7.27 | áno |

### Overenie, že sa foldy sčítavajú

- Referencia bez swapov: súčin (1 + výnos foldov) − 1 minus agregovaný OOS výnos = 0.0000 percentuálneho bodu; súčet P&L foldov minus agregované OOS P&L = 0.0000 EUR; súčet swapov foldov minus agregovaný OOS swap = 0.0000 EUR; súčet počtov obchodov foldov minus agregovaný OOS počet = 0. Všetky štyri rozdiely sú nula (až na zaokrúhlenie) — foldy sa sčítavajú.
- Variant so swapmi: súčin (1 + výnos foldov) − 1 minus agregovaný OOS výnos = 0.0000 percentuálneho bodu; súčet P&L foldov minus agregované OOS P&L = 0.0000 EUR; súčet swapov foldov minus agregovaný OOS swap = -0.0000 EUR; súčet počtov obchodov foldov minus agregovaný OOS počet = 0. Všetky štyri rozdiely sú nula (až na zaokrúhlenie) — foldy sa sčítavajú.

Poznámka k rozdielu medzi P&L obchodov a zmenou equity v jednom folde (platí pre oba varianty): P&L obchodov je súčet CELÝCH P&L obchodov, ktoré vo folde VSTÚPILI, zatiaľ čo zmena equity je pohyb likvidačnej hodnoty medzi začiatkom a koncom foldu. Napríklad Fold 2 (bez swapov) má P&L obchodov 47.93 EUR, ale zmenu equity -35.04 EUR — rozdiel tvoria obchody, ktoré cez hranice foldov prešli (ich nerealizovaná časť je v equity jedného foldu, celé P&L v druhom). Preto sa P&L a zmena equity v jednom folde nemusia rovnať a nerovnajú sa; sčítavanie sa overuje spôsobom vyššie, nie týmto porovnaním.

### Celé obdobie 1999–2026 (kontext, nie OOS výsledok)

- Referencia bez swapov: 5000.00 → 5152.96 EUR (3.06 %, CAGR 0.11 %, Sharpe 0.10, profit factor 1.10, max drawdown 7.07 %, 236 obchodov, P&L obchodov 152.96 EUR, swap 0.00 EUR).
- Variant so swapmi: 5000.00 → 5175.33 EUR (3.51 %, CAGR 0.12 %, Sharpe 0.11, profit factor 1.10, max drawdown 6.95 %, 236 obchodov, P&L obchodov 154.35 EUR, swap 20.98 EUR).

Poznámka k Sharpe ratio: výnosy sú výnosy na jeden obchodný deň, r_i = equity[i] / equity[i-1] − 1, a Sharpe = (mean(r) − rf/252) / std(r) × √252, kde 252 je štandardný počet obchodných dní v roku. Žiadny forward-fill na kalendárne dni a žiadne umelo vytvorené denné výnosy: séria je konzistentne denná, takže každé pozorovanie je jeden skutočný obchodný deň.

## Výsledky — rozdelenie 70/30 (UŽ POUŽITÉ obdobie, len na porovnanie)

POZOR: toto rozdelenie NIE JE čerstvý test. Testovacie obdobie 2018–2026 už hodnotilo stratégie 1 (SMA) a 2 (mean reversion) na tých istých dátach, takže výsledok tu je len porovnanie na rovnakom období, nie nezávislé overenie. Hlavný výsledok je walk-forward vyššie.

### Tréningová časť (referencia bez swapov)

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5271.67 EUR |
| Celkový výnos | 5.43 % |
| CAGR (kalendárne roky) | 0.27 % |
| Obdobie | 19.55 rokov |
| Počet výnosov (obchodné dni) | 5076 |
| Pozorovaní/rok (namerané) | 259.67 |
| Počet obchodov | 157 |
| Win rate | 35.03 % |
| Profit factor | 1.27 |
| Max drawdown | 3.31 % |
| Sharpe (rf=0) | 0.24 |
| Priemerný zisk | 23.25 EUR |
| Priemerná strata | -9.87 EUR |
| Priemerná dĺžka držania | 31.5 dní |
| Celkové náklady (spread + sklz + komisia) | 19.84 EUR |
| Počet dní (riadkov) | 5077 |
| Swap celkom (náklady na držanie) | 0.00 EUR |


### Testovacia časť (referencia bez swapov)

Počas vyhodnocovania testovacej časti sa stratégia ani jej
parametre neupravovali. Parametre sú identické s tréningom.

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5271.67 EUR |
| Konečné equity | 5152.96 EUR |
| Celkový výnos | -2.25 % |
| CAGR (kalendárne roky) | -0.27 % |
| Obdobie | 8.42 rokov |
| Počet výnosov (obchodné dni) | 2177 |
| Pozorovaní/rok (namerané) | 258.59 |
| Počet obchodov | 79 |
| Win rate | 36.71 % |
| Profit factor | 0.77 |
| Max drawdown | 5.23 % |
| Sharpe (rf=0) | -0.23 |
| Priemerný zisk | 14.07 EUR |
| Priemerná strata | -10.53 EUR |
| Priemerná dĺžka držania | 27.8 dní |
| Celkové náklady (spread + sklz + komisia) | 14.49 EUR |
| Počet dní (riadkov) | 2177 |
| Swap celkom (náklady na držanie) | 0.00 EUR |


### Tréningová časť (so swapmi)

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5000.00 EUR |
| Konečné equity | 5276.43 EUR |
| Celkový výnos | 5.53 % |
| CAGR (kalendárne roky) | 0.28 % |
| Obdobie | 19.55 rokov |
| Počet výnosov (obchodné dni) | 5076 |
| Pozorovaní/rok (namerané) | 259.67 |
| Počet obchodov | 157 |
| Win rate | 35.03 % |
| Profit factor | 1.27 |
| Max drawdown | 3.31 % |
| Sharpe (rf=0) | 0.24 |
| Priemerný zisk | 23.30 EUR |
| Priemerná strata | -9.89 EUR |
| Priemerná dĺžka držania | 31.5 dní |
| Celkové náklady (spread + sklz + komisia) | 19.89 EUR |
| Počet dní (riadkov) | 5077 |
| Swap celkom (náklady na držanie) | 3.88 EUR |


### Testovacia časť (so swapmi)

| Metrika | Hodnota |
|---|---|
| Počiatočný kapitál | 5276.43 EUR |
| Konečné equity | 5175.33 EUR |
| Celkový výnos | -1.92 % |
| CAGR (kalendárne roky) | -0.23 % |
| Obdobie | 8.42 rokov |
| Počet výnosov (obchodné dni) | 2177 |
| Pozorovaní/rok (namerané) | 258.59 |
| Počet obchodov | 79 |
| Win rate | 36.71 % |
| Profit factor | 0.78 |
| Max drawdown | 5.05 % |
| Sharpe (rf=0) | -0.19 |
| Priemerný zisk | 14.13 EUR |
| Priemerná strata | -10.56 EUR |
| Priemerná dĺžka držania | 27.8 dní |
| Celkové náklady (spread + sklz + komisia) | 14.54 EUR |
| Počet dní (riadkov) | 2177 |
| Swap celkom (náklady na držanie) | 17.11 EUR |


## Variant so swapmi (reálne sadzby) — primárny realistický variant

Náklady na držanie pozície cez noc (swap) sa modelujú rovnako ako v stratégiách 1–2: swap = smer × veľkosť (EUR) × (r_eur − r_usd) / 100 × počet nocí / 360 (ACT/360, víkend 3 noci). Sadzby sú SKUTOČNÉ dáta: ECB deposit facility rate (ECB Data Portal, FM.D.U2.EUR.4F.KR.DFR.LEV) a effective federal funds rate (FRED, DFF), denné 1999–2026. MODELOVÝ PREDPOKLAD je, že tieto overnight sadzby slúžia ako proxy za swapové sadzby brokera; základný variant používa čistý diferenciál bez marže brokera (marža = 0, optimistický prípad). Swap NEMENÍ signály, vstupy ani výstupy (tie závisia od ceny, nie od equity); mení equity, a preto aj veľkosť neskorších pozícií a vyhodnotenie limitov.

### Obmedzenia modelu swapu

Swap variant je realistická aproximácia, nie presný náklad brokera:

- Kalendárne noci vs. prax brokera: model účtuje každú noc podľa kalendárnych dní medzi zatvoreniami (ACT/360, víkend = 3 noci). Reálny retailový broker používa pravidlo trojitého swapu — zvyčajne v stredu (u niektorých brokerov v piatok) sa účtujú 3 noci naraz kvôli víkendovému vysporiadaniu T+2, ostatné noci po 1. Súčet za celý týždeň je v oboch prípadoch 7 nocí, ale rozdelenie po dňoch sa líši a deň trojitého swapu závisí od brokera a od menového páru. Model preto správne zachytáva týždenný súčet, ale nie denné rozdelenie.
- Čistý diferenciál bez marže: model používa čistý rozdiel overnight sadzieb (ECB DFR vs. Fed EFFR) bez marže brokera. Reálny retailový broker k diferenciálu pridáva maržu — klientovi platí menej, než je diferenciál, a účtuje viac — a často aj fixný spread v pipoch. Základný variant (marža = 0) je optimistický prípad. Reálne náklady na držanie by preto boli vyššie než modelované.
- Overnight sadzby nie sú tom-next swapové sadzby: DFR a EFFR sú overnight sadzby, nie skutočné tom-next swapové sadzby brokera. Tie navyše odrážajú likviditu, funding a vlastné ocenenie brokera, takže sa od diferenciálu policy sadzieb môžu líšiť.
- Zjednodušenia časovania: model neúčtuje zmeny sadzieb počas dňa, sviatky pri value-date ani pevný čas rolloveru brokera (napr. 17:00 EST) — swap sa účtuje pri dennom close za noc do ďalšieho obchodného dňa.

Záver: swap variant je realistická aproximácia — smer a rádová veľkosť nákladov sú správne, presné eurá nie sú zaručené.

- Celkové náklady na swap (70/30): tréning 3.88 EUR, test 17.11 EUR, spolu 20.98 EUR. (Kladné číslo znamená, že stratégia na swapoch celkovo ZAROBILA; záporné, že na ne DOPLATILA.)
- Celkové náklady na swap (walk-forward OOS 2007–2026): 7.27 EUR; celé obdobie 1999–2026: 20.98 EUR.
- Obchody sú v oboch variantoch rovnaké: počet 236 v oboch, rovnaké dátumy vstupov a výstupov: áno, rovnaké smery: áno. Najväčší rozdiel veľkosti pozície (sizing závisí od equity, takže drobný rozdiel je správny): 10.00 EUR.

## Porovnanie: Donchian vs SMA stratégia vs mean reversion vs XAU/USD

Donchian, SMA aj mean reversion bežia na rovnakých dátach EUR/USD 1999–2026 s rovnakou hranicou 2018-07-24, takže ich testovacie obdobia (70/30) sú IDENTICKÉ (2018–2026) a porovnanie je head-to-head na rovnakých dátumoch. XAU/USD (fáza 2, commit e5ce03fa) má test 2010–2026, takže porovnanie s ním je orientačné.

### Tréning (70/30)

| Metrika | Donchian bez swapov | Donchian so swapmi | SMA bez swapov | SMA so swapmi | MR bez swapov | MR so swapmi | XAU/USD |
|---|---|---|---|---|---|---|---|
| Konečné equity (EUR) | 5271.67 | 5276.43 | 5243.89 | 5223.60 | 4744.96 | 4741.32 | 5534.39 |
| Celkový výnos (%) | 5.43 | 5.53 | 4.88 | 4.47 | -5.10 | -5.17 | 10.69 |
| CAGR (%) | 0.27 | 0.28 | 0.24 | 0.22 | -0.27 | -0.27 | 0.25 |
| Sharpe | 0.24 | 0.24 | 0.16 | 0.15 | -0.25 | -0.26 | 0.17 |
| Max drawdown (%) | 3.31 | 3.31 | 6.39 | 6.35 | 5.68 | 5.57 | 6.93 |
| Profit factor | 1.27 | 1.27 | 1.20 | 1.20 | 0.86 | 0.86 | 1.46 |
| Win rate (%) | 35.03 | 35.03 | 26.73 | 26.73 | 44.07 | 44.07 | 20.18 |
| Počet obchodov | 157.00 | 157.00 | 101.00 | 101.00 | 270.00 | 270.00 | 114.00 |
| Obchodné náklady (EUR) | 19.84 | 19.89 | 17.02 | 16.96 | 43.08 | 43.00 | n/a |
| Swap celkom (EUR) | 0,00 | 3.88 | 0,00 | -18.46 | 0,00 | -4.11 | n/a |

### Test (70/30)

| Metrika | Donchian bez swapov | Donchian so swapmi | SMA bez swapov | SMA so swapmi | MR bez swapov | MR so swapmi | XAU/USD |
|---|---|---|---|---|---|---|---|
| Konečné equity (EUR) | 5152.96 | 5175.33 | 5290.61 | 5294.28 | 4839.20 | 4826.05 | 6097.18 |
| Celkový výnos (%) | -2.25 | -1.92 | 0.89 | 1.35 | 1.99 | 1.79 | 10.17 |
| CAGR (%) | -0.27 | -0.23 | 0.11 | 0.16 | 0.23 | 0.21 | 0.58 |
| Sharpe | -0.23 | -0.19 | 0.08 | 0.12 | 0.22 | 0.20 | 0.34 |
| Max drawdown (%) | 5.23 | 5.05 | 3.31 | 3.25 | 2.92 | 2.91 | 4.63 |
| Profit factor | 0.77 | 0.78 | 1.10 | 1.10 | 1.11 | 1.11 | 2.35 |
| Win rate (%) | 36.71 | 36.71 | 28.30 | 28.30 | 49.29 | 49.29 | 25.00 |
| Počet obchodov | 79.00 | 79.00 | 53.00 | 53.00 | 140.00 | 140.00 | 44.00 |
| Obchodné náklady (EUR) | 14.49 | 14.54 | 13.51 | 13.48 | 32.25 | 32.16 | n/a |
| Swap celkom (EUR) | 0,00 | 17.11 | 0,00 | 24.11 | 0,00 | -8.55 | n/a |

Na rovnakom testovacom období 2018–2026 je Donchian horší než obe predchádzajúce EUR/USD stratégie (test so swapmi: Donchian -1.92 %, SMA 1.35 %, MR 1.79 %; Sharpe Donchian -0.19 vs SMA 0.12 vs MR 0.20). Ani jedna z troch EUR/USD stratégií nie je na tomto období presvedčivá.

## Počítanie pokusov (multiple testing) — poctivé čítanie výsledku

Toto je TRETIA stratégia skúšaná na prekrývajúcich sa dátach EUR/USD 1999–2026 (po SMA crossovere a po mean reversion). Šanca, že aspoň jedna z troch stratégií vyzerá dobre náhodou, je vyššia než šanca, že jedna jediná stratégia vyzerá dobre náhodou — aj keby každá jedna stratégia bola len náhodný šum, pri troch pokusoch je pravdepodobnosť, že aspoň jeden z nich náhodou ukáže kladné číslo, citeľne vyššia než pri jednom pokuse. Preto by aj kladný výsledok tejto tretej stratégie potreboval prísnejšie meradlo než kladný výsledok prvej. V tomto prípade je to akademické: Donchian je podľa predregistrovaných kritérií neúspešný aj bez akejkoľvek korekcie na počet pokusov — výsledok je prakticky nula, nie hranične kladný.

## Hodnotenie — predregistrované kritériá

Kritériá úspechu boli stanovené PRED prvým behom a sú nemenné. Stratégia je „sľubná“ len vtedy, keď splní všetky tri naraz: agregovaný OOS Sharpe > 0,3 A profit factor > 1,2 A aspoň 3 zo 4 foldov kladné. Hlavný verdikt je podľa variantu so swapmi (primárny realistický variant, ako pri stratégiách 1–2); referencia bez swapov je uvedená vedľa.

### Referencia bez swapov

- Agregovaný OOS Sharpe > 0,3: hodnota 0.03 (prah 0.30) — **NESPLNENÉ**.
- Agregovaný OOS profit factor > 1,2: hodnota 1.02 (prah 1.20) — **NESPLNENÉ**.
- Aspoň 3 zo 4 foldov kladné: hodnota 1 zo 4 (prah aspoň 3 zo 4) — **NESPLNENÉ**.

Verdikt: stratégia NIE JE „sľubná“ podľa predregistrovanej definície — nesplnené kritériá: Agregovaný OOS Sharpe > 0,3, Agregovaný OOS profit factor > 1,2, Aspoň 3 zo 4 foldov kladné.

### Variant so swapmi

- Agregovaný OOS Sharpe > 0,3: hodnota 0.03 (prah 0.30) — **NESPLNENÉ**.
- Agregovaný OOS profit factor > 1,2: hodnota 1.02 (prah 1.20) — **NESPLNENÉ**.
- Aspoň 3 zo 4 foldov kladné: hodnota 1 zo 4 (prah aspoň 3 zo 4) — **NESPLNENÉ**.

Verdikt: stratégia NIE JE „sľubná“ podľa predregistrovanej definície — nesplnené kritériá: Agregovaný OOS Sharpe > 0,3, Agregovaný OOS profit factor > 1,2, Aspoň 3 zo 4 foldov kladné.

### Čo čísla hovoria

- Agregovaný OOS výnos 0.64 % za 20 rokov (CAGR 0.03 %) je prakticky nula: stratégia po nákladoch nezarába ani neprerába.
- Agregovaný OOS Sharpe 0.03 je prakticky nula: výnos na jednotku rizika neexistuje.
- Iba jeden fold je kladný (Fold 1, 2007–2010, výnos 3.56 %, Sharpe 0.75, profit factor 2.30). Foldy 2–4 sú všetky záporné — stratégia fungovala v období finančnej krízy a jej dozvukov (veľké trendy EUR/USD 2007–2010), ale nie v ďalších 16 rokoch. Jeden dobrý fold z obdobia krízy nie je dôkaz, že stratégia funguje všeobecne; je to skôr ukážka toho, ako jeden režim trhu vie skresliť celkový obraz.
- Agregovaný OOS max drawdown 6.95 % sa blíži k limitu 8 %, hoci celkový výnos je prakticky nula — stratégia podstupuje riziko bez odmeny.
- Žiadne doladenie parametrov sa nerobí a žiadne nové testovanie na tom istom období sa nespúšťa: kritériá boli stanovené vopred a výsledok je, aký je. Donchian breakout (20/10, stop 2× ATR) na EUR/USD v tejto podobe nefunguje.

## Obchody

- Tréning (70/30): 157 obchodov
  - dôvody výstupu: gap_stop: 1, signal: 14, stop: 55, target: 87
  - smer: long: 79, short: 78
  - celkové náklady: 19.84 EUR
- Test (70/30): 79 obchodov
  - dôvody výstupu: end_of_data: 1, gap_stop: 2, signal: 10, stop: 31, target: 35
  - smer: long: 41, short: 38
  - celkové náklady: 14.49 EUR
- Celé obdobie (70/30 úseky dokopy): 236 obchodov
  - dôvody výstupu: end_of_data: 1, gap_stop: 3, signal: 24, stop: 86, target: 122
  - smer: long: 120, short: 116
