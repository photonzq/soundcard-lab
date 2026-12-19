"""Figures of plan Section 102, the lock-in's statistics over its window: one flow diagram for each way of keeping them
that the section weighs.
  framework_lockin_stats_twopass: two passes over the whole history at every snapshot (as built before: exact, but the
      cost grows with the window).
  framework_lockin_stats_sums: running sums of the outputs and their squares, the leaving output subtracted (constant
      cost, but the deviation cancels when the mean dwarfs the spread).
  framework_lockin_stats_welford: Welford's update with the leaving output removed (limited: the removals' rounding
      builds up and needs a full pass now and then).
  framework_lockin_stats_blocks: blocks of the ring, each kept by Welford's update and emptied before it is written
      again, merged by Chan's rule at a snapshot (built).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go to ../../figures/,
the PDFs to ../../research_records/opt_triage/local/ (git-ignored).
Run:  python fig_lockin_stats.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "opt_triage" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "eng": ("Engine step", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "store": ("State the engine keeps", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "out": ("Snapshot's result", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Outputs or values",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Event that rebuilds the blocks",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, top_extra=0.06)


def twopass():
    d = Diagram(cols=5, rows=2, verdict="As built before: exact, but every snapshot reads the whole history twice",
                verdict_kind="bad", **GRID)
    d.block("new", 0, 0, "New output", ["settled, with", "a value"], role="eng")
    d.block("ring", 1, 0, "History ring", ["the window's", "outputs"], role="store")
    d.block("p1", 2, 0, "First pass", ["every output:", "the mean"], role="eng")
    d.block("p2", 3, 0, "Second pass", ["every output:", "the squared", "deviations"], role="eng")
    d.block("res", 4, 0, "Mean and", ["deviation of", "X and Y"], role="out")
    d.block("cost", 2, 1, "Cost of the window", ["both passes read", "the whole history", "at every snapshot"],
            role="limit", colspan=2)
    d.link("new", "ring", sa="r", sb="l")
    d.link("ring", "p1", sa="r", sb="l")
    d.link("p1", "p2", sa="r", sb="l")
    d.link("p2", "res", sa="r", sb="l")
    d.link("p1", "cost", sa="b", sb="t", fb=0.25)
    d.link("p2", "cost", sa="b", sb="t", fb=0.75)
    return d


def sums():
    d = Diagram(cols=5, rows=2, verdict="Constant cost, but the deviation cancels when the mean dwarfs the spread, as "
                "a lock-in's output usually does", verdict_kind="bad", **GRID)
    d.block("new", 0, 0, "New output", ["settled, with", "a value"], role="eng")
    d.block("upd", 1, 0, "Running sums", ["of the outputs", "and their squares;", "the leaving one", "subtracted"],
            role="store")
    d.block("snap", 2, 0, "Snapshot", ["reads the sums", "only"], role="eng")
    d.block("calc", 3, 0, "Deviation", ["mean square less", "the square of", "the mean"], role="eng")
    d.block("res", 4, 0, "Mean and", ["deviation of", "X and Y"], role="out")
    d.block("canc", 3, 1, "Cancellation", ["two nearly equal", "terms: most digits", "of the spread lost"],
            role="limit")
    d.block("drift", 1, 1, "Drift", ["each subtraction", "rounds; the errors", "add up"], role="limit")
    d.link("new", "upd", sa="r", sb="l")
    d.link("upd", "snap", sa="r", sb="l")
    d.link("snap", "calc", sa="r", sb="l")
    d.link("calc", "res", sa="r", sb="l")
    d.link("calc", "canc", sa="b", sb="t")
    d.link("upd", "drift", sa="b", sb="t")
    return d


def welford():
    d = Diagram(cols=5, rows=2, verdict="Limited: constant cost, but the removals' rounding builds up and needs a full "
                "pass now and then", verdict_kind="limited", **GRID)
    d.block("new", 0, 0, "New output", ["settled, with", "a value"], role="eng")
    d.block("upd", 1, 0, "Welford update", ["the new output in,", "the leaving one", "taken out"], role="store")
    d.block("snap", 2, 0, "Snapshot", ["reads the mean", "and the sum of", "squared deviations"], role="eng")
    d.block("res", 3, 0, "Mean and", ["deviation of", "X and Y"], role="out")
    d.block("drift", 1, 1, "Drift", ["each removal", "rounds; the sum", "can turn negative"], role="limit")
    d.block("redo", 2, 1, "Full pass", ["over the history", "now and then to", "bound the error"], role="limit")
    d.link("new", "upd", sa="r", sb="l")
    d.link("upd", "snap", sa="r", sb="l")
    d.link("snap", "res", sa="r", sb="l")
    d.link("upd", "drift", sa="b", sb="t")
    d.link("drift", "redo", sa="r", sb="l")
    return d


def blocks():
    d = Diagram(cols=5, rows=2, verdict="Built: a snapshot merges the blocks and sums at most one block's outputs; the "
                "cost no longer grows with the window", verdict_kind="good", **GRID)
    d.block("new", 0, 0, "New output", ["settled, with", "a value"], role="eng")
    d.block("blk", 1, 0, "Its block", ["Welford update;", "a block is emptied", "before it is", "written again"],
            role="store")
    d.block("merge", 2, 0, "Merge", ["the blocks by", "Chan's rule"], role="eng")
    d.block("old", 3, 0, "Oldest outputs", ["in the block being", "written again:", "summed directly"], role="eng")
    d.block("res", 4, 0, "Mean and", ["deviation of", "X and Y"], role="out")
    d.block("ev", 0, 1, "Turn, new window", ["Auto phase turns", "the outputs; a", "new window keeps", "the newest"],
            role="eng")
    d.block("rb", 1, 1, "Blocks rebuilt", ["from the history,", "once per event"], role="store")
    d.link("new", "blk", sa="r", sb="l")
    d.link("blk", "merge", sa="r", sb="l")
    d.link("merge", "old", sa="r", sb="l")
    d.link("old", "res", sa="r", sb="l")
    d.link("ev", "rb", sa="r", sb="l", kind="control")
    d.link("rb", "blk", sa="t", sb="b", kind="control")
    return d


FIGURES = {
    "framework_lockin_stats_twopass": twopass,
    "framework_lockin_stats_sums": sums,
    "framework_lockin_stats_welford": welford,
    "framework_lockin_stats_blocks": blocks,
}


def main():
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        d = FIGURES[name]()
        d.save(LOCAL / name)
        png = LOCAL / (name + ".png")
        (FIG / (name + ".png")).write_bytes(png.read_bytes())
        png.unlink()
        print("wrote", name)


if __name__ == "__main__":
    main()
