"""Figure 402 of plan Section 134.4, framework_live_gaps_fix_flow: the engine's live analysis with the fixes as built,
a flow diagram with flow_style.py (the layout check must pass; no numbers in the diagram). A trigger publishes the
spectrum only when its segment entered the average or was left out; the reader's lost frames and the lag go to the
engine's console, and the count also through the results mapping's header to the gateway's readout and the Scope
panel's line. The PNG to ../../figures/, the PDF to ../../research_records/live_analysis_gaps/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "live_analysis_gaps" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "cap": ("Capture", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "eng": ("Engine's processing thread", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "main": ("Engine's console", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "gw": ("Gateway and pages", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
    })
    flow_style.LINES["data"] = ("Frames or results",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Count or lag",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Built: a finished average goes out once, lost frames and a long lag are told",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("ring", 0, 0, "Capture ring", ["input frames,", "overwritten if", "not read in time"], role="cap")
    d.block("reader", 1, 0, "Live reader", ["copies the new", "frames at each", "poll"], role="eng")
    d.block("analysis", 2, 0, "Live analysis", ["scope, spectrum,", "meters, lock-in"], role="eng")
    d.block("trig", 3, 0, "Triggered spectrum", ["published when a", "segment entered or", "was left out"],
            role="eng")
    d.block("console", 0, 1, "Console line", ["frames lost;", "a lag beyond", "a second"], role="main")
    d.block("count", 1, 1, "Count and lag", ["the count also in", "the results", "header"], role="eng")
    d.block("gw", 2, 1, "Gateway", ["the readout's", "field"], role="gw")
    d.block("page", 3, 1, "Scope panel", ["the line, before", "the gateway's", "own count"], role="gw")
    d.link("ring", "reader", sa="r", sb="l")
    d.link("reader", "analysis", sa="r", sb="l")
    d.link("analysis", "trig", sa="r", sb="l")
    d.link("reader", "count", sa="b", sb="t", kind="control")
    d.link("count", "console", sa="l", sb="r", kind="control")
    d.link("count", "gw", sa="r", sb="l", kind="control")
    d.link("gw", "page", sa="r", sb="l", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_live_gaps_fix_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
