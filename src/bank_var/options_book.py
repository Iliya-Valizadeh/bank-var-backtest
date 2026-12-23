"""Risk of a book with a sold option, a swap and a currency forward.

The book, the four risk models and the tests were fixed in ADR 0008 before anything was
run. Run with `make options`. Writes reports/options_book.json, one line per day in
reports/options_book_daily.csv, and one chart.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from bank_var import backtest, boc, markets, plots, prices, pricing
from bank_var.var_models import ES_LEVEL, VAR_LEVEL, empirical_risk

REPORTS = Path("reports")
INDEX, VOL, US_RATE = "^GSPC", "VIXCLS", "DGS3MO"
CURVE = ("TB.CDN.90D.MID", "BD.CDN.2YR.DQ.YLD", "BD.CDN.3YR.DQ.YLD", "BD.CDN.5YR.DQ.YLD")
RATES = ("ca_3m", "ca_2y", "ca_3y", "ca_5y")
FACTORS = ("index", "vol", "usd", "us_3m", *RATES)
LOG_FACTORS = 3  # the first three move in percent, the rates move in points

INDEX_USD, SWAP_CAD, FORWARD_USD = 10_000_000, 10_000_000, 2_000_000
MONEYNESS, OPTION_TIME, DIVIDEND = 0.95, 21 * pricing.DAY, 0.02
FORWARD_TIME = 0.25
WINDOW, DECAY = 500, 0.94
PRODUCTS = ("option", "hedge", "swap", "forward")
MODELS = ("delta", "delta_gamma_vega", "full", "full_scaled")
MAIN_MODEL = "full_scaled"
TAIL = 1 - ES_LEVEL
SIMULATIONS = 2000
SEED = 7


def load_factors(
    raw: Path,
    refresh: bool = False,
    fetch: prices.Fetcher = markets.fetch_window,
    fetch_boc: boc.YieldFetcher = boc.fetch_series,
    fetch_fed: boc.YieldFetcher = markets.fetch_fed,
) -> pd.DataFrame:
    """One row per day on which every market has a price. Rates and volatility as decimals."""
    index = markets.load_prices((INDEX,), raw / "options_index.csv", refresh, fetch)
    columns: dict[str, pd.Series] = {"index": index.set_index("date")["close"]}
    for name, series, source, unit in (
        ("vol", VOL, fetch_fed, 100),
        ("usd", markets.FED_USD, fetch_fed, 1),
        ("us_3m", US_RATE, fetch_fed, 100),
        *((name, series, fetch_boc, 100) for name, series in zip(RATES, CURVE, strict=True)),
    ):
        path = raw / f"options_{series}.csv"
        columns[name] = markets.load_series(series, path, refresh, source) / unit
    table = pd.DataFrame(columns).dropna().sort_index()
    if (table[list(FACTORS[:LOG_FACTORS])] <= 0).any().any():
        raise ValueError("a price or volatility is not above zero")
    return table


def moves(factors: pd.DataFrame) -> np.ndarray:
    """Change from each day to the next: log change for prices, difference for rates."""
    values = factors.to_numpy(dtype=float).copy()
    values[:, :LOG_FACTORS] = np.log(values[:, :LOG_FACTORS])
    return np.diff(values, axis=0)


def shift(state: np.ndarray, change: np.ndarray) -> np.ndarray:
    """Tomorrow's market under each row of `change`."""
    out = np.empty(change.shape)
    out[:, :LOG_FACTORS] = state[:LOG_FACTORS] * np.exp(change[:, :LOG_FACTORS])
    out[:, LOG_FACTORS:] = state[LOG_FACTORS:] + change[:, LOG_FACTORS:]
    return out


