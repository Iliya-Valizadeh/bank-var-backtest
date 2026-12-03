"""Test an implied volatility VaR model on Bloomberg data, on the York terminal only.

York's Bloomberg data must stay on the terminal it came from. This script reads the
Calc sheet of iv_var.xlsx after its BDH formulas have filled (as .xlsx or saved as
.csv), prints every result for reading on the terminal, and ends with a block of pass
or fail lines. Only that block may leave the terminal.

Usage, in BQuant or any Python on the terminal PC:

    python iv_var.py iv_var.csv
    python iv_var.py iv_var.csv --port 2.9 --port-window 250

It needs numpy and pandas (and openpyxl to read .xlsx). If the arch package is
installed, it also runs the GARCH filtered model of the main repo on the same data.
It does not import the main repo, so it runs where only this one file can be copied.
"""

from __future__ import annotations

import argparse
import datetime as dt
import math
from collections.abc import Callable
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd

BANKS = ["RY", "TD", "BNS", "BMO", "CM", "NA"]
VAR_LEVEL = 0.99
ES_LEVEL = 0.975
BASEL_DAYS = 250
RED_ZONE = 10
REFIT_EVERY = 21
# Exception counts of the main repo on Yahoo data for the bank book (reports/metrics.json).
YAHOO_EXCEPTIONS = {"hs250": 55, "hs500": 49, "normal250": 97}
SOURCE_TOLERANCE = 3  # a guess: counts within 3 of the Yahoo run mean the sources agree
PORT_TOLERANCE = 0.10  # a guess: PORT's VaR within 10% of ours, given method differences
MAX_FILLED_SHARE = 0.02  # implied vol may be carried forward on at most 2% of dates
ES_RATIO_BAND = 0.05  # "ES ratio near 1" means within 0.05 of 1
LOG = Path("iv_var_log.csv")  # stays on the terminal

COLUMNS = ["date"] + [f"tr_{b}" for b in BANKS] + [f"iv_{b}" for b in BANKS] + ["iv_filled"]


def load(path: str) -> pd.DataFrame:
    """Read the Calc sheet: dates, a total return index and an implied vol per bank."""
    if path.lower().endswith((".xlsx", ".xlsm")):
        raw = pd.read_excel(path, sheet_name="Calc", usecols=COLUMNS)
    else:
        raw = pd.read_csv(path, usecols=COLUMNS)
    raw = raw.dropna(subset=["date"]).copy()
    raw["date"] = pd.to_datetime(raw["date"])
    for name in COLUMNS[1:]:
        raw[name] = pd.to_numeric(raw[name], errors="coerce")
    return raw.set_index("date").sort_index()


def prepare(
    raw: pd.DataFrame,
) -> tuple[np.ndarray, np.ndarray, pd.DatetimeIndex, dict[str, int]]:
    """Daily bank returns and the implied vol at the close before each return day.

    Dates where any bank has no total return are dropped first, as in the main repo.
    """
    tr_cols = [f"tr_{b}" for b in BANKS]
    complete = raw.loc[raw[tr_cols].notna().all(axis=1)]
    tr = complete[tr_cols].to_numpy(dtype=float)
    iv = complete[[f"iv_{b}" for b in BANKS]].to_numpy(dtype=float)
    info = {
        "dates": len(raw),
        "dates_missing_a_return_index": len(raw) - len(complete),
        "dates_iv_carried_forward": int((raw["iv_filled"].fillna(len(BANKS)) > 0).sum()),
    }
    return tr[1:] / tr[:-1] - 1, iv[:-1], pd.DatetimeIndex(complete.index[1:]), info


def empirical(sample: np.ndarray) -> tuple[float, float, float]:
    """99% VaR, 97.5% VaR and 97.5% ES from a sample, as in the main repo (ADR 0001)."""
    var = -float(np.quantile(sample, 1 - VAR_LEVEL))
    var_es = -float(np.quantile(sample, 1 - ES_LEVEL))
    return var, var_es, -float(np.mean(sample[sample <= -var_es]))


def normal(sample: np.ndarray) -> tuple[float, float, float]:
    """The same three numbers from a normal curve with the sample's mean and sd."""
    mean, sd = float(np.mean(sample)), float(np.std(sample, ddof=1))
    unit = NormalDist()
    z_var, z_es = unit.inv_cdf(1 - VAR_LEVEL), unit.inv_cdf(1 - ES_LEVEL)
    es = -mean + sd * unit.pdf(z_es) / (1 - ES_LEVEL)
    return -(mean + z_var * sd), -(mean + z_es * sd), es


