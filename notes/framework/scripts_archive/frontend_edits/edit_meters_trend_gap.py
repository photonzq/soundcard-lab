"""Meters page, after edit_meters_log_row_group.py: the trend's tools row no taller than its buttons, so that when it
fits on one line the trace list follows it at the panel's usual gap of 8 px. The CSV log's status keeps its two lines
of 16 px but overhangs the buttons by 3 px above and below (a margin of -3 px); the trend's replies (mt-tr-info) move
from a line of their own under the row to the trend plot's heading, left of its zoom buttons. Edits meters.html,
checks/meters_page_check.js, framework_plan.md (Section 55.5) and interfaces.md. Argument: the repository root.

    python edit_meters_trend_gap.py <repository root>"""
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
    ("""#mt-tr-info { flex: 1 0 100%; min-height: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
""",
     """/* The trend's replies (mt-tr-info, such as "Nothing to save yet.") sit in its plot's heading, left of the zoom
   buttons, cut with an ellipsis, so that they take no line of their own under the tools (plan Section 55.5). */
"""),
    ("""   row's others; the group fills the rest of its line. The status has room of its own, two lines of 16 px (what is
   kept; the gateway's reason when it cannot write), at least 24 characters wide and sized without its text (contain),
   cut with an ellipsis and whole on hover, so that no message moves a control; in a window too narrow for the group
   the status goes under the controls (plan Section 55.5). */""",
     """   row's others; the group fills the rest of its line. The status has room of its own, two lines of 16 px (what is
   kept; the gateway's reason when it cannot write), at least 24 characters wide and sized without its text (contain),
   cut with an ellipsis and whole on hover, so that no message moves a control; in a window too narrow for the group
   the status goes under the controls. Its 32 px overhang the 26 px buttons by 3 px above and below (margin -3 px), so
   that the row is no taller than its buttons and the trace list follows it at the usual gap (plan Section 55.5). */"""),
    ("""#mt-log-status { flex: 1 1 24ch; min-width: 24ch; contain: inline-size; display: flex; flex-direction: column; }
#mt-log-info, #mt-log-err { min-height: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }""",
     """#mt-log-status { flex: 1 1 24ch; min-width: 24ch; contain: inline-size; display: flex; flex-direction: column;
    margin: -3px 0; }
#mt-log-info, #mt-log-err { height: 16px; line-height: 16px; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }"""),
    ("""                            <span id="mt-log-err" class="small status-warning"></span></span></span>
                    <span id="mt-tr-info" class="small value" role="status"></span>
                </div>""",
     """                            <span id="mt-log-err" class="small status-warning"></span></span></span>
                </div>"""),
    ("""                <div class="plot-head"></div>
                <canvas id="mt-tr-plot"></canvas>""",
     """                <div class="plot-head"><span id="mt-tr-info" class="small value shrink" role="status"></span></div>
                <canvas id="mt-tr-plot"></canvas>"""),
])

edit("frontend/checks/meters_page_check.js", [
    ("""check("the log's length and its two status lines follow Clear CSV in the trend's tools, no folding box (1 = yes)",
      toolAt("mt-log-clear") > 0 && toolAt("mt-log-clear") < toolAt("mt-log-h") &&
      toolAt("mt-log-h") < toolAt("mt-log-info") && toolAt("mt-log-info") < toolAt("mt-log-err") &&
      toolAt("mt-log-err") < toolAt("mt-tr-info") && !toolsHtml.includes("<details") &&
      !pageHtml.includes("mt-log-box") && !pageHtml.includes("mt-log-sum") ? 1 : 0, 1, 0);""",
     """check("the log's length and its two status lines follow Clear CSV in the trend's tools, no folding box (1 = yes)",
      toolAt("mt-log-clear") > 0 && toolAt("mt-log-clear") < toolAt("mt-log-h") &&
      toolAt("mt-log-h") < toolAt("mt-log-info") && toolAt("mt-log-info") < toolAt("mt-log-err") &&
      !toolsHtml.includes("<details") && !pageHtml.includes("mt-log-box") && !pageHtml.includes("mt-log-sum") ? 1 : 0,
      1, 0);
check("  the trend's replies in its plot's heading, not on a line of their own under the tools (1 = yes)",
      toolAt("mt-tr-info") === -1 &&
      /<div class="plot-head"><span id="mt-tr-info"[^>]*><\\/span><\\/div>\\s*<canvas id="mt-tr-plot">/.test(pageHtml) ? 1 : 0,
      1, 0);"""),
])

edit("notes/framework/framework_plan.md", [
    ("""own, cut with an ellipsis and whole on hover, so that no message moves a control.""",
     """own, cut with an ellipsis and whole on hover, so that no message moves a control. The row is no taller than its
buttons, so that when it fits on one line the trace list follows it at the panel's usual gap of 8 px: the status's
two lines overhang the buttons by 3 px above and below, and the trend's replies (such as "Nothing to save yet.") moved
from a line of their own under the row to the trend plot's heading, left of its zoom buttons."""),
])

# the plan's paragraph re-wrapped at 120 characters after the insertion
plan = ROOT / "notes" / "framework" / "framework_plan.md"
raw = plan.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
start = s.index("In the trend's tools, right of Clear CSV, the entry")
end = s.index("\n\n", start)
import textwrap  # noqa: E402
para = " ".join(s[start:end].split("\n"))
s = s[:start] + "\n".join(textwrap.wrap(para, 120, break_long_words=False, break_on_hyphens=False)) + s[end:]
plan.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("notes/framework/framework_plan.md: Section 55.5 paragraph re-wrapped")

edit("notes/framework/interfaces.md", [
    ("""one already plotted, and says why. Each trace keeps""",
     """one already plotted, and says why in the plot's heading, left of its zoom buttons. Each trace keeps"""),
])
