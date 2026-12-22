"""Figure 409 of plan Section 138, framework_log_export_fix_flow: the Meters log's export as built, a flow diagram
with flow_style.py (the layout check must pass; no numbers in the diagram). The calibration in force is recorded with
the values it applies to, and the CSV in physical units converts each value with its own; a write error is said on the
gateway's console, and Save CSV's fallback to the page's hour says so on the page and in the file. The PNG to
../../figures/, the PDF to ../../research_records/meters_log_error/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "meters_log_error" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "disk": ("On disk", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "page": ("Meters page", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Calibration or notice",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Built: each value in its own calibration, and a write error said",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("log", 0, 0, "Meters log", ["values gathered,", "written in", "batches"], role="gw")
    d.block("segs", 1, 0, "Segments", ["the values; their", "calibrations kept", "in memory"], role="disk")
    d.block("export", 2, 0, "Gateway's CSV", ["each value in the", "calibration of", "its time"], role="gw")
    d.block("file", 3, 0, "CSV file", ["physical units", "per row, full", "scale kept"], role="page")
    d.block("cal", 0, 1, "Calibration", ["recorded at its", "first value"], role="gw")
    d.block("error", 1, 1, "Write error", ["said once on the", "console; logging", "stops"], role="gw")
    d.block("save", 2, 1, "Save CSV", ["the page's hour;", "its line and the", "file say so"], role="page")
    d.link("log", "segs", sa="r", sb="l")
    d.link("segs", "export", sa="r", sb="l")
    d.link("export", "file", sa="r", sb="l")
    d.link("cal", "log", sa="t", sb="b", kind="control")
    d.link("segs", "error", sa="b", sb="t", kind="control")
    d.link("error", "save", sa="r", sb="l", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_log_export_fix_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
