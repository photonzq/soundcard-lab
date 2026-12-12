"""Figure 2 of performance_review.md: the frame-rate benchmark on Windows (frontend/tools/perf_matrix.py, main page,
32 traces). Left, the persistence pictures per second that reached the page against those asked for (--persist-rate),
with the engine before and after its timing was fixed, at each gateway pass rate (--fps); right, the page's renderer
main thread busy against the pictures asked for (0: persistence off), after the fix. The values are those of the
note's tables.

    python frame_rate_figure.py OUT_DIR

writes frame_rate_benchmark.png (600 dpi) and frame_rate_benchmark.pdf into OUT_DIR (notes/framework/figures)."""
import sys
from pathlib import Path

import matplotlib.pyplot as plt

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


# (pictures asked for, received) with 32 traces
BEFORE = [(10, 9.5), (20, 17.7), (30, 21.7), (30, 22.1), (60, 36.3), (60, 36.6), (100, 56.3)]
AFTER = {30: [(10, 10.0), (20, 19.9), (30, 30.0)], 60: [(10, 10.0), (30, 29.1), (60, 42.7)],
         120: [(60, 59.6), (100, 93.6)]}
# (pictures asked for, 0 = persistence off; main thread busy in %), after the fix
MAIN = {30: [(0, 15.2), (10, 15.8), (20, 18.9), (30, 18.6)], 60: [(0, 27.7), (10, 24.8), (30, 36.7), (60, 36.2)],
        120: [(0, 43.9), (60, 61.3), (100, 65.3)]}
FPS_COLOURS = {30: COLORS["primary"], 60: COLORS["cool_accent"], 120: COLORS["purple_accent"]}


def main():
    out = Path(sys.argv[1])
    configure_plot_style()
    fig = plt.figure(figsize=(7.0, 2.6 + 0.45), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, height_ratios=[2.6, 0.45])
    a, b = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1])
    notes = fig.add_subplot(grid[1, :])
    notes.axis("off")
    a.plot([0, 105], [0, 105], linestyle=(0, (5, 2)), linewidth=1.0, color=COLORS["neutral"],
           label="Received = asked for")
    a.plot(*zip(*BEFORE), "x", markersize=6, markeredgewidth=1.5, color=COLORS["warm_accent"],
           label="Engine before its timing fix")
    for fps, pts in AFTER.items():
        a.plot(*zip(*pts), "o", markersize=4, color=FPS_COLOURS[fps], label=f"After the fix, --fps {fps}")
    a.set_xlim(0, 105)
    a.set_ylim(0, 105)
    a.set_xlabel("Pictures asked for, --persist-rate (per second)")
    a.set_ylabel("Pictures received (per second)")
    for fps, pts in MAIN.items():
        b.plot(*zip(*pts), "o-", markersize=4, linewidth=1.5, color=FPS_COLOURS[fps], label="_nolegend_")
    b.set_xlim(-5, 105)
    b.set_ylim(0, 70)
    b.set_xlabel("Pictures asked for (per second; 0: persistence off)")
    b.set_ylabel("Main thread busy (%)")
    notes.legend(*a.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=3,
                 borderaxespad=0.0, borderpad=0.0)
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "frame_rate_benchmark.png", dpi=600)
    fig.savefig(out / "frame_rate_benchmark.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
