"""Figures of the plan's section on the input's gains and the choice of microphone (framework_plan.md, Section 37.9):
the ways considered to set the input's gains, to reach PipeWire, and to map the channels.

  framework_input_gains: the engine sets the card's digital gains itself in exclusive mode and PipeWire's volume
      through PipeWire's tools in shared mode, reading each control's kind from the codec's description (chosen).
  framework_input_behind: the card's mixer written behind PipeWire, which puts its own volume back (rejected).
  framework_input_exclusive: unity gains in exclusive mode only, shared mode left to PipeWire (limited).
  framework_input_pwlib: PipeWire's library linked into the engine (limited).
  framework_input_guess: PipeWire's base volume worked out from the card's mixer (rejected).
  framework_input_map: the channels mapped once at the input, for every reader (chosen).
  framework_input_mapview: the channels mapped for the display only (rejected).

Diagrams with flow_style.py (the layout check must pass), no numbers in the images.
Run:  python fig_input_controls.py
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
    "page": ("Gateway and pages", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "library": ("Library inside the engine", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or readings",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Gain settings",) + flow_style.LINES["control"][1:]
flow_style.LINES["feedback"] = ("Setting put back",) + flow_style.LINES["feedback"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.36, gap_y=0.42, legend_rows=2, legend_ncol=3, top_extra=0.06)


def gains():
    d = Diagram(cols=4, rows=2, verdict="Chosen: the card in exclusive mode, PipeWire's volume in shared mode",
                verdict_kind="good", **GRID)
    d.block("card", 0, 0, "Card's mixer", ["analog and", "digital gains"], role="hw")
    d.block("eng", 2, 0, "Input controls", ["kinds; digital", "gains at unity"], role="new")
    d.block("page", 3, 0, "Input dialog", ["shows the gains,", "offers analog"], role="page")
    d.block("pw", 0, 1, "PipeWire", ["its route sets", "the mixer"], role="os")
    d.block("tools", 1, 1, "PipeWire's tools", ["base volume,", "routes"], role="os")
    d.block("codec", 2, 1, "Codec's", ["description: node", "and pin of each"], role="hw")
    d.link("eng", "card", sa="l", sb="r", kind="control", label="exclusive")
    d.link("eng", "tools", sa="b", sb="t", fa=0.25, kind="control", label="shared", label_at=1)
    d.link("tools", "pw", sa="l", sb="r", kind="control")
    d.link("pw", "card", sa="t", sb="b", kind="control")
    d.link("codec", "eng", sa="t", sb="b", fa=0.5, fb=0.75)
    d.link("eng", "page", both=True)
    return d


def behind():
    d = Diagram(cols=3, rows=1, verdict="Rejected: the card written behind PipeWire, which puts its volume back",
                verdict_kind="bad", **GRID)
    d.block("pw", 0, 0, "PipeWire", ["keeps its own", "route volume"], role="os")
    d.block("card", 1, 0, "Card's mixer", ["analog and", "digital gains"], role="hw")
    d.block("eng", 2, 0, "Input controls", ["writes the", "mixer directly"], role="new")
    d.link("eng", "card", sa="l", sb="r", kind="control")
    d.link("pw", "card", sa="r", sb="l", kind="feedback")
    return d


def exclusive():
    d = Diagram(cols=4, rows=2, verdict="Limited: unity gains in exclusive mode only, shared mode left to PipeWire",
                verdict_kind="limited", **GRID)
    d.block("card", 0, 0, "Card's mixer", ["analog and", "digital gains"], role="hw")
    d.block("eng", 2, 0, "Input controls", ["sets the card", "when it owns it"], role="new")
    d.block("page", 3, 0, "Input dialog", ["a warning in", "shared mode"], role="page")
    d.block("pw", 0, 1, "PipeWire", ["its route keeps", "its own gains"], role="os")
    d.link("eng", "card", sa="l", sb="r", kind="control", label="exclusive")
    d.link("pw", "card", sa="t", sb="b", kind="control")
    d.link("eng", "page")
    return d


def pwlib():
    d = Diagram(cols=4, rows=1, verdict="Limited: exact, but a second audio interface in the engine",
                verdict_kind="limited", **GRID)
    d.block("card", 0, 0, "Card's mixer", ["analog and", "digital gains"], role="hw")
    d.block("pw", 1, 0, "PipeWire", ["its route sets", "the mixer"], role="os")
    d.block("lib", 2, 0, "PipeWire's", ["library, a new", "dependency"], role="library")
    d.block("eng", 3, 0, "Input controls", ["base volume,", "routes"], role="new")
    d.link("eng", "lib", sa="l", sb="r", kind="control")
    d.link("lib", "pw", sa="l", sb="r", kind="control")
    d.link("pw", "card", sa="l", sb="r", kind="control")
    return d


def guess():
    d = Diagram(cols=3, rows=1, verdict="Rejected: PipeWire's rule guessed from the mixer, and no choice of route",
                verdict_kind="bad", bottom_extra=0.30, **GRID)
    d.block("card", 0, 0, "Card's mixer", ["each control's", "range in dB"], role="hw")
    d.block("eng", 1, 0, "Input controls", ["a volume from", "the ranges"], role="new")
    d.block("pw", 2, 0, "PipeWire", ["splits it by", "its own rule"], role="os")
    d.link("card", "eng")
    d.link("eng", "pw", kind="control")
    # PipeWire sets the mixer: a path under the row of blocks, clear of the engine's lower edge
    px, py = d.blocks["pw"].side("b", 0.5)
    cx, cy = d.blocks["card"].side("b", 0.5)
    d.link("pw", "card", sa="b", sb="b", kind="control", via=[(px, py - 0.24), (cx, cy - 0.24)])
    return d


def mapped():
    d = Diagram(cols=3, rows=1, verdict="Chosen: the channels mapped once, at the input, for every reader",
                verdict_kind="good", **GRID)
    d.block("st", 0, 0, "Input stream", ["left and right", "channels"], role="hw")
    d.block("map", 1, 0, "Channel map", ["In 1 and In 2", "from them"], role="new")
    d.block("rd", 2, 0, "Every reader", ["scope, meters,", "recorder, FRA"], role="native")
    d.link("st", "map")
    d.link("map", "rd")
    return d


def mapview():
    d = Diagram(cols=3, rows=2, verdict="Rejected: mapped for the display only, so the recordings disagree with it",
                verdict_kind="bad", **GRID)
    d.block("st", 0, 0, "Input stream", ["left and right", "channels"], role="hw")
    d.block("map", 1, 0, "Channel map", ["for the", "display only"], role="new")
    d.block("view", 2, 0, "Scope, meters", ["the mapped", "channels"], role="native")
    d.block("rec", 2, 1, "Recorder,", ["FRA: the", "raw channels"], role="native")
    d.link("st", "map")
    d.link("map", "view")
    d.link("st", "rec", sa="b", sb="l")
    return d


DIAGRAMS = {"framework_input_gains": gains, "framework_input_behind": behind,
            "framework_input_exclusive": exclusive, "framework_input_pwlib": pwlib,
            "framework_input_guess": guess, "framework_input_map": mapped, "framework_input_mapview": mapview}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
