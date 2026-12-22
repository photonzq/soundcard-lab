"""The zoom window's Status panel, layout A of framework_plan.md Section 140.1 as the user chose it, and the cursor
readout in slots of fixed width (Section 140.2): in frontend/web/zoomspectrum.html the record in progress's bar and its
text leave the Zoom spectrum plot's heading for a panel headed Status at the top of the side column, which also takes
the Reading panel's lines (the state, the centre, the span, the resolution) and the records averaged, each line a
reserved room; the Reading panel goes, its information note moves to Status; the readout becomes six slots. In
zoomspectrum.js the readout fills its slots and the Status panel's line of records averaged is written. In
frontend/checks/zoomspectrum_page_check.js the readout is read from its slots, and the new structure is checked. Each
edit is anchored on text that must be there once; the files keep their line endings.

Usage: python edit_zoom_status.py <repository root>"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if callable(old):
            s = old(s)
            continue
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


# ---- zoomspectrum.html ------------------------------------------------------------------------------------------------
CSS_OLD = """.zs-progress { display: inline-flex; align-items: center; gap: 6px; margin-left: 10px; }
.zs-progress progress { width: 120px; }
"""
CSS_NEW = """/* The Status panel at the top of the side column (plan Section 140, layout A): the record in progress's bar across the
   panel and its text under it, then the zoom's state and facts, each line a reserved room (.msg-line, .msg-line-2), so
   that the panels below hold still as the lines change. */
#zs-progress { display: block; width: 100%; margin: 4px 0 2px; }
"""
CSS_READOUT_AFTER = "#zs-r-res .fw { width: 9ch; }\n"
CSS_READOUT = """/* The cursor readout in slots of fixed width (plan Section 140.2), each as wide as its longest text: the frequency with
   its unit ("86400.0000001 Hz", 16), the level's name ("last record", 11), its value ("-123.4", 6), its unit
   ("dB SPL/√Hz", 10), the record in progress's name ("in progress", 11) and value (6); a slot kept when empty. */
