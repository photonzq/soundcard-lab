"""plot.js (interfaces.md, Section 9.8): a Zoom with a second y axis (the Meters trend's right-hand axis, for a second
unit). home.y2 gives its home range; a rectangle that takes y takes the same rows of pixels on the second axis; Undo,
Home and reset("y") act on both; view() returns y2 and y2Zoomed.
Usage: python edit_plot_zoom_y2.py <path to frontend/web/plot.js>"""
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


sub("""        this.steps = [];  // the views before each rectangle taken: {x, y: [one per member]}""",
    """        this.steps = [];  // the views before each rectangle taken: {x, y: [one per member], y2: [one per member]}""")
sub("""    snapshot() { return {x: this.x && this.x.slice(), y: this.members.map(z => z.yView && z.yView.slice())}; }
    restore(s) {
        this.x = s.x;
        this.members.forEach((z, i) => { z.yView = s.y[i]; });
    }""",
    """    snapshot() {
        return {x: this.x && this.x.slice(), y: this.members.map(z => z.yView && z.yView.slice()),
                y2: this.members.map(z => z.yView2 && z.yView2.slice())};
    }
    restore(s) {
        this.x = s.x;
        this.members.forEach((z, i) => { z.yView = s.y[i]; z.yView2 = s.y2 ? s.y2[i] : null; });
    }""")
sub("""    home() {
        this.steps = [];
        this.x = null;
        for (const z of this.members) z.yView = null;
        this.changed();
    }""",
    """    home() {
        this.steps = [];
        this.x = null;
        for (const z of this.members) z.yView = z.yView2 = null;
        this.changed();
    }""")
sub("""        this.yView = null;
        this.last = null;  // the range of the last draw: {x, y, xlog, ylog}""",
    """        this.yView = null;
        this.yView2 = null;  // a second y axis's view (home.y2), taken with y from the same rows of pixels
        this.last = null;  // the range of the last draw: {x, y, xlog, ylog, y2, y2log}""")
sub("""    // The range to draw: home = {x: [a, b], y: [c, d], xlog, ylog}. Returns {x, y, zoomed, xZoomed, yZoomed}: the
    // ranges, and whether the plot or each axis is drawn over a view (on equal scales a zoom moves both axes).
    view(home) {""",
    """    // The range to draw: home = {x: [a, b], y: [c, d], xlog, ylog}, with y2 and y2log for a second y axis. Returns
    // {x, y, zoomed, xZoomed, yZoomed, y2, y2Zoomed}: the ranges, and whether the plot or each axis is drawn over a
    // view (on equal scales a zoom moves both axes). An x axis that streams (a strip chart) gives its home in absolute
    // time, ending at its newest value: while x is zoomed its view stays, so that the plot stops following time.
    view(home) {""")
sub("""        this.last = {x, y, xlog, ylog};
        this.refreshButtons();
        const both = this.equal && this.zoomed;
        return {x: x.slice(), y: y.slice(), zoomed: this.zoomed,
                xZoomed: both || this.group.x !== null, yZoomed: both || this.yView !== null};
    }""",
    """        const y2log = !!home.y2log, y2 = home.y2 ? (this.yView2 ? this.yView2.slice() : home.y2.slice()) : null;
        this.last = {x, y, xlog, ylog, y2, y2log};
        this.refreshButtons();
        const both = this.equal && this.zoomed;
        return {x: x.slice(), y: y.slice(), zoomed: this.zoomed,
                xZoomed: both || this.group.x !== null, yZoomed: both || this.yView !== null,
                y2: y2 && y2.slice(), y2Zoomed: this.yView2 !== null};
    }""")
sub("""        this.group.steps.push(this.group.snapshot());
        if (nx) this.group.x = nx;
        if (ny) this.yView = ny;
        this.group.changed();
        return true;""",
    """        this.group.steps.push(this.group.snapshot());
        if (nx) this.group.x = nx;
        if (ny) {
            this.yView = ny;
            // a second y axis takes the same rows of pixels
            if (L.y2) this.yView2 = [axisValue(L.y2, L.y2log, 1 - r.b / P.ph), axisValue(L.y2, L.y2log, 1 - r.t / P.ph)];
        }
        this.group.changed();
        return true;""")
sub("""        if (axis !== "y") this.group.x = null;
        if (axis !== "x") this.yView = null;""",
    """        if (axis !== "y") this.group.x = null;
        if (axis !== "x") this.yView = this.yView2 = null;""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("plot.js edited;", "CRLF" if crlf else "LF")
