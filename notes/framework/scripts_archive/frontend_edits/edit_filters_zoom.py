"""filters.js: zooming the Filters page's plots (interfaces.md, Section 9.8).
- Magnitude, phase and group delay share one ZoomGroup (log frequency); each keeps its own y. The group delay's y axis
  is log10 of seconds drawn as a linear axis, so a zoomed view's ticks are logTicks in seconds placed in that log space.
- The impulse (linear time from 0) and the step (logarithmic time) zoom each on its own: a linear view from 0 has no
  place on a logarithmic axis. The samples axis above each follows the view.
- The cursor and the corner's drag read the frequencies of the view drawn; a corner drag does not start while Zoom
  is on (Zoom's pointerdown also prevents the mouse events that would follow it).
- Wrapping the phase drops the phase's y view.
Usage: python edit_filters_zoom.py <path to frontend/web/filters.js>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    assert n == 1, f"{n} matches for: {old[:80]!r}"
    s = s.replace(old, new)


sub("""const P = {mag: new Plot($("f-mag"), 16, () => requestDraw()), phase: new Plot($("f-phase"), 16, () => requestDraw()),
           gd: new Plot($("f-gd"), 16, () => requestDraw()), imp: new Plot($("f-imp"), 16, () => requestDraw()),
           step: new Plot($("f-step"), 16, () => requestDraw())};
""",
    """const P = {mag: new Plot($("f-mag"), 16, () => requestDraw()), phase: new Plot($("f-phase"), 16, () => requestDraw()),
           gd: new Plot($("f-gd"), 16, () => requestDraw()), imp: new Plot($("f-imp"), 16, () => requestDraw()),
           step: new Plot($("f-step"), 16, () => requestDraw())};
// Zooming (interfaces.md, Section 9.8): the three plots over frequency share one x view and one list of steps; the
// impulse (linear time) and the step (logarithmic time) zoom each on its own. Any zoom draws the page's plots again.
const freqZoom = new ZoomGroup();
for (const key of ["mag", "phase", "gd"])
    zoomButtons(`f-${key}`, new Zoom(P[key], {group: freqZoom, onChange: () => requestDraw()}));
