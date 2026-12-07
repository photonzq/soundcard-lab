"""Figure: CPU load of the analyser's DSP in Python at 192 kHz, one or two channels as labelled.

The loads are the processing time divided by the duration of the data processed, from three runs of
python_dsp_benchmark.py on the same machine on the same day (the machine was in other use, so the runs differ);
run 3 is printed in full in research_records/python_dsp_benchmark_output.txt, runs 1 and 2 are listed at its end.
Each bar spans the three runs; the dot marks the median. The dashed line at 100 % is one core fully busy, the
limit for keeping up in real time.

Writes figures/python_dsp_load.png (600 dpi) and .pdf.
Run:  python fig_python_dsp_load.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter  # noqa: E402

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
    "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "python_dsp_load"

# (label, load in % of one core for runs 1, 2, 3)
TESTS = [
    (r"FFT, $2^{20}$ points, 1 channel, NumPy, float64", (0.437, 0.450, 0.365)),
    (r"FFT, $2^{20}$ points, 1 channel, SciPy, float32", (0.261, 0.210, 0.202)),
    ("Welch spectrum, 2 channels", (2.817, 2.386, 1.807)),
    ("Lock-in, 2 channels, 10 ms blocks", (2.085, 5.134, 1.439)),
    ("One frequency point (DFT), 2 channels", (0.259, 0.526, 0.222)),
    ("Trapezoid, 1 channel, NumPy vectorised", (0.432, 0.401, 0.266)),
    ("Trapezoid, 1 channel, SciPy lfilter, 10 ms blocks", (0.284, 0.714, 0.257)),
    ("Trapezoid, 1 channel, numba loop", (0.080, 0.138, 0.049)),
    ("Trigger and pulse maxima, 1 channel", (0.029, 0.068, 0.030)),
]


def configure():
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


def main():
    configure()
    # data box of 3.0 in height plus a 0.3 in panel below it for the legend (flat figure)
    fig = plt.figure(figsize=(6.2, 3.3), constrained_layout=True)
    ax, notes_ax = fig.subplots(2, 1, height_ratios=[3.0, 0.3])
    notes_ax.axis("off")
    y = np.arange(len(TESTS))[::-1]
    for yi, (label, runs) in zip(y, TESTS):
        lo, hi, med = min(runs), max(runs), float(np.median(runs))
        ax.barh(yi, hi - lo, left=lo, height=0.5, color=COLORS["primary"], alpha=0.35, linewidth=0,
                label="Range over three runs" if yi == y[0] else "_nolegend_")
        ax.plot(med, yi, "o", color=COLORS["primary"], markersize=3.5,
                label="Median" if yi == y[0] else "_nolegend_")
    ax.axvline(100, color=COLORS["warm_accent"], linestyle=(0, (5, 2)), linewidth=1.5,
               label="One core fully busy")
    ax.set_xscale("log")
    ax.set_xlim(0.01, 200)
    ticks = [0.01, 0.1, 1, 10, 100]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_yticks(y)
    ax.set_yticklabels([t[0] for t in TESTS])
    ax.set_ylim(-0.7, len(TESTS) - 0.3)
    ax.set_xlabel("Processing time per second of data at 192 kHz (% of one core)")
    notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                    borderaxespad=0.0, borderpad=0.0, ncol=3)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", OUT.with_suffix(".png"))


if __name__ == "__main__":
    main()
