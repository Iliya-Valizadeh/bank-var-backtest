"""One-day value at risk (VaR) models.

VaR here is a loss, written as a positive fraction of book value: 0.02 means the model
expects to lose more than 2% of the book on 1 day in 100 at the 99% level.
"""

from __future__ import annotations

from collections.abc import Callable
from statistics import NormalDist

import numpy as np
import pandas as pd

Model = Callable[[np.ndarray, float], float]


def historical_var(window: np.ndarray, level: float) -> float:
    """The loss that (1 - level) of the past days were worse than.

    Uses linear interpolation between the two nearest past days (ADR 0001).
    """
    return float(-np.quantile(window, 1.0 - level))


def normal_var(window: np.ndarray, level: float) -> float:
    """VaR if returns were normal, with the mean and standard deviation of the window."""
    mean = float(np.mean(window))
    sd = float(np.std(window, ddof=1))
    return -(mean + NormalDist().inv_cdf(1.0 - level) * sd)


# name: (model, window length in trading days)
MODELS: dict[str, tuple[Model, int]] = {
    "hs250": (historical_var, 250),
    "hs500": (historical_var, 500),
    "normal250": (normal_var, 250),
}


def rolling_forecast(returns: pd.Series, model: Model, window: int, level: float) -> pd.Series:
    """VaR for each day t, made only from the `window` days that end on day t - 1.

    Days without a full window get NaN. Nothing from day t or later is used for day t.
    """
    if window < 2:
        raise ValueError("window must hold at least 2 days")
    values = returns.to_numpy(dtype=float)
    out = np.full(len(values), np.nan)
    for t in range(window, len(values)):
        out[t] = model(values[t - window : t], level)
    return pd.Series(out, index=returns.index)