def rolling(
    book: np.ndarray, window: int, model: Callable[[np.ndarray], tuple[float, float, float]]
) -> np.ndarray:
    """Apply `model` to the `window` returns that end the day before, for each day."""
    out = np.full((len(book), 3), np.nan)
    for t in range(window, len(book)):
        out[t] = model(book[t - window : t])
    return out


def implied_vol_hs(assets: np.ndarray, iv_prev: np.ndarray, window: int) -> np.ndarray:
    """Historical simulation with each past day rescaled by implied volatility.

    For day t, past day s of bank i becomes r_is * iv_i,t-1 / iv_i,s-1: its return,
    moved from the implied vol before it to the implied vol now. The book's scenario
    is the mean over banks, as the book holds equal value in each. A missing implied
    vol anywhere in the window means no forecast that day.
    """
    shocks = assets / iv_prev
    out = np.full((len(assets), 3), np.nan)
    for t in range(window, len(assets)):
        scenarios = shocks[t - window : t] @ iv_prev[t] / assets.shape[1]
        if np.isfinite(scenarios).all():
            out[t] = empirical(scenarios)
    return out


def garch_fhs(book: np.ndarray, window: int) -> np.ndarray | None:
    """The main repo's GARCH filtered model (ADR 0004), or None without `arch`."""
    try:
        from arch import arch_model
    except ImportError:
        return None
    out = np.full((len(book), 3), np.nan)
    params: tuple[float, float, float, float] | None = None
    for t in range(window, len(book)):
        past = book[t - window : t]
        if (t - window) % REFIT_EVERY == 0:
            fit = arch_model(past * 100, mean="constant", vol="garch", p=1, q=1, rescale=False)
            res = fit.fit(disp="off", show_warning=False)
            if res.convergence_flag == 0:
                p = res.params
                params = (
                    float(p["mu"]) / 100,
                    float(p["omega"]) / 1e4,
                    float(p["alpha[1]"]),
                    float(p["beta[1]"]),
                )
        if params is None:
            continue
        mean, omega, alpha, beta = params
        shock = past - mean
        variance = np.empty(len(past))
        variance[0] = float(np.var(shock))
        for i in range(1, len(past)):
            variance[i] = omega + alpha * shock[i - 1] ** 2 + beta * variance[i - 1]
        nxt = omega + alpha * shock[-1] ** 2 + beta * variance[-1]
        out[t] = empirical(mean + math.sqrt(nxt) * shock / np.sqrt(variance))
    return out


def _loglik(n_obs: int, n_exc: int, prob: float) -> float:
    total = 0.0
    if n_obs - n_exc > 0:
        total += (n_obs - n_exc) * math.log1p(-prob)
    if n_exc > 0:
        total += n_exc * math.log(prob)
    return total


def kupiec(n_exc: int, n_obs: int) -> tuple[float, float]:
    """Kupiec's likelihood ratio and its p-value (chi-square, 1 degree of freedom)."""
    p = 1 - VAR_LEVEL
    ratio = -2.0 * (_loglik(n_obs, n_exc, p) - _loglik(n_obs, n_exc, n_exc / n_obs))
    ratio = max(ratio, 0.0)
    return ratio, math.erfc(math.sqrt(ratio / 2.0))


def christoffersen(flags: np.ndarray) -> tuple[float, float]:
    """p-values of Christoffersen's independence and conditional coverage tests."""
    prev, cur = flags[:-1], flags[1:]
    n00 = int(((prev == 0) & (cur == 0)).sum())
    n01 = int(((prev == 0) & (cur == 1)).sum())
    n10 = int(((prev == 1) & (cur == 0)).sum())
    n11 = int(((prev == 1) & (cur == 1)).sum())
    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)
    split = _loglik(n00 + n01, n01, pi01) + _loglik(n10 + n11, n11, pi11)
    pooled = _loglik(n00 + n01 + n10 + n11, n01 + n11, pi)
    lr_ind = max(-2.0 * (pooled - split), 0.0)
    lr_pof, _ = kupiec(int(flags.sum()), int(flags.size))
    return math.erfc(math.sqrt(lr_ind / 2.0)), math.exp(-(lr_ind + lr_pof) / 2.0)


