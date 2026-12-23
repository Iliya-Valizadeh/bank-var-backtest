"""Joint scenarios for whole books, and a test of the VaR they give.

A scenario is one past day replayed for every series at once, so things that fell together still
fall together. "plain" replays the returns as they were. The other methods divide each past day by
the volatility forecast of that day and multiply by today's forecast (Hull and White 1998,
Barone-Adesi and others 1999).
"""

import numpy as np
import pandas as pd


def books(t, before, n=100, size=10, seed=2026):
    """Random long and short books. Each position has the same risk, measured before `before`."""
    rng = np.random.default_rng(seed)
    past = t[t.date < before].groupby("sid").ret
    sd = past.std()[past.count() >= 1500]  # about six years of history
    ids = sd.index.to_numpy()
    W = np.zeros((len(ids), n))
    for b in range(n):
        i = rng.choice(len(ids), size, replace=False)
        W[i, b] = rng.choice([-1.0, 1.0], size) / sd.iloc[i].to_numpy()
    return ids, W


def wide(t, col, ids):
    return t.pivot(index="date", columns="sid", values=col)[ids]


def run(t, W, ids, vols, first, days=500):
    """VaR and ES in percent for every book and day, from scenarios built on the `days` before."""
    R = wide(t, "ret", ids)
    names = list(vols)
    S = {n: wide(t.assign(v=vols[n]), "v", ids).ffill() for n in names}
    # On holidays only some markets move. Their returns are added to the next full day.
    main = R.index[R.notna().sum(axis=1) >= len(ids) / 2]
    ready = R.ffill().notna().all(axis=1)
    for n in names:
        ready &= S[n].notna().all(axis=1)
    main = main[main >= R.index[ready.to_numpy()][0]]
    R = R[(R.index >= main[0]) & (R.index <= main[-1])]
    R = R.groupby(main[np.searchsorted(main, R.index)]).sum()
    r = R.to_numpy()
    pnl = r @ W
    out = []
    start = max(int(np.searchsorted(R.index, pd.Timestamp(first))), days)
    for n in ["plain", *names]:
        s = np.ones_like(r) if n == "plain" else S[n].loc[R.index].to_numpy()
        z = r / s
        q = np.empty((len(r) - start, W.shape[1], 3))
        for k, i in enumerate(range(start, len(r))):
            x = np.sort((z[i - days : i] * s[i]) @ W, axis=0)
            q[k, :, 0] = np.quantile(x, 0.01, axis=0)
            q2 = np.quantile(x, 0.025, axis=0)
            q[k, :, 1] = q2
            m = x <= q2
            q[k, :, 2] = (x * m).sum(0) / m.sum(0)
        out.append((n, q))
    sc = pd.DataFrame(pnl).rolling(250).std().shift(1).to_numpy()[start:]
    d = R.index[start:]
    L = pd.DataFrame(
        dict(
            date=np.repeat(d.to_numpy(), W.shape[1]),
            sid=np.tile(np.arange(W.shape[1]), len(d)),
            ret=pnl[start:].ravel(),
            scale=sc.ravel(),
        )
    )
    for n, q in out:
        L[[n + "_q1", n + "_q2", n + "_es"]] = q.reshape(-1, 3)
    return L.sort_values(["sid", "date"], ignore_index=True)
