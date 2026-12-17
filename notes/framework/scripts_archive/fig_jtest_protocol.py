"""The figure of jtest_protocol.md (Figure 1): the J-test's chain from the preset to the reading, with the two ways
the pattern reaches the converter under test, straight from the output stream when the converter is the output's own
device, or through the interface's digital output, from which the converter recovers its clock; and the limit of a
clock the converter shares with the input. Diagram with flow_style.py (the layout check must pass); no numbers in it.
Run:  python fig_jtest_protocol.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "eng": ("Engine", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "dev": ("Converter under test", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "hw": ("Interface's digital output", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the test is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples or readings",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Clock",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def protocol():
    d = Diagram(cols=6, rows=2, **GRID)
    d.block("pre", 0, 0, "J-test preset", ["Dunn's words,", "unscaled,", "no filter"], role="gw")
    d.block("out", 1, 0, "Output stream", ["exclusive, at", "the pattern's", "word length"], role="eng")
    d.block("dac", 2, 0, "Converter", ["digital volume", "off; its", "analog output"], role="dev")
    d.block("inp", 3, 0, "Input", ["gain for the", "tone near full", "scale, no clips"], role="eng")
    d.block("spec", 4, 0, "Spectrum", ["set for the", "J-test, then", "averaged"], role="eng")
    d.block("read", 5, 0, "Measurements", ["the lines, the", "jitter, marks", "on the spectrum"], role="page")
    d.block("dig", 1, 1, "Digital output", ["the converter", "recovers its", "clock from it"], role="hw")
    d.block("clk", 3, 1, "Shared clock", ["jitter common", "to both cancels", "in part"], role="limit")
    d.link("pre", "out", sa="r", sb="l")
    d.link("out", "dac", sa="r", sb="l")
    d.link("out", "dig", sa="b", sb="t")
    d.link("dig", "dac", sa="r", sb="b")
    d.link("dac", "inp", sa="r", sb="l")
    d.link("inp", "spec", sa="r", sb="l")
    d.link("spec", "read", sa="r", sb="l")
    d.link("clk", "inp", sa="t", sb="b", kind="control")
    return d


if __name__ == "__main__":
    problems = protocol().save(FIG / "framework_jtest_protocol")
    print("saved framework_jtest_protocol, problems:", len(problems))
    raise SystemExit(1 if problems else 0)
