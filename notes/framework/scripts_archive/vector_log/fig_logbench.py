"""Figure 12 of performance_review.md, performance_logbench: the engine's dB conversion as written and in two
vectorised forms, ns a bin, for six builds. The times are those logbench.sh (g++ 13.3 and clang++ 18 on the Linux
computer, i7-7567U, one core) and logbench.ps1 (MSVC 19.52 on the Windows computer) printed for 2 x 32 769 bins on
28 December 2026, as the review's table quotes them; MSVC's ran on another processor and compare among themselves
only. The PNG to ../../figures/, the PDF to ../../research_records/waterfall_webgl/local/ (ignored). No arguments.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_webgl" / "local"

# The plotting guide's style (python_plotting_guide_to_AI.md, "Standard style").
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "grey_accent": "#6F6F6F",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}

# ns a bin for 2 x 32 769 bins: (build, ref, vector, portable); vector is the compiler's own vector log10 from a file
# built with fast-math, which clang did not use (its times are its scalar calls)
TIMES = [
    ("g++ -O3 (SSE2)", 10.57, 4.25, 8.99),
    ("g++ -O3 -mavx2", 10.43, 2.28, 7.27),
    ("clang++ -O3 (SSE2)", 10.59, 10.20, 4.63),
    ("clang++ -O3 -mavx2", 10.66, 10.03, 1.99),
    ("MSVC /O2 (SSE2)", 7.42, 5.20, 12.29),
    ("MSVC /O2 /arch:AVX2", 7.91, 3.04, 13.05),
]
SERIES = [("The engine's loop as written", COLORS["grey_accent"]),
          ("The compiler's vector log10 (fast-math file)", COLORS["primary"]),
          ("Portable log10 in plain C++ (fdlibm's)", COLORS["warm_accent"])]


def main():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight",
    })
    width, height, panel = 4.2, 3.24, 0.62
    fig = plt.figure(figsize=(width, height + panel), constrained_layout=True)
    ax, notes = fig.subplots(2, 1, height_ratios=[height, panel])
    notes.axis("off")
    n, bar = len(TIMES), 0.26
    y = np.arange(n)[::-1].astype(float)
    for k, (label, colour) in enumerate(SERIES):
        vals = [t[1 + k] for t in TIMES]
        ax.barh(y + (1 - k) * bar, vals, height=bar, color=colour, label=label, linewidth=0)
        for yy, v in zip(y + (1 - k) * bar, vals):
            ax.text(v + 0.15, yy, f"{v:.1f}", va="center", ha="left", color=COLORS["text"])
    ax.set_yticks(y)
    ax.set_yticklabels([t[0] for t in TIMES])
    ax.set_xlim(0, 15)
    ax.set_xlabel("Time a bin (ns)")
    notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                 borderpad=0.0, ncol=1)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "performance_logbench"
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print("wrote", FIG / f"{name}.png")


main()
