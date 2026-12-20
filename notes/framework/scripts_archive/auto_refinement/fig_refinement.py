"""Figures of the plan's section on automatic refinement of a stepped sine (framework_plan.md, Section 108).
Flow diagrams (flow_style.py, its layout check passing; no numbers in them):
  framework_refine_rule: the rule as planned: the HP 3563A's test (each point compared with its neighbour, the
      interval split where the response changed by more than the threshold, never below the finest spacing), a test
      for an extreme between two points whose outer neighbours slope towards them, and a noise margin from the points'
      SNR (good).
  framework_refine_sweeps: the Sweeps page, online in the gateway's loop: points inserted go first in the queue
      (good: the loop already plays and measures one point at a time).
  framework_refine_fra_passes: the FRA's stepped sine, passes inside one run: after a pass the worker hands the
      command thread the points to insert, which it plays as the run's next schedule without a pilot (good,
      recommended).
  framework_refine_fra_online: the FRA's stepped sine with a schedule that grows while it plays (limited: the
      3563A's order, but a generator change and the loop's latency at each decision).
  framework_refine_fra_runs: separate FRA runs started and merged by the gateway (limited: a new command for a list of
      frequencies, one run per pass, a synthetic merged result).
Plots (the plotting guide's style; 600 dpi PNG only, as the note embeds):
  framework_refine_resonance: a second-order low-pass resonance of Q = 50 at 1.1 kHz on the FRA page's default grid,
      with the points the 3563A's test adds.
  framework_refine_notch: a 40 dB notch of Q = 5 at 1 kHz, half way between two of the grid's points on a log axis:
      the 3563A's test adds nothing, the test for an extreme between two points finds it.
Run:  python fig_refinement.py [figure name ...]   (all of them without a name)
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
sys.path.insert(0, str(HERE))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402
import refinement_numbers as rn  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter, ScalarFormatter  # noqa: E402

FIG = HERE.parent.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "rule": ("The refinement rule", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "eng": ("Engine thread", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "gen": ("Generator, render thread", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Points or samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Decision or schedule",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def rule():
    d = Diagram(cols=5, rows=2, verdict="As planned: the 3563A's test, a test for an extreme hidden between two "
                "points, and a margin for the noise", verdict_kind="good", bottom_extra=0.34, **GRID)
    d.block("meas", 0, 0, "Measure a point", ["settle, dwell:", "magnitude, phase", "and SNR"], role="gw")
    d.block("cmp", 1, 0, "Compare", ["with the", "neighbour on", "each side"], role="rule")
    d.block("test", 2, 0, "Split it?", ["a change past the", "threshold, or an", "extreme between,", "past the scatter"],
            role="rule")
    d.block("split", 3, 0, "Split the interval", ["points in", "proportion to", "the change"], role="rule")
    d.block("next", 4, 0, "Measure them", ["next, or in", "the next pass"], role="gw")
    d.block("keep", 2, 1, "Keep the interval", ["no point", "added"], role="rule")
    d.block("fine", 3, 1, "Finest spacing", ["no interval split", "below a hundredth", "of the grid's"], role="limit")
    d.link("meas", "cmp", sa="r", sb="l")
    d.link("cmp", "test", sa="r", sb="l")
    d.link("test", "split", sa="r", sb="l", label="yes", kind="control")
    d.link("test", "keep", sa="b", sb="t", label="no", kind="control")
    d.link("split", "fine", sa="b", sb="t", kind="control")
    d.link("split", "next", sa="r", sb="l")
    nxt, cmp_ = d.blocks["next"], d.blocks["cmp"]
    y_low = d.blocks["fine"].y - 0.20
    d.link("next", "cmp", sa="b", sb="b", fb=0.5, kind="data", label="compared again",
           via=[(nxt.x + nxt.w / 2, y_low), (cmp_.x + cmp_.w / 2, y_low)], label_at=1, label_side="below")
    return d


def sweeps():
    d = Diagram(cols=5, rows=2, verdict="Good: the Sweeps page's loop already plays and measures one point at a time, "
                "so inserted points simply go first", verdict_kind="good", bottom_extra=0.34, **GRID)
    d.block("next", 0, 0, "Next step", ["an inserted", "point first,", "then the list's"], role="gw")
    d.block("set", 1, 0, "Set the stimulus", ["tone 0 or", "the two tones"], role="gw")
    d.block("wait", 2, 0, "Settle and dwell", ["its window", "in the ring"], role="gw")
    d.block("meas", 3, 0, "Measure", ["gain, phase,", "THD+N"], role="gw")
    d.block("rule", 4, 0, "Rule", ["against the", "neighbours of", "this sweep"], role="rule")
    d.block("queue", 4, 1, "Inserted points", ["between the", "two compared"], role="rule")
    d.block("page", 2, 1, "Page", ["each point as", "it comes"], role="page")
    d.link("next", "set", sa="r", sb="l")
    d.link("set", "wait", sa="r", sb="l")
    d.link("wait", "meas", sa="r", sb="l")
    d.link("meas", "rule", sa="r", sb="l")
    d.link("rule", "queue", sa="b", sb="t", kind="control")
    q, nx = d.blocks["queue"], d.blocks["next"]
    y_low = q.y - 0.18
    d.link("queue", "next", sa="b", sb="b", kind="control",
           via=[(q.x + q.w / 2, y_low), (nx.x + nx.w / 2, y_low)], label="first in the queue", label_at=1,
           label_side="below")
    d.link("meas", "page", sa="b", sb="r", fa=0.3)
    return d


def fra_passes():
    d = Diagram(cols=5, rows=2, verdict="Recommended: passes inside one run keep its alignment, its result and the "
                "engine's timing; the points added come after the coarse ones", verdict_kind="good", **GRID)
    d.block("cmd", 0, 0, "Command thread", ["builds a pass's", "schedule, no", "pilot after the", "first"],
            role="eng")
    d.block("gen", 1, 0, "Render thread", ["plays the", "stepped sine"], role="gen")
    d.block("work", 2, 0, "Worker", ["measures each", "step's window"], role="eng")
    d.block("table", 3, 0, "Run's table", ["grows by each", "pass, kept in", "frequency order"], role="eng")
    d.block("page", 4, 0, "Page", ["the run as", "it grows"], role="page")
    d.block("rule", 2, 1, "Rule", ["after a pass:", "the intervals", "to split"], role="rule")
    d.block("hand", 1, 1, "Next pass", ["the points to", "insert, handed", "over"], role="eng")
    d.link("cmd", "gen", sa="r", sb="l")
    d.link("gen", "work", sa="r", sb="l")
    d.link("work", "table", sa="r", sb="l")
    d.link("table", "page", sa="r", sb="l")
    d.link("work", "rule", sa="b", sb="t", kind="control")
    d.link("rule", "hand", sa="l", sb="r", kind="control")
    h, c = d.blocks["hand"], d.blocks["cmd"]
    d.link("hand", "cmd", sa="l", sb="b", kind="control", via=[(c.x + c.w / 2, h.y + h.h / 2)])
    return d


def fra_online():
    d = Diagram(cols=5, rows=2, verdict="Limited: the 3563A's own order, point by point, but the generator must take "
                "steps while it plays, and each decision waits out the loop", verdict_kind="limited",
                **dict(GRID, top_extra=0.26))
    d.block("gen", 0, 0, "Render thread", ["plays the", "steps queued"], role="gen")
    d.block("work", 1, 0, "Worker", ["measures a step", "once its window", "is captured"], role="eng")
    d.block("rule", 2, 0, "Rule", ["decides the", "next step"], role="rule")
    d.block("queue", 3, 0, "Step queue", ["steps added", "while the", "source plays"], role="gen")
    d.block("page", 4, 0, "Page", ["the run as", "it grows"], role="page")
    d.block("lag", 1, 1, "Loop latency", ["output, input", "and analysis", "before a step"], role="limit")
    d.block("change", 3, 1, "Generator change", ["a schedule that", "grows in the", "render thread"], role="limit")
    d.link("gen", "work", sa="r", sb="l")
    d.link("work", "rule", sa="r", sb="l")
    d.link("rule", "queue", sa="r", sb="l", kind="control")
    d.link("queue", "page", sa="r", sb="l")
    d.link("work", "lag", sa="b", sb="t", kind="control")
    d.link("queue", "change", sa="b", sb="t", kind="control")
    q, g = d.blocks["queue"], d.blocks["gen"]
    y_top = q.y + q.h + 0.16
    d.link("queue", "gen", sa="t", sb="t", kind="control", fa=0.25,
           via=[(q.x + 0.25 * q.w, y_top), (g.x + g.w / 2, y_top)])
    return d


def fra_runs():
    d = Diagram(cols=5, rows=2, verdict="Limited: the run itself is unchanged, but each pass is a run of its own, the "
                "list needs a new command, and the merged result is synthetic", verdict_kind="limited", **GRID)
    d.block("gw", 0, 0, "Gateway", ["starts a run", "for each pass"], role="gw")
    d.block("run", 1, 0, "Engine run", ["an explicit", "list of points"], role="eng")
    d.block("slot", 2, 0, "Result slot", ["one for each", "run"], role="eng")
    d.block("merge", 3, 0, "Merge", ["one table", "from the runs"], role="gw")
    d.block("page", 4, 0, "Page, history", ["one entry"], role="page")
    d.block("cmd", 1, 1, "New command", ["a list the", "start command", "cannot carry"], role="limit")
    d.block("syn", 3, 1, "Synthetic result", ["history, CSV and", "REST see a run", "no engine made"],
            role="limit")
    d.link("gw", "run", sa="r", sb="l")
    d.link("run", "slot", sa="r", sb="l")
    d.link("slot", "merge", sa="r", sb="l")
    d.link("merge", "page", sa="r", sb="l")
    d.link("run", "cmd", sa="b", sb="t", kind="control")
    d.link("merge", "syn", sa="b", sb="t", kind="control")
    return d


DIAGRAMS = {"framework_refine_rule": rule, "framework_refine_sweeps": sweeps,
            "framework_refine_fra_passes": fra_passes, "framework_refine_fra_online": fra_online,
            "framework_refine_fra_runs": fra_runs}

# ---- plots ------------------------------------------------------------------------------------------------------------

PLOT_COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "text": "#272727",
               "axes": "#000000"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": PLOT_COLORS["axes"],
        "axes.labelcolor": PLOT_COLORS["text"], "text.color": PLOT_COLORS["text"],
        "xtick.color": PLOT_COLORS["axes"], "ytick.color": PLOT_COLORS["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
        "legend.fontsize": 8.0, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight",
    })


def response_plot(name, response, criterion, added_label, ylims):
    configure_plot_style()
    lo, hi, n = rn.LO, rn.HI, rn.N
    coarse = lo * (hi / lo) ** (np.arange(n) / (n - 1))
    coarse[-1] = hi
    xs, g, passes, added = rn.refine(response, criterion=criterion)
    coarse_set = {float(c) for c in coarse}
    add_f = np.array([x for x in xs if not any(abs(x - c) <= 1e-9 * c for c in coarse_set)])
    f = np.exp(np.linspace(math.log(lo), math.log(hi), 4000))
    fig, ax = plt.subplots(figsize=(4.2, 3.24), constrained_layout=True)
    ax.plot(f, rn.db(response(f)), color=PLOT_COLORS["neutral"], linewidth=1.5, label="Response")
    ax.plot(coarse, rn.db(response(coarse)), "o", markersize=3.5, color=PLOT_COLORS["primary"],
            label="Grid, 20 points")
    if add_f.size:
        ax.plot(add_f, rn.db(response(add_f)), "s", markersize=2.6, markerfacecolor="none", markeredgewidth=0.9,
                color=PLOT_COLORS["warm_accent"], label=added_label)
    ax.set_xscale("log")
    ax.set_xlim(lo, hi)
    ax.set_ylim(*ylims)
    ax.xaxis.set_major_locator(FixedLocator([100, 200, 500, 1000, 2000, 5000, 10000]))
    fmt = ScalarFormatter()
    fmt.set_scientific(False)
    ax.xaxis.set_major_formatter(fmt)
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Magnitude, $|H|$ (dB)")
    ax.legend(loc="lower left")
    out = FIG / f"{name}.png"
    fig.savefig(out, dpi=600)
    plt.close(fig)
    print(f"   {name}: {passes} passes, {added} points added")


def resonance():
    response_plot("framework_refine_resonance", lambda f: rn.lowpass2(f, 1100.0, 50.0), "magnitude",
                  "Added by the 3563A's test", (-45, 40))


def notch_plot():
    response_plot("framework_refine_notch", lambda f: rn.notch(f, 1000.0, 5.0, -40.0), "bracket",
                  "Added with the extreme test", (-45, 5))


PLOTS = {"framework_refine_resonance": resonance, "framework_refine_notch": notch_plot}

if __name__ == "__main__":
    names = sys.argv[1:] or (list(DIAGRAMS) + list(PLOTS))
    for name in names:
        print(name)
        if name in DIAGRAMS:
            DIAGRAMS[name]().save(FIG / name)
            pdf = FIG / f"{name}.pdf"
            if pdf.exists():
                pdf.unlink()
        else:
            PLOTS[name]()
