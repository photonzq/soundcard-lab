"""Figures of plan Section 104: one flow diagram for each design the section weighs.
  framework_c104_all_segments: the latest-frame spectrum transforms every segment (as built before).
  framework_c104_skip: it skips what cannot be published (built).
  framework_c104_lazy_ring: the review's form, a transform at publication time read back from the input ring (limited).
  framework_c104_deferred: a deferred transform with two segment buffers (limited: more state for what only Hold shows).
  framework_c104_clip_rescan: overload rejection reads each segment again (as built before).
  framework_c104_clip_newest: the newest clipped sample, one comparison (built).
  framework_c104_hist_move: the scope history moves all its frames at every add (as built before).
  framework_c104_hist_slack: a slack and a move only when it is full (built).
  framework_c104_hist_ring: a wrapping ring (limited: its readers need the newest frames in one piece).
  framework_c104_readout_every: the readout measures the spectrum at every readout (as built before).
  framework_c104_readout_kept: the measurements kept for the result and the settings (built).
  framework_c104_aweight_table: the A-weighting's gains kept per rate and length alone (limited).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go to ../../figures/,
the PDFs to ../../research_records/opt_triage/local/ (git-ignored).
Run:  python fig_c104.py [figure name ...]   (all of them without a name)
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
    "eng": ("Engine or gateway step", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "store": ("State kept", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "out": ("What the page receives", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Frames, spectra or values",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Decision or event",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, top_extra=0.06)


def all_segments():
    d = Diagram(cols=5, rows=2, verdict="As built before: every segment transformed, though only the newest is published "
                "a thirtieth of a second later", verdict_kind="bad", **GRID)
    d.block("in", 0, 0, "Input frames", ["fed packet by", "packet"], role="eng")
    d.block("seg", 1, 0, "Each segment", ["at every hop"], role="eng")
    d.block("fft", 2, 0, "Transform", ["window, transform", "and powers"], role="eng")
    d.block("acc", 3, 0, "Latest frame", ["replaces the one", "before"], role="store")
    d.block("pub", 4, 0, "Publication", ["the newest, once", "the interval", "has passed"], role="out")
    d.block("lost", 2, 1, "Unseen work", ["most transforms", "are overwritten", "before publication"], role="limit",
            colspan=2)
    d.link("in", "seg", sa="r", sb="l")
    d.link("seg", "fft", sa="r", sb="l")
    d.link("fft", "acc", sa="r", sb="l")
    d.link("acc", "pub", sa="r", sb="l")
    d.link("acc", "lost", sa="b", sb="t", fb=0.75)
    return d


def skip():
    d = Diagram(cols=5, rows=2, verdict="Built: only a segment that can be published is transformed; the published "
                "spectra stay bit for bit", verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Input frames", ["fed packet by", "packet"], role="eng")
    d.block("seg", 1, 0, "Each segment", ["checked for", "clipping as before"], role="eng")
    d.block("fft", 2, 0, "Transform", ["only past the next", "publishable end,", "the feed's last"], role="eng")
    d.block("acc", 3, 0, "Latest frame", ["as before"], role="store")
    d.block("pub", 4, 0, "Publication", ["the same spectra,", "the same counts"], role="out")
    d.block("end", 1, 1, "Next end", ["the last published", "end and the", "interval"], role="store")
    d.block("hold", 3, 1, "Hold", ["keeps the one", "last published"], role="eng")
    d.link("in", "seg", sa="r", sb="l")
    d.link("seg", "fft", sa="r", sb="l")
    d.link("fft", "acc", sa="r", sb="l")
    d.link("acc", "pub", sa="r", sb="l")
    d.link("end", "seg", sa="t", sb="b", kind="control")
    d.link("acc", "hold", sa="b", sb="t")
    return d


def lazy_ring():
    d = Diagram(cols=5, rows=2, verdict="Limited: the review's form saves the same but must rebuild from the ring what "
                "the feed already knows", verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input frames", ["fed packet by", "packet"], role="eng")
    d.block("pubt", 1, 0, "Publication due", ["the interval", "has passed"], role="eng")
    d.block("ring", 2, 0, "Input ring", ["the newest", "segment read", "back"], role="store")
    d.block("fft", 3, 0, "Transform", ["of that one", "segment"], role="eng")
    d.block("pub", 4, 0, "Publication", ["the newest", "spectrum"], role="out")
    d.block("redo", 2, 1, "Rebuilt by hand", ["hop grid, breaks,", "rejected count,", "the input filter"],
            role="limit", colspan=2)
    d.link("in", "pubt", sa="r", sb="l")
    d.link("pubt", "ring", sa="r", sb="l", kind="control")
    d.link("ring", "fft", sa="r", sb="l")
    d.link("fft", "pub", sa="r", sb="l")
    d.link("ring", "redo", sa="b", sb="t", fb=0.25)
    return d


def deferred():
    d = Diagram(cols=5, rows=2, verdict="Limited: exact even for Hold, but two segment buffers and a pending segment "
                "for a difference only Hold shows", verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input frames", ["fed packet by", "packet"], role="eng")
    d.block("two", 1, 0, "Two buffers", ["a finished", "segment waits", "in one"], role="store")
    d.block("flush", 2, 0, "Transform late", ["when the feed", "ends or Hold", "comes"], role="eng")
    d.block("acc", 3, 0, "Latest frame", ["as before"], role="store")
    d.block("pub", 4, 0, "Publication", ["the same", "spectra"], role="out")
    d.block("state", 1, 1, "More state", ["pending segment,", "its index, every", "path that reads it"],
            role="limit", colspan=2)
    d.link("in", "two", sa="r", sb="l")
    d.link("two", "flush", sa="r", sb="l")
    d.link("flush", "acc", sa="r", sb="l")
    d.link("acc", "pub", sa="r", sb="l")
    d.link("two", "state", sa="b", sb="t", fb=0.25)
    return d


def clip_rescan():
    d = Diagram(cols=4, rows=2, verdict="As built before: each finished segment read again for a clipped sample",
                verdict_kind="bad", legend_ncol=2, **GRID)
    d.block("in", 0, 0, "Input frames", ["written into", "the segment"], role="eng")
    d.block("scan", 1, 0, "Scan", ["every sample of", "every channel", "of the segment"], role="eng")
    d.block("dec", 2, 0, "Rejected or", ["averaged"], role="eng")
    d.block("out", 3, 0, "Average", ["and the count", "rejected"], role="out")
    d.block("cost", 1, 1, "Read again", ["each sample once", "for every segment", "that holds it"], role="limit")
    d.link("in", "scan", sa="r", sb="l")
    d.link("scan", "dec", sa="r", sb="l")
    d.link("dec", "out", sa="r", sb="l")
    d.link("scan", "cost", sa="b", sb="t")
    return d


def clip_newest():
    d = Diagram(cols=4, rows=2, verdict="Built: the newest clipped sample kept while the segment fills; one comparison "
                "a segment", verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Input frames", ["written into", "the segment"], role="eng")
    d.block("mark", 1, 0, "Newest clipped", ["its index, as each", "sample arrives"], role="store")
    d.block("dec", 2, 0, "One comparison", ["clipped when it", "lies within the", "segment"], role="eng")
    d.block("out", 3, 0, "Average", ["and the same", "count rejected"], role="out")
    d.block("brk", 1, 1, "Break or clear", ["forgets it: older", "samples are in no", "later segment"], role="eng")
    d.link("in", "mark", sa="r", sb="l")
    d.link("mark", "dec", sa="r", sb="l")
    d.link("dec", "out", sa="r", sb="l")
    d.link("brk", "mark", sa="t", sb="b", kind="control")
    return d


def hist_move():
    d = Diagram(cols=4, rows=2, verdict="As built before: every add moved the whole history to make room",
                verdict_kind="bad", **GRID)
    d.block("in", 0, 0, "New frames", ["a packet of the", "input"], role="eng")
    d.block("move", 1, 0, "Move all", ["the frames kept", "shifted by the", "packet's length"], role="eng")
    d.block("buf", 2, 0, "History", ["the newest frames", "at its end"], role="store")
    d.block("read", 3, 0, "Readers", ["preview and", "scope, in", "one piece"], role="out")
    d.block("cost", 1, 1, "Moved again", ["each frame once", "per add while", "it stays"], role="limit")
    d.link("in", "move", sa="r", sb="l")
    d.link("move", "buf", sa="r", sb="l")
    d.link("buf", "read", sa="r", sb="l")
    d.link("move", "cost", sa="b", sb="t")
    return d


def hist_slack():
    d = Diagram(cols=4, rows=2, verdict="Built: new frames go into the slack; the frames that stay move only when it "
                "is full", verdict_kind="good", **GRID)
    d.block("in", 0, 0, "New frames", ["a packet of the", "input"], role="eng")
    d.block("app", 1, 0, "Append", ["after the newest,", "into the slack"], role="eng")
    d.block("buf", 2, 0, "History", ["the newest frames", "in one piece"], role="store")
    d.block("read", 3, 0, "Readers", ["unchanged"], role="out")
    d.block("full", 1, 1, "Slack full", ["the frames that", "stay move to", "the start"], role="eng")
    d.link("in", "app", sa="r", sb="l")
    d.link("app", "buf", sa="r", sb="l")
    d.link("buf", "read", sa="r", sb="l")
    d.link("app", "full", sa="b", sb="t", kind="control")
    return d


def hist_ring():
    d = Diagram(cols=4, rows=2, verdict="Limited: no move at all, but the readers need the newest frames in one piece "
                "and would copy them", verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "New frames", ["a packet of the", "input"], role="eng")
    d.block("wrap", 1, 0, "Wrapping ring", ["written where", "the oldest were"], role="store")
    d.block("cp", 2, 0, "Copy out", ["the newest frames", "joined at the", "wrap"], role="eng")
    d.block("read", 3, 0, "Readers", ["preview and", "scope"], role="out")
    d.block("cost", 2, 1, "A copy a read", ["as large as the", "move it avoids"], role="limit")
    d.link("in", "wrap", sa="r", sb="l")
    d.link("wrap", "cp", sa="r", sb="l")
    d.link("cp", "read", sa="r", sb="l")
    d.link("cp", "cost", sa="b", sb="t")
    return d


def readout_every():
    d = Diagram(cols=5, rows=2, verdict="As built before: every readout converted and measured the spectrum again",
                verdict_kind="bad", **GRID)
    d.block("res", 0, 0, "Spectrum result", ["taken from the", "engine"], role="store")
    d.block("conv", 1, 0, "Back to power", ["every bin of", "every row"], role="eng")
    d.block("meas", 2, 0, "Measurements", ["each row, the", "J-test, the", "crosstalk"], role="eng")
    d.block("json", 3, 0, "Readout text", ["the values", "written out"], role="eng")
    d.block("page", 4, 0, "Page", ["several", "readouts a", "second"], role="out")
    d.block("same", 1, 1, "Same spectrum", ["the same work,", "under the lock,", "again"], role="limit",
            colspan=2)
    d.link("res", "conv", sa="r", sb="l")
    d.link("conv", "meas", sa="r", sb="l")
    d.link("meas", "json", sa="r", sb="l")
    d.link("json", "page", sa="r", sb="l")
    d.link("meas", "same", sa="b", sb="t", fb=0.75)
    return d


def readout_kept():
    d = Diagram(cols=5, rows=2, verdict="Built: the measurements kept until a new result or new settings; the same "
                "readout text", verdict_kind="good", **GRID)
    d.block("res", 0, 0, "Spectrum result", ["taken from the", "engine: counted"], role="store")
    d.block("key", 1, 0, "Same result,", ["same settings?"], role="eng")
    d.block("meas", 2, 0, "Measurements", ["only when", "either changed"], role="eng")
    d.block("json", 3, 0, "Readout text", ["from the", "measurements", "kept"], role="eng")
    d.block("page", 4, 0, "Page", ["the same", "readout"], role="out")
    d.block("kept", 2, 1, "Kept", ["each row's", "measurements"], role="store")
    d.link("res", "key", sa="r", sb="l")
    d.link("key", "meas", sa="r", sb="l", kind="control")
    d.link("meas", "json", sa="r", sb="l")
    d.link("json", "page", sa="r", sb="l")
    d.link("meas", "kept", sa="b", sb="t")
    return d


def aweight_table():
    d = Diagram(cols=5, rows=2, verdict="Limited: the A-weighting's gains kept per rate and length save only their own "
                "share; the rest stays", verdict_kind="limited", **GRID)
    d.block("res", 0, 0, "Spectrum result", ["taken from the", "engine"], role="store")
    d.block("conv", 1, 0, "Back to power", ["every bin of", "every row"], role="eng")
    d.block("meas", 2, 0, "Measurements", ["with the gains", "from a table"], role="eng")
    d.block("json", 3, 0, "Readout text", ["the values", "written out"], role="eng")
    d.block("page", 4, 0, "Page", ["several", "readouts a", "second"], role="out")
    d.block("tab", 2, 1, "Gain table", ["per rate and", "length"], role="store")
    d.block("rest", 0, 1, "Still repeated", ["the conversion and", "the measurements"], role="limit", colspan=2)
    d.link("res", "conv", sa="r", sb="l")
    d.link("conv", "meas", sa="r", sb="l")
    d.link("meas", "json", sa="r", sb="l")
    d.link("json", "page", sa="r", sb="l")
    d.link("tab", "meas", sa="t", sb="b")
    return d


FIGURES = {
    "framework_c104_all_segments": all_segments,
    "framework_c104_skip": skip,
    "framework_c104_lazy_ring": lazy_ring,
    "framework_c104_deferred": deferred,
    "framework_c104_clip_rescan": clip_rescan,
    "framework_c104_clip_newest": clip_newest,
    "framework_c104_hist_move": hist_move,
    "framework_c104_hist_slack": hist_slack,
    "framework_c104_hist_ring": hist_ring,
    "framework_c104_readout_every": readout_every,
    "framework_c104_readout_kept": readout_kept,
    "framework_c104_aweight_table": aweight_table,
}


def main():
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    bad = []
    for name in names:
        d = FIGURES[name]()
        try:
            d.save(LOCAL / name)
        except SystemExit as e:
            bad.append(str(e))
            continue
        png = LOCAL / (name + ".png")
        (FIG / (name + ".png")).write_bytes(png.read_bytes())
        png.unlink()
        print("wrote", name)
    if bad:
        sys.exit("; ".join(bad))


if __name__ == "__main__":
    main()
