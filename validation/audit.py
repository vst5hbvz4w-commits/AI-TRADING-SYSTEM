#!/usr/bin/env python3
"""validation/audit.py — data audit (plan section 2).

Contents:
  * frequency audit of the raw XAU/USD file (quarterly / monthly /
    transitional / daily eras, gaps, duplicates, NaN, non-positive
    prices, High/Low consistency) — recomputed from the raw file;
  * FX as-of join statistics (from the joined frame);
  * Stooq EUR/USD vs ECB reference rates (1999-2026):
      (a) levels — median ratio, IQR (type 7), percentiles, Theil-Sen
          trend + 95 % CI from the residual moving-block bootstrap
          (block 20 days, 10 000 reps, centred residuals);
      (b) daily log returns — Pearson correlation, mean |deviation| in
          percentage points, share of days above 0.5 pp;
      (c) days above 2 pp, listed individually;
      coverage and gaps.
  * Gold vs LBMA: NO second source is available (see module docstring of
    the report / LBMA section).  The comparison functions are implemented
    and unit-tested on synthetic data, but with no LBMA file the gold
    criteria 2a/2b/2c are reported as NEDOSTATOCNE DOKAZY (insufficient
    evidence, blocking) — nothing is invented.

Theil-Sen + residual block bootstrap is implemented in the C helper
``theil_sen_boot.c`` (compiled on demand with gcc -O2); the Python
wrapper ``theil_sen_bootstrap`` below drives it.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

from validation.common import PROJECT_ROOT, SEED

C_SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "theil_sen_boot.c")
C_BINARY = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "theil_sen_boot")


def _ensure_theil_sen_binary() -> str:
    """Compile the C helper if missing or older than its source."""
    need = True
    if os.path.exists(C_BINARY) and os.path.exists(C_SOURCE):
        need = os.path.getmtime(C_BINARY) < os.path.getmtime(C_SOURCE)
    if need:
        proc = subprocess.run(
            ["gcc", "-O2", "-o", C_BINARY, C_SOURCE, "-lm"],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"failed to compile theil_sen_boot.c:\n{proc.stderr}"
            )
    return C_BINARY


def theil_sen_bootstrap(y, block: int = 20, reps: int = 10000,
                        seed: int = SEED) -> dict:
    """Theil-Sen slope + 95 % CI from the residual moving-block bootstrap.

    Exactly the procedure from plan section 2, step 3:
      beta  = median of pairwise slopes (y_j - y_i)/(j-i), t = 1..n
      alpha = median(y_t - beta*t)
      eps_t = y_t - (alpha + beta*t); eps^c = eps - mean(eps)
      per replicate: resample eps^c in moving blocks of ``block`` days,
      y*_t = alpha + beta*t + eps^c*_t, recompute the Theil-Sen slope.
      95 % CI = 2.5th / 97.5th percentile of the ``reps`` slopes.
    Returns dict(beta, alpha, ci_low, ci_high, slopes).
    """
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n < 3:
        raise ValueError("need at least 3 observations")
    binary = _ensure_theil_sen_binary()
    with tempfile.TemporaryDirectory() as tmp:
        in_path = os.path.join(tmp, "y.txt")
        out_path = os.path.join(tmp, "out.txt")
        np.savetxt(in_path, y, fmt="%.17g")
        proc = subprocess.run(
            [binary, in_path, out_path, str(block), str(reps), str(seed)],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"theil_sen_boot failed: {proc.stderr.strip()}"
            )
        with open(out_path, encoding="utf-8") as handle:
            lines = handle.read().strip().split("\n")
    beta, alpha = (float(v) for v in lines[0].split())
    slopes = np.array([float(v) for v in lines[1:]], dtype=float)
    if len(slopes) != reps:
        raise RuntimeError(
            f"theil_sen_boot returned {len(slopes)} slopes, expected {reps}"
        )
    return {
        "beta": float(beta),
        "alpha": float(alpha),
        "ci_low": float(np.percentile(slopes, 2.5)),
        "ci_high": float(np.percentile(slopes, 97.5)),
        "slopes": slopes,
    }


def theil_sen_point(y) -> tuple[float, float]:
    """Point estimate only (beta, alpha) via the C helper (1 replicate)."""
    out = theil_sen_bootstrap(np.asarray(y, dtype=float), block=20, reps=1)
    return out["beta"], out["alpha"]


# ---------------------------------------------------------------------------
# Frequency audit of the raw XAU/USD file
# ---------------------------------------------------------------------------

def frequency_audit(path: str) -> dict:
    """Recompute the frequency audit from the raw Stooq XAU/USD file."""
    raw = pd.read_csv(path)
    dates = pd.to_datetime(raw["Date"])
    order = np.argsort(dates.to_numpy())
    dates = dates.iloc[order].reset_index(drop=True)
    vals = raw.iloc[order].reset_index(drop=True)
    gaps = dates.diff().dt.days.to_numpy(dtype=float)[1:]
    out: dict = {
        "n_rows": int(len(dates)),
        "first": str(dates.iloc[0].date()),
        "last": str(dates.iloc[-1].date()),
        "n_duplicate_dates": int(dates.duplicated().sum()),
        "n_unparseable_dates": int(pd.to_datetime(
            raw["Date"], errors="coerce").isna().sum()),
    }
    for col in ["Open", "High", "Low", "Close"]:
        series = pd.to_numeric(vals[col], errors="coerce")
        out[f"nan_{col}"] = int(series.isna().sum())
        out[f"nonpositive_{col}"] = int((series <= 0).sum())
    out["high_below_low"] = int(
        (pd.to_numeric(vals["High"], errors="coerce")
         < pd.to_numeric(vals["Low"], errors="coerce")).sum())
    out["high_below_open_close"] = int(
        ((pd.to_numeric(vals["High"], errors="coerce")
          < pd.to_numeric(vals["Open"], errors="coerce"))
         | (pd.to_numeric(vals["High"], errors="coerce")
            < pd.to_numeric(vals["Close"], errors="coerce"))).sum())
    out["low_above_open_close"] = int(
        ((pd.to_numeric(vals["Low"], errors="coerce")
          > pd.to_numeric(vals["Open"], errors="coerce"))
         | (pd.to_numeric(vals["Low"], errors="coerce")
            > pd.to_numeric(vals["Close"], errors="coerce"))).sum())

    def era_stats(row_mask, gap_mask):
        g = gaps[gap_mask]
        if len(g) == 0:
            return {"n_rows": int(row_mask.sum()),
                    "median_gap": None, "max_gap": None}
        return {
            "n_rows": int(row_mask.sum()),
            "median_gap": float(np.median(g)),
            "max_gap": float(np.max(g)),
        }

    years = dates.dt.year.to_numpy()
    # gaps[i] is the gap between dates[i] and dates[i+1]; assign by the
    # later date's year.
    gap_years = years[1:]
    out["era_1793_1967"] = era_stats(years <= 1967, gap_years <= 1967)
    out["era_1968"] = era_stats(years == 1968, gap_years == 1968)
    out["era_1969"] = era_stats(years == 1969, gap_years == 1969)
    daily_mask = gap_years >= 1970
    out["era_1970_2026"] = era_stats(years >= 1970, daily_mask)
    daily_gaps = gaps[daily_mask]
    out["daily_gap_counts"] = {
        int(g): int((daily_gaps == g).sum())
        for g in np.unique(daily_gaps)
    }
    out["daily_max_gap"] = float(np.max(daily_gaps)) if len(daily_gaps) else None
    long_gaps = [
        (str(dates.iloc[i + 1].date()), int(gaps[i]))
        for i in np.where(daily_mask)[0]
        if gaps[i] > 3
    ]
    out["daily_gaps_over_3d"] = long_gaps
    out["daily_gaps_over_6d"] = [g for g in long_gaps if g[1] > 6]
    return out


# ---------------------------------------------------------------------------
# EUR/USD: Stooq vs ECB reference rates
# ---------------------------------------------------------------------------

def load_ecb_reference(path: str | None = None) -> pd.DataFrame:
    """ECB euro foreign exchange reference rates (EUR/USD, daily)."""
    if path is None:
        path = os.path.join(PROJECT_ROOT, "data", "ecb_eurusd_reference.csv")
    df = pd.read_csv(path)
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").drop_duplicates(subset=["Date"])
    return df.set_index("Date")[["eurusd_ecb"]].astype(float)


def load_stooq_eurusd(path: str | None = None) -> pd.DataFrame:
    """Stooq EUR/USD daily closes."""
    if path is None:
        path = os.path.join(PROJECT_ROOT, "data", "eurusd_daily.csv")
    raw = pd.read_csv(path)
    raw["Date"] = pd.to_datetime(raw["Date"])
    raw = raw.sort_values("Date").drop_duplicates(subset=["Date"])
    return raw.set_index("Date")[["Close"]].rename(
        columns={"Close": "eurusd_stooq"}).astype(float)


def compare_fx_sources(stooq: pd.DataFrame, ecb: pd.DataFrame,
                       block: int = 20, reps: int = 10000,
                       seed: int = SEED) -> dict:
    """Compare Stooq EUR/USD closes with ECB reference rates (plan 2a/2b/2c).

    (a) ratio Stooq/ECB per overlapping day: median, IQR (type 7),
        percentiles 1/99, Theil-Sen slope per year + 95 % CI from the
        residual moving-block bootstrap.
    (b) daily log returns of both series: Pearson correlation, mean
        |deviation| in percentage points, share of days above 0.5 pp.
    (c) days with |return difference| above 2 pp, listed individually.
    """
    joined = stooq.join(ecb, how="inner")
    ratio = (joined["eurusd_stooq"] / joined["eurusd_ecb"]).to_numpy(float)
    ts = theil_sen_bootstrap(ratio, block=block, reps=reps, seed=seed)
    slope_per_year = ts["beta"] * 365.25
    ci_per_year = (ts["ci_low"] * 365.25, ts["ci_high"] * 365.25)

    log_stooq = np.log(joined["eurusd_stooq"].to_numpy(float))
    log_ecb = np.log(joined["eurusd_ecb"].to_numpy(float))
    ret_s = np.diff(log_stooq) * 100.0  # in percent
    ret_e = np.diff(log_ecb) * 100.0
    diff = ret_s - ret_e  # percentage points
    corr = float(np.corrcoef(ret_s, ret_e)[0, 1])
    mean_abs = float(np.mean(np.abs(diff)))
    share_over_05 = float(np.mean(np.abs(diff) > 0.5))

    big_idx = np.where(np.abs(diff) > 2.0)[0]
    big_days = [
        {
            "date": str(joined.index[i + 1].date()),
            "ret_stooq_pct": float(ret_s[i]),
            "ret_ecb_pct": float(ret_e[i]),
            "diff_pp": float(diff[i]),
            "stooq": float(joined["eurusd_stooq"].iloc[i + 1]),
            "ecb": float(joined["eurusd_ecb"].iloc[i + 1]),
        }
        for i in big_idx
    ]
    return {
        "n_overlap": int(len(joined)),
        "first": str(joined.index.min().date()),
        "last": str(joined.index.max().date()),
        "n_stooq_only": int(len(stooq) - len(joined)),
        "n_ecb_only": int(len(ecb) - len(joined)),
        "ratio_median": float(np.median(ratio)),
        "ratio_q1": float(np.percentile(ratio, 25)),
        "ratio_q3": float(np.percentile(ratio, 75)),
        "ratio_iqr": float(np.percentile(ratio, 75) - np.percentile(ratio, 25)),
        "ratio_p1": float(np.percentile(ratio, 1)),
        "ratio_p99": float(np.percentile(ratio, 99)),
        "theil_sen_beta_per_day": float(ts["beta"]),
        "theil_sen_alpha": float(ts["alpha"]),
        "slope_pct_per_year": float(slope_per_year * 100.0),
        "slope_ci_pct_per_year": (float(ci_per_year[0] * 100.0),
                                  float(ci_per_year[1] * 100.0)),
        "corr_log_returns": corr,
        "mean_abs_dev_pp": mean_abs,
        "share_over_0_5pp": share_over_05,
        "n_over_2pp": int(len(big_days)),
        "big_days": big_days,
    }


def gold_lbma_unavailable() -> dict:
    """Gold second-source comparison: no LBMA data exists.

    FRED series GOLDAMGBD228NLBM was discontinued in January 2022 (404);
    LBMA moved its historical tables behind the Members' Portal (login +
    IBA licence, which we do not have); the World Gold Council removed
    historical LBMA data on 18 March 2025 at IBA's request.  No LBMA file
    was found anywhere under ~/workspace (find -iname '*lbma*' is empty).
    The comparison functions exist and are unit-tested on synthetic data,
    but with no second source the gold criteria 2a/2b/2c are reported as
    NEDOSTATOCNE DOKAZY (insufficient evidence, blocking) — nothing is
    invented or substituted.
    """
    return {
        "available": False,
        "reason": (
            "LBMA Gold Price (AM fixing) second source is unavailable: "
            "FRED GOLDAMGBD228NLBM discontinued January 2022 (404); "
            "LBMA historical tables moved to the Members' Portal "
            "(login + IBA licence, no account); World Gold Council "
            "removed historical LBMA data on 18 March 2025 at IBA's "
            "request; no LBMA file exists under ~/workspace."
        ),
        "criteria_2a_2b_2c": "NEDOSTATOCNE DOKAZY",
    }
