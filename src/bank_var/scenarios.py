"""Stress scenarios for a book of several assets: replays, set shocks and simulated paths.

Replays use what markets did in six past episodes. Set shocks are round numbers chosen
by hand. Simulated paths draw blocks of real days, so assets keep moving together the way
they did, and are tested against what happened next.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from bank_var import backtest, bonds

# First and last day of each episode. Fixed before any loss was computed.
REPLAYS: dict[str, tuple[str, str]] = {
    "Financial crisis, 2008": ("2008-09-12", "2008-11-20"),
    "US downgrade, 2011": ("2011-07-22", "2011-08-08"),
    "Oil slump, 2016": ("2015-12-01", "2016-01-20"),
    "Covid crash, 2020": ("2020-02-20", "2020-03-23"),
    "Rate rise, 2022": ("2022-01-04", "2022-10-14"),
    "Tariff shock, 2025": ("2025-04-02", "2025-04-08"),
}
HORIZON = 10
HISTORY = 1000
BLOCK = 5
PATHS = 5000
LEVEL = 0.99


def replay(
    returns: pd.DataFrame, weights: dict[str, float], start: str, end: str
) -> dict[str, float]:
    """Return of each asset times its weight over the episode, with no trading in between."""
    part = returns.loc[(returns.index > pd.Timestamp(start)) & (returns.index <= pd.Timestamp(end))]
    if part.empty:
        raise ValueError(f"no returns between {start} and {end}")
    total = (1 + part).prod() - 1
    return {name: float(weight * total[name]) for name, weight in weights.items()}


def bond_shock(yield_pct: float, rise_pct: float) -> float:
    """Return of a 10-year par bond if its yield rises by `rise_pct` points in one step."""
    after = bonds.price(np.array([yield_pct + rise_pct]), np.array([yield_pct]))[0]
    return float(after) / 100 - 1


def set_shocks(yield_pct: float) -> dict[str, dict[str, float]]:
    """Four hand-made shocks. An asset that is not named does not move."""
    return {
        "Stocks fall 30%": {"bank_stocks": -0.30, "us_stocks": -0.30},
        "Yields rise 2 points": {"bond": bond_shock(yield_pct, 2.0)},
        "Commodities fall 40%, gold 10%": {"commodities": -0.40, "gold": -0.10},
        "Canadian dollar gains 10%": {
            name: -0.10 for name in ("usd", "eur", "us_stocks", "gold", "commodities")
        },
    }


def apply_shock(weights: dict[str, float], shock: dict[str, float]) -> dict[str, float]:
    """Loss or gain of each asset, as a share of the whole book."""
    unknown = set(shock) - set(weights)
    if unknown:
        raise ValueError(f"shock names assets that are not in the book: {sorted(unknown)}")
    return {name: weight * shock.get(name, 0.0) for name, weight in weights.items()}


def block_paths(
    values: np.ndarray, rng: np.random.Generator, horizon: int, paths: int, block: int
) -> np.ndarray:
    """Sum of daily returns over `horizon` days for each path, built from blocks of real days."""
    if len(values) < block:
        raise ValueError("history is shorter than one block")
    blocks = -(-horizon // block)
    starts = rng.integers(0, len(values) - block + 1, size=(paths, blocks))
    days = (starts[:, :, None] + np.arange(block)).reshape(paths, -1)[:, :horizon]
    return np.asarray(values[days].sum(axis=1), dtype=float)


def simulated_losses(
    book: pd.Series,
    horizon: int = HORIZON,
    history: int = HISTORY,
    paths: int = PATHS,
    block: int = BLOCK,
    seed: int = 7,
) -> pd.DataFrame:
    """Test the simulated 99% ten-day loss on back-to-back ten-day periods.

    At the start of each period the paths use only the `history` days before it.
    """
    rng = np.random.default_rng(seed)
    values = book.to_numpy(dtype=float)
    rows = []
    for start in range(history, len(values) - horizon + 1, horizon):
        sums = block_paths(values[start - history : start], rng, horizon, paths, block)
        rows.append(
            {
                "date": book.index[start],
                "limit": -float(np.quantile(sums, 1 - LEVEL)),
                "loss": -float(values[start : start + horizon].sum()),
            }
        )
    out = pd.DataFrame(rows).set_index("date")
    out["exceeded"] = out["loss"] > out["limit"]
    return out


def score_simulated(table: pd.DataFrame) -> dict[str, float | int]:
    """How often the ten-day loss beat the simulated 99% line, with a Kupiec test."""
    n, hits = len(table), int(table["exceeded"].sum())
    _, p = backtest.kupiec_pof(hits, n, LEVEL)
    return {
        "periods": n,
        "exceeded": hits,
        "expected": round(n * (1 - LEVEL), 1),
        "kupiec_p": round(p, 4),
        "latest_limit_pct": round(100 * float(table["limit"].iloc[-1]), 2),
    }
