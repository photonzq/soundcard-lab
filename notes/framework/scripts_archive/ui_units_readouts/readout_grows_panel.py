"""After units_and_readouts.py, the user's choice "Grow the panel": a cursor readout's lines beyond one no longer take
their room from the plot area; the plot's panel grows by them instead (its min-height, its own height when the readout
first wrapped plus a 13 px line for each line more), so that the canvas, which fills the panel, grows as much as the
strip above the plot area and the plot area keeps its height. The other plots give up the room, and the plots' column
scrolls once they are at their least height (170 px). The pointer gone, the panel's min-height goes. In
frontend/web/app.js, frontend/checks/page_logic_check.js and notes/framework/interfaces.md (Section 9.2). Each anchor
must be found once; line ends are kept. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    path = root / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{rel}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("frontend/web/app.js", [
    ("// that does not fit one line wraps between its parts, each part kept whole, and the strip above the plot area grows\n"
     "// by a line for each line more (P.m.t), so that the plot area moves down to make room: the user gave the readouts\n"
     "// priority over a steady layout.",
     "// that does not fit one line wraps between its parts, each part kept whole, and the strip above the plot area grows\n"
     "// by a line for each line more (P.m.t); the plot's panel grows by as much (growPanel), so that the plot area keeps\n"
     "// its height and the other plots give up the room: the user gave the readouts priority over a steady layout and\n"
     "// chose that the panel grow."),
    ("    if (want > P.m.t) { P.m.t = want; requestDraw(which); }\n}\n",
     "    if (want > P.m.t) { P.m.t = want; growPanel(P, lines); requestDraw(which); }\n}\n"
     "\n"
     "// The panel of plot P taller by the readout's lines beyond one, from its height when the readout first wrapped:\n"
     "// the canvas fills the panel, so it grows as much as the strip and the plot area keeps its height; the plots' column\n"
     "// shares the rest, and scrolls once the other plots are at their least height. lines 1: the panel's own height.\n"
     "function growPanel(P, lines) {\n"
     "    const panel = P.canvas && typeof P.canvas.closest === \"function\" ? P.canvas.closest(\".panel\") : null;\n"
     "    if (!panel || !panel.style) return;\n"
     "    if (lines <= 1) {\n"
     "        panel.style.minHeight = \"\";\n"
     "        P.panelH0 = undefined;\n"
     "        return;\n"
     "    }\n"
     "    if (P.panelH0 === undefined) P.panelH0 = panel.getBoundingClientRect().height;\n"
     "    panel.style.minHeight = `${Math.round(P.panelH0 + (lines - 1) * READOUT_LINE)}px`;\n"
     "}\n"),
    ("    if (P.readoutTop0 !== undefined && P.m.t !== P.readoutTop0) { P.m.t = P.readoutTop0; requestDraw(which); }\n",
     "    if (P.readoutTop0 !== undefined && P.m.t !== P.readoutTop0) {\n"
     "        P.m.t = P.readoutTop0;\n"
     "        growPanel(P, 1);\n"
     "        requestDraw(which);\n"
     "    }\n"),
])

edit("frontend/checks/page_logic_check.js", [
    ("    const t0 = run(\"scopePlot.readoutTop0 ?? scopePlot.m.t\");\n",
     "    const t0 = run(\"scopePlot.readoutTop0 ?? scopePlot.m.t\");\n"
     "    // the scope's panel, 300 px tall, as the canvas's closest .panel (the user's choice: the panel grows)\n"
     "    const panelStub = {style: {}, getBoundingClientRect: () => ({height: 300})};\n"
     "    elements.scope.closest = sel => (sel === \".panel\" ? panelStub : null);\n"),
    ("    check(\"  its parts kept whole (1 = each in a span that does not break)\",\n",
     "    check(`  the panel taller by the two lines, the plot area keeping its height (min-height ${panelStub.style.minHeight}; 1 = 326px)`,\n"
     "          panelStub.style.minHeight === \"326px\" ? 1 : 0, 1, 0);\n"
     "    check(\"  its parts kept whole (1 = each in a span that does not break)\",\n"),
    ("    check(\"  the pointer gone: the strip back to its own height (top margin)\", run(\"scopePlot.m.t\"), t0, 0);\n",
     "    check(\"  the pointer gone: the strip back to its own height (top margin)\", run(\"scopePlot.m.t\"), t0, 0);\n"
     "    check(\"  and the panel's min-height gone (1 = yes)\", panelStub.style.minHeight === \"\" ? 1 : 0, 1, 0);\n"
     "    delete elements.scope.closest;\n"),
])

edit("notes/framework/interfaces.md", [
    ("   readout that does not fit one line wraps between its parts (\"Ch 1 -0.12 V\" stays whole), and the strip above the\n"
     "   plot area grows by a 13 px line for each line more, the plot area moving down, while the pointer stays on the\n"
     "   plot; it never shrinks then, so the plot does not jump as the text changes, and goes back when the pointer leaves\n"
     "   (`writeReadout`, `clearReadout`). The user gave the readouts this priority over a steady layout.",
     "   readout that does not fit one line wraps between its parts (\"Ch 1 -0.12 V\" stays whole), and the strip above the\n"
     "   plot area grows by a 13 px line for each line more while the pointer stays on the plot; the plot's panel grows by\n"
     "   as much (its `min-height`, from its height when the readout first wrapped), so that the plot area keeps its height\n"
     "   and the other plots give up the room, the plots' column scrolling once they are at their least height. Neither\n"
     "   shrinks while the pointer stays, so the plot does not jump as the text changes; both go back when it leaves\n"
     "   (`writeReadout`, `growPanel`, `clearReadout`). The user gave the readouts this priority over a steady layout and\n"
     "   chose that the panel grow."),
])
