"""Prices against known answers, and sensitivities against small bumps."""

from __future__ import annotations

import numpy as np
import pytest

from bank_var import pricing

S, K, T, R, Q, V = 100.0, 95.0, 0.25, 0.03, 0.02, 0.25


def price(s: float = S, t: float = T, r: float = R, v: float = V) -> float:
    return float(pricing.put(np.array([s]), K, t, np.array([r]), Q, np.array([v]))[0])


def test_put_matches_a_textbook_price() -> None:
    # Hull, Options, Futures and Other Derivatives: S=42, K=40, r=10%, vol=20%, six months.
    args = (np.array([42.0]), 40.0, 0.5, np.array([0.10]), 0.0, np.array([0.20]))
    assert pricing.put(*args)[0] == pytest.approx(0.81, abs=0.005)
    assert pricing.call(*args)[0] == pytest.approx(4.76, abs=0.005)


def test_put_call_parity() -> None:
    args = (np.array([S]), K, T, np.array([R]), Q, np.array([V]))
    gap = pricing.call(*args)[0] - pricing.put(*args)[0]
    assert gap == pytest.approx(S * np.exp(-Q * T) - K * np.exp(-R * T), abs=1e-10)


def test_put_matches_simulated_paths() -> None:
    normal = np.random.default_rng(1).standard_normal(400_000)
    end = S * np.exp((R - Q - V**2 / 2) * T + V * np.sqrt(T) * normal)
    simulated = float(np.exp(-R * T) * np.maximum(K - end, 0).mean())
    assert price() == pytest.approx(simulated, abs=0.03)


def test_greeks_match_small_bumps() -> None:
    g = pricing.put_greeks(S, K, T, R, Q, V)
    h = 1e-3
    assert g.delta == pytest.approx((price(s=S + h) - price(s=S - h)) / (2 * h), rel=1e-5)
    second = (price(s=S + 0.01) - 2 * price() + price(s=S - 0.01)) / 0.01**2
    assert g.gamma == pytest.approx(second, rel=1e-4)
    assert g.vega == pytest.approx((price(v=V + h) - price(v=V - h)) / (2 * h), rel=1e-4)
    assert g.rho == pytest.approx((price(r=R + h) - price(r=R - h)) / (2 * h), rel=1e-4)
    assert g.theta == pytest.approx((price(t=T - h) - price(t=T + h)) / (2 * h), rel=1e-4)


def test_curve_prices_its_own_bonds_at_face_value() -> None:
    par = np.array([[0.02, 0.025, 0.028, 0.03]])
    factors = pricing.discount_factors(par)
    five_year = 0.03 * 0.5 * factors.sum() + factors[0, -1]
    two_year = 0.025 * 0.5 * factors[0, :4].sum() + factors[0, 3]
    assert five_year == pytest.approx(1.0) and two_year == pytest.approx(1.0)


def test_flat_curve_gives_a_flat_par_rate() -> None:
    factors = pricing.discount_factors(np.full((1, 4), 0.04))
    assert pricing.par_rate(factors)[0] == pytest.approx(0.04)
    assert factors[0] == pytest.approx(1.02 ** -np.arange(1, 11))


def test_new_swap_is_worth_nothing_and_gains_when_rates_fall() -> None:
    par = np.array([[0.02, 0.025, 0.028, 0.03]])
    factors = pricing.discount_factors(par)
    fixed = float(pricing.par_rate(factors)[0])
    first = float((1 / factors[0, 0] - 1) / pricing.STEP)
    assert pricing.swap(factors, fixed, first)[0] == pytest.approx(0.0, abs=1e-12)
    lower = pricing.swap(pricing.discount_factors(par - 0.0001), fixed, first)[0]
    # The fixed leg moves like a five-year bond (duration about 4.6 years). The floating leg
    # moves like a half-year bill, because its first payment is already set.
    fixed_leg = 0.03 * 0.5 * factors.sum() + factors[0, -1]
    bumped = pricing.discount_factors(par - 0.0001)
    bond_gain = 0.03 * 0.5 * bumped.sum() + bumped[0, -1] - fixed_leg
    assert bond_gain == pytest.approx(0.00046, abs=0.00001)
    assert lower == pytest.approx(bond_gain - 0.5 * 0.0001, abs=0.000003)


def test_new_forward_is_worth_nothing_at_the_parity_rate() -> None:
    home, away = np.array([0.03]), np.array([0.05])
    strike = 1.35 * np.exp((0.03 - 0.05) * 0.25)
    assert pricing.forward(np.array([1.35]), strike, 0.25, home, away)[0] == pytest.approx(0.0)
