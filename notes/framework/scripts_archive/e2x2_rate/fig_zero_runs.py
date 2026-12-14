"""Figure 171 of the plan (framework_plan.md, Section 71): the states of the engine's check for runs of exact zeros on
one input channel. A channel waits for signal (a non-zero sample) before any zero counts; a zero then starts a run; the
11th zero reports the run (event 25 with arg1 0) and the run's end reports its length; a non-zero sample before the 11th
zero ends a run unreported; zeros the ingest writes itself (a gap, a silent packet) and a new session send the channel
back to waiting.

A state diagram with flow_style.py (the layout check must pass; no numbers in the diagram but the run's threshold,
which is part of the rule).

Run:  python fig_zero_runs.py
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
    "wait": ("No signal yet on the channel", COLORS["neutral"], "#FFFFFF", "-"),
    "run": ("Counting the channel's samples", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "flag": ("Reported as a suspicion", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "own": ("Zeros the ingest writes itself", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("A sample of the channel",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("The ingest's own zeros or a new session",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.32, cell_h=0.86, gap_x=1.0, gap_y=0.78, legend_rows=3, legend_ncol=2, top_extra=0.06)


def states():
    d = Diagram(cols=4, rows=2, verdict="Chosen: more than 10 exact zeros after signal are flagged",
                verdict_kind="good", **GRID)
    d.block("wait", 0, 0, "Waiting", ["for a non-zero", "sample"], role="wait")
    d.block("armed", 1, 0, "Armed", ["signal seen,", "no run"], role="run")
    d.block("count", 2, 0, "Run", ["exact zeros", "counted"], role="run")
    d.block("flag", 3, 0, "Reported", ["more than 10:", "event, arg1 0"], role="flag")
    d.block("end", 3, 1, "Ended", ["event with", "the length"], role="flag")
    d.block("own", 0, 1, "Ingest's zeros", ["gap, silent packet,", "new session"], role="own")
    d.link("wait", "armed", label="non-zero")
    d.link("armed", "count", label="zero")
    d.link("count", "flag", label="11th zero")
    d.link("count", "armed", sa="t", sb="t", fa=0.5, fb=0.5, label="non-zero",
           via=[(d.blocks["count"].side("t", 0.5)[0], d.blocks["count"].side("t", 0.5)[1] + 0.3),
                (d.blocks["armed"].side("t", 0.5)[0], d.blocks["armed"].side("t", 0.5)[1] + 0.3)])
    d.link("flag", "end", sa="b", sb="t", label="non-zero", label_side="right")
    a, b = d.blocks["end"].side("l", 0.5), d.blocks["armed"].side("b", 0.5)
    d.link("end", "armed", sa="l", sb="b", fa=0.5, fb=0.5, via=[(b[0], a[1])], label="armed again", label_side="below")
    d.link("own", "wait", sa="t", sb="b", kind="control", label="any state", label_side="right")
    return d


if __name__ == "__main__":
    problems = states().save(FIG / "framework_zero_runs")
    print("saved framework_zero_runs problems:", len(problems))
