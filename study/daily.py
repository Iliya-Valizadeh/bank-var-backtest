"""The challenger's limit for the live book, published each weekday next to the live model's.

`daily_train.py` teaches the study's models once a year and saves them in study/daily_model/.
This script shows them the book's newest days and adds one line to reports/live/challenger.csv.
A line is written only while the Toronto market is closed and is never changed afterwards.
"""

import json
import pathlib
from datetime import datetime

import features
import lightgbm as lgb
import numpy as np
import pandas as pd
import panel
import pooled
import stage
from run import SETTINGS, challenger

from bank_var import live, prices

MODEL = pathlib.Path(__file__).parent / "daily_model"
OUT = live.FOLDER / "challenger.csv"
MARKET = "SPY"
# The book is one series, so its 1% line comes from its own past days and not from a group.
BOOK = SETTINGS | {"class_share": 0.0}
MEMBERS = ("line", "trees", "net")


def shared(m, vix):
    """What every series sees: the US stock market and the VIX, one row per US trading day.

    The study also measured how 49 industries move together. That data comes weeks late, so
    the daily version leaves it out.
    """
    v = m**2
    b = v.ewm(alpha=0.06).mean().clip(lower=1e-6)
    f = {}
    for n in (5, 22):
        f[f"m_rv{n}"] = np.log(v.rolling(n).mean().clip(lower=1e-6) / v.rolling(250).mean())
    f["m_r1"] = (m / np.sqrt(b)).clip(-12, 12)
    f["m_down22"] = (m.where(m < 0, 0) ** 2).rolling(22).sum() / v.rolling(22).sum()
    f["m_level"] = 0.5 * np.log(b)
    return pd.DataFrame(f).dropna(), features.fear(vix, b)


def build(series, kind, m, vix):
    """The study's table with the inputs that arrive every evening. See features.build."""
    gjr, _ = stage.gjr_feature(series, kind, vix)
    tables = shared(m, vix)
    rows = []
    for i, (k, r) in enumerate(series.items()):
        f, base = features.own(r)
        day = r.index.to_numpy()
        known = day if kind[k] == "stocks" else np.r_[day[:1], day[:-1]]
        for table in tables:
            for c in table:
                f[c] = panel.before(table[c], known)
        f["gjr"] = np.log(np.maximum(gjr[k], 1e-6) / base)
        for c in features.CLASSES[1:]:
            f["is_" + c] = float(kind[k] == c)
        f = f.astype("float32")
        f.insert(0, "base", base)
        f.insert(0, "ret", r.to_numpy())
        f.insert(0, "group", features.group(k, kind[k]))
        f.insert(0, "sid", i)
        f.insert(0, "date", day)
        rows.append(f)
    return pd.concat(rows, ignore_index=True)


def to_sd(log_ratio, base):
    """A model's answer is the log of tomorrow's variance over the running variance."""
    return np.sqrt(np.asarray(base, float) * np.exp(np.clip(log_ratio, -4, 4)))


class Saved:
    """The three trained models, read from files. The networks need NumPy only."""

    def __init__(self, folder=MODEL):
        folder = pathlib.Path(folder)
        self.about = json.loads((folder / "about.json").read_text(encoding="utf-8"))
        a = np.load(folder / "line.npz")
        self.line = pooled.Line()
        self.line.m, self.line.s, self.line.b = a["m"], a["s"], a["b"]
        self.line.miss = bool(a["miss"])
        self.trees = lgb.Booster(model_str=(folder / "trees.txt").read_text(encoding="utf-8"))
        self.net = dict(np.load(folder / "net.npz"))

    def _net(self, X):
        n = self.net
        Z = np.nan_to_num(np.clip((X - n["m"]) / n["s"], -6, 6), nan=0.0)
        out = []
        for i in range(int(n["seeds"])):
            h = Z
            for j in range(int(n["layers"])):
                h = h @ n[f"w{i}_{j}"] + n[f"b{i}_{j}"]
                if j < int(n["layers"]) - 1:
                    h = h / (1 + np.exp(-h))  # swish
            out.append(h[:, 0])
        return np.mean(out, 0)

    def predict(self, t):
        """Each model's standard deviation for every row of the table."""
        X = t[self.about["columns"]].to_numpy("float32")
        raw = (self.line.predict(X), self.trees.predict(X, raw_score=True), self._net(X))
        return np.column_stack([to_sd(x, t.base) for x in raw])


def limits(r, sd, vix):
    """The three steps of the study on one series. `sd` has one column per model.

    Returns the 1% line, the 2.5% line and the expected shortfall, all as returns in percent.
    """
    t = pd.DataFrame({"date": r.index, "sid": 0, "group": 0, "ret": r.to_numpy()})
    rival = stage.run_classic({"book": r}, {"book": "stocks"}, vix, ["gjrx2000"], "1990-01-01")
    models = dict(zip(MEMBERS, sd.T, strict=True))
    _, fixed = challenger(t, models, [rival["gjrx2000"][:, :3]], BOOK)
    return fixed


def past(folder=MODEL):
    """The book's past days and what each model said about them before they happened."""
    return pd.read_csv(pathlib.Path(folder) / "history.csv", index_col="date", parse_dates=True)


def forecast(book, m, vix, folder=MODEL):
    """The challenger's three lines for the trading day after the last one in `book`."""
    old = past(folder)
    new = 100 * book[book.index > old.index[-1]]
    last = new.index[-1] if len(new) else old.index[-1]
    if vix.index[-1] < last or m.index[-1] < last:
        raise ValueError(f"the VIX or the US market has no close for {last.date()} yet")
    # An empty next day at the end. Its features come from the days before it.
    nxt = pd.Series([0.0], index=[last + pd.offsets.BDay(1)])
    r = pd.concat([old.ret, new, nxt])
    t = build({"book": r}, {"book": "stocks"}, m, vix)
    ahead = t.iloc[len(old) :]
    sd = np.vstack([old[list(MEMBERS)].to_numpy(), Saved(folder).predict(ahead)])
    if not np.isfinite(sd[len(old) :]).all():
        raise ValueError("a model gave no number for one of the new days")
    return last, limits(r, sd, vix)[-1]


def vix_now():
    """Every VIX close so far. The exchange posts the newest one the same evening."""
    table = pd.read_csv(panel.VIX, storage_options={"User-Agent": "Mozilla/5.0"})
    return pd.Series(table.CLOSE.to_numpy(float), index=pd.to_datetime(table.DATE))


def main(now=None):
    now = now or datetime.now(live.TORONTO)
    if live.market_is_open(now):
        print("The market is open, so nothing is published.")
        return
    old = past()
    end = str((pd.Timestamp.now() + pd.Timedelta(days=1)).date())
    book = live.fetch_book(fetch=lambda tickers, start: prices.fetch_yahoo(tickers, start, end))
    start = str((old.index[-1] - pd.Timedelta(days=700)).date())
    spy = prices.wide(prices.fetch_yahoo((MARKET,), start, end), "adj_close")[MARKET]
    if now.time() < live.CLOSE:  # a half-finished day must never be treated as a closed one
        today = pd.Timestamp(now.date())
        book, spy = book[book.index < today], spy[spy.index < today]
    last, line = forecast(book, 100 * spy.pct_change().dropna(), vix_now())
    row = {
        "published_at": pd.Timestamp(now).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_through": str(last.date()),
        "var_pct": f"{-line[0]:.3f}",
        "es_pct": f"{-line[2]:.3f}",
    }
    print({"added": live.add(OUT, row), **row})


if __name__ == "__main__":
    main()
