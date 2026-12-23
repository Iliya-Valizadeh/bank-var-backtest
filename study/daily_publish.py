"""Publish the challenger's limit for the next trading day: python study/daily_publish.py

Adds one line to reports/live/challenger.csv, next to the live model's own file. A line is
written only while the Toronto market is closed and is never changed afterwards.
"""

from datetime import datetime

import daily
import pandas as pd

from bank_var import live, prices

OUT = live.FOLDER / "challenger.csv"
MARKET = "SPY"


def main(now=None):
    now = now or datetime.now(live.TORONTO)
    if live.market_is_open(now):
        print("The market is open, so nothing is published.")
        return
    old = daily.past()
    end = str((pd.Timestamp.now() + pd.Timedelta(days=1)).date())
    book = live.fetch_book(fetch=lambda tickers, start: prices.fetch_yahoo(tickers, start, end))
    start = str((old.index[-1] - pd.Timedelta(days=700)).date())
    spy = prices.wide(prices.fetch_yahoo((MARKET,), start, end), "adj_close")[MARKET]
    if now.time() < live.CLOSE:  # a half-finished day must never be treated as a closed one
        today = pd.Timestamp(now.date())
        book, spy = book[book.index < today], spy[spy.index < today]
    if live.too_late(book.index[-1], now):
        print("The newest close is not in yet, so nothing is published.")
        return
    last, line = daily.forecast(book, 100 * spy.pct_change().dropna(), daily.vix_now())
    row = {
        "published_at": pd.Timestamp(now).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_through": str(last.date()),
        "var_pct": f"{-line[0]:.3f}",
        "es_pct": f"{-line[2]:.3f}",
    }
    print({"added": live.add(OUT, row), **row})


if __name__ == "__main__":
    main()
