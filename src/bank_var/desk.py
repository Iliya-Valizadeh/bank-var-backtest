"""A trading desk with credit risk: VaR, regulatory capital and the Fed's market shock.

The desk is the options and swaps book plus a corporate bond and a default swap that covers
part of it. The positions, the models and the choices were fixed in ADR 0009 before anything
was run. Run with `make desk`. Writes reports/desk.json, one line per day in
reports/desk_daily.csv, one line per capital date in reports/desk_capital.csv, and one chart.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from bank_var import backtest, boc, capital, credit, markets, plots, prices, pricing
from bank_var import options_book as ob
from bank_var.var_models import VAR_LEVEL, empirical_risk

REPORTS = Path("reports")
US_CURVE = {"us_2y": "DGS2", "us_3y": "DGS3", "us_5y": "DGS5"}
BAA, US_10Y = "DBAA", "DGS10"  # Moody's Baa bond yield and the 10-year Treasury
FACTORS = (*ob.FACTORS, *US_CURVE, "spread")
WIDTH = len(ob.FACTORS)
US = [FACTORS.index(name) for name in ("us_3m", *US_CURVE)]
CANADA = [FACTORS.index(name) for name in ob.RATES]
INDEX, VOL, USD, SPREAD = (FACTORS.index(n) for n in ("index", "vol", "usd", "spread"))

BOND_USD, COVER_USD, BOND_YEARS = 5_000_000, 3_000_000, 5.0
RATING, CREDIT_BUCKET, INDEX_NAMES = "BBB", 4, 500
PRODUCTS = (*ob.PRODUCTS, "bond", "default_swap")
CAPITAL_EVERY = 21
SMALL = 1e-4

# Severely adverse market shock, 2026. Rates and spreads in points, volatility in points.
FED_SOURCE = (
    "https://www.federalreserve.gov/supervisionreg/files/"
    "2026_Final_Severely_Adverse_Market_Shock_simplified-shocks.xlsx"
)
FED_SHOCK = {
    "index": -0.15,  # US shares
    "vol": 0.155,  # one-month volatility of US shares
    "cad_in_usd": -0.041,
    "us_3m": 0.0087, "us_2y": 0.00888, "us_3y": 0.00894, "us_5y": 0.00902,  # Treasuries
    "ca_3m": 0.00621, "ca_2y": 0.00698, "ca_3y": 0.00722, "ca_5y": 0.0075,  # swap curve
    "spread": 0.035,  # BBB bonds
    "swap_spread": 0.0137,  # BBB default swaps
}  # fmt: skip


def load_factors(
    raw: Path,
    refresh: bool = False,
    fetch: prices.Fetcher = markets.fetch_window,
    fetch_boc: boc.YieldFetcher = boc.fetch_series,
    fetch_fed: boc.YieldFetcher = markets.fetch_fed,
) -> pd.DataFrame:
    """The options book's markets plus three Treasury yields and the credit spread."""
    base = ob.load_factors(raw, refresh, fetch, fetch_boc, fetch_fed)
    extra = {
        series: markets.load_series(series, raw / f"desk_{series}.csv", refresh, fetch_fed) / 100
        for series in (*US_CURVE.values(), BAA, US_10Y)
    }
    for name, series in US_CURVE.items():
        base[name] = extra[series]
    base["spread"] = extra[BAA] - extra[US_10Y]
    table = base.dropna()
    if (table["spread"] <= 0).any():
        raise ValueError("a credit spread is not above zero")
    return table[list(FACTORS)]


