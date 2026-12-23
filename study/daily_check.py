"""Score the challenger once on the live book's own past, next to the live model.

python study/daily_check.py writes reports/study/daily_check.json. The rules are in
docs/decisions/0010-daily-challenger.md and were set before this was run.
"""

import json
import pathlib

import daily
import numpy as np
import score

from bank_var.multi_asset import MAIN_MODEL
from bank_var.var_models import all_models

FIRST = "2016-01-01"  # two years of the challenger's own lines come before this
OUT = pathlib.Path("reports/study/daily_check.json")


def compare(ret, lines):
    """Loss, breaches and the two bank tests for each 1% line on the same days."""
    loss = {n: score.tick(ret, q) for n, q in lines.items()}
    out = {"days": len(ret), "breaches_expected": round(0.01 * len(ret), 1)}
    for n, q in lines.items():
        hit = ret < q
        out[n] = {
            "breaches": int(hit.sum()),
            "kupiec_p": round(float(score.kupiec(int(hit.sum()), len(hit))), 4),
            "christoffersen_p": round(float(score.christoffersen(hit)), 4),
        }
    change = loss["challenger"] - loss["live_model"]
    low, high = score.block_ci(change, loss["live_model"])
    out["challenger_loss_vs_live_model_percent"] = round(
        100 * float(change.sum() / loss["live_model"].sum()), 2
    )
    out["range_95_percent"] = [round(float(low), 2), round(float(high), 2)]
    return out


def main():
    old = daily.past()
    lines = daily.limits(old.ret, old[list(daily.MEMBERS)].to_numpy(), daily.vix_now())
    live = all_models(old.ret / 100)[MAIN_MODEL]["var"].reindex(old.index)
    q = {"challenger": lines[:, 0], "live_model": -100 * live.to_numpy()}
    use = (old.index >= FIRST) & np.isfinite(q["challenger"]) & np.isfinite(q["live_model"])
    out = compare(old.ret.to_numpy()[use], {n: v[use] for n, v in q.items()})
    out |= {"first_day": str(old.index[use][0].date()), "last_day": str(old.index[use][-1].date())}
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
