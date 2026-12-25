"""Plan Section 153, Figure 444: the processor time of all of Edge's processes for each case of layer_tiling_cost.py,
compositing on the processor and on the graphics processor; the second run (3 rounds of 10 s, its medians) as bars,
the first run (2 rounds of 8 s) as markers, so that the spread between runs shows beside the differences between the
cases.

Run:  python fig_layer_tiling_cost.py RUN1_JSON RUN2_JSON
The PNG (600 dpi) goes to notes/framework/figures, the PDF to the ignored research_records/layer_tiling/local/.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
    "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
    "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True, "xtick.top": False,
    "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
    "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
})
CASES = ["keep-full", "keep-low", "tile-low", "tile-full", "under-low", "strips-low"]
NAMES = ["Today, full\nresolution", "Today, low-\npower", "Tiled, plot\narea low", "Tiled, all\nfull", "Static under\nclear traces",
         "Strips over\nthe margins"]


def total(r):
    return r["renderer"] + r["gpu"] + r["other"]


def main():
    run1, run2 = (json.loads(Path(a).read_text()) for a in sys.argv[1:3])
    x = np.arange(len(CASES))
    fig = plt.figure(figsize=(7.0, 2.8), constrained_layout=True)
    ax = fig.subplots()
    w = 0.38
    for k, (mode, colour, label) in enumerate((("processor", COLORS["primary"], "compositing on the processor"),
                                               ("gpu", COLORS["warm_accent"], "compositing on the graphics processor"))):
        xs = x + (k - 0.5) * w
        ax.bar(xs, [total(run2[mode]["rows"][c]) for c in CASES], w * 0.9, color=colour, label=label + ", run 2")
        ax.plot(xs, [total(run1[mode]["rows"][c]) for c in CASES], "o", markersize=3.5, markerfacecolor="white",
                markeredgecolor=COLORS["neutral"], markeredgewidth=0.8, label="run 1" if k == 0 else None)
    ax.set_xticks(x)
    ax.set_xticklabels(NAMES)
    ax.set_ylabel("Processor time of all of Edge (% of one core)")
    ax.set_ylim(0, 105)
    fig.legend(loc="outside upper center", ncol=3)
    root = Path(__file__).resolve().parents[2]
    out = root / "figures" / "framework_layer_tiling_cost.png"
    local = root / "research_records" / "layer_tiling" / "local"
    local.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=600)
    fig.savefig(local / "framework_layer_tiling_cost.pdf")
    plt.close(fig)
    print("figure:", out.name)


if __name__ == "__main__":
    main()
