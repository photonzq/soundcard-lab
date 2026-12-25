// Runs the correlation page's script (web/correlation.js, with display.js, settings.js, plot.js, replies.js, units.js
// and follow.js) in Node against stand-ins for the browser's document, its canvas and the gateway's connection
// (notes/framework/interfaces.md, Section 41.9; framework_plan.md, Section 145), and checks: the views it asks for; the
// settings it sends while the gateway holds none (the browser's copy over the defaults) and those it follows from the
// state; the entries offered by the active channels, a tick sending only what changed, a tick kept while its channel is
// inactive; the averaging's fields by mode; the kind 12 message decoded into the peaks' table, the region's peak by
// the gateway's rule, typed and dragged; the status lines; Restart, Stop and Continue. No browser is used.
//
//     node frontend/checks/correlation_page_check.js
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
function mockContext(canvas) {
    const ops = [];
    const t = {fillStyle: "", strokeStyle: "", lineWidth: 1, font: "", textAlign: "", textBaseline: "", globalAlpha: 1};
    return new Proxy(t, {
        get(target, k) {
            if (k === "ops") return ops;
            if (k === "canvas") return canvas;
            if (k in target) return target[k];
            if (k === "measureText") return text => ({width: 7 * String(text).length});
            return (...args) => { ops.push({name: k, args, stroke: target.strokeStyle, fill: target.fillStyle}); };
        },
        set(target, k, v) { target[k] = v; return true; },
    });
}
function mockCanvas(w, h) {
    const c = {width: 0, height: 0, offsetParent: {}, style: {}, _l: {},
               getBoundingClientRect: () => ({left: 0, top: 0, width: w, height: h}),
               addEventListener(type, fn) { (this._l[type] = this._l[type] || []).push(fn); },
               setPointerCapture() {}};
    c.getContext = () => (c.ctx = c.ctx || mockContext(c));
    return c;
}

const html = fs.readFileSync(path.join(WEB, "correlation.html"), "utf8");
const elements = {}, created = {};
function element(id, init) {
    const classes = new Set();
    const el = Object.assign({value: "", hidden: false, disabled: false, textContent: "", className: "", title: "",
                              dataset: {}, style: {}, _l: {}, attrs: {}, children: [],
                              classList: {toggle(cls, on) { if (on) classes.add(cls); else classes.delete(cls); },
                                          contains: cls => classes.has(cls), add(cls) { classes.add(cls); },
                                          remove(cls) { classes.delete(cls); }},
                              setAttribute(k, v) { this.attrs[k] = v; },
                              addEventListener(type, fn) { (this._l[type] = this._l[type] || []).push(fn); },
                              dispatchEvent(ev) { for (const fn of this._l[ev.type] || []) fn(ev); return true; },
                              click() { this.dispatchEvent({type: "click"}); },
                              append(...xs) { this.children.push(...xs); },
                              replaceChildren(...xs) { this.children = xs; },
                              contains(x) { return x === this || this.children.some(c => c && c.contains && c.contains(x)); }},
                             init || {});
    let theId = id;
    Object.defineProperty(el, "id", {get: () => theId, set(v) { theId = v; created[v] = el; }});
    return el;
}
for (const m of html.matchAll(/<(\w+)\b[^>]*\bid="([\w-]+)"[^>]*>/g)) {
    const [whole, tag, id] = m;
    if (tag === "canvas") { elements[id] = mockCanvas(900, 320); continue; }
    const el = element(id, {hidden: /\bhidden\b/.test(whole), tag, type: (/\btype="(\w+)"/.exec(whole) || [])[1] || ""});
    const colen = /\bdata-colen="(\w+)"/.exec(whole);
    if (colen) el.dataset.colen = colen[1];
    const val = /\bvalue="([^"]*)"/.exec(whole);
    if (tag === "input" && val) el.value = val[1];
    if (tag === "select") {
        el.tagName = "SELECT";
        const body = html.slice(m.index, html.indexOf("</select>", m.index));
        el.options = [...body.matchAll(/<option value="([^"]*)"( selected)?>([^<]*)<\/option>/g)]
            .map(o => ({value: o[1], text: o[3], selected: !!o[2]}));
        let v = (el.options.find(o => o.selected) || el.options[0]).value;
        Object.defineProperty(el, "value", {get: () => v,
            set(x) { v = el.options.some(o => o.value === String(x)) ? String(x) : el.options[0].value; }});
    }
    elements[id] = el;
}
// labels and the length fields: the elements with data-colen, as querySelectorAll("[data-colen]") finds them
const colenEls = () => Object.values(elements).filter(e => e.dataset && e.dataset.colen);

