"""The before-and-after benchmark of performance_review.md, "Suggested optimizations": reads the outputs opt_bench.sh
wrote (engine_<tree>_<round>.txt and gateway_<tree>_<round>.txt, trees before and after, rounds 1 and 2), prints every
case with its two rounds' medians per tree, their mean, the ratio and whether the outputs' hashes agree, and draws the
fixed cases' times before and after as horizontal bars on a logarithmic axis. Arguments: the folder of the outputs, the
PNG to write, the PDF to write (the PDF stays out of the repository).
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
COLORS = {
    "primary": "#385C9E",
    "neutral": "#4D4D4D",
    "grey_accent": "#6F6F6F",
    "text": "#272727",
    "axes": "#000000",
    "background": "#FFFFFF",
}


def configure_plot_style() -> None:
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


# a case's name is padded to 44 characters but may be longer
LINE = re.compile(r"^(\S.*?)\s+median\s+([\d.]+) ms\s+\(min\s+([\d.]+), (\d+) runs\)\s+hash ([0-9a-f]{16})")


def read(folder: Path, kind: str, tree: str) -> dict:
    out = {}
    for rnd in (1, 2):
        for line in (folder / f"{kind}_{tree}_{rnd}.txt").read_text(encoding="utf-8").splitlines():
            m = LINE.match(line)
            if m:
                out.setdefault(m.group(1).strip(), []).append((float(m.group(2)), m.group(5)))
    return out


# the fixed cases drawn, in the note's order: the benchmark's name and the figure's label
DRAWN = [
    ("C9  meas_peak_frequency silence 10 s 192 kHz", "C9: silence, 10 s at 192 kHz"),
    ("C10 meas_peak_frequency tone 10 s 192 kHz", "C10: a tone, 10 s at 192 kHz"),
    ("C13 gf_prepare 1 Hz square 192 kHz 4095 taps", "C13: preparing a filtered 1 Hz square"),
    ("C14 render filtered 100 Hz square 192 kHz 10 s", "C14: 10 s of 100 Hz at 192 kHz"),
    ("C14 render filtered 1 kHz square 192 kHz 10 s", "C14: 10 s of 1 kHz at 192 kHz"),
    ("C14 render filtered 100 Hz square 48 kHz 10 s", "C14: 10 s of 100 Hz at 48 kHz"),
    ("C21 vector segment 524288 x 2", "C21: a vector segment, 2 channels"),
    ("C21 vector segment 524288 x 8", "C21: a vector segment, 8 channels"),
    ("C22 welch_correlation plain 524288", "C22: the plain correlation"),
    ("C22 welch_correlation PHAT 524288", "C22: the correlation with PHAT"),
    ("C23 sweep_power_spectrum 10 x 960000", "C23: ten 5 s blocks at 192 kHz"),
]


def main() -> None:
    folder, png, pdf = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    data = {}
    for kind in ("engine", "gateway"):
        for tree in ("before", "after"):
            for name, runs in read(folder, kind, tree).items():
                data.setdefault(name, {})[tree] = runs
    print(f"{'case':46s} {'before (2 rounds)':>22s} {'after (2 rounds)':>22s} {'ratio':>7s}  output")
    for name, d in data.items():
        b, a = d.get("before", []), d.get("after", [])
        mb = np.mean([t for t, _ in b]) if b else float("nan")
        ma = np.mean([t for t, _ in a]) if a else float("nan")
        hb = {h for _, h in b}
        ha = {h for _, h in a}
        same = "same" if hb == ha and len(hb) == 1 else f"before {sorted(hb)} after {sorted(ha)}"
        rb = " / ".join(f"{t:.3f}" for t, _ in b)
        ra = " / ".join(f"{t:.3f}" for t, _ in a)
        print(f"{name:46s} {rb:>22s} {ra:>22s} {mb / ma:7.2f}  {same}")

    configure_plot_style()
    labels = [lab for _, lab in DRAWN]
    before = np.array([np.mean([t for t, _ in data[n]["before"]]) for n, _ in DRAWN])
    after = np.array([np.mean([t for t, _ in data[n]["after"]]) for n, _ in DRAWN])
    # the plot and, to its right, a panel for the legend and the notes (the legend would cover bars inside)
    panel = 1.5
    fig = plt.figure(figsize=(4.2 + panel, 3.6), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, panel])
    notes_ax.axis("off")
    y = np.arange(len(DRAWN))[::-1]
    h = 0.38
    # bars from the axis's 1 ms to each time (a bar's width is its end minus its start)
    ax.barh(y + h / 2, before - 1.0, height=h, left=1.0, color=COLORS["grey_accent"], label="main")
    ax.barh(y - h / 2, after - 1.0, height=h, left=1.0, color=COLORS["primary"], label="with the fixes")
    ax.set_yticks(y, labels)
    ax.set_xscale("log")
    ax.set_xlim(1.0, 2e4)
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel("Time on the Linux computer (ms)")
    ax.set_ylim(-0.7, len(DRAWN) - 0.3)
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes_ax.annotate("\n".join(["Mean of two rounds'", "medians", "", "Output identical", "before and after", "in every case"]),
                      xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                      linespacing=1.5)
    fig.savefig(png, dpi=600)
    fig.savefig(pdf)
    plt.close(fig)
    print("wrote", png.name, "and", pdf.name)


if __name__ == "__main__":
    main()