class Desk:
    """Every position as set up at one evening's market."""

    def __init__(self, state: np.ndarray) -> None:
        self.state = state
        self.book = ob.Book(state[:WIDTH])
        factors, spread = pricing.discount_factors(state[None, US]), state[None, [SPREAD]]
        self.coupon = float(credit.par_coupon(factors, spread)[0])
        self.premium = float(credit.fair_premium(factors, spread)[0])

    def full(
        self,
        change: np.ndarray,
        aged: float = pricing.DAY,
        swap_spread: np.ndarray | None = None,
    ) -> np.ndarray:
        """Gain of each product after `aged` years, in Canadian dollars.

        Rows are market moves, columns follow `PRODUCTS`. `swap_spread` is the move in the
        default swap's spread when it differs from the bond's.
        """
        market = ob.shift(self.state, change)
        factors = pricing.discount_factors(market[:, US])
        spread = np.maximum(market[:, [SPREAD]], credit.SMALLEST_SPREAD)
        cover = spread if swap_spread is None else self.state[SPREAD] + swap_spread[:, None]
        # The bond is bought with US dollars borrowed for the day at the three-month rate.
        funding = self.state[US[0]] * aged
        bond = credit.bond(factors, spread, self.coupon, aged) - 1 - funding
        swap = credit.default_swap(factors, cover, self.premium, aged)
        dollar = market[:, USD]
        return np.column_stack(
            [
                self.book.full(change[:, :WIDTH], aged),
                BOND_USD * bond * dollar,
                COVER_USD * swap * dollar,
            ]
        )

    def _slope(self, column: int, size: float) -> np.ndarray:
        """Gain of each product per unit of one market move, with no time passing."""
        change = np.zeros((1, len(FACTORS)))
        change[0, column] = np.log1p(size) if column < ob.LOG_FACTORS else size
        return np.asarray(self.full(change, aged=0.0)[0] / size, dtype=float)

    def bond_spread_slopes(self) -> np.ndarray:
        """The bond's sensitivity to the spread at each of the rule's maturities."""
        factors = pricing.discount_factors(self.state[None, US])
        paid = pricing.STEP * np.arange(1, factors.shape[1] + 1)
        flat = np.full((1, len(paid)), self.state[SPREAD])
        out = []
        for tenor in capital.CREDIT_TENORS:
            unit = np.array([1.0 if t == tenor else 0.0 for t in capital.CREDIT_TENORS])
            weight = np.interp(paid, capital.CREDIT_TENORS, unit)
            up = credit.bond(factors, flat + SMALL * weight, self.coupon)[0]
            out.append((up - credit.bond(factors, flat, self.coupon)[0]) / SMALL)
        return np.asarray(np.array(out) * BOND_USD * self.state[USD], dtype=float)


def sensitivities(state: np.ndarray) -> pd.DataFrame:
    """Every number the capital rule needs from the desk, one row each, in Canadian dollars.

    `amount` is the sensitivity. Curvature rows hold the loss beyond delta for the shock
    up and down. Default rows hold the net loss if that name fails.
    """
    desk = Desk(state)
    rows: list[dict[str, Any]] = []
    tenors = [float(k) for k in pricing.KNOTS]
    for bucket, columns in (("CAD", CANADA), ("USD", US)):
        for tenor, column in zip(tenors, columns, strict=True):
            amount = desk._slope(column, SMALL).sum()
            rows.append({"part": "rates_delta", "bucket": bucket, "tenor": tenor, "a": amount})
    for tenor, amount in zip(capital.CREDIT_TENORS, desk.bond_spread_slopes(), strict=True):
        rows.append({"part": "credit_delta", "bucket": "bond", "tenor": tenor, "a": amount})
    swap = desk._slope(SPREAD, SMALL)[PRODUCTS.index("default_swap")]
    rows.append({"part": "credit_delta", "bucket": "default_swap", "tenor": 5.0, "a": swap})

    # The index slope is the model's own delta, which the rule allows (paragraph 129).
    book, spot, usd = desk.book, state[INDEX], state[USD]
    option_delta = -book.units * book.greeks.delta * spot * usd
    hedge_delta = book.units * book.greeks.delta * spot * usd
    rows.append({"part": "index_delta", "bucket": "option", "a": option_delta})
    rows.append({"part": "index_delta", "bucket": "hedge", "a": hedge_delta})
    vega = -book.units * book.greeks.vega * state[VOL] * usd
    rows.append({"part": "index_vega", "bucket": "option", "a": vega})
    dollar = desk._slope(USD, 0.01).sum()
    rows.append({"part": "dollar_delta", "bucket": "USD", "a": dollar})

    option = PRODUCTS.index("option")
    rate = capital.RATE_WEIGHT[0.25] / capital.ROOT_TWO
    rate_delta = -book.units * book.greeks.rho * usd
    for part, columns, size, delta in (
        ("index_curvature", [INDEX], capital.INDEX_WEIGHT, option_delta),
        ("rates_curvature", US, rate, rate_delta),
    ):
        moved = np.zeros((2, len(FACTORS)))
        for sign, row in ((1, 0), (-1, 1)):
            shock = np.log1p(sign * size) if part == "index_curvature" else sign * size
            moved[row, columns] = shock
        up, down = desk.full(moved, aged=0.0)[:, option]
        a, b = capital.curvature_loss(up, down, 0.0, size, delta)
        rows.append({"part": part, "bucket": "option", "a": a, "b": b})

    bond = capital.jump_to_default(BOND_USD, BOND_USD, capital.SENIOR_LOSS, BOND_YEARS)
    cover = capital.jump_to_default(-COVER_USD, -COVER_USD, capital.SENIOR_LOSS, BOND_YEARS)
    rows.append({"part": "default", "bucket": "bond", "a": bond * usd})
    rows.append({"part": "default", "bucket": "default_swap", "a": cover * usd})
    # One company in the index failing takes its share of the index to zero.
    fail = np.zeros((1, len(FACTORS)))
    fail[0, INDEX] = np.log1p(-1 / INDEX_NAMES)
    lost = -desk.full(fail, aged=0.0)[0, : PRODUCTS.index("hedge") + 1].sum()
    rows.append({"part": "default", "bucket": "index_name", "a": lost * capital.SHORTEST})
    return pd.DataFrame(rows, columns=["part", "bucket", "tenor", "a", "b"])


