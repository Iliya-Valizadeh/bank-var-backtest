from __future__ import annotations

import statistics
from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest

from bank_var import var_models as vm
from bank_var.backtest import exceptions


def test_empirical_risk_reads_the_tail() -> None:
    sample = np.linspace(-0.05, 0.05, 101)  # steps of 0.001
    var, var_es, es = vm.empirical_risk(sample)
    # The 1% point sits on the second-worst value; the 2.5% point is halfway between
    # the third-worst and fourth-worst.
    assert var == pytest.approx(0.049)
    assert var_es == pytest.approx(0.0475)
    # ES averages the 3 values at or below -0.0475: -0.050, -0.049, -0.048.
    assert es == pytest.approx(0.049)


def test_normal_risk_matches_formula() -> None:
    unit = statistics.NormalDist()
    var, var_es, es = vm.normal_risk(0.0005, 0.012)
    assert var == pytest.approx(-(0.0005 + unit.inv_cdf(0.01) * 0.012))
    assert var_es == pytest.approx(-(0.0005 + unit.inv_cdf(0.025) * 0.012))
    # ES by brute force: the mean of the worst 2.5% of a fine grid of normal quantiles.
    grid = np.array([unit.inv_cdf(p) for p in np.linspace(1e-7, 0.025, 200_001)])
    assert es == pytest.approx(-(0.0005 + 0.012 * grid.mean()), rel=1e-3)


def test_es_is_at_least_var_at_the_same_level() -> None:
    sample = np.random.default_rng(4).standard_t(4, 500) / 100
    for risk in (vm.empirical_risk(sample), vm.normal_risk(0.0, 0.01)):
        var, var_es, es = risk
        assert es >= var_es
        assert var > var_es  # 99% VaR is further out than 97.5% VaR


def _returns(days: int, seed: int = 5) -> pd.Series:
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(0, 0.01, days), index=pd.bdate_range("2010-01-01", periods=days))


def test_rolling_historical_uses_the_window_before_each_day() -> None:
    returns = _returns(300)
    out = vm.rolling_historical(returns, 250)
    assert list(out.columns) == vm.COLUMNS
    assert out.iloc[:250].isna().all().all()
    assert out.iloc[250:].notna().all().all()
    t = 270
    expected = vm.empirical_risk(returns.to_numpy()[t - 250 : t])
    assert out.iloc[t].tolist() == pytest.approx(list(expected))


def test_rolling_rejects_tiny_window() -> None:
    with pytest.raises(ValueError):
        vm.rolling_normal(_returns(10), 1)


ROLLERS: dict[str, Callable[[pd.Series], pd.DataFrame]] = {
    "historical": lambda r: vm.rolling_historical(r, 250),
    "normal": lambda r: vm.rolling_normal(r, 250),
    "fhs": lambda r: vm.rolling_fhs(r, 500, refit_every=50),
}


@pytest.mark.parametrize("name", list(ROLLERS))
def test_no_look_ahead(name: str) -> None:
    """Changing returns from day t on must not change any forecast up to day t."""
    roll = ROLLERS[name]
    returns = _returns(640)
    base = roll(returns)
    t = 600
    shocked = returns.copy()
    shocked.iloc[t:] = shocked.iloc[t:] * 10 - 0.2
    after = roll(shocked)
    pd.testing.assert_frame_equal(base.iloc[: t + 1], after.iloc[: t + 1])
    assert not np.allclose(base.iloc[t + 1 :], after.iloc[t + 1 :])


def test_normal_var_coverage_on_normal_data() -> None:
    """On normal returns the 99% normal VaR should be beaten on about 1% of days.

    5,000 days leave 4,750 scored days, so the expected count is 47.5 with a binomial
    standard deviation near 6.9. The band is 4 standard deviations each side.
    """
    returns = _returns(5000, seed=11)
    table = vm.rolling_normal(returns, 250)
    n_exc = int(exceptions(returns, table["var"]).sum())
    assert 20 <= n_exc <= 75


def _garch_returns(days: int, seed: int = 8) -> np.ndarray:
    rng = np.random.default_rng(seed)
    alpha, beta, omega = 0.08, 0.9, 0.01**2 * 0.02
    var, out = 0.01**2, np.empty(days)
    for t in range(days):
        out[t] = np.sqrt(var) * rng.standard_normal()
        var = omega + alpha * out[t] ** 2 + beta * var
    return out


def test_fit_garch_recovers_known_persistence() -> None:
    params = vm.fit_garch(_garch_returns(3000))
    assert params is not None
    _, _, alpha, beta = params
    # Simulated with alpha + beta = 0.98; a 3,000-day fit should land close.
    assert alpha + beta == pytest.approx(0.98, abs=0.03)


