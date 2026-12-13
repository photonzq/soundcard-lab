"""Figure 162 of plan Section 64: the time of one FIR output frame against the number of taps, for the plain loop both
filters ran before (scalar) and the dot-product kernels of engine/src/vector_kernels.cpp (SSE2, AVX), as
engine/diagnostics/simd_checks --time measured them on an x86-64 laptop with AVX (median of seven runs of 64 x 4096
frames each, after one warm-up run; one channel, 64-bit floats). The dashed lines are 1 % of one core at 48 kHz and
at 192 kHz. Writes notes/framework/figures/framework_fir_cost.png and .pdf; run from the repository's root.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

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


TAPS = np.array([31, 255, 1023, 4095])
NS = {  # ns per output frame, simd_checks --time
    "Plain loop (scalar)": (np.array([16.3, 212.0, 1012.0, 4187.0]), COLORS["neutral"], "o"),
    "SSE2 kernel": (np.array([10.2, 58.0, 253.0, 1095.0]), COLORS["warm_accent"], "s"),
    "AVX kernel": (np.array([11.3, 38.0, 126.0, 826.0]), COLORS["primary"], "^"),
}


def main():
    configure_plot_style()
    width, height, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    for label, (ns, color, marker) in NS.items():
        ax.plot(TAPS, ns, marker=marker, markersize=4, color=color, linewidth=1.5, label=label)
    for fs, color in ((48000, COLORS["cool_accent"]), (192000, COLORS["annotation"])):
        ax.axhline(0.01 / fs * 1e9, color=color, linewidth=1.5, linestyle=(0, (5, 2)),
                   label=f"1 % of a core at {fs // 1000} kHz")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(20, 6000)
    ax.set_ylim(5, 10000)
    ax.set_xlabel(r"FIR length, $L$ (taps)")
    ax.set_ylabel(r"Time per output frame, $t_\mathrm{frame}$ (ns)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["One channel, 64-bit floats;", "median of 7 runs of", r"$64 \times 4096$ frames;",
             "x86-64 laptop with AVX.", "Limits: 255 taps (input", "filter), 1023 (streaming", "generator kinds)."]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    out = Path("notes/framework/figures/framework_fir_cost")
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("wrote", out.with_suffix(".png"), "and .pdf")


if __name__ == "__main__":
    main()
