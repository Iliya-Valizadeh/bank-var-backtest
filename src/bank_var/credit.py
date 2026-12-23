"""Prices for a corporate bond and a credit default swap.

Both use the half-yearly discount factors from `pricing.discount_factors` and one credit
spread. Like the other prices here, every function takes one row per market state.
"""

from __future__ import annotations

import numpy as np

from bank_var.pricing import STEP

RECOVERY = 0.40  # share of the face value a lender gets back after a default
QUARTER = 0.25  # a default swap's premium is paid every quarter
SMALLEST_SPREAD = 1e-4


def zero_rates(factors: np.ndarray, times: np.ndarray) -> np.ndarray:
    """Zero rate at any time: a straight line between the half years, flat before the first."""
    grid = STEP * np.arange(1, factors.shape[1] + 1)
    zero = -np.log(factors) / grid
    right = np.clip(np.searchsorted(grid, times), 1, len(grid) - 1)
    share = np.clip((times - grid[right - 1]) / STEP, 0.0, 1.0)
    return np.asarray(zero[:, right - 1] * (1 - share) + zero[:, right] * share, dtype=float)


def bond(factors: np.ndarray, spread: np.ndarray, coupon: float, aged: float = 0.0) -> np.ndarray:
    """Value per 1 of face value. `spread` has one column, or one for each payment."""
    left = STEP * np.arange(1, factors.shape[1] + 1) - aged
    discount = np.exp(-(zero_rates(factors, left) + spread) * left)
    return np.asarray(coupon * STEP * discount.sum(axis=1) + discount[:, -1], dtype=float)


def par_coupon(factors: np.ndarray, spread: np.ndarray) -> np.ndarray:
    """Coupon that makes a new bond worth its face value."""
    times = STEP * np.arange(1, factors.shape[1] + 1)
    discount = factors * np.exp(-spread * times)
    return np.asarray((1 - discount[:, -1]) / (STEP * discount.sum(axis=1)), dtype=float)


def _legs(factors: np.ndarray, spread: np.ndarray, aged: float) -> tuple[np.ndarray, np.ndarray]:
    """What protection pays, and what a premium of 1 a year is worth, per 1 of notional."""
    count = round(factors.shape[1] * STEP / QUARTER)
    end = QUARTER * np.arange(1, count + 1) - aged
    start = np.maximum(end - QUARTER, 0.0)
    middle = (start + end) / 2
    intensity = np.maximum(spread, SMALLEST_SPREAD) / (1 - RECOVERY)
    alive_end = np.exp(-intensity * end)
    default = np.exp(-intensity * start) - alive_end
    paid_out = np.exp(-zero_rates(factors, middle) * middle) * default
    discount = np.exp(-zero_rates(factors, end) * end)
    # A company that fails between two payments still owes the premium built up so far.
    premium = QUARTER * (discount * alive_end).sum(axis=1) + QUARTER / 2 * paid_out.sum(axis=1)
    return (1 - RECOVERY) * paid_out.sum(axis=1), premium


def fair_premium(factors: np.ndarray, spread: np.ndarray) -> np.ndarray:
    """Yearly premium that makes a new default swap worth nothing."""
    protection, premium = _legs(factors, spread, 0.0)
    return np.asarray(protection / premium, dtype=float)


def default_swap(
    factors: np.ndarray, spread: np.ndarray, premium: float, aged: float = 0.0
) -> np.ndarray:
    """Value per 1 of notional to the side that bought protection. `spread` has one column."""
    protection, unit = _legs(factors, spread, aged)
    return np.asarray(protection - premium * unit, dtype=float)
