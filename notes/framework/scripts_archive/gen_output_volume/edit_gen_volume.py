r"""The Generator page, at the user's word (plan Section 105.1): the output's system volume and mute as a third line
under the output device's name and format at the diagram's top left, where the system gives them, in the words of the
main page's Output panel (app.js, volumeText); and the folded Output line under the diagram (out-fold), which repeated
the device, the format and the mode, removed with its code.

- frontend/web/generator.html: the details out-fold gone.
- frontend/web/generator.js: three lines in the output device's strip; outVolumeText; showOutputStream and shortName
  gone, outModeName kept for the format line.
- frontend/checks/generator_page_check.js: the line count, the strip's three lines, and the Output block's checks replaced by the volume line's
  (level, slider, muted, slider at 0, not readable, no stream) and the folded line's absence.
- frontend/checks/generator_render_check.py: the stand-in output stream gains a volume, so that the render shows the
  line and counts it among the lines the ellipsis may cut.
- notes/framework/interfaces.md, Section 8.1: the strip's third line.

Idempotent: an edit whose result is already in its file is skipped; an anchor found other than once stops the script
before anything is written. Each file keeps its line endings.

Usage: python edit_gen_volume.py <repository root>"""
import sys
import textwrap
from pathlib import Path

ROOT = Path(sys.argv[1])

HTML_OLD = '''        <details id="out-fold">
            <summary class="summary-line">Output: <span id="out-summary" class="small">none</span></summary>
            <p id="out-line" class="small value"></p>
        </details>
'''

JS_LINES_OLD = '''    // the output device's name and format, left of the sum strip with room for it to widen by G.sumGrow
    const out = el("div", "out-device", d);
    place(out, 0, 0, Math.max(geo.sumRight - geo.sumMinW - G.sumGrow - 12, 0), G.sumTop + G.sumH);
    outLines = [el("div", "small block-text", out), el("div", "small block-text", out)];
'''
JS_LINES_NEW = '''    // the output device's name, its format and its volume, left of the sum strip with room for it to widen by
    // G.sumGrow: three lines of 16 px in the strip's G.sumTop + G.sumH = 54 px (plan Section 105.1)
    const out = el("div", "out-device", d);
    place(out, 0, 0, Math.max(geo.sumRight - geo.sumMinW - G.sumGrow - 12, 0), G.sumTop + G.sumH);
    outLines = [0, 1, 2].map(() => el("div", "small block-text", out));
'''

JS_SHOW_OLD = '''        // the device's name, then its state first and its format (ui_audit.md, GEN-8), each with its full text as title
        const st = String(o.state || "");
        lineText(outLines[0], o.device);
        lineText(outLines[1], `${st ? st[0].toUpperCase() + st.slice(1) + " · " : ""}${o.rate} Hz, ${o.channels} ` +
                              `channels, ${o.format}, ${outModeName(o)}, buffer ${o.buffer_frames} frames`);
'''
JS_SHOW_NEW = '''        // the device's name, then its state first and its format (ui_audit.md, GEN-8), then its volume and mute where
        // the system gives them (plan Section 105.1), each with its full text as title
        const st = String(o.state || "");
        lineText(outLines[0], o.device);
        lineText(outLines[1], `${st ? st[0].toUpperCase() + st.slice(1) + " · " : ""}${o.rate} Hz, ${o.channels} ` +
                              `channels, ${o.format}, ${outModeName(o)}, buffer ${o.buffer_frames} frames`);
        lineText(outLines[2], outVolumeText(o.volume));
'''
JS_NONE_OLD = '''        lineText(outLines[0], "The engine has no output stream");
        lineText(outLines[1], "");
'''
JS_NONE_NEW = '''        lineText(outLines[0], "The engine has no output stream");
        lineText(outLines[1], "");
        lineText(outLines[2], "");
'''

