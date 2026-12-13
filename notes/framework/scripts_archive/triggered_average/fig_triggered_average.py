"""Figures of the plan's section on the triggered averages (framework_plan.md, Section 52).

Flow diagrams with flow_style.py (the layout check must pass; no numbers in the diagrams):
  framework_tavg_engine: the records of every trigger, resampled and averaged in the engine (chosen).
  framework_tavg_page: the published traces averaged in the page (rejected).
Plot (the plotting guide's style):
  framework_tavg_alignment: the gain of the average's alignment against frequency: the windowed sinc of
    scope_average.cpp at its worst shift, against alignment to the nearest whole frame,
    whose random errors of up to half a frame give sin(pi f) / (pi f); the values at fs/4, 0.40 fs and 0.45 fs printed.

Run:  python fig_triggered_average.py
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
LW = 1.5

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "cap": ("Capture", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "eng": ("Engine", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["neutral"], "#FFFFFF", "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or traces",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Trigger times",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def engine():
    d = Diagram(cols=5, rows=2, verdict="Chosen: every trigger's record resampled and averaged in the engine",
                verdict_kind="good", **GRID)
    d.block("cap", 0, 0, "Input ring", ["every frame", "of the stream"], role="cap")
    d.block("trig", 1, 1, "Trigger", ["every trigger", "that does not", "overlap"], role="eng")
    d.block("rec", 1, 0, "Record", ["the span and", "a margin,", "from the ring"], role="eng")
    d.block("res", 2, 0, "Resample", ["to the trigger's", "own time"], role="eng")
    d.block("avg", 3, 0, "Average", ["linear or", "exponential"], role="eng")
    d.block("view", 4, 0, "Scope", ["the average,", "reduced to", "pixels"], role="page")
    d.block("full", 4, 1, "Measurements", ["the average", "at full rate"], role="gw")
    d.link("cap", "rec")
    d.link("cap", "trig", sa="b", sb="l", kind="control")
    d.link("trig", "rec", sa="t", sb="b", kind="control")
    d.link("rec", "res")
    d.link("res", "avg")
    d.link("avg", "view")
    d.link("avg", "full", sa="b", sb="l")
    return d


def page():
    d = Diagram(cols=5, rows=1, verdict="Rejected: the published traces averaged in the page",
                verdict_kind="bad", **dict(GRID, legend_rows=2, legend_ncol=3))
    d.block("cap", 0, 0, "Input ring", ["every frame"], role="cap")
    d.block("tr", 1, 0, "Scope trace", ["the newest", "of each poll"], role="eng")
    d.block("px", 2, 0, "Pixels", ["pairs of", "minimum and", "maximum"], role="gw")
    d.block("avg", 3, 0, "Average", ["of what", "arrives,", "unaligned"], role="page")
    d.link("cap", "tr")
    d.link("tr", "px")
    d.link("px", "avg")
    return d


DIAGRAMS = {"framework_tavg_engine": engine, "framework_tavg_page": page}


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


def gain(f, mu, H=16, beta=7.0):
    """|sum_j h(j - mu) exp(i 2 pi f (j - mu))| for the taps of scope_average.cpp."""
    j = np.arange(-H + 1, H + 1)
    x = j - mu
    w = np.i0(beta * np.sqrt(np.clip(1 - (x / H) ** 2, 0, None))) / np.i0(beta)
    h = np.sinc(x) * w
    return np.abs(np.sum(h[None, :] * np.exp(2j * np.pi * np.asarray(f)[:, None] * x[None, :]), axis=1))


def alignment():
    f = np.linspace(0.001, 0.49, 400)
    mus = np.linspace(0.0, 0.99, 100)
    g = np.array([gain(f, mu) for mu in mus])  # shifts x frequencies
    worst = 20 * np.log10(g.min(axis=0))
    nearest = 20 * np.log10(np.sinc(f))  # uniform errors of +-0.5 frame: E exp(i 2 pi f u) = sin(pi f) / (pi f)
    for fx in (0.25, 0.40, 0.45):
        gw = 20 * np.log10(min(gain([fx], mu)[0] for mu in mus))
        print(f"f = {fx:.2f} fs: windowed sinc worst {gw:.4f} dB; nearest frame {20 * np.log10(np.sinc(fx)):.3f} dB")
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    ax.plot(f, worst, color=COLORS["primary"], linewidth=LW, label="Windowed sinc, worst shift")
    ax.plot(f, nearest, color=COLORS["warm_accent"], linewidth=LW, label="Nearest frame")
    ax.set_xlim(0, 0.5)
    ax.set_ylim(-4.5, 0.3)
    ax.set_xlabel("Frequency, $f/f_s$")
    ax.set_ylabel("Gain of the aligned average (dB)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    lines = ["32 taps, Kaiser $\\beta = 7$", "Worst shift: within 0.003 dB", "up to $0.40\\,f_s$; $-0.39$ dB at",
             "$0.45\\,f_s$", "Nearest frame: $-0.91$ dB at", "$f_s/4$, $-3.1$ dB at $0.45\\,f_s$"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    fig.savefig(FIG / "framework_tavg_alignment.png", dpi=600)
    fig.savefig(FIG / "framework_tavg_alignment.pdf")
    plt.close(fig)
    print("saved framework_tavg_alignment")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
    configure_plot_style()
    alignment()
