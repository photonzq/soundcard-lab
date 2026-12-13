"""The Lock-in page's history behind Save CSV (framework_plan.md, Section 54), in lockin.html and lockin.js.

- The length in hours: 0.01 to 1000, 10 by default, sent as history_s in seconds; the summary says it in hours.
- Its line: the room at the output rate, the frames kept and the size on disk; the gateway's error about writing it
  (history_error) on the warning line, else the frame limit's note of a gateway without the disk history.
- "Clear CSV" beside Save CSV, after a question (the points' count follows Save CSV's hover text after one full stop); its hover text and Save CSV's say that the gateway's history and the
  strip chart's points are separate buffers, and that clearing one leaves the other.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends.

Usage: python page_lockin_history.py <frontend/web>
"""
import sys
from pathlib import Path

SEPARATE = ("The gateway's history behind Save CSV and the strip chart's points in this page are separate buffers: "
            "each keeps its own points, and clearing one leaves the other.")

HTML = [
    ('<a id="li-strip-csv" class="small" href="/api/trace/lockin_stream.csv" download title="The gateway\'s recent '
     'history of X and Y of the demodulators that are on, with the settings">Save CSV</a>',
     '<a id="li-strip-csv" class="small" href="/api/trace/lockin_stream.csv" download title="The gateway\'s history of '
     'X and Y of the demodulators that are on, with the settings, as long as History for Save CSV keeps it. '
     + SEPARATE + '">Save CSV</a><button type="button" id="li-strip-clear" class="small" title="Deletes the gateway\'s '
     'history behind Save CSV, on disk and in memory, after asking. ' + SEPARATE + ' The strip chart is not cleared.">'
     'Clear CSV</button>'),
    ('                    <label for="li-hist">Kept by the gateway (s)</label>\n'
     '                    <input id="li-hist" type="number" min="10" max="3600" step="any" value="600">\n',
     '                    <label for="li-hist">Kept by the gateway (h)</label>\n'
     '                    <input id="li-hist" type="number" min="0.01" max="1000" step="any" value="10">\n'),
]

JS = [
    ("const STRIP_CSV_TITLE = $(\"li-strip-csv\").title;\n",
     "const STRIP_CSV_TITLE = $(\"li-strip-csv\").title.replace(/\\.$/, \"\");  // the count follows its own full stop\n"),
    ("    if (document.activeElement !== $(\"li-hist\")) setValue($(\"li-hist\"), h);\n"
     "    setText($(\"li-hist-sum\"), `History for Save CSV: ${g(h, 4)} s`);\n",
     "    // the length in hours on the page, in seconds in the state (plan Section 54)\n"
     "    if (document.activeElement !== $(\"li-hist\")) setValue($(\"li-hist\"), +(h / 3600).toPrecision(6));\n"
     "    setText($(\"li-hist-sum\"), `History for Save CSV: ${+(h / 3600).toPrecision(4)} h`);\n"),
    ("    if (kept !== undefined && kept !== null) parts.push(`${fnum(kept, 8, 0, false)} kept so far`);\n",
     "    if (kept !== undefined && kept !== null) parts.push(`${fnum(kept, 10, 0, false)} kept so far`);\n"
     "    if (cfg.history_bytes) parts.push(`${fnum(cfg.history_bytes / 1e6, 6, 1, false)} MB on disk`);\n"),
    ("    const cap = cfg.history_capped ? \"Shortened by the gateway's frame limit.\" : \"\";\n",
     "    // the gateway's reason it cannot write the history to disk, else the frame limit of a gateway without it\n"
     "    const cap = cfg.history_error ? cfg.history_error.replace(/^./, ch => ch.toUpperCase()) + \".\" :\n"
     "        cfg.history_capped ? \"Shortened by the gateway's frame limit.\" : \"\";\n"),
    ("$(\"li-hist\").addEventListener(\"change\", () => {\n"
     "    const h = Math.min(3600, Math.max(10, num(\"li-hist\", 600)));\n"
     "    $(\"li-hist\").value = h;\n"
     "    send({type: \"lockin\", history_s: h});\n});\n",
     "$(\"li-hist\").addEventListener(\"change\", () => {  // hours on the page, 0.01 to 1000 (plan Section 54)\n"
     "    const hours = Math.min(1000, Math.max(0.01, num(\"li-hist\", 10)));\n"
     "    $(\"li-hist\").value = hours;\n"
     "    send({type: \"lockin\", history_s: hours * 3600});\n});\n"
     "$(\"li-strip-clear\").addEventListener(\"click\", () => {  // Clear CSV, after asking\n"
     "    const kept = cfg && cfg.history_kept ? `${cfg.history_kept} frames` : \"everything it holds\";\n"
     "    if (!confirm(`Delete the gateway's history behind Save CSV (${kept})? This cannot be undone.\\n\\n` +\n"
     "                 \"The strip chart on this page is a separate buffer and keeps its points.\")) return;\n"
     "    send({type: \"lockin\", history_clear: true});\n});\n"),
]


def edit(path, edits):
    raw = path.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    done = 0
    for old, new in edits:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit(f"{path.name}: {s.count(old)} places for {old[:70]!r}; stopped")
        s = s.replace(old, new)
        done += 1
    if done:
        path.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
    print(f"{path.name}: {done} edits")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    web = Path(sys.argv[1])
    edit(web / "lockin.html", HTML)
    edit(web / "lockin.js", JS)


if __name__ == "__main__":
    main()
