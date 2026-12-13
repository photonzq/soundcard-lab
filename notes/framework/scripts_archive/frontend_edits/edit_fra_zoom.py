"""fra.js: zooming the FRA page's plots (interfaces.md, Section 9.8).
- The six plots over frequency (magnitude, phase, group delay, coherence, SNR, distortion) share one ZoomGroup: one x
  view and one list of steps; each keeps its own y view, dropped when the unit its axis shows changes.
- The impulse response zooms on its own: x in seconds, y in the units shown; the gate's drag is suspended while Zoom is
  on; Full record drops the view.
- The room decay zooms on its own; its cursor reads the time under the pointer of the view drawn.
- The loop plot zooms on its own, on equal scales as a Nyquist plot; switching Nyquist and Nichols, the ratio it is in,
  or the Range list drops the view.
Usage: python edit_fra_zoom.py <path to frontend/web/fra.js>"""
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


# ---- the zooms, made once the scheduler exists ----
sub("""function redraw() { requestDraw([...RESPONSE_PLOTS, "polar"]); }
""",
    """function redraw() { requestDraw([...RESPONSE_PLOTS, "polar"]); }

// Zooming (interfaces.md, Section 9.8): the plots over frequency share one x view and one list of steps, each with its
// y of its own; the impulse, the room decay and the loop plot zoom on their own, a Nyquist plot on equal scales. The
// buttons are made in each plot's heading, with ids from the canvas's (fra-zoom is the impulse's Full record).
const responseZoom = new ZoomGroup();
for (const item of plots)
    zoomButtons("fra-" + item.id, new Zoom(item.plot, {group: responseZoom, onChange: () => requestDraw(item.id)}));
const impulseZoom = zoomButtons("fra-impulse", new Zoom(impulsePlot, {onChange: () => requestDraw("impulse")}));
const roomZoom = zoomButtons("fra-room-decay", new Zoom(roomPlot, {onChange: () => requestDraw("room")}));
const polarZoom = zoomButtons("fra-polar", new Zoom(polarPlot, {onChange: () => requestDraw("polar")}));
let impulseUnit = null;  // the unit of the impulse's y axis as last drawn: a new one drops its y view
let polarAxes = null;    // the loop plot's kind and ratio as last drawn: a new one drops its view
""")

# ---- the room decay ----
sub("""    const tMax = Math.max(stepMs, (curve.length - 1) * stepMs);
    const minVal = curve.reduce((a, v) => (Number.isFinite(v) ? Math.min(a, v) : a), 0);
    const yMin = Math.min(-60, 10 * Math.floor(Math.max(-90, minVal) / 10));
    const dy = -yMin > 80 ? 20 : 10;
    const xpos = t => p.pw * t / tMax;
    const ypos = v => p.ph * (0 - v) / (0 - yMin);
    const dt = niceStep(tMax, p.pw < 360 ? 5 : 9);
    for (let t = 0; t <= tMax + dt * 1e-6; t += dt) p.gridX(xpos(t), fmt(t, dt));
    for (let v = yMin; v <= 1e-6; v += dy) p.gridY(ypos(v), fmt(v, dy));""",
    """    const tMax = Math.max(stepMs, (curve.length - 1) * stepMs);
    const minVal = curve.reduce((a, v) => (Number.isFinite(v) ? Math.min(a, v) : a), 0);
    const yMin = Math.min(-60, 10 * Math.floor(Math.max(-90, minVal) / 10));
    // the view (Section 9.8): the home range 0 to tMax ms and yMin to 0 dB unless zoomed
    const view = roomZoom.view({x: [0, tMax], y: [yMin, 0]});
    const [t0, t1] = view.x, [v0, v1] = view.y;
    const xpos = t => p.pw * (t - t0) / (t1 - t0);
    const ypos = v => p.ph * (v1 - v) / (v1 - v0);
    const dt = niceStep(t1 - t0, p.pw < 360 ? 5 : 9);
    for (let t = Math.ceil(t0 / dt - 1e-9) * dt; t <= t1 + dt * 1e-6; t += dt) p.gridX(xpos(t), fmt(t, dt));
    if (view.yZoomed) {
        const ticks = linearTicks(v0, v1, 5);
        for (const v of ticks.values) p.gridY(ypos(v), fmt(v, ticks.step));
    } else {
        const dy = -yMin > 80 ? 20 : 10;
        for (let v = yMin; v <= 1e-6; v += dy) p.gridY(ypos(v), fmt(v, dy));
    }""")

