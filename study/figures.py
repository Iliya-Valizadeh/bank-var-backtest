"""Draw the study's chart from its daily losses: python study/figures.py FOLDER OUT.png"""

import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

NAMES = {
    "challenger": "Challenger",
    "gjrx_same_steps": "Second rival with steps 2 and 3",
    "gjrx2000": "Second rival (GJR-GARCH with the VIX)",
    "ewma": "Running average",
    "betat1000": "Beta-t GARCH",
    "caviar1500": "Direct 1% line (CAViaR)",
    "hist500": "Plain history, 500 days",
}


def compare(folder):
    """Each model's mean loss against GARCH, in percent."""
    daily = pd.read_csv(pathlib.Path(folder) / "daily_loss_var99.csv", index_col=0)
    m = daily.mean()
    return 100 * (m / m["garch1000"] - 1)


def draw(folder, path):
    d = compare(folder)[list(NAMES)].sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(8.6, 3.9))
    color = ["#257de0" if k == "challenger" else "#b9b9b9" for k in d.index]
    ax.barh([NAMES[k] for k in d.index], d, color=color, height=0.62)
    span = d.max() - min(d.min(), 0)
    for i, v in enumerate(d):
        side = 1 if v >= 0 else -1
        ax.text(
            v + side * 0.012 * span,
            i,
            f"{v:+.1f}%",
            va="center",
            ha="left" if side > 0 else "right",
            color="#191919",
            fontsize=9,
        )
    ax.axvline(0, color="#666666", linewidth=1)
    ax.set_xlim(min(d.min(), 0) - 0.12 * span, d.max() + 0.12 * span)
    ax.set_title("Loss of each model against plain GARCH. Further left is better", loc="left")
    ax.title.set(fontsize=11, color="#191919")
    ax.set_xticks([])
    ax.tick_params(length=0, colors="#191919", labelsize=9)
    for side in ("top", "right", "bottom", "left"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    draw(sys.argv[1], sys.argv[2])
