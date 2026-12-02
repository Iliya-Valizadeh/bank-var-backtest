"""Backtests: compare each day's VaR with the loss that followed."""

from __future__ import annotations

import math

import pandas as pd

BASEL_DAYS = 250


def exceptions(returns: pd.Series, var: pd.Series) -> pd.Series:
    """True on days the loss was bigger than that day's VaR. Days with no VaR are dropped."""
    scored = var.notna()
    return (returns[scored] < -var[scored]).astype(bool)


def _log_likelihood(n_obs: int, n_exc: int, prob: float) -> float:
    """Binomial log likelihood without the constant, with 0 * log(0) taken as 0."""
    total = 0.0
    if n_obs - n_exc > 0:
        total += (n_obs - n_exc) * math.log1p(-prob)
    if n_exc > 0:
        total += n_exc * math.log(prob)
    return total


def kupiec_pof(n_exc: int, n_obs: int, level: float) -> tuple[float, float]:
    """Kupiec's proportion-of-failures test.

    Asks whether the share of exception days is far from 1 - level. Returns the
    likelihood ratio and its p-value from a chi-square with 1 degree of freedom.
    """
    if n_obs <= 0 or not 0 <= n_exc <= n_obs:
        raise ValueError("need 0 <= exceptions <= observations and observations > 0")
    expected = 1.0 - level
    observed = n_exc / n_obs
    ratio = -2.0 * (
        _log_likelihood(n_obs, n_exc, expected) - _log_likelihood(n_obs, n_exc, observed)
    )
    ratio = max(ratio, 0.0)
    # Survival function of chi-square(1): P(X > x) = erfc(sqrt(x / 2)).
    return ratio, math.erfc(math.sqrt(ratio / 2.0))


def traffic_light(n_exc: int, n_obs: int = BASEL_DAYS) -> str:
    """Basel zone for exceptions of a 99% VaR over 250 days (MAR32)."""
    if n_obs != BASEL_DAYS:
        raise ValueError("the Basel zones are set for 250 observations")
    if n_exc <= 4:
        return "green"
    if n_exc <= 9:
        return "amber"
    return "red"


def trailing_zones(exc: pd.Series) -> pd.DataFrame:
    """Exception count over the trailing 250 days, and its Basel zone, for each day."""
    count = exc.astype(int).rolling(BASEL_DAYS).sum().dropna().astype(int)
    zone = count.map(traffic_light)
    return pd.DataFrame({"count": count, "zone": zone})
