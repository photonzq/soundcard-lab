"""Figure 396 of plan Section 132, framework_analysis_load: the share of one core the engine's spectrum takes for eight
channels at 192 kHz against the hop h, by Eq. 509 with FFTW's c(N) of Eq. 510 (load_cases.py), for 1024, 8192 and
524 288 points; the pages' highest overlap (h = N/32) marked on each line, one core drawn as a reference. The PNG to
../../figures/, the PDF to ../../research_records/analysis_load/local/. No arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

import load_cases as lc

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "analysis_load" / "local"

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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    colors = {1024: COLORS["primary"], 8192: COLORS["cool_accent"], 524288: COLORS["warm_accent"]}
    for n, col in colors.items():
        h = np.logspace(0, np.log10(n), 200)
        ax.plot(h, [100 * lc.eta(n, x, lc.c_fftw(n)) for x in h], color=col, linewidth=1.5,
                label=f"N = {n:,}".replace(",", "\u2009"))
        hp = n // 32
        ax.plot([hp], [100 * lc.eta(n, hp, lc.c_fftw(n))], "o", markersize=4, color=col, label="_nolegend_")
    ax.axhline(100.0, color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)), label="One core")
    ax.plot([], [], "o", markersize=4, color=COLORS["annotation"], label="The pages' highest\noverlap, h = N/32")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(1, 524288)
    ax.set_ylim(0.01, 1e6)
    ax.set_xlabel(r"Hop, $h$ (frames)")
    ax.set_ylabel(r"Share of one core, $\eta$ (%)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = ["Eight channels at 192 kHz,", "FFTW, Eq. 509 with", "c(N) of Eq. 510;",
             "the copy of the overlap", "adds Eq. 511."]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_analysis_load"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    main()
