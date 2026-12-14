"""Figures 6 and 7 of performance_review.md ("The FIR filters' arithmetic"), from the runs in
notes/framework/research_records/fir_speed (bench_medians.py): Figure 6, the time of one FIR output frame against the
FIR's length for the main variants, the minimum of the runs (the time undisturbed by other programs); Figure 7, the
speed FMA gives within each kernel, the same loop without and with FMA, the median over the runs of the ratio taken
within each run, with the smallest and largest as bars. Writes notes/framework/figures/performance_fir_kernels and
performance_fir_fma (.png and .pdf); run from the repository's root.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import LogFormatterMathtext

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench_medians import FMA_PAIRS, LENGTHS, paired, read_run, read_runs  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
FOLDER = Path("notes/framework/research_records/fir_speed")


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


def figure_with_panel(panel):
    width, height = 4.2, 3.24
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    return fig, ax, notes_ax


def legend_and_notes(ax, notes_ax, notes):
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)


def save(fig, stem):
    out = Path("notes/framework/figures") / stem
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("wrote", out.with_suffix(".png"), "and .pdf")


# (variant in the runs, label, colour, marker, dashed)
TIMES = [
    ("plain loop", "Plain loop", COLORS["grey_accent"], "o", True),
    ("AVX, 2 acc (engine)", "Engine's kernel (AVX, 2 accumulators)", COLORS["neutral"], "s", False),
    ("AVX-512+FMA, 4 acc", "AVX-512 with FMA, 4 accumulators", COLORS["purple_accent"], "v", False),
    ("fold + FMA, 4 acc", "Linear-phase fold, FMA (symmetric FIR)", COLORS["cool_accent"], "^", False),
    ("32 outputs/pass, no FMA", "32 outputs per pass, no FMA", COLORS["warm_accent"], "<", True),
    ("32 outputs/pass, FMA", "32 outputs per pass, FMA", COLORS["primary"], ">", False),
]
GAINS = {"FMA, dot product, 2 acc": ("Dot product, 2 accumulators", COLORS["neutral"], "s"),
         "FMA, dot product, 4 acc": ("Dot product, 4 accumulators", COLORS["brown_accent"], "D"),
         "FMA, dot product, 8 acc": ("Dot product, 8 accumulators", COLORS["teal_accent"], "o"),
         "FMA, 32 outputs per pass": ("32 outputs per pass", COLORS["primary"], ">")}


def main():
    files = sorted(FOLDER.glob("bench_run_*.txt"))
    runs = [read_run(f) for f in files]
    table = read_runs(FOLDER)
    configure_plot_style()

    fig, ax, notes_ax = figure_with_panel(2.3)
    for key, label, color, marker, dashed in TIMES:
        ys = [min(table[key][t]) for t in LENGTHS]
        ax.plot(LENGTHS, ys, marker=marker, markersize=4, color=color, linewidth=1.5,
                linestyle=(0, (5, 2)) if dashed else "-", label=label)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(20, 6000)
    ax.set_ylim(1, 10000)
    ax.set_xlabel(r"FIR length, $L$ (taps)")
    ax.set_ylabel(r"Time per output frame, $t_\mathrm{frame}$ (ns)")
    legend_and_notes(ax, notes_ax, [f"Minimum of {len(files)} runs; one channel,", "64-bit floats; Core i7-1185G7,",
                                    "MSVC 19.52 /O2."])
    save(fig, "performance_fir_kernels")

    fig, ax, notes_ax = figure_with_panel(2.0)
    for (a, b, name), shift in zip(FMA_PAIRS, (0.94, 0.98, 1.02, 1.06)):
        label, color, marker = GAINS[name]
        r = paired(runs, a, b)
        xs = [t * shift for t in LENGTHS]
        med = [r[t][0] for t in LENGTHS]
        lo = [r[t][0] - r[t][1] for t in LENGTHS]
        hi = [r[t][2] - r[t][0] for t in LENGTHS]
        ax.errorbar(xs, med, yerr=[lo, hi], marker=marker, markersize=4, color=color, linewidth=1.5, capsize=2,
                    elinewidth=0.8, label=label)
    ax.axhline(1.0, color=COLORS["annotation"], linewidth=1.5, linestyle=(0, (5, 2)), label="No gain")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(20, 6000)
    ax.set_ylim(0.5, 2.1)
    ax.set_xlabel(r"FIR length, $L$ (taps)")
    ax.set_ylabel("Speed with FMA / speed without")
    legend_and_notes(ax, notes_ax, [f"Median over {len(files)} runs of the ratio", "taken within each run; bars:",
                                    "smallest and largest. Points", "shifted sideways for legibility."])
    save(fig, "performance_fir_fma")


if __name__ == "__main__":
    main()