def capital_from(table: pd.DataFrame) -> dict[str, Any]:
    """Capital for the desk from its sensitivities, by risk class and correlation case."""

    def pick(part: str) -> pd.DataFrame:
        return table[table["part"] == part]

    rates = []
    for _, rows in pick("rates_delta").groupby("bucket", sort=True):
        tenors = rows["tenor"].tolist()
        weight = np.array([capital.RATE_WEIGHT[t] for t in tenors]) / capital.ROOT_TWO
        weighted = rows["a"].to_numpy(dtype=float) * weight
        rates.append(capital.Bucket(weighted, capital.rate_correlation(tenors)))
    spreads = pick("credit_delta")
    credit_bucket = capital.Bucket(
        spreads["a"].to_numpy(dtype=float) * capital.CREDIT_WEIGHT[CREDIT_BUCKET],
        capital.credit_correlation(spreads["tenor"].tolist(), spreads["bucket"].tolist()),
    )

    def single(part: str, weight: float) -> capital.Bucket:
        return capital.Bucket(np.array([pick(part)["a"].sum() * weight]), np.ones((1, 1)))

    def curve(part: str) -> capital.CurvatureBucket:
        row = pick(part)
        return capital.CurvatureBucket(
            row["a"].to_numpy(dtype=float), row["b"].to_numpy(dtype=float), np.ones((1, 1))
        )

    linear = {
        "rates_delta": (rates, capital.RATE_ACROSS),
        "credit_delta": ([credit_bucket], 0.0),
        "index_delta": ([single("index_delta", capital.INDEX_WEIGHT)], 0.0),
        "dollar_delta": ([single("dollar_delta", capital.DOLLAR_WEIGHT)], 0.0),
        "index_vega": ([single("index_vega", capital.INDEX_VEGA_WEIGHT)], 0.0),
    }
    parts = {
        name: {s: capital.linear_charge(b, g, s) for s in capital.SCENARIOS}
        for name, (b, g) in linear.items()
    }
    parts |= {
        name: {s: capital.curvature_charge([curve(name)], 0.0, s) for s in capital.SCENARIOS}
        for name in ("index_curvature", "rates_curvature")
    }
    worst, total = capital.sensitivities_charge(parts)
    default = pick("default").set_index("bucket")["a"]
    names = [capital.Name(float(default["bond"] + default["default_swap"]), RATING)]
    names += [capital.Name(float(default["index_name"]), "unrated")] * INDEX_NAMES
    jump = capital.default_charge(names)
    return {
        "correlation_case": worst,
        "by_part": {name: part[worst] for name, part in parts.items()} | {"default": jump},
        "residual_add_on": 0.0,
        "total": total + jump,
    }


