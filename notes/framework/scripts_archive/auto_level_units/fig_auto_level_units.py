"""Figure 497 of plan Section 173, framework_auto_level_units: design A, the automatic level's target entered in the
page's units (a flow diagram with flow_style.py; the layout check must pass; no numbers in it). The target as typed
in dBV, dBu or dB SPL, the factor of the input held from the calibration in force, the target in dBFS (Eq. 570), sent
as before; the engine's loop of Section 143.8 measures each point and sets the next drive until the input held lies in
the band, the device between the stimulus and that input. The PNG to ../../figures/, the PDF to
../../research_records/waterfall_webgl/local/ (ignored). No arguments.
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
        "page": ("The page, in the browser", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "cal": ("The calibration in force", FCOL["neutral"], "#FFFFFF", "-"),
        "engine": ("The engine's stepped sine", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "device": ("The device and its wiring", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("A level or a signal",) + flow_style.LINES["data"][1:]
    flow_style.LINES["feedback"] = ("The level measured, setting the next drive",) + flow_style.LINES["feedback"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Built first: the level held where an input measures it, its target in the page's units",
                verdict_kind="good", legend_ncol=2, cell_w=1.30, cell_h=0.84, gap_x=0.42, gap_y=0.44,
                legend_rows=3, top_extra=0.06)
    d.block("typed", 0, 0, "The target", ["as typed, in dBV,", "dBu or dB SPL"], role="page")
    d.block("factor", 1, 0, "The input held", ["its factor or its", "full-scale level"], role="cal")
    d.block("dbfs", 2, 0, "The target in dBFS", ["sent as before,", "the field keeps it"], role="page")
    d.block("loop", 3, 0, "Each point", ["measured, then", "the drive set", "again"], role="engine")
    d.block("device", 3, 1, "The device", ["between the", "stimulus and the", "input held"], role="device")
    d.block("held", 2, 1, "The input held", ["its level within", "the band about", "the target"], role="device")
    L, H = (d.blocks[k] for k in ("loop", "held"))
    gap = (H.side("t")[1] + L.side("b")[1]) / 2  # between the rows
    d.link("typed", "factor", sa="r", sb="l")
    d.link("factor", "dbfs", sa="r", sb="l")
    d.link("dbfs", "loop", sa="r", sb="l")
    d.link("loop", "device", sa="b", sb="t", fa=0.75, fb=0.75)
    d.link("device", "held", sa="l", sb="r")
    d.link("held", "loop", sa="t", sb="b", fb=0.25, kind="feedback",
           via=[(H.side("t")[0], gap), (L.side("b", 0.25)[0], gap)])
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_auto_level_units"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
