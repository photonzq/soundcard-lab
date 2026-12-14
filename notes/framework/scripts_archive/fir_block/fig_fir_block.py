"""Figure 172 of plan Section 71: the time of one FIR output frame against the FIR's length, as the engine's own
`simd_checks --time` measured it on (a) the development laptop under Windows and (b) the Linux test computer: the plain
loop and plan Section 64's AVX kernel (one output at a time), and the block kernels of Section 71 (SSE2, AVX, AVX with
FMA, over blocks of 256 frames); the minimum of the runs in notes/framework/research_records/fir_block and its folder
linux (timing_summary.py). Writes notes/framework/figures/framework_fir_block (.png and .pdf); run from the repository's
root.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import LogFormatterMathtext

sys.path.insert(0, str(Path(__file__).resolve().parent))
from timing_summary import LENGTHS, read_run  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "grey_accent": "#6F6F6F", "text": "#272727", "axes": "#000000",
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
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


# (kernel in the runs, label, colour, marker, dashed)
SERIES = [
    ("dot scalar", "Plain loop, one output at a time", COLORS["grey_accent"], "o", True),
    ("dot AVX", "Section 64: AVX, one output at a time", COLORS["neutral"], "s", False),
    ("block SSE2", "Block, SSE2 (16 outputs per pass)", COLORS["cool_accent"], "^", False),
    ("block AVX", "Block, AVX (32 outputs per pass)", COLORS["warm_accent"], "<", True),
    ("block AVX with FMA", "Block, AVX with FMA (chosen on both)", COLORS["primary"], ">", False),
]
PANELS = [("notes/framework/research_records/fir_block", "(a) Laptop, Core i7-1185G7, Windows, MSVC 19.52"),
          ("notes/framework/research_records/fir_block/linux", "(b) Linux computer, Core i7-7567U, GCC 13.3")]


def main():
    configure_plot_style()
    fig = plt.figure(figsize=(3.4 * 2 + 2.2, 3.0), constrained_layout=True)
    axes = fig.subplots(1, 3, width_ratios=[3.4, 3.4, 2.2])
    notes_ax = axes[2]
    notes_ax.axis("off")
    counts = []
    for ax, (folder, title) in zip(axes[:2], PANELS):
        runs = [read_run(f) for f in sorted(Path(folder).glob("simd_time_run_*.txt"))]
        counts.append(len(runs))
        for key, label, color, marker, dashed in SERIES:
            ys = [min(r[(key, t)] for r in runs if (key, t) in r) for t in LENGTHS]
            ax.plot(LENGTHS, ys, marker=marker, markersize=4, color=color, linewidth=1.5,
                    linestyle=(0, (5, 2)) if dashed else "-", label=label)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.xaxis.set_major_formatter(LogFormatterMathtext())
        ax.yaxis.set_major_formatter(LogFormatterMathtext())
        ax.set_xlim(20, 6000)
        ax.set_ylim(1, 10000)
        ax.set_xlabel(r"FIR length, $L$ (taps)")
        ax.set_title(title, loc="left")
    axes[0].set_ylabel(r"Time per output frame, $t_\mathrm{frame}$ (ns)")
    leg = notes_ax.legend(*axes[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    runs = f"{counts[0]} runs on each" if counts[0] == counts[1] else f"{counts[0]} and {counts[1]} runs"
    notes = [f"Minimum of {runs}", "of simd_checks --time; one", "channel, 64-bit floats,", "blocks of 256 frames."]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    out = Path("notes/framework/figures/framework_fir_block")
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("wrote", out.with_suffix(".png"), "and .pdf")


if __name__ == "__main__":
    main()
