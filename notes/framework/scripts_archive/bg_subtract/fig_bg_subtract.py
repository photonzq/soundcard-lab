"""Figure 496 of plan Section 172, framework_bg_subtract: a background subtracted from the main page's spectrum and
spectrogram, as proposed (cases M1, W1, B2 of Table 398): the gateway's frames and rows go on as now; on a press the
page averages them for a set time into a background, per bin and row, held with the FFT settings it was measured
with; each frame or row is then drawn with the background's power subtracted, the floor where nothing positive is
left, and the plot's Bottom at the background's bottom level. The gateway's Save CSV and Measurements, and the 3D and
zoom windows, keep the raw levels. A flow diagram with flow_style.py; the layout check must pass; no numbers in it.
The PNG to ../../figures/, the PDF to ../../research_records/waterfall_webgl/local/ (ignored, as Sections 169 to
171's figures). No arguments.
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
        "source": ("The gateway's frames and rows, as now", FCOL["neutral"], "#FFFFFF", "-"),
        "page": ("New in the main page's script", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "display": ("The plots as drawn", FCOL["primary"], _tint(FCOL["primary"], 0.88), "-"),
        "raw": ("Left with the raw levels", FCOL["grey_accent"], "#FFFFFF", (0, (4, 2))),
    })
    flow_style.LINES["data"] = ("Levels",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("A press of Measure, or the switch on without a background",) + \
        flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Simple in the page; it removes steady lines and the mean floor, not the noise's scatter",
                verdict_kind="limited", legend_ncol=2, cell_w=1.40, cell_h=0.80, gap_x=0.50, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("frames", 0, 0, "Frames and rows", ["the spectrum in", "dBFS, the rows", "in 0.01 dB"], role="source")
    d.block("raw", 0, 1, "Raw, unchanged", ["Save CSV, the", "Measurements, the", "3D and zoom windows"], role="raw")
    d.block("avg", 1, 0, "Background average", ["mean or peak hold", "over a set time"], role="page")
    d.block("bg", 2, 0, "The background", ["per bin and row,", "with its FFT", "settings"], role="page")
    d.block("press", 3, 0, "The gear's dialog", ["type and length;", "Measure, Clear"], role="page")
    d.block("sub", 2, 1, "Subtraction", ["in power; the floor", "where nothing", "positive is left"], role="page")
    d.block("plot", 3, 1, "Spectrum and", ["spectrogram, Bottom", "at the background's", "bottom level"],
            role="display")
    d.link("frames", "avg", sa="r", sb="l")
    d.link("avg", "bg", sa="r", sb="l")
    d.link("press", "avg", sa="t", sb="t", kind="control",
           via=[(d.blocks["press"].x + d.blocks["press"].w / 2, d.blocks["press"].y + d.blocks["press"].h + 0.16),
                (d.blocks["avg"].x + d.blocks["avg"].w / 2, d.blocks["avg"].y + d.blocks["avg"].h + 0.16)])
    d.link("frames", "raw", sa="b", sb="t")
    x_gap = d.blocks["frames"].x + d.blocks["frames"].w + d.gx / 2
    fy = d.blocks["frames"].y + 0.2 * d.blocks["frames"].h
    sy = d.blocks["sub"].y + 0.5 * d.blocks["sub"].h
    d.link("frames", "sub", sa="r", sb="l", fa=0.2, via=[(x_gap, fy), (x_gap, sy)])
    d.link("bg", "sub", sa="b", sb="t")
    d.link("sub", "plot", sa="r", sb="l")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    name = "framework_bg_subtract"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
