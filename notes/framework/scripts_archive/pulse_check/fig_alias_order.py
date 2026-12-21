"""Figure 386 of plan Section 128, framework_alias_order: the folded level of the lowest harmonic above fs/2 of a
periodic waveform sampled as it is, about (2 f0 / fs)^(n+1) of the fundamental for a jump in its n-th derivative
(Eq. 496), against the fundamental at 48 kHz, for n = 0 to 4, beside the engine's kernel's 140 dB. The PNG to
../../figures/, the PDF to ../../research_records/pulse_check/local/ (git-ignored). No arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext, NullFormatter

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pulse_check" / "local"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "purple_accent": "#6B5B95",
          "teal_accent": "#3F7F82", "neutral": "#4D4D4D", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
FS = 48000.0
NAMES = ["$n$ = 0, a step (square, sawtooth)", "$n$ = 1, a corner (triangle)", "$n$ = 2, a jump in curvature",
         "$n$ = 3", "$n$ = 4"]


def main():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})
    f0 = np.logspace(np.log10(20), np.log10(20000), 400)
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    nax.axis("off")
    cols = ["primary", "warm_accent", "cool_accent", "purple_accent", "teal_accent"]
    for n in range(5):
        ax.plot(f0, 20 * (n + 1) * np.log10(2 * f0 / FS), color=COLORS[cols[n]], linewidth=1.5, label=NAMES[n])
    ax.axhline(-140, color=COLORS["neutral"], linewidth=0.8, linestyle=(0, (5, 2)), label="The kernel's 140 dB")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(20, 20000)
    ax.set_ylim(-260, 0)
    ax.set_xlabel(r"Fundamental, $f_0$ (Hz)")
    ax.set_ylabel("Folded line re the fundamental (dB)")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("$f_s$ = 48 kHz; Eq. 496,\nthe jump's term alone", xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10),
                 textcoords="offset points", ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_alias_order.png", dpi=600)
    fig.savefig(LOCAL / "framework_alias_order.pdf")
    plt.close(fig)
    print("wrote framework_alias_order")


if __name__ == "__main__":
    main()
