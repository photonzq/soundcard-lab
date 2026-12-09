"""Two drawing faults of the usability review's Section 2: the y unit sits above the plot area at the axis (the
lock-in page's layout), so a wide top tick label can no longer touch it, with a top margin of 22 px; the off-screen
trigger marker's label keeps clear of the trigger-time line, moving to its right when it would cross it. The lock-in's
controller hint is dropped, since the engine now names the setting itself. The scope checks take their heights from
the new margin. Argument: the frontend folder."""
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


patch("web/plot.js", [
    ('''        this.m = {l: 60, r: marginRight, t: 10, b: 30};''',
     '''        this.m = {l: 60, r: marginRight, t: 22, b: 30};  // the unit of y above the plot area, clear of the tick labels'''),
    ('''        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(yUnit, 4, this.m.t);''',
     '''        // the y unit above the plot area at the axis, where no tick label can reach it (the lock-in page's layout)
        c.textAlign = "left"; c.textBaseline = "bottom";
        c.fillText(yUnit, this.m.l, this.m.t - 5);'''),
])

patch("web/app.js", [
    ('''// The trigger's level lines: per field its value, its height in CSS pixels of the canvas, and for a level outside the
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
}''',
     '''// The trigger's level lines: per field its value, its height in CSS pixels of the canvas, and for a level outside the
// visible range `off` ("above" or "below") with the height of that edge, the x of its marker there and the width of
// marker and label. The markers start 24 px into the plot, one after the other, and a marker whose label would cross
// the trigger-time line moves to the right of it.
function scopeLevelMarks() {
    const P = scopePlot, {ymin, ymax} = lastScopeY;
    const type = $("ttype").value;
    if (type === "generator") return [];
    const ids = type === "window" ? ["twlow", "twhigh"] : ["tlevel"];
    const tx = scopeMap && $("tmode").value !== "free" ? P.m.l + (0 - scopeMap.x0) / scopeMap.span * P.pw : null;
    P.ctx.font = FONT;
    const textWidth = t => { const m = P.ctx.measureText(t); return m && m.width > 0 ? m.width : 7.2 * t.length; };
    const marks = [];
    let nextX = P.m.l + 24;
    for (const id of ids) {
        const v = num(id, id === "twlow" ? -0.5 : id === "twhigh" ? 0.5 : 0);
        const off = v > ymax ? "above" : v < ymin ? "below" : null;
        const y = off === "above" ? P.m.t : off === "below" ? P.m.t + P.ph : P.m.t + (ymax - v) / (ymax - ymin) * P.ph;
        if (!off) { marks.push({id, v, y, off, x: P.m.l, w: 0}); continue; }
        const w = 9 + textWidth(`${fixedText(v, 3)} ${off}`);
        let x = nextX;
        if (tx !== null && tx > x - 8 && tx < x + w + 6) x = tx + 14;  // clear of the trigger-time line
        marks.push({id, v, y, off, x, w});
        nextX = x + w + 16;
    }
    return marks;
}'''),
    ('''        if (mk.off && (pt.x < mk.x - 8 || pt.x > mk.x + 90)) continue;''',
     '''        if (mk.off && (pt.x < mk.x - 8 || pt.x > mk.x + mk.w + 4)) continue;'''),
])

patch("web/lockin.js", [
    ('''    reply("li-c-msg", msgs.ctl, cfg.ctl.actuator === "amplitude" ?
          "an amplitude limit is at most 1 FS peak, the minimum below the maximum" :
          cfg.ctl.actuator === "frequency" ? "frequency limits above 0 Hz and below half the sample rate" : "");''',
     '''    reply("li-c-msg", msgs.ctl);  // the engine's refusal names the setting at fault'''),
])

