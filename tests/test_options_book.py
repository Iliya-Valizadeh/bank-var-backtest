"""The options book on made-up markets, where the right answer is known."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bank_var import markets, prices, verify
from bank_var import options_book as ob

STATE = np.array([4000.0, 0.20, 1.35, 0.04, 0.035, 0.032, 0.031, 0.030])


def market(days: int, seed: int = 3) -> pd.DataFrame:
    """Random but steady markets, with volatility that rises when the index falls."""
    rng = np.random.default_rng(seed)
    index = rng.standard_normal(days) * 0.011
    vol = -4 * index + rng.standard_normal(days) * 0.05
    rates = rng.standard_normal((days, 5)) * 0.0004
    path = {
        "index": 4000 * np.exp(np.cumsum(index)),
        "vol": 0.2 * np.exp(np.cumsum(vol) - np.linspace(0, vol.sum(), days)),
        "usd": 1.35 * np.exp(np.cumsum(rng.standard_normal(days) * 0.004)),
    }
    table = pd.DataFrame(path)
    for i, name in enumerate(ob.FACTORS[3:]):
        table[name] = 0.03 + np.cumsum(rates[:, i]) - np.linspace(0, rates[:, i].sum(), days)
    table.index = pd.bdate_range("2020-01-01", periods=days)
    return table[list(ob.FACTORS)]


def test_only_a_day_of_carry_is_earned_when_nothing_moves() -> None:
    gain = ob.Book(STATE).full(np.zeros((1, len(STATE))))[0]
    option, hedge, swap, forward = gain
    assert option > 0  # a sold option gains as time passes
    assert hedge == 0
    assert abs(swap) < 1000 and abs(forward) < 1000


def test_small_moves_match_the_sensitivities_and_big_ones_do_not() -> None:
    book = ob.Book(STATE)
    small = np.array([[1e-4, -4e-4, 5e-5, 1e-6, 1e-6, 1e-5, 1e-5, 1e-5]])
    guess = sum(v[0] for v in book.approximate(small).values())
    assert guess == pytest.approx(book.full(small).sum(), abs=10)
    crash = np.zeros((1, len(STATE)))
    crash[0, :2] = -0.10, 0.6
    parts = book.approximate(crash)
    assert book.full(crash).sum() < -200_000
    assert parts["rates_and_dollar"][0] + parts["time"][0] > 0  # delta sees no loss at all


def test_receiving_fixed_gains_when_rates_fall() -> None:
    down = np.zeros((1, len(STATE)))
    down[0, 4:] = -0.001
    assert ob.Book(STATE).full(down)[0, 2] == pytest.approx(41_500, rel=0.03)


def test_scaled_moves_use_only_the_days_before() -> None:
    change = np.random.default_rng(0).standard_normal((200, 2))
    first = ob.scaled_moves(change)
    change[150:] *= 50
    second = ob.scaled_moves(change)
    assert np.allclose(first[:151], second[:151])
    assert (second[152] > first[152]).all()


def test_scenarios_never_include_the_day_being_forecast() -> None:
    change = np.arange(600, dtype=float).reshape(-1, 1)
    past, _ = ob.scenarios(change, np.ones((601, 1)), 550)
    assert past[-1, 0] == 549 and len(past) == ob.WINDOW


def test_es_test_rarely_rejects_a_true_model_and_catches_a_small_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ob, "SIMULATIONS", 200)
    rng = np.random.default_rng(5)
    days, rejected = 1000, 0
    for seed in range(40):
        sample = np.sort(rng.standard_normal(ob.WINDOW))
        result = rng.choice(sample, days)
        var = np.full(days, -np.quantile(sample, ob.TAIL))
        es = np.full(days, -sample[sample <= -var[0]].mean())
        tail = np.tile(sample[:14], (days, 1))
        rejected += ob.es_test(result, var, es, tail, seed)["p"] < 0.05
        if seed == 0:
            assert ob.es_test(result * 1.5, var, es, tail)["p"] < 0.01
    assert rejected <= 6  # 2 of 40 on average for a test at the 5% level


def test_attribution_zones() -> None:
    full = np.random.default_rng(2).standard_normal(500)
    assert ob.attribution(full, full)["green"] == 2
    assert ob.attribution(full, -full)["red"] == 2


def test_backtest_finds_the_hidden_option_risk_and_verify_rebuilds_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw, reports = tmp_path / "raw", tmp_path / "reports"
    raw.mkdir()
    table = market(1000)
    dates = table.index.to_series().reset_index(drop=True)
    price = {"date": dates, "ticker": ob.INDEX}
    levels = dict.fromkeys(("close", "adj_close", "dividend"), table["index"].to_numpy())
    stock = pd.DataFrame(price | levels)
    for column in prices.COLUMNS:
        if column not in stock:
            stock[column] = 0.0
    stock[prices.COLUMNS].to_csv(raw / "options_index.csv", index=False)
    names = (ob.VOL, markets.FED_USD, ob.US_RATE, *ob.CURVE)
    columns = ("vol", "usd", "us_3m", *ob.RATES)
    for series, column in zip(names, columns, strict=True):
        unit = 1 if column == "usd" else 100
        frame = pd.DataFrame({"date": dates, "value": table[column].to_numpy() * unit})
        frame.to_csv(raw / f"options_{series}.csv", index=False)
    metrics = ob.run(raw=raw, reports=reports)
    models = metrics["models"]
    assert metrics["scored_days"] == 1000 - ob.WINDOW - 1
    assert models["delta"]["exceptions"] > 2 * models["full"]["exceptions"]
    assert models["full"]["kupiec_p"] > 0.01
    assert metrics["attribution"]["delta_gamma_vega"]["red"] == 0
    assert (reports / "figures" / "options_book.png").exists()
    assert verify.check_options_book(reports) == []
    broken = json.loads((reports / "options_book.json").read_text(encoding="utf-8"))
    broken["models"]["full"]["exceptions"] += 1
    (reports / "options_book.json").write_text(json.dumps(broken), encoding="utf-8")
    assert verify.check_options_book(reports) == ["options book: models does not match a rebuild"]
    capsys.readouterr()


def test_verify_skips_a_book_that_was_not_run(tmp_path: Path) -> None:
    assert verify.check_options_book(tmp_path) == []
