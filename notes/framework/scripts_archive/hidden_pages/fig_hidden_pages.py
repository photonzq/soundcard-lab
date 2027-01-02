"""Figures of the plan's section on pages that a browser throttles, freezes or unloads (framework_plan.md, Section 186):
the gateway's main loop hands the engine's results to the files on the host and, through one send queue for each page,
to the pages; a page that reads slowly or not at all loses frames or its connection, and the files do not wait for it.
  framework_hidden_pages: the flow, with the places where a page loses data and where a closed page's trend traces are
      held while saving (Section 56.4). It is also the way H1, as now: a hidden main page still takes the rows.
  framework_hidden_no_rows: the way H2, a hidden main page asks for no spectrogram rows.
  framework_gap_as_now, framework_gap_flag_new, framework_gap_times, framework_gap_real_time,
  framework_gap_sent_again: the ways G1 to G5 of marking a gap in the spectrogram's rows (Section 186.6): as now, a
      flag after every pause of a page's rows, the page reading the rows' times, the time axis in real time, and the
      missing rows sent again from rows the gateway keeps.
  framework_keep_documented, framework_keep_screen_on, framework_keep_background: the ways W1 to W3 of keeping a
      page active (Section 186.7): as now with the browsers' own means written down, a switch that keeps the screen
      on (Screen Wake Lock), and a switch that keeps a page running in the background (a Web Lock or a sound).
Diagrams with flow_style.py (their layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/hidden_pages/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_hidden_pages.py [name ...]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "hidden_pages" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("The browser's page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "code": ("The gateway as it stands", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "data": ("Files on the host", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "limit": ("What a page may lose", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "new": ("Added by the way", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "short": ("Where the way falls short", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "user": ("What the user does", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "browser": ("The browser's own rules", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("What a step hands on",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("What follows from it",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
WIDE = 2 * CELL_W + GAP_X
LEFT_COL = (CELL_W / 2) / WIDE
RIGHT_COL = 1.0 - LEFT_COL


def _diagram(verdict, kind):
    return Diagram(cols=4, rows=2, verdict=verdict, verdict_kind=kind, cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X,
                   gap_y=GAP_Y, legend_rows=3, legend_ncol=2, top_extra=0.06)


def _rows_path(d, queue_lines, page_role="page", page_title="Main page", page_lines=("a tick on the", "time axis at",
                                                                                     "a flagged row")):
    """The spectrogram's rows from the gateway to the main page and on to the 3D window, right to left."""
    d.block("sg", 3, 0, "Spectrogram", ["flags the first", "row after a break", "in its input"], role="code")
    d.block("queue", 2, 0, "Send queue", list(queue_lines), role="code")
    d.block("page", 1, 0, page_title, list(page_lines), role=page_role)
    d.block("wf", 0, 0, "3D window", ["a flagged slice", "in the marker's", "colour"], role="page")
    d.link("sg", "queue", sa="l", sb="r")
    d.link("queue", "page", sa="l", sb="r")
    d.link("page", "wf", sa="l", sb="r")