def backtest_desk(
    factors: pd.DataFrame, progress: Callable[[int], None] | None = None
) -> tuple[pd.DataFrame, np.ndarray]:
    """The main model's forecast and the real result for every day."""
    change = ob.moves(factors)
    values = factors.to_numpy(dtype=float)
    variance = ob.scaled_moves(change)
    rows, tail, keep = [], [], int(np.ceil(ob.TAIL * ob.WINDOW)) + 1
    for t in range(ob.WINDOW, len(change)):
        desk = Desk(values[t])
        _, scaled = ob.scenarios(change, variance, t)
        sample = desk.full(scaled).sum(axis=1)
        real = desk.full(change[t : t + 1])[0]
        var, var_es, es = empirical_risk(sample)
        row = dict(zip(PRODUCTS, real, strict=True)) | {"result": real.sum()}
        rows.append(row | {"var": var, "var_es": var_es, "es": es})
        tail.append(np.sort(sample)[:keep])
        if progress is not None:
            progress(t)
    return pd.DataFrame(rows, index=factors.index[ob.WINDOW + 1 :]), np.array(tail)


def next_day_risk(factors: pd.DataFrame) -> dict[str, float]:
    """Forecast for the day after the last one in the table."""
    change = ob.moves(factors)
    _, scaled = ob.scenarios(change, ob.scaled_moves(change), len(change))
    sample = Desk(factors.to_numpy(dtype=float)[-1]).full(scaled).sum(axis=1)
    var, _, es = empirical_risk(sample)
    return {"var": var, "es": es}


def fed_shock(state: np.ndarray) -> dict[str, Any]:
    """Loss under the Fed's 2026 market shock, in total and with one market moved at a time."""
    groups: dict[str, dict[int, float]] = {
        "index": {INDEX: float(np.log1p(FED_SHOCK["index"]))},
        "volatility": {VOL: float(np.log1p(FED_SHOCK["vol"] / state[VOL]))},
        "dollar": {USD: float(-np.log1p(FED_SHOCK["cad_in_usd"]))},
        "rates": {c: FED_SHOCK[FACTORS[c]] for c in (*US, *CANADA)},
        "credit": {SPREAD: FED_SHOCK["spread"]},
    }
    moved = np.zeros((len(groups) + 1, len(FACTORS)))
    swap = np.zeros(len(moved))
    for row, group in enumerate(groups.values()):
        for column, size in group.items():
            moved[[row, -1], column] = size
    credit_row = list(groups).index("credit")
    swap[[credit_row, -1]] = FED_SHOCK["swap_spread"]
    gain = Desk(state).full(moved, aged=0.0, swap_spread=swap)
    causes = {name: float(gain[i].sum()) for i, name in enumerate(groups)}
    total = float(gain[-1].sum())
    return {
        "source": FED_SOURCE,
        "result": total,
        "by_product": dict(zip(PRODUCTS, gain[-1].tolist(), strict=True)),
        "by_cause": causes | {"moving_together": total - sum(causes.values())},
        # The credit part alone: what the bond lost and what the protection paid back.
        "credit_only": {p: float(gain[credit_row, PRODUCTS.index(p)]) for p in PRODUCTS[-2:]},
    }


def capital_history(factors: pd.DataFrame) -> pd.DataFrame:
    """Capital on the last day and on every 21st day before it."""
    values = factors.to_numpy(dtype=float)
    evenings = range(len(factors) - 1, ob.WINDOW - 1, -CAPITAL_EVERY)
    rows = []
    for t in reversed(evenings):
        body = capital_from(sensitivities(values[t]))
        row = {"date": factors.index[t].date(), "case": body["correlation_case"]}
        rows.append(row | body["by_part"] | {"total": body["total"]})
    return pd.DataFrame(rows).set_index("date")