.zs-ro > .fw + .fw { margin-left: 1ch; }
#zs-ro-f { width: 16ch; }
#zs-ro-avg-name, #zs-ro-prog-name { width: 11ch; }
#zs-ro-avg, #zs-ro-prog { width: 6ch; }
#zs-ro-unit { width: 10ch; }
"""
HEAD_OLD = ('<span id="zs-readout" class="small value"></span><span class="grow"></span><span class="zs-progress">'
            '<progress id="zs-progress" max="1" value="0" aria-label="Record in progress"></progress>'
            '<span id="zs-progress-text" class="small value fw"></span></span><span class="scales">')
HEAD_NEW = ('<span id="zs-readout" class="small value zs-ro"><span id="zs-ro-f" class="fw"></span>'
            '<span id="zs-ro-avg-name" class="fw fw-left"></span><span id="zs-ro-avg" class="fw"></span>'
            '<span id="zs-ro-unit" class="fw fw-left"></span><span id="zs-ro-prog-name" class="fw fw-left"></span>'
            '<span id="zs-ro-prog" class="fw"></span></span><span class="grow"></span><span class="scales">')
STATUS_ABOUT = (
    "The zoom as the engine runs it. The bar: the record in progress, its points filled, n of N, and their time of the "
    "record's length N / f_out. Its state: settling (twice the chain's delay tau after each new start), running, the "
    "demodulator off, its reference missing (a PLL not tracking, the offset Delta not measured for a generator tone), "
    "or the band outside the input's; a record that held a clipped input sample is marked, and records the engine "
    "lost (its worker thread fell behind) are counted. The records averaged, as the Average panel says. The centre, "
    "the span and the lines' spacing, with the output rate f_out and its decimation m. The resolution of the record "
    "in progress and of a whole record, the window's noise bandwidth B over n points, B f_out / n, which falls to "
    "B f_out / N as the record fills; and a record's length N / f_out.")
STATUS = (
    '        <div class="panel" id="zs-status-panel">\n'
    '            <h2>Status<button type="button" class="info" id="zs-status-about-i" data-info="zs-status-about" '
    'aria-label="Information">&#xE946;</button><span id="zs-status-about" class="info-pop" popover="manual">'
    + STATUS_ABOUT + '</span></h2>\n'
    '            <progress id="zs-progress" max="1" value="0" aria-label="Record in progress"></progress>\n'
    '            <p class="small msg-line"><span id="zs-progress-text" class="small value fw"></span></p>\n'
    '            <p id="zs-r-state" class="small msg-line-2"></p>\n'
    '            <p id="zs-r-avg" class="small value msg-line"></p>\n'
    '            <p id="zs-r-centre" class="small value msg-line-2"></p>\n'
    '            <p id="zs-r-span" class="small value msg-line-2"></p>\n'
    '            <p id="zs-r-res" class="small value msg-line-2">Resolution <span id="zs-r-res-now" class="fw"></span> '
    'now, <span id="zs-r-res-whole" class="fw"></span> whole; record <span id="zs-r-res-rec"></span></p>\n'
    '        </div>\n')


def drop_reading(s):
    m = re.search(r'\n        <div class="panel">\n            <h2>Reading<.*?\n        </div>\n(?=    </aside>)', s,
                  re.S)
    if not m or s.count('<h2>Reading<') != 1:
        raise SystemExit("zoomspectrum.html: the Reading panel not found once")
    return s[:m.start()] + "\n" + s[m.end():]


edit("frontend/web/zoomspectrum.html", [
    (CSS_OLD, CSS_NEW),
    (CSS_READOUT_AFTER, CSS_READOUT_AFTER + CSS_READOUT),
    ("   above the other beside the side panels; a minimized panel is its heading alone, as on the main page. */",
     "   above the other beside the side panels, the Status panel at the top of them (plan Section 140); a minimized\n"
     "   panel is its heading alone, as on the main page. */"),
    (HEAD_OLD, HEAD_NEW),
    ("the bar shows its fill, with its points and its time in slots that hold still.",
     "the bar in the Status panel shows its fill, with its points and its time in slots that hold still."),
    ("    <aside>\n", "    <aside>\n" + STATUS),
    (drop_reading, None),
])

# ---- zoomspectrum.js --------------------------------------------------------------------------------------------------
READOUT_OLD = """function showReadout(ax, avg, prog, unit) {
    if (hoverX === null || !frame) { say("zs-readout", ""); return; }
    const P = plot, s = frame, u = (hoverX - P.m.l) / P.pw;
    if (u < 0 || u > 1) { say("zs-readout", ""); return; }
    const f = ax.at(u), i = Math.max(0, Math.min(s.L - 1, Math.round((f - ax.base - s.x0) / s.dx)));
    const fl = ax.base + s.x0 + i * s.dx;
    const parts = [`${fmt(fl / ax.scale, s.dx / ax.scale / 10)} ${ax.unit.split(" ")[0]}`];
    if (Number.isFinite(avg[i])) parts.push(`${avgOff() ? "last record" : "average"} ${avg[i].toFixed(1)} ${unit}`);
    if (Number.isFinite(prog[i])) parts.push(`in progress ${prog[i].toFixed(1)}`);
    say("zs-readout", parts.join("  "));
}"""
READOUT_NEW = """// The cursor readout in its six slots of fixed width (plan Section 140.2): the frequency with its unit, the level's
// name, value and unit, the record in progress's name and value; a slot without a value is left empty, and the whole
// line is the readout's title.
const READOUT_SLOTS = ["zs-ro-f", "zs-ro-avg-name", "zs-ro-avg", "zs-ro-unit", "zs-ro-prog-name", "zs-ro-prog"];
function sayReadout(texts) {
    READOUT_SLOTS.forEach((id, k) => { const t = texts[k] || ""; if ($(id).textContent !== t) $(id).textContent = t; });
    const line = texts.filter(Boolean).join(" ");
    if ($("zs-readout").title !== line) $("zs-readout").title = line;
}

