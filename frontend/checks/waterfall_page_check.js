// Runs the 3D waterfall window's script (web/waterfall.js, with display.js, plot.js, units.js, colormaps.js and wf3d.js) in
// Node against stand-ins for the browser's document, its canvases and the main page that opened the window, feeds it
// the main page's messages (notes/framework/interfaces.md, Section 35) and checks what it asks for, the slices it
// keeps, the geometry of the plan's Eqs. (295) and (296), and the drawing calls of design B (framework_plan.md,
// Section 80.3): the picture copied one step toward the front, the new slice drawn behind what is there with
// destination-over, its stroke before its fill, and every slice drawn again, back to front, at the times the plan
// gives; the picture under the left and lower margins, cropped by the plot box, and the reports of slices dropped
// while they could still show in it (Sections 142.4 and 142.5); the slices of one message added by one shift, and no frame for a message that adds no slice
// (Section 150.4, case F). No browser is used; the drawing calls are recorded, not rendered.
//
//     node frontend/checks/waterfall_page_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const WEB = path.join(__dirname, "..", "web");
const ORIGIN = "http://127.0.0.1:8765";
const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}
const yes = b => (b ? 1 : 0);

// ---- stand-ins ----------------------------------------------------------------------------------------------------
// A colour reads as its CSS variable's name (getComputedStyle below), and a 1-pixel canvas filled with it reads back
// these values (waterfall.js, cssRgb).
const RGB = {"--plot": [255, 255, 255], "--ch1": [0, 120, 212], "--ch2": [196, 43, 28], "--marker": [202, 80, 16]};
function mockContext(canvas) {
    const ops = [];  // every call: {name, args, op (the compositing operation), fill, stroke}
    const t = {globalCompositeOperation: "source-over", fillStyle: "", strokeStyle: "", lineWidth: 1,
               imageSmoothingEnabled: true, font: "", textAlign: "", textBaseline: "", lineJoin: ""};
    return new Proxy(t, {
        get(target, k) {
            if (k === "ops") return ops;
            if (k === "canvas") return canvas;
            if (k in target) return target[k];
            if (k === "measureText") return text => ({width: 7 * String(text).length});
            if (k === "getImageData") return () => ({data: Uint8ClampedArray.from([...(RGB[target.fillStyle] || [0, 0, 0]), 255])});
            if (k === "createLinearGradient") return (...args) => {
                const g = {args, stops: [], addColorStop(o, c) { this.stops.push([o, c]); }};
                ops.push({name: "createLinearGradient", args, op: target.globalCompositeOperation});
                return g;
            };
            return (...args) => {
                ops.push({name: k, args, op: target.globalCompositeOperation, fill: target.fillStyle,
                          stroke: target.strokeStyle});
            };
        },
        set(target, k, v) { target[k] = v; return true; },
    });
}
const canvases = [];
function mockCanvas(w, h) {
    const c = {width: 0, height: 0, offsetParent: {}, style: {},
               getBoundingClientRect: () => ({left: 0, top: 0, width: w, height: h}), _l: {},
               addEventListener(type, fn) { (this._l[type] = this._l[type] || []).push(fn); }};
    c.getContext = () => (c.ctx = c.ctx || mockContext(c));
    canvases.push(c);
    return c;
}

// The window's elements from waterfall.html: each id, a list with its options and the option selected.
const html = fs.readFileSync(path.join(WEB, "waterfall.html"), "utf8");
const elements = {};
function element(id, init) {
    const el = Object.assign({id, value: "", hidden: false, disabled: false, textContent: "", className: "", title: "",
                              dataset: {}, style: {}, _l: {},
                              classList: {toggle(cls, on) { el.className = on ? cls : ""; }, add() {}, remove() {}},
                              addEventListener(type, fn) { (this._l[type] = this._l[type] || []).push(fn); },
                              dispatchEvent(ev) { for (const fn of this._l[ev.type] || []) fn(ev); return true; },
                              click() { this.dispatchEvent({type: "click"}); }}, init || {});
    return el;
}
for (const m of html.matchAll(/<(\w+)\b[^>]*\bid="([\w-]+)"[^>]*>/g)) {
    const [whole, tag, id] = m;
    if (tag === "canvas") { elements[id] = mockCanvas(920, 520); continue; }
    const el = element(id, {hidden: /\bhidden\b/.test(whole)});
    if (tag === "select") {
        const body = html.slice(m.index, html.indexOf("</select>", m.index));
        el.options = [...body.matchAll(/<option value="([^"]*)"( selected)?>([^<]*)<\/option>/g)]
            .map(o => ({value: o[1], text: o[3], selected: !!o[2], defaultSelected: !!o[2], dataset: {}}));
        // a list's add and an option's remove, as the browser's (waterfall.js, typedOption and dropTyped)
        const removable = o => { o.remove = () => { const j = el.options.indexOf(o); if (j >= 0) el.options.splice(j, 1); }; };
        el.options.forEach(removable);
        el.add = (opt, before) => {
            const i = before ? el.options.indexOf(before) : -1;
            if (i < 0) el.options.push(opt); else el.options.splice(i, 0, opt);
            removable(opt);
        };
        el.value = (el.options.find(o => o.selected) || el.options[0]).value;
    }
    elements[id] = el;
}

const posted = [], listeners = {}, docListeners = {}, rafs = [], timeouts = [], intervals = [], clock = {t: 50000};
const opener = {closed: false, postMessage: (m, origin) => posted.push({m, origin})};
const win = {opener, closed: false, devicePixelRatio: 1, close() { this.closed = true; },
             addEventListener: (type, fn) => { (listeners[type] = listeners[type] || []).push(fn); }};
const sandbox = {
    console, Math, JSON, Object, Array, Map, Set, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array,
    Uint32Array, Number, String, Proxy, Infinity, NaN, parseFloat, parseInt, isFinite, Error, Symbol, Promise,
    window: win, devicePixelRatio: 1,
    document: {getElementById: id => elements[id] || null,
               createElement: tag => (tag === "canvas" ? mockCanvas(0, 0) : element("created")),
               documentElement: {}, hidden: false,
               addEventListener: (type, fn) => { (docListeners[type] = docListeners[type] || []).push(fn); }},
    getComputedStyle: () => ({getPropertyValue: name => name, backgroundColor: "rgb(255, 255, 255)"}),
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => { rafs.push(cb); return rafs.length; },
    setTimeout: fn => { timeouts.push(fn); return timeouts.length; }, clearTimeout: () => {},
    setInterval: fn => { intervals.push(fn); return intervals.length; },
    performance: {now: () => clock.t},
    location: {origin: ORIGIN, pathname: "/static/waterfall.html"},
    Event: function (type) { this.type = type; },
};
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "units.js", "colormaps.js", "wf3d.js", "sgramgl.js", "wf3dgl.js", "wf3dview.js", "waterfall.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
// The timers and animation frames the page asked for, run until none is left.
function flush() {
    for (let i = 0; i < 100 && (rafs.length || timeouts.length); i++) {
        for (const fn of timeouts.splice(0)) fn();
        for (const fn of rafs.splice(0)) fn(clock.t);
    }
}
const deliver = (data, origin = ORIGIN) => { (listeners.message || []).forEach(fn => fn({origin, data, source: opener})); flush(); };
const setSel = (id, v) => { elements[id].value = String(v); elements[id].dispatchEvent({type: "change"}); flush(); };
const hellos = () => posted.filter(p => p.m.type === "scm-wf-hello");

// The main page's context (interfaces.md, Section 35.2) and its rows: 1025 bins of 23.4375 Hz (a 2048-point FFT at
// 48 kHz), 10.67 ms between rows, input 1. Row r is flat at its level plus a peak of +40 dB at bin 100 (2.34 kHz).
const CONTEXT = {rate: 48000, off: 0, shift: 0, unit: "dBFS", fLo: 0, fHi: 0, fftWindow: "Hann", held: false};
const BINS = 1025, DX = 48000 / 2048, RI = 512 / 48000;
function rowsMsg(levels, flags, extra) {
    const data = new Float32Array(levels.length * BINS);
    levels.forEach((v, r) => { data.fill(v, r * BINS, (r + 1) * BINS); data[r * BINS + 100] = v + 40; });
    return Object.assign({type: "scm-wf-rows", history: false, seq: 0, bins: BINS, dx: DX, rowInterval: RI, channel: 0,
                          rows: levels.length, flags: Uint8Array.from(flags || levels.map(() => 0)), data}, CONTEXT,
                         extra || {});
}
const picOps = () => run("wfView.pic.pic").cx.ops;
const sliceLevel = k => run(`slices[${k}].data[0]`);

// ---- the first hello ------------------------------------------------------------------------------------------------
console.log("the first hello");
flush();
let h = hellos();
check("one hello once the script and the settings have run (hellos)", h.length, 1, 0);
check("  it asks for 60 slices of 1 row each, request 1, at the page's origin (1 = yes)",
      yes(h[0].m.slices === 60 && h[0].m.every === 1 && h[0].m.seq === 1 && h[0].origin === ORIGIN), 1, 0);

