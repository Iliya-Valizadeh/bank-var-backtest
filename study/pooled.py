"""One model for every series. Each is refitted once a year on all earlier years.

The models predict log(expected squared return / running variance) with the gamma loss
y*exp(-f) + f,
which is the QLIKE loss for variance forecasts.
"""

import numpy as np
import pandas as pd
from classic import njit, prange, tail

SKIP = {"date", "sid", "group", "ret", "base", "scale"}


def columns(t, vix=True):
    return [c for c in t if c not in SKIP and (vix or not c.startswith("vix"))]


def target(t, cap):
    y = np.maximum(t.ret.to_numpy(float) ** 2 / t.base.to_numpy(float), 1e-6)
    return np.minimum(y, cap) if cap else y


class Line:
    """A line in the log of the variance, fitted by Newton steps with a small ridge penalty."""

    def __init__(self, ridge=1e-3):
        self.ridge = ridge

    def _x(self, X):
        miss = np.isnan(X[:, -1:]) if self.miss else np.empty((len(X), 0))
        Z = np.where(np.isnan(X), 0, (X - self.m) / self.s)
        return np.column_stack([np.ones(len(X)), np.clip(Z, -8, 8), miss])

    def fit(self, X, y):
        self.miss = bool(np.isnan(X).any())
        self.m = np.nanmean(X, 0)
        self.s = np.nanstd(X, 0) + 1e-6
        Z = self._x(X)
        n = len(y)
        H = Z.T @ Z / n
        H[np.diag_indices_from(H)] += self.ridge
        self.b = np.zeros(Z.shape[1])
        self.b[0] = np.log(y.mean())
        for _ in range(60):
            g = (
                Z.T @ (np.minimum(y * np.exp(-Z @ self.b), 50) - 1) / n
                - self.ridge * np.r_[0, self.b[1:]]
            )
            step = np.linalg.solve(H, g)
            self.b += 0.5 * step
            if np.abs(step).max() < 1e-4:
                break
        return self

    def predict(self, X):
        return self._x(X) @ self.b


class Trees:
    """LightGBM with the gamma loss."""

    def __init__(self, leaves=31, trees=300, rate=0.03, leaf=2000, seeds=1, jobs=4):
        self.p = dict(
            objective="gamma",
            num_leaves=leaves,
            learning_rate=rate,
            min_data_in_leaf=leaf,
            feature_fraction=0.5,
            bagging_fraction=0.6,
            bagging_freq=1,
            lambda_l2=10.0,
            max_bin=127,
            num_threads=jobs,
            verbose=-1,
        )
        self.n = trees
        self.seeds = seeds

    def fit(self, X, y):
        import lightgbm as lgb

        d = lgb.Dataset(X, y, free_raw_data=False, params={"max_bin": 127, "verbose": -1})
        self.m = [lgb.train(self.p | {"seed": 11 + i}, d, self.n) for i in range(self.seeds)]
        return self

    def predict(self, X):
        return np.mean([m.predict(X, raw_score=True) for m in self.m], 0)


