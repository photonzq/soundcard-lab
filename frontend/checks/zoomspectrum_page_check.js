// Runs the zoom spectrum window's script (web/zoomspectrum.js, with display.js, settings.js, plot.js, replies.js,
// units.js, colormaps.js and wf3d.js) in Node against stand-ins for the browser's document, its canvases, the gateway's
// connection and the browser channel the main page's cursor comes on (notes/framework/interfaces.md, Section 40.5),
// and checks: the views it asks for; what Start sends for each centre (the Lock-in page's own messages, then the zoom's
// settings), the default update rate, the band rule's refusal and a PLL that is off; the settings it follows from the
// state; the kind 10 message decoded into the progress bar, the reading and the levels (per line, density, dBc,
// dBc/Hz); the kind 11 rows kept once each, a new start and the history; the 3D view drawn by design B (wf3d.js); the
// panels that fold; the demodulator named in the address. No browser is used; the drawing calls are recorded.
//
//     node frontend/checks/zoomspectrum_page_check.js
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
function checkText(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${JSON.stringify(value)}, reference ${JSON.stringify(reference)}`);
}
const yes = b => (b ? 1 : 0);

// ---- stand-ins ------------------------------------------------------------------------------------------------------
const RGB = {"--plot": [255, 255, 255], "--ch1": [0, 120, 212], "--ch2": [196, 43, 28], "--marker": [202, 80, 16]};
function mockContext(canvas) {
    const ops = [];
    const t = {globalCompositeOperation: "source-over", fillStyle: "", strokeStyle: "", lineWidth: 1,
               imageSmoothingEnabled: true, font: "", textAlign: "", textBaseline: "", lineJoin: ""};
    return new Proxy(t, {
        get(target, k) {
            if (k === "ops") return ops;
            if (k === "canvas") return canvas;
            if (k in target) return target[k];
            if (k === "measureText") return text => ({width: 7 * String(text).length});
            if (k === "getImageData") return () => ({data: Uint8ClampedArray.from([...(RGB[target.fillStyle] || [0, 0, 0]), 255])});
            if (k === "createImageData") return (w, h) => ({width: w, height: h, data: new Uint8ClampedArray(4 * w * h)});
            if (k === "createLinearGradient") return (...args) => ({args, addColorStop() {}});
            return (...args) => {
                ops.push({name: k, args, op: target.globalCompositeOperation, fill: target.fillStyle,
                          stroke: target.strokeStyle});
            };
        },
        set(target, k, v) { target[k] = v; return true; },
    });
}
function mockCanvas(w, h) {
    const c = {width: 0, height: 0, offsetParent: {}, style: {},
               getBoundingClientRect: () => ({left: 0, top: 0, width: w, height: h}), _l: {},
               addEventListener(type, fn) { (this._l[type] = this._l[type] || []).push(fn); }};
    c.getContext = () => (c.ctx = c.ctx || mockContext(c));
    return c;
}

const html = fs.readFileSync(path.join(WEB, "zoomspectrum.html"), "utf8");
const elements = {};
function element(id, init) {
    const classes = new Set();
    const el = Object.assign({id, value: "", hidden: false, disabled: false, textContent: "", className: "", title: "",
                              placeholder: "", dataset: {}, style: {}, _l: {}, attrs: {},
                              classList: {toggle(cls, on) { if (on) classes.add(cls); else classes.delete(cls); },
                                          contains: cls => classes.has(cls), add(cls) { classes.add(cls); },
                                          remove(cls) { classes.delete(cls); }},
                              setAttribute(k, v) { this.attrs[k] = v; }, after() {},
                              addEventListener(type, fn) { (this._l[type] = this._l[type] || []).push(fn); },
                              dispatchEvent(ev) { for (const fn of this._l[ev.type] || []) fn(ev); return true; },
                              click() { this.dispatchEvent({type: "click"}); }}, init || {});
    return el;
}
for (const m of html.matchAll(/<(\w+)\b[^>]*\bid="([\w-]+)"[^>]*>/g)) {
    const [whole, tag, id] = m;
    if (tag === "canvas") { elements[id] = mockCanvas(900, 320); continue; }
    const el = element(id, {hidden: /\bhidden\b/.test(whole), tag});
    const val = /\bvalue="([^"]*)"/.exec(whole);
    if (tag === "input" && val) el.value = val[1];
    if (tag === "input" && /\bchecked\b/.test(whole)) el.checked = true;  // a box ticked at first
    if (tag === "select") {
        const body = html.slice(m.index, html.indexOf("</select>", m.index));
        el.options = [...body.matchAll(/<option value="([^"]*)"( selected)?>([^<]*)<\/option>/g)]
            .map(o => ({value: o[1], text: o[3], selected: !!o[2], defaultSelected: !!o[2], dataset: {}}));
        el.add = opt => el.options.push(opt);
        el.replaceChildren = (...opts) => { el.options.length = 0; opts.forEach(o => el.options.push(o)); };
        Object.defineProperty(el, "innerHTML", {set() { el.options.length = 0; }, get: () => ""});
        el.value = el.options.length ? (el.options.find(o => o.selected) || el.options[0]).value : "";
        // a list's value is one of its options, as the browser's
        let v = el.value;
        Object.defineProperty(el, "value", {get: () => v, set(x) { v = el.options.some(o => o.value === String(x)) ? String(x) : (el.options[0] ? el.options[0].value : ""); }});
    }
    elements[id] = el;
}

const sockets = [], channels = [], rafs = [], timeouts = [], listeners = {}, docListeners = {}, clock = {t: 50000};
const storage = new Map();
// values kept under the window's old address (plan Section 99.17): copied to /zoom where it has none
storage.set("scm-ui:/static/zoomspectrum.html:zs-cmap", "magma");
storage.set("scm-ui:/static/zoomspectrum.html:zs-angle", "60");
storage.set("scm-ui:/zoom:zs-angle", "30");
class FakeSocket {
    constructor(url) { this.url = url; this.sent = []; this.readyState = 1; sockets.push(this); }
    send(text) { this.sent.push(JSON.parse(text)); }
}
class FakeChannel {
    constructor(name) { this.name = name; channels.push(this); }
    postMessage() {}
}
const win = {devicePixelRatio: 1, addEventListener: (type, fn) => { (listeners[type] = listeners[type] || []).push(fn); }};
const sandbox = {
    console, Math, JSON, Object, Array, Map, Set, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array,
    Uint32Array, DataView, ArrayBuffer, Number, String, Proxy, Infinity, NaN, parseFloat, parseInt, isFinite, Error,
    Symbol, Promise, URLSearchParams, Date,
    window: win, devicePixelRatio: 1, globalThis: null,
    document: {getElementById: id => elements[id] || null,
               createElement: tag => (tag === "canvas" ? mockCanvas(0, 0) : element("created")),
               documentElement: {}, querySelector: () => null, querySelectorAll: () => [], body: {classList: {add() {}, remove() {}}},
               addEventListener: (type, fn) => { (docListeners[type] = docListeners[type] || []).push(fn); },
               hidden: false, activeElement: null},
    getComputedStyle: () => ({getPropertyValue: name => name, backgroundColor: "rgb(255, 255, 255)"}),
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => { rafs.push(cb); return rafs.length; },
    setTimeout: fn => { timeouts.push(fn); return timeouts.length; }, clearTimeout: () => {},
    setInterval: () => 0,
    performance: {now: () => clock.t},
    location: {origin: "http://127.0.0.1:8765", pathname: "/zoom", search: "?demod=3", host: "127.0.0.1:8765"},
    localStorage: {getItem: k => (storage.has(k) ? storage.get(k) : null), setItem: (k, v) => storage.set(k, String(v)),
                   get length() { return storage.size; }, key: i => [...storage.keys()][i] ?? null},
    WebSocket: FakeSocket, BroadcastChannel: FakeChannel,
    Event: function (type) { this.type = type; },
    Option: function (text, value) { this.text = text; this.value = value; this.dataset = {}; },
    matchMedia: () => ({addEventListener() {}, matches: false}),
    // the header's status line (header.js), as the window writes it: every call kept
    ScmHeader: {calls: [], connection(socket, m, pageState) { this.calls.push({socket, m, pageState}); }, retrying() {}},
};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "replies.js", "units.js", "colormaps.js", "wf3d.js", "zoomspectrum.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
function flush() {
    for (let i = 0; i < 100 && (rafs.length || timeouts.length); i++) {
        for (const fn of timeouts.splice(0)) fn();
        for (const fn of rafs.splice(0)) fn(clock.t);
    }
}
const ws = sockets[0];
const deliverText = m => { ws.onmessage({data: JSON.stringify(m)}); flush(); };
const deliverBin = buf => { ws.onmessage({data: buf}); flush(); };
const setSel = (id, v) => { elements[id].value = String(v); elements[id].dispatchEvent({type: "change"}); flush(); };
const sentSince = n => ws.sent.slice(n);

// ---- the connection and the address ----------------------------------------------------------------------------------
console.log("the connection, the views and the demodulator in the address");
check("one connection to /ws (1 = yes)", yes(sockets.length === 1 && /\/ws$/.test(ws.url)), 1, 0);
ws.onopen();
const views = ws.sent.find(m => m.type === "views");
check("views: zoom, and no scope, spectrum, spectrogram or readout (1 = yes)",
      yes(views && views.zoom === true && views.scope === false && views.spectrum === false && views.spectrogram === false &&
          views.readout === false), 1, 0);
(docListeners.DOMContentLoaded || []).forEach(fn => fn());
flush();
checkText("?demod=3 chooses demodulator 4 (value 3)", elements["zs-demod"].value, "3");
setSel("zs-demod", 0);

// ---- the state ----------------------------------------------------------------------------------------------------------
function demods() {
    return Array.from({length: 8}, (_, j) => ({on: j === 0, input: "single", a: j === 2 ? 1 : 0, b: 1, ref: "oscillator",
                                               ref_index: 0, freq_hz: 1000, harmonic: j === 1 ? 2 : 1}));
}
const baseState = (zoom) => ({type: "state", input: {rate: 48000}, tone: {on: true, freq_hz: 1500},
    tones: [{on: false, freq_hz: 2000}, {on: false, freq_hz: 3000}, {on: false, freq_hz: 4000}],
    lockin: {demods: demods(), plls: [{on: false}, {on: true}]},
    zoom: Object.assign({on: false, demod: 0, stages: 10, points: 2048, window: "hft144d", count: 0, rate: 10, message: "",
                         level: "ok"}, zoom || {})});
elements["zs-centre"].value = "4321";  // a centre the window kept from before
deliverText(baseState());
checkText("the first state: demodulator 1 is on at 1000 Hz, so the box takes its centre (plan 99.20)",
          elements["zs-centre"].value, "1000");
console.log("the header's status line");
const hdr = sandbox.ScmHeader.calls.at(-1);
check("a state message reaches the header's status line with the window's connection (1 = yes), so that " +
      "\"connecting to the gateway\" gives way", yes(!!hdr && hdr.socket === ws && hdr.m?.type === "state"), 1, 0);
console.log("the Span list and the default update rate");
check("Span: twenty spans, m = 1 to 20", elements["zs-span"].options.length, 20, 0);
checkText("Span m = 10 at 48 kHz reads 36.62 Hz", elements["zs-span"].options[9].text, "36.62 Hz (m = 10)");
checkText("Span m = 20 at 48 kHz reads 35.76 mHz", elements["zs-span"].options[19].text, "35.76 mHz (m = 20)");
check("Auto rate at m = 10, N = 2048 (lines 22.9 mHz apart): 3 a second", run("autoRate()"), 3, 0);
check("Auto rate at m = 4, N = 128 (lines 23.4 Hz apart): 10 a second", run("autoRate(48000, 4, 128)"), 10, 0);
check("Auto rate at a spacing of exactly 1 Hz (m = 1, N = 24000 would be 1 Hz): 3", run("autoRate(48000, 1, 24000)"), 3, 0);
checkText("the rate field shows the Auto rate greyed", elements["zs-rate"].placeholder, "3");

console.log("Start, for each centre");
let n0 = ws.sent.length;
elements["zs-centre"].value = "1000";
elements["zs-on"].click(); flush();
let s = sentSince(n0);
checkText("typed, demodulator 1 on an oscillator: a live retune first", s[0] && s[0].type + "/" + s[0].action, "lockin/retune");
check("  retune to the centre over the harmonic (Hz)", s[0] ? s[0].freq_hz : NaN, 1000, 0);
checkText("  then the zoom's settings", s[1] && s[1].type + "/" + s[1].action, "zoom/set");
check("  demodulator", s[1] ? s[1].demod : NaN, 0, 0);
check("  stages m (the default 10)", s[1] ? s[1].stages : NaN, 10, 0);
check("  points N (1600 lines)", s[1] ? s[1].points : NaN, 2048, 0);
checkText("  window", s[1] ? s[1].window : "", "hft144d");
check("  count 0 (until Clear)", s[1] ? s[1].count : NaN, 0, 0);
check("  update rate, Auto at 22.9 mHz: 3", s[1] ? s[1].rate : NaN, 3, 0);
setSel("zs-demod", 1);  // off? no: demodulator 2 is off, harmonic 2
n0 = ws.sent.length;
elements["zs-on"].click(); flush();
s = sentSince(n0);
checkText("typed, demodulator 2 off: set on with an oscillator", s[0] && s[0].type + "/" + s[0].action, "lockin/set");
checkText("  its reference an oscillator", s[0] && s[0].settings ? s[0].settings.ref : "", "oscillator");
check("  at the centre over its harmonic 2 (Hz)", s[0] && s[0].settings ? s[0].settings.freq_hz : NaN, 500, 0);
setSel("zs-demod", 0);
elements["zs-centre"].value = "10";
n0 = ws.sent.length;
elements["zs-on"].click(); flush();
check("a centre of 10 Hz at m = 10 (half the span 18.3 Hz): nothing sent", ws.sent.length - n0, 0, 0);
check("  and the line says why (Eq. 376)", yes(/must lie above 0 Hz and below 22\.56 kHz/.test(elements["zs-msg"].textContent)), 1, 0);
check("  in the error colour (1 = yes)", yes(/status-error/.test(elements["zs-msg"].className)), 1, 0);
deliverText(baseState());
check("  the next state leaves this window's own words for 5 s (1 = yes)", yes(/must lie/.test(elements["zs-msg"].textContent)), 1, 0);
clock.t += 6000;
deliverText(baseState());
checkText("  and then takes the gateway's (empty) reply", elements["zs-msg"].textContent, "");
setSel("zs-from", "tone");
setSel("zs-tone", 0);
n0 = ws.sent.length;
elements["zs-on"].click(); flush();
s = sentSince(n0);
checkText("generator tone 1: set with the generator reference", s[0] && s[0].settings ? `${s[0].settings.ref} ${s[0].settings.ref_index}` : "",
          "generator 0");
checkText("  then the zoom", s[1] && s[1].type, "zoom");
setSel("zs-from", "pll");
setSel("zs-pll", 0);
n0 = ws.sent.length;
elements["zs-on"].click(); flush();
check("PLL 1 off: nothing sent", ws.sent.length - n0, 0, 0);
check("  and the line says so", yes(/PLL 1 is off/.test(elements["zs-msg"].textContent)), 1, 0);
setSel("zs-pll", 1);
n0 = ws.sent.length;
elements["zs-on"].click(); flush();
s = sentSince(n0);
checkText("PLL 2 on: set with the PLL reference", s[0] && s[0].settings ? `${s[0].settings.ref} ${s[0].settings.ref_index}` : "",
          "pll 1");
setSel("zs-from", "cursor");
n0 = ws.sent.length;
elements["zs-on"].click(); flush();
check("the spectrum cursor before the main page sent one: nothing sent", ws.sent.length - n0, 0, 0);
const ch = channels.find(c => c.name === "scm-spectrum-cursor");
check("the browser channel scm-spectrum-cursor is heard (1 = yes)", yes(!!ch && typeof ch.onmessage === "function"), 1, 0);
ch.onmessage({data: {type: "cursor", hz: 1234.5}}); flush();
check("  the cursor shown beside the centre (1 = yes)", yes(/1234\.5/.test(elements["zs-cursor-row"].textContent)), 1, 0);
n0 = ws.sent.length;
elements["zs-on"].click(); flush();
s = sentSince(n0);
check("the cursor taken: retuned to 1234.5 Hz", s[0] ? s[0].freq_hz : NaN, 1234.5, 0);
setSel("zs-from", "typed");

console.log("following the gateway while the zoom runs");
clock.t += 4000;  // the window's own settings' echo no longer awaited
deliverText(baseState({on: true, demod: 2, stages: 6, points: 128, window: "hann", count: 5}));
checkText("demodulator followed", elements["zs-demod"].value, "2");
checkText("span followed", elements["zs-span"].value, "6");
checkText("lines followed", elements["zs-lines"].value, "128");
checkText("window followed", elements["zs-window"].value, "hann");
checkText("count followed: Records Count", elements["zs-records"].value, "count");
checkText("  and the count", elements["zs-count"].value, "5");
checkText("Start reads Set while the zoom runs", elements["zs-on"].textContent, "Set");
n0 = ws.sent.length;
setSel("zs-lines", 256);
s = sentSince(n0);
checkText("a new Lines while the zoom runs sends the zoom's settings at once", s[0] && s[0].type + "/" + s[0].action, "zoom/set");
check("  with the new points", s[0] ? s[0].points : NaN, 256, 0);
n0 = ws.sent.length;
elements["zs-clear"].click(); elements["zs-off"].click(); flush();
s = sentSince(n0);
checkText("Clear and Off", s.map(m => m.action).join(","), "clear,off");

// ---- the frames ----------------------------------------------------------------------------------------------------------
console.log("the kind 10 message");
function traces({L = 101, n = 32, N = 128, state = 2, records = 4, count = 0, flags = 0, info = 4, avg, prog,
                 centre = 1000, x0 = -50 * 5.859375, dx = 5.859375, m = 6, enbw = 4.5386048, progEnbw = 40.0} = {}) {
    const buf = new ArrayBuffer(136 + 8 * L), v = new DataView(buf);
    v.setUint32(0, 10, true); v.setUint32(4, 2, true); v.setUint32(8, L, true); v.setUint32(12, flags, true);
    v.setFloat64(16, x0, true); v.setFloat64(24, dx, true); v.setFloat64(32, centre, true); v.setFloat64(40, 48000, true);
    v.setFloat64(48, enbw, true); v.setFloat64(56, progEnbw, true); v.setFloat64(64, 1, true);
    v.setFloat64(72, 0, true); v.setFloat64(80, 0, true);
    v.setUint32(88, records, true); v.setUint32(92, count, true); v.setUint32(96, n, true); v.setUint32(100, N, true);
    v.setUint32(104, state, true); v.setUint32(108, 2, true); v.setUint32(112, m, true); v.setUint32(116, 7, true);
    v.setUint32(120, info, true); v.setUint32(124, 0, true); v.setUint32(128, 1, true); v.setUint32(132, 1, true);
    const a = new Float32Array(buf, 136, L), p = new Float32Array(buf, 136 + 4 * L, L);
    for (let i = 0; i < L; i++) { a[i] = avg ? avg(i) : -100; p[i] = prog ? prog(i) : -110; }
    return buf;
}
deliverBin(traces({avg: i => (i === 50 ? -6 : -100), prog: i => (i === 50 ? -6.5 : -105)}));
check("the progress bar: n / N", elements["zs-progress"].value, 32 / 128, 1e-12);
checkText("  and its text: n of N and their times, in its fixed slot (no-break spaces as padding)",
          elements["zs-progress-text"].textContent,
          "\u00A0\u00A0\u00A032 of \u00A0\u00A0128, \u00A042.7 ms of \u00A0\u00A0171 ms");
check("the reading: the span and the spacing (1 = yes)", yes(/Span 585\.9 Hz, lines 5\.859 Hz apart/.test(elements["zs-r-span"].textContent)), 1, 0);
check("the average's count (1 = yes)", yes(/4 records averaged/.test(elements["zs-avg-info"].textContent)), 1, 0);
checkText("  the Status panel says the same", elements["zs-r-avg"].textContent, elements["zs-avg-info"].textContent);
// the Status panel (plan Section 140, layout A): at the side column's top, the bar and the zoom's lines in it, no
// Reading panel, the plot's heading without the bar
{
    const aside = html.slice(html.indexOf("<aside>"));
    const status = aside.slice(0, aside.indexOf("</div>"));
    check("Status is the side column's first panel, with the bar, its text and the zoom's lines (1 = yes)",
          yes(/^<aside>\s*<div class="panel" id="zs-status-panel">\s*<h2>Status</.test(aside) &&
              ["zs-progress", "zs-progress-text", "zs-r-state", "zs-r-avg", "zs-r-centre", "zs-r-span", "zs-r-res"]
                  .every(id => status.includes(`id="${id}"`))), 1, 0);
    check("  no Reading panel (1 = yes)", yes(!/<h2>Reading</.test(html)), 1, 0);
    const head = html.slice(html.indexOf('id="zs-panel"'), html.indexOf('id="zs-sg-panel"'));
    check("  the plot's heading holds no bar (1 = yes)", yes(!/<progress/.test(head)), 1, 0);
    check("  the readout's six slots in the heading, each class fw (1 = yes)",
          yes(["zs-ro-f", "zs-ro-avg-name", "zs-ro-avg", "zs-ro-unit", "zs-ro-prog-name", "zs-ro-prog"]
              .every(id => new RegExp(`id="${id}" class="fw`).test(head))), 1, 0);
}
// the levels: per line, density, dBc and dBc/Hz of the average's centre line and of a line beside it
const lv = mode => { setSel("zs-level", mode); return run(`(() => { const o = new Float32Array(101); const u = levels(frame.avg, frame.enbwLines * frame.dx, o); return [o[50], o[60], u]; })()`); };
let r = lv("line");
check("per line: the centre line in dBFS", r[0], -6, 1e-6); checkText("  unit", r[2], "dBFS");
r = lv("density");
check("density: less 10 log10(ENBW_Hz), ENBW 4.5386 x 5.859 Hz", r[1], -100 - 10 * Math.log10(4.5386048 * 5.859375), 1e-4);
checkText("  unit", r[2], "dBFS/√Hz");
r = lv("dbc");
check("dBc: the centre line 0", r[0], 0, 1e-9); check("dBc: a line beside it, 94 below", r[1], -94, 1e-6);
r = lv("dbchz");
check("dBc/Hz: the line beside it, less the bandwidth", r[1], -94 - 10 * Math.log10(4.5386048 * 5.859375), 1e-4);
setSel("zs-level", "line");
check("the plot drawn with both traces (strokes after the frame)", yes(elements.zs.ctx.ops.filter(o => o.name === "stroke").length >= 3), 1, 0);
deliverBin(traces({state: 4, records: 0}));
check("no reference: the reading says so (1 = yes)", yes(/has no reference/.test(elements["zs-r-state"].textContent)), 1, 0);
deliverBin(traces({flags: 1 << 6}));
checkText("the average stopped: Stop reads Continue", elements["zs-stop"].textContent, "Continue");
n0 = ws.sent.length;
elements["zs-stop"].click(); flush();
checkText("  and sends continue", ws.sent.slice(n0).map(m => m.action).join(","), "continue");

