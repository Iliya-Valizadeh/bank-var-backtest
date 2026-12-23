"""Backtest the same VaR models on a book of seven assets and stress it.

Bank stocks, US stocks, a 10-year Canada bond, US dollars, euros, gold and commodities,
all in Canadian dollars. Run with `make multi`. Writes reports/multi_asset.json, the
daily exception flags and one chart. The two books in `evaluate` are not touched.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from bank_var import backtest, boc, markets, plots, prices, scenarios
from bank_var.evaluate import exception_flags, forecasts, score
from bank_var.var_models import VAR_LEVEL, all_models

REPORTS = Path("reports")
# Share of book value in each asset, reset every day. Chosen before any result was seen.
WEIGHTS: dict[str, float] = {
    "bank_stocks": 0.35,
    "us_stocks": 0.15,
    "bond": 0.25,
    "usd": 0.10,
    "eur": 0.05,
    "gold": 0.05,
    "commodities": 0.05,
}
MAIN_MODEL = "fhs500"
RISK_DAYS = 500


def weighted(returns: pd.DataFrame, weights: dict[str, float] = WEIGHTS) -> pd.Series:
    """Daily return of the book."""
    if abs(sum(weights.values()) - 1) > 1e-9:
        raise ValueError("weights must add up to 1")
    return (returns[list(weights)] * pd.Series(weights)).sum(axis=1).rename("multi_asset")


def risk_shares(returns: pd.DataFrame, weights: dict[str, float] = WEIGHTS) -> dict[str, float]:
    """Share of the book's variance that comes from each asset. The shares add up to 1."""
    book = weighted(returns, weights)
    total = float(book.var())
    return {n: w * float(returns[n].cov(book)) / total for n, w in weights.items()}


def last_var(returns: pd.Series) -> float:
    """99% VaR of one return series on its last day, from the last 1,000 days."""
    return float(all_models(returns.tail(2 * RISK_DAYS))[MAIN_MODEL]["var"].iloc[-1])


def standalone_var(returns: pd.DataFrame, weights: dict[str, float] = WEIGHTS) -> dict[str, float]:
    """99% VaR of each holding on its own on the last day, as a share of the whole book."""
    return {name: weight * last_var(returns[name]) for name, weight in weights.items()}


def capital_multiplier(count: int) -> float:
    """Basel multiplier for a 250-day exception count (MAR32.9): 1.5 in green, 2 in red."""
    amber = {5: 1.70, 6: 1.76, 7: 1.83, 8: 1.88, 9: 1.92}
    return 1.5 if count < 5 else amber.get(count, 2.0)


def _pct(values: dict[str, float]) -> dict[str, float]:
    return {k: round(100 * v, 2) for k, v in values.items()}


def stress_table(returns: pd.DataFrame, yields: pd.Series) -> dict[str, dict[str, Any]]:
    """Loss by asset, in percent of the book, for every replay and every set shock."""
    out: dict[str, dict[str, Any]] = {}
    for name, (start, end) in scenarios.REPLAYS.items():
        parts = scenarios.replay(returns, WEIGHTS, start, end)
        out[name] = {"kind": "replay", "from": start, "to": end, "parts_pct": _pct(parts)}
    last_yield = float(yields.dropna().iloc[-1])
    for name, shock in scenarios.set_shocks(last_yield).items():
        out[name] = {"kind": "set", "parts_pct": _pct(scenarios.apply_shock(WEIGHTS, shock))}
    for body in out.values():
        body["total_pct"] = round(sum(body["parts_pct"].values()), 2)
    return out