class Net:
    """The average of a few small Keras networks, each started from different random numbers."""

    def __init__(self, layers=(64, 32), epochs=6, seeds=5, rate=1e-3, batch=4096):
        self.a = (layers, epochs, seeds, rate, batch)

    def _x(self, X):
        return np.nan_to_num(np.clip((X - self.m) / self.s, -6, 6), nan=0.0).astype("float32")

    def fit(self, X, y):
        import keras

        keras.utils.clear_session()
        layers, epochs, seeds, rate, batch = self.a
        self.m = np.nanmean(X, 0)
        self.s = np.nanstd(X, 0) + 1e-6
        Z = self._x(X)
        y = y.astype("float32")[:, None]
        self.n = []

        def loss(t, f):
            f = keras.ops.clip(f, -10, 10)
            return keras.ops.mean(t * keras.ops.exp(-f) + f)

        for i in range(seeds):
            keras.utils.set_random_seed(100 + i)
            inp = keras.Input((Z.shape[1],))
            h = inp
            for w in layers:
                h = keras.layers.Dense(
                    w, activation="swish", kernel_regularizer=keras.regularizers.L2(1e-5)
                )(h)
                h = keras.layers.Dropout(0.1)(h)
            net = keras.Model(inp, keras.layers.Dense(1, kernel_initializer="zeros")(h))
            steps = epochs * (len(Z) // batch + 1)
            net.compile(
                keras.optimizers.Adam(
                    keras.optimizers.schedules.CosineDecay(rate, steps), clipnorm=1.0
                ),
                loss,
            )
            net.fit(Z, y, batch_size=batch, epochs=epochs, verbose=0, shuffle=True)
            self.n.append(net)
        return self

    def predict(self, X):
        Z = self._x(X)
        return np.mean([n.predict(Z, batch_size=65536, verbose=0)[:, 0] for n in self.n], 0)


def walk(t, make, years, first="1970-01-01", cap=30.0, vix=True, keep=None):
    """Fit on every earlier year, then forecast the standard deviation for each day of the next."""
    c = columns(t, vix)
    X = t[c].to_numpy("float32")
    y = target(t, cap)
    yr = t.date.dt.year.to_numpy()
    ok = (t.date >= first).to_numpy() & ~np.isnan(X[:, c.index("rv1000")])
    out = np.full(len(t), np.nan)
    for a in years:
        now = yr == a
        if not now.any():
            continue
        past = ok & (yr < a)
        if keep:
            past &= yr >= a - keep
        out[now] = make().fit(X[past], y[past]).predict(X[now])
    return np.sqrt(t.base.to_numpy(float) * np.exp(np.clip(out, -4, 4)))


@njit(parallel=True, cache=True)
def _own(z, start, stop, days, least):
    """For each series, the tail of its last `days` shocks before each row."""
    out = np.full((len(z), 3), np.nan)
    for k in prange(len(start)):
        have = np.empty(stop[k] - start[k])
        n = 0
        for i in range(start[k], stop[k]):
            if n >= least:
                out[i, 0], out[i, 1], out[i, 2] = tail(have[max(0, n - days) : n])
            if not np.isnan(z[i]):
                have[n] = z[i]
                n += 1
    return out


@njit(parallel=True, cache=True)
def _group(M, days, least, every):
    """The tail of all shocks in one group over the last `days` dates."""
    n = len(M)
    G = np.full((n, 3), np.nan)
    for b in prange((n + every - 1) // every):
        d = b * every
        p = M[max(0, d - days) : d].ravel()
        p = p[~np.isnan(p)]
        if len(p) >= least:
            a = tail(p)
            for i in range(d, min(d + every, n)):
                G[i, 0], G[i, 1], G[i, 2] = a
    return G


def tails(t, sd, days=1000, share=0.5, least=250):
    """Turn a standard deviation into VaR and ES with past shocks the model did not foresee.

    Each series' own tail is averaged with the tail of its whole group. `share` is the
    weight on the group.
    Rows of one series must sit together in date order.
    """
    z = t.ret.to_numpy(float) / sd
    sid = t.sid.to_numpy()
    cut = np.r_[0, np.flatnonzero(np.diff(sid)) + 1, len(sid)]
    out = np.zeros((len(t), 3))
    if share < 1:
        out += (1 - share) * _own(z, cut[:-1], cut[1:], days, least)
    if share > 0:
        cls = t.group.to_numpy()
        g = np.full((len(t), 3), np.nan)
        for c in np.unique(cls):
            i = np.flatnonzero(cls == c)
            piv = pd.DataFrame({"d": t.date.to_numpy()[i], "s": sid[i], "z": z[i]}).pivot(
                index="d", columns="s", values="z"
            )
            g[i] = _group(piv.to_numpy(), days, 2 * least, 5)[
                piv.index.get_indexer(t.date.to_numpy()[i])
            ]
        out += share * g
    return out * sd[:, None]


def blend(parts):
    return -np.exp(np.mean([np.log(np.maximum(-p, 1e-6)) for p in parts], 0))


def track(t, q, a, speed, groups=None):
    """Past-only correction, one per group. Too many breaches today move the lines out tomorrow.

    The log multiplier moves by speed * (share of breaches - a) after each day.
    """
    out = q.copy()
    g = np.zeros(len(t), int) if groups is None else groups
    r = t.ret.to_numpy(float)
    th_all = np.zeros(len(t))
    for k in np.unique(g):
        i = np.flatnonzero(g == k)
        i = i[np.argsort(t.date.to_numpy()[i], kind="stable")]
        day = t.date.to_numpy()[i]
        cut = np.r_[0, np.flatnonzero(day[1:] != day[:-1]) + 1, len(i)]
        th = 0.0
        for s, e in zip(cut[:-1], cut[1:], strict=True):
            j = i[s:e]
            out[j] = q[j] * np.exp(th)
            th_all[j] = th
            ok = ~np.isnan(q[j])
            if ok.any():
                th = float(np.clip(th + speed * ((r[j] < out[j])[ok].mean() - a), -0.5, 0.5))
    return out, th_all
