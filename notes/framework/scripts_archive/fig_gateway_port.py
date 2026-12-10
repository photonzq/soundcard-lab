"""Figures of the plan's section on a compiled gateway for small machines without Python (framework_plan.md).

  framework_port_process: the gateway rewritten in a compiled language as a process of its own beside the engine,
      sharing the engine's layout headers, with the pages unchanged (proposed).
  framework_port_inside: the gateway's work inside the engine's process, one program (limited).
  framework_port_frozen: the Python gateway packed with its interpreter, numpy and scipy (rejected).
  framework_port_lines: the gateway's Python today, in lines per part, measured with wc -l on main; the part that a
      port drops (the fallback scope and spectrum of scm_client.processing, and the layout readers that the engine's
      headers replace) is shown apart.

Diagrams with flow_style.py (the layout check must pass); the bar chart in the plots' style: Arial, 8 pt, legend
outside the axes, 600 dpi PNG and PDF with editable text. The line counts are those of the section's Table 71; the
script prints them.
Run:  python fig_gateway_port.py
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
    "new": ("New compiled code", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "ui": ("Pages in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "py": ("Python", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Messages",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=2, legend_ncol=3, top_extra=0.06)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def process():
    d = Diagram(cols=5, rows=1, verdict="Proposed: a compiled gateway as its own process, the pages unchanged",
                verdict_kind="good", **GRID)
    d.block("hw", 0, 0, "Interface", ["converters,", "ALSA or", "WASAPI"], role="hw")
    d.block("eng", 1, 0, "Engine", ["rings, DSP,", "results,", "commands"], role="native")
    d.block("gw", 2, 0, "Gateway", ["reads shared", "memory; designs,", "files, recorder"], role="new")
    d.block("srv", 3, 0, "HTTP and", ["WebSocket", "server", "library"], role="new")
    d.block("page", 4, 0, "Pages", ["the same HTML", "and JavaScript,", "any browser"], role="ui")
    chain(d, ["hw", "eng"])
    d.link("eng", "gw")
    d.link("gw", "srv")
    d.link("srv", "page", kind="control")
    return d


def inside():
    d = Diagram(cols=4, rows=1, verdict="Limited: one program, but the network shares the engine's process",
                verdict_kind="limited", **GRID)
    d.block("hw", 0, 0, "Interface", ["converters"], role="hw")
    d.block("rt", 1, 0, "Engine threads", ["capture, render,", "processing"], role="native")
    d.block("net", 2, 0, "Gateway threads", ["state, designs,", "server, in the", "same process"], role="new")
    d.block("page", 3, 0, "Pages", ["unchanged"], role="ui")
    chain(d, ["hw", "rt"])
    d.link("rt", "net")
    d.link("net", "page", kind="control")
    return d


def frozen():
    d = Diagram(cols=4, rows=1, verdict="Rejected: the interpreter, numpy and scipy go with it",
                verdict_kind="bad", **GRID)
    d.block("eng", 0, 0, "Engine", ["compiled"], role="native")
    d.block("py", 1, 0, "Interpreter", ["packed with", "the program"], role="py")
    d.block("np", 2, 0, "numpy, scipy,", ["aiohttp and", "their libraries"], role="py")
    d.block("page", 3, 0, "Pages", ["unchanged"], role="ui")
    d.link("eng", "py")
    d.link("py", "np")
    d.link("np", "page", kind="control")
    return d


DIAGRAMS = {"framework_port_process": process, "framework_port_inside": inside, "framework_port_frozen": frozen}

# ---- the gateway's Python today, in lines (wc -l on main, frontend/), per part ---------------------------------------
# (part, lines a port writes again, lines a port drops)
PARTS = [
    ("Server, state and pages' services\n(gateway, calibration, impedance,\nfiles, data, recordings, accent)",
     3228 + 645 + 642 + 470 + 439 + 396 + 35, 0),
    ("Engine access\n(layout, engine, reader, results,\nshared memory, atomics)", 0, 242 + 297 + 139 + 89 + 47 + 75),
    ("Measurements and decoding\n(measure, monitor, FRA, lock-in, delta,\nlevel sweep, meters, impedance, units)",
     430 + 96 + 127 + 144 + 146 + 88 + 35 + 494 + 297, 641),
    ("Filter and calibration designs\n(generator filter, input filter,\ncalibration)", 492 + 332 + 350, 0),
    ("Recorder\n(core, record, export)", 472, 0),
]


def lines_figure():
    flow_style.configure()
    fig = plt.figure(figsize=(6.5, 2.9), constrained_layout=True)
    ax = fig.subplots()
    y = np.arange(len(PARTS))[::-1]
    keep = np.array([p[1] for p in PARTS])
    drop = np.array([p[2] for p in PARTS])
    ax.barh(y, keep, height=0.6, color=COLORS["primary"], edgecolor=COLORS["neutral"], linewidth=0.4,
            label="Written again in the compiled gateway")
    ax.barh(y, drop, left=keep, height=0.6, color=COLORS["highlight"], edgecolor=COLORS["neutral"], linewidth=0.4,
            label="Dropped: the engine's headers or results do it")
    for yi, k, dr in zip(y, keep, drop):
        ax.text(k + dr + 60, yi, f"{k + dr}", va="center", ha="left", color=COLORS["text"])
    ax.set_yticks(y, [p[0] for p in PARTS])
    ax.set_xlim(0, 6800)
    ax.set_xlabel("Lines of Python (wc -l)")
    fig.legend(loc="outside lower center", ncol=2)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"framework_port_lines.{ext}", dpi=600)
    plt.close(fig)
    for p in PARTS:
        print(f"{p[0].splitlines()[0]}: rewritten {p[1]}, dropped {p[2]}")
    print(f"total {keep.sum() + drop.sum()} (rewritten {keep.sum()}, dropped {drop.sum()})")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    lines_figure()
    print("total layout problems:", total)
