"""Figure of the plan's section on saving to disk as the user's choice (framework_plan.md, Section 56).

A state diagram with flow_style.py (the layout check must pass; no numbers in the diagram):
  framework_rec_states: off when the gateway starts; Start saving writes to disk; Stop saving keeps the recording for
    Save CSV; Start saving again continues it with a gap; Clear CSV deletes it. Each state says what Save CSV gives.

Run:  python fig_recording.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "start": ("Gateway", COLORS["neutral"], "#FFFFFF", "-"),
    "off": ("Save CSV gives the recent buffer", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "disk": ("Save CSV gives the recording", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("What moves it: the start or a button",) + flow_style.LINES["data"][1:]
GRID = dict(cell_w=1.25, cell_h=0.86, gap_x=0.95, gap_y=0.7, legend_rows=2, legend_ncol=2, top_extra=0.06)


def states():
    # a fourth column, empty, gives the label right of the arrows its room
    d = Diagram(cols=4, rows=2, verdict="Saving to disk only after Start saving, the recording kept on Stop",
                verdict_kind="good", **GRID)
    d.block("gw", 0, 0, "Gateway starts", ["saving off"], role="start")
    d.block("none", 1, 0, "Nothing recorded", ["not saving"], role="off")
    d.block("saving", 2, 0, "Saving", ["written to the", "data folder"], role="disk")
    d.block("kept", 2, 1, "Stopped", ["the recording", "kept"], role="disk")
    d.link("gw", "none")
    d.link("none", "saving", label="Start saving")
    d.link("saving", "kept", sa="b", sb="t", fa=0.3, fb=0.3, label="Stop saving", label_side="left")
    d.link("kept", "saving", sa="t", sb="b", fa=0.7, fb=0.7, label="Start saving, a gap", label_side="right")
    d.link("kept", "none", sa="l", sb="b", label="Clear CSV")
    return d


if __name__ == "__main__":
    problems = states().save(FIG / "framework_rec_states")
    print("saved framework_rec_states problems:", len(problems))
