"""Figure of the plan's section on the cross-spectrum's accumulation in vector instructions (framework_plan.md,
Section 182): the time of one bin's accumulation against the transform length N, for the plain loop (the scalar kind)
and the SSE2 and AVX kinds of vk_xspec_accumulate, on the laptop (Windows, MSVC) and the Linux test computer (GCC).

The values are those that `simd_checks --time` printed for the code of commit 6d6066c8 (engine/diagnostics/
simd_checks.cpp, timing(): the median of 7 runs, each run the mean of max(8, 10^7 / bins) calls on the same arrays,
averaging with w = 0.25, not the first segment), copied here by hand from its output:
  laptop, second run: the build of 6d6066c8 as build_checks_windows.cmd made it (Intel Core i7-1185G7, Windows 11,
      MSVC 19.52, preset msvc-release), its log's lines "cross-spectrum accumulation, N = ...";
  laptop, first run: the same code built before the comments were rewrapped, the same lines;
  Linux: linux_checks_run.sh linux (Intel Core i7-7567U, GCC 13.3, preset linux-release), linux-simd-time.log.
The PNG goes into figures/, the PDF into the git-ignored research_records/xspec_simd/local/.
Run:  python fig_xspec_simd_time.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "xspec_simd" / "local"
NAME = "framework_xspec_simd_time"

FONT_SIZE = 8.0
COLORS = {  # the plotting guide's palette
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}
LINEWIDTH = 1.5

N = [1024, 4096, 16384, 65536, 262144]
# ns per bin, as simd_checks --time printed them (see the docstring for each run's source)
LAPTOP_2 = {"scalar": [3.966, 3.679, 4.366, 4.456, 4.787],
            "SSE2": [2.955, 1.891, 1.975, 3.673, 2.673],
            "AVX": [1.642, 1.672, 1.469, 2.340, 2.474]}
LAPTOP_1 = {"scalar": [3.511, 3.017, 2.983, 3.112, 3.199],
            "SSE2": [1.771, 1.564, 1.734, 1.800, 1.907],
            "AVX": [1.072, 1.018, 1.091, 1.631, 1.617]}
LINUX = {"scalar": [3.465, 3.496, 3.618, 3.724, 4.112],
         "SSE2": [2.270, 2.433, 2.713, 2.745, 3.208],
         "AVX": [1.691, 1.749, 2.106, 2.152, 2.745]}
KIND_COLOR = {"scalar": COLORS["neutral"], "SSE2": COLORS["primary"], "AVX": COLORS["warm_accent"]}
KIND_LABEL = {"scalar": "Plain loop (scalar kind)", "SSE2": "SSE2 kind, two bins", "AVX": "AVX kind, four bins"}


def configure():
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
    configure()
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    for kind in ("scalar", "SSE2", "AVX"):
        c = KIND_COLOR[kind]
        ax.plot(N, LAPTOP_2[kind], color=c, linewidth=LINEWIDTH, marker="o", markersize=3.5)
        ax.plot(N, LAPTOP_1[kind], color=c, linestyle="none", marker="o", markersize=3.5,
                markerfacecolor="white", markeredgewidth=1.0)
        ax.plot(N, LINUX[kind], color=c, linewidth=LINEWIDTH, linestyle=(0, (5, 2)), marker="s", markersize=3.2)
    ax.set_xscale("log", base=2)
    ax.set_xticks(N)
    ax.set_xticklabels([rf"$2^{{{n.bit_length() - 1}}}$" for n in N])
    ax.minorticks_off()
    ax.set_xlim(700, 380000)
    ax.set_ylim(0, 5.2)
    ax.set_xlabel(r"Transform length, $N$ (points)")
    ax.set_ylabel(r"Time per bin, $t_\mathrm{bin}$ (ns)")
    handles = [Line2D([], [], color=KIND_COLOR[k], linewidth=LINEWIDTH) for k in ("scalar", "SSE2", "AVX")]
    labels = [KIND_LABEL[k] for k in ("scalar", "SSE2", "AVX")]
    grey = COLORS["annotation"]
    handles += [Line2D([], [], color=grey, linewidth=LINEWIDTH, marker="o", markersize=3.5),
                Line2D([], [], color=grey, linestyle="none", marker="o", markersize=3.5, markerfacecolor="white",
                       markeredgewidth=1.0),
                Line2D([], [], color=grey, linewidth=LINEWIDTH, linestyle=(0, (5, 2)), marker="s", markersize=3.2)]
    labels += ["Laptop, MSVC, the build\nas committed", "Laptop, MSVC, an earlier\nbuild of the same code",
               "Linux test computer, GCC"]
    leg = notes_ax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                          borderpad=0.0, handlelength=2.6)
    notes = ["Median of seven runs of each call,",
             "averaging, the same arrays each call",
             "Laptop: Intel Core i7-1185G7",
             "Linux: Intel Core i7-7567U"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{NAME}.png", dpi=600)
    fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(fig)
    print(NAME)


if __name__ == "__main__":
    main()
