"""Figure 175 of framework_plan.md (Section 73): the time of one segment of the engine's spectrum (two channels,
HFT144D, latest segment only, no vector average) over its length N, against N, with pocketfft and with FFTW's estimated and
measured plans, the median of three runs of welchbench_fftw.cpp on the Linux computer
(research_records/fftw_build/fftw_engine). Writes notes/framework/figures/framework_fftw_segment (.png and .pdf); run
from the repository's root.
"""
import statistics
from pathlib import Path

import matplotlib.pyplot as plt

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
FOLDER = Path("notes/framework/research_records/fftw_build/fftw_engine")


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


def segment_times(stem):
    """{N: median ns per segment} over the runs of one kind, segments without the vector average."""
    runs = {}
    for f in sorted(FOLDER.glob(f"welch_{stem}_*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            p = line.split()
            if len(p) == 7 and p[0].isdigit() and p[2] == "0":
                runs.setdefault(int(p[0]), []).append(float(p[4]))
    return {n: statistics.median(v) for n, v in sorted(runs.items())}


def main():
    configure_plot_style()
    width, height, panel = 4.2, 3.24, 2.3
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    for stem, label, color, marker, dashed in [
            ("pocketfft", "pocketfft (before)", COLORS["neutral"], "s", False),
            ("fftw_estimated", "FFTW 3.3.10, estimated plans", COLORS["grey_accent"], "o", True),
            ("fftw_measured", "FFTW 3.3.10, measured plans", COLORS["primary"], ">", False)]:
        t = segment_times(stem)
        ax.plot(list(t), [v / n for n, v in t.items()], marker=marker, markersize=4, color=color, linewidth=1.5,
                linestyle=(0, (5, 2)) if dashed else "-", label=label)
    ax.set_xscale("log", base=2)
    ax.set_ylim(0, 30)
    ax.set_xlabel(r"Segment length, $N$")
    ax.set_ylabel(r"Time of one segment over its length, $t_\mathrm{seg}/N$ (ns)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["The engine's spectrum segment", "(welch_feed): two channels, HFT144D,", "latest segment only. Median of 3",
             "runs; Core i7-7567U, GCC 13.3 -O3."]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    out = Path("notes/framework/figures/framework_fftw_segment")
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("wrote", out.with_suffix(".png"), "and .pdf")


if __name__ == "__main__":
    main()
