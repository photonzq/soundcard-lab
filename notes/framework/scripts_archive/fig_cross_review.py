"""Figures of the plan's section on the review of the cross-spectrum (framework_plan.md, Section 101): a flow diagram for
each design the section weighs, and two plots of its numbers.
  framework_xreview_norm_rows: the plain correlation normalised by the channels' displayed rows, as it was (bad: Peak
      hold and the vector average break it).
  framework_xreview_norm_energy: normalised by the segments' energies with the products' own weights (good, built).
  framework_xreview_meq: what 100 frames are worth against the overlap, per window, from the formula, a Monte Carlo
      and the review's measurements (data: research_records/cross_review/local/overlap_numbers.json).
  framework_xreview_count_indep: the equivalent count with every frame counted independent, as it was (limited).
  framework_xreview_count_overlap: the count with each pair of frames counted by its overlap (good, built).
  framework_xreview_phat: the right lag picked by the phase transform, with and without the division by the window's
      correlation, against the true delay (data: research_records/cross_review/local/phat_numbers.json).
  framework_xreview_phat_keep, _plain, _hann, _hint: the four cases for the phase transform (the user chose the third,
      _hann, which was built).
These are the plan's Figures 277 to 286. Diagrams with flow_style.py (the layout check must pass); no numbers in the
diagrams. Plots in the plotting guide's style: Arial, 8 pt, the restrained palette, 600 dpi PNG and a PDF.
Run:  python fig_cross_review.py [figure name ...]   (all of them without a name)
"""
import json
import sys
from pathlib import Path

