"""Zooming the main page's scope and spectrum (interfaces.md, Section 9.8, "The scope and the spectrum"), with the user's
choices: more points asked for while the scope's time is zoomed, persistence sharp in level and cropped in time.
- plot.js: Plot.begin forgets the legend's right edge; zoomedMark sits just right of a mini legend where one is drawn.
- app.js: plotLegend records its right edge; the scope's and the spectrum's zooms and buttons; scopePixels asks for
  more points while x is zoomed (at most the trace's samples and 32768); drawScope draws over its view (scopeMap and
  lastScopeY from it, so the cursor, the trigger's lines and the persistence picture's level range follow); drawSpectrum
  over its view (specMap from it, the octave bands computed as at home); the scale controls and the units drop their
  axis's view; the trigger's drag and its pointer shape wait while Zoom is on; the crosshair waits during a drag.
Usage: python edit_scope_spectrum_zoom.py <frontend/web folder>"""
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


edit("plot.js", [
    ("""        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)""",
     """        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)
        this.legendRight = undefined;  // a mini legend's right edge, where one is drawn (the main page's plotLegend)"""),
    ("""    zoomedMark() {
        const c = this.ctx, text = "zoomed";
        c.font = FONT;
        const tm = c.measureText(text), w = (tm && tm.width ? tm.width : 7 * text.length) + 12;
        c.fillStyle = cssVar("--plot");
        c.fillRect(this.m.l + 4, this.m.t + 2, w, 18);
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(text, this.m.l + 10, this.m.t + 5);
    }""",
     """    zoomedMark() {
        const c = this.ctx, text = "zoomed";
        c.font = FONT;
        const tm = c.measureText(text), w = (tm && tm.width ? tm.width : 7 * text.length) + 12;
        // at the top left of the plot area, or just right of a mini legend there (interfaces.md, Section 9.8)
        const x = Math.max(this.m.l + 4, this.legendRight === undefined ? 0 : this.legendRight + 8);
        c.fillStyle = cssVar("--plot");
        c.fillRect(x, this.m.t + 2, w, 18);
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(text, x + 6, this.m.t + 5);
    }"""),
])

