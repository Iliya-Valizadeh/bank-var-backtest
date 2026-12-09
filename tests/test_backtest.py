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


def _binomial_cdf(k: int, n: int = 250, p: float = 0.01) -> float:
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def test_traffic_light_zones_follow_the_exact_binomial() -> None:
    """Green stops below 95% cumulative probability and red starts at 99.99% (Basel MAR32).

    The expected zones are rebuilt here from the binomial distribution, not typed in.
    """
    for k in range(0, 41):
        cdf = _binomial_cdf(k)
        expected = "green" if cdf < 0.95 else "amber" if cdf < 0.9999 else "red"
        assert backtest.traffic_light(k) == expected, k
    # Cumulative probability at the zone edges, to four decimals.
    published = {4: 0.8922, 5: 0.9588, 9: 0.9997, 10: 0.9999}
    for k, value in published.items():
        assert round(_binomial_cdf(k), 4) == value


@pytest.mark.parametrize(
    ("days", "low", "high"),
    [(255, 1, 6), (510, 2, 10), (1000, 5, 16)],
)
def test_kupiec_range_matches_kupiecs_table_for_99_percent(days: int, low: int, high: int) -> None:
    """Non-rejection ranges at 5% as usually quoted from Kupiec (1995): N < 7 for 255 days,
    1 < N < 11 for 510 days and 4 < N < 17 for 1,000 days. The usual quote for 255 days
    gives only the upper end; at 0 exceptions the test rejects, so the range starts at 1."""
    assert backtest.kupiec_range(days, 0.99) == (low, high)


def test_kupiec_range_edges_are_where_the_p_value_crosses_5_percent() -> None:
    low, high = backtest.kupiec_range(3744, 0.99)
    assert (
        backtest.kupiec_pof(low, 3744, 0.99)[1]
        >= 0.05
        > backtest.kupiec_pof(low - 1, 3744, 0.99)[1]
    )
    assert (
        backtest.kupiec_pof(high, 3744, 0.99)[1]
        >= 0.05
        > backtest.kupiec_pof(high + 1, 3744, 0.99)[1]
    )
    with pytest.raises(ValueError):
        backtest.kupiec_range(0, 0.99)


def test_kupiec_matches_the_binomial_probabilities_written_out() -> None:
    """LR = -2 ln(P(x | p0) / P(x | x/n)), with the chi-square tail from the normal curve."""
    from statistics import NormalDist

    def pmf(n: int, x: int, p: float) -> float:
        return math.comb(n, x) * p**x * (1 - p) ** (n - x)

    unit = NormalDist()
    for n, x in [(250, 3), (250, 8), (1000, 17), (3744, 55), (3744, 20)]:
        lr_ref = -2 * math.log(pmf(n, x, 0.01) / pmf(n, x, x / n))
        # P(chi2_1 > lr) = 2 * (1 - Phi(sqrt(lr)))
        p_ref = 2 * (1 - unit.cdf(math.sqrt(lr_ref)))
        lr, p_value = backtest.kupiec_pof(x, n, 0.99)
        assert lr == pytest.approx(lr_ref, rel=1e-9, abs=1e-9)
        assert p_value == pytest.approx(p_ref, rel=1e-6, abs=1e-12)


def test_nonoverlapping_zones_count_separate_250_day_blocks() -> None:
    flags = np.zeros(800, dtype=bool)
    flags[[1, 2, 3, 4, 5]] = True  # block 1: 5 exceptions, amber
    flags[250:260] = True  # block 2: 10 exceptions, red
    flags[790:800] = True  # leftover days after 3 blocks are not counted
    out = backtest.nonoverlapping_zones(pd.Series(flags))
    assert out == {"blocks": 3, "green": 1, "amber": 1, "red": 1, "worst": 10}
    assert backtest.nonoverlapping_zones(pd.Series(flags[:100]))["blocks"] == 0


def test_flag_stats_agrees_with_the_separate_functions() -> None:
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2020-01-01", periods=600)
    exc = pd.Series(rng.random(600) < 0.02, index=idx)
    stats = backtest.flag_stats(exc, 0.99)
    assert stats["exceptions"] == int(exc.sum())
    assert stats["kupiec_p"] == round(backtest.kupiec_pof(int(exc.sum()), 600, 0.99)[1], 4)
    assert stats["christoffersen_ind_p"] == round(backtest.christoffersen(exc, 0.99)["p_ind"], 4)
    zones = backtest.trailing_zones(exc)
    assert sum(stats["zone_days"].values()) == len(zones)
    assert stats["max_250d_exceptions"] == int(zones["count"].max())
