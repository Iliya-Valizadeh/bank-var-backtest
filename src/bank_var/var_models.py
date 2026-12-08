"""One-day value at risk (VaR) and expected shortfall (ES) models.

Both are losses, written as positive fractions of book value. Each model gives, for
each day, the 99% VaR, the 97.5% VaR and the 97.5% ES (the average loss on the worst
2.5% of days), using only the days before.
"""

from __future__ import annotations

from collections.abc import Callable
from statistics import NormalDist

import numpy as np
import pandas as pd

VAR_LEVEL = 0.99
ES_LEVEL = 0.975
COLUMNS = ["var", "var_es", "es"]  # 99% VaR, 97.5% VaR, 97.5% ES

Risk = tuple[float, float, float]


def empirical_risk(sample: np.ndarray) -> Risk:
    """VaR and ES read off a sample of possible next-day returns.

    Quantiles use linear interpolation (ADR 0001). ES is minus the mean of the returns
    at or below the 2.5% point.
    """
    var = -float(np.quantile(sample, 1 - VAR_LEVEL))
    var_es = -float(np.quantile(sample, 1 - ES_LEVEL))
    tail = sample[sample <= -var_es]
    return var, var_es, -float(np.mean(tail))


def normal_risk(mean: float, sd: float) -> Risk:
    """VaR and ES if next-day returns were normal with this mean and standard deviation."""
    unit = NormalDist()
    z_var, z_es = unit.inv_cdf(1 - VAR_LEVEL), unit.inv_cdf(1 - ES_LEVEL)
    es = -mean + sd * unit.pdf(z_es) / (1 - ES_LEVEL)
    return -(mean + z_var * sd), -(mean + z_es * sd), es


def _rolling(returns: pd.Series, window: int, model: Callable[[np.ndarray], Risk]) -> pd.DataFrame:
    """Apply `model` to the `window` days that end on day t - 1, for each day t."""
    if window < 2:
        raise ValueError("window must hold at least 2 days")
    values = returns.to_numpy(dtype=float)
    out = np.full((len(values), 3), np.nan)
    for t in range(window, len(values)):
        out[t] = model(values[t - window : t])
    return pd.DataFrame(out, index=returns.index, columns=COLUMNS)


def rolling_historical(returns: pd.Series, window: int) -> pd.DataFrame:
    """Historical simulation: the past `window` days are tomorrow's possible returns."""
    return _rolling(returns, window, empirical_risk)


def rolling_normal(returns: pd.Series, window: int) -> pd.DataFrame:
    """A normal curve with the mean and standard deviation of the past `window` days."""
    return _rolling(
        returns, window, lambda w: normal_risk(float(np.mean(w)), float(np.std(w, ddof=1)))
    )


# GARCH(1,1) parameters: mean, omega, alpha, beta (returns as fractions, not percent).
Garch = tuple[float, float, float, float]


def fit_garch(window: np.ndarray) -> Garch | None:
    """Fit a GARCH(1,1) with a constant mean. Returns None if the fit does not converge."""
    from arch import arch_model  # imported here so most of the package loads fast

    model = arch_model(window * 100, mean="constant", vol="garch", p=1, q=1, rescale=False)
    result = model.fit(disp="off", show_warning=False)
    if result.convergence_flag != 0:
        return None
    p = result.params
    return float(p["mu"]) / 100, float(p["omega"]) / 1e4, float(p["alpha[1]"]), float(p["beta[1]"])


def garch_filter(window: np.ndarray, params: Garch) -> tuple[np.ndarray, float]:
    """Daily variance for each day of the window, and the forecast for the next day.

    The recursion starts from the window's own sample variance.
    """
    mean, omega, alpha, beta = params
    shock = window - mean
    variance = np.empty(len(window))
    variance[0] = float(np.var(shock))
    for i in range(1, len(window)):
        variance[i] = omega + alpha * shock[i - 1] ** 2 + beta * variance[i - 1]
    nxt = omega + alpha * shock[-1] ** 2 + beta * variance[-1]
    return variance, float(nxt)


def fhs_risk(window: np.ndarray, params: Garch) -> Risk:
    """Filtered historical simulation: past shocks, rescaled to tomorrow's volatility."""
    mean = params[0]
    variance, nxt = garch_filter(window, params)
    shocks = (window - mean) / np.sqrt(variance)
    return empirical_risk(mean + np.sqrt(nxt) * shocks)


