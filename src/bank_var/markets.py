"""Prices for the other asset classes in the multi-asset book, in Canadian dollars.

US stocks (SPY), gold (GLD), a commodity futures fund (DBC), the US dollar and the euro.
Funds stand in for futures because their adjusted prices have no jumps when a contract
is rolled. Currencies come from the Federal Reserve, because Yahoo's daily currency
prices turned out to be a day late (ADR 0006). Everything is fetched at run time and
nothing is committed. This book has its own dates and files: it starts in 2006 so the
2008 crisis is in the test, and the two older books keep their published numbers.
"""

from __future__ import annotations

import io
import time
import urllib.request
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from bank_var import boc, bonds, prices

RAW = Path("data/raw")
FUND_FILE, STOCK_FILE = "markets_funds.csv", "markets_bank_stocks.csv"
US_FUNDS = {"us_stocks": "SPY", "gold": "GLD", "commodities": "DBC"}  # priced in US dollars
FX = ("usd", "eur")
# Federal Reserve noon rates: Canadian dollars per US dollar, and US dollars per euro.
FED_USD, FED_EUR = "DEXCAUS", "DEXUSEU"
FED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
# Two other sources for the same US dollar rate, used only to check the first.
BOC_USD, YAHOO_USD = "FXUSDCAD", "CAD=X"
# The commodity fund started trading on 2006-02-03. END is exclusive and fixed.
START, END = "2006-02-06", "2026-12-19"
# A currency move above this in one day is treated as a bad tick, not a market move.
MAX_FX_MOVE = 0.05


def fetch_window(tickers: Sequence[str], start: str) -> pd.DataFrame:
    """Yahoo prices up to this book's own end date."""
    return prices.fetch_yahoo(tickers, start, END)


def parse_fed(text: str) -> pd.DataFrame:
    """Rows of (date, value) from a FRED csv. Holidays are blank and are dropped."""
    table = pd.read_csv(io.StringIO(text))
    table.columns = pd.Index(["date", "value"])
    table["date"] = pd.to_datetime(table["date"])
    table["value"] = pd.to_numeric(table["value"], errors="coerce")
    return table.dropna().reset_index(drop=True)


def fetch_fed(series: str, start: str) -> pd.DataFrame:
    """One Federal Reserve daily exchange rate series, through FRED.

    FRED drops some requests, so a failed one is tried again after a short wait.
    """
    url = f"{FED_URL}?id={series}&cosd={start}"
    request = urllib.request.Request(url, headers={"Accept": "text/csv,*/*"})
    for wait in (2, 5, 10, 0):
        try:
            with urllib.request.urlopen(request, timeout=20) as reply:
                return parse_fed(reply.read().decode("utf-8"))
        except OSError:
            if not wait:
                raise
            time.sleep(wait)
    raise RuntimeError("unreachable")


def load_prices(
    tickers: Sequence[str], cache: Path, refresh: bool = False, fetch: prices.Fetcher = fetch_window
) -> pd.DataFrame:
    """Read a cached price file, or fetch it first when missing or `refresh` is set."""
    if refresh or not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        fetch(tickers, START)[prices.COLUMNS].to_csv(cache, index=False)
    return pd.read_csv(cache, parse_dates=["date"])[prices.COLUMNS]


def load_series(
    series: str, cache: Path, refresh: bool = False, fetch: boc.YieldFetcher = boc.fetch_series
) -> pd.Series:
    """One daily series up to this book's end date, from the cache or a fetch."""
    if refresh or not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        table = fetch(series, START)
        table[table["date"] < pd.Timestamp(END)].to_csv(cache, index=False)
    return pd.read_csv(cache, parse_dates=["date"]).set_index("date")["value"]


def move_match(ours: pd.Series, other: pd.Series, days_late: int = 0) -> float:
    """Correlation of daily moves, after pulling `other` back by `days_late` days."""
    both = pd.concat([ours, other], axis=1, keys=["a", "b"], sort=True).dropna()
    moves = both.pct_change(fill_method=None).iloc[1:]
    return round(float(moves["a"].corr(moves["b"].shift(-days_late))), 3)


def cad_levels(funds: pd.DataFrame, usd: pd.Series, eur_in_usd: pd.Series) -> pd.DataFrame:
    """One column per asset, in Canadian dollars, on days where every series has a price.

    A US fund is worth its US price times the exchange rate, so its return carries the
    currency move too. Holding US dollars or euros earns only the currency move.
    """
    table = prices.wide(funds, "adj_close").join(usd.rename("usd"), how="inner")
    table = table.join((eur_in_usd * usd).rename("eur"), how="inner").dropna()
    out = {name: table[ticker] * table["usd"] for name, ticker in US_FUNDS.items()}
    return pd.DataFrame(out | {name: table[name] for name in FX})


def asset_returns(
    stocks: pd.DataFrame, yields: pd.Series, levels: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Daily returns of the seven assets on the days when every market has a price.

    The common days are picked first and returns are taken between them, so a day when
    one market was shut is rolled into the next return and never lost.
    """
    banks = prices.wide(stocks, "adj_close").dropna()
    filled = yields.reindex(yields.index.union(banks.index)).ffill(limit=5)
    days = banks.index.intersection(levels.index).intersection(filled.dropna().index)
    bank_book = banks.loc[days].pct_change(fill_method=None).iloc[1:].mean(axis=1)
    other = levels.loc[days].pct_change(fill_method=None).iloc[1:]
    bond = bonds.bond_returns(filled.loc[days])
    table = pd.DataFrame({"bank_stocks": bank_book, "bond": bond}).join(other)
    bad_fx = table[list(FX)].abs() > MAX_FX_MOVE
    bad = table.drop(columns=list(FX)).abs() > prices.MAX_ABS_RETURN
    if bad_fx.any().any() or bad.any().any():
        where = table.index[bad_fx.any(axis=1) | bad.any(axis=1)][0].date()
        raise ValueError(f"a daily move above the limit on {where}; check the data")
    info = {
        "common_days": len(days),
        "bank_stock_days_without_other_markets": len(banks.index.difference(days)),
    }
    return table, info