// ---- the answer: the slices from the rows the main page keeps -----------------------------------------------------------
console.log("the answer to the request");
deliver(rowsMsg([-100, -90, -80, -70, -60], [0, 0, 1, 0, 0], {history: true, seq: 1}));
check("the answer's five slices kept (slices)", run("slices.length"), 5, 0);
check("  the newest first: slice 0 is the answer's last row (dBFS)", sliceLevel(0), -60, 0);
check("  slice 2, the third row, flagged as following a break (1 = yes)",
      yes(run("slices[2].brk") === true && run("slices[1].brk") === false), 1, 0);
const P = run("plot"), g = run("geometry(plot)");
const W = Math.round(P.pw), H = Math.round(P.ph), hs = Math.round(0.55 * H), dy = Math.floor((H - hs) / 59);
check("geometry: the picture is the plot area in device pixels (px, W + H)", g.W + g.H, W + H, 0);
check("geometry: a slice takes round(0.55 H) (px)", g.hs, hs, 0);
check("geometry: dy = floor((H - hs) / (N - 1)), Eq. (296) with the floor (px)", g.dy, dy, 0);
check("geometry: at 45 degrees dx = round(dy tan 45) = dy (px)", g.dx, dy, 0);
check("geometry: the front slice's columns Mw = W - (N - 1) dx (px)", g.Mw, W - 59 * dy, 0);
check("geometry: the newest slice's baseline (N - 1) dy above the last row (px)", g.y0, H - 1 - 59 * dy, 0);
check("geometry: the stack and a slice fit the height (1 = yes)", yes(g.y0 - g.hs >= 0), 1, 0);
check("geometry: the picture also covers the left and lower margins, L = m.l and B = m.b at a pixel ratio of 1 " +
      "(px, L + B)", g.L + g.B, P.m.l + P.m.b, 0);
check("  the picture PW = W + L by PH = H + B device pixels (1 = yes)",
      yes(g.L === 64 && g.B === 30 && g.PW === g.W + g.L && g.PH === g.H + g.B), 1, 0);
check("  the picture's canvas is that size (1 = yes)", yes(run("wfView.pic.pic").cv.width === g.PW && run("wfView.pic.pic").cv.height === g.PH),
      1, 0);
let ops = picOps();
const fills = ops.filter(o => o.name === "fill"), strokes = ops.filter(o => o.name === "stroke");
check("first draw: every slice drawn, five fills and five strokes (count)", fills.length + strokes.length, 10, 0);
check("  back to front with source-over (1 = yes)", yes(ops.every(o => o.op === "source-over")), 1, 0);
const order = ops.filter(o => o.name === "fill" || o.name === "stroke").map(o => o.name[0]).join("");
check(`  each slice's fill before its stroke ("${order}"; 1 = fsfsfsfsfs)`, yes(order === "fsfsfsfsfs"), 1, 0);
const starts = ops.filter(o => o.name === "moveTo").map(o => o.args);
const want = k => [g.L + (59 - k) * g.dx, g.y0 + k * g.dy + 0.5];
check("  slice 0 (the newest) at the back, its area from (L + (N - 1) dx, y0) (1 = yes)",
      yes(starts[0][0] === want(0)[0] && starts[0][1] === want(0)[1]), 1, 0);
check("  slice 4 one step in front of slice 3: (-dx, +dy) (1 = yes)",
      yes(starts[8][0] - starts[6][0] === -g.dx && starts[8][1] - starts[6][1] === g.dy), 1, 0);
check("  slice 2 (after a break) stroked in the marker colour, the others in channel 1's (1 = yes)",
      yes(strokes[2].stroke === "--marker" && strokes[0].stroke === "--ch1" && strokes[4].stroke === "--ch1"), 1, 0);
check("  filled with channel 1's colour at 15 % over the background (1 = rgb(217, 235, 249))",
      yes(fills[0].fill === "rgb(217, 235, 249)"), 1, 0);
const vis = elements.wf.ctx.ops, blit = vis.filter(o => o.name === "drawImage").at(-1);
check("the frame crops the chart: the plot area's part of the picture, from (L, 0), W by H, drawn into the plot area " +
      "at its CSS size, nothing into the margins (1 = yes)",
      yes(blit && blit.args.length === 9 && blit.args[0] === run("wfView.pic.pic").cv && blit.args[1] === g.L &&
          blit.args[2] === 0 && blit.args[3] === g.W && blit.args[4] === g.H && blit.args[5] === P.m.l &&
          blit.args[6] === P.m.t && blit.args[7] === g.W / g.dpr && blit.args[8] === g.H / g.dpr), 1, 0);
const texts = () => vis.filter(o => o.name === "fillText").map(o => String(o.args[0]));
const blitAt = vis.indexOf(blit);
check("  the labels and the frame drawn over it (1 = yes)",
      yes(vis.findIndex(o => o.name === "fillText" && o.args[0] === "dBFS") > blitAt &&
          vis.map(o => o.name).lastIndexOf("strokeRect") > blitAt), 1, 0);
check("labels: the time of the newest slice, 0 ms, and the level unit (1 = yes)",
      yes(texts().includes("0 ms") && texts().includes("dBFS") && texts().includes("Hz")), 1, 0);
// the level scale beside the newest slice, where the times start (framework_plan.md, Section 156.15): its labels in the
// right margin at the back slice's heights, none within 14 px of its baseline (the first time keeps that corner), its
// unit above the plot area at the scale
const xr = P.m.l + P.pw, yBack = P.m.t + g.y0 / g.dpr, filled = vis.filter(o => o.name === "fillText");
const levelLabels = filled.filter(o => /^-?[0-9]+$/.test(String(o.args[0])) && o.args[1] === xr + 6);
check(`the level scale at the newest slice's right end: ${levelLabels.map(o => o.args[0]).join(", ")} right of the ` +
      "plot area, within the back slice's height and none within 14 px of its baseline (1 = yes)",
      yes(levelLabels.length >= 2 && levelLabels.every(o => o.args[2] <= yBack - 14 &&
                                                         o.args[2] >= yBack - g.hs / g.dpr - 1e-9)), 1, 0);
check("  its unit above the plot area at the scale, as a y unit (1 = yes)",
      yes(filled.some(o => o.args[0] === "dBFS" && o.args[1] === xr && o.args[2] === P.m.t - 5)), 1, 0);
check("  nothing left of the plot area but what sinks out there: no label in the left margin (1 = yes)",
      yes(filled.every(o => o.args[1] >= P.m.l - 1e-9 || o.args[2] > P.m.t + P.ph)), 1, 0);
check(`side panel: "${elements["wf-info"].textContent}" (1 = 5 of 60 slices 10.7 ms apart, over 629 ms)`,
      yes(elements["wf-info"].textContent === "5 of 60 slices 10.7 ms apart, over 629 ms"), 1, 0);
check("side panel: input 1, the FFT length and the window (1 = yes)",
      yes(elements["wf-source"].textContent === "Input 1, 2048-point FFT, Hann"), 1, 0);

// ---- a new slice: design B --------------------------------------------------------------------------------------------
console.log("a new slice, design B");
const before = run("wfView.pic.pic"), spareBefore = run("wfView.pic.spare");
deliver(rowsMsg([-50]));
const after = run("wfView.pic.pic");
check("the picture and the spare canvas swapped (1 = yes)", yes(after === spareBefore && run("wfView.pic.spare") === before), 1, 0);
ops = after.cx.ops;
const copy = ops.filter(o => o.name === "drawImage");
check("the picture copied once (copies)", copy.length, 1, 0);
check("  from the old picture, one step toward the front: (-dx, +dy), with the operation copy (1 = yes)",
      yes(copy[0].args[0] === before.cv && copy[0].args[1] === -g.dx && copy[0].args[2] === g.dy &&
          copy[0].op === "copy"), 1, 0);
const clears = ops.filter(o => o.name === "clearRect");
check("  no clear of the whole canvas before it; the uncovered bands cleared after it, dy rows at the top and dx " +
      "columns at the right (1 = yes)",
      yes(clears.length === 2 && ops.indexOf(clears[0]) > ops.indexOf(copy[0]) &&
          clears[0].args.join() === [0, 0, g.PW, g.dy].join() &&
          clears[1].args.join() === [g.PW - g.dx, 0, g.dx, g.PH].join()), 1, 0);
const late = ops.slice(ops.indexOf(copy[0]) + 1).filter(o => o.name === "fill" || o.name === "stroke");
check(`the new slice: its stroke, then its fill ("${late.map(o => o.name).join(", ")}"; 1 = stroke, fill)`,
      yes(late.length === 2 && late[0].name === "stroke" && late[1].name === "fill"), 1, 0);
check("  both behind what is there: destination-over (1 = yes)",
      yes(late.every(o => o.op === "destination-over")), 1, 0);
