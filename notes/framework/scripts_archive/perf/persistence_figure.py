"""Figure 1 of performance_review.md: the main page with the scope's persistence off and on (32 traces, channel
colour), before and after the persistence's fixes, on Windows locally, over the cable to the Linux computer and over
Wi-Fi: the data the page receives, the frames it draws and its renderer's main thread. The values are those of the
note's tables (frontend/tools/perf_profile.py, 15 s per case, the input's noise, the window 1600 x 1000 pixels).

    python persistence_figure.py OUT_DIR

writes performance_persistence.png (600 dpi) and performance_persistence.pdf into OUT_DIR (notes/framework/figures)."""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "grey_accent": "#6F6F6F", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": False, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


SETUPS = ["Windows,\nlocal", "Linux,\ncable", "Linux,\nWi-Fi"]
# per setup: persistence off before, on before, off after, on after
DATA = {
    "Data received (MB/s)": [[0.891, 5.775, 0.933, 1.024], [0.908, 5.818, 0.905, 1.137], [0.900, 5.919, 0.899, 1.142]],
    "Frames drawn per second": [[59.9, 59.3, 57.4, 60.0], [59.2, 50.3, 59.9, 59.6], [58.9, 49.0, 57.9, 59.1]],
    "Main thread busy (%)": [[13.5, 21.4, 14.3, 14.5], [13.0, 24.1, 13.4, 14.9], [12.9, 23.4, 13.0, 14.5]],
}
SERIES = [("Before the fixes, persistence off", "#C4CEDD"), ("Before the fixes, persistence on", COLORS["warm_accent"]),
          ("After the fixes, persistence off", "#7891B8"), ("After the fixes, persistence on", COLORS["primary"])]


def main():
    out = Path(sys.argv[1])
    configure_plot_style()
    fig = plt.figure(figsize=(7.0, 2.2 + 0.38), constrained_layout=True)
    grid = fig.add_gridspec(2, 3, height_ratios=[2.2, 0.38])
    axes = [fig.add_subplot(grid[0, k]) for k in range(3)]
    notes = fig.add_subplot(grid[1, :])
    notes.axis("off")
    x = np.arange(len(SETUPS))
    w = 0.2
    for ax, (label, rows) in zip(axes, DATA.items()):
        vals = np.array(rows)
        for j, (name, colour) in enumerate(SERIES):
            ax.bar(x + (j - 1.5) * w, vals[:, j], w, color=colour, edgecolor=COLORS["axes"], linewidth=0.4,
                   label=name)
        ax.set_xticks(x, SETUPS)
        ax.set_ylabel(label)
        if label.startswith("Frames"):
            ax.set_ylim(40, 62)
        else:
            ax.set_ylim(0, vals.max() * 1.12)
    notes.legend(*axes[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=2,
                 borderaxespad=0.0, borderpad=0.0)
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "performance_persistence.png", dpi=600)
    fig.savefig(out / "performance_persistence.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
