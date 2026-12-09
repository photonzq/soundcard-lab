"""The output indicator becomes an icon beside Stop output on every page (interfaces.md, Section 8.3): the Windows
speaker glyph (U+E767) in the success colour while a tone, a source or the FRA sends output; the mute glyph (U+E74F)
in the text colour while the output stream is open and silent; the mute glyph greyed without an output stream or a
connection to the gateway. What plays is the icon's tooltip. Files: the eight pages' headers, style.css, header.js,
the header check and interfaces.md. Run once on the state before the change; it stops at the first anchor that is
not found exactly once.

    python output_icon.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
WEB = ROOT / "frontend" / "web"


def patch(p, pairs):
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (p.name, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


OLD = '        <span id="hdr-output" class="small accent-text" role="status" hidden></span>\n'
BUTTON = '        <button type="button" class="stop-engine">Stop output</button>\n'
ICON = ('        <span id="hdr-output" class="output-icon output-none" role="status" title="No connection to the gateway" '
        'aria-label="No connection to the gateway">&#xE74F;</span>\n')
for page in ("index", "generator", "lockin", "fra", "meters", "files", "filters", "impedance"):
    patch(WEB / f"{page}.html", [(OLD, ""), (BUTTON, ICON + BUTTON)])

patch(WEB / "style.css", [
    ('''.clip-badge { font-weight: 600; }''', '''.clip-badge { font-weight: 600; }
/* The output indicator beside Stop output (interfaces.md, Section 8.3): a speaker glyph of the Windows icon font, in
   the success colour while anything sends output (status-ok), the text colour while the output is open and silent,
   and the disabled text colour without an output stream or a gateway. */
.output-icon {
    font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets";
    font-size: 16px;
    line-height: 20px;
    cursor: default;
}
.output-icon.output-none { color: var(--text-disabled); }'''),
])

patch(WEB / "header.js", [
    ('''        const now = Date.now();
        const parts = [];
        if (m.tone && m.tone.on) parts.push("tone");
        const sources = (m.sources || []).filter(s => s.on || s.playing).length;
        if (sources) parts.push(sources === 1 ? "1 source" : `${sources} sources`);
        if (m.fra_phase === "aligning" || m.fra_phase === "measuring") parts.push("FRA");
        const out = $("hdr-output");
        out.hidden = parts.length === 0;
        out.textContent = "Output: " + parts.join(", ");''', '''        const now = Date.now();
        const parts = [];  // what sends output: the tones by their numbers on the generator page, sources, the FRA
        if (m.tone && m.tone.on) parts.push("tone 1");
        (m.tones || []).forEach((t, k) => { if (t && t.on) parts.push(`tone ${k + 2}`); });
        const sources = (m.sources || []).filter(s => s.on || s.playing).length;
        if (sources) parts.push(sources === 1 ? "1 source" : `${sources} sources`);
        if (m.fra_phase === "aligning" || m.fra_phase === "measuring") parts.push("FRA");
        if (parts.length) outputIcon("sending", "Sending output: " + parts.join(", "));
        else if (m.output) outputIcon("silent", "Output open; nothing is sending");
        else outputIcon("none", "No output stream");'''),
    ('''    let lastState = null, lastRequestMessage = "";''', '''    // The output indicator beside Stop output: the speaker glyph (U+E767) in the success colour while anything sends
    // output; the mute glyph (U+E74F) while the output is open and silent, and greyed without an output stream or a
    // connection to the gateway. The tooltip says which.
    function outputIcon(kind, text) {
        const out = $("hdr-output");
        const glyph = kind === "sending" ? "\\uE767" : "\\uE74F";
        if (out.textContent !== glyph) out.textContent = glyph;
        out.className = "output-icon" + (kind === "sending" ? " status-ok" : kind === "none" ? " output-none" : "");
        out.title = text;
        out.setAttribute("aria-label", text);
        out.hidden = false;  // always shown
    }
    let lastState = null, lastRequestMessage = "";'''),
    ('''            for (const id of ["hdr-output", "hdr-clip-in", "hdr-clip-out"]) $(id).hidden = true;''',
     '''            for (const id of ["hdr-clip-in", "hdr-clip-out"]) $(id).hidden = true;
            outputIcon("none", "No connection to the gateway");'''),
])

patch(ROOT / "frontend" / "checks" / "header_check.js", [
    ('''check("nothing plays: no output indicator (1 = hidden)", ids["hdr-output"].hidden ? 1 : 0, 1, 0);''',
     '''const icon = ids["hdr-output"];
const SPEAKER = "\\uE767", MUTE = "\\uE74F";
check("nothing plays, output open: the mute glyph in the text colour (1 = yes)",
      icon.textContent === MUTE && icon.className === "output-icon" && !icon.hidden ? 1 : 0, 1, 0);
check(`  its tooltip ("${icon.title}") (1 = says nothing is sending)`, icon.title.includes("nothing is sending") ? 1 : 0, 1, 0);'''),
    ('''check(`tone and two sources: indicator says so ("${ids["hdr-output"].textContent}") (1 = yes)`,
      !ids["hdr-output"].hidden && ids["hdr-output"].textContent === "Output: tone, 2 sources" ? 1 : 0, 1, 0);
deliver(state({fra_phase: "measuring"}));
check("an FRA sweep: indicator says FRA (1 = yes)", ids["hdr-output"].textContent === "Output: FRA" ? 1 : 0, 1, 0);''',
     '''check("tone and two sources: the speaker glyph in the success colour (1 = yes)",
      icon.textContent === SPEAKER && icon.className === "output-icon status-ok" ? 1 : 0, 1, 0);
check(`  its tooltip ("${icon.title}") (1 = names them)`, icon.title === "Sending output: tone 1, 2 sources" ? 1 : 0, 1, 0);
check("  and the same for screen readers (1 = yes)", icon.attrs["aria-label"] === icon.title ? 1 : 0, 1, 0);
deliver(state({fra_phase: "measuring"}));
check(`an FRA sweep: tooltip ("${icon.title}") (1 = names the FRA)`, icon.title === "Sending output: FRA" ? 1 : 0, 1, 0);
deliver(state({tones: [{on: false}, {on: true}, {on: false}]}));
check(`tone 3 of the generator page: tooltip ("${icon.title}") (1 = names it)`,
      icon.title === "Sending output: tone 3" && icon.textContent === SPEAKER ? 1 : 0, 1, 0);
deliver(state({output: null}));
check("no output stream: the mute glyph greyed (1 = yes)",
      icon.textContent === MUTE && icon.className === "output-icon output-none" && icon.title === "No output stream" ? 1 : 0,
      1, 0);
deliver(state({}));'''),
])

patch(ROOT / "notes" / "framework" / "interfaces.md", [
    ('''3. **Indicators** before it, shown only when they apply: "Output: …" while a tone, a source or a
   frequency-response sweep plays (the state's `tone.on`, the sources' `on` or `playing`, and `fra_phase`
   `aligning` or `measuring`); "Input clipping"''',
     '''3. **Indicators** before it. Right beside it, always shown, an icon of whether anything sends output, which the
   user asked for: the speaker glyph of the Windows icon font (U+E767) in the success colour while a tone, a source
   or a frequency-response sweep plays (the state's `tone.on` and `tones[k].on`, the sources' `on` or `playing`, and
   `fra_phase` `aligning` or `measuring`); the mute glyph (U+E74F) in the text colour while the output stream is open
   and nothing plays; the mute glyph in the disabled text colour without an output stream or a connection to the
   gateway. Its tooltip, also its accessible name, says which: "Sending output: tone 1, 2 sources, FRA" (the tones by
   their numbers on the generator page), "Output open; nothing is sending", "No output stream" or "No connection to
   the gateway". Shown only when they apply: "Input clipping"'''),
])
print("done")