class Book:
    """The three positions as set up at one evening's market."""

    def __init__(self, state: np.ndarray) -> None:
        self.state = state
        spot, vol, usd, us_3m = (float(x) for x in state[:4])
        self.units = INDEX_USD / spot
        self.strike = MONEYNESS * spot
        self.greeks = pricing.put_greeks(spot, self.strike, OPTION_TIME, us_3m, DIVIDEND, vol)
        self.premium = self._put(state[None, :], OPTION_TIME)[0]
        factors = pricing.discount_factors(state[None, 4:])
        self.fixed = float(pricing.par_rate(factors)[0])
        self.first_float = float((1 / factors[0, 0] - 1) / pricing.STEP)
        self.forward_rate = usd * float(np.exp((state[4] - us_3m) * FORWARD_TIME))

    def _put(self, market: np.ndarray, time: float) -> np.ndarray:
        return pricing.put(market[:, 0], self.strike, time, market[:, 3], DIVIDEND, market[:, 1])

    def _swap(self, market: np.ndarray, aged: float) -> np.ndarray:
        factors = pricing.discount_factors(market[:, 4:])
        return SWAP_CAD * pricing.swap(factors, self.fixed, self.first_float, aged)

    def _forward(self, market: np.ndarray, time: float) -> np.ndarray:
        value = pricing.forward(market[:, 2], self.forward_rate, time, market[:, 4], market[:, 3])
        return FORWARD_USD * value

    def full(self, change: np.ndarray, aged: float = pricing.DAY) -> np.ndarray:
        """Gain of each product after `aged` years, every position priced again.

        Rows are market moves, columns follow `PRODUCTS`, in Canadian dollars.
        """
        market = shift(self.state, change)
        option = -self.units * (self._put(market, OPTION_TIME - aged) - self.premium)
        hedge = self.units * self.greeks.delta * (market[:, 0] - self.state[0])
        return np.column_stack(
            [
                option * market[:, 2],
                hedge * market[:, 2],
                self._swap(market, aged),
                self._forward(market, FORWARD_TIME - aged),
            ]
        )

    def slopes(self) -> tuple[np.ndarray, np.ndarray]:
        """First-order effect of each rate and the dollar on the swap and the forward.

        Each is the average of a small move up and down. Returns the slopes and the gain
        from one day passing with no move.
        """
        size = np.full(len(FACTORS), 1e-4)
        bumps = np.vstack([np.diag(size), -np.diag(size), np.zeros(len(FACTORS))])
        gain = self.full(bumps)[:, 2:].sum(axis=1)
        n = len(FACTORS)
        return (gain[:n] - gain[n : 2 * n]) / (2 * size), gain[-1:]

    def approximate(self, change: np.ndarray) -> dict[str, np.ndarray]:
        """Gain split into its causes, using only sensitivities measured tonight."""
        spot, usd = self.state[0], self.state[2]
        ds = spot * np.expm1(change[:, 0])
        dv = self.state[1] * np.expm1(change[:, 1])
        size = -self.units * usd
        slope, carry = self.slopes()
        linear = change.copy()
        linear[:, :2] = 0.0
        g = self.greeks
        return {
            # The hedge cancels the option's delta, so only its rate effect is left here.
            "rates_and_dollar": linear @ slope + size * g.rho * change[:, 3],
            "time": np.full(len(change), size * g.theta * pricing.DAY + carry[0]),
            "gamma": size * g.gamma * ds**2 / 2,
            "vega": size * g.vega * dv,
        }


def scaled_moves(change: np.ndarray, decay: float = DECAY) -> np.ndarray:
    """Forecast of each day's squared move, made the evening before (EWMA variance).

    One row longer than `change`: the last row is the forecast for the next day.
    """
    out = np.empty((len(change) + 1, change.shape[1]))
    out[0] = np.mean(change[:60] ** 2, axis=0)
    for t in range(len(change)):
        out[t + 1] = decay * out[t] + (1 - decay) * change[t] ** 2
    return out


