"""The level scale beside the newest slice, where the time axis starts (framework_plan.md, Section 156.15, the user's
choices): anchored replacements in frontend/web/wf3d.js and frontend/web/waterfall.js. Each old text must occur once;
a file that holds the new text already is left.

- wf3d.js, Wf3d.drawLabels (the oblique view of the 3D waterfall window, the zoom window's 3D view and the FRA page's
  decay views): the scale moves from the front slice's left edge to the back slice's right end, a line on the plot
  area's right edge from the back slice's baseline to its full height, its ticks and labels in the right margin; a
  label within 14 px of the back baseline is left out, so that the first time or delay keeps that corner; the unit
  goes above the plot area at the scale, where Plot.frame puts a y unit, as the back slice's top reaches the plot
  area's top;
- waterfall.js, the perspective view: the level scale at the back end of the edge the times take, where the time 0
  stands (perspectiveEdges, perspectiveSegments, perspectiveLabels), and the times placed before the levels, so that
  the first time keeps that corner;
- waterfall.html: the plot's information says where the scale stands.

    python edit_level_scale.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "frontend" / "web"

EDITS = [
    ("wf3d.js",
     """    // The axes' labels: the frequencies under the front slice, as the main page's (frequencyGrid), with their unit at
    // the axis's end; the level scale at the front slice's left edge, a line from its baseline to its full height, with
    // the unit above it: levels in dB from Bottom to Top, or amplitudes from Y's from to Top's in steps of 1, 2 or 5 times
    // a power of ten (linearTicks), with the unit's prefix (CalUnits.prefix: mV, µPa; FS takes none); and the times at
    // the slices' right ends, from the back slice's age (0 at the newest) toward the front, each kept 16 px from the
    // last; dt is the time between two slices (s), 0 for none.""",
     """    // The axes' labels: the frequencies under the front slice, as the main page's (frequencyGrid), with their unit at
    // the axis's end; the level scale at the back slice's right end, where the times start (framework_plan.md, Section
    // 156.15), a line on the plot area's right edge from the back slice's baseline to its full height, its labels in
    // the right margin, a label within 14 px of that baseline left out so that the first time (or a page's first delay)
    // keeps the corner, and its unit above the plot area at the scale, where Plot.frame puts a y unit, as the back
    // slice's top lies at or near the plot area's top (at most n - 2 device pixels below it, Eq. 296's step being
    // rounded down): levels in dB from Bottom to Top, or amplitudes from Y's from to Top's in steps of 1, 2 or 5 times
    // a power of ten (linearTicks), with the unit's prefix (CalUnits.prefix: mV, µPa; FS takes none); and the times at
    // the slices' right ends, from the back slice's age (0 at the newest) toward the front, each kept 16 px from the
    // last; dt is the time between two slices (s), 0 for none."""),
    ("wf3d.js",
     """        const yb = Y(g.yFront), ht = g.hs / g.dpr;
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(P.m.l + 0.5, yb); c.lineTo(P.m.l + 0.5, yb - ht); c.stroke();
        c.textAlign = "right"; c.textBaseline = "middle";
        const tick = (frac, text) => {  // frac: 0 at the baseline, 1 at the full height
            const y = yb - frac * ht;
            const ly = lineAt(y, P.dpr);
            c.beginPath(); c.moveTo(P.m.l - 4, ly); c.lineTo(P.m.l, ly); c.stroke();
            if (P.roomY(y)) c.fillText(text, P.m.l - 6, y);
        };""",
     """        const xr = P.m.l + P.pw, yb = Y(g.y0), ht = g.hs / g.dpr;  // the plot area's right edge, the back baseline
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(xr - 0.5, yb); c.lineTo(xr - 0.5, yb - ht); c.stroke();
        c.textAlign = "left"; c.textBaseline = "middle";
        const tick = (frac, text) => {  // frac: 0 at the baseline, 1 at the full height
            const y = yb - frac * ht;
            const ly = lineAt(y, P.dpr);
            c.beginPath(); c.moveTo(xr, ly); c.lineTo(xr + 4, ly); c.stroke();
            if (yb - y >= 14 && P.roomY(y)) c.fillText(text, xr + 6, y);
        };"""),
    ("wf3d.js",
     """        c.textBaseline = "bottom";
        c.fillText(shownUnit, P.m.l - 6, yb - ht - 10);""",
     """        c.textAlign = "right"; c.textBaseline = "bottom";
        c.fillText(shownUnit, xr, P.m.t - 5);"""),
    ("waterfall.js",
     """// The edges the scales stand on, those nearer the camera (the user's choice, framework_plan.md, Section 156.14), so
// that the slices do not hide them: the frequencies along the floor's front edge (z = 0.5) while the camera is in front
// of the box's middle, else along its back edge; the times along its left edge (x = -0.5) while the camera is left of
// the middle, else along its right edge; the level scale at the corner where the two meet. The times' ticks point out
// of the box along x, the level scale's along x or z, whichever is the longer on the screen (A: the plot area).
function perspectiveEdges(cam, A) {
    const fz = cam.eye[2] >= 0 ? 0.5 : -0.5, tx = cam.eye[0] < 0 ? -0.5 : 0.5;
    const onScreen = d => {
        const a = cam.project([tx, 0, fz]), b = cam.project([tx + d[0] * TICK, 0, fz + d[2] * TICK]);
        return a && b ? Math.hypot((b[0] - a[0]) * A.w, (b[1] - a[1]) * A.h) : 0;
    };
    const ox = [Math.sign(tx), 0, 0], oz = [0, 0, Math.sign(fz)];
    return {fz, tx, levelOut: onScreen(ox) >= onScreen(oz) ? ox : oz};
}""",
     """// The edges the scales stand on (the user's choices, framework_plan.md, Sections 156.14 and 156.15): the frequencies
// along the floor's front edge (z = 0.5) while the camera is in front of the box's middle, else along its back edge;
// the times along its left edge (x = -0.5) while the camera is left of the middle, else along its right edge, both the
// nearer ones, so that the slices do not hide them; the level scale at the back end of the times' edge (z = lz = -0.5),
// where the time 0 stands, beside the newest slice. The times' ticks point out of the box along x, the level scale's
// along x or out of the back along z, whichever is the longer on the screen (A: the plot area).
function perspectiveEdges(cam, A) {
    const fz = cam.eye[2] >= 0 ? 0.5 : -0.5, tx = cam.eye[0] < 0 ? -0.5 : 0.5, lz = -0.5;
    const onScreen = d => {
        const a = cam.project([tx, 0, lz]), b = cam.project([tx + d[0] * TICK, 0, lz + d[2] * TICK]);
        return a && b ? Math.hypot((b[0] - a[0]) * A.w, (b[1] - a[1]) * A.h) : 0;
    };
    const ox = [Math.sign(tx), 0, 0], oz = [0, 0, -1];
    return {fz, tx, lz, levelOut: onScreen(ox) >= onScreen(oz) ? ox : oz};
}"""),
    ("waterfall.js",
     """    const T = perspectiveTicks(ax, sc, boxH), {fz, tx, levelOut: L} = E;
    const grid = SgramGl.rgba(cssVar("--grid")), edge = SgramGl.rgba(cssVar("--frame"));""",
     """    const T = perspectiveTicks(ax, sc, boxH), {tx, lz, levelOut: L} = E;
    const grid = SgramGl.rgba(cssVar("--grid")), edge = SgramGl.rgba(cssVar("--frame"));"""),
    ("waterfall.js",
     """    s.push([[tx, 0, fz], [tx, boxH, fz], edge]);
    for (const o of T.level) s.push([[tx, o.y, fz], [tx + L[0] * TICK, o.y, fz + L[2] * TICK], edge]);""",
     """    s.push([[tx, 0, lz], [tx, boxH, lz], edge]);
    for (const o of T.level) s.push([[tx, o.y, lz], [tx + L[0] * TICK, o.y, lz + L[2] * TICK], edge]);"""),
    ("waterfall.js",
     """// left out where it would overlap a label placed before it, of any scale. The units come first and always show: the
// frequency axis's at its high end, the level scale's over its vertical, the time's on the first time placed. A level
// or a time within 16 px of the one before is left out, and a label whose place lies behind the camera or outside the
// plot.""",
     """// left out where it would overlap a label placed before it, of any scale. The units come first and always show: the
// frequency axis's at its high end, the level scale's over its vertical, the time's on the first time placed; then the
// frequencies, the times and the levels, so that the first time keeps the corner where the level scale stands. A level
// or a time within 16 px of the one before is left out, and a label whose place lies behind the camera or outside the
// plot."""),
    ("waterfall.js",
     """    const {cam, A, boxH, E} = persp, T = perspectiveTicks(ax, sc, boxH), {fz, tx, levelOut: L} = E;""",
     """    const {cam, A, boxH, E} = persp, T = perspectiveTicks(ax, sc, boxH), {fz, tx, lz, levelOut: L} = E;"""),
    ("waterfall.js",
     """    const fa = proj([-0.5, 0, fz]), fb = proj([0.5, 0, fz]), c0 = proj([tx, 0, fz]), c1 = proj([tx, boxH, fz]);""",
     """    const fa = proj([-0.5, 0, fz]), fb = proj([0.5, 0, fz]), c0 = proj([tx, 0, lz]), c1 = proj([tx, boxH, lz]);"""),
    ("waterfall.js",
     """    const hi = at([0.5, 0, fz]), top = at([tx, boxH, fz]);""",
     """    const hi = at([0.5, 0, fz]), top = at([tx, boxH, lz]);"""),
    ("waterfall.js",
     """    if (nl) along(T.level, o => [tx + L[0] * TICK, o.y, fz + L[2] * TICK], o => o.text, nl);
    const timeText = (o, first) => o.text + (first ? ` ${T.timeUnit}` : "");
    if (nt) along(T.time, o => [tx + Math.sign(tx) * TICK, 0, o.z], timeText, nt);""",
     """    const timeText = (o, first) => o.text + (first ? ` ${T.timeUnit}` : "");
    if (nt) along(T.time, o => [tx + Math.sign(tx) * TICK, 0, o.z], timeText, nt);
    if (nl) along(T.level, o => [tx + L[0] * TICK, o.y, lz + L[2] * TICK], o => o.text, nl);"""),
    ("waterfall.html",
     """<span class="info-item">• The level scale stands at the front slice's left edge, and the times at the slices' right ends count back from the newest.""",
     """<span class="info-item">• The level scale stands at the newest slice's right end, where the times start, its unit above the plot, and the times at the slices' right ends count back from the newest."""),
]


def main():
    made = there = 0
    for name, old, new in EDITS:
        p = ROOT / name
        s = p.read_text(encoding="utf-8")
        if new in s:
            there += 1
            continue
        assert s.count(old) == 1, (name, s.count(old), old[:70])
        p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")
        made += 1
    print(f"{made} edits applied, {there} there already")


if __name__ == "__main__":
    main()
