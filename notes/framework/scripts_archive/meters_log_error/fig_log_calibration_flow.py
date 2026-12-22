"""Figure 406 of plan Section 136, framework_log_calibration_flow: the Meters log's export in physical units as the code
stands, a flow diagram with flow_style.py (the layout check must pass; no numbers in the diagram). The log keeps full
scale values; at Save CSV the page sends one conversion per trace, made from the calibration in force then, and the
gateway applies it to every value of the history, also to those logged under an earlier calibration. The PNG to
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
        "page": ("Meters page", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "gap": ("Gap found", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Conversion",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=3, rows=2,
                verdict="Values logged under an earlier calibration are converted with the present one",
                verdict_kind="limited", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("log", 0, 0, "Meters log", ["full-scale values", "with their times"], role="gw")
    d.block("export", 1, 0, "Gateway's CSV", ["one conversion", "per trace for", "the whole history"], role="gw")
    d.block("file", 2, 0, "CSV file", ["every value in the", "present calibration"], role="gap")
    d.block("cal", 0, 1, "Calibration", ["changed while", "the log ran"], role="gw")
    d.block("conv", 1, 1, "Save CSV", ["conversions from", "the calibration", "in force now"], role="page")
    d.link("log", "export", sa="r", sb="l")
    d.link("export", "file", sa="r", sb="l")
    d.link("cal", "conv", sa="r", sb="l", kind="control")
    d.link("conv", "export", sa="t", sb="b", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_log_calibration_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