function showReadout(ax, avg, prog, unit) {
    if (hoverX === null || !frame) { sayReadout([]); return; }
    const P = plot, s = frame, u = (hoverX - P.m.l) / P.pw;
    if (u < 0 || u > 1) { sayReadout([]); return; }
    const f = ax.at(u), i = Math.max(0, Math.min(s.L - 1, Math.round((f - ax.base - s.x0) / s.dx)));
    const fl = ax.base + s.x0 + i * s.dx;
    const a = Number.isFinite(avg[i]), p = Number.isFinite(prog[i]);
    sayReadout([`${fmt(fl / ax.scale, s.dx / ax.scale / 10)} ${ax.unit.split(" ")[0]}`,
                a ? (avgOff() ? "last record" : "average") : "", a ? avg[i].toFixed(1) : "", a || p ? unit : "",
                p ? "in progress" : "", p ? prog[i].toFixed(1) : ""]);
}"""

edit("frontend/web/zoomspectrum.js", [
    ("// a progress bar of its fill with its text in a fixed slot (plan Section 99.15); a spectrogram of the rows, one per "
     "completed record, and a 3D view of them\n",
     "// a progress bar of its fill with its text in a fixed slot (plan Section 99.15), in the Status panel at the top of "
     "the side\n// column with the zoom's state and facts (plan Section 140); a spectrogram of the rows, one per "
     "completed record, and a 3D view of them\n"),
    (READOUT_OLD, READOUT_NEW),
    ('        say("zs-avg-info", "");\n        return;\n',
     '        say("zs-avg-info", "");\n        say("zs-r-avg", "");\n        return;\n'),
    ('    say("zs-avg-info", avg + ".");\n',
     '    say("zs-avg-info", avg + ".");\n    say("zs-r-avg", avg + ".");  // the Status panel\'s line (plan Section 140)\n'),
])

# ---- zoomspectrum_page_check.js ---------------------------------------------------------------------------------------
edit("frontend/checks/zoomspectrum_page_check.js", [
    ('const hoverAt = x => { run(`hoverX = ${x}`); run("requestDraw.now(\'zs\')"); return elements["zs-readout"].textContent; };',
     '// the readout\'s slots (plan Section 140.2), joined with a space as its title joins them\n'
     'const RO_SLOTS = ["zs-ro-f", "zs-ro-avg-name", "zs-ro-avg", "zs-ro-unit", "zs-ro-prog-name", "zs-ro-prog"];\n'
     'const hoverAt = x => {\n'
     '    run(`hoverX = ${x}`); run("requestDraw.now(\'zs\')");\n'
     '    return RO_SLOTS.map(id => elements[id].textContent).filter(Boolean).join(" ");\n'
     '};'),
    ('check("the average\'s count (1 = yes)", yes(/4 records averaged/.test(elements["zs-avg-info"].textContent)), 1, 0);\n',
     'check("the average\'s count (1 = yes)", yes(/4 records averaged/.test(elements["zs-avg-info"].textContent)), 1, 0);\n'
     'checkText("  the Status panel says the same", elements["zs-r-avg"].textContent, elements["zs-avg-info"].textContent);\n'
     '// the Status panel (plan Section 140, layout A): at the side column\'s top, the bar and the zoom\'s lines in it, no\n'
     '// Reading panel, the plot\'s heading without the bar\n'
     '{\n'
     '    const aside = html.slice(html.indexOf("<aside>"));\n'
     '    const status = aside.slice(0, aside.indexOf("</div>"));\n'
     '    check("Status is the side column\'s first panel, with the bar, its text and the zoom\'s lines (1 = yes)",\n'
     '          yes(/^<aside>\\s*<div class="panel" id="zs-status-panel">\\s*<h2>Status</.test(aside) &&\n'
     '              ["zs-progress", "zs-progress-text", "zs-r-state", "zs-r-avg", "zs-r-centre", "zs-r-span", "zs-r-res"]\n'
     '                  .every(id => status.includes(`id="${id}"`))), 1, 0);\n'
     '    check("  no Reading panel (1 = yes)", yes(!/<h2>Reading</.test(html)), 1, 0);\n'
     '    const head = html.slice(html.indexOf(\'id="zs-panel"\'), html.indexOf(\'id="zs-sg-panel"\'));\n'
     '    check("  the plot\'s heading holds no bar (1 = yes)", yes(!/<progress/.test(head)), 1, 0);\n'
     '    check("  the readout\'s six slots in the heading, each class fw (1 = yes)",\n'
     '          yes(["zs-ro-f", "zs-ro-avg-name", "zs-ro-avg", "zs-ro-unit", "zs-ro-prog-name", "zs-ro-prog"]\n'
     '              .every(id => new RegExp(`id="${id}" class="fw`).test(head))), 1, 0);\n'
     '}\n'),
])


# ---- zoomspectrum_render_check.py: the readout's slots hold still -----------------------------------------------------
RENDER_OLD = '    await cdp.shot(out / "zoomspectrum_line.png")\n'
RENDER_NEW = (
    "    # the cursor readout (plan Section 140.2): six slots of fixed width, so that its box and the scale controls\n"
    "    # after it in the plot's heading hold still between no reading and a reading\n"
    "    where = (\"(() => { const r = document.getElementById('zs-readout').getBoundingClientRect(); \"\n"
    "             \"const s = document.querySelector('#zs-panel .scales').getBoundingClientRect(); \"\n"
    "             \"return `${r.width.toFixed(1)} px wide, the scales at ${s.left.toFixed(1)} px`; })()\")\n"
    "    before = await cdp.js(where)\n"
    "    await cdp.js(\"hoverX = plot.m.l + 0.6 * plot.pw; requestDraw.now('zs'); true\")\n"
    "    await settle(cdp)\n"
    "    after = await cdp.js(where)\n"
    "    said = await cdp.js(\"document.getElementById('zs-readout').title\")\n"
    "    check(\"the cursor readout reads a frequency and a level (its title)\", \"Hz\" in said and \"dB\" in said, said)\n"
    "    check(\"  its box and the scale controls after it hold still\", before == after, f\"{before}, then {after}\")\n"
    + RENDER_OLD)
edit("frontend/checks/zoomspectrum_render_check.py", [
    (RENDER_OLD, RENDER_NEW),
    ("dBFS per line, in dBc, and with the absolute frequency axis.",
     "dBFS per line, in dBc, and with the absolute frequency axis. Before them the cursor readout is read at 60 % of the\n"
     "plot's width, and its six slots of fixed width must leave its box and the scale controls where they were without a\n"
     "reading (plan Section 140.2)."),
])