JS_STREAM_OLD = '''// ---- the output stream's line ---------------------------------------------------------------------------------------
// The Output panel shows the stream; its device, mode and rate are chosen in the header's Settings dialog (settings.js;
// framework_plan.md, Section 78).
const shortName = name => String(name).replace(/\\s*\\(.*\\)\\s*$/, "");
// the output's mode by the Mode list's name; "ASIO" on an ASIO driver (framework_plan.md, Section 110.19)
const outModeName = s => (!s ? "" : s.asio ? "ASIO" : s.share_mode === "exclusive" ? "Exclusive" : "Shared");

function showOutputStream(m) {
    const out = m.output;
    if (!out) {
        put($("out-line"), "textContent", "No output stream.");
        put($("out-summary"), "textContent", "none");
        put($("out-summary"), "title", "No output stream");
        return;
    }
    put($("out-line"), "textContent",
        `${out.rate} Hz, ${out.channels} channels, ${out.format}. Mode: ${outModeName(out)}.`);
    put($("out-summary"), "textContent", shortName(out.device) + " \\u2014 " + outModeName(out));
    put($("out-summary"), "title", out.device);
}
'''
JS_STREAM_NEW = '''// ---- the output stream's mode and volume -----------------------------------------------------------------------------
// The diagram's top left shows the output stream (showDiagram); its device, mode and rate are chosen in the header's
// Settings dialog (settings.js; framework_plan.md, Section 78).
// the output's mode by the Mode list's name; "ASIO" on an ASIO driver (framework_plan.md, Section 110.19)
const outModeName = s => (!s ? "" : s.asio ? "ASIO" : s.share_mode === "exclusive" ? "Exclusive" : "Shared");
// The output's volume as the system applies it, in the words of the main page's Output panel (app.js, volumeText;
// interfaces.md, Sections 22.1 and 27.4): the level in dB, the slider's position, "slider at 0" below -120 dB, and
// muted; empty where the system gives no volume, so that the line says nothing it does not know (plan Section 105.1).
function outVolumeText(v) {
    if (!v || !v.known) return "";
    const parts = [];
    const dbKnown = Number.isFinite(v.db);
    if (dbKnown && v.db < -120) parts.push("slider at 0");
    else {
        if (dbKnown) parts.push((v.db >= 0 ? "+" : "") + v.db.toFixed(2) + " dB");
        if (Number.isFinite(v.scalar)) parts.push(`slider at ${Math.round(v.scalar * 100)} %`);
    }
    if (v.mute) parts.push("muted");
    return parts.length ? "Volume: " + parts.join(", ") : "";
}
'''
JS_CALL_OLD = "    showOutputStream(m);\n    showAsioTexts(m);\n"
JS_CALL_NEW = "    showAsioTexts(m);\n"

CHK_COUNT_OLD = ('check("two summary lines per row and the output device\'s two (count)", texts.length, 2 * 13 + 2, 0);')
CHK_COUNT_NEW = ('check("two summary lines per row and the output device\'s three (count)", texts.length, 2 * 13 + 3, 0);')
CHK_COUNT_COMMENT_OLD = "// diagram, two per row, then the output device's two.\n"
CHK_COUNT_COMMENT_NEW = "// diagram, two per row, then the output device's three.\n"

CHK_STRIP_OLD = ('check("the output device\'s name and format in the strip at the top left (1 = yes)",')
CHK_STRIP_NEW = ('check("the output device\'s name, format and volume in the strip at the top left (1 = yes)",')
CHK_STRIP_N_OLD = "      outDev.children.length === 2 ? 1 : 0, 1, 0);\n"
CHK_STRIP_N_NEW = "      outDev.children.length === 3 ? 1 : 0, 1, 0);\n"

