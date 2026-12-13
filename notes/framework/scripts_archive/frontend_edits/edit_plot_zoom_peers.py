"""plot.js (interfaces.md, Section 9.8):
- the click a browser sends after the button's release over the canvas belongs to the rectangle (or to the click with
  Zoom on that rule 4 ignores), not to the page: a page that pins its cursor on a click (Impedance) would pin it;
- zoomButtons() takes one Zoom or a list of Zooms of one group that share one heading (the Calibration page's gain
  and phase): Zoom arms the rectangle on every plot of the list, and a rectangle taken on one turns them all off.
Usage: python edit_plot_zoom_peers.py <path to frontend/web/plot.js>"""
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


sub("""        const r = {l: Math.min(d.x0, d.x1), r: Math.max(d.x0, d.x1), t: Math.min(d.y0, d.y1), b: Math.max(d.y0, d.y1)};
        if (this.take(r)) this.setActive(false);  // one rectangle per press of the button
    }""",
    """        const r = {l: Math.min(d.x0, d.x1), r: Math.max(d.x0, d.x1), t: Math.min(d.y0, d.y1), b: Math.max(d.y0, d.y1)};
        this.swallowClick();
        // one rectangle per press of the button, for every plot that shares the button
        if (this.take(r)) for (const z of this.peers || [this]) z.setActive(false);
    }
    // The click the browser sends after the button's release belongs to the rectangle (or to the click that rule 4
    // ignores), not to the page: a page that pins its cursor on a click (Impedance) would otherwise pin it there. It is
    // stopped once, in the capture phase at the canvas, or forgotten after half a second.
    swallowClick() {
        const c = this.plot.canvas;
        if (!c || !c.addEventListener || !c.removeEventListener) return;
        let timer = null;
        const done = () => { c.removeEventListener("click", stop, true); clearTimeout(timer); };
        const stop = e => { e.stopImmediatePropagation(); e.preventDefault(); done(); };
        c.addEventListener("click", stop, true);
        timer = setTimeout(done, 500);
    }""")

sub("""        set(b.zoom, "aria-pressed", this.active ? "true" : "false");""",
    """        set(b.zoom, "aria-pressed", (this.peers || [this]).some(z => z.active) ? "true" : "false");""")

sub("""// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom. Where the page's HTML has
// none, they are made in a span.zoom-tools in the plot's heading (the .plot-head beside the canvas, else that of the
// .panel holding it), before its scale controls (.scales) or else its window buttons (.caption).
function zoomButtons(prefix, zoom) {""",
    """// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom, or to a list of Zooms of one
// group whose plots share one heading (each plot then takes the rectangle drawn on it, and Zoom turns off for all once
// one is taken). Where the page's HTML has none, they are made in a span.zoom-tools in the heading of the first plot
// (the .plot-head beside the canvas, else that of the .panel holding it), before its scale controls (.scales) or else
// its window buttons (.caption). Returns what it was given.
function zoomButtons(prefix, zooms) {
    const list = Array.isArray(zooms) ? zooms : [zooms], zoom = list[0];""")
sub("""    zoom.buttons = {zoom: get(prefix + "-zoom"), undo: get(prefix + "-undo"), home: get(prefix + "-home")};
    const {zoom: z, undo, home} = zoom.buttons;
    if (z) z.addEventListener("click", () => zoom.setActive(!zoom.active));
    if (undo) undo.addEventListener("click", () => zoom.undo());
    if (home) home.addEventListener("click", () => zoom.home());
    zoom.refreshButtons();
    return zoom;
}""",
    """    const buttons = {zoom: get(prefix + "-zoom"), undo: get(prefix + "-undo"), home: get(prefix + "-home")};
    for (const z of list) {
        z.buttons = buttons;
        z.peers = list;
    }
    if (buttons.zoom) buttons.zoom.addEventListener("click", () => {
        const on = !list.some(z => z.active);
        for (const z of list) z.setActive(on);
    });
    if (buttons.undo) buttons.undo.addEventListener("click", () => zoom.undo());
    if (buttons.home) buttons.home.addEventListener("click", () => zoom.home());
    zoom.refreshButtons();
    return zooms;
}""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("plot.js edited;", "CRLF" if crlf else "LF")
