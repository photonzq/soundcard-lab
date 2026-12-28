"""Figure 494 of plan Section 170, framework_panel_capture: what a picture of a plot panel taken by the page itself would
hold (a flow diagram with flow_style.py; the layout check must pass; no numbers in it). Every plot is drawn by the class
Plot of frontend/web/plot.js, on one 2D canvas, or on five tiles (the four margins and the plot area) while low-power
drawing or WebGL splits it, the plot area then a WebGL canvas for the spectrogram and the 3D views; a capture copies
those canvases at their places into one canvas and makes a PNG of it, which the browser downloads or the gateway's
upload keeps in the data folder. The panel's heading, the cursor's readout and hairline and the zoom rectangle are
HTML, and stay out of the picture. The PNG to ../../figures/, the PDF to ../../research_records/waterfall_webgl/local/
(ignored, as Section 169's figure). No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_webgl" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "html": ("The page's HTML: not in the picture", FCOL["grey_accent"], "#FFFFFF", (0, (4, 2))),
        "canvas": ("A 2D canvas of the plot", FCOL["primary"], _tint(FCOL["primary"], 0.88), "-"),
        "webgl": ("A WebGL canvas, copied in the task that drew it", FCOL["teal_accent"],
                  _tint(FCOL["teal_accent"], 0.86), "-"),
        "page": ("The capture, in the page's script", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "out": ("Where the picture goes", FCOL["neutral"], "#FFFFFF", "-"),
    })
    flow_style.LINES["data"] = ("Pixels",) + flow_style.LINES["data"][1:]
    flow_style.LINES["optional"] = ("The other destination, either or both",) + flow_style.LINES["optional"][1:]
    d = Diagram(cols=4, rows=3,
                verdict="Not hard: every plot is drawn by one class, and only the WebGL area needs care",
                verdict_kind="good", legend_ncol=2, cell_w=1.36, cell_h=0.80, gap_x=0.46, gap_y=0.40,
                legend_rows=4, top_extra=0.06)
    d.block("head", 0, 0, "The heading", ["title, information", "icon, Save buttons"], role="html")
    d.block("cursor", 0, 1, "Cursor and zoom", ["readout, hairline,", "zoom rectangle"], role="html")
    d.block("one", 1, 0, "One 2D canvas", ["the whole plot,", "while not split"], role="canvas")
    d.block("tiles", 1, 1, "Four 2D margins", ["at the screen's", "density, while split"], role="canvas")
    d.block("area", 1, 2, "The plot area", ["2D, or WebGL for", "the spectrogram", "and the 3D views"], role="webgl")
    d.block("cap", 2, 1, "The capture", ["each canvas at its", "place, one canvas", "at screen density"],
            role="page")
    d.block("png", 3, 1, "A PNG", ["named by page,", "plot and time"], role="page")
    d.block("dl", 3, 0, "A download", ["the browser's own", "folder"], role="out")
    d.block("data", 3, 2, "The data folder", ["through the upload,", "PNG allowed"], role="out")
    C = d.blocks["cap"]
    d.link("one", "cap", sa="r", sb="l", fb=0.78)
    d.link("tiles", "cap", sa="r", sb="l", fb=0.5)
    d.link("area", "cap", sa="r", sb="l", fb=0.22)
    d.link("cap", "png", sa="r", sb="l")
    d.link("png", "dl", sa="t", sb="b")
    d.link("png", "data", sa="b", sb="t", kind="optional")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_panel_capture"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
