#!/usr/bin/env python3
"""run_permutation_fix.py — UNCONDITIONAL permutation test (fix of the
conditional model from validation report v1) + report v2.

Usage (from the project root):
    python3 run_permutation_fix.py

What it does:
  1. Loads the Phase 2 data pipeline exactly as run_phase2.py does
     and builds the SAME NullModel (validation.stats) — same entry
     sampling, exits, costs, sizing, limits, halt/pause semantics.
  2. Runs the UNCONDITIONAL test: exactly 10 000 attempts, ZERO
     discarded, new fixed seed 20261224. Definitions (pre-registered
     in validation/permutation_unconditional.py): halt before the
     test -> test account stays in cash (return 0 %, Sharpe 0);
     halt during the test -> liquidation, then cash; zero test
     trades -> Sharpe 0, return 0 %.
  3. Computes the unconditional p-values p = (k+1)/(B+1), B = 10 000,
     Bonferroni p_adj (N = 4, robustness N = 7), and the updated
     verdicts 7c / 7e / 7f. All other verdicts are copied unchanged
     from results/phase2_validation_results.json; the decision is
     recomputed from the updated verdicts.
  4. Writes results/phase2_validation_permutation_fix.json
     (deterministic: sort_keys=True, no timestamps).
  5. Generates results/phase2_validation_report_v2.md from the
     ORIGINAL report results/phase2_validation_report.md by targeted
     replacements only (each anchor asserted to occur exactly once,
     except the shared decision paragraph, which occurs twice and
     is replaced in both places). The original report is NEVER
     modified.

Nothing here changes the strategy, its parameters, the costs, or
any other validation result. No paper or live trading.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys

import numpy as np

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from validation.common import (  # noqa: E402
    SEED,
    load_config,
    load_phase2_data,
)
from validation.permutation_unconditional import (  # noqa: E402
    SEED_UNCONDITIONAL,
    bonferroni_p_adj,
    p_value,
    run_unconditional,
    verdict_7c,
    verdict_7e,
    verdict_7f,
)
from validation.stats import NullModel  # noqa: E402

RESULTS_DIR = os.path.join(PROJECT_ROOT, "results")
RUNS = 10000
TARGET_TOTAL_TRADES = 158


def _pct(x: float) -> str:
    """Percent with one decimal, Slovak comma."""
    return f"{x * 100.0:.1f}".replace(".", ",")


def _num(x: float, decimals: int = 4) -> str:
    """Number with Slovak comma."""
    return f"{x:.{decimals}f}".replace(".", ",")


def _fmt_pct_points(x: float) -> str:
    """Percent value with two decimals, Slovak comma."""
    return f"{x * 100.0:.2f}".replace(".", ",")


def _signed(x: float) -> str:
    """Signed number with two decimals, Slovak comma."""
    return f"{x:+.2f}".replace(".", ",")


def load_original_results() -> dict:
    path = os.path.join(RESULTS_DIR, "phase2_validation_results.json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def replace_once(text: str, old: str, new: str, label: str) -> str:
    n = text.count(old)
    assert n == 1, f"anchor {label!r} found {n}x (expected exactly 1)"
    return text.replace(old, new)


def build_report_v2(original: str, ctx: dict) -> str:
    """Targeted replacements only; everything else byte-identical."""
    p = ctx["p_sharpe"]
    p_ret = ctx["p_return"]
    c = ctx["counts"]
    failed7 = [k for k in ("7a", "7b", "7c", "7d", "7e", "7f")
               if ctx["verdicts"][k] != "SPLNENE"]
    failed7_str = "/".join(failed7)
    insufficient = [k for k in ("7a", "7b", "7c", "7d", "7e")
                    if ctx["verdicts"][k] == "NEDOSTATOCNE DOKAZY"]
    insufficient_str = ", ".join(insufficient)

    # --- A1: v2 notice after the intro paragraph ---
    anchor_intro = (
        "Stratégia: long-only SMA(20)/SMA(50) crossover, stop 1,5× ATR(14),\n"
        "riziko 0,25 % na obchod, kapitál 5 000 €, náklady spread 0,35 USD,\n"
        "sklz 0,10 USD, komisia 0. Hranica train/test: 2010-02-02\n"
        "(70 % / 30 % podľa počtu riadkov)."
    )
    notice = (
        "\n\n**VERZIA 2 tohto reportu (oprava permutačného modelu).** "
        "Pôvodný report `results/phase2_validation_report.md` "
        "(commit 96792a92) zostáva nedotknutý. Táto verzia mení LEN "
        "permutačný nulový model v časti 7 (7c, 7e, 7f) a rozhodovaciu "
        "tabuľku: pôvodný test bol PODMIENENÝ (losoval do 10 000 "
        "platných behov a zahodil 57,7 % pokusov), nový test je "
        "NEPODMIENENÝ (presne 10 000 pokusov, 0 zahodených). Všetky "
        "ostatné čísla, verdikty a časti sú prevzaté z v1 reportu bez "
        "zmeny. Nový commit: (doplní sa po pushnutí na GitHub)."
    )
    text = replace_once(original, anchor_intro, anchor_intro + notice,
                        "intro")

    # --- A2/A9: the shared decision paragraph (occurs twice) ---
    old_decision = (
        "**Stratégia je ODMIETNUTÁ, lebo zlyhala v blokujúcich kritériách\n"
        "2a/2b/2c (LBMA referencia nie je dostupná — nedostatočné dôkazy),\n"
        "3a/3b (Sharpe testu 0,34 je pod B&H 0,60 aj pod denným benchmarkom\n"
        "0,60), 5a/5b (test stojí na troch obchodoch a jedna dekáda tvorí\n"
        "50,7 % z G+) a 7a/7b/7c/7d/7e/7f (štatistické dôkazy nestačia:\n"
        "DSR 0,65 < 0,95; p = 0,148; sila 0,35).**"
    )
    assert original.count(old_decision) == 2, (
        f"decision paragraph found {original.count(old_decision)}x, "
        "expected 2")
    new_decision = (
        "**Stratégia je ODMIETNUTÁ, lebo zlyhala v blokujúcich kritériách\n"
        "2a/2b/2c (LBMA referencia nie je dostupná — nedostatočné dôkazy),\n"
        "3a/3b (Sharpe testu 0,34 je pod B&H 0,60 aj pod denným benchmarkom\n"
        "0,60), 5a/5b (test stojí na troch obchodoch a jedna dekáda tvorí\n"
        f"50,7 % z G+) a {failed7_str} (štatistické dôkazy nestačia:\n"
        f"DSR 0,65 < 0,95; nepodmienené p = {_num(p, 3)}; sila 0,35).**"
    )
    text = text.replace(old_decision, new_decision)

    # --- A11: reproducibility — new seed + runner ---
    anchor_seed = "- Pevný seed 20261223 pre všetky RNG (numpy Generator)."
    text = replace_once(
        text, anchor_seed,
        anchor_seed + "\n- Oprava permutačného modelu (v2 reportu): pevný "
        "seed 20261224, spúšťač `python3 run_permutation_fix.py`; "
        "výstupy v `results/phase2_validation_permutation_fix.json` "
        "a v tomto reporte.",
        "seed line")

    # --- A3: section 7c replaced wholesale ---
    start = text.index("### 7c. Permutačný nulový model")
    end = text.index("### 7d. Deflated Sharpe Ratio (DSR)")
    v7c = ctx["verdicts"]["7c"]
    if v7c == "SPLNENE":
        verdict_7c_text = (
            f"- **7c: SPLNENÉ.** Nepodmienené p = {_num(p, 4)} < 0,05 — "
            "Sharpe testu 0,34 je nad "
            f"{_pct(1.0 - ctx['k_sharpe'] / RUNS)} % nepodmieneného "
            "nulového rozdelenia. Spúšťač nízkej sily (c) sa neuplatňuje, "
            "lebo kontrola dosiahla významnosť. Pôvodný spúšťač z v1 "
            "(57,7 % behov pod 90 % cieľa) patril k podmienenému "
            "dizajnu a v nepodmienenom teste sa neuplatňuje — nie je čo "
            "vyhadzovať."
        )
    else:
        verdict_7c_text = (
            f"- **7c: NEDOSTATOČNÉ DÔKAZY.** Nepodmienené p = {_num(p, 4)} "
            "≥ 0,05 — kontrola nedosiahla významnosť A ZÁROVEŇ je "
            "štatistická sila 0,35 pod 0,8 (spúšťač (c)). Pôvodný "
            "spúšťač z v1 (57,7 % behov pod 90 % cieľa) patril "
            "k podmienenému dizajnu; v nepodmienenom teste sa "
            "neuplatňuje, lebo sa nič nevyhadzuje — verdikt vyplýva "
            "zo spúšťača (c), nie zo shortfallu."
        )
    new_7c = (
        "### 7c. Permutačný nulový model — NEPODMIENENÝ test "
        "(presne 10 000 pokusov, 0 zahodených)\n"
        "\n"
        "OPRAVA VOČI V1 REPORU (nezávislá kontrola implementácie "
        "validácie): pôvodný permutačný test bol PODMIENENÝ — losoval, "
        "až kým nebolo 10 000 PLATNÝCH behov (≥ 40 zo 44 testových "
        "obchodov), a zahodil 13 665 z 23 665 pokusov (57,7 %). Behy, "
        "ktoré haltujú už v tréningu (55,4 % pokusov), nemajú žiadne "
        "testové obchody a boli vyhodené — p-hodnota p = 0,1478 bola "
        "preto počítaná len z behov, ktoré prežili tréning bez haltu. "
        "Nový test je NEPODMIENENÝ: presne 10 000 pokusov, 0 "
        "zahodených. Vzorkovanie (náhodné vstupné dni bez náhrady, "
        "cieľ 158 obchodov), výstupy (stop 1,5× ATR alebo SMA exit "
        "signál), náklady, sizing aj limity (halt 8 % do konca, pauza "
        "po dni so stratou ≤ −1 %) sú rovnaké ako v pôvodnom teste; "
        "zmenilo sa LEN pravidlo platnosti. Nový seed 20261224 (iný "
        "než pôvodný 20261223).\n"
        "\n"
        "PRE-REGISTROVANÉ DEFINÍCIE (pred prvým behom):\n"
        "- Halt pred testom (deň haltu < 2010-02-02): testový účet "
        "zostáva v hotovosti — testový výnos 0 %, testový Sharpe 0.\n"
        "- Halt počas testu (deň haltu ≥ 2010-02-02): výsledok sa "
        "započíta do likvidácie (pozícia sa uzavrie na close dňa "
        "haltu, equity sa zmrazí na likvidačnej hodnote) a následne "
        "hotovosť (žiadne ďalšie obchody).\n"
        "- Nulový počet testových obchodov: testový Sharpe = 0 a "
        "testový výnos = 0 % (plochá hotovostná equity, nulový "
        "priemerný výnos). Engine tieto hodnoty vracia sám (overené "
        "unit testami); definícia sa uplatňuje explicitne.\n"
        "\n"
        "| | Hodnota |\n"
        "|---|---|\n"
        f"| Pokusy / zahodené | 10 000 / 0 |\n"
        f"| Zastavené v tréningu (halt pred testom) | "
        f"{c['halted_train']} ({_pct(c['halted_train'] / RUNS)} %) |\n"
        f"| Zastavené v teste (halt počas testu) | "
        f"{c['halted_test']} ({_pct(c['halted_test'] / RUNS)} %) |\n"
        f"| Dokončené bez haltu | "
        f"{c['completed_no_halt']} ({_pct(c['completed_no_halt'] / RUNS)} %) |\n"
        f"| S nulovým počtom testových obchodov | "
        f"{c['zero_test_trades']} ({_pct(c['zero_test_trades'] / RUNS)} %) |\n"
        f"| S < 40 testovými obchodmi | "
        f"{c['lt40_test_trades']} ({_pct(c['lt40_test_trades'] / RUNS)} %) |\n"
        f"| S ≥ 40 testovými obchodmi | "
        f"{c['ge40_test_trades']} ({_pct(c['ge40_test_trades'] / RUNS)} %) |\n"
        f"| p (Sharpe testu ≥ 0,34), p = (k+1)/(B+1), "
        f"k = {ctx['k_sharpe']} | **{_num(p, 4)}** |\n"
        f"| p (výnos testu ≥ +10,17 %), k = {ctx['k_return']} | "
        f"{_num(p_ret, 4)} |\n"
        f"| Nulový model — medián Sharpe testu | "
        f"{_signed(ctx['sharpe_median'])} |\n"
        f"| Nulový model — p95 Sharpe testu | "
        f"{_signed(ctx['sharpe_p95'])} |\n"
        f"| Nulový model — medián výnosu testu | "
        f"{_fmt_pct_points(ctx['return_median'])} % |\n"
        f"| Nulový model — testové obchody: medián / min / max | "
        f"{int(ctx['test_trades_median'])} / {ctx['test_trades_min']} / "
        f"{ctx['test_trades_max']} |\n"
        "\n"
        f"{verdict_7c_text}\n"
        "- Pôvodný PODMIENENÝ výsledok ako diagnostika: p = 0,1478 "
        "(k = 1 477/10 000 platných behov; 23 665 pokusov, 13 665 "
        "zahodených, 57,7 %) — PODMIENENÝ prežitím tréningu bez haltu "
        "a ≥ 40 testovými obchodmi; nesmie sa zamieňať s novým "
        "nepodmieneným výsledkom.\n"
        "- Prečo je nulový model taký „kladný\": náhodné vstupy v býčom "
        "trhu zlata 2010–2026 (B&H Sharpe 0,60) zarábajú samy o sebe. "
        "V nepodmienenom teste je medián Sharpe "
        f"{_signed(ctx['sharpe_median'])}"
        " (väčšina behov haltuje v tréningu a má Sharpe 0); "
        "pozorovaný Sharpe stratégie 0,34 je na "
        f"~{_pct(1.0 - ctx['k_sharpe'] / RUNS)} % nepodmieneného "
        "nulového rozdelenia.\n"
        "\n"
    )
    text = text[:start] + new_7c + text[end:]

    # --- A4: 7e Bonferroni bullet ---
    old_7e = (
        "- Bonferroni: p_adj = min(1; 4 × p) = min(1; 4 × 0,1478) =\n"
        "  **0,5911**. **7e: NESPLNENÉ** (prah p_adj < 0,05).\n"
        "  (p_adj je počítané z tej istej p-hodnoty ako 7c, takže zdieľa\n"
        "  jej výhradu — nulový model je selektovaný na behy, ktoré\n"
        "  dosiahli 40 testových obchodov.)"
    )
    v7e = ctx["verdicts"]["7e"]
    new_7e = (
        f"- Bonferroni: p_adj = min(1; 4 × p) = min(1; 4 × {_num(p, 4)}) =\n"
        f"  **{_num(ctx['p_adj_n4'], 4)}** (robustnosť N = 7: "
        f"{_num(ctx['p_adj_n7'], 4)}). **7e: {v7e}** (prah p_adj < 0,05).\n"
        "  (p_adj je počítané z NOVEJ nepodmienenej p-hodnoty z 7c.)"
    )
    text = replace_once(text, old_7e, new_7e, "7e bullet")

    # --- A5: 7f bullet ---
    old_7f = (
        "- **7f: NEDOSTATOČNÉ DÔKAZY.** Kontroly 7a, 7b a 7c sú označené\n"
        "  ako NEDOSTATOČNÉ DÔKAZY (pozri vyššie); celá časť 7 sa preto\n"
        "  považuje za nesplnenú. Spúšťač (c) bol aplikovaný len na 7b\n"
        "  a 7c (Sharpe); pre 7d rozhodol výlučne prah DSR; pre 7a len\n"
        "  spúšťače (a) a (b)."
    )
    v7f = ctx["verdicts"]["7f"]
    new_7f = (
        f"- **7f: {v7f}.** Kontroly {insufficient_str} sú označené\n"
        "  ako NEDOSTATOČNÉ DÔKAZY (pozri vyššie); celá časť 7 sa preto\n"
        "  považuje za nesplnenú. Spúšťač (c) bol aplikovaný len na 7b\n"
        "  a 7c (Sharpe); pre 7d rozhodol výlučne prah DSR; pre 7a len\n"
        "  spúšťače (a) a (b)."
    )
    text = replace_once(text, old_7f, new_7f, "7f bullet")

    # --- A6: decision-table rows 7c / 7e / 7f ---
    old_row_7c = (
        "| 7c | Permutačný nulový model: p < 0,05 (Sharpe testu), "
        "p = (k+1)/(B+1), B = 10 000 platných behov | blokujúce | "
        "p < 0,05 | **NEDOSTATOČNÉ DÔKAZY** (p = 0,148; 57,7 % behov "
        "pod 90 % cieľa) |"
    )
    if v7c == "SPLNENE":
        new_row_7c = (
            "| 7c | Permutačný nulový model (NEPODMIENENÝ): p < 0,05 "
            "(Sharpe testu), p = (k+1)/(B+1), B = 10 000 pokusov, "
            "0 zahodených | blokujúce | p < 0,05 | "
            f"**SPLNENÉ** (p = {_num(p, 4)}) |"
        )
    else:
        new_row_7c = (
            "| 7c | Permutačný nulový model (NEPODMIENENÝ): p < 0,05 "
            "(Sharpe testu), p = (k+1)/(B+1), B = 10 000 pokusov, "
            "0 zahodených | blokujúce | p < 0,05 | "
            f"**{v7c}** (p = {_num(p, 4)}) |"
        )
    text = replace_once(text, old_row_7c, new_row_7c, "row 7c")
    old_row_7e = (
        "| 7e | Bonferroni upravená p-hodnota p_adj < 0,05 (N = 4) | "
        "blokujúce | p_adj < 0,05 | **NESPLNENÉ** (p_adj 0,59) |"
    )
    new_row_7e = (
        "| 7e | Bonferroni upravená p-hodnota p_adj < 0,05 (N = 4) | "
        "blokujúce | p_adj < 0,05 | "
        f"**{v7e}** (p_adj {_num(ctx['p_adj_n4'], 2)}) |"
    )
    text = replace_once(text, old_row_7e, new_row_7e, "row 7e")
    old_row_7f = (
        "| 7f | Žiadna štatistická kontrola v časti 7 nie je označená "
        "ako NEDOSTATOČNÉ DÔKAZY | blokujúce | 0 takých | "
        "**NEDOSTATOČNÉ DÔKAZY** (7a, 7b, 7c) |"
    )
    new_row_7f = (
        "| 7f | Žiadna štatistická kontrola v časti 7 nie je označená "
        "ako NEDOSTATOČNÉ DÔKAZY | blokujúce | 0 takých | "
        f"**{v7f}** ({insufficient_str}) |"
    )
    text = replace_once(text, old_row_7f, new_row_7f, "row 7f")

    # --- A7: summary line under the table ---
    old_summary = (
        "Zhrnutie: blokujúce kritériá — splnených 10 (1a, 1b, 1c, 2d, 4a, 4b,\n"
        "4c, 5d, 6a, 8b), nesplnených alebo s nedostatočnými dôkazmi 13\n"
        "(2a, 2b, 2c, 3a, 3b, 5a, 5b, 7a, 7b, 7c, 7d, 7e, 7f). Varovania —\n"
        "splnené 3 zo 4 (4d, 5c, 6b), nesplnené 1 (3c)."
    )
    blocking = ["1a", "1b", "1c", "2a", "2b", "2c", "2d", "3a", "3b",
                "4a", "4b", "4c", "5a", "5b", "5d", "6a", "7a", "7b",
                "7c", "7d", "7e", "7f", "8b"]
    passed = [k for k in blocking if ctx["verdicts"].get(k) == "SPLNENE"]
    failed = [k for k in blocking if ctx["verdicts"].get(k) != "SPLNENE"]
    new_summary = (
        f"Zhrnutie: blokujúce kritériá — splnených {len(passed)} "
        f"({', '.join(passed)}), nesplnených alebo s nedostatočnými "
        f"dôkazmi {len(failed)} ({', '.join(failed)}). Varovania — "
        "splnené 3 zo 4 (4d, 5c, 6b), nesplnené 1 (3c)."
    )
    text = replace_once(text, old_summary, new_summary, "summary")

    # --- A8: deviations — append item 8 ---
    anchor_dev7 = (
        "Na verdikty chyba nemala vplyv (CAGR sa v žiadnom kritériu\n"
        "   nepoužíva)."
    )
    dev8 = (
        "\n\n8. **Oprava permutačného modelu (v2 reportu).** Nezávislá "
        "kontrola implementácie validácie odhalila, že pôvodný "
        "permutačný test bol PODMIENENÝ: losoval do 10 000 platných "
        "behov (≥ 40 zo 44 testových obchodov) a zahodil 13 665 "
        "z 23 665 pokusov (57,7 %). Plán v2.1.3 tento dizajn "
        "predpisoval (pravidlá platnosti v časti 7, bod (c)); "
        "nezávislá kontrola ho označila za zásadný problém, lebo "
        "p-hodnota bola počítaná len z behov, ktoré prežili tréning "
        "bez haltu. Oprava: nový NEPODMIENENÝ test (presne 10 000 "
        "pokusov, 0 zahodených, nový seed 20261224) s pre-registrovanými "
        "definíciami (halt pred testom = hotovosť, halt počas testu = "
        "likvidácia + hotovosť, Sharpe pri 0 obchodoch = 0). "
        "Podstata kritéria 7c (p < 0,05) sa nemení; mení sa len "
        "nulový model. Pôvodné podmienené p = 0,1478 zostáva "
        "v reporte ako označená diagnostika."
    )
    text = replace_once(text, anchor_dev7, anchor_dev7 + dev8,
                        "deviations item 7")

    # --- A9: conclusion sentence about p ---
    old_concl = (
        "a ktorý je štatisticky nerozlíšiteľný od náhody (p = 0,148;\n"
        "DSR 0,65; sila 0,35; 95 % CI výnosu [−1,87 %; +27,34 %])."
    )
    if p < 0.05:
        new_concl = (
            "a ktorého Sharpe je štatisticky odlíšiteľný od náhodného "
            f"načasovania vstupov (nepodmienené p = {_num(p, 4)}), ale "
            "DSR 0,65 < 0,95, sila 0,35 a 95 % CI výnosu "
            "[−1,87 %; +27,34 %] ukazujú, že dôkazy o stabilnej výhode "
            "nestačia."
        )
    else:
        new_concl = (
            "a ktorý je štatisticky nerozlíšiteľný od náhody "
            f"(nepodmienené p = {_num(p, 4)};\n"
            "DSR 0,65; sila 0,35; 95 % CI výnosu [−1,87 %; +27,34 %])."
        )
    text = replace_once(text, old_concl, new_concl, "conclusion sentence")

    # --- A10: artifacts — append the new files ---
    anchor_art = (
        "- Nový kód: `validation/` (balík), `run_validation.py` (spúšťač),\n"
        "  `tests/test_validation_engine.py`, `tests/test_validation_audit.py`,\n"
        "  `tests/test_validation_stats.py`."
    )
    text = replace_once(
        text, anchor_art,
        anchor_art + "\n- Oprava permutačného modelu (v2 reportu): "
        "`validation/permutation_unconditional.py`, "
        "`run_permutation_fix.py`, "
        "`tests/test_validation_permutation_fix.py`, "
        "`results/phase2_validation_permutation_fix.json`, "
        "`results/phase2_validation_report_v2.md` (tento report).",
        "artifacts")

    return text


def to_jsonable(obj):
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


def main() -> int:
    print("[1] loading config + data ...", flush=True)
    config = load_config()
    data, boundary_idx, info = load_phase2_data(config)
    print(f"    rows={len(data)} boundary={boundary_idx} "
          f"({info['boundary_date']})", flush=True)

    original = load_original_results()
    null_orig = original["stats"]["null_model"]
    obs_sharpe = float(null_orig["observed_sharpe"])
    obs_return = float(null_orig["observed_return"])
    power = float(original["stats"]["dsr"]["power"]["power"])
    print(f"[2] observed test Sharpe={obs_sharpe:.6f} "
          f"return={obs_return:.6f} power={power:.4f}", flush=True)

    print(f"[3] unconditional permutation test: {RUNS} runs, "
          f"seed {SEED_UNCONDITIONAL} ...", flush=True)
    null = NullModel(data, config)
    res = run_unconditional(null, TARGET_TOTAL_TRADES, boundary_idx,
                            runs=RUNS, seed=SEED_UNCONDITIONAL)
    sharpes = res["sharpes"]
    returns = res["returns"]
    k_sharpe = int(np.sum(sharpes >= obs_sharpe))
    k_return = int(np.sum(returns >= obs_return))
    p_sharpe = p_value(k_sharpe, RUNS)
    p_return = p_value(k_return, RUNS)
    p_adj_n4 = bonferroni_p_adj(p_sharpe, 4)
    p_adj_n7 = bonferroni_p_adj(p_sharpe, 7)
    print(f"    counts={res['counts']}", flush=True)
    print(f"    k_sharpe={k_sharpe} p_sharpe={p_sharpe:.6f} "
          f"k_return={k_return} p_return={p_return:.6f}", flush=True)
    print(f"    p_adj N=4: {p_adj_n4:.6f}  N=7: {p_adj_n7:.6f}", flush=True)

    print("[4] verdicts 7c / 7e / 7f + decision ...", flush=True)
    verdicts = dict(original["verdicts"])
    verdicts["7c"] = verdict_7c(p_sharpe, power)
    verdicts["7e"] = verdict_7e(p_adj_n4)
    verdicts["7f"] = verdict_7f(
        {k: verdicts[k] for k in ("7a", "7b", "7c", "7d", "7e")})
    blocking = ["1a", "1b", "1c", "2a", "2b", "2c", "2d", "3a", "3b",
                "4a", "4b", "4c", "5a", "5b", "5d", "6a", "7a", "7b",
                "7c", "7d", "7e", "7f", "8b"]
    warnings = ["3c", "4d", "5c", "6b"]
    failed_blocking = [k for k in blocking if verdicts.get(k) != "SPLNENE"]
    failed_warnings = [k for k in warnings if verdicts.get(k) != "SPLNENE"]
    decision = ("SCHVALENA NA DALSI KROK" if not failed_blocking
                else "ODMIETNUTA")
    print(f"    7c={verdicts['7c']} 7e={verdicts['7e']} "
          f"7f={verdicts['7f']} decision={decision}", flush=True)

    out = {
        "plan": "results/phase2_validation_plan_v2_1_3.md",
        "fix": ("unconditional permutation test: exactly 10000 attempts, "
                "0 discarded; halt before test = cash, halt during test "
                "= liquidation + cash, Sharpe at 0 trades = 0"),
        "seed": SEED_UNCONDITIONAL,
        "seed_original_conditional": SEED,
        "python": "3.12.3",
        "libraries": original.get("libraries"),
        "inputs_sha256": original.get("inputs_sha256"),
        "data_info": original.get("data_info"),
        "observed_sharpe": obs_sharpe,
        "observed_return": obs_return,
        "power": power,
        "unconditional": {
            "runs": RUNS,
            "discarded": 0,
            "counts": res["counts"],
            "shares": res["shares"],
            "test_trades_median": res["test_trades_median"],
            "test_trades_min": res["test_trades_min"],
            "test_trades_max": res["test_trades_max"],
            "test_trades_mean": res["test_trades_mean"],
            "sharpe_median": res["sharpe_median"],
            "sharpe_mean": res["sharpe_mean"],
            "sharpe_p95": res["sharpe_p95"],
            "sharpe_min": res["sharpe_min"],
            "sharpe_max": res["sharpe_max"],
            "return_median": res["return_median"],
            "return_mean": res["return_mean"],
            "return_p95": res["return_p95"],
            "return_min": res["return_min"],
            "return_max": res["return_max"],
            "k_sharpe": k_sharpe,
            "k_return": k_return,
            "p_sharpe": p_sharpe,
            "p_return": p_return,
            "p_adj_bonferroni_n4": p_adj_n4,
            "p_adj_bonferroni_n7": p_adj_n7,
        },
        "conditional_diagnostic": {
            "label": ("CONDITIONAL — conditioned on surviving training "
                      "without a halt and on >= 40 test trades; NOT the "
                      "result of the unconditional test"),
            "attempts": null_orig["attempts"],
            "valid": null_orig["valid"],
            "discarded": null_orig["discarded"],
            "discarded_share": null_orig["discarded_share"],
            "k_sharpe": null_orig["k_sharpe"],
            "k_return": null_orig["k_return"],
            "p_sharpe": null_orig["p_sharpe"],
            "p_return": null_orig["p_return"],
            "p_adj_bonferroni_n4": original["stats"]["dsr"][
                "p_adj_bonferroni_n4"],
        },
        "dsr_unchanged": original["stats"]["dsr"]["dsr_n4"]["dsr"],
        "verdicts": verdicts,
        "decision": {
            "verdict": decision,
            "failed_blocking": failed_blocking,
            "failed_warnings": failed_warnings,
        },
    }
    json_path = os.path.join(RESULTS_DIR,
                             "phase2_validation_permutation_fix.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(to_jsonable(out), fh, indent=2, ensure_ascii=False,
                  sort_keys=True)
    print("results written to", json_path, flush=True)

    print("[5] generating report v2 ...", flush=True)
    report_path = os.path.join(RESULTS_DIR,
                               "phase2_validation_report.md")
    with open(report_path, encoding="utf-8") as fh:
        original_report = fh.read()
    ctx = {
        "p_sharpe": p_sharpe,
        "p_return": p_return,
        "k_sharpe": k_sharpe,
        "k_return": k_return,
        "p_adj_n4": p_adj_n4,
        "p_adj_n7": p_adj_n7,
        "counts": res["counts"],
        "sharpe_median": res["sharpe_median"],
        "sharpe_p95": res["sharpe_p95"],
        "return_median": res["return_median"],
        "test_trades_median": res["test_trades_median"],
        "test_trades_min": res["test_trades_min"],
        "test_trades_max": res["test_trades_max"],
        "verdicts": verdicts,
    }
    report_v2 = build_report_v2(original_report, ctx)
    report_v2_path = os.path.join(
        RESULTS_DIR, "phase2_validation_report_v2.md")
    with open(report_v2_path, "w", encoding="utf-8") as fh:
        fh.write(report_v2)
    print("report v2 written to", report_v2_path, flush=True)
    print("decision:", decision, "| failed blocking:", failed_blocking,
          "| failed warnings:", failed_warnings, flush=True)
    for k in ("7c", "7e", "7f"):
        print(f"  {k}: {verdicts[k]}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
