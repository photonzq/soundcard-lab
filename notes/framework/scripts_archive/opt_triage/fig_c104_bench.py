"""Figure 306 of plan Section 104: the time to feed the frames before and after, from the outputs of c104_nuc_run.sh
(engine_<tree>_<round>.txt and gateway_<tree>_<round>.txt, trees before and after, rounds 1 and 2): the mean of the
two rounds' best times for each case, as horizontal bars on a logarithmic axis. Also prints every case's rounds and
the ratio, so that the plan's Table 244 can be checked against them. Arguments: the outputs' folder, the PNG to write,
the PDF to write.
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


LINE = re.compile(r"^(\S.*?)\s+best\s+([\d.]+) ms for (\d+) s")

# (the benchmark's name of the case, its label in the figure), in the order of Table 244
CASES = [
    ("C1/C2 latest frame, 1024 points, 96.875 %, 8 ch, 192 kHz", "Latest frame,\n1024 points"),
    ("C1/C2 latest frame, 8192 points, 96.875 %, 8 ch, 192 kHz", "Latest frame,\n8192 points"),
    ("C4 rejection, 8192 points, 96.875 %, no clipped sample", "Overload rejection,\nnone clipped"),
    ("C4 rejection, 8192 points, 96.875 %, a clip every 50 000", "Overload rejection,\na clip every 50 000"),
    ("C4 scope history, 48 kHz, 2 channels, adds of 1/30 s", "History, two channels\nat 48 kHz, adds of 1/30 s"),
    ("C4 scope history, 192 kHz, 8 channels, adds of 1/30 s", "History, eight channels\nat 192 kHz, adds of 1/30 s"),
    ("C4 scope history, 48 kHz, 2 channels, adds of 10 ms", "History, two channels\nat 48 kHz, adds of 10 ms"),
    ("C4 scope history, 192 kHz, 8 channels, adds of 10 ms", "History, eight channels\nat 192 kHz, adds of 10 ms"),
]


def main() -> None:
    folder, png, pdf = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    t = {}
    for part in ("engine", "gateway"):
        for tree in ("before", "after"):
            for rnd in (1, 2):
                for line in (folder / f"{part}_{tree}_{rnd}.txt").read_text(encoding="utf-8").splitlines():
                    m = LINE.match(line)
                    if m:
                        t.setdefault((m.group(1), tree), []).append(float(m.group(2)))
    for name, _ in CASES:
        b, a = t[(name, "before")], t[(name, "after")]
        print(f"{name:58s} before {' / '.join(f'{x:.3f}' for x in b)} mean {np.mean(b):.3f}; "
              f"after {' / '.join(f'{x:.3f}' for x in a)} mean {np.mean(a):.3f}; ratio {np.mean(b) / np.mean(a):.2f}")
    configure_plot_style()
    before = np.array([np.mean(t[(n, "before")]) for n, _ in CASES])
    after = np.array([np.mean(t[(n, "after")]) for n, _ in CASES])
    panel = 1.5
    fig = plt.figure(figsize=(4.2 + panel, 4.2), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, panel])
    notes_ax.axis("off")
    y = np.arange(len(CASES))[::-1]
    h = 0.38
    lo = 0.1  # the axis's left end, ms; a bar's width is its end minus its start
    ax.barh(y + h / 2, before - lo, height=h, left=lo, color=COLORS["grey_accent"], label="before")
    ax.barh(y - h / 2, after - lo, height=h, left=lo, color=COLORS["primary"], label="after")
    ax.set_yticks(y, [lab for _, lab in CASES])
    ax.set_xscale("log")
    ax.set_xlim(lo, 3000.0)
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel("Time to feed the frames on the Linux test machine (ms)")
    ax.set_ylim(-0.7, len(CASES) - 0.3)
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["Mean of two rounds'", "best of three runs.", "Spectrum: 5 s of eight", "channels at 192 kHz,",
             "96.875 % overlap.", "History: 10 s, 2.2 s kept."]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    fig.savefig(png, dpi=600)
    fig.savefig(pdf)
    plt.close(fig)
    print("wrote", png.name, "and", pdf.name)


if __name__ == "__main__":
    main()
