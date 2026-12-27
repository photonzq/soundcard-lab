"""Figure 492 of plan Section 167.6: the relative error of exp(h * A_aug) from pz_fit.cpp's mat_expm and from SciPy's
expm against a 50-digit reference, for every case of citation_check/expm_compare.py, plotted against the number of
squarings mat_expm takes for that case.

Usage: python fig_expm_compare.py <expm_compare.csv>   (the CSV that expm_compare.py writes)
Writes figures/framework_expm_compare.png (600 dpi) and .pdf next to the plan.
"""
import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import LogFormatterMathtext, MaxNLocator

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}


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
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def main():
    rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
    s = [int(r["s"]) for r in rows]
    e_t = [float(r["matrix_mat_expm"]) for r in rows]
    e_s = [float(r["matrix_scipy"]) for r in rows]
    configure_plot_style()
    width, height, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    ax.semilogy([v - 0.12 for v in s], e_t, "o", markersize=3.2, color=COLORS["primary"],
                label="mat_expm (Taylor, scaled to 1/4)")
    ax.semilogy([v + 0.12 for v in s], e_s, "s", markersize=3.0, markerfacecolor="none", markeredgewidth=0.9,
                color=COLORS["warm_accent"], label="SciPy expm (Al-Mohy & Higham)")
    ax.set_xlabel(r"Squarings taken by mat_expm, $s$")
    ax.set_ylabel(r"Relative error, $\|\hat\Phi-\Phi\|_1/\|\Phi\|_1$")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_ylim(1e-18, 1e-8)
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = [r"$\Phi = e^{hA_\mathrm{aug}}$ of pz_time_response",
             "16 repeated-pole sets,",
             r"$h$ = 0.01, 0.1, 1, 10, 100",
             "reference: 50-digit mpmath",
             "SciPy 1.18.1"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIG.mkdir(exist_ok=True)
    out = FIG / "framework_expm_compare"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print(f"wrote {out.with_suffix('.png')} and .pdf; {len(rows)} cases, s from {min(s)} to {max(s)}")


if __name__ == "__main__":
    main()