const newStart = ops.slice(ops.indexOf(copy[0]) + 1).find(o => o.name === "moveTo");
check("  at the back: its curve from x = L + (N - 1) dx + 0.5 (px)", newStart.args[0], g.L + 59 * g.dx + 0.5, 0);
check("  the context left at source-over (1 = yes)", yes(after.cx.globalCompositeOperation === "source-over"), 1, 0);
check("six slices, the new one first (slices, dBFS)", run("slices.length") * 1000 + sliceLevel(0), 6 * 1000 - 50, 0);
check("only one slice drawn for it: no repaint (fills on the new picture)", ops.filter(o => o.name === "fill").length, 1, 0);

// ---- the slices past the front: they sink out, in the shift as in a repaint (Section 80.8) ---------------------------
console.log("the slices past the front of the stack");
setSel("wf-slices", 20);
check("20 slices: a hello asks for 20 more from the main page (slices asked)", hellos().at(-1).m.slices, 20, 0);
deliver(rowsMsg(Array.from({length: 19}, (_, i) => -45 + i)));
deliver(rowsMsg([-20]));
const gPast = run("geometry(plot)"), spillPast = run("spill(geometry(plot))");
const lineW = Math.max(1, Math.round(gPast.dpr));
check("the places past the front that still show, through the lower margin: ceil((hs + line + B) / dy), or fewer " +
      "through the left one, ceil((Mw + L) / dx) (places)", spillPast,
      Math.min(Math.ceil((gPast.hs + lineW + gPast.B) / gPast.dy),
               gPast.dx > 0 ? Math.ceil((gPast.Mw + gPast.L) / gPast.dx) : Infinity), 0);
check("  the last that can show in the plot box, which crops the picture, its line's half width counted: " +
      "ceil((hs + 1 + line/2) / dy) - 1, or through the left ceil((Mw + max(0, (line - 1)/2)) / dx) - 1 (places)",
      run("Wf3d.shown(geometry(plot))"),
      Math.min(Math.ceil((gPast.hs + 1 + lineW / 2) / gPast.dy) - 1,
               gPast.dx > 0 ? Math.ceil((gPast.Mw + Math.max(0, (lineW - 1) / 2)) / gPast.dx) - 1 : Infinity,
               spillPast), 0);
const opsPast = run("wfView.pic.pic").cx.ops, fromClear = opsPast.slice(opsPast.map(o => o.name).lastIndexOf("clearRect"));
check("the 20th new slice is shifted in like the others, no repaint every N slices (fills since the clear)",
      fromClear.filter(o => o.name === "fill").length, 1, 0);
const keptPast = Math.min(26, 20 + spillPast);  // 6 slices before, 20 new
check("the slices kept: the stack's 20 and those past its front that still show (slices)", run("slices.length"), keptPast,
      0);

// ---- every slice again once the slices stop ---------------------------------------------------------------------------
console.log("the slices stop");
const fillsBefore = run("wfView.pic.pic").cx.ops.filter(o => o.name === "fill").length;
clock.t += 1500;
intervals.forEach(fn => fn());
flush();
check("1.5 s without a slice: every slice drawn again once, those past the front too (fills added)",
      run("wfView.pic.pic").cx.ops.filter(o => o.name === "fill").length - fillsBefore, keptPast, 0);
intervals.forEach(fn => fn());
flush();
check("  and not again at the next second (fills added)",
      run("wfView.pic.pic").cx.ops.filter(o => o.name === "fill").length - fillsBefore, keptPast, 0);
check("  the hello goes on each second (1 = yes)", yes(hellos().length >= 4), 1, 0);
clock.t += 3000;
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT));
run("requestDraw.now('wf')");
check("no row for 3 s: the plot marked stale (1 = yes)", yes(texts().some(t => /no new row for 3 s/.test(t))), 1, 0);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT, {held: true}));
run("requestDraw.now('wf')");
check("held by the main page: the plot marked held (1 = yes)", yes(texts().includes("held")), 1, 0);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT));
// The one-second timer asks for a frame only where what the frame shows changes with time (webgl_drawing_review.md,
// section 3): none with the stale mark drawn already, one when the mark comes after rows, none at the next second.
run("requestDraw.now('wf')");
rafs.length = 0;
timeouts.length = 0;
intervals.forEach(fn => fn());
check("the timer with the stale mark drawn: no frame asked for (frames and timeouts queued)",
      rafs.length + timeouts.length, 0, 0);
deliver(rowsMsg([-58]));
clock.t += 3500;
rafs.length = 0;
timeouts.length = 0;
intervals.forEach(fn => fn());
check("the timer when the slices stop and the stale mark comes: a frame asked for (1 = yes)",
      yes(rafs.length + timeouts.length > 0), 1, 0);
flush();
check("  the mark drawn (1 = yes)", yes(texts().some(t => /no new row for 3 s/.test(t))), 1, 0);
rafs.length = 0;
timeouts.length = 0;
intervals.forEach(fn => fn());
check("  and no frame asked for at the next second (frames and timeouts queued)", rafs.length + timeouts.length, 0, 0);

// ---- slices dropped while they could still show: reported, the drain not (plan Section 142.4, case C) ---------------
console.log("slices dropped while they could still show");
const warns = [];
sandbox.console = Object.assign(Object.create(console), {warn: m => warns.push(String(m))});
const keepFull = run("keepCount()");
deliver(rowsMsg(Array.from({length: keepFull + 9 - run("slices.length")}, (_, i) => -60 + (i % 20))));
check(`a full stack and pile, 9 slices drained past the last place kept: ${keepFull} slices kept (slices)`,
      run("slices.length"), keepFull, 0);
check("  the drain reported nowhere: no console line, the side panel's message line empty (1 = yes)",
      yes(warns.length === 0 && elements["wf-message"].textContent === ""), 1, 0);
// the plot much taller for a while: Eq. 369 then keeps fewer places past the front, but those it drops lie past the
// plot box, which crops the picture (Section 142.5), so nothing that could show is lost
const g1 = run("geometry(plot)"), shows1 = g1.i0 + g1.n + run("Wf3d.shown(geometry(plot))");
elements.wf.getBoundingClientRect = () => ({left: 0, top: 0, width: 920, height: 2400});
run("plot.resize()");
const g2 = run("geometry(plot)"), keep2 = run("keepCount()");
deliver(rowsMsg([-61]));
check(`a plot of ${g2.W} x ${g2.H} px keeps ${keep2} of ${keepFull}, no fewer than the ${shows1} that can show in ` +
      "the box: nothing reported (1 = yes)",
      yes(run("slices.length") === keep2 && keep2 < keepFull && keep2 >= shows1 && warns.length === 0), 1, 0);
// the plot very low for a while, its steps one pixel, so that more places past the front show in its box; back at its
// size, the count kept falls below them
elements.wf.getBoundingClientRect = () => ({left: 0, top: 0, width: 920, height: 128});
run("plot.resize()");
const gLow = run("geometry(plot)"), keepLow = run("keepCount()");
deliver(rowsMsg(Array.from({length: keepLow}, (_, i) => -60 + (i % 20))));
const showsLow = gLow.i0 + gLow.n + run("Wf3d.shown(geometry(plot))");
elements.wf.getBoundingClientRect = () => ({left: 0, top: 0, width: 920, height: 520});
run("plot.resize()");
const gBack = run("geometry(plot)"), keepBack = run("keepCount()");
deliver(rowsMsg([-62]));
const lost = Math.min(keepLow + 1, showsLow) - keepBack;
check(`a plot of ${gLow.W} x ${gLow.H} px (steps of ${gLow.dy} px) shows ${showsLow} and keeps ${keepLow}; back at ` +
      `${gBack.W} x ${gBack.H} px it keeps ${keepBack}: the next slice drops ${lost} that could show (slices)`,
      run("slices.length"), keepBack, 0);
const said = elements["wf-message"].textContent;
check(`  said once in the console and on the message line: "${said}" (1 = yes)`,
      yes(lost > 0 && warns.length === 1 && warns[0] === `3D waterfall: ${said}` &&
          / \d+ slices? that could still show dropped: the slices kept fell from \d+ to \d+, /.test(said) &&
          said.includes(`${lost} slice`) && said.includes(`from ${keepLow} to ${keepBack}`) &&
          said.includes(`${gBack.W} × ${gBack.H} px, not ${gLow.W} × ${gLow.H} px`) && /^\d\d:\d\d:\d\d: /.test(said) &&
          elements["wf-message"].title === said), 1, 0);
deliver(rowsMsg([-62, -63]));
check("  the plot back at its size: nothing more reported, the line kept (1 = yes)",
      yes(warns.length === 1 && elements["wf-message"].textContent === said), 1, 0);
setSel("wf-height", "30");
deliver(rowsMsg([-64]));
check("a setting of the user's (Height 30 %) keeps fewer: the next slice drops the rest unreported (1 = yes)",
      yes(warns.length === 1 && run("keepCount()") < keepFull && run("slices.length") === run("keepCount()")), 1, 0);
setSel("wf-height", "55");
deliver(rowsMsg([-65]));
check("  Height 55 % again: nothing reported at the next slice (1 = yes)", yes(warns.length === 1), 1, 0);

