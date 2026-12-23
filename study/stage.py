"""The steps every run shares. `end` decides what the run may see."""

import hashlib
import pathlib
import time

import classic
import features
import numpy as np
import panel

T0 = time.time()


def say(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


CLASSIC = {  # name: (kind, days to fit on, days of shocks to keep, days between refits)
    "hist250": (20, 250, 0, 0),
    "hist500": (20, 500, 0, 0),
    "ewma": (0, 1000, 1000, 21),
    "garch500": (1, 500, 500, 21),
    "garch1000": (1, 1000, 1000, 21),
    "garch2000": (1, 2000, 1000, 21),
    "gjr1000": (2, 1000, 1000, 21),
    "gjr2000": (2, 2000, 1000, 21),
    "gjrx1000": (4, 1000, 1000, 21),
    "gjrx2000": (4, 2000, 1000, 21),
    "betat1000": (3, 1000, 1000, 21),
    "betat2000": (3, 2000, 1000, 21),
    "caviar1500": (10, 1500, 0, 63),
    "caviar2500": (10, 2500, 0, 63),
}


def prepare(folder, end):
    panel.download(folder)
    s, kind, vix = panel.load(folder, end)
    for f in sorted(pathlib.Path(folder).iterdir()):
        print("sha256", hashlib.sha256(f.read_bytes()).hexdigest()[:16], f.name, f.stat().st_size)
    say(len(s), "series, last days", {str(x.index[-1].date()) for x in s.values()})
    return s, kind, vix


def run_classic(s, kind, vix, names, first):
    """Every classic model from `first` on, in the same row order as the features."""
    R, D = panel.stack(s)
    v = vix**2 / 252
    X = np.full_like(R, np.nan)
    for j, (k, x) in enumerate(s.items()):
        # A forecast made on day t uses the VIX close of day t for stocks. The other markets
        # are priced earlier in the day, so they get the last close before day t.
        day = x.index.to_numpy()
        X[len(R) - len(x) :, j] = panel.before(
            v, day + np.timedelta64(1, "D") if kind[k] == "stocks" else day
        )
    X = np.nan_to_num(X, nan=1.0)  # only before 1990, which no model with the VIX reads
    out = {}
    for n in names:
        kd, w, z, e = CLASSIC[n]
        st = np.array(
            [
                int(np.searchsorted(x.index.to_numpy(), np.datetime64(first))) + len(R) - len(x)
                for x in s.values()
            ]
        )
        if n.startswith("gjrx"):
            st = np.maximum(
                st,
                [
                    int(np.searchsorted(x.index.to_numpy(), np.datetime64("1990-02-01")))
                    + w
                    + len(R)
                    - len(x)
                    for x in s.values()
                ],
            )
        o = classic.run_all(R, X, st, kd, w, z, e)
        out[n] = np.concatenate([o[len(R) - len(x) :, j] for j, x in enumerate(s.values())])
        say(n, "done, filled", int(np.isfinite(out[n][:, 0]).sum()))
    return out


def gjr_feature(s, kind, vix):
    """Tomorrow's variance from the GJR model, for every series and day, as a feature."""
    g = run_classic(s, kind, vix, ["gjr1000"], "1960-01-01")["gjr1000"][:, 3] ** 2
    cut = np.cumsum([0] + [len(x) for x in s.values()])
    out = {}
    for i, (k, x) in enumerate(s.items()):
        b = np.maximum(features.ewma(x.to_numpy(float) ** 2, 0.94), 1e-6)
        y = g[cut[i] : cut[i + 1]]
        out[k] = np.where(np.isfinite(y), y, b)
    return out, g


def scale(s):
    """The size of a normal day: the spread of the 250 days before, so it is known in advance."""
    return np.concatenate(
        [x.rolling(250, min_periods=60).std().shift(1).to_numpy() for x in s.values()]
    )
