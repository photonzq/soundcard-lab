"""Figure 438 of plan Section 150, framework_wf_passes_flow: what one new slice of the 3D waterfall window and the frame
after it do, a flow diagram with flow_style.py (the layout check must pass; no numbers in the diagram). The row's levels
per pixel column, the picture shifted by clearing the spare canvas and copying the picture into it, the new slice's
line and fill; then the frame: the plot canvas filled, the picture copied onto it, the floor and the labels drawn, and
the browser's commit and compositing of the changed canvas. The passes over a whole picture-sized canvas are marked.
The PNG to ../../figures/, the PDF to ../../research_records/waterfall_speed/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_speed" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "page": ("Main page", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "js": ("The window's script", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "pass": ("A pass over the whole picture", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "--"),
        "draw": ("Lines, fills and text drawn", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "browser": ("The browser's own work", FCOL["grey_accent"], _tint(FCOL["grey_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Each new slice, then its frame",) + flow_style.LINES["data"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Each new slice and its frame pass over a picture-sized canvas about five times",
                verdict_kind="limited", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("row", 0, 0, "A row", ["posted by the", "main page"], role="page")
    d.block("cols", 1, 0, "Column levels", ["the bins of each", "pixel column"], role="js")
    d.block("shift", 2, 0, "The shift", ["spare cleared,", "picture copied", "one step"], role="pass")
    d.block("slice", 3, 0, "The new slice", ["its line and fill,", "behind"], role="draw")
    d.block("fill", 3, 1, "The plot canvas", ["filled for", "the frame"], role="pass")
    d.block("copy", 2, 1, "The picture", ["copied onto", "the plot"], role="pass")
    d.block("labels", 1, 1, "Floor and labels", ["drawn again"], role="draw")
    d.block("comp", 0, 1, "The browser", ["commits and", "composites the", "changed canvas"], role="browser")
    d.link("row", "cols", sa="r", sb="l")
    d.link("cols", "shift", sa="r", sb="l")
    d.link("shift", "slice", sa="r", sb="l")
    d.link("slice", "fill", sa="b", sb="t")
    d.link("fill", "copy", sa="l", sb="r")
    d.link("copy", "labels", sa="l", sb="r")
    d.link("labels", "comp", sa="l", sb="r")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_wf_passes_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
