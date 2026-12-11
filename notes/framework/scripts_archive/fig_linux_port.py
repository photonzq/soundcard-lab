"""Figures of the plan's section on the engine and the gateway on Linux (framework_plan.md, Section 37): the three ways
the engine can reach the audio interface on Linux.

  framework_linux_alsa: ALSA for both modes, the card itself for exclusive use and PipeWire's ALSA plugin for shared
      use, one library in the engine (chosen).
  framework_linux_pipewire: a native PipeWire stream for both modes (limited).
  framework_linux_portable: a portable audio library over ALSA and PipeWire (rejected).

Diagrams with flow_style.py (the layout check must pass), no numbers in the images.
Run:  python fig_linux_port.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "os": ("Linux audio system", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("New engine code", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Shared with the desktop",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=2, legend_ncol=3, top_extra=0.06)


def alsa():
    d = Diagram(cols=4, rows=2, verdict="Chosen: ALSA for both modes, the counterpart of the WASAPI layer",
                verdict_kind="good", **GRID)
    d.block("card", 0, 0, "Card", ["converters,", "kernel driver"], role="hw")
    d.block("pw", 1, 1, "PipeWire", ["mixes the", "desktop's streams"], role="os")
    d.block("plug", 2, 1, "ALSA plugin", ["PipeWire's PCM", "for shared use"], role="os")
    d.block("lay", 2, 0, "ALSA layer", ["positions, time", "stamps, xruns"], role="new")
    d.block("eng", 3, 0, "Engine", ["ingest, rings,", "processing"], role="native")
    d.link("card", "lay")  # exclusive: the card itself (hw:)
    d.link("card", "pw", sa="b", sb="l", kind="control")  # shared: through PipeWire and its ALSA plugin
    d.link("pw", "plug", kind="control")
    d.link("plug", "lay", sa="t", sb="b", kind="control")
    d.link("lay", "eng")
    return d


def pipewire():
    d = Diagram(cols=4, rows=1, verdict="Limited: the best desktop fit, but a second and larger interface",
                verdict_kind="limited", **GRID)
    d.block("card", 0, 0, "Card", ["converters,", "kernel driver"], role="hw")
    d.block("pw", 1, 0, "PipeWire", ["graph, nodes,", "its data thread"], role="os")
    d.block("lay", 2, 0, "PipeWire layer", ["callbacks in", "PipeWire's thread"], role="new")
    d.block("eng", 3, 0, "Engine", ["ingest, rings,", "processing"], role="native")
    d.link("card", "pw")
    d.link("pw", "lay")
    d.link("lay", "eng")
    return d


def portable():
    d = Diagram(cols=4, rows=1, verdict="Rejected: positions and discontinuities hidden from the ingest",
                verdict_kind="bad", **GRID)
    d.block("card", 0, 0, "Card", ["converters"], role="hw")
    d.block("sys", 1, 0, "ALSA or", ["PipeWire"], role="os")
    d.block("lib", 2, 0, "Portable", ["library: buffers", "without positions"], role="new")
    d.block("eng", 3, 0, "Engine", ["ingest without", "its time rules"], role="native")
    d.link("card", "sys")
    d.link("sys", "lib")
    d.link("lib", "eng")
    return d


DIAGRAMS = {"framework_linux_alsa": alsa, "framework_linux_pipewire": pipewire,
            "framework_linux_portable": portable}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