# ---- the impulse response ----
sub("""    const held = gateDrag && impulseView;
    const from = held ? impulseView.from : fullImpulse ? min : Math.max(min, Math.floor((gateStart - 10) / scale));
    const to = held ? impulseView.to : fullImpulse ? max : Math.min(max, Math.ceil((gateEnd + 10) / scale));
    impulseView = {from, to, scale, gateStart, gateEnd};
    const x = frame => p.pw * (frame - from) / (to - from);
    // The impulse response is the inverse transform of H, so its amplitude takes the gain's factor (Section 22.6;
    // Eq. 82); the triggered waveform of an external trigger on one input takes the input's factor alone. The factor
    // is positive, so the sample range scales with it and the axis is ranged in the units shown.
    const gain = gainScale(impulse), k = gain.ratio;
    let low = 0, high = 0;
    for (let i = from - min; i < to - min; ++i) {
        low = Math.min(low, impulseSamples[i]);
        high = Math.max(high, impulseSamples[i]);
    }
    low *= k;
    high *= k;
    const step = niceStep(Math.max(1e-10 * k, high - low), 4);
    low = Math.floor((low - step * 0.1) / step) * step;
    high = Math.ceil((high + step * 0.1) / step) * step;
    // the y labels, and the left margin from the widest as the canvas measures it, so that none is cut at the canvas's
    // edge (ui_audit.md, FRA-15); first, since the plot area's width follows from it
    const yLabels = [];
    for (let v = low; v <= high + step / 100; v += step) yLabels.push([v, fmt(v, step)]);""",
    """    // the home range: the full record or the gate with 10 ms either side, held as drawn while an edge is dragged
    const held = gateDrag && impulseView;
    const homeFrom = held ? impulseView.homeFrom : fullImpulse ? min : Math.max(min, Math.floor((gateStart - 10) / scale));
    const homeTo = held ? impulseView.homeTo : fullImpulse ? max : Math.min(max, Math.ceil((gateEnd + 10) / scale));
    // The impulse response is the inverse transform of H, so its amplitude takes the gain's factor (Section 22.6;
    // Eq. 82); the triggered waveform of an external trigger on one input takes the input's factor alone. The factor
    // is positive, so the sample range scales with it and the axis is ranged in the units shown.
    const gain = gainScale(impulse), k = gain.ratio;
    let low = 0, high = 0;
    for (let i = homeFrom - min; i < homeTo - min; ++i) {
        low = Math.min(low, impulseSamples[i]);
        high = Math.max(high, impulseSamples[i]);
    }
    low *= k;
    high *= k;
    let step = niceStep(Math.max(1e-10 * k, high - low), 4);
    low = Math.floor((low - step * 0.1) / step) * step;
    high = Math.ceil((high + step * 0.1) / step) * step;
    // the view (Section 9.8): x in seconds, y in the units shown, whose change drops the y view; the frames shown may
    // then fall between samples
    if (impulseUnit !== null && impulseUnit !== gain.unit) impulseZoom.reset("y");
    impulseUnit = gain.unit;
    const rate = impulse.sample_rate;
    const view = impulseZoom.view({x: [homeFrom / rate, homeTo / rate], y: [low, high]});
    const from = view.xZoomed ? view.x[0] * rate : homeFrom, to = view.xZoomed ? view.x[1] * rate : homeTo;
    impulseView = {from, to, homeFrom, homeTo, scale, gateStart, gateEnd};
    const x = frame => p.pw * (frame - from) / (to - from);
    // the y labels, and the left margin from the widest as the canvas measures it, so that none is cut at the canvas's
    // edge (ui_audit.md, FRA-15); first, since the plot area's width follows from it
    const yLabels = [];
    if (view.yZoomed) {
        [low, high] = view.y;
        const ticks = linearTicks(low, high, 4);
        step = ticks.step;
        for (const v of ticks.values) yLabels.push([v, fmt(v, step)]);
    } else {
        for (let v = low; v <= high + step / 100; v += step) yLabels.push([v, fmt(v, step)]);
    }""")