def judge(table: pd.DataFrame, tail: np.ndarray | None = None) -> dict[str, Any]:
    """Every test of the daily forecast. Without `tail`, the simulated ES p-value is left out."""
    body = backtest.flag_stats(backtest.exceptions(table["result"], table["var"]), VAR_LEVEL)
    body["median_var"] = round(float(table["var"].median()))
    if tail is not None:
        result, var_es, es = (table[c].to_numpy(dtype=float) for c in ("result", "var_es", "es"))
        body["es_test"] = ob.es_test(result, var_es, es, tail)
    return body


def compare_through_time(history: pd.DataFrame, table: pd.DataFrame) -> dict[str, Any]:
    """How much the capital and the daily limit each moved over the whole test."""
    total = history["total"].round().astype(int)
    return {
        "capital_dates": len(history),
        "capital_lowest": int(total.min()),
        "capital_highest": int(total.max()),
        "capital_highest_over_lowest": round(float(total.max() / total.min()), 1),
        "var_lowest": int(table["var"].min()),
        "var_highest": int(table["var"].max()),
        "var_highest_over_lowest": round(float(table["var"].max() / table["var"].min()), 1),
        "var_highest_date": str(table.index[int(np.argmax(table["var"].to_numpy()))].date()),
    }


def rounded(value: Any) -> Any:
    """Whole dollars everywhere in a nested result."""
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return round(value) if isinstance(value, float) else value


def run(raw: Path = markets.RAW, refresh: bool = False, reports: Path = REPORTS) -> dict[str, Any]:
    """Load the markets, run the desk through history and write the results."""
    factors = load_factors(raw, refresh)
    table, tail = backtest_desk(factors)
    table = table.round(0).astype(int)
    state = factors.to_numpy(dtype=float)[-1]
    inputs = sensitivities(state)
    today = capital_from(inputs)
    ahead = next_day_risk(factors)
    history = capital_history(factors)
    files = [*raw.glob("options_*.csv"), *raw.glob("desk_*.csv")]
    curvature = today["by_part"]["index_curvature"]
    shock = fed_shock(state)
    credit_only = shock["credit_only"]
    evening: dict[str, Any] = {
        "date": str(factors.index[-1].date()),
        "next_day": rounded(ahead),
        "ten_day_es": round(ahead["es"] * float(np.sqrt(10))),
        "capital": rounded(today),
        "fed_shock": rounded(shock),
        "index_curvature_share_pct": round(100 * curvature / today["total"], 1),
        "protection_share_of_bond_pct": round(100 * COVER_USD / BOND_USD),
        "protection_paid_back_pct": round(
            -100 * credit_only["default_swap"] / credit_only["bond"], 1
        ),
    }
    metrics = {
        "data": {
            "source": "Yahoo Finance, Bank of Canada and Federal Reserve, fetched at run time",
            "sha256": {f.name: prices.fingerprint(f) for f in sorted(files)},
            "days_with_every_market": len(factors),
        },
        "desk": {"bond_usd": BOND_USD, "protection_usd": COVER_USD},
        "first_scored_date": str(table.index[0].date()),
        "last_scored_date": str(table.index[-1].date()),
        "scored_days": len(table),
        "kupiec_no_reject_range": list(backtest.kupiec_range(len(table), VAR_LEVEL)),
        "daily": judge(table, tail),
        "last_evening": evening,
        "through_time": compare_through_time(history, table),
    }
    reports.mkdir(parents=True, exist_ok=True)
    table.rename_axis("date").to_csv(reports / "desk_daily.csv")
    history.round(0).to_csv(reports / "desk_capital.csv", float_format="%.0f")
    inputs.to_csv(reports / "desk_sensitivities.csv", index=False, float_format="%.6f")
    plots.desk_capital(evening, reports / "figures" / "desk_capital.png")
    text = json.dumps(metrics, indent=2) + "\n"
    (reports / "desk.json").write_text(text, encoding="utf-8")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="download the data again")
    metrics = run(refresh=parser.parse_args().refresh)
    print(json.dumps({k: metrics[k] for k in ("daily", "last_evening")}, indent=2))


if __name__ == "__main__":
    main()
