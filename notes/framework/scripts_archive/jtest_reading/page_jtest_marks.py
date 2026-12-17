"""The J-test's lines marked on the main page's spectrum (interfaces.md, Section 18.1): in frontend/web/app.js the
readout's J-test readings kept per channel (followJtestMarks) and drawn after the traces (drawJtestMarks) as a small
triangle whose tip stands at the line's expected level, filled when the line counts and open when it lies within the
floor; in index.html the J-test bubble says so. Each anchor must be found once; line ends are kept as the file has
them. Argument: the repository root.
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
    # drawn after the traces, inside the plot's clip, not over the octave bands
    ('                spectrumPath(P, ax, X, Yof(ch), f, d, ch === crossRow);\n'
     '                c.stroke();\n'
     '            }\n'
     '        }\n'
     '    }\n'
     '    P.unclip();\n',
     '                spectrumPath(P, ax, X, Yof(ch), f, d, ch === crossRow);\n'
     '                c.stroke();\n'
     '            }\n'
     '            drawJtestMarks(P, ax, X, Yof);\n'
     '        }\n'
     '    }\n'
     '    P.unclip();\n'),
    # kept from each readout
    ('    showCorrelation(m);\n    showMeasurements(m);\n}\n',
     '    showCorrelation(m);\n    showMeasurements(m);\n    followJtestMarks(m);\n}\n'
     '\n'
     '// The J-test\'s lines on the spectrum (interfaces.md, Section 18.1; framework_plan.md, Section 87.6): the readout\'s\n'
     '// reading per channel while the J-test is on, null otherwise; the spectrum is drawn again when marks come or go.\n'
     'let jtestMarks = null;\n'
     'function followJtestMarks(m) {\n'
     '    const sp = m && m.measurements ? m.measurements.spectrum || [] : [];\n'
     '    const on = !!(state && state.measure && state.measure.jtest);\n'
     '    const next = on ? sp.map(x => x && x.jtest ? x.jtest : null) : [];\n'
     '    const had = jtestMarks !== null;\n'
     '    jtestMarks = next.some(x => x) ? next : null;\n'
     '    if (had || jtestMarks) requestDraw("spectrum");\n'
     '}\n'
     '\n'
     '// Each line of a channel shown, as a triangle 8 px wide and 7 px high in the channel\'s colour whose tip stands at\n'
     '// the level the pattern gives the line (the tone\'s level plus the line\'s expected dBc, in the trace\'s own units and\n'
     '// shift, Yof): filled when the line counts, open when it lies within the floor, where the 24-bit pattern\'s lines\n'
     '// beside the tone usually are on a converter of 120 dB (Section 87.2).\n'
     'function drawJtestMarks(P, ax, X, Yof) {\n'
     '    if (!jtestMarks) return;\n'
     '    const c = P.ctx;\n'
     '    jtestMarks.forEach((j, ch) => {\n'
     '        if (!j || !specShows(ch) || !Number.isFinite(j.tone_dbfs)) return;\n'
     '        const Y = Yof(ch), col = cssVar(TRACES[ch % TRACES.length]);\n'
     '        c.strokeStyle = col;\n'
     '        c.fillStyle = col;\n'
     '        c.lineWidth = 1;\n'
     '        for (const ln of j.lines || []) {\n'
     '            if (!(ln.freq_hz >= ax.fmin && ln.freq_hz <= ax.fmax) || !Number.isFinite(ln.expected_dbc)) continue;\n'
     '            const x = P.m.l + X(ln.freq_hz), y = P.m.t + Y(j.tone_dbfs + ln.expected_dbc);\n'
     '            c.beginPath();\n'
     '            c.moveTo(x - 4, y - 7);\n'
     '            c.lineTo(x + 4, y - 7);\n'
     '            c.lineTo(x, y);\n'
     '            c.closePath();\n'
     '            if (ln.above) c.fill(); else c.stroke();\n'
     '        }\n'
     '    });\n'
     '}\n'),
])

edit("frontend/web/index.html", [
    ('When no line counts it reads &lt; and the most jitter the lines allow. Set for the J-test',
     'When no line counts it reads &lt; and the most jitter the lines allow. On the spectrum a triangle in the '
     'channel\'s colour marks each line, its tip at the level the pattern gives it: filled when the line counts, open '
     'when it lies within the floor. Set for the J-test'),
])
