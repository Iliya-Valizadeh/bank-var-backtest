"""Backtests: compare each day's VaR with the loss that followed."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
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


def kupiec_range(n_obs: int, level: float, alpha: float = 0.05) -> tuple[int, int]:
    """Fewest and most exceptions in `n_obs` days that Kupiec's test does not reject.

    A model with the right exception rate lands in this range about 95% of the time.
    """
    if n_obs <= 0:
        raise ValueError("need observations > 0")
    kept = [n for n in range(n_obs + 1) if kupiec_pof(n, n_obs, level)[1] >= alpha]
    return min(kept), max(kept)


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


def nonoverlapping_zones(exc: pd.Series) -> dict[str, int]:
    """Basel zones of back-to-back 250-day blocks, from the first scored day.

    The trailing windows overlap, so their zones are strongly tied to each other. These
    blocks do not overlap, so each is a separate look. Days left over at the end are
    not counted.
    """
    blocks = len(exc) // BASEL_DAYS
    flags = exc.to_numpy(dtype=int)[: blocks * BASEL_DAYS].reshape(blocks, BASEL_DAYS)
    counts = flags.sum(axis=1)
    zones = [traffic_light(int(c)) for c in counts]
    return {
        "blocks": blocks,
        "green": zones.count("green"),
        "amber": zones.count("amber"),
        "red": zones.count("red"),
        "worst": int(counts.max()) if blocks else 0,
    }


def flag_stats(exc: pd.Series, level: float) -> dict[str, Any]:
    """Every statistic that follows from the exception flags alone.

    `reports/exceptions.csv` holds the flags, so `bank_var.verify` can rebuild these
    numbers from it with no price data.
    """
    n_exc, n_obs = int(exc.sum()), int(exc.size)
    lr, p_value = kupiec_pof(n_exc, n_obs, level)
    chris = christoffersen(exc, level)
    zones = trailing_zones(exc)
    counts = zones["count"].to_numpy(dtype=int)
    worst = pd.Timestamp(zones.index[int(np.argmax(counts))])
    return {
        "exceptions": n_exc,
        "expected": round(n_obs * (1 - level), 1),
        "exception_rate_pct": round(100 * n_exc / n_obs, 2),
        "kupiec_lr": round(lr, 2),
        "kupiec_p": round(p_value, 4),
        "christoffersen_ind_p": round(chris["p_ind"], 4),
        "christoffersen_cc_p": round(chris["p_cc"], 4),
        "back_to_back_exceptions": int(chris["back_to_back"]),
        "zone_days": {z: int((zones["zone"] == z).sum()) for z in ("green", "amber", "red")},
        "max_250d_exceptions": int(counts.max()),
        "max_250d_window_end": str(worst.date()),
        "latest_250d_exceptions": int(counts[-1]),
        "latest_zone": str(zones["zone"].iloc[-1]),
        "nonoverlapping_250d": nonoverlapping_zones(exc),
    }
