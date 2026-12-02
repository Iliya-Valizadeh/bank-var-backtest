from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from bank_var import backtest


def test_kupiec_matches_hand_worked_case() -> None:
    # 5 exceptions in 250 days at 99%. By hand:
    # LR = -2 * [245 ln(0.99) + 5 ln(0.01) - 245 ln(0.98) - 5 ln(0.02)] = 1.9568
    lr, p_value = backtest.kupiec_pof(5, 250, 0.99)
    assert lr == pytest.approx(1.9568, abs=1e-4)
    assert p_value == pytest.approx(0.1618, abs=1e-3)


def test_kupiec_is_zero_when_rate_matches() -> None:
    lr, p_value = backtest.kupiec_pof(5, 500, 0.99)
    assert lr == pytest.approx(0.0, abs=1e-12)
    assert p_value == pytest.approx(1.0)


def test_kupiec_handles_zero_and_all_exceptions() -> None:
    lr_zero, _ = backtest.kupiec_pof(0, 250, 0.99)
    assert lr_zero == pytest.approx(-2 * 250 * math.log(0.99))
    lr_all, p_all = backtest.kupiec_pof(10, 10, 0.99)
    assert lr_all == pytest.approx(-2 * 10 * math.log(0.01))
    assert p_all < 1e-6


@pytest.mark.parametrize(("n_exc", "n_obs"), [(-1, 250), (251, 250), (0, 0)])
def test_kupiec_rejects_impossible_counts(n_exc: int, n_obs: int) -> None:
    with pytest.raises(ValueError):
        backtest.kupiec_pof(n_exc, n_obs, 0.99)


@pytest.mark.parametrize(
    ("n_exc", "zone"),
    [(0, "green"), (4, "green"), (5, "amber"), (9, "amber"), (10, "red"), (30, "red")],
)
def test_traffic_light_zone_edges(n_exc: int, zone: str) -> None:
    assert backtest.traffic_light(n_exc) == zone


def test_traffic_light_needs_250_days() -> None:
    with pytest.raises(ValueError):
        backtest.traffic_light(3, n_obs=500)


def test_exception_is_a_loss_strictly_beyond_var() -> None:
    idx = pd.bdate_range("2020-01-01", periods=4)
    returns = pd.Series([-0.03, -0.02, 0.01, -0.05], index=idx)
    var = pd.Series([0.02, 0.02, 0.02, np.nan], index=idx)
    exc = backtest.exceptions(returns, var)
    assert exc.tolist() == [True, False, False]  # the day with no VaR is not scored


def test_trailing_zones_count_the_last_250_days() -> None:
    idx = pd.bdate_range("2020-01-01", periods=300)
    flags = np.zeros(300, dtype=bool)
    flags[[0, 10, 20, 30, 40, 260]] = True
    zones = backtest.trailing_zones(pd.Series(flags, index=idx))
    assert len(zones) == 51
    assert zones["count"].iloc[0] == 5  # days 0 to 249
    assert zones["zone"].iloc[0] == "amber"
    assert zones["count"].iloc[-1] == 1  # days 50 to 299 hold only day 260


def _ll(n: int, x: int, p: float) -> float:
    """Binomial log likelihood written out again, so the test does not reuse the code."""
    a = (n - x) * math.log(1 - p) if n - x else 0.0
    b = x * math.log(p) if x else 0.0
    return a + b


def test_christoffersen_matches_hand_counts() -> None:
    # 0 0 1 1 0 0 0 1 0 0: transitions 00=4, 01=2, 10=2, 11=1.
    flags = pd.Series([0, 0, 1, 1, 0, 0, 0, 1, 0, 0], dtype=bool)
    out = backtest.christoffersen(flags, 0.99)
    pi01, pi11, pi = 2 / 6, 1 / 3, 3 / 9
    lr_ind = -2 * (_ll(9, 3, pi) - _ll(6, 2, pi01) - _ll(3, 1, pi11))
    assert out["lr_ind"] == pytest.approx(max(lr_ind, 0.0), abs=1e-9)
    lr_pof, _ = backtest.kupiec_pof(3, 10, 0.99)
    assert out["lr_cc"] == pytest.approx(out["lr_ind"] + lr_pof)
    assert out["p_cc"] == pytest.approx(math.exp(-out["lr_cc"] / 2))
    assert out["back_to_back"] == 1


def test_christoffersen_flags_bunched_exceptions() -> None:
    spread = np.zeros(500, dtype=bool)
    spread[::100] = True
    bunched = np.zeros(500, dtype=bool)
    bunched[200:205] = True
    p_spread = backtest.christoffersen(pd.Series(spread), 0.99)["p_ind"]
    p_bunched = backtest.christoffersen(pd.Series(bunched), 0.99)["p_ind"]
    assert p_bunched < 0.01 < p_spread


def test_christoffersen_needs_two_days() -> None:
    with pytest.raises(ValueError):
        backtest.christoffersen(pd.Series([True]), 0.99)


def test_es_ratio_compares_tail_losses_with_es() -> None:
    idx = pd.bdate_range("2020-01-01", periods=4)
    returns = pd.Series([-0.03, -0.01, -0.05, 0.02], index=idx)
    var_es = pd.Series(0.02, index=idx)
    es = pd.Series(0.04, index=idx)
    days, ratio = backtest.es_ratio(returns, var_es, es)
    assert days == 2
    assert ratio == pytest.approx(((0.03 + 0.05) / 2) / 0.04)
    none_days, none_ratio = backtest.es_ratio(returns.abs(), var_es, es)
    assert none_days == 0
    assert math.isnan(none_ratio)
