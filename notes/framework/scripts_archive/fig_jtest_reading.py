"""Figures of the plan's section on reading the J-test (framework_plan.md, Section 87): one flow diagram for each place
the reading could take.
  framework_jtest_measurements: the gateway reads the J-test's lines from the main page's spectrum, as it reads the
      intermodulation products, and the Measurements panel shows them with markers on the spectrum (good).
  framework_jtest_meters: the engine's demodulators measure the lines coherently and the Meters page lists them
      (limited: at most eight lines at once, and the converter must run on the interface's own clock).
  framework_jtest_page: a page of its own, or the Generator page (bad: a page of its own repeats the spectrum's
      settings and averaging, and the Generator page's preview shows the stimulus, not the converter's output).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_jtest_reading.py [figure name ...]   (all of them without a name)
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
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples or readings",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings and state",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def measurements():
    d = Diagram(cols=6, rows=2, verdict="Good: the spectrum, its settings and its averaging serve the reading as "
                "they serve the intermodulation", verdict_kind="good", **GRID)
    d.block("pre", 0, 0, "J-test preset", ["Dunn's words,", "unnormalised,", "at gain one"], role="gw")
    d.block("out", 1, 0, "Output stream", ["exclusive, at", "the preset's", "word length"], role="eng")
    d.block("dac", 2, 0, "Converter", ["recovers the", "clock; its", "analog output"], role="dev")
    d.block("spec", 3, 0, "Input spectrum", ["long FFT,", "low-sidelobe", "window, averaged"], role="eng")
    d.block("read", 4, 0, "J-test reading", ["each line, its", "expected level,", "floor, jitter"], role="gw")
    d.block("page", 5, 0, "Main page", ["Measurements", "table; markers", "on the spectrum"], role="page")
    d.block("cond", 4, 1, "Conditions", ["preset, level,", "filter, output", "mode and format"], role="gw")
    d.link("pre", "out", sa="r", sb="l")
    d.link("out", "dac", sa="r", sb="l")
    d.link("dac", "spec", sa="r", sb="l")
    d.link("spec", "read", sa="r", sb="l")
    d.link("read", "page", sa="r", sb="l")
    d.link("cond", "read", sa="t", sb="b", kind="control")
    return d


def meters():
    d = Diagram(cols=6, rows=2, verdict="Limited: at most eight lines at once, and only for a converter on the "
                "interface's own clock", verdict_kind="limited", **GRID)
    d.block("pre", 0, 0, "J-test preset", ["Dunn's words,", "unnormalised,", "at gain one"], role="gw")
    d.block("out", 1, 0, "Output stream", ["exclusive, at", "the preset's", "word length"], role="eng")
    d.block("dac", 2, 0, "Converter", ["recovers the", "clock; its", "analog output"], role="dev")
    d.block("dem", 3, 0, "Demodulators", ["one per line,", "at most eight", "at a time"], role="limit")
    d.block("step", 4, 0, "Gateway", ["steps through", "the lines;", "keeps a table"], role="gw")
    d.block("page", 5, 0, "Meters page", ["the lines'", "table"], role="page")
    d.block("clk", 3, 1, "One clock", ["lines coherent", "only if the", "converter follows"], role="limit")
    d.link("pre", "out", sa="r", sb="l")
    d.link("out", "dac", sa="r", sb="l")
    d.link("dac", "dem", sa="r", sb="l")
    d.link("dem", "step", sa="r", sb="l", both=True)
    d.link("step", "page", sa="r", sb="l")
    d.link("clk", "dem", sa="t", sb="b", kind="control")
    return d


def page():
    d = Diagram(cols=6, rows=2, verdict="Bad: a page of its own repeats the spectrum; the Generator page shows the "
                "stimulus, not the converter", verdict_kind="bad", **GRID)
    d.block("pre", 0, 0, "J-test preset", ["Dunn's words,", "unnormalised,", "at gain one"], role="gw")
    d.block("out", 1, 0, "Output stream", ["exclusive, at", "the preset's", "word length"], role="eng")
    d.block("dac", 2, 0, "Converter", ["recovers the", "clock; its", "analog output"], role="dev")
    d.block("spec", 3, 0, "Input spectrum", ["the same", "engine", "spectrum"], role="eng")
    d.block("own", 4, 0, "J-test page", ["its own FFT", "settings and", "averaging again"], role="limit")
    d.block("user", 5, 0, "User", ["switches", "between pages"], role="page")
    d.block("prev", 1, 1, "Preview", ["Generator page:", "the output as", "sent, unconverted"], role="limit")
    d.link("pre", "out", sa="r", sb="l")
    d.link("out", "dac", sa="r", sb="l")
    d.link("dac", "spec", sa="r", sb="l")
    d.link("spec", "own", sa="r", sb="l")
    d.link("own", "user", sa="r", sb="l")
    d.link("out", "prev", sa="b", sb="t")
    return d


DIAGRAMS = {"framework_jtest_measurements": measurements, "framework_jtest_meters": meters,
            "framework_jtest_page": page}

if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or list(DIAGRAMS)
    total = 0
    for name in names:
        problems = DIAGRAMS[name]().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    raise SystemExit(1 if total else 0)
