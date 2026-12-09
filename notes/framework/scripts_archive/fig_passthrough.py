"""Figures of the planned sample pass-through from the input to the output (framework_plan.md, the section on
processing the input and playing it back).

  framework_passthrough_render: a pass-through source in the render thread that reads the input ring at a fixed
      index offset, filters, and mixes into the output before the level limit (proposed).
  framework_passthrough_ring: a processed ring written in the capture thread, which the render thread copies at a
      fixed offset (limited: a second ring for what design A does in the render thread).
  framework_passthrough_control: control outputs, the lock-in's X, Y, R or the controller's value written as output
      samples (limited: needs an output coupled down to DC).
  framework_passthrough_gateway: processing in the gateway, or a render driven by each capture packet (rejected).
  framework_passthrough_budget: the latency budget of Eq. (83) on the two measured rows of Table 27 and for two
      interfaces with short loops, whose figures are conditions.

Diagrams with flow_style.py (the layout check must pass); the bar chart in the style of the other figure scripts:
Arial, 8 pt, legend outside the axes, 600 dpi PNG and PDF with editable text. The numbers of the bar chart are those
of the section's text (Table 58); the script prints them.
Run:  python fig_passthrough.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("New in the engine", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "ui": ("Gateway and page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings or values",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=1, legend_ncol=5)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def render():
    d = Diagram(cols=6, rows=2, verdict="Proposed: the render thread reads the input ring at a fixed offset, "
                                         "filters, and mixes into the output", verdict_kind="good",
                **{**GRID, "legend_rows": 2, "legend_ncol": 3})
    d.block("adc", 0, 0, "Converter", ["input jack,", "ADC"], role="hw")
    d.block("cap", 1, 0, "Capture thread", ["ingest, gaps and", "breaks marked"], role="native")
    d.block("ring", 2, 0, "Input ring", ["raw, or the", "filtered ring of", "the input filter"], role="native")
    d.block("pass", 3, 0, "Pass-through", ["reads frame", "m - L, filters,", "sets the gain"], role="new")
    d.block("mix", 4, 0, "Render thread", ["adds the sources,", "level limit,", "output ring"], role="native")
    d.block("dac", 5, 0, "Converter", ["DAC,", "output jack"], role="hw")
    chain(d, ["adc", "cap", "ring", "pass", "mix", "dac"])
    d.block("gen", 4, 1, "Generator", ["tones and", "sources"], role="native")
    d.link("gen", "mix", sa="t", sb="b")
    d.block("gw", 2, 1, "Gateway", ["latency, filter,", "gain, outputs,", "protection"], role="ui")
    d.block("page", 1, 1, "Generator page", ["a pass-through", "row like a", "source's"], role="ui")
    d.link("page", "gw", kind="control")
    d.link("gw", "pass", sa="r", sb="b", kind="control", via=[(d.blocks["pass"].x + d.blocks["pass"].w / 2,
                                                               d.blocks["gw"].y + d.blocks["gw"].h / 2)])
    return d


def ring():
    d = Diagram(cols=6, rows=1, verdict="Limited: a second ring and a copy for what the render thread does in place",
                verdict_kind="limited", **{**GRID, "top_extra": 0.06})
    d.block("adc", 0, 0, "Converter", ["ADC"], role="hw")
    d.block("cap", 1, 0, "Capture thread", ["ingest, then the", "pass-through's", "filter and gain"], role="new")
    d.block("pring", 2, 0, "Processed ring", ["one more ring,", "its own indices"], role="new")
    d.block("copy", 3, 0, "Render thread", ["copies frame", "m - L"], role="native")
    d.block("lim", 4, 0, "Level limit", ["and the", "output ring"], role="native")
    d.block("dac", 5, 0, "Converter", ["DAC"], role="hw")
    chain(d, ["adc", "cap", "pring", "copy", "lim", "dac"])
    return d


def control():
    d = Diagram(cols=6, rows=1, verdict="Limited: values as output samples need an output coupled down to DC",
                verdict_kind="limited", **{**GRID, "top_extra": 0.06})
    d.block("adc", 0, 0, "Converter", ["ADC"], role="hw")
    d.block("li", 1, 0, "Lock-in", ["X, Y, R, theta,", "or the", "controller's u"], role="native")
    d.block("val", 2, 0, "Control output", ["a value held", "per render", "block, scaled"], role="new")
    d.block("mix", 3, 0, "Render thread", ["level limit,", "output ring"], role="native")
    d.block("dac", 4, 0, "Converter", ["DAC; DC only if", "the output is", "DC-coupled"], role="hw")
    d.block("ext", 5, 0, "Instrument", ["recorder, scope,", "or an actuator's", "driver"], role="hw")
    chain(d, ["adc", "li", "val", "mix", "dac", "ext"])
    return d


def gateway():
    d = Diagram(cols=5, rows=2, verdict="Rejected: the gateway adds tens of milliseconds and jitter; the output "
                                         "keeps its own clock and queue", verdict_kind="bad",
                **{**GRID, "top_extra": 0.06, "legend_rows": 2, "legend_ncol": 3})
    d.block("adc", 0, 0, "Converter", ["ADC"], role="hw")
    d.block("cap", 1, 0, "Engine", ["input ring"], role="native")
    d.block("gw", 2, 0, "Gateway", ["reads, filters", "in Python, sends", "the samples back"], role="ui")
    d.block("src", 3, 0, "Engine", ["a table or", "stream source"], role="native")
    d.block("dac", 4, 0, "Converter", ["DAC"], role="hw")
    chain(d, ["adc", "cap", "gw", "src", "dac"])
    d.block("trig", 1, 1, "Capture-driven", ["render a block", "at each capture", "packet"], role="native")
    d.block("q", 3, 1, "Output device", ["takes blocks at", "its own period;", "the queue stays"], role="hw")
    d.link("trig", "q", kind="optional")
    return d


DIAGRAMS = {"framework_passthrough_render": render, "framework_passthrough_ring": ring,
            "framework_passthrough_control": control, "framework_passthrough_gateway": gateway}


# ---- the latency budget of Eq. (83) ---------------------------------------------------------------------------------
# Each row: T_q + T_x (measured, Table 27; or a condition), the capture latency L_c of Eq. (11) split into the device
# period and the capture thread's wait, the wait for the render pass T_r and the margin T_m, all in ms.
ROWS = [
    ("Exclusive, event-driven,\n10 ms buffer (measured)", 129.5, 10.0, 2.0, 10.0, 2.0),
    ("Shared, timer-driven,\n100 ms queue (measured)", 161.8, 10.0, 2.0, 10.0, 2.0),
    ("$T_q + T_x$ = 10 ms, 2 ms\ndevice periods (condition)", 10.0, 2.0, 1.0, 2.0, 1.0),
    ("$T_q + T_x$ = 5 ms, 1 ms\ndevice periods (condition)", 5.0, 1.0, 1.0, 1.0, 0.5),
]
PARTS = [(r"$T_q + T_x$: output queue, latency beyond the time stamps", COLORS["primary"]),
         (r"Capture packet fills: one device period", COLORS["cool_accent"]),
         (r"Capture thread's wait: up to one poll", COLORS["teal_accent"]),
         (r"$T_r$: wait for the next render pass", COLORS["purple_accent"]),
         (r"$T_m$: margin", COLORS["highlight"])]


def budget_figure():
    """Two panels with linear axes: the measured rows (0-200 ms) and the conditions (0-20 ms)."""
    flow_style.configure()
    fig = plt.figure(figsize=(6.5, 3.0), constrained_layout=True)
    axes = fig.subplots(2, 1, height_ratios=[1, 1])
    for ax, rows, xmax in ((axes[0], ROWS[:2], 225.0), (axes[1], ROWS[2:], 22.5)):
        y = np.arange(len(rows))[::-1]
        for i, row in enumerate(rows):
            left = 0.0
            for (label, color), v in zip(PARTS, row[1:]):
                ax.barh(y[i], v, left=left, height=0.6, color=color, edgecolor=COLORS["neutral"],
                        linewidth=0.4, label=label)
                left += v
            ax.text(left + 0.012 * xmax, y[i], f"{left:.1f} ms", va="center", ha="left", color=COLORS["text"])
            print(f"{row[0]!r}: T_pass = {left:.1f} ms")
        ax.set_yticks(y, [r[0] for r in rows])
        ax.set_xlim(0.0, xmax)
        ax.set_ylim(-0.6, len(rows) - 0.4)
    axes[1].set_xlabel(r"Latency from input jack to output jack, $T_\mathrm{pass}$ (ms)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles[:len(PARTS)], labels[:len(PARTS)], loc="outside lower center", ncol=2)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"framework_passthrough_budget.{ext}", dpi=600)
    plt.close(fig)


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    budget_figure()
    print("saved framework_passthrough_budget")
    print("total problems:", total)
