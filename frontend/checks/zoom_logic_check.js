// Checks the zoom of the plots (notes/framework/interfaces.md, Section 9.8) in both copies of its code, plot.js's and
// lockin.js's (the same text: the first check compares them), with stand-in plots, canvases and buttons and pointer
// events fed to the zoom's own handlers: values at pixels on linear and logarithmic axes, the four rules of the
// rectangle, Zoom turning off after a rectangle, the least width, the equal scales, the shared x axis of a group, Undo,
// Home, the dropping of a view, Escape, the buttons, the page's handlers kept out of a drag, a second y axis, an x axis
// that streams, and the grids of any range. Each copy is taken from its file between the section's heading and its end
// marker, with the file's own niceStep. No browser, gateway or engine is used.
//
//     node frontend/checks/zoom_logic_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const WEB = path.join(__dirname, "..", "web");
const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}

// The zoom section of a file, from its heading to its end marker, and the file's niceStep (linearTicks uses it).
const HEAD = "// ---- zooming a plot (interfaces.md, Section 9.8)", END = "// ---- end of zooming a plot";
function cut(src, name) {
    const i = src.indexOf(`function ${name}(`);
    if (i < 0) throw new Error(`${name} not found`);
    const end = /\n}/.exec(src.slice(i));
    return src.slice(i, i + end.index + end[0].length);
}
function zoomSection(file) {
    const src = fs.readFileSync(path.join(WEB, file), "utf8").replace(/\r\n/g, "\n");
    const a = src.indexOf(HEAD), b = src.indexOf(END);
    if (a < 0 || b < a) throw new Error(`${file}: no zoom section`);
    return {section: src.slice(a, b), niceStep: cut(src, "niceStep")};
}
const FILES = ["plot.js", "lockin.js"], SECTIONS = Object.fromEntries(FILES.map(f => [f, zoomSection(f)]));
check("lockin.js holds the same zoom section as plot.js (1 = the same text)",
      SECTIONS["lockin.js"].section === SECTIONS["plot.js"].section ? 1 : 0, 1, 0);
for (const FILE of FILES) {
console.log(`==== ${FILE}`);
// ---- stand-ins ------------------------------------------------------------------------------------------------------
const docListeners = {};
let keydownCapture = null;  // whether the last keydown listener was added for the capture phase
// A key press as the browser gives it to a listener: preventDefault marks it handled.
const keyEvent = key => ({key, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }});
const elements = {};
function element(id) {
    const attrs = {}, listeners = {};
    return elements[id] = {id, disabled: false, attrs, listeners,
        setAttribute(k, v) { attrs[k] = String(v); }, getAttribute(k) { return k in attrs ? attrs[k] : null; },
        addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
        click() { for (const fn of listeners.click || []) fn(); }};
}
const sandbox = {
    console, Math, Number, String, Array, Object, JSON, Map, Set, WeakMap, isFinite, setTimeout, clearTimeout,
    document: {
        getElementById: id => elements[id] || null,
        addEventListener(t, fn, capture) {
            (docListeners[t] = docListeners[t] || []).push(fn);
            if (t === "keydown") keydownCapture = capture === true;
        },
        removeEventListener(t, fn) { docListeners[t] = (docListeners[t] || []).filter(f => f !== fn); },
        createElement: () => ({style: {}, hidden: false, className: ""}),
    },
    getComputedStyle: () => ({getPropertyValue: () => ""}),
};
vm.createContext(sandbox);
vm.runInContext(SECTIONS[FILE].niceStep + "\n" + SECTIONS[FILE].section +
    "\nthis.Zoom = Zoom; this.ZoomGroup = ZoomGroup; this.zoomButtons = zoomButtons; this.axisValue = axisValue;" +
    "\nthis.axisFraction = axisFraction; this.linearTicks = linearTicks; this.logTicks = logTicks;", sandbox, {filename: FILE});
const {Zoom, ZoomGroup, zoomButtons, axisValue, axisFraction, linearTicks, logTicks} = sandbox;