const sockets = [], rafs = [], timeouts = [], docListeners = {}, clock = {t: 50000};
const storage = new Map();
// the browser's copy (the rule of the kept forms): a record of 4096 points and in1's autocorrelation ticked
storage.set("scm-ui:/correlation:settings", JSON.stringify({nfft: 4096, entries: [{a: "in1", b: "in1"}]}));
class FakeSocket {
    constructor(url) { this.url = url; this.sent = []; this.readyState = 1; sockets.push(this); }
    send(text) { this.sent.push(JSON.parse(text)); }
}
const doc = {getElementById: id => elements[id] || created[id] || null,
             createElement: tag => (tag === "canvas" ? mockCanvas(0, 0) : element("", {tag})),
             documentElement: {}, querySelector: () => null,
             querySelectorAll: sel => (sel === "[data-colen]" ? colenEls() : []),
             body: {classList: {add() {}, remove() {}}},
             addEventListener: (type, fn) => { (docListeners[type] = docListeners[type] || []).push(fn); },
             hidden: false, activeElement: null};
const sandbox = {
    console, Math, JSON, Object, Array, Map, Set, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array,
    Uint32Array, DataView, ArrayBuffer, Number, String, Proxy, Infinity, NaN, parseFloat, parseInt, isFinite, Error,
    Symbol, Promise, URLSearchParams, Date, window: {devicePixelRatio: 1, addEventListener() {}}, devicePixelRatio: 1,
    globalThis: null, document: doc,
    getComputedStyle: () => ({getPropertyValue: name => name, backgroundColor: "rgb(255, 255, 255)"}),
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => { rafs.push(cb); return rafs.length; },
    setTimeout: fn => { timeouts.push(fn); return timeouts.length; }, clearTimeout: () => {}, setInterval: () => 0,
    performance: {now: () => clock.t},
    location: {origin: "http://127.0.0.1:8765", pathname: "/correlation", search: "", host: "127.0.0.1:8765"},
    localStorage: {getItem: k => (storage.has(k) ? storage.get(k) : null), setItem: (k, v) => storage.set(k, String(v)),
                   get length() { return storage.size; }, key: i => [...storage.keys()][i] ?? null},
    WebSocket: FakeSocket, matchMedia: () => ({addEventListener() {}, matches: false}),
    ScmHeader: {calls: [], connection(socket, m) { this.calls.push({socket, m}); }, retrying() {}, notSent() {}},
};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "replies.js", "units.js", "follow.js", "correlation.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
run("ScmFollow.now = () => performance.now()");
function flush() {
    for (let i = 0; i < 100 && (rafs.length || timeouts.length); i++) {
        for (const fn of timeouts.splice(0)) fn();
        for (const fn of rafs.splice(0)) fn(clock.t);
    }
}
const ws = sockets[0];
const deliver = m => { ws.onmessage({data: JSON.stringify(m)}); flush(); };
const deliverBin = buf => { ws.onmessage({data: buf}); flush(); };
const change = (id, v) => {
    const el = elements[id] || created[id];
    if (el.type === "checkbox") el.checked = v; else el.value = String(v);
    el.dispatchEvent({type: "change"});
    flush();
};
const settingsSent = n => ws.sent.slice(n).filter(m => m.type === "correlation" && m.action === "settings");

// ---- the connection --------------------------------------------------------------------------------------------------
console.log("the connection and the settings sent while the gateway holds none");
check("one connection to /ws (1 = yes)", yes(sockets.length === 1 && /\/ws$/.test(ws.url)), 1, 0);
ws.onopen();
const views = ws.sent.find(m => m.type === "views");
check("views: correlation, no scope, spectrum, spectrogram or readout (1 = yes)",
      yes(views && views.correlation === true && views.scope === false && views.spectrum === false &&
          views.spectrogram === false && views.readout === false), 1, 0);
const state = over => Object.assign({type: "state", input: {rate: 48000, channels: 3},
    active: {input_device: "Analog", inputs: [1, 2, 3], output_device: "Playback", outputs: [1]},
    correlation_settings: null,
    correlation: {state: "off", entries_running: 0, entries_dropped: 0, held: false, complete: false, message: "",
                  level: "ok", generation: 0, max_entries: 0}}, over || {});
let n0 = ws.sent.length;
deliver(state());
let s = settingsSent(n0);
check("the gateway holds none: the settings sent once", s.length, 1, 0);
const first = s.length ? s[0].settings : {};
check("  the browser's record length over the defaults", first.nfft, 4096, 0);
checkText("  the defaults otherwise: the estimator", first.estimator, "circular");
check("  the overlap", first.overlap, 0.5, 0);
check("  the records as they are, remove_mean false (1 = yes)", yes(first.remove_mean === false), 1, 0);
checkText("  the latest record only", `${first.average}:${first.length_by}`, "none:unbounded");
checkText("  the browser's entry", JSON.stringify(first.entries),
          JSON.stringify([{a: "in1", b: "in1", invert: false, phat: false}]));
