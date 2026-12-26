"""The perspective view's scales on the edges nearer the camera (framework_plan.md, Section 156.14, the user's choice):
the same replacements in frontend/web/waterfall.js and in edit_webgl_waterfall.py's texts of it, so that that script
still makes the file as it now is. Each replacement's old text must occur once in each file; a file that holds the new
text already is left.

- drawGl: the edges chosen from the camera (perspectiveEdges) and kept with the camera for the labels;
- perspectiveEdges (new): the frequencies on the floor's front or back edge, the times on its left or right edge,
  whichever is nearer the camera, the level scale at the corner where they meet, its ticks along x or z;
- perspectiveSegments: the level scale's vertical and ticks and the times' ticks on those edges;
- perspectiveLabels: each label a few pixels off its edge on the screen, on the side away from the box's middle, and
  left out where it would overlap one placed before it, of any scale; the units always shown.

    python edit_nearer_edges.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
FILES = [ROOT / "frontend" / "web" / "waterfall.js",
         ROOT / "notes" / "framework" / "scripts_archive" / "waterfall_webgl" / "edit_webgl_waterfall.py"]

R = [
    ("""        persp = {cam, A, boxH};
        Object.assign(p, {places: Math.min(g.n, avail), mvp: cam.mvp, boxH, segLw: P.dpr,
                          segs: Wf3dGl.segments(perspectiveSegments(C.ax, sc, boxH))});""",
     """        const E = perspectiveEdges(cam, A);
        persp = {cam, A, boxH, E};
        Object.assign(p, {places: Math.min(g.n, avail), mvp: cam.mvp, boxH, segLw: P.dpr,
                          segs: Wf3dGl.segments(perspectiveSegments(C.ax, sc, boxH, E))});"""),
    ("""\
