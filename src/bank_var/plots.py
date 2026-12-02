"""Report charts: daily P&L against VaR over the full period, and a zoom on early 2020."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

SURFACE = "#ffffff"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
PNL = "#9c9c9c"
# Colours follow the model, in the palette's fixed order.
SERIES = {"hs250": "#257de0", "hs500": "#f47230", "normal250": "#00b894", "fhs500": "#f2a600"}
LABELS = {
    "hs250": "Historical, 250 days",
    "hs500": "Historical, 500 days",
    "normal250": "Normal, 250 days",
    "fhs500": "GARCH filtered, 500 days",
}
WARNING = "#fbb315"
CRITICAL = "#dc3c3d"


def _style(ax: Axes) -> None:
    ax.set_facecolor(SURFACE)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, labelsize=8)


def _save(fig: Figure, path: Path) -> None:
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def pnl_vs_var(
    returns: pd.Series,
    tables: dict[str, pd.DataFrame],
    counts: pd.DataFrame,
    path: Path,
    focus: str = "hs250",
) -> None:
    """Top: daily return and -VaR for one model, exceptions marked. Bottom: 250-day counts."""
    fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(10, 6.4), sharex=True, gridspec_kw={"height_ratios": [3, 2]}
    )
    fig.patch.set_facecolor(SURFACE)

    var = tables[focus]["var"]
    ret = returns.loc[var.index]
    hit = ret < -var
    top.plot(ret.index, ret * 100, color=PNL, linewidth=0.6, label="Daily return of the book")
    top.plot(var.index, -var * 100, color=SERIES[focus], linewidth=1.5, label="Minus 99% VaR")
    top.scatter(
        ret.index[hit],
        ret[hit] * 100,
        s=22,
        color=CRITICAL,
        edgecolor=SURFACE,
        linewidth=0.8,
        zorder=3,
        label="Exception (loss beyond VaR)",
    )
    top.set_ylabel("% of book value", color=INK_2, fontsize=9)
    top.set_title(
        f"{LABELS[focus]} VaR at 99%: daily return against the VaR line",
        loc="left",
        color=INK,
        fontsize=11,
    )
    top.legend(loc="lower left", frameon=False, fontsize=8, labelcolor=INK_2)
    _style(top)

    for name, column in counts.items():
        bottom.plot(
            column.index, column, color=SERIES[str(name)], linewidth=1.5, label=LABELS[str(name)]
        )
    for edge, colour, text in ((4.5, WARNING, "amber from 5"), (9.5, CRITICAL, "red from 10")):
        bottom.axhline(edge, color=colour, linewidth=1.0, linestyle="--")
        bottom.annotate(
            text,
            xy=(1.0, edge),
            xycoords=("axes fraction", "data"),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
            color=INK_2,
            fontsize=8,
        )
    bottom.set_ylabel("Exceptions in last 250 days", color=INK_2, fontsize=9)
    bottom.set_title(
        "Trailing 250-day exception count, with Basel zone edges",
        loc="left",
        color=INK,
        fontsize=10,
    )
    bottom.yaxis.set_major_locator(MaxNLocator(integer=True))
    bottom.legend(loc="upper left", frameon=False, fontsize=8, labelcolor=INK_2, ncol=2)
    _style(bottom)
    _save(fig, path)


def zoom(
    returns: pd.Series,
    tables: dict[str, pd.DataFrame],
    path: Path,
    start: str = "2020-02-01",
    end: str = "2020-04-30",
) -> None:
    """Daily return against every model's -VaR over a short window."""
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.patch.set_facecolor(SURFACE)
    ret = returns.loc[start:end]
    ax.bar(ret.index, ret * 100, width=0.8, color=PNL, label="Daily return of the book")
    for name, table in tables.items():
        var = table["var"].loc[start:end]
        ax.step(
            var.index,
            -var * 100,
            where="mid",
            color=SERIES[name],
            linewidth=2,
            label=f"Minus 99% VaR: {LABELS[name]}",
        )
    ax.axhline(0, color=AXIS, linewidth=0.8)
    ax.set_ylabel("% of book value", color=INK_2, fontsize=9)
    ax.set_title(
        f"Daily return against each model's 99% VaR, {start} to {end}",
        loc="left",
        color=INK,
        fontsize=11,
    )
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))  # type: ignore[no-untyped-call]
    ax.legend(
        loc="upper left",
        bbox_to_anchor=(0, -0.1),
        frameon=False,
        fontsize=8,
        labelcolor=INK_2,
        ncol=3,
    )
    _style(ax)
    _save(fig, path)