def test_garch_filter_follows_the_recursion() -> None:
    window = np.array([0.01, -0.02, 0.005, 0.0])
    params = (0.0, 1e-6, 0.1, 0.85)
    variance, nxt = vm.garch_filter(window, params)
    assert variance[0] == pytest.approx(np.var(window))
    assert variance[1] == pytest.approx(1e-6 + 0.1 * 0.01**2 + 0.85 * variance[0])
    assert nxt == pytest.approx(1e-6 + 0.1 * 0.0**2 + 0.85 * variance[-1])


def test_fhs_scales_with_tomorrows_volatility() -> None:
    window = _garch_returns(500)
    calm = (0.0, 1e-7, 0.05, 0.9)
    var_calm = vm.fhs_risk(window, calm)[0]
    # The same window with a big shock on the last day forecasts a higher VaR.
    stormy = window.copy()
    stormy[-1] = -0.08
    assert vm.fhs_risk(stormy, calm)[0] > var_calm


def test_rolling_fhs_keeps_old_params_when_a_fit_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    fits = iter([(0.0, 1e-6, 0.05, 0.9), None, None])
    monkeypatch.setattr(vm, "fit_garch", lambda w: next(fits))
    out = vm.rolling_fhs(_returns(560), 500, refit_every=25)
    assert out.iloc[500:].notna().all().all()


def test_rolling_fhs_waits_for_a_first_fit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vm, "fit_garch", lambda w: None)
    out = vm.rolling_fhs(_returns(520), 500)
    assert out.isna().all().all()


def test_all_models_returns_every_model() -> None:
    tables = vm.all_models(_returns(560))
    assert set(tables) == set(vm.WINDOWS)


def test_gjr_filter_with_no_asymmetry_matches_the_plain_garch_filter() -> None:
    window = _garch_returns(300)
    plain = vm.garch_filter(window, (0.0, 1e-6, 0.08, 0.9))
    gjr = vm.gjr_filter(window, (0.0, 1e-6, 0.08, 0.0, 0.9))
    np.testing.assert_array_equal(plain[0], gjr[0])
    assert plain[1] == gjr[1]


def test_gjr_variance_rises_more_after_a_loss_than_after_a_gain() -> None:
    # With beta = 0 the next day's variance is omega + weight * shock**2, so the two
    # windows differ only in the sign of the shock.
    params = (0.0, 1e-6, 0.03, 0.10, 0.0)
    after_loss = vm.gjr_filter(np.array([0.0, -0.03, 0.0]), params)[0][2]
    after_gain = vm.gjr_filter(np.array([0.0, 0.03, 0.0]), params)[0][2]
    assert after_loss == pytest.approx(1e-6 + 0.13 * 0.03**2)
    assert after_gain == pytest.approx(1e-6 + 0.03 * 0.03**2)


def test_fit_gjr_recovers_the_leverage_term() -> None:
    rng = np.random.default_rng(5)
    omega, alpha, gamma, beta = 0.01**2 * 0.02, 0.02, 0.10, 0.92
    var, out = 0.01**2, np.empty(4000)
    for t in range(out.size):
        out[t] = np.sqrt(var) * rng.standard_normal()
        var = omega + (alpha + gamma * (out[t] < 0)) * out[t] ** 2 + beta * var
    params = vm.fit_gjr(out)
    assert params is not None
    assert params[3] > 0.03  # a clear positive gamma, true value 0.10


def test_gjr_variance_matches_the_arch_package() -> None:
    """With the same parameters and start value, `arch` gives the same daily variance."""
    from arch import arch_model

    window = _garch_returns(400, seed=21)
    params = vm.fit_gjr(window)
    assert params is not None
    model = arch_model(window * 100, mean="constant", vol="garch", p=1, o=1, q=1, rescale=False)
    mu, omega, alpha, gamma, beta = params
    arch_params = np.array([mu * 100, omega * 1e4, alpha, gamma, beta])
    # arch starts the recursion from a backcast; ours starts from the sample variance.
    # Both forget the start fast, so compare the last 200 days.
    arch_var = np.asarray(model.fix(arch_params).conditional_volatility) ** 2 / 1e4
    ours, _ = vm.gjr_filter(window, params)
    np.testing.assert_allclose(ours[-200:], arch_var[-200:], rtol=1e-3)


def test_rolling_fhs_gjr_has_no_look_ahead() -> None:
    returns = _returns(620)
    base = vm.rolling_fhs_gjr(returns, 500, refit_every=60)
    shocked = returns.copy()
    shocked.iloc[600:] = shocked.iloc[600:] * 10 - 0.2
    after = vm.rolling_fhs_gjr(shocked, 500, refit_every=60)
    pd.testing.assert_frame_equal(base.iloc[:601], after.iloc[:601])
    assert not np.allclose(base.iloc[601:], after.iloc[601:])
