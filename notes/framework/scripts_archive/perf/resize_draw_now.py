"""Pages on weak computers: a resized plot drawn at once. display.js's scheduler gets request.now(which), which draws
the marked plots in the same task, and every page's resize hook uses it for the resized plot only: a resize empties
the canvas, and the browser runs resize observers after the frame's animation-frame callbacks, so a draw left for the
next frame showed the plot empty for a frame, and for as long as a window or a separator was dragged (the Sweeps and
FRA pages drew at once before they went through the scheduler). Keeps line ends.

    python resize_draw_now.py <frontend folder>"""
import pathlib
import sys

fe = pathlib.Path(sys.argv[1])


def edit(name, pairs):
    p = fe / name
    b = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in b else "\n"
    for old, new in pairs:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        assert b.count(o) == 1, (name, old[:80], b.count(o))
        b = b.replace(o, n)
    p.write_bytes(b.encode("utf-8"))
    print("edited", name)


edit("web/display.js", [
    ("""        return which => {
            for (const p of typeof which === "string" ? [which] : Array.isArray(which) ? which : names) dirty.add(p);
            ask();
        };""",
     """        const mark = which => {
            for (const p of typeof which === "string" ? [which] : Array.isArray(which) ? which : names) dirty.add(p);
        };
        const request = which => {
            mark(which);
            ask();
        };
        // now(which): what is marked is drawn at once, for a canvas that a resize has just emptied: the browser runs
        // resize observers after the frame's animation-frame callbacks, so a draw left for the next frame would show
        // the plot empty for a frame, and for as long as a window or a separator is dragged. A frame already asked for
        // then finds nothing marked.
        request.now = which => {
            mark(which);
            const due = new Set(dirty);
            dirty.clear();
            draw(due);
        };
        return request;"""),
])

edit("web/app.js", [
    ("""const scopePlot = new Plot($("scope"), 14, onResize);
const specPlot = new Plot($("spectrum"), 70, onResize);
const sgramPlot = new Plot($("spectrogram"), 70, onResize);""",
     """const scopePlot = new Plot($("scope"), 14, () => onResize("scope"));
const specPlot = new Plot($("spectrum"), 70, () => onResize("spectrum"));
const sgramPlot = new Plot($("spectrogram"), 70, () => onResize("spectrogram"));"""),
    ("""function onResize() {
    requestDraw();""",
     """function onResize(which) {
    drawMarked.now(which);  // at once: the resize emptied the canvas (display.js, now)"""),
])

edit("web/generator.js", [
    ("""const timePlot = new Plot($("ptime"), 14, () => requestDraw("time"));
const freqPlot = new Plot($("pfreq"), 14, () => requestDraw("freq"));""",
     """const timePlot = new Plot($("ptime"), 14, () => requestPlots.now("time"));  // at once: the resize emptied it
const freqPlot = new Plot($("pfreq"), 14, () => requestPlots.now("freq"));"""),
])

edit("web/sweeps.js", [
    ("""    plot: new Plot($("sw-c-" + q), 18, () => requestDraw(q), {boxedAxes: true}),""",
     """    plot: new Plot($("sw-c-" + q), 18, () => requestDraw(q, true), {boxedAxes: true}),  // at once after a resize"""),
    ("""function requestDraw(which) {
    const names = typeof which === "string" ? [which] : Array.isArray(which) ? which : null;
    for (const item of plots) if (!names || names.includes(item.q)) item.stale = true;
    markPlots(which);
}""",
     """function requestDraw(which, now = false) {
    const names = typeof which === "string" ? [which] : Array.isArray(which) ? which : null;
    for (const item of plots) if (!names || names.includes(item.q)) item.stale = true;
    if (now) markPlots.now(which); else markPlots(which);  // now: after a resize, which emptied the canvas
}"""),
])

edit("web/fra.js", [
    ("""    plot: new Plot(el(config.id), 18, () => requestDraw(config.id), {boxedAxes: true}),""",
     """    plot: new Plot(el(config.id), 18, () => requestDraw.now(config.id), {boxedAxes: true}),  // at once"""),
    ("""const roomPlot = new Plot(el("room-decay"), 18, () => requestDraw("room"), {boxedAxes: true});
const impulsePlot = new Plot(el("impulse"), 20, () => requestDraw("impulse"), {boxedAxes: true});""",
     """const roomPlot = new Plot(el("room-decay"), 18, () => requestDraw.now("room"), {boxedAxes: true});
const impulsePlot = new Plot(el("impulse"), 20, () => requestDraw.now("impulse"), {boxedAxes: true});"""),
])

edit("web/lockin.js", [
    ("""    constructor(canvas, marginRight) {
        this.canvas = canvas;""",
     """    constructor(canvas, marginRight, name) {
        this.canvas = canvas;
        this.name = name;  // its name for requestDraw"""),
    ("""        new ResizeObserver(() => { this.resize(); requestDraw(); }).observe(canvas);""",
     """        // drawn at once after a resize, which emptied the canvas (display.js, now)
        new ResizeObserver(() => { this.resize(); requestDraw(this.name, true); }).observe(canvas);"""),
    ("""const strip = new Plot($("li-strip"), 14);
const polar = new Plot($("li-polar"), 14);
const phasor = new Plot($("li-phasor"), 8);""",
     """const strip = new Plot($("li-strip"), 14, "strip");
const polar = new Plot($("li-polar"), 14, "polar");
const phasor = new Plot($("li-phasor"), 8, "phasor");"""),
    ("""function requestDraw(which) {
    drawMarked(which);
}""",
     """function requestDraw(which, now = false) {
    if (now) drawMarked.now(which); else drawMarked(which);
}"""),
])

edit("web/meters.js", [
    ("""trendPlot = new Plot($("mt-tr-plot"), 16, scheduleTrend);""",
     """trendPlot = new Plot($("mt-tr-plot"), 16, () => requestDraw.now("trend"));  // at once after a resize"""),
])

edit("web/histogram.js", [
    ("""new Plot($("mt-hist-plot"), 16, schedule)""",
     """new Plot($("mt-hist-plot"), 16, () => requestDraw.now("histogram"))"""),
])
