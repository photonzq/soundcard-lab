"""Figure 383 of plan Section 126.7, framework_why_blep: the spectrum of a 50 % square at 997 Hz and 48 kHz as the
engine makes it, with band-limited steps, and naive, its edges on the sample grid (why_blep.py, Kaiser window beta 38
over 2^18 frames, each point the largest of 16 bins). The PNG to ../../figures/, the PDF to
../../research_records/pulse_check/local/ (git-ignored). Argument: why_blep.py's numbers (JSON).
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pulse_check" / "local"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "annotation": "#767676", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}


def main():
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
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
    fig = plt.figure(figsize=(4.2 + 1.8, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 1.8])
    nax.axis("off")
    for name, color, label in (("naive", "warm_accent", "Naive: edges on frames"),
                               ("band-limited", "primary", "Band-limited steps (engine)")):
        f = [x / 1000 for x in d[name]["freqs"]]
        ax.plot(f, d[name]["db"], color=COLORS[color], linewidth=1.0, label=label)
    ax.axvline(0.402 * 48, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)),
               label="Kernel's passband edge, 0.40 $f_s$")
    ax.set_xlim(0, 24)
    ax.set_ylim(-220, 10)
    ax.set_xlabel("Frequency (kHz)")
    ax.set_ylabel("Level re the fundamental (dB)")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("50 % square, 997 Hz, 48 kHz;\nlargest line between the\n"
                 f"harmonics: {d['naive']['worst_db']:.1f} dB naive,\n{d['band-limited']['worst_db']:.1f} dB "
                 "band-limited", xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                 ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_why_blep.png", dpi=600)
    fig.savefig(LOCAL / "framework_why_blep.pdf")
    plt.close(fig)
    print("wrote framework_why_blep")


if __name__ == "__main__":
    main()
