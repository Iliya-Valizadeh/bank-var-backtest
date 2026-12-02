"""Shared test data: fake prices in the same long form the Yahoo fetch returns."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from bank_var import prices


def fake_prices(
    days: int = 800, tickers: Sequence[str] = prices.TICKERS, seed: int = 1
) -> pd.DataFrame:
    """Random-walk closes with a quarterly dividend; adj_close is consistent with both."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2015-01-01", periods=days)
    frames = []
    for ticker in tickers:
        close = 50 * np.exp(np.cumsum(rng.normal(0, 0.01, days)))
        dividend = np.zeros(days)
        dividend[60::63] = 0.5
        # Total return each day is (close + dividend) / previous close - 1.
        growth = np.ones(days)
        growth[1:] = (close[1:] + dividend[1:]) / close[:-1]
        adj = close[0] * np.cumprod(growth)
        frames.append(
            pd.DataFrame(
                {
                    "date": dates,
                    "ticker": ticker,
                    "close": close,
                    "adj_close": adj,
                    "dividend": dividend,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def fake_fetch(tickers: Sequence[str], start: str) -> pd.DataFrame:
    return fake_prices(tickers=tickers)


def fake_yields(series: str, start: str, days: int = 800, seed: int = 2) -> pd.DataFrame:
    """A 10-year yield in percent that wanders around 3%, on the same dates as fake_prices."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2015-01-01", periods=days)
    value = np.round(3 + np.cumsum(rng.normal(0, 0.04, days)), 2)
    return pd.DataFrame({"date": dates, "value": value})
