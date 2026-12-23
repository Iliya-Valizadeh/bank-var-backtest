"""Teach the daily challenger's models: python study/daily_train.py RAW BOOK_FILE OUT_FOLDER

1. On the practice years, 2000 to 2009, check what the daily version loses against the
   study's own challenger. The locked years are not scored.
2. Teach the models once a year on all earlier years and let each one forecast the live
   book in the year after. The last set is saved for the daily run.

BOOK_FILE has three columns: date, the book's return and the return of SPY, in percent. The
book is empty on days when only the US market was open.
"""

import io
import json
import os
import pathlib
import sys
import zipfile

os.environ.setdefault("KERAS_BACKEND", "tensorflow")

import daily
import features
import numpy as np
import pandas as pd
import panel
import pooled
import run
import score
import stage

FACTORS = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Research_Data_Factors_daily_CSV.zip"
)
FIRST_YEAR = 2010  # the first year the book's own past is long enough


def us_market(folder, end):
    """Daily return of the whole US stock market in percent, close to what SPY returns."""
    path = pathlib.Path(folder) / "ff3.zip"
    if not path.exists():
        panel.subprocess.run(
            ["curl", "-sL", "-m", "90", "--retry", "4", "-o", str(path), FACTORS], check=True
        )
    z = zipfile.ZipFile(path)
    lines = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    top = next(i for i, x in enumerate(lines) if x.startswith(",Mkt-RF"))
    rows = [x for x in lines[top:] if x.startswith(",") or x[:8].strip().isdigit()]
    d = pd.read_csv(io.StringIO("\n".join(rows)), index_col=0)
    d.index = pd.to_datetime(d.index.astype(str))
    return (d["Mkt-RF"] + d["RF"]).loc["1963-07-01":end]


def practice(raw):
    """The study's challenger and the daily version on the same practice days."""
    end = "2009-12-31"
    series, kind, vix = stage.prepare(raw, end)
    gjr, _ = stage.gjr_feature(series, kind, vix)
    tables = {
        "study": features.build(series, kind, vix, gjr),
        "daily": daily.build(series, kind, us_market(raw, end), vix),
    }
    lines = stage.run_classic(series, kind, vix, ["garch1000", "gjrx2000"], "1996-01-01")
    t = tables["study"]
    for n, x in tables.items():
        sd = run.members(x, range(1996, 2010))
        _, lines[n] = run.challenger(x, sd, [lines["gjrx2000"][:, :3]])
        stage.say(n, "ready")
    t["scale"] = stage.scale(series)
    for n in lines:
        t[[n + "_q1", n + "_q2", n + "_es"]] = lines[n][:, :3]
    use = t[(t.date >= "2000-01-01").to_numpy()]
    need = [n + c for n in lines for c in ("_q1", "_q2", "_es")] + ["scale"]
    use = use[np.isfinite(use[need].to_numpy(float)).all(axis=1)]
    loss = pd.DataFrame(
        {n: score.tick(use.ret, use[n + "_q1"]) / use.scale for n in lines}
    ).groupby(use.date.to_numpy())
    loss = loss.mean()
    out = {
        "years": "2000 to 2009",
        "days": len(loss),
        "rows": len(use),
        "daily_loss_vs_study_percent": 100 * (loss.daily.sum() / loss.study.sum() - 1),
        "study_loss_vs_garch_percent": 100 * (loss.study.sum() / loss.garch1000.sum() - 1),
        "daily_loss_vs_garch_percent": 100 * (loss.daily.sum() / loss.garch1000.sum() - 1),
        "breach_percent": {n: 100 * float((use.ret < use[n + "_q1"]).mean()) for n in lines},
    }
    print(json.dumps(out, indent=1))
    return out


def save(models, columns, year, out):
    """Write the three models as plain files."""
    line, trees, net = models
    np.savez(out / "line.npz", m=line.m, s=line.s, b=line.b, miss=line.miss)
    trees.m[0].save_model(str(out / "trees.txt"))
    d = {"m": net.m, "s": net.s, "seeds": len(net.n)}
    for i, n in enumerate(net.n):
        w = n.get_weights()
        d["layers"] = len(w) // 2
        for j in range(len(w) // 2):
            d[f"w{i}_{j}"], d[f"b{i}_{j}"] = w[2 * j], w[2 * j + 1]
    np.savez(out / "net.npz", **d)
    about = {"learned_through": f"{year - 1}-12-31", "columns": columns}
    (out / "about.json").write_text(json.dumps(about, indent=1) + "\n", encoding="utf-8")


def teach(raw, book_file, out):
    """One set of models per year. Each forecasts the book in the year it has not seen."""
    b = pd.read_csv(book_file, index_col=0, parse_dates=True)
    book, spy = b.book.dropna(), b.spy.dropna()
    last = book.index[-1].year
    series, kind, vix = stage.prepare(raw, f"{last - 1}-12-31")
    t = daily.build(series, kind, us_market(raw, f"{last - 1}-12-31"), vix)
    vix = panel.load(raw, book.index[-1])[2]
    x = daily.build({"book": book}, {"book": "stocks"}, spy, vix)
    c = pooled.columns(t)
    X, y, yr = t[c].to_numpy("float32"), pooled.target(t, 30.0), t.date.dt.year.to_numpy()
    ok = (t.date >= "1970-01-01").to_numpy() & ~np.isnan(X[:, c.index("rv1000")])
    Xb, yb = x[c].to_numpy("float32"), x.date.dt.year.to_numpy()
    sd = np.full((len(x), 3), np.nan)
    for a in range(FIRST_YEAR, last + 1):
        past, now = ok & (yr < a), yb == a
        make = (pooled.Line(), pooled.Trees(15, 200), pooled.Net((64, 32), 6, 5))
        models = [m.fit(X[past], y[past]) for m in make]
        raw_out = [m.predict(Xb[now]) for m in models]
        sd[now] = np.column_stack([daily.to_sd(v, x.base[now]) for v in raw_out])
        stage.say(a, "learned from", int(past.sum()), "rows")
    save(models, c, last, out)
    h = pd.DataFrame(sd, index=book.index.rename("date"), columns=list(daily.MEMBERS))
    h.insert(0, "ret", book)
    h.round(6).to_csv(out / "history.csv", lineterminator="\n")
    # The saved files must give the same numbers as the models they came from.
    again = daily.Saved(out).predict(x[now])
    print("largest gap after saving", float(np.abs(again / sd[now] - 1).max()))


if __name__ == "__main__":
    raw_folder, book_path, out_path = map(pathlib.Path, sys.argv[1:4])
    out_path.mkdir(parents=True, exist_ok=True)
    (out_path / "practice.json").write_text(json.dumps(practice(raw_folder), indent=1) + "\n")
    teach(raw_folder, book_path, out_path)
