from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from conftest import fake_prices

from bank_var import gaps, live, markets, prices
from bank_var.multi_asset import WEIGHTS

EVENING = datetime(2026, 12, 22, 18, 45, tzinfo=live.TORONTO)


def _book(days: int = 520) -> pd.Series:
    rng = np.random.default_rng(4)
    index = pd.bdate_range(end="2026-12-22", periods=days)
    return pd.Series(rng.normal(0, 0.01, days), index=index, name="multi_asset")


def test_market_hours_follow_toronto_time() -> None:
    zone = live.TORONTO
    assert not live.market_is_open(datetime(2026, 12, 22, 9, 29, tzinfo=zone))
    assert live.market_is_open(datetime(2026, 12, 22, 9, 30, tzinfo=zone))
    assert live.market_is_open(datetime(2026, 12, 22, 16, 29, tzinfo=zone))
    assert not live.market_is_open(EVENING)
    assert not live.market_is_open(datetime(2026, 12, 26, 12, 0, tzinfo=zone))  # a Saturday


def test_nothing_is_published_while_the_market_is_open(tmp_path: Path) -> None:
    noon = datetime(2026, 12, 22, 12, 0, tzinfo=live.TORONTO)
    assert live.update(_book(), noon, tmp_path) == {"added": False, "published": 0}
    assert not (tmp_path / "forecasts.csv").exists()


def test_no_line_for_a_day_that_has_already_started(tmp_path: Path) -> None:
    """The price source can miss the last close overnight. That must not date a line back."""
    zone = live.TORONTO
    old = _book().iloc[:-1]  # prices stop on Monday the 21st
    for late in (EVENING, datetime(2026, 12, 23, 6, 17, tzinfo=zone)):
        assert live.update(old, late, tmp_path) == {"added": False, "published": 0}
    assert not (tmp_path / "forecasts.csv").exists()
    # Before the open on the 22nd the same prices are the newest ones, so the line is fine.
    assert live.update(old, datetime(2026, 12, 22, 6, 17, tzinfo=zone), tmp_path)["added"]


def test_a_published_line_never_changes(tmp_path: Path) -> None:
    book = _book()
    assert live.update(book, EVENING, tmp_path)["added"]
    first = (tmp_path / "forecasts.csv").read_text(encoding="utf-8")
    # The data source corrects an old price: the line that is already out stays as it was.
    fixed = book.copy()
    fixed.iloc[-3] = -0.2
    assert not live.update(fixed, EVENING, tmp_path)["added"]
    assert (tmp_path / "forecasts.csv").read_text(encoding="utf-8") == first


def test_the_forecast_is_scored_on_the_next_trading_day_only(tmp_path: Path) -> None:
    book = _book()
    live.update(book, EVENING, tmp_path)
    crash = pd.Series([-0.30], index=[pd.Timestamp("2026-12-23")])
    longer = pd.concat([book, crash]).rename("multi_asset")
    noon = datetime(2026, 12, 24, 12, 0, tzinfo=live.TORONTO)
    board = live.update(longer, noon, tmp_path)
    assert (board["published"], board["scored"], board["beaten"]) == (1, 1, 1)
    assert not board["enough_days_to_judge"]
    text = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "| 2026-12-23 | -30.00% | no |" in text
    assert (tmp_path / "live.png").stat().st_size > 0


def test_verdict_waits_for_a_full_basel_year() -> None:
    row = {"day": "x", "beaten": False, "simple_beaten": False}
    assert "kupiec_p" not in live.scoreboard([row] * 249)
    assert "kupiec_p" in live.scoreboard([row] * 250)


