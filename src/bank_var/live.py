"""A public forecast of the next trading day's loss limit, scored once the day is over.

Each run adds one line to reports/live/forecasts.csv: the 99% value at risk of the
seven-asset book for the next trading day. A line is written only while the Toronto market
is closed, so no part of that day is known, and it is never changed afterwards. The git
history shows when each line was published. Run with `make live`.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from bank_var import backtest, boc, bonds, gaps, plots, prices
from bank_var.markets import US_FUNDS
from bank_var.multi_asset import MAIN_MODEL, weighted
from bank_var.var_models import VAR_LEVEL, all_models

FOLDER = Path("reports/live")
TORONTO = ZoneInfo("America/Toronto")
OPEN, CLOSE = time(9, 30), time(16, 30)
# Enough calendar days to fill the 500-day window. The Bank of Canada's currency rates are
# posted the same afternoon, so the live forecast uses them. The long test uses the
# Federal Reserve's, because the Bank of Canada's start in 2017.
CALENDAR_DAYS = 1000
BOC_FX = {"usd": "FXUSDCAD", "eur": "FXEURCAD"}
BASELINE = "normal250"


def market_is_open(now: datetime) -> bool:
    """True on a weekday between the open and half an hour after the close, Toronto time."""
    local = now.astimezone(TORONTO)
    return local.weekday() < 5 and OPEN <= local.time() < CLOSE


def too_late(last_day: pd.Timestamp, now: datetime) -> bool:
    """True when the day after `last_day` has already started, so its limit can't be published.

    This happens when the price source has not posted the newest close yet.
    """
    local = now.astimezone(TORONTO)
    target = (last_day + pd.offsets.BDay(1)).date()
    return target < local.date() or (target == local.date() and local.time() >= OPEN)


def build_book(stocks: pd.DataFrame, funds: pd.DataFrame, rates: dict[str, pd.Series]) -> pd.Series:
    """Daily return of the seven-asset book on days when stocks and funds both traded.

    A currency rate or yield that is not posted yet is carried forward for up to 5 days.
    A trading day with no prices stops the run, because the next return would cover two days.
    """
    banks = prices.wide(stocks, "adj_close").dropna()
    fund = prices.wide(funds, "adj_close").dropna()
    # The Bank of Canada posts a rate on every Toronto trading day but one or two a year.
    toronto, new_york = pd.DatetimeIndex(banks.index), pd.DatetimeIndex(fund.index)
    posted = pd.DatetimeIndex(rates["usd"].dropna().index)
    gaps.stop_on_missing_day("Toronto", toronto, posted)
    gaps.stop_on_missing_day("New York", new_york, gaps.new_york_days(new_york[0], new_york[-1]))
    days = banks.index.intersection(fund.index)
    filled = {k: v.reindex(v.index.union(days)).ffill(limit=5).loc[days] for k, v in rates.items()}
    levels = pd.DataFrame({name: fund.loc[days, t] * filled["usd"] for name, t in US_FUNDS.items()})
    levels = levels.join(pd.DataFrame({k: filled[k] for k in BOC_FX}))
    table = levels.pct_change(fill_method=None).iloc[1:]
    table["bank_stocks"] = banks.loc[days].pct_change(fill_method=None).iloc[1:].mean(axis=1)
    table["bond"] = bonds.bond_returns(filled["yield"])
    if table.isna().any().any():
        raise ValueError("a series has a gap that could not be filled")
    return weighted(table)


def fetch_book(
    fetch: prices.Fetcher = prices.fetch_yahoo, fetch_boc: boc.YieldFetcher = boc.fetch_series
) -> pd.Series:
    """The book's returns from the newest data."""
    start = str((pd.Timestamp.now() - pd.Timedelta(days=CALENDAR_DAYS)).date())
    names = {**BOC_FX, "yield": boc.GOC_10Y}
    rates = {k: fetch_boc(v, start).set_index("date")["value"] for k, v in names.items()}
    return build_book(fetch(prices.TICKERS, start), fetch(tuple(US_FUNDS.values()), start), rates)


def next_day_forecast(book: pd.Series, now: datetime) -> dict[str, str]:
    """The limits for the trading day after the last one in `book`."""
    # The models forecast each row from the rows before it, so add an empty next day.
    next_day = book.index[-1] + pd.offsets.BDay(1)
    tables = all_models(pd.concat([book, pd.Series([0.0], index=[next_day])]))
    main, simple = tables[MAIN_MODEL].iloc[-1], tables[BASELINE].iloc[-1]
    return {
        "published_at": now.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_through": str(book.index[-1].date()),
        "var_pct": f"{100 * main['var']:.3f}",
        "es_pct": f"{100 * main['es']:.3f}",
        "simple_var_pct": f"{100 * simple['var']:.3f}",
    }


def read(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def add(path: Path, row: dict[str, str]) -> bool:
    """Append the forecast unless that day already has one. Old lines are never touched."""
    if any(old["data_through"] == row["data_through"] for old in read(path)):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, list(row), lineterminator="\n")
        if new:
            writer.writeheader()
        writer.writerow(row)
    return True


def settle(rows: list[dict[str, str]], book: pd.Series) -> list[dict[str, Any]]:
    """Match each forecast with the return of the next trading day, when it is known."""
    out = []
    for row in rows:
        after = book[book.index > pd.Timestamp(row["data_through"])]
        done: dict[str, Any] = {"day": None, "return_pct": None, "beaten": None}
        if len(after):
            change = 100 * float(after.iloc[0])
            done = {
                "day": str(after.index[0].date()),
                "return_pct": round(change, 3),
                "beaten": change < -float(row["var_pct"]),
                "simple_beaten": change < -float(row["simple_var_pct"]),
            }
        out.append({**row, **done})
    return out


