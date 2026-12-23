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

The swap NEVER changes signals, entries or exits (those depend on
price, not on equity). It changes the equity, and therefore the size
of LATER positions (sizing uses the equity at the signal close) and
the limit evaluation (drawdown / daily loss are computed from the
equity). That is the correct behaviour: financing really does change
the account.
"""

from __future__ import annotations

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
