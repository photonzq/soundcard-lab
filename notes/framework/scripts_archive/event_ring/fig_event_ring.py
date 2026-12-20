"""Figures of plan Section 107, the event ring's mixed records: one flow diagram for each way of keeping two writers
out of one slot that the section weighs.
  framework_evring_claim: the writer claims its slot with a compare-and-swap before writing, and gives its event up
      when the slot is busy or holds a newer event (good, recommended).
  framework_evring_perwriter: one ring for each writer thread, merged by the readers (limited: the layout and every
      reader change).
  framework_evring_larger: a larger ring (bad: the overtaking only grows rarer).
  framework_evring_wait: the writer waits until the slot's older writer has finished (bad: a real-time thread can
      spin behind a stopped writer).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go to ../../figures/,
the PDFs to the folder given as the first argument (default: the scratch folder of the run, not kept in git).
Run:  python fig_event_ring.py [pdf_folder]
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
PDF_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "eng": ("Engine thread that writes events", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "ring": ("Event ring in shared memory", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "rd": ("Reader: gateway, Python client", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Records or steps",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, top_extra=0.06)


def claim():
    d = Diagram(cols=5, rows=2, verdict="Recommended: at most one writer per slot; an overtaken writer gives one event "
                "up; readers unchanged", verdict_kind="good", **GRID)
    d.block("res", 0, 0, "Reserve", ["the event's", "number, one", "fetch-and-add"], role="eng")
    d.block("claim", 1, 0, "Claim the slot", ["compare-and-swap", "its sequence", "word to busy"], role="eng")
    d.block("fields", 2, 0, "Write the fields", ["only the", "claiming writer", "writes them"], role="eng")
    d.block("seq", 3, 0, "Publish", ["the event's own", "number in the", "sequence word"], role="ring")
    d.block("rd", 4, 0, "Reader", ["the number before", "and after the", "copy, as now"], role="rd")
    d.block("give", 1, 1, "Give it up", ["slot busy, or a", "newer event", "already there"], role="limit")
    d.link("res", "claim", sa="r", sb="l")
    d.link("claim", "fields", sa="r", sb="l")
    d.link("fields", "seq", sa="r", sb="l")
    d.link("seq", "rd", sa="r", sb="l")
    d.link("claim", "give", sa="b", sb="t")
    return d


def perwriter():
    d = Diagram(cols=4, rows=2, verdict="Limited: no slot is ever shared, but the layout and every reader change",
                verdict_kind="limited", **GRID)
    d.block("w", 0, 0, "Each writer", ["capture, render,", "control thread"], role="eng")
    d.block("own", 1, 0, "Its own ring", ["one writer", "per ring, numbers", "from one count"], role="ring")
    d.block("merge", 2, 0, "Readers merge", ["the rings by", "event number"], role="rd")
    d.block("out", 3, 0, "Events in order", ["as one list", "for the log", "and the pages"], role="rd")
    d.block("cost", 1, 1, "Layout changes", ["a ring per thread;", "gateway, Python", "and tools change"], role="limit")
    d.link("w", "own", sa="r", sb="l")
    d.link("own", "merge", sa="r", sb="l")
    d.link("merge", "out", sa="r", sb="l")
    d.link("own", "cost", sa="b", sb="t")
    return d


def larger():
    d = Diagram(cols=4, rows=2, verdict="Not a fix: a larger ring only makes the overtaking rarer", verdict_kind="bad",
                **GRID)
    d.block("w", 0, 0, "Writers", ["as now, no", "claim"], role="eng")
    d.block("ring", 1, 0, "A larger ring", ["more records", "before a slot", "comes round"], role="ring")
    d.block("rd", 2, 0, "Reader", ["the number before", "and after the", "copy"], role="rd")
    d.block("out", 3, 0, "Mostly whole", ["records, but", "not always"], role="rd")
    d.block("still", 1, 1, "Still possible", ["a writer stopped", "long enough is", "still overtaken"], role="limit")
    d.link("w", "ring", sa="r", sb="l")
    d.link("ring", "rd", sa="r", sb="l")
    d.link("rd", "out", sa="r", sb="l")
    d.link("ring", "still", sa="b", sb="t")
    return d


def wait():
    d = Diagram(cols=4, rows=2, verdict="Not taken: no event is lost, but a writer can wait behind a stopped one",
                verdict_kind="bad", **GRID)
    d.block("res", 0, 0, "Reserve", ["the event's", "number"], role="eng")
    d.block("busy", 1, 0, "Slot busy?", ["an older writer", "still writing", "there"], role="eng")
    d.block("fields", 2, 0, "Write and publish", ["once the older", "writer has", "finished"], role="ring")
    d.block("rd", 3, 0, "Reader", ["as now"], role="rd")
    d.block("spin", 1, 1, "Writer waits", ["a real-time thread", "spins behind", "a stopped one"], role="limit")
    d.link("res", "busy", sa="r", sb="l")
    d.link("busy", "fields", sa="r", sb="l")
    d.link("fields", "rd", sa="r", sb="l")
    d.link("busy", "spin", sa="b", sb="t")
    return d


FIGURES = {"framework_evring_claim": claim, "framework_evring_perwriter": perwriter,
           "framework_evring_larger": larger, "framework_evring_wait": wait}

if __name__ == "__main__":
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    for name, make in FIGURES.items():
        print(name)
        make().save(FIG / name)
        shutil.move(str((FIG / name).with_suffix(".pdf")), str(PDF_DIR / (name + ".pdf")))
