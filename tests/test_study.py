"""Checks for the study folder: nothing sees the future, and the scores match known answers."""

import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "study"))

import classic  # noqa: E402
import features  # noqa: E402
import panel  # noqa: E402
import pooled  # noqa: E402
import scenario  # noqa: E402
import score  # noqa: E402

from bank_var import backtest, var_models  # noqa: E402

CUT = 1150


def garch_path(n: int, seed: int) -> np.ndarray:
    """Made-up daily returns in percent whose volatility clusters like a market's."""
    rng = np.random.default_rng(seed)
    r = np.empty(n)
    h = 1.0
    for i in range(n):
        r[i] = math.sqrt(h) * rng.standard_t(6) * math.sqrt(4 / 6)
        h = 0.02 + 0.08 * r[i] ** 2 + 0.90 * h
    return r


@pytest.fixture(scope="module")
def returns() -> np.ndarray:
    return np.column_stack([garch_path(1250, s) for s in (1, 2)])


@pytest.fixture(scope="module")
def small() -> tuple[dict[str, pd.Series], dict[str, str], pd.Series]:
    days = pd.bdate_range("1994-01-03", periods=1600)
    names = {"Food": "stocks", "Steel": "stocks", "DEXCAUS": "currencies", "DGS10": "bonds"}
    names["DCOILBRENTEU"] = "oil"
    series = {
        k: pd.Series(garch_path(1600, 10 + i), index=days, name=k) for i, k in enumerate(names)
    }
    vix = pd.Series(20 + np.abs(garch_path(1600, 99)), index=days)
    return series, names, vix


@pytest.mark.parametrize("kind", [0, 1, 2, 3, 4, 10, 20])
def test_classic_models_never_see_the_future(returns: np.ndarray, kind: int) -> None:
    start = np.array([1100, 1100])
    outside = np.ones_like(returns)
    first = classic.run_all(returns, outside, start, kind, 500, 500, 63)
    changed, moved = returns.copy(), outside.copy()
    changed[CUT:] *= -4
    moved[CUT:] *= 9
    second = classic.run_all(changed, moved, start, kind, 500, 500, 63)
    np.testing.assert_array_equal(first[: CUT + 1], second[: CUT + 1])
    assert not np.allclose(first[CUT + 1 :], second[CUT + 1 :], equal_nan=True)
    assert np.isfinite(first[1100:, :, :3]).all()  # CAViaR has no volatility, the fourth number
    assert (first[1100:, :, 0] <= first[1100:, :, 1]).all()  # the 1% line is further out than 2.5%
    assert (first[1100:, :, 2] <= first[1100:, :, 1]).all()  # and so is the average beyond it


def test_historical_simulation_matches_the_main_package(returns: np.ndarray) -> None:
    out = classic.run_all(returns, returns, np.array([1100, 1100]), 20, 250, 0, 0)
    main = var_models.rolling_historical(pd.Series(returns[:, 0]), 250)
    np.testing.assert_allclose(-out[1100:, 0, 0], main["var"].to_numpy()[1100:])
    np.testing.assert_allclose(-out[1100:, 0, 2], main["es"].to_numpy()[1100:])


def test_garch_fit_is_close_to_the_arch_package() -> None:
    r = garch_path(3000, 5)
    e = r - r.mean()
    p, _ = classic.nelder_mead(
        np.array([4.0, -2.5, 0.0, 1.8]), e, e, 1, e.var(), 0.0, np.empty(1), 400, 0.6
    )
    _, alpha, _, beta, _ = classic.unpack(p, 1, e.var())
    fit = var_models.fit_garch(r / 100)
    assert fit is not None
    assert alpha == pytest.approx(fit[2], abs=0.015)
    assert beta == pytest.approx(fit[3], abs=0.02)


def test_features_never_see_the_future(small: tuple[Any, Any, Any]) -> None:
    series, kind, vix = small
    cut = vix.index[1300]
    first = features.build(series, kind, vix)
    changed = {k: x.where(x.index < cut, x * -5) for k, x in series.items()}
    second = features.build(changed, kind, vix.where(vix.index < cut, vix * 3))
    use = [c for c in first if c not in ("date", "ret")]
    early = first.date <= cut
    pd.testing.assert_frame_equal(first.loc[early, use], second.loc[early, use])
    assert not first.loc[~early, use].equals(second.loc[~early, use])


def test_markets_that_close_early_wait_one_more_day_for_stock_news(
    small: tuple[Any, Any, Any],
) -> None:
    series, kind, vix = small
    t = features.build(series, kind, vix)
    day = vix.index[1000]
    today = t[t.date == day].set_index("sid")["vix"]
    assert today.loc[0] == pytest.approx(math.log(vix.iloc[999]), rel=1e-6)  # stocks
    assert today.loc[2] == pytest.approx(math.log(vix.iloc[998]), rel=1e-6)  # currencies


def test_no_stock_news_from_inside_a_return_that_spans_a_holiday(
    small: tuple[Any, Any, Any],
) -> None:
    series, kind, vix = small
    shut, after = vix.index[1000], vix.index[1001]  # currencies closed, stocks open
    changed = series | {"DEXCAUS": series["DEXCAUS"].drop(shut)}
    t = features.build(changed, kind, vix)
    row = t[(t.sid == 2) & (t.date == after)]
    # The currency return starts on day 999 at noon, so the stock close of day 998 is the last one.
    assert row["vix"].iloc[0] == pytest.approx(math.log(vix.iloc[998]), rel=1e-6)


def test_brent_has_its_own_group(small: tuple[Any, Any, Any]) -> None:
    assert features.group("DCOILBRENTEU", "oil") != features.group("DHOILNYH", "oil")


