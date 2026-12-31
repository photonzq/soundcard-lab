"""Figures of the plan's Section 181.4, the shared 3D-view module the user chose (way (b) of Section 181): one flow
diagram for each place the 2D drawing can live.
  framework_decay_gl_split_gl: the module draws by WebGL alone, and each page keeps its own 2D drawing and the choice
      between the two (limited: two drawings per page, and the 3D waterfall window's own copy of the 2D picture stays).
  framework_decay_gl_split_both: the module draws by WebGL or in 2D, the user's suggestion (good: one call a frame for
      each page and one 2D picture for all; the waterfall window's 2D drawing moves too).
The roles, lines and grid are those of fig_decay_gl_designs.py (Figures 530 to 532), imported from it. Diagrams with
flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the PDFs into the
git-ignored research_records/decay_gl/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_decay_gl_split.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
from fig_decay_gl_designs import FIG, LEFT_COL, LOCAL, grid  # noqa: E402  (sets the roles and lines on import)
from flow_style import Diagram  # noqa: E402


def gl_only():
    d = Diagram(cols=4, rows=2, verdict="Limited: each page keeps its own 2D drawing and chooses between the two",
                verdict_kind="limited", **grid(3))
    d.block("users", 0, 0, "3D views", ["waterfall, decay", "views, later the", "zoom's 3D view"], role="page")
    d.block("mod", 1, 0, "Shared module", ["WebGL alone:", "ring, floor,", "labels as text"], role="new")
    d.block("gl", 2, 0, "WebGL renderer", ["the waterfall's,", "unchanged"], role="shared")
    d.block("area", 3, 0, "Plot area", ["a WebGL canvas,", "text laid over"], role="page")
    d.block("own", 0, 1, "2D in each page", ["its own picture,", "floor and labels,", "and the choice"],
            role="limit", colspan=2)
    d.link("users", "mod", sa="r", sb="l")
    d.link("mod", "gl", sa="r", sb="l")
    d.link("gl", "area", sa="r", sb="l")
    d.link("users", "own", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def both():
    d = Diagram(cols=4, rows=2, verdict="Good: one call a frame for each page, one 2D picture for all",
                verdict_kind="good", **grid(3))
    d.block("users", 0, 0, "3D views", ["waterfall, decay", "views, later the", "zoom's 3D view"], role="page")
    d.block("mod", 1, 0, "Shared module", ["the choice and", "fallback, floor,", "labels"], role="new")
    d.block("gl", 2, 0, "WebGL renderer", ["the waterfall's,", "unchanged"], role="shared")
    d.block("area", 3, 0, "Plot area", ["drawn by WebGL", "or in 2D"], role="page")
    d.block("moved", 0, 1, "Waterfall moved", ["its 2D drawing", "too; its checks", "run again"], role="limit")
    d.block("pic", 2, 1, "2D picture", ["wf3d.js's stack,", "one for all"], role="shared")
    d.link("users", "mod", sa="r", sb="l")
    d.link("mod", "gl", sa="r", sb="l")
    d.link("gl", "area", sa="r", sb="l")
    d.link("mod", "pic", sa="b", sb="l", fa=0.75)
    d.link("pic", "area", sa="r", sb="b")
    d.link("mod", "moved", sa="b", sb="r", fa=0.25, kind="control")
    return d


FIGURES = {"framework_decay_gl_split_gl": gl_only, "framework_decay_gl_split_both": both}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
