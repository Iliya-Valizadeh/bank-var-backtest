"""Market risk capital under OSFI's standardized approach.

Follows chapter 9 of the Capital Adequacy Requirements, 2027 version. The paragraph behind
each rule is named next to it. Only the parts a desk with plain interest rate, credit, index
and currency positions needs are here. Sensitivities and results are in reporting currency.

https://www.osfi-bsif.gc.ca/sites/default/files/documents/2027-car-nfp-ch9-en.pdf
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import NamedTuple

import numpy as np

SCENARIOS = ("low", "medium", "high")
ROOT_TWO = float(np.sqrt(2))

# Interest rates: risk weight by maturity (paragraph 154), divided by the square root of two
# for the main currencies (156).
RATE_WEIGHT = {
    0.25: 0.017, 0.5: 0.017, 1.0: 0.016, 2.0: 0.013, 3.0: 0.012,
    5.0: 0.011, 10.0: 0.011, 15.0: 0.011, 20.0: 0.011, 30.0: 0.011,
}  # fmt: skip
RATE_ACROSS = 0.50  # paragraph 162

CREDIT_WEIGHT = {4: 0.03}  # investment grade industrials (165)
CREDIT_TENORS = (0.5, 1.0, 3.0, 5.0, 10.0)
CREDIT_TENOR, CREDIT_BASIS = 0.65, 0.999  # other maturity, other curve (166)

INDEX_WEIGHT = 0.15  # large advanced-economy index, bucket 12 (189)
INDEX_VEGA_WEIGHT = min(0.55 * float(np.sqrt(20 / 10)), 1.0)  # 20-day horizon (204)
DOLLAR_WEIGHT = 0.15 / ROOT_TWO  # paragraphs 199 and 200

DEFAULT_WEIGHT = {
    "AAA": 0.005, "AA": 0.02, "A": 0.03, "BBB": 0.06, "BB": 0.15,
    "B": 0.30, "CCC": 0.50, "unrated": 0.15, "defaulted": 1.0,
}  # fmt: skip
SENIOR_LOSS, SHARE_LOSS = 0.75, 1.0  # loss given default (225)
SHORTEST = 0.25  # maturities under three months count as three months (231)


class Bucket(NamedTuple):
    """Weighted sensitivities in one bucket and the correlations between them."""

    weighted: np.ndarray
    within: np.ndarray


class CurvatureBucket(NamedTuple):
    """Loss beyond delta after a shock up and a shock down, one entry per risk factor."""

    up: np.ndarray
    down: np.ndarray
    within: np.ndarray


class Name(NamedTuple):
    """Net loss if one issuer fails overnight, and that issuer's rating."""

    loss: float  # above zero when a default hurts
    rating: str


def correlation(value: np.ndarray, scenario: str) -> np.ndarray:
    """A prescribed correlation under the low, medium or high case (paragraph 118)."""
    value = np.asarray(value, dtype=float)
    if scenario == "high":
        return np.asarray(np.minimum(1.25 * value, 1.0), dtype=float)
    if scenario == "low":
        return np.asarray(np.maximum(2 * value - 1, 0.75 * value), dtype=float)
    return value


def rate_correlation(tenors: Sequence[float]) -> np.ndarray:
    """Correlation between maturities of one curve (paragraph 158 and its footnote)."""
    t = np.asarray(tenors, dtype=float)
    gap = np.abs(t[:, None] - t[None, :]) / np.minimum(t[:, None], t[None, :])
    return np.asarray(np.maximum(np.exp(-0.03 * gap), 0.40), dtype=float)


def credit_correlation(tenors: Sequence[float], curves: Sequence[str]) -> np.ndarray:
    """Correlation between spreads of the same issuer (paragraph 166)."""
    t, c = np.asarray(tenors, dtype=float), np.asarray(curves)
    tenor = np.where(t[:, None] == t[None, :], 1.0, CREDIT_TENOR)
    basis = np.where(c[:, None] == c[None, :], 1.0, CREDIT_BASIS)
    return np.asarray(tenor * basis, dtype=float)


