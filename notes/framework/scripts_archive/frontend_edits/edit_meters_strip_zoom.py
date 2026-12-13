"""Zooming the plots that stream on the Meters and Impedance pages, and the Meters histogram (interfaces.md, Section 9.8).
- meters.html: an empty heading above the trend's canvas, and the histogram's canvas in a column with an empty heading,
  for the zoom buttons.
- meters.js, the trend: its time streams, so its x view is kept in absolute time (the values' own times): while x is
  zoomed the view stays and the plot stops following, at Home it follows again; traceStrokes takes an end time, so that
  a view ending before the newest value neither draws nor ranges the values after it; a y zoom takes the second axis's
  same rows of pixels; the span list drops the x view, another pair of axis units the y views.
- histogram.js: zoom on the value axis and on the counts, density or distribution (linear or logarithmic); the range
  list, Fit and the units drop the x view, the Plot and scale lists the y view.
- impedance.js, the spot reading's strip chart: as the trend, its time in absolute seconds ending at the newest reading;
  the quantity list drops the y view, the span list the x view.
Usage: python edit_meters_strip_zoom.py <frontend/web folder>"""
import pathlib
import sys

web = pathlib.Path(sys.argv[1])


def edit(name, pairs):
    p = web / name
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, f"{name}: {n} matches for: {old[:80]!r}"
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{name} edited;", "CRLF" if crlf else "LF")


edit("meters.html", [
    (""".hist-main canvas { flex: 1; min-width: 0; min-height: 0; }""",
     """.hist-main canvas { flex: 1; min-width: 0; min-height: 0; }
/* the histogram's canvas under its heading (the zoom buttons, interfaces.md, Section 9.8) */
.hist-plot { flex: 1; min-width: 0; min-height: 0; display: flex; flex-direction: column; }"""),
    ("""                <div id="mt-tr-list" class="trend-list small"></div>
                <canvas id="mt-tr-plot"></canvas>""",
     """                <div id="mt-tr-list" class="trend-list small"></div>
                <div class="plot-head"></div>
                <canvas id="mt-tr-plot"></canvas>"""),
    ("""                <div class="hist-main">
                    <canvas id="mt-hist-plot"></canvas>""",
     """                <div class="hist-main">
                    <div class="hist-plot"><div class="plot-head"></div><canvas id="mt-hist-plot"></canvas></div>"""),
])

