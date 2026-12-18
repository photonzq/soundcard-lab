"""Figures of plan Section 92 (the PLL's frequency in the lock-in's traces and recording): one flow diagram for each
way the frequency could reach the history.
  framework_pll_trace_stream: the engine writes each PLL's frequency into the lock-in stream beside the demodulators'
      X and Y at every output, so the page's history, the strip chart, the history on disk and Save CSV take it as they
      take X and Y (good).
  framework_pll_trace_snapshot: the gateway takes the frequency from each lock-in snapshot into a series of its own
      and the page keeps another (limited: ten samples a second at most, a series beside the frames).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_pll_trace.py [figure name ...]   (all of them without a name)
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "eng": ("Engine", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "disk": ("Files in the data folder", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Frames or readings",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Snapshots",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def stream():
    d = Diagram(cols=5, rows=2, verdict="Good: the frequency at every output, on the frames' own time, wherever "
                "X and Y go", verdict_kind="good", **GRID)
    d.block("pll", 0, 0, "PLL", ["its frequency", "at each", "output"], role="eng")
    d.block("str", 1, 0, "Lock-in stream", ["X and Y, and", "each PLL's", "frequency"], role="eng")
    d.block("gw", 2, 0, "Gateway history", ["frames on", "capture time"], role="gw")
    d.block("page", 3, 0, "Lock-in page", ["strip chart:", "the frequency", "as a quantity"], role="page")
    d.block("csv", 4, 0, "Save CSV", ["a column for", "each PLL"], role="page")
    d.block("disk", 2, 1, "Start saving", ["the frequency", "in the history's", "files"], role="disk")
    d.link("pll", "str", sa="r", sb="l")
    d.link("str", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("page", "csv", sa="r", sb="l")
    d.link("gw", "disk", sa="b", sb="t")
    return d


def snapshot():
    d = Diagram(cols=5, rows=2, verdict="Limited: snapshots at most ten a second, a series beside the frames",
                verdict_kind="limited", **GRID)
    d.block("pll", 0, 0, "PLL", ["its frequency", "in each", "snapshot"], role="eng")
    d.block("snap", 1, 0, "Snapshots", ["at most", "ten a second;", "some skipped"], role="limit")
    d.block("gw", 2, 0, "Gateway series", ["the frequency", "against capture", "time, apart"], role="gw")
    d.block("page", 3, 0, "Lock-in page", ["strip chart", "from its own", "series"], role="page")
    d.block("csv", 4, 0, "Save CSV", ["the series", "beside the", "frames"], role="page")
    d.block("disk", 2, 1, "Start saving", ["a file of", "its own"], role="disk")
    d.link("pll", "snap", sa="r", sb="l", kind="control")
    d.link("snap", "gw", sa="r", sb="l", kind="control")
    d.link("gw", "page", sa="r", sb="l")
    d.link("page", "csv", sa="r", sb="l")
    d.link("gw", "disk", sa="b", sb="t")
    return d


DIAGRAMS = {"framework_pll_trace_stream": stream, "framework_pll_trace_snapshot": snapshot}

if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or list(DIAGRAMS)
    total = 0
    for name in names:
        problems = DIAGRAMS[name]().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    raise SystemExit(1 if total else 0)
