from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from conftest import fake_fetch, fake_prices, fake_yields

from bank_var import markets, multi_asset, prices, risk_pack, scenarios

FUNDS = tuple(markets.US_FUNDS.values())


def _yields(days: int = 40) -> pd.Series:
    return fake_yields("S", "", days=days).set_index("date")["value"]


def _rate(level: float, days: int = 40, seed: int = 5) -> pd.Series:
    moves = np.random.default_rng(seed).normal(0, 0.004, days)
    return pd.Series(
        level * np.exp(np.cumsum(moves)), index=pd.bdate_range("2015-01-01", periods=days)
    )


def _levels(funds: pd.DataFrame) -> pd.DataFrame:
    return markets.cad_levels(funds, _rate(1.3), _rate(1.1, seed=6))


def fake_fed(series: str, start: str) -> pd.DataFrame:
    rate = _rate(1.3 if series == markets.FED_USD else 1.1, days=800, seed=len(series))
    return pd.DataFrame({"date": rate.index, "value": rate.to_numpy()})


def test_us_fund_return_carries_the_currency_move() -> None:
    dates = pd.to_datetime(["2020-01-02", "2020-01-03"])
    value = {"SPY": [100, 110], "GLD": [50, 50], "DBC": [20, 20]}
    frame = pd.concat(
        pd.DataFrame({"date": dates, "ticker": t, "adj_close": v}) for t, v in value.items()
    )
    usd = pd.Series([1.3, 1.365], index=dates)
    eur = pd.Series([1.10, 1.10 / 1.05], index=dates)
    moved = markets.cad_levels(frame, usd, eur).pct_change().iloc[1]
    assert moved["us_stocks"] == pytest.approx(1.10 * 1.05 - 1)
    # Gold did not move in US dollars, so all of its return is the currency.
    assert moved["gold"] == pytest.approx(0.05)
    assert moved["usd"] == pytest.approx(0.05)
    # The euro fell against the US dollar by as much as the US dollar rose.
    assert moved["eur"] == pytest.approx(0.0)


def test_a_closed_market_rolls_into_the_next_return() -> None:
    stocks, funds = fake_prices(days=40), fake_prices(days=40, tickers=FUNDS)
    shut, after = funds["date"].unique()[10], funds["date"].unique()[11]
    full, _ = markets.asset_returns(stocks, _yields(), _levels(funds))
    gap = funds[~((funds["date"] == shut) & (funds["ticker"] == "SPY"))]
    table, info = markets.asset_returns(stocks, _yields(), _levels(gap))
    assert shut not in table.index
    assert info["bank_stock_days_without_other_markets"] == 1
    both = (1 + full.loc[shut, "us_stocks"]) * (1 + full.loc[after, "us_stocks"]) - 1
    assert table.loc[after, "us_stocks"] == pytest.approx(both)


def test_a_bad_currency_tick_stops_the_run() -> None:
    levels = _levels(fake_prices(days=40, tickers=FUNDS))
    levels["usd"] = levels["usd"].where(levels.index != levels.index[20], levels["usd"] * 1.10)
    with pytest.raises(ValueError, match="above the limit"):
        markets.asset_returns(fake_prices(days=40), _yields(), levels)


def test_a_late_source_is_found() -> None:
    ours = _rate(1.3, days=300)
    late = ours.shift(1).dropna()
    assert markets.move_match(ours, ours) == pytest.approx(1)
    assert abs(markets.move_match(ours, late)) < 0.2
    assert markets.move_match(ours, late, days_late=1) == pytest.approx(1)


def test_fed_holidays_are_dropped() -> None:
    table = markets.parse_fed("observation_date,DEXCAUS\n2020-01-01,\n2020-01-02,1.2990\n")
    assert table["value"].tolist() == [1.299]