def _off_diagonal(within: np.ndarray, scenario: str) -> np.ndarray:
    out = correlation(within, scenario).copy()
    np.fill_diagonal(out, 1.0)
    return out


def linear_charge(buckets: Sequence[Bucket], across: float, scenario: str) -> float:
    """Delta or vega charge for one risk class (paragraph 116)."""
    size, net = [], []
    for weighted, within in buckets:
        rho = _off_diagonal(within, scenario)
        size.append(float(np.sqrt(max(0.0, weighted @ rho @ weighted))))
        net.append(float(weighted.sum()))
    k, s = np.array(size), np.array(net)
    gamma = float(correlation(np.array(across), scenario))
    total = _across(k, s, gamma)
    if total < 0:
        total = _across(k, np.clip(s, -k, k), gamma)
    return float(np.sqrt(max(total, 0.0)))


def _across(k: np.ndarray, s: np.ndarray, gamma: float) -> float:
    return float((k**2).sum() + gamma * (s.sum() ** 2 - (s**2).sum()))


def curvature_loss(
    value_up: float, value_down: float, value: float, weight: float, delta: float
) -> tuple[float, float]:
    """Loss beyond delta for a shock of `weight` up and down (paragraph 117)."""
    return -(value_up - value - weight * delta), -(value_down - value + weight * delta)


def curvature_charge(buckets: Sequence[CurvatureBucket], across: float, scenario: str) -> float:
    """Curvature charge for one risk class. Correlations are squared first (212, 213)."""
    size, net = [], []
    for up, down, within in buckets:
        rho = _off_diagonal(np.asarray(within) ** 2, scenario)
        sides = [(_one_side(side, rho), float(side.sum())) for side in (up, down)]
        k, s = max(sides)
        size.append(k)
        net.append(s)
    k_all, s_all = np.array(size), np.array(net)
    gamma = float(correlation(np.array(across**2), scenario))
    pairs = np.outer(s_all, s_all) * ~np.logical_and.outer(s_all < 0, s_all < 0)
    np.fill_diagonal(pairs, 0.0)
    return float(np.sqrt(max(0.0, (k_all**2).sum() + gamma * pairs.sum())))


def _one_side(loss: np.ndarray, rho: np.ndarray) -> float:
    pairs = rho * np.outer(loss, loss) * ~np.logical_and.outer(loss < 0, loss < 0)
    np.fill_diagonal(pairs, 0.0)
    return float(np.sqrt(max(0.0, (np.maximum(loss, 0) ** 2).sum() + pairs.sum())))


def jump_to_default(notional: float, market_value: float, loss_share: float, years: float) -> float:
    """Loss if the issuer fails today, for a long (above zero) or short position (224, 228).

    `notional` and `market_value` carry the sign of the position.
    """
    gross = loss_share * notional + (market_value - notional)
    kept = max(gross, 0.0) if notional >= 0 else min(gross, 0.0)
    return kept * min(max(years, SHORTEST), 1.0)


def default_charge(names: Sequence[Name]) -> float:
    """Default risk charge for one bucket of issuers (paragraphs 236 to 238)."""
    long = [n for n in names if n.loss > 0]
    short = [n for n in names if n.loss < 0]
    total_long = sum(n.loss for n in long)
    if not total_long:
        return 0.0
    benefit = total_long / (total_long - sum(n.loss for n in short))
    weighted_long = sum(DEFAULT_WEIGHT[n.rating] * n.loss for n in long)
    weighted_short = sum(DEFAULT_WEIGHT[n.rating] * -n.loss for n in short)
    return max(weighted_long - benefit * weighted_short, 0.0)


def sensitivities_charge(parts: Mapping[str, Mapping[str, float]]) -> tuple[str, float]:
    """The worst of the three correlation cases, added up over every part (119)."""
    totals = {scenario: sum(p[scenario] for p in parts.values()) for scenario in SCENARIOS}
    worst = max(totals, key=lambda s: totals[s])
    return worst, totals[worst]
