"""X-Y window: an auto range of its own, the stats cleared when nothing is drawn, and a wider window.

frontend/web/xy.js: the shared niceRange spans a fixed 8 grid steps of 1, 2 or 5 times a power of ten, as the
scope's grid needs, so that a trace of +-0.8 got +-2 (40 % of the axis). autoRange rounds each end out to a grid step
instead (about 8 steps over the trace's extent, 5 % room either side): +-0.8 gets +-1.0. Its hysteresis is
niceRange's: the last range stays while the trace is inside it and fills a third of it. When nothing can be drawn (a
min-max trace, no such input, a by-hand range the wrong way round) the frames and rms lines are cleared, since they
would describe a trace not shown.

frontend/web/app.js: the window opens at 980 x 680, where the shared header's links and its right-hand group
(Display, the output indicator, Stop output) fit on one row; below about 850 px the group lies over the last links.

Run from the repository root.

    python edit_xy_auto_range.py"""
from pathlib import Path


def patch(path, edits):
    p = Path(path)
    raw = p.read_bytes().decode()
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        assert s.count(old) == 1, (path, old)
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
    print(f"patched {p}")


patch("frontend/web/xy.js", [
    ('''// The ranges before any zoom: auto (niceRange over the trace, kept while the trace stays inside and fills a third,
// so that the axes do not move with every trace) or by hand''',
     '''// The auto range of one axis, {lo, hi}: the trace's extent with 5 % room either side, its ends rounded out to a grid
// step of 1, 2 or 5 times a power of ten (niceStep, about 8 steps over the extent), so that the trace fills most of the
// axis. (The shared niceRange spans a fixed 8 steps, as the scope's grid needs, which can leave a trace 40 % of the
// axis: +-0.8 gets +-2, here +-1.0.) As niceRange does, the last range is kept while the trace stays inside it and
// fills a third of it, so that the axes do not move with every trace, and a flat trace gets 1 % of its value either
// side.
function autoRange(lo, hi, prev) {
    if (!(hi - lo > 1e-9 * Math.max(Math.abs(lo), Math.abs(hi)))) {
        const pad = lo !== 0 ? Math.abs(lo) * 0.01 : 1e-5;
        lo -= pad; hi += pad;
    }
    if (prev && prev.lo <= lo && prev.hi >= hi && hi - lo >= (prev.hi - prev.lo) / 3) return prev;
    const room = (hi - lo) * 0.05, step = niceStep(hi - lo + 2 * room, 8);
    return {lo: Math.floor((lo - room) / step) * step, hi: Math.ceil((hi + room) / step) * step};
}

// The ranges before any zoom: auto (autoRange over the trace) or by hand'''),
    ('''        autoX = niceRange(bx[0], bx[1], 8, autoX);
        autoY = niceRange(by[0], by[1], 8, autoY);
        x = [autoX.ymin, autoX.ymax];
        y = [autoY.ymin, autoY.ymax];''',
     '''        autoX = autoRange(bx[0], bx[1], autoX);
        autoY = autoRange(by[0], by[1], autoY);
        x = [autoX.lo, autoX.hi];
        y = [autoY.lo, autoY.hi];'''),
    ('''        drawn = null;
        say("xy-cursor", "");
        unitsNote = "";''',
     '''        drawn = null;
        say("xy-cursor", "");
        say("xy-trace", "");  // the frames and rms would describe a trace not shown
        say("xy-stats", "");
        unitsNote = "";'''),
])

patch("frontend/web/app.js", [
    ('''"popup,width=760,height=640"''', '''"popup,width=980,height=680"'''),
])