// ---- the look ----------------------------------------------------------------------------------------------------------
console.log("the look");
setSel("wf-draw", "lines");
run("requestDraw.now('wf')");
ops = run("wfView.pic.pic").cx.ops;
const lastRepaint = ops.slice(ops.map(o => o.name).lastIndexOf("clearRect"));
check("lines: every slice filled with the plot's background beneath its line (1 = yes)",
      yes(lastRepaint.filter(o => o.name === "fill").every(o => o.fill === "rgb(255, 255, 255)")), 1, 0);
setSel("wf-colour", "map");
check("by level: the colour map's row shown (1 = yes)", yes(elements["wf-cmap-row"].hidden === false), 1, 0);
run("requestDraw.now('wf')");
ops = run("wfView.pic.pic").cx.ops;
const grads = ops.slice(ops.map(o => o.name).lastIndexOf("clearRect")).filter(o => o.name === "createLinearGradient");
// the slices a repaint draws: the stack's and those past its front the window holds (plan Section 80.8)
const drawnNow = () => run("Math.min(slices.length - geometry(plot).i0, geometry(plot).n + spill(geometry(plot)))");
// a slice after a break is drawn in the marker colour, with no gradient
const gradedNow = () => drawnNow() - run(`slices.slice(geometry(plot).i0, geometry(plot).i0 + ${drawnNow()})` +
                                         ".filter(s => s.brk).length");
check("by level: a gradient per slice drawn for the line, none after a break, lines filled plain (gradients)",
      grads.length, gradedNow(), 0);
const g20 = run("geometry(plot)");  // the stack of 20 slices
check("  from the newest slice's baseline up to the top of its height (1 = yes)",
      yes(grads[0].args[0] === 0 && grads[0].args[1] === g20.y0 && grads[0].args[3] === g20.y0 - g20.hs), 1, 0);
setSel("wf-draw", "filled");
run("requestDraw.now('wf')");
ops = run("wfView.pic.pic").cx.ops;
check("by level, filled: two gradients per slice drawn, line and fill (gradients)",
      ops.slice(ops.map(o => o.name).lastIndexOf("clearRect")).filter(o => o.name === "createLinearGradient").length,
      2 * gradedNow(), 0);
setSel("wf-colour", "channel");

// ---- the floor and the scale ----------------------------------------------------------------------------------------------
console.log("the floor and the scale");
const hOf = level => run(`Wf3d.heights({data: new Float32Array(${BINS}).fill(${level})}, columns(geometry(plot)), scale(), new Float32Array(4))[0]`);
check("no floor: -130 dBFS at (-130 + 140) / 140 of the height", hOf(-130), 10 / 140, 1e-6);
setSel("wf-floor", "-120");
check("floor -120 dBFS: -130 dBFS at the baseline", hOf(-130), 0, 0);
check("  -110 dBFS still at (-110 + 140) / 140: the scale stays", hOf(-110), 30 / 140, 1e-6);
setSel("wf-floor", "none");
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT, {shift: 20, unit: "dBV", off: 7}));
check("the main page's units: the lists relabelled, 0 dBFS as 20 dBV (1 = yes)",
      yes(elements["wf-top"].options.find(o => o.value === "0").text === "20 dBV"), 1, 0);
check("  the scale's ends moved by the shift (dB, top + bottom)", run("scale().top + scale().bottom"), 20 + (-120), 0);
check("  a row's level shows plus the offset: -147 dBFS at the bottom of the scale", run(
      `Wf3d.heights({data: new Float32Array(${BINS}).fill(-127.0001)}, columns(geometry(plot)), scale(), new Float32Array(4))[0]`),
      0, 1e-5);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT));
elements["wf-top-dn"].click();
flush();
check("the heading's Top: - steps the list from 0 to -20 dBFS (dB)", parseFloat(elements["wf-top"].value), -20, 0);
check("  its box shows it (1 = -20)", yes(elements["wf-top-val"].textContent === "-20"), 1, 0);
setSel("wf-top", "0");

// ---- the angle --------------------------------------------------------------------------------------------------------
console.log("the angle");
setSel("wf-angle", "0");
const g0 = run("geometry(plot)");
check("0 degrees: dx = 0, the slices straight above each other, the axis the whole width (px)", g0.dx * 1e6 + g0.Mw, g0.W, 0);
setSel("wf-angle", "60");
const g60 = run("geometry(plot)");
check("60 degrees: dx = round(dy tan 60) (px)", g60.dx, Math.round(g60.dy * Math.tan(Math.PI / 3)), 0);
check("  the angle drawn, atan(dx / dy) (degrees)", g60.angle, Math.atan2(g60.dx, g60.dy) * 180 / Math.PI, 1e-12);
run("requestDraw.now('wf')");
check(`  within half a degree of 60: the side panel names no other ("${elements["wf-info"].textContent}"; 1 = yes)`,
      yes(!elements["wf-info"].textContent.includes("drawn")), 1, 0);
setSel("wf-angle", "30");
run("requestDraw.now('wf')");
const g30 = run("geometry(plot)"), note = `; ${g30.angle.toFixed(1)}° drawn`;
check(`30 degrees on ${g30.dy}-pixel steps: the angle whole pixels give is named ("${note}"; 1 = yes)`,
      yes(Math.abs(g30.angle - 30) > 0.5 && elements["wf-info"].textContent.endsWith(note) &&
          elements["wf-info"].title === elements["wf-info"].textContent), 1, 0);
setSel("wf-angle", "45");

// ---- the axes, each logarithmic or linear ---------------------------------------------------------------------------
console.log("the axes");
// The texts of one draw of the plot alone.
const drawTexts = () => { elements.wf.ctx.ops.length = 0; run("requestDraw.now('wf')"); return texts(); };
let Cx = run("columns(geometry(plot))");
check("frequency axis: logarithmic by default, from 20 Hz or one bin, 23.44 Hz here (1 = yes)",
      yes(Cx.ax.log === true && Cx.ax.fmin === Math.max(20, DX)), 1, 0);
const fillsLog = run("wfView.pic.pic").cx.ops.filter(o => o.name === "fill").length;
setSel("wf-faxis", "lin");
let tx = drawTexts();
Cx = run("columns(geometry(plot))");
const gLin = run("geometry(plot)"), mid = Math.floor(gLin.Mw / 2);
check("linear: from 0 Hz to half the rate, the window's own choice (1 = yes)",
      yes(Cx.ax.log === false && Cx.ax.fmin === 0 && Cx.ax.fmax === 24000), 1, 0);
check("  the middle column's first bin at its frequency on the linear axis (bin)",
      Cx.lo[mid], Math.ceil(Cx.ax.at(mid / gLin.Mw) / DX), 0);
check("  every slice drawn again for it (fills added)", run("wfView.pic.pic").cx.ops.filter(o => o.name === "fill").length - fillsLog,
      run("Math.min(slices.length, N() + spill(geometry(plot)))"), 0);
check("  the frequencies labelled in kHz (1 = yes)", yes(tx.includes("kHz") && tx.includes("10")), 1, 0);
setSel("wf-faxis", "log");
const hAt = level => run(`Wf3d.heights({data: new Float32Array(${BINS}).fill(${level})}, columns(geometry(plot)), scale(), ` +
                         "new Float32Array(4))[0]");
setSel("wf-laxis", "lin");
check("level axis linear: 20 dB below Top at a tenth of the height (Eq. 300)", hAt(-20), 0.1, 1e-6);
check("  20 log10(2) = 6.02 dB below Top at half the height", hAt(-20 * Math.log10(2)), 0.5, 1e-6);
check("  Top and above at the full height", hAt(3), 1, 0);
check("  -160 dBFS next to the baseline", hAt(-160), 0, 1e-7);
setSel("wf-floor", "-120");
check("  floor -120 dBFS: -130 dBFS at the baseline", hAt(-130), 0, 0);
check("    -110 dBFS still its amplitude, 10^(-110/20) of Top's", hAt(-110), Math.pow(10, -5.5), 1e-12);
setSel("wf-floor", "none");
tx = drawTexts();
check("  Bottom not used: its list and the heading's buttons off, its box a dash (1 = yes)",
      yes(elements["wf-bottom"].disabled === true && elements["wf-bottom-dn"].disabled === true &&
          elements["wf-bottom-up"].disabled === true && elements["wf-bottom-val"].textContent === "–"), 1, 0);
check(`  0 dBFS at Top: rms amplitudes 0 to 0.7071 FS (1 = FS rms, 0.2, 0.6, no 1.0)`,
      yes(tx.includes("FS rms") && tx.includes("0.2") && tx.includes("0.6") && !tx.includes("1.0") && !tx.includes("-40")),
      1, 0);
const units = run("['dBFS', 'dBV', 'dBu', 'dB SPL', 'dBV/√Hz'].map(u => linearOf(u))");
check("  the linear units and references, rms (plan Section 96): FS rms 1/sqrt 2, V rms 1, V rms sqrt(0.6), Pa rms " +
      "20e-6, V/√Hz 1 (1 = yes)",
      yes(JSON.stringify(units) === JSON.stringify([{unit: "FS rms", ref: Math.SQRT1_2}, {unit: "V rms", ref: 1},
          {unit: "V rms", ref: Math.sqrt(0.6)}, {unit: "Pa rms", ref: 20e-6}, {unit: "V/√Hz", ref: 1}])), 1, 0);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT, {unit: "dBu"}));
