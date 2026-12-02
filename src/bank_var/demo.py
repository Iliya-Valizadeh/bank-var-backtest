"""Offline demo: the same backtest on simulated returns. No downloads, no keys.

The returns come from a GARCH(1,1) process, so calm and stormy stretches alternate the
way real bank-stock returns do. Run with `make demo`.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from bank_var.evaluate import forecasts, score

SEED = 7


def simulate(days: int = 3000, seed: int = SEED) -> pd.Series:
    """Daily returns from a GARCH(1,1) with normal shocks and a 1% long-run daily sd."""
    rng = np.random.default_rng(seed)
    alpha, beta = 0.08, 0.90
    omega = 0.01**2 * (1 - alpha - beta)  # long-run variance = omega / (1 - a - b)
    variance = omega / (1 - alpha - beta)
    out = np.empty(days)
    for t in range(days):
        out[t] = np.sqrt(variance) * rng.standard_normal()
        variance = omega + alpha * out[t] ** 2 + beta * variance
    dates = pd.bdate_range("2000-01-03", periods=days)
    return pd.Series(out, index=dates, name="book")


def main() -> None:
    returns = simulate()
    tables = forecasts(returns)
    scored = len(next(iter(tables.values())))
    print(f"Simulated {returns.size} days; scored {scored} days at 99% VaR")
    print(f"{'model':<10} {'exceptions':>10} {'expected':>9} {'kupiec p':>9} {'cc p':>7}")
    for name, m in score(returns, tables).items():
        print(
            f"{name:<10} {m['exceptions']:>10} {m['expected']:>9} "
            f"{m['kupiec_p']:>9.4f} {m['christoffersen_cc_p']:>7.4f}"
        )


if __name__ == "__main__":
    main()
