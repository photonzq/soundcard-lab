"""The main page's side of the J-test reading (interfaces.md, Section 18.1; framework_plan.md, Section 87): in
frontend/web/app.js the Measurements panel's J-test list, Floor margin and Set for the J-test, the message that asks
for the pattern, and the J-test rows of the spectrum table; in index.css the message's fixed room. Each edit must
find its anchor exactly once; line ends are kept as the file has them. Argument: the repository root.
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
edit(APP, [
    # the settings followed from the state
    ('    follow("m-flo", m.measure.f_lo); follow("m-fhi", m.measure.f_hi); follow("m-harm", m.measure.harmonics);\n',
     '    follow("m-flo", m.measure.f_lo); follow("m-fhi", m.measure.f_hi); follow("m-harm", m.measure.harmonics);\n'
     '    follow("m-jtest", String(m.measure.jtest || 0)); follow("m-jmargin", m.measure.jtest_margin_db ?? 10);\n'
     '    showFields("jtest", $("m-jtest").value !== "0" ? "on" : "");\n'),
    # the sender
    ('    send({type: "measure", f_lo: num("m-flo", 20), f_hi: num("m-fhi", 20000),\n'
     '          harmonics: parseInt($("m-harm").value, 10) || 9});\n}\n',
     '    send({type: "measure", f_lo: num("m-flo", 20), f_hi: num("m-fhi", 20000),\n'
     '          harmonics: parseInt($("m-harm").value, 10) || 9,\n'
     '          jtest: parseInt($("m-jtest").value, 10) || 0, jtest_margin_db: num("m-jmargin", 10)});\n}\n'
     '\n'
     '// The J-test reading (interfaces.md, Section 18.1; framework_plan.md, Section 87). Set for the J-test: the spectrum\n'
     '// at 65536 points or more, the 7-term Blackman-Harris window and a linear average until stopped, sent as the\n'
     '// spectrum\'s own lists send them.\n'
     'function setForJtest() {\n'
     '    if (!(parseInt($("nfft").value, 10) >= 65536)) $("nfft").value = "65536";\n'
     '    $("window").value = "blackmanharris7";\n'
     '    $("avg").value = "linear:unbounded";\n'
     '    averagingInputs();\n'
     '    sendSpectrum();\n'
     '    showFftPicks();\n'
     '}\n'
     '\n'
     '// The line under the source line while the J-test reading is on: it asks for the pattern, which the reading does not\n'
     '// check or enforce, until a source plays the preset; then it names the source and what keeps the words from reaching\n'
     '// the converter unchanged (Section 87.1). A room of its own of three lines, so that its text never moves the tables.\n'
     'const JT_FORMAT_BITS = {int16: 16, int24: 24, "int24-in-32": 24, int32: 32, float32: 24};\n'
     'function jtestMessage(m) {\n'
     '    const el = $("m-jtest-msg");\n'
     '    const bits = m && m.measure ? Number(m.measure.jtest) || 0 : 0;\n'
     '    el.hidden = !bits;\n'
     '    if (!bits) return;\n'
     '    const plays = (m.sources || []).map((s, i) => ({s, i})).filter(({s}) => s && (s.on || s.playing) &&\n'
     '        s.kind === "table" && s.table_source === "preset" && /^jtest(16|24)$/.test(s.table_name || ""));\n'
     '    let text, warn = true;\n'
     '    if (!plays.length) {\n'
     '        text = `Load the J-test pattern to use this reading: on the Generator page, an arbitrary waveform with the ` +\n'
     '            `preset J-test, ${bits} bit; or play the same pattern from another source.`;\n'
     '    } else {\n'
     '        const {s, i} = plays[0], pb = s.table_name === "jtest16" ? 16 : 24, out = m.output, notes = [];\n'
     '        if (pb !== bits) notes.push(`the reading is set for the ${bits}-bit pattern`);\n'
     '        if (out && out.share_mode && out.share_mode !== "exclusive") notes.push("the output is shared, so the mixer changes the words");\n'
     '        const fb = out ? JT_FORMAT_BITS[out.format] : undefined;\n'
     '        if (fb && fb < pb) notes.push(`the output takes ${fb}-bit words`);\n'
     '        text = `Source ${i + 1} plays the ${pb}-bit J-test pattern` + (notes.length ? `; ${notes.join("; ")}.` : ".");\n'
     '        warn = notes.length > 0;\n'
     '    }\n'
     '    putText(el, text, text);\n'
     '    setCls(el, "small" + (warn ? " status-warning" : ""));\n'
     '}\n'),
    # the settings set when the page first follows the state
    ('        $("m-flo").value = m.measure.f_lo; $("m-fhi").value = m.measure.f_hi; $("m-harm").value = m.measure.harmonics;\n',
     '        $("m-flo").value = m.measure.f_lo; $("m-fhi").value = m.measure.f_hi; $("m-harm").value = m.measure.harmonics;\n'
     '        $("m-jtest").value = String(m.measure.jtest || 0); $("m-jmargin").value = m.measure.jtest_margin_db ?? 10;\n'
     '        showFields("jtest", $("m-jtest").value !== "0" ? "on" : "");\n'),
    # the summary line of the settings box, and the message at every state
    ('    putText($("m-sum"), `Band: ${m.measure.f_lo} to ${m.measure.f_hi} Hz, ${m.measure.harmonics} harmonics`);\n',
     '    putText($("m-sum"), `Band: ${m.measure.f_lo} to ${m.measure.f_hi} Hz, ${m.measure.harmonics} harmonics` +\n'
     '        (m.measure.jtest ? `, J-test ${m.measure.jtest} bit` : ""));\n'
     '    jtestMessage(m);\n'),
    # the listeners
    ('["m-flo", "m-fhi", "m-harm"].forEach(id => $(id).addEventListener("change", () => {\n'
     '    if (fieldNote("m-msg", badFields(["m-flo", "m-fhi", "m-harm"]))) sendMeasure();\n'
     '}));\n',
     '["m-flo", "m-fhi", "m-harm", "m-jtest", "m-jmargin"].forEach(id => $(id).addEventListener("change", () => {\n'
     '    showFields("jtest", $("m-jtest").value !== "0" ? "on" : "");\n'
     '    if (fieldNote("m-msg", badFields(["m-flo", "m-fhi", "m-harm", "m-jmargin"]))) sendMeasure();\n'
     '}));\n'
     '$("m-jset").addEventListener("click", setForJtest);\n'),
    # the table's rows
    ('        (keptGroups.has("crosstalk") ?\n'
     '            row("Crosstalk", sp, num("dB", 1, x => x.crosstalk ? x.crosstalk.db : null)) : "") : "");\n',
     '        (keptGroups.has("crosstalk") ?\n'
     '            row("Crosstalk", sp, num("dB", 1, x => x.crosstalk ? x.crosstalk.db : null)) : "") +\n'
     '        (state && state.measure && state.measure.jtest ? jtestRows(row, num, sp) : "") : "");\n'),
    ('// The measurements of the readout as two tables, one column per input channel.',
     '// The J-test rows of the spectrum table while the reading is on (interfaces.md, Section 18.1): the tone, the jitter\n'
     '// the lines prove (the largest lower bound; "<" and the most the lines allow when no line counts), how many lines\n'
     '// stand above the floor, and each line\'s level in dBc, its expected level and floor in its tooltip.\n'
     'const JT_LINES = [1, 3, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61];\n'
     'function jtestRows(row, num, sp) {\n'
     '    const jt = x => x && x.jtest ? x.jtest : null;\n'
     '    const db = v => v === null || v === undefined ? "-" : `${v.toFixed(2)} dBc`;\n'
     '    let rows = row("J-test tone", sp, num("Hz", 2, x => jt(x) ? jt(x).tone_hz : null)) +\n'
     '        row("J-test jitter, at least", sp, x => {\n'
     '            const j = jt(x);\n'
     '            if (j && j.jitter_s !== null && j.jitter_s !== undefined)\n'
     '                return {v: j.jitter_s * 1e12, dec: 2, unit: "ps",\n'
     '                        title: `The least jitter, peak to peak, that the lines above the floor prove: ${+(j.jitter_s * 1e12).toPrecision(6)} ps`};\n'
     '            if (j && j.bound_s !== null && j.bound_s !== undefined)\n'
     '                return {text: "< " + mtFit(j.bound_s * 1e12, 1), unit: "ps",\n'
     '                        title: `No line stands above the floor: the jitter at these lines is below ${+(j.bound_s * 1e12).toPrecision(6)} ps`};\n'
     '            return {text: "-", title: "", unit: "ps"};\n'
     '        }) +\n'
     '        row("J-test lines above the floor", sp, num("", 0, x => jt(x) ? jt(x).lines.filter(l => l.above).length : null));\n'
     '    for (const k of JT_LINES)\n'
     '        rows += row(`J-test line k = ${k}`, sp, x => {\n'
     '            const ln = jt(x) ? (jt(x).lines || []).find(l => l.k === k) : null;\n'
     '            if (!ln) return {v: null, dec: 2, unit: "dBc"};\n'
     '            return {v: ln.dbc, dec: 2, unit: "dBc",\n'
     '                    title: `${+ln.freq_hz.toPrecision(7)} Hz: measured ${db(ln.dbc)}, expected ${db(ln.expected_dbc)}, ` +\n'
     '                        `floor ${db(ln.floor_dbc)}; ${ln.above ? "above the floor" : "within the floor"}`};\n'
     '        });\n'
     '    return rows;\n'
     '}\n'
     '\n'
     '// The measurements of the readout as two tables, one column per input channel.'),
])

edit("frontend/web/index.css", [
    ('#m-msg, #tone-msg, #src-msg, #counters-msg, #proc-reply,\n',
     '/* The J-test reading\'s message (app.js, jtestMessage): a room of three lines whatever it says, while the reading is\n'
     '   on, so that the tables under it do not move as the generator starts or stops the pattern. */\n'
     '#m-jtest-msg { min-height: 48px; max-height: 48px; overflow: hidden; margin: 2px 0; }\n'
     '#m-msg, #tone-msg, #src-msg, #counters-msg, #proc-reply,\n'),
])