// A plot of 500 x 300 px with the plot area 60 px from the canvas's left and 18 px from its top.
function plotStandIn() {
    const handlers = {};
    const host = {children: [], classList: {add() {}}, appendChild(c) { this.children.push(c); }};
    const canvas = {style: {}, offsetLeft: 0, offsetTop: 0, parentElement: host,
        addEventListener(t, fn, opt) {
            (handlers[t] = handlers[t] || []).push({fn, capture: opt === true || !!(opt && opt.capture)});
        },
        removeEventListener(t, fn) { handlers[t] = (handlers[t] || []).filter(h => h.fn !== fn); },
        setPointerCapture() {}};
    return {canvas, handlers, host, m: {l: 60, t: 18}, pw: 500, ph: 300};
}
// A pointer event at a point of the plot area (x, y from the area's left and top), fired at the zoom's handlers.
function fire(P, type, x, y, button = 0) {
    const e = {offsetX: P.m.l + x, offsetY: P.m.t + y, button, pointerId: 1, stopped: false, prevented: false,
        stopImmediatePropagation() { this.stopped = true; }, preventDefault() { this.prevented = true; }};
    for (const h of P.handlers["pointer" + type] || []) h.fn(e);
    return e;
}
function drag(P, x0, y0, x1, y1) {
    fire(P, "down", x0, y0);
    fire(P, "move", x1, y1);
    return fire(P, "up", x1, y1);
}
const near = (a, b) => Math.abs(a - b);

console.log("values at pixels");
check("linear axis 0..1000 at a quarter", axisValue([0, 1000], false, 0.25), 250, 1e-9);
check("logarithmic axis 20 Hz..20 kHz at the middle (sqrt(20 x 20000))", axisValue([20, 20000], true, 0.5), Math.sqrt(4e5), 1e-9);
check("logarithmic: fraction of 632.456 Hz", axisFraction([20, 20000], true, Math.sqrt(4e5)), 0.5, 1e-12);

console.log("the rectangle");
let P = plotStandIn(), redraws = 0;
// the redraw a page does: it calls view() with its home range
let z = new Zoom(P, {onChange: () => { redraws++; z.view({x: [0, 1000], y: [-50, 10]}); }});
let v = z.view({x: [0, 1000], y: [-50, 10]});
check("without a zoom the view is the home range (1 = yes)", v.x[0] === 0 && v.x[1] === 1000 && v.y[0] === -50 && !v.zoomed ? 1 : 0, 1, 0);
let e = fire(P, "down", 100, 50);
check("Zoom off: a press reaches the page's handlers (1 = not stopped)", e.stopped ? 0 : 1, 1, 0);
z.setActive(true);
e = drag(P, 100, 50, 300, 150);
v = z.view({x: [0, 1000], y: [-50, 10]});
check("rule 1: x from the rectangle's 100..300 px of 500 (lowest, Hz-free units)", v.x[0], 200, 1e-9);
check("rule 1: x highest", v.x[1], 600, 1e-9);
check("rule 1: y from 50..150 px of 300 down from the top (lowest)", v.y[0], -20, 1e-9);
check("rule 1: y highest", v.y[1], 0, 1e-9);
check("a rectangle taken redraws the plot (count)", redraws, 1, 0);
check("Zoom turns off after a rectangle (1 = off)", z.active ? 0 : 1, 1, 0);
check("the press of the drag was kept from the page's handlers (1 = stopped)", e.stopped ? 1 : 0, 1, 0);
check("value under a pixel of the zoomed draw: x at 60 + 250 px", z.xAt(60 + 250), 400, 1e-9);
check("value under a pixel: y at the area's top", z.yAt(18), 0, 1e-9);

z.home();
z.setActive(true);
drag(P, 100, 100, 300, 103);
v = z.view({x: [0, 1000], y: [-50, 10]});
check("rule 2: a flat rectangle zooms x alone (1 = x 200..600, y home)", near(v.x[0], 200) < 1e-9 && near(v.x[1], 600) < 1e-9 && v.y[0] === -50 && v.y[1] === 10 ? 1 : 0, 1, 0);
z.home();
z.setActive(true);
drag(P, 100, 0, 103, 150);
v = z.view({x: [0, 1000], y: [-50, 10]});
check("rule 3: a narrow rectangle zooms y alone (1 = x home, y -20..10)", v.x[0] === 0 && v.x[1] === 1000 && near(v.y[0], -20) < 1e-9 && near(v.y[1], 10) < 1e-9 ? 1 : 0, 1, 0);
z.home();
z.setActive(true);
const before = redraws;
drag(P, 100, 100, 102, 102);
check("rule 4: a click changes nothing (redraws)", redraws, before, 0);
check("rule 4: Zoom stays on after a click (1 = on)", z.active ? 1 : 0, 1, 0);
z.setActive(false);

