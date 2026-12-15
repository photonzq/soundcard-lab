"""Figures of the plan's section on the X-Y display (framework_plan.md, Section 76): one flow diagram per design
considered, drawn with flow_style.py (its layout check must pass; no numbers in the diagrams).

  framework_xy_window: chosen. A browser window of its own, opened from the main page's scope. The engine sends every
    frame while the points asked for allow it; the gateway passes the main page's traces; the main page forwards each
    to the window, which says hello once a second, and while the hellos come asks for every frame of the span.
  framework_xy_dialog: limited. A non-modal dialog over the main page, fed by the main page's traces; its plot has
    only the room the main page's window leaves.
  framework_xy_page: limited. A page of its own with its own scope traces; the gateway keeps one set of scope settings
    for every page, so it would have to serve the largest point count any page asks for (a gateway change), and the
    page would still follow the span and trigger set on the main page.

And the two designs of its colour grading (Section 76.6), both open:
  framework_xy_grade_engine: the engine adds every frame of the stream to an X-Y picture with its persistence's
    per-sample rule, a second persistence state beside the scope's, and sends the picture through the gateway and the
    main page to the window; the window sends the ranges back the same way.
  framework_xy_grade_window: the window adds each trace the main page posts to a picture of its own with the same
    rules in JavaScript; the gateway sends at most one trace per pass of its loop, so only part of the stream counts.

Run:  python fig_xy_display.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "server": ("Engine and gateway", COLORS["neutral"], "#FFFFFF", "-"),
    "main": ("Main page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "xy": ("X–Y display", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "limit": ("What limits the design", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Traces",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Requests and hellos",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.35, cell_h=0.86, gap_x=0.95, gap_y=0.7, legend_rows=2, legend_ncol=2, top_extra=0.06)


def window_flow():
    d = Diagram(cols=4, rows=2, verdict="Chosen: a window of its own, fed by the main page; no gateway change",
                verdict_kind="good", **GRID)
    d.block("engine", 0, 0, "Engine", ["every frame if", "the points asked", "for allow it"], role="server")
    d.block("gw", 1, 0, "Gateway", ["one set of scope", "settings for every", "page"], role="server")
    d.block("main", 2, 0, "Main page", ["its scope plot;", "each trace passed", "on as it comes"], role="main")
    d.block("xy", 3, 0, "X–Y window", ["one input against", "another; equal or", "independent scales"], role="xy")
    d.block("ask", 2, 1, "Points asked for", ["every frame of", "the span while", "the hellos come"], role="main")
    d.link("engine", "gw", label="trace")
    d.link("gw", "main", label="trace")
    d.link("main", "xy", label="posted")
    d.link("xy", "ask", sa="b", sb="r", label="hello each second", kind="control", label_side="below")
    d.link("ask", "gw", sa="l", sb="b", label="points", kind="control", label_side="below")
    return d


def dialog_flow():
    d = Diagram(cols=4, rows=1, verdict="Limited: a dialog over the main page; its plot has only the room the page leaves",
                verdict_kind="limited", **GRID)
    d.block("engine", 0, 0, "Engine", ["every frame if", "the points asked", "for allow it"], role="server")
    d.block("gw", 1, 0, "Gateway", ["one set of scope", "settings for every", "page"], role="server")
    d.block("main", 2, 0, "Main page", ["its scope plot;", "each trace drawn", "twice"], role="main")
    d.block("dlg", 3, 0, "X–Y dialog", ["non-modal, inside", "the main page's", "window"], role="limit")
    d.link("engine", "gw", label="trace")
    d.link("gw", "main", label="trace")
    d.link("main", "dlg", label="same trace")
    d.group(["main", "dlg"], "the main page's browser window", color=COLORS["purple_accent"], pad=0.12)
    return d


def page_flow():
    d = Diagram(cols=3, rows=2, verdict="Limited: a page of its own needs the gateway to serve two point counts",
                verdict_kind="limited", **GRID)
    d.block("engine", 0, 0, "Engine", ["every frame if", "the points asked", "for allow it"], role="server")
    d.block("gw", 1, 0, "Gateway", ["would serve the", "largest count any", "page asks for"], role="limit")
    d.block("page", 2, 0, "X–Y page", ["its own scope", "traces, every", "frame"], role="xy")
    d.block("main", 2, 1, "Main page", ["sets the span", "and the trigger", "for both"], role="main")
    d.link("engine", "gw", label="trace")
    d.link("page", "gw", sa="l", sb="r", fa=0.3, fb=0.3, label="every frame", kind="control")
    d.link("gw", "page", fa=0.72, fb=0.72, label="traces", label_side="below")
    d.link("gw", "main", sa="b", sb="l", fa=0.35, fb=0.3, label="the same traces", label_side="below")
    d.link("main", "gw", sa="l", sb="b", fa=0.75, fb=0.75, label="span, trigger", kind="control", label_side="below")
    return d


def grade_engine_flow():
    d = Diagram(cols=4, rows=2, verdict="Open: every frame counted; the engine, its results layout and the gateway change",
                verdict_kind="open", **GRID)
    d.block("engine", 0, 0, "Engine", ["every frame of", "the stream into", "an X–Y picture"], role="limit")
    d.block("gw", 1, 0, "Gateway", ["deflates and", "forwards the", "picture"], role="limit")
    d.block("main", 2, 0, "Main page", ["posts the", "picture on"], role="main")
    d.block("xy", 3, 0, "X–Y window", ["draws it through", "the colour", "tables"], role="xy")
    d.block("set", 2, 1, "Picture settings", ["channels, ranges,", "size, length"], role="main")
    d.link("engine", "gw", label="picture")
    d.link("gw", "main", label="picture")
    d.link("main", "xy", label="posted")
    d.link("xy", "set", sa="b", sb="r", label="ranges", kind="control", label_side="below")
    d.link("set", "gw", sa="l", sb="b", label="settings", kind="control", label_side="below")
    return d


def grade_window_flow():
    d = Diagram(cols=4, rows=1, verdict="Open: no engine change; only the traces the window receives count",
                verdict_kind="open", **{**GRID, "legend_ncol": 3})
    d.block("engine", 0, 0, "Engine", ["every frame if", "the points asked", "for allow it"], role="server")
    d.block("gw", 1, 0, "Gateway", ["at most one", "trace per pass", "of its loop"], role="limit")
    d.block("main", 2, 0, "Main page", ["posts each", "trace on"], role="main")
    d.block("xy", 3, 0, "X–Y window", ["adds each trace", "to a picture", "of its own"], role="xy")
    d.link("engine", "gw", label="traces")
    d.link("gw", "main", label="one per pass")
    d.link("main", "xy", label="posted")
    return d


if __name__ == "__main__":
    traces = flow_style.LINES["data"]
    for name, make in [("framework_xy_window", window_flow), ("framework_xy_dialog", dialog_flow),
                       ("framework_xy_page", page_flow), ("framework_xy_grade_engine", grade_engine_flow),
                       ("framework_xy_grade_window", grade_window_flow)]:
        # the engine's grading sends pictures, not traces, along its solid lines
        flow_style.LINES["data"] = (("Pictures",) + traces[1:]) if name == "framework_xy_grade_engine" else traces
        problems = make().save(FIG / name)
        print(f"saved {name} problems:", len(problems))
