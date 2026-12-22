"""Figures 391 to 393 of plan Section 130, the three calibration fixes as built, one flow diagram each with
flow_style.py (the layout check must pass; no numbers in the diagrams).

- framework_calfix_no_stream_flow (Figure 391): a settings change made with no input stream drops the designs it
  touches, and the stream's opening designs them for the new settings.
- framework_calfix_unity_flow (Figure 392): a curve or a clear for the unity input of an FRA ratio is refused while the
  ratio stands; clearing the ratio's input removes both.
- framework_calfix_lone_ref_flow (Figure 393): a lone Match reference in Gain and phase gets Gain only's sections and
  no all-pass section.

The PNGs to ../../figures/, the PDFs to ../../research_records/calibration_fixes/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "calibration_fixes" / "local"


def roles():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "user": ("Set by the user", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "gw": ("Gateway step", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "out": ("Result", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "no": ("Refused", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "-"),
    })
    flow_style.LINES["data"] = ("Curve or design",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Event or setting",) + flow_style.LINES["control"][1:]


def no_stream():
    roles()
    d = Diagram(cols=5, rows=1, verdict="Built: a change made with no stream never leaves the old equaliser running",
                verdict_kind="good", legend_ncol=2, cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("change", 0, 0, "Settings change", ["mode, tolerance,", "reference or curve"], role="user")
    d.block("drop", 1, 0, "No input stream", ["the designs it", "touches dropped"], role="gw")
    d.block("open", 2, 0, "Stream opens", ["those inputs have", "no design"], role="gw")
    d.block("fit", 3, 0, "Design again", ["at the stream's", "rate"], role="gw")
    d.block("eq", 4, 0, "Equaliser", ["for the new", "settings"], role="out")
    d.link("change", "drop", sa="r", sb="l", kind="control")
    d.link("drop", "open", sa="r", sb="l")
    d.link("open", "fit", sa="r", sb="l", kind="control")
    d.link("fit", "eq", sa="r", sb="l")
    return d


def unity():
    roles()
    d = Diagram(cols=4, rows=2, verdict="Built: the unity reference stands or falls with its FRA ratio",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.86, gap_x=0.34, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("curve", 0, 0, "Unity input", ["new curve, preview", "or clear"], role="user")
    d.block("test", 1, 0, "Gateway", ["is it the unity", "reference of a", "ratio in place?"], role="gw")
    d.block("refuse", 2, 0, "Refused", ["names the input", "holding the ratio"], role="no")
    d.block("keep", 3, 0, "Both curves", ["kept as they", "were"], role="out")
    d.block("clear", 0, 1, "Ratio's input", ["cleared"], role="user")
    d.block("both", 1, 1, "Gateway", ["removes the ratio", "and its unity", "reference"], role="gw")
    d.block("free", 2, 1, "Unity input", ["free for a curve", "of its own"], role="out")
    d.link("curve", "test", sa="r", sb="l", kind="control")
    d.link("test", "refuse", sa="r", sb="l")
    d.link("refuse", "keep", sa="r", sb="l")
    d.link("clear", "both", sa="r", sb="l", kind="control")
    d.link("both", "free", sa="r", sb="l")
    return d


def lone_reference():
    roles()
    d = Diagram(cols=5, rows=1, verdict="Built: a lone Match reference gets Gain only's equaliser and no all-pass",
                verdict_kind="good", legend_ncol=2, cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46,
                legend_rows=2, top_extra=0.06)
    d.block("curve", 0, 0, "Reference curve", ["alone, Gain and", "phase, Match"], role="user")
    d.block("mag", 1, 0, "Gain sections", ["the whole section", "budget"], role="gw")
    d.block("target", 2, 0, "Phase target", ["its own phase with", "its gain sections"], role="gw")
    d.block("ap", 3, 0, "No all-pass", ["no added delay"], role="gw")
    d.block("eq", 4, 0, "Equaliser", ["the same as", "Gain only's"], role="out")
    d.link("curve", "mag", sa="r", sb="l")
    d.link("mag", "target", sa="r", sb="l")
    d.link("target", "ap", sa="r", sb="l")
    d.link("ap", "eq", sa="r", sb="l")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name, make in (("framework_calfix_no_stream_flow", no_stream), ("framework_calfix_unity_flow", unity),
                       ("framework_calfix_lone_ref_flow", lone_reference)):
        make().save(LOCAL / name)
        png = LOCAL / (name + ".png")
        (FIG / (name + ".png")).write_bytes(png.read_bytes())
        png.unlink()
        print("wrote", name)


if __name__ == "__main__":
    main()
