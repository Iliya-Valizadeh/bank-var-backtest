"""The whole study in one command: python study/run.py RAW_FOLDER OUT_FOLDER [--practice]

--practice scores 2000 to 2009, the years every setting was chosen on.
Without it, the script scores the locked years once, from January 2010.
"""

import json
import os
import pathlib
import sys

os.environ.setdefault("KERAS_BACKEND", "tensorflow")

import features
import numpy as np
import pandas as pd
import pooled
import scenario
import score
import stage

# Fixed before the locked years were scored. See docs/study_plan.md for the reasons.
SETTINGS = {
    "end": "2026-10-30",
    "first_year": 2010,
    "warm_up_years": 4,  # forecasts made before the test, so each line has past misses
    "rivals": ["garch1000", "gjrx2000"],
    "others": ["hist500", "ewma", "garch500", "gjr1000", "gjrx1000", "betat1000", "caviar1500"],
    "tail_days": 500,
    "class_share": 1.0,
    "speed": 0.02,
    "books": 100,
    "book_days": 500,
}


def members(t, years):
    """The volatility models that are averaged into the challenger."""
    return {
        "line": pooled.walk(t, lambda: pooled.Line(), years),
        "trees": pooled.walk(t, lambda: pooled.Trees(15, 200), years),
        "net": pooled.walk(t, lambda: pooled.Net((64, 32), 6, 5), years),
    }


def challenger(t, sd, classic, s=SETTINGS):
    """Average the models' lines, then correct them with past misses only."""
    parts = [pooled.tails(t, v, s["tail_days"], s["class_share"]) for v in sd.values()]
    raw = pooled.blend([*parts, *classic])
    out = raw.copy()
    ready = np.isfinite(raw[:, 0])
    u = t[ready]
    # Each group learns from its own misses only. Currencies are priced at noon and stocks at
    # 4 PM, so a stock miss today would reach tomorrow's currency line four hours too late.
    g = u.group.to_numpy()
    out[ready, 0], _ = pooled.track(u, raw[ready, 0], 0.01, s["speed"], g)
    q, th = pooled.track(u, raw[ready, 1], 0.025, s["speed"], g)
    out[ready, 1] = q
    out[ready, 2] = raw[ready, 2] * np.exp(th)
    return raw, out


def main(raw_folder, out_folder, practice=False):
    s = dict(SETTINGS)
    if practice:
        s |= {"end": "2009-12-31", "first_year": 2000}
    first = f"{s['first_year']}-01-01"
    warm = s["first_year"] - s["warm_up_years"]
    years = range(warm, int(s["end"][:4]) + 1)
    out_folder = pathlib.Path(out_folder)
    out_folder.mkdir(parents=True, exist_ok=True)

    series, kind, vix = stage.prepare(raw_folder, s["end"])
    gjr, _ = stage.gjr_feature(series, kind, vix)
    t = features.build(series, kind, vix, gjr)
    t["scale"] = stage.scale(series)
    lines = stage.run_classic(series, kind, vix, s["rivals"] + s["others"], f"{warm}-01-01")
    sd = members(t, years)
    stage.say("models ready")

    raw, fixed = challenger(t, sd, [lines["gjrx2000"][:, :3]], s)
    # The second rival with the challenger's tail and correction: what is left is the learning
    _, plus = challenger(t, {"gjrx": lines["gjrx2000"][:, 3]}, [], s)
    lines |= {"average": raw, "challenger": fixed, "gjrx_same_steps": plus}
    names = list(lines)
    for n in names:
        t[[n + "_q1", n + "_q2", n + "_es"]] = lines[n][:, :3]
    use = t[(t.date >= first).to_numpy()].copy()
    need = [n + c for n in names for c in ("_q1", "_q2", "_es")] + ["scale"]
    empty = ~np.isfinite(use[need].to_numpy(float))
    print("empty rows by column", {c: int(k) for c, k in zip(need, empty.sum(0), strict=True) if k})
    ok = ~empty.any(axis=1)
    use = use[ok]
    stage.say("days scored", use.date.nunique(), "rows", len(use), "left out", int((~ok).sum()))

    table = score.summary(use, names, s["rivals"][0])
    print(table.round(4).to_string())
    save(use, table, names, s, kind, out_folder, practice, int((~ok).sum()))

    # Part two: scenarios for whole books, built with each volatility model
    vols = {
        "garch": lines["garch1000"][:, 3],
        "gjrx": lines["gjrx2000"][:, 3],
        "average": np.exp(np.mean(np.log([*sd.values(), lines["gjrx2000"][:, 3]]), 0)),
    }
    ids, W = scenario.books(t, first, s["books"])
    b = scenario.run(t, W, ids, vols, f"{s['first_year'] + 5 * practice}-01-01", s["book_days"])
    bt = score.summary(b, ["plain", *vols], "plain")
    print("books from", b.date.min().date(), "to", b.date.max().date(), b.date.nunique(), "days")
    print(bt.round(4).to_string())
    bt.to_csv(out_folder / "books.csv")
    b.to_parquet(out_folder / "books_daily.parquet")


def save(use, table, names, s, kind, folder, practice, left_out):
    """Write the scores, the daily losses and every number the write-up needs."""
    table.to_csv(folder / "scores.csv")
    keep = ["date", "sid", "ret", "scale"] + [n + c for n in names for c in ("_q1", "_q2", "_es")]
    use[keep].astype({c: "float32" for c in keep[2:]}).to_parquet(folder / "forecasts.parquet")
    L = pd.DataFrame(
        {n: score.daily(use, score.tick(use.ret, use[n + "_q1"]) / use.scale) for n in names}
    )
    F = pd.DataFrame(
        {n: score.daily(use, score.fz0(use.ret, use[n + "_q2"], use[n + "_es"])) for n in names}
    )
    L.to_csv(folder / "daily_loss_var99.csv", float_format="%.6f")
    F.to_csv(folder / "daily_loss_es975.csv", float_format="%.6f")
    calm = ~((L.index >= "2020-02-20") & (L.index <= "2020-04-30"))
    res = {"settings": s, "practice": practice, "days": len(L), "rows": len(use), "tests": {}}
    res["rows_left_out"] = left_out
    for rival in s["rivals"]:
        d = L["challenger"] - L[rival]
        _, tt = score.nw_t(d, 22)
        _, ft = score.nw_t(F["challenger"] - F[rival], 22)
        res["tests"][rival] = {
            "loss_change_percent": 100 * (L["challenger"].mean() / L[rival].mean() - 1),
            "t": tt,
            "interval": list(score.block_ci(d.to_numpy(), L[rival].to_numpy())),
            "without_spring_2020": 100 * (L["challenger"][calm].mean() / L[rival][calm].mean() - 1),
            "es_loss_difference": (F["challenger"] - F[rival]).mean(),
            "es_t": ft,
        }
    group = np.array([kind[k] for k in kind])[use.sid.to_numpy()]
    by = {}
    for c in np.unique(group):
        x = use[group == c]
        by[str(c)] = {
            n: {
                "loss": float((score.tick(x.ret, x[n + "_q1"]) / x.scale).mean()),
                "breach_percent": float(100 * (x.ret < x[n + "_q1"]).mean()),
            }
            for n in names
        }
    res["by_class"] = by
    year = L.groupby(L.index.year).mean()
    res["by_year"] = {
        int(y): {
            r: float(100 * (year.loc[y, "challenger"] / year.loc[y, r] - 1)) for r in s["rivals"]
        }
        for y in year.index
    }
    (folder / "results.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--practice" in sys.argv)
