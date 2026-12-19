"""Figures of the plan's section on the averaged input reading and the DMM's value in V pp (framework_plan.md, Section
95): one flow diagram for each way of taking the seconds that the section weighs, and one for the two DMM fields.
  framework_read_ring: the newest N seconds, all from the engine's ring at once when Read is pressed, each read and
      their rms values averaged (good, chosen).
  framework_read_after: the newest second at once and the N - 1 seconds after it, each read by a pass of the
      gateway's loop as the engine writes it (limited: a reading that runs after the press, ended by a stall or a
      restart of the stream).
  framework_read_fresh: the N seconds after the press (limited: every reading waits, one second included).
  framework_dmm_vpp: the DMM's value typed in V rms or in V pp, each field filling the other, Set K taking the one
      typed last (good, built).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_cal_average.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "inst": ("Instrument the user reads", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "eng": ("Engine", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Frames, values or requests",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Timing",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=1, top_extra=0.06)
# The centres of the two rows on a block two rows high, as fractions of its height from its bottom, so that an
# arrow between it and a one-row block runs straight.
ROW0 = (GRID["cell_h"] * 1.5 + GRID["gap_y"]) / (2 * GRID["cell_h"] + GRID["gap_y"])
ROW1 = (GRID["cell_h"] * 0.5) / (2 * GRID["cell_h"] + GRID["gap_y"])


def ring():
    d = Diagram(cols=5, rows=2, verdict="Chosen: nothing runs after the press; N only as long as the ring always holds",
                verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Page", ["Read, with N", "from Input", "reading"], role="page")
    d.block("gw", 1, 0, "Gateway", ["checks that N", "seconds fit the", "ring's room"], role="gw")
    d.block("blocks", 2, 0, "N blocks", ["the newest, copied", "oldest first, each", "checked intact"], role="gw")
    d.block("meas", 3, 0, "Each block read", ["the tone's line", "near the", "frequency"], role="gw")
    d.block("mean", 4, 0, "Amplitude mean", ["of the rms values:", "the reading and", "the reply"], role="gw")
    d.block("ring", 2, 1, "Engine's ring", ["the input's", "newest frames"], role="eng")
    d.link("page", "gw", sa="r", sb="l")
    d.link("gw", "blocks", sa="r", sb="l")
    d.link("blocks", "meas", sa="r", sb="l")
    d.link("meas", "mean", sa="r", sb="l")
    d.link("ring", "blocks", sa="t", sb="b")
    return d


def after():
    d = Diagram(cols=5, rows=2, verdict="Limited: the reading runs for N minus one seconds after the press, and a stall "
                "or a restart ends it", verdict_kind="limited", **dict(GRID, legend_rows=2))
    d.block("page", 0, 0, "Page", ["Read, with N", "from Input", "reading"], role="page")
    d.block("first", 1, 0, "First block", ["the newest", "second, at", "once"], role="gw")
    d.block("loop", 2, 0, "Loop pass", ["each further", "second once the", "engine wrote it"], role="gw")
    d.block("meas", 3, 0, "Each block read", ["the tone's line", "near the", "frequency"], role="gw")
    d.block("mean", 4, 0, "Amplitude mean", ["when the last", "second is in"], role="gw")
    d.block("ring", 1, 1, "Engine's ring", ["the input's", "frames as they", "are written"], role="eng")
    d.block("run", 3, 1, "A run to show", ["progress and", "Stop; ended by a", "stall or restart"], role="limit")
    d.link("page", "first", sa="r", sb="l")
    d.link("first", "loop", sa="r", sb="l")
    d.link("loop", "meas", sa="r", sb="l")
    d.link("meas", "mean", sa="r", sb="l")
    d.link("ring", "first", sa="t", sb="b")
    d.link("ring", "loop", sa="r", sb="b", kind="control")
    return d


def fresh():
    d = Diagram(cols=5, rows=2, verdict="Limited: every reading waits N seconds, a single second too",
                verdict_kind="limited", **dict(GRID, legend_rows=2))
    d.block("page", 0, 0, "Page", ["Read, with N", "from Input", "reading"], role="page")
    d.block("wait", 1, 0, "Gateway waits", ["for N new", "seconds after", "the press"], role="limit")
    d.block("blocks", 2, 0, "N blocks", ["each read once", "the engine", "wrote it"], role="gw")
    d.block("meas", 3, 0, "Each block read", ["the tone's line", "near the", "frequency"], role="gw")
    d.block("mean", 4, 0, "Amplitude mean", ["nothing from", "before the", "press"], role="gw")
    d.block("ring", 2, 1, "Engine's ring", ["the input's", "frames as they", "are written"], role="eng")
    d.link("page", "wait", sa="r", sb="l")
    d.link("wait", "blocks", sa="r", sb="l")
    d.link("blocks", "meas", sa="r", sb="l")
    d.link("meas", "mean", sa="r", sb="l")
    d.link("ring", "blocks", sa="t", sb="b")
    return d


def vpp():
    d = Diagram(cols=4, rows=2, verdict="Built: each field fills the other as it is typed; Set K takes the one typed "
                "last", verdict_kind="good", **dict(GRID, legend_rows=2, legend_ncol=2))
    d.block("inst", 0, 0, "DMM, generator", ["or oscilloscope:", "a value in V rms", "or in V pp"], role="inst",
            rowspan=2)
    d.block("rms", 1, 0, "DMM (V rms)", ["the field", "typed or", "written"], role="page")
    d.block("pp", 1, 1, "Amplitude (V pp)", ["the field", "typed or", "written"], role="page")
    d.block("setk", 2, 0, "Set K", ["the field typed", "last, in V rms,", "converted exactly"], role="page", rowspan=2)
    d.block("gw", 3, 0, "Gateway", ["the factor K", "from V rms,", "as before"], role="gw", rowspan=2)
    d.link("inst", "rms", sa="r", sb="l", fa=ROW0)
    d.link("inst", "pp", sa="r", sb="l", fa=ROW1)
    d.link("rms", "pp", sa="b", sb="t", both=True)
    d.link("rms", "setk", sa="r", sb="l", fb=ROW0)
    d.link("pp", "setk", sa="r", sb="l", fb=ROW1)
    d.link("setk", "gw", sa="r", sb="l")
    return d


FIGURES = {"framework_read_ring": ring, "framework_read_after": after, "framework_read_fresh": fresh,
           "framework_dmm_vpp": vpp}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
