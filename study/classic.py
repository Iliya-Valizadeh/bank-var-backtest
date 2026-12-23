"""Eight classic one-day VaR models, compiled so that dozens of series run in minutes.

Returns are in percent. Every forecast for day t uses days before t only. Quantiles are returned as
negative numbers on the return scale. ES is the mean return beyond the 2.5% quantile.
"""

import math

import numpy as np

try:
    from numba import njit, prange
except ImportError:  # small tests can run without numba
    prange = range

    def njit(*a, **k):
        return a[0] if a and callable(a[0]) else (lambda f: f)


A1, A2 = 0.01, 0.025
EWMA, GARCH, GJR, BETAT, GJRX = 0, 1, 2, 3, 4


@njit(cache=True)
def quantile(sorted_x, a):
    """Linear interpolation, the same rule numpy uses."""
    p = a * (len(sorted_x) - 1)
    i = int(p)
    w = p - i
    return sorted_x[i] if w == 0 else sorted_x[i] * (1 - w) + sorted_x[i + 1] * w


@njit(cache=True)
def tail(z):
    """1% quantile, 2.5% quantile and the mean at or below the 2.5% quantile."""
    s = np.sort(z)
    q1 = quantile(s, A1)
    q2 = quantile(s, A2)
    n = 0
    m = 0.0
    while n < len(s) and s[n] <= q2:
        m += s[n]
        n += 1
    return q1, q2, (m / n if n else q2)


@njit(cache=True)
def unpack(p, kind, v):
    """Free numbers to model numbers. Persistence stays below one and nothing goes negative."""
    if kind == EWMA:
        return 0.0, 0.06, 0.0, 0.94, 8.0
    per = 0.9995 / (1 + math.exp(-p[0]))
    share = 1 / (1 + math.exp(-p[1]))
    om = v * (1 - per) * math.exp(max(-3.0, min(3.0, p[2])))
    if kind == GJR or kind == GJRX:
        g = 1 / (1 + math.exp(-p[3]))
        al = per * share * (1 - g)
        ga = 2 * per * share * g
        if kind == GJRX:
            return (
                v * (1 - per) * math.exp(max(-8.0, min(3.0, p[2]))),
                al,
                ga,
                per * (1 - share),
                (1 - per) * math.exp(max(-8.0, min(3.0, p[4]))),
            )
        return om, al, ga, per * (1 - share), 8.0
    nu = 2.1 + math.exp(max(-3.0, min(4.0, p[3]))) if kind == BETAT else 8.0
    return om, per * share, 0.0, per * (1 - share), nu


@njit(cache=True)
def step(h, e, x, om, al, ga, be, nu, kind):
    """One day ahead. For GJRX the last number is the weight on the outside volatility x."""
    if kind == GJRX:
        return om + be * h + (al + (ga if e < 0 else 0.0)) * e * e + nu * x
    if kind == BETAT:
        return om + be * h + al * (nu + 1) * e * e / (nu - 2 + e * e / h)
    return om + be * h + (al + (ga if e < 0 else 0.0)) * e * e


@njit(cache=True)
def nll(p, e, x, kind, v):
    om, al, ga, be, nu = unpack(p, kind, v)
    h = v
    s = 0.0
    c = (
        0.0
        if kind != BETAT
        else math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2) - 0.5 * math.log(math.pi * (nu - 2))
    )
    for i in range(len(e)):
        s += (
            (0.5 * (math.log(h) + e[i] * e[i] / h))
            if kind != BETAT
            else (
                -c + 0.5 * math.log(h) + 0.5 * (nu + 1) * math.log(1 + e[i] * e[i] / (h * (nu - 2)))
            )
        )
        h = step(h, e[i], x[i], om, al, ga, be, nu, kind)
        if not h > 1e-8:
            h = 1e-8
    s += 1e-3 * (
        p[0] ** 2 / 100
        + p[1] ** 2 / 100
        + p[2] ** 2
        + p[3] ** 2 / 10
        + (p[4] ** 2 if len(p) > 4 else 0.0)
    )
    return s if math.isfinite(s) else 1e12


@njit(cache=True)
def tick(q, r, a):
    return (a - (1.0 if r < q else 0.0)) * (r - q)


@njit(cache=True)
def caviar_path(p, r, q0, a, out):
    """Asymmetric slope CAViaR. Gains and losses move the quantile by different amounts."""
    be = 0.9999 / (1 + math.exp(-p[1]))
    q = q0
    s = 0.0
    for i in range(len(r)):
        out[i] = q
        s += tick(q, r[i], a)
        q = (
            -math.exp(max(-12.0, min(4.0, p[0])))
            + be * q
            - math.exp(max(-12.0, min(3.0, p[2]))) * max(r[i], 0.0)
            - math.exp(max(-12.0, min(3.0, p[3]))) * max(-r[i], 0.0)
        )
        if q < -200:
            q = -200.0
    out[len(r)] = q
    return s


@njit(cache=True)
def objective(p, e, x, kind, v, a, buf):
    return nll(p, e, x, kind, v) if kind < 10 else caviar_path(p, e, v, a, buf)