import flow_style
import matplotlib.pyplot as plt
import numpy as np
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
DATA = HERE.parent / "research_records" / "cross_review" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "frames": ("FFT frames of the two channels", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "eng": ("Engine", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=2, top_extra=0.06)


def norm_rows():
    d = Diagram(cols=4, rows=2, verdict="As it was: under Peak hold and the vector average the rows are not the products' "
                "mean", verdict_kind="bad", **GRID)
    d.block("frames", 0, 0, "FFT frames", ["both channels'", "transforms"], role="frames", rowspan=2)
    d.block("prod", 1, 0, "Products' mean", ["with the Mode's", "weights, linear", "under Peak hold"], role="eng")
    d.block("inv", 2, 0, "Inverse", ["transform: the", "lags"], role="eng")
    d.block("rows", 1, 1, "Channels' rows", ["Peak hold: largest;", "vector: power of", "the complex mean"], role="limit")
    d.block("norm", 2, 1, "Normalisation", ["the rows' sums,", "their square root"], role="eng")
    d.block("corr", 3, 0, "Correlation", ["one signal on both", "channels reads 1", "in some modes"],
            role="limit", rowspan=2)
    f0, f1 = 0.803, 0.197
    d.link("frames", "prod", sa="r", sb="l", fa=f0)
    d.link("frames", "rows", sa="r", sb="l", fa=f1)
    d.link("prod", "inv", sa="r", sb="l")
    d.link("rows", "norm", sa="r", sb="l")
    d.link("inv", "corr", sa="r", sb="l", fb=f0)
    d.link("norm", "corr", sa="r", sb="l", fb=f1)
    return d


def norm_energy():
    d = Diagram(cols=4, rows=2, verdict="Built: both sides averaged alike, so one signal on both channels reads 1 in "
                "every mode", verdict_kind="good", **GRID)
    d.block("frames", 0, 0, "FFT frames", ["both channels'", "transforms and", "windowed samples"], role="frames",
            rowspan=2)
    d.block("prod", 1, 0, "Products' mean", ["with the Mode's", "weights, linear", "under Peak hold"], role="eng")
    d.block("inv", 2, 0, "Inverse", ["transform: the", "lags"], role="eng")
    d.block("energy", 1, 1, "Frame energies", ["each channel's,", "with the products'", "own weights"], role="eng")
    d.block("norm", 2, 1, "Normalisation", ["the energies'", "square root"], role="eng")
    d.block("corr", 3, 0, "Correlation", ["one signal on both", "channels reads 1", "in every mode"], role="eng",
            rowspan=2)
    f0, f1 = 0.803, 0.197
    d.link("frames", "prod", sa="r", sb="l", fa=f0)
    d.link("frames", "energy", sa="r", sb="l", fa=f1)
    d.link("prod", "inv", sa="r", sb="l")
    d.link("energy", "norm", sa="r", sb="l")
    d.link("inv", "corr", sa="r", sb="l", fb=f0)
    d.link("norm", "corr", sa="r", sb="l", fb=f1)
    return d


def count_indep():
    d = Diagram(cols=4, rows=2, verdict="As it was: overlapping frames counted as if independent", verdict_kind="limited",
                **GRID)
    d.block("frames", 0, 0, "FFT frames", ["on the hop", "grid"], role="frames")
    d.block("w", 1, 0, "Weights", ["of the frames", "in the average"], role="eng")
    d.block("q", 2, 0, "Count", ["the reciprocal", "of the sum of", "squared weights"], role="eng")
    d.block("line", 3, 0, "Line under", ["the lists: the", "noise not shared,", "dB below"], role="page")
    d.block("lim", 2, 1, "Overlap left out", ["frames that share", "samples count as", "new ones"], role="limit")
    d.link("frames", "w", sa="r", sb="l")
    d.link("w", "q", sa="r", sb="l")
    d.link("q", "line", sa="r", sb="l")
    d.link("q", "lim", sa="b", sb="t")
    return d


def count_overlap():
    d = Diagram(cols=4, rows=2, verdict="Built: each pair of frames counted by how much their windows overlap",
                verdict_kind="good", **GRID)
    d.block("frames", 0, 0, "FFT frames", ["on the hop grid,", "their first", "samples"], role="frames")
    d.block("w", 1, 0, "Weights", ["of the newest", "frames that", "overlap"], role="eng")
    d.block("q", 2, 0, "Count", ["kept as each", "frame enters"], role="eng")
    d.block("line", 3, 0, "Line under", ["the lists: the", "noise not shared,", "dB below"], role="page")
    d.block("oc", 1, 1, "Window overlap", ["its correlation,", "squared, for each", "distance in hops"], role="eng")
    d.link("frames", "w", sa="r", sb="l")
    d.link("w", "q", sa="r", sb="l")
    d.link("q", "line", sa="r", sb="l")
    d.link("oc", "q", sa="r", sb="b")
    return d


def phat(kind):
    texts = {
        "keep": ("Case A, as now: large delays found with narrow windows; small ones lost to the edges' noise; "
                 "heights over one", "limited"),
        "plain": ("Case B: noise even over the lags and a clean delay at height one; large delays dim with narrow "
                  "windows", "limited"),
        "hann": ("Case C, recommended: frames of their own with Hann for the correlation forms, no division",
                 "open"),
        "hint": ("Case D: as case B, and the information says which window and length suit large delays", "limited"),
    }
    verdict, vk = texts[kind]
    d = Diagram(cols=5, rows=2, verdict=verdict, verdict_kind=vk, **GRID)
    if kind == "hann":
        d.block("frames", 0, 0, "FFT frames", ["with Hann, for", "the correlation", "alone"], role="frames")
    else:
        d.block("frames", 0, 0, "FFT frames", ["with the", "spectrum's", "window"], role="frames")
    d.block("avg", 1, 0, "Products' mean", ["as for the", "cross-spectrum"], role="eng")
    d.block("ph", 2, 0, "Phase only", ["each bin's", "product over its", "magnitude"], role="eng")
    d.block("inv", 3, 0, "Inverse", ["transform: the", "lags"], role="eng")
    d.link("frames", "avg", sa="r", sb="l")
    d.link("avg", "ph", sa="r", sb="l")
    d.link("ph", "inv", sa="r", sb="l")
    if kind == "keep":
        d.block("div", 4, 0, "Divided by c_w", ["the window's own", "correlation at", "each lag"], role="limit")
        d.block("peak", 4, 1, "Peak", ["sought within", "the lag limit"], role="page")
        d.link("inv", "div", sa="r", sb="l")
        d.link("div", "peak", sa="b", sb="t")
    else:
        d.block("peak", 4, 0, "Peak", ["sought within", "the lag limit"], role="page")
        d.link("inv", "peak", sa="r", sb="l")
    if kind == "plain":
        d.block("lim", 1, 1, "Narrow windows", ["a frame holds", "little of a", "large delay"], role="limit")
        d.link("frames", "lim", sa="b", sb="l")
    if kind == "hint":
        d.block("lim", 1, 1, "Narrow windows", ["a frame holds", "little of a", "large delay"], role="limit")
        d.block("tip", 3, 1, "Information", ["Hann or a longer", "FFT for large", "delays"], role="page")
        d.link("frames", "lim", sa="b", sb="l")
    if kind == "hann":
        d.block("spec", 1, 1, "The spectrum", ["keeps its own", "window and", "frames"], role="eng")
    return d


FLOWS = {"framework_xreview_norm_rows": norm_rows, "framework_xreview_norm_energy": norm_energy,
         "framework_xreview_count_indep": count_indep, "framework_xreview_count_overlap": count_overlap,
         "framework_xreview_phat_keep": lambda: phat("keep"), "framework_xreview_phat_plain": lambda: phat("plain"),
         "framework_xreview_phat_hann": lambda: phat("hann"), "framework_xreview_phat_hint": lambda: phat("hint")}

# ---- the plots, in the plotting guide's style ---------------------------------------------------------------------------

FONT_SIZE = 8.0
LINEWIDTH = 1.5
WIN_STYLE = {"rectangular": ("Rectangular", COLORS["neutral"]), "hann": ("Hann", COLORS["primary"]),
             "blackman-harris": ("Blackman-Harris, 4 terms", COLORS["cool_accent"]),
             "hft144d": ("HFT144D", COLORS["warm_accent"])}
# the review's measurements: 100 frames of independent Gaussian noise through the compiled engine (its table)
REVIEW = [("hft144d", 0.5, 10.04), ("hft144d", 0.96875, 6.23), ("hann", 0.5, 9.88), ("hann", 0.96875, 4.19),
          ("rectangular", 0.96875, 3.53)]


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


def notes_figure(panel=2.0, size=(4.2, 3.24), ncols=1):
    w, h = size
    fig = plt.figure(figsize=(w * ncols + panel, h), constrained_layout=True)
    axes = fig.subplots(1, ncols + 1, width_ratios=[w] * ncols + [panel])
    notes = axes[-1]
    notes.axis("off")
    return fig, list(axes[:-1]), notes


def add_notes(ax, notes_ax, lines):
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    if lines:
        notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                          ha="left", va="top", linespacing=1.5)


