"""Backtest every VaR model on two books and write reports/metrics.json.

The books are the six bank stocks alone, and the same stocks with a 10-year Government
of Canada bond (ADR 0003). Run with `make eval` (or `make report`). Add `--refresh` to
fetch prices and yields again.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from bank_var import backtest, boc, bonds, plots, prices
from bank_var.var_models import ES_LEVEL, REFIT_EVERY, VAR_LEVEL, WINDOWS, all_models

REPORTS = Path("reports")
# Share of book value in the stocks and in the bond.
BOOKS: dict[str, dict[str, float]] = {
    "banks": {"stocks": 1.0, "bond": 0.0},
    "banks_bond": {"stocks": 0.6, "bond": 0.4},
}


def book_returns(asset_returns: pd.DataFrame) -> pd.Series:
    """Daily return of a book holding equal value in each stock, reset to equal each day."""
    if asset_returns.isna().any().any():
        raise ValueError("asset returns have gaps; drop incomplete days first")
    return asset_returns.mean(axis=1).rename("book")


def forecasts(returns: pd.Series) -> dict[str, pd.DataFrame]:
    """Every model's VaR and ES, cut to the days where all models have a forecast.

    Scoring every model on the same days keeps the comparison fair.
    """
    tables = all_models(returns)
    ready = pd.concat([t.notna().all(axis=1) for t in tables.values()], axis=1).all(axis=1)
    return {name: t.loc[ready] for name, t in tables.items()}


def _round(value: float, places: int) -> float | None:
    return None if math.isnan(value) else round(value, places)


def score(returns: pd.Series, tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Exceptions, the three coverage tests, Basel zones and the ES check for each model."""
    out: dict[str, Any] = {}
    for name, table in tables.items():
        ret = returns.loc[table.index]
        exc = backtest.exceptions(ret, table["var"])
        n_exc, n_obs = int(exc.sum()), int(exc.size)
        lr, p_value = backtest.kupiec_pof(n_exc, n_obs, VAR_LEVEL)
        chris = backtest.christoffersen(exc, VAR_LEVEL)
        zones = backtest.trailing_zones(exc)
        counts = zones["count"].to_numpy(dtype=int)
        worst = pd.Timestamp(zones.index[int(np.argmax(counts))])
        es_days, ratio = backtest.es_ratio(ret, table["var_es"], table["es"])
        out[name] = {
            "exceptions": n_exc,
            "expected": round(n_obs * (1 - VAR_LEVEL), 1),
            "exception_rate_pct": round(100 * n_exc / n_obs, 2),
            "kupiec_lr": round(lr, 2),
            "kupiec_p": round(p_value, 4),
            "christoffersen_ind_p": round(chris["p_ind"], 4),
            "christoffersen_cc_p": round(chris["p_cc"], 4),
            "back_to_back_exceptions": int(chris["back_to_back"]),
            "zone_days": {z: int((zones["zone"] == z).sum()) for z in ("green", "amber", "red")},
            "max_250d_exceptions": int(counts.max()),
            "max_250d_window_end": str(worst.date()),
            "latest_250d_exceptions": int(counts[-1]),
            "latest_zone": str(zones["zone"].iloc[-1]),
            "es_tail_days": es_days,
            "es_ratio": _round(ratio, 2),
            "mean_var_pct": round(100 * float(table["var"].mean()), 2),
        }
    return out


