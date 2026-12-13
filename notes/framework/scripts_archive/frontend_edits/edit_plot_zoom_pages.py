"""plot.js (interfaces.md, Section 9.8), for the pages' use of the zoom:
- Zoom.view() also says which axes are drawn over a view (xZoomed, yZoomed), so that a page keeps its own grid on an
  axis that follows its home range;
- zoomButtons() finds the plot's heading through the canvas's panel (a canvas may sit in a box of the panel, as the FRA
  room decay's does) and puts the buttons before the scale controls, or before the window buttons (span.caption);
- zoomFrequencyTicks(): the grid lines of a zoomed logarithmic frequency axis with a label for each that fits.
Usage: python edit_plot_zoom_pages.py <path to frontend/web/plot.js>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    assert n == 1, f"{n} matches for: {old[:70]!r}"
    s = s.replace(old, new)


# 1. view(): which axes are zoomed
sub("""    // The range to draw: home = {x: [a, b], y: [c, d], xlog, ylog}. Returns {x, y, zoomed}.
    view(home) {""",
    """    // The range to draw: home = {x: [a, b], y: [c, d], xlog, ylog}. Returns {x, y, zoomed, xZoomed, yZoomed}: the
    // ranges, and whether the plot or each axis is drawn over a view (on equal scales a zoom moves both axes).
    view(home) {""")
sub("""        this.last = {x, y, xlog, ylog};
        this.refreshButtons();
        return {x: x.slice(), y: y.slice(), zoomed: this.zoomed};
    }""",
    """        this.last = {x, y, xlog, ylog};
        this.refreshButtons();
        const both = this.equal && this.zoomed;
        return {x: x.slice(), y: y.slice(), zoomed: this.zoomed,
                xZoomed: both || this.group.x !== null, yZoomed: both || this.yView !== null};
    }""")

# 2. zoomButtons(): the heading through the panel; before the scale controls or the window buttons
sub("""// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom. Where the page's HTML has
// none, they are made in a span.zoom-tools in the heading of the plot's panel (the .plot-head beside its canvas),
// before its scale controls.
function zoomButtons(prefix, zoom) {
    const get = id => (typeof document !== "undefined" && document ? document.getElementById(id) : null);
    const canvas = zoom.plot.canvas, panel = canvas && canvas.parentElement;
    const head = panel && panel.querySelector ? panel.querySelector(":scope > .plot-head") : null;""",
    """// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom. Where the page's HTML has
// none, they are made in a span.zoom-tools in the heading of the plot's panel (the .plot-head of the .panel that holds
// the canvas, or of the canvas's parent), before its scale controls (.scales) or else its window buttons (.caption).
function zoomButtons(prefix, zoom) {
    const get = id => (typeof document !== "undefined" && document ? document.getElementById(id) : null);
    const canvas = zoom.plot.canvas;
    const panel = canvas && ((canvas.closest && canvas.closest(".panel")) || canvas.parentElement);
    const head = panel && panel.querySelector ? panel.querySelector(":scope > .plot-head") : null;""")
sub("""        const scales = head.querySelector(":scope > .scales");
        if (scales) head.insertBefore(tools, scales); else head.appendChild(tools);""",
    """        const before = head.querySelector(":scope > .scales") || head.querySelector(":scope > .caption");
        if (before) head.insertBefore(tools, before); else head.appendChild(tools);""")

# 3. zoomFrequencyTicks()
sub("""function logTicks(a, b) {
    const decades = Math.log10(b / a);
    if (decades < 0.3) return linearTicks(a, b, 5).values;
    const multiples = decades >= 1 ? [1, 2, 5] : [1, 2, 3, 4, 5, 6, 7, 8, 9], out = [];
    for (let e = Math.floor(Math.log10(a)); e <= Math.ceil(Math.log10(b)); e++)
        for (const m of multiples) {
            const v = m * Math.pow(10, e);
            if (v >= a * (1 - 1e-9) && v <= b * (1 + 1e-9)) out.push(v);
        }
    return out;
}
""",
    """function logTicks(a, b) {
    const decades = Math.log10(b / a);
    if (decades < 0.3) return linearTicks(a, b, 5).values;
    const multiples = decades >= 1 ? [1, 2, 5] : [1, 2, 3, 4, 5, 6, 7, 8, 9], out = [];
    for (let e = Math.floor(Math.log10(a)); e <= Math.ceil(Math.log10(b)); e++)
        for (const m of multiples) {
            const v = m * Math.pow(10, e);
            if (v >= a * (1 - 1e-9) && v <= b * (1 + 1e-9)) out.push(v);
        }
    return out;
}

// The grid of a zoomed logarithmic frequency axis from a to b Hz: [f, label] for each of logTicks's lines. Over a decade
// or more the labels are those of the whole axis (logFrequencyLabel, which labels the 1, 2 and 5 of a decade where
// there is room); over less, every line has a label, to the decade's digit (3k) or to the linear grid's step (1.25k),
// and Plot.gridX leaves out the labels that would overlap.
function zoomFrequencyTicks(a, b, pixelsPerDecade) {
    const values = logTicks(a, b), decades = Math.log10(b / a);
    if (decades >= 1) return values.map(f => [f, logFrequencyLabel(f, pixelsPerDecade)]);
    const step = decades < 0.3 ? linearTicks(a, b, 5).step : null;
    return values.map(f => {
        const s = step ?? Math.pow(10, Math.floor(Math.log10(f) + 1e-10));
        return [f, f >= 1000 ? fmt(f / 1000, s / 1000) + "k" : fmt(f, s)];
    });
}
""")

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print("plot.js edited;", "CRLF" if crlf else "LF")
