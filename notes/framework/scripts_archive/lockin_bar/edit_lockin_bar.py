"""The Lock-in page's strip chart heading tightened (ui_audit.md, LCK-36): it ran past the panel's right edge below a
window of about 1500 px (23 px at 1440 px, 78 px at 1366 px, 278 px at 1100 px; lockin_bar_measure.py), and its
information icon was squeezed to 2 px.

  - frontend/web/lockin.css: the heading's gaps 4 px (from the plot headings' 6 px), Start saving as wide as its
    longer label (6.4em, from 8em: 75 px for "Start saving" or "Stop saving" at 12 px), and the heading may take a
    second line, where its scale controls and Clear go together at the right instead of past the panel's edge;
  - frontend/web/lockin.html: the time span field 4em wide (from 5em), and the two scale controls and Clear in one
    span.scales (the zoom buttons are still put before it, on the first line, by zoomButtons);
  - frontend/web/style.css: an information icon in any plot heading keeps its width (flex: none).

Each anchor must occur exactly once; the files' line endings are kept. Argument: the repository root.

    python edit_lockin_bar.py <repository root>"""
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


def main():
    edit("frontend/web/lockin.css", [
        ("#li-strip-rec { min-width: 8em; }",
         "/* The strip chart's heading (ui_audit.md, LCK-36): gaps of 4 px; Start saving as wide as its longer label, so that\n"
         "   Stop saving does not move what follows; on one line from a window of about 1430 px, and below that its scale\n"
         "   controls and Clear go together to a second line at the right instead of past the panel's edge. */\n"
         ".plot-head:has(#li-strip-rec) { flex-wrap: wrap; gap: 2px 4px; }\n"
         ".plot-head:has(#li-strip-rec) > .scales { gap: 4px; }\n"
         ".plot-head:has(#li-strip-rec) > .zoom-tools + .scales { margin-left: auto; }  /* at the right on its own line */\n"
         "#li-strip-rec { min-width: 6.4em; }"),
    ])
    edit("frontend/web/lockin.html", [
        ('<input id="li-span" type="number" min="1" step="any" value="30" style="width: 5em">',
         '<input id="li-span" type="number" min="1" step="any" value="30" style="width: 4em">'),
        ('Clear CSV</button>\n                    <span class="scale small"><label for="li-span"',
         'Clear CSV</button>\n                    <span class="scales"><span class="scale small"><label for="li-span"'),
        ('starts the engine\'s statistics again; the gateway\'s history for Save CSV is kept">Clear</button></div>',
         'starts the engine\'s statistics again; the gateway\'s history for Save CSV is kept">Clear</button></span></div>'),
    ])
    edit("frontend/web/style.css", [
        (".plot-head > button.info { margin-right: 3px; }",
         ".plot-head > button.info { margin-right: 3px; flex: none; }  /* never squeezed by a full heading (LCK-36) */"),
    ])


if __name__ == "__main__":
    main()