edit("meters.js", [
    ("""let trendPlot = null;""",
     """let trendPlot = null;
let trendZoom = null, trendUnits = null;  // the trend's zoom (Section 9.8) and the axis units it last drew"""),
    ("""function trendValue(tr, v) {
    const d = trendDrawn, a = d && d.axisOf.get(tr);
    if (!a || document.hidden || !trendBox.open) return;""",
     """function trendValue(tr, v) {
    const d = trendDrawn, a = d && d.axisOf.get(tr);
    if (!a || document.hidden || !trendBox.open) return;
    if (trendZoom && trendZoom.group.x) return;  // a zoomed time stops following: a new value lies outside it"""),
    ("""// the pass returns the lowest and highest value in the span, for the axes.
function traceStrokes(tr, t0, span, pw) {
    const d = tr.data, T = d.t, V = d.v, first = firstAt(T, t0, d.a, d.b);""",
     """// the pass returns the lowest and highest value in the span, for the axes. A span that ends before the newest value (a
// zoomed view, interfaces.md, Section 9.8) gives its end t1: the values after it are neither ranged nor drawn, but the
// first of them, so that the path reaches the edge.
function traceStrokes(tr, t0, span, pw, t1 = Infinity) {
    const d = tr.data, T = d.t, V = d.v, first = firstAt(T, t0, d.a, d.b);
    const stop = t1 === Infinity ? d.b : Math.min(d.b, firstAt(T, t1, first, d.b) + 1);"""),
    ("""    for (let i = Math.max(d.a, first - 1); i < d.b; i++) {
        const v = V[i];
        if (v !== v) {
            if (col === col) emit();
            col = NaN;
            pen = 1;
            continue;
        }
        if (i >= first) {""",
     """    for (let i = Math.max(d.a, first - 1); i < stop; i++) {
        const v = V[i];
        if (v !== v) {
            if (col === col) emit();
            col = NaN;
            pen = 1;
            continue;
        }
        if (i >= first && T[i] <= t1) {"""),
    ("""    const now = nowS(), span = trend.span, t0 = now - span;
    const axes = trendAxes().map(unit => ({unit, lo: Infinity, hi: -Infinity}));""",
     """    // The time drawn (Section 9.8): the trend's time streams, so its view is kept in absolute time; while x is zoomed
    // the view stays and the plot stops following, at Home it follows again. Another pair of axis units drops the y
    // views (the span list drops the x view).
    const now = nowS(), xView = trendZoom.group.x;
    const t0 = xView ? xView[0] : now - trend.span, span = xView ? xView[1] - xView[0] : trend.span;
    const t1 = xView ? xView[1] : Infinity;
    const axes = trendAxes().map(unit => ({unit, lo: Infinity, hi: -Infinity}));
    const unitsKey = axes.map(a => a.unit).join("|");
    if (trendUnits !== null && trendUnits !== unitsKey) trendZoom.reset("y");
    trendUnits = unitsKey;"""),
    ("""        const [lo, hi] = traceStrokes(tr, t0, span, pw);
        if (lo <= hi) {""",
     """        const [lo, hi] = traceStrokes(tr, t0, span, pw, t1);
        if (lo <= hi) {"""),
    ("""        return {lo, hi, step, scale: pre.scale, unit: pre.unit, Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    });""",
     """        return {lo, hi, step, scale: pre.scale, unit: pre.unit, Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    });
    // the view: the time above, and each axis's range unless zoomed (a zoomed axis takes a 1-2-5 step and the prefix
    // of its own range)
    const view = trendZoom.view({x: [now - trend.span, now], y: scales[0] ? [scales[0].lo, scales[0].hi] : [0, 1],
                                 y2: scales[1] ? [scales[1].lo, scales[1].hi] : undefined});
    const zoomedScale = (unit, [lo, hi]) => {
        const pre = CalUnits.prefix(Math.max(Math.abs(lo), Math.abs(hi)), unit);
        return {lo, hi, step: niceStep(hi - lo, 5), scale: pre.scale, unit: pre.unit,
                Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    };
    if (view.yZoomed && scales[0]) scales[0] = zoomedScale(axes[0].unit, view.y);
    if (view.y2Zoomed && scales[1]) scales[1] = zoomedScale(axes[1].unit, view.y2);"""),
    ("""        for (const tr of trend.traces) if (axisOf.get(tr)) traceStrokes(tr, t0, span, pw);""",
     """        for (const tr of trend.traces) if (axisOf.get(tr)) traceStrokes(tr, t0, span, pw, t1);"""),
    ("""    for (let u = -Math.floor(span / k / xs + 1e-9) * xs; u <= 1e-9; u += xs) P.gridX(X(now + u * k), fmt(u, xs));""",
     """    // the labels are the time before now, on the multiples of the step that fall in the time drawn
    for (let u = Math.ceil((t0 - now) / k / xs - 1e-9) * xs; u <= (t0 + span - now) / k + xs * 1e-9; u += xs)
        P.gridX(X(now + u * k), fmt(u, xs));"""),
    ("""    trendDrawn = {col: Math.floor(now / span * P.pw), span, axisOf, convOf};""",
     """    trendDrawn = {col: Math.floor(now / trend.span * P.pw), span: trend.span, axisOf, convOf};"""),
    ("""$("mt-tr-span").addEventListener("change", () => {
    trend.span = parseInt($("mt-tr-span").value, 10);""",
     """$("mt-tr-span").addEventListener("change", () => {
    trend.span = parseInt($("mt-tr-span").value, 10);
    trendZoom.reset("x");  // the span is the time axis's scale control: its view goes (Section 9.8)"""),
    ("""trendPlot = new Plot($("mt-tr-plot"), 16, () => requestDraw.now("trend"));  // at once after a resize""",
     """trendPlot = new Plot($("mt-tr-plot"), 16, () => requestDraw.now("trend"));  // at once after a resize
trendZoom = zoomButtons("mt-tr-plot", new Zoom(trendPlot, {onChange: scheduleTrend}));  // Section 9.8"""),
])

