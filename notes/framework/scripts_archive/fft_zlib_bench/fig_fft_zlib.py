"""Figures 8 and 9 of performance_review.md ("The FFT engines and zlib on the Linux computer"), from the runs in
notes/framework/research_records/fft_zlib_bench: Figure 8, the time of one real transform over N log2 N against the
length N for each FFT engine, the median of the runs (fft_summary.py); Figure 9, the mean coded size of a persistence
picture against the time to code it, for the default case (32 traces, 2 ms): each library after the zero-run coding
(the time the zero-run coding's plus the library's, what the gateway would pay), zlib on the raw picture as the earlier
comparison, and the zero-run coding alone, the median of the runs (comp_summary.py; every level and input is in the
review's table and in comp_summary.txt). Writes notes/framework/figures/performance_fft_engines and
performance_picture_coding (.png and .pdf); run from the repository's root.
"""
import statistics
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import LogFormatterMathtext

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comp_summary  # noqa: E402
import fft_summary  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
FOLDER = Path("notes/framework/research_records/fft_zlib_bench")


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


# (engine in the runs, label, colour, marker, dashed)
ENGINES = [
    ("pocketfft", "pocketfft, as the engine calls it", COLORS["neutral"], "s", False),
    ("pocketfft, no reordering", "pocketfft without the reordering", COLORS["grey_accent"], "o", True),
    ("FFTW 3.3.10", "FFTW 3.3.10", COLORS["primary"], ">", False),
    ("PFFFT", "PFFFT (double, AVX)", COLORS["cool_accent"], "^", False),
    ("MKL 2025.0", "MKL 2025.0", COLORS["purple_accent"], "v", False),
    ("KissFFT", "KissFFT", COLORS["brown_accent"], "D", True),
]

# (library in the runs, input, label, colour, marker, dashed, offsets of the first and last level labels in points)
CODERS = [
    ("zlib 1.3", "raw", "zlib 1.3, raw picture", COLORS["grey_accent"], "s", True, ((4, 3), (4, 3))),
    ("zlib 1.3", "zero-run", "zlib 1.3", COLORS["neutral"], "s", False, ((-10, 2), (4, -10))),
    ("zlib-ng 2.2.4", "zero-run", "zlib-ng 2.2.4", COLORS["primary"], ">", False, ((4, 3), (4, 3))),
    ("libdeflate 1.22", "zero-run", "libdeflate 1.22", COLORS["cool_accent"], "^", False, ((-3, -10), (-3, -10))),
    ("brotli 1.2.0", "zero-run", "brotli 1.2.0", COLORS["purple_accent"], "v", False, ((-9, 4), (3, -11))),
    ("zstd 1.5.7", "zero-run", "zstd 1.5.7 (no browser decoder)", COLORS["teal_accent"], "o", True, ((-9, -9), (-9, -9))),
    ("LZ4 1.9.4", "zero-run", "LZ4 1.9.4 (no browser decoder)", COLORS["brown_accent"], "D", True, ((4, 3), (4, 3))),
]


def main():
    configure_plot_style()

    _, table, _ = fft_summary.read_runs(FOLDER)
    n_runs = min(len(v) for v in table.values())
    lengths = sorted({k[0] for k in table})
    fig, ax, notes_ax = figure_with_panel(2.4)
    for key, label, color, marker, dashed in ENGINES:
        ns = [n for n in lengths if (n, key) in table]
        ys = [statistics.median(table[(n, key)]) / (n * (n.bit_length() - 1)) for n in ns]
        ax.plot(ns, ys, marker=marker, markersize=3.5, color=color, linewidth=1.5,
                linestyle=(0, (5, 2)) if dashed else "-", label=label)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel(r"Transform length, $N$")
    ax.set_ylabel(r"Time over $N\log_2 N$, $t/(N\log_2 N)$ (ns)")
    legend_and_notes(ax, notes_ax, [f"Median of {n_runs} runs; one real", "forward transform of 64-bit",
                                    "floats, one thread; Core i7-7567U,", "GCC 13.3 -O3."])
    save(fig, "performance_fft_engines")

    _, rows = comp_summary.read_runs(FOLDER)
    med = comp_summary.medians(rows)
    case = "records32_2ms"
    fig, ax, notes_ax = figure_with_panel(2.4)
    zr = med[(case, "zero-run", "-", "raw")]
    for lib, inp, label, color, marker, dashed, offsets in CODERS:
        extra = zr["code"] if inp == "zero-run" else 0.0
        pts = sorted((m["code"] + extra, m["bytes"] / 1000.0, k[2]) for k, m in med.items()
                     if k[0] == case and k[1] == lib and k[3] == inp)
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker=marker, markersize=4, color=color, linewidth=1.5,
                linestyle=(0, (5, 2)) if dashed else "-", markerfacecolor="white" if inp == "raw" else color,
                label=label)
        if len(pts) > 1:  # the first and last level of each line
            for (x, y, level), offset in zip((pts[0], pts[-1]), offsets):
                ax.annotate(level, (x, y), xytext=offset, textcoords="offset points", fontsize=6.5, color=color)
    # the zero-run coding alone lies far above the others: an arrow at its time points up out of the axes
    top = 30.0
    ax.annotate(f"Zero-run coding alone (gateway):\n{zr['bytes'] / 1000.0:.1f} kB in {zr['code']:.3f} ms",
                xy=(zr["code"], top), xytext=(zr["code"], 26.5), color=COLORS["warm_accent"], ha="left",
                va="center", arrowprops={"arrowstyle": "-|>", "color": COLORS["warm_accent"], "linewidth": 1.0,
                                         "relpos": (0.0, 1.0)})
    ax.set_ylim(14.0, top)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel(r"Time to code one picture, $t_\mathrm{code}$ (ms)")
    ax.set_xlim(0.08, 20)
    ax.set_ylabel(r"Mean coded picture, $S$ (kB)")
    legend_and_notes(ax, notes_ax, ["After the zero-run coding unless", "marked; time includes the zero-run",
                                    "coding. Levels from the left: 1, 4,", "6, 9 (libdeflate also 12; brotli 1, 4,",
                                    "6; zstd 1, 3). 32 traces, 2 ms:", "12 pictures of 511.6 kB, 8.7 % lit.",
                                    "Median of 3 runs; Core i7-7567U,", "GCC 13.3 -O3."])
    save(fig, "performance_picture_coding")


if __name__ == "__main__":
    main()
