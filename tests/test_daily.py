"""Checks for the challenger's daily run: no look-ahead, saved files that work, honest gaps."""

import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "study"))

import daily  # noqa: E402
import daily_check  # noqa: E402
import daily_publish  # noqa: E402
from test_study import garch_path  # noqa: E402

DAYS = 1300


@pytest.fixture(scope="module")
def world() -> tuple[pd.Series, pd.Series, pd.Series]:
    """A made-up book, a made-up stock market and a made-up VIX on the same days."""
    index = pd.bdate_range("2019-01-01", periods=DAYS, name="date")
    book, market = (pd.Series(garch_path(DAYS, s), index=index) for s in (5, 6))
    vix = 16 * np.sqrt((market**2).ewm(alpha=0.05).mean())
    return book, market, vix


def table(world: tuple[pd.Series, pd.Series, pd.Series], days: int) -> pd.DataFrame:
    book, market, vix = (x.iloc[:days] for x in world)
    out: pd.DataFrame = daily.build({"book": book}, {"book": "stocks"}, market, vix)
    return out


def test_later_days_never_change_an_earlier_row(
    world: tuple[pd.Series, pd.Series, pd.Series],
) -> None:
    short, full = table(world, DAYS - 40), table(world, DAYS)
    pd.testing.assert_frame_equal(short, full.iloc[: len(short)])


def test_a_row_does_not_know_its_own_return(world: tuple[pd.Series, pd.Series, pd.Series]) -> None:
    book, market, vix = world
    crash = book.copy()
    crash.iloc[-1] = -25.0
    a = table((book, market, vix), DAYS).iloc[-1].drop("ret")
    b = table((crash, market, vix), DAYS).iloc[-1].drop("ret")
    assert a.equals(b)


def test_the_saved_models_read_every_input_they_need(
    world: tuple[pd.Series, pd.Series, pd.Series],
) -> None:
    models = daily.Saved()
    t = table(world, DAYS)
    assert set(models.about["columns"]) <= set(t.columns)
    sd = models.predict(t.tail(50))
    assert sd.shape == (50, 3)
    # Three models that learned the same thing should be close on an ordinary series.
    assert np.all(sd > 0)
    assert np.all(sd.max(axis=1) / sd.min(axis=1) < 2)


def test_the_past_in_the_file_was_forecast_by_the_saved_models() -> None:
    """The last year of history.csv came from the models that are in the folder now."""
    old = daily.past()
    year = old.index[-1].year
    assert daily.Saved().about["learned_through"] == f"{year - 1}-12-31"
    recent = old[old.index.year == year]
    assert np.isfinite(recent[list(daily.MEMBERS)].to_numpy()).all()


def test_no_forecast_when_the_newest_close_is_missing() -> None:
    old = daily.past()
    day = old.index[-1] + pd.offsets.BDay(1)
    book = pd.Series([0.001], index=[day])
    late = pd.Series([15.0], index=[old.index[-1]])
    with pytest.raises(ValueError, match="no close"):
        daily.forecast(book, pd.Series([0.1], index=[day]), late)


def test_the_check_counts_breaches_and_compares_losses() -> None:
    rng = np.random.default_rng(3)
    ret = rng.standard_normal(4000)
    out = daily_check.compare(
        ret, {"challenger": np.full(4000, -2.326), "live_model": np.full(4000, -4.0)}
    )
    assert out["challenger"]["breaches"] == int((ret < -2.326).sum())
    assert out["live_model"]["breaches"] == int((ret < -4.0).sum())
    # The right line for a normal return is 2.326, so the wide one must cost more.
    assert out["challenger_loss_vs_live_model_percent"] < 0
    assert out["range_95_percent"][1] < 0


def test_nothing_is_published_from_old_prices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The price source can miss the last close overnight, so the day is skipped."""
    old = daily.past()
    index = pd.bdate_range(end="2026-12-22", periods=30, name="date")
    prices = pd.DataFrame({"date": index, "ticker": "SPY", "adj_close": 1.0})
    monkeypatch.setattr(daily_publish, "OUT", tmp_path / "challenger.csv")
    monkeypatch.setattr(daily_publish.live, "fetch_book", lambda fetch: old.ret.iloc[-30:] / 100)
    monkeypatch.setattr(daily_publish.prices, "fetch_yahoo", lambda *a: prices)
    daily_publish.main(datetime(2026, 12, 23, 6, 17, tzinfo=daily_publish.live.TORONTO))
    daily_publish.main(datetime(2026, 12, 23, 12, 0, tzinfo=daily_publish.live.TORONTO))
    assert not (tmp_path / "challenger.csv").exists()
