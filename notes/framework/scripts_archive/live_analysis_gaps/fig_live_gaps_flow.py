"""Figure 401 of plan Section 134, framework_live_gaps_flow: the engine's live analysis as it stands, a flow diagram
with flow_style.py (the layout check must pass; no numbers in the diagram). The reader counts the frames overwritten
before it read them and no one reads the count; a triggered spectrum is published at each trigger even when nothing
entered the average, and the gateway takes each such result as new. The PNG to ../../figures/, the PDF to
../../research_records/live_analysis_gaps/local/. No arguments.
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
        "gap": ("Gap found", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "--"),
        "gw": ("Gateway and pages", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
    })
    flow_style.LINES["data"] = ("Frames or results",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Count or decision",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Two gaps: lost frames are told to no one, a finished average goes out again",
                verdict_kind="limited", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("ring", 0, 0, "Capture ring", ["input frames,", "overwritten if", "not read in time"], role="cap")
    d.block("reader", 1, 0, "Live reader", ["copies the new", "frames at each", "poll"], role="eng")
    d.block("analysis", 2, 0, "Live analysis", ["scope, spectrum,", "meters, lock-in"], role="eng")
    d.block("results", 3, 0, "Results", ["each publication", "a new number"], role="eng")
    d.block("count", 1, 1, "Lost-frame count", ["kept, read", "by no one"], role="gap")
    d.block("trig", 2, 1, "Triggered spectrum", ["published at each", "trigger, also when", "nothing entered"],
            role="gap")
    d.block("gw", 3, 1, "Gateway", ["takes it as new,", "measures again,", "sends to pages"], role="gw")
    d.link("ring", "reader", sa="r", sb="l")
    d.link("reader", "analysis", sa="r", sb="l")
    d.link("analysis", "results", sa="r", sb="l")
    d.link("reader", "count", sa="b", sb="t", kind="control")
    d.link("analysis", "trig", sa="b", sb="t", kind="control")
    d.link("trig", "gw", sa="r", sb="l")
    d.link("results", "gw", sa="b", sb="t")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_live_gaps_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