edit("histogram.js", [
    ("""    let seq = 0, frame = null, plot = null, channels = 0, yAuto = null;""",
     """    let seq = 0, frame = null, plot = null, channels = 0, yAuto = null;
    let zoom = null, xAxisKey = null, yAxisKey = null;  // the zoom (interfaces.md, Section 9.8) and what its axes showed"""),
    ("""        if (!plot) plot = new Plot($("mt-hist-plot"), 16, () => requestDraw.now("histogram"));""",
     """        if (!plot) {
            plot = new Plot($("mt-hist-plot"), 16, () => requestDraw.now("histogram"));
            zoom = zoomButtons("mt-hist-plot", new Zoom(plot, {onChange: schedule}));
        }"""),
    ("""        let Y, yticks = [], ylabel;
        const pre = CalUnits.prefix(Math.max(Math.abs(xlo), Math.abs(xhi)), ax.unit);""",
     """        // another unit or range on the value axis drops its view, another kind or scale of the vertical axis its own
        const xKey = ax.unit + "|" + $("mt-hist-span").value, yKey = show + "|" + (log ? "log" : "lin");
        if (xAxisKey !== null && xAxisKey !== xKey) zoom.reset("x");
        if (yAxisKey !== null && yAxisKey !== yKey) zoom.reset("y");
        xAxisKey = xKey;
        yAxisKey = yKey;
        const xView = zoom.group.x;
        if (xView) [xlo, xhi] = xView;
        let Y, yticks = [], ylabel, yHome;
        const pre = CalUnits.prefix(Math.max(Math.abs(xlo), Math.abs(xhi)), ax.unit);"""),
    ("""            Y = v => P.ph - (Math.log10(Math.max(v, 10 ** bottom)) - bottom) / (top - bottom) * P.ph;
            for (let e = bottom; e <= top; e++) yticks.push([10 ** e, pow10(e)]);
            ylabel = densUnit;""",
     """            Y = v => P.ph - (Math.log10(Math.max(v, 10 ** bottom)) - bottom) / (top - bottom) * P.ph;
            for (let e = bottom; e <= top; e++) yticks.push([10 ** e, pow10(e)]);
            ylabel = densUnit;
            yHome = [10 ** bottom, 10 ** top];"""),
    ("""            yAuto = {ymin: 0, ymax: top, step};
            Y = v => P.ph - v / top * P.ph;
            for (let v = 0; v <= top + step * 1e-6; v += step) yticks.push([v, fmt(v, step)]);
            ylabel = densUnit;
        }""",
     """            yAuto = {ymin: 0, ymax: top, step};
            Y = v => P.ph - v / top * P.ph;
            for (let v = 0; v <= top + step * 1e-6; v += step) yticks.push([v, fmt(v, step)]);
            ylabel = densUnit;
            yHome = [0, top];
        }
        // the view (Section 9.8): the value range and the vertical range above unless zoomed; a zoomed vertical axis
        // has a 1-2-5 step (linear) or the lines of logTicks, its decades labelled and the 2 and 5 only where a decade
        // is at least 54 px tall (Plot.roomY keeps labels 16 px apart)
        const view = zoom.view({x: [xlo, xhi], y: yHome, ylog: log});
        if (view.yZoomed) {
            const [a, b] = view.y;
            yticks = [];
            if (log) {
                const la = Math.log10(a), lb = Math.log10(b), roomy = P.ph / (lb - la) >= 54;
                Y = v => P.ph - (Math.log10(Math.max(v, a * 1e-3)) - la) / (lb - la) * P.ph;
                for (const v of logTicks(a, b)) {
                    const e = Math.floor(Math.log10(v) + 1e-10), lead = Math.round(v / 10 ** e);
                    yticks.push([v, lead === 1 ? pow10(e) : roomy || lb - la < 1 ? String(Number(v.toPrecision(3))) : null]);
                }
            } else {
                const t = linearTicks(a, b, 5);
                Y = v => P.ph - (v - a) / (b - a) * P.ph;
                for (const v of t.values) yticks.push([v, fmt(v, t.step)]);
            }
        }"""),
    ("""        P.m.l = labelMargin(P, yticks.map(t => t[1]), 60);""",
     """        P.m.l = labelMargin(P, yticks.map(t => t[1]).filter(t => t !== null), 60);"""),
])