def scenarios(change: np.ndarray, variance: np.ndarray, t: int) -> tuple[np.ndarray, np.ndarray]:
    """The last `WINDOW` moves known on evening t, as they were and at today's volatility."""
    past = change[t - WINDOW : t]
    ratio = np.sqrt(variance[t] / np.maximum(variance[t - WINDOW : t], 1e-16))
    return past, past * ratio


def backtest_book(
    factors: pd.DataFrame, progress: Callable[[int], None] | None = None
) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Daily forecast from each model and the real result, plus each model's worst cases."""
    change = moves(factors)
    values = factors.to_numpy(dtype=float)
    variance = scaled_moves(change)
    rows, keep = [], int(np.ceil(TAIL * WINDOW)) + 1
    tails: dict[str, list[np.ndarray]] = {m: [] for m in MODELS}
    for t in range(WINDOW, len(change)):
        book = Book(values[t])
        past, scaled = scenarios(change, variance, t)
        parts = book.approximate(past)
        simple = parts["rates_and_dollar"] + parts["time"]
        samples = {
            "delta": simple,
            "delta_gamma_vega": simple + parts["gamma"] + parts["vega"],
            "full": book.full(past).sum(axis=1),
            "full_scaled": book.full(scaled).sum(axis=1),
        }
        today = change[t : t + 1]
        real = book.full(today)[0]
        row = dict(zip(PRODUCTS, real, strict=True)) | {"result": real.sum()}
        row |= {f"explained_{k}": v[0] for k, v in book.approximate(today).items()}
        for name, sample in samples.items():
            var, var_es, es = empirical_risk(sample)
            row |= {f"{name}_var": var, f"{name}_var_es": var_es, f"{name}_es": es}
            tails[name].append(np.sort(sample)[:keep])
        rows.append(row)
        if progress is not None:
            progress(t)
    table = pd.DataFrame(rows, index=factors.index[WINDOW + 1 :])
    return table, {name: np.array(rows_) for name, rows_ in tails.items()}


def es_test(
    result: np.ndarray, var_es: np.ndarray, es: np.ndarray, tail: np.ndarray, seed: int = SEED
) -> dict[str, float]:
    """Acerbi and Szekely's second test of expected shortfall.

    The statistic is near 0 when the forecast is right and below 0 when real losses are
    more frequent or bigger. The p-value is the share of simulated histories, drawn from
    the model's own forecasts, that look at least as bad.
    """
    days = len(result)
    hit = result < -var_es
    statistic = float((result[hit] / es[hit]).sum() / (days * TAIL) + 1)
    rng = np.random.default_rng(seed)
    worse = 0
    for _ in range(SIMULATIONS):
        pick = rng.integers(0, WINDOW, days)
        inside = np.flatnonzero(pick < tail.shape[1])
        drawn = tail[inside, pick[inside]]
        counts = drawn < -var_es[inside]
        simulated = float((drawn[counts] / es[inside][counts]).sum() / (days * TAIL) + 1)
        worse += simulated <= statistic
    return {"statistic": round(statistic, 3), "p": round((worse + 1) / (SIMULATIONS + 1), 4)}


def attribution(full: np.ndarray, simple: np.ndarray) -> dict[str, Any]:
    """Basel profit and loss attribution test (MAR32) in separate blocks of 250 days.

    Compares the full result with the one a simpler model explains. Green needs a rank
    correlation above 0.80 and a Kolmogorov-Smirnov distance below 0.09. Red is a
    correlation below 0.70 or a distance above 0.12.
    """
    zones, ranks, gaps = [], [], []
    for start in range(0, len(full) - backtest.BASEL_DAYS + 1, backtest.BASEL_DAYS):
        part = slice(start, start + backtest.BASEL_DAYS)
        rank = float(stats.spearmanr(full[part], simple[part]).statistic)
        gap = float(stats.ks_2samp(full[part], simple[part]).statistic)
        red, green = rank < 0.70 or gap > 0.12, rank > 0.80 and gap < 0.09
        zones.append("red" if red else "green" if green else "amber")
        ranks.append(rank)
        gaps.append(gap)
    return {
        "blocks": len(zones),
        **{z: zones.count(z) for z in ("green", "amber", "red")},
        "median_rank_correlation": round(float(np.median(ranks)), 3),
        "median_distance": round(float(np.median(gaps)), 3),
    }


