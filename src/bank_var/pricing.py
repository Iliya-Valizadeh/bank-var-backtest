"""Prices for an index option, an interest rate swap and a currency forward.

Every function takes numpy arrays, so one contract can be priced under hundreds of market
moves at once. Rates are decimals, times are in years, and one trading day is 1/252.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
from scipy.special import ndtr

DAY = 1 / 252
KNOTS = np.array([0.25, 2.0, 3.0, 5.0])  # maturities of the Canadian yields used
STEP = 0.5  # a swap pays every half year


class Greeks(NamedTuple):
    """How an option's price reacts to small moves, per unit of the underlying."""

    delta: float  # per 1 of index
    gamma: float  # change in delta per 1 of index
    vega: float  # per 1.00 of volatility
    rho: float  # per 1.00 of interest rate
    theta: float  # per year that passes


def _d1_d2(
    spot: np.ndarray, strike: float, time: float, rate: np.ndarray, div: float, vol: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    root = vol * np.sqrt(time)
    d1 = (np.log(spot / strike) + (rate - div + vol**2 / 2) * time) / root
    return d1, d1 - root


def put(
    spot: np.ndarray, strike: float, time: float, rate: np.ndarray, div: float, vol: np.ndarray
) -> np.ndarray:
    """Black-Scholes price of a European put."""
    d1, d2 = _d1_d2(spot, strike, time, rate, div, vol)
    price = strike * np.exp(-rate * time) * ndtr(-d2) - spot * np.exp(-div * time) * ndtr(-d1)
    return np.asarray(price, dtype=float)


def call(
    spot: np.ndarray, strike: float, time: float, rate: np.ndarray, div: float, vol: np.ndarray
) -> np.ndarray:
    """Black-Scholes price of a European call."""
    d1, d2 = _d1_d2(spot, strike, time, rate, div, vol)
    price = spot * np.exp(-div * time) * ndtr(d1) - strike * np.exp(-rate * time) * ndtr(d2)
    return np.asarray(price, dtype=float)


def put_greeks(
    spot: float, strike: float, time: float, rate: float, div: float, vol: float
) -> Greeks:
    """Closed-form sensitivities of a put."""
    one, two = _d1_d2(np.asarray(spot), strike, time, np.asarray(rate), div, np.asarray(vol))
    d1, d2 = float(one), float(two)
    density = float(np.exp(-(d1**2) / 2) / np.sqrt(2 * np.pi))
    held, owed = np.exp(-div * time), np.exp(-rate * time)
    below, exercised = float(ndtr(-d1)), float(ndtr(-d2))
    decay = -spot * held * density * vol / (2 * np.sqrt(time))
    return Greeks(
        delta=float(-held * below),
        gamma=float(held * density / (spot * vol * np.sqrt(time))),
        vega=float(spot * held * density * np.sqrt(time)),
        rho=float(-strike * time * owed * exercised),
        theta=float(decay - div * spot * held * below + rate * strike * owed * exercised),
    )


def discount_factors(par: np.ndarray) -> np.ndarray:
    """Discount factors at each half year, from yields at `KNOTS`.

    `par` has one row per market state. A yield is read as the coupon of a bond worth its
    face value, yields between two knots lie on a straight line, and the factors are
    solved one payment at a time.
    """
    times = np.arange(STEP, KNOTS[-1] + STEP / 2, STEP)
    right = np.clip(np.searchsorted(KNOTS, times), 1, len(KNOTS) - 1)
    share = (times - KNOTS[right - 1]) / (KNOTS[right] - KNOTS[right - 1])
    coupons = (par[:, right - 1] * (1 - share) + par[:, right] * share) * STEP
    out: np.ndarray = np.empty(coupons.shape)
    paid = np.zeros(len(par))
    for i in range(len(times)):
        out[:, i] = (1 - coupons[:, i] * paid) / (1 + coupons[:, i])
        paid = paid + out[:, i]
    return out


def par_rate(factors: np.ndarray) -> np.ndarray:
    """Fixed rate that makes a new swap worth nothing."""
    return np.asarray((1 - factors[:, -1]) / (STEP * factors.sum(axis=1)), dtype=float)


def swap(factors: np.ndarray, fixed: float, first_float: float, aged: float = 0.0) -> np.ndarray:
    """Value, per 1 of notional, of receiving `fixed` and paying the floating rate.

    `aged` is the time since the swap began. The first floating payment was set that day.
    """
    times = STEP * np.arange(1, factors.shape[1] + 1)
    zero = -np.log(factors) / times
    left = times - aged
    # Zero rates at the shorter times: straight line between the half years, flat before.
    before = np.concatenate([zero[:, :1], zero[:, :-1]], axis=1)
    discount = np.exp(-(before * (aged / STEP) + zero * (1 - aged / STEP)) * left)
    fixed_leg = fixed * STEP * discount.sum(axis=1) + discount[:, -1]
    floating_leg = (1 + first_float * STEP) * discount[:, 0]
    return np.asarray(fixed_leg - floating_leg, dtype=float)


def forward(
    spot: np.ndarray, strike: float, time: float, home: np.ndarray, away: np.ndarray
) -> np.ndarray:
    """Value in home currency of buying 1 unit of the away currency at `strike` later."""
    return np.asarray(spot * np.exp(-away * time) - strike * np.exp(-home * time), dtype=float)
