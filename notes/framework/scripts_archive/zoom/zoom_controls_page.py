"""Plan Section 99.15, as built in the window: the progress text and the resolution readout in fixed-width slots,
the switch Record in progress, the average Off (first and chosen at first, drawn from the newest row), Single beside
Start and Off, and Clear on the spectrogram and the 3D view (each its own view, and the gateway's kept rows), with the
info texts. Anchored edits of frontend/web/zoomspectrum.html and zoomspectrum.js; each anchor must occur once. Run
from the repository's root."""
from pathlib import Path

NBSP = "\\u00A0"


def patch(path, edits):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")
    print("patched", path)


HTML = "frontend/web/zoomspectrum.html"
JS = "frontend/web/zoomspectrum.js"

patch(HTML, [
    # styles: the two fixed slots
    (".zs-progress progress { width: 120px; }\n",
     ".zs-progress progress { width: 120px; }\n"
     "/* the progress text and the resolution readout in fixed-width slots (.fw: the monospace font, right-aligned), so\n"
     "   that nothing beside them moves as their values change (plan Section 99.15): \"nnnnn of NNNNN, tttt uuu of tttt uuu\"\n"
     "   is 36 characters, a frequency \"1234 mHz\" at most 9 */\n"
     "#zs-progress-text { width: 36ch; }\n"
     "#zs-r-res .fw { width: 9ch; }\n"),
    # the progress text's slot
    ('<span id="zs-progress-text" class="small value"></span>',
     '<span id="zs-progress-text" class="small value fw"></span>'),
    # Clear on the spectrogram and the 3D view
    ('<span id="zs-sg-info" class="small value"></span><span class="caption" data-panel="sg">',
     '<span id="zs-sg-info" class="small value"></span><button type="button" id="zs-sg-clear" class="small" '
     'title="Empties the spectrogram, and the rows the gateway keeps for a window opened later; new rows keep coming">'
     'Clear</button><span class="caption" data-panel="sg">'),
    ('<span id="zs-3d-info" class="small value"></span><span class="caption" data-panel="3d">',
     '<span id="zs-3d-info" class="small value"></span><button type="button" id="zs-3d-clear" class="small" '
     'title="Empties the 3D view, and the rows the gateway keeps for a window opened later; new rows keep coming">'
     'Clear</button><span class="caption" data-panel="3d">'),
    # Single beside Start and Off
    ('<div class="buttons"><button type="button" id="zs-on">Start</button><button type="button" id="zs-off">Off</button></div>',
     '<div class="buttons"><button type="button" id="zs-on">Start</button><button type="button" id="zs-single" '
     'title="One acquisition, then the zoom off: one record with the average Off or Until Clear, the Count\'s records '
     'with Count">Single</button><button type="button" id="zs-off">Off</button></div>'),
    # the average Off, first and chosen at first
    ('                    <option value="clear" selected>Until Clear</option>\n',
     '                    <option value="off" selected>Off</option>\n                    <option value="clear">Until Clear</option>\n'),
    # the switch for the record in progress, in the Display panel
    ('                    <option value="dbchz">dBc/Hz</option>\n                </select>\n',
     '                    <option value="dbchz">dBc/Hz</option>\n                </select>\n'
     '                <label for="zs-live">Record in progress</label>\n'
     '                <input id="zs-live" type="checkbox" checked data-persist title="The record still filling, drawn '
     'lighter beside the last record or the average while data come in; off, only completed records are drawn">\n'),
    # the resolution readout's slots
    ('<p id="zs-r-res" class="small value msg-line"></p>',
     '<p id="zs-r-res" class="small value msg-line">Resolution <span id="zs-r-res-now" class="fw"></span> now, '
     '<span id="zs-r-res-whole" class="fw"></span> whole; record <span id="zs-r-res-rec"></span></p>'),
    # info texts
    ("The dark trace is the RMS average of the completed records, each record standing alone; the light trace beside it "
     "is the record still filling, its lines broader while it holds fewer points and as sharp as the average's once it "
     "is complete; the bar shows its fill.",
     "The dark trace is, with the average Off, the last completed record alone, drawn once the first record has "
     "completed, and with an average the RMS average of the completed records, each record standing alone; the light "
     "trace beside it is the record still filling, its lines broader while it holds fewer points and as sharp as a "
     "whole record's once it is complete, drawn while Record in progress in the Display panel is ticked; the bar shows "
     "its fill, with its points and its time in slots that hold still."),
    ("The zoom runs on in the engine until Off, also with this window closed.",
     "The zoom runs on in the engine until Off, also with this window closed. Single sets the zoom as Start does and "
     "acquires once: one record with the average Off or Until Clear, the Count's records with Count; then the gateway "
     "switches the zoom off, also with this window closed, and the last frame stays."),
    ("The average is the RMS (power) average of the completed records only,",
     "Off draws the last completed record alone, without an average: the spectrogram's newest row, which is the "
     "average of consecutive records only where they complete faster than 100 a second; Clear and Stop then have "
     "nothing to act on. The average is the RMS (power) average of the completed records only,"),
    ("dBc/Hz both, for the noise beside a carrier. Frequency axis",
     "dBc/Hz both, for the noise beside a carrier. Record in progress draws the record still filling beside the "
     "completed one; untick it to see completed records only. Frequency axis"),
    ("A row after records the engine lost (its worker fell behind) or after a new start of the zoom is marked at its "
     "left edge. Minimize folds the plot away; its rows keep coming.",
     "A row after records the engine lost (its worker fell behind) or after a new start of the zoom is marked at its "
     "left edge. Clear empties this plot, not the 3D view, and drops the rows the gateway keeps for a window opened "
     "later; new rows keep coming. Minimize folds the plot away; its rows keep coming."),
    ("Slices, Angle and Height in the 3D view panel set the stack. Minimize folds the view away.",
     "Slices, Angle and Height in the 3D view panel set the stack. Clear empties this view, not the spectrogram, and "
     "drops the rows the gateway keeps for a window opened later; new rows keep coming. Minimize folds the view away."),
])

