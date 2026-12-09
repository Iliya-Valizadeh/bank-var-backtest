"""Two checks on how far to trust the main results. Run with `make robustness`.

1. Test calibration. The Kupiec and Christoffersen tests are run on exception flags
   simulated with a known truth. A correct test rejects a true model about 5% of the
   time at the 5% level, and it should reject a wrong model often.
2. Sensitivity. Weaknesses 3, 4 and 7 in docs/whats_weak.md, each tested on the real
   returns: a GARCH that reacts more to losses, GARCH refitted more often, and other
   ways to read the 1% point of the historical window.

Results go to `reports/robustness.json`. Both parts use fixed seeds and the same
returns as `make report`, so reruns match.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Literal, get_args

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from bank_var import backtest, boc, evaluate, prices
from bank_var.var_models import (
    COLUMNS,
    REFIT_EVERY,
    VAR_LEVEL,
    WINDOWS,
    rolling_fhs,
    rolling_fhs_gjr,
)

OUT = Path("reports/robustness.json")
SEED = 20261208
SIM_DAYS = 3744
SIM_RUNS = 5000
ALPHA = 0.05

# np.quantile methods for the 1% point. "linear" is the main result (ADR 0001, the same
# as Excel PERCENTILE.INC). "weibull" is Excel PERCENTILE.EXC. "lower" and "higher" are
# the real day just below and just above the 1% point.
Method = Literal["linear", "lower", "higher", "weibull"]
QUANTILE_METHODS: tuple[Method, ...] = get_args(Method)
HISTORICAL = ("hs250", "hs500")
REFITS = (REFIT_EVERY, 5, 1)


def simulate_flags(
    runs: int, days: int, rate: float, rng: np.random.Generator, repeat: float | None = None
) -> np.ndarray:
    """Simulated exception flags, shape (runs, days), each run starting at its long-run rate.

    With `repeat` None the days are independent and each is an exception with
    probability `rate`. With `repeat` set, an exception is followed by another with
    probability `repeat`, and the chance after a quiet day is chosen so the long-run
    rate stays `rate`. That gives bunched exceptions with the same average count.
    """
    draws = rng.random((runs, days))
    if repeat is None:
        return draws < rate
    start = repeat if rate >= 1 else rate * (1 - repeat) / (1 - rate)
    flags = np.empty((runs, days), dtype=bool)
    flags[:, 0] = draws[:, 0] < rate
    for t in range(1, days):
        flags[:, t] = draws[:, t] < np.where(flags[:, t - 1], repeat, start)
    return flags


def rejection_rates(flags: np.ndarray, level: float, alpha: float = ALPHA) -> dict[str, float]:
    """Share of runs where each test rejects at `alpha`."""
    kupiec = ind = cc = 0
    for row in flags:
        series = pd.Series(row)
        kupiec += backtest.kupiec_pof(int(row.sum()), row.size, level)[1] < alpha
        chris = backtest.christoffersen(series, level)
        ind += chris["p_ind"] < alpha
        cc += chris["p_cc"] < alpha
    runs = len(flags)
    return {
        "kupiec": round(kupiec / runs, 3),
        "christoffersen_ind": round(ind / runs, 3),
        "christoffersen_cc": round(cc / runs, 3),
    }


def calibration(runs: int = SIM_RUNS, days: int = SIM_DAYS, seed: int = SEED) -> dict[str, Any]:
    """Rejection rates of the three tests on simulated exceptions with a known truth."""
    rng = np.random.default_rng(seed)
    rate = 1 - VAR_LEVEL
    scenarios = {
        "correct_independent": simulate_flags(runs, days, rate, rng),
        "too_many_independent": simulate_flags(runs, days, 1.5 * rate, rng),
        "correct_rate_bunched": simulate_flags(runs, days, rate, rng, repeat=0.2),
    }
    return {
        "runs": runs,
        "days": days,
        "alpha": ALPHA,
        "scenarios": {k: rejection_rates(v, VAR_LEVEL) for k, v in scenarios.items()},
    }


def historical_table(returns: pd.Series, window: int, method: Method) -> pd.DataFrame:
    """Rolling historical 99% VaR with another quantile rule, in the `var` column."""
    values = returns.to_numpy(dtype=float)
    out = np.full((len(values), len(COLUMNS)), np.nan)
    windows = sliding_window_view(values, window)[
        :-1
    ]  # window k ends the day before day k + window
    out[window:, 0] = -np.quantile(windows, 1 - VAR_LEVEL, axis=1, method=method)
    return pd.DataFrame(out, index=returns.index, columns=COLUMNS)


def _stats(returns: pd.Series, table: pd.DataFrame, index: pd.Index) -> dict[str, Any]:
    exc = backtest.exceptions(returns.loc[index], table.loc[index, "var"])
    stats = backtest.flag_stats(exc, VAR_LEVEL)
    keep = ("exceptions", "kupiec_p", "christoffersen_ind_p", "max_250d_exceptions")
    out = {k: stats[k] for k in keep}
    out["red_zone_days"] = stats["zone_days"]["red"]
    return out


def _vs_main(label: str, got: dict[str, Any], main: dict[str, Any]) -> None:
    """Stop if a rerun of a main model does not give the main result."""
    if got["exceptions"] != main["exceptions"]:
        raise RuntimeError(
            f"{label}: {got['exceptions']} exceptions, main run has {main['exceptions']}"
        )


def biggest_gain_day(returns: pd.Series) -> str:
    """Date of the largest one-day gain, as YYYY-MM-DD."""
    day = pd.DatetimeIndex(returns.index)[int(np.argmax(returns.to_numpy()))]
    return str(day.date())


def jump_after_gain(returns: pd.Series, table: pd.DataFrame, gain_day: str) -> float:
    """Change in 99% VaR, in percent, from the day of the biggest gain to the next day."""
    day = returns.index.get_loc(pd.Timestamp(gain_day))
    assert isinstance(day, int)
    var = table["var"]
    return round(100 * float(var.iloc[day + 1] / var.iloc[day] - 1), 1)


def sensitivity(
    book_name: str, returns: pd.Series, main: dict[str, Any], refit_runs: tuple[int, ...] = REFITS
) -> dict[str, Any]:
    """Alternative settings for one book, scored on the same days as the main run."""
    index = returns.index[max(WINDOWS.values()) :]
    gain_day = biggest_gain_day(returns)
    quantile: dict[str, Any] = {}
    for model in HISTORICAL:
        window = WINDOWS[model]
        for method in QUANTILE_METHODS:
            got = _stats(returns, historical_table(returns, window, method), index)
            if method == "linear":
                _vs_main(f"{book_name} {model}", got, main[model])
            quantile[f"{model}_{method}"] = got
    refits: dict[str, Any] = {}
    jumps: dict[str, float] = {}
    for every in refit_runs:
        table = rolling_fhs(returns, WINDOWS["fhs500"], every)
        got = _stats(returns, table, index)
        if every == REFIT_EVERY:
            _vs_main(f"{book_name} fhs500", got, main["fhs500"])
            jumps["garch"] = jump_after_gain(returns, table, gain_day)
        refits[f"every_{every}_days"] = got
    gjr_table = rolling_fhs_gjr(returns, WINDOWS["fhs500"], REFIT_EVERY)
    asym = evaluate.score(returns.loc[index], {"gjr": gjr_table.loc[index]})["gjr"]
    jumps["gjr"] = jump_after_gain(returns, gjr_table, gain_day)
    return {
        "historical_quantile": quantile,
        "garch_refit": refits,
        "asymmetric_garch": {
            **_stats(returns, gjr_table, index),
            "es_ratio": asym["es_ratio"],
        },
        "var_change_day_after_biggest_gain_pct": {"date": gain_day, **jumps},
    }


def run(
    metrics_path: Path = evaluate.REPORTS / "metrics.json",
    out: Path = OUT,
    cache: Path = prices.CACHE,
    yield_cache: Path = boc.CACHE,
) -> dict[str, Any]:
    """Calibrate the tests, then run the sensitivity checks on both books."""
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    frame = prices.load_prices(cache)
    yields = boc.load_yields(yield_cache)
    assets, bond, _ = evaluate.build_returns(frame, yields)
    stocks = evaluate.book_returns(assets)
    result: dict[str, Any] = {"test_calibration": calibration(), "books": {}}
    for name, weights in evaluate.BOOKS.items():
        book = (weights["stocks"] * stocks + weights["bond"] * bond).rename(name)
        main = metrics["backtest"]["books"][name]["models"]
        result["books"][name] = sensitivity(name, book, main)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    result = run()
    print(json.dumps(result["test_calibration"], indent=2))


if __name__ == "__main__":
    main()
