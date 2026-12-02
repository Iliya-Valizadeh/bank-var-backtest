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


def christoffersen(exc: pd.Series, level: float) -> dict[str, float]:
    """Christoffersen's independence and conditional coverage tests.

    Independence asks whether an exception is more likely the day after another one.
    Conditional coverage adds Kupiec's test, so it checks the share and the bunching
    together. p-values come from chi-square with 1 and 2 degrees of freedom.
    """
    flags = exc.to_numpy(dtype=int)
    if flags.size < 2:
        raise ValueError("need at least 2 days")
    prev, cur = flags[:-1], flags[1:]
    n00 = int(((prev == 0) & (cur == 0)).sum())
    n01 = int(((prev == 0) & (cur == 1)).sum())
    n10 = int(((prev == 1) & (cur == 0)).sum())
    n11 = int(((prev == 1) & (cur == 1)).sum())
    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)
    split = _log_likelihood(n00 + n01, n01, pi01) + _log_likelihood(n10 + n11, n11, pi11)
    pooled = _log_likelihood(n00 + n01 + n10 + n11, n01 + n11, pi)
    lr_ind = max(-2.0 * (pooled - split), 0.0)
    lr_pof, _ = kupiec_pof(int(flags.sum()), int(flags.size), level)
    lr_cc = lr_ind + lr_pof
    return {
        "lr_ind": lr_ind,
        "p_ind": math.erfc(math.sqrt(lr_ind / 2.0)),
        "lr_cc": lr_cc,
        # Survival function of chi-square(2): P(X > x) = exp(-x / 2).
        "p_cc": math.exp(-lr_cc / 2.0),
        "back_to_back": n11,
    }


def es_ratio(returns: pd.Series, var_es: pd.Series, es: pd.Series) -> tuple[int, float]:
    """On days the loss beat the 97.5% VaR: count, and mean real loss over mean forecast ES.

    A ratio near 1 means ES sized those losses well; above 1 means ES was too small. This
    is a simple check, not a formal test.
    """
    hit = (returns < -var_es) & var_es.notna()
    if not hit.any():
        return 0, float("nan")
    return int(hit.sum()), float((-returns[hit]).mean() / es[hit].mean())