tx = drawTexts();
check("  0 dBu at Top: 774.6 mV rms, the scale in mV by 200 (1 = mV rms, 200, 600)",
      yes(tx.includes("mV rms") && tx.includes("200") && tx.includes("600") && !tx.includes("800")), 1, 0);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT, {unit: "dBV", shift: 20}));
tx = drawTexts();
check("  20 dBV at Top: 10 V rms, the scale in V by 2 (1 = V rms, 2, 10)", yes(tx.includes("V rms") && tx.includes("2") &&
      tx.includes("10")), 1, 0);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT));
setSel("wf-laxis", "db");
tx = drawTexts();
check("back to dB: Bottom in use again and the scale in dBFS (1 = yes)",
      yes(elements["wf-bottom"].disabled === false && elements["wf-bottom-val"].textContent !== "–" &&
          tx.includes("dBFS") && tx.includes("-40")), 1, 0);

// ---- the ranges: x, y and z from and to (the Ranges panel) ------------------------------------------------------------
console.log("the ranges");
const typeIn = (id, v) => { elements[id].value = String(v); elements[id].dispatchEvent({type: "change"}); flush(); };
// twenty rows of known levels: slice i (0 the newest) flat at -81 - i dBFS
deliver(rowsMsg(Array.from({length: 20}, (_, i) => -100 + i)));
check("twenty rows: slice i at -81 - i dBFS (slices 0 and 19)", sliceLevel(0) * 1000 + sliceLevel(19), -81000 - 100, 0);
// X
typeIn("wf-xlo", 100); typeIn("wf-xhi", 10000);
let ax = run("columns(geometry(plot)).ax");
check("X from 100 to 10 000 Hz: the axis drawn over them (1 = yes)", yes(ax.fmin === 100 && ax.fmax === 10000), 1, 0);
typeIn("wf-xlo", 5000); typeIn("wf-xhi", 1000);
ax = run("columns(geometry(plot)).ax");
run("requestDraw.now('wf')");
check("X from at or above to: not taken, the main page's range drawn and said (1 = yes)",
      yes(ax.fmin === Math.max(20, DX) && ax.fmax === 24000 &&
          elements["wf-range-msg"].textContent.startsWith("X: from lies at or above to")), 1, 0);
elements["wf-x-auto"].click(); flush();
run("requestDraw.now('wf')");
check("X Auto: both fields empty, the range in force shown greyed (1 = yes)",
      yes(elements["wf-xlo"].value === "" && elements["wf-xhi"].value === "" &&
          elements["wf-xlo"].placeholder === String(Math.max(20, DX)) && elements["wf-xhi"].placeholder === "24000" &&
          elements["wf-range-msg"].textContent === ""), 1, 0);
// Z: ages from 50 to 120 ms at 10.67 ms a slice: slices ceil(4.69) = 5 to floor(11.25) = 11, seven of them
typeIn("wf-zlo", 0.05); typeIn("wf-zhi", 0.12);
const gz = run("geometry(plot)");
check("Z from 50 to 120 ms: slices 5 to 11 drawn, seven filling the depth (Eq. 302; 1 = yes)",
      yes(gz.i0 === 5 && gz.n === 7), 1, 0);
let zops = run("wfView.pic.pic").cx.ops, zrep = zops.slice(zops.map(o => o.name).lastIndexOf("clearRect"));
const scz = run("scale()"), hOfLevel = L => (L - scz.bottom) / (scz.top - scz.bottom);
const firstPoint = ops => ops.find(o => o.name === "lineTo");
check("  the seven drawn again, back to front, and the older ones past their front (fills)",
      zrep.filter(o => o.name === "fill").length, drawnNow(), 0);
check("  slice 5 (-86 dBFS) at the back: its first point at y0 - h hs, h kept in 32-bit floats (px)",
      firstPoint(zrep).args[1], gz.y0 - hOfLevel(-86) * gz.hs, 1e-4);
tx = drawTexts();
check(`  the times from the back slice's age: the first label -60 ms (1 = yes)`, yes(tx.includes("-60 ms")), 1, 0);
run("wfView.pic.pic").cx.ops.length = 0;  // the two canvases' calls so far, from earlier copies, set aside
run("wfView.pic.spare").cx.ops.length = 0;
deliver(rowsMsg([-70]));
zops = run("wfView.pic.pic").cx.ops;
const zcopy = zops.filter(o => o.name === "drawImage"), zlate = zops.slice(zops.indexOf(zcopy.at(-1)) + 1);
// drawn behind, the stroke comes first: its curve starts with a moveTo at the first column's point
const curveStart = zlate.find(o => o.name === "moveTo");
check("a new row: the picture shifted once and the slice now 5th newest (-85 dBFS) drawn behind at the back (1 = yes)",
      yes(zcopy.length === 1 && zlate.filter(o => o.name === "stroke" || o.name === "fill").every(o => o.op === "destination-over") &&
          Math.abs(curveStart.args[1] - (gz.y0 - hOfLevel(-85) * gz.hs)) < 1e-4 && run("slices[5].data[0]") === -85), 1, 0);
typeIn("wf-zlo", 0.2); typeIn("wf-zhi", 0.1);
run("requestDraw.now('wf')");
check("Z from at or above to: not taken, the whole stack drawn and said (1 = yes)",
      yes(run("geometry(plot).n") === 20 && elements["wf-range-msg"].textContent.includes("Z: from lies at or above to")), 1, 0);
elements["wf-z-auto"].click(); flush();
run("requestDraw.now('wf')");
check("Z Auto: the whole stack, 0 to 19 slices back shown greyed (1 = yes)",
      yes(elements["wf-zlo"].value === "" && run("geometry(plot).n") === 20 && elements["wf-zlo"].placeholder === "0" &&
          Math.abs(parseFloat(elements["wf-zhi"].placeholder) - 19 * RI) < 1e-6), 1, 0);
// Y in dB
check("Y's fields show Bottom and Top in the units shown (1 = -140, 0)",
      yes(elements["wf-ylo"].value === "-140" && elements["wf-yhi"].value === "0"), 1, 0);
typeIn("wf-yhi", -30);
check("Y to -30 dBFS, between Top's steps: the list takes it and Top is -30 (1 = yes)",
      yes(elements["wf-top"].value === "-30" && run("scale().top") === -30 &&
          elements["wf-top"].options.some(o => o.value === "-30" && o.dataset.typed)), 1, 0);
check("  Top's step box shows it (1 = -30)", yes(elements["wf-top-val"].textContent === "-30"), 1, 0);
elements["wf-top-dn"].click(); flush();
check("  - steps on to the list's next value below, -40, and the typed value goes (1 = yes)",
      yes(elements["wf-top"].value === "-40" && !elements["wf-top"].options.some(o => o.value === "-30")), 1, 0);
typeIn("wf-ylo", 10);
check("Y from above to: not taken, Bottom kept, said (1 = yes)",
      yes(elements["wf-bottom"].value === "-140" && elements["wf-range-msg"].textContent.startsWith("Y: from must lie below to")),
      1, 0);
typeIn("wf-ylo", -100);
check("Y from -100 dBFS, one of Bottom's steps: Bottom -100, no typed option (1 = yes)",
      yes(elements["wf-bottom"].value === "-100" && !elements["wf-bottom"].options.some(o => o.dataset.typed) &&
          elements["wf-range-msg"].textContent === ""), 1, 0);
// Y linear: from 0.2 FS
setSel("wf-laxis", "lin");
elements["wf-y-auto"].click(); flush();
typeIn("wf-ylo", 0.2);
check("linear Y from 0.2 FS: 0 dBFS (0.7071 FS rms) at the full height (Eq. 301)", hAt(0), 1, 1e-6);
check("  20 log10(0.5 sqrt 2) = -3.01 dBFS (0.5 FS rms) at (0.5 - 0.2) / (0.7071 - 0.2) = 0.5917",
      hAt(20 * Math.log10(0.5 * Math.SQRT2)), (0.5 - 0.2) / (Math.SQRT1_2 - 0.2), 1e-6);
check("  -20 dBFS (0.0707 FS rms), below from, at the baseline", hAt(-20), 0, 0);
typeIn("wf-yhi", 0.5);
check("linear Y to 0.5 FS rms: Top set to 20 log10(0.5 sqrt 2) = -3.01 dBFS, a typed value (dB)", run("scale().top"),
      -3.01, 0);
tx = drawTexts();
check("  the scale labelled from 0.2 to 0.5 FS in steps of 0.05, its label at the back baseline (0.20) left out, as " +
      "the first time keeps that corner (Section 156.15) (1 = 0.25, 0.30, 0.50, no 0.20)",
      yes(!tx.includes("0.20") && tx.includes("0.25") && tx.includes("0.30") && tx.includes("0.50") &&
          !tx.includes("0.10")), 1, 0);
