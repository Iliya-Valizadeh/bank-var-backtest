"""Rebuild the study's headline numbers from the daily losses that are saved in the repo."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "study"))
FOLDER = ROOT / "reports" / "study"

import score  # noqa: E402
import summary  # noqa: E402


@pytest.fixture(scope="module")
def saved() -> tuple[pd.DataFrame, dict[str, Any]]:
    daily = pd.read_csv(FOLDER / "daily_loss_var99.csv", index_col=0, parse_dates=True)
    return daily, json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))


def test_the_test_years_are_the_locked_ones(saved: tuple[pd.DataFrame, dict[str, Any]]) -> None:
    daily, res = saved
    assert res["practice"] is False
    assert daily.index[0].year == 2010 and str(daily.index[-1].date()) == "2026-10-30"
    assert len(daily) == res["days"]


@pytest.mark.parametrize("rival", ["garch1000", "gjrx2000"])
def test_both_tests_rebuild(saved: tuple[pd.DataFrame, dict[str, Any]], rival: str) -> None:
    daily, res = saved
    want = res["tests"][rival]
    change = 100 * (daily["challenger"].mean() / daily[rival].mean() - 1)
    assert change == pytest.approx(want["loss_change_percent"], abs=0.005)
    d = (daily["challenger"] - daily[rival]).to_numpy()
    assert score.nw_t(d, 22)[1] == pytest.approx(want["t"], abs=0.02)
    low, high = score.block_ci(d, daily[rival].to_numpy())
    assert [low, high] == pytest.approx(want["interval"], abs=0.02)


def test_the_published_numbers_come_from_the_results() -> None:
    saved_text = (FOLDER / "summary.json").read_text(encoding="utf-8")
    assert summary.summarize(FOLDER) == json.loads(saved_text)
