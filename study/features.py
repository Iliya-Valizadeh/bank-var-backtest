"""What the pooled models see. Every number for day t comes from days before t.

The target is the squared return divided by a simple running variance, so a stock group, a currency
and a bond look alike and one model can learn from all of them.
"""

import numpy as np
import pandas as pd
import panel

LAGS = (1, 2, 3, 5)
CLASSES = ("stocks", "currencies", "bonds", "oil")


def group(name, cls):
    """Markets priced at the same time. Brent trades in London, the other oil in New York."""
    return 4 if name == "DCOILBRENTEU" else CLASSES.index(cls)


def ewma(x2, lam, first=60):
    """Running variance known before each day. It starts from the average of the first 60 days."""
    out = np.full(len(x2), np.nan)
    if len(x2) <= first:
        return out
    v = x2[:first].mean()
    for i in range(first, len(x2)):
        out[i] = v
        v = lam * v + (1 - lam) * x2[i]
    return out


def own(r):
    """Features from one series' own past."""
    x = r.to_numpy(float)
    x2 = x * x
    base = np.maximum(ewma(x2, 0.94), 1e-6)
    s = pd.Series(x2)
    f = {}
    for lam in (0.8, 0.9, 0.98, 0.995):
        f[f"ew{lam}"] = np.log(np.maximum(ewma(x2, lam), 1e-6) / base)
    for n in (5, 22, 66, 250, 1000):
        f[f"rv{n}"] = np.log(
            np.maximum(s.rolling(n, min_periods=max(5, n // 2)).mean().shift(1).to_numpy(), 1e-6)
            / base
        )
    down = pd.Series(np.where(x < 0, x2, 0.0))
    for n in (5, 22, 250):
        f[f"down{n}"] = (down.rolling(n).sum() / (s.rolling(n).sum() + 1e-9)).shift(1).to_numpy()
    sd = np.sqrt(base)
    z = pd.Series(x)
    for k in LAGS:
        f[f"r{k}"] = np.clip(z.shift(k).to_numpy() / sd, -12, 12)
    f["r5sum"] = np.clip(z.rolling(5).sum().shift(1).to_numpy() / sd, -20, 20)
    f["r22sum"] = np.clip(z.rolling(22).sum().shift(1).to_numpy() / sd, -30, 30)
    f["abs1"] = np.abs(f["r1"])
    f["max22"] = np.clip(pd.Series(np.abs(x)).rolling(22).max().shift(1).to_numpy() / sd, 0, 15)
    u = pd.Series(np.clip(x / sd, -15, 15))
    f["q1000"] = u.rolling(1000, min_periods=250).quantile(0.01).shift(1).to_numpy()
    f["kurt250"] = np.log1p((u**4).rolling(250).mean().shift(1).to_numpy())
    f["gap"] = r.index.to_series().diff().dt.days.clip(upper=7).to_numpy(float)
    f["weekday"] = r.index.day_of_week.to_numpy(float)
    return pd.DataFrame(f, index=r.index), base


def market(series, kind):
    """Features shared by all series, one row per stock market day, using that day's close."""
    d = pd.DataFrame({k: v for k, v in series.items() if kind[k] == "stocks"}).dropna(how="all")
    m = d.mean(axis=1)
    v = d**2
    f = {}
    b = (m**2).ewm(alpha=0.06).mean().clip(lower=1e-6)
    for n in (5, 22):
        f[f"m_rv{n}"] = np.log(
            (m**2).rolling(n).mean().clip(lower=1e-6) / (m**2).rolling(250).mean()
        )
    for n in (22, 250):
        f[f"m_corr{n}"] = (m**2).rolling(n).sum() / v.mean(axis=1).rolling(n).sum()
    f["m_r1"] = (m / np.sqrt(b)).clip(-12, 12)
    f["m_down22"] = (m.where(m < 0, 0) ** 2).rolling(22).sum() / (m**2).rolling(22).sum()
    f["m_disp"] = np.log(
        (d.std(axis=1).rolling(5).mean() / d.std(axis=1).rolling(250).mean()).clip(lower=1e-3)
    )
    f["m_level"] = 0.5 * np.log(b)
    return pd.DataFrame(f).dropna()


def fear(vix, m2):
    """Features from the VIX. `m2` is the running variance of the average stock return."""
    f = {
        "vix": np.log(vix),
        "vix250": np.log(vix / vix.rolling(250, min_periods=60).mean()),
        "vix1": np.log(vix).diff(),
        "vix5": np.log(vix).diff(5),
    }
    j = m2.reindex(vix.index).ffill()
    f["vix_vs_real"] = np.log(vix**2 / 252 / j)
    return pd.DataFrame(f).dropna()


def build(series, kind, vix, gjr=None):
    """One long table: date, series, class, return, running variance and every feature.

    Currency, bond and oil prices are set before the stock close. Their return starts at their own
    last trading day, so stock and VIX numbers must come from before that day. This also holds
    around holidays, when only some markets are open.
    """
    m = market(series, kind)
    rows = []
    stocks = pd.DataFrame({k: v for k, v in series.items() if kind[k] == "stocks"}).mean(axis=1)
    e = fear(vix, (stocks**2).ewm(alpha=0.06).mean())
    for i, (k, r) in enumerate(series.items()):
        f, base = own(r)
        day = r.index.to_numpy()
        known = day if kind[k] == "stocks" else np.r_[day[:1], day[:-1]]
        for c in m:
            f[c] = panel.before(m[c], known)
        for c in e:
            f[c] = panel.before(e[c], known)
        if gjr is not None:
            f["gjr"] = np.log(np.maximum(gjr[k], 1e-6) / base)
        for c in CLASSES[1:]:
            f["is_" + c] = float(kind[k] == c)
        f = f.astype("float32")
        f.insert(0, "base", base)
        f.insert(0, "ret", r.to_numpy())
        f.insert(0, "group", group(k, kind[k]))
        f.insert(0, "sid", i)
        f.insert(0, "date", day)
        rows.append(f)
    return pd.concat(rows, ignore_index=True)
