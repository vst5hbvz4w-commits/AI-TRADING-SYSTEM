# AI-TRADING-SYSTEM — Záverečné uzavretie validácie fázy 2 (XAU/USD)

**Dátum uzavretia: 23. december 2026.**
**Konečný verdikt: ODMIETNUTÁ.**
**Stratégia XAU/USD SMA(20/50): NEÚSPEŠNÝ EXPERIMENT – ARCHIVOVANÉ.**

Tento dokument je záverečným uzavretím validácie. Nemení žiadne
výsledky — len zaznamenáva, že validácia je uzavretá, aký je jej
konečný verdikt a čo z neho vyplýva. Všetky pôvodné aj opravené
výsledky zostávajú zachované v pôvodných súboroch (pozri
„Zachované artefakty" nižšie).

## Čo sa validovalo

- **Stratégia:** long-only SMA(20)/SMA(50) crossover na spotovom
  zlate XAU/USD, stop-loss 1,5× ATR(14), riziko 0,25 % na obchod,
  signál až po zatvorení sviečky, vstup na otvorení ďalšieho dňa,
  kapitál 5 000 €, náklady spread 0,35 USD, sklz 0,10 USD na
  stranu, komisia 0. Hranica train/test: prvý testovací deň
  2010-02-02.
- **Backtest fázy 2 (uzavretá, commit `e5ce03fa`):** tréning
  1970–2010: 5 000 → 5 534,39 € (+10,69 %, 114 obchodov);
  test 2010–2026: 5 534,39 → 6 097,18 € (+10,17 %, 44 obchodov,
  win rate 25 %, profit factor 2,35, max drawdown 4,63 %,
  Sharpe 0,34).
- **Validačný plán:** `results/phase2_validation_plan_v2_1_3.md`
  (verzia 2.1.3, schválená Radkom 23. decembra 2026, commit
  `fd777fdd`). Cieľ validácie podľa plánu: posúdiť, či historické
  dôkazy podporujú existenciu stabilnej obchodnej výhody —
  validácia nemôže dokázať, že výsledok nie je náhoda.
  Rozhodovacia tabuľka má 28 riadkov.

## Časová os

1. **23. december 2026 — implementácia validácie** (commit
   `96792a92`): `run_validation.py` + balík `validation/` +
   nové testy + report `results/phase2_validation_report.md`
   a `results/phase2_validation_results.json`. Testy 181/181.
   Verdikt: ODMIETNUTÁ. Pôvodný permutačný test bol
   PODMIENENÝ (p = 0,1478, počítané len z behov, ktoré prežili
   tréning bez haltu; 57,7 % pokusov zahodených) — s výhradou
   pre nezávislú kontrolu.
2. **23. december 2026 — oprava permutačného modelu** (commit
   `18729a89`, report v2; odkaz na commit doplnený v commite
   `5a3bde0d`): nový NEPODMIENENÝ permutačný test — presne
   10 000 pokusov, 0 zahodených, nový seed 20261224; halt pred
   testom = hotovosť, halt počas testu = likvidácia + hotovosť;
   Sharpe pri 0 obchodoch = 0. Pôvodné podmienené p = 0,1478
   zostáva ako označená diagnostika. Testy 199/199.
3. **23. december 2026 — nezávislá kontrola opravy ukončená.**
   Opravu v commite `18729a89` nezávislá kontrola SCHVÁLILA.
4. **23. december 2026 — toto uzavretie.** Radko schválil
   konečné uzavretie validácie s verdiktom ODMIETNUTÁ.
   Vznikol tento dokument a aktualizoval sa prehľad projektu
   v `README.md`. Žiadny kód, žiadne parametre ani žiadne
   existujúce výsledky sa pri uzavretí nemenili.

## Konečný verdikt: ODMIETNUTÁ

Rozhodovacia tabuľka (28 riadkov, report v2): blokujúce
kritériá — splnených 10 (1a, 1b, 1c, 2d, 4a, 4b, 4c, 5d, 6a, 8b),
nesplnených alebo s nedostatočnými dôkazmi 13 (2a, 2b, 2c, 3a,
3b, 5a, 5b, 7a, 7b, 7c, 7d, 7e, 7f). Varovania — splnené 3 zo 4
(4d, 5c, 6b), nesplnené 1 (3c).

Kľúčové čísla, na ktorých verdikt stojí:

- **DSR = 0,65 < 0,95** (kritérium 7d, blokujúce, NESPLNENÉ;
  denný Sharpe 0,0214, HAC rozptyl, N = 4).
- **Nepodmienené p (Sharpe) = 0,0739** (k = 738/10 000);
  **p (výnos) = 0,0633** (k = 632/10 000) — ani jedno pod 0,05.
- **p_adj (Bonferroni, N = 4) = 0,2956** (N = 7: 0,5172) —
  kritérium 7e NESPLNENÉ.
- **7c a 7f = NEDOSTATOČNÉ DÔKAZY** (p ≥ 0,05 pri sile 0,35 < 0,8).
- **Buy & Hold na teste +321,97 %** (5 534,39 → 23 353,59 €,
  Sharpe 0,60) **oproti stratégii +10,17 %** (Sharpe 0,34);
  denný benchmark s rovnakou expozíciou +7,89 % (Sharpe 0,60).
- **Test stojí na troch obchodoch: 61,58 % zisku testu**; bez
  nich by test bol −0,65 %. Dekáda 1970–1979 tvorí 50,7 %
  z celkového hrubého zisku.
- **Bezplatná verejne dostupná LBMA referencia nebola nájdená; historické údaje sú dostupné cez licencovaný prístup** (FRED séria
  zrušená 2022; LBMA dáta len s licenciou; World Gold Council
  ich odstránil 18. marca 2025) — kritériá 2a/2b/2c sú bez
  dôkazov.

Čo validácia potvrdila: kód fázy 2 robí presne to, čo tvrdí
report (časť 1 prešla), stratégia je necitlivá na náklady
(časť 4 prešla celá) aj na malé zmeny parametrov (časť 6
prešla celá). To ale nestačí: testový výsledok je
štatisticky nerozlíšiteľný od náhody a zaostáva za
jednoduchým držaním zlata.

## Označenie stratégie

**Stratégia XAU/USD SMA(20/50) je NEÚSPEŠNÝ EXPERIMENT –
ARCHIVOVANÉ.** Rovnako ako tri stratégie EUR/USD z fázy 3
(SMA, mean reversion, Donchian — všetky neúspešné). **Žiadna
stratégia v projekte nie je vhodná na nasadenie.**

Poznámka k súhrnu fázy 3: veta v `results/phase3_summary.md`
„fáza 2 (XAU/USD) zostáva jedinou kladnou" je týmto verdiktom
prekonaná — backtest fázy 2 bol kladný, ale validácia
obchodnú výhodu nepotvrdila. Samotný súbor
`results/phase3_summary.md` sa pri uzavretí NEMENÍ, táto
poznámka je zaznamenaná len tu a pravdivé znenie je uvedené
v `README.md`.

## Čo sa NESPÚŠŤA a čo sa NEMENÍ

- **Papierové obchodovanie sa NESPÚŠŤA.** Stratégia bola
  odmietnutá; sledovanie na budúcich dátach by dávalo zmysel
  len pre schválenú stratégiu.
- **Žiadna zmena stratégie sa nerobí** — ani parametrov, ani
  nákladových predpokladov, ani metodiky.
- **Žiadne živé obchodovanie, žiadny broker, žiadne reálne
  peniaze.** Obchodovanie zostáva vypnuté (`main.py` nezmenený,
  git blob sha1 `f4582b03bf5b2f51fd65412be532166fc5c4c889`).
- **Žiadny existujúci výsledkový súbor sa pri uzavretí
  nemenil** — ani reporty, ani JSON, ani CSV, ani ledger, ani
  plány, ani súhrn fázy 3.

## Ďalší krok

**Akýkoľvek ďalší krok vznikne len na základe nového návrhu
a Radkovho súhlasu.** Nevytvára sa ďalšia stratégia a
nezačína sa nová fáza, kým Radko neschváli konkrétny návrh.

## Zachované artefakty

- `results/phase2_validation_report.md` — pôvodný report
  validácie (commit `96792a92`).
- `results/phase2_validation_results.json` — pôvodné kľúčové
  čísla (commit `96792a92`).
- `results/phase2_validation_report_v2.md` — report po oprave
  permutačného modelu (commit `18729a89`; odkaz na commit
  doplnený v commite `5a3bde0d`).
- `results/phase2_validation_permutation_fix.json` — nové
  nepodmienené permutačné čísla (commit `18729a89`).
- `results/phase2_validation_plan_v2_1_3.md` — schválený
  validačný plán (commit `fd777fdd`).
- `results/phase2_validation_ledger.csv`,
  `results/phase2_validation_cost_grid.csv`,
  `results/phase2_validation_decades.csv`,
  `results/phase2_validation_param_sensitivity.csv`,
  `results/phase2_validation_fx_big_days.csv` — podkladové
  výstupy validácie (commit `96792a92`).
- `results/phase2_report.md` — report backtestu fázy 2
  (commit `e5ce03fa`).
- `results/phase3_summary.md` — súhrn fázy 3 (nezmenený).
- Tento dokument: `results/phase2_validation_closure.md`.

## POTVRDENIE

- Neobchodovalo sa naživo; nepoužil sa žiadny broker ani
  reálne peniaze; nepoužili sa žiadne API kľúče.
- Obchodná stratégia ani jej parametre sa nemenili.
- `main.py` nebol menený (git blob sha1
  `f4582b03bf5b2f51fd65412be532166fc5c4c889` — overené pred
  začiatkom aj na konci uzavretia).
- Žiadny existujúci súbor sa pri uzavretí nemenil (overené
  porovnaním md5 s baseline pred začiatkom práce).
- Testovacia sada: 199 testov, všetky prechádzajú.
- Papierové obchodovanie nebolo spustené.
