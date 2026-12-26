"""Figures 473 to 478 of plan Section 161, two copies started close together that share instance 1.

Figure 473: the race as it runs today. The second launcher reads instance 1's directory before the first engine has
named itself there, takes instance 1 too, and its engine writes its entry over the first's.
Figure 474: case A. Each engine holds a lock of its instance from its first step until it ends; a launcher tests the
lock, and an engine that finds it held refuses with exit code 3, after which its launcher takes the next instance.
Figure 475: case B. Launchers take turns from their pick until their engine is named, and start the gateway then.
Figure 476: case C. The package check starts the second copy once the first copy's engine is named.
Figure 477: case D1. The engine catches Ctrl+C from its first step, and each step of its start tests the stop flag.
Figure 478: case D2. Case 7 of the package check counts an engine stopped before 'running' as stopped in its start.
All use flow_style.py (the roles of fig_instances.py), whose layout check must pass. The PNGs (600 dpi) go to
notes/framework/figures, the PDFs to the ignored research_records/instances/local/.

Run:  python fig_instance_race.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402  (flow_style chose the Agg backend)

FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "instances" / "local"


def roles():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "asis": ("As it is today", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
        "new": ("New or changed", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Starts a program, or comes next",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Writes or reads a directory",) + flow_style.LINES["control"][1:]
    flow_style.LINES["feedback"] = ("Takes or tests a lock",) + flow_style.LINES["feedback"][1:]
    flow_style.LINES["optional"] = ("A stop arriving in that step",) + flow_style.LINES["optional"][1:]


def finish(d, name):
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"{name}: {len(problems)} layout problems")
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.fig.savefig(FIG / f"{name}.png", dpi=600)
    d.fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(d.fig)
    print(f"{name}: saved")


def grid(rows, verdict, kind, legend_rows=2):
    return Diagram(cols=4, rows=rows, cell_w=1.34, cell_h=0.84, gap_x=0.46, gap_y=0.40, top_extra=0.24,
                   bottom_extra=0.24, legend_rows=legend_rows, legend_ncol=2, verdict=verdict, verdict_kind=kind)


def over_top(d, a, b, kind="data"):
    top = max(d.blocks[a].y + d.blocks[a].h, d.blocks[b].y + d.blocks[b].h) + 0.14
    pa, pb = d.blocks[a].side("t"), d.blocks[b].side("t")
    d.link(a, b, sa="t", sb="t", via=[(pa[0], top), (pb[0], top)], kind=kind)


def under_bottom(d, a, b, kind="data"):
    low = min(d.blocks[a].y, d.blocks[b].y) - 0.14
    pa, pb = d.blocks[a].side("b"), d.blocks[b].side("b")
    d.link(a, b, sa="b", sb="b", via=[(pa[0], low), (pb[0], low)], kind=kind)


def to_tall(d, a, tall, kind="control", reverse=False):
    """A straight horizontal arrow between block a and a tall block, at a's middle height."""
    ab, tb = d.blocks[a], d.blocks[tall]
    f = (ab.y + ab.h / 2 - tb.y) / tb.h
    if reverse:
        d.link(tall, a, fa=f, kind=kind)
    else:
        d.link(a, tall, fb=f, kind=kind)


