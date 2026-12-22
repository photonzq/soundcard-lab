"""Figure 408 of plan Section 137, framework_cost_times: the times of Table 337 before and after the cost fixes on the
Linux test computer, as horizontal bars on a logarithmic axis, one pair per case, from the benchmark's outputs in
../../research_records/cost_fixes/local/ (engine_{before,after}_{1,2}.txt and gateway_...; cost_bench_run.sh). Each bar
is the mean of the two rounds' medians. The waveform readings are left out: their function did not change, and a kept
trace is not measured again at all. The PNG to ../../figures/, the PDF to ../../research_records/cost_fixes/local/.
No arguments.
"""
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "cost_fixes" / "local"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "grey_accent": "#6F6F6F", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}

# (label in the figure, the benchmark's line as it starts, the program)
CASES = [
    ("Readout A-weighting, 2 rows", "A-weighting: meas_spectrum, 2 rows", "gateway"),
    ("Readout A-weighting, 8 rows", "A-weighting: meas_spectrum, 8 rows", "gateway"),
    ("Harmonic fit, 1 channel, Hann", "fit: harmonics_measure, 1 channel, 1 s at 192 kHz, Hann", "engine"),
    ("Harmonic fit, 1 channel, periods", "fit: harmonics_measure, 1 channel, 1 s at 192 kHz, whole", "engine"),
    ("Harmonic fit, 8 channels, Hann", "fit: harmonics_measure, 8 channels", "engine"),
    ("Meters' per-frame fit", "meters: harmonics_basis", "engine"),
    ("FIR preview, responses only", "previews: filter_analysis without", "gateway"),
    ("FIR preview, with time responses", "previews: filter_analysis with the", "gateway"),
]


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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def median_ms(text, start):
    for line in text.splitlines():
        if line.startswith(start):
            return float(re.search(r"median\s+([0-9.]+) ms", line).group(1))
    raise SystemExit(f"no line starting {start!r}")


def times(tree):
    out = []
    for _, start, prog in CASES:
        vals = [median_ms((LOCAL / f"{prog}_{tree}_{r}.txt").read_text(encoding="utf-8"), start) for r in (1, 2)]
        out.append(float(np.mean(vals)))
    return np.array(out)


def main():
    configure_plot_style()
    before, after = times("before"), times("after")
    for (label, _, _), b, a in zip(CASES, before, after):
        print(f"{label:36s} {b:9.2f} {a:9.2f}  x{b / a:.2f}")
    width, height, panel = 4.2, 3.24, 1.3
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    y = np.arange(len(CASES))[::-1]
    ax.barh(y + 0.19, before, height=0.36, color=COLORS["grey_accent"], label="Before")
    ax.barh(y - 0.19, after, height=0.36, color=COLORS["primary"], label="After")
    ax.set_yticks(y)
    ax.set_yticklabels([c[0] for c in CASES])
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(5.0, 400.0)
    ax.set_xlabel("Time (ms)")
    notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                    borderpad=0.0)
    notes_ax.text(0.0, 0.80, "Linux test computer,\nmean of two rounds'\nmedians", transform=notes_ax.transAxes,
                  ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_cost_times"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    main()