def test_live_book_carries_a_late_rate_and_stops_on_a_real_gap() -> None:
    stocks = fake_prices(days=40)
    funds = fake_prices(days=40, tickers=tuple(markets.US_FUNDS.values()))
    days = pd.DatetimeIndex(sorted(stocks["date"].unique()))
    rates = {k: pd.Series(1.3, index=days) for k in ("usd", "eur")}
    rates["yield"] = pd.Series(3.0, index=days)
    late = rates | {"yield": rates["yield"].iloc[:-1]}
    book = live.build_book(stocks, funds, late)
    assert len(book) == 39
    assert book.name == "multi_asset"
    # Flat currencies earn nothing, so the last day is only stocks, funds and a coupon.
    banks = prices.wide(stocks, "adj_close").pct_change().iloc[-1].mean()
    fund = prices.wide(funds, "adj_close").pct_change().iloc[-1]
    want = WEIGHTS["bank_stocks"] * banks + WEIGHTS["bond"] * 0.03 / 365
    want += sum(WEIGHTS[name] * fund[t] for name, t in markets.US_FUNDS.items())
    assert book.iloc[-1] == pytest.approx(want)
    with pytest.raises(ValueError, match="gap"):
        live.build_book(stocks, funds, rates | {"usd": rates["usd"].iloc[:20]})


@pytest.mark.parametrize("market", ["Toronto", "New York"])
def test_a_day_the_price_source_lost_stops_the_forecast(market: str) -> None:
    """On December 23, 2026 Yahoo had no prices for the 22nd, so one return covered two days."""
    stocks = fake_prices(days=40)
    funds = fake_prices(days=40, tickers=tuple(markets.US_FUNDS.values()))
    days = pd.DatetimeIndex(sorted(stocks["date"].unique()))
    rates = {k: pd.Series(1.3, index=days) for k in ("usd", "eur", "yield")}
    lost = next(day for day in days[-5:] if day in gaps.new_york_days(days[0], days[-1]))
    if market == "Toronto":
        stocks = stocks[stocks["date"] != lost]
    else:
        funds = funds[funds["date"] != lost]
    with pytest.raises(ValueError, match=f"no {market} price for {lost.date()}"):
        live.build_book(stocks, funds, rates)


def test_new_york_holidays_are_not_missing_days() -> None:
    days = gaps.new_york_days(pd.Timestamp("2024-12-20"), pd.Timestamp("2026-12-31"))
    closed = ["2024-12-25", "2025-01-09", "2025-04-18", "2025-06-19", "2026-07-03", "2026-11-26"]
    assert not days.isin(pd.DatetimeIndex(closed)).any()
    # 250 trading days in 2025 and 251 in 2026.
    assert days.year.value_counts().loc[[2025, 2026]].tolist() == [250, 251]


def test_the_forecast_matches_the_backtest_model() -> None:
    from bank_var.var_models import all_models

    book = _book()
    row = live.next_day_forecast(book.iloc[:-1], EVENING)
    table = all_models(book)["fhs500"]
    assert row["data_through"] == str(book.index[-2].date())
    assert float(row["var_pct"]) == pytest.approx(100 * float(table["var"].iloc[-1]), abs=0.001)


def test_the_challenger_is_scored_beside_the_live_model(tmp_path: Path) -> None:
    book = _book()
    line = {"published_at": "x", "data_through": "2026-12-22", "var_pct": "40.000", "es_pct": "50"}
    assert live.add(tmp_path / "challenger.csv", line)
    assert not live.add(tmp_path / "challenger.csv", line | {"var_pct": "1.000"})
    live.update(book, EVENING, tmp_path)
    assert "Its limit for the same day is 40.00%." in (tmp_path / "README.md").read_text("utf-8")
    crash = pd.Series([-0.30], index=[pd.Timestamp("2026-12-23")])
    noon = datetime(2026, 12, 24, 12, 0, tzinfo=live.TORONTO)
    board = live.update(pd.concat([book, crash]).rename("multi_asset"), noon, tmp_path)
    # A 30% fall breaks the live model's limit but not the challenger's 40%.
    want = {"published": 1, "scored": 1, "beaten": 0, "live_model_beaten": 1}
    assert board["challenger"] == want
    assert "| no | -40.00% | yes |" in (tmp_path / "README.md").read_text("utf-8")


def test_days_without_a_challenger_line_are_left_out() -> None:
    rows: list[dict[str, object]] = [
        {"data_through": "a", "day": "b", "return_pct": -9.0, "beaten": True},
        {"data_through": "b", "day": None, "return_pct": None, "beaten": None},
    ]
    live.add_challenger(rows, [{"data_through": "b", "var_pct": "1.0"}])
    want = {"published": 1, "scored": 0, "beaten": 0, "live_model_beaten": 0}
    assert live.head_to_head(rows) == want
