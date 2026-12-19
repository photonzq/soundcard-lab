"""Two fixes on the main page that the user asked for: (1) the units the scope's and the spectrum's axes and scale
lists name per channel ("Ch 3 FS, Ch 4 FS") come only from the channels ticked beside Scope and Spectrum (chanRows
takes a filter; all channels when none is ticked); (2) the cursor readouts above the plots wrap when they do not fit
one line, each part ("Ch 1 -0.12 V") kept whole, and the strip above the plot area grows by a line for each line more
while the pointer stays on the plot, and shrinks back when it leaves: the user gave the readouts priority over a
steady layout. In frontend/web/app.js and index.css, frontend/checks/page_logic_check.js and
notes/framework/interfaces.md (Sections 9.1 and 9.2). Each anchor must be found once; line ends are kept. Argument:
the repository root.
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


APP = "frontend/web/app.js"
raw = (root / APP).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
# the three readouts' last line, in the order scope, spectrum, spectrogram
join = '    out.innerHTML = parts.join(", ");\n'
if s.count(join) != 3:
    sys.exit(f"{APP}: expected the three readouts' joins, found {s.count(join)}")
for name, plot in (("scope", "scopePlot"), ("spectrum", "specPlot"), ("spectrogram", "sgramPlot")):
    s = s.replace(join, f'    writeReadout(P, out, parts, "{name}");\n', 1)
pairs = [
    ("const chanRows = (n, unitOf) => Array.from({length: Math.max(1, n)}, (_, c) => [`Ch ${c + 1}`, unitOf(c)]);",
     "// Only the channels a plot shows (shows(c), the tickboxes beside Scope and Spectrum) name their units: a channel\n"
     "// unticked is not drawn, so its unit (\"Ch 3 FS\") would say nothing; with none ticked, every channel's.\n"
     "const chanRows = (n, unitOf, shows = () => true) => {\n"
     "    const all = Array.from({length: Math.max(1, n)}, (_, c) => c), on = all.filter(c => shows(c));\n"
     "    return (on.length ? on : all).map(c => [`Ch ${c + 1}`, unitOf(c)]);\n"
     "};"),
    ("const scopeUnitRows = () => chanRows(scopeChannels(), linUnit);",
     "const scopeUnitRows = () => chanRows(scopeChannels(), linUnit, scopeShows);"),
    ("    const rows = chanRows(n, c => perHz(lvlUnit(c)));",
     "    const rows = chanRows(n, c => perHz(lvlUnit(c)), specShows);"),
    ('    if (!hover || hover.plot !== "scope" || !scopeMap) { out.innerHTML = ""; return; }',
     '    if (!hover || hover.plot !== "scope" || !scopeMap) { clearReadout(scopePlot, out, "scope"); return; }'),
    ('    if (!hover || hover.plot !== "spectrum" || !specMap) { out.innerHTML = ""; return; }',
     '    if (!hover || hover.plot !== "spectrum" || !specMap) { clearReadout(specPlot, out, "spectrum"); return; }'),
    ('    if (!hover || hover.plot !== "spectrogram" || !sgMap) { out.innerHTML = ""; return; }',
     '    if (!hover || hover.plot !== "spectrogram" || !sgMap) { clearReadout(sgramPlot, out, "spectrogram"); return; }'),
    ("function placeReadout(P, out) {\n"
     "    const c = P.canvas, left = (P.yUnitRight ?? P.m.l) + READOUT_GAP, s = out.style;\n"
     "    s.left = ((c.offsetLeft || 0) + left) + \"px\";\n"
     "    s.top = (c.offsetTop || 0) + \"px\";\n"
     "    s.width = Math.max(0, P.m.l + P.pw - left) + \"px\";\n"
     "    s.height = s.lineHeight = Math.max(0, P.m.t - 5) + \"px\";\n"
     "}\n",
     "// The readout's lines are READOUT_LINE px; the first sits where the one line always stood, its foot 5 px above the\n"
     "// plot area as first laid out (P.readoutTop0, the plot's own top margin), and more lines go below it. A readout\n"
     "// that does not fit one line wraps between its parts, each part kept whole, and the strip above the plot area grows\n"
     "// by a line for each line more (P.m.t), so that the plot area moves down to make room: the user gave the readouts\n"
     "// priority over a steady layout. The strip grows while the pointer stays on the plot and never shrinks then, so\n"
     "// that the plot does not jump as the text's length changes; it goes back when the pointer leaves (clearReadout).\n"
     "const READOUT_LINE = 13;  // px, a line of the readout's 11 px figures\n"
     "function placeReadout(P, out) {\n"
     "    if (P.readoutTop0 === undefined) P.readoutTop0 = P.m.t;\n"
     "    const c = P.canvas, left = (P.yUnitRight ?? P.m.l) + READOUT_GAP, s = out.style;\n"
     "    s.left = ((c.offsetLeft || 0) + left) + \"px\";\n"
     "    s.top = (c.offsetTop || 0) + \"px\";\n"
     "    s.width = Math.max(0, P.m.l + P.pw - left) + \"px\";\n"
     "    s.paddingTop = Math.max(0, P.readoutTop0 - 5 - READOUT_LINE) + \"px\";\n"
     "    s.lineHeight = READOUT_LINE + \"px\";\n"
     "    s.height = \"auto\";\n"
     "}\n"
     "\n"
     "// Write a readout's parts, each one whole (a span that does not break), and grow the strip above the plot area by\n"
     "// the lines the text takes beyond one; `which` names the plot to draw again.\n"
     "function writeReadout(P, out, parts, which) {\n"
     "    out.innerHTML = parts.map(p => `<span class=\"ro-part\">${p}</span>`).join(\", \");\n"
     "    if (P.readoutTop0 === undefined) P.readoutTop0 = P.m.t;\n"
     "    const pad = Math.max(0, P.readoutTop0 - 5 - READOUT_LINE);\n"
     "    const h = typeof out.scrollHeight === \"number\" ? out.scrollHeight - pad : 0;\n"
     "    const lines = Math.max(1, Math.round(h / READOUT_LINE));\n"
     "    const want = P.readoutTop0 + (lines - 1) * READOUT_LINE;\n"
     "    if (want > P.m.t) { P.m.t = want; requestDraw(which); }\n"
     "}\n"
     "\n"
     "// The pointer left the plot: the readout empties and the strip goes back to its own height.\n"
     "function clearReadout(P, out, which) {\n"
     "    out.innerHTML = \"\";\n"
     "    if (P.readoutTop0 !== undefined && P.m.t !== P.readoutTop0) { P.m.t = P.readoutTop0; requestDraw(which); }\n"
     "}\n"),
]
for old, new in pairs:
    n = s.count(old)
    if n != 1:
        sys.exit(f"{APP}: anchor found {n} times: {old[:70]!r}")
    s = s.replace(old, new)
(root / APP).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"{APP}: {len(pairs) + 3} edits")

edit("frontend/web/index.css", [
    ("/* The cursor readouts in the strip above each plot area, right of its y unit (interfaces.md, Section 9.2), placed over\n"
     "   the canvas by app.js (placeReadout): one line in 11 px figures, cut with an ellipsis at the plot area's right edge;\n"
     "   nothing else is drawn in that strip, and the readout stays out of the pointer's way. A minimized panel shows its\n"
     "   heading alone. */\n"
     ".plot > .cursor-readout { position: absolute; font-size: 11px; white-space: nowrap; overflow: hidden;\n"
     "    text-overflow: ellipsis; pointer-events: none; }\n",
     "/* The cursor readouts in the strip above each plot area, right of its y unit (interfaces.md, Section 9.2), placed over\n"
     "   the canvas by app.js (placeReadout, writeReadout): 11 px figures that wrap between their parts, each part kept\n"
     "   whole, the strip growing by a line for each line more (the user's choice: the readouts may change the layout);\n"
     "   nothing else is drawn in that strip, and the readout stays out of the pointer's way. A minimized panel shows its\n"
     "   heading alone. */\n"
     ".plot > .cursor-readout { position: absolute; font-size: 11px; white-space: normal; overflow: hidden;\n"
     "    pointer-events: none; }\n"
     ".plot > .cursor-readout .ro-part { white-space: nowrap; }\n"),
])

edit("frontend/checks/page_logic_check.js", [
    ("    const want = {left: `${g.u + 12}px`, top: \"0px\", width: `${Math.max(0, g.l + g.pw - (g.u + 12))}px`,\n"
     "                  height: `${g.t - 5}px`};\n"
     "    check(`${id} in the strip above the plot area, right of the y unit (left ${s.left}, top ${s.top}, width ${s.width}, ` +\n"
     "          `height ${s.height}; the unit ends at ${g.u}; 1 = as computed)`,\n"
     "          g.u > g.l && Object.keys(want).every(k => s[k] === want[k]) && s.lineHeight === want.height ? 1 : 0, 1, 0);\n",
     "    // the first line where the one line stood (13 px, its foot 5 px above the plot area), the height its lines take\n"
     "    const want = {left: `${g.u + 12}px`, top: \"0px\", width: `${Math.max(0, g.l + g.pw - (g.u + 12))}px`,\n"
     "                  height: \"auto\", lineHeight: \"13px\", paddingTop: `${Math.max(0, g.t - 5 - 13)}px`};\n"
     "    check(`${id} in the strip above the plot area, right of the y unit (left ${s.left}, top ${s.top}, width ${s.width}, ` +\n"
     "          `line ${s.lineHeight}, padding ${s.paddingTop}; the unit ends at ${g.u}; 1 = as computed)`,\n"
     "          g.u > g.l && Object.keys(want).every(k => s[k] === want[k]) ? 1 : 0, 1, 0);\n"),
    ("// ---- the measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------\n",
     "// A readout that needs three lines (scrollHeight as a browser would give it) grows the strip above the scope's plot\n"
     "// area by two lines, 26 px, while the pointer stays on it; on leaving, the strip goes back (the user's choice: the\n"
     "// readouts may change the layout)\n"
     "{\n"
     "    const t0 = run(\"scopePlot.readoutTop0 ?? scopePlot.m.t\");\n"
     "    elements[\"scope-cursor\"].scrollHeight = Math.max(0, t0 - 5 - 13) + 3 * 13;\n"
     "    elements.scope.dispatch(\"pointermove\", {clientX: 400, clientY: 100});\n"
     "    check(`a readout of three lines: the strip above the scope's plot area grows by two lines (top margin ${run(\"scopePlot.m.t\")}, was ${t0})`,\n"
     "          run(\"scopePlot.m.t\") - t0, 26, 0);\n"
     "    check(\"  its parts kept whole (1 = each in a span that does not break)\",\n"
     "          /^<span class=\"ro-part\">/.test(elements[\"scope-cursor\"].innerHTML) ? 1 : 0, 1, 0);\n"
     "    elements.scope.dispatch(\"pointerleave\", {});\n"
     "    check(\"  the pointer gone: the strip back to its own height (top margin)\", run(\"scopePlot.m.t\"), t0, 0);\n"
     "    elements[\"scope-cursor\"].scrollHeight = 0;\n"
     "}\n"
     "\n"
     "// ---- the measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------\n"),
])

edit("notes/framework/interfaces.md", [
    ("   right edge, the strip's height less the 5 px above the plot area, their text level with the unit's, one line cut\n"
     "   with an ellipsis, letting the pointer through; a minimized panel hides them.",
     "   right edge, the first line level with the unit's, letting the pointer through; a minimized panel hides them. A\n"
     "   readout that does not fit one line wraps between its parts (\"Ch 1 -0.12 V\" stays whole), and the strip above the\n"
     "   plot area grows by a 13 px line for each line more, the plot area moving down, while the pointer stays on the\n"
     "   plot; it never shrinks then, so the plot does not jump as the text changes, and goes back when the pointer leaves\n"
     "   (`writeReadout`, `clearReadout`). The user gave the readouts this priority over a steady layout."),
    ("one line, a cursor readout in a heading that does not fit being cut with an ellipsis rather than pushing a second line\n"
     "(the main page's readouts sit above their plot areas, Section 9.2), and the main",
     "one line, a cursor readout in a heading that does not fit being cut with an ellipsis rather than pushing a second line\n"
     "(the main page's readouts sit above their plot areas and wrap there, growing the strip, Section 9.2), and the main"),
    ("   draws and no others: the scope's those ticked beside Scope, the spectrum's those ticked beside Spectrum and the cross\n"
     "   row while it is drawn.",
     "   draws and no others: the scope's those ticked beside Scope, the spectrum's those ticked beside Spectrum and the cross\n"
     "   row while it is drawn. The units an axis and a scale list name per channel (\"Ch 1 V, Ch 2 FS\") likewise come from\n"
     "   the ticked channels alone, every channel's while none is ticked (`chanRows`)."),
])