def judge(table: pd.DataFrame, tails: dict[str, np.ndarray] | None = None) -> dict[str, Any]:
    """Every test for every model. Without `tails`, the simulated ES p-value is left out."""
    out: dict[str, Any] = {}
    for name in MODELS:
        exc = backtest.exceptions(table["result"], table[f"{name}_var"])
        body = backtest.flag_stats(exc, VAR_LEVEL)
        body["median_var"] = round(float(table[f"{name}_var"].median()))
        if tails is not None:
            body["es_test"] = es_test(
                table["result"].to_numpy(dtype=float),
                table[f"{name}_var_es"].to_numpy(dtype=float),
                table[f"{name}_es"].to_numpy(dtype=float),
                tails[name],
            )
        out[name] = body
    return out


def explained(table: pd.DataFrame) -> dict[str, np.ndarray]:
    """What each simpler model says the day's result was."""
    simple = (table["explained_rates_and_dollar"] + table["explained_time"]).to_numpy()
    more = (table["explained_gamma"] + table["explained_vega"]).to_numpy()
    return {"delta": simple, "delta_gamma_vega": simple + more}


def worst_day(table: pd.DataFrame) -> dict[str, Any]:
    """The biggest loss: where it came from, and what each model had allowed for."""
    where = int(np.argmin(table["result"].to_numpy()))
    values = table.to_numpy(dtype=float)[where]
    row = {str(k): float(v) for k, v in zip(table.columns, values, strict=True)}
    causes = {
        k.removeprefix("explained_"): round(row[k]) for k in row if k.startswith("explained_")
    }
    return {
        "date": str(pd.Timestamp(table.index[where]).date()),
        "result": round(row["result"]),
        "by_product": {p: round(row[p]) for p in PRODUCTS},
        "by_cause": causes | {"left_over": round(row["result"]) - sum(causes.values())},
        "var": {m: round(row[f"{m}_var"]) for m in MODELS},
    }


def run(raw: Path = markets.RAW, refresh: bool = False, reports: Path = REPORTS) -> dict[str, Any]:
    """Load the markets, backtest the book and write the results."""
    factors = load_factors(raw, refresh)
    table, tails = backtest_book(factors)
    table = table.round(0).astype(int)
    metrics = {
        "data": {
            "source": "Yahoo Finance, Bank of Canada and Federal Reserve, fetched at run time",
            "sha256": {f.name: prices.fingerprint(f) for f in sorted(raw.glob("options_*.csv"))},
            "days_with_every_market": len(factors),
        },
        "book": {
            "sold_put_on_index_usd": INDEX_USD,
            "swap_cad": SWAP_CAD,
            "forward_usd": FORWARD_USD,
        },
        "first_scored_date": str(table.index[0].date()),
        "last_scored_date": str(table.index[-1].date()),
        "scored_days": len(table),
        "kupiec_no_reject_range": list(backtest.kupiec_range(len(table), VAR_LEVEL)),
        "models": judge(table, tails),
        "attribution": {
            name: attribution(table["result"].to_numpy(), simple)
            for name, simple in explained(table).items()
        },
        "worst_day": worst_day(table),
    }
    reports.mkdir(parents=True, exist_ok=True)
    table.rename_axis("date").to_csv(reports / "options_book_daily.csv")
    plots.options_book(table, reports / "figures" / "options_book.png")
    text = json.dumps(metrics, indent=2) + "\n"
    (reports / "options_book.json").write_text(text, encoding="utf-8")
    return metrics


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="fetch every series again")
    args = parser.parse_args(argv)
    print(json.dumps(run(refresh=args.refresh), indent=1))


if __name__ == "__main__":
    main()
