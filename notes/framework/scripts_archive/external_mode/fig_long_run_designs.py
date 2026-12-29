"""Figures of the plan's 176.9 (a long free run of the external mode): one flow diagram for each design it weighs.
  framework_long_run_windows: the input read in exact windows chunk by chunk, as the External trigger reads its record
      (limited: a gap, an overwrite and a stalled writer give the same refusal, and a chunk across a gap is lost whole).
  framework_long_run_reader: the input read by a continuous reader of the FRA's own, the reader of the main page's
      analysis, its pieces fed to the averages (good: a break costs one segment, not the run).
  framework_long_run_rotate: the table's windows of 128 columns published in turn (limited: no gateway change, but a
      refresh takes one poll per window and the columns shown are of different ages).
  framework_long_run_revision: the table's windows under a revision number, the gateway swapping in a whole revision
      (limited: one moment's table, but one tick per window, hundreds for long segments).
  framework_long_run_slot: the whole band in a results slot of its own (good: one buffer per update, one moment's
      table, and the slot's kind marks the external run).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/external_mode/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_long_run_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "external_mode" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "ring": ("Input ring, every frame", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "eng": ("Engine stage as today", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "new": ("Added by the design", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "gw": ("Gateway", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings, or what limits the design",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
WIDE = 2 * CELL_W + GAP_X
LEFT_COL, RIGHT_COL = (CELL_W / 2) / WIDE, (CELL_W + GAP_X + CELL_W / 2) / WIDE


def grid(legend_rows):
    """The diagrams' common grid, with as many legend rows as the legend's two columns need."""
    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,
                top_extra=0.06)


def windows():
    d = Diagram(cols=4, rows=2, verdict="Limited: a gap, an overwrite and a stalled writer give the same refusal, "
                "and a chunk across a gap is lost whole", verdict_kind="limited", **grid(4))
    d.block("ring", 0, 0, "Input ring", ["reference and", "response, every", "frame"], role="ring")
    d.block("copy", 1, 0, "Exact window", ["each chunk", "copied whole,", "or refused"], role="eng")
    d.block("seg", 2, 0, "Segments", ["assembled", "in the cross-", "spectrum"], role="eng")
    d.block("avg", 3, 0, "Averages", ["per bin,", "updated in", "place"], role="eng")
    d.block("one", 1, 1, "One answer", ["gap, overwrite", "or stall: the", "same refusal"], role="limit")
    d.link("ring", "copy", sa="r", sb="l")
    d.link("copy", "seg", sa="r", sb="l")
    d.link("seg", "avg", sa="r", sb="l")
    d.link("copy", "one", sa="b", sb="t", kind="control")
    return d


def reader():
    d = Diagram(cols=4, rows=2, verdict="Good: the reader of the main page's analysis; a break costs one segment, "
                "not the run", verdict_kind="good", **grid(3))
    d.block("ring", 0, 0, "Input ring", ["reference and", "response, every", "frame"], role="ring")
    d.block("read", 1, 0, "Reader", ["pieces, breaks", "marked, frames", "missed counted"], role="eng")
    d.block("seg", 2, 0, "Segments", ["a break starts", "a new one;", "overloads out"], role="new")
    d.block("avg", 3, 0, "Averages", ["per bin,", "updated in", "place"], role="eng")
    d.block("delay", 2, 1, "Delay line", ["the reference's", "last frames,", "the delay long"], role="new")
    d.link("ring", "read", sa="r", sb="l")
    d.link("read", "seg", sa="r", sb="l")
    d.link("seg", "avg", sa="r", sb="l")
    d.link("delay", "seg", sa="t", sb="b", kind="control")
    return d


def rotate():
    d = Diagram(cols=4, rows=2, verdict="Limited: no gateway change, but a refresh takes a poll per window, and "
                "the columns differ in age", verdict_kind="limited", **grid(4))
    d.block("table", 0, 0, "Table", ["every column", "changes at", "each update"], role="new")
    d.block("win", 1, 0, "Windows", ["one window", "per poll,", "in turn"], role="new")
    d.block("gw", 2, 0, "Gateway", ["overwrites the", "columns it", "holds"], role="gw")
    d.block("page", 3, 0, "Page", ["draws the", "table it is", "sent"], role="page")
    d.block("age", 1, 1, "Ages mixed", ["a refresh takes", "many polls;", "columns differ"], role="limit")
    d.link("table", "win", sa="r", sb="l")
    d.link("win", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("win", "age", sa="b", sb="t", kind="control")
    return d


def revision():
    d = Diagram(cols=4, rows=2, verdict="Limited: one moment's table, but one tick per window, hundreds for long "
                "segments", verdict_kind="limited", **grid(4))
    d.block("snap", 0, 0, "Snapshot", ["one moment's", "table and its", "revision"], role="new")
    d.block("win", 1, 0, "Windows", ["fetched one", "per tick"], role="eng")
    d.block("gw", 2, 0, "Gateway", ["gathers a whole", "revision, then", "swaps it in"], role="gw")
    d.block("page", 3, 0, "Page", ["draws the", "table it is", "sent"], role="page")
    d.block("long", 1, 1, "Long segments", ["hundreds of", "windows per", "refresh"], role="limit")
    d.link("snap", "win", sa="r", sb="l")
    d.link("win", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("win", "long", sa="b", sb="t", kind="control")
    return d


def slot():
    d = Diagram(cols=4, rows=2, verdict="Good: one buffer per update, one moment's table, and the slot's kind "
                "marks the external run", verdict_kind="good", **grid(3))
    d.block("snap", 0, 0, "Snapshot", ["H1, H2,", "coherence and", "SNR per bin"], role="new")
    d.block("slot", 1, 0, "Own slot", ["the whole", "band in one", "buffer"], role="new")
    d.block("gw", 2, 0, "Gateway", ["one read per", "poll, sent as", "a table"], role="gw")
    d.block("page", 3, 0, "Page", ["draws it as a", "two-input run"], role="page")
    d.block("mark", 1, 1, "Marker", ["the slot's kind", "says nothing", "was played"], role="new")
    d.link("snap", "slot", sa="r", sb="l")
    d.link("slot", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("slot", "mark", sa="b", sb="t", kind="control")
    return d


FIGURES = {"framework_long_run_windows": windows, "framework_long_run_reader": reader,
           "framework_long_run_rotate": rotate, "framework_long_run_revision": revision,
           "framework_long_run_slot": slot}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