check("  the fields: from 0.2, to 0.5 FS within 0.001 (1 = yes)",
      yes(elements["wf-ylo"].value === "0.2" && Math.abs(parseFloat(elements["wf-yhi"].value) - 0.5) < 1e-3 &&
          elements["wf-y-label"].textContent === "Y (FS rms)"), 1, 0);
elements["wf-y-auto"].click(); flush();
check("Y Auto: from zero, Top 0 and Bottom -140 dBFS again, the typed value gone (1 = yes)",
      yes(run("linFrom") === 0 && elements["wf-top"].value === "0" && elements["wf-bottom"].value === "-140" &&
          !elements["wf-top"].options.some(o => o.dataset.typed)), 1, 0);
setSel("wf-laxis", "db");
// a typed level kept in the browser comes back as an option before header.js sets it
sandbox.localStorage = {getItem: k => (k === "scm-ui:/static/waterfall.html:wf-top" ? "-37" : null)};
run("restoreTyped()");
check("a typed Top kept in the browser: the list holds -37 again for header.js to set (1 = yes)",
      yes(elements["wf-top"].options.some(o => o.value === "-37" && o.dataset.typed)), 1, 0);
delete sandbox.localStorage;
setSel("wf-top", "0");
check("  and it goes once another value is chosen (1 = yes)", yes(!elements["wf-top"].options.some(o => o.value === "-37")), 1, 0);

// ---- the rows per slice and the requests --------------------------------------------------------------------------------
console.log("the rows per slice");
setSel("wf-every", "5");
h = hellos().at(-1).m;
check("5 rows per slice: a new request asks for 20 slices of 5 rows (1 = yes)", yes(h.slices === 20 && h.every === 5), 1, 0);
const seq = h.seq, nSlices = run("slices.length");
deliver(rowsMsg([-99, -98], [0, 0], {history: true, seq: seq - 1}));
check("an answer to an older request is ignored (slices)", run("slices.length"), nSlices, 0);
const warnsBefore = warns.length;
deliver(rowsMsg([-99, -98], [0, 0], {history: true, seq}));
check("the answer to this one rebuilds the stack, even with fewer slices (slices)", run("slices.length"), 2, 0);
check("  the slices it drops unreported: the user asked for it (1 = yes)", yes(warns.length === warnsBefore), 1, 0);
deliver(rowsMsg([-10, -11, -12, -13, -14]));
check("five new rows make one slice, the fifth (slices, dBFS)", run("slices.length") * 1000 + sliceLevel(0), 3 * 1000 - 14, 0);
const frames = () => elements.wf.ctx.ops.filter(o => o.name === "drawImage").length;  // a frame copies the picture once
let framesBefore = frames();
deliver(rowsMsg([-15, -16, -17, -18], [0, 1, 0, 0]));
check("four more rows make none yet (slices)", run("slices.length"), 3, 0);
check("  and no frame is drawn for them: nothing shown changed (frames)", frames() - framesBefore, 0, 0);
framesBefore = frames();
deliver(rowsMsg([-19]));
check("the fifth makes a slice, flagged for the break among its rows (1 = yes)",
      yes(run("slices.length") === 4 && sliceLevel(0) === -19 && run("slices[0].brk") === true), 1, 0);
check("  and one frame is drawn for it (frames)", frames() - framesBefore, 1, 0);
setSel("wf-every", "1");
deliver(rowsMsg([-30], [0], {channel: 1}));
check("rows of another channel start the stack again (slices)", run("slices.length"), 1, 0);
check("  drawn in that channel's colour (1 = yes)",
      yes(run("wfView.pic.pic").cx.ops.filter(o => o.name === "stroke").at(-1).stroke === "--ch2"), 1, 0);
check(`  the four slices of input 1 reported: "${elements["wf-message"].textContent}" (1 = yes)`,
      yes(elements["wf-message"].textContent.endsWith(
          ": 4 slices that could still show dropped: rows of other settings came (input 1 to input 2).") &&
          warns.length === warnsBefore + 1), 1, 0);
// the request this window makes when it opens, answered once a pile has built: the answer's N slices replace it
deliver(rowsMsg(Array.from({length: 30}, (_, i) => -40 - i), undefined, {channel: 1}));
run("wantHistory('every')");
flush();
const openSeq = hellos().at(-1).m.seq, heldNow = run("slices.length");
deliver(rowsMsg(Array.from({length: 20}, (_, i) => -50 - i), undefined, {history: true, seq: openSeq, channel: 1}));
check(`the answer to the window's opening request drops ${heldNow - 20} slices of ${heldNow}, reported (1 = yes)`,
      yes(run("slices.length") === 20 && warns.length === warnsBefore + 2 && elements["wf-message"].textContent.endsWith(
          `: ${heldNow - 20} slices that could still show dropped: the stack was rebuilt from the main page's rows, ` +
          "asked for when this window opened.")), 1, 0);

// ---- three rows in one message: one shift of three steps (Section 150.4, case F) ------------------------------------------
console.log("three rows in one message");
const before3 = run("wfView.pic.pic"), g3 = run("geometry(plot)"), n3 = run("slices.length");
run("wfView.pic.pic").cx.ops.length = 0;  // the two canvases' calls so far set aside
run("wfView.pic.spare").cx.ops.length = 0;
framesBefore = frames();
deliver(rowsMsg([-49, -48, -47], undefined, {channel: 1}));
const ops3 = run("wfView.pic.pic").cx.ops, copy3 = ops3.filter(o => o.name === "drawImage");
check("three slices kept, the message's last row the newest (slices, dBFS)", run("slices.length") * 1000 + sliceLevel(0),
      (n3 + 3) * 1000 - 47, 0);
check("  the picture copied once, three steps toward the front: (-3 dx, +3 dy), with the operation copy (1 = yes)",
      yes(copy3.length === 1 && copy3[0].args[0] === before3.cv && copy3[0].args[1] === -3 * g3.dx &&
          copy3[0].args[2] === 3 * g3.dy && copy3[0].op === "copy"), 1, 0);
const clears3 = ops3.filter(o => o.name === "clearRect");
check("  the bands of three steps cleared after it, 3 dy rows and 3 dx columns (1 = yes)",
      yes(clears3.length === 2 && ops3.indexOf(clears3[0]) > ops3.indexOf(copy3[0]) &&
          clears3[0].args.join() === [0, 0, g3.PW, 3 * g3.dy].join() &&
          clears3[1].args.join() === [g3.PW - 3 * g3.dx, 0, 3 * g3.dx, g3.PH].join()), 1, 0);
const late3 = ops3.slice(ops3.indexOf(copy3[0]) + 1).filter(o => o.name === "fill" || o.name === "stroke");
check(`  three slices drawn behind, each stroke before its fill ("${late3.map(o => o.name[0]).join("")}"; 1 = sfsfsf)`,
      yes(late3.map(o => o.name[0]).join("") === "sfsfsf" && late3.every(o => o.op === "destination-over")), 1, 0);
const curves3 = ops3.filter(o => o.name === "moveTo" && o.args[0] % 1 === 0.5).map(o => o.args[0]);
check(`  from the front one to the back one: places 2, 1, 0 (curves from x = ${curves3.join(", ")}; 1 = yes)`,
      yes(curves3.join() === [2, 1, 0].map(q => g3.L + (g3.n - 1 - q) * g3.dx + 0.5).join()), 1, 0);
check("  one frame for the message (frames)", frames() - framesBefore, 1, 0);

// ---- the WebGL drawing's controls, where WebGL cannot draw (framework_plan.md, Sections 156.11 to 156.13) ---------------
// This stand-in has no WebGL2, so that the window draws in 2D whatever the display settings say: the View list, the
// gimbal button and Reset view are there, Perspective is drawn oblique and said so, and nothing turns. The pieces the
// WebGL drawing rests on are checked as plain functions: the column levels against heights, the camera, the ticks.
console.log("the WebGL drawing's controls, drawn in 2D");
check("waterfall.html loads sgramgl.js, wf3dgl.js and wf3dview.js after wf3d.js and before waterfall.js " +
      "(1 = yes)",
      yes(html.indexOf("/static/wf3d.js") < html.indexOf("/static/sgramgl.js") &&
          html.indexOf("/static/sgramgl.js") < html.indexOf("/static/wf3dgl.js") &&
          html.indexOf("/static/wf3dgl.js") < html.indexOf("/static/wf3dview.js") &&
          html.indexOf("/static/wf3dview.js") < html.indexOf("/static/waterfall.js")), 1, 0);
check(`the Look panel's View: ${elements["wf-view"].options.map(o => o.value).join(", ")}, Oblique first and chosen ` +
      "(1 = yes)", yes(elements["wf-view"].options.map(o => o.value).join() === "oblique,perspective" &&
                       elements["wf-view"].value === "oblique"), 1, 0);