for (const key of ["imp", "step"]) zoomButtons(`f-${key}`, new Zoom(P[key], {onChange: () => requestDraw()}));
// The fraction of the plot's width at a frequency, on the axis as drawn last (zoomed or not).
const xFraction = (Pl, f) => (Pl.zoom.last ? axisFraction(Pl.zoom.last.x, true, f) : freqAxis().frac(f));
""")

sub("""function drawFreqPlot(Pl, key, yUnit, range, transform, yTicks) {
    if (!Pl.visible) return;
    Pl.begin();
    const ax = freqAxis();
    const X = f => ax.frac(f) * Pl.pw;
    const tr = traces();
    const vals = tr.flatMap(t => t.p[key].map(transform)).filter(v => v !== null && isFinite(v));
    const r = range(vals);
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    frequencyGrid(Pl, ax);
    for (const t of yTicks(r)) Pl.gridY(Y(t.v), t.label);""",
    """function drawFreqPlot(Pl, key, yUnit, range, transform, yTicks) {
    if (!Pl.visible) return;
    Pl.begin();
    const ax = freqAxis();
    const tr = traces();
    const vals = tr.flatMap(t => t.p[key].map(transform)).filter(v => v !== null && isFinite(v));
    const home = range(vals);
    // the view (Section 9.8): the frequencies shared by the three plots, y of this plot alone; the grid from the range
    // drawn, the page's own grid on an axis that is not zoomed
    const view = Pl.zoom.view({x: [ax.fmin, ax.fmax], xlog: true, y: [home.lo, home.hi]});
    const l0 = Math.log10(view.x[0]), l1 = Math.log10(view.x[1]);
    const r = {lo: view.y[0], hi: view.y[1]};
    const X = f => (Math.log10(f) - l0) / (l1 - l0) * Pl.pw;
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    if (view.xZoomed) {
        for (const [f, label] of zoomFrequencyTicks(view.x[0], view.x[1], Pl.pw / (l1 - l0))) Pl.gridX(X(f), label);
    } else frequencyGrid(Pl, ax);
    for (const t of yTicks(r, view.yZoomed)) Pl.gridY(Y(t.v), t.label);""")

# the phase's ticks: multiples of 45, 90 or 180 degrees as before; a zoomed span below 135 degrees gets a linear grid
sub("""function wrap(d) {""",
    """// The phase's grid: degreeTicks, or under a y zoom narrower than 135° a linear grid.
function phaseTicks(r, zoomed) {
    return zoomed && r.hi - r.lo < 135 ? linTicks(r, 6) : degreeTicks(r);
}

// The group delay's grid on its log10-of-seconds axis: the decades, labelled in s, ms and µs; under a y zoom the lines
// of logTicks in seconds, each labelled in the unit of its own size to the grid's digit (Section 9.8).
function delayTicks(r, zoomed) {
    const out = [];
    if (!zoomed) {
        for (let d = Math.ceil(r.lo); d <= Math.floor(r.hi); d++)
            out.push({v: d, label: d >= 0 ? `${Math.pow(10, d)} s` : d >= -3 ? `${Math.pow(10, d + 3)} ms` : `${+Math.pow(10, d + 6).toPrecision(2)} µs`});
        return out;
    }
    const a = Math.pow(10, r.lo), b = Math.pow(10, r.hi);
    const step = r.hi - r.lo < 0.3 ? linearTicks(a, b, 5).step : null;
    for (const sec of logTicks(a, b)) {
        const t = Engineering.time(sec), st = step ?? Math.pow(10, Math.floor(Math.log10(sec) + 1e-10));
        out.push({v: Math.log10(sec), label: `${fmt(sec / t.scale, st / t.scale)} ${t.unit}`});
    }
    return out;
}

function wrap(d) {""")

# the time plots
sub("""    const pad = 0.08 * (hi - lo || 1);
    const r = {lo: lo - pad, hi: hi + pad};
    const timeAxis = Engineering.time(t1);
    const X = log ? (s => (Math.log10(Math.max(s, t0)) - Math.log10(t0)) / (Math.log10(t1) - Math.log10(t0)) * Pl.pw)
                  : (s => s / t1 * Pl.pw);
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    if (log) {
        for (let d = Math.ceil(Math.log10(t0)); d <= Math.floor(Math.log10(t1)); d++) {
            const s = Math.pow(10, d);
            Pl.gridX(X(s), s >= 1 ? `${s} s` : s >= 1e-3 ? `${s * 1e3} ms` : `${+(s * 1e6).toPrecision(3)} µs`);
        }
    } else {
        const st = niceStep(t1, 6);
        for (let t = 0; t <= t1 + st / 100; t += st) Pl.gridX(X(t), fmt(t / timeAxis.scale, st / timeAxis.scale));
    }
    for (const t of linTicks(r, 5)) Pl.gridY(Y(t.v), t.label);""",
    """    const pad = 0.08 * (hi - lo || 1);
    // the view (Section 9.8): time from 0 (linear) or from the first sample's time (logarithmic) to the last, and the
    // values with their padding, unless zoomed
    const view = Pl.zoom.view({x: [log ? t0 : 0, t1], xlog: log, y: [lo - pad, hi + pad]});
    const [x0, x1] = view.x, r = {lo: view.y[0], hi: view.y[1]};
    const timeAxis = Engineering.time(Math.max(Math.abs(x0), Math.abs(x1)));
    const X = log ? (s => (Math.log10(Math.max(s, t0)) - Math.log10(x0)) / (Math.log10(x1) - Math.log10(x0)) * Pl.pw)
                  : (s => (s - x0) / (x1 - x0) * Pl.pw);
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    if (log && view.xZoomed) {
        const step = Math.log10(x1 / x0) < 0.3 ? linearTicks(x0, x1, 5).step : null;
        for (const sec of logTicks(x0, x1)) {
            const t = Engineering.time(sec), st = step ?? Math.pow(10, Math.floor(Math.log10(sec) + 1e-10));
            Pl.gridX(X(sec), `${fmt(sec / t.scale, st / t.scale)} ${t.unit}`);
        }
    } else if (log) {
        for (let d = Math.ceil(Math.log10(t0)); d <= Math.floor(Math.log10(t1)); d++) {
            const s = Math.pow(10, d);
            Pl.gridX(X(s), s >= 1 ? `${s} s` : s >= 1e-3 ? `${s * 1e3} ms` : `${+(s * 1e6).toPrecision(3)} µs`);
        }
    } else {
        const st = niceStep(x1 - x0, 6);
        for (let t = Math.ceil(x0 / st - 1e-9) * st; t <= x1 + st / 100; t += st)
            Pl.gridX(X(t), fmt(t / timeAxis.scale, st / timeAxis.scale));
    }
    for (const t of linTicks(r, 5)) Pl.gridY(Y(t.v), t.label);""")
sub("""    Pl.frame(log ? "" : timeAxis.unit, "");
    samplesAxis(Pl, X, t0, t1, log, yUnit);
}

function samplesAxis(Pl, X, t0, t1, log, yUnit) {""",
    """    Pl.frame(log ? "" : timeAxis.unit, "");
    samplesAxis(Pl, X, x0, x1, log, yUnit);
}

// The samples along the top, over the time drawn from t0 to t1: on a logarithmic axis the decades, or under a zoom
// the whole numbers among logTicks; on a linear one whole numbers of a 1-2-5 step.
function samplesAxis(Pl, X, t0, t1, log, yUnit) {""")
sub("""    if (log) {
        for (let d = Math.ceil(Math.log10(t0 * fs)); d <= Math.floor(Math.log10(t1 * fs)); d++) {
            const n = Math.pow(10, d);
            tick(n, n >= 1e6 ? `${n / 1e6}M` : n >= 1e3 ? `${n / 1e3}k` : String(n));
        }
    } else {
        const st = Math.max(1, niceStep(t1 * fs, 6));
        for (let n = 0; n <= t1 * fs + 1e-9; n += st) tick(n, String(Math.round(n)));
    }""",
    """    const label = n => (n >= 1e6 ? `${n / 1e6}M` : n >= 1e3 ? `${n / 1e3}k` : String(n));
    if (log && Pl.zoom.zoomed) {
        for (const n of logTicks(t0 * fs, t1 * fs))
            if (n >= 1 && Math.abs(n - Math.round(n)) < 1e-6) tick(Math.round(n), label(Math.round(n)));
    } else if (log) {
        for (let d = Math.ceil(Math.log10(t0 * fs)); d <= Math.floor(Math.log10(t1 * fs)); d++) tick(Math.pow(10, d), label(Math.pow(10, d)));
    } else {
        const st = Math.max(1, niceStep((t1 - t0) * fs, 6));
        for (let n = Math.ceil(t0 * fs / st - 1e-9) * st; n <= t1 * fs + 1e-9; n += st) tick(n, String(Math.round(n)));
    }""")

# the ticks functions the frequency plots pass
sub("""    }, wrap, r => degreeTicks(r));""", """    }, wrap, phaseTicks);""")
sub("""    }, v => v !== null && v > 0 ? Math.log10(v) : null, r => {
        const out = [];
        for (let d = Math.ceil(r.lo); d <= Math.floor(r.hi); d++)
            out.push({v: d, label: d >= 0 ? `${Math.pow(10, d)} s` : d >= -3 ? `${Math.pow(10, d + 3)} ms` : `${+Math.pow(10, d + 6).toPrecision(2)} µs`});
        return out;
    });""",
    """    }, v => v !== null && v > 0 ? Math.log10(v) : null, delayTicks);""")

# the cursor and the corner's drag on the frequencies drawn
sub("""function freqAtEvent(Pl, ev) {
    const r = Pl.canvas.getBoundingClientRect();
    const u = (ev.clientX - r.left - Pl.m.l) / Pl.pw;
    return u >= 0 && u <= 1 ? freqAxis().at(u) : null;
}""",
    """function freqAtEvent(Pl, ev) {
    const r = Pl.canvas.getBoundingClientRect();
    const u = (ev.clientX - r.left - Pl.m.l) / Pl.pw;
    if (!(u >= 0 && u <= 1)) return null;
    return Pl.zoom.last ? axisValue(Pl.zoom.last.x, true, u) : freqAxis().at(u);  // as drawn, zoomed or not
}""")
sub("""P.mag.canvas.addEventListener("mousedown", ev => {
    const ax = freqAxis(), r = P.mag.canvas.getBoundingClientRect();
    const x = ev.clientX - r.left - P.mag.m.l;
    let best = null;
    for (const k of corners()) {
        const d = Math.abs(ax.frac(k.f) * P.mag.pw - x);""",
    """P.mag.canvas.addEventListener("mousedown", ev => {
    if (P.mag.zoom.active) return;  // Zoom on: the rectangle, not a corner (Section 9.8)
    const r = P.mag.canvas.getBoundingClientRect();
    const x = ev.clientX - r.left - P.mag.m.l;
    let best = null;
    for (const k of corners()) {
        const d = Math.abs(xFraction(P.mag, k.f) * P.mag.pw - x);""")

# wrapping drops the phase's y view
sub("""$("f-wrap").addEventListener("change", draw);""",
    """$("f-wrap").addEventListener("change", () => { P.phase.zoom.reset("y"); draw(); });  // another quantity on y""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("filters.js edited;", "CRLF" if crlf else "LF")