def plot_meq():
    configure_plot_style()
    rows = json.loads((DATA / "overlap_numbers.json").read_text())
    fig, (ax,), notes = notes_figure(panel=2.1)
    x_of = lambda ov: 0.0 if ov == 0 else -np.log2(1 - ov)  # frames per frame length, log2: 0 to 5
    for key, (label, color) in WIN_STYLE.items():
        sel = [r for r in rows if r["window"] == key]
        xs = [x_of(r["overlap"]) for r in sel]
        ax.plot(xs, [5 * np.log10(r["formula"]) for r in sel], color=color, linewidth=LINEWIDTH, label=label)
        ax.plot(xs, [5 * np.log10(r["monte_carlo"]) for r in sel], "o", color=color, markersize=3.5,
                label="_nolegend_")
    for key, ov, db in REVIEW:
        ax.plot(x_of(ov), db, "s", markersize=6, markerfacecolor="none", markeredgecolor=COLORS["text"],
                markeredgewidth=0.9, label="_nolegend_")
    ax.axhline(10.0, color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=LINEWIDTH, zorder=0,
               label="Counted independent")
    ax.plot([], [], "o", color=COLORS["neutral"], markersize=3.5, label="Monte Carlo")
    ax.plot([], [], "s", markersize=6, markerfacecolor="none", markeredgecolor=COLORS["text"], markeredgewidth=0.9,
            label="The review's measurements")
    ax.set_xticks(range(6))
    ax.set_xticklabels(["0", "50", "75", "87.5", "93.75", "96.875"])
    ax.set_xlabel(r"Overlap, $o$ (%)")
    ax.set_ylabel(r"Noise not shared, $5\,\log_{10} m_\mathrm{eq}$ (dB)")
    ax.set_ylim(2, 11)
    add_notes(ax, notes, [r"100 FFT frames of equal weight", r"$m_\mathrm{eq} = 1/q$, Eq. (402)",
                          r"Monte Carlo: $N = 1024$, 6 trials", r"Formula: $N = 4096$"])
    return fig


def plot_phat():
    configure_plot_style()
    data = json.loads((DATA / "phat_numbers.json").read_text())
    rows = [r for r in data["rows"] if not r.get("clean")]
    fig, axes, notes = notes_figure(panel=2.0, size=(3.2, 3.0), ncols=2)
    panels = [(4, 0.2, "(a) 4 frames, own noise 7 dB above the common signal"),
              (64, 0.05, "(b) 64 frames, own noise 13 dB above it")]
    for ax, (m, snr, title) in zip(axes, panels):
        for key in ("hft144d", "hann"):
            label, color = WIN_STYLE[key]
            sel = sorted([r for r in rows if r["window"] == key and r["m"] == m and r["snr"] == snr],
                         key=lambda r: r["tau0"])
            t = [r["tau0"] for r in sel]
            ax.plot(t, [r["right_divided"] for r in sel], color=color, linewidth=LINEWIDTH, marker="o",
                    markersize=3.5, label=f"{label}, divided by $c_w$")
            ax.plot(t, [r["right_plain"] for r in sel], color=color, linewidth=LINEWIDTH, linestyle=(0, (5, 2)),
                    marker="o", markersize=3.5, markerfacecolor="white", label=f"{label}, not divided")
        ax.set_xlabel(r"True delay, $\tau_0$ (frames)")
        ax.set_title(title, loc="left")
        ax.set_ylim(-8, 208)
        ax.set_xticks([0, 60, 120, 170])
    axes[0].set_ylabel("Right lag picked (of 200 trials)")
    add_notes(axes[0], notes, [r"$N = 1024$, 50 % overlap", r"lags sought within $\pm 179$",
                               r"(0.7 of $N/4$)", "common white noise", "delayed in the stream"])
    return fig


PLOTS = {"framework_xreview_meq": plot_meq, "framework_xreview_phat": plot_phat}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FLOWS) + list(PLOTS)
    for name in names:
        print(name)
        if name in FLOWS:
            FLOWS[name]().save(FIG / name)
        else:
            fig = PLOTS[name]()
            fig.savefig((FIG / name).with_suffix(".png"), dpi=600)
            fig.savefig((FIG / name).with_suffix(".pdf"))
            plt.close(fig)