// The ticks in the box: the frequency grid's across the floor's front edge (x), the level scale's at the front left
// corner as drawLabels gives them (y), and the slices' ages along the floor's right edge (z, from the back slice's).
function perspectiveTicks(ax, sc, boxH) {""",
     """\
// The ticks in the box, at their places along the scales: the frequency grid's across the floor (x), the level scale's
// as drawLabels gives them (y), and the slices' ages from the back slice's (z); the edges they stand on follow the
// camera (perspectiveEdges).
function perspectiveTicks(ax, sc, boxH) {"""),
    ("""\
// The floor's outline, its grid and the scales' ticks, as segments for the renderer (wf3dgl.js, segments): the grid's
// colour for the frequencies' lines, the frame's for the rest.
const TICK = 0.02;  // a tick's length, in the floor's width
function perspectiveSegments(ax, sc, boxH) {
    const T = perspectiveTicks(ax, sc, boxH);
    const grid = SgramGl.rgba(cssVar("--grid")), edge = SgramGl.rgba(cssVar("--frame"));
    const s = [], corner = [[-0.5, 0, -0.5], [0.5, 0, -0.5], [0.5, 0, 0.5], [-0.5, 0, 0.5]];
    for (const o of T.freq) s.push([[o.x, 0, -0.5], [o.x, 0, 0.5], grid]);
    for (let i = 0; i < 4; i++) s.push([corner[i], corner[(i + 1) % 4], edge]);
    s.push([[-0.5, 0, 0.5], [-0.5, boxH, 0.5], edge]);
    for (const o of T.level) s.push([[-0.5, o.y, 0.5], [-0.5 - TICK, o.y, 0.5], edge]);
    for (const o of T.time) s.push([[0.5, 0, o.z], [0.5 + TICK, 0, o.z], edge]);
    return s;
}""",
     """\
// The edges the scales stand on, those nearer the camera (the user's choice, framework_plan.md, Section 156.14), so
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
}

// The floor's outline, its grid and the scales' ticks, as segments for the renderer (wf3dgl.js, segments): the grid's
// colour for the frequencies' lines, the frame's for the rest; the scales on the edges E gives (perspectiveEdges).
const TICK = 0.02;  // a tick's length, in the floor's width
function perspectiveSegments(ax, sc, boxH, E) {
    const T = perspectiveTicks(ax, sc, boxH), {fz, tx, levelOut: L} = E;
    const grid = SgramGl.rgba(cssVar("--grid")), edge = SgramGl.rgba(cssVar("--frame"));
    const s = [], corner = [[-0.5, 0, -0.5], [0.5, 0, -0.5], [0.5, 0, 0.5], [-0.5, 0, 0.5]];
    for (const o of T.freq) s.push([[o.x, 0, -0.5], [o.x, 0, 0.5], grid]);
    for (let i = 0; i < 4; i++) s.push([corner[i], corner[(i + 1) % 4], edge]);
    s.push([[tx, 0, fz], [tx, boxH, fz], edge]);
    for (const o of T.level) s.push([[tx, o.y, fz], [tx + L[0] * TICK, o.y, fz + L[2] * TICK], edge]);
    for (const o of T.time) s.push([[tx, 0, o.z], [tx + Math.sign(tx) * TICK, 0, o.z], edge]);
    return s;
}"""),
    ("""\
// The perspective view's labels at the projected places of their ticks (the user's choice): the frequencies under the
// floor's front edge, each clear of those placed, with the axis's unit at its end; the levels left of the front left
// corner's vertical and the times right of the floor's right edge, each at least 16 px from the one before, with their
// units; a label whose place lies behind the camera or outside the plot is left out.
function perspectiveLabels(P, ax, sc) {
    if (!persp) return;
    const {cam, A, boxH} = persp, T = perspectiveTicks(ax, sc, boxH);
    const at = q => {
        const f = cam.project(q);
        if (!f) return null;
        const x = A.l + f[0] * A.w, y = A.t + f[1] * A.h;
        return x >= 0 && x <= P.w && y >= 0 && y <= P.h ? [x, y] : null;
    };
    const m = P.mctx;
    m.font = FONT;
    const width = s => { const w = m.measureText(s).width; return w > 0 ? w : 7.2 * s.length; };
    const fa = at([-0.5, 0, 0.5]), fb = at([0.5, 0, 0.5]);
    const density = fa && fb ? Math.hypot(fb[0] - fa[0], fb[1] - fa[1]) / Math.log10(ax.fmax / ax.fmin) : 100;
    const placed = [];
    for (const o of T.freq) {
        const label = ax.log ? logFrequencyLabel(o.t.f, density) : o.t.label, q = at([o.x, 0, 0.5]);
        if (label === null || !q) continue;
        const w = width(label), x0 = q[0] - w / 2, x1 = q[0] + w / 2;
        if (placed.some(([a, b]) => x0 < b + 4 && x1 > a - 4)) continue;
        placed.push([x0, x1]);
        labelAdd(label, q[0], q[1] + 6, "center", "top");
    }
    if (fb) labelAdd(ax.unit, fb[0], fb[1] + 18, "right", "top");
    const along = (list, place, text, dx, align) => {
        let last = null, first = true;
        for (const o of list) {
            const q = at(place(o));
            if (!q || (last && Math.hypot(q[0] - last[0], q[1] - last[1]) < 16)) continue;
            last = q;
            labelAdd(text(o, first), q[0] + dx, q[1], align, "middle");
            first = false;
        }
    };
    along(T.level, o => [-0.5 - TICK, o.y, 0.5], o => o.text, -2, "right");
    const topCorner = at([-0.5, boxH, 0.5]);
    if (topCorner) labelAdd(T.levelUnit, topCorner[0] - 6, topCorner[1] - 10, "right", "bottom");
    along(T.time, o => [0.5 + TICK, 0, o.z], (o, first) => o.text + (first ? ` ${T.timeUnit}` : ""), 2, "left");
}""",
     """\
// The perspective view's labels at the projected places of their ticks (the user's choice), on the edges
// perspectiveEdges gives: each a few pixels off its edge on the screen, on the side away from the box's middle, and
// left out where it would overlap a label placed before it, of any scale. The units come first and always show: the
// frequency axis's at its high end, the level scale's over its vertical, the time's on the first time placed. A level
// or a time within 16 px of the one before is left out, and a label whose place lies behind the camera or outside the
// plot.
function perspectiveLabels(P, ax, sc) {
    if (!persp) return;
    const {cam, A, boxH, E} = persp, T = perspectiveTicks(ax, sc, boxH), {fz, tx, levelOut: L} = E;
    const proj = q => {  // a point of the box in the plot's CSS px, or null behind the camera
        const f = cam.project(q);
        return f ? [A.l + f[0] * A.w, A.t + f[1] * A.h] : null;
    };
    const at = q => {  // the same inside the plot only
        const p = proj(q);
        return p && p[0] >= 0 && p[0] <= P.w && p[1] >= 0 && p[1] <= P.h ? p : null;
    };
    const m = P.mctx;
    m.font = FONT;
    const width = s => { const w = m.measureText(s).width; return w > 0 ? w : 7.2 * s.length; };
    // the screen's normal of the edge from a to b, pointing away from the box's middle
    const middle = proj([0, boxH / 2, 0]) || [A.l + A.w / 2, A.t + A.h / 2];
    const away = (a, b) => {
        const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, n = [-(b[1] - a[1]) / l, (b[0] - a[0]) / l];
        const out = n[0] * ((a[0] + b[0]) / 2 - middle[0]) + n[1] * ((a[1] + b[1]) / 2 - middle[1]);
        return out < 0 ? [-n[0], -n[1]] : n;
    };
    // a label d px from q along n, aligned to lie on that side; false where it would overlap one placed (unless force)
    const boxes = [];
    const put = (text, q, n, d, align = null, base = null, force = false) => {
        const across = Math.abs(n[0]) > Math.abs(n[1]);
        align = align || (across ? (n[0] < 0 ? "right" : "left") : "center");
        base = base || (across ? "middle" : (n[1] > 0 ? "top" : "bottom"));
        const x = q[0] + n[0] * d, y = q[1] + n[1] * d, w = width(text), h = 12;
        const x0 = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
        const y0 = base === "middle" ? y - h / 2 : base === "bottom" ? y - h : y;
        if (!force && boxes.some(b => x0 < b[2] + 4 && x0 + w > b[0] - 4 && y0 < b[3] && y0 + h > b[1])) return false;
        boxes.push([x0, y0, x0 + w, y0 + h]);
        labelAdd(text, x, y, align, base);
        return true;
    };
    const fa = proj([-0.5, 0, fz]), fb = proj([0.5, 0, fz]), c0 = proj([tx, 0, fz]), c1 = proj([tx, boxH, fz]);
    const t0 = proj([tx, 0, -0.5]), t1 = proj([tx, 0, 0.5]);
    const nf = fa && fb ? away(fa, fb) : null, nl = c0 && c1 ? away(c0, c1) : null, nt = t0 && t1 ? away(t0, t1) : null;
    const hi = at([0.5, 0, fz]), top = at([tx, boxH, fz]);
    if (nf && hi) put(ax.unit, hi, nf, 18, nf[1] > Math.abs(nf[0]) ? "right" : null, null, true);
    if (nl && top) put(T.levelUnit, [top[0], top[1] - 10], nl, 6, nl[0] < 0 ? "right" : "left", "bottom", true);
    if (nf) {
        const density = Math.hypot(fb[0] - fa[0], fb[1] - fa[1]) / Math.log10(ax.fmax / ax.fmin);
        for (const o of T.freq) {
            const label = ax.log ? logFrequencyLabel(o.t.f, density) : o.t.label, q = at([o.x, 0, fz]);
            if (label !== null && q) put(label, q, nf, 6);
        }
    }
    const along = (list, place, text, n) => {
        let last = null, first = true;
        for (const o of list) {
            const q = at(place(o));
            if (!q || (last && Math.hypot(q[0] - last[0], q[1] - last[1]) < 16) || !put(text(o, first), q, n, 2))
                continue;
            last = q;
            first = false;
        }
    };
    if (nl) along(T.level, o => [tx + L[0] * TICK, o.y, fz + L[2] * TICK], o => o.text, nl);
    const timeText = (o, first) => o.text + (first ? ` ${T.timeUnit}` : "");
    if (nt) along(T.time, o => [tx + Math.sign(tx) * TICK, 0, o.z], timeText, nt);
}"""),
]


def main():
    for f in FILES:
        s = f.read_text(encoding="utf-8")
        made = 0
        for old, new in R:
            if new in s:
                continue
            assert s.count(old) == 1, (f.name, s.count(old), old[:70])
            s = s.replace(old, new)
            made += 1
        f.write_text(s, encoding="utf-8", newline="\n")
        print(f"{f.name}: {made} replacements made")


if __name__ == "__main__":
    main()
