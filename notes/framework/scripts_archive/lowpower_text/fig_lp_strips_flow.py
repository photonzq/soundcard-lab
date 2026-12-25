"""Figure 442 of plan Section 151, framework_lp_strips_flow: low-power drawing with the margins' text at full
resolution, the design with margin strips (a flow diagram with flow_style.py; the layout check must pass; no numbers
in it). The plot's canvas at one pixel per CSS pixel takes the data, the grid and the text inside the plot area; the
tick labels and the units go to four strips over the margins at the screen's own pixels, painted only when what they
hold changes; the browser's compositor scales the canvas up and lays the strips over it, outside the area that
changes at every frame. The PNG to ../../figures/, the PDF to ../../research_records/lowpower_text/local/. No
arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "lowpower_text" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "page": ("The page's script", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "low": ("Drawn at one pixel per CSS pixel", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "full": ("Drawn at the screen's own pixels", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "browser": ("The browser's own work", FCOL["grey_accent"], _tint(FCOL["grey_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Each frame, and each change of a label",) + flow_style.LINES["data"][1:]
    d = Diagram(cols=3, rows=2,
                verdict="The margins' text is sharp at little cost; text inside the plot area stays soft",
                verdict_kind="limited", legend_ncol=2, cell_w=1.30, cell_h=0.84, gap_x=0.44, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("plot", 0, 0, "A plot's frame", ["data, grid,", "labels, units"], role="page")
    d.block("canvas", 1, 0, "The plot's canvas", ["data, grid and", "text inside the", "plot area"], role="low")
    d.block("ops", 1, 1, "The margins' text", ["tick labels and", "units, collected"], role="page")
    d.block("strips", 2, 1, "Four margin strips", ["painted only", "when they change"], role="full")
    d.block("comp", 2, 0, "The compositor", ["scales the canvas,", "lays the strips", "over the margins"],
            role="browser")
    d.link("plot", "canvas", sa="r", sb="l")
    d.link("plot", "ops", sa="b", sb="l")
    d.link("canvas", "comp", sa="r", sb="l")
    d.link("ops", "strips", sa="r", sb="l")
    d.link("strips", "comp", sa="t", sb="b")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_lp_strips_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