sub("""    const per = Math.max(1, Math.ceil((to - from) / p.pw));
    for (let frame = from; frame < to; frame += per) {
        const xpos = p.m.l + x(frame), stop = Math.min(frame + per, to);
        let a = impulseSamples[frame - min], b = a;
        for (let i = frame + 1; i < stop; ++i) {
            a = Math.min(a, impulseSamples[i - min]);
            b = Math.max(b, impulseSamples[i - min]);
        }
        if (frame === from || per > 1) c.moveTo(xpos, p.m.t + ys(a));
        else c.lineTo(xpos, p.m.t + ys(a));
        if (per > 1) c.lineTo(xpos, p.m.t + ys(b));
    }""",
    """    // the samples from the one at or left of the view to the one right of it, so that the trace reaches both edges
    const first = Math.max(min, Math.floor(from)), last = Math.min(max, Math.ceil(to) + 1);
    const per = Math.max(1, Math.ceil((to - from) / p.pw));
    for (let frame = first; frame < last; frame += per) {
        const xpos = p.m.l + x(frame), stop = Math.min(frame + per, last);
        let a = impulseSamples[frame - min], b = a;
        for (let i = frame + 1; i < stop; ++i) {
            a = Math.min(a, impulseSamples[i - min]);
            b = Math.max(b, impulseSamples[i - min]);
        }
        if (frame === first || per > 1) c.moveTo(xpos, p.m.t + ys(a));
        else c.lineTo(xpos, p.m.t + ys(a));
        if (per > 1) c.lineTo(xpos, p.m.t + ys(b));
    }""")

# Full record drops the impulse's view
sub("""el("zoom").addEventListener("click", () => {
    fullImpulse = !fullImpulse;
    try { localStorage.setItem(fullKey, fullImpulse ? "1" : "0"); } catch (_) {}
    requestDraw("impulse");
});""",
    """el("zoom").addEventListener("click", () => {
    fullImpulse = !fullImpulse;
    try { localStorage.setItem(fullKey, fullImpulse ? "1" : "0"); } catch (_) {}
    impulseZoom.reset();  // another home range: the view goes (Section 9.8)
    requestDraw("impulse");
});""")

# the gate's drag and its pointer shape wait while Zoom is on (Section 9.8)
sub("""impulsePlot.canvas.addEventListener("pointerdown", e => {
    if (e.button !== 0 || measuring()) return;""",
    """impulsePlot.canvas.addEventListener("pointerdown", e => {
    if (e.button !== 0 || measuring() || impulseZoom.active) return;  // Zoom on: the rectangle, not the gate""")
sub("""impulsePlot.canvas.addEventListener("pointermove", e => {
    const x = canvasX(e);
    if (!gateDrag) {
        impulsePlot.canvas.style.cursor = gateEdgeAt(x) ? "ew-resize" : "";
        return;
    }""",
    """impulsePlot.canvas.addEventListener("pointermove", e => {
    const x = canvasX(e);
    if (!gateDrag) {
        if (!impulseZoom.active) impulsePlot.canvas.style.cursor = gateEdgeAt(x) ? "ew-resize" : "";
        return;
    }""")

# ---- the plots over frequency ----
sub("""        if (delay) {
            const largest = traces.flat().reduce((a, v) => (Number.isFinite(v) ? Math.max(a, Math.abs(v)) : a), 0);
            const timeAxis = Engineering.time(largest || 1e-6);
            item.unit = timeAxis.unit;
            traces = traces.map(t => t.map(v => (Number.isFinite(v) ? v / timeAxis.scale : null)));
        }""",
    """        let yScale = 1;  // the y axis's unit in its base unit: the group delay's ms or µs in seconds
        if (delay) {
            const largest = traces.flat().reduce((a, v) => (Number.isFinite(v) ? Math.max(a, Math.abs(v)) : a), 0);
            const timeAxis = Engineering.time(largest || 1e-6);
            item.unit = timeAxis.unit;
            yScale = timeAxis.scale;
            traces = traces.map(t => t.map(v => (Number.isFinite(v) ? v / timeAxis.scale : null)));
        }""")
sub("""        const [fMin, fMax] = freqSpan(result, swept);
        const lo = Math.log10(fMin), hi = Math.log10(fMax);
        const xpos = f => p.pw * (Math.log10(f) - lo) / (hi - lo);
        let domain = wrapped ? [-180, 180] : item.limits;""",
    """        const [homeMin, homeMax] = freqSpan(result, swept);
        let domain = wrapped ? [-180, 180] : item.limits;""")
