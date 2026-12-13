"""calibration.js: zooming the Calibration page's two plots (interfaces.md, Section 9.8). Gain and phase share one
ZoomGroup and, as they share one heading, one set of buttons (zoomButtons with a list): Zoom arms both, a rectangle on
either is taken by that plot, Undo and Home act on both. A zoomed axis's grid comes from the view: the frequencies by
zoomFrequencyTicks, the values by linearTicks.
Usage: python edit_calibration_zoom.py <path to frontend/web/calibration.js>"""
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


sub("""const phasePlot = new Plot($("phase"), 18, () => requestDraw(), {boxedAxes: true});
""",
    """const phasePlot = new Plot($("phase"), 18, () => requestDraw(), {boxedAxes: true});
// Zooming (interfaces.md, Section 9.8): the gain and the phase share one x view and one list of steps, and one set of
// buttons in their one heading.
const calZoom = new ZoomGroup();
zoomButtons("cal-plot", [plot, phasePlot].map(p => new Zoom(p, {group: calZoom, onChange: () => requestDraw()})));
""")

sub("""    const fmin = Math.min(...traces.map(tr => tr.f[0])), fmax = Math.max(...traces.map(tr => tr.f.at(-1)));
    const lo = Math.log10(fmin), hi = Math.log10(fmax);
    const xpos = x => p.pw * (Math.log10(x) - lo) / (hi - lo);
    const phase = suffix === "_deg";""",
    """    const homeMin = Math.min(...traces.map(tr => tr.f[0])), homeMax = Math.max(...traces.map(tr => tr.f.at(-1)));
    const phase = suffix === "_deg";""")
sub("""    const ypos = v => p.ph * (domain[1] - v) / (domain[1] - domain[0]);
    for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
        for (const m of [1, 2, 5]) {
            const x = m * 10 ** d;
            if (x >= fmin && x <= fmax) p.gridX(xpos(x), logFrequencyLabel(x, p.pw / (hi - lo)));
        }
    for (let v = domain[0]; v <= domain[1] + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));""",
    """    // the view (Section 9.8): the frequencies shared by the two plots, y of this plot alone
    const view = p.zoom.view({x: [homeMin, homeMax], xlog: true, y: domain});
    const [fmin, fmax] = view.x;
    const lo = Math.log10(fmin), hi = Math.log10(fmax);
    const xpos = x => p.pw * (Math.log10(x) - lo) / (hi - lo);
    if (view.yZoomed) domain = view.y;
    const ypos = v => p.ph * (domain[1] - v) / (domain[1] - domain[0]);
    if (view.xZoomed) {
        for (const [x, label] of zoomFrequencyTicks(fmin, fmax, p.pw / (hi - lo))) p.gridX(xpos(x), label);
    } else {
        for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
            for (const m of [1, 2, 5]) {
                const x = m * 10 ** d;
                if (x >= fmin && x <= fmax) p.gridX(xpos(x), logFrequencyLabel(x, p.pw / (hi - lo)));
            }
    }
    if (view.yZoomed) {
        const ticks = linearTicks(domain[0], domain[1], 5);
        for (const v of ticks.values) p.gridY(ypos(v), fmt(v, ticks.step));
    } else {
        for (let v = domain[0]; v <= domain[1] + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));
    }""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("calibration.js edited;", "CRLF" if crlf else "LF")
