"""The main page's plots that zoom (interfaces.md, Section 9.8): the cross box's correlation against lag, and the
spectrogram's two slices.
- index.html: an empty heading (.plot-head) above the correlation and above each slice, for the zoom buttons; each slice
  in a column of its own. style.css: the slices' columns.
- plot.js: zoomFrequencyGrid(P, range, log), the grid of a zoomed frequency axis along x, logarithmic or linear.
- app.js: the correlation zooms on its own (the Lag range drops its x view, another cross form its y view); the row
  slice on frequency and level (another frequency axis kind drops x, another level unit drops y); the bin slice's time
  streams, so it is kept in absolute time (sg.total, the rows since the spectrogram's ring was last reset, times the
  row interval) ending at the newest row: an x zoom stops it following, and the ring's reset drops that view.
Usage: python edit_main_zoom.py <frontend/web folder>"""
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


edit("index.html", [
    ("""                <div class="slices"><canvas id="sg-slice-row"></canvas><canvas id="sg-slice-bin"></canvas></div>""",
     """                <div class="slices">
                    <div class="slice"><div class="plot-head"></div><canvas id="sg-slice-row"></canvas></div>
                    <div class="slice"><div class="plot-head"></div><canvas id="sg-slice-bin"></canvas></div>
                </div>"""),
    ("""                    <canvas id="corr-plot" class="side-plot"></canvas>""",
     """                    <div class="plot-head"></div>
                    <canvas id="corr-plot" class="side-plot"></canvas>"""),
])

edit("style.css", [
    ("""#sg-slices-box .slices canvas { flex: 1; min-width: 0; height: 100%; }""",
     """/* each slice a column: its heading (the zoom buttons, interfaces.md, Section 9.8) over its canvas */
#sg-slices-box .slices > .slice { flex: 1; min-width: 0; display: flex; flex-direction: column; }
#sg-slices-box .slices canvas { flex: 1 1 0; min-height: 0; width: 100%; }"""),
])

edit("plot.js", [
    ("""// The grid of a zoomed logarithmic frequency axis from a to b Hz:""",
     """// The grid of a zoomed frequency axis over `range` (Hz) along a plot's x: logarithmic (zoomFrequencyTicks) or linear
// (a 1-2-5 step, labelled in Hz, or in kHz with "k", to the step).
function zoomFrequencyGrid(P, range, log) {
    const [a, b] = range;
    if (log) {
        for (const [f, label] of zoomFrequencyTicks(a, b, P.pw / Math.log10(b / a)))
            P.gridX(axisFraction(range, true, f) * P.pw, label);
        return;
    }
    const t = linearTicks(a, b, 6);
    for (const f of t.values)
        P.gridX(axisFraction(range, false, f) * P.pw, Math.abs(f) >= 1000 ? fmt(f / 1000, t.step / 1000) + "k" : fmt(f, t.step));
}

// The grid of a zoomed logarithmic frequency axis from a to b Hz:"""),
])