edit("impedance.js", [
    ("""const stripPlot = new Plot($("strip"), 18, () => requestDraw("strip"), {boxedAxes: true});""",
     """const stripPlot = new Plot($("strip"), 18, () => requestDraw("strip"), {boxedAxes: true});
// The strip chart's zoom (interfaces.md, Section 9.8): its time streams, so its x view is kept in absolute time.
const stripZoom = zoomButtons("imp-strip", new Zoom(stripPlot, {onChange: () => requestDraw("strip")}));
let stripKey = null;  // the quantity the strip chart last drew"""),
    ("""    const key = $("strip-q").value;
    p.begin();
    const span = stripSpan();
    const pts = strip.filter(([t, m]) => Number.isFinite(m.now[key]) && t >= strip.at(-1)[0] - span)
        .map(([t, m]) => [t, m.now]);
    if (!pts.length) { p.frame("s", UNITS[key]); p.message("No reading yet"); return; }
    const now = pts.at(-1)[0];
    const x = t => p.pw * (1 - (now - t) / span);
    const dt = niceStep(span, 6);
    for (let s = 0; s <= span + 1e-9; s += dt) p.gridX(x(now - s), s === 0 ? "0" : "-" + s);
    const [ypos, unit] = linearAxis(p, pts.map(([, q]) => q[key]), UNITS[key]);""",
     """    const key = $("strip-q").value;
    p.begin();
    // The time drawn (Section 9.8): it streams, so it is kept in absolute time, ending at the newest reading of the
    // quantity; while x is zoomed the view stays and the chart stops following. Another quantity drops the y view (the
    // span list the x view).
    if (stripKey !== null && stripKey !== key) stripZoom.reset("y");
    stripKey = key;
    const span = stripSpan();
    let newest = null;
    for (let i = strip.length - 1; i >= 0 && newest === null; i--) if (Number.isFinite(strip[i][1].now[key])) newest = strip[i][0];
    if (newest === null) { p.frame("s", UNITS[key]); p.message("No reading yet"); return; }
    const [t0, t1] = stripZoom.group.x || [newest - span, newest];
    const pts = strip.filter(([t, m]) => Number.isFinite(m.now[key]) && t >= t0 && t <= t1).map(([t, m]) => [t, m.now]);
    if (!pts.length) { p.frame("s", UNITS[key]); p.message("No reading in the time shown"); return; }
    // the view: that time, and the range of the readings in it unless zoomed
    const yHome = linearHome(pts.map(([, q]) => q[key]), UNITS[key]);
    const view = stripZoom.view({x: [newest - span, newest], y: [yHome.lo, yHome.hi]});
    const [x0, x1] = view.x, w = x1 - x0;
    const x = t => p.pw * (t - x0) / w;
    const dt = niceStep(w, 6);
    // the labels are the seconds before the newest reading, on the multiples of the step in the time drawn
    for (let s = Math.ceil((x0 - newest) / dt - 1e-9) * dt; s <= x1 - newest + dt * 1e-9; s += dt)
        p.gridX(x(newest + s), fmt(s, dt));
    const [ypos, unit] = linearGrid(p, yHome, view.y, view.yZoomed, UNITS[key]);"""),
    ("""$("strip-span").addEventListener("change", () => requestDraw("strip"));""",
     """$("strip-span").addEventListener("change", () => { stripZoom.reset("x"); requestDraw("strip"); });  // its scale control"""),
])
