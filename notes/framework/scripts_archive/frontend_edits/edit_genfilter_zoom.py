"""Zooming the generator's filter editor (interfaces.md, Section 9.8), and a sturdier heading search in plot.js.
- plot.js zoomButtons(): the heading is the .plot-head beside the canvas, else that of the .panel holding it (the FRA
  room decay's canvas sits in a box of its panel), so that a dialog inside a panel never takes the panel's heading.
- genfilter.js: magnitude, phase and group delay share one ZoomGroup; the pole-zero map zooms on equal scales; the
  map's plane list drops its view. The zooms are made with the plots, when the editor first opens.
- polezero.js: PoleZero.draw() draws over the plot's view where the plot has a Zoom, in units of the disk's radius,
  clipped to the plot area.
Usage: python edit_genfilter_zoom.py <frontend/web folder>"""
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
    ("""// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom. Where the page's HTML has
// none, they are made in a span.zoom-tools in the heading of the plot's panel (the .plot-head of the .panel that holds
// the canvas, or of the canvas's parent), before its scale controls (.scales) or else its window buttons (.caption).
function zoomButtons(prefix, zoom) {
    const get = id => (typeof document !== "undefined" && document ? document.getElementById(id) : null);
    const canvas = zoom.plot.canvas;
    const panel = canvas && ((canvas.closest && canvas.closest(".panel")) || canvas.parentElement);
    const head = panel && panel.querySelector ? panel.querySelector(":scope > .plot-head") : null;""",
     """// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom. Where the page's HTML has
// none, they are made in a span.zoom-tools in the plot's heading (the .plot-head beside the canvas, else that of the
// .panel holding it), before its scale controls (.scales) or else its window buttons (.caption).
function zoomButtons(prefix, zoom) {
    const get = id => (typeof document !== "undefined" && document ? document.getElementById(id) : null);
    const canvas = zoom.plot.canvas;
    const headOf = box => (box && box.querySelector ? box.querySelector(":scope > .plot-head") : null);
    const head = canvas ? headOf(canvas.parentElement) || headOf(canvas.closest && canvas.closest(".panel")) : null;"""),
])

edit("genfilter.js", [
    ("""            sel.addEventListener("change", () => { pzMode = sel.value; draw(); });""",
     """            sel.addEventListener("change", () => {
                pzMode = sel.value;
                if (plots) plots.pz.zoom.reset();  // another map: its view goes (interfaces.md, Section 9.8)
                draw();
            });"""),
    ("""    function ensurePlots() {
        if (!plots) plots = {mag: new Plot(canvases.mag, 12, draw), phase: new Plot(canvases.phase, 12, draw),
                             gd: new Plot(canvases.gd, 12, draw), pz: new Plot(canvases.pz, 12, draw)};
    }""",
     """    function ensurePlots() {
        if (plots) return;
        plots = {mag: new Plot(canvases.mag, 12, draw), phase: new Plot(canvases.phase, 12, draw),
                 gd: new Plot(canvases.gd, 12, draw), pz: new Plot(canvases.pz, 12, draw)};
        // zooming (interfaces.md, Section 9.8): the three plots over frequency share one x view and one list of steps;
        // the pole-zero map zooms on equal scales
        const group = new ZoomGroup();
        for (const key of ["mag", "phase", "gd"]) zoomButtons(`gf-${key}`, new Zoom(plots[key], {group, onChange: draw}));
        zoomButtons("gf-pz", new Zoom(plots.pz, {equal: true, onChange: draw}));
    }"""),
    ("""        const ax = freqAxisOf(true, 2 * 0.45 * (view_ ? view_.fs : 48000), 0, 10);
        const X = f => ax.frac(f) * Pl.pw;
        const r = RANGES[key](p ? p[key].filter(v => v !== null && isFinite(v)) : []);
        const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
        frequencyGrid(Pl, ax);
        for (const t of linTicks(r, key === "mag_db" ? 4 : 3)) Pl.gridY(Y(t.v), t.label);""",
     """        const ax = freqAxisOf(true, 2 * 0.45 * (view_ ? view_.fs : 48000), 0, 10);
        const home = RANGES[key](p ? p[key].filter(v => v !== null && isFinite(v)) : []);
        // the view (Section 9.8): the frequencies shared by the three plots, y of this plot alone
        const zv = Pl.zoom.view({x: [ax.fmin, ax.fmax], xlog: true, y: [home.lo, home.hi]});
        const l0 = Math.log10(zv.x[0]), l1 = Math.log10(zv.x[1]), r = {lo: zv.y[0], hi: zv.y[1]};
        const X = f => (Math.log10(f) - l0) / (l1 - l0) * Pl.pw;
        const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
        if (zv.xZoomed) {
            for (const [f, label] of zoomFrequencyTicks(zv.x[0], zv.x[1], Pl.pw / (l1 - l0))) Pl.gridX(X(f), label);
        } else frequencyGrid(Pl, ax);
        for (const t of linTicks(r, key === "mag_db" ? 4 : 3)) Pl.gridY(Y(t.v), t.label);"""),
])

edit("polezero.js", [
    ("""        const c = P.ctx, fs = view && view.fs ? view.fs : 48000;
        const R = Math.max(10, Math.min(P.pw, P.ph) / 2 - 4);
        const cx = P.m.l + P.pw / 2, cy = P.m.t + P.ph / 2;
        const X = u => cx + u * R, Y = v => cy - v * R;""",
     """        const c = P.ctx, fs = view && view.fs ? view.fs : 48000;
        // The map in units of the disk's radius: at home the disk fills the plot's shorter side less 4 px about the
        // area's centre; where the plot has a Zoom (interfaces.md, Section 9.8; equal scales) it is drawn over the view.
        const R0 = Math.max(10, Math.min(P.pw, P.ph) / 2 - 4);
        const zv = P.zoom ? P.zoom.view({x: [-P.pw / (2 * R0), P.pw / (2 * R0)], y: [-P.ph / (2 * R0), P.ph / (2 * R0)]})
            : null;
        const R = zv ? P.pw / (zv.x[1] - zv.x[0]) : R0;
        const cx = zv ? P.m.l - zv.x[0] * R : P.m.l + P.pw / 2, cy = zv ? P.m.t + zv.y[1] * R : P.m.t + P.ph / 2;
        const X = u => cx + u * R, Y = v => cy - v * R;
        P.clip();"""),
    ("""        if (out.beyond) label(`${out.beyond} beyond the radius`, P.m.l + 4, P.m.t + P.ph - 2);
        P.frame(unit, "");""",
     """        P.unclip();
        if (out.beyond) label(`${out.beyond} beyond the radius`, P.m.l + 4, P.m.t + P.ph - 2);
        P.frame(unit, "");"""),
])