def trailing_counts(returns: pd.Series, tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Trailing 250-day exception counts, one column per model, for the chart."""
    return pd.DataFrame(
        {
            name: backtest.trailing_zones(backtest.exceptions(returns.loc[t.index], t["var"]))[
                "count"
            ]
            for name, t in tables.items()
        }
    )


def build_returns(
    frame: pd.DataFrame, yields: pd.Series
) -> tuple[pd.DataFrame, pd.Series, dict[str, int]]:
    """Stock and bond returns on every date with stock prices.

    On the few stock-market days with no published yield, the last yield is carried
    forward, so the bond earns only its coupon that day (ADR 0003).
    """
    dates = pd.DatetimeIndex(sorted(frame["date"].unique()))
    filled = yields.reindex(yields.index.union(dates)).ffill(limit=5).reindex(dates)
    carried = int((~dates.isin(yields.index) & filled.notna().to_numpy()).sum())
    filled = filled.dropna()
    assets, dropped = prices.asset_returns(frame, dates=filled.index)
    bond = bonds.bond_returns(filled)
    joined = assets.join(bond, how="inner")
    info = {
        "price_days": len(dates),
        "days_yield_carried_forward": carried,
        "days_without_any_yield": len(dates) - len(filled),
        "days_dropped_missing_price": dropped,
    }
    return joined.drop(columns="bond"), joined["bond"], info


def run(
    cache: Path = prices.CACHE,
    yield_cache: Path = boc.CACHE,
    refresh: bool = False,
    reports: Path = REPORTS,
    fetch: prices.Fetcher = prices.fetch_yahoo,
    fetch_yields: boc.YieldFetcher = boc.fetch_series,
) -> dict[str, Any]:
    """Load data, build both books, backtest every model, write metrics and charts."""
    frame = prices.load_prices(cache, refresh=refresh, fetch=fetch)
    prices.check_prices(frame)
    yields = boc.load_yields(yield_cache, refresh=refresh, fetch=fetch_yields)
    assets, bond, info = build_returns(frame, yields)
    stocks = book_returns(assets)

    books: dict[str, Any] = {}
    figures = reports / "figures"
    first_tables: dict[str, pd.DataFrame] = {}
    for name, weights in BOOKS.items():
        book = (weights["stocks"] * stocks + weights["bond"] * bond).rename(name)
        tables = forecasts(book)
        index = next(iter(tables.values())).index
        books[name] = {
            "weights": weights,
            "scored_days": int(len(index)),
            "models": score(book, tables),
        }
        plots.pnl_vs_var(book, tables, trailing_counts(book, tables), figures / f"{name}.png")
        plots.zoom(book, tables, figures / f"{name}_2020.png")
        first_tables = first_tables or tables

    index = next(iter(first_tables.values())).index
    metrics: dict[str, Any] = {
        "data": {
            "source": "Yahoo Finance via yfinance, fetched at run time",
            "tickers": list(prices.TICKERS),
            "sha256": prices.fingerprint(cache),
            "bond_series": boc.GOC_10Y,
            "bond_sha256": prices.fingerprint(yield_cache),
            "first_return_date": str(stocks.index[0].date()),
            "last_return_date": str(stocks.index[-1].date()),
            "return_days": int(stocks.size),
            **info,
            "adjustment_check_tolerance_bp": 5,
            "adjustment_check_days_over": prices.adjustment_gaps(frame),
        },
        "backtest": {
            "var_level": VAR_LEVEL,
            "es_level": ES_LEVEL,
            "first_scored_date": str(index[0].date()),
            "last_scored_date": str(index[-1].date()),
            "scored_days": int(len(index)),
            "windows": WINDOWS,
            "garch_refit_days": REFIT_EVERY,
            "basel_days": backtest.BASEL_DAYS,
            "trailing_windows": int(len(index)) - backtest.BASEL_DAYS + 1,
            "books": books,
        },
    }
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return metrics


def summary(metrics: dict[str, Any]) -> str:
    """A short text table for the terminal."""
    bt = metrics["backtest"]
    lines = [
        f"Scored {bt['scored_days']} days, {bt['first_scored_date']} to {bt['last_scored_date']}"
    ]
    for book, body in bt["books"].items():
        lines.append(f"\n{book}")
        lines.append(
            f"{'model':<10} {'exc':>4} {'exp':>5} {'kupiec':>7} {'ind':>7} {'cc':>7} "
            f"{'worst':>5} {'now':>6} {'es':>5}"
        )
        for name, m in body["models"].items():
            lines.append(
                f"{name:<10} {m['exceptions']:>4} {m['expected']:>5} {m['kupiec_p']:>7.4f} "
                f"{m['christoffersen_ind_p']:>7.4f} {m['christoffersen_cc_p']:>7.4f} "
                f"{m['max_250d_exceptions']:>5} {m['latest_zone']:>6} {m['es_ratio']!s:>5}"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="fetch prices and yields again")
    args = parser.parse_args(argv)
    print(summary(run(refresh=args.refresh)))


if __name__ == "__main__":
    main()
