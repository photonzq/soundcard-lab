"""Trigger levels outside the scope's visible range: a marker pinned to the plot's edge with the value, grabbed by a
press within 8 px of it, and a drag kept within the visible range. Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("web/app.js", [
    # drawing: in-range lines as before, off-screen levels as edge markers after the clip is lifted
    ('''        const type = $("ttype").value;
        const levels = type === "window" ? [["twlow", num("twlow", -0.5)], ["twhigh", num("twhigh", 0.5)]]
                     : type === "generator" ? [] : [["tlevel", num("tlevel", 0)]];
        for (const [id, lv] of levels) {
            const ty = Math.round(P.m.t + Y(lv)) + 0.5;''',
     '''        for (const mk of scopeLevelMarks()) {
            if (mk.off) continue;  // drawn at the plot's edge below, outside the clip
            const id = mk.id, ty = Math.round(mk.y) + 0.5;'''),
    ('''    P.unclip();
    scopeCursor();
    if (!scopeFrame) P.message("no data");''',
     '''    P.unclip();
    if ($("tmode").value !== "free") drawOffscreenLevels(P);
    scopeCursor();
    if (!scopeFrame) P.message("no data");'''),
    # the marks, the off-screen drawing and the nearness test
    ('''function scopeYToValue(y) {
    const P = scopePlot, {ymin, ymax} = lastScopeY;
    const raw = ymax - (y - P.m.t) / P.ph * (ymax - ymin);
    return Math.max(-1, Math.min(1, raw));
}''',
     '''// A pointer height as a trigger value, kept within the visible range (and full scale), so that a drag past the
// plot's edge cannot push the level out of sight; a value beyond the range is typed in the field.
function scopeYToValue(y) {
    const P = scopePlot, {ymin, ymax} = lastScopeY;
    const raw = ymax - (y - P.m.t) / P.ph * (ymax - ymin);
    return Math.max(Math.max(-1, ymin), Math.min(Math.min(1, ymax), raw));
}

// The trigger's level lines: per field its value, its height in CSS pixels of the canvas, and for a level outside the
// visible range `off` ("above" or "below") with the height of that edge and the x of its marker there.
const OFF_MARK_X = [24, 130];  // the markers' x from the plot's left edge: the first and, for a window, the second
function scopeLevelMarks() {
    const P = scopePlot, {ymin, ymax} = lastScopeY;
    const type = $("ttype").value;
    if (type === "generator") return [];
    const ids = type === "window" ? ["twlow", "twhigh"] : ["tlevel"];
    const marks = [];
    let offCount = 0;
    for (const id of ids) {
        const v = num(id, id === "twlow" ? -0.5 : id === "twhigh" ? 0.5 : 0);
        const off = v > ymax ? "above" : v < ymin ? "below" : null;
        const y = off === "above" ? P.m.t : off === "below" ? P.m.t + P.ph : P.m.t + (ymax - v) / (ymax - ymin) * P.ph;
        marks.push({id, v, y, off, x: off ? P.m.l + OFF_MARK_X[offCount++ % 2] : P.m.l});
    }
    return marks;
}

// A level outside the visible range: a triangle at that edge pointing out of the plot, with the value and the side.
function drawOffscreenLevels(P) {
    const c = P.ctx;
    for (const mk of scopeLevelMarks()) {
        if (!mk.off) continue;
        const up = mk.off === "above", y0 = Math.round(mk.y) + (up ? 1 : -1), dir = up ? 1 : -1;
        c.fillStyle = cssVar("--marker");
        c.beginPath();
        c.moveTo(mk.x - 5, y0 + dir * 9);
        c.lineTo(mk.x, y0);
        c.lineTo(mk.x + 5, y0 + dir * 9);
        c.closePath();
        c.fill();
        c.font = FONT;
        c.textAlign = "left";
        c.textBaseline = up ? "top" : "bottom";
        c.fillText(`${fixedText(mk.v, 3)} ${mk.off}`, mk.x + 9, y0 + dir * 1);
    }
}'''),
    # nearness: lines in range by height; off-screen markers by height at the edge and x near the marker
    ('''// The trigger field whose level line lies within 8 px of the height y (CSS pixels of the canvas), the nearest one if
// both window edges do, or null.
function scopeLevelNear(y) {
    const P = scopePlot, {ymin, ymax} = lastScopeY;
    const Y = v => P.m.t + (ymax - v) / (ymax - ymin) * P.ph;
    const ids = $("ttype").value === "window" ? ["twlow", "twhigh"] : ["tlevel"];
    let best = null, dist = 8;
    for (const id of ids) {
        const d = Math.abs(y - Y(num(id, id === "twlow" ? -0.5 : id === "twhigh" ? 0.5 : 0)));
        if (d <= dist) { best = id; dist = d; }
    }
    return best;
}''',
     '''// The trigger field whose level line lies within 8 px of the point (CSS pixels of the canvas), the nearest one if
// both window edges do, or null. A level outside the visible range is grabbed at its edge marker: within 8 px of
// that edge, and from the marker to the end of its value.
function scopeLevelNear(pt) {
    let best = null, dist = 8;
    for (const mk of scopeLevelMarks()) {
        if (mk.off && (pt.x < mk.x - 8 || pt.x > mk.x + 90)) continue;
        const d = Math.abs(pt.y - mk.y);
        if (d <= dist) { best = mk.id; dist = d; }
    }
    return best;
}'''),
    ('''    const near = scopeLevelNear(pt.y);''', '''    const near = scopeLevelNear(pt);'''),
    ('''    scopePlot.canvas.style.cursor = scopeLevelNear(pt.y) ? "ns-resize" : "";''',
     '''    scopePlot.canvas.style.cursor = scopeLevelNear(pt) ? "ns-resize" : "";'''),
])

patch("checks/page_logic_check.js", [
    ('''check("window trigger drag leaves twlow unchanged", parseFloat(elements["twlow"].value), -0.5, 1e-4);''',
     '''check("window trigger drag leaves twlow unchanged", parseFloat(elements["twlow"].value), -0.5, 1e-4);

// A level outside the visible range (vertical range +-0.1 FS, level 0.5): an edge marker, grabbed there, and a drag
// kept within the visible range.
elements["ttype"].value = "edge";
elements["tlevel"].value = "0.500";
elements["vrange"].value = "0.1";
fire("vrange");
const offMarks = sandbox.scopeLevelMarks();
check("a level above the range is marked at the top edge (1 = above, at y 10)",
      offMarks[0].off === "above" && offMarks[0].y === 10 ? 1 : 0, 1, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 400, clientY: 14, pointerId: 3});
elements["scope"].dispatch("pointerup", {clientX: 400, clientY: 14, pointerId: 3});
check("a press at the top edge away from the marker leaves the level (FS)", parseFloat(elements["tlevel"].value), 0.5, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 60 + 30, clientY: 14, pointerId: 4});  // on its label
check("a press on the edge marker grabs the level into view (FS, y 14 is 0.097)", parseFloat(elements["tlevel"].value),
      0.097, 1e-4);
elements["scope"].dispatch("pointermove", {clientX: 90, clientY: -40, pointerId: 4});  // dragged far above the plot
elements["scope"].dispatch("pointerup", {clientX: 90, clientY: -40, pointerId: 4});
check("a drag past the edge stops at the visible range (FS)", parseFloat(elements["tlevel"].value), 0.1, 1e-9);
elements["vrange"].value = "1";
fire("vrange");'''),
])
