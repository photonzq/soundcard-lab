"""impedance.js: zooming the Impedance page's plots (interfaces.md, Section 9.8).
- |Z|, phase, primary and secondary share one ZoomGroup (log frequency); |Z| on its log y. The complex plane zooms on
  its own as a linear plot: it is drawn with x and y ranged apart, not on equal scales.
- The axis functions are split into a home range (linearHome, logHome, freqHome) and a grid drawn from the range of the
  view (linearGrid, logGrid, freqAxis); the home grid is drawn as before, a zoomed one from the view's own steps.
  linearAxis stays, for the strip chart, which streams and is zoomed later.
- The cursor finds the frequency, or the point of the complex plane, from the ranges as drawn.
- Another representation drops the y views of the primary and secondary plots.
Usage: python edit_impedance_zoom.py <path to frontend/web/impedance.js>"""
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


sub("""const stripPlot = new Plot($("strip"), 18, () => requestDraw("strip"), {boxedAxes: true});

function repKeys() { return $("rep").value.split("_"); }
$("rep").addEventListener("change", () => redraw());

// The frequency axis: logarithmic, with 1, 2 and 5 per decade.
function freqAxis(p, f) {
    const lo = Math.log10(f[0]), hi = Math.log10(f.at(-1) > f[0] ? f.at(-1) : f[0] * 10);
    const x = v => p.pw * (Math.log10(v) - lo) / (hi - lo);
    for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
        for (const k of [1, 2, 5]) {
            const v = k * 10 ** d;
            if (v >= 10 ** lo * 0.999 && v <= 10 ** hi * 1.001)
                p.gridX(x(v), logFrequencyLabel(v, p.pw / (hi - lo)));
        }
    return x;
}
""",
    """const stripPlot = new Plot($("strip"), 18, () => requestDraw("strip"), {boxedAxes: true});
// Zooming (interfaces.md, Section 9.8): the four plots over frequency share one x view and one list of steps; the
// complex plane zooms on its own, as the linear plot it is drawn as.
const impZoom = new ZoomGroup();
for (const name of ["abs", "phase", "primary", "secondary"])
    zoomButtons("imp-" + name, new Zoom(plots[name], {group: impZoom, onChange: () => redraw()}));
zoomButtons("imp-nyquist", new Zoom(plots.nyquist, {onChange: () => redraw()}));

function repKeys() { return $("rep").value.split("_"); }
$("rep").addEventListener("change", () => {
    plots.primary.zoom.reset("y");  // other quantities on the two plots' y axes: their views go
    plots.secondary.zoom.reset("y");
    redraw();
});

// The frequency axis's home range: the result's frequencies, a decade from the first where there is one.
function freqHome(f) { return [f[0], f.at(-1) > f[0] ? f.at(-1) : f[0] * 10]; }

// The frequency axis over `range` (Hz), logarithmic: with 1, 2 and 5 per decade, or under a zoom the lines of
// zoomFrequencyTicks.
function freqAxis(p, range, zoomed) {
    const lo = Math.log10(range[0]), hi = Math.log10(range[1]);
    const x = v => p.pw * (Math.log10(v) - lo) / (hi - lo);
    if (zoomed) {
        for (const [v, label] of zoomFrequencyTicks(range[0], range[1], p.pw / (hi - lo))) p.gridX(x(v), label);
        return x;
    }
    for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
        for (const k of [1, 2, 5]) {
            const v = k * 10 ** d;
            if (v >= 10 ** lo * 0.999 && v <= 10 ** hi * 1.001)
                p.gridX(x(v), logFrequencyLabel(v, p.pw / (hi - lo)));
        }
    return x;
}
""")