console.log("the kind 11 rows");
function rowsMsg(qs, {L = 101, history = false, generation = 1, epoch = 1, rpr = 1, level = -90} = {}) {
    const n = qs.length, buf = new ArrayBuffer(96 + 8 * n + 4 * n * L), v = new DataView(buf);
    v.setUint32(0, 11, true); v.setUint32(4, n, true); v.setUint32(8, L, true); v.setUint32(12, history ? 1 << 16 : 0, true);
    v.setFloat64(16, -50 * 5.859375, true); v.setFloat64(24, 5.859375, true); v.setFloat64(32, 1000, true);
    v.setFloat64(40, 48000, true); v.setFloat64(48, 128 * 64 / 48000, true); v.setFloat64(56, 3718, true);
    v.setFloat64(64, 1859, true); v.setUint32(72, rpr, true); v.setUint32(76, 128, true); v.setUint32(80, 6, true);
    v.setUint32(84, generation, true); v.setUint32(88, epoch, true);
    for (let i = 0; i < n; i++) v.setFloat64(96 + 8 * i, qs[i], true);
    const d = new Float32Array(buf, 96 + 8 * n, n * L);
    for (let i = 0; i < n; i++) for (let k = 0; k < L; k++) d[i * L + k] = k === 50 ? -6 : level - qs[i];
    return buf;
}
deliverBin(rowsMsg([0, 1, 2]));
check("three rows kept", run("rows.length"), 3, 0);
check("  newest first", run("rows[0].q"), 2, 0);
check("  a row's end in input indices: first_out + ((q + 1) N - 1) 2^m - tau", run("rows[0].end"), 3718 + (3 * 128 - 1) * 64 - 1859, 0);
deliverBin(rowsMsg([1, 2, 3, 4]));
check("rows sent again are not kept twice (rows 3 and 4 added)", run("rows.length"), 5, 0);
deliverBin(rowsMsg([6]));
check("a gap (record 5 missing) marks the row", yes(run("rows[0].brk")), 1, 0);
deliverBin(rowsMsg([0], {epoch: 2}));
check("a new start (epoch 2): the rows anew", run("rows.length"), 1, 0);
deliverBin(rowsMsg([0, 1, 2, 3], {epoch: 2, history: true}));
check("the history: the rows replaced by those kept", run("rows.length"), 4, 0);
check("the spectrogram's line names the rows (1 = yes)", yes(/4 rows, 0\.171 s each/.test(elements["zs-sg-info"].textContent)), 1, 0);

