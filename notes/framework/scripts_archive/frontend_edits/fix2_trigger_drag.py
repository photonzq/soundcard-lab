"""Usability review 1.2: a trigger-level drag starts only within 8 px of a level line (the hover cursor's rule), so a
click elsewhere on the scope leaves the trigger alone. Argument: the frontend folder."""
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
    ('''    const pt = scopeEventY(e);
    if (!scopePointerInPlot(pt)) return;
    const v = scopeYToValue(pt.y);
    if ($("ttype").value === "window") {
        const lo = num("twlow", -0.5), hi = num("twhigh", 0.5);
        dragTrig = Math.abs(v - lo) <= Math.abs(v - hi) ? "twlow" : "twhigh";
    } else {
        dragTrig = "tlevel";
    }''',
     '''    const pt = scopeEventY(e);
    if (!scopePointerInPlot(pt)) return;
    // only a press within 8 px of a level line grabs it (the hover cursor's rule); a click elsewhere, to read a value or
    // to focus the window, leaves the trigger alone
    const near = scopeLevelNear(pt.y);
    if (!near) return;
    const v = scopeYToValue(pt.y);
    dragTrig = near;'''),
    ('''    const P = scopePlot, {ymin, ymax} = lastScopeY;
    const Y = v => P.m.t + (ymax - v) / (ymax - ymin) * P.ph;
    const levels = $("ttype").value === "window" ? [num("twlow", -0.5), num("twhigh", 0.5)] : [num("tlevel", 0)];
    scopePlot.canvas.style.cursor = levels.some(lv => Math.abs(pt.y - Y(lv)) <= 8) ? "ns-resize" : "";
});''',
     '''    scopePlot.canvas.style.cursor = scopeLevelNear(pt.y) ? "ns-resize" : "";
});

// The trigger field whose level line lies within 8 px of the height y (CSS pixels of the canvas), the nearest one if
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
}'''),
])

patch("checks/page_logic_check.js", [
    ('''// With vrange=1 (ymin=-1, ymax=1), y = t + 0.25 * ph = 10 + 65 = 75 corresponds to +0.5 FS.
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 75, pointerId: 1});
check("pointerdown at 25% height sets tlevel to +0.5 FS", parseFloat(elements["tlevel"].value), 0.5, 1e-4);
// Drag to 75% height: y = 10 + 195 = 205 corresponds to -0.5 FS.
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: 205, pointerId: 1});''',
     '''// With vrange=1 (ymin=-1, ymax=1), y = t + 0.25 * ph = 10 + 65 = 75 corresponds to +0.5 FS, the level 0 lies at
// y = 140. A press far from the level line leaves the trigger alone; a press within 8 px grabs the line.
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 75, pointerId: 1});
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: 75, pointerId: 1});
check("a press 65 px from the level line leaves tlevel at 0", parseFloat(elements["tlevel"].value), 0, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 143, pointerId: 1});
check("a press 3 px from the line grabs it (y 143 is -0.023 FS)", parseFloat(elements["tlevel"].value), -0.023, 1e-4);
// Drag to 75% height: y = 10 + 195 = 205 corresponds to -0.5 FS.
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: 205, pointerId: 1});'''),
    ('''elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 42.5, pointerId: 2});  // +0.75 FS -> closer to twhigh
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: 42.5, pointerId: 2});''',
     '''elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: 73, pointerId: 2});  // 2 px from twhigh at y 75
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: 42.5, pointerId: 2});  // to +0.75 FS
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: 42.5, pointerId: 2});'''),
])
