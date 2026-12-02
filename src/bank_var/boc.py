"""Government of Canada bond yields from the Bank of Canada Valet API.

Valet is free and needs no key: https://www.bankofcanada.ca/valet/docs
The parser is adapted from household-credit-stress (same author, MIT license).
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd

VALET_URL = "https://www.bankofcanada.ca/valet/observations/{series}/json?start_date={start}"

# The yield on the Government of Canada 10-year benchmark bond, in percent, daily.
GOC_10Y = "BD.CDN.10YR.DQ.YLD"
START = "2009-12-01"
CACHE = Path("data/raw/yields_boc.csv")

YieldFetcher = Callable[[str, str], pd.DataFrame]


def parse_observations(payload: dict[str, Any], series: str) -> pd.DataFrame:
    """Turn a Valet JSON reply into rows of (date, value), skipping blank values."""
    rows = []
    for obs in payload.get("observations", []):
        cell = obs.get(series)
        if not cell or cell.get("v") in (None, ""):
            continue
        rows.append({"date": pd.Timestamp(obs["d"]), "value": float(cell["v"])})
    if not rows:
        raise ValueError(f"Valet returned no values for {series}")
    return pd.DataFrame(rows).sort_values("date", ignore_index=True)


def get_bytes(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "bank-var-backtest"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        body: bytes = reply.read()
    return body


def fetch_series(series: str = GOC_10Y, start: str = START) -> pd.DataFrame:
    """Download one Valet series from `start` to the latest value."""
    raw = get_bytes(VALET_URL.format(series=series, start=start))
    return parse_observations(json.loads(raw), series)


def load_yields(
    cache: Path = CACHE, refresh: bool = False, fetch: YieldFetcher = fetch_series
) -> pd.Series:
    """The 10-year yield in percent, indexed by date, from the cache or a fresh fetch."""
    if refresh or not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        fetch(GOC_10Y, START).to_csv(cache, index=False)
    frame = pd.read_csv(cache, parse_dates=["date"])
    if frame["date"].duplicated().any():
        raise ValueError("duplicate dates in the yield file")
    return frame.set_index("date")["value"].sort_index().rename("yield_pct")