def hidden_pages():
    d = Diagram(cols=4, rows=2, verdict="Good: the host's saving never waits for a page; a hidden, frozen or unloaded "
                "page sees gaps", verdict_kind="good", cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y,
                legend_rows=3, legend_ncol=2, top_extra=0.06)
    d.block("page", 0, 0, "Browser page", ["shown, hidden,", "frozen or", "unloaded"], role="page")
    d.block("queue", 1, 0, "Send queue", ["one for each", "page, with its", "own writer"], role="code")
    d.block("main", 2, 0, "Main loop", ["the engine's", "results, never", "waits for a page"], role="code")
    d.block("files", 3, 0, "Files", ["lock-in history,", "Meters log,", "while saving"], role="data")
    d.block("gaps", 0, 1, "Gaps on the page", ["series dropped, or", "the connection closed", "and opened again"],
            role="limit", colspan=2)
    d.block("held", 2, 1, "A closed page", ["its trend traces", "held and logged on", "while saving"], role="code",
            colspan=2)
    d.link("main", "queue", sa="l", sb="r")
    d.link("queue", "page", sa="l", sb="r")
    d.link("main", "files", sa="r", sb="l")
    d.link("queue", "gaps", sa="b", sb="t", fb=1.0 - LEFT_COL, kind="control")
    d.link("main", "held", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def hidden_no_rows():
    """H2: a hidden main page asks for no spectrogram rows, unless the 3D window is open."""
    d = _diagram("Limited: the client saves the rows' traffic; the picture has a gap for the time hidden", "limited")
    d.block("page", 0, 0, "Hidden page", ["asks for no rows,", "unless the 3D", "window is open"], role="new")
    d.block("queue", 1, 0, "Send queue", ["no rows for", "this page"], role="code")
    d.block("sg", 2, 0, "Spectrogram", ["rows made while", "any page asks", "for them"], role="code")
    d.block("main", 3, 0, "Main loop", ["the engine's", "input, read", "as it comes"], role="code")
    d.block("back", 0, 1, "Shown again", ["asks again;", "rows from", "then on"], role="page")
    d.block("gap", 1, 1, "A gap in the picture", ["marked only when no", "other page asked", "for rows meanwhile"],
            role="short", colspan=2)
    d.link("main", "sg", sa="l", sb="r")
    d.link("sg", "queue", sa="l", sb="r")
    d.link("queue", "page", sa="l", sb="r")
    d.link("page", "back", sa="b", sb="t", kind="control")
    d.link("back", "gap", sa="r", sb="l", kind="control")
    return d


def gap_as_now():
    """G1: the flags of the spectrogram and of the queue, drawn as ticks; a new connection's join and lengths not."""
    d = _diagram("Limited: gaps are ticked, but not a join after a new connection, and no gap shows its length",
                 "limited")
    _rows_path(d, ["flags the next", "rows after rows", "it dropped"])
    d.block("len", 0, 1, "No length", ["the first row's time", "is not read; the axis", "counts rows"],
            role="short", colspan=2)
    d.block("conn", 2, 1, "A new connection", ["its first rows carry", "no flag when rows", "went on meanwhile"],
            role="short", colspan=2)
    d.link("page", "len", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    d.link("queue", "conn", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def gap_flag_new():
    """G2: a page's queue starts with its gap flag set, and sets it again when the page asks for rows again."""
    d = _diagram("Good: the join after a new connection ticked too, in the gateway alone; gaps show no length",
                 "good")
    _rows_path(d, ["flags the next", "rows after rows", "it dropped"])
    d.block("len", 0, 1, "No length", ["the axis still", "counts rows"], role="short", colspan=2)
    d.block("pause", 2, 1, "A pause flagged", ["a new queue, or rows", "asked for again,", "starts with the flag"],
            role="new", colspan=2)
    d.link("page", "len", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    d.link("pause", "queue", sa="t", sb="b", fa=LEFT_COL, kind="control")
    return d


def gap_times():
    """G3: the page compares each message's first row's time with the time it expects."""
    d = _diagram("Good: every gap between messages found, with its length; no change to the gateway", "good")
    d.block("sg", 3, 0, "Spectrogram", ["each message", "carries its first", "row's time"], role="code")
    d.block("queue", 2, 0, "Send queue", ["flags as now"], role="code")
    d.block("page", 1, 0, "Main page", ["compares that time", "with its newest", "row's, plus a row"],
            role="new")
    d.block("tick", 0, 0, "Tick and length", ["a tick, and the", "gap's length in the", "cursor's readout"],
            role="new")
    d.block("inside", 1, 1, "A break inside a message", ["flagged, with no length:", "only the first row's",
                                                          "time is sent"], role="short", colspan=2)
    d.link("sg", "queue", sa="l", sb="r")
    d.link("queue", "page", sa="l", sb="r")
    d.link("page", "tick", sa="l", sb="r")
    d.link("page", "inside", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def gap_real_time():
    """G4: the missing time left empty, so that the time axis stays true."""
    d = _diagram("Limited: the time axis stays true, but a gap longer than the picture empties it", "limited")
    d.block("sg", 3, 0, "Spectrogram", ["each message", "carries its first", "row's time"], role="code")
    d.block("page", 2, 0, "Main page", ["finds each gap", "and its length", "from the times"], role="new")
    d.block("empty", 1, 0, "Empty rows", ["as many as the", "gap is long, in", "the background"], role="new")
    d.block("axis", 0, 0, "Time axis", ["true for", "every row"], role="page")
    d.block("long", 0, 1, "A long gap", ["longer than the", "picture: the rows", "before it are gone"],
            role="short", colspan=2)
    d.link("sg", "page", sa="l", sb="r")
    d.link("page", "empty", sa="l", sb="r")
    d.link("empty", "axis", sa="l", sb="r")
    d.link("empty", "long", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    return d


def gap_sent_again():
    """G5: the gateway keeps the last span's rows and sends the missing ones to a page that returns."""
    d = _diagram("Limited: the picture whole after a short gap, at the gateway's memory and a burst on return",
                 "limited")
    d.block("sg", 3, 0, "Spectrogram", ["rows as", "they are made"], role="code")
    d.block("kept", 2, 0, "Kept rows", ["the last span's", "rows, kept by", "the gateway"], role="new")
    d.block("queue", 1, 0, "Send queue", ["the missing rows,", "then the", "new ones"], role="code")
    d.block("page", 0, 0, "Main page", ["draws them", "where they", "belong"], role="page")
    d.block("ask", 0, 1, "Asks again", ["names its newest", "row's time when it", "connects or shows"],
            role="new", colspan=2)
    d.block("cost", 3, 1, "The cost", ["memory for the", "span; a burst", "on the return"], role="short")
    d.link("sg", "kept", sa="l", sb="r")
    d.link("kept", "queue", sa="l", sb="r")
    d.link("queue", "page", sa="l", sb="r")
    d.link("ask", "kept", sa="r", sb="b", fb=0.3, kind="control")
    d.link("kept", "cost", sa="b", sb="l", fa=0.75, kind="control")
    return d


def keep_documented():
    """W1: the pages keep nothing awake; the manual and the READMEs say how the user keeps a page active."""
    d = _diagram("Good: nothing kept awake unless the user asks, by the browser's own means", "good")
    d.block("doc", 0, 0, "The manual", ["and the READMEs", "say how to keep", "a page active"], role="new")
    d.block("user", 1, 0, "The user", ["when a page", "must keep", "running"], role="user")
    d.block("front", 2, 0, "Window in front", ["its own window,", "not covered, the", "screen unlocked"],
            role="user")
    d.block("page", 3, 0, "Browser page", ["shown: no rule", "of the browser", "acts on it"], role="page")
    d.block("list", 1, 1, "Site list", ["kept active: no", "sleeping, freezing", "or discarding"], role="user")
    d.block("timers", 0, 1, "Timers slowed", ["in a background", "tab; the pages", "bear it"], role="short")
    d.link("doc", "user", sa="r", sb="l")
    d.link("user", "front", sa="r", sb="l")
    d.link("front", "page", sa="r", sb="l")
    d.link("user", "list", sa="b", sb="t", kind="control")
    d.link("list", "page", sa="r", sb="b", kind="control")
    d.link("list", "timers", sa="l", sb="r", kind="control")
    return d


def keep_screen_on():
    """W2: a switch in the display settings asks for a screen wake lock while the page is shown."""
    d = _diagram("Limited: a page in front stays shown on a tablet; not at a LAN address over http", "limited")
    d.block("switch", 3, 0, "Display settings", ["a switch: keep", "the screen on"], role="new")
    d.block("lock", 2, 0, "Wake lock", ["asked for while", "shown, and again", "at each return"], role="new")
    d.block("screen", 1, 0, "Screen", ["stays on, so", "the page stays", "shown"], role="browser")
    d.block("page", 0, 0, "Browser page", ["draws and", "receives as", "when watched"], role="page")
    d.block("lan", 2, 1, "At a LAN address", ["plain http: no lock;", "the switch disabled,", "its icon says why"],
            role="short", colspan=2)
    d.block("tab", 0, 1, "A background tab", ["the lock goes", "when the page", "is hidden"], role="short",
            colspan=2)
    d.link("switch", "lock", sa="l", sb="r")
    d.link("lock", "screen", sa="l", sb="r")
    d.link("screen", "page", sa="l", sb="r")
    d.link("lock", "lan", sa="b", sb="t", fb=LEFT_COL, kind="control")
    d.link("screen", "tab", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    return d


def keep_background():
    """W3: the page holds a Web Lock or plays a faint sound, so that the browsers' heuristics spare it."""
    d = _diagram("Bad: a side effect, in some browsers only, that spends the battery the user wants saved", "bad")
    d.block("switch", 3, 0, "A switch", ["keep running", "in the", "background"], role="new")
    d.block("hold", 2, 0, "Lock or sound", ["a Web Lock held,", "or a faint", "sound played"], role="new")
    d.block("rules", 1, 0, "Heuristics", ["a lock spares", "Chrome's freezing;", "sound all of them"],
            role="browser")
    d.block("page", 0, 0, "Browser page", ["kept running", "in some cases"], role="page")
    d.block("promise", 0, 1, "Not promised", ["discarding, Android", "and Safari still act;", "rules may change"],
            role="short", colspan=2)
    d.block("battery", 2, 1, "The battery", ["spent while", "nobody looks"], role="short", colspan=2)
    d.link("switch", "hold", sa="l", sb="r")
    d.link("hold", "rules", sa="l", sb="r")
    d.link("rules", "page", sa="l", sb="r")
    d.link("rules", "promise", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    d.link("hold", "battery", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


FIGURES = {"framework_hidden_pages": hidden_pages, "framework_hidden_no_rows": hidden_no_rows,
           "framework_keep_documented": keep_documented, "framework_keep_screen_on": keep_screen_on,
           "framework_keep_background": keep_background,
           "framework_gap_as_now": gap_as_now, "framework_gap_flag_new": gap_flag_new,
           "framework_gap_times": gap_times, "framework_gap_real_time": gap_real_time,
           "framework_gap_sent_again": gap_sent_again}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