def run(
    raw: Path = markets.RAW,
    refresh: bool = False,
    reports: Path = REPORTS,
    fetch: prices.Fetcher = markets.fetch_window,
    fetch_boc: boc.YieldFetcher = boc.fetch_series,
    fetch_fed: boc.YieldFetcher = markets.fetch_fed,
) -> dict[str, Any]:
    """Load the data, backtest the book, stress it and write the results."""
    stocks = markets.load_prices(prices.TICKERS, raw / markets.STOCK_FILE, refresh, fetch)
    fund_tickers = (*markets.US_FUNDS.values(), markets.YAHOO_USD)
    funds = markets.load_prices(fund_tickers, raw / markets.FUND_FILE, refresh, fetch)
    prices.check_prices(stocks)
    prices.check_prices(funds)
    yields, boc_usd, fed_usd, fed_eur = (
        markets.load_series(name, raw / f"markets_{name}.csv", refresh, source)
        for name, source in (
            (boc.GOC_10Y, fetch_boc),
            (markets.BOC_USD, fetch_boc),
            (markets.FED_USD, fetch_fed),
            (markets.FED_EUR, fetch_fed),
        )
    )
    yahoo_usd = prices.wide(funds, "adj_close")[markets.YAHOO_USD].dropna()
    funds = funds[funds["ticker"] != markets.YAHOO_USD]
    levels = markets.cad_levels(funds, fed_usd, fed_eur)
    returns, info = markets.asset_returns(stocks, yields, levels)
    book = weighted(returns)
    tables = forecasts(book)
    index = tables[MAIN_MODEL].index
    results = score(book, tables)
    var = tables[MAIN_MODEL]["var"]
    alone = standalone_var(returns)
    together, apart = last_var(book), sum(alone.values())
    recent = returns.tail(RISK_DAYS)
    count = int(backtest.exceptions(book.loc[index], var).tail(backtest.BASEL_DAYS).sum())
    simulated = scenarios.simulated_losses(book, history=scenarios.HISTORY)
    # The same book with Yahoo's US dollar price, to show what its late filing hides.
    late, _ = markets.asset_returns(stocks, yields, markets.cad_levels(funds, yahoo_usd, fed_eur))
    late_book = weighted(late)
    late_tables = {MAIN_MODEL: forecasts(late_book)[MAIN_MODEL]}
    late_score = score(late_book, late_tables)[MAIN_MODEL]
    metrics: dict[str, Any] = {
        "data": {
            "source": "Yahoo Finance, Bank of Canada and Federal Reserve, fetched at run time",
            "tickers": list(markets.US_FUNDS.values()),
            "sha256": {f.name: prices.fingerprint(f) for f in sorted(raw.glob("markets_*.csv"))},
            "fetch_start": markets.START,
            "fetch_end_exclusive": markets.END,
            "first_return_date": str(returns.index[0].date()),
            "return_days": len(returns),
            **info,
            "us_dollar_check": {
                "bank_of_canada_same_day": markets.move_match(fed_usd, boc_usd),
                "yahoo_same_day_since_2012": markets.move_match(fed_usd["2012":], yahoo_usd),
                "yahoo_a_day_late_since_2012": markets.move_match(fed_usd["2012":], yahoo_usd, 1),
                "main_model_on_yahoo_usd": {
                    key: late_score[key] for key in ("exceptions", "expected", "kupiec_p")
                },
            },
        },
        "weights": WEIGHTS,
        "var_level": VAR_LEVEL,
        "first_scored_date": str(index[0].date()),
        "last_scored_date": str(index[-1].date()),
        "scored_days": int(len(index)),
        "kupiec_no_reject_range": list(backtest.kupiec_range(len(index), VAR_LEVEL)),
        "models": results,
        "latest": {
            "model": MAIN_MODEL,
            "var_pct": round(100 * float(var.iloc[-1]), 2),
            "es_pct": round(100 * float(tables[MAIN_MODEL]["es"].iloc[-1]), 2),
            "median_var_pct": round(100 * float(var.median()), 2),
            "highest_var_pct": round(100 * float(var.max()), 2),
            "highest_var_date": str(pd.Timestamp(var.index[int(var.argmax())]).date()),
            "standalone_var_pct": _pct(alone),
            "sum_standalone_var_pct": round(100 * apart, 2),
            "diversification_cut_pct": round(100 * (1 - together / apart), 1),
            "var_share_of_past_days_below_pct": round(100 * float((var < var.iloc[-1]).mean()), 1),
            "risk_share_pct": _pct(risk_shares(recent)),
            "exceptions_250d": count,
            "zone": backtest.traffic_light(count),
            "capital_multiplier": capital_multiplier(count),
        },
        "stress": stress_table(returns, yields),
        "simulated_10_day": scenarios.score_simulated(simulated),
    }
    reports.mkdir(parents=True, exist_ok=True)
    flags = exception_flags("multi_asset", book, tables)
    flags.rename_axis("date").to_csv(reports / "multi_asset_exceptions.csv")
    history = pd.DataFrame({"return": book.loc[index], "var": var, "es": tables[MAIN_MODEL]["es"]})
    history.tail(backtest.BASEL_DAYS).round(6).rename_axis("date").to_csv(
        reports / "multi_asset_last_year.csv"
    )
    plots.stress(metrics["stress"], reports / "figures" / "stress.png")
    text = json.dumps(metrics, indent=2) + "\n"
    (reports / "multi_asset.json").write_text(text, encoding="utf-8")
    return metrics


def summary(metrics: dict[str, Any]) -> str:
    """A short text report for the terminal."""
    lines = [f"{metrics['scored_days']} days to {metrics['last_scored_date']}"]
    for name, m in metrics["models"].items():
        lines.append(
            f"{name:<10} {m['exceptions']:>3} of {m['expected']} expected, "
            f"Kupiec p {m['kupiec_p']}, bunching p {m['christoffersen_ind_p']}, "
            f"worst 250 days {m['max_250d_exceptions']}"
        )
    latest = metrics["latest"]
    lines.append(f"VaR {latest['var_pct']}% now, parts add to {latest['sum_standalone_var_pct']}%")
    lines += [f"{name}: {body['total_pct']}%" for name, body in metrics["stress"].items()]
    lines.append(f"Simulated 10-day: {metrics['simulated_10_day']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="fetch every series again")
    args = parser.parse_args(argv)
    print(summary(run(refresh=args.refresh)))


if __name__ == "__main__":
    main()
