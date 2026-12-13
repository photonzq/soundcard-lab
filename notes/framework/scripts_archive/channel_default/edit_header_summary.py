"""The acquisition summary of the shared header ("192 kHz · exclusive · Gaps 0 · Underruns 0", #hdr-health) and its
Clear (×, #hdr-health-clear) move from row 2 to row 1, left of the Display settings button (the user's request;
framework_plan.md, Section 68). The summary gets a slot of fixed width with its text at the right end, and the Clear
keeps its room while hidden (the class slot-hidden instead of the hidden attribute, which style.css turns into
display: none), so that neither moves anything in the header. The recording's indicator and Stop recording stay at the
start of row 2. header_check.js and pages_header_check.py follow.

Each anchor must occur exactly once; the files' line endings are kept. Argument: the repository root.

    python edit_header_summary.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


HEADER = [
    ("""// The header shared by every page (notes/framework/interfaces.md, Section 8.3), in two rows that keep their height
// whatever they show: row 1 the links to the other pages with the current one marked, the output indicator and Stop
// output; row 2 the status line, the clipping badges for the input and the output, and Stop output's reply, each in
// room of its own.""",
     """// The header shared by every page (notes/framework/interfaces.md, Section 8.3), in two rows that keep their height
// whatever they show: row 1 the links to the other pages with the current one marked, the acquisition summary (rate,
// mode, gaps, underruns) with its Clear, the Display settings button, the output indicator and Stop output; row 2 the
// recording's indicator, the status line, the clipping badges for the input and the output, and Stop output's reply,
// each in room of its own."""),
    ("""    let lastState = null;
    const line = document.querySelector(".header-line");
    line?.insertAdjacentHTML("afterbegin",
        '<span id="hdr-health" class="small"></span>' +
        '<button id="hdr-health-clear" type="button" title="Clear stream counters (gaps, underruns, clipped samples)" aria-label="Clear stream counters" hidden>&times;</button>' +
        '<a id="hdr-rec" href="/files" target="scm-files" hidden></a>' +""",
     """    let lastState = null;
    // The acquisition summary and its Clear open row 1, left of the Display settings button (framework_plan.md,
    // Section 68): the summary in a slot of fixed width, the Clear's room kept while it is hidden (slot-hidden), so
    // that neither moves the header. The recording's indicator and Stop recording open row 2.
    document.querySelector(".header-end")?.insertAdjacentHTML("afterbegin",
        '<span id="hdr-health" class="small"></span>' +
        '<button id="hdr-health-clear" class="slot-hidden" type="button" title="Clear stream counters (gaps, underruns, clipped samples)" aria-label="Clear stream counters">&times;</button>');
    const line = document.querySelector(".header-line");
    line?.insertAdjacentHTML("afterbegin",
        '<a id="hdr-rec" href="/files" target="scm-files" hidden></a>' +"""),
    ("""        put(healthClear, "hidden", !hasBreaks);""",
     """        healthClear?.classList.toggle("slot-hidden", !hasBreaks);  // its room kept while hidden"""),
]

CSS = [
    ("""#hdr-health { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }""",
     """/* Row 1, left of the Display settings button (Section 68): the acquisition summary in a slot of fixed width, its
   text at the slot's right end and cut with an ellipsis (its title holds it whole); its Clear keeps its room while
   hidden (slot-hidden). A change of either moves nothing in the header. */
#hdr-health { flex: 0 1 46ch; width: 46ch; text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }"""),
]

CSS_ROW1 = [
    (""".header-end { margin-left: auto; display: flex; align-items: baseline; gap: 12px; }""",
     """/* Row 1's right end takes the room the links leave (flex 1 1 0) and keeps its items at the right, so that the
   acquisition summary shrinks with an ellipsis in a narrow window instead of pushing the group under the links. */
.header-end { flex: 1 1 0; min-width: 0; justify-content: flex-end; display: flex; align-items: baseline; gap: 12px; }
.header-end > :not(#hdr-health) { flex: none; white-space: nowrap; }  /* only the summary shrinks */"""),
]

CHECK_JS = [
    ("""const ids = {"hdr-health": node({}), "hdr-health-clear": node({hidden: true}),""",
     """const ids = {"hdr-health": node({}), "hdr-health-clear": node({className: "slot-hidden"}),"""),
    ("""check("no gaps or underruns hides health clear button", ids["hdr-health-clear"].hidden ? 1 : 0, 1, 0);""",
     """const clearHidden = () => ids["hdr-health-clear"].classList.contains("slot-hidden") && !ids["hdr-health-clear"].hidden;
check("no gaps or underruns hides health clear button, its room kept (slot-hidden)", clearHidden() ? 1 : 0, 1, 0);"""),
    ("""check("gaps show the header health clear button", ids["hdr-health-clear"].hidden ? 0 : 1, 1, 0);""",
     """check("gaps show the header health clear button", clearHidden() ? 0 : 1, 1, 0);"""),
    ("""check("after counters clear, health clear button hides again", ids["hdr-health-clear"].hidden ? 1 : 0, 1, 0);""",
     """check("after counters clear, health clear button hides again", clearHidden() ? 1 : 0, 1, 0);"""),
]

CHECK_PY = [
    ("""OUTLINE = ["header", "  h1", "  nav.page-links", "  div.header-end", "    button#hdr-display-open", "    span#hdr-output",
           "    button.stop-engine", "  div.header-line", "    span#hdr-health", "    button#hdr-health-clear",
           "    button#hdr-rec-stop", "    span#status", "    span#hdr-clip-in", "    span#hdr-clip-out",
           "    span.stop-message"]""",
     """OUTLINE = ["header", "  h1", "  nav.page-links", "  div.header-end", "    span#hdr-health", "    button#hdr-health-clear",
           "    button#hdr-display-open", "    span#hdr-output", "    button.stop-engine", "  div.header-line",
           "    button#hdr-rec-stop", "    span#status", "    span#hdr-clip-in", "    span#hdr-clip-out",
           "    span.stop-message"]"""),
]


def main():
    edit("frontend/web/header.js", HEADER)
    edit("frontend/web/style.css", CSS)
    edit("frontend/web/style.css", CSS_ROW1)  # added after the first screenshots: row 1 wrapped at 1100 px
    edit("frontend/checks/header_check.js", CHECK_JS)
    edit("frontend/checks/pages_header_check.py", CHECK_PY)


if __name__ == "__main__":
    main()