patch(JS, [
    # the header comment
    ("// What it draws: the average (the RMS average of the completed records) as the trace, the record in progress lighter\n"
     "// beside it, and a progress bar of its fill;",
     "// What it draws: the last completed record (the average Off, the newest row) or the average (the RMS average of the\n"
     "// completed records) as the trace, the record in progress lighter beside it while Record in progress is ticked, and\n"
     "// a progress bar of its fill with its text in a fixed slot (plan Section 99.15);"),
    # state: the views' Clear marks
    ("let localMsgAt = -Infinity;  // when this window last said something on the Zoom panel's line itself\n",
     "let localMsgAt = -Infinity;  // when this window last said something on the Zoom panel's line itself\n"
     "// Each view's Clear (plan Section 99.15): the newest row it no longer draws, {generation, epoch, q}, or null; rows of\n"
     "// another setting or start are all drawn\n"
     "const clearMarks = {sg: null, d3: null};\n"),
    # fixed-width texts
    ("for (let j = 0; j < DEMODS; j++) $(\"zs-demod\").add(new Option(`${j + 1}`, `${j}`));\n",
     "// A time for the progress text's fixed slot: three significant digits in µs, ms, s, min or h, padded on the left with\n"
     "// no-break spaces to 8 characters, which the slot's monospace font draws one digit wide each.\n"
     "function fixedTime(s) {\n"
     "    if (!Number.isFinite(s) || s < 0) return \"-\".padStart(8, \"" + NBSP + "\");\n"
     "    const [v, u] = s < 1e-3 ? [s * 1e6, \"µs\"] : s < 1 ? [s * 1e3, \"ms\"] : s < 120 ? [s, \"s\"] :\n"
     "        s < 7200 ? [s / 60, \"min\"] : [s / 3600, \"h\"];\n"
     "    return `${Number(v.toPrecision(3))} ${u}`.padStart(8, \"" + NBSP + "\");\n"
     "}\n"
     "const fixedCount = n => String(n).padStart(5, \"" + NBSP + "\");  // up to N = 16 384, five digits\n\n"
     "for (let j = 0; j < DEMODS; j++) $(\"zs-demod\").add(new Option(`${j + 1}`, `${j}`));\n"),
    # sending: set or single
    ("function sendZoom() {\n    sentAt = performance.now();\n    return send(Object.assign({type: \"zoom\", action: \"set\"}, zoomFields()));\n}\n",
     "function sendZoom(action = \"set\") {\n    sentAt = performance.now();\n"
     "    return send(Object.assign({type: \"zoom\", action}, zoomFields()));\n}\n"
     "// The average Off (plan Section 99.15): the window draws the newest row; the engine's average, kept until Clear, is\n"
     "// not drawn.\n"
     "const avgOff = () => $(\"zs-records\").value === \"off\";\n"),
    ("// Start (or a new centre): the tapped demodulator's reference set as the Centre says, through the Lock-in page's own\n"
     "// message, then the zoom. A centre that breaks the band rule, a PLL that is off or no cursor yet is said and nothing is\n"
     "// sent.\nfunction start() {\n",
     "// Start (or a new centre): the tapped demodulator's reference set as the Centre says, through the Lock-in page's own\n"
     "// message, then the zoom. A centre that breaks the band rule, a PLL that is off or no cursor yet is said and nothing is\n"
     "// sent. Single does the same with the zoom's action single: the gateway ends the acquisition and switches it off.\n"
     "function start(action = \"set\") {\n"),
    ("    localMsgAt = -Infinity;\n    say(\"zs-msg\", \"\", \"\");\n    return sendZoom();\n}\n",
     "    localMsgAt = -Infinity;\n    say(\"zs-msg\", \"\", \"\");\n    return sendZoom(action);\n}\n"),
    # following the state: Off and Until Clear both send no count
    ("        if (performance.now() - sentAt >= 3000 && document.activeElement !== $(\"zs-records\")) {\n"
     "            follow(\"zs-records\", z.count > 0 ? \"count\" : \"clear\");\n",
     "        if (performance.now() - sentAt >= 3000 && document.activeElement !== $(\"zs-records\")) {\n"
     "            // the engine knows a Count or none; Off, the window's own, and Until Clear both send none, so none leaves\n"
     "            // either as it is\n"
     "            if (z.count > 0) follow(\"zs-records\", \"count\");\n"
     "            else if ($(\"zs-records\").value === \"count\") follow(\"zs-records\", \"clear\");\n"),
    ("    $(\"zs-clear\").disabled = $(\"zs-stop\").disabled = !z.on;\n",
     "    $(\"zs-clear\").disabled = $(\"zs-stop\").disabled = !z.on || avgOff();\n"
     "    $(\"zs-single\").disabled = !!z.single;  // a single acquisition under way\n"),
    # the plot: the solid trace, the record in progress
    ("    const s = frame, L = s.L, wholeEnbw = s.enbwLines * s.dx;\n    const avg = sized(\"avg\", L), prog = sized(\"prog\", L);\n"
     "    const unit = levels(s.avg, wholeEnbw, avg);\n    const showProg = (s.info & 4) !== 0;\n",
     "    const s = frame, L = s.L, wholeEnbw = s.enbwLines * s.dx;\n    const avg = sized(\"avg\", L), prog = sized(\"prog\", L);\n"
     "    // the solid trace: the last completed record (the average Off) or the average; none before the first record\n"
     "    const last = avgOff() ? lastRow() : null;\n"
     "    const solid = avgOff() ? (last ? last.data : null) : (s.records > 0 ? s.avg : null);\n"
     "    let unit = levelUnit();\n"
     "    if (solid) unit = levels(solid, wholeEnbw, avg); else avg.fill(NaN);\n"
     "    const showProg = $(\"zs-live\").checked && (s.info & 4) !== 0;\n"),
    ("    if (s.records > 0) tracePath(c, P, avg, ax, s, top, bottom, Lk.line, 1.5);\n",
     "    if (solid) tracePath(c, P, avg, ax, s, top, bottom, Lk.line, 1.5);\n"),
    ("    P.unclip();\n    P.frame(ax.unit, unit);\n    if (s.flags & FLAG_HELD) P.held(\"average stopped\");\n",
     "    P.unclip();\n    if (!solid && !showProg) P.message(\"The first record is still filling\");\n"
     "    P.frame(ax.unit, unit);\n    if ((s.flags & FLAG_HELD) && !avgOff()) P.held(\"average stopped\");\n"),
    ("    if (Number.isFinite(avg[i])) parts.push(`average ${avg[i].toFixed(1)} ${unit}`);\n",
     "    if (Number.isFinite(avg[i])) parts.push(`${avgOff() ? \"last record\" : \"average\"} ${avg[i].toFixed(1)} ${unit}`);\n"),
    # the progress text in its fixed slot
    ("    say(\"zs-progress-text\", `${s.n} of ${s.N}, ${timeText(s.n / fout)} of ${timeText(s.N / fout)}`);\n",
     "    say(\"zs-progress-text\", `${fixedCount(s.n)} of ${fixedCount(s.N)}, ${fixedTime(s.n / fout)} of ${fixedTime(s.N / fout)}`);\n"),
    # the reading: the resolution in its slots; the Average panel's line with Off
    ("        say(\"zs-r-centre\", \"\"); say(\"zs-r-span\", \"\"); say(\"zs-r-res\", \"\");\n",
     "        say(\"zs-r-centre\", \"\"); say(\"zs-r-span\", \"\"); showResolution(\"\", \"\", \"\");\n"),
    ("    const resNow = s.info & 4 ? spanText(s.progEnbwHz) : \"-\", resWhole = spanText(s.enbwLines * s.dx);\n"
     "    say(\"zs-r-res\", `Resolution ${resNow} now, ${resWhole} whole; record ${timeText(s.N / fout)}`);\n",
     "    showResolution(s.info & 4 ? spanText(s.progEnbwHz) : \"-\", spanText(s.enbwLines * s.dx), timeText(s.N / fout));\n"),
    ("    const avg = s.records === 0 ? \"No record averaged yet\" :\n",
     "    const last = avgOff() ? lastRow() : null;\n"
     "    const avg = avgOff() ? (last ? \"Off: the last completed record is drawn\" +\n"
     "        (rowCtx && rowCtx.rpr > 1 ? `, the average of ${rowCtx.rpr} records as its row is` : \"\") :\n"
     "        \"Off: no record completed yet\") : s.records === 0 ? \"No record averaged yet\" :\n"),
    ("// ---- the spectrogram ------------------------------------------------------------------------------------------------------\n",
     "// The resolution readout: the record in progress's and a whole record's in slots of fixed width (plan Section 99.15),\n"
     "// the record's length after them; the whole line is the paragraph's title.\n"
     "function showResolution(now, whole, rec) {\n"
     "    for (const [id, t] of [[\"zs-r-res-now\", now], [\"zs-r-res-whole\", whole], [\"zs-r-res-rec\", rec]])\n"
     "        if ($(id).textContent !== t) $(id).textContent = t;\n"
     "    const title = now || whole ? `Resolution ${now} now, ${whole} whole; record ${rec}` : \"\";\n"
     "    if ($(\"zs-r-res\").title !== title) $(\"zs-r-res\").title = title;\n"
     "}\n\n"
     "// The newest row of the frame's setting and start: the last completed record when the average is Off.\n"
     "function lastRow() {\n"
     "    const s = frame;\n"
     "    if (!s || !rowCtx || !rows.length) return null;\n"
     "    return rowCtx.generation === s.generation && rowCtx.epoch === s.epoch && rowCtx.L === s.L ? rows[0] : null;\n"
     "}\n\n"
     "// The rows a view draws: those newer than its Clear's mark, or all of them for a mark of another setting or start.\n"
     "function shownRows(v) {\n"
     "    const k = clearMarks[v];\n"
     "    if (!k || !rowCtx || k.generation !== rowCtx.generation || k.epoch !== rowCtx.epoch) return rows;\n"
     "    let n = 0;\n"
     "    while (n < rows.length && rows[n].q > k.q) n++;\n"
     "    return n === rows.length ? rows : rows.slice(0, n);\n"
     "}\n"
     "// Clear on a view: its mark at the newest row, and the gateway's kept rows dropped, so that a reload does not bring\n"
     "// them back; the other view and the last record keep theirs.\n"
     "function clearView(v) {\n"
     "    clearMarks[v] = rows.length && rowCtx ? {generation: rowCtx.generation, epoch: rowCtx.epoch, q: rows[0].q} : null;\n"
     "    send({type: \"zoom\", action: \"clear_rows\"});\n"
     "    if (v === \"d3\") d3RepaintDue = true;\n"
     "    showSgInfo();\n"
     "    requestDraw(v);\n"
     "}\n\n"
     "// ---- the spectrogram ------------------------------------------------------------------------------------------------------\n"),
    # the spectrogram and the 3D view draw their own rows
    ("    const text = `${rows.length} row${rows.length === 1 ? \"\" : \"s\"}, ${timeText(rowCtx.rowSeconds)} each` +\n",
     "    const sgRows = shownRows(\"sg\"), d3Rows = shownRows(\"d3\");\n"
     "    const text = `${sgRows.length} row${sgRows.length === 1 ? \"\" : \"s\"}, ${timeText(rowCtx.rowSeconds)} each` +\n"),
    ("    say(\"zs-3d-info\", `${Math.min(rows.length, slicesN())} of ${slicesN()} slices`);\n",
     "    say(\"zs-3d-info\", `${Math.min(d3Rows.length, slicesN())} of ${slicesN()} slices`);\n"),
    ("    if (!rows.length || !rowCtx) {\n        P.message(\"One row comes with each completed record\");\n",
     "    const rows = shownRows(\"sg\");  // this view's rows: those after its Clear\n"
     "    if (!rows.length || !rowCtx) {\n        P.message(\"One row comes with each completed record\");\n"),
    ("function slices3d(g) {\n    const n = Math.min(rows.length, g.n + Wf3d.spill(g));\n",
     "function slices3d(g) {\n    const rows = shownRows(\"d3\");  // this view's rows: those after its Clear\n"
     "    const n = Math.min(rows.length, g.n + Wf3d.spill(g));\n"),
    ("    if (!rows.length || !rowCtx) {\n        P.message(\"One slice comes with each completed record\");\n",
     "    if (!shownRows(\"d3\").length || !rowCtx) {\n        P.message(\"One slice comes with each completed record\");\n"),
    # the controls
    ("$(\"zs-on\").addEventListener(\"click\", start);\n",
     "$(\"zs-on\").addEventListener(\"click\", () => start());\n"
     "$(\"zs-single\").addEventListener(\"click\", () => start(\"single\"));\n"
     "$(\"zs-sg-clear\").addEventListener(\"click\", () => clearView(\"sg\"));\n"
     "$(\"zs-3d-clear\").addEventListener(\"click\", () => clearView(\"d3\"));\n"
     "$(\"zs-live\").addEventListener(\"change\", () => requestDraw(\"zs\"));\n"),
    ("        showFrom();\n        showRate();\n        if (zoomOn()) {\n",
     "        showFrom();\n        showRate();\n        if (id === \"zs-records\") {  // Off or an average: the line, the plot and its buttons at once\n"
     "            showReading();\n            requestDraw(\"zs\");\n"
     "            $(\"zs-clear\").disabled = $(\"zs-stop\").disabled = !zoomOn() || avgOff();\n        }\n        if (zoomOn()) {\n"),
])