sub("""        const ypos = value => p.ph * (domain[1] - value) / (domain[1] - domain[0]);
        for (let decade = Math.floor(lo); decade <= Math.ceil(hi); decade += 1) {
            for (const multiple of [1, 2, 5]) {
                const f = multiple * 10 ** decade;
                if (f >= fMin && f <= fMax) {
                    const label = logFrequencyLabel(f, p.pw / (hi - lo));
                    p.gridX(xpos(f), label);
                }
            }
        }
        for (let value = domain[0]; value <= domain[1] + dy / 100; value += dy)
            p.gridY(ypos(value), item.unit === "γ²" ? String(Math.round(100 * value) / 100) : fmt(value, dy));""",
    """        // The view (Section 9.8): the frequencies shared by the plots of the group, y of this plot alone, in its base
        // unit (the group delay's in seconds, so that a view outlives a change between ms and µs). Another unit on y,
        // or the phase wrapped or not, drops the y view.
        const yAxis = delay ? "s" : item.unit + (wrapped ? " wrapped" : "");
        if (item.yAxis !== undefined && item.yAxis !== yAxis) p.zoom.reset("y");
        item.yAxis = yAxis;
        const view = p.zoom.view({x: [homeMin, homeMax], xlog: true, y: domain.map(v => v * yScale)});
        const [fMin, fMax] = view.x;
        if (view.yZoomed) domain = view.y.map(v => v / yScale);
        const lo = Math.log10(fMin), hi = Math.log10(fMax);
        const xpos = f => p.pw * (Math.log10(f) - lo) / (hi - lo);
        const ypos = value => p.ph * (domain[1] - value) / (domain[1] - domain[0]);
        if (view.xZoomed) {
            for (const [f, label] of zoomFrequencyTicks(fMin, fMax, p.pw / (hi - lo))) p.gridX(xpos(f), label);
        } else {
            for (let decade = Math.floor(lo); decade <= Math.ceil(hi); decade += 1) {
                for (const multiple of [1, 2, 5]) {
                    const f = multiple * 10 ** decade;
                    if (f >= fMin && f <= fMax) {
                        const label = logFrequencyLabel(f, p.pw / (hi - lo));
                        p.gridX(xpos(f), label);
                    }
                }
            }
        }
        if (view.yZoomed) {
            const ticks = linearTicks(domain[0], domain[1], 5);
            for (const value of ticks.values) p.gridY(ypos(value), fmt(value, ticks.step));
        } else {
            for (let value = domain[0]; value <= domain[1] + dy / 100; value += dy)
                p.gridY(ypos(value), item.unit === "γ²" ? String(Math.round(100 * value) / 100) : fmt(value, dy));
        }""")

# the frequency cursor reads the frequencies of the view drawn, and waits while a rectangle is dragged
sub("""    plot.canvas.addEventListener("pointermove", event => {
        if (!result) return;
        const fraction = (event.offsetX - plot.m.l) / plot.pw;
        const frequencies = result.rows[0];
        const [fLo, fHi] = freqSpan(result, result.method === "impulse");""",
    """    plot.canvas.addEventListener("pointermove", event => {
        if (!result || plot.zoom.drag) return;
        const fraction = (event.offsetX - plot.m.l) / plot.pw;
        const frequencies = result.rows[0];
        const [fLo, fHi] = plot.zoom.last ? plot.zoom.last.x : freqSpan(result, result.method === "impulse");""")

# ---- the loop plot ----
sub("""    const {series, critical, nearest, unit} = data, c = p.ctx;
    let at;
    if (kind === "nyquist") {""",
    """    const {series, critical, nearest, unit} = data, c = p.ctx;
    // the view (Section 9.8): equal scales on a Nyquist plot; another kind of plot or another ratio drops it
    if (polarAxes !== null && polarAxes !== kind + " " + unit) polarZoom.reset();
    polarAxes = kind + " " + unit;
    polarZoom.equal = kind === "nyquist";
    let at;
    if (kind === "nyquist") {""")
sub("""        const side = Math.min(p.pw, p.ph), xr = r * p.pw / side, yr = r * p.ph / side;  // equal scales
        const X = x => (x + xr) / (2 * xr) * p.pw, Y = y => (yr - y) / (2 * yr) * p.ph;
        // a grid step of its own along each axis, the wider one with more lines
        const sx = niceStep(2 * xr, Math.max(4, Math.round(8 * xr / Math.max(xr, yr)))), sy = niceStep(2 * yr, 4);
        for (let x = Math.ceil(-xr / sx - 1e-9) * sx; x <= xr * (1 + 1e-9); x += sx) p.gridX(X(x), fmt(x, sx));
        for (let y = Math.ceil(-yr / sy - 1e-9) * sy; y <= yr * (1 + 1e-9); y += sy) p.gridY(Y(y), fmt(y, sy));""",
    """        const side = Math.min(p.pw, p.ph), xr = r * p.pw / side, yr = r * p.ph / side;  // equal scales
        const view = polarZoom.view({x: [-xr, xr], y: [-yr, yr]});
        const [x0, x1] = view.x, [y0, y1] = view.y, wx = x1 - x0, wy = y1 - y0;
        const X = x => (x - x0) / wx * p.pw, Y = y => (y1 - y) / wy * p.ph;
        // a grid step of its own along each axis, the wider one with more lines
        const sx = niceStep(wx, Math.max(4, Math.round(8 * wx / Math.max(wx, wy)))), sy = niceStep(wy, 4);
        for (let x = Math.ceil(x0 / sx - 1e-9) * sx; x <= x1 + sx * 1e-9; x += sx) p.gridX(X(x), fmt(x, sx));
        for (let y = Math.ceil(y0 / sy - 1e-9) * sy; y <= y1 + sy * 1e-9; y += sy) p.gridY(Y(y), fmt(y, sy));""")