const head = html.slice(html.indexOf('class="plot-head"'), html.indexOf('<canvas id="wf"'));
check("the gimbal button in the plot's heading, off (aria-pressed false) and disabled at first (1 = yes)",
      yes(head.includes('id="wf-gimbal"') && /id="wf-gimbal" aria-pressed="false" disabled/.test(head)), 1, 0);
check("without WebGL2 the drawing is 2D: no WebGL plot area, mode 2d (1 = yes)",
      yes(run("plot.glArea") === null && run("wfView.mode()") === "2d"), 1, 0);
check("  the gimbal and Reset view disabled, Angle not (1 = yes)",
      yes(elements["wf-gimbal"].disabled === true && elements["wf-reset-view"].disabled === true &&
          elements["wf-angle"].disabled === false), 1, 0);
// the fills one repaint adds to the picture (the stand-in's context records every call since it was made)
const repaintFills = () => {
    const n = picOps().length;
    run("wfView.repaint(); requestDraw.now('wf')");
    return picOps().slice(n).filter(o => o.name === "fill").length;
};
const fillsOblique = repaintFills();
setSel("wf-view", "perspective");
check(`Perspective chosen without WebGL: drawn oblique all the same, every slice repainted (fills; ${fillsOblique} ` +
      "in the oblique view)", repaintFills(), fillsOblique, 0);
check("  the line under Clear says why (1 = yes)",
      yes(elements["wf-message"].textContent.includes("Perspective needs the WebGL drawing")), 1, 0);
check("  Angle stays enabled, the gimbal and Reset view disabled (1 = yes)",
      yes(elements["wf-angle"].disabled === false && elements["wf-gimbal"].disabled === true &&
          elements["wf-reset-view"].disabled === true), 1, 0);
const cam0 = JSON.stringify(run("wfView.camera"));
elements["wf-gimbal"].click();
for (const [type, x] of [["pointerdown", 100], ["pointermove", 180], ["pointerup", 180]])
    for (const fn of elements.wf._l[type] || []) fn({button: 0, pointerId: 1, clientX: x, clientY: 50, preventDefault() {}});
for (const fn of elements.wf._l.wheel || []) fn({deltaY: 100, preventDefault() {}});
check("  a drag and the wheel over the plot leave the camera as it was, the gimbal pressed or not (1 = yes)",
      yes(JSON.stringify(run("wfView.camera")) === cam0), 1, 0);
elements["wf-gimbal"].click();
setSel("wf-view", "oblique");
check("Oblique again: the line under Clear says nothing of the view (1 = yes)",
      yes(!elements["wf-message"].textContent.includes("Perspective")), 1, 0);
check(`the camera starts 30° to the left, 25° up, at zoom 1 (${cam0}; 1 = yes)`,
      yes(cam0 === JSON.stringify({az: 30, el: 25, zoom: 1})), 1, 0);
const clamped = run("[Wf3dView.clampCamera({az: 400, el: 99, zoom: 10}), Wf3dView.clampCamera({az: -190, el: -5, zoom: 0})]");
check(`  turns wrap to -180..180, elevations held to 5..85, zoom to 0.35..3 (${JSON.stringify(clamped)}; 1 = yes)`,
      yes(JSON.stringify(clamped) === JSON.stringify([{az: 40, el: 85, zoom: 3}, {az: 170, el: 5, zoom: 0.35}])), 1, 0);
// the column levels the WebGL drawing uploads, through the scale as its shader applies it, give the heights of the 2D
// drawing (Wf3d.heights), for the dB rule and the linear one
const levelRule = lin => run(`(() => {
    $("wf-laxis").value = "${lin ? "lin" : "db"}";
    const g = geometry(plot), C = columns(g), sc = scale(), s = slices[0];
    const lv = Wf3d.levels(s, C, new Float32Array(g.Mw)), h = Wf3d.heights(s, C, sc, new Float32Array(g.Mw));
    let worst = 0;
    for (let c = 0; c < g.Mw; c++) {
        if (lv[c] < -1e29) { worst = Math.max(worst, Math.abs(h[c])); continue; }
        const v = lv[c] + sc.off;
        const e = sc.floor !== null && v < sc.floor ? 0 : Math.min(1, Math.max(0, sc.lin ?
            (Math.pow(10, (v - sc.top) / 20) - sc.rel) / (1 - sc.rel) : (v - sc.bottom) / (sc.top - sc.bottom)));
        worst = Math.max(worst, Math.abs(e - h[c]));
    }
    $("wf-laxis").value = "db";
    return worst;
})()`);
check("Wf3d.levels through the shader's dB rule gives Wf3d.heights (largest difference)", levelRule(false), 0, 1e-6);
check("  and through the linear rule of Eq. (301) (largest difference)", levelRule(true), 0, 1e-6);
// the camera: the box's centre at the plot area's centre, and at zoom 1 every corner of the box inside the plot area,
// for a wide plot area and a tall one, from the front and from behind
const corners = run(`(() => {
    const out = [];
    for (const [az, el, aspect] of [[30, 25, 2.2], [0, 5, 2.2], [180, 85, 0.6], [-120, 40, 1]]) {
        const cam = Wf3dGl.camera({az, el, zoom: 1}, 0.55, aspect), c = cam.project([0, 0.275, 0]);
        let inside = true;
        for (const x of [-0.5, 0.5]) for (const y of [0, 0.55]) for (const z of [-0.5, 0.5]) {
            const q = cam.project([x, y, z]);
            inside = inside && !!q && q[0] >= 0 && q[0] <= 1 && q[1] >= 0 && q[1] <= 1;
        }
        out.push([Math.abs(c[0] - 0.5) + Math.abs(c[1] - 0.5), inside]);
    }
    return out;
})()`);
check("the camera: the box's centre at the plot area's centre, from four places (largest distance, fraction)",
      Math.max(...corners.map(c => c[0])), 0, 1e-9);
check("  every corner of the box inside the plot area at zoom 1, wide and tall plot areas (1 = yes)",
      yes(corners.every(c => c[1])), 1, 0);
check("  the camera behind it sees the newest slice nearest: from 180° the back edge projects lower than the front " +
      "edge (1 = yes)", yes(run(`(() => { const cam = Wf3dGl.camera({az: 180, el: 25, zoom: 1}, 0.55, 2);
          return cam.project([0, 0, -0.5])[1] > cam.project([0, 0, 0.5])[1]; })()`)), 1, 0);
const ticks = run("(() => { const g = geometry(plot); return wfView.perspectiveTicks(columns(g).ax, scale(), {boxH: 0.55, levelUnit: 'dBFS', depth: depthTicks}); })()");
check(`the perspective view's level ticks as drawLabels gives them: ${ticks.level.map(o => o.text).join(", ")} ` +
      "(1 = every 40 dB from -120 to 0, at their heights in the box)",
      yes(ticks.level.map(o => o.text).join() === "-120,-80,-40,0" &&
          Math.abs(ticks.level[0].y - 0.55 * 20 / 140) < 1e-12 && Math.abs(ticks.level[3].y - 0.55) < 1e-12), 1, 0);
check("  its frequency ticks across the floor, from -0.5 to 0.5 (1 = yes)",
      yes(ticks.freq.length > 2 && ticks.freq.every(o => o.x >= -0.5 - 1e-9 && o.x <= 0.5 + 1e-9)), 1, 0);
check("  the segments for the renderer: six vertices of 12 floats each (vertices)",
      run("Wf3dGl.segments([[[0, 0, 0], [1, 0, 0], [0, 0, 0, 1]], [[0, 1, 0], [1, 1, 0], [0, 0, 0, 1]]]).count"), 12, 0);
// the scales on the edges nearer the camera (framework_plan.md, Section 156.14): the frequencies on the floor's front
// edge (z 0.5) with the camera in front, the times on its left edge (x -0.5) with the camera on the left, the level
// scale at the corner where the two meet, its ticks along x or along z, whichever is the longer on the screen
const edges = run(`(() => {
    const A = {l: 0, t: 0, w: 800, h: 400}, out = {};
    for (const az of [30, -30, 150, -160, 90]) {
        const E = wfView.perspectiveEdges(Wf3dGl.camera({az, el: 25, zoom: 1}, 0.55, 2), A);
        out[az] = [E.fz, E.tx, E.levelOut.join(), E.lz];
    }
    return out;
})()`);
const nearer = {30: [0.5, -0.5], [-30]: [0.5, 0.5], 150: [-0.5, -0.5], [-160]: [-0.5, 0.5], 90: [0.5, -0.5]};
check("the scales on the edges nearer the camera: from 30°, -30°, 150°, -160° and 90° the frequencies on the front " +
      "or back edge and the times on the left or right edge as the camera stands (1 = yes)",
      yes(Object.keys(nearer).every(az => edges[az][0] === nearer[az][0] && edges[az][1] === nearer[az][1])), 1, 0);
check("  the level scale at the back end of the times' edge from every place (z -0.5, Section 156.15) (1 = yes)",
      yes(Object.keys(nearer).every(az => edges[az][3] === -0.5)), 1, 0);
