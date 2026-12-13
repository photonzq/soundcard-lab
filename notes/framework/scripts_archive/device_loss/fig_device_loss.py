"""Figure of the plan's section on a lost audio device (framework_plan.md, Section 61).

A state diagram with flow_style.py (the layout check must pass; no numbers in the diagram):
  framework_lost_states: a running stream; a lost device leaves its slot open in "device lost" with every result kept
    and the engine running; Reopen (codes 60 and 64) or another device opens it again; only a reopened input replaces
    the results kept. An engine without a device (none at its start, Section 62) opens one with Open or the Device
    list.

Run:  python fig_device_loss.py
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
    "run": ("The stream runs", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "lost": ("The engine runs on, results kept", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "page": ("What the pages do", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "none": ("No device open", COLORS["neutral"], "#FFFFFF", "-"),
})
flow_style.LINES["data"] = ("What follows",) + flow_style.LINES["data"][1:]
GRID = dict(cell_w=1.3, cell_h=0.86, gap_x=1.05, gap_y=0.7, legend_rows=3, legend_ncol=2, top_extra=0.06)


def states():
    d = Diagram(cols=3, rows=2, verdict="A lost device ends its stream only; Reopen brings it back",
                verdict_kind="good", **GRID)
    d.block("run", 0, 0, "Running", ["the stream", "and its results"], role="run")
    d.block("lost", 2, 0, "Device lost", ["slot kept open,", "results as they", "were"], role="lost")
    d.block("show", 2, 1, "Pages", ["the device named", "in the header;", "Reopen enabled"], role="page")
    d.block("save", 1, 1, "Exports", ["every result,", "log and snapshot", "still saved"], role="page")
    d.block("none", 0, 1, "No device", ["the engine runs,", "none open at", "its start"], role="none")
    d.link("run", "lost", fa=0.3, fb=0.3, label="unplugged or failed")
    d.link("lost", "run", sa="l", sb="r", fa=0.7, fb=0.7, label="Reopen, or another device", label_side="below")
    d.link("lost", "show", sa="b", sb="t", fa=0.7, fb=0.7)
    d.link("lost", "save", sa="b", sb="t", fa=0.3, fb=0.5)
    d.link("none", "run", sa="t", sb="b", label="Open, or the Device list", label_side="right")
    return d


if __name__ == "__main__":
    problems = states().save(FIG / "framework_lost_states")
    print("saved framework_lost_states problems:", len(problems))
