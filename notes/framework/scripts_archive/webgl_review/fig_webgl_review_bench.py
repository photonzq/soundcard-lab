"""Figures 1 and 2 of notes/framework/webgl_drawing_review.md, from webgl_review_bench.py's results (its JSON in
research_records/waterfall_webgl/local/, ignored): the median times of the spectrogram's draws before and after the
adopted changes (Figure 1), and the page's processor time while rows stream in (Figure 2).

Figure 1: for each kind of drawing (WebGL with the graphics processor, 2D with --disable-gpu) and each timed part, the
median over both rounds' samples (60 redraws, 14 of each other part), before and after, on a logarithmic time axis.
Figure 2: Edge's renderer and graphics processes together, in % of one processor core, over each round's 10 s of the
stream (30 messages a second, 93.75 rows a second); the bars the mean of the two rounds, the dots each round.

    python fig_webgl_review_bench.py [--json FILE]

Writes notes/framework/figures/webgl_review_times.png and webgl_review_stream.png (600 dpi, the note's figures) and the
PDFs beside the JSON (ignored).
"""
import argparse
import json
import statistics
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[1]
LOCAL = FRAMEWORK / "research_records" / "waterfall_webgl" / "local"
FIGURES = FRAMEWORK / "figures"

FONT_SIZE = 8.0
COLORS = {  # python_plotting_guide_to_AI.md, the exact palette
    "primary": "#385C9E",
    "neutral": "#4D4D4D",
    "warm_accent": "#9E403D",
    "annotation": "#767676",
    "text": "#272727",
    "axes": "#000000",
    "background": "#FFFFFF",
}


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


def create_figure_with_notes(panel_size, axes_size=(4.2, 3.24)):
    width, height = axes_size
    fig = plt.figure(figsize=(width + panel_size, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel_size])
    notes_ax.axis("off")
    return fig, ax, notes_ax


def add_notes(ax, notes_ax, lines, order=None):
    handles, labels = ax.get_legend_handles_labels()
    if order:  # the legend's entries in the order given by their labels
        handles, labels = zip(*sorted(zip(handles, labels), key=lambda hl: order.index(hl[1])))
    leg = notes_ax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                          borderpad=0.0)
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)


def export(fig, name):
    fig.savefig(FIGURES / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print("written", FIGURES / f"{name}.png")


PARTS = [("redraws", "Redraw, no new row"), ("newhighs", "New high"), ("resizes", "Time axis alone"),
         ("rebuilds", "Whole rebuild (control)")]
MODES = [("gpu", "WebGL"), ("processor", "2D")]


def pooled(d, tag, mode, key):
    return statistics.median([x for n in (0, 1) for x in d[f"{tag}_{mode}_{n}"]["parts"][key]])


def times_figure(d):
    fig, ax, notes_ax = create_figure_with_notes(1.9, axes_size=(4.2, 3.0))
    rows = []
    for mode, mname in MODES:
        for key, pname in PARTS:
            rows.append((f"{mname}: {pname}", pooled(d, "before", mode, key), pooled(d, "after", mode, key)))
    y = np.array([8 - i if i < 4 else 7 - i for i in range(len(rows))], dtype=float)  # a gap between the kinds
    for yi, (_, b, a) in zip(y, rows):
        ax.plot([a, b], [yi, yi], color=COLORS["annotation"], linewidth=1.0, zorder=1, label="_nolegend_")
    ax.scatter([r[1] for r in rows], y, s=22, facecolors="white", edgecolors=COLORS["neutral"], linewidths=1.2,
               zorder=2, label="Before the changes")
    ax.scatter([r[2] for r in rows], y, s=22, color=COLORS["primary"], zorder=3, label="After the changes")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(0.4, 400)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_ylim(-0.7, 8.7)
    ax.set_xlabel(r"Median time of the draw, $t$ (ms)")
    add_notes(ax, notes_ax, ["Medians of two rounds:", "60 redraws, 14 of each", "other step", "",
                             "4096 rows of 1025 bins,", "linear Auto; picture", "897 to 912 px wide", "",
                             "Headless Edge,", "1400 by 900 CSS px,", "pixel ratio 1"])
    export(fig, "webgl_review_times")


def stream_figure(d):
    fig, ax, notes_ax = create_figure_with_notes(1.9, axes_size=(3.4, 2.6))
    x = np.arange(len(MODES))
    w = 0.34
    for k, (tag, label, color, face) in enumerate([("before", "Before", COLORS["neutral"], "white"),
                                                   ("after", "After", COLORS["primary"], COLORS["primary"])]):
        vals = [[d[f"{tag}_{mode}_{n}"]["stream"]["page"] for n in (0, 1)] for mode, _ in MODES]
        xs = x + (k - 0.5) * w
        ax.bar(xs, [np.mean(v) for v in vals], width=w, color=face, edgecolor=color, linewidth=1.2, label=label)
        for xi, v in zip(xs, vals):
            ax.scatter([xi, xi], v, s=10, color=COLORS["warm_accent"], zorder=3,
                       label="Each round" if (k == 1 and xi == xs[0]) else "_nolegend_")
    ax.set_xticks(x)
    ax.set_xticklabels([m for _, m in MODES])
    ax.set_xlim(-0.6, 1.6)
    ax.set_ylim(0, 70)
    ax.set_ylabel("Processor time of the page (% of one core)")
    add_notes(ax, notes_ax, ["Edge's renderer and", "graphics processes;", "30 messages a second,",
                             "93.75 rows a second,", "10 s a round; bars the", "mean of the two rounds"],
              order=["Before", "After", "Each round"])
    export(fig, "webgl_review_stream")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(LOCAL / "webgl_review_bench.json"))
    args = ap.parse_args()
    d = json.loads(Path(args.json).read_text(encoding="utf-8"))
    configure_plot_style()
    times_figure(d)
    stream_figure(d)


if __name__ == "__main__":
    main()
