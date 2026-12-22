"""Figure 400 of plan Section 133.4, framework_harmonic_render: the render thread's time for the harmonic playback as a
share of real time at 192 kHz, before the fix and as built, on the Linux test computer (which uses the AVX2 and FMA
copy), for one square at 100 Hz, one at 30 Hz and two at 30 Hz; 100 % is where the thread no longer keeps up, before
anything else it renders. Input: render_bench.cpp's outputs before and after, in
../../research_records/harmonic_playback/local/ (render_before.txt, render_after.txt): seconds for 2 s of output. The
PNG to ../../figures/, the PDF beside the inputs. No arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "harmonic_playback" / "local"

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
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": False, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def read(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if " s for 2 s" in line:
            rows.append(float(line.split(" s for 2 s")[0].split()[-1]))
    return rows


def main():
    configure_plot_style()
    before, after = read(LOCAL / "render_before.txt"), read(LOCAL / "render_after.txt")
    labels = ["One square\nat 100 Hz", "One square\nat 30 Hz", "Two squares\nat 30 Hz"]
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    x = np.arange(len(labels))
    ax.bar(x - 0.18, [100 * t / 2.0 for t in before], width=0.36, color=COLORS["warm_accent"], label="Before the fix")
    ax.bar(x + 0.18, [100 * t / 2.0 for t in after], width=0.36, color=COLORS["primary"], label="As built")
    ax.axhline(100.0, color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)), label="Real time")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 300)
    ax.set_ylabel("Render time, share of real time (%)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = ["192 kHz, blocks of 480", "frames, 2 s of output;", "the Linux test computer,",
             "AVX2 and FMA copy;", "two squares: 4094", "harmonics before,", "2046 with the budget."]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    name = "framework_harmonic_render"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name, before, after)


if __name__ == "__main__":
    main()
