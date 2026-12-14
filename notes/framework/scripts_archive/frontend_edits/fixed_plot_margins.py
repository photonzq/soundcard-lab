"""Plot areas that stay put, as the user asked ("a fixed x axis and grid lines ... drawn once and for good; somehow it
dithers"): a plot's left (and right) margin holds its widest tick label, and the labels change width as an automatic
range follows the data, which moved the plot area, its x axis and its grid sideways at such a draw. labelMargin
(plot.js, and lockin.js's own) now takes a key naming what the axis shows; while the key stays, the margin only grows.
The plots that stream pass their keys: the lock-in strip chart and X-Y plot, the main page's scope, the Meters trend
(both axes) and the histogram. Checks in lockin_units_check.js, page_logic_check.js and meters_page_check.js; the
contract's Section 9.9; the archive index.
Each old text must occur once; files keep their line ends; a part whose new text is already there is skipped.
Run from the repository root:  python fixed_plot_margins.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
WEB, CHECKS = Path("frontend/web"), Path("frontend/checks")

KEPT_NOTE = (
    "// With a key, naming what the axis shows (its quantity and unit, the history or run it draws, home or zoomed), the\n"
    "// margin never shrinks while the key stays the same: labels whose width changes as an automatic range follows the data\n"
    "// (a minus sign, one digit more) would otherwise move the plot area sideways at a draw, and with it the x axis and the\n"
    "// grid, which the user saw \"dither\" (interfaces.md, Section 9.9). Another key, after a deliberate change, starts from\n"
    "// its own labels again.\n")

PLOT = [
    ("// canvas cannot measure (the checks' stand-ins).\n"
     "function labelMargin(P, labels, least) {\n",
     "// canvas cannot measure (the checks' stand-ins).\n" + KEPT_NOTE +
     "function labelMargin(P, labels, least, key) {\n"),
    ("    return Math.max(least, Math.ceil(w + 6 + 4));\n}\n",
     "    const need = Math.max(least, Math.ceil(w + 6 + 4));\n"
     "    if (key === undefined) return need;\n"
     "    const kept = P.labelMargins || (P.labelMargins = new Map());  // key -> the widest margin drawn under it\n"
     "    if (kept.size > 64 && !kept.has(key)) kept.clear();\n"
     "    const margin = Math.max(need, kept.get(key) || 0);\n"
     "    kept.set(key, margin);\n"
     "    return margin;\n}\n"),
]

LOCKIN = [
    ("// change, which they do only when the range does.\n"
     "const margins = new WeakMap();  // per canvas context: {labels, least, margin} of the last call\n"
     "function labelMargin(ctx, labels, least = 60) {\n"
     "    const last = margins.get(ctx);\n"
     "    if (last && last.least === least && last.labels.length === labels.length &&\n"
     "        last.labels.every((text, i) => text === labels[i])) return last.margin;\n"
     "    let widest = 0;\n"
     "    for (const text of labels) widest = Math.max(widest, textWidth(ctx, text));\n"
     "    const margin = Math.max(least, Math.ceil(widest) + 10);\n"
     "    margins.set(ctx, {labels: labels.slice(), least, margin});\n"
     "    return margin;\n"
     "}\n",
     "// change, which they do only when the range does.\n" + KEPT_NOTE +
     "const margins = new WeakMap();  // per canvas context: {labels, least, margin} of the last call\n"
     "const keptMargins = new WeakMap();  // per canvas context: key -> the widest margin drawn under it\n"
     "function labelMargin(ctx, labels, least = 60, key) {\n"
     "    const last = margins.get(ctx);\n"
     "    let margin;\n"
     "    if (last && last.least === least && last.labels.length === labels.length &&\n"
     "        last.labels.every((text, i) => text === labels[i])) {\n"
     "        margin = last.margin;\n"
     "    } else {\n"
     "        let widest = 0;\n"
     "        for (const text of labels) widest = Math.max(widest, textWidth(ctx, text));\n"
     "        margin = Math.max(least, Math.ceil(widest) + 10);\n"
     "        margins.set(ctx, {labels: labels.slice(), least, margin});\n"
     "    }\n"
     "    if (key === undefined) return margin;\n"
     "    let kept = keptMargins.get(ctx);\n"
     "    if (!kept || (kept.size > 64 && !kept.has(key))) keptMargins.set(ctx, kept = new Map());\n"
     "    const held = Math.max(margin, kept.get(key) || 0);\n"
     "    kept.set(key, held);\n"
     "    return held;\n"
     "}\n"),
    ("    // set before the plot area is drawn, since its width follows from it\n"
     "    P.m.l = labelMargin(P.ctx, yTicks.map(([, label]) => label));\n",
     "    // set before the plot area is drawn, since its width follows from it; kept while the axis shows the same (the\n"
     "    // quantity, the lines, the unit, the scale, the history since Clear, home or zoomed: Section 9.9), so that the\n"
     "    // plot area, the time axis and its grid stay put as the range follows the data\n"
     "    P.m.l = labelMargin(P.ctx, yTicks.map(([, label]) => label), 60,\n"
     "        `${axesKey}|${stripScale}|${chart.gen}|${view.yZoomed ? \"zoom\" : \"home\"}`);\n"),
    ("    // the left margin from the widest label as measured (LCK-21), before the square is placed in it\n"
     "    P.m.l = labelMargin(c, gridY.map(([, lab]) => lab));\n",
     "    // the left margin from the widest label as measured (LCK-21), before the square is placed in it; kept while the\n"
     "    // axes show the same (Section 9.9), so that the square stays put as the range follows the data\n"
     "    P.m.l = labelMargin(c, gridY.map(([, lab]) => lab), 60,\n"
     "        `${unitKey}|${div}|${chart.gen}|${view.zoomed ? \"zoom\" : \"home\"}`);\n"),
]

APP = [
    ("    // the left margin holds the widest label, at least the usual 60 px (\"-0.00010\" is wider; MAIN-17 (d))\n"
     "    P.m.l = labelMargin(P, yLabels, 60);\n",
     "    // the left margin holds the widest label, at least the usual 60 px (\"-0.00010\" is wider; MAIN-17 (d)), and is\n"
     "    // kept while the axis shows the same unit and range setting (Section 9.9), so that Auto's range following the\n"
     "    // traces does not move the plot area\n"
     "    P.m.l = labelMargin(P, yLabels, 60, `${yKey}|${$(\"vrange\").value}|${view.yZoomed ? \"zoom\" : \"home\"}`);\n"),
]

HISTOGRAM = [
    ("        P.m.l = labelMargin(P, yticks.map(t => t[1]).filter(t => t !== null), 60);\n",
     "        // kept while the vertical axis shows the same (Section 9.9): the counts' labels widen as they grow\n"
     "        P.m.l = labelMargin(P, yticks.map(t => t[1]).filter(t => t !== null), 60,\n"
     "            `${yKey}|${densUnit}|${view.yZoomed ? \"zoom\" : \"home\"}`);\n"),
]

METERS = [
    ("    // the right of the second axis, more for a label such as \"1000.005\" of a peak frequency.\n"
     "    const labelsOf = s => (s ? ticks(s).map(v => tickText(s, v)) : []);\n"
     "    P.m.l = labelMargin(P, labelsOf(scales[0]), 60);\n"
     "    P.m.r = axes.length > 1 ? labelMargin(P, labelsOf(scales[1]), 64) : 16;\n",
     "    // the right of the second axis, more for a label such as \"1000.005\" of a peak frequency; each kept while its axis\n"
     "    // shows the same unit (Section 9.9), so that the plot area and its time axis stay put as the ranges follow the data.\n"
     "    const labelsOf = s => (s ? ticks(s).map(v => tickText(s, v)) : []);\n"
     "    P.m.l = labelMargin(P, labelsOf(scales[0]), 60,\n"
     "        `l|${axes.length ? axes[0].unit : \"\"}|${view.yZoomed ? \"zoom\" : \"home\"}`);\n"
     "    P.m.r = axes.length > 1 ?\n"
     "        labelMargin(P, labelsOf(scales[1]), 64, `r|${axes[1].unit}|${view.y2Zoomed ? \"zoom\" : \"home\"}`) : 16;\n"),
]

LOCKIN_CHECK = [
    ("    check(\"LCK-21: labels that long need more than the old 60 px (1 = yes)\", 7 * widest + 10 > 60 ? 1 : 0, 1, 0);\n",
     "    check(\"LCK-21: labels that long need more than the old 60 px (1 = yes)\", 7 * widest + 10 > 60 ? 1 : 0, 1, 0);\n"
     "    // the margin kept (labelMargin's key; interfaces.md, Section 9.9): the same history at 0.25 and 0.35 FS has short\n"
     "    // labels, and drawn on the same canvas the strip chart keeps its wider margin, so that its plot area, time axis and\n"
     "    // grid stay put as the range follows the data; after Clear (a new history) the margin follows its labels again\n"
     "    const mlWide = page(\"strip.m.l\");\n"
     "    page(`for (let i = 0; i < chart.v.length; i++) if (chart.v[i] > 0) chart.v[i] = chart.v[i] > 4.05e-5 ? 0.35 : 0.25;\n"
     "          stripAuto = null; drawStrip()`);\n"
     "    check(\"Section 9.9: the strip chart keeps its margin when its labels get shorter (px)\", page(\"strip.m.l\"), mlWide, 0);\n"
     "    page(`(() => {\n"
     "        const ch = 16, n = 50, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);\n"
     "        dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);\n"
     "        dv.setFloat64(16, 100, true); dv.setFloat64(24, 0.01, true);\n"
     "        const d = new Float32Array(buf, 32, ch * n);\n"
     "        for (let k = 0; k < n; k++) d[k] = k % 2 ? 0.35 : 0.25;\n"
     "        histClear(); addFrames(buf); stripAuto = null; drawStrip(); })()`);\n"
     "    check(\"Section 9.9: after Clear the margin follows its short labels again, the least 60 px (px)\",\n"
     "          page(\"strip.m.l\"), 60, 0);\n"),
]

PAGE_LOGIC_CHECK = [
    ("elements.vrange.value = \"1\"; fire(\"vrange\");\n"
     "check(\"MAIN-17 (c): the spectrum heading's line carries its text as title (1 = yes)\",",
     "elements.vrange.value = \"1\"; fire(\"vrange\");\n"
     "check(\"MAIN-17 (d) and Section 9.9: back at +-1 FS, a range chosen, the margin follows its labels again (px)\",\n"
     "      run(\"scopePlot.m.l\"), 60, 0);\n"
     "check(\"MAIN-17 (c): the spectrum heading's line carries its text as title (1 = yes)\","),
]

METERS_CHECK = [
    ("    check(\"MTR-13: labelMargin keeps the least margin for short labels (px)\", P.ev(\"labelMargin(trendPlot, ['-20', '0'], 60)\"),\n"
     "          60, 0);\n",
     "    check(\"MTR-13: labelMargin keeps the least margin for short labels (px)\", P.ev(\"labelMargin(trendPlot, ['-20', '0'], 60)\"),\n"
     "          60, 0);\n"
     "    // Section 9.9: with a key the margin never shrinks while the key stays; another key starts from its own labels\n"
     "    check(\"Section 9.9: a key keeps the widest margin drawn under it ('-0.00004', then '0' and '1'; px)\",\n"
     "          P.ev(\"labelMargin(trendPlot, ['-0.00004'], 60, 'k'), labelMargin(trendPlot, ['0', '1'], 60, 'k')\"),\n"
     "          Math.ceil(8 * 7.2 + 10), 0);\n"
     "    check(\"Section 9.9: another key starts from its own labels (px)\",\n"
     "          P.ev(\"labelMargin(trendPlot, ['0', '1'], 60, 'k2')\"), 60, 0);\n"),
]

CONTRACT = [
    ("axes (time labelled on every other line, as at home); its points asked for are `scopePixels()`.\n\n"
     "## 10. Results computed by the engine: the results mapping\n",
     "axes (time labelled on every other line, as at home); its points asked for are `scopePixels()`.\n\n"
     "### 9.9 Plot areas that stay put\n\n"
     "The user's rule: a plot's axes and grid are drawn once and stay; the data streaming in does not move them. A plot\n"
     "area's left margin (and the right one of a second axis) holds its widest tick label (ui_audit.md, LCK-21, MTR-13,\n"
     "MAIN-17), and the labels change width as an automatic range follows the data (a minus sign, one digit more), which\n"
     "moved the plot area, its x axis and its grid sideways by a few pixels at such a draw: the user saw them \"dither\".\n"
     "So the margins of the plots that stream are kept: `labelMargin` (`plot.js`, and `lockin.js` its own) takes a key\n"
     "naming what the axis shows, and while the key stays the margin only grows. The keys: for the lock-in's strip chart,\n"
     "the quantity, the demodulators drawn, the unit, the scale chosen, the history (a new one after Clear) and home or\n"
     "zoomed; for its X-Y plot, the unit, the number of divisions, the history and home or zoomed; for the main page's\n"
     "scope, the unit, the vertical range chosen (or Auto) and home or zoomed; for the Meters trend, each axis's unit and\n"
     "home or zoomed; for the histogram, its quantity and scale, the unit and home or zoomed. A deliberate change (another\n"
     "quantity, unit or range, or Clear) gives another key, whose margin starts from its own labels. The x axes of the\n"
     "plots that stream were already fixed: their grid lines stand on the multiples of a step counted back from the newest\n"
     "frame, at the same places whatever the data. The FRA page's impulse plot, drawn once for each measurement, keeps\n"
     "the margin of its own labels. Checks: `lockin_units_check.js` (the strip chart keeps its margin when its labels get\n"
     "shorter; after Clear it follows them again), `page_logic_check.js` (a range chosen back gives its own margin again)\n"
     "and `meters_page_check.js` (`labelMargin` with and without a key).\n\n"
     "## 10. Results computed by the engine: the results mapping\n"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/fixed_plot_margins.py` | Plot areas that stay put: labelMargin (plot.js, lockin.js) keeps a plot's margin while a key naming what its axis shows stays, so that labels changing width as an automatic range follows the data no longer move the plot area, its x axis and grid; keys for the lock-in strip chart and X-Y plot, the main page's scope, the Meters trend and the histogram; three page checks; interfaces Section 9.9. Run from the repository root. | Historical |\n"
     "| `frontend_edits/layout_polish.py` |"),
]


def apply(path, reps):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for old, new in reps:
        if new in t:  # already applied (a new text may contain its old one)
            continue
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path}: found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("done:", path)


def main():
    apply(WEB / "plot.js", PLOT)
    apply(WEB / "lockin.js", LOCKIN)
    apply(WEB / "app.js", APP)
    apply(WEB / "histogram.js", HISTOGRAM)
    apply(WEB / "meters.js", METERS)
    apply(CHECKS / "lockin_units_check.js", LOCKIN_CHECK)
    apply(CHECKS / "page_logic_check.js", PAGE_LOGIC_CHECK)
    apply(CHECKS / "meters_page_check.js", METERS_CHECK)
    apply(Path("notes/framework/interfaces.md"), CONTRACT)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