def score(book: np.ndarray, table: np.ndarray) -> dict[str, Any]:
    """Exceptions, the coverage tests, Basel windows and the ES ratio for one model."""
    flags = (book < -table[:, 0]).astype(int)
    n_exc, n_obs = int(flags.sum()), int(flags.size)
    _, p_kupiec = kupiec(n_exc, n_obs)
    p_ind, p_cc = christoffersen(flags)
    counts = np.zeros(1, dtype=int)  # fewer days than one Basel window: no windows
    if flags.size >= BASEL_DAYS:
        counts = np.convolve(flags, np.ones(BASEL_DAYS, dtype=int), mode="valid")
    hit = book < -table[:, 1]
    ratio = float(-book[hit].mean() / table[hit, 2].mean()) if hit.any() else float("nan")
    return {
        "days": n_obs,
        "exceptions": n_exc,
        "expected": round(n_obs * (1 - VAR_LEVEL), 1),
        "kupiec_p": p_kupiec,
        "bunching_p": p_ind,
        "cc_p": p_cc,
        "max_250d": int(counts.max()),
        "red_windows": int((counts >= RED_ZONE).sum()),
        "es_ratio": ratio,
    }


def verdict(name: str, s: dict[str, Any]) -> str:
    """One line with pass or fail words only, safe to take off the terminal."""

    def word(ok: bool, yes: str = "pass", no: str = "fail") -> str:
        return yes if ok else no

    both = s["kupiec_p"] >= 0.05 and s["cc_p"] >= 0.05
    near = abs(s["es_ratio"] - 1) <= ES_RATIO_BAND
    return (
        f"{name}: Kupiec {word(s['kupiec_p'] >= 0.05)}, bunching {word(s['bunching_p'] >= 0.05)}"
        f", both tests {word(both)}, red zone {word(s['red_windows'] == 0, 'never', 'reached')}"
        f", ES ratio near 1 {word(near, 'yes', 'no')}"
    )


def run(path: str, port: float | None = None, port_window: int = 250) -> list[str]:
    """Score every model and return the lines that may leave the terminal."""
    assets, iv_prev, dates, info = prepare(load(path))
    book = assets.mean(axis=1)
    tables = {
        "hs250": rolling(book, 250, empirical),
        "hs500": rolling(book, 500, empirical),
        "normal250": rolling(book, 250, normal),
        "ivhs500": implied_vol_hs(assets, iv_prev, 500),
    }
    ready = np.all([np.isfinite(t).all(axis=1) for t in tables.values()], axis=0)
    fhs = garch_fhs(book, 500)
    if fhs is not None:
        tables["fhs500"] = fhs
    results = {}
    for name, table in tables.items():
        days = ready & np.isfinite(table).all(axis=1)
        results[name] = score(book[days], table[days])

    first = dates[ready][0].date() if ready.any() else None
    print(f"STAYS ON THE TERMINAL. Scored {int(ready.sum())} days, {first} to {dates[-1].date()}")
    print(f"Data: {info}")
    print(pd.DataFrame(results).T.round(4).to_string())

    gaps = max(abs(results[m]["exceptions"] - n) for m, n in YAHOO_EXCEPTIONS.items())
    with_returns = int(len(book) - 500)
    few_filled = info["dates_iv_carried_forward"] <= MAX_FILLED_SHARE * info["dates"]
    lines = [
        "D1 every bank has a total return on every date: "
        + ("pass" if info["dates_missing_a_return_index"] == 0 else "fail"),
        f"D2 implied vol carried forward on at most {MAX_FILLED_SHARE:.0%} of dates: "
        + ("pass" if few_filled else "fail"),
        f"D3 hs250, hs500 and normal250 within {SOURCE_TOLERANCE} exceptions of the Yahoo run: "
        + ("pass" if gaps <= SOURCE_TOLERANCE else "fail"),
        "D4 every model has a forecast on every scored day: "
        + ("pass" if int(ready.sum()) == with_returns else "fail"),
    ]
    lines += [verdict(name, s) for name, s in results.items()]
    ours = -float(np.quantile(book[-port_window:], 1 - VAR_LEVEL)) * 100
    print(f"Next-day historical VaR from the last {port_window} days: {ours:.2f}%")
    if port is None:
        lines.append("P1 PORT VaR close to ours: not run")
    else:
        close = abs(port / ours - 1) <= PORT_TOLERANCE
        lines.append(
            f"P1 PORT VaR within {PORT_TOLERANCE:.0%} of ours: " + ("pass" if close else "fail")
        )

    print("\nSAFE TO SHARE (pass or fail only, no Bloomberg numbers):")
    print("\n".join(lines))
    stamp = dt.datetime.now().isoformat(timespec="seconds")
    with LOG.open("a", encoding="utf-8") as log:
        log.writelines(f"{stamp},{line}\n" for line in lines)
    return lines


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", help="Calc sheet of iv_var.xlsx, as .csv or .xlsx")
    parser.add_argument("--port", type=float, help="PORT's 1-day 99%% historical VaR, in %%")
    parser.add_argument("--port-window", type=int, default=250, help="PORT's lookback days")
    args = parser.parse_args(argv)
    run(args.path, args.port, args.port_window)


if __name__ == "__main__":
    main()
