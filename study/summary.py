"""Work out the numbers on the results page: python study/summary.py FOLDER"""

import json
import pathlib
import sys

import pandas as pd

SERIES = 64


def _year(entry):
    return {k: round(v, 1) for k, v in entry.items()}


def summarize(folder):
    """The published numbers, from the scores, the books and the results file."""
    folder = pathlib.Path(folder)
    res = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    chronos = json.loads((folder / "chronos2.json").read_text(encoding="utf-8"))
    scores = pd.read_csv(folder / "scores.csv").set_index("model")
    books = pd.read_csv(folder / "books.csv").set_index("model")
    years = res["by_year"]
    return {
        "tests": {
            k: {
                "loss_change_percent": round(v["loss_change_percent"], 1),
                "interval": [round(x, 1) for x in v["interval"]],
                "without_spring_2020": round(v["without_spring_2020"], 1),
            }
            for k, v in res["tests"].items()
        },
        "models": {
            m: {
                "loss_vs_garch_percent": round(r["vs_base"], 1),
                "breach_percent": round(r["breach"], 2),
                "breach_975_percent": round(r["breach25"], 2),
                "series_passing": {
                    t: round(r[t] * SERIES / 100) for t in ("kupiec", "christ", "dq")
                },
            }
            for m, r in scores.iterrows()
        },
        "chronos2": {
            "loss_vs_garch_percent": round(chronos["loss_vs_garch1000_percent"], 1),
            "breach_percent": round(chronos["breach_percent"], 2),
        },
        "groups_vs_garch_percent": {
            g: round(100 * (v["challenger"]["loss"] / v["garch1000"]["loss"] - 1), 1)
            for g, v in res["by_class"].items()
        },
        "years_vs_rivals_percent": {y: _year(v) for y, v in years.items()},
        "years": {
            "all": len(years),
            "better_than_garch": sum(v["garch1000"] < 0 for v in years.values()),
            "better_than_second_rival": sum(v["gjrx2000"] < -0.05 for v in years.values()),
        },
        "books": {
            m: {
                "loss_vs_plain_replay_percent": round(r["vs_base"], 1),
                "breach_percent": round(r["breach"], 2),
            }
            for m, r in books.iterrows()
        },
    }


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1]) / "summary.json"
    text = json.dumps(summarize(sys.argv[1]), indent=1) + "\n"
    out.write_text(text, encoding="utf-8", newline="\n")