def race_today():
    """Figure 473: the second launcher picks before the first engine is named, and both engines take instance 1."""
    roles()
    d = grid(2, "Today: a copy started before the first engine is named takes instance 1 too", "bad")
    d.block("l1", 0, 0, "First launcher", ["picks instance 1,", "starts the engine", "and the gateway"], role="asis")
    d.block("e1", 1, 0, "Engine 1", ["named only after", "its wisdom, streams", "and mappings"], role="asis")
    d.block("l2", 0, 1, "Second launcher", ["started at the first", "Page line: nothing", "named, takes 1 too"],
            role="asis")
    d.block("e2", 1, 1, "Engine 2", ["instance 1: writes", "its entry over", "engine 1's"], role="asis")
    d.block("dir", 2, 0, "Directory", ["/scm-<uid>-engine:", "one entry, the last", "engine to write it"],
            role="asis", rowspan=2)
    d.block("g1", 3, 0, "Gateway 1", ["the first page;", "its engine: the one", "named when it looks"],
            role="asis")
    d.block("g2", 3, 1, "Gateway 2", ["the next port;", "its engine: the one", "named when it looks"],
            role="asis")
    d.link("l1", "e1")
    d.link("l2", "e2")
    to_tall(d, "e1", "dir")
    to_tall(d, "e2", "dir")
    to_tall(d, "g1", "dir", reverse=True)
    to_tall(d, "g2", "dir", reverse=True)
    over_top(d, "l1", "g1")
    under_bottom(d, "l2", "g2")
    finish(d, "framework_instance_race_today")


def case_a_lock():
    """Figure 474: case A, a lock of each instance held by its engine while it runs."""
    roles()
    d = grid(2, "Case A: each engine holds its instance's lock; any start finds it held", "good")
    d.block("l1", 0, 0, "First launcher", ["instance 1's lock", "free: starts", "engine 1"], role="new")
    d.block("e1", 1, 0, "Engine 1", ["takes the lock at", "its first step and", "holds it to its end"],
            role="new")
    d.block("k1", 2, 0, "Lock, instance 1", ["let go when engine", "1 ends, a crash", "included"], role="new")
    d.block("d1", 3, 0, "Directory 1", ["named later,", "as today"], role="asis")
    d.block("l2", 0, 1, "Second launcher", ["instance 1's lock", "held: takes", "instance 2"], role="new")
    d.block("e2", 1, 1, "Engine 2", ["takes instance 2's", "lock; a held one:", "exit 3, a retry"], role="new")
    d.block("k2", 2, 1, "Lock, instance 2", ["held while engine", "2 runs"], role="new")
    d.block("d2", 3, 1, "Directory 2", ["/scm-<uid>-", "engine-2"], role="asis")
    d.link("l1", "e1")
    d.link("e1", "k1", kind="feedback")
    over_top(d, "e1", "d1", kind="control")
    d.link("l2", "e2")
    d.link("e2", "k2", kind="feedback")
    under_bottom(d, "e2", "d2", kind="control")
    # the second launcher tests instance 1's lock: up from its right side, through the gap between the rows
    l2, k1 = d.blocks["l2"], d.blocks["k1"]
    gap_y = (d.blocks["e1"].y + d.blocks["e2"].y + d.blocks["e2"].h) / 2
    start = (l2.x + l2.w * 0.80, l2.y + l2.h)
    end = (k1.x + k1.w * 0.35, k1.y)
    d.link(start, end, via=[(start[0], gap_y), (end[0], gap_y)], kind="feedback")
    finish(d, "framework_instance_race_a_lock")


def case_b_turns():
    """Figure 475: case B, launchers take turns from their pick until their engine is named."""
    roles()
    d = grid(2, "Case B: launchers take turns until their engine is named; an engine started by hand is not covered",
             "limited")
    d.block("turn", 0, 0, "Launchers' turn", ["one launcher at a", "time: from its pick", "until its engine", "is named"],
            role="new", rowspan=2)
    d.block("l1", 1, 0, "First launcher", ["its turn: picks 1,", "starts engine 1,", "waits for its name"],
            role="new")
    d.block("e1", 2, 0, "Engine 1", ["names itself in", "instance 1's", "directory"], role="asis")
    d.block("g1", 3, 0, "Gateway 1", ["started once engine", "1 is named; then", "the page"], role="new")
    d.block("l2", 1, 1, "Second launcher", ["waits for the turn;", "engine 1 named:", "takes instance 2"],
            role="new")
    d.block("e2", 2, 1, "Engine 2", ["names itself in", "instance 2's", "directory"], role="asis")
    d.block("g2", 3, 1, "Gateway 2", ["the next port,", "instance 2"], role="asis")
    to_tall(d, "l1", "turn", kind="feedback", reverse=True)
    to_tall(d, "l2", "turn", kind="feedback", reverse=True)
    d.link("l1", "e1")
    d.link("l2", "e2")
    over_top(d, "l1", "g1")
    under_bottom(d, "l2", "g2")
    finish(d, "framework_instance_race_b_turns")