console.log("the 3D view, drawn as the 3D waterfall draws (wf3d.js, design B)");
run("requestDraw.now('d3')");
const repainted = run("d3.pic") !== null;
check("a picture after the first draw (1 = yes)", yes(repainted), 1, 0);
const before = run("d3.pic.cx.ops.length"), picBefore = run("d3.pic");
deliverBin(rowsMsg([4], {epoch: 2}));
const after = run("d3.pic");
check("a new row: the picture moved one step (the canvases swapped) (1 = yes)", yes(after !== picBefore), 1, 0);
const drawn = after.cx.ops.filter(o => o.op === "destination-over");
check("  the new slice drawn behind what is there, with destination-over (1 = yes)", yes(drawn.length > 0), 1, 0);
const shift = run("d3.pic").cx.ops.find(o => o.name === "drawImage");
const g = run("d3Geometry(d3Plot)");
check("  copied one step toward the front: x by -dx", shift ? shift.args[1] : NaN, -g.dx, 0);
check("  y by +dy", shift ? shift.args[2] : NaN, g.dy, 0);
void before;

console.log("the controls of plan Section 99.15");
// the progress text: 36 characters whatever the values, in the monospace slot the markup gives it
check("the progress text: 36 characters at n = 32 of N = 128", elements["zs-progress-text"].textContent.length, 36, 0);
deliverBin(traces({n: 1000, N: 16384, avg: i => (i === 50 ? -6 : -100), prog: i => (i === 50 ? -6.5 : -105)}));
checkText("  at n = 1000 of N = 16384 (1.33 s of 21.8 s at 750 Sa/s)", elements["zs-progress-text"].textContent,
          "\u00A01000 of 16384, \u00A0\u00A01.33 s of \u00A0\u00A021.8 s");
