"""framework_plan.md Section 119.4, the pages: a row's mask of 0 is no output. generator.js reads a mask as it is (0: no
box ticked), lets a tone or a source untick its last output and stay on (the FRA stimulus still keeps one), takes the
default outputs 1 and 2 for a tone missing from the state, names a row on with no output in the playing line and
draws its live wire to its modulation box;
app.js shows a mask of 0 with no box ticked; calibration.js counts tone 1 on an output only when its mask names it.
Each anchor must occur once; each file keeps its line endings.

Usage: python edit_no_output_pages.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} written ({'CRLF' if crlf else 'LF'})")


edit("frontend/web/generator.js", [
    ("    {on: false, freq_hz: 1000 * (k + 1), dbfs: -20, channels: 0, applied_dbfs: null, message: \"\"};\n",
     "    {on: false, freq_hz: 1000 * (k + 1), dbfs: -20, channels: 3, applied_dbfs: null, message: \"\"};\n"),
    ("// The outputs a block plays on: a mask of 0 means every output to the engine (Section 5).\n"
     "const maskOf = r => (r.channels ? r.channels & allMask() : allMask()) || allMask();\n",
     "// The outputs a block plays on, within the outputs there are: a mask of 0 is no output, a row that only modulates\n"
     "// another (interfaces.md, Section 5; framework_plan.md, Section 119), and a mask with bits above the outputs, as\n"
     "// 0xFFFFFFFF, every output.\n"
     "const maskOf = r => (r.channels || 0) & allMask();\n"),
    ("// A crossing's box routes a block to an output or takes it off. A block keeps at least one output: to silence it, its\n"
     "// On box switches it off.\n"
     "function route(i, j, cb) {\n"
     "    if (!state || heldBySweep(i)) return;\n"
     "    const next = maskOf(record(i)) ^ (1 << j);\n"
     "    if (next === 0) {\n"
     "        cb.checked = true;\n"
     "        note = `${rowName(i)} keeps at least one output; its On box switches it off.`;\n"
     "        showDiagLines();\n"
     "        return;\n"
     "    }\n",
     "// A crossing's box routes a block to an output or takes it off. A tone or a source may be left with no output and stay\n"
     "// on, to modulate another row (framework_plan.md, Section 119); the FRA stimulus keeps at least one output, since the\n"
     "// measurement plays it.\n"
     "function route(i, j, cb) {\n"
     "    if (!state || heldBySweep(i)) return;\n"
     "    const next = maskOf(record(i)) ^ (1 << j);\n"
     "    if (next === 0 && i === FRA_ROW) {\n"
     "        cb.checked = true;\n"
     "        note = `${rowName(i)} keeps at least one output.`;\n"
     "        showDiagLines();\n"
     "        return;\n"
     "    }\n"),
    ("        for (let j = 0; j < C; j++) if (mask >> j & 1) { last = j; busLow[j] = i; }\n"
     "        if (last >= 0) live.push([X0 + G.bw, midY(i), busX(last), midY(i)]);\n",
     "        for (let j = 0; j < C; j++) if (mask >> j & 1) { last = j; busLow[j] = i; }\n"
     "        // a row on with no output plays up to its modulation box's right edge, where another row can take it\n"
     "        live.push([X0 + G.bw, midY(i), last >= 0 ? busX(last) : MX + G.mw, midY(i)]);\n"),
    ("    const playing = shown.filter(plays).map(rowName);\n",
     "    // a row on with no output, as one that only modulates another, is named so\n"
     "    const playing = shown.filter(plays).map(i => (maskOf(record(i)) ? rowName(i) : `${rowName(i)} (no output)`));\n"),
])

edit("frontend/web/app.js", [
    ("// Output boxes from a channel mask; 0 means every output, as the engine reads it.\n"
     "function followMask(boxId, mask) {\n"
     "    const box = $(boxId);\n"
     "    if (box.dataset.edited || box.contains(document.activeElement)) return;\n"
     "    box.querySelectorAll(\"input\").forEach((cb, i) => { cb.checked = mask === 0 || ((mask >> i) & 1) === 1; });\n"
     "}\n",
     "// Output boxes from a channel mask: a mask of 0 is no output (a row the Generator page left on to modulate another,\n"
     "// framework_plan.md, Section 119), and a mask with bits above the outputs, as 0xFFFFFFFF, every output.\n"
     "function followMask(boxId, mask) {\n"
     "    const box = $(boxId);\n"
     "    if (box.dataset.edited || box.contains(document.activeElement)) return;\n"
     "    box.querySelectorAll(\"input\").forEach((cb, i) => { cb.checked = ((mask >> i) & 1) === 1; });\n"
     "}\n"),
    ("    // The engine reads a mask of 0 as every channel, so a tone with no output ticked is not started; the page says so,\n"
     "    // as it does for the sources.\n",
     "    // On this page a tone is started to be heard, so one with no output ticked is not started (the engine would play\n"
     "    // it on none); the page says so, as it does for the sources.\n"),
])

edit("frontend/web/calibration.js", [
    ("// Whether tone 1 plays on output c: it is on and the output is among its channels (none: every output).\n"
     "function tonePlaysOn(tone, c) {\n"
     "    return Boolean(tone?.on) && (!tone.channels || ((tone.channels / 2 ** c) % 2 >= 1));\n"
     "}\n",
     "// Whether tone 1 plays on output c: it is on and the output is among its channels (a mask of 0 is no output).\n"
     "function tonePlaysOn(tone, c) {\n"
     "    return Boolean(tone?.on) && Math.floor((tone.channels || 0) / 2 ** c) % 2 === 1;\n"
     "}\n"),
])
