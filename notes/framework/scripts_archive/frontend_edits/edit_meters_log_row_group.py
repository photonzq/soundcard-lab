"""Meters page, after edit_meters_log_row.py: the CSV log's status moves inside the group of Start saving, Save CSV,
Clear CSV and the length, so that the group wraps as a whole and the status stays right of the length at any width;
the status ignores its text for the group's size (contain: inline-size), so that its text never moves a control.
Argument: the repository root.

    python edit_meters_log_row_group.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("frontend/web/meters.html", [
    ("""/* The CSV log's controls (Start saving, Save CSV, Clear CSV and the length) in one group that wraps as a whole, the
   buttons 12 px apart as the row's others, so that the length stays right of Clear CSV; the log's status right of the
   group in room of its own, two lines of 16 px (what is kept; the gateway's reason when it cannot write), cut with an
   ellipsis and whole on hover, so that no message moves a control (plan Section 55.5). */
.mt-log-group { gap: 12px; }
""",
     """/* The CSV log's controls (Start saving, Save CSV, Clear CSV, the length) and its status in one group that wraps to a
   new line as a whole, so that the length and the status stay right of Clear CSV, the buttons 12 px apart as the
   row's others; the group fills the rest of its line. The status has room of its own, two lines of 16 px (what is
   kept; the gateway's reason when it cannot write), at least 24 characters wide and sized without its text (contain),
   cut with an ellipsis and whole on hover, so that no message moves a control; in a window too narrow for the group
   the status goes under the controls (plan Section 55.5). */
.mt-log-group { gap: 4px 12px; flex: 1 1 auto; flex-wrap: wrap; }
"""),
    ("""#mt-log-status { flex: 1 1 32ch; min-width: 24ch; display: flex; flex-direction: column; }""",
     """#mt-log-status { flex: 1 1 24ch; min-width: 24ch; contain: inline-size; display: flex; flex-direction: column; }"""),
    ("""title="How long the gateway keeps its log behind Save CSV, in hours, from 0.01 to 1000; 10 when the gateway starts"></span></span>
                    <span id="mt-log-status"><span id="mt-log-info" class="small value"></span>
                        <span id="mt-log-err" class="small status-warning"></span></span>
""",
     """title="How long the gateway keeps its log behind Save CSV, in hours, from 0.01 to 1000; 10 when the gateway starts"></span>
                        <span id="mt-log-status"><span id="mt-log-info" class="small value"></span>
                            <span id="mt-log-err" class="small status-warning"></span></span></span>
"""),
])