checkText("the form shows the record length sent", elements["co-nfft"].value, "4096");

console.log("the entries offered by the active channels");
const entryBoxes = () => elements["co-entries"].children.filter(c => c.tag === "label");
check("three active inputs and one output: 3 autocorrelations, 3 pairs, 3 output pairs", entryBoxes().length, 9, 0);
check("in1's autocorrelation ticked (1 = yes)", yes(created["co-e-in1-in1"] && created["co-e-in1-in1"].checked), 1, 0);
check("a pair's Inv. off and disabled while the pair is not ticked (1 = yes)",
      yes(created["co-e-in1-in2-invert"] && created["co-e-in1-in2-invert"].disabled), 1, 0);
deliver(state({correlation_settings: Object.assign({}, first)}));  // the gateway took it
n0 = ws.sent.length;
change("co-e-in1-in2", true);
s = settingsSent(n0);
check("ticking Ch 1 - Ch 2: one message", s.length, 1, 0);
checkText("  the entries alone, the changed field", Object.keys(s.length ? s[0].settings : {}).join(","), "entries");
check("  two entries", s.length ? s[0].settings.entries.length : -1, 2, 0);
check("  its Inv. enabled now (1 = yes)", yes(!created["co-e-in1-in2-invert"].disabled), 1, 0);
n0 = ws.sent.length;
change("co-e-in1-in2-phat", true);
s = settingsSent(n0);
check("its PHAT sends the pair with the phase transform (1 = yes)",
      yes(s.length && s[0].settings.entries.some(e => e.a === "in1" && e.b === "in2" && e.phat)), 1, 0);
change("co-e-in1-in3", true);
const ticked = JSON.parse(storage.get("scm-ui:/correlation:settings")).entries;
deliver(state({active: {input_device: "Analog", inputs: [1, 2], output_device: "Playback", outputs: []},
               correlation_settings: Object.assign({}, first, {entries: ticked})}));
check("input 3 made inactive: its entries no longer offered (1 auto pair: 2 autos, 1 pair)", entryBoxes().length, 3, 0);
n0 = ws.sent.length;
change("co-e-in2-in2", true);
s = settingsSent(n0);
check("a tick sent with input 3 inactive keeps Ch 1 - Ch 3 (1 = yes)",
      yes(s.length && s[0].settings.entries.some(e => e.a === "in1" && e.b === "in3")), 1, 0);

console.log("the settings followed from the state");
deliver(state({active: {input_device: "Analog", inputs: [1, 2], output_device: "", outputs: []},
               correlation_settings: Object.assign({}, first, {nfft: 16384, estimator: "linear", average: "exponential",
                                                              length_by: "seconds", seconds: 2.5, entries: ticked})}));
checkText("the record length followed", elements["co-nfft"].value, "16384");
checkText("the estimator followed", elements["co-estimator"].value, "linear");
checkText("the average followed as one list", elements["co-avg"].value, "exponential:seconds");
check("  the duration shown, the count hidden (1 = yes)",
      yes(!elements["co-seconds"].hidden && elements["co-count"].hidden), 1, 0);
n0 = ws.sent.length;
change("co-avg", "linear:count");
s = settingsSent(n0);
checkText("Linear, records sends average and length_by",
          s.length ? `${s[0].settings.average}:${s[0].settings.length_by}` : "", "linear:count");
check("  the count shown, the duration hidden (1 = yes)",
      yes(elements["co-seconds"].hidden && !elements["co-count"].hidden), 1, 0);
n0 = ws.sent.length;
change("co-mean", true);
s = settingsSent(n0);
checkText("Remove means sends that field alone", s.length ? JSON.stringify(s[0].settings) : "",
          JSON.stringify({remove_mean: true}));

