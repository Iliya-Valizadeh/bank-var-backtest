"""Scores for VaR and ES forecasts on many series. q is the return quantile (a negative number)."""

import math

import numpy as np
import pandas as pd
from scipy import stats

A1, A2 = 0.01, 0.025


def tick(r, q, a=A1):
    return (a - (r < q)) * (r - q)


def fz0(r, q, e, a=A2):
    """Joint loss for VaR and ES (Patton, Ziegel and Chen 2019). q and e are negative."""
    q = np.minimum(q, -1e-6)
    e = np.minimum(e, q * 1.0001)
    return (r < q) * (r - q) / (a * e) + q / e + np.log(-e) - 1


def nw_t(d, lag):
    """Mean of a daily series and its t statistic with a Newey-West variance."""
    d = np.asarray(d, float)
    n = len(d)
    u = d - d.mean()
    v = u @ u / n
    for k in range(1, lag + 1):
        v += 2 * (1 - k / (lag + 1)) * (u[k:] @ u[:-k]) / n
    return d.mean(), d.mean() / math.sqrt(max(v, 1e-30) / n)


def block_ci(d, base, block=60, reps=4000, seed=7):
    """95% interval for the percent change in mean loss, redrawing blocks of days."""
    rng = np.random.default_rng(seed)
    n = len(d)
    out = np.empty(reps)
    for b in range(reps):
        new = rng.random(n) < 1 / block
        new[0] = True
        start = rng.integers(0, n, n)
        g = np.maximum.accumulate(np.where(new, np.arange(n), 0))
        i = (start[g] + np.arange(n) - g) % n
        out[b] = d[i].sum() / base[i].sum()
    return np.quantile(out, [0.025, 0.975]) * 100


def kupiec(hits, n, a=A1):
    p = hits / n

    def ll(x):
        return (n - hits) * math.log(1 - x) + (hits * math.log(x) if hits else 0)

    return stats.chi2.sf(-2 * (ll(a) - (ll(p) if 0 < p < 1 else 0)), 1)


def christoffersen(h):
    """Do breaches come in pairs of days? Independence part only."""
    h = np.asarray(h, int)
    a, b = h[:-1], h[1:]
    n = [[np.sum((a == i) & (b == j)) for j in (0, 1)] for i in (0, 1)]
    if n[1][1] + n[1][0] == 0 or n[0][1] + n[1][1] == 0:
        return 1.0

    def f(x, y):
        return (x * math.log(x / (x + y)) if x else 0) + (y * math.log(y / (x + y)) if y else 0)

    return stats.chi2.sf(
        max(-2 * (f(n[0][0] + n[1][0], n[0][1] + n[1][1]) - f(*n[0]) - f(*n[1])), 0), 1
    )


def dq(h, q, a=A1, lags=4):
    """Dynamic quantile test (Engle and Manganelli 2004).

    Can breaches be predicted from the last four days or from the VaR level itself?
    """
    h = np.asarray(h, float) - a
    n = len(h)
    X = np.column_stack(
        [np.ones(n - lags), q[lags:]] + [h[lags - k : n - k] for k in range(1, lags + 1)]
    )
    y = h[lags:]
    b = X.T @ y
    return stats.chi2.sf(b @ np.linalg.pinv(X.T @ X) @ b / (a * (1 - a)), X.shape[1])


def daily(table, loss):
    """One number per day: the day's total, divided by the usual number of series.

    A holiday when only one market is open then counts as one series, not as a full day.
    """
    d = pd.Series(np.asarray(loss)).groupby(table.date.to_numpy()).sum()
    return d * len(d) / len(table)


def summary(t, models, base, lag=22):
    """One row per model. `t` needs date, sid, ret, scale and each model's _q1, _q2 and _es."""
    out = []
    L = {m: daily(t, tick(t.ret, t[m + "_q1"]) / t.scale) for m in models}
    F = {m: daily(t, fz0(t.ret, t[m + "_q2"], t[m + "_es"])) for m in models}
    for m in models:
        g = [
            (
                kupiec((x.ret < x[m + "_q1"]).sum(), len(x)),
                christoffersen(x.ret < x[m + "_q1"]),
                dq(x.ret < x[m + "_q1"], (x[m + "_q1"] / x.scale).to_numpy()),
            )
            for _, x in t.groupby("sid")
        ]
        g = np.array(g)
        d = L[m] - L[base]
        k, tt = nw_t(d, lag) if m != base else (0, 0)
        fk, ft = nw_t(F[m] - F[base], lag) if m != base else (0, 0)
        out.append(
            dict(
                model=m,
                breach=100 * (t.ret < t[m + "_q1"]).mean(),
                tick=L[m].mean(),
                vs_base=100 * (L[m].mean() / L[base].mean() - 1),
                t=tt,
                fz=F[m].mean(),
                fz_diff=fk,
                fz_t=ft,
                kupiec=100 * (g[:, 0] > 0.05).mean(),
                christ=100 * (g[:, 1] > 0.05).mean(),
                dq=100 * (g[:, 2] > 0.05).mean(),
                breach25=100 * (t.ret < t[m + "_q2"]).mean(),
            )
        )
    return pd.DataFrame(out).set_index("model").sort_values("tick")
