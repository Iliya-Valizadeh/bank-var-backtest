"""The return panel: 49 US industry portfolios, 9 currencies, 3 Treasury bonds and 3 oil products.

All sources are free and public. Returns are in percent. A series keeps its own trading days.
"""

import pathlib
import re
import subprocess
import zipfile

import numpy as np
import pandas as pd

FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_daily_CSV.zip"
VIX = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
BONDS = {"DGS2": 2, "DGS5": 5, "DGS10": 10}
# True means the quote is foreign currency per US dollar, so it is flipped.
FX = {
    "DEXCAUS": True,
    "DEXJPUS": True,
    "DEXUSUK": False,
    "DEXSZUS": True,
    "DEXUSAL": False,
    "DEXSDUS": True,
    "DEXNOUS": True,
    "DEXUSNZ": False,
    "DEXUSEU": False,
}
OIL = ["DCOILBRENTEU", "DHOILNYH", "DGASNYH"]
FX_START = "1985-01-01"  # the Australian and New Zealand dollars floated in 1983 and 1985


def download(folder):
    """Fetch every raw file with curl (FRED does not answer Python's own client)."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    jobs = {"ff49.zip": FRENCH, "vix.csv": VIX} | {
        f"fred_{s}.csv": FRED + s for s in [*BONDS, *FX, *OIL]
    }
    for name, url in jobs.items():
        if not (folder / name).exists():
            subprocess.run(
                [
                    "curl",
                    "-sL",
                    "-m",
                    "90",
                    "--retry",
                    "4",
                    "--retry-all-errors",
                    "-A",
                    "Mozilla/5.0",
                    "-o",
                    str(folder / name),
                    url,
                ],
                check=True,
            )


def industries(path):
    lines = (
        zipfile.ZipFile(path)
        .read("49_Industry_Portfolios_Daily.csv")
        .decode("latin-1")
        .splitlines()
    )
    top = next(i for i, line in enumerate(lines) if "Value Weighted" in line)
    names = [x.strip() for x in lines[top + 1].split(",")[1:]]
    rows = []
    for line in lines[top + 2 :]:
        if not re.match(r"\s*\d{8},", line):
            break
        rows.append([float(x) for x in line.split(",")])
    d = pd.DataFrame(
        [r[1:] for r in rows], index=pd.to_datetime([str(int(r[0])) for r in rows]), columns=names
    )
    return d.where(d > -99)


def fred(folder, name):
    d = pd.read_csv(pathlib.Path(folder) / f"fred_{name}.csv", na_values=["."])
    d.columns = ["date", "v"]
    return pd.Series(
        pd.to_numeric(d.v, errors="coerce").to_numpy(), index=pd.to_datetime(d.date)
    ).dropna()


def bond_returns(y, years):
    """Daily return of a par bond bought at yesterday's yield and repriced today, plus carry."""
    c = y.shift(1) / 100
    r = y / 100
    n = 2 * years
    days = pd.Series(y.index, index=y.index).diff().dt.days
    disc = (1 + r / 2) ** -n
    price = (c / 2) * (1 - disc) / (r / 2).where(r.abs() > 1e-9) + disc
    return ((price - 1 + c * days / 365) * 100).dropna()


def load(folder, end):
    """Every return series, its asset class and the VIX close. Nothing after `end` is kept."""
    end = pd.Timestamp(end)
    out, kind = {}, {}
    d = industries(pathlib.Path(folder) / "ff49.zip").loc[:end]
    for c in d:
        out[c] = d[c].loc["1963-07-01":].dropna()
        kind[c] = "stocks"
    for s, flip in FX.items():
        p = fred(folder, s).loc[FX_START:end]
        out[s] = (100 * ((1 / p if flip else p).pct_change())).dropna()
        kind[s] = "currencies"
    for s, n in BONDS.items():
        out[s] = bond_returns(fred(folder, s).loc[:end], n)
        kind[s] = "bonds"
    for s in OIL:
        out[s] = (100 * fred(folder, s).loc[:end].pct_change()).dropna()
        kind[s] = "oil"
    v = pd.read_csv(pathlib.Path(folder) / "vix.csv")
    vix = pd.Series(v.CLOSE.to_numpy(float), index=pd.to_datetime(v.DATE)).loc[:end]
    return out, kind, vix


def stack(series):
    """Put series with different calendars in one matrix, aligned at the bottom."""
    T = max(len(s) for s in series.values())
    R = np.full((T, len(series)), np.nan)
    D = np.full((T, len(series)), np.datetime64("NaT", "ns"))
    for j, s in enumerate(series.values()):
        R[T - len(s) :, j] = s.to_numpy()
        D[T - len(s) :, j] = s.index.to_numpy()
    return R, D


def before(source, dates):
    """The last value of `source` strictly before each date."""
    i = np.searchsorted(source.index.to_numpy(), dates, side="left") - 1
    v = source.to_numpy(float)
    return np.where(i >= 0, v[np.maximum(i, 0)], np.nan)
