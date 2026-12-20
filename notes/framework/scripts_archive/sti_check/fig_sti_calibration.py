"""Figure 313 of plan Section 106: the STI of AIJ benchmark A-21 against one offset added to every level, as a
calibration error would add it, with the STI without masking and threshold and the benchmark's published value. The
values are Table 249's, printed by sti_aij_a21.m (MATLAB R2026a speechTransmissionIndex on A-21's response and
levels); the published 0.311 is the value of two of A-21's three contributors
(https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html). Arguments: the PNG to write, the PDF to write.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}

# Table 249 (sti_aij_a21.m): offset of every level in dB, and the STI
OFFSETS = [-20, -10, -6, -3, 0, 3, 6, 10, 20, 30, 40]
STI = [0.2706, 0.3065, 0.3091, 0.3106, 0.3120, 0.3129, 0.3134, 0.3137, 0.3138, 0.3123, 0.3085]
STI_NO_AUDITORY = 0.3141   # Eq. 433 left out (sti_aij_a21.m)
STI_PUBLISHED = 0.311      # A-21, Hoshi and Okubo


def configure_plot_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight",
    })


def main() -> None:
    png, pdf = Path(sys.argv[1]), Path(sys.argv[2])
    configure_plot_style()
    panel = 1.9
    fig = plt.figure(figsize=(4.2 + panel, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, panel])
    notes_ax.axis("off")
    ax.plot(OFFSETS, STI, "o-", color=COLORS["primary"], linewidth=1.5, markersize=3.5,
            label="All levels shifted together")
    ax.axhline(STI_NO_AUDITORY, color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)),
               label="Masking and threshold left out")
    ax.axhline(STI_PUBLISHED, color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
               label="Published STI of A-21")
    ax.set_xlabel("Offset added to every level (dB)")
    ax.set_ylabel("STI")
    ax.set_xlim(-22, 42)
    ax.set_ylim(0.26, 0.325)
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["AIJ benchmark A-21,", "MATLAB R2026a", "speechTransmissionIndex.", "Offset 0: the benchmark's",
             "own levels."]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    fig.savefig(png, dpi=600)
    fig.savefig(pdf)
    plt.close(fig)
    print("wrote", png.name, "and", pdf.name)


if __name__ == "__main__":
    main()
