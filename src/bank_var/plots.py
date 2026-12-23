"""Report charts: daily P&L against VaR over the full period, and a zoom on early 2020."""

from __future__ import annotations

from pathlib import Path
from typing import Any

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


BOOK_TITLES = {"banks": "Six bank stocks", "banks_bond": "60% stocks, 40% bond"}


def headline(metrics: dict[str, Any], path: Path) -> None:
    """Exceptions per model and book against the range Kupiec's test accepts.

    Bar height is the exception count. The shaded band holds the counts a correct model
    would show about 95% of the time. Hatched bars are models whose exceptions bunch.
    """
    bt = metrics["backtest"]
    low, high = bt["kupiec_no_reject_range"]
    expected = next(iter(next(iter(bt["books"].values()))["models"].values()))["expected"]
    models = list(next(iter(bt["books"].values()))["models"])
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, (book, body) in zip(axes, bt["books"].items(), strict=True):
        ax.axhspan(low, high, color=GRID, zorder=0)
        ax.axhline(expected, color=INK_2, linewidth=1.0, linestyle="--", zorder=1)
        for i, name in enumerate(models):
            stats = body["models"][name]
            bunched = stats["christoffersen_ind_p"] < 0.05
            ax.bar(
                i,
                stats["exceptions"],
                width=0.7,
                color=SERIES[name],
                hatch="////" if bunched else None,
                edgecolor=SURFACE,
                linewidth=0,
                zorder=2,
            )
            ax.annotate(
                str(stats["exceptions"]),
                xy=(i, stats["exceptions"]),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                color=INK,
                fontsize=9,
            )
        ax.set_xticks(range(len(models)))
        ax.set_xticklabels([LABELS[m].replace(", ", ",\n") for m in models], fontsize=7.5)
        ax.set_title(BOOK_TITLES[book], loc="left", color=INK, fontsize=10, pad=16)
        _style(ax)
    axes[0].set_ylabel("Exceptions of the 99% VaR", color=INK_2, fontsize=9)
    fig.suptitle(
        f"Exceptions of a 99% VaR over {bt['scored_days']:,} days. "
        f"Dashed line: {expected:g} expected. Grey band: {low} to {high}, "
        "the counts Kupiec's test accepts.",
        x=0.01,
        ha="left",
        color=INK,
        fontsize=10,
    )
    fig.text(
        0.01,
        0.915,
        "Hatched bars: the exceptions come in clusters (Christoffersen p below 0.05).",
        ha="left",
        color=INK_2,
        fontsize=9,
    )
    _save(fig, path)


ASSETS = {
    "bank_stocks": ("Bank stocks", "#257de0"),
    "us_stocks": ("US stocks", "#8cbdf2"),
    "bond": ("Canada bond", "#f47230"),
    "usd": ("US dollar", "#00b894"),
    "eur": ("Euro", "#8fdcc9"),
    "gold": ("Gold", "#f2a600"),
    "commodities": ("Commodities", "#8a5a2b"),
}


def stress(table: dict[str, dict[str, Any]], path: Path) -> None:
    """One bar per scenario, split by asset. Losses go left of zero."""
    names = list(table)[::-1]
    fig, ax = plt.subplots(figsize=(9, 5))
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    left_neg = [0.0] * len(names)
    left_pos = [0.0] * len(names)
    for key, (label, colour) in ASSETS.items():
        values = [table[n]["parts_pct"].get(key, 0.0) for n in names]
        lefts = [
            neg if v < 0 else pos for v, neg, pos in zip(values, left_neg, left_pos, strict=True)
        ]
        ax.barh(names, values, left=lefts, color=colour, label=label, height=0.62)
        left_neg = [a + min(v, 0) for a, v in zip(left_neg, values, strict=True)]
        left_pos = [a + max(v, 0) for a, v in zip(left_pos, values, strict=True)]
    for i, name in enumerate(names):
        ax.text(
            max(left_pos[i], 0) + 0.3, i, f"{table[name]['total_pct']:.1f}%",
            va="center", fontsize=8, color=INK,
        )  # fmt: skip
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.set_xlabel("Change in the value of the book, %", fontsize=8, color=INK_2)
    ax.set_title("What each scenario does to the book", loc="left", fontsize=11, color=INK)
    ax.legend(ncols=4, fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.4, -0.12))
    _save(fig, path)


