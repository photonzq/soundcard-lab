"""Figure: per-sample cost of the lock-in mixing core with five ways of forming the reference (numba, two runs).

Values from research_records/phase_overhead_benchmark_output.txt (fastest of 7 runs per variant, two runs of the
script; the bar spans both, the dot marks their mean). Writes figures/phase_overhead.png (600 dpi) and .pdf.
Run:  python fig_phase_overhead.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

COLORS = {"primary": "#385C9E", "warm": "#9E403D", "cool": "#477A57", "purple": "#6B5B95", "neutral": "#4D4D4D",
          "text": "#272727"}
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "phase_overhead"

ROWS = [  # name, ns per sample in run 1 and run 2, colour
    ("Loop and memory only", (1.05, 1.06), COLORS["neutral"]),
    ("float64 accumulator, sin and cos", (11.59, 11.62), COLORS["primary"]),
    ("64-bit integer oscillator, sin and cos", (13.99, 14.03), COLORS["purple"]),
    ("float64 from the sample index, sin and cos", (20.94, 20.98), COLORS["cool"]),
    ("64-bit integer oscillator, 4096-entry table", (1.06, 1.06), COLORS["warm"]),
]


def main():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in",
        "ytick.direction": "in", "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
        "text.color": COLORS["text"], "axes.labelcolor": COLORS["text"],
    })
    fig, ax = plt.subplots(figsize=(5.6, 1.9), constrained_layout=True)
    y = np.arange(len(ROWS))[::-1]
    for yi, (name, (a, b), c) in zip(y, ROWS):
        ax.barh(yi, (a + b) / 2, height=0.5, color=c, alpha=0.8, linewidth=0)
    ax.set_xlim(0, 24)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in ROWS])
    ax.set_ylim(-0.6, len(ROWS) - 0.4)
    ax.set_xlabel("Time per sample (ns); 52 ns would be 1 % of one core at 192 kHz")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", OUT.with_suffix(".png"))


if __name__ == "__main__":
    main()