sub("""// A linear axis for `values` with an SI prefix: returns the position function and the unit label.
function linearAxis(p, values, unit, fixed) {
    let lo = fixed ? fixed[0] : Math.min(...values), hi = fixed ? fixed[1] : Math.max(...values);
    if (!values.length && !fixed) { lo = 0; hi = 1; }
    [lo, hi] = widen(lo, hi);
    const [s, pre] = unit && unit !== "°" ? prefixFor(Math.max(Math.abs(lo), Math.abs(hi))) : [1, ""];
    const step = niceStep((hi - lo) / s, 5);
    const a = fixed ? lo / s : Math.floor(lo / s / step) * step, b = fixed ? hi / s : Math.ceil(hi / s / step) * step;
    const y = v => p.ph * (b - v / s) / (b - a);
    for (let v = Math.ceil(a / step - 1e-9) * step; v <= b + step / 100; v += step) p.gridY(p.ph * (b - v) / (b - a), fmt(v, step));
    return [y, pre + unit];
}

// A logarithmic axis for positive values (|Z|): decades with 2 and 5 between when the span is small.
function logAxis(p, values, unit) {
    const pos = values.filter(v => v > 0);
    let lo = pos.length ? Math.floor(Math.log10(Math.min(...pos)) + 1e-9) : 0;
    let hi = pos.length ? Math.ceil(Math.log10(Math.max(...pos)) - 1e-9) : 1;
    if (hi <= lo) hi = lo + 1;
    const y = v => p.ph * (hi - Math.log10(v)) / (hi - lo);
    for (let d = lo; d <= hi; d++)
        for (const k of hi - lo <= 2 ? [1, 2, 5] : [1]) {
            const v = k * 10 ** d;
            if (Math.log10(v) <= hi + 1e-9) {
                const [s, pre] = prefixFor(v);
                p.gridY(y(v), String(Number((v / s).toPrecision(3))) + pre);
            }
        }
    return [y, unit];
}
""",
    """// A linear axis's home range for `values` with an SI prefix: {lo, hi} in base units, rounded out to the grid's step,
// with the prefix's scale s and name and the step in prefixed units.
function linearHome(values, unit, fixed) {
    let lo = fixed ? fixed[0] : Math.min(...values), hi = fixed ? fixed[1] : Math.max(...values);
    if (!values.length && !fixed) { lo = 0; hi = 1; }
    [lo, hi] = widen(lo, hi);
    const [s, pre] = unit && unit !== "°" ? prefixFor(Math.max(Math.abs(lo), Math.abs(hi))) : [1, ""];
    const step = niceStep((hi - lo) / s, 5);
    const a = fixed ? lo / s : Math.floor(lo / s / step) * step, b = fixed ? hi / s : Math.ceil(hi / s / step) * step;
    return {lo: a * s, hi: b * s, s, pre, step};
}

// A linear axis over `range` (base units) on y, or on x with axis "x": the grid of the home range's step and prefix,
// or under a zoom a step and prefix of the view's own. Returns the position function and the unit label.
function linearGrid(p, home, range, zoomed, unit, axis = "y") {
    let s = home.s, pre = home.pre, step = home.step;
    if (zoomed) {
        [s, pre] = unit && unit !== "°" ? prefixFor(Math.max(Math.abs(range[0]), Math.abs(range[1]))) : [1, ""];
        step = niceStep((range[1] - range[0]) / s, 5);
    }
    const a = range[0] / s, b = range[1] / s, size = axis === "x" ? p.pw : p.ph;
    const pos = axis === "x" ? v => size * (v / s - a) / (b - a) : v => size * (b - v / s) / (b - a);
    for (let v = Math.ceil(a / step - 1e-9) * step; v <= b + step / 100; v += step) {
        if (axis === "x") p.gridX(size * (v - a) / (b - a), fmt(v, step));
        else p.gridY(size * (b - v) / (b - a), fmt(v, step));
    }
    return [pos, pre + unit];
}

// A linear y axis for `values` at its home range (the strip chart's).
function linearAxis(p, values, unit, fixed) {
    const home = linearHome(values, unit, fixed);
    return linearGrid(p, home, [home.lo, home.hi], false, unit);
}

// A logarithmic axis's home range for positive values (|Z|): whole decades, {lo, hi} in base units and the decades'
// exponents dlo and dhi.
function logHome(values) {
    const pos = values.filter(v => v > 0);
    const dlo = pos.length ? Math.floor(Math.log10(Math.min(...pos)) + 1e-9) : 0;
    let dhi = pos.length ? Math.ceil(Math.log10(Math.max(...pos)) - 1e-9) : 1;
    if (dhi <= dlo) dhi = dlo + 1;
    return {lo: 10 ** dlo, hi: 10 ** dhi, dlo, dhi};
}

// A logarithmic y axis over `range` (base units): at home the decades, with 2 and 5 between when the span is two
// decades or less; under a zoom the lines of logTicks, labelled with an SI prefix (over a decade or more the 2 and 5
// only where a decade is at least 54 px tall, as Plot.roomY keeps labels 16 px apart; below a third of a decade to the
// linear grid's step).
function logGrid(p, home, range, zoomed, unit) {
    if (!zoomed) {
        const {dlo: lo, dhi: hi} = home;
        const y = v => p.ph * (hi - Math.log10(v)) / (hi - lo);
        for (let d = lo; d <= hi; d++)
            for (const k of hi - lo <= 2 ? [1, 2, 5] : [1]) {
                const v = k * 10 ** d;
                if (Math.log10(v) <= hi + 1e-9) {
                    const [s, pre] = prefixFor(v);
                    p.gridY(y(v), String(Number((v / s).toPrecision(3))) + pre);
                }
            }
        return [y, unit];
    }
    const la = Math.log10(range[0]), lb = Math.log10(range[1]), decades = lb - la;
    const y = v => p.ph * (lb - Math.log10(v)) / (lb - la);
    const step = decades < 0.3 ? linearTicks(range[0], range[1], 5).step : null, roomy = p.ph / decades >= 54;
    for (const v of logTicks(range[0], range[1])) {
        const [s, pre] = prefixFor(v), lead = Math.round(v / 10 ** Math.floor(Math.log10(v) + 1e-10));
        const label = decades >= 1 && !roomy && lead !== 1 ? null :
            step !== null ? fmt(v / s, step / s) + pre : String(Number((v / s).toPrecision(3))) + pre;
        p.gridY(y(v), label);
    }
    return [y, unit];
}
""")