patch("checks/page_logic_check.js", [
    ('''// Scope canvas is 800x300 with margins t=10, b=30 -> ph=260, l=60, r=14 -> pw=726.
// With vrange=1 (ymin=-1, ymax=1), y = t + 0.25 * ph = 10 + 65 = 75 corresponds to +0.5 FS, the level 0 lies at
// y = 140. A press far from the level line leaves the trigger alone; a press within 8 px grabs the line.
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 75, pointerId: 1});
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: 75, pointerId: 1});
check("a press 65 px from the level line leaves tlevel at 0", parseFloat(elements["tlevel"].value), 0, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 143, pointerId: 1});
check("a press 3 px from the line grabs it (y 143 is -0.023 FS)", parseFloat(elements["tlevel"].value), -0.023, 1e-4);
// Drag to 75% height: y = 10 + 195 = 205 corresponds to -0.5 FS.
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: 205, pointerId: 1});
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: 205, pointerId: 1});''',
     '''// Scope canvas is 800x300 with margins t, b=30 -> ph = 270 - t, l=60, r=14 -> pw=726; the heights below follow t.
const T = sandbox.scopePlot.m.t, PH = 300 - T - 30, yOf = v => T + (1 - v) / 2 * PH;  // vrange 1: ymin -1, ymax 1
// A press far from the level line (at +0.5 FS) leaves the trigger alone; a press within 8 px grabs the line.
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: yOf(0.5), pointerId: 1});
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: yOf(0.5), pointerId: 1});
check("a press far from the level line leaves tlevel at 0", parseFloat(elements["tlevel"].value), 0, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: yOf(0) + 3, pointerId: 1});
check("a press 3 px from the line grabs it (FS)", parseFloat(elements["tlevel"].value),
      Math.round(-3 / PH * 2 * 1000) / 1000, 1e-4);
// Drag to -0.5 FS.
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: yOf(-0.5), pointerId: 1});
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: yOf(-0.5), pointerId: 1});'''),
    ('''elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 73, pointerId: 2});  // 2 px from twhigh at y 75
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: 42.5, pointerId: 2});  // to +0.75 FS
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: 42.5, pointerId: 2});''',
     '''elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: yOf(0.5) - 2, pointerId: 2});  // by twhigh
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: yOf(0.75), pointerId: 2});  // to +0.75 FS
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: yOf(0.75), pointerId: 2});'''),
    ('''check("a level above the range is marked at the top edge (1 = above, at y 10)",
      offMarks[0].off === "above" && offMarks[0].y === 10 ? 1 : 0, 1, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 400, clientY: 14, pointerId: 3});
elements["scope"].dispatch("pointerup", {clientX: 400, clientY: 14, pointerId: 3});
check("a press at the top edge away from the marker leaves the level (FS)", parseFloat(elements["tlevel"].value), 0.5, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 60 + 30, clientY: 14, pointerId: 4});  // on its label
check("a press on the edge marker grabs the level into view (FS, y 14 is 0.097)", parseFloat(elements["tlevel"].value),
      0.097, 1e-4);''',
     '''check("a level above the range is marked at the top edge (1 = above, at the plot's top)",
      offMarks[0].off === "above" && offMarks[0].y === T ? 1 : 0, 1, 0);
check("its label keeps clear of the trigger-time line (1 = clear)", (() => {
    const tx = 60 + (0 - sandbox.scopeMap.x0) / sandbox.scopeMap.span * 726;
    return tx < offMarks[0].x - 8 || tx > offMarks[0].x + offMarks[0].w + 6 ? 1 : 0;
})(), 1, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 700, clientY: T + 4, pointerId: 3});
elements["scope"].dispatch("pointerup", {clientX: 700, clientY: T + 4, pointerId: 3});
check("a press at the top edge away from the marker leaves the level (FS)", parseFloat(elements["tlevel"].value), 0.5, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: offMarks[0].x + 20, clientY: T + 4, pointerId: 4});
check("a press on the edge marker grabs the level into view (FS, 4 px below the top of +-0.1)",
      parseFloat(elements["tlevel"].value), Math.round((0.1 - 4 / PH * 0.2) * 1000) / 1000, 1e-4);'''),
    ('''const newest = elements["sg-orient"].value === "waterfall" ? {clientX: 400, clientY: 11} : {clientX: 729, clientY: 100};''',
     '''const newest = elements["sg-orient"].value === "waterfall" ? {clientX: 400, clientY: T + 1} : {clientX: 729, clientY: 100};'''),
])
