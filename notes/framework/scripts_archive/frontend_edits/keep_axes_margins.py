"""Plots that stream paint only their plot area at each draw, as the user asked to try ("drawn once and for good"):
with keepAxes, Plot.begin() paints the plot area alone, the tick labels and the units are recorded, and frame() paints
the margins again with them only when what they hold changed since the last frame (paintMargins); a stale line wider
than the plot area makes the next frame paint them again. The backdrop is laid over whole pixels to one pixel past the plot
area's far edges, where the grid's last lines lie, so that a frame comes out as a full repaint draws it. In plot.js and in lockin.js's own Plot; opted in: the
main page's scope and spectrum, the lock-in strip chart, the Meters trend (whose second axis's labels go through
marginText, before frame()). The main page check's texts() asks for a full repaint, and checks the mode; the
contract's Section 9.9; the archive index.
Each old text must occur once; files keep their line ends; a part whose new text is already there is skipped.
Run from the repository root:  python keep_axes_margins.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
WEB = Path("frontend/web")

KEEP_BEGIN = (
    "        this.outsideLast = this.outsideNow;  // the last frame drew into the margins besides them (stale)\n"
    "        this.outsideNow = false;\n"
    "        if (this.keepAxes) {\n"
    "            // only the plot area (interfaces.md, Section 9.9); the backdrop first over whole pixels from its near edges\n"
    "            // to one pixel past its far ones, where the grid's last lines lie, so that its anti-aliased edges and those\n"
    "            // lines come out as a full repaint gives them\n"
    "            this.marginOps = [];\n"
    "            this.marginLate = [];\n"
    "            this.framed = false;\n"
    "            const L = Math.floor(this.m.l), T = Math.floor(this.m.t);\n"
    "            c.fillStyle = this.backdrop;\n"
    "            c.fillRect(L, T, Math.ceil(this.m.l + this.pw) + 1 - L, Math.ceil(this.m.t + this.ph) + 1 - T);\n"
    "            c.fillStyle = cssVar(\"--plot\");\n"
    "            c.fillRect(this.m.l, this.m.t, this.pw, this.ph);\n"
    "            c.font = FONT;\n"
    "            return;\n"
    "        }\n")

MARGIN_METHODS = (
    "\n"
    "    // A text in a margin, as an operation [\"t\", text, x, y, align, baseline], in the secondary text colour.\n"
    "    marginDraw([, text, x, y, align, baseline]) {\n"
    "        const c = this.ctx;\n"
    "        c.font = FONT;\n"
    "        c.fillStyle = cssVar(\"--text2\");\n"
    "        c.textAlign = align; c.textBaseline = baseline;\n"
    "        c.fillText(text, x, y);\n"
    "    }\n"
    "\n"
    "    // A text in a margin, such as a second axis's labels: kept with the margins under keepAxes, else drawn at once.\n"
    "    marginText(text, x, y, align, baseline) {\n"
    "        const op = [\"t\", text, x, y, align, baseline];\n"
    "        if (this.keepAxes) this.marginOps.push(op); else this.marginDraw(op);\n"
    "    }\n"
    "\n"
    "    // keepAxes (interfaces.md, Section 9.9): the margins painted again, with the labels and units recorded since\n"
    "    // begin(), only when what they hold differs from the last frame painted into this canvas (its size, margins and\n"
    "    // colours, the texts and their places), or when the last frame drew into them besides (a stale line wider than the\n"
    "    // plot area); otherwise they stay as painted. A text drawn twice on an opaque canvas would thicken, so the texts are\n"
    "    // drawn only with their margins.\n"
    "    paintMargins(units) {\n"
    "        const c = this.ctx, ops = this.marginOps.concat(units);\n"
    "        const sig = [this.w, this.h, this.dpr, this.m.l, this.m.r, this.m.t, this.m.b, this.backdrop, cssVar(\"--text2\"),\n"
    "                     ...ops.map(op => op.join(\"\\u0001\"))].join(\"\\u0002\");\n"
    "        if (sig !== this.marginSig || c !== this.marginCtx || this.outsideLast) {\n"
    "            const L = Math.floor(this.m.l), T = Math.floor(this.m.t);\n"
    "            // from one pixel past the plot area's far edges: that band is begin()'s, with the grid's last lines\n"
    "            const R = Math.ceil(this.m.l + this.pw) + 1, B = Math.ceil(this.m.t + this.ph) + 1;\n"
    "            c.fillStyle = this.backdrop;\n"
    "            c.fillRect(0, 0, this.w, T);\n"
    "            c.fillRect(0, B, this.w, this.h - B);\n"
    "            c.fillRect(0, T, L, B - T);\n"
    "            c.fillRect(R, T, this.w - R, B - T);\n"
    "            for (const op of ops) this.marginDraw(op);\n"
    "            this.marginSig = sig;\n"
    "            this.marginCtx = c;\n"
    "        }\n"
    "        this.framed = true;\n"
    "        for (const draw of this.marginLate) draw();\n"
    "    }\n")

PLOT = [
    ("    constructor(canvas, marginRight, onResize, {boxedAxes = false} = {}) {\n"
     "        this.canvas = canvas;\n"
     "        this.ctx = canvas.getContext(\"2d\", {alpha: false});\n"
     "        this.boxedAxes = boxedAxes;\n",
     "    // keepAxes (interfaces.md, Section 9.9): a plot that streams paints only its plot area at each draw; its margins,\n"
     "    // with the tick labels and the units, are painted again by frame() only when what they hold changed.\n"
     "    constructor(canvas, marginRight, onResize, {boxedAxes = false, keepAxes = false} = {}) {\n"
     "        this.canvas = canvas;\n"
     "        this.ctx = canvas.getContext(\"2d\", {alpha: false});\n"
     "        this.boxedAxes = boxedAxes;\n"
     "        this.keepAxes = keepAxes;\n"
     "        this.marginSig = null;  // what the margins hold as painted last (paintMargins)\n"
     "        this.outsideNow = this.outsideLast = false;\n"),
    ("        this.ctx.fillRect(0, 0, this.w, this.h);\n    }\n\n"
     "    get pw() { return Math.max(1, this.w - this.m.l - this.m.r); }\n"
     "    get ph() { return Math.max(1, this.h - this.m.t - this.m.b); }\n"
     "    get visible()",
     "        this.ctx.fillRect(0, 0, this.w, this.h);\n"
     "        this.marginSig = null;  // the margins emptied with it\n    }\n\n"
     "    get pw() { return Math.max(1, this.w - this.m.l - this.m.r); }\n"
     "    get ph() { return Math.max(1, this.h - this.m.t - this.m.b); }\n"
     "    get visible()"),
    ("        this.legendRight = undefined;  // a mini legend's right edge, where one is drawn (the main page's plotLegend)\n"
     "        c.fillStyle = this.backdrop;  // the canvas is opaque: the colour behind it instead of clearing\n",
     "        this.legendRight = undefined;  // a mini legend's right edge, where one is drawn (the main page's plotLegend)\n"
     + KEEP_BEGIN +
     "        c.fillStyle = this.backdrop;  // the canvas is opaque: the colour behind it instead of clearing\n"),
    ("        if (label !== null && this.roomX(X, label)) {\n"
     "            c.fillStyle = cssVar(\"--text2\");\n",
     "        if (label !== null && this.roomX(X, label)) {\n"
     "            if (this.keepAxes) { this.marginOps.push([\"t\", label, X, this.m.t + this.ph + 6, \"center\", \"top\"]); return; }\n"
     "            c.fillStyle = cssVar(\"--text2\");\n"),
    ("        if (label !== null && this.roomY(Y)) {\n"
     "            c.fillStyle = cssVar(\"--text2\");\n",
     "        if (label !== null && this.roomY(Y)) {\n"
     "            if (this.keepAxes) { this.marginOps.push([\"t\", label, this.m.l - 6, Y, \"right\", \"middle\"]); return; }\n"
     "            c.fillStyle = cssVar(\"--text2\");\n"),
    ("        c.strokeRect(this.m.l + 0.5, this.m.t + 0.5, width - 1, height - 1);\n"
     "        c.fillStyle = cssVar(\"--text2\");\n"
     "        // the y unit above the plot area at the axis, where no tick label can reach it (the lock-in page's layout)\n"
     "        c.textAlign = \"left\"; c.textBaseline = \"bottom\";\n"
     "        c.fillText(yUnit, this.m.l, this.m.t - 5);\n"
     "        c.textAlign = \"right\"; c.textBaseline = \"top\";  // the x unit below the tick labels, as before\n"
     "        c.fillText(xUnit, this.m.l + this.pw, this.m.t + this.ph + 18);\n"
     "        if (this.zoom && this.zoom.zoomed) this.zoomedMark();\n"
     "    }\n",
     "        c.strokeRect(this.m.l + 0.5, this.m.t + 0.5, width - 1, height - 1);\n"
     "        // the y unit above the plot area at the axis, where no tick label can reach it (the lock-in page's layout); the\n"
     "        // x unit below the tick labels, as before\n"
     "        const units = [[\"t\", yUnit, this.m.l, this.m.t - 5, \"left\", \"bottom\"],\n"
     "                       [\"t\", xUnit, this.m.l + this.pw, this.m.t + this.ph + 18, \"right\", \"top\"]];\n"
     "        if (this.keepAxes) this.paintMargins(units);\n"
     "        else for (const op of units) this.marginDraw(op);\n"
     "        if (this.zoom && this.zoom.zoomed) this.zoomedMark();\n"
     "    }\n" + MARGIN_METHODS),
    ("        const x = this.m.l + this.pw / 2;\n"
     "        c.fillStyle = cssVar(\"--plot\");\n"
     "        c.fillRect(x - w / 2, this.m.t + 2, w, 18);\n"
     "        c.fillStyle = cssVar(\"--error\");\n"
     "        c.textAlign = \"center\"; c.textBaseline = \"top\";\n"
     "        c.fillText(text, x, this.m.t + 5);\n"
     "    }\n",
     "        const x = this.m.l + this.pw / 2;\n"
     "        const draw = () => {\n"
     "            c.font = FONT;\n"
     "            c.fillStyle = cssVar(\"--plot\");\n"
     "            c.fillRect(x - w / 2, this.m.t + 2, w, 18);\n"
     "            c.fillStyle = cssVar(\"--error\");\n"
     "            c.textAlign = \"center\"; c.textBaseline = \"top\";\n"
     "            c.fillText(text, x, this.m.t + 5);\n"
     "        };\n"
     "        // keepAxes: a line wider than the plot area reaches into the margins, which the next frame paints again;\n"
     "        // before frame() it waits until the margins are painted (paintMargins)\n"
     "        if (this.keepAxes && w > this.pw) {\n"
     "            this.outsideNow = true;\n"
     "            if (!this.framed) { this.marginLate.push(draw); return; }\n"
     "        }\n"
     "        draw();\n"
     "    }\n"),
]

LOCKIN = [
    ("    constructor(canvas, marginRight, name) {\n"
     "        this.canvas = canvas;\n"
     "        this.name = name;  // its name for requestDraw\n",
     "    // keepAxes: only the plot area painted at each draw, the margins only when what they hold changed (plot.js, Plot;\n"
     "    // interfaces.md, Section 9.9)\n"
     "    constructor(canvas, marginRight, name, {keepAxes = false} = {}) {\n"
     "        this.canvas = canvas;\n"
     "        this.name = name;  // its name for requestDraw\n"
     "        this.keepAxes = keepAxes;\n"
     "        this.marginSig = null;  // what the margins hold as painted last (paintMargins)\n"
     "        this.outsideNow = this.outsideLast = false;\n"),
    ("        this.ctx.fillStyle = this.backdrop;  // a new size empties the canvas, black when opaque: never shown so\n"
     "        this.ctx.fillRect(0, 0, this.w, this.h);\n    }\n",
     "        this.ctx.fillStyle = this.backdrop;  // a new size empties the canvas, black when opaque: never shown so\n"
     "        this.ctx.fillRect(0, 0, this.w, this.h);\n"
     "        this.marginSig = null;  // the margins emptied with it\n    }\n"),
    ("        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)\n"
     "        c.fillStyle = this.backdrop;  // the canvas is opaque: the colour behind it instead of clearing\n",
     "        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)\n"
     + KEEP_BEGIN +
     "        c.fillStyle = this.backdrop;  // the canvas is opaque: the colour behind it instead of clearing\n"),
    ("        if (!this.roomX(X, label)) return;\n",
     "        if (!this.roomX(X, label)) return;\n"
     "        if (this.keepAxes) { this.marginOps.push([\"t\", label, X, this.m.t + this.ph + 6, \"center\", \"top\"]); return; }\n"),
    ("        if (!this.roomY(Y)) return;\n",
     "        if (!this.roomY(Y)) return;\n"
     "        if (this.keepAxes) { this.marginOps.push([\"t\", label, this.m.l - 6, Y, \"right\", \"middle\"]); return; }\n"),
    ("        c.strokeRect(this.m.l + 0.5, this.m.t + 0.5, this.pw - 1, this.ph - 1);\n"
     "        c.fillStyle = cssVar(\"--text2\"); c.textAlign = \"left\"; c.textBaseline = \"top\";\n"
     "        c.fillText(yUnit, this.m.l, 4);\n"
     "        c.textAlign = \"right\";\n"
     "        c.fillText(xUnit, this.m.l + this.pw, this.m.t + this.ph + 18);\n"
     "    }\n",
     "        c.strokeRect(this.m.l + 0.5, this.m.t + 0.5, this.pw - 1, this.ph - 1);\n"
     "        const units = [[\"t\", yUnit, this.m.l, 4, \"left\", \"top\"],\n"
     "                       [\"t\", xUnit, this.m.l + this.pw, this.m.t + this.ph + 18, \"right\", \"top\"]];\n"
     "        if (this.keepAxes) this.paintMargins(units);\n"
     "        else for (const op of units) this.marginDraw(op);\n"
     "    }\n" + MARGIN_METHODS),
    ("        const x = Math.min(Math.max(this.m.l + this.pw / 2, w / 2 + 2), this.w - w / 2 - 2);\n"
     "        c.fillStyle = cssVar(\"--plot\");\n"
     "        c.fillRect(x - w / 2, this.m.t + 2, w, 18);\n"
     "        c.fillStyle = cssVar(\"--error\");\n"
     "        c.textAlign = \"center\"; c.textBaseline = \"top\";\n"
     "        c.fillText(text, x, this.m.t + 5);\n"
     "    }\n",
     "        const x = Math.min(Math.max(this.m.l + this.pw / 2, w / 2 + 2), this.w - w / 2 - 2);\n"
     "        const draw = () => {\n"
     "            c.font = FONT;\n"
     "            c.fillStyle = cssVar(\"--plot\");\n"
     "            c.fillRect(x - w / 2, this.m.t + 2, w, 18);\n"
     "            c.fillStyle = cssVar(\"--error\");\n"
     "            c.textAlign = \"center\"; c.textBaseline = \"top\";\n"
     "            c.fillText(text, x, this.m.t + 5);\n"
     "        };\n"
     "        // keepAxes: a line beyond the plot area reaches into the margins, which the next frame paints again; before\n"
     "        // frame() it waits until the margins are painted (paintMargins)\n"
     "        if (this.keepAxes && (x - w / 2 < this.m.l || x + w / 2 > this.m.l + this.pw)) {\n"
     "            this.outsideNow = true;\n"
     "            if (!this.framed) { this.marginLate.push(draw); return; }\n"
     "        }\n"
     "        draw();\n"
     "    }\n"),
    ("const strip = new Plot($(\"li-strip\"), 14, \"strip\");\n",
     "const strip = new Plot($(\"li-strip\"), 14, \"strip\", {keepAxes: true});  // it streams: its margins kept (Section 9.9)\n"),
]

APP = [
    ("const scopePlot = new Plot($(\"scope\"), 14, () => onResize(\"scope\"));\n"
     "const specPlot = new Plot($(\"spectrum\"), 70, () => onResize(\"spectrum\"));\n",
     "// the two plots that stream paint only their plot areas while their axes stay (keepAxes; interfaces.md, Section 9.9)\n"
     "const scopePlot = new Plot($(\"scope\"), 14, () => onResize(\"scope\"), {keepAxes: true});\n"
     "const specPlot = new Plot($(\"spectrum\"), 70, () => onResize(\"spectrum\"), {keepAxes: true});\n"),
]

METERS = [
    ("trendPlot = new Plot($(\"mt-tr-plot\"), 16, () => requestDraw.now(\"trend\"));  // at once after a resize\n",
     "trendPlot = new Plot($(\"mt-tr-plot\"), 16, () => requestDraw.now(\"trend\"),  // at once after a resize\n"
     "                     {keepAxes: true});  // it streams: only its plot area painted while its axes stay (Section 9.9)\n"),
    ("    if (scales[0]) for (const v of ticks(scales[0])) P.gridY(scales[0].Y(v), tickText(scales[0], v));\n"
     "    P.frame(k === 60 ? \"min\" : timeAxis.unit, scales[0] ? scales[0].unit : axes.length ? axes[0].unit : \"\");\n"
     "    if (scales[1]) {\n"
     "        c.fillStyle = cssVar(\"--text2\");\n"
     "        c.textAlign = \"left\";\n"
     "        c.textBaseline = \"middle\";\n"
     "        for (const v of ticks(scales[1])) c.fillText(tickText(scales[1], v), P.m.l + P.pw + 6, P.m.t + scales[1].Y(v));\n"
     "        c.textBaseline = \"bottom\";\n"
     "        c.textAlign = \"right\";\n"
     "        c.fillText(scales[1].unit, P.m.l + P.pw, P.m.t - 5);\n"
     "    }\n",
     "    if (scales[0]) for (const v of ticks(scales[0])) P.gridY(scales[0].Y(v), tickText(scales[0], v));\n"
     "    // the second axis's labels and unit in the right margin, painted with the margins (plot.js, marginText)\n"
     "    if (scales[1]) {\n"
     "        for (const v of ticks(scales[1]))\n"
     "            P.marginText(tickText(scales[1], v), P.m.l + P.pw + 6, P.m.t + scales[1].Y(v), \"left\", \"middle\");\n"
     "        P.marginText(scales[1].unit, P.m.l + P.pw, P.m.t - 5, \"right\", \"bottom\");\n"
     "    }\n"
     "    P.frame(k === 60 ? \"min\" : timeAxis.unit, scales[0] ? scales[0].unit : axes.length ? axes[0].unit : \"\");\n"),
]

PAGE_LOGIC_CHECK = [
    ("const texts = plot => { run(plot + \".ctx\").texts = []; sandbox.requestDraw(); return run(plot + \".ctx\").texts || []; };\n",
     "// what a plot draws, all of it: its margins painted again (keepAxes paints them only when they change; Section 9.9)\n"
     "const texts = plot => {\n"
     "    run(plot + \".ctx\").texts = [];\n"
     "    run(plot + \".marginSig = null\");\n"
     "    sandbox.requestDraw();\n"
     "    return run(plot + \".ctx\").texts || [];\n"
     "};\n"),
    ("check(\"MAIN-17 (d) and Section 9.9: back at +-1 FS, a range chosen, the margin follows its labels again (px)\",\n"
     "      run(\"scopePlot.m.l\"), 60, 0);\n",
     "check(\"MAIN-17 (d) and Section 9.9: back at +-1 FS, a range chosen, the margin follows its labels again (px)\",\n"
     "      run(\"scopePlot.m.l\"), 60, 0);\n"
     "// Section 9.9, keepAxes: drawn again with its axes unchanged, the scope paints its plot area alone (no tick label and\n"
     "// no unit, the texts of the margins); with its margins' record reset (as after a resize) it paints them again\n"
     "for (const [name, word] of [[\"scopePlot\", \"scope\"], [\"specPlot\", \"spectrum\"]]) {\n"
     "    const all = texts(name).filter(t => /^[-\\u2212]?\\d/.test(t));\n"
     "    run(name + \".ctx\").texts = [];\n"
     "    sandbox.requestDraw();\n"
     "    const again = (run(name + \".ctx\").texts || []).filter(t => /^[-\\u2212]?\\d/.test(t));\n"
     "    check(`Section 9.9: the ${word} drawn in full has its tick labels (count)`, all.length > 3 ? 1 : 0, 1, 0);\n"
     "    check(`Section 9.9: drawn again with the same axes, the ${word} draws no tick label (count)`, again.length, 0, 0);\n"
     "    check(`Section 9.9: after its margins' record is reset the ${word} draws them all again (count)`,\n"
     "          texts(name).filter(t => /^[-\\u2212]?\\d/.test(t)).length, all.length, 0);\n"
     "}\n"),
]

CONTRACT = [
    ("shorter; after Clear it follows them again), `page_logic_check.js` (a range chosen back gives its own margin again)\n"
     "and `meters_page_check.js` (`labelMargin` with and without a key).\n",
     "shorter; after Clear it follows them again), `page_logic_check.js` (a range chosen back gives its own margin again)\n"
     "and `meters_page_check.js` (`labelMargin` with and without a key).\n\n"
     "With the plot area fixed, a plot that streams need not paint its axes at every frame. A `Plot` made with\n"
     "`keepAxes` (in `plot.js` and in `lockin.js`'s own) paints only its plot area in `begin()`, its background, and then\n"
     "the grid lines and traces the page draws into it; the tick labels, the units and a second axis's labels\n"
     "(`marginText`) are recorded, and `frame()` paints the margins again with them only when what they hold differs\n"
     "from the last frame painted into the canvas (its size, margins and colours, the texts and their places), after a\n"
     "resize, or when the last frame drew into them besides (a stale line wider than the plot area, which then waits for\n"
     "the margins to be painted). The backdrop is laid over whole pixels from the plot area's near edges to one pixel past\n"
     "its far ones, where the grid's last lines lie, so that a frame comes out pixel for pixel as a full repaint draws it\n"
     "(`keep_axes_bench.py`, below), and no text is drawn twice, which would thicken it on an opaque canvas. Opted in: the main page's scope and spectrum, the lock-in's strip chart and the\n"
     "Meters trend, the plots that redraw many times a second; every other plot paints whole, as before.\n"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/keep_axes_margins.py` | Plots that stream paint only their plot area at each draw (keepAxes in plot.js and lockin.js): the margins with the tick labels and units repainted only when what they hold changed, pixel for pixel as a full repaint; opted in: the main scope and spectrum, the lock-in strip chart, the Meters trend (its second axis through marginText); interfaces Section 9.9. Run from the repository root. | Historical |\n"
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
    apply(WEB / "meters.js", METERS)
    apply(Path("frontend/checks/page_logic_check.js"), PAGE_LOGIC_CHECK)
    apply(Path("notes/framework/interfaces.md"), CONTRACT)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