console.log("logarithmic x and the least width");
P = plotStandIn();
z = new Zoom(P);
z.view({x: [20, 20000], y: [-60, 0], xlog: true});
z.setActive(true);
drag(P, 0, 100, 250, 200);
v = z.view({x: [20, 20000], y: [-60, 0], xlog: true});
check("log x: the left half of 20 Hz..20 kHz ends at 632.456 Hz", v.x[1], Math.sqrt(4e5), 1e-9);
P = plotStandIn();
z = new Zoom(P);
z.group.x = [0, 1e-5];
z.view({x: [0, 1], y: [0, 1]});
z.setActive(true);
drag(P, 0, 0, 5, 300);
v = z.view({x: [0, 1], y: [0, 1]});
check("a view narrower than a millionth of the home range is not taken (1 = x kept)", v.x[1] === 1e-5 ? 1 : 0, 1, 0);
check("and Zoom stays on (1 = on)", z.active ? 1 : 0, 1, 0);

console.log("equal scales");
P = plotStandIn();
z = new Zoom(P, {equal: true});
z.view({x: [-5, 5], y: [-3, 3]});  // 0.02 per pixel on both axes
z.setActive(true);
drag(P, 0, 0, 250, 50);
v = z.view({x: [-5, 5], y: [-3, 3]});
check("equal: x widened to one scale about the rectangle's centre (lowest)", v.x[0], -5, 1e-9);
check("equal: x highest", v.x[1], 0, 1e-9);
check("equal: y lowest", v.y[0], 1, 1e-9);
check("equal: y highest", v.y[1], 4, 1e-9);
check("equal: one value per pixel on both axes", (v.x[1] - v.x[0]) / 500 - (v.y[1] - v.y[0]) / 300, 0, 1e-12);
P.pw = 400;  // a resize keeps one scale
v = z.view({x: [-5, 5], y: [-3, 3]});
check("equal after a resize: still one value per pixel", (v.x[1] - v.x[0]) / 400 - (v.y[1] - v.y[0]) / 300, 0, 1e-12);

console.log("a shared x axis, Undo and Home");
const g = new ZoomGroup();
const PA = plotStandIn(), PB = plotStandIn();
let drawnA = 0, drawnB = 0;
const za = new Zoom(PA, {group: g, onChange: () => drawnA++}), zb = new Zoom(PB, {group: g, onChange: () => drawnB++});
const homeA = {x: [20, 20000], y: [-60, 0], xlog: true}, homeB = {x: [20, 20000], y: [-180, 180], xlog: true};
za.view(homeA); zb.view(homeB);
za.setActive(true);
drag(PA, 0, 0, 250, 150);
let va = za.view(homeA), vb = zb.view(homeB);
check("x zoomed in A gives B the same x (1 = yes)", vb.x[1] === va.x[1] && near(va.x[1], Math.sqrt(4e5)) < 1e-9 ? 1 : 0, 1, 0);
check("B's y stays home (1 = yes)", vb.y[0] === -180 && vb.y[1] === 180 ? 1 : 0, 1, 0);
check("both plots drawn again (1 = A and B)", drawnA === 1 && drawnB === 1 ? 1 : 0, 1, 0);
zb.setActive(true);
drag(PB, 250, 0, 500, 150);
vb = zb.view(homeB);
check("a second step in B narrows the shared x again (1 = x starts above 20 Hz)", vb.x[0] > 20 ? 1 : 0, 1, 0);
zb.undo();
va = za.view(homeA); vb = zb.view(homeB);
check("Undo in B takes back B's step: x as after A's step (Hz)", va.x[1], Math.sqrt(4e5), 1e-9);
check("Undo restores B's y to home (1 = yes)", vb.y[0] === -180 ? 1 : 0, 1, 0);
zb.undo();
va = za.view(homeA);
check("a second Undo, from B, takes back A's step (1 = A at home)", !va.zoomed && va.x[0] === 20 && va.y[0] === -60 ? 1 : 0, 1, 0);
za.setActive(true);
drag(PA, 0, 0, 250, 150);
zb.home();
va = za.view(homeA); vb = zb.view(homeB);
check("Home in B returns both to home (1 = neither zoomed)", !va.zoomed && !vb.zoomed ? 1 : 0, 1, 0);
check("Home empties the steps", g.steps.length, 0, 0);