CHK_BLOCK_OLD = '''// The Output panel on the generator page: the stream's summary and line; its device, mode and rate are chosen in the
// header's Settings dialog (settings.js, checked in page_logic_check.js), so the page has no lists of its own
{
    console.log("the output stream's summary");
    const before = JSON.stringify(run("state"));  // given back at the end
    const st = JSON.parse(before);
    st.output.device = "Speakers (USB DAC)";
    st.output.share_mode = "shared";
    deliver(JSON.stringify(st));
    check("output summary shows short device name and mode (1 = yes)",
          elements["out-summary"].textContent === "Speakers \\u2014 Shared" ? 1 : 0, 1, 0);
    check(`the output's line gives rate, channels, format and mode ("${elements["out-line"].textContent}"; 1 = yes)`,
          /^\\d+ Hz, \\d+ channels, .+\\. Mode: Shared\\.$/.test(elements["out-line"].textContent) ? 1 : 0, 1, 0);
    check("the page holds no device, mode or rate list and no Open or Reopen of its own (1 = yes)",
          !/id="out-(device|mode|rate|reopen|refresh|reply)"/.test(html) ? 1 : 0, 1, 0);
    st.output = null;
    deliver(JSON.stringify(st));
    check("without an output stream the summary and the line say so (1 = yes)",
          elements["out-summary"].textContent === "none" && elements["out-line"].textContent === "No output stream." ?
          1 : 0, 1, 0);
    deliver(before);
}
'''
CHK_BLOCK_NEW = '''// The output stream on the generator page (plan Section 105.1): the diagram's top left gives the device, its format
// and, where the system gives them, its volume and mute; the folded Output line that repeated them is gone. The
// device, mode and rate are chosen in the header's Settings dialog (settings.js, checked in page_logic_check.js), so the
// page has no lists of its own
{
    console.log("the output stream's volume and mute in the diagram");
    const before = JSON.stringify(run("state"));  // given back at the end
    const st = JSON.parse(before);
    const line = k => run(`outLines[${k}].textContent`);
    const volumeIs = (v, want, what) => {
        st.output.volume = v;
        deliver(JSON.stringify(st));
        check(`${what}: "${line(2)}" (1 = "${want}", its title the same)`,
              line(2) === want && run("outLines[2].title") === want ? 1 : 0, 1, 0);
    };
    st.output.device = "Speakers (USB DAC)";
    st.output.share_mode = "exclusive";
    volumeIs({known: true, db: -12.5, scalar: 0.45, mute: false}, "Volume: -12.50 dB, slider at 45 %",
             "the volume's level and slider");
    check(`  the device's line and the format's above it ("${line(0)}", "${line(1)}") (1 = yes)`,
          line(0) === "Speakers (USB DAC)" && /, Exclusive, buffer \\d+ frames$/.test(line(1)) ? 1 : 0, 1, 0);
    volumeIs({known: true, db: -12.5, scalar: 0.45, mute: true}, "Volume: -12.50 dB, slider at 45 %, muted", "muted");
    volumeIs({known: true, db: 0, scalar: 1, mute: false}, "Volume: +0.00 dB, slider at 100 %", "full volume");
    volumeIs({known: true, db: -360, scalar: 0, mute: false}, "Volume: slider at 0", "below -120 dB");
    volumeIs({known: true, db: -6, mute: false}, "Volume: -6.00 dB", "a level without a slider");
    volumeIs({known: false, db: -12.5, scalar: 0.45, mute: true}, "", "a volume the system does not give");
    volumeIs(undefined, "", "a stream without volume fields");
    check("the folded Output line is gone (1 = no out-fold, out-summary or out-line)",
          !/id="out-(fold|summary|line)"/.test(html) ? 1 : 0, 1, 0);
    check("the page holds no device, mode or rate list and no Open or Reopen of its own (1 = yes)",
          !/id="out-(device|mode|rate|reopen|refresh|reply)"/.test(html) ? 1 : 0, 1, 0);
    st.output = null;
    deliver(JSON.stringify(st));
    check(`without an output stream: "${line(0)}" over two empty lines (1 = yes)`,
          line(0) === "The engine has no output stream" && line(1) === "" && line(2) === "" ? 1 : 0, 1, 0);
    deliver(before);
}
'''

