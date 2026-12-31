"""Figures of the plan's section on the FRA page's decay views drawn by the 3D waterfall's WebGL engine
(framework_plan.md, Section 181): one flow diagram for each way the section weighs.
  framework_decay_gl_copy: way (a), the waterfall window's WebGL glue copied into fra_decay.js around the shared
      renderer (limited: the decay views alone, and two copies of the glue to keep in step).
  framework_decay_gl_module: way (b), the glue moved into a module of its own that the waterfall window, the decay
      views and later the zoom spectrum's 3D view use (good: one engine for the three 3D views; the largest change).
  framework_decay_gl_none: way (c), the decay views drawn on the processor as now (limited: nothing to do, but no
      WebGL drawing and no perspective view).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/decay_gl/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_decay_gl_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "decay_gl" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "data": ("Data from the gateway", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "shared": ("Shared as it is today", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "new": ("Added by the way", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the way is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Slices, levels or pictures",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings, or what limits the way",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
WIDE = 2 * CELL_W + GAP_X
LEFT_COL = (CELL_W / 2) / WIDE


def grid(legend_rows):
    """The diagrams' common grid, with as many legend rows as the legend's two columns need."""
    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,
                top_extra=0.06)


def copy():
    d = Diagram(cols=5, rows=2, verdict="Limited: WebGL for the decay views alone, with a second copy of the "
                "glue to keep in step", verdict_kind="limited", **grid(3))
    d.block("slices", 0, 0, "Decay slices", ["the stack the", "gateway computes"], role="data")
    d.block("glue", 1, 0, "Glue in the dialog", ["WebGL or 2D,", "fallback, ring,", "floor, labels"], role="new")
    d.block("gl", 2, 0, "WebGL renderer", ["the waterfall's,", "unchanged"], role="shared")
    d.block("area", 3, 0, "Plot area", ["a WebGL canvas,", "text laid over"], role="page")
    d.block("dialog", 4, 0, "Decay dialog", ["oblique view", "as drawn now"], role="page")
    d.block("cpu", 1, 1, "2D drawing", ["kept as the", "fallback"], role="shared")
    d.block("twice", 2, 1, "Two copies", ["of the glue, each", "fix made in both"], role="limit", colspan=2)
    d.link("slices", "glue", sa="r", sb="l")
    d.link("glue", "gl", sa="r", sb="l")
    d.link("gl", "area", sa="r", sb="l")
    d.link("area", "dialog", sa="r", sb="l")
    d.link("glue", "cpu", sa="b", sb="t", kind="control")
    d.link("gl", "twice", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def module():
    d = Diagram(cols=5, rows=2, verdict="Good: one engine for the three 3D views; the largest change, the "
                "waterfall's checks to pass again", verdict_kind="good", **grid(4))
    d.block("users", 0, 0, "3D views", ["waterfall, decay", "views, later the", "zoom's 3D view"], role="page")
    d.block("mod", 1, 0, "Shared module", ["WebGL or 2D,", "fallback, ring,", "floor, labels"], role="new")
    d.block("gl", 2, 0, "WebGL renderer", ["the waterfall's,", "unchanged"], role="shared")
    d.block("area", 3, 0, "Plot area", ["a WebGL canvas,", "text laid over"], role="page")
    d.block("persp", 4, 0, "Perspective view", ["the same camera", "for every view"], role="new")
    d.block("cpu", 1, 1, "2D drawing", ["kept as the", "fallback"], role="shared")
    d.block("rework", 2, 1, "Waterfall reworked", ["its glue moved", "out; its checks", "run again"],
            role="limit", colspan=2)
    d.link("users", "mod", sa="r", sb="l")
    d.link("mod", "gl", sa="r", sb="l")
    d.link("gl", "area", sa="r", sb="l")
    d.link("area", "persp", sa="r", sb="l")
    d.link("mod", "cpu", sa="b", sb="t", kind="control")
    d.link("gl", "rework", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def none():
    d = Diagram(cols=4, rows=2, verdict="Limited: nothing to do, but no WebGL drawing and no perspective view",
                verdict_kind="limited", **grid(3))
    d.block("slices", 0, 0, "Decay slices", ["the stack the", "gateway computes"], role="data")
    d.block("cpu", 1, 0, "2D drawing", ["the slices painted", "into a picture", "on the processor"], role="shared")
    d.block("kept", 2, 0, "Picture kept", ["until a setting", "or the size", "changes"], role="shared")
    d.block("dialog", 3, 0, "Decay dialog", ["oblique view", "only"], role="page")
    d.block("cost", 1, 1, "Repaint cost", ["each change paints", "every slice again,", "not measured"],
            role="limit", colspan=2)
    d.link("slices", "cpu", sa="r", sb="l")
    d.link("cpu", "kept", sa="r", sb="l")
    d.link("kept", "dialog", sa="r", sb="l")
    d.link("cpu", "cost", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


FIGURES = {"framework_decay_gl_copy": copy, "framework_decay_gl_module": module, "framework_decay_gl_none": none}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