console.log("dropping a view");
za.setActive(true);
drag(PA, 0, 0, 250, 150);
za.reset("y");
va = za.view(homeA);
check("reset of y drops A's y and keeps the shared x (1 = yes)", va.y[0] === -60 && va.x[1] !== 20000 ? 1 : 0, 1, 0);
check("a reset empties the steps", g.steps.length, 0, 0);
za.reset("x");
check("reset of x drops the shared x (1 = home)", za.view(homeA).zoomed ? 0 : 1, 1, 0);

console.log("Escape");
P = plotStandIn();
z = new Zoom(P);
z.view({x: [0, 1], y: [0, 1]});
z.setActive(true);
fire(P, "down", 10, 10);
fire(P, "move", 200, 200);
check("Escape is listened for in the capture phase, before a page's own (1 = yes)", keydownCapture ? 1 : 0, 1, 0);
let esc = keyEvent("Escape");
for (const fn of docListeners.keydown || []) fn(esc);
check("Escape during a drag drops it and turns Zoom off (1 = off, no drag)", !z.active && !z.drag ? 1 : 0, 1, 0);
check("  and is marked handled, so that a page's Escape (closing a dialog) leaves it (1 = yes)",
      esc.defaultPrevented ? 1 : 0, 1, 0);
check("and takes nothing (1 = not zoomed)", z.view({x: [0, 1], y: [0, 1]}).zoomed ? 0 : 1, 1, 0);
z.setActive(true);
for (const fn of docListeners.keydown || []) fn(keyEvent("Escape"));
check("Escape without a drag turns Zoom off (1 = off)", z.active ? 0 : 1, 1, 0);
check("  and its listener is removed (1 = none left)", (docListeners.keydown || []).length === 0 ? 1 : 0, 1, 0);
const z2 = new Zoom(plotStandIn());
z.setActive(true);
z2.setActive(true);
for (const fn of [...(docListeners.keydown || [])]) fn(keyEvent("Escape"));
check("one Escape turns off every Zoom that is on (1 = both off)", !z.active && !z2.active ? 1 : 0, 1, 0);

console.log("the buttons");
P = plotStandIn();
element("t-zoom"); element("t-undo"); element("t-home");
z = zoomButtons("t", new Zoom(P));
z.view({x: [0, 1], y: [0, 1]});
check("at first Undo and Home are greyed (1 = yes)", elements["t-undo"].disabled && elements["t-home"].disabled ? 1 : 0, 1, 0);
elements["t-zoom"].click();
check("the Zoom button turns Zoom on, aria-pressed true (1 = yes)", z.active && elements["t-zoom"].attrs["aria-pressed"] === "true" ? 1 : 0, 1, 0);
drag(P, 0, 0, 100, 100);
check("after a rectangle: Undo and Home usable, Zoom shown off (1 = yes)",
      !elements["t-undo"].disabled && !elements["t-home"].disabled && elements["t-zoom"].attrs["aria-pressed"] === "false" ? 1 : 0, 1, 0);
elements["t-home"].click();
check("Home: back to the home range, both greyed (1 = yes)",
      !z.zoomed && elements["t-undo"].disabled && elements["t-home"].disabled ? 1 : 0, 1, 0);

console.log("buttons shared by two plots of one group (one heading)");
const shared = new ZoomGroup(), PS1 = plotStandIn(), PS2 = plotStandIn();
const za2 = new Zoom(PS1, {group: shared}), zb2 = new Zoom(PS2, {group: shared});
element("s-zoom"); element("s-undo"); element("s-home");
zoomButtons("s", [za2, zb2]);
za2.view({x: [10, 10000], xlog: true, y: [0, 1]});
zb2.view({x: [10, 10000], xlog: true, y: [-180, 180]});
elements["s-zoom"].click();
check("Zoom arms both plots, shown pressed (1 = yes)",
      za2.active && zb2.active && elements["s-zoom"].attrs["aria-pressed"] === "true" ? 1 : 0, 1, 0);
drag(PS2, 100, 50, 300, 200);
check("a rectangle on the second turns Zoom off on both, shown off (1 = yes)",
      !za2.active && !zb2.active && elements["s-zoom"].attrs["aria-pressed"] === "false" ? 1 : 0, 1, 0);
check("  the second's y zoomed, the first's not, x shared (1 = yes)",
      zb2.yView && !za2.yView && shared.x ? 1 : 0, 1, 0);
check("  Undo usable (1 = yes)", elements["s-undo"].disabled ? 0 : 1, 1, 0);
elements["s-zoom"].click();
elements["s-zoom"].click();
check("Zoom pressed twice: off on both (1 = yes)", !za2.active && !zb2.active ? 1 : 0, 1, 0);

