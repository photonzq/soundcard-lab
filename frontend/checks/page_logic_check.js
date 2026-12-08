// Runs the page's script (web/colormaps.js and web/app.js) in Node against a stand-in for the browser's document,
// canvas and WebSocket, feeds it the gateway's messages (state, readout, scope, spectrum, spectrogram rows), and checks
// that nothing fails and that the spectrogram paints the colours of its colour map. No browser is used; drawing calls
// are recorded, not rendered.
//
//     node frontend/checks/page_logic_check.js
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

// ---- stand-ins ----------------------------------------------------------------------------------------------------
function mockContext(canvas) {
    const calls = {};
    const ctx = new Proxy({
        canvas,
        createImageData: (w, h) => ({width: w, height: h, data: new Uint8ClampedArray(w * h * 4)}),
        putImageData(img, x, y) {  // keep the painted rows of an offscreen image for inspection
            canvas.pixels = canvas.pixels || {};
            canvas.pixels[y] = Uint8ClampedArray.from(img.data);
        },
    }, {
        get(t, k) {
            if (k in t) return t[k];
            return (...args) => { calls[k] = (calls[k] || 0) + 1; };
        },
        set(t, k, v) {
            if (k === "strokeStyle") (t.strokes = t.strokes || []).push(v);  // which colours drew lines
            t[k] = v;
            return true;
        },
    });
    ctx.calls = calls;
    return ctx;
}

function mockCanvas(w, h) {
    const c = {width: 0, height: 0, offsetParent: {}, getBoundingClientRect: () => ({width: w, height: h})};
    c.getContext = () => (c.ctx = c.ctx || mockContext(c));
    c.addEventListener = () => {};
    c.style = {};
    return c;
}

