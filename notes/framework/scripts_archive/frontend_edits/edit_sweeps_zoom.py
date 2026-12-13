"""sweeps.js: zooming the Sweeps page's plots (interfaces.md, Section 9.8).
- Its own logTicks (the 1, 2 and 5 of each decade) is renamed decadeTicks: as a top-level function of a script loaded
  after plot.js it replaced plot.js's logTicks, on which the zoomed grids rely.
- The plots share one ZoomGroup over the swept quantity, each with its own y. The view is taken where a plot's geometry
  is worked out (plotGeometry), and the zoom's state is part of what that geometry is kept for; another axis kind or
  unit on x drops the shared x view, another unit on a plot's y drops its y view.
- A zoomed axis's grid comes from the view; the cursor searches only the points inside the plot area and waits while
  a rectangle is dragged.
Usage: python edit_sweeps_zoom.py <path to frontend/web/sweeps.js>"""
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


sub("""function requestDraw(which, now = false) {
    const names = typeof which === "string" ? [which] : Array.isArray(which) ? which : null;
    for (const item of plots) if (!names || names.includes(item.q)) item.stale = true;
    if (now) markPlots.now(which); else markPlots(which);  // now: after a resize, which emptied the canvas
}
""",
    """function requestDraw(which, now = false) {
    const names = typeof which === "string" ? [which] : Array.isArray(which) ? which : null;
    for (const item of plots) if (!names || names.includes(item.q)) item.stale = true;
    if (now) markPlots.now(which); else markPlots(which);  // now: after a resize, which emptied the canvas
}
// Zooming (interfaces.md, Section 9.8): the plots share one x view over the swept quantity and one list of steps.
const sweepZoom = new ZoomGroup();
for (const item of plots)
    zoomButtons("sw-c-" + item.q, new Zoom(item.plot, {group: sweepZoom, onChange: () => requestDraw(item.q)}));
// The zoom's state, as part of what a plot's geometry is kept for (plotGeometry).
const zoomState = p => JSON.stringify([p.zoom.group.x, p.zoom.yView]);
""")

sub("""function logTicks(x0, x1) {
    const ticks = [];""",
    """// The 1, 2 and 5 of each decade from x0 to x1: the grid of a logarithmic axis at home. (Not logTicks: plot.js has a
// logTicks of its own, which the zoomed grids use, and a top-level function of this script would replace it.)
function decadeTicks(x0, x1) {
    const ticks = [];""")

sub("""    if (old && old.d === d && old.w === p.w && old.h === p.h && old.ml === m.l && old.mr === m.r && old.mt === m.t &&
        old.mb === m.b) return old;
    const g = item.geom = {d, w: p.w, h: p.h, ml: m.l, mr: m.r, mt: m.t, mb: m.b, empty: "", lines: [], hits: 0};""",
    """    if (old && old.d === d && old.w === p.w && old.h === p.h && old.ml === m.l && old.mr === m.r && old.mt === m.t &&
        old.mb === m.b && old.zoom === zoomState(p)) return old;
    const g = item.geom = {d, w: p.w, h: p.h, ml: m.l, mr: m.r, mt: m.t, mb: m.b, empty: "", lines: [], hits: 0,
                           zoom: zoomState(p)};""")

