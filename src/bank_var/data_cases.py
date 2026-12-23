"""Price windows with known planted errors, to score anything that checks data quality.

Each case is 60 trading days of six real series. Most cases get one planted error of a
known kind, series and date. The rest are left alone, and half of those cover real market
crashes, where a careless checker raises false alarms.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DAYS = 60
SERIES = ("RY", "SPY", "GLD", "DBC", "USDCAD", "GOC10Y")
KINDS = ("missing_days", "stale_price", "bad_tick", "wrong_unit", "day_late")
# Windows that hold real one-day moves large enough to look like mistakes.
CRASHES = {
    "tune": ("2009-02-17", "2015-08-10"),
    "test": ("2008-09-02", "2010-04-20", "2011-07-15", "2020-02-14", "2022-02-15", "2026-01-05"),
}


@dataclass(frozen=True)
class Error:
    """One planted or reported error. `date` is the first bad day."""

    series: str
    kind: str
    date: str


@dataclass(frozen=True)
class Case:
    """A window of prices, a second source for the US dollar, and what was planted."""

    name: str
    prices: pd.DataFrame
    second: pd.Series
    planted: tuple[Error, ...]


def _sd(prices: pd.Series) -> float:
    moves = prices.pct_change(fill_method=None).dropna()
    return float(moves.std())


def plant(prices: pd.DataFrame, kind: str, rng: np.random.Generator) -> tuple[pd.DataFrame, Error]:
    """Return a copy with one error in it, and the description of that error."""
    out = prices.copy()
    series = "USDCAD" if kind == "day_late" else str(rng.choice(SERIES))
    at = int(rng.integers(12, DAYS - 14))
    column = out[series].to_numpy(dtype=float).copy()
    if kind == "missing_days":
        column[at : at + int(rng.integers(1, 4))] = np.nan
    elif kind == "stale_price":
        # The price stops moving for a week: day `at` repeats the day before it.
        column[at : at + int(rng.integers(4, 8))] = column[at - 1]
    elif kind == "bad_tick":
        size = float(rng.uniform(4, 8)) * _sd(prices[series]) * float(rng.choice([-1, 1]))
        column[at] *= 1 + size
    elif kind == "wrong_unit":
        column[at:] *= float(rng.choice([0.01, 0.1, 1.35, 10.0]))
    elif kind == "day_late":
        column[1:] = column[:-1].copy()
        at = 1
    else:
        raise ValueError(f"unknown kind {kind}")
    out[series] = column
    return out, Error(series, kind, str(prices.index[at].date()))


def make_cases(
    table: pd.DataFrame, second: pd.Series, per_kind: int, calm: int, crashes: str, seed: int
) -> list[Case]:
    """Build cases from random windows, with `per_kind` cases of each planted error."""
    rng = np.random.default_rng(seed)
    usable = table.index[table.index >= second.index[0]]
    first = int(table.index.searchsorted(usable[0]))
    cases = []
    plan = [k for k in KINDS for _ in range(per_kind)] + ["clean"] * calm
    for i, kind in enumerate(plan):
        start = int(rng.integers(first, len(table) - DAYS))
        window = table.iloc[start : start + DAYS]
        planted: tuple[Error, ...] = ()
        if kind != "clean":
            window, error = plant(window, kind, rng)
            planted = (error,)
        cases.append(Case(f"{i:02d}_{kind}", window, second.reindex(window.index), planted))
    for i, day in enumerate(CRASHES[crashes]):
        start = int(table.index.searchsorted(pd.Timestamp(day)))
        window = table.iloc[start : start + DAYS]
        cases.append(Case(f"crash_{i}_{day}", window, second.reindex(window.index), ()))
    order = rng.permutation(len(cases))
    return [cases[i] for i in order]


def matches(found: Error, truth: Error, index: pd.DatetimeIndex, slack: int = 2) -> bool:
    """Same series, same kind, and within `slack` trading days. A late series has no date."""
    if (found.series, found.kind) != (truth.series, truth.kind):
        return False
    if truth.kind == "day_late":
        return True
    try:
        day = pd.Timestamp(found.date)
    except ValueError:
        return False
    gap = int(index.searchsorted(day)) - int(index.searchsorted(pd.Timestamp(truth.date)))
    return abs(gap) <= slack


def score(cases: list[Case], reports: list[list[Error]]) -> dict[str, float | int]:
    """Errors found, false alarms, and how many clean windows were left alone."""
    planted = found = false = quiet = clean = 0
    for case, report in zip(cases, reports, strict=True):
        index = pd.DatetimeIndex(case.prices.index)
        hits = [e for e in report if any(matches(e, t, index) for t in case.planted)]
        planted += len(case.planted)
        found += min(len(hits), len(case.planted))
        false += len(report) - len(hits)
        if not case.planted:
            clean += 1
            quiet += not report
    return {
        "cases": len(cases),
        "planted": planted,
        "found": found,
        "false_alarms": false,
        "clean_windows": clean,
        "clean_windows_left_alone": quiet,
    }