// Element defaults from index.html: the selected option of every list, the value and state of every input.
const html = fs.readFileSync(path.join(WEB, "index.html"), "utf8");
const elements = {};
const listeners = {};
function element(id, props) {
    const classes = new Set();
    const el = Object.assign({id, value: "", checked: false, textContent: "", innerHTML: "", className: "", style: {},
        options: [], offsetParent: {}, title: "",
        classList: {toggle(c, on) { if (on === undefined ? !classes.has(c) : on) classes.add(c); else classes.delete(c); },
                    contains: c => classes.has(c)},
        setAttribute() {},
        addEventListener(type, fn) { (listeners[id] = listeners[id] || []).push(fn); },
        add(opt) { this.options.push(opt); if (this.options.length === 1) this.value = opt.value; },
        querySelectorAll: () => [], append() {}}, props);
    Object.defineProperty(el, "innerHTML", {
        get() { return this._html || ""; },
        set(v) { this._html = v; if (v === "") this.options = []; },
    });
    elements[id] = el;
    return el;
}
for (const m of html.matchAll(/<select id="([\w-]+)">([\s\S]*?)<\/select>/g)) {
    const opts = [...m[2].matchAll(/<option value="([^"]*)"( selected)?/g)];
    const sel = opts.find(o => o[2]) || opts[0];
    element(m[1], {value: sel ? sel[1] : "", options: opts.map(o => ({value: o[1]}))});
}
for (const m of html.matchAll(/<input id="([\w-]+)"[^>]*?(?:value="([^"]*)")?[^>]*>/g)) element(m[1], {value: m[2] || ""});
for (const m of html.matchAll(/<input type="checkbox" id="([\w-]+)"( checked)?>/g)) element(m[1], {checked: !!m[2]});
for (const m of html.matchAll(/id="([\w-]+)"/g)) if (!elements[m[1]]) element(m[1]);
elements.scope = Object.assign(elements.scope, mockCanvas(800, 300));
elements.spectrum = Object.assign(elements.spectrum, mockCanvas(800, 300));
elements.spectrogram = Object.assign(elements.spectrogram, mockCanvas(800, 300));

const sent = [];
const confirms = [];
const selected = {};  // document.querySelector results, one stand-in per selector
class FakeSocket {
    constructor() { this.readyState = 1; }
    send(m) { sent.push(JSON.parse(m)); }
}
FakeSocket.OPEN = 1;

const sandbox = {
    console, Math, JSON, Object, Array, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array,
    DataView, ArrayBuffer, Infinity, parseFloat, parseInt, String, Number, Proxy,
    window: {devicePixelRatio: 1},
    location: {host: "127.0.0.1:8765"},
    document: {
        getElementById: id => elements[id] || element(id),
        createElement: tag => (tag === "canvas" ? mockCanvas(0, 0) : element("created-" + Math.random(), {})),
        querySelectorAll: () => [],
        querySelector: sel => selected[sel] || (selected[sel] = element("query " + sel)),
        documentElement: {},
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => cb(),
    setTimeout: () => {},
    WebSocket: FakeSocket,
    Option: function (text, value) { this.text = text; this.value = value; },
    confirm: text => { confirms.push(text); return true; },
};
vm.createContext(sandbox);
for (const f of ["colormaps.js", "app.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
const deliver = data => run("ws").onmessage({data});
const fire = id => (listeners[id] || []).forEach(fn => fn());

// ---- messages from the gateway ---------------------------------------------------------------------------------------
console.log("page logic");
const counters = {packets: 10, gap_events: 0, gap_frames: 0, refused_packets: 0, discontinuities: 1, timestamp_errors: 0,
                  silent_packets: 0, repeated_packets: 0, position_corrections: 0, clipped_samples: 0, time_mismatches: 0};
const stream = dir => ({slot: dir === "input" ? 0 : 1, direction: dir, device: "test device", state: "running",
                        share_mode: "shared", wait_mode: "timer", rate: 48000, channels: 2, format: "float32",
                        buffer_frames: 9600, measured_rate_hz: 48000.1, session: 1, counters});
run("ws").onopen();
const state0 = {type: "state", status: "running", level: "ok", running: true, engine: {pid: 1, heartbeat_ms: 100},
    input: stream("input"), output: stream("output"),
    tone: {on: false, freq_hz: 1000, dbfs: -20, channels: 0, applied_dbfs: null, message: ""},
    scope: {span: 0.01, mode: "auto", level: 0, channel: 0, slope: "rising", position: 0.1, holdoff: 0, pixels: 1200,
            run_state: "running"},
    spectrum: {nfft: 8192, window: "flattop", average: "linear", length_by: "unbounded", count: 100, seconds: 1,
               cross: "off", pair: [0, 1], bin_hz: 5.859375, target: 0, hold: false, complete: false},
    spectrogram: {nfft: 2048, window: "hann", overlap: 0.75, channel: 0, bin_hz: 23.4375, bins: 1025,
                  row_interval_s: 512 / 48000, rows_averaged: 1},
    events: [{number: 0, code: 9, name: "stream open", stream: 0, index: 0, session: 0, arg0: 0, arg1: 0}],
    accent_source: "UISettings"};
deliver(JSON.stringify(state0));
check("after the first state: a scope message and a views message were sent (count)",
      sent.filter(m => m.type === "scope" || m.type === "views").length >= 2 ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "readout", peaks: [{channel: 0, freq_hz: 1000.01, level_dbfs: -20.0}], triggered: true,
                        missed_frames: 0, segments: 4, run_state: "running"}));

function frame(kind, channels, points, flags, x0, dx, values) {
    const buf = new ArrayBuffer(32 + 4 * channels * points), dv = new DataView(buf);
    dv.setUint32(0, kind, true); dv.setUint32(4, channels, true); dv.setUint32(8, points, true);
    dv.setUint32(12, flags, true); dv.setFloat64(16, x0, true); dv.setFloat64(24, dx, true);
    new Float32Array(buf, 32).set(values);
    return buf;
}
const scopeVals = new Float32Array(2 * 480).map((_, i) => Math.sin(i / 10));
deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));
deliver(frame(2, 3, 4097, 2, 0, 48000 / 8192, new Float32Array(3 * 4097).fill(-120)));  // flag 2: cross row
check("spectrum with the cross-spectrum flag: the last row drawn in --cross (1 = yes)",
      elements.spectrum.getContext("2d").strokes.includes("--cross") ? 1 : 0, 1, 0);
check("spectrum: the two channel rows drawn in --ch1 and --ch2 (1 = yes)",
      elements.spectrum.getContext("2d").strokes.includes("--ch1") && elements.spectrum.getContext("2d").strokes.includes("--ch2") ? 1 : 0, 1, 0);
elements.avg.value = "linear:count";
fire("avg");
let sm = sent.filter(m => m.type === "spectrum").pop();
check("averaging set to 100 FFT frames: message carries linear, count, 100 (1 = yes)",
      sm.average === "linear" && sm.length_by === "count" && sm.count === 100 ? 1 : 0, 1, 0);
check("only the frame count can be edited then (1 = seconds disabled, count enabled)",
      elements["avg-seconds"].disabled && !elements["avg-count"].disabled ? 1 : 0, 1, 0);
elements.cross.value = "real";
fire("cross");
sm = sent.filter(m => m.type === "spectrum").pop();
check("cross-spectrum switched on: message carries real part and pair 0, 1 (1 = yes)",
      sm.cross === "real" && sm.pair[0] === 0 && sm.pair[1] === 1 ? 1 : 0, 1, 0);
for (const id of ["avg-restart", "avg-stop", "avg-continue"]) fire(id);
check("Restart, Stop and Continue sent as spectrum actions (count)",
      sent.filter(m => m.type === "spectrum" && ["restart", "stop", "continue"].includes(m.action)).length, 3, 0);
