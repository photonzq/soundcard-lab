"""Figure 467 of plan Section 156, framework_wf_webgl_flow: the 3D waterfall drawn with WebGL2 (a flow diagram with
flow_style.py; the layout check must pass; no numbers in it). The rows come from the gateway as now; the page keeps
the slices and reduces each to the plot's pixel columns as now, and uploads each new slice as one row of a ring
texture; at every frame the graphics processor reads the levels, scales them to heights and places them in the shader,
and draws every slice as a filled strip and a line with a depth test into the plot area's canvas; the margins stay 2D
canvases at the screen's density (plan Section 153), the time labels inside the plot area page text; without WebGL2,
or after a lost context, the present 2D drawing takes over. The PNG to ../../figures/, the PDF to
../../research_records/waterfall_webgl/local/. No arguments.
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
        "source": ("The engine and gateway, local or on a Pi", FCOL["neutral"], "#FFFFFF", "-"),
        "page": ("The page's script, main thread", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "gpu": ("The graphics processor (WebGL2)", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "-"),
        "full": ("2D canvases and page text at the screen's pixels", FCOL["teal_accent"],
                 _tint(FCOL["teal_accent"], 0.86), "-"),
        "fallback": ("The present 2D drawing, the fallback", FCOL["grey_accent"], _tint(FCOL["grey_accent"], 0.86),
                     "--"),
    })
    flow_style.LINES["data"] = ("Each message, or each frame",) + flow_style.LINES["data"][1:]
    flow_style.LINES["optional"] = ("Without WebGL2, or after a lost context",) + flow_style.LINES["optional"][1:]
    d = Diagram(cols=4, rows=3,
                verdict="The graphics processor draws every slice at every frame; the 2D drawing stays as the fallback",
                verdict_kind="open", legend_ncol=2, cell_w=1.30, cell_h=0.84, gap_x=0.42, gap_y=0.44,
                legend_rows=4, top_extra=0.06)
    d.block("rows", 0, 0, "Spectrogram rows", ["from the gateway,", "over the network"], role="source")
    d.block("stack", 1, 0, "The slices kept", ["each slice's bins,", "as now"], role="page")
    d.block("cols", 2, 0, "Pixel columns", ["the largest bin", "in each column,", "as now"], role="page")
    d.block("tex", 3, 0, "A ring texture", ["one row a slice,", "uploaded once"], role="gpu")
    d.block("labels", 0, 1, "Axes and times", ["2D margin tiles,", "page text inside"], role="full")
    d.block("two", 1, 1, "The 2D drawing", ["one slice at a time", "behind the picture"], role="fallback")
    d.block("vs", 3, 1, "The vertex shader", ["level to height,", "the slice's place", "or a camera"], role="gpu")
    d.block("draw", 2, 2, "Strips, every slice", ["filled and a line,", "a depth test"], role="gpu")
    d.block("area", 1, 2, "The plot area", ["its own canvas:", "WebGL2, or 2D"], role="gpu")
    S, C, L, T, V, D = (d.blocks[k] for k in ("stack", "cols", "labels", "two", "vs", "draw"))
    gap_top = S.side("b")[1]            # the gap between rows 0 and 1, in inches (y grows upward)
    gap_bot = L.side("t")[1]
    y1 = gap_top - (gap_top - gap_bot) / 3
    y2 = gap_top - 2 * (gap_top - gap_bot) / 3
    d.link("rows", "stack", sa="r", sb="l")
    d.link("stack", "cols", sa="r", sb="l")
    d.link("cols", "tex", sa="r", sb="l")
    d.link("tex", "vs", sa="b", sb="t")
    d.link("vs", "draw", sa="b", sb="r", via=[(V.side("b")[0], D.side("r")[1])])
    d.link("draw", "area", sa="l", sb="r")
    d.link("stack", "labels", sa="b", sb="t", fa=0.3,
           via=[(S.side("b", 0.3)[0], y1), (L.side("t")[0], y1)])
    d.link("cols", "two", sa="b", sb="t", kind="optional",
           via=[(C.side("b")[0], y2), (T.side("t")[0], y2)])
    d.link("two", "area", sa="b", sb="t", kind="optional")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_wf_webgl_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