edit("app.js", [
    ("""corrPlot.m.l = sliceRowPlot.m.l = sliceBinPlot.m.l = 48;
""",
     """corrPlot.m.l = sliceRowPlot.m.l = sliceBinPlot.m.l = 48;
// Zooming (interfaces.md, Section 9.8): the correlation and the two slices zoom each on its own, with the buttons in the
// small heading above each. The bin slice's time streams: its view is kept in absolute time (drawSlices).
const corrZoom = zoomButtons("corr-plot", new Zoom(corrPlot, {onChange: () => requestDraw("corr")}));
const rowZoom = zoomButtons("sg-slice-row", new Zoom(sliceRowPlot, {onChange: () => requestDraw("spectrogram")}));
const binZoom = zoomButtons("sg-slice-bin", new Zoom(sliceBinPlot, {onChange: () => requestDraw("spectrogram")}));
let corrForm = null, rowLog = null, sliceUnit = null;  // what the zoomed axes showed when last drawn
"""),
    ("""    rows: null, flags: null, head: 0, count: 0,""",
     """    rows: null, flags: null, head: 0, count: 0, total: 0,  // total: the rows since the last reset (the bin slice's time)"""),
    ("""    sg.head = 0; sg.count = 0;
    sg.key = "";  // repaint""",
     """    sg.head = 0; sg.count = 0; sg.total = 0;
    binZoom.reset("x");  // the bin slice's absolute time starts again: its x view goes
    sg.key = "";  // repaint"""),
    ("""        sg.head = (sg.head + 1) % sg.cap;
        sg.count = Math.min(sg.count + 1, sg.cap);
    }""",
     """        sg.head = (sg.head + 1) % sg.cap;
        sg.count = Math.min(sg.count + 1, sg.cap);
        sg.total++;
    }"""),
    # the correlation
    ("""    const X = t => (t + span) / (2 * span) * P.pw, Y = v => (ymax - v) / (2 * ymax) * P.ph;
    const xs = niceStep(2 * span, 4);
    for (let t = Math.ceil(-span / xs - 1e-9) * xs; t <= span * (1 + 1e-9); t += xs)
        P.gridX(X(t), fmt(t / tAx.scale, xs / tAx.scale));
    for (let k = -2; k <= 2; k++) P.gridY(Y(k * ymax / 2), fmt(k * ymax / 2, ymax / 2));
    P.clip();
    if (d) {
        c.strokeStyle = cssVar("--cross");
        c.lineWidth = 1;
        valuePath(P, i1 - i0 + 1, i => X((i0 + i - half) / rate), i => d[i0 + i], Y);
        c.stroke();
        const k = lastReadout && lastReadout.correlation;
        if (k && Number.isFinite(k.delay_s) && Math.abs(k.delay_s) <= span) {  // the peak the readout gives""",
     """    // the view (Section 9.8): the lag range and the values' range unless zoomed; another form of the correlation
    // drops the y view (the Lag range list drops the x view)
    const form = state && state.spectrum ? state.spectrum.cross : "";
    if (corrForm !== null && corrForm !== form) corrZoom.reset("y");
    corrForm = form;
    const view = corrZoom.view({x: [-span, span], y: [-ymax, ymax]});
    const [x0, x1] = view.x, [y0, y1] = view.y;
    const tView = view.xZoomed ? Engineering.time(Math.max(Math.abs(x0), Math.abs(x1))) : tAx;
    const X = t => (t - x0) / (x1 - x0) * P.pw, Y = v => (y1 - v) / (y1 - y0) * P.ph;
    const xs = niceStep(x1 - x0, 4);
    for (let t = Math.ceil(x0 / xs - 1e-9) * xs; t <= x1 + xs * 1e-9; t += xs)
        P.gridX(X(t), fmt(t / tView.scale, xs / tView.scale));
    if (view.yZoomed) {
        const yt = linearTicks(y0, y1, 4);
        for (const v of yt.values) P.gridY(Y(v), fmt(v, yt.step));
    } else for (let k = -2; k <= 2; k++) P.gridY(Y(k * ymax / 2), fmt(k * ymax / 2, ymax / 2));
    P.clip();
    if (d) {
        // the lags in the view, from the one at or left of its left edge to the one at or right of its right edge
        const j0 = Math.max(0, Math.floor(half + x0 * rate)), j1 = Math.min(n - 1, Math.ceil(half + x1 * rate));
        c.strokeStyle = cssVar("--cross");
        c.lineWidth = 1;
        if (j1 >= j0) valuePath(P, j1 - j0 + 1, i => X((j0 + i - half) / rate), i => d[j0 + i], Y);
        c.stroke();
        const k = lastReadout && lastReadout.correlation;
        if (k && Number.isFinite(k.delay_s) && k.delay_s >= x0 && k.delay_s <= x1) {  // the peak the readout gives"""),
    ("""    if (staleSince) P.stale(staleText());
    P.frame(tAx.unit, "");
}""",
     """    if (staleSince) P.stale(staleText());
    P.frame(tView.unit, "");
}"""),
    # the slices
    ("""    const colour = cssVar(TRACES[sg.channel % TRACES.length]);
    const hint = sg.count === 0 ? noDataText() : "point at the spectrogram";""",
     """    const colour = cssVar(TRACES[sg.channel % TRACES.length]);
    const hint = sg.count === 0 ? noDataText() : "point at the spectrogram";
    // the level grid of a zoomed y axis, a 1-2-5 step over the view (Section 9.8)
    const zoomedLevels = (P, Y, lo, hi) => {
        const t = linearTicks(lo, hi, 5);
        for (const v of t.values) P.gridY(Y(v), fmt(v, t.step));
    };
    // another level unit drops both slices' y views, another kind of frequency axis the row slice's x view
    if (sliceUnit !== null && sliceUnit !== s.unit) { rowZoom.reset("y"); binZoom.reset("y"); }
    sliceUnit = s.unit;
    if (rowLog !== null && rowLog !== ax.log) rowZoom.reset("x");
    rowLog = ax.log;"""),
    ("""            P.begin();
            const Y = db => (s.top - db) / (s.top - s.bottom) * P.ph, X = fr => ax.frac(fr) * P.pw;
            frequencyGrid(P, ax);
            yGrid(P, Y);
            P.clip();
            if (haveRow) {
                const slot = (sg.head - 1 - k + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                spectrumPath(P, ax, X, db => Y(db + s.off), {x0: 0, dx: sg.dx, points: sg.bins},""",
     """            P.begin();
            // the view (Section 9.8): the spectrogram's frequency axis and level range unless zoomed
            const view = rowZoom.view({x: [ax.fmin, ax.fmax], xlog: ax.log, y: [s.bottom, s.top]});
            const [lo, hi] = view.y, vax = view.xZoomed ? {...ax, fmin: view.x[0], fmax: view.x[1]} : ax;
            const Y = db => (hi - db) / (hi - lo) * P.ph;
            const X = view.xZoomed ? fr => axisFraction(view.x, ax.log, fr) * P.pw : fr => ax.frac(fr) * P.pw;
            if (view.xZoomed) zoomFrequencyGrid(P, view.x, ax.log); else frequencyGrid(P, ax);
            if (view.yZoomed) zoomedLevels(P, Y, lo, hi); else yGrid(P, Y);
            P.clip();
            if (haveRow) {
                const slot = (sg.head - 1 - k + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                spectrumPath(P, vax, X, db => Y(db + s.off), {x0: 0, dx: sg.dx, points: sg.bins},"""),
    ("""            P.begin();
            const tAx = Engineering.time(span), tst = niceStep(span, 4);
            const Y = db => (s.top - db) / (s.top - s.bottom) * P.ph, X = t => (t + span) / span * P.pw;
            for (let t = 0; t <= span + 1e-9; t += tst) P.gridX(X(-t), fmt(-t / tAx.scale, tst / tAx.scale));
            yGrid(P, Y);
            P.clip();
            if (bin >= 0 && sg.count > 0) {
                const first = (sg.head - sg.count + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                valuePath(P, sg.count, j => X(-(sg.count - 1 - j) * sg.rowInterval),""",
     """            P.begin();
            // the view (Section 9.8): time streams, so the axis is in absolute time (the rows since the ring's last
            // reset times the row interval), ending at the newest row; while x is zoomed the view stays and the plot
            // stops following. The labels are the ages from the newest row.
            const newest = Math.max(0, sg.total - 1) * sg.rowInterval;
            const view = binZoom.view({x: [newest - span, newest], y: [s.bottom, s.top]});
            const [x0, x1] = view.x, [lo, hi] = view.y, w = x1 - x0;
            const tAx = Engineering.time(w), tst = niceStep(w, 4);
            const Y = db => (hi - db) / (hi - lo) * P.ph, X = t => (t - x0) / w * P.pw;
            for (let a = Math.ceil((x0 - newest) / tst - 1e-9) * tst; a <= x1 - newest + tst * 1e-9; a += tst)
                P.gridX(X(newest + a), fmt(a / tAx.scale, tst / tAx.scale));
            if (view.yZoomed) zoomedLevels(P, Y, lo, hi); else yGrid(P, Y);
            P.clip();
            if (bin >= 0 && sg.count > 0) {
                const first = (sg.head - sg.count + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                valuePath(P, sg.count, j => X((sg.total - sg.count + j) * sg.rowInterval),"""),
    ("""$("corr-span").addEventListener("change", () => requestDraw("corr"));""",
     """$("corr-span").addEventListener("change", () => { corrZoom.reset("x"); requestDraw("corr"); });  // its scale control"""),
])
