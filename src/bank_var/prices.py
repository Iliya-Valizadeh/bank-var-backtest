"""Daily prices for the six bank stocks, fetched from Yahoo Finance at run time.

Raw prices are not committed. The repo keeps the fetch code, the SHA-256 fingerprint of
the file each run used, and the derived results (ADR 0002).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Sequence
from pathlib import Path

import pandas as pd

TICKERS: tuple[str, ...] = ("RY.TO", "TD.TO", "BNS.TO", "BMO.TO", "CM.TO", "NA.TO")
START = "2010-01-01"
# The fetch stops before this date, so a fresh download covers the same days as the
# published numbers. Moving it forward changes every result.
END = "2026-12-02"
CACHE = Path("data/raw/prices_yahoo.csv")
COLUMNS = ["date", "ticker", "close", "adj_close", "dividend"]

# A one-day move bigger than 25% in one of these stocks is treated as a data error
# until someone shows otherwise. The run stops instead of scoring it.
MAX_ABS_RETURN = 0.25

Fetcher = Callable[[Sequence[str], str], pd.DataFrame]


def fetch_yahoo(
    tickers: Sequence[str] = TICKERS, start: str = START, end: str = END
) -> pd.DataFrame:
    """Download close, adjusted close and dividends for each ticker, in long form.

    `end` is exclusive and fixed (see END), so the window does not slide with the clock.
    """
    import yfinance as yf  # imported here so the tests and the offline demo never need it

    frames = []
    for ticker in tickers:
        raw = yf.Ticker(ticker).history(start=start, end=end, auto_adjust=False, actions=True)
        if raw.empty:
            raise RuntimeError(f"Yahoo returned no rows for {ticker}")
        part = pd.DataFrame(
            {
                "date": pd.DatetimeIndex(raw.index).tz_localize(None).normalize(),
                "ticker": ticker,
                "close": raw["Close"].to_numpy(),
                "adj_close": raw["Adj Close"].to_numpy(),
                "dividend": raw["Dividends"].to_numpy(),
            }
        )
        frames.append(part)
    return pd.concat(frames, ignore_index=True)


def load_prices(
    cache: Path = CACHE, refresh: bool = False, fetch: Fetcher = fetch_yahoo
) -> pd.DataFrame:
    """Read the cached price file, or fetch it first when it is missing or `refresh` is set."""
    if refresh or not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        fetch(TICKERS, START)[COLUMNS].to_csv(cache, index=False)
    frame = pd.read_csv(cache, parse_dates=["date"])
    return frame[COLUMNS]


def fingerprint(path: Path) -> str:
    """SHA-256 of a file, so a result can be tied to the exact prices it used."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_prices(frame: pd.DataFrame) -> None:
    """Stop on duplicate rows or prices that are not positive."""
    dupes = frame.duplicated(["date", "ticker"])
    if dupes.any():
        raise ValueError(f"{int(dupes.sum())} duplicate (date, ticker) rows")
    bad = frame[(frame["close"] <= 0) | (frame["adj_close"] <= 0)]
    if not bad.empty:
        raise ValueError(f"{len(bad)} rows with a price at or below zero")


def wide(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    """One column per ticker, one row per date."""
    return frame.pivot(index="date", columns="ticker", values=column).sort_index()


def asset_returns(frame: pd.DataFrame, dates: pd.Index | None = None) -> tuple[pd.DataFrame, int]:
    """Daily total returns from adjusted closes, on dates where every stock traded.

    With `dates`, only those dates are kept before returns are taken, so each return
    runs from one kept date to the next. Returns the table and the number of dates
    dropped because a stock had no price.
    """
    adj = wide(frame, "adj_close")
    if dates is not None:
        adj = adj.loc[adj.index.isin(dates)]
    returns = adj.pct_change(fill_method=None).iloc[1:]
    complete = returns.dropna()
    dropped = len(returns) - len(complete)
    extreme = complete.abs() > MAX_ABS_RETURN
    if extreme.any().any():
        where = complete[extreme.any(axis=1)].index[0].date()
        raise ValueError(f"a daily move above {MAX_ABS_RETURN:.0%} on {where}; check the data")
    return complete, dropped


def adjustment_gaps(frame: pd.DataFrame, tolerance: float = 0.0005) -> dict[str, int]:
    """Count days where Yahoo's adjusted return differs from one rebuilt from close + dividend.

    This is a self-check, not a second source: both series come from Yahoo. Tolerance is
    a fraction of price (0.0005 is 5 basis points).
    """
    close = wide(frame, "close")
    adj = wide(frame, "adj_close")
    div = wide(frame, "dividend").fillna(0.0)
    rebuilt = (close + div) / close.shift(1) - 1
    reported = adj / adj.shift(1) - 1
    gap = (rebuilt - reported).abs().iloc[1:]
    counts = (gap > tolerance).sum()
    return {str(ticker): int(n) for ticker, n in counts.items()}
