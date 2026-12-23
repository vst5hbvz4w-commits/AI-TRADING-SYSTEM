#!/usr/bin/env python3
"""data_loader.py (Phase 2).

Load daily OHLC price data (spot XAU/USD from Stooq) and daily EUR/USD
closes, validate them and merge on date.

Validation rules:
- Required columns must be present.
- Dates must parse; rows are sorted ascending by date; duplicate dates are
  removed (first occurrence kept).
- No missing values in price columns.
- All prices must be > 0 and High >= Open/Close, Low <= Open/Close.

No data is downloaded here: the CSV files are expected to exist already
(they are downloaded separately). No network access, no API keys.
"""

from __future__ import annotations

import pandas as pd

PRICE_COLUMNS = ["Open", "High", "Low", "Close"]


def _prepare_frame(df: pd.DataFrame, required: list[str], label: str) -> pd.DataFrame:
    """Parse dates, sort, dedupe and validate a raw CSV frame."""
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{label}: missing required columns: {missing}")

    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    if df["Date"].isna().any():
        bad = int(df["Date"].isna().sum())
        raise ValueError(f"{label}: {bad} row(s) with unparseable Date")

    df = df.sort_values("Date")
    n_dup = int(df.duplicated(subset=["Date"]).sum())
    if n_dup:
        df = df.drop_duplicates(subset=["Date"], keep="first")

    for col in required:
        if col == "Date":
            continue
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            bad = int(df[col].isna().sum())
            raise ValueError(f"{label}: {bad} missing/non-numeric value(s) in {col}")
        if (df[col] <= 0).any():
            bad = int((df[col] <= 0).sum())
            raise ValueError(f"{label}: {bad} non-positive value(s) in {col}")

    df = df.set_index("Date")
    df.index.name = "Date"
    return df


def load_prices(path: str) -> pd.DataFrame:
    """Load a daily OHLC CSV (Stooq format: Date, Open, High, Low, Close).

    Returns a DataFrame indexed by date (ascending), columns Open/High/Low/
    Close as float. Raises ValueError on invalid data.
    """
    raw = pd.read_csv(path)
    df = _prepare_frame(raw, ["Date"] + PRICE_COLUMNS, f"prices {path}")
    if (df["High"] < df["Low"]).any():
        bad = int((df["High"] < df["Low"]).sum())
        raise ValueError(f"prices {path}: {bad} row(s) with High < Low")
    if (df["High"] < df["Open"]).any() or (df["High"] < df["Close"]).any():
        raise ValueError(f"prices {path}: High below Open or Close in some row(s)")
    if (df["Low"] > df["Open"]).any() or (df["Low"] > df["Close"]).any():
        raise ValueError(f"prices {path}: Low above Open or Close in some row(s)")
    return df[PRICE_COLUMNS].astype(float)


def load_fx(path: str) -> pd.DataFrame:
    """Load a daily EUR/USD closes CSV (Stooq format, at least Date, Close).

    EUR/USD is quoted as USD per 1 EUR. Returns a DataFrame indexed by date
    with a single column ``eurusd``.
    """
    raw = pd.read_csv(path)
    df = _prepare_frame(raw, ["Date", "Close"], f"fx {path}")
    return df[["Close"]].rename(columns={"Close": "eurusd"}).astype(float)


def merge_prices_fx(prices: pd.DataFrame, fx: pd.DataFrame) -> pd.DataFrame:
    """Inner-join price bars with EUR/USD closes on date.

    Only dates present in both series are kept (sorted ascending). Callers
    can compare len() before/after to see how many dates were dropped.

    NOTE: superseded by :func:`merge_prices_fx_asof` — the inner join drops
    price bars whose date has no FX row (e.g. weekends/holidays) and, more
    importantly, it drops XAU dates before any indicator is computed, which
    biases SMA/ATR. Kept for compatibility; the pipeline does NOT use it.
    """
    merged = prices.join(fx, how="inner")
    if merged.empty:
        raise ValueError("merge: no overlapping dates between prices and FX data")
    return merged.sort_index()


def merge_prices_fx_asof(
    prices: pd.DataFrame, fx: pd.DataFrame, max_age_days: int = 10
) -> tuple[pd.DataFrame, dict]:
    """Backward as-of join of EUR/USD closes onto price bars.

    For every price date, use the LAST available PREVIOUS FX close (never a
    future one). A price date is dropped when no usable FX rate exists:
    either it is before the first FX date (``dropped_no_fx``) or the last
    prior FX close is older than ``max_age_days`` calendar days
    (``dropped_stale_fx``). All other left columns are preserved, so the
    function can be applied to a frame that already carries indicators and
    signals.

    Returns ``(merged, stats)`` where ``merged`` is indexed by the price
    date and carries the audit columns ``fx_date`` (date of the FX close
    actually used) and ``fx_age_days`` (its age in calendar days), and
    ``stats`` holds ``n_rows``, ``dropped_no_fx``, ``dropped_stale_fx``,
    ``max_fx_age_days_used`` and ``max_fx_age_days``.
    """
    if max_age_days is None or int(max_age_days) < 0:
        raise ValueError("max_age_days must be a non-negative number of days")
    if prices.empty or fx.empty:
        raise ValueError("merge: empty prices or FX frame")
    prices = prices.sort_index()
    fx = fx.sort_index()

    left = prices.rename_axis("Date").reset_index()
    right = fx.rename_axis("Date").reset_index().rename(
        columns={"Date": "fx_date"}
    )
    merged = pd.merge_asof(
        left,
        right,
        left_on="Date",
        right_on="fx_date",
        direction="backward",
        tolerance=pd.Timedelta(days=int(max_age_days)),
    )

    fx_first = fx.index.min()
    n_no_fx = int((merged["Date"] < fx_first).sum())
    n_missing = int(merged["eurusd"].isna().sum())
    n_stale = n_missing - n_no_fx
    merged["fx_age_days"] = (merged["Date"] - merged["fx_date"]).dt.days

    kept = merged.dropna(subset=["eurusd"]).copy()
    if kept.empty:
        raise ValueError("merge: no price rows with a usable FX rate")
    max_used = int(kept["fx_age_days"].max())
    kept["fx_age_days"] = kept["fx_age_days"].astype(int)
    kept = kept.set_index("Date").sort_index()
    kept.index.name = "Date"

    stats = {
        "n_rows": int(len(kept)),
        "dropped_no_fx": n_no_fx,
        "dropped_stale_fx": n_stale,
        "max_fx_age_days_used": max_used,
        "max_fx_age_days": int(max_age_days),
    }
    return kept, stats


def load_data(prices_path: str, fx_path: str, max_age_days: int = 10) -> pd.DataFrame:
    """Load and merge price and FX data (backward as-of FX join).

    See load_prices / load_fx / merge_prices_fx_asof.
    """
    prices = load_prices(prices_path)
    fx = load_fx(fx_path)
    merged, _stats = merge_prices_fx_asof(prices, fx, max_age_days=max_age_days)
    return merged
