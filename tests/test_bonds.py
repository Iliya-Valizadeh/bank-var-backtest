from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bank_var import bonds


def test_par_bond_prices_at_100() -> None:
    assert bonds.price(3.25, 3.25) == pytest.approx(100.0)
    assert bonds.price(0.0, 0.0) == pytest.approx(100.0)


def test_price_falls_as_yield_rises() -> None:
    prices = bonds.price(np.array([2.0, 3.0, 4.0]), 3.0)
    assert prices[0] > 100 > prices[2]
    assert prices[1] == pytest.approx(100.0)


def test_zero_coupon_case_matches_discounting() -> None:
    # A 0% coupon at a 4% yield is just 100 discounted for 20 half-years at 2%.
    assert bonds.price(4.0, 0.0) == pytest.approx(100 / 1.02**20)


def test_return_is_carry_when_yield_is_flat() -> None:
    idx = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06"])
    out = bonds.bond_returns(pd.Series([3.0, 3.0, 3.0], index=idx))
    assert out.tolist() == pytest.approx([0.03 / 365, 0.03 * 3 / 365])


def test_small_yield_rise_loses_about_duration_times_the_move() -> None:
    idx = pd.to_datetime(["2020-01-02", "2020-01-03"])
    out = bonds.bond_returns(pd.Series([3.0, 3.01], index=idx))
    # Modified duration of a 10-year par bond at 3% with semiannual coupons:
    # (1 - 1.015^-20) / 0.03 = 8.58.
    duration = (1 - 1.015**-20) / 0.03
    assert out.iloc[0] == pytest.approx(-duration * 0.0001 + 0.03 / 365, rel=0.01)


def test_bond_returns_reject_gaps() -> None:
    idx = pd.to_datetime(["2020-01-02", "2020-01-03"])
    with pytest.raises(ValueError):
        bonds.bond_returns(pd.Series([3.0, np.nan], index=idx))