console.log("the click after the button's release");
const PC = plotStandIn(), zc = new Zoom(PC);
zc.view({x: [0, 1], y: [0, 1]});
zc.setActive(true);
drag(PC, 10, 10, 200, 150);
let swallow = (PC.handlers.click || []).filter(h => h.capture);
check("one click listener in the capture phase after a rectangle", swallow.length, 1, 0);
const clickEvent = {stopped: false, prevented: false, stopImmediatePropagation() { this.stopped = true; },
                    preventDefault() { this.prevented = true; }};
for (const h of swallow) h.fn(clickEvent);
check("  it stops that click from reaching the page (1 = stopped and prevented)",
      clickEvent.stopped && clickEvent.prevented ? 1 : 0, 1, 0);
check("  and is gone after it (count left)", (PC.handlers.click || []).length, 0, 0);
zc.setActive(true);
drag(PC, 50, 50, 50, 50);
check("a click with Zoom on (rule 4) is swallowed too (capture listeners)",
      (PC.handlers.click || []).filter(h => h.capture).length, 1, 0);
for (const h of PC.handlers.click || []) h.fn({stopImmediatePropagation() {}, preventDefault() {}});
zc.setActive(false);

console.log("a second y axis (the Meters trend's right-hand axis)");
const PY = plotStandIn(), zy = new Zoom(PY);
const homeY = {x: [0, 100], y: [0, 10], y2: [-60, 0]};
let vy = zy.view(homeY);
check("at home the second axis's range is its home range (lower end)", vy.y2[0], -60, 0);
zy.setActive(true);
drag(PY, 100, 30, 300, 150);  // the rows 30 to 150 of 300: 0.9 to 0.5 of the height from the bottom
vy = zy.view(homeY);
check("the rectangle's rows on y: lower end", vy.y[0], 5, 1e-12);
check("the rectangle's rows on y: upper end", vy.y[1], 9, 1e-12);
check("the same rows on the second axis: lower end (-60 + 0.5 x 60)", vy.y2[0], -30, 1e-12);
check("the same rows on the second axis: upper end (-60 + 0.9 x 60)", vy.y2[1], -6, 1e-12);
check("y2Zoomed (1 = yes)", vy.y2Zoomed ? 1 : 0, 1, 0);
zy.undo();
check("Undo drops the second axis's view too (1 = home)", zy.view(homeY).y2Zoomed ? 0 : 1, 1, 0);
zy.setActive(true);
drag(PY, 100, 30, 300, 150);
zy.reset("y");
check("reset of y drops both y views (1 = home)", zy.yView === null && zy.yView2 === null ? 1 : 0, 1, 0);

console.log("an x axis that streams (a strip chart, its home ending at the newest value)");
const PT = plotStandIn(), zt = new Zoom(PT);
const strip = t => ({x: [t - 30, t], y: [0, 1]});
zt.view(strip(100));
zt.setActive(true);
drag(PT, 100, 20, 300, 280);  // x from 0.2 to 0.6 of the width of 70 to 100 s: 76 to 88 s
let vt = zt.view(strip(130));
check("thirty seconds later the zoomed x view stays: lower end (s)", vt.x[0], 76, 1e-9);
check("  upper end (s)", vt.x[1], 88, 1e-9);
zt.home();
vt = zt.view(strip(130));
check("at Home it follows again: upper end (s)", vt.x[1], 130, 0);
zt.setActive(true);
drag(PT, 200, 50, 202, 250);  // a narrow rectangle: y alone
vt = zt.view(strip(140));
check("under a y zoom alone it keeps following: upper end (s)", vt.x[1], 140, 0);
check("  and y is zoomed (1 = yes)", vt.yZoomed ? 1 : 0, 1, 0);

console.log("grids of any range");
const lt = linearTicks(0, 1, 5);
check("linearTicks(0, 1): step", lt.step, 0.2, 1e-12);
check("linearTicks(0, 1): count", lt.values.length, 6, 0);
const wide = logTicks(20, 20000);
check("logTicks over three decades: 1, 2 and 5 of each (count 10: 20, 50, 100 ... 20000)", wide.length, 10, 0);
check("logTicks over half a decade: 1 to 9 (count in 1 kHz..3 kHz: 1k, 2k, 3k)", logTicks(1000, 3000).length, 3, 0);
check("logTicks over a sixth of a decade: a linear grid (count in 1000..1500 Hz)", logTicks(1000, 1500).length, 6, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
