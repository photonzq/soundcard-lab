"""Figure 398 of plan Section 133, framework_harmonic_budget: the harmonics a frame the render thread could play at
192 kHz on the Linux test computer, 5.21 us over the time a harmonic takes (Eq. 513), for one Horner chain as built and
for 2, 4 and 8 interleaved chains (Eq. 514), built as the engine is (SSE2) and with AVX2 and FMA; beside them what one
source at the cap, two sources at the cap and one 50 Hz wave ask for. Input: harmonic_bench.cpp's two outputs in
../../research_records/harmonic_playback/local/ (bench_sse2.txt, bench_avx2.txt); the time a harmonic takes is the
mean over K = 864, 1728 and 2047. The PNG to ../../figures/, the PDF beside the inputs. No arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "harmonic_playback" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
          "purple_accent": "#6B5B95"}
FRAME_NS = 1e9 / 192000.0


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
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] in ("chain", "chains"):
            name = parts[0] + " " + parts[1]
            out.setdefault(name, []).append(float(parts[3]))
    return {k: float(np.mean(v)) for k, v in out.items()}


def main():
    configure_plot_style()
    sse, avx = read(LOCAL / "bench_sse2.txt"), read(LOCAL / "bench_avx2.txt")
    names = ["chain 1", "chains 2", "chains 4", "chains 8"]
    labels = ["1 chain\n(as built)", "2 chains", "4 chains", "8 chains"]
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    x = np.arange(len(names))
    ax.bar(x - 0.18, [FRAME_NS / sse[n] for n in names], width=0.36, color=COLORS["primary"],
           label="SSE2, as the engine\nis built")
    ax.bar(x + 0.18, [FRAME_NS / avx[n] for n in names], width=0.36, color=COLORS["cool_accent"],
           label="AVX2 and FMA")
    for y, col, lab, ls in ((1728, COLORS["neutral"], "One 50 Hz wave", (0, (1.5, 1.5))),
                            (2047, COLORS["warm_accent"], "One source at the cap", (0, (5, 2))),
                            (4094, COLORS["purple_accent"], "Two sources at the cap", "-")):
        ax.axhline(y, color=col, linewidth=1.5, linestyle=ls, label=lab)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlim(-0.6, len(names) - 0.4)
    ax.set_ylim(0, 6000)
    ax.set_ylabel("Harmonics a frame at 192 kHz")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = ["5.21 \u00b5s a frame over the", "time a harmonic takes,", "the mean of K = 864,", "1728 and 2047; the",
             "Linux test computer,", "nothing else rendered."]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    name = "framework_harmonic_budget"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name, {n: round(FRAME_NS / sse[n]) for n in names}, {n: round(FRAME_NS / avx[n]) for n in names})


if __name__ == "__main__":
    main()
