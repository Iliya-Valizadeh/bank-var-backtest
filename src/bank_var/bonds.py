"""Daily return of a 10-year Government of Canada bond, priced from the benchmark yield.

The bond is made up: each day the book holds a new 10-year bond that pays a coupon
equal to that day's yield, so it is priced at par. The next day it is priced again at
the new yield. Its return is that price change plus the coupon earned in between
(ADR 0003). No duration shortcut is used: the bond is fully priced.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MATURITY_YEARS = 10
PAYMENTS_PER_YEAR = 2


def price(yield_pct: float | np.ndarray, coupon_pct: float | np.ndarray) -> np.ndarray:
    """Price per 100 face of a bond with semiannual coupons and 10 years left."""
    y = np.asarray(yield_pct, dtype=float) / 100 / PAYMENTS_PER_YEAR
    c = np.asarray(coupon_pct, dtype=float) / 100 / PAYMENTS_PER_YEAR * 100
    n = MATURITY_YEARS * PAYMENTS_PER_YEAR
    discount = (1 + y) ** -n
    # Annuity factor; when the yield is 0 it is just n.
    with np.errstate(divide="ignore", invalid="ignore"):
        annuity = np.where(y == 0, n, (1 - discount) / np.where(y == 0, 1, y))
    return np.asarray(c * annuity + 100 * discount, dtype=float)


def bond_returns(yields_pct: pd.Series) -> pd.Series:
    """Return from each date in the index to the next, as a fraction of value.

    Yesterday's par bond is priced at today's yield, and the coupon is earned for the
    calendar days in between.
    """
    if yields_pct.isna().any():
        raise ValueError("yields have gaps")
    prev = yields_pct.shift(1).iloc[1:]
    today = yields_pct.iloc[1:]
    days = yields_pct.index.to_series().diff().dt.days.iloc[1:].to_numpy()
    price_change = price(today.to_numpy(), prev.to_numpy()) / 100 - 1
    carry = prev.to_numpy() / 100 * days / 365
    return pd.Series(price_change + carry, index=today.index, name="bond")