def add_challenger(settled: list[dict[str, Any]], lines: list[dict[str, str]]) -> None:
    """Put the challenger's limit beside the live model's on the days when it has one."""
    limits = {line["data_through"]: line["var_pct"] for line in lines}
    for row in settled:
        limit = limits.get(row["data_through"])
        row["challenger_var_pct"] = limit
        known = limit is not None and row["day"] is not None
        row["challenger_beaten"] = row["return_pct"] < -float(limit or 0) if known else None


def head_to_head(settled: list[dict[str, Any]]) -> dict[str, int]:
    """Days the challenger was published and scored, and limits beaten on those same days."""
    both = [r for r in settled if r.get("challenger_beaten") is not None]
    return {
        "published": sum(r.get("challenger_var_pct") is not None for r in settled),
        "scored": len(both),
        "beaten": sum(bool(r["challenger_beaten"]) for r in both),
        "live_model_beaten": sum(bool(r["beaten"]) for r in both),
    }


def scoreboard(settled: list[dict[str, Any]]) -> dict[str, Any]:
    """Days published and scored, limits beaten, and what a right model would give."""
    done = [r for r in settled if r["day"]]
    beaten = sum(bool(r["beaten"]) for r in done)
    out: dict[str, Any] = {
        "published": len(settled),
        "scored": len(done),
        "beaten": beaten,
        "simple_beaten": sum(bool(r["simple_beaten"]) for r in done),
        "expected": round(len(done) * (1 - VAR_LEVEL), 2),
        "enough_days_to_judge": len(done) >= backtest.BASEL_DAYS,
        "challenger": head_to_head(settled),
    }
    if out["enough_days_to_judge"]:
        out["kupiec_p"] = round(backtest.kupiec_pof(beaten, len(done), VAR_LEVEL)[1], 4)
    return out


def page(settled: list[dict[str, Any]], board: dict[str, Any]) -> str:
    """The Markdown page that shows the newest forecasts and the score so far."""
    last = settled[-1]
    verdict = (
        f"A Kupiec test on them gives p = {board['kupiec_p']}."
        if board["enough_days_to_judge"]
        else f"That is too few to judge the model. The Basel check needs {backtest.BASEL_DAYS}."
    )
    other, limit = board["challenger"], last.get("challenger_var_pct")
    says = f"Its limit for the same day is {float(limit):.2f}%. " if limit else ""
    lines = [
        "# Live forecast",
        "",
        f"**After {last['data_through']}, the book should lose no more than "
        f"{float(last['var_pct']):.2f}% on the next trading day, 99 times out of 100.**",
        "",
        f"Forecasts published: {board['published']}. Scored: {board['scored']}. "
        f"Limit beaten: {board['beaten']}. {verdict}",
        "",
        "The challenger is the model that won the [64-market study](../../docs/study_results.md). "
        f"{says}Published: {other['published']}. Scored: {other['scored']}. "
        f"Limit beaten: {other['beaten']}, against {other['live_model_beaten']} for the live "
        "model on the same days.",
        "",
        "![Each day's return against the limit published before it](live.png)",
        "",
        "| Published (UTC) | Data through | 99% limit | Next day | Return | Limit held? "
        "| Challenger's limit | Held? |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in settled[::-1][:20]:
        held = "waiting" if row["day"] is None else ("no" if row["beaten"] else "yes")
        limit = row.get("challenger_var_pct")
        theirs = f"-{float(limit):.2f}%" if limit else "none"
        beaten = row.get("challenger_beaten")
        kept = "" if not limit else "waiting" if beaten is None else "no" if beaten else "yes"
        change = "" if row["day"] is None else f"{row['return_pct']:.2f}%"
        lines.append(
            f"| {row['published_at']} | {row['data_through']} | -{float(row['var_pct']):.2f}% "
            f"| {row['day'] or ''} | {change} | {held} | {theirs} | {kept} |"
        )
    lines += [
        "",
        "Every line is in [forecasts.csv](forecasts.csv) and [challenger.csv](challenger.csv).",
        "Lines are added, never edited, and each one is committed before the Toronto market",
        "opens. Not investment advice.",
        "",
    ]
    return "\n".join(lines)


def update(book: pd.Series, now: datetime, folder: Path = FOLDER) -> dict[str, Any]:
    """Publish the next forecast if the market is closed, then rescore everything."""
    path = folder / "forecasts.csv"
    closed = not market_is_open(now) and not too_late(book.index[-1], now)
    added = add(path, next_day_forecast(book, now)) if closed else False
    settled = settle(read(path), book)
    if not settled:
        return {"added": False, "published": 0}
    add_challenger(settled, read(folder / "challenger.csv"))
    board = scoreboard(settled)
    (folder / "score.json").write_text(json.dumps(board, indent=2) + "\n", encoding="utf-8")
    (folder / "README.md").write_text(page(settled, board), encoding="utf-8")
    plots.live(book.tail(60), settled, folder / "live.png")
    return {"added": added, **board}


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    now = datetime.now(TORONTO)
    end = str((pd.Timestamp.now() + pd.Timedelta(days=1)).date())
    book = fetch_book(fetch=lambda tickers, start: prices.fetch_yahoo(tickers, start, end))
    # A half-finished day must never be treated as a closed one.
    if now.time() < CLOSE and book.index[-1].date() == now.date():
        book = book.iloc[:-1]
    print(update(book, now), "book return today", round(100 * float(np.asarray(book)[-1]), 2))


if __name__ == "__main__":
    main()
