"""Figure 291 of plan Section 102: one snapshot's lock-in statistics before and after the blocks, from the outputs of
opt_bench_lockin.sh (lockin_<tree>_<round>.txt, trees before and after, rounds 1 and 2): the mean of the two rounds'
medians for each case, as horizontal bars on a logarithmic axis. Also prints every case's rounds, so that the plan's
Table 243 can be checked against them. Arguments: the outputs' folder, the PNG to write, the PDF to write.
"""
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import LogFormatterMathtext  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "grey_accent": "#6F6F6F", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}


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


LINE = re.compile(r"^(\S.*?)\s+median\s+([\d.]+) ms\s+\(min\s+([\d.]+), (\d+) runs\)")

CASES = [
    ("2^20 outputs, 8 demodulators: one snapshot's statistics", "Eight demodulators,\na million outputs each"),
    ("2^20 outputs, 1 demodulator: one snapshot's statistics", "One demodulator,\na million outputs"),
    ("defaults: 3000 outputs, 8 demodulators: one snapshot's statistics", "Eight demodulators,\nthe defaults' window"),
]


def main() -> None:
    folder, png, pdf = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    t = {}
    for tree in ("before", "after"):
        for rnd in (1, 2):
            for line in (folder / f"lockin_{tree}_{rnd}.txt").read_text(encoding="utf-8").splitlines():
                m = LINE.match(line)
                if m:
                    t.setdefault((m.group(1), tree), []).append(float(m.group(2)))
    for (name, tree), v in sorted(t.items()):
        print(f"{tree:6s} {name:70s} {' / '.join(f'{x:.4f}' for x in v)}  mean {np.mean(v):.4f} ms")
    configure_plot_style()
    before = np.array([np.mean(t[(n, "before")]) for n, _ in CASES])
    after = np.array([np.mean(t[(n, "after")]) for n, _ in CASES])
    panel = 1.5
    fig = plt.figure(figsize=(4.2 + panel, 2.4), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, panel])
    notes_ax.axis("off")
    y = np.arange(len(CASES))[::-1]
    h = 0.38
    lo = 1e-3  # the axis's left end, ms; a bar's width is its end minus its start
    ax.barh(y + h / 2, before - lo, height=h, left=lo, color=COLORS["grey_accent"], label="two passes, before")
    ax.barh(y - h / 2, after - lo, height=h, left=lo, color=COLORS["primary"], label="blocks, after")
    ax.set_yticks(y, [lab for _, lab in CASES])
    ax.set_xscale("log")
    ax.set_xlim(lo, 100.0)
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel("One snapshot's statistics on the Linux test machine (ms)")
    ax.set_ylim(-0.7, len(CASES) - 0.3)
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes_ax.annotate("\n".join(["Mean of two rounds'", "medians; ten snapshots", "a second"]), xy=(0.0, 0.0),
                      xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top", linespacing=1.5)
    fig.savefig(png, dpi=600)
    fig.savefig(pdf)
    plt.close(fig)
    print("wrote", png.name, "and", pdf.name)


if __name__ == "__main__":
    main()