sub("""        let x0 = Math.min(...degs, near) - 10, x1 = Math.max(...degs, near) + 10;
        const xs = x1 - x0 > 720 ? 180 : x1 - x0 > 270 ? 90 : 45;
        x0 = Math.floor(x0 / xs) * xs;
        x1 = Math.ceil(x1 / xs) * xs;
        let y0 = Math.min(0, ...dbs), y1 = Math.max(0, ...dbs);
        const ys = niceStep(Math.max(10, y1 - y0), 6);
        y0 = Math.floor(y0 / ys) * ys;
        y1 = Math.max(Math.ceil(y1 / ys) * ys, ys);  // a step above 0 dB, so that the critical points stand clear
        if (y0 >= 0) y0 = -ys;
        const X = d => (d - x0) / (x1 - x0) * p.pw, Y = v => (y1 - v) / (y1 - y0) * p.ph;
        for (let d = x0; d <= x1 + 1e-9; d += xs) p.gridX(X(d), fmt(d, xs));
        for (let v = y0; v <= y1 + 1e-9; v += ys) p.gridY(Y(v), fmt(v, ys));""",
    """        let x0 = Math.min(...degs, near) - 10, x1 = Math.max(...degs, near) + 10;
        let xs = x1 - x0 > 720 ? 180 : x1 - x0 > 270 ? 90 : 45;
        x0 = Math.floor(x0 / xs) * xs;
        x1 = Math.ceil(x1 / xs) * xs;
        let y0 = Math.min(0, ...dbs), y1 = Math.max(0, ...dbs);
        let ys = niceStep(Math.max(10, y1 - y0), 6);
        y0 = Math.floor(y0 / ys) * ys;
        y1 = Math.max(Math.ceil(y1 / ys) * ys, ys);  // a step above 0 dB, so that the critical points stand clear
        if (y0 >= 0) y0 = -ys;
        const view = polarZoom.view({x: [x0, x1], y: [y0, y1]});
        if (view.xZoomed) {  // the phase in steps of 180, 90 or 45 degrees while they give enough lines, then finer
            [x0, x1] = view.x;
            const w = x1 - x0;
            xs = w > 720 ? 180 : w > 270 ? 90 : w > 135 ? 45 : niceStep(w, 6);
        }
        if (view.yZoomed) {
            [y0, y1] = view.y;
            ys = niceStep(y1 - y0, 6);
        }
        const X = d => (d - x0) / (x1 - x0) * p.pw, Y = v => (y1 - v) / (y1 - y0) * p.ph;
        for (let d = Math.ceil(x0 / xs - 1e-9) * xs; d <= x1 + xs * 1e-9; d += xs) p.gridX(X(d), fmt(d, xs));
        for (let v = Math.ceil(y0 / ys - 1e-9) * ys; v <= y1 + ys * 1e-9; v += ys) p.gridY(Y(v), fmt(v, ys));""")
# the Range list is the Nyquist plot's scale control: choosing in it drops the view
sub("""el("polar-range").addEventListener("change", () => requestDraw("polar"));""",
    """el("polar-range").addEventListener("change", () => { polarZoom.reset(); requestDraw("polar"); });""")

# ---- the room decay's cursor ----
sub("""    const frac = Math.max(0, Math.min(1, (event.offsetX - roomPlot.m.l) / roomPlot.pw));
    roomCursor = Math.round(frac * (b.decay_db.length - 1));
    requestDraw("room");""",
    """    if (roomZoom.drag) return;  // a rectangle being dragged
    // the time under the pointer in the view drawn, to the nearest step of the curve
    const stepMs = r && r.decay_step_ms > 0 ? r.decay_step_ms : 5;
    const t = roomZoom.last ? roomZoom.xAt(event.offsetX) :
        (event.offsetX - roomPlot.m.l) / roomPlot.pw * (b.decay_db.length - 1) * stepMs;
    roomCursor = Math.max(0, Math.min(b.decay_db.length - 1, Math.round(t / stepMs)));
    requestDraw("room");""")

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print("fra.js edited;", "CRLF" if crlf else "LF")
