"""Figure: how far the largest sample of a pulse falls below its true peak, against the pulse width in samples.

A Gaussian pulse of full width at half maximum W samples (sigma = W / 2.3548) is sampled at a phase that is uniform
over one sample. The curves give, as a percentage of the true height: the worst case and the mean shortfall of the
largest sample, its standard deviation over the phase, and the worst error left by a parabola through the three
largest samples. The vertical marks show a 100 us wide pulse (taken as its FWHM) at 48 kHz and at 192 kHz.

The numbers are computed by the same phase average as mca_pulse_estimates.py (Part A), whose checks compare them
with the closed forms 1/(8 sigma^2), 1/(24 sigma^2) and 1/(sqrt(180) 2 sigma^2).

Writes figures/peak_sample_error.png (600 dpi) and .pdf.  Run:  python fig_peak_sample_error.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "peak_sample_error"

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
    "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}
FWHM_PER_SIGMA = 2.0 * np.sqrt(2.0 * np.log(2.0))
PHI = (np.arange(20001) / 20000.0) - 0.5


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


def errors_for_width(w):
    """Worst, mean and std shortfall of the largest sample, and worst parabola error, for FWHM w samples."""
    sigma = w / FWHM_PER_SIGMA
    g = lambda t: np.exp(-t ** 2 / (2 * sigma ** 2))  # noqa: E731
    ym, y0, yp = g(PHI - 1.0), g(PHI), g(PHI + 1.0)
    largest = np.maximum(np.maximum(ym, y0), yp)
    eps = 1.0 - largest
    a = 0.5 * (ym + yp) - y0
    b = 0.5 * (yp - ym)
    parabola = y0 - b * b / (4 * a)
    return eps.max(), eps.mean(), eps.std(), np.abs(1.0 - parabola).max()


def main():
    configure_plot_style()
    widths = np.geomspace(2.0, 40.0, 120)
    rows = np.array([errors_for_width(w) for w in widths]) * 100.0  # percent

    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes_ax.axis("off")

    ax.plot(widths, rows[:, 0], color=COLORS["primary"], lw=1.5, label="Largest sample, worst case")
    ax.plot(widths, rows[:, 1], color=COLORS["warm_accent"], lw=1.5, label="Largest sample, mean")
    ax.plot(widths, rows[:, 2], color=COLORS["cool_accent"], lw=1.5, linestyle=(0, (5, 2)),
            label="Largest sample, standard deviation")
    ax.plot(widths, rows[:, 3], color=COLORS["purple_accent"], lw=1.5, label="Three-point parabola, worst case")

    # Labels sit where no curve runs: low for the 48 kHz mark, high for the 192 kHz mark.
    for fs, label, y, va in ((48e3, "100 µs at 48 kHz", 1.3e-3, "bottom"), (192e3, "100 µs at 192 kHz", 30.0, "top")):
        w = 100e-6 * fs
        ax.axvline(w, color=COLORS["annotation"], lw=0.8, linestyle=":", zorder=0)
        ax.text(w * 1.04, y, label, rotation=90, va=va, ha="left", color=COLORS["annotation"])

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(2.0, 40.0)
    ax.set_ylim(1e-3, 40.0)
    ax.set_xticks([2, 3, 5, 10, 20, 40])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xlabel("Pulse full width at half maximum (samples)")
    ax.set_ylabel("Height error (% of the true peak)")

    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes_ax.annotate("Gaussian pulse; sampling phase\nuniform over one sample.\nThe parabola runs through\n"
                      "the three largest samples.", xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10),
                      textcoords="offset points", ha="left", va="top", linespacing=1.5)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    for w in (4.8, 9.6, 19.2):
        e = np.array(errors_for_width(w)) * 100.0
        print(f"FWHM {w:5.1f} samples: worst {e[0]:.3f} %, mean {e[1]:.3f} %, std {e[2]:.3f} %, "
              f"parabola worst {e[3]:.4f} %")
    print("saved", OUT.with_suffix(".png"))


if __name__ == "__main__":
    main()
