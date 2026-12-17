"""Figure 230 of framework_plan.md, Section 88: the value at 1 kHz that the FRA history's 1k Norm switch interpolates
between the points either side, on the FRA form's default grid (100 Hz to 10 kHz in 20 log-spaced points: 885.9 Hz and
1128.8 Hz), for two of Table 210's responses: a first-order low-pass with its corner at 1 kHz, where the interpolation
is close, and a resonance of Q = 5 at 1 kHz, whose peak lies between the two points. The gain in dB against frequency,
the two grid points, the straight line between them against log f, and the true and the interpolated value at 1 kHz.

The PNG goes to notes/framework/figures/ (the plan embeds it); the PDF, which the plotting guide also asks for, goes to
the git-ignored notes/framework/research_records/fra_norm/local/.

Run:  python fig_fra_norm.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent.parent
PNG = FRAMEWORK / "figures" / "framework_fra_norm_interp.png"
PDF = FRAMEWORK / "research_records" / "fra_norm" / "local" / "framework_fra_norm_interp.pdf"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def main():
    configure_plot_style()
    grid = np.logspace(2, 4, 20)
    i = np.searchsorted(grid, 1000.0)
    f1, f2 = grid[i - 1], grid[i]
    t = np.log(1000.0 / f1) / np.log(f2 / f1)
    responses = [("First-order low-pass, corner at 1 kHz", lambda x: 1.0 / (1.0 + 1j * x / 1000.0),
                  COLORS["primary"]),
                 ("Resonance, Q = 5, at 1 kHz", lambda x: 1.0 / ((1j * x / 1000.0) ** 2 + 1j * x / 5000.0 + 1.0),
                  COLORS["warm_accent"])]
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes_ax.axis("off")
    f = np.logspace(np.log10(700.0), np.log10(1400.0), 400)
    lines = [f"Grid points either side: {f1:.1f} Hz", f"and {f2:.1f} Hz, $t = {t:.2f}$", ""]
    for name, h, colour in responses:
        db = lambda x: 20.0 * np.log10(np.abs(h(x)))  # noqa: E731
        ax.plot(f, db(f), color=colour, linewidth=1.5, label=name)
        ax.plot([f1, f2], [db(f1), db(f2)], linestyle=(0, (5, 2)), linewidth=1.5, color=colour, label="_nolegend_")
        ax.plot([f1, f2], [db(f1), db(f2)], "o", markersize=4, color=colour, label="_nolegend_")
        interp = db(f1) + t * (db(f2) - db(f1))
        ax.plot([1000.0], [db(1000.0)], "o", markersize=5, color=colour, label="_nolegend_")
        ax.plot([1000.0], [interp], "o", markersize=5, markerfacecolor="white", markeredgecolor=colour,
                markeredgewidth=1.2, label="_nolegend_")
        lines.append(f"{name.split(',')[0]}: {interp - db(1000.0):+.3f} dB")
    ax.set_xscale("log")
    ax.set_xlim(700.0, 1400.0)
    ax.set_xticks([700, 800, 900, 1000, 1200, 1400])
    ax.set_xticklabels(["700", "800", "900", "1000", "1200", "1400"])
    ax.minorticks_off()
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Gain, $L$ (dB)")
    handles, labels = ax.get_legend_handles_labels()
    handles += [Line2D([0], [0], linestyle=(0, (5, 2)), color=COLORS["neutral"], linewidth=1.5),
                Line2D([0], [0], marker="o", linestyle="none", markersize=5, color=COLORS["neutral"]),
                Line2D([0], [0], marker="o", linestyle="none", markersize=5, markerfacecolor="white",
                       markeredgecolor=COLORS["neutral"], markeredgewidth=1.2)]
    labels += ["Straight line against log f", "True value at 1 kHz", "Interpolated value at 1 kHz"]
    leg = notes_ax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                          borderpad=0.0)
    lines.insert(len(lines) - 2, "Error of the interpolated value:")
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    PNG.parent.mkdir(parents=True, exist_ok=True)
    PDF.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(PNG, dpi=600)
    fig.savefig(PDF)
    plt.close(fig)
    print("wrote", PNG.name, "and the PDF in", PDF.parent.relative_to(FRAMEWORK))


if __name__ == "__main__":
    main()
