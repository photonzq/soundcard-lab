"""app.js: take the shared drawing (now in plot.js) out, and draw the scope and spectrum paths with plot.js."""
import pathlib
import re

P = pathlib.Path(r"frontend\web\app.js")
s = P.read_text(encoding="utf-8")


def cut(text, start_marker, end_marker, replacement):
    a = text.index(start_marker)
    b = text.index(end_marker, a)
    assert text.count(start_marker) == 1, start_marker
    return text[:a] + replacement + text[b:]


def rep(text, old, new):
    assert text.count(old) == 1, old[:80]
    return text.replace(old, new)


s = rep(s, "// (notes/framework/interfaces.md, Section 8). Colours are read from the CSS variables of style.css and theme.css; the\n"
           "// spectrogram's colour maps come from colormaps.js.\n",
        "// (notes/framework/interfaces.md, Section 8). The plot area, the axis helpers and the colour variables come from\n"
        "// plot.js; the spectrogram's colour maps from colormaps.js.\n")
s = rep(s, 'const cssVar = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();\n'
           'const TRACES = ["--ch1", "--ch2", "--ch3", "--ch4"];\n', "")
s = rep(s, "const FONT = '12px \"Segoe UI Variable Text\", \"Segoe UI\", system-ui, sans-serif';  // small, 12/16 [U5]\n", "")
# The Plot class: from its header comment line to the first use.
s = cut(s, "// ---- plots ----", "// The spectrum and the spectrogram share the right margin",
        "// ---- plots ----------------------------------------------------------------------------------------------------------\n\n")
s = rep(s, 'const scopePlot = new Plot($("scope"), 14);\nconst specPlot = new Plot($("spectrum"), 70);\n'
           'const sgramPlot = new Plot($("spectrogram"), 70);\n',
        'const scopePlot = new Plot($("scope"), 14, onResize);\nconst specPlot = new Plot($("spectrum"), 70, onResize);\n'
        'const sgramPlot = new Plot($("spectrogram"), 70, onResize);\n')
# niceStep, fmt and freqAxis: replaced by a wrapper of freqAxisOf.
s = cut(s, "function niceStep(range, n) {", "function inputRate() {",
        "// The frequency axis shared by the spectrum and the spectrogram (plot.js), linear or logarithmic as the Display\n"
        "// panel says.\nfunction freqAxis(rate, df) {\n    return freqAxisOf($(\"xaxis\").value === \"log\", rate, df);\n}\n\n")
old_scope = s[s.index("            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);\n            c.lineWidth = 1;\n            c.beginPath();\n            if (mm) {"):]
old_scope = old_scope[:old_scope.index("            c.stroke();\n") + len("            c.stroke();\n")]
s = rep(s, old_scope, "            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);\n            c.lineWidth = 1;\n"
                      "            scopePath(P, X, Y, f, d);\n            c.stroke();\n")
s = rep(s, "        const f = scopeFrame, mm = (f.flags & FLAG_MINMAX) !== 0;\n", "        const f = scopeFrame;\n")
a = s.index("            c.lineWidth = 1;\n            c.beginPath();\n            // Several bins in one pixel column")
b = s.index("            flush();\n            c.stroke();\n", a) + len("            flush();\n            c.stroke();\n")
s = s[:a] + ("            c.lineWidth = 1;\n"
             "            // Several bins in one pixel column: the column's lowest and highest value; the cross row's values\n"
             "            // that are not positive (real part) leave a gap.\n"
             "            spectrumPath(P, ax, X, Y, f, d, ch === crossRow);\n            c.stroke();\n") + s[b:]
P.write_text(s, encoding="utf-8")
print("app.js rewritten;", len(s.splitlines()), "lines")
for name in ("class Plot", "function niceStep", "function fmt(", "const cssVar", "const FONT", "const TRACES"):
    print(f"  {name!r} left in app.js: {s.count(name)}")