RENDER_OLD = '''                "format": "float32", "buffer_frames": 480, "measured_rate_hz": 48000.02, "session": 1,
                "counters": counters}
'''
RENDER_NEW = '''                "format": "float32", "buffer_frames": 480, "measured_rate_hz": 48000.02, "session": 1,
                "counters": counters,
                # the system's volume, shown on the output's third line (framework_plan.md, Section 105.1)
                "volume": {"known": True, "db": -12.5, "scalar": 0.45, "mute": True, "hardware": False, "changes": 0}}
'''

IF_OLD = ('''  format ("Running · 48000 Hz, 2 channels, float32, shared, buffer 480 frames") stand at the diagram's top left. The
  wires of every block that plays, and of the buses it reaches from its row up to the output, are drawn in the accent
  colour.
''')
IF_NEW = "\n".join(textwrap.wrap(
    'format ("Running · 48000 Hz, 2 channels, float32, shared, buffer 480 frames") and, under those, the output\'s '
    'volume and mute as the system gives them ("Volume: -12.50 dB, slider at 45 %, muted", in the words of the main '
    'page\'s Output panel; an empty line where the system gives no volume) stand at the diagram\'s top left, three '
    'lines of fixed height (framework_plan.md, Section 105.1). The folded Output line that repeated the device, the '
    'format and the mode under the diagram is gone. The wires of every block that plays, and of the buses it reaches '
    'from its row up to the output, are drawn in the accent colour.',
    width=120, initial_indent="  ", subsequent_indent="  ", break_long_words=False, break_on_hyphens=False)) + "\n"

EDITS = {
    "frontend/web/generator.html": [(HTML_OLD, "")],
    "frontend/web/generator.js": [(JS_LINES_OLD, JS_LINES_NEW), (JS_SHOW_OLD, JS_SHOW_NEW), (JS_NONE_OLD, JS_NONE_NEW),
                                  (JS_STREAM_OLD, JS_STREAM_NEW), (JS_CALL_OLD, JS_CALL_NEW)],
    "frontend/checks/generator_page_check.js": [(CHK_COUNT_COMMENT_OLD, CHK_COUNT_COMMENT_NEW),
                                                (CHK_COUNT_OLD, CHK_COUNT_NEW), (CHK_STRIP_OLD, CHK_STRIP_NEW),
                                                (CHK_STRIP_N_OLD, CHK_STRIP_N_NEW), (CHK_BLOCK_OLD, CHK_BLOCK_NEW)],
    "frontend/checks/generator_render_check.py": [(RENDER_OLD, RENDER_NEW)],
    "notes/framework/interfaces.md": [(IF_OLD, IF_NEW)],
}
# removals, and replacements whose new text contains the old, are done when the new text is there and the old is not
# there apart from inside it
DONE_MARKS = {HTML_OLD: 'lineText(outLines[2], outVolumeText(o.volume));',
              JS_CALL_OLD: "function outVolumeText(v) {"}


def applied(text, old, new, rel):
    if old in DONE_MARKS:
        mark_file = ROOT / "frontend/web/generator.js"
        return old not in text and DONE_MARKS[old] in mark_file.read_text(encoding="utf-8")
    return bool(new) and new in text and text.count(old) == (1 if old in new else 0)


def main():
    out = []
    for rel, edits in EDITS.items():
        p = ROOT / rel
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        n = 0
        for old, new in edits:
            if applied(text, old, new, rel):
                continue
            if text.count(old) != 1:
                raise SystemExit(f"{rel}: anchor found {text.count(old)} times: {old[:70]!r}")
            text = text.replace(old, new)
            n += 1
        out.append((p, crlf, text, n, rel))
    for p, crlf, text, n, rel in out:
        if n:
            p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(f"{rel}: {n} edit(s)")


if __name__ == "__main__":
    main()