sub("""    const pw = p.pw, ph = p.ph;
    const xpos = ax.log ? v => pw * Math.log10(v / x0) / Math.log10(x1 / x0) : v => pw * (v - x0) / (x1 - x0);
    const dy = niceStep(Math.max(item.q === "gain" || item.q === "phase" ? 1 : 10, top - bottom + 0.2), 5);
    const lo = Math.floor((bottom - 0.1) / dy) * dy, hi = Math.ceil((top + 0.1) / dy) * dy;
    const ypos = v => ph * (hi - v) / (hi - lo);
    Object.assign(g, {x0, x1, dy, lo, hi, xpos, ypos, hits, hitX: new Float64Array(hits),""",
    """    const pw = p.pw, ph = p.ph;
    let dy = niceStep(Math.max(item.q === "gain" || item.q === "phase" ? 1 : 10, top - bottom + 0.2), 5);
    let lo = Math.floor((bottom - 0.1) / dy) * dy, hi = Math.ceil((top + 0.1) / dy) * dy;
    // the view (Section 9.8): another axis kind or unit on x drops the shared x view, another unit on y this plot's y
    // view; then the swept quantity's range shared by the plots and y of this plot alone
    const xAxis = ax.kind + "|" + ax.unit, yAxis = Q.unit(d.u);
    if (sweepZoom.xAxis !== undefined && sweepZoom.xAxis !== xAxis) p.zoom.reset("x");
    sweepZoom.xAxis = xAxis;
    if (item.yAxis !== undefined && item.yAxis !== yAxis) p.zoom.reset("y");
    item.yAxis = yAxis;
    const view = p.zoom.view({x: [x0, x1], xlog: ax.log, y: [lo, hi]});
    [x0, x1] = view.x;
    if (view.yZoomed) {
        [lo, hi] = view.y;
        dy = niceStep(hi - lo, 5);
    }
    g.zoom = zoomState(p);
    const xpos = ax.log ? v => pw * Math.log10(v / x0) / Math.log10(x1 / x0) : v => pw * (v - x0) / (x1 - x0);
    const ypos = v => ph * (hi - v) / (hi - lo);
    Object.assign(g, {x0, x1, dy, lo, hi, xZoomed: view.xZoomed, xpos, ypos, hits, hitX: new Float64Array(hits),""")

sub("""    const {x0, x1, dy, lo, hi, xpos, ypos} = g;
    if (ax.log) for (const v of logTicks(x0, x1)) p.gridX(xpos(v), tickText(v, ax.unit, p.pw / Math.log10(x1 / x0)));
    else {
        const dx = niceStep(x1 - x0, p.pw < 360 ? 5 : 9);
        for (let v = Math.ceil(x0 / dx) * dx; v <= x1 + dx / 100; v += dx) p.gridX(xpos(v), fmt(v, dx));
    }
    for (let v = lo; v <= hi + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));""",
    """    const {x0, x1, dy, lo, hi, xpos, ypos} = g;
    const density = p.pw / Math.log10(x1 / x0);
    if (ax.log && g.xZoomed) {  // a zoomed logarithmic axis: the lines of plot.js's grids (Section 9.8)
        const step = Math.log10(x1 / x0) < 0.3 ? linearTicks(x0, x1, 5).step : null;
        const ticks = ax.unit === "Hz" ? zoomFrequencyTicks(x0, x1, density) :
            logTicks(x0, x1).map(v => [v, step !== null ? fmt(v, step) : tickText(v, ax.unit, density)]);
        for (const [v, label] of ticks) p.gridX(xpos(v), label);
    } else if (ax.log) {
        for (const v of decadeTicks(x0, x1)) p.gridX(xpos(v), tickText(v, ax.unit, density));
    } else {
        const dx = niceStep(x1 - x0, p.pw < 360 ? 5 : 9);
        for (let v = Math.ceil(x0 / dx) * dx; v <= x1 + dx / 100; v += dx) p.gridX(xpos(v), fmt(v, dx));
    }
    for (let v = Math.ceil(lo / dy - 1e-9) * dy; v <= hi + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));""")

sub("""    item.plot.canvas.addEventListener("pointermove", ev => {
        const g = item.geom;
        if (!g || !g.hits) return;
        let best = -1, bd = Infinity;
        for (let k = 0; k < g.hits; k++) {
            const dd = (g.hitX[k] - ev.offsetX) ** 2 + (g.hitY[k] - ev.offsetY) ** 2;""",
    """    item.plot.canvas.addEventListener("pointermove", ev => {
        const g = item.geom, P = item.plot;
        if (!g || !g.hits || P.zoom.drag) return;  // not while a zoom's rectangle is dragged
        // the points inside the plot area only: a zoom leaves some outside it
        const left = P.m.l - 0.5, right = P.m.l + P.pw + 0.5, top = P.m.t - 0.5, bottom = P.m.t + P.ph + 0.5;
        let best = -1, bd = Infinity;
        for (let k = 0; k < g.hits; k++) {
            if (g.hitX[k] < left || g.hitX[k] > right || g.hitY[k] < top || g.hitY[k] > bottom) continue;
            const dd = (g.hitX[k] - ev.offsetX) ** 2 + (g.hitY[k] - ev.offsetY) ** 2;""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("sweeps.js edited;", "CRLF" if crlf else "LF")