def test_a_dropped_fed_request_is_tried_again(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[float] = []

    def flaky(request: object, timeout: float) -> io.BytesIO:
        calls.append(timeout)
        if len(calls) < 3:
            raise TimeoutError
        return io.BytesIO(b"observation_date,DEXCAUS\n2020-01-02,1.2990\n")

    monkeypatch.setattr("urllib.request.urlopen", flaky)
    monkeypatch.setattr("time.sleep", lambda _: None)
    assert markets.fetch_fed("DEXCAUS", "2020-01-01")["value"].tolist() == [1.299]
    assert len(calls) == 3


def test_book_is_the_weighted_sum_and_weights_must_add_up() -> None:
    returns = pd.DataFrame({"a": [0.01, -0.02], "b": [0.03, 0.01]})
    book = multi_asset.weighted(returns, {"a": 0.25, "b": 0.75})
    assert book.tolist() == pytest.approx([0.025, 0.0025])
    with pytest.raises(ValueError):
        multi_asset.weighted(returns, {"a": 0.5, "b": 0.6})
    assert sum(multi_asset.WEIGHTS.values()) == pytest.approx(1)


def test_risk_shares_add_to_one() -> None:
    rng = np.random.default_rng(0)
    returns = pd.DataFrame(rng.normal(0, 0.01, (300, 2)), columns=["a", "b"])
    shares = multi_asset.risk_shares(returns, {"a": 0.8, "b": 0.2})
    assert sum(shares.values()) == pytest.approx(1)
    assert shares["a"] > shares["b"]


def test_capital_multiplier_follows_the_basel_table() -> None:
    got = [multi_asset.capital_multiplier(n) for n in (0, 4, 5, 6, 7, 8, 9, 10, 40)]
    assert got == [1.5, 1.5, 1.7, 1.76, 1.83, 1.88, 1.92, 2.0, 2.0]


def test_replay_compounds_and_leaves_out_the_start_day() -> None:
    dates = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"])
    returns = pd.DataFrame({"a": [0.5, -0.1, -0.1]}, index=dates)
    got = scenarios.replay(returns, {"a": 0.5}, "2020-01-01", "2020-01-03")
    assert got["a"] == pytest.approx(0.5 * (0.9 * 0.9 - 1))
    with pytest.raises(ValueError):
        scenarios.replay(returns, {"a": 0.5}, "2021-01-01", "2021-02-01")


def test_shocks_hit_only_the_named_assets() -> None:
    assert scenarios.bond_shock(3.0, 2.0) < scenarios.bond_shock(3.0, 1.0) < 0
    got = scenarios.apply_shock({"a": 0.4, "b": 0.6}, {"a": -0.5})
    assert got == {"a": -0.2, "b": 0.0}
    with pytest.raises(ValueError):
        scenarios.apply_shock({"a": 1.0}, {"c": -0.5})
    for shock in scenarios.set_shocks(3.0).values():
        assert set(shock) <= set(multi_asset.WEIGHTS)


def test_block_paths_keep_days_next_to_each_other() -> None:
    values = np.arange(100, dtype=float)
    sums = scenarios.block_paths(values, np.random.default_rng(0), horizon=4, paths=200, block=4)
    # Four days in a row starting at s add up to 4s + 6.
    assert np.allclose((sums - 6) % 4, 0)


def test_simulated_loss_uses_only_the_days_before() -> None:
    rng = np.random.default_rng(3)
    dates = pd.bdate_range("2020-01-01", periods=130)
    book = pd.Series(rng.normal(0, 0.01, 130), index=dates)
    base = scenarios.simulated_losses(book, history=100, paths=300)
    changed = book.copy()
    changed.iloc[110:] = -0.5
    after = scenarios.simulated_losses(changed, history=100, paths=300)
    assert list(base.index) == [dates[100], dates[110], dates[120]]
    assert base["limit"].iloc[:2].tolist() == after["limit"].iloc[:2].tolist()
    assert bool(after["exceeded"].iloc[1])
    assert scenarios.score_simulated(after)["periods"] == 3


def test_run_and_risk_pack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dates = {"Early fall": ("2017-01-02", "2017-01-20"), "Late fall": ("2018-01-02", "2018-01-19")}
    monkeypatch.setattr(scenarios, "REPLAYS", dates)
    monkeypatch.setattr(scenarios, "HISTORY", 300)
    raw, reports = tmp_path / "raw", tmp_path / "reports"
    metrics = multi_asset.run(
        raw=raw,
        reports=reports,
        fetch=fake_fetch,
        fetch_boc=fake_yields,
        fetch_fed=fake_fed,
    )
    assert json.loads((reports / "multi_asset.json").read_text(encoding="utf-8")) == metrics
    assert metrics["scored_days"] == 799 - 500
    assert "expected" in multi_asset.summary(metrics)
    for body in metrics["stress"].values():
        assert body["total_pct"] == pytest.approx(sum(body["parts_pct"].values()), abs=0.01)
    flags = pd.read_csv(reports / "multi_asset_exceptions.csv")
    for name, model in metrics["models"].items():
        assert flags[f"multi_asset_{name}"].sum() == model["exceptions"]

    risk_pack.main(reports)
    from openpyxl import load_workbook
    from pptx import Presentation

    book = load_workbook(reports / "risk_pack.xlsx")
    assert len(book["VaR history"]._charts[0].series) == 2  # the return and the VaR
    assert len(book["Stress"]._charts[0].series) == len(multi_asset.WEIGHTS)
    assert book.sheetnames == ["Indicators", "VaR history", "Stress", "Model checks"]
    assert str(book["Indicators"]["F5"].value).startswith("=IF(B5>D5")
    with (reports / "multi_asset_last_year.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert book["VaR history"].max_row == len(rows) + 1
    assert len(Presentation(str(reports / "risk_pack.pptx")).slides) == 4


def test_series_is_cut_at_the_end_date(tmp_path: Path) -> None:
    late = pd.DataFrame({"date": pd.to_datetime(["2026-12-18", "2026-12-19"]), "value": [3.0, 9.0]})
    got = markets.load_series("X", tmp_path / "y.csv", fetch=lambda *_: late)
    assert got.tolist() == [3.0]


def test_status_uses_both_limits() -> None:
    assert [risk_pack.status(v, 5, 10) for v in (5, 6, 11)] == ["Green", "Amber", "Red"]


def test_market_file_is_read_from_the_cache(tmp_path: Path) -> None:
    cache = tmp_path / "m.csv"
    first = markets.load_prices(FUNDS, cache, fetch=fake_fetch)
    again = markets.load_prices(FUNDS, cache, fetch=lambda *_: pd.DataFrame())
    assert first.equals(again)
    assert set(first["ticker"]) == set(FUNDS)
    assert prices.fingerprint(cache)