edit("app.js", [
    ("""function plotLegend(P, entries) {
    const c = P.ctx;
    c.font = FONT;
    c.textAlign = "left";
    c.textBaseline = "top";
    entries.forEach(([text, colour], k) => {
        c.fillStyle = cssVar(colour);
        c.fillText(text, P.m.l + 8, P.m.t + 6 + 16 * k);
    });
}""",
     """function plotLegend(P, entries) {
    const c = P.ctx;
    c.font = FONT;
    c.textAlign = "left";
    c.textBaseline = "top";
    let widest = 0;
    entries.forEach(([text, colour], k) => {
        c.fillStyle = cssVar(colour);
        c.fillText(text, P.m.l + 8, P.m.t + 6 + 16 * k);
        const tm = c.measureText(text);
        widest = Math.max(widest, tm && tm.width ? tm.width : 7 * text.length);
    });
    if (entries.length) P.legendRight = P.m.l + 8 + widest;  // "zoomed" goes right of it (plot.js, zoomedMark)
}"""),
    ("""corrPlot.m.l = sliceRowPlot.m.l = sliceBinPlot.m.l = 48;
""",
     """corrPlot.m.l = sliceRowPlot.m.l = sliceBinPlot.m.l = 48;
// The scope's and the spectrum's zooms (interfaces.md, Section 9.8, "The scope and the spectrum"): views of what the
// plots receive; a zoom of the scope's time asks for more points (scopePixels).
const scopeZoom = zoomButtons("scope", new Zoom(scopePlot, {onChange: scopeZoomed}));
const specZoom = zoomButtons("spectrum", new Zoom(specPlot, {onChange: () => requestDraw("spectrum")}));
let scopeYKey = null, specXLog = null, specYKey = null;  // what their axes showed when last drawn
function scopeZoomed() {
    requestDraw("scope");
    if (synced && scopePixels() !== sentScopePixels) sendScope();  // more points, or the plot's width again at Home
}
"""),
    ("""const scopePixels = () => Math.max(100, Math.round(scopePlot.pw * (window.devicePixelRatio || 1)));""",
     """// The points asked for: the plot's width in device pixels, and while the time is zoomed that times the span over the
// view's width, at most the trace's own samples and 32768, so that the part shown keeps a point (or a minimum-maximum
// pair) per pixel (interfaces.md, Section 9.8; the user's choice).
const scopePixels = () => {
    const base = Math.max(100, Math.round(scopePlot.pw * (window.devicePixelRatio || 1))), x = scopeZoom.group.x;
    if (!x) return base;
    const span = parseFloat($("span").value), samples = Math.ceil(span * inputRate());
    return Math.max(base, Math.min(32768, samples, Math.round(base * span / (x[1] - x[0]))));
};"""),
    # the scope over its view
    ("""    const {ymin, ymax} = scopeYBounds(scopeFrame);
    const yp = scopeAxisPrefix(ymin, ymax);  // the axis's labels in mV for a range of +-2 mV
    const ystep = (ymax - ymin) / 8;
    const tick = yTickText(ymin, ystep, yp.scale);
    const yLabels = Array.from({length: 9}, (_, i) => i % 2 === 0 ? tick(i) : null);
    // the left margin holds the widest label, at least the usual 60 px ("-0.00010" is wider; MAIN-17 (d))
    P.m.l = labelMargin(P, yLabels, 60);
    P.begin();
    lastScopeY = {ymin, ymax};
    levelSteps();
    const span = parseFloat($("span").value);""",
     """    const home = scopeYBounds(scopeFrame);
    const spanHome = parseFloat($("span").value), x0Home = -parseFloat($("tpos").value) * spanHome;
    // The view (Section 9.8): the time from the trigger over the span and the vertical range unless zoomed; another
    // unit on the axis drops the y view (the scale controls drop their axis's view). The cursor, the trigger's lines
    // and the persistence picture's level range follow the axes as drawn (scopeMap, lastScopeY).
    const yKey = sharedUnit(scopeUnitRows());
    if (scopeYKey !== null && scopeYKey !== yKey) scopeZoom.reset("y");
    scopeYKey = yKey;
    const view = scopeZoom.view({x: [x0Home, x0Home + spanHome], y: [home.ymin, home.ymax]});
    const [ymin, ymax] = view.y;
    const yp = scopeAxisPrefix(ymin, ymax);  // the axis's labels in mV for a range of +-2 mV
    let yValues, yLabels;
    if (view.yZoomed) {  // a 1-2-5 step over the view, every line labelled
        const t = linearTicks(ymin, ymax, 8);
        yValues = t.values;
        yLabels = t.values.map(v => fmt(v / yp.scale, t.step / yp.scale));
    } else {
        const ystep = (ymax - ymin) / 8;
        const tick = yTickText(ymin, ystep, yp.scale);
        yValues = Array.from({length: 9}, (_, i) => ymin + i * ystep);
        yLabels = Array.from({length: 9}, (_, i) => i % 2 === 0 ? tick(i) : null);
    }
    // the left margin holds the widest label, at least the usual 60 px ("-0.00010" is wider; MAIN-17 (d))
    P.m.l = labelMargin(P, yLabels, 60);
    P.begin();
    lastScopeY = {ymin, ymax};
    levelSteps();
    const span = view.x[1] - view.x[0];"""),
    ("""    const x0 = -parseFloat($("tpos").value) * span;
    const timeAxis = Engineering.time(span), xs = 1 / timeAxis.scale, xUnit = timeAxis.unit;""",
     """    const x0 = view.x[0];
    const timeAxis = Engineering.time(span), xs = 1 / timeAxis.scale, xUnit = timeAxis.unit;"""),
    ("""    const tenth = span / 10;
    for (let k = Math.ceil(x0 / tenth - 1e-9); k <= Math.floor((x0 + span) / tenth + 1e-9); k++)
        P.gridX(X(k * tenth), k % 2 === 0 ? fmt(k * tenth * xs, tenth * xs) : null);
    for (let i = 0; i <= 8; i++) P.gridY(Y(ymin + i * ystep), yLabels[i]);""",
     """    const tenth = view.xZoomed ? niceStep(span, 10) : span / 10;  // zoomed: a 1-2-5 step, labelled every other line
    for (let k = Math.ceil(x0 / tenth - 1e-9); k <= Math.floor((x0 + span) / tenth + 1e-9); k++)
        P.gridX(X(k * tenth), k % 2 === 0 ? fmt(k * tenth * xs, tenth * xs) : null);
    for (let i = 0; i < yValues.length; i++) P.gridY(Y(yValues[i]), yLabels[i]);"""),
    # the spectrum over its view
    ("""    const ax = freqAxis(rate, specFrame ? specFrame.dx : rate / 8192);
    const sc = specScale(), top = sc.top + Number($("ytop").value), bottom = sc.top + Number($("ybottom").value);
    specMap = {ax, top, bottom, rows: sc.rows};
    const X = f => ax.frac(f) * P.pw;
    const Y = db => (top - db) / (top - bottom) * P.ph;
    frequencyGrid(P, ax);
    const dy = (top - bottom) > 100 ? 20 : 10;
    for (let db = top; db >= bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));""",
     """    const axHome = freqAxis(rate, specFrame ? specFrame.dx : rate / 8192);
    const sc = specScale(), topHome = sc.top + Number($("ytop").value), bottomHome = sc.top + Number($("ybottom").value);
    // The view (Section 9.8): the frequency axis and Top to Bottom unless zoomed; another kind of axis drops the x
    // view, another unit the y view (the lists From and To, Top and Bottom drop their axis's view). The cursor, the
    // traces, the octave bands and the band power's shading follow the axis as drawn (specMap).
    const yKey = sharedUnit(sc.rows);
    if (specXLog !== null && specXLog !== axHome.log) specZoom.reset("x");
    if (specYKey !== null && specYKey !== yKey) specZoom.reset("y");
    specXLog = axHome.log;
    specYKey = yKey;
    const view = specZoom.view({x: [axHome.fmin, axHome.fmax], xlog: axHome.log, y: [bottomHome, topHome]});
    const ax = view.xZoomed ? {...axHome, fmin: view.x[0], fmax: view.x[1],
                                frac: f => axisFraction(view.x, axHome.log, f), at: u => axisValue(view.x, axHome.log, u)}
        : axHome;
    const [bottom, top] = view.y;
    specMap = {ax, top, bottom, rows: sc.rows};
    const X = f => ax.frac(f) * P.pw;
    const Y = db => (top - db) / (top - bottom) * P.ph;
    if (view.xZoomed) zoomFrequencyGrid(P, view.x, axHome.log); else frequencyGrid(P, ax);
    if (view.yZoomed) {
        const t = linearTicks(bottom, top, 6);
        for (const v of t.values) P.gridY(Y(v), fmt(v, t.step));
    } else {
        const dy = (top - bottom) > 100 ? 20 : 10;
        for (let db = top; db >= bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    }"""),
    ("""                const bands = octaveBands(f, d, enbw, b, ax.fmin);""",
     """                const bands = octaveBands(f, d, enbw, b, axHome.fmin);  // the bands of the whole axis, drawn in the view"""),
    # the scale controls drop their axis's view
    ("""$("vrange").addEventListener("change", requestDraw);""",
     """$("vrange").addEventListener("change", () => { scopeZoom.reset("y"); requestDraw(); });  // its scale control (Section 9.8)
$("span").addEventListener("change", () => scopeZoom.reset("x"));  // the time span: the x view goes"""),
    ("""["xaxis", "f-lo", "f-hi"].forEach(id => $(id).addEventListener("change", requestDraw));""",
     """["xaxis", "f-lo", "f-hi"].forEach(id => $(id).addEventListener("change", () => { specZoom.reset("x"); requestDraw(); }));
["ytop", "ybottom"].forEach(id => $(id).addEventListener("change", () => specZoom.reset("y")));  // Top and Bottom"""),
    # the trigger's drag waits while Zoom is on
    ("""scopePlot.canvas.addEventListener("pointerdown", e => {
    if (e.button !== undefined && e.button !== 0) return;
    if (!scopeTriggerDraggable()) return;""",
     """scopePlot.canvas.addEventListener("pointerdown", e => {
    if (e.button !== undefined && e.button !== 0) return;
    if (!scopeTriggerDraggable() || scopeZoom.active) return;  // Zoom on: the rectangle, not the trigger (Section 9.8)"""),
    ("""    if (!scopeTriggerDraggable() || !scopePointerInPlot(pt)) {
        scopePlot.canvas.style.cursor = "";
        return;
    }""",
     """    if (scopeZoom.active) return;  // the crosshair pointer of Zoom stays
    if (!scopeTriggerDraggable() || !scopePointerInPlot(pt)) {
        scopePlot.canvas.style.cursor = "";
        return;
    }"""),
    ("""    P.canvas.addEventListener("pointermove", e => {
        const r = P.canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;""",
     """    P.canvas.addEventListener("pointermove", e => {
        if (P.zoom && P.zoom.drag) return;  // a zoom's rectangle being dragged: the crosshair waits
        const r = P.canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;"""),
])
