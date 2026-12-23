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
    """
    merged = prices.join(fx, how="inner")
    if merged.empty:
        raise ValueError("merge: no overlapping dates between prices and FX data")
    return merged.sort_index()


def load_data(prices_path: str, fx_path: str) -> pd.DataFrame:
    """Load and merge price and FX data. See load_prices / load_fx / merge."""
    prices = load_prices(prices_path)
    fx = load_fx(fx_path)
    return merge_prices_fx(prices, fx)
