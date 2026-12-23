"""The capital rule against numbers printed in the guideline and examples worked by hand."""

from __future__ import annotations

import numpy as np
import pytest

from bank_var import capital as cap

# Table 2 of the guideline, in percent: correlation between maturities of one rate curve.
TENORS = (0.25, 0.5, 1, 2, 3, 5, 10, 15, 20, 30)
TABLE_2 = """
100.0 97.0 91.4 81.1 71.9 56.6 40.0 40.0 40.0 40.0
97.0 100.0 97.0 91.4 86.1 76.3 56.6 41.9 40.0 40.0
91.4 97.0 100.0 97.0 94.2 88.7 76.3 65.7 56.6 41.9
81.1 91.4 97.0 100.0 98.5 95.6 88.7 82.3 76.3 65.7
71.9 86.1 94.2 98.5 100.0 98.0 93.2 88.7 84.4 76.3
56.6 76.3 88.7 95.6 98.0 100.0 97.0 94.2 91.4 86.1
40.0 56.6 76.3 88.7 93.2 97.0 100.0 98.5 97.0 94.2
40.0 41.9 65.7 82.3 88.7 94.2 98.5 100.0 99.0 97.0
40.0 40.0 56.6 76.3 84.4 91.4 97.0 99.0 100.0 98.5
40.0 40.0 41.9 65.7 76.3 86.1 94.2 97.0 98.5 100.0
"""


def test_rate_correlations_match_the_printed_table() -> None:
    printed = np.array([row.split() for row in TABLE_2.split("\n") if row], dtype=float)
    assert np.allclose(100 * cap.rate_correlation(TENORS), printed, atol=0.051)


def test_credit_correlation_and_vega_weight_match_the_printed_examples() -> None:
    same_issuer = cap.credit_correlation([5, 10], ["bond", "swap"])[0, 1]
    assert round(100 * 0.35 * same_issuer, 2) == 22.73  # footnote 44, two issuers
    assert round(100 * cap.INDEX_VEGA_WEIGHT, 2) == 77.78  # table 13


def test_correlation_cases() -> None:
    assert cap.correlation(np.array(0.9), "high") == 1.0
    assert cap.correlation(np.array(0.9), "low") == pytest.approx(0.8)
    assert cap.correlation(np.array(0.5), "low") == pytest.approx(0.375)
    assert cap.correlation(np.array(0.5), "medium") == 0.5


def test_two_buckets_worked_by_hand() -> None:
    first = cap.Bucket(np.array([100.0, -60.0]), np.array([[1, 0.5], [0.5, 1]]))
    second = cap.Bucket(np.array([80.0]), np.ones((1, 1)))
    # 100^2 + 60^2 - 2*0.5*100*60 = 7600, plus 80^2, plus 2*0.5*40*80 across buckets.
    assert cap.linear_charge([first, second], 0.5, "medium") == pytest.approx(17_200**0.5)


def test_a_negative_total_uses_the_capped_version() -> None:
    long = cap.Bucket(np.ones(16), np.eye(16))
    short = cap.Bucket(-np.ones(16), np.eye(16))
    # 16 + 16 - 16*16 is below zero, so each net is capped at 4: 32 - 16 = 16.
    assert cap.linear_charge([long, short], 0.5, "medium") == pytest.approx(4.0)


def test_curvature_is_zero_for_a_straight_line_and_only_charges_the_seller() -> None:
    assert cap.curvature_loss(115.0, 85.0, 100.0, 0.15, 100.0) == pytest.approx((0, 0))
    one = np.ones((1, 1))
    sold, bought = np.array([30.0]), np.array([-30.0])
    assert cap.curvature_charge([cap.CurvatureBucket(sold, sold / 2, one)], 0, "high") == 30
    assert cap.curvature_charge([cap.CurvatureBucket(bought, bought, one)], 0, "high") == 0


def test_curvature_ignores_pairs_of_gains() -> None:
    within = np.array([[1, 0.5], [0.5, 1]])
    both = cap.CurvatureBucket(np.array([10.0, 20.0]), np.array([-10.0, -20.0]), within)
    # Correlations are squared: 100 + 400 + 2*0.25*10*20 = 600.
    assert cap.curvature_charge([both], 0.5, "medium") == pytest.approx(600**0.5)
    gains = cap.CurvatureBucket(np.array([-10.0]), np.array([-10.0]), np.ones((1, 1)))
    assert cap.curvature_charge([gains, gains], 0.5, "medium") == 0


def test_default_risk_examples() -> None:
    # Paragraph 228: a one-month future hedged with the shares counts as three months each.
    future = cap.jump_to_default(-10.0, -10.0, cap.SHARE_LOSS, 1 / 12)
    shares = cap.jump_to_default(10.0, 10.0, cap.SHARE_LOSS, 0.25)
    assert (future, shares, future + shares) == (-2.5, 2.5, 0.0)
    # A senior bond of 100 that already fell to 90 can lose 65 more.
    assert cap.jump_to_default(100.0, 90.0, cap.SENIOR_LOSS, 5) == 65
    long, short = cap.Name(100.0, "BBB"), cap.Name(-50.0, "A")
    # Benefit 100/150, so 6% of 100 less two thirds of 3% of 50.
    assert cap.default_charge([long, short]) == pytest.approx(5.0)
    assert cap.default_charge([short]) == 0


def test_the_worst_case_is_picked_after_adding_the_parts() -> None:
    parts = {"a": {"low": 5, "medium": 4, "high": 3}, "b": {"low": 1, "medium": 2, "high": 6}}
    assert cap.sensitivities_charge(parts) == ("high", 9)
