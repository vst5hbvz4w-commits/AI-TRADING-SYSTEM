#!/usr/bin/env python3
"""swap.py (Phase 3) — overnight financing (swap) for spot FX positions.

A spot FX position held overnight is financed at the overnight
interest-rate differential of the two currencies. This module is
ADDITIVE: the reference backtest (no swap) is untouched, and the swap
is a separate daily financing leg that is added to / subtracted from
the equity for every night a position is held.

Model (real rates):
  daily swap (EUR) = direction * size_eur
                     * (r_eur_pct - r_usd_pct) / 100
                     * nights / 360
  - direction: +1 long EUR/USD, -1 short EUR/USD.
  - size_eur: position notional in EUR.
  - r_eur_pct / r_usd_pct: overnight rates in percent p.a.
    (e.g. 2.0 means 2 % p.a.).
  - nights: calendar days between the close of day t and the close of
    the next trading day (1 normally, 3 over a weekend, more over
    holidays). The weekend is therefore charged once, as 3 nights,
    not as a separate "triple Wednesday" rule.
  - Day count ACT/360 (the FX market convention).

Sign: a long EUR/USD position RECEIVES the EUR rate and PAYS the USD
rate. When the EUR rate is lower than the USD rate the long position
pays the differential (negative swap); when it is higher, the long
position earns it. A short position is the exact mirror image.

What is REAL DATA and what is a MODEL ASSUMPTION:
- REAL: the two rate series (ECB deposit facility rate, daily, from
  the ECB Data Portal; effective federal funds rate, daily, from
  FRED). Both are overnight rates and cover the whole backtest
  period 1999-01-04 – 2026-12-23. Rates are used as-of: the rate in
  force at the close of day t (last known value <= date t,
  forward-filled over weekends/holidays and past the last observed
  date).
- MODEL ASSUMPTION: the two policy/market overnight rates are used as
  a proxy for the broker's swap rates. A real retail broker adds a
  markup to the differential (it pays the client less than the
  differential and charges more). The BASE variant uses the PURE
  differential with NO broker margin (margin = 0), which is the
  optimistic case for the trader; the sensitivity analysis (constant
  differentials, long pays 0/1/2/3 % p.a.) shows how the result moves
  when the effective cost is higher, which also bounds the effect of
  a broker margin.
- MODEL ASSUMPTION: ACT/360 day count and calendar-day nights
  (weekend = 3 nights). No triple-Wednesday rule: the calendar-day
  count already charges the weekend once.
- MODEL ASSUMPTION: the swap is charged at the close of day t for
  the night t -> t+1, only while the position is still open after
  the close (a position liquidated by a drawdown halt at the close
  of day t pays no further overnight financing).

Limitations of the swap model (vs. a real retail broker):
- Calendar nights vs. broker practice: the model charges every night
  by calendar days between closes (ACT/360, weekend = 3 nights). A
  real retail broker uses the triple-swap rule — usually on Wednesday
  (with some brokers on Friday) 3 nights are charged at once because
  of the weekend T+2 settlement, other nights 1. The weekly total is
  7 nights in both cases, but the day-by-day split differs, and the
  triple-swap day depends on the broker and the pair. The model
  therefore captures the weekly total correctly, but not the daily
  split.
- Pure differential, no broker margin: the model uses the pure
  difference of the overnight rates (ECB DFR vs. Fed EFFR) with no
  broker margin. A real retail broker adds a margin to the
  differential (it pays the client less than the differential and
  charges more) and often a fixed spread in pips. The base variant
  (margin = 0) is the optimistic case; the sensitivity analysis
  (constant differentials 0–3 % p.a.) bounds the effect of higher
  costs.
- Overnight rates are not tom-next swap rates: DFR and EFFR are
  overnight rates, not the broker's actual tom-next swap rates,
  which additionally reflect liquidity, funding and the broker's own
  pricing, so they can differ from the policy-rate differential.
- Timing simplifications: the model does not account for intraday
  rate changes, holidays at the value date, or the broker's fixed
  rollover time (e.g. 17:00 EST) — the swap is charged at the daily
  close for the night into the next trading day.

Conclusion: the swap variant is a realistic approximation, not the
broker's exact cost — the direction and the order of magnitude are
right, the exact euros are not guaranteed.

The swap NEVER changes signals, entries or exits (those depend on
price, not on equity). It changes the equity, and therefore the size
of LATER positions (sizing uses the equity at the signal close) and
the limit evaluation (drawdown / daily loss are computed from the
equity). That is the correct behaviour: financing really does change
the account.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DAY_COUNT_DENOMINATOR = 360.0


def load_rate_series(path: str) -> pd.Series:
    """Load a daily rate series (percent p.a.) from a CSV file.

    The file has ``#`` comment lines (source header) and columns
    ``date,rate``. Returns a Series indexed by date (Timestamp),
    sorted, without duplicates. Values are percent p.a. (2.0 = 2 %).
    """
    df = pd.read_csv(path, comment="#", parse_dates=["date"])
    if "rate" not in df.columns:
        raise ValueError(f"{path}: missing 'rate' column")
    series = df.drop_duplicates("date").set_index("date")["rate"].astype(float)
    series = series.sort_index()
    if series.isna().any():
        raise ValueError(f"{path}: rate series contains NaN values")
    return series


def daily_swap_eur(
    direction: int,
    size_eur: float,
    r_eur_pct: float,
    r_usd_pct: float,
    nights: int,
) -> float:
    """Overnight financing in EUR for one night-block of ``nights`` nights.

    Long EUR/USD receives the EUR rate and pays the USD rate; short is
    the mirror image. ``r_*_pct`` are percent p.a.; day count ACT/360.
    """
    return (
        float(direction)
        * float(size_eur)
        * (float(r_eur_pct) - float(r_usd_pct))
        / 100.0
        * float(nights)
        / DAY_COUNT_DENOMINATOR
    )


def nights_between(date_from, date_to) -> int:
    """Calendar days between two dates (1 normally, 3 over a weekend)."""
    return int((pd.Timestamp(date_to) - pd.Timestamp(date_from)).days)


def attribute_swap_legs(trades, swap_legs):
    """Attribute each swap leg to the trade that was open after its close.

    A leg dated day ``t`` belongs to the trade with
    ``entry_date <= t < exit_date``: a position entered at the open
    of its entry date pays its first leg at that day's close, and its
    last leg is charged at the close of the day before its exit date.
    A position liquidated by a drawdown halt at the close of day ``t``
    pays no leg for that day (the halt happens before the swap is
    charged), and a position closed at the open of day ``x`` pays its
    last leg at the close of day ``x-1`` — so the half-open interval
    is exact for every exit reason (stop, target, signal, halt,
    end_of_data). The engine holds at most one position at a time,
    so a leg matches at most one trade.

    ``trades`` is the trades DataFrame from ``backtest_eurusd`` (needs
    ``entry_date`` and ``exit_date``); ``swap_legs`` is the list of leg
    dicts from the same run (needs ``date`` and ``swap_eur``).

    Returns ``(per_trade_swap, unattributed)`` where ``per_trade_swap``
    is a ``pd.Series`` indexed like ``trades`` with the swap total per
    trade in EUR (0.0 for trades with no legs) and ``unattributed``
    is the list of legs that matched zero or more than one trade
    (empty in a correct run). Legs are never estimated or split: an
    unattributed leg is reported, not assigned.
    """
    if trades is None or len(trades) == 0:
        return pd.Series(dtype=float), list(swap_legs or [])
    entry = pd.to_datetime(trades["entry_date"]).to_numpy()
    exitd = pd.to_datetime(trades["exit_date"]).to_numpy()
    per_trade = pd.Series(0.0, index=trades.index, dtype=float)
    unattributed: list = []
    for leg in swap_legs or []:
        leg_date = pd.Timestamp(leg["date"])
        matches = np.where((entry <= leg_date) & (leg_date < exitd))[0]
        if len(matches) == 1:
            per_trade.iloc[matches[0]] += float(leg["swap_eur"])
        else:
            unattributed.append(leg)
    return per_trade, unattributed


def swap_limitations_md(include_sensitivity: bool = True) -> list[str]:
    """Markdown lines for the 'Obmedzenia modelu swapu' subsection.

    The same text is used in the swap sections of both Phase 3
    reports (SMA strategy and mean reversion), so the limitation is
    documented identically in both. ``include_sensitivity`` controls
    the last sentence of the margin bullet: the SMA report contains
    a sensitivity analysis (constant differentials 0–3 % p.a.), the
    mean-reversion report does not, so it states instead that real
    holding costs would be higher than modelled.
    """
    if include_sensitivity:
        margin_tail = (
            "Citlivostná analýza (konštantný diferenciál 0–3 % p.a.) "
            "ohraničuje efekt vyšších nákladov."
        )
    else:
        margin_tail = (
            "Reálne náklady na držanie by preto boli vyššie než "
            "modelované."
        )
    return [
        "### Obmedzenia modelu swapu",
        "",
        "Swap variant je realistická aproximácia, nie presný náklad brokera:",
        "",
        "- Kalendárne noci vs. prax brokera: model účtuje každú noc "
        "podľa kalendárnych dní medzi zatvoreniami (ACT/360, víkend = "
        "3 noci). Reálny retailový broker používa pravidlo trojitého "
        "swapu — zvyčajne v stredu (u niektorých brokerov v piatok) sa "
        "účtujú 3 noci naraz kvôli víkendovému vysporiadaniu T+2, "
        "ostatné noci po 1. Súčet za celý týždeň je v oboch prípadoch "
        "7 nocí, ale rozdelenie po dňoch sa líši a deň trojitého swapu "
        "závisí od brokera a od menového páru. Model preto správne "
        "zachytáva týždenný súčet, ale nie denné rozdelenie.",
        "- Čistý diferenciál bez marže: model používa čistý rozdiel "
        "overnight sadzieb (ECB DFR vs. Fed EFFR) bez marže brokera. "
        "Reálny retailový broker k diferenciálu pridáva maržu — "
        "klientovi platí menej, než je diferenciál, a účtuje viac — a "
        "často aj fixný spread v pipoch. Základný variant (marža = 0) "
        "je optimistický prípad. " + margin_tail,
        "- Overnight sadzby nie sú tom-next swapové sadzby: DFR a EFFR "
        "sú overnight sadzby, nie skutočné tom-next swapové sadzby "
        "brokera. Tie navyše odrážajú likviditu, funding a vlastné "
        "ocenenie brokera, takže sa od diferenciálu policy sadzieb "
        "môžu líšiť.",
        "- Zjednodušenia časovania: model neúčtuje zmeny sadzieb počas "
        "dňa, sviatky pri value-date ani pevný čas rolloveru brokera "
        "(napr. 17:00 EST) — swap sa účtuje pri dennom close za noc do "
        "ďalšieho obchodného dňa.",
        "",
        "Záver: swap variant je realistická aproximácia — smer a rádová "
        "veľkosť nákladov sú správne, presné eurá nie sú zaručené.",
        "",
    ]


class SwapProvider:
    """Provides (r_eur_pct, r_usd_pct) as-of a date.

    Two modes:
    - "real": two daily rate Series (ECB deposit facility rate and
      effective federal funds rate). Lookup is as-of: the last known
      value on or before the date (forward-filled over weekends,
      holidays and past the last observed date).
    - "constant": a constant differential ``diff_pct`` that the LONG
      side pays (r_eur - r_usd = -diff_pct). Used for the sensitivity
      analysis. diff_pct = 0 means no swap at all.
    """

    def __init__(
        self,
        eur_rates: pd.Series | None = None,
        usd_rates: pd.Series | None = None,
        constant_diff_pct: float | None = None,
    ):
        if constant_diff_pct is not None:
            self.mode = "constant"
            self.diff_pct = float(constant_diff_pct)
            self.eur_rates = None
            self.usd_rates = None
            return
        if eur_rates is None or usd_rates is None:
            raise ValueError(
                "SwapProvider: pass eur_rates and usd_rates, or "
                "constant_diff_pct"
            )
        self.mode = "real"
        self.diff_pct = None
        self.eur_rates = eur_rates.sort_index()
        self.usd_rates = usd_rates.sort_index()

    @classmethod
    def from_files(cls, eur_path: str, usd_path: str) -> "SwapProvider":
        """Build a 'real' provider from two rate CSV files."""
        return cls(
            eur_rates=load_rate_series(eur_path),
            usd_rates=load_rate_series(usd_path),
        )

    @classmethod
    def constant(cls, diff_pct: float) -> "SwapProvider":
        """Build a 'constant' provider: long pays ``diff_pct`` % p.a."""
        return cls(constant_diff_pct=float(diff_pct))

    def _asof(self, series: pd.Series, date) -> float:
        """Last known rate on or before ``date`` (forward-fill)."""
        stamp = pd.Timestamp(date)
        idx = series.index.searchsorted(stamp, side="right") - 1
        if idx < 0:
            raise ValueError(f"SwapProvider: no rate known on or before {stamp.date()}")
        return float(series.iloc[idx])

    def rates_for(self, date) -> tuple[float, float]:
        """(r_eur_pct, r_usd_pct) in force at ``date``."""
        if self.mode == "constant":
            return 0.0, float(self.diff_pct)
        return (
            self._asof(self.eur_rates, date),
            self._asof(self.usd_rates, date),
        )

    def describe(self) -> str:
        """One-line description for the report."""
        if self.mode == "constant":
            return (
                f"konštantný modelový diferenciál: long platí "
                f"{self.diff_pct:.2f} % p.a. (r_eur − r_usd = "
                f"{-self.diff_pct:.2f} % p.a.)"
            )
        return (
            "reálne sadzby: ECB deposit facility rate (ECB Data Portal, "
            "FM.D.U2.EUR.4F.KR.DFR.LEV) a effective federal funds rate "
            "(FRED, DFF); denné, % p.a., as-of (forward-fill)"
        )