def test_a_day_with_one_market_open_counts_as_one_series() -> None:
    days = pd.to_datetime(["2020-01-02"] * 4 + ["2020-01-03"])
    loss = np.array([1.0, 1.0, 1.0, 1.0, 5.0])
    d = score.daily(pd.DataFrame({"date": days}), loss)
    assert d.mean() == pytest.approx(loss.mean())
    assert d.iloc[1] == pytest.approx(2.0)  # 5 out of the usual 2.5 series a day


def test_holiday_returns_reach_the_book_on_the_next_full_day() -> None:
    days = pd.bdate_range("2015-01-01", periods=700)
    r = np.random.default_rng(3).normal(size=(700, 3))
    t = pd.DataFrame(
        {"date": np.tile(days, 3), "sid": np.repeat([0, 1, 2], 700), "ret": r.T.ravel()}
    )
    shut = days[600]
    part = t[~((t.date == shut) & (t.sid > 0))]  # only one of three markets is open
    out = scenario.run(part, np.ones((3, 1)), np.arange(3), {}, "2017-01-01", 500)
    assert shut not in set(out.date)
    after = out[out.date == days[601]].ret.iloc[0]
    assert after == pytest.approx(r[601].sum() + r[600, 0])


def test_tails_and_correction_never_see_the_future(small: tuple[Any, Any, Any]) -> None:
    series, kind, vix = small
    t = features.build(series, kind, vix)
    sd = np.sqrt(t.base.to_numpy())
    cut = vix.index[1300]
    changed = t.assign(ret=np.where(t.date < cut, t.ret, t.ret * -6))
    early = (t.date <= cut).to_numpy()
    lines = [pooled.tails(x, sd, 500, 0.5, 100) for x in (t, changed)]
    np.testing.assert_array_equal(lines[0][early], lines[1][early])
    fixed = np.nan_to_num(lines[0][:, 0], nan=-9.0)
    moved = [pooled.track(x, fixed, 0.01, 0.05, t.group.to_numpy())[0] for x in (t, changed)]
    np.testing.assert_array_equal(moved[0][early], moved[1][early])


def test_a_stock_crash_does_not_move_other_groups(small: tuple[Any, Any, Any]) -> None:
    series, kind, vix = small
    t = features.build(series, kind, vix)
    line = np.full(len(t), -1.5)
    crash = t.assign(ret=np.where(t.sid < 2, -20.0, t.ret))
    lines = [pooled.track(x, line, 0.01, 0.05, t.group.to_numpy())[0] for x in (t, crash)]
    stocks = (t.sid < 2).to_numpy()  # they close four hours after the noon currency prices
    np.testing.assert_array_equal(lines[0][~stocks], lines[1][~stocks])
    assert not np.array_equal(lines[0][stocks], lines[1][stocks])


def test_correction_brings_a_line_that_is_too_tight_back_to_one_percent() -> None:
    rng = np.random.default_rng(4)
    days = pd.bdate_range("2000-01-03", periods=3000)
    t = pd.DataFrame({"date": np.tile(days.to_numpy(), 20), "ret": rng.standard_normal(60_000)})
    line = np.full(60_000, -1.9)  # broken on 2.9% of days instead of 1%
    out, _ = pooled.track(t, line, 0.01, 0.05)
    assert (t.ret < line).mean() > 0.025
    learned = (t.date >= days[1000]).to_numpy()  # it starts with no correction and needs time
    assert (t.ret < out)[learned].mean() == pytest.approx(0.01, abs=0.001)


def test_joint_loss_matches_the_formula_and_prefers_the_truth() -> None:
    r, q, e, a = -5.0, -2.0, -3.0, 0.025
    by_hand = -(1 / (a * e)) * (q - r) + q / e + math.log(-e) - 1
    assert score.fz0(np.array([r]), np.array([q]), np.array([e]))[0] == pytest.approx(by_hand)
    x = np.random.default_rng(1).standard_normal(400_000)
    losses = [
        score.fz0(x, np.full(len(x), -1.96 * k), np.full(len(x), -2.338 * k)).mean()
        for k in (0.9, 1.0, 1.1)
    ]
    assert min(losses) == losses[1]
    ticks = [score.tick(x, np.full(len(x), -2.326 * k)).mean() for k in (0.9, 1.0, 1.1)]
    assert min(ticks) == ticks[1]


def test_coverage_test_matches_the_main_package() -> None:
    _, p = backtest.kupiec_pof(44, 4604, 0.99)
    assert score.kupiec(44, 4604) == pytest.approx(p)


def test_par_bond_returns() -> None:
    days = pd.bdate_range("2020-01-06", periods=3)
    r = panel.bond_returns(pd.Series([5.0, 5.0, 5.1], index=days), 10)
    assert r.iloc[0] == pytest.approx(5 / 365)  # yield unchanged: one day of interest
    c, y = 0.05 / 2, 0.051 / 2
    price = sum(c / (1 + y) ** k for k in range(1, 21)) + (1 + y) ** -20
    assert r.iloc[1] == pytest.approx((price - 1) * 100 + 5 / 365)


def test_plain_scenarios_on_one_series_are_historical_simulation(
    small: tuple[Any, Any, Any],
) -> None:
    series, kind, vix = small
    t = features.build(series, kind, vix)
    ids = np.array([0, 1])
    out = scenario.run(t, np.array([[1.0], [0.0]]), ids, {}, "1998-06-01", 500)
    main = var_models.rolling_historical(series["Food"], 500).loc[out.date.iloc[0] :]
    np.testing.assert_allclose(-out.plain_q1.to_numpy(), main["var"].to_numpy())
    np.testing.assert_allclose(-out.plain_es.to_numpy(), main["es"].to_numpy())