def case_c_check():
    """Figure 476: case C, the package check waits for the first copy's engine to be named."""
    roles()
    d = grid(1, "Case C: the check waits for the first engine's name; the race stays for users", "limited",
             legend_rows=1)
    d.block("chk", 0, 0, "Package check", ["case 8: two", "copies"], role="asis")
    d.block("c1", 1, 0, "Copy 1", ["started; its", "Page line"], role="asis")
    d.block("wait", 2, 0, "Wait", ["until instance 1's", "directory names", "copy 1's engine"], role="new")
    d.block("c2", 3, 0, "Copy 2", ["started: finds 1", "taken, takes 2"], role="asis")
    d.link("chk", "c1")
    d.link("c1", "wait")
    d.link("wait", "c2")
    finish(d, "framework_instance_race_c_check")


def case_d1_signal():
    """Figure 477: case D1, Ctrl+C caught from the engine's first step."""
    roles()
    d = grid(2, "Case D1: Ctrl+C caught from the engine's first step; any stop ends it in order", "good")
    d.block("o", 0, 0, "Options", ["read and", "checked"], role="asis")
    d.block("s", 1, 0, "Ctrl+C caught", ["plat_init moved", "to the first step"], role="new")
    d.block("w", 2, 0, "FFT wisdom", ["loaded; then the", "stop flag tested"], role="new")
    d.block("st", 3, 0, "Streams, mappings", ["each step tests", "the stop flag"], role="new")
    d.block("stop", 0, 1, "A stop in the start", ["ends it in order:", "what was made is", "withdrawn, 'stopped'"],
            role="new", colspan=2)
    d.block("run", 3, 1, "Named, running", ["as today"], role="asis")
    d.link("o", "s")
    d.link("s", "w")
    d.link("w", "st")
    d.link("st", "run", sa="b", sb="t")
    # a stop that arrives while Ctrl+C is caught, or while the wisdom loads, leads to the orderly end: straight down
    # from the first, and down then left from the second into the stop block's right side
    s, w, stop = d.blocks["s"], d.blocks["w"], d.blocks["stop"]
    d.link("s", "stop", sa="b", sb="t", fb=(s.x + s.w / 2 - stop.x) / stop.w, kind="optional")
    start = (w.x + w.w * 0.5, w.y)
    end = (stop.x + stop.w, stop.y + stop.h * 0.5)
    d.link(start, end, via=[(start[0], end[1])], kind="optional")
    finish(d, "framework_instance_race_d1_signal")


def case_d2_check():
    """Figure 478: case D2, the check counts a stop before 'running' as a stop in the engine's start."""
    roles()
    d = grid(1, "Case D2: the check accepts a stop in the start; the engine still ends by the signal's default",
             "limited", legend_rows=1)
    d.block("r", 0, 0, "Case 7", ["both ports of", "the range held"], role="asis")
    d.block("g", 1, 0, "Gateway ends", ["after 0.1 s; the", "launcher stops", "the engine"], role="asis")
    d.block("q", 2, 0, "Engine's log", ["did it print", "'running'?"], role="new")
    d.block("a", 3, 0, "Expected", ["yes: 'stopped';", "no: a stop in", "its start"], role="new")
    d.link("r", "g")
    d.link("g", "q")
    d.link("q", "a")
    finish(d, "framework_instance_race_d2_check")


def main():
    race_today()
    case_a_lock()
    case_b_turns()
    case_c_check()
    case_d1_signal()
    case_d2_check()


if __name__ == "__main__":
    main()