run("state").spectrum.cross = "real";
deliver(JSON.stringify({type: "readout", peaks: [], triggered: false, missed_frames: 0, segments: 100, target: 0,
                        complete: false, hold: false, data_seconds: 1.08, run_state: "running"}));
check("readout with the cross-spectrum on: 100 FFT frames give 10.0 dB (1 = text says so)",
      elements["cross-info"].textContent.includes("about 10.0 dB below") ? 1 : 0, 1, 0);
check("readout: averaging state shown (1 = text names 100 FFT frames)",
      elements["avg-state"].textContent.includes("100 FFT frames") ? 1 : 0, 1, 0);

// Spectrogram rows: row 1 at the bottom of the colour scale and below, row 2 at the top, row 3 a ramp.
const bins = 1025, nrows = 3, pad = (4 - nrows % 4) % 4;
const buf = new ArrayBuffer(56 + nrows + pad + 4 * nrows * bins), dv = new DataView(buf);
dv.setUint32(0, 3, true); dv.setUint32(4, 1, true); dv.setUint32(8, bins, true); dv.setUint32(12, 0, true);
dv.setFloat64(16, 0, true); dv.setFloat64(24, 48000 / 2048, true);
dv.setUint32(32, nrows, true); dv.setUint32(36, 0, true); dv.setFloat64(40, 512 / 48000, true); dv.setFloat64(48, 1.0, true);
new Uint8Array(buf, 56, nrows).set([1, 0, 0]);
const rows = new Float32Array(buf, 56 + nrows + pad, nrows * bins);
rows.fill(-200, 0, bins);
rows.fill(0, bins, 2 * bins);
for (let i = 0; i < bins; i++) rows[2 * bins + i] = -140 + 140 * i / (bins - 1);
deliver(buf);

const sg = run("sg");
const vir = run("COLORMAPS.viridis").map(c => c.map(v => Math.round(255 * v)));
const px = (slot, col) => Array.from(sg.img.pixels[slot].slice(4 * col, 4 * col + 3));
const same = (a, b) => (a[0] === b[0] && a[1] === b[1] && a[2] === b[2] ? 1 : 0);
check("rows kept", sg.count, 3, 0);
check("rows the history holds (10 s at 10.67 ms per row, rounded up)", sg.cap, Math.ceil(10 / (512 / 48000)), 0);
check("waterfall: image width = plot width in pixels (800 - 60 - 70)", sg.F, 670, 0);
check("row below the scale painted with viridis[0] (1 = yes)", same(px(0, 300), vir[0]), 1, 0);
check("row at the top of the scale painted with viridis[255] (1 = yes)", same(px(1, 300), vir[255]), 1, 0);
let mono = 1;
for (let c = 1; c < sg.F; c++) if (sg.lo[c] < sg.lo[c - 1]) mono = 0;
check("columns map to bins in increasing order (1 = yes)", mono, 1, 0);
check("last column within the bins (1 = yes)", Math.max(sg.lo[sg.F - 1], sg.hi[sg.F - 1]) <= bins - 1 ? 1 : 0, 1, 0);
const ramp = Array.from({length: sg.F}, (_, c) => sg.img.pixels[2][4 * c + 1]);  // green rises along viridis
check("ramp row: colour index rises with frequency (green at the right minus at the left > 0)",
      ramp[sg.F - 1] - ramp[0] > 0 ? 1 : 0, 1, 0);

elements["sg-orient"].value = "classic";
fire("sg-orient");
check("classic: image width = plot height in pixels (300 - 10 - 30)", sg.F, 260, 0);
check("classic: top row repainted with viridis[255] (1 = yes)", same(px(1, 100), vir[255]), 1, 0);
elements["sg-cmap"].value = "magma";
fire("sg-cmap");
const mag = run("COLORMAPS.magma").map(c => c.map(v => Math.round(255 * v)));
check("magma chosen: top row repainted with magma[255] (1 = yes)", same(px(1, 100), mag[255]), 1, 0);
elements["sg-history"].value = "5";
fire("sg-history");
check("new history length: rows cleared", sg.count, 0, 0);
for (const id of ["scope-single", "scope-stop", "scope-run"]) fire(id);
check("Single, Stop and Run sent as scope actions (count)", sent.filter(m => m.type === "scope" && m.action).length, 3, 0);
elements["show-spectrogram"].checked = false;
fire("show-spectrogram");
const v = sent.filter(m => m.type === "views").pop();
check("hiding the spectrogram tells the gateway (1 = spectrogram off)", v.spectrogram === false ? 1 : 0, 1, 0);

// Window controls: maximize and restore one panel; closing the spectrogram with rows in it asks first.
run("setMaximized('spectrum')");
check("maximize: the plot area and the spectrum panel are marked (1 = yes)",
      selected[".plots"].classList.contains("maximized") && elements["spectrum-panel"].classList.contains("maxed") ? 1 : 0,
      1, 0);