def rolling_fhs(returns: pd.Series, window: int, refit_every: int = 21) -> pd.DataFrame:
    """FHS with GARCH(1,1) refitted every `refit_every` days on the trailing window.

    Between refits the last parameters are reused and only the variance is updated
    (ADR 0004). If a refit does not converge, the previous parameters are kept. Days
    before the first converged fit get NaN.
    """
    values = returns.to_numpy(dtype=float)
    out = np.full((len(values), 3), np.nan)
    params: Garch | None = None
    for t in range(window, len(values)):
        past = values[t - window : t]
        if (t - window) % refit_every == 0:
            params = fit_garch(past) or params
        if params is not None:
            out[t] = fhs_risk(past, params)
    return pd.DataFrame(out, index=returns.index, columns=COLUMNS)


WINDOWS = {"hs250": 250, "hs500": 500, "normal250": 250, "fhs500": 500}
REFIT_EVERY = 21


def all_models(returns: pd.Series) -> dict[str, pd.DataFrame]:
    """Every model's daily VaR and ES table."""
    return {
        "hs250": rolling_historical(returns, WINDOWS["hs250"]),
        "hs500": rolling_historical(returns, WINDOWS["hs500"]),
        "normal250": rolling_normal(returns, WINDOWS["normal250"]),
        "fhs500": rolling_fhs(returns, WINDOWS["fhs500"], REFIT_EVERY),
    }


# GJR-GARCH(1,1) parameters: mean, omega, alpha, gamma, beta. After a loss the shock
# term is (alpha + gamma) * shock**2; after a gain it is alpha * shock**2.
Gjr = tuple[float, float, float, float, float]


def fit_gjr(window: np.ndarray) -> Gjr | None:
    """Fit a GJR-GARCH(1,1) with a constant mean. Returns None if the fit does not converge."""
    from arch import arch_model

    model = arch_model(window * 100, mean="constant", vol="garch", p=1, o=1, q=1, rescale=False)
    result = model.fit(disp="off", show_warning=False)
    if result.convergence_flag != 0:
        return None
    p = result.params
    return (
        float(p["mu"]) / 100,
        float(p["omega"]) / 1e4,
        float(p["alpha[1]"]),
        float(p["gamma[1]"]),
        float(p["beta[1]"]),
    )


def gjr_filter(window: np.ndarray, params: Gjr) -> tuple[np.ndarray, float]:
    """Daily variance for each day of the window, and the forecast for the next day.

    Same start as `garch_filter`. A loss feeds the next day's variance more than a gain
    of the same size when gamma is above zero.
    """
    mean, omega, alpha, gamma, beta = params
    shock = window - mean
    weight = alpha + gamma * (shock < 0)
    variance = np.empty(len(window))
    variance[0] = float(np.var(shock))
    for i in range(1, len(window)):
        variance[i] = omega + weight[i - 1] * shock[i - 1] ** 2 + beta * variance[i - 1]
    nxt = omega + weight[-1] * shock[-1] ** 2 + beta * variance[-1]
    return variance, float(nxt)


def fhs_risk_gjr(window: np.ndarray, params: Gjr) -> Risk:
    """Filtered historical simulation with the asymmetric variance filter."""
    mean = params[0]
    variance, nxt = gjr_filter(window, params)
    shocks = (window - mean) / np.sqrt(variance)
    return empirical_risk(mean + np.sqrt(nxt) * shocks)


def rolling_fhs_gjr(returns: pd.Series, window: int, refit_every: int = 21) -> pd.DataFrame:
    """Like `rolling_fhs`, with a GJR-GARCH(1,1) in place of the plain GARCH(1,1)."""
    values = returns.to_numpy(dtype=float)
    out = np.full((len(values), 3), np.nan)
    params: Gjr | None = None
    for t in range(window, len(values)):
        past = values[t - window : t]
        if (t - window) % refit_every == 0:
            params = fit_gjr(past) or params
        if params is not None:
            out[t] = fhs_risk_gjr(past, params)
    return pd.DataFrame(out, index=returns.index, columns=COLUMNS)
