"""Backtest every VaR model on the six-bank book and write reports/metrics.json.

Run with `make eval` (or `make report`). Add `--refresh` to fetch prices again.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from bank_var import backtest, plots, prices
from bank_var.var_models import MODELS, rolling_forecast

LEVEL = 0.99
REPORTS = Path("reports")


def book_returns(asset_returns: pd.DataFrame) -> pd.Series:
    """Daily return of a book holding equal value in each stock, reset to equal each day."""
    if asset_returns.isna().any().any():
        raise ValueError("asset returns have gaps; drop incomplete days first")
    return asset_returns.mean(axis=1).rename("book")


def forecasts(returns: pd.Series, level: float = LEVEL) -> pd.DataFrame:
    """VaR from every model, cut to the days where all models have a full window.

    Scoring every model on the same days keeps the comparison fair.
    """
    table = pd.DataFrame(
        {
            name: rolling_forecast(returns, model, window, level)
            for name, (model, window) in MODELS.items()
        }
    )
    return table.dropna()


def score(returns: pd.Series, table: pd.DataFrame, level: float = LEVEL) -> dict[str, Any]:
    """Exceptions, Kupiec test and Basel zone history for each model."""
    out: dict[str, Any] = {}
    for name in table.columns:
        exc = backtest.exceptions(returns.loc[table.index], table[name])
        n_exc, n_obs = int(exc.sum()), int(exc.size)
        lr, p_value = backtest.kupiec_pof(n_exc, n_obs, level)
        zones = backtest.trailing_zones(exc)
        counts = zones["count"].to_numpy(dtype=int)
        worst = pd.Timestamp(zones.index[int(np.argmax(counts))])
        out[str(name)] = {
            "exceptions": n_exc,
            "expected": round(n_obs * (1 - level), 1),
            "exception_rate_pct": round(100 * n_exc / n_obs, 2),
            "kupiec_lr": round(lr, 2),
            "kupiec_p": round(p_value, 4),
            "zone_days": {z: int((zones["zone"] == z).sum()) for z in ("green", "amber", "red")},
            "max_250d_exceptions": int(zones["count"].max()),
            "max_250d_window_end": str(worst.date()),
            "latest_250d_exceptions": int(zones["count"].iloc[-1]),
            "latest_zone": str(zones["zone"].iloc[-1]),
        }
    return out


def trailing_counts(returns: pd.Series, table: pd.DataFrame) -> pd.DataFrame:
    """Trailing 250-day exception counts, one column per model, for the chart."""
    return pd.DataFrame(
        {
            name: backtest.trailing_zones(
                backtest.exceptions(returns.loc[table.index], table[name])
            )["count"]
            for name in table.columns
        }
    )


def run(
    cache: Path = prices.CACHE,
    refresh: bool = False,
    reports: Path = REPORTS,
    fetch: prices.Fetcher = prices.fetch_yahoo,
) -> dict[str, Any]:
    """Load prices, build the book, backtest every model, write metrics and the chart."""
    frame = prices.load_prices(cache, refresh=refresh, fetch=fetch)
    prices.check_prices(frame)
    assets, dropped = prices.asset_returns(frame)
    book = book_returns(assets)
    table = forecasts(book)
    gaps = prices.adjustment_gaps(frame)

    metrics: dict[str, Any] = {
        "data": {
            "source": "Yahoo Finance via yfinance, fetched at run time",
            "tickers": list(prices.TICKERS),
            "sha256": prices.fingerprint(cache),
            "first_return_date": str(book.index[0].date()),
            "last_return_date": str(book.index[-1].date()),
            "return_days": int(book.size),
            "days_dropped_missing_price": dropped,
            "adjustment_check_tolerance_bp": 5,
            "adjustment_check_days_over": gaps,
        },
        "backtest": {
            "level": LEVEL,
            "first_scored_date": str(table.index[0].date()),
            "last_scored_date": str(table.index[-1].date()),
            "scored_days": int(len(table)),
            "windows": {name: window for name, (_, window) in MODELS.items()},
            "basel_days": backtest.BASEL_DAYS,
            "trailing_windows": int(len(table)) - backtest.BASEL_DAYS + 1,
            "models": score(book, table),
        },
    }
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    plots.pnl_vs_var(
        book, table, trailing_counts(book, table), reports / "figures" / "pnl_vs_var.png"
    )
    return metrics


def summary(metrics: dict[str, Any]) -> str:
    """A short text table for the terminal."""
    bt = metrics["backtest"]
    lines = [
        f"Scored {bt['scored_days']} days, {bt['first_scored_date']} to {bt['last_scored_date']}",
        f"{'model':<10} {'exc':>4} {'expected':>8} {'kupiec p':>9} {'worst 250d':>10} {'now':>6}",
    ]
    for name, m in bt["models"].items():
        lines.append(
            f"{name:<10} {m['exceptions']:>4} {m['expected']:>8} {m['kupiec_p']:>9.4f} "
            f"{m['max_250d_exceptions']:>10} {m['latest_zone']:>6}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="fetch prices again")
    args = parser.parse_args(argv)
    print(summary(run(refresh=args.refresh)))


if __name__ == "__main__":
    main()
