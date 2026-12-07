"""Figure: time for one second of 192 kHz data through the pole-zero trapezoid, four implementations, two runs.

Values from research_records/wasm_kernel_benchmark_output.txt (medians of 60 repetitions per run; the bar spans the
two runs' medians, the dot marks their mean). Writes figures/wasm_kernel_speed.png (600 dpi) and .pdf.
Run:  python fig_wasm_kernel_speed.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "brown_accent": "#7D5C46", "purple_accent": "#6B5B95", "neutral": "#4D4D4D",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF", "annotation": "#767676"}
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "wasm_kernel_speed"

ROWS = [  # name, medians of run 1 and run 2 (ms), colour
    ("WebAssembly, hand-assembled (Node.js, V8)", (0.368, 0.580), COLORS["brown_accent"]),
    ("JavaScript loop (Node.js, V8)", (0.852, 0.953), COLORS["purple_accent"]),
    ("numba loop (Python)", (0.513, 0.691), COLORS["primary"]),
    ("NumPy, vectorised (Python)", (3.054, 5.579), COLORS["neutral"]),
]


def main():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in",
        "ytick.direction": "in", "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })
    fig, ax = plt.subplots(figsize=(5.4, 1.9), constrained_layout=True)
    y = np.arange(len(ROWS))[::-1]
    for yi, (name, (a, b), c) in zip(y, ROWS):
        ax.barh(yi, max(a, b) - min(a, b), left=min(a, b), height=0.5, color=c, alpha=0.45, linewidth=0)
        ax.plot((a + b) / 2, yi, "o", color=c, markersize=4)
    ax.set_xlim(0, 6)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in ROWS])
    ax.set_ylim(-0.6, len(ROWS) - 0.4)
    ax.set_xlabel("Time for one second of data at 192 kHz (ms)")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", OUT.with_suffix(".png"))


if __name__ == "__main__":
    main()