console.log("the rows: kind 12, the peaks' table, the region's peak");
// two rows of 33 lags, lag 0 at 16: in1's autocorrelation cos(2 pi lag / 10), the pair a parabola at lag 5.3
function rowsBuffer() {
    const rows = 2, lags = 33, center = 16;
    const buf = new ArrayBuffer(128 + 24 * rows + 4 * rows * lags), v = new DataView(buf);
    v.setUint32(0, 12, true); v.setUint32(4, rows, true); v.setUint32(8, lags, true); v.setUint32(12, 64, true);
    v.setFloat64(16, -16 / 48000, true); v.setFloat64(24, 1 / 48000, true); v.setFloat64(32, 48000, true);
    v.setFloat64(40, 8.5, true); v.setFloat64(48, NaN, true); v.setUint32(80, center, true); v.setUint32(84, 64, true);
    v.setUint32(92, 0, true); v.setUint32(96, 9, true); v.setUint32(108, 1, true); v.setUint32(120, 2, true);
    const bits = [0, 0 | (1 << 11)];  // in1 auto; in1 - in2
    const peaks = [[10, 1.0], [5.3, 0.6]];
    for (let r = 0; r < rows; r++) {
        const o = 128 + 24 * r;
        v.setUint32(o, bits[r], true); v.setUint32(o + 4, 1, true);
        v.setFloat64(o + 8, peaks[r][0], true); v.setFloat64(o + 16, peaks[r][1], true);
    }
    const f = new Float32Array(buf, 128 + 24 * rows, rows * lags);
    for (let i = 0; i < lags; i++) {
        const lag = i - center;
        f[i] = Math.cos(2 * Math.PI * lag / 10);
        f[lags + i] = Math.max(0.6 - 0.01 * (lag - 5.3) ** 2, -0.2);
    }
    return buf;
}
deliverBin(rowsBuffer());
const table = () => String(elements["co-peaks-body"].innerHTML || "");
check("the table: a row per entry", (table().match(/<tr>/g) || []).length, 2, 0);
check("  in1 auto named (1 = yes)", yes(/Ch 1 auto/.test(table())), 1, 0);
check("  the pair's automatic peak in frames, 5.30 (1 = yes)", yes(/5\.30/.test(table())), 1, 0);
checkText("the records line", elements["co-records"].textContent,
          "9 records, worth 8.5 independent; 2 left out for a clipped sample; averaging stopped");
change("co-r-start", "0.05");
change("co-r-stop", "0.2");
check("a typed region, 2.4 to 9.6 frames: the pair's peak within it at 5.30 frames (1 = yes)",
      yes((table().match(/5\.30/g) || []).length >= 2), 1, 0);
const pk = run("peakIn(frame.data.subarray(33, 66), 16, 6, 12, false)");
check("the rule: a region past the parabola's vertex gives its edge, 6 frames, not a parabola", pk.lag, 6, 1e-9);
const auto = run("peakIn(frame.data.subarray(0, 33), 16, 3, 11.2, true)");
check("the rule: an autocorrelation's largest value past lag 3, its period (frames)", auto.lag, 10, 1e-9);
change("co-r-start", "");
change("co-r-stop", "");
run("setArmed(true)");
checkText("Peak in region armed", elements["co-region-arm"].attrs["aria-pressed"], "true");
run("zoom.last = {x: [-16 / 48000, 16 / 48000], y: [-1, 1]}");
const cv = elements.co, fire = (type, x) => (cv._l[type] || []).forEach(fn => fn({clientX: x, pointerId: 1}));
const xOf = lag => run("plot.m.l") + (lag / 48000 + 16 / 48000) / (32 / 48000) * run("plot.pw");
fire("pointerdown", xOf(2));
fire("pointermove", xOf(9));
fire("pointerup", xOf(9));
flush();
check("a drag from lag 2 to 9 frames: the region's start (ms)", parseFloat(elements["co-r-start"].value), 2 / 48, 1e-3);
check("  its stop (ms)", parseFloat(elements["co-r-stop"].value), 9 / 48, 1e-3);
checkText("  disarmed after the drag", elements["co-region-arm"].attrs["aria-pressed"], "false");
run("setRegion(null)");

console.log("the status and the averaging's buttons");
deliver(state({correlation_settings: Object.assign({}, first, {entries: ticked}),
               correlation: {state: "no_offset", entries_running: 1, entries_dropped: 1, held: true, complete: false,
                             message: "", level: "ok", generation: 3, max_entries: 1023}}));
checkText("the state line", elements["co-state"].textContent,
          "Waiting: the offset chosen for the outputs is not known, 1 entry; 1 ticked waits for active channels");
checkText("held: the button continues", elements["co-hold"].textContent, "Continue averaging");
n0 = ws.sent.length;
elements["co-hold"].click();
elements["co-restart"].click();
const acts = ws.sent.slice(n0).filter(m => m.type === "correlation").map(m => m.action).join(",");
checkText("Continue, then Restart: the actions sent", acts, "continue,clear");
check("the reach line names the lags (1 = yes)", yes(/Lags to/.test(elements["co-reach"].textContent)), 1, 0);

if (failed.length) {
    console.log(`${failed.length} checks failed: ${failed.join("; ")}`);
    process.exitCode = 1;
} else {
    console.log("all checks passed");
}