sub("""        if (name === "nyquist") { drawNyquist(p); continue; }
        const xpos = freqAxis(p, f);
        const [main, raw] = series[name];
        const tsOverlay = tsOverlayCurve(name);
        const values = main.concat(raw || [], tsOverlay ? tsOverlay.y : []).filter(Number.isFinite);
        const [ypos, unit] = name === "abs" ? logAxis(p, values, "Ω") : linearAxis(p, values, units[name]);""",
    """        if (name === "nyquist") { drawNyquist(p); continue; }
        const [main, raw] = series[name];
        const tsOverlay = tsOverlayCurve(name);
        const values = main.concat(raw || [], tsOverlay ? tsOverlay.y : []).filter(Number.isFinite);
        // the view (Section 9.8): the frequencies shared by the four plots, y of this plot alone (|Z| on a log axis)
        const log = name === "abs", yHome = log ? logHome(values) : linearHome(values, units[name]);
        const view = p.zoom.view({x: freqHome(f), xlog: true, y: [yHome.lo, yHome.hi], ylog: log});
        const xpos = freqAxis(p, view.x, view.xZoomed);
        const [ypos, unit] = log ? logGrid(p, yHome, view.y, view.yZoomed, "Ω") :
            linearGrid(p, yHome, view.y, view.yZoomed, units[name]);""")

sub("""    const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);
    const [xpos0, xunit] = (() => {
        const [lo, hi] = widen(Math.min(...xs), Math.max(...xs));
        const [s, pre] = prefixFor(Math.max(Math.abs(lo), Math.abs(hi)));
        const step = niceStep((hi - lo) / s, 5);
        const a = Math.floor(lo / s / step) * step, b = Math.ceil(hi / s / step) * step;
        for (let v = a; v <= b + step / 100; v += step) p.gridX(p.pw * (v - a) / (b - a), fmt(v, step));
        return [v => p.pw * (v / s - a) / (b - a), pre + "Ω"];
    })();
    const [ypos, yunit] = linearAxis(p, ys, "Ω");""",
    """    const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);
    // the view (Section 9.8): the real and imaginary parts ranged apart, as at home
    const xHome = linearHome(xs, "Ω"), yHome = linearHome(ys, "Ω");
    const view = p.zoom.view({x: [xHome.lo, xHome.hi], y: [yHome.lo, yHome.hi]});
    const [xpos0, xunit] = linearGrid(p, xHome, view.x, view.xZoomed, "Ω", "x");
    const [ypos, yunit] = linearGrid(p, yHome, view.y, view.yZoomed, "Ω");""")

sub("""function nearestFrequency(p, event) {
    const f = result.f;
    const lo = Math.log10(f[0]), hi = Math.log10(f.at(-1) > f[0] ? f.at(-1) : f[0] * 10);""",
    """function nearestFrequency(p, event) {
    const f = result.f, [f0, f1] = p.zoom.last ? p.zoom.last.x : freqHome(f);  // the frequencies as drawn
    const lo = Math.log10(f0), hi = Math.log10(f1);""")
sub("""    const re = result.z_re, im = result.z_im;
    const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);
    const rx = [Math.min(...xs), Math.max(...xs)], ry = [Math.min(...ys), Math.max(...ys)];""",
    """    const re = result.z_re, im = result.z_im;
    const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);
    // the axes as drawn (zoomed or not), else the values' extremes
    const last = p.zoom.last;
    const rx = last ? last.x : [Math.min(...xs), Math.max(...xs)], ry = last ? last.y : [Math.min(...ys), Math.max(...ys)];""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("impedance.js edited;", "CRLF" if crlf else "LF")
