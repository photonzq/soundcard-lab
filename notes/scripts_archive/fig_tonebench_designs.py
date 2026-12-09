"""Figures of the Tonebench analysis (../tonebench_analysis.md): two places for an intensity-graded scope and the filter
positions of Tonebench and of our program, one flow diagram each.
  intensity_in_page      the page accumulates the records it receives, as Tonebench does (limited: records committed
                         between two fetches are never counted)
  intensity_in_engine    the engine accumulates every triggered record and publishes a snapshot at the display rate;
                         the page only paints (suggested)
  filters_tonebench      Tonebench's patch positions: generator, pass-through and analysis, each per channel
  filters_ours           our filter places as built, with the additions the note suggests drawn dotted
Writes ../figures/<name>.png (600 dpi) and .pdf with flow_style.py; the layout check must pass for every figure.
Run:  python fig_tonebench_designs.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "acq": ("Acquisition process (engine or host)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "server": ("Server between acquisition and page", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Page in the browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "hw": ("Hardware", COLORS["neutral"], "#FFFFFF", "-"),
    "suggest": ("Suggested by this note", COLORS["brown_accent"], _tint(COLORS["highlight"], 0.55), (0, (1.5, 1.5))),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Not counted, or suggested",) + flow_style.LINES["optional"][1:]
GRID = dict(cell_w=1.10, cell_h=0.86, gap_x=0.34, gap_y=0.50, legend_rows=2, legend_ncol=3)


def chain(d, keys):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b)


def in_page():
    d = Diagram(cols=5, rows=2, verdict="Limited: only the records that reach the page are counted, at most one per "
                                         "display update", verdict_kind="limited", **GRID)
    d.block("cap", 0, 0, "Capture", ["samples from", "the converter"], role="acq")
    d.block("trg", 1, 0, "Trigger", ["finds every", "record"], role="acq")
    d.block("new", 2, 0, "Newest record", ["minimum and", "maximum per", "pixel column"], role="acq")
    d.block("srv", 3, 0, "Server", ["sends it when", "the page asks"], role="server")
    d.block("buf", 4, 0, "Hit buffer", ["decays, then adds", "the record's", "column spans"], role="page")
    d.block("skip", 1, 1, "Records between", ["two requests:", "never drawn,", "never counted"], role="acq")
    d.block("paint", 4, 1, "Paint", ["colour map or", "channel colour"], role="page")
    chain(d, ["cap", "trg", "new", "srv", "buf"])
    d.link("trg", "skip", sa="b", sb="t", kind="optional")
    d.link("buf", "paint", sa="b", sb="t")
    return d


def in_engine():
    d = Diagram(cols=5, rows=2, verdict="Suggested: the engine counts every triggered record; the page only paints",
                verdict_kind="good", **GRID)
    d.block("cap", 0, 0, "Capture thread", ["raw ring"], role="acq")
    d.block("trg", 1, 0, "Trigger", ["every record,", "in time order"], role="acq")
    d.block("buf", 2, 0, "Hit buffer", ["every record's", "spans, with a", "growing weight"], role="acq")
    d.block("snap", 3, 0, "Snapshot", ["at the display", "rate, 8-bit", "per channel"], role="acq")
    d.block("srv", 4, 0, "Gateway", ["forwards it as", "a binary frame"], role="server")
    d.block("paint", 4, 1, "Page", ["paints with the", "colour maps"], role="page")
    d.block("norm", 2, 1, "Rescale", ["now and then,", "so the weights", "stay finite"], role="acq")
    chain(d, ["cap", "trg", "buf", "snap", "srv"])
    d.link("buf", "norm", sa="b", sb="t", both=True)
    d.link("srv", "paint", sa="b", sb="t")
    return d


def filters_tonebench():
    d = Diagram(cols=4, rows=3, verdict="Tonebench: a patch per channel in three places; measurement runs switch "
                                         "the analysis patch off", verdict_kind="open", **GRID)
    d.block("gen", 0, 0, "Generator", ["stimulus"], role="acq")
    d.block("gp", 1, 0, "Generator patch", ["left, right"], role="acq")
    d.block("dac", 2, 0, "Output", ["converter"], role="hw")
    d.block("dut", 3, 0, "Device under", ["test"], role="hw")
    d.block("pt", 1, 1, "Pass-through", ["patch: input", "back to output"], role="acq")
    d.block("disp", 0, 2, "FFT and", ["displays"], role="page")
    d.block("ap", 1, 2, "Analysis patch", ["left, right"], role="acq")
    d.block("adc", 3, 2, "Input", ["converter"], role="hw")
    chain(d, ["gen", "gp", "dac", "dut"])
    d.link("dut", "adc", sa="b", sb="t")
    d.link("adc", "ap", sa="l", sb="r")
    d.link("ap", "disp", sa="l", sb="r")
    a = d.blocks["adc"].side("l", 0.85)
    p = d.blocks["pt"].side("r", 0.3)
    xm = (d.blocks["pt"].x + d.blocks["pt"].w + d.blocks["dac"].x) / 2 + 0.20
    d.link(a, "pt", sb="r", fb=0.3, via=[(xm, a[1]), (xm, p[1])])
    q = d.blocks["pt"].side("r", 0.75)
    b = d.blocks["dac"].side("b", 0.3)
    d.link(q, "dac", sb="b", fb=0.3, via=[(b[0], q[1])])
    return d


def filters_ours():
    d = Diagram(cols=4, rows=3, verdict="Ours as built, with the additions this note suggests drawn dotted",
                verdict_kind="open", **GRID)
    d.block("gen", 0, 0, "Generator", ["in the engine"], role="acq")
    d.block("sf", 1, 0, "Stimulus filter", ["tones in closed", "form, periodic", "tables circularly"],
            role="suggest")
    d.block("dac", 2, 0, "Output", ["converter"], role="hw")
    d.block("dut", 3, 0, "Device under", ["test"], role="hw")
    d.block("raw", 2, 1, "Raw ring", ["lock-in, FRA,", "recorder read", "it raw"], role="acq")
    d.block("disp", 0, 2, "Scope, spectra,", ["meters"], role="page")
    d.block("flt", 1, 2, "Input filter stage", ["high-, low-pass,", "equaliser"], role="acq")
    d.block("add", 2, 2, "Notch, peaking,", ["linear-phase FIR"], role="suggest")
    d.block("adc", 3, 2, "Input", ["converter"], role="hw")
    d.link("gen", "sf", kind="optional")
    d.link("sf", "dac", kind="optional")
    d.link("dac", "dut")
    d.link("dut", "adc", sa="b", sb="t")
    # as built, the generator feeds the output directly: under the top row, through the gap
    g = d.blocks["gen"].side("b", 0.5)
    t = d.blocks["dac"].side("b", 0.3)
    y = g[1] - 0.20
    d.link(g, "dac", sb="b", fb=0.3, via=[(g[0], y), (t[0], y)])
    a = d.blocks["adc"].side("t", 0.2)
    d.link(a, "raw", sb="r", via=[(a[0], d.blocks["raw"].side("r")[1])])
    f = d.blocks["flt"].side("t", 0.5)
    d.link("raw", "flt", sa="l", sb="t", via=[(f[0], d.blocks["raw"].side("l")[1])])
    d.link("add", "flt", sa="l", sb="r", fa=0.3, fb=0.3, kind="optional")
    d.link("flt", "disp", sa="l", sb="r")
    return d


FIGURES = {
    "intensity_in_page": in_page,
    "intensity_in_engine": in_engine,
    "filters_tonebench": filters_tonebench,
    "filters_ours": filters_ours,
}

if __name__ == "__main__":
    total = 0
    for name, build in FIGURES.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", (FIG / name).with_suffix(".png").name, "problems:", len(problems))
    print("total problems:", total)