run("setMaximized('spectrum')");
check("maximize again restores (1 = no marks left)",
      !selected[".plots"].classList.contains("maximized") && !elements["spectrum-panel"].classList.contains("maxed") ? 1 : 0,
      1, 0);
run("setMinimized('scope', true)");
check("minimize marks the scope panel (1 = yes)", elements["scope-panel"].classList.contains("minimized") ? 1 : 0, 1, 0);
run("setMinimized('scope', false)");
elements["show-spectrogram"].checked = true;
fire("show-spectrogram");
deliver(buf);  // rows again, so that the spectrogram holds history
run("setOpen('spectrogram', false)");
check("closing the spectrogram with history asks first (prompts)", confirms.length, 1, 0);
check("then it tells the gateway (1 = spectrogram off)",
      sent.filter(m => m.type === "views").pop().spectrogram === false ? 1 : 0, 1, 0);

// ---- Windows' processing of the input (interfaces.md Section 17.3) --------------------------------------------------
const baseState = JSON.parse(JSON.stringify(state0));
const withProcessing = proc => { const m = JSON.parse(JSON.stringify(baseState)); m.input.processing = proc; return m; };
const proc = {raw_supported: true, raw_active: false, effects_known: true, effects_on: ["noise suppression"],
              effects_fixed: ["noise suppression"], switched_off: [], sysfx: "not set", sysfx_changed: false,
              mode: "default"};
check("a state without processing hides the warning (1 = hidden)", elements["proc-warning"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify(withProcessing(proc)));
check("an effect that is on shows the warning (1 = shown)", elements["proc-warning"].hidden ? 0 : 1, 1, 0);
check("and opens the folded panel (1 = open)", elements["proc-fold"].open ? 1 : 0, 1, 0);
check("the warning names the effect (1 = yes)",
      elements["proc-effects"].textContent.includes("noise suppression") ? 1 : 0, 1, 0);
check("a device with a raw input offers it (1 = shown)", elements["proc-raw"].hidden ? 0 : 1, 1, 0);
check("and not the system-wide switch (1 = hidden)", elements["proc-sysfx"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify(withProcessing(Object.assign({}, proc, {raw_active: true, effects_on: [], effects_fixed: [],
                                                                   mode: "raw"}))));
check("the raw input hides the warning (1 = hidden)", elements["proc-warning"].hidden ? 1 : 0, 1, 0);
check("and folds the panel (1 = folded)", elements["proc-fold"].open ? 0 : 1, 1, 0);
elements["proc-fold"].open = true;  // the user opens it
deliver(JSON.stringify(withProcessing(Object.assign({}, proc, {raw_active: true, effects_on: [], effects_fixed: [],
                                                                   mode: "raw"}))));
check("while nothing changes, the user's opening stands (1 = open)", elements["proc-fold"].open ? 1 : 0, 1, 0);
check("and offers Windows' processing back (1 = shown)", elements["proc-default"].hidden ? 0 : 1, 1, 0);
const noRaw = Object.assign({}, proc, {raw_supported: false});
deliver(JSON.stringify(withProcessing(noRaw)));
check("without a raw input the system-wide switch is offered (1 = shown)", elements["proc-sysfx"].hidden ? 0 : 1, 1, 0);
check("and the raw input is not (1 = hidden)", elements["proc-raw"].hidden ? 1 : 0, 1, 0);
const nconfirm = confirms.length;
fire("proc-sysfx");
check("switching the enhancements off asks first (prompts)", confirms.length - nconfirm, 1, 0);
const req = sent.filter(m => m.type === "input").pop();
check("then it sends the action with consent (1 = yes)", req && req.action === "sysfx_off" && req.consent === true ? 1 : 0,
      1, 0);
sandbox.confirm = text => { confirms.push(text); return false; };
const nsent = sent.length;
fire("proc-sysfx");
check("a declined prompt sends nothing (messages)", sent.length - nsent, 0, 0);
deliver(JSON.stringify(withProcessing(Object.assign({}, noRaw, {sysfx: "off", sysfx_changed: true}))));
check("a changed setting shows the restore indicator (1 = shown)", elements["proc-changed"].hidden ? 0 : 1, 1, 0);
fire("proc-restore");
check("restore sends its action (1 = yes)", sent.filter(m => m.type === "input").pop().action === "sysfx_restore" ? 1 : 0,
      1, 0);
const excl = withProcessing(proc);
excl.input.share_mode = "exclusive";
deliver(JSON.stringify(excl));
check("exclusive mode hides the warning (1 = hidden)", elements["proc-warning"].hidden ? 1 : 0, 1, 0);
check("and offers shared mode (1 = shown)", elements["proc-shared"].hidden ? 0 : 1, 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