check("  36 characters", elements["zs-progress-text"].textContent.length, 36, 0);
check("  the slot: class fw (monospace, right-aligned) and 36ch wide (1 = yes)",
      yes(/id="zs-progress-text" class="small value fw"/.test(html) && /#zs-progress-text \{ width: 36ch; \}/.test(html)), 1, 0);
// the resolution readout: the two resolutions in slots of their own
deliverBin(traces({avg: i => (i === 50 ? -6 : -100), prog: i => (i === 50 ? -6.5 : -105)}));
checkText("the resolution now, in its slot", elements["zs-r-res-now"].textContent, "40 Hz");
checkText("  a whole record's, in its slot", elements["zs-r-res-whole"].textContent, "26.59 Hz");
checkText("  the line whole in its title", elements["zs-r-res"].title, "Resolution 40 Hz now, 26.59 Hz whole; record 0.171 s");
check("  both slots class fw, 9ch wide (1 = yes)", yes(/id="zs-r-res-now" class="fw"/.test(html) &&
      /id="zs-r-res-whole" class="fw"/.test(html) && /#zs-r-res \.fw \{ width: 9ch; \}/.test(html)), 1, 0);
// the average Off, first in the list and chosen at first
check("Records: Off first and chosen in the markup (1 = yes)",
      yes(/<option value="off" selected>Off<\/option>\s*<option value="clear">Until Clear<\/option>/.test(html)), 1, 0);
deliverText(baseState({on: true, demod: 2, stages: 6, points: 128, window: "hann", count: 0}));
setSel("zs-records", "off");
check("Off: Clear and Stop have nothing to act on (1 = both disabled)",
      yes(elements["zs-clear"].disabled && elements["zs-stop"].disabled), 1, 0);
checkText("  the state's count of 0 leaves Off as it is", (deliverText(baseState({on: true, demod: 2, stages: 6, points: 128,
          window: "hann", count: 0})), elements["zs-records"].value), "off");
deliverBin(rowsMsg([0], {epoch: 9}));  // rows of another start than the frame's: no last record yet
deliverBin(traces({avg: i => (i === 50 ? -6 : -100), prog: i => (i === 50 ? -6.5 : -105)}));
checkText("  before the first record: the Average panel says so", elements["zs-avg-info"].textContent,
          "Off: no record completed yet.");
// the readout's slots (plan Section 140.2), joined with a space as its title joins them
const RO_SLOTS = ["zs-ro-f", "zs-ro-avg-name", "zs-ro-avg", "zs-ro-unit", "zs-ro-prog-name", "zs-ro-prog"];
const hoverAt = x => {
    run(`hoverX = ${x}`); run("requestDraw.now('zs')");
    return RO_SLOTS.map(id => elements[id].textContent).filter(Boolean).join(" ");
};
elements["zs-live"].checked = false;
elements["zs-live"].dispatchEvent({type: "change"}); flush();
run("requestDraw.now('zs')");
const said = elements["zs"].ctx.ops.some(o => o.name === "fillText" && o.args[0] === "The first record is still filling");
check("  without the record in progress and before the first record: the plot says it is filling (1 = yes)", yes(said), 1, 0);
deliverBin(rowsMsg([0, 1, 2], {epoch: 1, level: -90}));  // three completed records of the frame's start
checkText("  with rows: the last record drawn, says the Average panel", elements["zs-avg-info"].textContent,
          "Off: the last completed record is drawn.");
let ro = hoverAt(64 + 0.6 * run("plot.pw"));
check(`  the readout names the last record and no record in progress ("${ro}") (1 = yes)`,
      yes(/last record -?\d/.test(ro) && !/in progress/.test(ro)), 1, 0);
check("  the solid trace is the newest row (record 2: -92 dBFS beside the centre line)",
      run("(() => { const o = new Float32Array(101); levels(lastRow().data, 1, o); return o[60]; })()"), -92, 1e-6);
elements["zs-live"].checked = true;
elements["zs-live"].dispatchEvent({type: "change"}); flush();
ro = hoverAt(64 + 0.6 * run("plot.pw"));
check(`  Record in progress ticked: the readout has it too ("${ro}") (1 = yes)`, yes(/in progress -?\d/.test(ro)), 1, 0);
run("hoverX = null");
// Single: the reference as Start sends it, then the zoom's single with the window's settings
let n5 = ws.sent.length;
setSel("zs-from", "typed");
elements["zs-centre"].value = "1000";  // inside the band rule at m = 6
n5 = ws.sent.length;
elements["zs-single"].click(); flush();
const sg1 = sentSince(n5), zm = sg1.find(m => m.type === "zoom");
checkText("Single: the Lock-in's message, then the zoom's single", sg1.map(m => m.type + ":" + m.action).join(","),
          `lockin:${sg1[0].action},zoom:single`);
check("  with the window's settings, no count with Off (1 = yes)",
      yes(zm && zm.demod === 2 && zm.stages === 6 && zm.points === parseInt(elements["zs-lines"].value, 10) &&
          zm.window === elements["zs-window"].value && zm.count === 0), 1, 0);
deliverText(baseState({on: true, demod: 2, stages: 6, points: 128, window: "hann", count: 0, single: true}));
check("  disabled while the gateway acquires (1 = yes)", yes(elements["zs-single"].disabled), 1, 0);
deliverText(baseState({on: false, demod: 2, stages: 6, points: 128, window: "hann", count: 0, single: false}));
check("  enabled again once it ended (1 = yes)", yes(!elements["zs-single"].disabled), 1, 0);
// Clear on each view: its own rows from its mark on, and the gateway's kept rows dropped
deliverBin(rowsMsg([0, 1, 2, 3], {epoch: 1}));
n5 = ws.sent.length;
elements["zs-sg-clear"].click(); flush();
checkText("Clear on the spectrogram sends clear_rows", sentSince(n5).map(m => m.action).join(","), "clear_rows");
check("  the spectrogram empty (1 = \"0 rows\")", yes(/^0 rows/.test(elements["zs-sg-info"].textContent)), 1, 0);
checkText("  the 3D view keeps its slices", elements["zs-3d-info"].textContent, "4 of 40 slices");
deliverBin(rowsMsg([4, 5], {epoch: 1}));
check("  new rows come to it (1 = \"2 rows\")", yes(/^2 rows/.test(elements["zs-sg-info"].textContent)), 1, 0);
checkText("  and to the 3D view", elements["zs-3d-info"].textContent, "6 of 40 slices");
elements["zs-3d-clear"].click(); flush();
checkText("Clear on the 3D view: its slices gone", elements["zs-3d-info"].textContent, "0 of 40 slices");
check("  the spectrogram keeps its rows (1 = \"2 rows\")", yes(/^2 rows/.test(elements["zs-sg-info"].textContent)), 1, 0);
check("  the last record stays drawn (record 5)", run("lastRow().q"), 5, 0);
deliverBin(rowsMsg([0], {epoch: 3}));
check("a new start after a Clear: its rows drawn in both views (1 = yes)",
      yes(/^1 row/.test(elements["zs-sg-info"].textContent) && elements["zs-3d-info"].textContent === "1 of 40 slices"), 1, 0);

console.log("the window at /zoom (plan Section 99.17)");
checkText("a value kept under the old address, copied to /zoom", storage.get("scm-ui:/zoom:zs-cmap"), "magma");
checkText("  one /zoom already has is left as it is", storage.get("scm-ui:/zoom:zs-angle"), "30");
checkText("  the old address's value stays", storage.get("scm-ui:/static/zoomspectrum.html:zs-cmap"), "magma");

console.log("the panels that fold");
elements["zs-sg-min"].click(); flush();
check("the spectrogram minimized (1 = yes)", yes(elements["zs-sg-panel"].classList.contains("minimized")), 1, 0);
checkText("  kept in the browser, under the window's address /zoom", storage.get("scm-ui:/zoom:minimized-sg"), "1");
checkText("  its button now restores", elements["zs-sg-min"].title, "Restore");
elements["zs-sg-min"].click(); flush();
check("restored (1 = yes)", yes(!elements["zs-sg-panel"].classList.contains("minimized")), 1, 0);

console.log("the Centre from the chosen demodulator, and Start's mark (plan Section 99.20)");
{
    // demodulator 3 on an oscillator at 1250 Hz, harmonic 2; 4 on PLL 2; 5 on tone 3; 6 off
    const ds = demods();
    Object.assign(ds[2], {on: true, freq_hz: 1250, harmonic: 2});
    Object.assign(ds[3], {on: true, ref: "pll", ref_index: 1});
    Object.assign(ds[4], {on: true, ref: "generator", ref_index: 2});
    const st = zoom => Object.assign(baseState(zoom), {lockin: {demods: ds, plls: [{on: false}, {on: true}]}});
    clock.t += 4000;
    deliverText(st());
    setSel("zs-from", "typed");
    elements["zs-centre"].value = "777";
    setSel("zs-demod", 2);
    checkText("demodulator 3 on an oscillator at 1250 Hz, harmonic 2: the box takes 2500",
              elements["zs-centre"].value, "2500");
    check("  the box free (1 = yes)", yes(!elements["zs-centre"].disabled), 1, 0);
    let n1 = ws.sent.length;
    elements["zs-on"].click(); flush();
    let s1 = sentSince(n1);
    checkText("  Start: the lock-in message marked as the zoom's", s1[0] ? `${s1[0].type} ${s1[0].by}` : "",
              "lockin zoom");
    setSel("zs-demod", 3);
    checkText("demodulator 4 on PLL 2: the box names it", elements["zs-centre"].placeholder, "PLL 2");
    check("  emptied and disabled (1 = yes)", yes(elements["zs-centre"].disabled && elements["zs-centre"].value === ""),
          1, 0);
    n1 = ws.sent.length;
    elements["zs-on"].click(); flush();
    s1 = sentSince(n1);
    checkText("  Start with Typed keeps its PLL, marked as the zoom's",
              s1[0] && s1[0].settings ? `${s1[0].settings.ref} ${s1[0].settings.ref_index} ${s1[0].by}` : "",
              "pll 1 zoom");
    setSel("zs-demod", 4);
    checkText("demodulator 5 on tone 3: the box names it", elements["zs-centre"].placeholder, "Tone 3");
    n1 = ws.sent.length;
    elements["zs-on"].click(); flush();
    s1 = sentSince(n1);
    checkText("  Start with Typed keeps its tone",
              s1[0] && s1[0].settings ? `${s1[0].settings.ref} ${s1[0].settings.ref_index}` : "", "generator 2");
    setSel("zs-demod", 5);
    check("demodulator 6 off: the box free again (1 = yes)",
          yes(!elements["zs-centre"].disabled && elements["zs-centre"].placeholder === ""), 1, 0);
    checkText("  with the value it had before it named a reference", elements["zs-centre"].value, "2500");
    clock.t += 4000;
    elements["zs-centre"].value = "111";
    deliverText(st({on: true, demod: 2}));
    checkText("the zoom's state moves the Demodulator to 3: the box takes its centre", elements["zs-centre"].value,
              "2500");
    elements["zs-centre"].value = "3000";
    deliverText(st({on: true, demod: 2}));
    checkText("  a later state leaves a typed centre as it is", elements["zs-centre"].value, "3000");
}

console.log(failed.length ? `FAILED: ${failed.length} check(s): ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