@njit(cache=True)
def nelder_mead(x0, e, ex, kind, v, a, buf, iters, size):
    n = len(x0)
    S = np.empty((n + 1, n))
    F = np.empty(n + 1)
    S[0] = x0
    for i in range(n):
        S[i + 1] = x0
        S[i + 1, i] += size
    for i in range(n + 1):
        F[i] = objective(S[i], e, ex, kind, v, a, buf)
    for _ in range(iters):
        o = np.argsort(F)
        S = S[o]
        F = F[o]
        if abs(F[n] - F[0]) < 1e-7 * (abs(F[0]) + 1e-7):
            break
        c = np.zeros(n)
        for i in range(n):
            c += S[i] / n
        xr = c + (c - S[n])
        fr = objective(xr, e, ex, kind, v, a, buf)
        if fr < F[0]:
            xe = c + 2 * (c - S[n])
            fe = objective(xe, e, ex, kind, v, a, buf)
            if fe < fr:
                S[n] = xe
                F[n] = fe
            else:
                S[n] = xr
                F[n] = fr
        elif fr < F[n - 1]:
            S[n] = xr
            F[n] = fr
        else:
            xc = c + 0.5 * ((xr if fr < F[n] else S[n]) - c)
            fc = objective(xc, e, ex, kind, v, a, buf)
            if fc < min(fr, F[n]):
                S[n] = xc
                F[n] = fc
            else:
                for i in range(1, n + 1):
                    S[i] = S[0] + 0.5 * (S[i] - S[0])
                    F[i] = objective(S[i], e, ex, kind, v, a, buf)
    b = np.argmin(F)
    return S[b].copy(), F[b]


@njit(cache=True)
def filter_one(r, X, start, kind, window, zwin, every):
    """Refit every `every` days, then rescale the last `zwin` shocks to tomorrow's volatility."""
    T = len(r)
    out = np.full((T, 4), np.nan)
    first = (
        np.array([4.0, -2.5, 0.0, 1.8])
        if kind < GJR or kind == BETAT
        else np.array([4.0, -2.5, 0.0, 0.0])
        if kind == GJR
        else np.array([3.0, -2.5, -1.5, 1.0, -1.0])
    )
    p = first.copy()
    have = False
    buf = np.empty(1)
    for t in range(max(start, window), T):
        w = r[t - window : t]
        ex = X[t - window : t]
        m = w.mean()
        e = w - m
        v = e.var()
        if not v > 1e-10:
            continue
        if kind != EWMA and (not have or (t - start) % every == 0):
            x, f = nelder_mead(first, e, ex, kind, v, 0.0, buf, 400, 0.6)
            if have:
                x2, f2 = nelder_mead(p, e, ex, kind, v, 0.0, buf, 300, 0.25)
                if f2 < f:
                    x = x2
            p = x
            have = True
        om, al, ga, be, nu = unpack(p, kind, v)
        h = v
        z = np.empty(window)
        for i in range(window):
            z[i] = e[i] / math.sqrt(h)
            h = step(h, e[i], ex[i], om, al, ga, be, nu, kind)
            if not h > 1e-8:
                h = 1e-8
        q1, q2, es = tail(z[window - zwin :])
        s = math.sqrt(h)
        out[t, 0] = m + s * q1
        out[t, 1] = m + s * q2
        out[t, 2] = m + s * es
        out[t, 3] = s
    return out


@njit(cache=True)
def caviar_one(r, start, window, every):
    T = len(r)
    out = np.full((T, 4), np.nan)
    buf = np.empty(window + 1)
    P = np.zeros((2, 4))
    have = False
    ratio = 1.25
    for t in range(max(start, window), T):
        w = r[t - window : t]
        if not w.var() > 1e-10:
            continue
        refit = not have or (t - start) % every == 0
        for k in range(2):
            a = A1 if k == 0 else A2
            q0 = quantile(np.sort(w[:250]), a)
            if refit:
                best = 1e18
                bx = P[k].copy()
                for b1 in (1.5, 2.5, 4.0):
                    for g in (-2.5, -1.0):
                        x, f = nelder_mead(
                            np.array([-3.0, b1, g - 1.0, g]), w, w, 10, q0, a, buf, 250, 0.5
                        )
                        if f < best:
                            best = f
                            bx = x
                if have:
                    x, f = nelder_mead(P[k], w, w, 10, q0, a, buf, 300, 0.3)
                    if f < best:
                        bx = x
                x, f = nelder_mead(bx, w, w, 10, q0, a, buf, 500, 0.15)
                P[k] = x
            caviar_path(P[k], w, q0, a, buf)
            out[t, k] = buf[window]
        if refit:  # how far losses beyond the 2.5% line go, on past days only
            n = 0
            m = 0.0
            for i in range(window):
                if w[i] <= buf[i]:
                    m += w[i] / buf[i]
                    n += 1
            ratio = m / n if n else 1.25
        have = True
        if out[t, 0] > out[t, 1]:
            out[t, 0] = out[t, 1]
        out[t, 2] = out[t, 1] * max(ratio, 1.0)
    return out


@njit(cache=True)
def hist_one(r, start, window):
    T = len(r)
    out = np.full((T, 4), np.nan)
    for t in range(max(start, window), T):
        q1, q2, es = tail(r[t - window : t])
        out[t, 0] = q1
        out[t, 1] = q2
        out[t, 2] = es
        out[t, 3] = r[t - window : t].std()
    return out


@njit(parallel=True, cache=True)
def run_all(R, X, starts, model, window, zwin, every):
    """Run one model on every column of R.

    model: 0 EWMA, 1 GARCH, 2 GJR, 3 beta-t, 4 GJR with an outside variance (X), 10 CAViaR,
    20 historical simulation. `starts` is the first row to forecast in each column.
    """
    T, N = R.shape
    out = np.full((T, N, 4), np.nan)
    for j in prange(N):
        f = 0
        while f < T and np.isnan(R[f, j]):
            f += 1
        if T - f < window + 5:
            continue
        x = R[f:, j].copy()
        s = max(starts[j] - f, 0)
        o = (
            hist_one(x, s, window)
            if model == 20
            else caviar_one(x, s, window, every)
            if model == 10
            else filter_one(x, X[f:, j].copy(), s, model, window, zwin, every)
        )
        out[f:, j, :] = o
    return out