def live(book: pd.Series, settled: list[dict[str, Any]], path: Path) -> None:
    """Recent daily returns, with each published limit on the day it was made for."""
    fig, ax = plt.subplots(figsize=(9, 4))
    _style(ax)
    days = [str(pd.Timestamp(d).date()) for d in book.index]
    waiting = [r for r in settled if r["day"] is None]
    labels = [*days, *(["next"] if waiting else [])]
    ax.bar(range(len(days)), 100 * book.to_numpy(), color=PNL, width=0.7, label="Daily return")
    spots = [
        (labels.index(r["day"] or "next"), -float(r["var_pct"]), bool(r["beaten"]))
        for r in settled
        if (r["day"] or "next") in labels
    ]
    for ok, colour, name in ((False, "#257de0", "Published limit"), (True, CRITICAL, "Beaten")):
        chosen = [(x, y) for x, y, beaten in spots if beaten == ok]
        if chosen:
            xs, ys = [x for x, _ in chosen], [y for _, y in chosen]
            ax.scatter(xs, ys, marker="_", s=90, lw=2.5, color=colour, label=name)
    rival = [
        (labels.index(r["day"] or "next"), -float(r["challenger_var_pct"]))
        for r in settled
        if r.get("challenger_var_pct") and (r["day"] or "next") in labels
    ]
    if rival:
        xs, ys = [x for x, _ in rival], [y for _, y in rival]
        ax.scatter(xs, ys, marker="_", s=90, lw=2.5, color="#f47230", label="Challenger's limit")
    step = max(len(labels) // 8, 1)
    ax.set_xticks(range(0, len(labels), step), labels[::step], fontsize=7)
    ax.axhline(0, color=AXIS, linewidth=1)
    ax.set_ylabel("Change in the book, %", fontsize=8, color=INK_2)
    ax.set_title("Return each day against the limit published before it", loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=8, loc="upper left", ncols=4)
    _save(fig, path)


def options_book(table: pd.DataFrame, path: Path) -> None:
    """Daily result of the options book with the simplest and the main model's limits."""
    fig, ax = plt.subplots(figsize=(9, 4.4))
    _style(ax)
    result = table["result"] / 1000
    ax.bar(table.index, result, color=PNL, width=2.0, label="Result of the day")
    for name, colour, label in (
        ("delta", "#f47230", "99% limit, delta only"),
        ("full_scaled", "#257de0", "99% limit, full pricing scaled to today's volatility"),
    ):
        ax.plot(table.index, -table[f"{name}_var"] / 1000, color=colour, lw=1.2, label=label)
    missed = table["result"] < -table["delta_var"]
    ax.scatter(
        table.index[missed], result[missed], s=9, color=CRITICAL, zorder=3,
        label="Worse than the delta limit",
    )  # fmt: skip
    ax.axhline(0, color=AXIS, linewidth=1)
    ax.set_ylabel("Thousand Canadian dollars", fontsize=8, color=INK_2)
    ax.set_title(
        "A sold option hides from a model that only sees small moves",
        loc="left", fontsize=11, color=INK,
    )  # fmt: skip
    ax.legend(
        frameon=False, fontsize=7.5, loc="upper center", ncols=4, bbox_to_anchor=(0.47, -0.08)
    )
    _save(fig, path)


def desk_capital(evening: dict[str, Any], path: Path) -> None:
    """How much each measure asks for, and what the capital number is made of."""
    fig, ax = plt.subplots(figsize=(9, 3.6))
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    capital = evening["capital"]
    simple = {
        "Loss limit for one day (99% VaR)": evening["next_day"]["var"],
        "Average bad ten days (97.5% ES)": evening["ten_day_es"],
        "Loss in the Fed's 2026 shock": -evening["fed_shock"]["result"],
    }
    for name, value in simple.items():
        ax.barh(name, value / 1000, color=PNL, height=0.6)
    names = {
        "index_curvature": ("Big index moves", "#f47230"),
        "credit_delta": ("Credit spreads", "#257de0"),
        "default": ("A default", "#dc3c3d"),
        "index_vega": ("Volatility", "#f2a600"),
        "dollar_delta": ("Dollar", "#00b894"),
        "rates_delta": ("Interest rates", "#7a5cc9"),
    }
    left = 0.0
    parts = sorted(names, key=lambda n: -capital["by_part"][n])
    for part in parts:
        label, colour = names[part]
        size = capital["by_part"][part] / 1000
        ax.barh("Capital the rule asks for", size, left=left, color=colour, label=label, height=0.6)
        left += size
    for row, value in enumerate([*simple.values(), capital["total"]]):
        ax.text(value / 1000, row, f"  {value / 1000:,.0f}", va="center", fontsize=8, color=INK)
    ax.set_xlabel("Thousand Canadian dollars", fontsize=8, color=INK_2)
    ax.set_title(
        f"The same desk on {evening['date']}, measured four ways",
        loc="left", fontsize=11, color=INK,
    )  # fmt: skip
    ax.legend(frameon=False, fontsize=7.5, loc="upper center", ncols=6, bbox_to_anchor=(0.4, -0.2))
    _save(fig, path)
