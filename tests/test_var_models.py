from __future__ import annotations

import statistics

import numpy as np
import pandas as pd
import pytest

from bank_var import var_models
from bank_var.backtest import exceptions


def test_historical_var_interpolates_between_days() -> None:
    window = np.linspace(-0.05, 0.05, 101)  # steps of 0.001
    # The 1% point sits exactly on the second-worst day: -0.049.
    assert var_models.historical_var(window, 0.99) == pytest.approx(0.049)


def test_normal_var_matches_formula() -> None:
    rng = np.random.default_rng(3)
    window = rng.normal(0.0005, 0.012, 250)
    mean = statistics.fmean(window.tolist())
    sd = statistics.stdev(window.tolist())
    expected = -(mean + statistics.NormalDist().inv_cdf(0.01) * sd)
    assert var_models.normal_var(window, 0.99) == pytest.approx(expected)


@pytest.mark.parametrize("model", [var_models.historical_var, var_models.normal_var])
def test_var_rises_with_level(model: var_models.Model) -> None:
    window = np.random.default_rng(4).standard_t(4, 500) / 100
    assert model(window, 0.95) < model(window, 0.99) < model(window, 0.999)


def _returns(days: int, seed: int = 5) -> pd.Series:
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(0, 0.01, days), index=pd.bdate_range("2010-01-01", periods=days))


def test_rolling_forecast_uses_the_window_before_each_day() -> None:
    returns = _returns(300)
    out = var_models.rolling_forecast(returns, var_models.historical_var, 250, 0.99)
    assert out.iloc[:250].isna().all()
    assert out.iloc[250:].notna().all()
    t = 270
    expected = var_models.historical_var(returns.to_numpy()[t - 250 : t], 0.99)
    assert out.iloc[t] == pytest.approx(expected)


@pytest.mark.parametrize("name", list(var_models.MODELS))
def test_no_look_ahead(name: str) -> None:
    """Changing returns from day t on must not change any forecast up to day t."""
    model, window = var_models.MODELS[name]
    returns = _returns(700)
    base = var_models.rolling_forecast(returns, model, window, 0.99)
    t = 600
    shocked = returns.copy()
    shocked.iloc[t:] = shocked.iloc[t:] * 10 - 0.2
    after = var_models.rolling_forecast(shocked, model, window, 0.99)
    pd.testing.assert_series_equal(base.iloc[: t + 1], after.iloc[: t + 1])
    assert not np.allclose(base.iloc[t + 1 :], after.iloc[t + 1 :])


def test_rolling_forecast_rejects_tiny_window() -> None:
    with pytest.raises(ValueError):
        var_models.rolling_forecast(_returns(10), var_models.normal_var, 1, 0.99)


def test_normal_var_coverage_on_normal_data() -> None:
    """On normal returns the 99% normal VaR should be beaten on about 1% of days.

    5,000 days leave 4,750 scored days, so the expected count is 47.5 with a binomial
    standard deviation near 6.9. The band is 4 standard deviations each side.
    """
    returns = _returns(5000, seed=11)
    var = var_models.rolling_forecast(returns, var_models.normal_var, 250, 0.99)
    n_exc = int(exceptions(returns, var).sum())
    assert 20 <= n_exc <= 75