check("  the level scale at the back end of the times' edge (Section 156.15), its ticks along x from 30°, out of the " +
      "back along z from the side at 90°, where x points at the camera (1 = yes)",
      yes(edges[30][2] === "-1,0,0" && edges[90][2] === "0,0,-1"), 1, 0);
const behind = run(`(() => {
    const g = geometry(plot), ax = columns(g).ax, sc = scale(), A = {l: 0, t: 0, w: 800, h: 400};
    const E = wfView.perspectiveEdges(Wf3dGl.camera({az: -160, el: 25, zoom: 1}, 0.55, 2), A);
    const f = {boxH: 0.55, levelUnit: 'dBFS', depth: depthTicks};
    const s = wfView.perspectiveSegments(ax, sc, f, E), T = wfView.perspectiveTicks(ax, sc, f), k = T.freq.length + 4;
    return {count: s.length, want: k + 1 + T.level.length + T.time.length, vertical: s[k].slice(0, 2),
            level: s.slice(k + 1, k + 1 + T.level.length).map(x => [x[0][0], x[0][2], x[1][0], x[1][2]]),
            time: s.slice(k + 1 + T.level.length).map(x => [x[0][0], x[1][0]])};
})()`);
const close = (a, b) => a.length === b.length && a.every((v, i) => Math.abs(v - b[i]) < 1e-12);
check("  from behind on the right (-160°): the level scale's vertical at the back right corner, its ticks pointing " +
      "out along x, the times' ticks on the right edge pointing out (1 = yes)",
      yes(behind.count === behind.want && close(behind.vertical.flat(), [0.5, 0, -0.5, 0.5, 0.55, -0.5]) &&
          behind.level.every(v => close(v, [0.5, -0.5, 0.52, -0.5])) &&
          behind.time.length > 0 && behind.time.every(v => close(v, [0.5, 0.52]))), 1, 0);

// ---- hidden (framework_plan.md, Section 156.18) ---------------------------------------------------------------------------
// While the window is hidden its hellos say so, one going at once when it hides and when it shows again; the slices that
// come are kept alone, nothing drawn behind the picture, which is drawn again whole at the first draw after it shows.
console.log("hidden");
{
    const visibility = hidden => {
        sandbox.document.hidden = hidden;
        (docListeners.visibilitychange || []).forEach(fn => fn({type: "visibilitychange"}));
    };
    // rows at one level, as many as make one slice (One slice every), handed over without running the frames
    const rowsHidden = level => {
        const k = run("every()");
        (listeners.message || []).forEach(fn => fn({origin: ORIGIN, data: rowsMsg(Array(k).fill(level)), source: opener}));
    };
    run("wfView.repaint(); requestDraw.now('wf')");
    flush();
    let behind = 0;
    // the 2D picture's add (wf3d.js, Wf3d.stack, in the window's view), which draws the slices behind the picture
    const S = run("wfView.pic"), add0 = S.add;
    S.add = function (...a) { const ok = add0.apply(this, a); if (ok) behind++; return ok; };
    const nHello = hellos().length;
    visibility(true);
    check("hiding: a hello at once, saying hidden (1 = yes)",
          yes(hellos().length - nHello === 1 && hellos().at(-1).m.hidden === true), 1, 0);
    rowsHidden(-33.25);
    check("  rows that come while hidden: their slice kept, the newest at -33.25 dB (dB)", run("slices[0].data[0]"),
          -33.25, 0);
    check("  nothing drawn behind the picture, which is to be drawn again whole (1 = yes)",
          yes(behind === 0 && run("wfView.due") === true), 1, 0);
    visibility(false);
    check("shown again: a hello at once, saying shown (1 = yes)",
          yes(hellos().length - nHello === 2 && hellos().at(-1).m.hidden === false), 1, 0);
    flush();
    check("  the first draw draws the picture again whole (1 = repainted)", yes(run("wfView.due") === false), 1, 0);
    rowsHidden(-34.25);
    check("  and shown, the next slice is drawn behind the picture as before (calls)", behind, 1, 0);
    S.add = add0;
    flush();
}

// ---- the background subtracted on the main page (framework_plan.md, Section 172.7) ----------------------------------------
// Rows that come with the context's bg (the background subtracted) and bgBottom (the main page's Bottom entry): each
// slice keeps whether it came so (the user's R2), the mark, the line under Clear and a picture's Shown line say in how
// many of the slices held, and Bottom takes an entry of its own while it lasts (WB2).
console.log("the background subtracted on the main page");
{
    if (run("every()") !== 1) setSel("wf-every", 1);
    const BG = "background subtracted (mean of 1 s, measured at 01:02:03)";
    const sel = elements["wf-bottom"], bottomBefore = sel.value;
    const expect = () => {
        const held = run("Math.min(slices.length, N())"), k = run(`slices.slice(0, ${held}).filter(s => s.sub).length`);
        return k === 0 ? "" : k === held ? BG : `${BG}, in ${k} of ${held} slices`;
    };
    deliver(rowsMsg([-50, -49], null, {bg: BG, bgBottom: -127}));
    const held = run("Math.min(slices.length, N())");
    check("two rows that came subtracted: the two newest slices marked (count)",
          run("slices.slice(0, 2).filter(s => s.sub === true).length"), 2, 0);
    check("  the slices held before them not (count)", run(`slices.slice(2, ${held}).filter(s => s.sub).length`), 0, 0);
    const mixed = `${BG}, in 2 of ${held} slices`;
    check(`  the text: "${mixed}" (1 = yes)`, yes(held > 2 && run("bgText()") === mixed && expect() === mixed), 1, 0);
    check("  the heading's mark shown, its title the text (1 = yes)",
          yes(run("bgMarkShown") === true && elements["wf-bg-mark"].title === mixed), 1, 0);
    check("  the line under Clear ends with it (1 = yes)", yes(elements["wf-source"].textContent.endsWith(`; ${mixed}`)),
          1, 0);
    // the line gives the ranges drawn first since Section 170.13, the background after them, or alone before a frame
    const shownLine = run("plot.captureInfo().shown");
    check("  a picture's Shown line ends with it (plot.captureInfo; 1 = yes)",
          yes(shownLine === mixed || shownLine.endsWith(`; ${mixed}`)), 1, 0);
    check("  Bottom takes an entry of its own at the main page's -127, transient (1 = yes)",
          yes(sel.value === "-127.0" && sel.options.some(o => o.dataset.bg && o.dataset.transient && o.value === "-127.0")),
          1, 0);
    const n = run("N()");  // the slices the stack holds once full
    deliver(rowsMsg(Array.from({length: n}, (_, k) => -60 + k / 10), null, {bg: BG, bgBottom: -127}));
    check(`the stack filled with ${n} subtracted slices: the text alone (1 = yes)`,
          yes(run("Math.min(slices.length, N())") === n && run("bgText()") === BG), 1, 0);
    deliver(rowsMsg([-45], null, {bg: "", bgBottom: null}));
    check("the subtraction stopped: the new slice raw, the one before still subtracted (1 = yes)",
          yes(run("slices[0].sub") === false && run("slices[1].sub") === true), 1, 0);
    check("  the text says in how many slices, the last background's text kept (1 = yes)",
          yes(run("bgText()") === `${BG}, in ${n - 1} of ${n} slices`), 1, 0);
    check("  Bottom's entry gone and the one chosen before chosen again (1 = yes)",
          yes(sel.value === bottomBefore && !sel.options.some(o => o.dataset.bg)), 1, 0);
    deliver(rowsMsg(Array.from({length: n}, () => -70), null, {bg: "", bgBottom: null}));
    check("  once every subtracted slice has left: no text, the mark hidden (1 = yes)",
          yes(run("bgText()") === "" && run("bgMarkShown") === false && elements["wf-bg-mark"].title === ""), 1, 0);
}

// ---- Clear, other origins, the opener -------------------------------------------------------------------------------------
console.log("Clear and the opener");
elements["wf-clear"].click();
flush();
check("Clear empties the stack (slices)", run("slices.length"), 0, 0);
check("  and the message line, the report of the last drop with it (1 = yes)", yes(elements["wf-message"].textContent === ""),
      1, 0);
sandbox.console = console;
run("requestDraw.now('wf')");
check("  and the plot waits for rows (1 = yes)",
      yes(texts().some(t => t.startsWith("Waiting for the spectrogram's rows"))), 1, 0);
deliver(rowsMsg([-40]), "http://elsewhere.example");
check("rows from another origin are ignored (slices)", run("slices.length"), 0, 0);
deliver(rowsMsg([-40]));
check("rows from the main page's origin start it again (slices)", run("slices.length"), 1, 0);
(listeners.pagehide || []).forEach(fn => fn({}));
check("closing: a bye to the main page (1 = yes)", yes(posted.at(-1).m.type === "scm-wf-bye"), 1, 0);
opener.closed = true;
intervals.forEach(fn => fn());
check("the main page closed: the window closes itself (1 = yes)", yes(win.closed === true), 1, 0);
check("  and says so where the browser keeps it open (1 = yes)",
      yes(elements["wf-message"].textContent === "The main page is closed: no new rows come."), 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
