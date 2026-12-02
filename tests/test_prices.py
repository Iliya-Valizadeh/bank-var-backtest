from __future__ import annotations

import hashlib
import sys
import types
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from conftest import fake_prices

from bank_var import prices


def test_check_prices_stops_on_duplicates_and_bad_prices() -> None:
    frame = fake_prices(days=20, tickers=["A", "B"])
    prices.check_prices(frame)
    with pytest.raises(ValueError, match="duplicate"):
        prices.check_prices(pd.concat([frame, frame.iloc[[0]]]))
    bad = frame.copy()
    bad.loc[3, "close"] = 0.0
    with pytest.raises(ValueError, match="at or below zero"):
        prices.check_prices(bad)


def test_asset_returns_drop_days_with_a_missing_price() -> None:
    frame = fake_prices(days=30, tickers=["A", "B"])
    missing_day = frame["date"].iloc[10]
    frame = frame[~((frame["ticker"] == "B") & (frame["date"] == missing_day))]
    returns, dropped = prices.asset_returns(frame)
    # The missing price breaks the return on that day and the day after.
    assert dropped == 2
    assert len(returns) == 29 - 2
    assert not returns.isna().any().any()


def test_asset_returns_stop_on_an_extreme_move() -> None:
    frame = fake_prices(days=30, tickers=["A", "B"])
    frame.loc[(frame["ticker"] == "A") & (frame.index % 30 == 15), "adj_close"] *= 1.5
    with pytest.raises(ValueError, match="daily move"):
        prices.asset_returns(frame)


def test_adjustment_gaps_zero_when_consistent_and_flag_a_bad_price() -> None:
    frame = fake_prices(days=200, tickers=["A", "B"])
    assert prices.adjustment_gaps(frame) == {"A": 0, "B": 0}
    row = frame.index[(frame["ticker"] == "A")][100]
    frame.loc[row, "adj_close"] *= 1.01
    # One wrong adjusted price spoils two daily returns: into it and out of it.
    assert prices.adjustment_gaps(frame) == {"A": 2, "B": 0}


def test_load_prices_uses_the_cache_until_refresh(tmp_path: Path) -> None:
    calls: list[int] = []

    def fetch(tickers: Sequence[str], start: str) -> pd.DataFrame:
        calls.append(1)
        return fake_prices(days=10, tickers=tickers)

    cache = tmp_path / "raw" / "prices.csv"
    first = prices.load_prices(cache, fetch=fetch)
    second = prices.load_prices(cache, fetch=fetch)
    prices.load_prices(cache, refresh=True, fetch=fetch)
    assert len(calls) == 2
    assert list(first.columns) == prices.COLUMNS
    pd.testing.assert_frame_equal(first, second)


def test_fingerprint_is_sha256(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    path.write_bytes(b"a,b\n1,2\n")
    assert prices.fingerprint(path) == hashlib.sha256(b"a,b\n1,2\n").hexdigest()


class _FakeTicker:
    def __init__(self, ticker: str) -> None:
        self.ticker = ticker

    def history(self, **kwargs: Any) -> pd.DataFrame:
        if self.ticker == "EMPTY":
            return pd.DataFrame()
        idx = pd.date_range("2020-01-02", periods=3, freq="B", tz="America/Toronto")
        return pd.DataFrame(
            {
                "Close": [10.0, 11.0, 12.0],
                "Adj Close": [9.0, 10.0, 11.0],
                "Dividends": [0.0, 0.1, 0.0],
            },
            index=idx,
        )


def test_fetch_yahoo_reshapes_and_drops_time_zone(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = types.ModuleType("yfinance")
    fake.Ticker = _FakeTicker  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "yfinance", fake)
    out = prices.fetch_yahoo(["A", "B"], "2020-01-01")
    assert list(out.columns) == prices.COLUMNS
    assert len(out) == 6
    assert out["date"].dt.tz is None
    assert np.isclose(out["dividend"].sum(), 0.2)
    with pytest.raises(RuntimeError, match="no rows"):
        prices.fetch_yahoo(["EMPTY"], "2020-01-01")
