"""The desk on made-up markets: prices, capital inputs, the Fed's shock and the files."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bank_var import credit, desk, markets, pricing, verify
from bank_var import options_book as ob

STATE = np.array([4000.0, 0.20, 1.35, 0.04, 0.035, 0.032, 0.031, 0.030, 0.041, 0.040, 0.039, 0.018])
OPTION, HEDGE, _, _, BOND, COVER = range(len(desk.PRODUCTS))


def move(**size: float) -> np.ndarray:
    out = np.zeros((1, len(desk.FACTORS)))
    for name, value in size.items():
        out[0, desk.FACTORS.index(name)] = value
    return out


def test_new_bond_is_worth_par_and_new_protection_is_worth_nothing() -> None:
    factors = pricing.discount_factors(np.array([[0.04, 0.041, 0.040, 0.039]]))
    spread = np.array([[0.018]])
    coupon = credit.par_coupon(factors, spread)[0]
    assert credit.bond(factors, spread, coupon)[0] == pytest.approx(1)
    premium = credit.fair_premium(factors, spread)[0]
    assert credit.default_swap(factors, spread, premium)[0] == pytest.approx(0, abs=1e-12)
    assert premium == pytest.approx(0.018, rel=0.01)  # the usual rule of thumb
    assert np.abs(desk.Desk(STATE).full(move(), aged=0.0)).max() < 1e-6


def test_protection_pays_the_loss_when_default_is_certain() -> None:
    factors = np.ones((1, 10))
    value = credit.default_swap(factors, np.array([[50.0]]), 0.018)[0]
    assert value == pytest.approx(1 - credit.RECOVERY, abs=0.01)


def test_wider_spreads_hurt_the_bond_and_help_the_protection() -> None:
    gain = desk.Desk(STATE).full(move(spread=0.01), aged=0.0)[0]
    assert gain[BOND] < -200_000 and gain[COVER] > 100_000
    assert gain[: ob.PRODUCTS.index("forward") + 1] == pytest.approx(0)
    apart = desk.Desk(STATE).full(move(spread=0.01), 0.0, swap_spread=np.zeros(1))[0]
    assert apart[COVER] == pytest.approx(0, abs=1e-6)


def test_capital_inputs_add_up() -> None:
    table = desk.sensitivities(STATE)
    pick = table.set_index(["part", "bucket"])["a"]
    size = 1e-5
    for bucket, names in (("CAD", ob.RATES), ("USD", ("us_3m", *desk.US_CURVE))):
        together = desk.Desk(STATE).full(move(**dict.fromkeys(names, size)), 0.0).sum() / size
        assert pick["rates_delta", bucket].sum() == pytest.approx(together, rel=1e-3)
    spread = desk.Desk(STATE).full(move(spread=size), 0.0)[0] / size
    assert pick["credit_delta", "bond"].sum() == pytest.approx(spread[BOND], rel=1e-3)
    assert pick["index_delta"].sum() == pytest.approx(0)  # the hedge cancels the option
    assert pick["default", "bond"] == pytest.approx(0.75 * desk.BOND_USD * 1.35)


def test_capital_parts_and_the_worst_case() -> None:
    table = desk.sensitivities(STATE)
    body = desk.capital_from(table)
    assert body["total"] == pytest.approx(sum(body["by_part"].values()))
    assert body["by_part"]["index_delta"] == pytest.approx(0)
    assert body["by_part"]["index_curvature"] > body["by_part"]["index_vega"] > 0
    bare = table[table["bucket"] != "default_swap"].copy()
    cover = table["part"].eq("default") & table["bucket"].eq("default_swap")
    bare = pd.concat([bare, table[cover].assign(a=0.0)])
    more = desk.capital_from(bare)["by_part"]
    assert more["default"] > body["by_part"]["default"]
    assert more["credit_delta"] > 1.5 * body["by_part"]["credit_delta"]


def test_the_fed_shock_splits_into_causes_that_add_up() -> None:
    shock = desk.fed_shock(STATE)
    assert shock["result"] == pytest.approx(sum(shock["by_cause"].values()))
    assert shock["result"] == pytest.approx(sum(shock["by_product"].values()))
    assert shock["by_cause"]["index"] < 0 and shock["by_cause"]["credit"] < 0
    assert shock["by_cause"]["dollar"] > 0  # the forward buys US dollars and they rise
    assert 0 < shock["credit_only"]["default_swap"] < -shock["credit_only"]["bond"]


def market(days: int, seed: int = 4) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    path = np.tile(STATE, (days, 1))
    index = rng.standard_normal(days) * 0.01
    vol = -4 * index + rng.standard_normal(days) * 0.05
    path[:, 0] *= np.exp(np.cumsum(index))
    path[:, 1] *= np.exp(np.cumsum(vol) - np.linspace(0, vol.sum(), days))
    path[:, 2] *= np.exp(np.cumsum(rng.standard_normal(days) * 0.003))
    steps = np.cumsum(rng.standard_normal((days, 9)) * 0.0003, axis=0)
    path[:, 3:] += steps - np.linspace(np.zeros(9), steps[-1], days)
    return pd.DataFrame(path, pd.bdate_range("2020-01-01", periods=days), list(desk.FACTORS))


def test_run_writes_files_that_verify_rebuilds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(ob, "SIMULATIONS", 100)
    monkeypatch.setattr(desk, "load_factors", lambda raw, refresh: market(800))
    metrics = desk.run(raw=tmp_path, reports=tmp_path)
    assert metrics["scored_days"] == 800 - ob.WINDOW - 1
    assert metrics["through_time"]["capital_dates"] == 15
    assert (tmp_path / "figures" / "desk_capital.png").exists()
    assert verify.check_desk(tmp_path) == []
    results = tmp_path / "desk.json"
    broken = json.loads(results.read_text(encoding="utf-8"))
    broken["last_evening"]["capital"]["total"] += 1
    results.write_text(json.dumps(broken), encoding="utf-8")
    assert verify.check_desk(tmp_path) == ["desk: capital does not match a rebuild"]
    capsys.readouterr()


def test_factors_need_every_market_and_a_real_spread(monkeypatch: pytest.MonkeyPatch) -> None:
    table = market(5)
    monkeypatch.setattr(ob, "load_factors", lambda *a: table[list(ob.FACTORS)].copy())

    def series(name: str, *_: object) -> pd.Series:
        level = {"DBAA": 6.0, "DGS10": 4.2}.get(name, 4.0)
        return pd.Series(level, table.index[:4])

    monkeypatch.setattr(markets, "load_series", series)
    out = desk.load_factors(Path("."))
    assert len(out) == 4 and out["spread"].iloc[0] == pytest.approx(0.018)
    monkeypatch.setattr(desk, "BAA", "low")
    with pytest.raises(ValueError, match="credit spread"):
        desk.load_factors(Path("."))


def test_verify_skips_a_desk_that_was_not_run(tmp_path: Path) -> None:
    assert verify.check_desk(tmp_path) == []
