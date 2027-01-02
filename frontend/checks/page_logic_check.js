// Runs the page's script (web/colormaps.js, web/app.js and web/inputcontrols.js) and the header's Settings dialog
// (web/settings.js: the device, mode and rate lists, Open and Reopen, Shut down) in Node against a stand-in for the
// browser's document, canvas and WebSocket, feeds them the gateway's messages (state, readout, scope, spectrum,
// spectrogram rows), and checks that nothing fails and that the spectrogram paints the colours of its colour map. No
// browser is used; drawing calls are recorded, not rendered.
//
//     node frontend/checks/page_logic_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const zlib = require("zlib");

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
            if (k === "fillText") return text => { (t.texts = t.texts || []).push(String(text)); };  // what was written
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
    const c = {width: 0, height: 0, offsetParent: {}, getBoundingClientRect: () => ({left: 0, top: 0, width: w, height: h})};
    c.getContext = () => (c.ctx = c.ctx || mockContext(c));
    c._listeners = {};
    c.addEventListener = (type, fn) => { (c._listeners[type] = c._listeners[type] || []).push(fn); };
    c.dispatch = (type, ev) => { for (const fn of (c._listeners[type] || [])) fn(ev); };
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
        replaceChildren(...kids) { this.options = kids; },  // units.js fills its list so
        querySelectorAll: () => [], append() {}, after() {}, contains: () => false,
        insertAdjacentHTML(where, text) { elementsFrom(text); }}, props);
    Object.defineProperty(el, "innerHTML", {
        get() { return this._html || ""; },
        set(v) { this._html = v; this.textContent = String(v).replace(/<[^>]*>/g, ""); if (v === "") this.options = []; },
    });
    elements[id] = el;
    return el;
}
// A tag's attributes, and its data-* attributes as a dataset (data-trig -> trig).
function attrsOf(text) {
    const a = {};
    for (const m of text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}
function datasetOf(a) {
    const d = {};
    for (const k of Object.keys(a)) if (k.startsWith("data-")) d[k.slice(5)] = a[k];
    return d;
}
// The elements of a piece of markup: index.html's, and what a script inserts (the Settings dialog, settings.js).
function elementsFrom(text) {
    for (const m of text.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
        const a = attrsOf(m[1]);
        const opts = [...m[2].matchAll(/<option value="([^"]*)"([^>]*)>([^<]*)</g)];
        const sel = opts.find(o => / selected\b/.test(o[2])) || opts[0];
        element(a.id, {value: sel ? sel[1] : "", dataset: datasetOf(a),
                       options: opts.map(o => ({value: o[1], text: o[3], title: attrsOf(o[2]).title || ""}))});
    }
    for (const m of text.matchAll(/<input\b([^>]*)>/g)) {
        const a = attrsOf(m[1]);
        if (!a.id) continue;
        if (a.type === "checkbox") element(a.id, {checked: a.checked !== undefined, dataset: datasetOf(a)});
        else element(a.id, {value: typeof a.value === "string" ? a.value : "", dataset: datasetOf(a)});
    }
    for (const m of text.matchAll(/<\w+\b([^>]*\bid="[\w-]+"[^>]*)>/g)) {  // other tags with an id, with their dataset
        const a = attrsOf(m[1]);  // and an image's src, which a browser fetches as soon as the markup names it
        if (!elements[a.id]) element(a.id, typeof a.src === "string" ? {dataset: datasetOf(a), src: a.src}
                                                                      : {dataset: datasetOf(a)});
    }
}
elementsFrom(html);
elements.scope = Object.assign(elements.scope, mockCanvas(800, 300));
elements.spectrum = Object.assign(elements.spectrum, mockCanvas(800, 300));
elements.spectrogram = Object.assign(elements.spectrogram, mockCanvas(800, 300));
// the spectrogram's slices (Section 51)
for (const id of ["sg-slice-row", "sg-slice-bin"]) elements[id] = Object.assign(elements[id], mockCanvas(300, 150));

const sent = [];
const intervals = [];
// the document's listeners (app.js: the user's next action, MAIN-11; inputcontrols.js: Escape), and the elements a
// selector of the form "#id input" finds (the tone's and the sources' output boxes), set by the checks below
const docListeners = {};
const queryAll = {};
const confirms = [];
const fetches = [];
let fetchReply = () => ({ok: true, status: 200, json: async () => ({message: "The engine and the gateway stop."})});
const selected = {};  // document.querySelector results, one stand-in per selector
class FakeSocket {
    constructor() { this.readyState = 1; }
    send(m) { sent.push(JSON.parse(m)); }
}
FakeSocket.OPEN = 1;

// The X–Y window's stand-ins (framework_plan.md, Section 76): window.open gives a window that records what the page
// posts to it, the page's message listeners are kept to be called by the checks, and performance.now() reads a clock
// the checks move.
const xyPosted = [], xyOpened = [], winListeners = {}, clock = {t: 10000};
// The browser channels the page opens (the zoom spectrum window's cursor, interfaces.md, Section 40.5): each records
// what the page posts on it.
const channelsOpened = [];
class FakeChannel {
    constructor(name) { this.name = name; this.posted = []; channelsOpened.push(this); }
    postMessage(m) { this.posted.push(m); }
}
const xyWindow = {closed: false, focus() {},
                  postMessage: (m, origin, transfer) => xyPosted.push({m, origin, transfer})};
const sandbox = {
    console, Math, JSON, Object, Array, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array, Uint32Array,
    DataView, ArrayBuffer, Infinity, parseFloat, parseInt, String, Number, Proxy,
    window: {devicePixelRatio: 1,
             open: (url, name, features) => { xyOpened.push({url, name, features}); return xyWindow; },
             addEventListener: (type, fn) => { (winListeners[type] = winListeners[type] || []).push(fn); }},
    performance: {now: () => clock.t},
    location: {host: "127.0.0.1:8765", pathname: "/", origin: "http://127.0.0.1:8765"},
    document: {
        getElementById: id => elements[id] || element(id),
        createElement: tag => (tag === "canvas" ? mockCanvas(0, 0) : element("created-" + Math.random(), {})),
        querySelectorAll: sel => {  // [data-x]: the elements with that data attribute; "#id input" as set; else none
            if (queryAll[sel]) return queryAll[sel];
            const m = /^\[data-([\w-]+)\]$/.exec(sel);
            return m ? Object.values(elements).filter(e => e.dataset && e.dataset[m[1]] !== undefined) : [];
        },
        querySelector: sel => selected[sel] || (selected[sel] = element("query " + sel)),
        body: {insertAdjacentHTML: (where, text) => elementsFrom(text)},  // the Settings dialog (settings.js)
        documentElement: {},
        addEventListener(type, fn) { (docListeners[type] = docListeners[type] || []).push(fn); },
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => cb(),
    setTimeout: () => {}, clearTimeout: () => {},
    setInterval: fn => { intervals.push(fn); return intervals.length; },  // run by the checks when they need it
    WebSocket: FakeSocket,
    BroadcastChannel: FakeChannel,
    Blob, Response, DecompressionStream,  // Node's own, as a browser has them: the persistence pictures' inflation
    // the requests the page sends with fetch (Shut down), each answered from fetchReply
    fetch: (url, options) => { fetches.push({url, options}); return Promise.resolve(fetchReply()); },
    Option: function (text, value) { this.text = text; this.value = value; },
    confirm: text => { confirms.push(text); return true; },
};
vm.createContext(sandbox);
for (const f of ["display.js", "settings.js", "colormaps.js", "plot.js", "replies.js", "follow.js", "units.js", "bandlimit.js", "fftdialog.js", "knob.js", "bgsub.js", "app.js", "inputcontrols.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
// The stand-in gateway never echoes the views the page sends, which follow.js would hold back for 3 s (race_audit.md,
// RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last; a check of the hold
// stops the clock by setting __followNow.
run("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();");
const docEvent = (type, ev) => (docListeners[type] || []).forEach(fn => fn(Object.assign({key: "x"}, ev || {})));
// What header.js (not run here) does for the Settings dialog: it sends on the page's connection, reads its replies by
// the page's number, and gets every state message, here the very state the page keeps.
run("ScmSettings.link({send: m => { ws.send(JSON.stringify(m)); return true; }, mine: (s, p) => ScmReplies.mine(s, p)})");
const deliver = data => {
    run("ws").onmessage({data});
    if (typeof data === "string" && data.startsWith('{"type":"state"')) run("ScmSettings.state(state)");
};
const fire = id => (listeners[id] || []).forEach(fn => fn());

// The page's own elements: every id the script looks up must exist in index.html (the stand-in above creates any
// element asked for, so a missing one would otherwise only show in a browser, as an error at load).
const pageIds = new Set([...html.matchAll(/id="([\w-]+)"/g)].map(m => m[1]));
const scriptIds = new Set(["app.js", "inputcontrols.js"].flatMap(f =>
    [...fs.readFileSync(path.join(WEB, f), "utf8").matchAll(/\$\("([\w-]+)"\)/g)].map(m => m[1])));
const missingIds = [...scriptIds].filter(id => !pageIds.has(id));
check(`ids the script uses that the page lacks${missingIds.length ? " (" + missingIds.join(", ") + ")" : ""}`,
      missingIds.length, 0, 0);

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
            type: "edge", hysteresis: 0, low: -0.5, high: 0.5, window_when: "exit", pulse_negative: false,
            pulse_condition: "shorter", width_min: 0.001, width_max: 0.002, gen_tone: 0, gen_phase_deg: 0, delta: 0,
            run_state: "running"},
    spectrum: {nfft: 8192, window: "flattop", overlap: 0.5, average: "linear", length_by: "unbounded", count: 100,
               seconds: 1, cross: "off", pair: [0, 1], bin_hz: 5.859375, target: 0, hold: false, complete: false},
    measure: {f_lo: 20, f_hi: 20000, harmonics: 9}, engine_live: true,
    sources: Array.from({length: 8}, (_, k) => ({kind: "wave", sub: 0, freq: 1000, freq2: 10000, level_db: -20,
        value: 0, duty: 0.5, phase_deg: 0, seed: 1, period: 65536, order: 16, length: 1, fade_ms: 10, repeat: 0,
        ramp_ms: 10, tones: [[1000, -20]], channels: 0, on: k === 2, burst_period: 0, burst_on: 0,
        applied_db: k === 2 ? -20 : null, info: null, message: "", playing: k === 2})),
    spectrogram: {nfft: 2048, window: "hann", overlap: 0.75, channel: 0, bin_hz: 23.4375, bins: 1025,
                  row_interval_s: 512 / 48000, rows_averaged: 1},
    events: [{number: 0, code: 9, name: "stream open", stream: 0, index: 0, session: 0, arg0: 0, arg1: 0}],
    accent_source: "UISettings"};
elements["proc-fold"].open = true;  // as header.js restores a panel the user left open (interfaces.md, Section 8.3)
deliver(JSON.stringify(state0));
check("the first state, with no effect on, leaves the Input panel open as restored (1 = open; ui_audit.md, MAIN-20)",
      elements["proc-fold"].open ? 1 : 0, 1, 0);
check("after the first state: a scope message and a views message were sent (count)",
      sent.filter(m => m.type === "scope" || m.type === "views").length >= 2 ? 1 : 0, 1, 0);

// the input's clipped samples on their own line under the levels, with a × that sends the input's counters reset
console.log("input clipped samples");
check("no clipped samples: 'Clipped samples 0', not red, the × off (1 = yes)",
      elements["input-clips-text"].textContent === "Clipped samples 0" && elements["input-clips-text"].className === "" &&
      elements["input-clips-clear"].disabled ? 1 : 0, 1, 0);
const clipState = Object.assign(JSON.parse(JSON.stringify(state0)), {
    input: Object.assign(stream("input"), {counters: Object.assign({}, counters, {clipped_samples: 7}),
                                           levels: [{peak: 1.0, rms: 0.5}, {peak: 0.5, rms: 0.2}]})});
deliver(JSON.stringify(clipState));
check("7 clipped samples: 'Clipped samples 7' in the error colour, the × on (1 = yes)",
      elements["input-clips-text"].textContent === "Clipped samples 7" &&
      elements["input-clips-text"].className === "status-error" && !elements["input-clips-clear"].disabled ? 1 : 0, 1, 0);
check("the levels box shows the levels but no longer the count (1 = yes)",
      /Headroom/.test(elements["input-levels"].innerHTML) && !/Clipped/.test(elements["input-levels"].innerHTML) ? 1 : 0,
      1, 0);
// the levels table lists the active inputs alone, each under its own number, as the plots' ticks offer them
// (interfaces.md, Sections 28.7 and 41.9); every channel while the gateway holds no list
const levelRows = () => (elements["input-levels"].innerHTML.match(/<tr><th>\d+<\/th>/g) || [])
    .map(s => s.replace(/\D/g, "")).join(",");
const withActive = inputs => Object.assign(JSON.parse(JSON.stringify(clipState)), {active: {inputs, outputs: [1, 2]}});
deliver(JSON.stringify(withActive([1])));
check(`input 1 active alone: the levels table lists channel 1 only ("${levelRows()}")`,
      levelRows() === "1" ? 1 : 0, 1, 0);
deliver(JSON.stringify(withActive([2])));
check(`input 2 active alone: channel 2 only, under its own number ("${levelRows()}")`,
      levelRows() === "2" ? 1 : 0, 1, 0);
deliver(JSON.stringify(withActive([1, 2])));
check(`inputs 1 and 2 active: both channels ("${levelRows()}")`, levelRows() === "1,2" ? 1 : 0, 1, 0);
deliver(JSON.stringify(clipState));
check(`no active list from the gateway: every channel ("${levelRows()}")`, levelRows() === "1,2" ? 1 : 0, 1, 0);
let nSent = sent.length;
fire("input-clips-clear");
check("the × sends the input's counters reset, as Reset counters (1 = one message, counters reset input)",
      sent.length === nSent + 1 && sent[sent.length - 1].type === "counters" && sent[sent.length - 1].action === "reset" &&
      sent[sent.length - 1].streams === "input" ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(clipState)), {input: null})));
check("no input stream: 'Clipped samples -', the × off, the line kept (1 = yes)",
      elements["input-clips-text"].textContent === "Clipped samples -" && elements["input-clips-clear"].disabled &&
      elements["input-levels"].textContent === "Input levels unavailable" ? 1 : 0, 1, 0);

// the input's runs of exact zeros beside them (framework_plan.md, Section 77): a suspicion in the caution colour, the last
// run that ended in the tooltip with its length in USB packets of 125 us, the × on for them alone
console.log("input zero runs");
const zrState = Object.assign(JSON.parse(JSON.stringify(state0)), {
    input: Object.assign(stream("input"), {rate: 192000, counters: Object.assign({}, counters, {clipped_samples: 0, zero_runs: 2}),
                                           zero_run_last: {channel: 3, frames: 48},
                                           levels: [{peak: 0.5, rms: 0.2}, {peak: 0.5, rms: 0.2}]})});
deliver(JSON.stringify(zrState));
check("2 zero runs: 'Zero runs 2' in the caution colour (1 = yes)",
      elements["input-zero-runs"].textContent === "Zero runs 2" && elements["input-zero-runs"].className === "status-warning" ?
      1 : 0, 1, 0);
check("its tooltip: input 3, 48 frames, 0.250 ms, 2 USB packets (1 = yes)",
      elements["input-zero-runs"].title === "Last: input 3, 48 frames (0.250 ms, 2 USB packets of 125 \u00b5s)" ? 1 : 0, 1, 0);
check("the × on for the zero runs alone, with no clipped sample (1 = yes)",
      !elements["input-clips-clear"].disabled && elements["input-clips-text"].className === "" ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(zrState)), {
    input: Object.assign(stream("input"), {rate: 192000, counters: Object.assign({}, counters, {clipped_samples: 0, zero_runs: 0}),
                                           zero_run_last: null, levels: [{peak: 0.5, rms: 0.2}, {peak: 0.5, rms: 0.2}]})})));
check("none: 'Zero runs 0', not in the caution colour, the × off, the tooltip says so (1 = yes)",
      elements["input-zero-runs"].textContent === "Zero runs 0" && elements["input-zero-runs"].className === "" &&
      elements["input-clips-clear"].disabled &&
      elements["input-zero-runs"].title === "No run of exact zeros has ended since the input's counts were cleared" ? 1 : 0,
      1, 0);

// the Rate lists (interfaces.md, Section 17.6): in exclusive mode the rates the device in use accepts, the stream's
// selected; a rate chosen reopens the direction on the same device in exclusive mode at that rate
console.log("rate lists");
const card = (dir, id, rates) => ({direction: dir, id, name: id, default: false, rate: 0, channels: 0, format: "?",
                                   exclusive: true, in_use: true, rates});
const RATES = [44100, 48000, 88200, 96000, 176400, 192000];
const rateState = Object.assign(JSON.parse(JSON.stringify(state0)), {
    input: Object.assign(stream("input"), {share_mode: "exclusive", device_id: "hw:CARD=E2x2,DEV=0", rate: 48000}),
    output: Object.assign(stream("output"), {share_mode: "exclusive", device_id: "hw:CARD=E2x2,DEV=0", rate: 48000}),
    devices: {inputs: [card("input", "hw:CARD=E2x2,DEV=0", RATES)], outputs: [card("output", "hw:CARD=E2x2,DEV=0", RATES)],
              refreshes: 1}});
deliver(JSON.stringify(rateState));
const optVals = id => elements[id].options.map(o => o.value).join(",");
check("exclusive input: the Rate list holds the device's rates, 48 kHz selected, on (1 = yes)",
      optVals("in-rate") === RATES.join(",") && elements["in-rate"].value === "48000" && !elements["in-rate"].disabled &&
      elements["in-rate"].options[5].text === "192 kHz" && elements["in-rate"].options[0].text === "44.1 kHz" ? 1 : 0, 1, 0);
check("exclusive output: the same for the output (1 = yes)",
      optVals("out-rate") === RATES.join(",") && elements["out-rate"].value === "48000" && !elements["out-rate"].disabled ?
      1 : 0, 1, 0);
nSent = sent.length;
const beforeInputRate = confirms.length;
elements["in-rate"].value = "192000";
fire("in-rate");
check("a linked input rate change warns about the playing output (1 = yes)",
      confirms.length === beforeInputRate + 1 && confirms[beforeInputRate].includes("stops the tone") ? 1 : 0, 1, 0);
let lastMsg = sent[sent.length - 1];
check("192 kHz chosen for the input: input exclusive on the same device at 192000 Hz (1 = yes)",
      sent.length === nSent + 1 && lastMsg.type === "input" && lastMsg.action === "exclusive" &&
      lastMsg.device === "hw:CARD=E2x2,DEV=0" && lastMsg.rate === 192000 ? 1 : 0, 1, 0);
nSent = sent.length;
const nConfRate = confirms.length;
elements["out-rate"].value = "192000";
fire("out-rate");
lastMsg = sent[sent.length - 1];
check("192 kHz chosen for the output: output exclusive on the same device at 192000 Hz (1 = yes)",
      sent.length === nSent + 1 && lastMsg.type === "output" && lastMsg.mode === "exclusive" &&
      lastMsg.device === "hw:CARD=E2x2,DEV=0" && lastMsg.rate === 192000 ? 1 : 0, 1, 0);
check("  it reopens the output, so it asks first while a source plays, as any change of the output (prompts)",
      confirms.length - nConfRate, 1, 0);
confirms.length = beforeInputRate;  // the later checks count prompts from the start
deliver(JSON.stringify(state0));
check("shared mode: the Rate list holds the stream's rate alone and is off (1 = yes)",
      optVals("in-rate") === "48000" && elements["in-rate"].disabled && optVals("out-rate") === "48000" &&
      elements["out-rate"].disabled ? 1 : 0, 1, 0);
// The Scope panel's line of lost input frames: the engine's analysis's first, then the gateway's, each named
// (framework_plan.md, Section 134.4)
const missedLine = (gw, eng) => {
    deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: gw, engine_missed_frames: eng,
                            segments: 4, run_state: "running"}));
    return elements["scope-missed"].textContent.replace(/\s+/g, " ").trim();
};
check("Scope panel: the engine's lost frames alone (1 = as expected)",
      missedLine(0, 1234) === "1234 frames missed by the engine's analysis" ? 1 : 0, 1, 0);
check("  both counts (1 = as expected)",
      missedLine(56, 1234) === "1234 frames missed by the engine's analysis, 56 by the gateway" ? 1 : 0, 1, 0);
check("  the gateway's alone, as before (1 = as expected)",
      missedLine(56, 0) === "56 frames missed by the gateway" ? 1 : 0, 1, 0);
check("  none: the line empty (1 = as expected)", missedLine(0, 0) === "" ? 1 : 0, 1, 0);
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
// The scope's time axis stands at the trigger position set (tpos x span), not at the trace's first frame: two traces
// whose crossings fell 0.4 frame apart keep the axis, so the t = 0 line, where it is, and each trace is drawn at its own
// x0, so it moves by the 0.4 frame and its crossing stays on t = 0 (trigger.h).
{
    const ctx = elements.scope.getContext("2d"), P = run("scopePlot");
    const drawAt = x0 => {
        const starts = [];
        ctx.moveTo = (x, y) => starts.push(x);
        deliver(frame(1, 2, 480, 0, x0, 1 / 48000, scopeVals));
        delete ctx.moveTo;
        return {starts, sm: Object.assign({}, run("scopeMap"))};
    };
    const fr = 0.4 / 48000, a = drawAt(-0.001), b = drawAt(-0.001 + fr);
    const axis = -parseFloat(elements.tpos.value) * parseFloat(elements.span.value);
    check("scope: the axis starts at the trigger position set (s)", a.sm.x0, axis, 1e-12);
    check("scope: a trace 0.4 frame later leaves the axis where it was (s)", b.sm.x0 - a.sm.x0, 0, 1e-15);
    const at = (x0, sm) => P.m.l + (x0 - sm.x0) / sm.span * P.pw;
    const hit = (r, x) => r.starts.some(v => Math.abs(v - x) < 1e-6) ? 1 : 0;
    check("scope: the first trace starts at its own x0 on that axis (1 = yes)", hit(a, at(-0.001, a.sm)), 1, 0);
    check("scope: the second starts 0.4 frame later on it (1 = yes)", hit(b, at(-0.001 + fr, b.sm)), 1, 0);
    check("scope: the trace's shift in pixels is 0.4 frame on the axis (px)",
          at(-0.001 + fr, b.sm) - at(-0.001, a.sm), fr / a.sm.span * P.pw, 1e-9);
}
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
check("only the frame count is shown then (1 = seconds hidden, count shown)",
      elements["avg-seconds"].hidden && !elements["avg-count"].hidden ? 1 : 0, 1, 0);
check("cross-spectrum off: its noise line hidden, its box shown with two channels (1 = yes)",
      elements["cross-info"].hidden && !elements["cross-box"].hidden ? 1 : 0, 1, 0);
elements.cross.value = "real";
fire("cross");
sm = sent.filter(m => m.type === "spectrum").pop();
check("cross-spectrum switched on: message carries real part and pair 0, 1 (1 = yes)",
      sm.cross === "real" && sm.pair[0] === 0 && sm.pair[1] === 1 ? 1 : 0, 1, 0);
check("cross-spectrum on: noise line shown, summary names form and pair (1 = yes)",
      !elements["cross-info"].hidden && elements["cross-sum"].textContent.includes("real part, channels 1 and 2") ? 1 : 0,
      1, 0);
// Invert second (plan Section 85.6): the second channel with the opposite sign
elements["cross-inv"].checked = true;
fire("cross-inv");
sm = sent.filter(m => m.type === "spectrum").pop();
check("Invert second ticked: the message carries invert true (1 = yes)", sm.invert === true ? 1 : 0, 1, 0);
check(`Invert second ticked: the summary says so ("${elements["cross-sum"].textContent}"; 1 = yes)`,
      elements["cross-sum"].textContent.includes("real part, channels 1 and 2, second inverted") ? 1 : 0, 1, 0);
elements["cross-inv"].checked = false;
fire("cross-inv");
sm = sent.filter(m => m.type === "spectrum").pop();
check("Invert second unticked: the message carries invert false (1 = yes)", sm.invert === false ? 1 : 0, 1, 0);
check("Invert second unticked: the summary no longer says so (1 = yes)",
      elements["cross-sum"].textContent.includes("inverted") ? 0 : 1, 1, 0);
fire("avg-restart");
fire("avg-hold");  // no readout has said held: Stop
deliver(JSON.stringify({type: "readout", peaks: [], triggered: false, missed_frames: 0, segments: 7, target: 100,
                        complete: false, hold: true, data_seconds: 0.6, run_state: "running"}));
check("held average: the one button reads Continue averaging (1 = yes)",
      elements["avg-hold"].textContent === "Continue averaging" ? 1 : 0,
      1, 0);
fire("avg-hold");  // now Continue
check("Restart, Stop and Continue sent as spectrum actions (count)",
      sent.filter(m => m.type === "spectrum" && ["restart", "stop", "continue"].includes(m.action)).length, 3, 0);
run("state").spectrum.cross = "real";
deliver(JSON.stringify({type: "readout", peaks: [], triggered: false, missed_frames: 0, segments: 100, target: 0,
                        complete: false, hold: false, data_seconds: 1.08, run_state: "running"}));
check("readout with the cross-spectrum on: 100 FFT frames give 10.0 dB (1 = text says so)",
      elements["cross-info"].textContent.includes("about 10.0 dB below") ? 1 : 0, 1, 0);
check("readout: averaging state shown (1 = text names 100 FFT frames)",
      elements["avg-state"].textContent.includes("100 FFT frames") ? 1 : 0, 1, 0);
check("folded averaging box: its summary carries the progress (1 = yes)",
      elements["avg-sum"].textContent.startsWith("Averaging: linear, 100 FFT frames") ? 1 : 0, 1, 0);
run("state").spectrum.average = "exponential";
deliver(JSON.stringify({type: "readout", peaks: [], triggered: false, missed_frames: 0, segments: 5, target: 4,
    equivalent_segments: 64 / 13, complete: false, hold: false, data_seconds: 0.1, run_state: "running"}));
check("cross-spectrum: the readout uses the published equivalent count (1 = yes)",
      elements["cross-info"].textContent.includes("about 3.5 dB below") ? 1 : 0, 1, 0);
check(`cross-spectrum: the line names what the average is worth ("${elements["cross-info"].title}"; 1 = yes)`,
      elements["cross-info"].title.endsWith("the average is worth 4.9 independent FFT frames.") ? 1 : 0, 1, 0);
run("state").spectrum.average = "linear";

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
// the picture inside the frame, one pixel in from each side (framework_plan.md, Section 156.10)
check("waterfall: image width = the plot width inside the frame in pixels (800 - 60 - 70 - 2)", sg.F, 668, 0);
check("row below the scale painted with viridis[0] (1 = yes)", same(px(0, 300), vir[0]), 1, 0);
check("row at the top of the scale painted with viridis[255] (1 = yes)", same(px(1, 300), vir[255]), 1, 0);
let mono = 1;
for (let c = 1; c < sg.F; c++) if (sg.lo[c] < sg.lo[c - 1]) mono = 0;
check("columns map to bins in increasing order (1 = yes)", mono, 1, 0);
check("last column within the bins (1 = yes)", Math.max(sg.lo[sg.F - 1], sg.hi[sg.F - 1]) <= bins - 1 ? 1 : 0, 1, 0);
const ramp = Array.from({length: sg.F}, (_, c) => sg.img.pixels[2][4 * c + 1]);  // green rises along viridis
check("ramp row: colour index rises with frequency (green at the right minus at the left > 0)",
      ramp[sg.F - 1] - ramp[0] > 0 ? 1 : 0, 1, 0);

// Watch the actual rebuilds, since the same edge and colour arrays are filled in place.
const firstWords = sg.colours, firstEdges = sg.edges, firstMap = sg.lut;
const buildEdges = run("sgColourEdges"), fillWords = firstWords.fill;
let edgeBuilds = 0, wordFills = 0;
sandbox.sgColourEdges = (...args) => { edgeBuilds++; buildEdges(...args); };
firstWords.fill = function (...args) { wordFills++; return fillWords.apply(this, args); };
elements["sg-orient"].value = "classic";
fire("sg-orient");
check("classic: image width = the plot height inside the frame in pixels (300 - top margin - 30 - 2)", sg.F,
      300 - run("sgramPlot.m.t") - 30 - 2, 0);
check("classic: top row repainted with viridis[255] (1 = yes)", same(px(1, 100), vir[255]), 1, 0);
check("new frequency width: the same scale and palette need no boundary or table work", edgeBuilds + wordFills, 0, 0);
const classicColumns = sg.lo, classicLine = sg.line;
elements["sg-cmap"].value = "magma";
fire("sg-cmap");
const mag = run("COLORMAPS.magma").map(c => c.map(v => Math.round(255 * v)));
check("magma chosen: top row repainted with magma[255] (1 = yes)", same(px(1, 100), mag[255]), 1, 0);
check("palette change: refill the same table with the same boundaries, bin mapping and row image (1 = yes)",
      !edgeBuilds && wordFills > 0 && sg.colours === firstWords && sg.edges === firstEdges &&
      sg.lo === classicColumns && sg.line === classicLine && run("sgLut('viridis')") === firstMap ? 1 : 0, 1, 0);
{
    const top = elements["sg-top"].value;
    elements["sg-top"].value = "-20";
    run("requestDraw('spectrogram')");
    check("dB Top change: new boundaries, same columns and packed storage (1 = yes)",
          edgeBuilds === 1 && sg.lo === classicColumns && sg.edges === firstEdges && sg.colours === firstWords ? 1 : 0, 1, 0);
    elements["sg-top"].value = top;
    run("requestDraw('spectrogram')");
    const fills = wordFills;
    sandbox.document.hidden = true;
    run("sgAddRows")(buf);
    sandbox.document.hidden = false;
    run("requestDraw('spectrogram')");
    check("skipped rows repainted on return with the cached table (1 = yes)",
          wordFills === fills && same(px(4, 100), mag[255]) ? 1 : 0, 1, 0);
}
delete firstWords.fill;
sandbox.sgColourEdges = buildEdges;
elements["sg-history"].value = "5";
fire("sg-history");
check("new history length: rows cleared", sg.count, 0, 0);

// Reference from the original forward rule, including q * SG_DB (q / 100 can round differently).
// Check the palette index too, since distinct indices can have the same RGB bytes.
const sgMaps = run("COLORMAPS"), dbStep = run("SG_DB");
function tableBad(s, name) {
    const rgb = sgMaps[name].map(c => c.map(v => Math.round(255 * v))), bytes = new Uint8Array(sg.colours.buffer);
    const top = s.top - s.off, bottom = s.bottom - s.off, k = 255 / (top - bottom);
    const kl = s.lin ? 255 * s.ref * Math.pow(10, s.off / 20) / s.aTop : 0;
    let bad = sg.edges[0] === 0 && sg.edges[256] === 65536 ? 0 : 1, index = 0;
    for (let q = -32768; q < 32768; q++) {
        const v = q * dbStep, i = Math.max(0, Math.min(255, Math.round(kl ? kl * Math.pow(10, v / 20) : (v - bottom) * k)));
        const c = rgb[i], o = 4 * (q + 32768);
        while (index < 255 && sg.edges[index + 1] <= q + 32768) index++;
        if (index !== i || bytes[o] !== c[0] || bytes[o + 1] !== c[1] || bytes[o + 2] !== c[2] || bytes[o + 3] !== 255) bad++;
    }
    return bad;
}

// Every dB preset pair, fractional offsets, clipped boundaries, and linear Top at a half step (127.5 at q = 0)
// and at the ends of its range. The next batch after the history reset will select its own table.
{
    const prepare = run("sgColourTable"), palette = run("sgLut"), scales = [];
    for (const t of elements["sg-top"].options)
        for (const b of elements["sg-bottom"].options) scales.push({top: +t.value, bottom: +b.value, off: 0});
    for (const off of [3.14159, -17.405, -400, 400]) scales.push({top: 0, bottom: -140, off});
    // At 1 V and 200 V the inverse and forward rules can round on opposite sides of a boundary
    // (indices 26 and 128 respectively). Exercise both directions of the local correction.
    for (const [ref, off, aTop] of [[1, 0, 1], [1, 0, 200], [1, 0, 2], [Math.SQRT1_2, 0, 1e-9], [Math.SQRT1_2, 0, 1],
                                    [20e-6, 93.456, 0.02], [Math.sqrt(0.6), -17.405, 0.5], [1, -400, 1], [1, 400, 1]])
        scales.push({top: 0, bottom: -140, lin: true, ref, off, aTop});
    let linearEdges;
    for (const name of Object.keys(sgMaps)) {
        let bad = 0;
        for (const s of scales) {
            prepare(s, palette(name));
            if (s.lin && !linearEdges) linearEdges = run("sgLinearEdges");
            bad += tableBad(s, name);
        }
        check(`2D ${name}: all 65536 codes at ${scales.length} scales (wrong indices or RGBA words)`, bad, 0, 0);
    }
    check("linear transition constants allocated once across scale and palette changes (1 = yes)",
          linearEdges.length === 255 && linearEdges === run("sgLinearEdges") ? 1 : 0, 1, 0);
}

// Linear Auto from the rows' maxima (webgl_drawing_review.md, 1): each row's largest level kept with its slot as it
// arrives, Auto's top from the largest of them over the rows kept, a peak overwritten with its row leaving the scale; a
// new high leaves the key as it was, so that the next batch is still painted; and a change of the time axis's extent
// alone keeps the key (2).
{
    const sgRows = levels => {  // a batch of rows at -120 dBFS, each with its peak at bin 100
        const n = levels.length, pd = (4 - n % 4) % 4;
        const b = new ArrayBuffer(56 + n + pd + 4 * n * bins), v = new DataView(b);
        v.setUint32(0, 3, true); v.setUint32(4, 1, true); v.setUint32(8, bins, true); v.setUint32(12, 0, true);
        v.setFloat64(16, 0, true); v.setFloat64(24, 48000 / 2048, true); v.setUint32(32, n, true);
        v.setUint32(36, 0, true); v.setFloat64(40, 512 / 48000, true); v.setFloat64(48, 1.0, true);
        const r = new Float32Array(b, 56 + n + pd, n * bins);
        levels.forEach((L, j) => { r.fill(-120, j * bins, (j + 1) * bins); r[j * bins + 100] = L; });
        return b;
    };
    const topFor = dbfs => run(`(() => { const s = sgScale(); return linAutoTop(ampOf(${dbfs} + s.off, s.ref), null); })()`);
    const before = {laxis: elements["sg-laxis"].value, top: elements["sg-top-lin"].value};
    elements["sg-laxis"].value = "lin";
    fire("sg-laxis");
    elements["sg-top-lin"].value = "auto";
    fire("sg-top-lin");
    deliver(sgRows([-20, -40, -60]));
    const kept = [0, 1, 2].map(j => sg.rowMax[(sg.head - 3 + j + sg.cap) % sg.cap]);
    check("linear Auto: each row's largest level kept with its slot, -20, -40, -60 dBFS (largest error, dB)",
          Math.max(...kept.map((m, j) => Math.abs(m - [-20, -40, -60][j]))), 0, 1e-6);
    check("linear Auto: the top from the largest row maximum, -20 dBFS", sg.autoTop, topFor(-20), 0);
    check("changed history length: columns and row image reused, new rows painted at the new scale (1 = yes)",
          sg.lo === classicColumns && sg.line === classicLine && sg.img.height === sg.cap &&
          same(px(0, 0), mag[0]) && tableBad(sg.scale, "magma") === 0 ? 1 : 0, 1, 0);
    const keyBefore = sg.key;
    run("sgAddRows")(sgRows([-10]));
    check("  a new high leaves the key as it was until the draw, the next batch still painted (1 = yes)",
          sg.key === keyBefore && keyBefore !== "" ? 1 : 0, 1, 0);
    run("requestDraw('spectrogram')");
    check("  at the draw the top follows the new high, -10 dBFS", sg.autoTop, topFor(-10), 0);
    deliver(sgRows(Array(sg.cap).fill(-60)));
    let ringMax = -Infinity;
    for (let j = 0; j < sg.count; j++) ringMax = Math.max(ringMax, sg.rowMax[(sg.head - sg.count + j + sg.cap) % sg.cap]);
    check("  every row overwritten by rows peaking at -60 dBFS: the kept maxima's largest (dBFS)", ringMax, -60, 1e-6);
    check("  and the top falls with the peaks gone, -60 dBFS", sg.autoTop, topFor(-60), 0);
    check("  all table entries follow Auto as the peak leaves the ring (wrong indices or RGBA words)",
          tableBad(sg.scale, elements["sg-cmap"].value), 0, 0);
    // classic orientation (above): the time axis runs across, so a wider plot changes the time axis alone
    const keyNow = sg.key, fNow = sg.F;
    const rect = elements.spectrogram.getBoundingClientRect;
    elements.spectrogram.getBoundingClientRect = () => ({left: 0, top: 0, width: 900, height: 300});
    run("sgramPlot.resize()");
    run("requestDraw('spectrogram')");
    check("classic, the plot 100 px wider (the time axis alone): the levels' key and columns kept (1 = yes)",
          sg.key === keyNow && sg.F === fNow ? 1 : 0, 1, 0);
    elements.spectrogram.getBoundingClientRect = rect;
    run("sgramPlot.resize()");
    // The tab hidden (framework_plan.md, Section 156.18): a row kept with its largest level but not reduced, the key
    // emptied and the WebGL store marked stale, so that the first draw after the tab shows again reduces every kept row.
    run("requestDraw('spectrogram')");
    sandbox.document.hidden = true;
    run("sgAddRows")(sgRows([-30]));
    check("tab hidden: the row kept with its largest level, -30 dBFS (dBFS)",
          sg.rowMax[(sg.head - 1 + sg.cap) % sg.cap], -30, 1e-6);
    check("  not reduced: the levels' key emptied, the WebGL store marked stale (1 = yes)",
          sg.key === "" && sg.glStale === true ? 1 : 0, 1, 0);
    sandbox.document.hidden = false;
    run("requestDraw('spectrogram')");
    check("  shown again, the first draw reduces every kept row: the key set again (1 = yes)", sg.key !== "" ? 1 : 0, 1, 0);
    // The levels in 16 bits (framework_plan.md, Section 162): the gateway sends 16-bit integers of 0.01 dB with the
    // header's flag bit 21, which the ring keeps as they came; rows of 32-bit floats are coded as the gateway codes
    // them (gw_core.cpp, bin_append_centi_db), so that both forms of the same levels leave the same ring.
    {
        const sgRows16 = codes => {  // one row of the given codes in every bin but bin 100, which holds the next
            const b = new ArrayBuffer(56 + 4 + 2 * bins), v = new DataView(b);
            v.setUint32(0, 3, true); v.setUint32(4, 1, true); v.setUint32(8, bins, true);
            v.setUint32(12, 1 << 21, true);
            v.setFloat64(16, 0, true); v.setFloat64(24, 48000 / 2048, true); v.setUint32(32, 1, true);
            v.setUint32(36, 0, true); v.setFloat64(40, 512 / 48000, true); v.setFloat64(48, 1.0, true);
            const r = new Int16Array(b, 60, bins);
            r.fill(codes[0]);
            r[100] = codes[1];
            return b;
        };
        const newest = () => (sg.head - 1 + sg.cap) % sg.cap;
        check("16-bit levels: the ring holds 16-bit integers (1 = Int16Array)",
              run("sg.rows instanceof Int16Array") ? 1 : 0, 1, 0);
        run("sgAddRows")(sgRows16([-12000, -1234]));
        const n0 = newest() * bins;
        check("  a row of codes kept as it came: -12000 and, at bin 100, -1234 (1 = yes)",
              sg.rows[n0] === -12000 && sg.rows[n0 + 100] === -1234 ? 1 : 0, 1, 0);
        check("  its largest level in dB for linear Auto, -12.34 dBFS", sg.rowMax[newest()], -12.34, 1e-5);
        const codeOf = level => {  // the code that a row of 32-bit floats leaves in the ring at bin 100
            run("sgAddRows")(sgRows([level]));
            return sg.rows[newest() * bins + 100];
        };
        const got = [-12.344, -12.346, -12.345, 0.006, NaN, -400, 400].map(codeOf).join(" ");
        check("  floats coded as the gateway codes them: -12.344, -12.346, -12.345, 0.006, NaN, -400 and 400 dB " +
              "(1 = -1234 -1235 -1235 1 -32768 -32768 32767)",
              got === "-1234 -1235 -1235 1 -32768 -32768 32767" ? 1 : 0, 1, 0);
        run("sgAddRows")(sgRows([-12.34]));
        const fromFloat = Array.from(sg.rows.subarray(newest() * bins, (newest() + 1) * bins));
        run("sgAddRows")(sgRows16([-12000, -1234]));
        const fromCodes = Array.from(sg.rows.subarray(newest() * bins, (newest() + 1) * bins));
        check("  a row of floats and the same row of codes leave the same ring row (bins that differ)",
              fromFloat.reduce((n, q, i) => n + (q !== fromCodes[i] ? 1 : 0), 0), 0, 0);
        // Check the actual tables selected by linear Auto and a switch back to the dB scale too.
        run("requestDraw('spectrogram')");
        check("  the 2D table of every code's colour, linear scale (codes whose colour differs from the rule's)",
              sg.scale.lin ? tableBad(sg.scale, elements["sg-cmap"].value) : -1, 0, 0);
        elements["sg-laxis"].value = "db";
        fire("sg-laxis");
        run("requestDraw('spectrogram')");
        check("  the 2D table of every code's colour, dB scale (codes whose colour differs from the rule's)",
              !sg.scale.lin ? tableBad(sg.scale, elements["sg-cmap"].value) : -1, 0, 0);
        elements["sg-laxis"].value = "lin";
        fire("sg-laxis");
    }
    elements["sg-laxis"].value = before.laxis;
    fire("sg-laxis");
    elements["sg-top-lin"].value = before.top;
    fire("sg-top-lin");
    elements["sg-history"].value = "5";
    fire("sg-history");
}
// A gap from the rows' times (framework_plan.md, Section 186.6, the way G3): a message whose first row comes more than
// half a row after the time that follows on from the newest row gets its first row flagged, in the message too, with
// the gap's length for the cursor's readout; after a reset, after a break inside the last message, or with a time that
// goes back, nothing is marked.
{
    const ri = 512 / 48000;
    const sgTimed = (t0, n, inner = -1) => {  // n rows at -120 dBFS from time t0; row `inner` flagged by the gateway
        const pd = (4 - n % 4) % 4;
        const b = new ArrayBuffer(56 + n + pd + 4 * n * bins), v = new DataView(b);
        v.setUint32(0, 3, true); v.setUint32(4, 1, true); v.setUint32(8, bins, true); v.setUint32(12, 0, true);
        v.setFloat64(16, 0, true); v.setFloat64(24, 48000 / 2048, true); v.setUint32(32, n, true);
        v.setUint32(36, 0, true); v.setFloat64(40, ri, true); v.setFloat64(48, t0, true);
        if (inner >= 0) new Uint8Array(b, 56, n)[inner] = 1;
        new Float32Array(b, 56 + n + pd, n * bins).fill(-120);
        return b;
    };
    elements["sg-history"].value = "10";
    fire("sg-history");  // a new length: the ring empty, the newest row's time not known
    const slotOf = k => (sg.head - 1 - k + sg.cap) % sg.cap;  // k rows older than the newest
    const add = run("sgAddRows");
    add(sgTimed(10.0, 3));
    check("G3: the first message after a reset: its first row not flagged", sg.flags[slotOf(2)] & 1, 0, 0);
    add(sgTimed(10.0 + 3 * ri, 2));
    check("G3: a message that follows on: its first row not flagged", sg.flags[slotOf(1)] & 1, 0, 0);
    const late = sgTimed(10.0 + 5 * ri + 12.5, 2);
    add(late);
    check("G3: 12.5 s later than the time that follows on: its first row flagged", sg.flags[slotOf(1)] & 1, 1, 0);
    check("  the gap's length kept (s)", sg.gaps[slotOf(1)], 12.5, 1e-4);
    check("  the flag set in the message itself, which the 3D window takes", new Uint8Array(late, 56, 2)[0] & 1, 1, 0);
    check("  its second row neither flagged nor given a gap (1 = yes)",
          !(sg.flags[slotOf(0)] & 1) && Number.isNaN(sg.gaps[slotOf(0)]) ? 1 : 0, 1, 0);
    add(sgTimed(10.0 + 7 * ri + 12.5, 3, 1));  // follows on; the gateway flags its second row
    check("G3: a break inside a message: flagged as sent, of no known length (1 = yes)",
          (sg.flags[slotOf(1)] & 1) && Number.isNaN(sg.gaps[slotOf(1)]) ? 1 : 0, 1, 0);
    check("  its first row, which follows on, not flagged", sg.flags[slotOf(2)] & 1, 0, 0);
    check("  the time the next message follows on from no longer known (1 = NaN)", Number.isNaN(sg.lastT) ? 1 : 0, 1, 0);
    add(sgTimed(40.0, 1));
    check("G3: the next message, 17 s on, marks nothing: its time taken as it comes", sg.flags[slotOf(0)] & 1, 0, 0);
    add(sgTimed(2.0, 1));
    check("G3: a time that goes back (a new stream, which the gateway flags) marks nothing", sg.flags[slotOf(0)] & 1, 0, 0);
    // the cursor's readout: the late message's first row lies 6 rows before the newest (1 + 3 + 1 + 1), the break
    // inside a message 3 rows before it; 938 rows over 1000 pixels reach 4 rows, over 100000 pixels 1 row
    const near = (k, px) => run("sgGapNear")((k + 0.5) * ri, sg.cap * ri, px);
    const onGap = near(6, 1000), onBreak = near(3, 1000), apart = near(9, 100000);
    check(`G3 readout on the row after the gap ("${onGap}"; 1 = gap 12.5 s)`,
          /^gap .*>12\.5<\/span> s$/.test(onGap) ? 1 : 0, 1, 0);
    check(`G3 readout on the break inside a message ("${onBreak}"; 1 = break)`, onBreak === "break" ? 1 : 0, 1, 0);
    check(`G3 readout three rows from the gap, reaching one row ("${apart}"; 1 = nothing)`, apart === "" ? 1 : 0, 1, 0);
    check(`G3 readout three rows from the gap, reaching four ("${near(9, 1000)}"; 1 = gap 12.5 s)`,
          /^gap .*>12\.5<\/span> s$/.test(near(9, 1000)) ? 1 : 0, 1, 0);
    elements["sg-history"].value = "5";
    fire("sg-history");
}
check("spectrogram channel button: enabled with 2 channels and shows Ch 1 (1 = yes)",
      !elements["sg-chan-btn"].disabled && elements["sg-chan-btn"].textContent === "Ch 1" ? 1 : 0, 1, 0);
fire("sg-chan-btn");
let sgm = sent.filter(m => m.type === "spectrogram").pop();
check("spectrogram channel button click: switches to Ch 2 and sends channel 1 (1 = yes)",
      elements["sg-chan"].value === "1" && elements["sg-chan-btn"].textContent === "Ch 2" && sgm && sgm.channel === 1 ? 1 : 0, 1, 0);
fire("sg-chan-btn");
sgm = sent.filter(m => m.type === "spectrogram").pop();
check("spectrogram channel button second click: wraps to Ch 1 and sends channel 0 (1 = yes)",
      elements["sg-chan"].value === "0" && elements["sg-chan-btn"].textContent === "Ch 1" && sgm && sgm.channel === 0 ? 1 : 0, 1, 0);
fire("scope-single");
fire("scope-run");  // its label is Stop while the scope runs
elements["scope-run"].textContent = "Run scope";
fire("scope-run");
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
// Minimize of the maximized panel restores the layout first (the user's report: only that panel was left, folded)
run("setMaximized('spectrum')");
run("setMinimized('spectrum', true)");
check("minimize of the maximized spectrum: nothing maximized any more, the spectrum minimized (1 = yes)",
      !selected[".plots"].classList.contains("maximized") && !elements["spectrum-panel"].classList.contains("maxed") &&
      elements["spectrum-panel"].classList.contains("minimized") && run("maxed") === null ? 1 : 0, 1, 0);
run("setMinimized('spectrum', false)");
check("  restored again: the spectrum shown, not maximized (1 = yes)",
      !elements["spectrum-panel"].classList.contains("minimized") && run("maxed") === null ? 1 : 0, 1, 0);
elements["show-spectrogram"].checked = true;
fire("show-spectrogram");
deliver(buf);  // rows again, so that the spectrogram holds history
run("setOpen('spectrogram', false)");
check("closing the spectrogram with history asks first (prompts)", confirms.length, 1, 0);
check("then it tells the gateway (1 = spectrogram off)",
      sent.filter(m => m.type === "views").pop().spectrogram === false ? 1 : 0, 1, 0);

// The engine's trigger types: their fields, and what the scope message carries.
elements.ttype.value = "window";
fire("ttype");
check("window trigger: its low and high fields shown, the level hidden (1 = yes)",
      !elements.twlow.hidden && !elements.twhigh.hidden && elements.tlevel.hidden ? 1 : 0, 1, 0);
let scm = sent.filter(m => m.type === "scope").pop();
check("window trigger: message carries the type and the window (1 = yes)",
      scm.trigger === "window" && scm.low === -0.5 && scm.high === 0.5 && scm.window_when === "exit" ? 1 : 0, 1, 0);
elements.ttype.value = "pulse";
elements.tpmin.value = "1.5";
fire("ttype");
scm = sent.filter(m => m.type === "scope").pop();
check("pulse trigger: minimum width sent in seconds (1.5 ms)", scm.width_min, 0.0015, 1e-12);
elements.ttype.value = "generator";
fire("ttype");
elements.tdelta.value = "123";
fire("tdelta");
scm = sent.filter(m => m.type === "scope").pop();
check("generator trigger: offset sent (frames)", scm.delta, 123, 0);
check("the offset edit goes alone (no other scope settings in it)", Object.keys(scm).length, 2, 0);
fire("tlevel");
check("other scope messages carry no offset (1 = none)", "delta" in sent.filter(m => m.type === "scope").pop() ? 0 : 1, 1, 0);
check("generator trigger: the channel field hidden (1 = yes)", elements.tchan.hidden ? 1 : 0, 1, 0);

// Spectrum overlap and the measurement settings.
elements.overlap.value = "0.75";
fire("overlap");
check("spectrum message carries the overlap", sent.filter(m => m.type === "spectrum").pop().overlap, 0.75, 0);
elements["m-fhi"].value = "10000";
fire("m-fhi");
const mm = sent.filter(m => m.type === "measure").pop();
check("measurement band sent (upper edge, Hz)", mm.f_hi, 10000, 0);

// Measurements of a readout appear in the two tables.
deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
    complete: false, hold: false, data_seconds: 0.4, run_state: "running", source: "engine",
    measurements: {waveform: [{mean: 0.001, rms: 0.0707, ac_rms: 0.0707, max: 0.1, min: -0.1, pp: 0.2, crest: 1.414,
                               rms_dbfs: -20.0, freq_hz: 1000.02}],
                   spectrum: [{f1_hz: 1000.0, level_dbfs: -20.0, harmonics: [{n: 2, freq_hz: 2000, dbc: -61.3}],
                               thd_pct: 0.086, thd_db: -61.3, thdn_pct: 0.1, thdn_db: -60, sinad_db: 60, snr_db: 75,
                               enob: 9.4, noise_dbfs: -95, noise_density_db: -138, band_hz: [20, 10000]}]}}));
check("waveform table shows the frequency (1 = yes)", elements["m-wave"].innerHTML.includes("1000.02") ? 1 : 0, 1, 0);
check("spectrum table shows the THD and H2 (1 = yes)",
      elements["m-spec"].innerHTML.includes("0.0860") && elements["m-spec"].innerHTML.includes("-61.3") ? 1 : 0, 1, 0);
// MAIN-6: a row per harmonic up to the Harmonics setting (9: the 2nd to the 10th), whatever the readout reports
const harmRows = () => [...elements["m-spec"].innerHTML.matchAll(/<td class="mt-label">Harmonic (\d+) \(dBc\)<\/td>/g)]
    .map(x => +x[1]);
check(`MAIN-6: harmonic rows 2 to 10 for the setting of 9, the 2nd reported, the others "-" (rows ${harmRows().join(", ")})`,
      harmRows().join() === "2,3,4,5,6,7,8,9,10" &&
      /<td class="mt-label">Harmonic 3 \(dBc\)<\/td><td class="num"><span class="mt-n">-<\/span><\/td>/
          .test(elements["m-spec"].innerHTML) ? 1 : 0, 1, 0);
check("measurement source named (1 = engine)", /engine/i.test(elements["m-source"].textContent) ? 1 : 0, 1, 0);
check(`MAIN-14: a band other than the one set (20 to 10000 Hz, not 20000) is named ("${elements["m-source"].textContent}"; 1 = yes)`,
      elements["m-source"].textContent === "By the engine; band 20.0 to 10000.0 Hz" ? 1 : 0, 1, 0);
check("no intermodulation or dynamic-range rows for a single tone (1 = none)",
      !elements["m-spec"].innerHTML.includes("IMD method") &&
      !elements["m-spec"].innerHTML.includes("Dynamic range") ? 1 : 0, 1, 0);

// Two tones: the intermodulation rows; a tone at -60 dBFS: the dynamic range.
deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
    complete: false, hold: false, data_seconds: 0.4, run_state: "running", source: "engine",
    measurements: {waveform: [],
                   spectrum: [{f1_hz: 60.0, level_dbfs: -60.0, harmonics: [], thd_pct: 0.01, thd_db: -80,
                               thdn_pct: 1, thdn_db: -40, sinad_db: 40, snr_db: 41, enob: 16, noise_dbfs: -101,
                               noise_density_db: -144, noise_a_dbfs: -103.2, snr_a_db: 43.2,
                               dynamic_range_db: 100.0, dynamic_range_a_db: 102.3, band_hz: [20, 20000],
                               intermod: {method: "modulation", f_low_hz: 60, f_high_hz: 7000, level_low_dbfs: -60,
                                          level_high_dbfs: -72, imd_pct: 0.0590, imd_db: -64.6, d2_pct: 0.0566,
                                          d3_pct: 0.0170, products: []}}]}}));
check("intermodulation rows: method, tones and IMD shown (1 = yes)",
      /<td class="mt-label">IMD method<\/td><td class="num" title="Modulation \(SMPTE, DIN\)"><span class="mt-n">SMPTE\/DIN<\/span>/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">Tone 1 \(Hz\)<\/td><td class="num"[^>]*><span class="mt-n">60.0<\/span>/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">Tone 2 \(Hz\)<\/td><td class="num"[^>]*><span class="mt-n">7000.0<\/span>/
          .test(elements["m-spec"].innerHTML) && elements["m-spec"].innerHTML.includes("0.0590") ? 1 : 0,
      1, 0);
check("dynamic range and A-weighted noise shown (1 = yes)",
      elements["m-spec"].innerHTML.includes("100.0") && elements["m-spec"].innerHTML.includes("102.3") &&
      elements["m-spec"].innerHTML.includes("-103.2") ? 1 : 0, 1, 0);
check(`MAIN-6: no harmonic reported, the harmonic rows stay, 2 to 10 (rows ${harmRows().join(", ")})`,
      harmRows().join() === "2,3,4,5,6,7,8,9,10" ? 1 : 0, 1, 0);
check(`MAIN-14: the band as set, 20 to 20000 Hz, is not repeated ("${elements["m-source"].textContent}"; 1 = yes)`,
      elements["m-source"].textContent === "By the engine" &&
      elements["m-source"].title === "By the engine; band 20.0 to 20000.0 Hz" ? 1 : 0, 1, 0);

// The J-test reading (interfaces.md, Section 18.1): opt-in, the pattern asked for but not enforced.
console.log("J-test reading");
elements["m-jtest"].value = "24";
fire("m-jtest");
const jm = sent.filter(m => m.type === "measure").pop();
check("J-test on: the measure message carries jtest 24 and the margin 10 dB (1 = yes)",
      jm.jtest === 24 && jm.jtest_margin_db === 10 ? 1 : 0, 1, 0);
check("J-test on: Floor margin and Set for the J-test shown (1 = yes)",
      !elements["m-jmargin"].hidden && !elements["m-jset"].hidden ? 1 : 0, 1, 0);
const jtState = (sources, output) => Object.assign(JSON.parse(JSON.stringify(state0)),
    {measure: {f_lo: 20, f_hi: 20000, harmonics: 9, jtest: 24, jtest_margin_db: 10}},
    sources ? {sources} : {}, output ? {output} : {});
deliver(JSON.stringify(jtState()));
const jmsg = elements["m-jtest-msg"];
check(`no J-test source: the message asks for the pattern, as a warning ("${jmsg.textContent}"; 1 = yes)`,
      !jmsg.hidden && jmsg.textContent.startsWith("Load the J-test pattern") && /preset J-test, 24 bit/.test(jmsg.textContent) &&
      /status-warning/.test(jmsg.className) ? 1 : 0, 1, 0);
check(`the settings' summary names the J-test ("${elements["m-sum"].textContent}"; 1 = yes)`,
      elements["m-sum"].textContent.endsWith(", J-test 24 bit") ? 1 : 0, 1, 0);
const jtSources = state0.sources.map((x, k) => k === 0 ? Object.assign({}, x, {kind: "table", table_source: "preset",
    table_name: "jtest24", on: true, playing: true}) : Object.assign({}, x, {on: false, playing: false}));
deliver(JSON.stringify(jtState(jtSources)));
check(`source 1 plays it on a shared output: named, the mixer warned of ("${jmsg.textContent}"; 1 = yes)`,
      jmsg.textContent === "Source 1 plays the 24-bit J-test pattern; a shared output: the mixer changes the words." &&
      /status-warning/.test(jmsg.className) ? 1 : 0, 1, 0);
deliver(JSON.stringify(jtState(jtSources, Object.assign(stream("output"), {share_mode: "exclusive", format: "int24"}))));
check(`source 1 plays it on an exclusive 24-bit output: named, no warning ("${jmsg.textContent}"; 1 = yes)`,
      jmsg.textContent === "Source 1 plays the 24-bit J-test pattern." && !/status-warning/.test(jmsg.className) ? 1 : 0,
      1, 0);
const jLines = [1, 3, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61].map(k => ({k, freq_hz: k * 250,
    dbc: k < 35 ? -139.5 : -150.2, expected_dbc: -171.9, floor_dbc: -150.4, above: k < 35, jitter_lo_s: k < 35 ? 0 : null,
    jitter_hi_s: 2.0e-12}));
const jtReadout = jt => JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4,
    target: 0, complete: false, hold: false, data_seconds: 0.4, run_state: "running", source: "engine",
    measurements: {waveform: [], spectrum: [{f1_hz: 12000, level_dbfs: -3.01, harmonics: [], thd_pct: 0, thd_db: null,
        thdn_pct: 0.001, thdn_db: -100, sinad_db: 100, snr_db: 110, enob: 16, noise_dbfs: -120, noise_density_db: -163,
        band_hz: [20, 20000], jtest: jt}]}});
deliver(jtReadout({bits: 24, margin_db: 10, tone_hz: 12000, tone_dbfs: -3.01, rate_hz: 48000, lines: jLines,
                   jitter_s: 0, bound_s: 2.0e-12}));
const spec = () => elements["m-spec"].innerHTML;
const lineRows = () => [...spec().matchAll(/<td class="mt-label">J-test line k = (\d+) \(dBc\)<\/td>/g)].map(x => +x[1]);
check(`the J-test rows: the tone, the jitter 0.00 ps, 2 lines above the floor, the 16 lines (lines ${lineRows().join(", ")}; 1 = yes)`,
      /<td class="mt-label">J-test tone \(Hz\)<\/td><td class="num"[^>]*><span class="mt-n">12000.00<\/span>/.test(spec()) &&
      /<td class="mt-label">J-test jitter, at least \(ps\)<\/td><td class="num"[^>]*><span class="mt-n">0.00<\/span>/.test(spec()) &&
      /<td class="mt-label">J-test lines above the floor<\/td><td class="num"[^>]*><span class="mt-n">2<\/span>/.test(spec()) &&
      lineRows().length === 16 && /within the floor/.test(spec()) ? 1 : 0, 1, 0);
// the marks on the spectrum: one triangle per line, filled where the line counts, its tip at the expected level
const markRec = {fills: 0, strokes: 0, path: [], tips: []};
const markCtx = {beginPath() { markRec.path = []; }, moveTo(x, y) { markRec.path.push([x, y]); },
                 lineTo(x, y) { markRec.path.push([x, y]); }, closePath() {},
                 fill() { markRec.fills++; markRec.tips.push(markRec.path[2]); },
                 stroke() { markRec.strokes++; markRec.tips.push(markRec.path[2]); }};
sandbox.__markP = {m: {l: 0, t: 0}, ph: 1000, ctx: markCtx};
run("drawJtestMarks(__markP, {fmin: 20, fmax: 24000}, f => f / 24, ch => db => -db)");
const tip47 = markRec.tips[8];  // the ninth line, k = 47, at 47 x 250 Hz
check(`the marks: 2 filled and 14 open triangles, line 47's tip at 11750 Hz and -(-3.01 - 171.9) (${markRec.fills} filled, ${markRec.strokes} open, tip ${tip47}; 1 = yes)`,
      markRec.fills === 2 && markRec.strokes === 14 && Math.abs(tip47[0] - 11750 / 24) < 1e-9 &&
      Math.abs(tip47[1] - 174.91) < 1e-9 ? 1 : 0, 1, 0);
deliver(jtReadout({bits: 24, margin_db: 10, tone_hz: 12000, tone_dbfs: -3.01, rate_hz: 48000,
                   lines: jLines.map(l => Object.assign({}, l, {above: false, jitter_lo_s: null})), jitter_s: null,
                   bound_s: 2.5e-12}));
check("no line counts: the jitter row reads < and the bound, 2.5 ps, escaped in the HTML (1 = yes)",
      /<td class="mt-label">J-test jitter, at least \(ps\)<\/td><td class="num"[^>]*><span class="mt-n">&lt; 2.5<\/span>/
          .test(spec()) ? 1 : 0, 1, 0);
fire("m-jset");
const js = sent.filter(m => m.type === "spectrum").pop();
check(`Set for the J-test: 65536 points, the 7-term Blackman-Harris window, a linear average until stopped (${js.nfft}, ${js.window}, ${js.average}:${js.length_by}; 1 = yes)`,
      js.nfft === 65536 && js.window === "blackmanharris7" && js.average === "linear" && js.length_by === "unbounded" ? 1 : 0,
      1, 0);
elements["m-jtest"].value = "0";
fire("m-jtest");
check("J-test off: the measure message carries jtest 0, Floor margin hidden (1 = yes)",
      sent.filter(m => m.type === "measure").pop().jtest === 0 && elements["m-jmargin"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify(state0));
deliver(jtReadout(null));
check("J-test off in the state: the message hidden, no J-test rows (1 = yes)",
      jmsg.hidden && !spec().includes("J-test") ? 1 : 0, 1, 0);
check("J-test off: no marks kept for the spectrum (1 = none)", run("jtestMarks") === null ? 1 : 0, 1, 0);

// Signal sources: their fields and messages.
elements["src-kind"].value = "sweep";
fire("src-kind");
check("sweep: its length and fade fields shown, the duty hidden (1 = yes)",
      !elements["src-length"].hidden && !elements["src-fade"].hidden && elements["src-duty"].hidden ? 1 : 0, 1, 0);
elements["src-freq"].value = "200";
elements["src-freq2"].value = "5000";
fire("src-start");
let srcm = sent.filter(m => m.type === "source").pop();
check("start: source message with kind, frequencies and on (1 = yes)",
      srcm && srcm.kind === "sweep" && srcm.freq === 200 && srcm.freq2 === 5000 && srcm.on === true ? 1 : 0, 1, 0);
elements["src-kind"].value = "multitone";
elements["src-tones"].value = "700, 2100 3500";
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("multitone: three tones parsed from the field", srcm.tones.length, 3, 0);
// plan Section 123: each tone's share of the level, the peak of the tones' sum (Eq. 488)
const sumPeakDb = tones => 20 * Math.log10(tones.reduce((a, t) => a + 10 ** (t[1] / 20), 0));
check("multitone: the tones' sum peaks at the level (dBFS)", sumPeakDb(srcm.tones), srcm.level_db, 1e-9);
check("  levels not typed for the third tone: equal to the others (dB)", srcm.tones[2][1] - srcm.tones[0][1], 0,
      1e-12);
check("  a custom signal: no name sent (1 = empty)", srcm.signal === "" ? 1 : 0, 1, 0);
elements["src-signal"].value = "smpte";
fire("src-signal");
check("SMPTE picked: its tones and levels in the fields (1 = 60 7000, 0 -12.04)",
      elements["src-tones"].value === "60 7000" && elements["src-tone-db"].value === "0 -12.04" ? 1 : 0, 1, 0);
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("SMPTE sent with its name (1 = yes)", srcm.signal === "smpte" ? 1 : 0, 1, 0);
check("  the 60 Hz tone 4/5 of the peak (dB re the level)", srcm.tones[0][1] - srcm.level_db, 20 * Math.log10(0.8),
      1e-9);
check("  the 7 kHz tone 1/5 of it (dB re the level)", srcm.tones[1][1] - srcm.level_db, 20 * Math.log10(0.2), 1e-9);
elements["src-tones"].value = "60 7001";
fire("src-tones");
check("another tone typed: the list back to Custom (1 = yes)", elements["src-signal"].value === "" ? 1 : 0, 1, 0);
elements["src-tones"].value = "60 7000";
fire("src-tones");
check("  the signal's tones again: the list on SMPTE (1 = yes)", elements["src-signal"].value === "smpte" ? 1 : 0,
      1, 0);
elements["src-signal"].value = "";
elements["src-tones"].value = "700, 2100 3500";
// plan Section 126.7: the duty's ends refused with their reason, and a square set by its pulse width
elements["src-kind"].value = "wave";
fire("src-kind");
elements["src-shape"].value = "0";
elements["src-freq"].value = "1000";
const srcSets = () => sent.filter(m => m.type === "source").length;
check("the main page's duty takes 0 to 100 as the Generator page's (1 = yes)",
      /id="src-duty"[^>]*min="0" max="100"/.test(html) ? 1 : 0, 1, 0);
for (const v of ["0", "100"]) {
    elements["src-duty"].value = v;
    const n0 = srcSets();
    fire("src-start");
    check(`duty ${v} %: refused with its reason, nothing sent (1 = yes)`,
          srcSets() === n0 && elements["src-msg"].textContent.includes("between 0 and 100 %") ? 1 : 0, 1, 0);
}
elements["src-duty"].value = "0.0208";
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("duty 0.0208 %, below the old floor of 1 %: sent", srcm.duty, 0.000208, 1e-12);
elements["src-pwidth"].value = "10";
elements["src-punit"].value = "us";
fire("src-pwidth");
check("a width of 10 us at 1000 Hz: the duty field shows 1 % and takes no typing (1 = yes)",
      elements["src-duty"].value === "1" && elements["src-duty"].disabled === true ? 1 : 0, 1, 0);
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("  sent with its width and unit (1 = 10 us)", srcm.pulse_width === 10 && srcm.pulse_unit === "us" ? 1 : 0, 1, 0);
elements["src-pwidth"].value = "2000";
let n1 = srcSets();
fire("src-start");
check("2000 us at 1000 Hz, a period of 1 ms: refused, nothing sent (1 = yes)",
      srcSets() === n1 && elements["src-msg"].textContent.includes("shorter than the period") ? 1 : 0, 1, 0);
elements["src-shape"].value = "1";
fire("src-shape");
check("a triangle: the width's fields disabled, the duty typed again (1 = yes)",
      elements["src-pwidth"].disabled === true && elements["src-punit"].disabled === true &&
      elements["src-duty"].disabled === false ? 1 : 0, 1, 0);
elements["src-pwidth"].value = "";
elements["src-shape"].value = "0";
fire("src-shape");
elements["src-duty"].value = "50";
elements["src-kind"].value = "multitone";
fire("src-kind");
elements["src-slot"].value = "2";  // source 3 plays in the state: its one button stops it
fire("src-slot");
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("stop: source off message (1 = yes)", srcm.on === false ? 1 : 0, 1, 0);
check("state: the playing source listed (1 = yes)", elements["src-state"].textContent.includes("Source 3") ? 1 : 0, 1, 0);

// Section 9.1: nothing of the trigger in free-running mode; a folded box's summary states what is in force.
elements.tmode.value = "free";
fire("tmode");
check("free running: the trigger type and the generator's fields hidden (1 = yes)",
      elements.ttype.hidden && elements.tdelta.hidden && elements.tpos.hidden ? 1 : 0, 1, 0);
elements.tmode.value = "auto";
fire("tmode");
check("auto again: the trigger type shown (1 = yes)", elements.ttype.hidden ? 0 : 1, 1, 0);
check("measurement box summary names the band (1 = yes)", elements["m-sum"].textContent.includes("20000") ? 1 : 0, 1, 0);
check("bursts box summary says off (1 = yes)", elements["src-bursts-sum"].textContent === "Bursts: off" ? 1 : 0, 1, 0);

// ---- Windows' processing of the input (interfaces.md Section 17.3) --------------------------------------------------
const baseState = JSON.parse(JSON.stringify(state0));
const withProcessing = proc => { const m = JSON.parse(JSON.stringify(baseState)); m.input.processing = proc; return m; };
const proc = {raw_supported: true, raw_active: false, effects_known: true, effects_on: ["noise suppression"],
              effects_fixed: ["noise suppression"], switched_off: [], sysfx: "not set", sysfx_changed: false,
              mode: "default"};
check("a state without processing hides the warning (1 = hidden)", elements["proc-warning"].hidden ? 1 : 0, 1, 0);
elements["proc-fold"].open = false;  // the user folds it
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
check("the mode dropdown shows the raw input (1 = yes)", elements["in-mode"].value === "raw" ? 1 : 0, 1, 0);
check(`the folded panel and the line name the mode as the list does, Shared, raw (MAIN-19; "${
      elements["proc-summary"].textContent}", "${elements["proc-line"].textContent}"; 1 = yes)`,
      / \u2014 Shared, raw$/.test(elements["proc-summary"].textContent) &&
      elements["proc-line"].textContent.startsWith("Mode: Shared, raw. ") ? 1 : 0, 1, 0);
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
check("the mode dropdown shows exclusive (1 = yes)", elements["in-mode"].value === "exclusive" ? 1 : 0, 1, 0);
check(`the folded panel, the line and the Engine panel name the mode Exclusive (MAIN-19; "${
      elements["proc-summary"].textContent}"; 1 = yes)`,
      / \u2014 Exclusive$/.test(elements["proc-summary"].textContent) &&
      elements["proc-line"].textContent.startsWith("Mode: Exclusive. ") &&
      elements.engine.innerHTML.includes("; mode: Exclusive; ") ? 1 : 0, 1, 0);

// The device dropdowns (Section 17.6).
const devState = withProcessing(proc);
devState.devices = {refreshes: 1,
    inputs: [{direction: "input", id: "{in-1}", name: "Mic A", default: true, rate: 48000, channels: 2, format: "float32",
              exclusive: true, in_use: false},
             {direction: "input", id: "{in-2}", name: "Mic B", default: false, rate: 96000, channels: 2,
              format: "int24", exclusive: false, in_use: true}],
    outputs: [{direction: "output", id: "{out-1}", name: "Speakers", default: true, rate: 48000, channels: 2,
               format: "float32", exclusive: true, in_use: true}]};
deliver(JSON.stringify(devState));
check("input devices listed", elements["in-device"].options.length, 2, 0);
check("the input in use selected (1 = yes)", elements["in-device"].value === "{in-2}" ? 1 : 0, 1, 0);
check("exclusive not offered for a device without exclusive formats (1 = disabled)",
      elements["in-mode"].options.find(o => o.value === "exclusive").disabled ? 1 : 0, 1, 0);
// Reopening the input restarts the average and the spectrogram: the page asks first while either holds something
// (usability review 5.3); a No sends nothing and a Yes sends the device with the mode.
run("lastSegments = 12");
elements["in-device"].value = "{in-1}";
const nIn = confirms.length, nInSent = sent.length;
fire("in-device");
check("reopening the input during an average asks first (prompts)", confirms.length - nIn, 1, 0);
check("the question names the average (1 = yes)", confirms[confirms.length - 1].includes("12 FFT frames") ? 1 : 0, 1, 0);
check("a declined reopening sends nothing (messages)", sent.length - nInSent, 0, 0);
sandbox.confirm = text => { confirms.push(text); return true; };
elements["in-device"].value = "{in-1}";
fire("in-device");
let im = sent.filter(m => m.type === "input").pop();
check("choosing an input sends its identifier with the mode (1 = yes)",
      im.device === "{in-1}" && im.action === "default" ? 1 : 0, 1, 0);
check("the output panel shown (1 = yes)", elements["out-panel"].hidden ? 0 : 1, 1, 0);
sandbox.confirm = text => { confirms.push(text); return true; };
const playState = JSON.parse(JSON.stringify(devState));
playState.tone.on = true;
deliver(JSON.stringify(playState));
const nc = confirms.length, ns = sent.length;
elements["out-mode"].value = "exclusive";
fire("out-mode");
const om = sent.filter(m => m.type === "output").pop();
check("changing the output while a tone plays asks first (prompts)", confirms.length - nc, 1, 0);
check("then sends the output request (1 = yes)", om && om.mode === "exclusive" && om.device === "{out-1}" ? 1 : 0, 1, 0);
fire("dev-refresh");
check("refresh asks for the device list (1 = yes)", sent.filter(m => m.type === "devices").pop().action === "refresh" ? 1 : 0,
      1, 0);

// ---- the Input and Output panels on Linux (interfaces.md, Section 27; ui_audit.md, MAIN-18) ---------------------------
// PipeWire's "default" in shared mode, the cards ("hw:CARD=…") with mix rate 0 in exclusive mode only; no processing.
const linuxProc = {raw_supported: false, raw_active: false, effects_known: false, effects_on: [], effects_fixed: [],
                   switched_off: [], sysfx: "not set", sysfx_changed: false, mode: "default"};
const linuxDevices = dir => [
    {direction: dir, id: "default", name: `Default ${dir} (PipeWire)`, default: true, rate: 48000, channels: 2,
     format: "float32", exclusive: false, in_use: true},
    {direction: dir, id: "hw:CARD=PCH,DEV=0", name: "HDA Intel PCH, ALC283 Analog", default: false, rate: 0, channels: 0,
     format: "unknown", exclusive: true, in_use: false}];
const linuxState = cardIn => {
    const m = withProcessing(linuxProc);
    m.platform = "linux";
    m.devices = {refreshes: 3, inputs: linuxDevices("input"), outputs: linuxDevices("output")};
    m.input.device = cardIn ? "HDA Intel PCH, ALC283 Analog" : "Default input (PipeWire)";
    m.input.device_id = cardIn ? "hw:CARD=PCH,DEV=0" : "default";
    m.input.share_mode = cardIn ? "exclusive" : "shared";
    m.devices.inputs[0].in_use = !cardIn;
    m.devices.inputs[1].in_use = cardIn;
    m.output.device = "Default output (PipeWire)";
    return m;
};
const modeOption = (id, value) => elements[id].options.find(o => o.value === value);
const lastInput = () => sent.filter(m => m.type === "input").pop();
deliver(JSON.stringify(linuxState(false)));
check(`Linux, shared: the processing line names PipeWire, not Windows (1 = yes; "${elements["proc-line"].textContent}")`,
      elements["proc-line"].textContent.includes("PipeWire") && !elements["proc-line"].textContent.includes("Windows") ? 1 : 0,
      1, 0);
check("Linux: the input's raw choice is hidden (1 = hidden)", modeOption("in-mode", "raw").hidden ? 1 : 0, 1, 0);
check("Linux: the shared choices read 'Shared', their titles naming PipeWire (MAIN-19; 1 = yes)",
      modeOption("in-mode", "default").text === "Shared" && /PipeWire/.test(modeOption("in-mode", "default").title) &&
      modeOption("out-mode", "shared").text === "Shared" && /PipeWire/.test(modeOption("out-mode", "shared").title) ?
      1 : 0, 1, 0);
check("Linux: the exclusive choices read 'Exclusive', their titles naming the card (MAIN-19; 1 = yes)",
      modeOption("in-mode", "exclusive").text === "Exclusive" && /card/.test(modeOption("in-mode", "exclusive").title) &&
      modeOption("out-mode", "exclusive").text === "Exclusive" &&
      /card/.test(modeOption("out-mode", "exclusive").title) ? 1 : 0, 1, 0);
check("Linux: exclusive is offered while a card accepts it, with PipeWire's default in use (1 = enabled)",
      modeOption("in-mode", "exclusive").disabled ? 0 : 1, 1, 0);
check("Linux: the mode shows shared (1 = yes)", elements["in-mode"].value === "default" ? 1 : 0, 1, 0);
elements["in-device"].value = "hw:CARD=PCH,DEV=0";
fire("in-device");
check("Linux: choosing a card sends it in exclusive mode (1 = yes)",
      lastInput().action === "exclusive" && lastInput().device === "hw:CARD=PCH,DEV=0" ? 1 : 0, 1, 0);
elements["in-mode"].value = "exclusive";
fire("in-mode");
check("Linux: Exclusive from the mode list sends the card, not 'default' (1 = yes)",
      lastInput().action === "exclusive" && lastInput().device === "hw:CARD=PCH,DEV=0" ? 1 : 0, 1, 0);
deliver(JSON.stringify(linuxState(true)));
check(`Linux, exclusive: the processing line names the card, not Windows (1 = yes; "${elements["proc-line"].textContent}")`,
      elements["proc-line"].textContent.includes("card") && !elements["proc-line"].textContent.includes("Windows") ? 1 : 0,
      1, 0);
elements["in-device"].value = "default";
fire("in-device");
check("Linux: choosing PipeWire's default sends it in shared mode (1 = yes)",
      lastInput().action === "default" && lastInput().device === "default" ? 1 : 0, 1, 0);
elements["in-device"].value = "hw:CARD=PCH,DEV=0";  // the card in use, selected
elements["in-mode"].value = "default";
fire("in-mode");
check("Linux: Shared from the mode list sends PipeWire's default, not the card (1 = yes)",
      lastInput().action === "default" && lastInput().device === "default" ? 1 : 0, 1, 0);
elements["out-device"].value = "hw:CARD=PCH,DEV=0";
fire("out-device");
let lo = sent.filter(m => m.type === "output").pop();
check("Linux: choosing an output card sends it in exclusive mode (1 = yes)",
      lo.mode === "exclusive" && lo.device === "hw:CARD=PCH,DEV=0" ? 1 : 0, 1, 0);
elements["out-device"].value = "default";
elements["out-mode"].value = "shared";
fire("out-mode");
lo = sent.filter(m => m.type === "output").pop();
check("Linux: Shared for the output sends PipeWire's default (1 = yes)",
      lo.mode === "shared" && lo.device === "default" ? 1 : 0, 1, 0);
// ---- the Input and Output panels on Android (interfaces.md, Section 27.6; framework_plan.md, Section 159.26) --------
// AAudio's default devices, listed as accepting exclusive mode with no format known yet (rate 0, no rates); the input
// with Android's unprocessed preset (raw) or its processed one (default); a mode sent without a device, as on Windows.
const androidProc = raw => ({raw_supported: true, raw_active: raw, effects_known: false, effects_on: [],
                             effects_fixed: [], switched_off: [], sysfx: "not set", sysfx_changed: false,
                             mode: raw ? "raw" : "default"});
const androidDevices = dir => [{direction: dir, id: "default", name: `Default ${dir}`, default: true, rate: 0,
                                channels: 0, format: "unknown", exclusive: true, in_use: true, rates: []}];
const androidState = (share, raw) => {
    const m = withProcessing(androidProc(raw));
    m.platform = "android";
    m.devices = {refreshes: 4, inputs: androidDevices("input"), outputs: androidDevices("output")};
    m.input.device = "Default input";
    m.input.device_id = "default";
    m.input.share_mode = share;
    m.output.device = "Default output";
    m.output.device_id = "default";
    m.output.share_mode = share;
    return m;
};
const procLine = () => elements["proc-line"].textContent;
deliver(JSON.stringify(androidState("shared", true)));
check(`Android, shared raw: the processing line says the unprocessed input was asked for (1 = yes; "${procLine()}")`,
      procLine() === "Mode: Shared, raw. Unprocessed input asked of Android." &&
      /may still process/.test(elements["proc-line"].title) ? 1 : 0, 1, 0);
check("Android: the input's raw choice is shown and offered (1 = yes)",
      !modeOption("in-mode", "raw").hidden && !modeOption("in-mode", "raw").disabled ? 1 : 0, 1, 0);
{
    const words = elements["in-mode"].options.filter(o => !o.hidden).map(o => `${o.value}=${o.text}`).join(", ");
    check(`Android: the input's Mode list reads Shared, raw; Shared; Exclusive (MAIN-19; ${words})`,
          words === "raw=Shared, raw, default=Shared, exclusive=Exclusive" ? 1 : 0, 1, 0);
}
check("Android: the titles name the unprocessed input, voice recognition, AAudio's path and Android's mixer (1 = yes)",
      /unprocessed/.test(modeOption("in-mode", "raw").title) &&
      /voice recognition/.test(modeOption("in-mode", "default").title) &&
      /AAudio/.test(modeOption("in-mode", "exclusive").title) && /AAudio/.test(modeOption("out-mode", "exclusive").title) &&
      /Android's mixer/.test(modeOption("out-mode", "shared").title) ? 1 : 0, 1, 0);
check("Android: exclusive is offered for the input while it is shared (1 = enabled)",
      modeOption("in-mode", "exclusive").disabled ? 0 : 1, 1, 0);
check("Android: and for the output while it is shared (1 = enabled)",
      modeOption("out-mode", "exclusive").disabled ? 0 : 1, 1, 0);
check("Android: the mode shows Shared, raw (1 = yes)", elements["in-mode"].value === "raw" ? 1 : 0, 1, 0);
elements["in-mode"].value = "default";
fire("in-mode");
check("Android: Shared from the mode list is sent without a device, as on Windows (1 = yes)",
      lastInput().action === "default" && !("device" in lastInput()) ? 1 : 0, 1, 0);
elements["in-mode"].value = "exclusive";
fire("in-mode");
check("Android: Exclusive likewise (1 = yes)",
      lastInput().action === "exclusive" && !("device" in lastInput()) ? 1 : 0, 1, 0);
deliver(JSON.stringify(androidState("shared", false)));
check(`Android, shared processed: the line says Android processes the input and offers raw (1 = yes; "${procLine()}")`,
      procLine() === "Mode: Shared. Android processes this input; the device also offers Shared, raw." ? 1 : 0, 1, 0);
deliver(JSON.stringify(androidState("exclusive", true)));
check(`Android, exclusive: the line says Android's mixer is bypassed (1 = yes; "${procLine()}")`,
      procLine() === "Mode: Exclusive. The input bypasses Android's mixer." &&
      /not known/.test(elements["proc-line"].title) ? 1 : 0, 1, 0);
{
    // the effects that the app reports from Android's recording configuration (interfaces.md, Section 27.7;
    // framework_plan.md, Section 159.28), the engine switching none of them
    const reported = on => Object.assign(androidProc(false), {effects_known: true, effects_on: on, effects_fixed: on});
    const withEffect = androidState("shared", false);
    withEffect.input.processing = reported(["noise suppression"]);
    deliver(JSON.stringify(withEffect));
    check(`Android, an effect reported: the warning says that Android applies it (1 = yes; "${
          elements["proc-effects"].textContent}")`,
          !elements["proc-warning"].hidden &&
          elements["proc-effects"].textContent.startsWith("Android applies noise suppression to this input") ? 1 : 0,
          1, 0);
    check("  and offers Shared, raw, not Windows' system-wide switch (1 = yes)",
          !elements["proc-raw"].hidden && elements["proc-sysfx"].hidden ? 1 : 0, 1, 0);
    const noEffect = androidState("shared", false);
    noEffect.input.processing = reported([]);
    deliver(JSON.stringify(noEffect));
    check(`Android, no effect reported: the line says so, without a warning (1 = yes; "${procLine()}")`,
          procLine().endsWith("; the device also offers Shared, raw. No effect is on.") &&
          elements["proc-warning"].hidden ? 1 : 0, 1, 0);
}
{
    // the low-latency checkbox on Android (interfaces.md, code 101 and Section 17.6): shown on Android, ticked as the
    // streams' status says, a change sent as the message `latency` and the shared streams then reopened
    const withLatency = on => {
        const m = androidState("shared", true);
        m.input.low_latency = on;
        m.output.low_latency = on;
        return m;
    };
    deliver(JSON.stringify(withLatency(true)));
    check("Android: the low-latency line is shown (1 = yes)", elements["lowlat-line"].hidden ? 0 : 1, 1, 0);
    check("  and its box is ticked as the streams' status says (1 = yes)", elements["lowlat"].checked ? 1 : 0, 1, 0);
    deliver(JSON.stringify(withLatency(false)));
    check("  and unticked when the status says so (1 = yes)", elements["lowlat"].checked ? 0 : 1, 1, 0);
    const keep = sandbox.confirm, before = sent.length;
    sandbox.confirm = text => { confirms.push(text); return true; };
    elements["lowlat"].checked = true;
    fire("lowlat");
    sandbox.confirm = keep;
    const after = sent.slice(before);
    check("  a tick sends {type: latency, low_latency: true} first (1 = yes)",
          after.length > 0 && after[0].type === "latency" && after[0].low_latency === true ? 1 : 0, 1, 0);
    check("  then reopens the shared input and the shared output (1 = yes)",
          after.some(q => q.type === "input") && after.some(q => q.type === "output") ? 1 : 0, 1, 0);
    const windows = withLatency(true);
    windows.platform = "windows";
    deliver(JSON.stringify(windows));
    check("Windows: the low-latency line is hidden (1 = yes)", elements["lowlat-line"].hidden ? 1 : 0, 1, 0);
}
// Windows again: the words of index.html, the raw choice back, a device sent with the mode in the list.
const winState = JSON.parse(JSON.stringify(devState));
winState.platform = "windows";
deliver(JSON.stringify(winState));
check("Windows: the raw choice shown again (1 = shown)", modeOption("in-mode", "raw").hidden ? 0 : 1, 1, 0);
check(`Windows: the processing line names the mode as the list does and speaks of Windows' processing (MAIN-19; "${
      elements["proc-line"].textContent}")`,
      elements["proc-line"].textContent.startsWith("Mode: Shared. Windows processes this input") ? 1 : 0, 1, 0);
{
    // the Windows words, the Settings dialog's markup's (settings.js): one set of mode names, Shared, raw, Shared and
    // Exclusive (MAIN-19), and ASIO, hidden while no ASIO driver serves the streams (framework_plan.md, Section 110.19)
    const words = elements["in-mode"].options.map(o => `${o.value}=${o.text}`).join(", ");
    check(`Windows: the input's Mode list reads Shared, raw; Shared; Exclusive; ASIO (MAIN-19; ${words})`,
          words === "raw=Shared, raw, default=Shared, exclusive=Exclusive, asio=ASIO" &&
          modeOption("in-mode", "asio").hidden ? 1 : 0, 1, 0);
    check("the main page holds no device, mode or rate list, no Open or Reopen and no Shut down of its own (1 = yes)",
          !/id="(in|out)-(device|mode|rate|reopen|refresh)"|id="shutdown/.test(html) ? 1 : 0, 1, 0);
}
elements["in-device"].value = "{in-1}";
fire("in-device");
check("Windows: choosing an input sends the mode in the list, as before (1 = yes)",
      lastInput().action === elements["in-mode"].value && lastInput().device === "{in-1}" ? 1 : 0, 1, 0);
elements["in-mode"].value = "exclusive";
fire("in-mode");
check("Windows: a mode is sent without a device, as before (1 = yes)",
      lastInput().action === "exclusive" && !("device" in lastInput()) ? 1 : 0, 1, 0);

// ---- ASIO drivers among the devices, and the buffer lists (framework_plan.md, Section 110.19) -----------------------
console.log("ASIO drivers among the devices, the buffer lists");
const DRIVER = "asio:TOPPING Pro USB Audio Device";
const SIZES = [32, 64, 128, 256, 512, 1024, 2048, 4096, 8192];
const asioDev = dir => ({direction: dir, id: DRIVER, name: "TOPPING Pro USB Audio Device", default: false, rate: 192000,
                         channels: 6, format: "int32", exclusive: true, in_use: false, rates: RATES, backend: "asio",
                         sizes: SIZES, preferred_size: 2048});
const asioList = JSON.parse(JSON.stringify(winState));
asioList.devices.inputs.push(asioDev("input"));
asioList.devices.outputs.push(asioDev("output"));
check("no driver listed so far: the logo's file not asked for (1 = no address; Section 110.22)",
      elements["asio-logo"].src ? 0 : 1, 1, 0);
deliver(JSON.stringify(asioList));
const inLabels = elements["in-device"].options.map(o => o.text);
check(`the input list offers the driver as ASIO: and its name (${inLabels.join("; ")}) (1 = yes)`,
      inLabels.includes("ASIO: TOPPING Pro USB Audio Device") ? 1 : 0, 1, 0);
check("  the output list too (1 = yes)",
      elements["out-device"].options.some(o => o.text === "ASIO: TOPPING Pro USB Audio Device") ? 1 : 0, 1, 0);
check("  the ASIO Compatible logo shown beside the lists (1 = shown)", elements["asio-mark"].hidden ? 0 : 1, 1, 0);
check("  its file asked for now (1 = /static/asio-compatible-logo.png)",
      elements["asio-logo"].src === "/static/asio-compatible-logo.png" ? 1 : 0, 1, 0);
check("  ASIO hidden in both mode lists while no driver serves the streams (1 = hidden)",
      modeOption("in-mode", "asio").hidden && modeOption("out-mode", "asio").hidden ? 1 : 0, 1, 0);
check(`off a driver the buffer list holds Default and milliseconds, Default selected (${optVals("in-buffer")}) (1 = yes)`,
      optVals("in-buffer") === "-1,1,2,3,5,10,20,50,100,200,500" && elements["in-buffer"].value === "-1" &&
      elements["in-buffer"].options[5].text === "10 ms" ? 1 : 0, 1, 0);
elements["in-buffer"].value = "10";
fire("in-buffer");
let ab = lastInput();
check("10 ms chosen for the input: reopened in its mode, with buffer 10 (1 = yes)",
      ab.action === "default" && ab.buffer === 10 && !("rate" in ab) ? 1 : 0, 1, 0);
const asked = JSON.parse(JSON.stringify(asioList));
asked.input.buffer_asked_ms = 7.5;  // a buffer asked that the list does not hold (--buffer-ms 7.5)
deliver(JSON.stringify(asked));
check("a buffer asked outside the list is added and selected (1 = yes)",
      elements["in-buffer"].value === "7.5" && elements["in-buffer"].options.some(o => o.text === "7.5 ms") ? 1 : 0, 1, 0);
// the driver chosen in the input list, a tone playing: both directions reopen, so the dialog names the output too
const asioPlaying = JSON.parse(JSON.stringify(asioList));
asioPlaying.tone.on = true;
deliver(JSON.stringify(asioPlaying));
const nAsioAsk = confirms.length;
elements["in-device"].value = DRIVER;
fire("in-device");
ab = lastInput();
check("the driver chosen in the input list: the mode asio, the driver, the input's rate, no buffer (1 = yes)",
      ab.action === "asio" && ab.device === DRIVER && ab.rate === 48000 && !("buffer" in ab) ? 1 : 0, 1, 0);
check("  asked first, naming the output's tone and sources (1 = yes)",
      confirms.length === nAsioAsk + 1 && confirms[nAsioAsk].includes("reopens the output too") ? 1 : 0, 1, 0);
// both streams on the driver
const onAsio = JSON.parse(JSON.stringify(asioList));
for (const dir of ["input", "output"])
    Object.assign(onAsio[dir], {device: "ASIO: TOPPING Pro USB Audio Device", device_id: DRIVER, share_mode: "exclusive",
                                wait_mode: "event", rate: 192000, channels: 6, format: "int32", buffer_frames: 256,
                                buffer_asked_ms: 0, asio: true});
for (const list of [onAsio.devices.inputs, onAsio.devices.outputs]) for (const d of list) d.in_use = d.id === DRIVER;
deliver(JSON.stringify(onAsio));
check("on the driver: both device lists select it, both mode lists show ASIO (1 = yes)",
      elements["in-device"].value === DRIVER && elements["out-device"].value === DRIVER &&
      elements["in-mode"].value === "asio" && elements["out-mode"].value === "asio" &&
      !modeOption("in-mode", "asio").hidden && !modeOption("out-mode", "asio").hidden ? 1 : 0, 1, 0);
check(`  the buffer lists hold the driver's sizes in frames, 256 selected, 2048 marked preferred (${optVals("in-buffer")})`,
      optVals("in-buffer") === SIZES.join(",") && optVals("out-buffer") === SIZES.join(",") &&
      elements["in-buffer"].value === "256" && elements["out-buffer"].value === "256" &&
      elements["in-buffer"].options.find(o => o.value === "2048").text === "2048 frames (preferred)" ? 1 : 0, 1, 0);
check("  the rate lists hold the driver's rates, 192 kHz selected, on (1 = yes)",
      optVals("in-rate") === RATES.join(",") && elements["in-rate"].value === "192000" && !elements["in-rate"].disabled ?
      1 : 0, 1, 0);
check(`  the Output panel names the mode ASIO ("${elements["out-summary"].textContent}") (1 = yes)`,
      / \u2014 ASIO$/.test(elements["out-summary"].textContent) ? 1 : 0, 1, 0);
elements["out-buffer"].value = "1024";
fire("out-buffer");
let ao = sent.filter(m => m.type === "output").pop();
check("1024 frames chosen in the output's list: the output message with the mode asio, the driver, 1024 (1 = yes)",
      ao.mode === "asio" && ao.device === DRIVER && ao.buffer === 1024 ? 1 : 0, 1, 0);
elements["in-rate"].value = "96000";
fire("in-rate");
ab = lastInput();
check("96 kHz chosen for the input: the mode asio on the driver at 96000 Hz (1 = yes)",
      ab.action === "asio" && ab.device === DRIVER && ab.rate === 96000 ? 1 : 0, 1, 0);
// off the driver: a Windows device in the input list goes with the mode the input used last off it; a mode in the
// output list with the driver's identifier, which the engine reads as the endpoint used before the driver
elements["in-device"].value = "{in-1}";
fire("in-device");
ab = lastInput();
check("a Windows device chosen on the driver: its identifier with the input's last mode off it (1 = yes)",
      ab.device === "{in-1}" && ab.action === "default" ? 1 : 0, 1, 0);
elements["out-mode"].value = "exclusive";
fire("out-mode");
ao = sent.filter(m => m.type === "output").pop();
check("Exclusive chosen for the output on the driver: the output message with exclusive (1 = yes)",
      ao.mode === "exclusive" && ao.device === DRIVER ? 1 : 0, 1, 0);
deliver(JSON.stringify(onAsio));  // still on the driver: the mode lists show ASIO again
elements["out-device"].value = "{out-1}";
fire("out-device");
ao = sent.filter(m => m.type === "output").pop();
check("a Windows device chosen in the output list on the driver: its identifier with the output's last mode (1 = yes)",
      ao.device === "{out-1}" && ao.mode === "shared" ? 1 : 0, 1, 0);
deliver(JSON.stringify(winState));
check("the lists without a driver: the logo hidden again (1 = hidden)", elements["asio-mark"].hidden ? 1 : 0, 1, 0);

// ---- tone locked to an FFT bin ---------------------------------------------------------------------------------------
elements["tone-lock-bin"].checked = true;
fire("tone-lock-bin");
const tm = sent.filter(m => m.type === "tone").pop();
check("ticking lock to FFT bin sends lock_fft_bin true (1 = yes)", tm && tm.lock_fft_bin === true ? 1 : 0, 1, 0);
const lockedState = JSON.parse(JSON.stringify(playState));
lockedState.tone.lock_fft_bin = true;
lockedState.tone.fft_bin = 171;
lockedState.tone.freq_hz = 171 * 48000 / 8192;
lockedState.tone.requested_freq_hz = 1000;
deliver(JSON.stringify(lockedState));
check("locked playing tone shows bin number in status (1 = yes)",
      elements["tone-state"].innerHTML.includes("bin 171") && elements["tone-lock-bin"].checked ? 1 : 0, 1, 0);

// ---- fractional-octave RTA bands (optional, enabled with a tick) -----------------------------------------------------
check("RTA resolution hidden while octave bands are unticked (1 = hidden)", elements["rta-bands"].hidden ? 1 : 0, 1, 0);
elements["rta-on"].checked = true;
fire("rta-on");
check("ticking octave bands shows the resolution selector (1 = shown)", elements["rta-bands"].hidden ? 0 : 1, 1, 0);
check("the spectrum's margin states 1/3 octave bands, a pair 'bands' over '1/3 octave', the same in its title (1 = yes)",
      elements["spec-info"].innerHTML.startsWith("<div><div>bands</div><div>1/3 octave</div></div>") &&
      elements["spec-info"].title.includes("1/3 octave bands") ? 1 : 0, 1, 0);
// Deliver a spectrum frame with a 0 dBFS bin at 1 kHz (rect window, enbw = 1) and check the 1 kHz 1/3-octave band.
const nfftRta = 4096, dfRta = 48000 / nfftRta, k1k = Math.round(1000 / dfRta);
const specVals = new Float32Array(nfftRta / 2 + 1).fill(-180);
specVals[k1k] = 0;
const bands = sandbox.octaveBands({x0: 0, dx: dfRta, points: specVals.length}, specVals, 1.0, 3);
const b1k = bands.reduce((best, b) => Math.abs(b.fc - 1000) < Math.abs(best.fc - 1000) ? b : best, bands[0]);
check("JS octaveBands: 1 kHz 0 dBFS bin reads 0 dBFS in 1/3-oct band", b1k.db, 0, 0.01);
elements["rta-bands"].value = "12";
fire("rta-bands");
check("changing RTA resolution updates the spectrum's margin to 1/12 octave bands (1 = yes)",
      elements["spec-info"].innerHTML.startsWith("<div><div>bands</div><div>1/12 octave</div></div>") &&
      elements["spec-info"].title.includes("1/12 octave bands") ? 1 : 0, 1, 0);
elements["rta-on"].checked = false;
fire("rta-on");
check("unticking octave bands hides the resolution selector again (1 = hidden)", elements["rta-bands"].hidden ? 1 : 0, 1, 0);

// ---- tight spectrum x-axis starting at 20 Hz -------------------------------------------------------------------------
const linearHz = sandbox.freqAxisOf(false, 48000, 48000 / 8192);
check("linear frequency uses a single kHz label and unscaled coordinates",
      linearHz.unit === "kHz" && linearHz.at(0.5) === 12000 &&
      linearHz.ticks.every(t => Number(t.label) === t.f / 1000) ? 1 : 0, 1, 0);
check("narrow frequency range retains Hz", sandbox.freqAxisOf(false, 2000.1, 0.01, 999.95).unit === "Hz" ? 1 : 0, 1, 0);
check("fractional tick spacing and rounded negative zero",
      sandbox.fmt(1000.025, 0.025) === "1000.025" && sandbox.fmt(-1e-16, 0.0025) === "0.0000" ? 1 : 0, 1, 0);
check("cursor distinguishes narrow bins", sandbox.cursorHz(1000.123, 0.001).includes("1000.123") ? 1 : 0, 1, 0);
check("intermediate log labels yield to decades",
      sandbox.logFrequencyLabel(5000, 70) === null && sandbox.logFrequencyLabel(5000, 180) === "5k" &&
      sandbox.logFrequencyLabel(10000, 70) === "10k" ? 1 : 0, 1, 0);
check("time axis chooses µs, ms and s",
      run("[0.0002, 0.5, 2].map(s => Engineering.time(s).unit).join()") === "µs,ms,s" ? 1 : 0, 1, 0);
check("squared spectral density applies the voltage prefix twice",
      run("CalUnits.withPrefix(144e-18, 'V²/Hz').value"), 144, 1e-10);
check("squared density label", run("CalUnits.prefix(144e-18, 'V²/Hz').unit") === "nV²/Hz" ? 1 : 0, 1, 0);
const axLog = sandbox.freqAxisOf(true, 48000, 48000 / 8192);
check("log spectrum axis starts at 20 Hz", axLog.fmin, 20, 0);
check("log spectrum axis ends at Nyquist (Hz)", axLog.fmax, 24000, 0);
check("log spectrum axis is tight at left edge (frac(20))", axLog.frac(20), 0, 1e-12);
check("log spectrum axis is tight at right edge (frac(24000))", axLog.frac(24000), 1, 1e-12);
check("log spectrum axis labels 20 Hz (1 = yes)", axLog.ticks.some(t => t.f === 20 && t.label === "20") ? 1 : 0, 1, 0);
check("RTA bands cover tightly from <=20 Hz to >=24000 Hz (1 = yes)",
      bands[0].flo <= 20 && bands[bands.length - 1].fhi >= 24000 ? 1 : 0, 1, 0);

// ---- the lowest and highest frequency of the spectrum and the spectrogram (README, Display) -------------------------
check("the lists open on Auto and Half the rate (1 = today's range)",
      elements["f-lo"].value === "auto" && elements["f-hi"].value === "half" ? 1 : 0, 1, 0);
check("the lowest frequency offers Auto and 10 Hz to 1 kHz",
      elements["f-lo"].options.map(o => o.value).join(",") === "auto,10,20,50,100,200,500,1000" ? 1 : 0, 1, 0);
check("the highest frequency offers 1 to 20 kHz and half the rate",
      elements["f-hi"].options.map(o => o.value).join(",") === "1000,2000,5000,10000,20000,half" ? 1 : 0, 1, 0);
const axRange = sandbox.freqAxisOf(true, 48000, 48000 / 8192, 100, 10000);
check("100 Hz to 10 kHz: the log axis's ends (fmin + fmax, Hz)", axRange.fmin + axRange.fmax, 10100, 0);
check("100 Hz to 10 kHz: tight at both edges (frac(100) + 1 - frac(10000))",
      axRange.frac(100) + 1 - axRange.frac(10000), 0, 1e-12);
check("a highest frequency above half the rate draws to half the rate (Hz)",
      sandbox.freqAxisOf(true, 32000, 32000 / 8192, undefined, 20000).fmax, 16000, 0);
check("a lowest frequency at or above the highest is not taken: log falls back to 20 Hz",
      sandbox.freqAxisOf(true, 48000, 48000 / 8192, 1000, 1000).fmin, 20, 0);
check("... and linear to 0 Hz", sandbox.freqAxisOf(false, 48000, 48000 / 8192, 1000, 500).fmin, 0, 0);
check("Auto and Half the rate read as no limit (1 = both undefined)",
      run("freqLimits({value: 'auto'}, {value: 'half'}).every(v => v === undefined)") ? 1 : 0, 1, 0);
run("fitFreqLists(document.getElementById('f-hi'), 16000)");
check("at 16 kHz, 10 and 20 kHz are not offered while half the rate is chosen (1 = yes)",
      elements["f-hi"].options.filter(o => o.hidden).map(o => o.value).join(",") === "10000,20000" ? 1 : 0, 1, 0);
run("fitFreqLists(document.getElementById('f-hi'), 48000)");
check("at 48 kHz every choice is offered again", elements["f-hi"].options.filter(o => o.hidden).length, 0, 0);
elements["f-lo"].value = "100";
elements["f-hi"].value = "10000";
run("showSummaries(state || {})");
check(`the Display summary names a range once one is chosen ("${elements["sum-display"].textContent}") (1 = yes)`,
      / to /.test(elements["sum-display"].textContent) ? 1 : 0, 1, 0);
elements["f-lo"].value = "auto";
elements["f-hi"].value = "half";
run("showSummaries(state || {})");
check(`... and none while Auto and Half the rate stand ("${elements["sum-display"].textContent}") (1 = none)`,
      / to /.test(elements["sum-display"].textContent) ? 0 : 1, 1, 0);

// ---- the scope's channels shown and its mini legend (README, Display) -----------------------------------------------
{
    const small = 0.1, big = 0.9;  // channel 1 and channel 2's amplitudes, FS
    const vals = new Float32Array(2 * 480).map((_, i) => (i < 480 ? small : big) * Math.sin(i / 10));
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));
    run("scopeChannelBoxes(2)");
    const boxes = (elements["scope-chs"].options || []).filter(o => typeof o === "object");
    check("a tickbox per input channel beside Scope (2 channels)", boxes.length, 2, 0);
    const box = n => Object.entries(elements).find(([, e]) => e.id === `scope-ch-${n}`);
    const tick = (n, on) => { const [key, e] = box(n); e.checked = on; (listeners[key] || []).forEach(fn => fn()); };
    const sctx = elements.scope.getContext();
    const drawn = () => {
        sctx.texts = [];
        sctx.strokes = [];
        run("drawScope()");
        return {texts: sctx.texts, strokes: sctx.strokes};
    };
    let d = drawn();
    check("both ticked: both traces drawn (1 = --ch1 and --ch2 stroked)",
          d.strokes.includes("--ch1") && d.strokes.includes("--ch2") ? 1 : 0, 1, 0);
    check(`both ticked: the legend names both, as on the Lock-in page (${d.texts.filter(t => /^Ch /.test(t))})`,
          d.texts.includes("Ch 1") && d.texts.includes("Ch 2") ? 1 : 0, 1, 0);
    // the Draw list (interfaces.md, Section 9.13): Dots draws a square of its own for every value of every channel
    // shown, filled once per channel; Lines draws none
    const squares = draw => {
        const was = elements["sdraw"].value;
        elements["sdraw"].value = draw;
        sctx.calls.rect = 0;
        sctx.calls.fill = 0;
        run("drawScope()");
        elements["sdraw"].value = was;
        return {rect: sctx.calls.rect || 0, fill: sctx.calls.fill || 0};
    };
    check(`Draw lists Auto, Auto and dots, Lines, Dots, Auto the default (${elements["sdraw"].options.map(o => o.value)}; ` +
          `"${elements["sdraw"].value}")`,
          elements["sdraw"].options.map(o => o.value).join() === "auto,autodots,lines,dots" &&
          elements["sdraw"].value === "auto" ? 1 : 0, 1, 0);
    let lines = squares("lines"), dots = squares("dots");
    check(`Dots: a square for each of 2 x 480 samples, filled once per channel (${dots.rect - lines.rect} squares, ` +
          `${dots.fill - lines.fill} fills more than Lines)`,
          dots.rect - lines.rect === 960 && dots.fill - lines.fill === 2 ? 1 : 0, 1, 0);
    deliver(frame(1, 2, 400, 1, -0.001, 1e-5, new Float32Array(2 * 400).map((_, i) => (i % 2 ? 0.5 : -0.5))));
    lines = squares("lines");
    dots = squares("dots");
    check(`Dots on minimum-maximum pairs: two squares a pair, 2 x 200 pairs (${dots.rect - lines.rect} squares more)`,
          dots.rect - lines.rect === 800 ? 1 : 0, 1, 0);
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));  // the samples again, for the checks below
    // Auto (interfaces.md, Section 9.13; plan Section 155.11): a frame with frames beyond its span's ends (FLAG_MARGIN,
    // their count in bits 24 to 31) is split into the span, which every reader takes as before, and the whole, from
    // which the band-limited curve is drawn at two points a pixel; Auto and dots marks the samples on it; a frame
    // without those frames, or of minimum-maximum pairs, is drawn as by Lines.
    {
        const rate = 48000, dx = 1 / rate, n = 480, m = 20, t0 = -0.001, all = n + 2 * m;
        const amp = [0.8, 0.3], fr = [0.2 * rate, 0.43 * rate], ph = [0.7, -1.9];  // a tone on each channel
        const tone = (ch, t) => amp[ch] * Math.sin(2 * Math.PI * fr[ch] * t + ph[ch]);
        const wide = new Float32Array(2 * all).map((_, i) => tone(Math.floor(i / all), t0 + (i % all - m) * dx));
        deliver(frame(1, 2, all, (1 << 20) | (m << 24), t0, dx, wide));
        const f = run("scopeFrame");
        check(`a frame with 20 frames beyond each end: the span kept as the frame, the whole as its wide part ` +
              `(${f.points} points at ${f.x0} s; ${f.wide && f.wide.points} at ${f.wide && f.wide.x0} s, margin ` +
              `${f.wide && f.wide.margin}) (1 = yes)`,
              f.points === n && f.x0 === t0 && f.wide && f.wide.points === all && f.wide.margin === m &&
              Math.abs(f.wide.x0 - (t0 - m * dx)) < 1e-15 ? 1 : 0, 1, 0);
        let off = 0;
        for (let ch = 0; ch < 2; ch++)
            for (let i = 0; i < n; i++) off = Math.max(off, Math.abs(f.data[ch * n + i] - Math.fround(tone(ch, t0 + i * dx))));
        check("  the span's values are its samples, channel by channel (largest difference)", off, 0, 0);
        const BL = run("ScmBandLimit");
        let err = 0, reaches = 1;
        for (let ch = 0; ch < 2; ch++) {
            const g = BL.grid(f.wide.data.subarray(ch * all, (ch + 1) * all), f.wide.x0, dx), [ra, rb] = BL.reach(g);
            if (!(ra <= t0 && rb >= t0 + (n - 1) * dx)) reaches = 0;
            for (let j = 0; j <= 20000; j++) {
                const t = t0 + (n - 1) * dx * j / 20000;
                err = Math.max(err, Math.abs(BL.at(g, t) - tone(ch, t)) / amp[ch]);
            }
        }
        check("  the steps' grid covers the whole span with 20 frames beyond each end (1 = yes)", reaches, 1, 0);
        check("  the curve against tones at 0.2 and 0.43 fs, between the samples and at them (largest error over the " +
              "amplitude; 6.5e-3, 0.057 dB, up to 0.45 fs: plan Section 155.3)", err, 0, 6.5e-3);
        const counts = draw => {  // what drawScope draws with Draw at `draw`
            const was = elements["sdraw"].value;
            elements["sdraw"].value = draw;
            for (const k of ["lineTo", "rect", "stroke", "fill"]) sctx.calls[k] = 0;
            run("drawScope()");
            elements["sdraw"].value = was;
            return {line: sctx.calls.lineTo, rect: sctx.calls.rect, stroke: sctx.calls.stroke, fill: sctx.calls.fill};
        };
        const firstGrid = sandbox.scopeGrid(f, 0), firstValue = firstGrid.y[17];
        const secondGrid = sandbox.scopeGrid(f, 1);
        check("scope grids survive the next channel and a held redraw",
              firstGrid !== secondGrid && sandbox.scopeGrid(f, 0) === firstGrid && firstGrid.y[17] === firstValue ? 1 : 0, 1, 0);
        const next = {dx, wide: {data: new Float32Array(wide.length), x0: f.wide.x0, points: all}};
        const freshGrid = sandbox.scopeGrid(next, 0);
        check("same-size replacement uses new samples without overwriting the old grid",
              freshGrid !== firstGrid && freshGrid.y[17] === 0 && firstGrid.y[17] === firstValue ? 1 : 0, 1, 0);
        const map = run("scopeMap"), pw = run("scopePlot").pw, X = t => (t - map.x0) / map.span * pw;
        const a = Math.max(map.x0, t0), b = Math.min(map.x0 + map.span, t0 + (n - 1) * dx);
        const per = Math.max(2, Math.ceil(2 * Math.abs(X(b) - X(a))) + 1);  // the curve's points a channel
        const lines = counts("lines"), auto = counts("auto"), autodots = counts("autodots"), dots = counts("dots");
        check(`Auto draws the curve at two points a pixel: ${per} points a channel over ${(X(b) - X(a)).toFixed(1)} px, ` +
              `against ${n} samples (lines drawn more than by Lines)`, auto.line - lines.line, 2 * (per - n), 0);
        check("  and strokes each channel once, as Lines (strokes)", auto.stroke, lines.stroke, 0);
        check(`Auto and dots: the curve and a square at each of 2 x ${n} samples, filled once a channel (1 = yes)`,
              autodots.line === auto.line && autodots.rect - auto.rect === 2 * n && autodots.fill - auto.fill === 2 ? 1 : 0,
              1, 0);
        check("Dots ignores the frames beyond the span: a square for each of its samples (squares more than Lines)",
              dots.rect - lines.rect, 2 * n, 0);
        deliver(frame(1, 2, n, 0, t0, dx, f.data));
        const plain = [counts("lines"), counts("auto")];
        check("a frame without frames beyond its span: Auto draws as Lines (lines, strokes) (1 = the same)",
              plain[1].line === plain[0].line && plain[1].stroke === plain[0].stroke ? 1 : 0, 1, 0);
        deliver(frame(1, 2, 400, 1 | (1 << 20) | (m << 24), t0, 1e-5,
                      new Float32Array(2 * 400).map((_, i) => (i % 2 ? 0.5 : -0.5))));
        const pairs = [counts("lines"), counts("auto")];
        check(`minimum-maximum pairs: no split (${run("scopeFrame.points")} points, wide ${!!run("scopeFrame.wide")}), ` +
              "Auto draws as Lines (1 = yes)", run("scopeFrame.points") === 400 && !run("scopeFrame.wide") &&
              pairs[1].line === pairs[0].line ? 1 : 0, 1, 0);
        deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));  // the samples again, for the checks below
    }
    const prevRange = elements["vrange"].value;
    elements["vrange"].value = "auto";
    const autoTop = () => run("scopeAutoRange(scopeFrame).ymax");
    check("Auto holds the larger channel 2 while it is shown (top at least 0.9 FS)", autoTop() >= big ? 1 : 0, 1, 0);
    tick(1, false);
    d = drawn();
    check("channel 2 unticked: its trace is not drawn (1 = --ch1 only)",
          d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") ? 1 : 0, 1, 0);
    check(`channel 2 unticked: the legend names channel 1 only (${d.texts.filter(t => /^Ch /.test(t))})`,
          d.texts.includes("Ch 1") && !d.texts.includes("Ch 2") ? 1 : 0, 1, 0);
    check("channel 2 unticked: Auto holds channel 1 alone (top below 0.5 FS)", autoTop() < 0.5 ? 1 : 0, 1, 0);
    elements.scope.dispatch("pointermove", {clientX: 400, clientY: 100});
    const scRead = elements["scope-cursor"].textContent;
    check(`channel 2 unticked: the cursor reads channel 1 only ("${scRead}"; 1 = yes)`,
          /Ch 1 /.test(scRead) && !/Ch 2 /.test(scRead) ? 1 : 0, 1, 0);
    elements.scope.dispatch("pointerleave", {});
    tick(0, false);
    d = drawn();
    check("no channel ticked: no trace, and the plot says why (1 = yes)",
          !d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") &&
          d.texts.some(t => /No channel ticked/.test(t)) ? 1 : 0, 1, 0);
    tick(0, true);
    tick(1, true);
    d = drawn();
    check("both ticked again: both drawn (1 = yes)", d.strokes.includes("--ch1") && d.strokes.includes("--ch2") ? 1 : 0, 1, 0);
    elements["vrange"].value = prevRange;
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));
}

// Zoom retains the clipped segments, fractional origin and complete min/max pairs.
for (const flags of [0, 1]) {
    const f = {flags, points: 10000, x0: -0.25, dx: 1};
    const range = sandbox.scopeSampleRange(f, 301.5, 10, 100), points = [];
    const ctx = {beginPath() {}, moveTo(x, y) { points.push([x, y]); }, lineTo(x, y) { points.push([x, y]); }};
    sandbox.scopePath({ctx, m: {l: 0, t: 0}}, t => (t - 301.5) * 10, v => v, f,
                      Float32Array.from({length: f.points}, (_, i) => i), false, range);
    check("scope zoom spans both edges with bounded vertices, flags " + flags,
          points.length < 50 && points[0][0] < 0 && points.at(-1)[0] > 100 &&
          points.every(([x, v], i) => v === range[0] + i && (!flags || !(i % 2) || x === points[i - 1][0])) &&
          (!flags || !(range[0] % 2 || range[1] % 2)) ? 1 : 0, 1, 0);
}

// A resize can change CSS position without changing the rounded backing size.
{
    const canvas = elements.scope, keys = ["width", "height"];
    let writes = 0;
    for (const key of keys) {
        let v = canvas[key];
        Object.defineProperty(canvas, key, {configurable: true, get: () => v, set(x) { ++writes; v = x; }});
    }
    run("scopePlot.resize()");
    check("unchanged resize preserves the backing store", writes, 0, 0);
    for (const key of keys) Object.defineProperty(canvas, key, {value: canvas[key], writable: true, configurable: true});
}

// Compare the reusable envelopes with the direct painter still used by slices and
// the generator. Check the complete ordered path, including moves inside a column.
{
    const f = {points: 4097, x0: 0, dx: 48000 / 8192};
    const d = Float32Array.from({length: f.points}, (_, i) =>
        i % 17 === 0 ? -300 : i % 31 === 0 ? 100 : Math.sin(i * 0.7));
    const commands = [], P = {m: {l: 24, t: 8}, ctx: {
        beginPath() { commands.length = 0; },
        moveTo(x, y) { commands.push("M", x, y); },
        lineTo(x, y) { commands.push("L", x, y); },
    }};
    const Y = v => 200 - v * 7;
    let previous, row;
    for (const [log, fmin, fmax, width] of [[false, 0, 24000, 314], [true, 20, 24000, 31],
        [true, f.dx * 20, f.dx * 333, 156], [false, 18000.5, 19000, 113], [false, 4, 5, 10]]) {
        const ax = {log, fmin, fmax};
        let mapped = 0;
        const X = hz => { mapped++; return width * sandbox.axisFraction([fmin, fmax], log, hz); };
        const map = sandbox.spectrumColumns(previous, f, ax, X, width, true);
        const count = mapped;
        check("same geometry reuses column map without touching X",
              sandbox.spectrumColumns(map, {...f}, ax, X, width, true) === map && count === mapped ? 1 : 0, 1, 0);
        previous = map;
        for (const [gaps, gain] of [[false, null], [true, null], [false, 1.23]]) {
            const values = gain === null ? d : d.map(v => Math.sign(v) * gain * Math.sqrt(Math.abs(v)));
            sandbox.spectrumPath(P, ax, X, Y, f, values, gaps);
            const expected = commands.slice();
            row = sandbox.spectrumEnvelope(map, d, gaps, gain, row);
            sandbox.drawSpectrumEnvelope(P, Y, row);
            check(`spectrum move and line sequence at ${fmin} Hz, gaps ${gaps}, gain ${gain}`,
                  commands.length === expected.length && commands.every((v, i) => v === expected[i]) ? 1 : 0, 1, 0);
        }
    }
}

// The 18–19 kHz example in the drawing review. Geometry must visit only
// in-view bins, while Auto still sees a large peak below the zoom.
{
    const f = {x0: 0, dx: 48000 / 524288, points: 262145, data: new Float32Array(262145).fill(-90)};
    f.data[1000] = -2;
    f.data[196608] = -11;
    f.data[207531] = -7;
    const zoom = {fmin: 18000, fmax: 19000, log: false}, home = {...zoom, fmin: 0, fmax: 24000};
    let visits = 0;
    const X = hz => { ++visits; return 1200 * (hz - zoom.fmin) / (zoom.fmax - zoom.fmin); };
    const map = sandbox.spectrumColumns(null, f, zoom, X, 1200, true);
    check("narrow spectrum maps only the visible bins", visits, 10923, 0);
    check("narrow spectrum includes the left edge", map.starts[0], 196608, 0);
    check("narrow spectrum excludes the bin above the right edge", map.starts.at(-1), 207531, 0);
    check("linear Auto sees the out-of-view peak", sandbox.spectrumMaximum(f, home, 0, false), -2, 0);
    check("changing the home range invalidates Auto's peak", sandbox.spectrumMaximum(f, zoom, 0, false), -11, 0);
    check("a different mapping invalidates the pixel runs",
          sandbox.spectrumColumns(map, f, zoom, X, 1200, false) !== map ? 1 : 0, 1, 0);
}

// ---- the spectrum's channels shown and its mini legend (README, Display) --------------------------------------------
{
    const pts = 4097, df = 48000 / 8192;
    const level = rows => new Float32Array(rows * pts).fill(-60);
    deliver(frame(2, 3, pts, 2, 0, df, level(3)));  // two channels and the cross row (flag 2)
    run("specTicks.build(2)");
    const boxes = (elements["spec-chs"].options || []).filter(o => typeof o === "object");
    check("a tickbox per input channel beside Spectrum (2 channels)", boxes.length, 2, 0);
    // the newest box of that id (the boxes are made again when the count of channels changes)
    const box = n => Object.entries(elements).filter(([, e]) => e.id === `spec-ch-${n}`).at(-1);
    const tick = (n, on) => { const [key, e] = box(n); e.checked = on; (listeners[key] || []).forEach(fn => fn()); };
    const sctx = elements.spectrum.getContext("2d");
    const drawn = () => {
        sctx.texts = [];
        sctx.strokes = [];
        run("drawSpectrum()");
        return {texts: sctx.texts, strokes: sctx.strokes};
    };
    const names = d => d.texts.filter(t => /^(Ch \d+|Cross)$/.test(t)).join(", ");
    const reduce = sandbox.spectrumEnvelope;
    let reductions = 0;
    sandbox.spectrumEnvelope = (...args) => { reductions++; return reduce(...args); };
    drawn();
    const before = reductions;
    drawn();
    check("held spectrum reuses all reduced paths", reductions - before, 0, 0);
    deliver(frame(2, 3, pts, 2, 0, df, level(3).fill(-50)));
    let d = drawn();
    check("same-size new spectrum refreshes all rows", reductions - before, 3, 0);
    sandbox.spectrumEnvelope = reduce;
    check("both ticked: both channels and the cross row drawn (1 = --ch1, --ch2 and --cross stroked)",
          d.strokes.includes("--ch1") && d.strokes.includes("--ch2") && d.strokes.includes("--cross") ? 1 : 0, 1, 0);
    check(`both ticked: the legend names every trace, as the scope's does (${names(d)}; 1 = "Ch 1, Ch 2, Cross")`, names(d) === "Ch 1, Ch 2, Cross" ? 1 : 0, 1, 0);
    tick(1, false);
    d = drawn();
    check("channel 2 unticked: its trace is not drawn, the cross row stays (1 = yes)",
          d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") && d.strokes.includes("--cross") ? 1 : 0, 1, 0);
    check(`channel 2 unticked: the legend leaves it out (${names(d)}; 1 = "Ch 1, Cross")`, names(d) === "Ch 1, Cross" ? 1 : 0, 1, 0);
    elements.spectrum.dispatch("pointermove", {clientX: 400, clientY: 100});
    const spRead = elements["spec-cursor"].textContent;
    check(`channel 2 unticked: the cursor reads channel 1 and the cross row, not channel 2 ("${spRead}"; 1 = yes)`,
          /Ch 1 /.test(spRead) && !/Ch 2 /.test(spRead) && /Cross /.test(spRead) ? 1 : 0, 1, 0);
    elements.spectrum.dispatch("pointerleave", {});
    elements["rta-on"].checked = true;
    d = drawn();
    check(`octave bands, channel 2 unticked: the legend names channel 1 alone (no cross row in the bands) (${names(d)}; 1 = "Ch 1")`, names(d) === "Ch 1" ? 1 : 0, 1, 0);
    const integrate = sandbox.octaveBands, oldAxis = elements["spec-laxis"].value, oldTop = elements["ytop-lin"].value;
    let integrations = 0;
    sandbox.octaveBands = (...args) => { integrations++; return integrate(...args); };
    elements["spec-laxis"].value = "lin";
    elements["ytop-lin"].value = "auto";
    drawn();
    check("octave bars share Auto's integration for the one visible input", integrations, 1, 0);
    drawn();
    check("the next draw refreshes the bands once", integrations, 2, 0);
    sandbox.octaveBands = integrate;
    elements["spec-laxis"].value = oldAxis;
    elements["ytop-lin"].value = oldTop;
    elements["rta-on"].checked = false;
    tick(0, false);
    d = drawn();
    check("both unticked, with the cross row: the cross row alone, and no message (1 = yes)",
          !d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") && d.strokes.includes("--cross") &&
          !d.texts.some(t => /No channel ticked/.test(t)) ? 1 : 0, 1, 0);
    deliver(frame(2, 2, pts, 0, 0, df, level(2)));  // no cross row
    d = drawn();
    check("both unticked, no cross row: nothing drawn, and the plot says why (1 = yes)",
          !d.strokes.includes("--ch1") && !d.strokes.includes("--ch2") &&
          d.texts.some(t => /No channel ticked beside Spectrum/.test(t)) ? 1 : 0, 1, 0);
    run("specTicks.build(1)");
    check("one input channel: no tickbox, and channel 1 shown although it was unticked with two (1 = yes)",
          run("specShows(0)") ? 1 : 0, 1, 0);
    run("specTicks.build(2)");
    check("two channels again: the channels unticked before stay unticked (1 = yes)",
          !run("specShows(0)") && !run("specShows(1)") && box(0)[1].checked === false ? 1 : 0, 1, 0);
    tick(0, true);
    tick(1, true);
    d = drawn();
    check("both ticked again: both drawn (1 = yes)", d.strokes.includes("--ch1") && d.strokes.includes("--ch2") ? 1 : 0, 1, 0);
}

// ---- triggered spectrum checkbox -------------------------------------------------------------------------------------
check("trigger with scope is unticked by default (0 = off)", elements["spec-triggered"].checked ? 1 : 0, 0, 0);
elements["spec-triggered"].checked = true;
fire("spec-triggered");
const trigSpecMsg = sent.filter(m => m.type === "spectrum").pop();
check("ticking trigger with scope sends triggered: true (1 = yes)",
      trigSpecMsg && trigSpecMsg.triggered === true ? 1 : 0, 1, 0);
check("the spectrum's margin notes triggered on a last line of its own, and its title (1 = yes)",
      elements["spec-info"].innerHTML.endsWith("<div><div>triggered</div></div>") &&
      elements["spec-info"].title.endsWith("triggered") ? 1 : 0, 1, 0);

// ---- scope auto-scale: 8 grid steps of 1, 2 or 5 times a power of ten, kept while the data fit (niceRange) ----------
// Data -0.2 to 0.4: 1.1 x 0.6 / 8 = 0.0825 rounds up to a step of 0.1, centred on 0.1: -0.3 to 0.5.
elements["vrange"].value = "1";
fire("vrange");
elements["vrange"].value = "auto";
const bAuto = sandbox.scopeYBounds({data: new Float32Array([-0.2, 0.4, 0.1])});
check("auto-scale ymin, nice step 0.1 centred on the data", bAuto.ymin, -0.3, 1e-6);
check("auto-scale ymax, nice step 0.1 centred on the data", bAuto.ymax, 0.5, 1e-6);
const bKeep = sandbox.scopeYBounds({data: new Float32Array([-0.1, 0.2])});  // 0.3 of 0.8: more than a third, kept
check("auto-scale keeps the range while the data fill a third of it (ymin)", bKeep.ymin, -0.3, 1e-6);
const bShrink = sandbox.scopeYBounds({data: new Float32Array([-0.05, 0.05])});  // 0.1 of 0.8: shrinks to step 0.02
check("auto-scale shrinks when the data fill less than a third (ymax)", bShrink.ymax, 0.08, 1e-6);
const bGrow = sandbox.scopeYBounds({data: new Float32Array([-0.2, 0.6])});  // outside: grows to step 0.2, -0.6 to 1.0
check("auto-scale grows when the data leave the range (ymax)", bGrow.ymax, 1.0, 1e-6);
const bFlat = sandbox.scopeYBounds({data: new Float32Array([0.0, 0.0, 0.0])});
check("auto-scale flat zero trace has positive span (1 = yes)", bFlat.ymax > bFlat.ymin ? 1 : 0, 1, 0);
elements["vrange"].value = "1";
fire("vrange");

// ---- dragging on scope canvas to set trigger level -------------------------------------------------------------------
elements["tmode"].value = "auto";
elements["ttype"].value = "edge";
elements["tlevel"].value = "0";
// Scope canvas is 800x300 with margins t, b=30 -> ph = 270 - t, l=60, r=14 -> pw=726; the heights below follow t.
const T = run("scopePlot.m.t"), PH = 300 - T - 30, yOf = v => T + (1 - v) / 2 * PH;  // vrange 1: ymin -1, ymax 1
// A press far from the level line (at +0.5 FS) leaves the trigger alone; a press within 8 px grabs the line.
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: yOf(0.5), pointerId: 1});
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: yOf(0.5), pointerId: 1});
check("a press far from the level line leaves tlevel at 0", parseFloat(elements["tlevel"].value), 0, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: yOf(0) + 3, pointerId: 1});
check("a press 3 px from the line grabs it (FS)", parseFloat(elements["tlevel"].value),
      Math.round(-3 / PH * 2 * 1000) / 1000, 1e-4);
// Drag to -0.5 FS.
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: yOf(-0.5), pointerId: 1});
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: yOf(-0.5), pointerId: 1});
check("dragging to 75% height updates tlevel to -0.5 FS", parseFloat(elements["tlevel"].value), -0.5, 1e-4);
const dragMsg = sent.filter(m => m.type === "scope").pop();
check("trigger drag sends updated level to gateway", dragMsg.level, -0.5, 1e-4);

// Window trigger drag moves the closer bound (twlow or twhigh).
elements["ttype"].value = "window";
elements["twlow"].value = "-0.5";
elements["twhigh"].value = "0.5";
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 200, clientY: yOf(0.5) - 2, pointerId: 2});  // by twhigh
elements["scope"].dispatch("pointermove", {clientX: 200, clientY: yOf(0.75), pointerId: 2});  // to +0.75 FS
elements["scope"].dispatch("pointerup", {clientX: 200, clientY: yOf(0.75), pointerId: 2});
check("window trigger drag adjusts twhigh to +0.75 FS", parseFloat(elements["twhigh"].value), 0.75, 1e-4);
check("window trigger drag leaves twlow unchanged", parseFloat(elements["twlow"].value), -0.5, 1e-4);

// A level outside the visible range (vertical range +-0.1 FS, level 0.5): an edge marker, grabbed there, and a drag
// kept within the visible range.
elements["ttype"].value = "edge";
elements["tlevel"].value = "0.500";
elements["vrange"].value = "0.1";
fire("vrange");
const offMarks = sandbox.scopeLevelMarks();
check("a level above the range is marked at the top edge (1 = above, at the plot's top)",
      offMarks[0].off === "above" && offMarks[0].y === T ? 1 : 0, 1, 0);
check("its label keeps clear of the trigger-time line (1 = clear)", (() => {
    const sm = run("scopeMap"), tx = 60 + (0 - sm.x0) / sm.span * 726;
    return tx < offMarks[0].x - 8 || tx > offMarks[0].x + offMarks[0].w + 6 ? 1 : 0;
})(), 1, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: 700, clientY: T + 4, pointerId: 3});
elements["scope"].dispatch("pointerup", {clientX: 700, clientY: T + 4, pointerId: 3});
check("a press at the top edge away from the marker leaves the level (FS)", parseFloat(elements["tlevel"].value), 0.5, 0);
elements["scope"].dispatch("pointerdown", {button: 0, clientX: offMarks[0].x + 20, clientY: T + 4, pointerId: 4});
check("a press on the edge marker grabs the level into view (FS, 4 px below the top of +-0.1, 4 decimals)",
      parseFloat(elements["tlevel"].value), Math.round((0.1 - 4 / PH * 0.2) * 10000) / 10000, 1e-9);
elements["scope"].dispatch("pointermove", {clientX: 90, clientY: -40, pointerId: 4});  // dragged far above the plot
elements["scope"].dispatch("pointerup", {clientX: 90, clientY: -40, pointerId: 4});
check("a drag past the edge stops at the visible range (FS)", parseFloat(elements["tlevel"].value), 0.1, 1e-9);
// The trigger level's decimals follow the vertical range (the owner's decision; interfaces.md, Section 9).
for (const [range, dec] of [["1", 3], ["0.5", 4], ["0.1", 4], ["0.01", 5], ["0.001", 6]]) {
    elements["vrange"].value = range;
    check(`decimals of the trigger level on +-${range} FS`, run("rangeDecimals()"), dec, 0);
}
check("a level set more finely keeps its decimals (text of 0.00025 on +-1 FS)",
      run("(() => { $(\"vrange\").value = \"1\"; return levelText(0.00025); })()") === "0.00025" ? 1 : 0, 1, 0);
elements["vrange"].value = "1";
fire("vrange");

// The folding panels' summaries and the cursor readouts over the plots.
check("tone summary repeats the tone's state (1 = yes)",
      elements["sum-tone"].textContent === elements["tone-state"].textContent ? 1 : 0, 1, 0);
check("scope summary names the span (1 = yes)", elements["sum-scope"].textContent.length > 0 ? 1 : 0, 1, 0);
check("sources summary says how many play (1 = yes)", /playing/.test(elements["sum-sources"].textContent) ? 1 : 0, 1, 0);
deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));  // a trace again: changed settings dropped the last one
elements.scope.dispatch("pointermove", {clientX: 400, clientY: 100});
const sc = elements["scope-cursor"].textContent;
{
    const out = elements["scope-cursor"];
    let layouts = 0;
    Object.defineProperty(out, "scrollHeight", {configurable: true, get() { ++layouts; return 13; }});
    run("scopeCursor()");
    check("unchanged cursor text and width skip layout", layouts, 0, 0);
    out.readoutKey = null;
    run("scopeCursor()");
    check("changed layout measures the readout once", layouts, 1, 0);
    delete out.scrollHeight;
}
check(`scope readout: time, value and channel 1 ("${sc}") (1 = yes)`, /FS/.test(sc) && /Ch 1/.test(sc) ? 1 : 0, 1, 0);
elements.scope.dispatch("pointerleave", {});
check("scope readout cleared on leaving (1 = yes)", elements["scope-cursor"].textContent === "" ? 1 : 0, 1, 0);
elements.spectrum.dispatch("pointermove", {clientX: 400, clientY: 100});
const spc = elements["spec-cursor"].textContent;
check(`spectrum readout: frequency and levels ("${spc}") (1 = yes)`, /Hz/.test(spc) && /Ch 1 .*dBFS/.test(spc) ? 1 : 0, 1, 0);
elements.spectrum.dispatch("pointerleave", {});
// Both trace cursors leave the canvas alone. New data still repaint it once
// when pointer motion and delivery share an animation frame.
for (const [name, prefix, fn] of [["scope", "scope", "drawScope"], ["spectrum", "spec", "drawSpectrum"]]) {
    const paint = sandbox[fn], canvas = elements[name], hair = elements[prefix + "-hair"];
    let draws = 0;
    sandbox[fn] = () => { ++draws; paint(); };
    canvas.dispatch("pointermove", {clientX: 300, clientY: 100});
    canvas.dispatch("pointermove", {clientX: 310, clientY: 120});
    check(name + " crosshair moves over the retained canvas", !hair.hidden && draws === 0 ? 1 : 0, 1, 0);
    const raf = sandbox.requestAnimationFrame, pending = [];
    sandbox.requestAnimationFrame = cb => pending.push(cb);
    canvas.dispatch("pointermove", {clientX: 320, clientY: 120});
    sandbox.requestDraw(name);
    sandbox.requestAnimationFrame = raf;
    for (const cb of pending) cb();
    check(name + " full draw includes a queued cursor update", draws, 1, 0);
    canvas.dispatch("pointerleave", {});
    canvas.dispatch("pointermove", {clientX: 5, clientY: 5});
    check(name + " leaves no crosshair or extra repaint", hair.hidden && draws === 1 ? 1 : 0, 1, 0);
    sandbox[fn] = paint;
}
// The newest rows: at the top in the waterfall orientation, at the right in the classic one (plot area 60 to 730 by
// 10 to 270 on the 800 by 300 stand-in canvas).
const newest = elements["sg-orient"].value === "waterfall" ? {clientX: 400, clientY: T + 1} : {clientX: 729, clientY: 100};
elements.spectrogram.dispatch("pointermove", newest);
const sgc = elements["sgram-cursor"].textContent;
check(`spectrogram readout: frequency, time and level ("${sgc}") (1 = yes)`,
      /Hz/.test(sgc) && / s/.test(sgc) && /dBFS/.test(sgc) ? 1 : 0, 1, 0);
elements.spectrogram.dispatch("pointermove", {clientX: 5, clientY: 5});
check("outside the plot area: no readout (1 = yes)", elements["sgram-cursor"].textContent === "" ? 1 : 0, 1, 0);
// The readouts sit after their canvases, not in the headings, and in the strip above each plot area (interfaces.md,
// Section 9.2): from 12 px right of where Plot.frame says the y unit ends to the plot area's right edge, as tall as the
// strip less the 5 px above the plot area, at the canvas's top (the stand-in canvas lies at 0, 0).
for (const [canvas, id] of [["scope", "scope-cursor"], ["spectrum", "spec-cursor"], ["spectrogram", "sgram-cursor"]])
    check(`${id} after its canvas and in no heading (1 = yes)`,
          new RegExp(`<canvas id="${canvas}"><\\/canvas>\\s*<span id="${id}" class="small cursor-readout"><\\/span>`)
              .test(html) && !new RegExp(`<div class="plot-head">[^\\n]*id="${id}"`).test(html) ? 1 : 0, 1, 0);
for (const [plot, canvas, id, at] of [["scopePlot", "scope", "scope-cursor", {clientX: 400, clientY: 100}],
                                      ["specPlot", "spectrum", "spec-cursor", {clientX: 400, clientY: 100}],
                                      ["sgramPlot", "spectrogram", "sgram-cursor", newest]]) {
    elements[canvas].dispatch("pointermove", at);
    const g = run(`({u: ${plot}.yUnitRight, l: ${plot}.m.l, pw: ${plot}.pw, t: ${plot}.m.t})`), s = elements[id].style;
    // the first line where the one line stood (13 px, its foot 5 px above the plot area), the height its lines take
    const want = {left: `${g.u + 12}px`, top: "0px", width: `${Math.max(0, g.l + g.pw - (g.u + 12))}px`,
                  height: "auto", lineHeight: "13px", paddingTop: `${Math.max(0, g.t - 5 - 13)}px`};
    check(`${id} in the strip above the plot area, right of the y unit (left ${s.left}, top ${s.top}, width ${s.width}, ` +
          `line ${s.lineHeight}, padding ${s.paddingTop}; the unit ends at ${g.u}; 1 = as computed)`,
          g.u > g.l && Object.keys(want).every(k => s[k] === want[k]) ? 1 : 0, 1, 0);
    elements[canvas].dispatch("pointerleave", {});
}

// The units named per channel come from the channels ticked alone ("Ch 3 FS" of a channel not drawn says nothing),
// every channel's while none is ticked
check(`units named only for the channels ticked: 1 and 2 of 4 (${run("chanRows(4, c => 'FS', c => c < 2).map(r => r[0]).join()")}; 1 = Ch 1, Ch 2)`,
      run("chanRows(4, c => 'FS', c => c < 2).map(r => r[0]).join()") === "Ch 1,Ch 2" ? 1 : 0, 1, 0);
check("  none ticked: every channel's (1 = all four)", run("chanRows(4, c => 'FS', () => false).length") === 4 ? 1 : 0, 1, 0);

// A readout that needs three lines (scrollHeight as a browser would give it) grows the strip above the scope's plot
// area by two lines, 26 px, while the pointer stays on it; on leaving, the strip goes back (the user's choice: the
// readouts may change the layout)
{
    const t0 = run("scopePlot.readoutTop0 ?? scopePlot.m.t");
    // the scope's panel, 300 px tall, as the canvas's closest .panel (the user's choice: the panel grows)
    const panelStub = {style: {}, getBoundingClientRect: () => ({height: 300})};
    elements.scope.closest = sel => (sel === ".panel" ? panelStub : null);
    elements["scope-cursor"].scrollHeight = Math.max(0, t0 - 5 - 13) + 3 * 13;
    elements.scope.dispatch("pointermove", {clientX: 400, clientY: 100});
    check(`a readout of three lines: the strip above the scope's plot area grows by two lines (top margin ${run("scopePlot.m.t")}, was ${t0})`,
          run("scopePlot.m.t") - t0, 26, 0);
    check(`  the panel taller by the two lines, the plot area keeping its height (min-height ${panelStub.style.minHeight}; 1 = 326px)`,
          panelStub.style.minHeight === "326px" ? 1 : 0, 1, 0);
    check("  its parts kept whole (1 = each in a span that does not break)",
          /^<span class="ro-part">/.test(elements["scope-cursor"].innerHTML) ? 1 : 0, 1, 0);
    elements.scope.dispatch("pointerleave", {});
    check("  the pointer gone: the strip back to its own height (top margin)", run("scopePlot.m.t"), t0, 0);
    check("  and the panel's min-height gone (1 = yes)", panelStub.style.minHeight === "" ? 1 : 0, 1, 0);
    delete elements.scope.closest;
    elements["scope-cursor"].scrollHeight = 0;
}

// ---- the measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------
// A value keeps to MT_NUM (10) characters: its row's decimals, fewer while too long, then scientific notation.
console.log("the measurements tables in a fixed layout");
for (const [v, dec, want] of [[1000.02, 2, "1000.02"], [123456.789, 3, "123456.789"], [1234567.891, 3, "1234567.89"],
                             [-1234567.891, 3, "-1234567.9"], [12345678901, 2, "1.2346e+10"],
                             [-12345678901, 2, "-1.235e+10"], [0.0000123, 5, "0.00001"], [null, 2, "-"]])
    check(`mtFit(${v}, ${dec}) is "${want}" (1 = yes; got "${run(`mtFit(${v}, ${dec})`)}")`,
          run(`mtFit(${v}, ${dec})`) === want ? 1 : 0, 1, 0);
// The columns of both tables, from the colgroup: their widths in characters.
const mtCols = id => [...elements[id].innerHTML.matchAll(/<col style="width: (\d+)ch">/g)].map(x => +x[1]);
const extreme = (f, k) => ({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
    complete: false, hold: false, data_seconds: 1.0, source: "engine", run_state: "running",
    measurements: {
        waveform: [0, 1].map(() => ({mean: 0.001 * k, rms: 0.07 * k, ac_rms: 0.07 * k, max: 0.1 * k, min: -0.1 * k,
                                     pp: 0.2 * k, crest: 1.414 * k, rms_dbfs: -20 * k, freq_hz: f})),
        spectrum: [0, 1].map(() => ({f1_hz: f, level_dbfs: -20 * k, harmonics: [{n: 2, dbc: -61.3 * k}],
            thd_pct: 0.086 * k, thd_db: -61.3, thdn_pct: 65.7 * k, thdn_db: -3.6, sinad_db: 3.6, snr_db: 5.7,
            enob: 4.6, noise_dbfs: -31.6 * k, noise_density_db: -130 * k, noise_a_dbfs: -33 * k, snr_a_db: 7,
            band_hz: [20, 20000]}))}});
deliver(JSON.stringify(extreme(1000.02, 1)));
const colsSmall = {wave: mtCols("m-wave"), spec: mtCols("m-spec"), width: elements["m-wave"].style.width};
deliver(JSON.stringify(extreme(123456789.123, 1e6)));
const colsLarge = {wave: mtCols("m-wave"), spec: mtCols("m-spec"), width: elements["m-wave"].style.width};
check(`both tables share their columns: label ${colsSmall.wave[0]} ch, channels ${colsSmall.wave.slice(1).join(" and ")} ch, ` +
      `table ${colsSmall.width} (1 = yes)`,
      colsSmall.wave.length === 3 && colsSmall.wave.join() === colsSmall.spec.join() &&
      elements["m-spec"].style.width === colsSmall.width ? 1 : 0, 1, 0);
check(`values a million times larger leave every column as it was (${colsLarge.wave.join(", ")} ch; 1 = yes)`,
      colsLarge.wave.join() === colsSmall.wave.join() && colsLarge.spec.join() === colsSmall.spec.join() &&
      colsLarge.width === colsSmall.width ? 1 : 0, 1, 0);
{
    const texts = ["m-wave", "m-spec"].flatMap(id => mtRows(id).flatMap(r => r.cells.map(c => c.t)));
    const longest = texts.reduce((a, t) => t.length > a.length ? t : a, "");
    check(`and every value keeps to 10 characters (longest "${longest}", ${longest.length})`,
          longest.length <= 10 ? 1 : 0, 1, 0);
    const freq = (mtRows("m-wave").find(r => r.label === "Frequency (Hz)") || {cells: [{}]}).cells[0].t;
    check(`a frequency of 123456789.123 Hz, two decimals asked, reads "${freq}" (1 = 123456789, decimals dropped)`,
          freq === "123456789" ? 1 : 0, 1, 0);
    check(`its cell's tooltip holds the full value (1 = yes)`,
          /<td class="mt-label">Frequency \(Hz\)<\/td><td class="num" title="123456789.1 Hz">/
              .test(elements["m-wave"].innerHTML) ? 1 : 0, 1, 0);
}
// In full scale every channel shares each row's unit: the labels carry it, the cells have no unit slot, the label
// column is 13 characters and a channel's 10 + 1, so two channels take 35 characters (the side column holds them).
check(`in full scale the units are shared: label column 13 and channel columns 11 characters (${colsSmall.wave.join(", ")})`,
      colsSmall.wave.join() === "13,11,11" ? 1 : 0, 1, 0);
check("and the table is 35 characters wide", parseFloat(colsSmall.width), 35, 0);
check("the unit in the label, the cells without a slot (Level (dBFS); 1 = yes)",
      (() => { const r = mtRows("m-spec").find(x => x.label === "Level (dBFS)");
               return r && r.cells.length === 2 && r.cells.every(c => c.u === null); })() ? 1 : 0, 1, 0);
deliver(JSON.stringify(extreme(1000.02, 1)));

// ---- multitone TD+N and crosstalk rows in spectrum measurement table -------------------------------------------------
deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
    complete: false, hold: false, data_seconds: 1.0, source: "engine", run_state: "running",
    measurements: {waveform: [], spectrum: [
        {f1_hz: 1000, level_dbfs: -6, harmonics: [], thd_pct: 0, thd_db: -120, thdn_pct: 0.01, thdn_db: -80,
         sinad_db: 80, snr_db: 80, enob: 13, noise_dbfs: -86, noise_density_db: -129, noise_a_dbfs: -88,
         snr_a_db: 82, dynamic_range_db: null, dynamic_range_a_db: null, intermod: null,
         dim: {fq_hz: 3150, fs_hz: 15000, level_q_dbfs: -4, level_s_dbfs: -18,
               products: [], d2_pct: 0.0123, d3_pct: 0.0045, dim_pct: 0.0131, dim_db: -77.7},
         multitone: {tones: 4, total_dbfs: -6, tdn_pct: 0.0316, tdn_db: -70.0}, crosstalk: null, band_hz: [20, 20000]},
        {f1_hz: 1000, level_dbfs: -86, harmonics: [], thd_pct: 0, thd_db: -120, thdn_pct: 0.1, thdn_db: -60,
         sinad_db: 60, snr_db: 60, enob: 10, noise_dbfs: -96, noise_density_db: -139, noise_a_dbfs: -98,
         snr_a_db: 12, dynamic_range_db: null, dynamic_range_a_db: null, intermod: null, dim: null,
         multitone: null, crosstalk: {from_channel: 0, freq_hz: 1000, db: -80.0}, band_hz: [20, 20000]}
    ]}}));
check("spectrum table shows DIM rows when present (1 = yes)",
      /<td class="mt-label">DIM \(%\)<\/td><td class="num"[^>]*><span class="mt-n">0\.0131<\/span>/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">DIM \(dB\)<\/td><td class="num"[^>]*><span class="mt-n">-77\.7<\/span>/
          .test(elements["m-spec"].innerHTML) ? 1 : 0, 1, 0);
check("spectrum table shows Multitone TD+N row when present (1 = yes)",
      /<td class="mt-label">Multitone TD\+N \(dB\)<\/td><td class="num"[^>]*><span class="mt-n">-70.0<\/span>/
          .test(elements["m-spec"].innerHTML) ? 1 : 0, 1, 0);
check("spectrum table shows Crosstalk row when present (1 = yes)",
      /<td class="mt-label">Crosstalk \(dB\)<\/td>(<td class="num"[^>]*>.*?<\/td>)*?<td class="num"[^>]*><span class="mt-n">-80.0<\/span>/
          .test(elements["m-spec"].innerHTML) ? 1 : 0, 1, 0);
check("MAIN-6: the intermodulation and dynamic-range rows, shown before, stay with '-' (1 = yes)",
      /<td class="mt-label">IMD method<\/td><td class="num"><span class="mt-n">-<\/span>/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">Dynamic range, tone at -60 dBFS \(dB\)<\/td><td class="num"><span class="mt-n">-<\/span>/
          .test(elements["m-spec"].innerHTML)
      ? 1 : 0, 1, 0);
// Subsequent non-DIM readout: DIM rows stay with '-' (MAIN-6).
deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
    complete: false, hold: false, data_seconds: 1.0, source: "engine", run_state: "running",
    measurements: {waveform: [], spectrum: [
        {f1_hz: 1000, level_dbfs: -6, harmonics: [], thd_pct: 0, thd_db: -120, thdn_pct: 0.01, thdn_db: -80,
         sinad_db: 80, snr_db: 80, enob: 13, noise_dbfs: -86, noise_density_db: -129, noise_a_dbfs: -88,
         snr_a_db: 82, dynamic_range_db: null, dynamic_range_a_db: null, intermod: null, dim: null,
         multitone: null, crosstalk: null, band_hz: [20, 20000]}
    ]}}));
check("MAIN-6: DIM rows stay with '-' after a non-DIM readout (1 = yes)",
      /<td class="mt-label">DIM \(%\)<\/td><td class="num"[^>]*><span class="mt-n">-<\/span>/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">DIM \(dB\)<\/td><td class="num"[^>]*><span class="mt-n">-<\/span>/
          .test(elements["m-spec"].innerHTML) ? 1 : 0, 1, 0);

// ---- Reset counters in the Engine panel (command 66 through the gateway's counters message) ---------------------------
fire("counters-reset");
const cr = sent.filter(m => m.type === "counters").pop();
check("Reset counters sends a counters reset for the input (1 = yes)",
      cr && cr.action === "reset" && cr.streams === "input" ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(baseState)),
                                     {counters_message: "input counters reset at 12:00:00"})));
check("the plain confirmation \"input counters reset at 12:00:00\" is not shown, its line kept (1 = empty)",
      elements["counters-msg"].textContent === "" && !elements["counters-msg"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(baseState)),
                                     {counters_message: "input counters: no such stream open"})));
check("the engine's refusal shows under the button, in the error colour (1 = yes)",
      elements["counters-msg"].textContent === "input counters: no such stream open" &&
      /status-error/.test(elements["counters-msg"].className) ? 1 : 0, 1, 0);

// ---- the tone and source fields follow the gateway's state (usability review 1.6) ------------------------------------
const followed = JSON.parse(JSON.stringify(baseState));
followed.tone.dbfs = -33; followed.tone.requested_freq_hz = 1234;
const ks = parseInt(elements["src-slot"].value, 10);
followed.sources[ks].level_db = -17;
deliver(JSON.stringify(followed));
check("tone level follows a change made on another page (dBFS)", parseFloat(elements.level.value), -33, 0);
check("tone frequency follows (Hz)", parseFloat(elements.freq.value), 1234, 0);
check("source level follows (dBFS)", parseFloat(elements["src-level"].value), -17, 0);
elements.level.value = "-10";
elements.level.dataset.edited = "1";  // the user typed it and has not sent it yet
followed.tone.dbfs = -40;
deliver(JSON.stringify(followed));
check("an unsent edit is kept against the state (dBFS)", parseFloat(elements.level.value), -10, 0);
fire("tone-toggle");
const toneSent = sent.filter(m => m.type === "tone").pop();
check("Start sends the edited level (dBFS)", toneSent.dbfs, -10, 0);
check("and the edit counts as sent (1 = cleared)", elements.level.dataset.edited ? 0 : 1, 1, 0);
deliver(JSON.stringify(followed));
check("after sending, the field follows the state again (dBFS)", parseFloat(elements.level.value), -40, 0);
// ---- the engine's scope and spectrum replies, and fields following the gateway (usability review 2.1) ---------------
const replied = JSON.parse(JSON.stringify(baseState));
replied.scope.message = "refused: trigger channel not in input";
replied.spectrum.message = "spectrum set; cross-spectrum set";
replied.measure.f_hi = 15000;
deliver(JSON.stringify(replied));
check("a scope refusal shows under the Scope panel (1 = shown, error colour)",
      !elements["scope-msg"].hidden && /status-error/.test(elements["scope-msg"].className) ? 1 : 0, 1, 0);
check("a plain spectrum confirmation is not shown, its line kept empty (1 = empty, not hidden)",
      elements["spec-msg"].textContent === "" && !elements["spec-msg"].hidden ? 1 : 0, 1, 0);
check("the reply lines keep one reserved line (1 = msg-line on scope-msg and spec-msg)",
      /\bmsg-line\b/.test(elements["scope-msg"].className) && /\bmsg-line\b/.test(elements["spec-msg"].className) ?
      1 : 0, 1, 0);
replied.scope.message = "scope set; trigger tone silent";
replied.spectrum.message = "spectrum set; cross-spectrum refused: cross pair: the same channel";
deliver(JSON.stringify(replied));
check("a scope warning shows in the caution colour (1 = yes)",
      !elements["scope-msg"].hidden && /status-warning/.test(elements["scope-msg"].className) ? 1 : 0, 1, 0);
check("a cross-spectrum refusal shows under the Spectrum panel (1 = shown)",
      elements["spec-msg"].textContent.includes("refused") && !elements["spec-msg"].hidden ? 1 : 0, 1, 0);
check("its full text is the line's title (1 = yes)",
      elements["spec-msg"].title === elements["spec-msg"].textContent ? 1 : 0, 1, 0);
check("the band field follows the gateway's value (Hz)", parseFloat(elements["m-fhi"].value), 15000, 0);

// ---- replies by origin and kind (interfaces.md, Section 8.3; ui_audit.md, decision 4, MAIN-8, MAIN-10, MAIN-13) ----
// A reply stored in the state shows only when the state's replies name this page's connection, do not tag it (the
// gateway's own) or are absent, and only a refusal (error colour) or a warning (caution colour), never a plain
// confirmation.
{  // a block of its own: its names stay here
console.log("replies by origin and kind");
deliver(JSON.stringify({type: "page", id: 5}));
check("the page message is taken: this page is connection 5", run("ScmReplies.page"), 5, 0);
const tagged = (fields, replies) => {
    const s = Object.assign(JSON.parse(JSON.stringify(baseState)), fields);
    if (replies !== undefined) s.replies = replies;
    return s;
};
const withMsg = (path, text) => {  // the base state with one reply set at a path of one or two keys
    const s = JSON.parse(JSON.stringify(baseState)), keys = path.split(".");
    let o = s;
    for (const k of keys.slice(0, -1)) o = o[k];
    o[keys[keys.length - 1]] = text;
    return s;
};
const line = id => ({text: elements[id].textContent, error: /status-error/.test(elements[id].className),
                     warning: /status-warning/.test(elements[id].className), kept: !elements[id].hidden});
let st = withMsg("scope.message", "refused: trigger channel not in input");
st.replies = {"scope.message": 9};
deliver(JSON.stringify(st));
check("a scope refusal that answers page 9's request: not shown, its line kept (1 = empty)",
      line("scope-msg").text === "" && line("scope-msg").kept ? 1 : 0, 1, 0);
st.replies = {"scope.message": 5};
deliver(JSON.stringify(st));
check("the same refusal answering this page's request: shown, error colour (1 = yes)",
      line("scope-msg").text.startsWith("refused") && line("scope-msg").error ? 1 : 0, 1, 0);
st.replies = {};
deliver(JSON.stringify(st));
check("a tagging gateway's reply without a tag, the gateway's own: shown, as on every page (1 = yes)",
      line("scope-msg").text.startsWith("refused") && line("scope-msg").error ? 1 : 0, 1, 0);
st.replies = {"scope.message": -2};
deliver(JSON.stringify(st));
check("a reply tagged -2, a request over an HTTP route: not shown (1 = empty)", line("scope-msg").text === "" ? 1 : 0, 1, 0);
delete st.replies;
deliver(JSON.stringify(st));
check("a state without replies: shown as before (1 = yes)", line("scope-msg").text.startsWith("refused") ? 1 : 0, 1, 0);
// the tone: the Generator page's refusal does not show here (MAIN-10); this page's plain confirmation does not (MAIN-13)
st = withMsg("tone.message", "refused: no output stream");
st.replies = {"tone.message": 9};
deliver(JSON.stringify(st));
check("a tone refusal of page 9's request: not in the tone's line or its summary (1 = yes)",
      !elements["tone-state"].innerHTML.includes("refused") && !elements["sum-tone"].textContent.includes("refused") ? 1 : 0, 1, 0);
st.replies = {"tone.message": 5};
deliver(JSON.stringify(st));
check("this page's tone refusal: in the summary, in the error colour (1 = yes)",
      elements["sum-tone"].textContent.includes("(refused: no output stream)") &&
      /status-error/.test(elements["sum-tone"].className) ? 1 : 0, 1, 0);
st.tone.message = "tone set";
deliver(JSON.stringify(st));
check("this page's plain confirmation \"tone set\": not shown (1 = the summary reads Off alone)",
      elements["sum-tone"].textContent === "Off" && !/status-/.test(elements["sum-tone"].className) ? 1 : 0, 1, 0);
st.tone.message = "held at the level limit";
deliver(JSON.stringify(st));
check("this page's warning \"held at the level limit\": shown in the caution colour (1 = yes)",
      elements["sum-tone"].textContent.includes("(held at the level limit)") &&
      /status-warning/.test(elements["sum-tone"].className) ? 1 : 0, 1, 0);
// the chosen source's reply
const kSrc = parseInt(elements["src-slot"].value, 10);
st = JSON.parse(JSON.stringify(baseState));
st.sources[kSrc].message = "refused: output queue full";
st.replies = {[`sources.${kSrc}.message`]: 9};
deliver(JSON.stringify(st));
check("a source refusal of page 9's request: not in the sources' line (1 = yes)",
      !line("src-state").text.includes("refused") ? 1 : 0, 1, 0);
st.replies = {[`sources.${kSrc}.message`]: 5};
deliver(JSON.stringify(st));
check("this page's source refusal: in the sources' line, error colour (1 = yes)",
      line("src-state").text.includes(`Source ${kSrc + 1}: refused: output queue full.`) && line("src-state").error ? 1 : 0,
      1, 0);
check(`MAIN-19: what plays, its level a peak, and the reply after a separator ("${line("src-state").text}"; 1 = yes)`,
      line("src-state").text === `Source 3: square, -20.0 dBFS peak \u00b7 Source ${kSrc + 1}: refused: output queue full.` ?
      1 : 0, 1, 0);
st.sources[kSrc].message = "source set";
deliver(JSON.stringify(st));
check("this page's \"source set\": not shown (1 = yes)", !line("src-state").text.includes("source set") ? 1 : 0, 1, 0);
st.sources[kSrc].message = "bursts kept; they start with the source";
deliver(JSON.stringify(st));
check("this page's \"bursts kept; …\": a warning in the caution colour (1 = yes)",
      line("src-state").text.includes("bursts kept") && line("src-state").warning ? 1 : 0, 1, 0);
// a CCIF multitone playing in the chosen slot (plan Section 123): its fields follow, its line names it
st = JSON.parse(JSON.stringify(baseState));
st.sources[kSrc] = Object.assign(st.sources[kSrc], {kind: "multitone", sub: 0, level_db: -20, applied_db: -20,
    tones: [[19000, -20 + 20 * Math.log10(0.5)], [20000, -20 + 20 * Math.log10(0.5)]], signal: "ccif", info: 2,
    on: true, playing: true, message: ""});
deliver(JSON.stringify(st));
check("a CCIF multitone in the state: the list, tones, levels and level follow (1 = yes)",
      elements["src-signal"].value === "ccif" && elements["src-tones"].value === "19000 20000" &&
      elements["src-tone-db"].value === "0 0" && Number(elements["src-level"].value) === -20 ? 1 : 0, 1, 0);
check(`  its line: the signal and the peak of the sum ("${line("src-state").text}"; 1 = yes)`,
      line("src-state").text.includes(`Source ${kSrc + 1}: multitone, CCIF, -20.0 dBFS peak of the sum, ` +
                                      "crest factor 2.00") ? 1 : 0, 1, 0);
st.sources[kSrc].signal = undefined;
deliver(JSON.stringify(st));
check("  the state without a name: the list on Custom (1 = yes)", elements["src-signal"].value === "" ? 1 : 0, 1, 0);
// Reset counters: the Generator page's reset does not show under this page's button (MAIN-8)
deliver(JSON.stringify(tagged({counters_message: "output counters: no such stream open"}, {counters_message: 9})));
check("the Generator page's counters refusal: not under this page's Reset counters (1 = empty)",
      line("counters-msg").text === "" ? 1 : 0, 1, 0);
deliver(JSON.stringify(tagged({counters_message: "input counters: no such stream open"}, {counters_message: 5})));
check("this page's counters refusal: shown, error colour (1 = yes)",
      line("counters-msg").text === "input counters: no such stream open" && line("counters-msg").error ? 1 : 0, 1, 0);
// The replies to the Input panel's own buttons on its line (the enhancements' switch, sent from the page itself)...
fire("proc-restore");
const inReply = (text, page) => {
    deliver(JSON.stringify(tagged({input_message: text}, page === undefined ? undefined : {input_message: page})));
    return line("proc-reply");
};
check("this page's plain \"input shared, raw\": not shown (1 = yes)",
      !inReply("input shared, raw", 5).text.includes("input shared") ? 1 : 0, 1, 0);
let ir = inReply("reopen failed; input as before", 5);
check("this page's \"reopen failed; input as before\": shown, error colour (1 = yes)",
      ir.text.startsWith("reopen failed; input as before") && ir.error ? 1 : 0, 1, 0);
check("the same reply to page 9's request: not shown (1 = yes)",
      !inReply("reopen failed; input as before", 9).text.includes("reopen failed") ? 1 : 0, 1, 0);
ir = inReply("no effect on device; undone", 5);
check("this page's \"no effect on device; undone\": a warning (1 = yes)", ir.text.startsWith("no effect") && ir.warning ? 1 : 0, 1, 0);
ir = inReply("reopening the input", 5);
check("\"reopening the input\" while the engine works: shown, no colour (1 = yes)",
      ir.text.startsWith("reopening the input") && !ir.error && !ir.warning ? 1 : 0, 1, 0);
check("  and not on the Settings dialog's line (1 = empty)", line("dev-reply").text === "" ? 1 : 0, 1, 0);
// ...and the replies to the Settings dialog's requests on the dialog's line, the input's and the output's (settings.js)
fire("in-reopen");  // a request of the dialog's about the input
ir = inReply("reopen failed; input as before", 5);
check("the dialog's request: its refusal on the dialog's line, in the error colour (1 = yes)",
      line("dev-reply").text === "reopen failed; input as before" && line("dev-reply").error ? 1 : 0, 1, 0);
check("  and not on the Input panel's (1 = empty)", ir.text === "" ? 1 : 0, 1, 0);
deliver(JSON.stringify(tagged({output_message: "output exclusive"}, {output_message: 5})));
check("this page's plain \"output exclusive\": not shown (1 = yes)",
      !line("dev-reply").text.includes("output exclusive") ? 1 : 0, 1, 0);
deliver(JSON.stringify(tagged({output_message: "reopen failed; output as before"}, {output_message: 5})));
check("this page's \"reopen failed; output as before\": shown on the dialog's line, error colour (1 = yes)",
      line("dev-reply").text.startsWith("reopen failed; output as before") && line("dev-reply").error ? 1 : 0, 1, 0);
deliver(JSON.stringify(baseState));
}
// ---- empty fields are named, not sent (usability review 2.8) -------------------------------------------------------
const nTone = sent.filter(m => m.type === "tone").length;
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(baseState)), {})));
elements.level.value = "";
elements.level.dataset.edited = "1";
fire("tone-toggle");
check("Start with an empty level sends nothing (count of tone messages)", sent.filter(m => m.type === "tone").length - nTone, 0, 0);
check("and names the field next to the button (1 = yes)",
      /level/i.test(elements["tone-msg"].textContent) && /status-error/.test(elements["tone-msg"].className) ? 1 : 0, 1, 0);
elements.level.value = "-20";
fire("tone-toggle");
check("with the level filled in, Start sends (count)", sent.filter(m => m.type === "tone").length - nTone, 1, 0);
check("and the note goes (1 = empty)", elements["tone-msg"].textContent === "" ? 1 : 0, 1, 0);
// ---- data that stopped coming (usability review 3.1) ----------------------------------------------------------------
deliver(JSON.stringify({type: "readout", peaks: [{channel: 0, freq_hz: 1000.01, level_dbfs: -20.0}], triggered: true,
    missed_frames: 0, segments: 4, target: 0, complete: false, hold: false, data_seconds: 0.4, run_state: "running",
    source: "engine",
    measurements: {waveform: [{mean: 0.001, rms: 0.0707, ac_rms: 0.0707, max: 0.1, min: -0.1, pp: 0.2, crest: 1.414,
                               rms_dbfs: -20.0, freq_hz: 1000.02}],
                   spectrum: [{f1_hz: 1000.0, level_dbfs: -20.0, harmonics: [{n: 2, freq_hz: 2000, dbc: -61.3}],
                               thd_pct: 0.086, thd_db: -61.3, thdn_pct: 0.1, thdn_db: -60, sinad_db: 60, snr_db: 75,
                               enob: 9.4, noise_dbfs: -95, noise_density_db: -138, band_hz: [20, 20000]}]}}));
const rowsLive = {wave: (elements["m-wave"].innerHTML.match(/<tr>/g) || []).length,
                  spec: (elements["m-spec"].innerHTML.match(/<tr>/g) || []).length};
const noEngine = JSON.parse(JSON.stringify(baseState));
noEngine.engine = null;
deliver(JSON.stringify(noEngine));
run("scopePlot.ctx").texts = [];
intervals.forEach(fn => fn());  // the page's once-a-second check
check("without the engine, the readouts say since when there has been no data (1 = yes)",
      /^no data since \d\d:\d\d:\d\d: no engine$/.test(elements["m-source"].textContent) &&
      elements.peaks.title === elements["m-source"].textContent ? 1 : 0, 1, 0);
check(`MAIN-6: the largest tones keep their line per channel with "-" ("${elements.peaks.textContent}"; 1 = yes)`,
      elements.peaks.textContent === "Channel 1: largest tone - Hz, - dBFS" ? 1 : 0, 1, 0);
{
    const cells = id => [...elements[id].innerHTML.matchAll(/<span class="mt-n">([^<]*)<\/span>/g)].map(x => x[1]);
    const rows = id => (elements[id].innerHTML.match(/<tr>/g) || []).length;
    check(`MAIN-6: the measurement tables keep their rows (${rows("m-wave")} and ${rows("m-spec")}; before ` +
          `${rowsLive.wave} and ${rowsLive.spec}), every cell "-" (1 = yes)`,
          rows("m-wave") === rowsLive.wave && rows("m-spec") === rowsLive.spec && cells("m-wave").length > 0 &&
          cells("m-wave").concat(cells("m-spec")).every(t => t === "-") ? 1 : 0, 1, 0);
}
check("and the scope plot says so too (1 = yes)",
      (run("scopePlot.ctx").texts || []).some(t => /^no data since/.test(t)) ? 1 : 0, 1, 0);
deliver(JSON.stringify(baseState));
intervals.forEach(fn => fn());
run("scopePlot.ctx").texts = [];
sandbox.requestDraw();
check("with the engine back, the plot no longer says it (1 = gone)",
      (run("scopePlot.ctx").texts || []).some(t => /^no data since/.test(t)) ? 0 : 1, 1, 0);

// ---- physical units (interfaces.md, Section 22.6; framework_plan.md, Eqs. 75, 76 and 79) ----------------------------
// A stand-in calibration in the state message: input channel 1 with K = 2 V/FS and L_FS = 120 dB SPL, channel 2 with
// neither, so that channel 2 stays in full scale under every choice and says so.
// The measurements tables in a fixed layout (interfaces.md, Section 9.4): a row is its label, then per channel the value
// and its unit slot. mtRows gives every row of a table as {label, cells: [{t, u}]}.
function mtRows(id) {
    return [...elements[id].innerHTML.matchAll(/<tr><td class="mt-label">(.*?)<\/td>(.*?)<\/tr>/g)].map(r => ({
        label: r[1],
        cells: [...r[2].matchAll(/<td class="num"[^>]*><span class="mt-n">(.*?)<\/span>(?:<span class="mt-u">(.*?)<\/span>)?<\/td>/g)]
            .map(c => ({t: c[1], u: c[2] === undefined ? null : c[2]}))}));
}
const mtCellsOf = (id, label) => (mtRows(id).find(r => r.label === label) || {cells: []}).cells;
console.log("physical units");
const K1 = 2, LFS1 = 120, P0 = 20e-6;
const DBV1 = 20 * Math.log10(K1 / Math.SQRT2), DBU = -20 * Math.log10(Math.sqrt(0.6));  // Eq. (76)
const PA1 = Math.SQRT2 * P0 * Math.pow(10, LFS1 / 20);  // Pa per FS: a full-scale sine is L_FS dB SPL (Eq. 79)
const calibration = (k2, extra) => Object.assign({name: "bench", note: "", f_cal_hz: 1000, files: ["bench"],
    instruments: "", outputs: [], compensation: {on: false, tolerance_db: 0.1, loaded: []}, volume_ok: true,
    volume_message: "", message: "", reading: null,
    inputs: [{channel: 0, k_v_per_fs: K1, fs_spl_db: LFS1, date: null, curve: null},
             {channel: 1, k_v_per_fs: k2, fs_spl_db: null, date: null, curve: null}]}, extra || {});
const calState = Object.assign(JSON.parse(JSON.stringify(baseState)), {calibration: calibration(null)});
deliver(JSON.stringify(calState));
const choose = sys => { elements.units.value = sys; fire("units"); };
// what a plot draws, all of it: its margins painted again (keepAxes paints them only when they change; Section 9.9)
const texts = plot => {
    run(plot + ".ctx").texts = [];
    run(plot + ".marginSig = null");
    sandbox.requestDraw();
    return run(plot + ".ctx").texts || [];
};
// The cells of a measurements row named "Label (unit)" or "Label (unit or unit)": the row of that label whose cells'
// units are the ones named (the units sit in the cells now, Section 9.4), each cell as the page wrote it before the
// fixed layout, the number alone, or with its unit where the row's channels differ in unit.
function rowCells(id, name) {
    const shared = mtRows(id).find(r => r.label === name);  // the units shared, in the label
    if (shared) return shared.cells.map(c => c.t);
    const m = /^(.*) \((.*)\)$/.exec(name);
    const label = m ? m[1] : name, units = m ? m[2].split(" or ") : null;
    const row = mtRows(id).find(r => r.label === label && (!units ||
        (new Set(r.cells.map(c => c.u)).size === units.length && r.cells.every(c => units.includes(c.u)))));
    if (!row) return [];
    const same = new Set(row.cells.map(c => c.u)).size <= 1;
    return row.cells.map(c => same || c.t === "-" ? c.t : `${c.t} ${c.u}`);
}
const cellNum = (id, name, c) => parseFloat(rowCells(id, name)[c]);
const calReadout = () => {
    const wave = {mean: 0.001, rms: 0.0707, ac_rms: 0.0707, max: 0.1, min: -0.1, pp: 0.2, crest: 1.414, rms_dbfs: -20,
                  freq_hz: 1000};
    const spec = {f1_hz: 1000, level_dbfs: -20, harmonics: [{n: 2, freq_hz: 2000, dbc: -61.3}], thd_pct: 0.086,
                  thd_db: -61.3, thdn_pct: 0.1, thdn_db: -60, sinad_db: 60, snr_db: 75, enob: 9.4, noise_dbfs: -95,
                  noise_density_db: -138, noise_a_dbfs: -97, snr_a_db: 77, band_hz: [20, 20000]};
    deliver(JSON.stringify({type: "readout", triggered: true, missed_frames: 0, segments: 4, target: 0, complete: false,
        hold: false, data_seconds: 0.4, run_state: "running", source: "engine",
        peaks: [{channel: 0, freq_hz: 1000, level_dbfs: -20}, {channel: 1, freq_hz: 1000, level_dbfs: -20}],
        measurements: {waveform: [wave, wave], spectrum: [spec, spec]}}));
};
calReadout();
deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));
check("a calibration with K and L_FS offers full scale, dBV, dBu and dB SPL (options)", elements.units.options.length, 4, 0);
check("full scale stays the default (1 = full scale in force)", run("CalUnits.system()") === "fs" ? 1 : 0, 1, 0);
check("in full scale the calibrated channel keeps FS and dBFS (1 = yes)",
      run("linUnit(0)") === "FS" && run("lvlUnit(0)") === "dBFS" && run("lvlOffset(0)") === 0 ? 1 : 0, 1, 0);
check("in full scale the table reads as before (Level (dBFS), channel 1)", cellNum("m-spec", "Level (dBFS)", 0), -20, 0);

choose("dbv");
check("dBV: channel 1's level offset, 20 log10(K / sqrt 2) (dB, Eq. 76)", run("lvlOffset(0)"), DBV1, 1e-12);
check("dBV: channel 1's factor, K (V/FS, Eq. 75)", run("linFactor(0)"), K1, 0);
check("dBV: channel 2 without K stays in full scale (offset dB)", run("lvlOffset(1)"), 0, 0);
check("dBV: units of channel 1 V and dBV, of channel 2 FS and dBFS (1 = yes)",
      run("linUnit(0)") === "V" && run("lvlUnit(0)") === "dBV" && run("linUnit(1)") === "FS" &&
      run("lvlUnit(1)") === "dBFS" ? 1 : 0, 1, 0);
check("dBV: the peaks name each channel's unit (1 = -16.99 dBV and -20.00 dBFS)",
      elements.peaks.textContent.includes("-16.99 dBV") && elements.peaks.textContent.includes("-20.00 dBFS") ? 1 : 0, 1, 0);
check("dBV: table, level of channel 1 (dBV)", cellNum("m-spec", "Level (dBV or dBFS)", 0), -20 + DBV1, 0.005);
check("dBV: table, level of channel 2 stays (dBFS)", cellNum("m-spec", "Level (dBV or dBFS)", 1), -20, 0);
check("dBV: table cells name their units where the channels differ (1 = dBV and dBFS)",
      mtCellsOf("m-spec", "Level").map(c => c.u).join() === "dBV,dBFS" ? 1 : 0, 1, 0);
check(`dBV, channels in different units: the labels carry none, every cell a unit slot of 8 characters for ` +
      `dBFS/\u221aHz, channel columns of 10 + 1 + 8 + 1 (${mtCols("m-wave").join(", ")})`,
      mtCols("m-wave").join() === "13,20,20" && mtRows("m-spec").every(r => r.cells.every(c => c.u !== null)) ? 1 : 0,
      1, 0);
// Values in volts take the row's SI prefix (0.1414 V reads 141.40 mV), with the resolution of full scale's decimals.
check("dBV: table, AC RMS of channel 1, K x with the row's prefix (mV)", cellNum("m-wave", "AC RMS (mV or FS)", 0),
      K1 * 0.0707 * 1e3, 0.005);
check("dBV: table, AC RMS of channel 2 stays (FS)", cellNum("m-wave", "AC RMS (mV or FS)", 1), 0.0707, 1e-5);
check("dBV: table, RMS level of channel 1 (dBV)", cellNum("m-wave", "RMS level (dBV or dBFS)", 0), -20 + DBV1, 0.005);
check("dBV: table, peak to peak of channel 1 (mV)", cellNum("m-wave", "Peak to peak (mV or FS)", 0), K1 * 0.2 * 1e3,
      0.05);
check("dBV: noise density of channel 1, dBFS/sqrt(Hz) + 20 log10(K / sqrt 2) (dBV/sqrt(Hz))",
      cellNum("m-spec", "Noise density (dBV/\u221aHz or dBFS/\u221aHz)", 0), -138 + DBV1, 0.05);
check("dBV: noise density of channel 1 in nV/sqrt(Hz), K 10^(L/20) / sqrt 2",
      cellNum("m-spec", "Noise density (nV/\u221aHz or FS/\u221aHz)", 0), K1 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e9,
      0.05);
check("dBV: ratios stay (THD of channel 1, dB)", cellNum("m-spec", "THD (dB)", 0), -61.3, 0);
check("dBV: ratios stay (harmonic 2 of channel 1, dBc)", cellNum("m-spec", "Harmonic 2 (dBc)", 0), -61.3, 0);
check("dBV: the summary of the Display panel names the units (1 = yes)",
      elements["sum-display"].textContent.includes("volts (dBV, V)") ? 1 : 0, 1, 0);
check("dBV: the Units list names the calibration in its tooltip (1 = yes)",
      (elements["units"].title || "").includes("bench") ? 1 : 0, 1, 0);

// The scope: ranges of 1-2-5 volts from niceCeil(K) = 2 V down, traces K x, the trigger drawn on the trace's axis.
elements.vrange.value = "1"; fire("vrange");
let st = texts("scopePlot");
check("dBV: scope axis unit names each channel's unit (1 = Ch 1 V, Ch 2 FS)", st.includes("Ch 1 V, Ch 2 FS") ? 1 : 0, 1, 0);
check("dBV: scope range +-1 FS in the list draws +-2 V (V)", run("lastScopeY.ymax"), 2, 0);
check("dBV: the list's +-0.5 draws +-1 V (V)", run("scopeRangeOf(0.5)"), 1, 0);
check("dBV: the list's +-0.001 draws +-0.002 V (V)", run("scopeRangeOf(0.001)"), 0.002, 1e-15);
check("dBV: the vertical range's text says so (1 = \u00b12 V or FS)",
      elements.vrange.options.find(o => o.value === "1").text === "\u00b12 V or FS" ? 1 : 0, 1, 0);
check("dBV: Auto's step from +-0.7 V goes up to the list's 0.5, +-1 V",
      run("scaleStep(VRANGE_VALUES, scopeListOf(0.7), 1)"), 0.5, 0);
check("dBV: and down to the list's 0.2, +-0.5 V", run("scaleStep(VRANGE_VALUES, scopeListOf(0.7), -1)"), 0.2, 0);
elements.vrange.value = "auto";
const bCal = sandbox.scopeYBounds({channels: 2, points: 2, data: new Float32Array([-0.2, 0.4, 0.1, 0.1])});
check("dBV: Auto holds channel 1 at K x, -0.4 to 0.8 V, in steps of 0.2 V (ymin, V)", bCal.ymin, -0.6, 1e-6);
check("dBV: (ymax, V)", bCal.ymax, 1.0, 1e-6);
elements.vrange.value = "1"; fire("vrange");
elements.tmode.value = "auto"; elements.ttype.value = "edge"; elements.tchan.value = "0"; elements.tlevel.value = "0.5";
sandbox.requestDraw();
check("dBV: a trigger level of 0.5 FS on channel 1 is drawn at 1 V (height, px)", sandbox.scopeLevelMarks()[0].y,
      T + (2 - 1) / 4 * PH, 1e-9);
elements.scope.dispatch("pointerdown", {button: 0, clientX: 200, clientY: T + PH / 4 + 2, pointerId: 9});
elements.scope.dispatch("pointermove", {clientX: 200, clientY: T + (2 - 0.5) / 4 * PH, pointerId: 9});
elements.scope.dispatch("pointerup", {clientX: 200, clientY: T + (2 - 0.5) / 4 * PH, pointerId: 9});
check("dBV: a drag to 0.5 V sets the trigger level to 0.25 FS (field, FS)", parseFloat(elements.tlevel.value), 0.25, 1e-9);
check("dBV: and sends 0.25 FS to the engine (FS)", sent.filter(m => m.type === "scope").pop().level, 0.25, 1e-9);
elements.scope.dispatch("pointermove", {clientX: 400, clientY: 100});
const scCal = elements["scope-cursor"].textContent;
check(`dBV: scope readout names each channel's unit ("${scCal}") (1 = yes)`,
      / V$|Ch 1 -?\d+\.\d+ V/.test(scCal) && /Ch 2 -?\d+\.\d+ FS/.test(scCal) ? 1 : 0, 1, 0);
elements.scope.dispatch("pointerleave", {});

// The spectrum: the top moves to 10 dBV (3.01 dBV rounded up), channel 2 and the cross row stay in dBFS.
deliver(frame(2, 3, 4097, 2, 0, 48000 / 8192, new Float32Array(3 * 4097).fill(-120)));
st = texts("specPlot");
check("dBV: spectrum top at the full-scale level rounded up to 10 dB (dBV)", run("specMap.top"), 10, 0);
check("dBV: spectrum bottom keeps the 160 dB below it (dBV)", run("specMap.bottom"), 10 - 160, 0);
check("dBV: spectrum axis unit names each row's (1 = Ch 1 dBV, Ch 2 dBFS, Cross dBFS)",
      st.includes("Ch 1 dBV, Ch 2 dBFS, Cross dBFS") ? 1 : 0, 1, 0);
check("dBV: the bottom's text says so (1 = -150 dBV or dBFS)",
      elements.ybottom.options.find(o => o.value === "-160").text === "-150 dBV or dBFS" ? 1 : 0, 1, 0);
elements.spectrum.dispatch("pointermove", {clientX: 400, clientY: 100});
const spCal = elements["spec-cursor"].textContent;
check(`dBV: spectrum readout converts channel 1 only ("${spCal}") (1 = yes)`,
      /Ch 1 -117\.0 dBV/.test(spCal) && /Ch 2 -120\.0 dBFS/.test(spCal) && /Cross -120\.0 dBFS/.test(spCal) ? 1 : 0, 1, 0);
elements.spectrum.dispatch("pointerleave", {});

// The spectrogram of channel 1: its colour scale moves by 10 dB and its rows by the offset as they are painted.
st = texts("sgramPlot");
check("dBV: spectrogram colour bar unit (1 = dBV)", st.includes("dBV") ? 1 : 0, 1, 0);
check("dBV: the colour scale's top text (1 = 10 dBV)",
      elements["sg-top"].options.find(o => o.value === "0").text === "10 dBV" ? 1 : 0, 1, 0);
const cmapNow = run(`COLORMAPS[$("sg-cmap").value]`).map(c => c.map(v => Math.round(255 * v)));
const jCal = Math.round((0 + DBV1 - (parseFloat(elements["sg-bottom"].value) + 10)) * 255 /
                        (parseFloat(elements["sg-top"].value) - parseFloat(elements["sg-bottom"].value)));
check(`dBV: a 0 dBFS row is painted at its dBV level (colour index ${jCal}; 1 = yes)`, same(px(1, 100), cmapNow[jCal]), 1, 0);

choose("dbu");
check("dBu: channel 1's offset, dBV + 2.2185 dB (dB, Eq. 76)", run("lvlOffset(0)"), DBV1 + DBU, 1e-12);
check("dBu: units V and dBu (1 = yes)", run("linUnit(0)") === "V" && run("lvlUnit(0)") === "dBu" ? 1 : 0, 1, 0);
check("dBu: table, level of channel 1 (dBu)", cellNum("m-spec", "Level (dBu or dBFS)", 0), -20 + DBV1 + DBU, 0.005);
check("dBu: noise density of channel 1 (dBu/sqrt(Hz))",
      cellNum("m-spec", "Noise density (dBu/\u221aHz or dBFS/\u221aHz)", 0), -138 + DBV1 + DBU, 0.05);
check("dBu: the peaks (1 = -14.77 dBu)", elements.peaks.textContent.includes("-14.77 dBu") ? 1 : 0, 1, 0);

choose("spl");
check("dB SPL: channel 1's offset, L_FS (dB, Eq. 79)", run("lvlOffset(0)"), LFS1, 0);
check("dB SPL: channel 1's factor, sqrt 2 p0 10^(L_FS/20) (Pa/FS)", run("linFactor(0)"), PA1, 1e-12);
check("dB SPL: units Pa and dB SPL, channel 2 FS and dBFS (1 = yes)",
      run("linUnit(0)") === "Pa" && run("lvlUnit(0)") === "dB SPL" && run("linUnit(1)") === "FS" &&
      run("lvlUnit(1)") === "dBFS" ? 1 : 0, 1, 0);
check("dB SPL: table, level of channel 1 (dB SPL)", cellNum("m-spec", "Level (dB SPL or dBFS)", 0), 100, 0.005);
check("dB SPL: table, AC RMS of channel 1 (Pa)", cellNum("m-wave", "AC RMS (Pa or FS)", 0), PA1 * 0.0707, 1e-4);
check("dB SPL: noise density of channel 1, re 20 uPa/sqrt(Hz), dBFS/sqrt(Hz) + L_FS (dB)",
      cellNum("m-spec", "Noise density (dB SPL/\u221aHz or dBFS/\u221aHz)", 0), -138 + LFS1, 0.05);
check("dB SPL: noise density of channel 1 in uPa/sqrt(Hz), factor 10^(L/20) / sqrt 2",
      cellNum("m-spec", "Noise density (\u00b5Pa/\u221aHz or FS/\u221aHz)", 0),
      PA1 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e6, 0.0005);
texts("scopePlot");
check("dB SPL: the scope's list from niceCeil(28.3 Pa) = 50 Pa (+-1 in the list, Pa)", run("lastScopeY.ymax"), 50, 0);
texts("specPlot");
check("dB SPL: spectrum top (dB SPL)", run("specMap.top"), 120, 0);

// Both channels calibrated: one unit for the axes; the cross-spectrum takes the mean of the two offsets.
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(baseState)), {calibration: calibration(0.5)})));
choose("dbv");
st = texts("scopePlot");
// (the mini legend's lines are exactly "Ch n"; an axis label naming a channel is anything else with "Ch 1" in it)
check("both channels with K: the scope axis says V alone (1 = yes)",
      st.includes("V") && !st.some(t => /Ch 1/.test(t) && !/^Ch \d+$/.test(t)) ? 1 : 0, 1, 0);
check("both channels with K: the cross-spectrum's offset, the mean of the two (dB)", run("crossOffset()"),
      (DBV1 + 20 * Math.log10(0.5 / Math.SQRT2)) / 2, 1e-12);
st = texts("specPlot");
check("both channels with K: the spectrum axis says dBV alone (1 = yes)", st.includes("dBV") ? 1 : 0, 1, 0);
check("both channels with K: table row names carry the one unit (Level (dBV), channel 2)",
      cellNum("m-spec", "Level (dBV)", 1), -20 + 20 * Math.log10(0.5 / Math.SQRT2), 0.005);

// ---- SI prefixes on volts and pascals (units.js, CalUnits.prefix) ---------------------------------------------------
// Volts chosen, channel 1 at K = 2 V/FS and channel 2 at 0.5 V/FS (the state above): a measurements row takes one
// prefix for both channels, kept just below a decade by its last one; the density reads in nV/sqrt(Hz) or
// uV/sqrt(Hz); the scope's axis, its vertical range list, its readout and the trigger's edge marker read in the prefix
// of their range or value.
console.log("SI prefixes");
const prefixReadout = (rms, densityDb) => {
    const wave = r => ({mean: r / 10, rms: r, ac_rms: r, max: 1.5 * r, min: -1.5 * r, pp: 3 * r, crest: 1.5,
                        rms_dbfs: 20 * Math.log10(r * Math.SQRT2), freq_hz: 1000});
    const spec = {f1_hz: 1000, level_dbfs: -20, harmonics: [], thd_pct: 0.086, thd_db: -61.3, thdn_pct: 0.1,
                  thdn_db: -60, sinad_db: 60, snr_db: 75, enob: 9.4, noise_dbfs: -95, noise_density_db: densityDb,
                  noise_a_dbfs: -97, snr_a_db: 77, band_hz: [20, 20000]};
    deliver(JSON.stringify({type: "readout", triggered: true, missed_frames: 0, segments: 4, target: 0, complete: false,
        hold: false, data_seconds: 0.4, run_state: "running", source: "engine", peaks: [],
        measurements: {waveform: rms.map(wave), spectrum: [spec, spec]}}));
};
// The labels the scope's vertical axis draws, from the bottom: its gridY calls recorded during one redraw.
function scopeYLabels() {
    const P = run("scopePlot"), got = [];
    P.gridY = function (y, label) {
        if (label !== null) got.push(label);
        return Object.getPrototypeOf(this).gridY.call(this, y, label);
    };
    sandbox.requestDraw();
    delete P.gridY;
    return got;
}
const MU = "µ", RTHZ = "/√Hz";
prefixReadout([0.0006, 0.0016], -138);  // AC RMS 1.2 mV and 0.8 mV
check("one prefix per row: AC RMS (mV), channel 1 (2 V/FS x 0.0006 FS, mV)", cellNum("m-wave", "AC RMS (mV)", 0), 1.2,
      0.005);
check("and channel 2 in the same prefix (0.5 V/FS x 0.0016 FS, mV)", cellNum("m-wave", "AC RMS (mV)", 1), 0.8, 0.0005);
check("the row's cells are bare numbers under its one unit, with full scale's resolution (1 = 1.20 and 0.800)",
      rowCells("m-wave", "AC RMS (mV)").join("|") === "1.20|0.800" ? 1 : 0, 1, 0);
check(`noise density in nV/sqrt(Hz), channel 1 (K 10^(-138/20) / sqrt 2, nV${RTHZ})`,
      cellNum("m-spec", `Noise density (nV${RTHZ})`, 0), K1 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e9, 0.05);
check(`and channel 2 in the same prefix (nV${RTHZ})`,
      cellNum("m-spec", `Noise density (nV${RTHZ})`, 1), 0.5 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e9, 0.005);
prefixReadout([0.000475, 0.0016], -110);  // RMS 0.95 mV and 0.8 mV; density 6.3 and 1.6 uV/sqrt(Hz)
check(`a row new to 0.95 mV would read uV (1 = ${MU}V, the reference for the next check)`,
      run(`CalUnits.prefix(0.00095, "V").unit`) === MU + "V" ? 1 : 0, 1, 0);
check("hysteresis: the row keeps mV just below 1 mV (AC RMS (mV), channel 1, mV)", cellNum("m-wave", "AC RMS (mV)", 0),
      0.95, 0.005);
check(`noise density in ${MU}V/sqrt(Hz), channel 1 (K 10^(-110/20) / sqrt 2, ${MU}V${RTHZ})`,
      cellNum("m-spec", `Noise density (${MU}V${RTHZ})`, 0), K1 * Math.pow(10, -110 / 20) / Math.SQRT2 * 1e6, 0.0005);
prefixReadout([0.0002, 0.0004], -110);  // RMS 0.4 mV and 0.2 mV, below 0.9 of the kept mV
check(`below 0.9 mV the row moves to ${MU}V (AC RMS (${MU}V), channel 1, ${MU}V)`, cellNum("m-wave", `AC RMS (${MU}V)`, 0),
      400, 0.5);
prefixReadout([0.0005, 0.0004], -110);  // RMS 1.0 mV: the next prefix at once, not 1000 uV
check("a value reaching 1000 takes the next prefix at once (AC RMS (mV), channel 1, mV)", cellNum("m-wave", "AC RMS (mV)", 0),
      1.0, 0.005);

elements.vrange.value = "0.001"; fire("vrange");  // +-2 mV: the list's last place, 1-2-5 steps below niceCeil(K) = 2 V
let ylab = scopeYLabels();
st = texts("scopePlot");
check(`scope at +-2 mV: the axis's labels in mV (1 = -2 -1 0 1 2; "${ylab.join(" ")}")`,
      ylab.join(" ") === "-2 -1 0 1 2" ? 1 : 0, 1, 0);
check("and the unit above the axis reads mV (1 = yes)", st.includes("mV") && !st.includes("V") ? 1 : 0, 1, 0);
check("the range drawn stays in volts for the trigger and its drag (V)", run("lastScopeY.ymax"), 0.002, 1e-15);
check("the vertical range's texts take their own prefixes (1 = ±2 V, ±1 V, ±500 mV, ±2 mV)",
      ["±2 V", "±1 V", "±500 mV", "±2 mV"].join("|") === ["1", "0.5", "0.2", "0.001"].map(v =>
          elements.vrange.options.find(o => o.value === v).text).join("|") ? 1 : 0, 1, 0);
check("the list keeps its stored values, +-1 down to +-0.001 (1 = yes)",
      elements.vrange.options.map(o => o.value).join(",") ===
      "auto,1,0.5,0.2,0.1,0.05,0.02,0.01,0.005,0.002,0.001" ? 1 : 0, 1, 0);
check("the scope's heading shows the range as the list does (1 = ±2 mV)",
      elements["scope-y-val"].textContent === "±2 mV" ? 1 : 0, 1, 0);
elements.scope.dispatch("pointermove", {clientX: 400, clientY: 100});
const scMv = elements["scope-cursor"].textContent.split(", ");
check(`scope readout: the pointer's height in the axis's mV ("${scMv[1]}", mV)`, parseFloat(scMv[1]),
      (0.002 - (100 - T) / PH * 0.004) * 1e3, 0.05 + 1e-9);
// Each channel keeps its full scale's resolution: 0.1 mV at 2 V/FS (one decimal), 0.01 mV at 0.5 V/FS (two), at most.
// The stand-in traces lie far beyond the range of +-2 mV, so their values are fitted to the range's boxes (interfaces.md,
// Section 9; ui_audit.md, LAY-1): fewer decimals, the box's width kept, the full value as its title.
check(`and the channels' values in mV with it, no unit of their own ("${scMv.slice(2).join(", ")}") (1 = yes)`,
      / mV$/.test(scMv[1]) && scMv.length === 4 && /^Ch 1 -?\d+(\.\d)?$/.test(scMv[2]) &&
      /^Ch 2 -?\d+(\.\d\d?)?$/.test(scMv[3]) ? 1 : 0, 1, 0);
check("a value beyond its box's range is fitted in the box, its full value as the title (1 = yes)",
      /<span class="fw" style="width:4ch" title="-?\d+\.\d+">-?\d+<\/span>/.test(elements["scope-cursor"].innerHTML) ? 1 : 0,
      1, 0);
elements.scope.dispatch("pointerleave", {});
elements.tmode.value = "auto"; elements.ttype.value = "edge"; elements.tchan.value = "0";
elements.tlevel.value = "0.0025";
st = texts("scopePlot");
check("a trigger level above +-2 mV is marked at the edge in mV (1 = 5.000 mV above: 0.0025 FS x 2 V/FS)",
      st.includes("5.000 mV above") ? 1 : 0, 1, 0);

// A channel left in full scale beside a converted one: one number on the axis serves both, so the axis and the list
// keep the plain units (a prefix would scale the full-scale reading too); the table's cells and the readout's
// channels name their own units and take their own prefixes.
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(baseState)), {calibration: calibration(null)})));
prefixReadout([0.0006, 0.0016], -138);
ylab = scopeYLabels();
st = texts("scopePlot");
check(`channel 2 in FS: the axis keeps plain numbers (1 = -0.002 to 0.002, Ch 1 V, Ch 2 FS; "${ylab.join(" ")}")`,
      ylab.join(" ") === "-0.002 -0.001 0.000 0.001 0.002" && st.includes("Ch 1 V, Ch 2 FS") ? 1 : 0, 1, 0);
check("channel 2 in FS: the range's text in the plain units (1 = ±0.002 V or FS)",
      elements.vrange.options.find(o => o.value === "0.001").text === "±0.002 V or FS" ? 1 : 0, 1, 0);
check("channel 2 in FS: the row takes mV for channel 1, each cell naming its unit (1 = 1.20 mV and 0.00160 FS)",
      rowCells("m-wave", "AC RMS (mV or FS)").join("|") === "1.20 mV|0.00160 FS" ? 1 : 0, 1, 0);
elements.scope.dispatch("pointermove", {clientX: 400, clientY: 100});
const scMix = elements["scope-cursor"].textContent;
check(`channel 2 in FS: the readout gives channel 1 in mV and channel 2 in FS ("${scMix}") (1 = yes)`,
      /Ch 1 -?\d+(\.\d+)? mV/.test(scMix) && /Ch 2 -?\d+(\.\d+)? FS/.test(scMix) ? 1 : 0, 1, 0);
elements.scope.dispatch("pointerleave", {});
elements.vrange.value = "1"; fire("vrange");
calReadout();  // the readout the checks below read

// The volume warning of units.js shows beside the list while physical units are chosen.
deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(baseState)),
    {calibration: calibration(0.5, {volume_ok: false, volume_message: "the input's Windows volume differs from the file's"})})));
const warnEl = Object.values(elements).find(e => /units-warning/.test(e.className || ""));
check("a Windows volume unlike the file's shows the warning (1 = shown, with the message)",
      warnEl && !warnEl.hidden && warnEl.textContent.includes("differs") ? 1 : 0, 1, 0);
check("the warning is the reserved line #units-warn under the list, its full text in the title (1 = yes)",
      warnEl === elements["units-warn"] && warnEl.title === warnEl.textContent ? 1 : 0, 1, 0);
check("index.html reserves that line across the form's grid (1 = the units-line class)",
      /<p id="units-warn" class="[^"]*\bunits-line\b[^"]*\bmsg-line\b|<p id="units-warn" class="[^"]*\bmsg-line\b[^"]*\bunits-line\b/.test(html) ? 1 : 0,
      1, 0);

// Back to full scale: everything reads as in index.html again.
choose("fs");
check("full scale again: the warning's line is emptied but keeps its room (1 = not hidden, no text)",
      !warnEl.hidden && warnEl.textContent === "" ? 1 : 0, 1, 0);
texts("scopePlot"); texts("specPlot");
check("full scale again: channel 1 in dBFS (1 = yes)", run("lvlUnit(0)") === "dBFS" ? 1 : 0, 1, 0);
check("full scale again: scope range +-1 FS (FS)", run("lastScopeY.ymax"), 1, 0);
check("full scale again: spectrum top 0 dBFS (dBFS)", run("specMap.top"), 0, 0);
check("full scale again: the lists' texts as in index.html (1 = \u00b11 FS, -160 dBFS, 0 dBFS)",
      elements.vrange.options.find(o => o.value === "1").text === "\u00b11 FS" &&
      elements.ybottom.options.find(o => o.value === "-160").text === "-160 dBFS" &&
      elements["sg-top"].options.find(o => o.value === "0").text === "0 dBFS" ? 1 : 0, 1, 0);
check("full scale again: no density row in V/sqrt(Hz) (1 = none)",
      elements["m-spec"].innerHTML.includes("V/\u221aHz") || elements["m-spec"].innerHTML.includes("Pa/\u221aHz") ? 0 : 1,
      1, 0);
check("full scale again: the density in dBFS/sqrt(Hz) as before (channel 1)",
      cellNum("m-spec", "Noise density (dBFS/\u221aHz)", 0), -138, 0);
// The spectrum's density view (framework_plan.md, Section 60): dBFS/sqrt(Hz), each value less 10 log10(ENBW x bin).
{
    const enbw = run("spectrumEnbw()"), bin = run("state.spectrum.bin_hz"), shift = -10 * Math.log10(enbw * bin);
    const top = 10 * Math.ceil(shift / 10 - 1e-9) + 0;
    const sgPower = run("sgScale().off");
    elements["spec-units"].value = "density"; fire("spec-units");
    texts("specPlot");
    check(`density: the spectrum's shift, -10 log10(ENBW ${enbw.toFixed(4)} x ${bin} Hz) (dB)`,
          run("specScale().shift"), shift, 1e-12);
    check("density: the scale's top, the shift rounded up to 10 dB (dB)", run("specMap.top"), top, 0);
    check("density: the axis's unit (1 = dBFS/√Hz)", run("specScale().rows[0][1]") === "dBFS/√Hz" ? 1 : 0, 1, 0);
    check(`density: the scale list's text (1 = ${-160 + top} dBFS/√Hz)`,
          elements.ybottom.options.find(o => o.value === "-160").text === `${-160 + top} dBFS/√Hz` ? 1 : 0, 1, 0);
    check(`density: Save CSV asks the gateway for the density ("${elements["spec-csv"].href}"; 1 = ?units=density)`,
          elements["spec-csv"].href === "/api/trace/spectrum.csv?units=density" ? 1 : 0, 1, 0);
    const sgBin = run("sg.dx || inputRate() / (parseInt($('sg-nfft').value, 10) || 8192)");
    const sgEnbw = run("FftDialog.enbwBins(state.spectrogram.window)");
    check(`density: the spectrogram's offset, -10 log10(ENBW ${sgEnbw.toFixed(4)} x ${sgBin} Hz) more (dB)`,
          run("sgScale().off") - sgPower, -10 * Math.log10(sgEnbw * sgBin), 1e-12);
    check("density: the spectrogram's unit (1 = dBFS/√Hz)", run("sgScale().unit") === "dBFS/√Hz" ? 1 : 0, 1, 0);
    deliver(JSON.stringify({type: "readout", peaks: [{channel: 0, freq_hz: 1000, level_dbfs: -20}], triggered: true,
        missed_frames: 0, segments: 8, target: 0, run_state: "running"}));
    const want = (-20 + shift).toFixed(2) + " dBFS/√Hz";
    check(`density: the peak list reads the shifted level ("${elements.peaks.textContent}"; 1 = ${want})`,
          elements.peaks.textContent.includes(want) ? 1 : 0, 1, 0);
    elements["spec-units"].value = "power"; fire("spec-units");
    texts("specPlot");
    check("dBFS per bin again: no shift (dB)", run("specScale().shift"), 0, 0);
    check("dBFS per bin again: spectrum top 0 dBFS (dBFS)", run("specMap.top"), 0, 0);
    check("dBFS per bin again: the list's text and the link as before (1 = -160 dBFS, no query)",
          elements.ybottom.options.find(o => o.value === "-160").text === "-160 dBFS" &&
          elements["spec-csv"].href === "/api/trace/spectrum.csv" ? 1 : 0, 1, 0);
    check("dBFS per bin again: the spectrogram's offset as before (dB)", run("sgScale().off"), sgPower, 0);
}
// The linear Level axis (framework_plan.md, Section 96): a level L drawn and read as its rms amplitude
// A_ref 10^(L/20), A_ref = 1/sqrt 2 FS for dBFS (Eq. 364); ratios below 0 dB in per cent (Eq. 366), signal-to-noise
// ratios as plain ratios (Eq. 367).
{
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b) ? 1 : 0;
    check("linear: the units and references, rms (1 = FS rms 1/sqrt 2, V/√Hz 1, V rms sqrt 0.6, Pa rms 20e-6)",
          same(run("['dBFS', 'dBV/√Hz', 'dBu', 'dB SPL'].map(u => linearOf(u))"),
               [{unit: "FS rms", ref: Math.SQRT1_2}, {unit: "V/√Hz", ref: 1}, {unit: "V rms", ref: Math.sqrt(0.6)},
                {unit: "Pa rms", ref: 20e-6}]), 1, 0);
    const steps = run("linSteps(Math.SQRT1_2)");
    check(`linear: Top's steps from 1 FS down to 1e-9 FS, 1-2-5 (${steps.length} steps; 1 = 28, 1e-9 to 1)`,
          steps.length === 28 && steps[0] === 1e-9 && steps[27] === 1 && steps[26] === 0.5 ? 1 : 0, 1, 0);
    check("linear Auto: 0.34 under a top of 1 keeps it (a third and more)", run("linAutoTop(0.34, 1)"), 1, 0);
    check("  0.3 under 1 takes the step at or above it, 0.5", run("linAutoTop(0.3, 1)"), 0.5, 0);
    check("  1.2 over 1 takes 2", run("linAutoTop(1.2, 1)"), 2, 0);
    check("  0.0707 with none before takes 0.1", run("linAutoTop(0.0707, null)"), 0.1, 0);
    check("linear: full scale below 0.01 in powers of ten by three (1 = scale 1e-6, ×10⁻⁶ FS rms)",
          same(run("linPrefix(2e-6, 'FS rms')"), {scale: 1e-6, unit: "\u00d710\u207b\u2076 FS rms"}), 1, 0);
    check("  volts with their SI prefix (1 = mV rms)", run("linPrefix(0.002, 'V rms').unit") === "mV rms" ? 1 : 0, 1, 0);
    check("ratio below 0 dB: -100 dB is 100 x 10^(-100/20) = 0.001 %", run("pctCell(-100).v"), 0.001, 1e-15);
    check("  -140 dB in scientific notation (1 = 1.00e-05)", run("pctCell(-140).text") === "1.00e-05" ? 1 : 0, 1, 0);
    check("signal-to-noise ratio: 100 dB as 10^(100/20) in scientific notation (1 = 1.00e+05)",
          run("ratioCell(100).text") === "1.00e+05" ? 1 : 0, 1, 0);

    // the spectrum: channel 1 at -20 dBFS and the signed cross row at -0.01 FS^2 in bin 10, everything else low
    const pts = 64, df = 48000 / 64, vals = new Float32Array(3 * pts);
    for (let i = 0; i < pts; i++) { vals[i] = -140; vals[pts + i] = -140; vals[2 * pts + i] = 1e-14; }
    vals[10] = -20;
    vals[2 * pts + 10] = -0.01;
    elements["spec-laxis"].value = "lin"; fire("spec-laxis");
    deliver(frame(2, 3, pts, 2 | 4, 0, df, vals));  // flag 2: a cross row; flag 4: linear and signed
    texts("specPlot");
    check("signed cross row kept linear (FS^2)", run(`specFrame.crossLin[10]`), -0.01, 1e-9);
    check("  and given in dB as the real part's: -300 where not positive", run(`specFrame.data[2 * ${pts} + 10]`), -300, 0);
    check("  and 10 log10 of the positive values (dB)", run(`specFrame.data[2 * ${pts} + 11]`), -140, 1e-4);
    check("linear axis: Auto's top, the step above 0.0707 FS rms (FS rms)", run("specMap.top"), 0.1, 0);
    check("  the baseline at minus Top while the signed row is drawn (FS rms)", run("specMap.bottom"), -0.1, 0);
    check(`  the axis's unit (${run("specMap.rows[0][1]")}; 1 = FS rms)`, run("specMap.rows[0][1]") === "FS rms" ? 1 : 0, 1, 0);
    check(`linear: Save CSV asks for amplitudes ("${elements["spec-csv"].href}"; 1 = ?axis=linear)`,
          elements["spec-csv"].href === "/api/trace/spectrum.csv?axis=linear" ? 1 : 0, 1, 0);
    const view = sent.filter(m => m.type === "spectrum_view").pop();
    check("linear: the view sent to the gateway, the level axis alone (1 = level_axis linear, nothing else)",
          view && view.level_axis === "linear" && Object.keys(view).length === 2 ? 1 : 0, 1, 0);
    calReadout();
    check(`linear: the largest tone as its rms amplitude ("${elements.peaks.textContent}"; 1 = 0.07071 FS rms)`,
          elements.peaks.textContent.includes("0.07071 FS rms") ? 1 : 0, 1, 0);
    check("linear: the level in the table, 10^(-20/20) / sqrt 2 (FS rms)", cellNum("m-spec", "Level (FS rms)", 0),
          0.07071, 0);
    check("  the second harmonic, -61.3 dBc, in per cent: 100 x 10^(-61.3/20) (%)", cellNum("m-spec", "Harmonic 2 (%)", 0),
          0.0861, 0);
    check(`  SNR 75 dB as the plain ratio ("${rowCells("m-spec", "SNR")[0]}"; 1 = 5.62e+03)`,
          rowCells("m-spec", "SNR")[0] === "5.62e+03" ? 1 : 0, 1, 0);
    check(`  the noise density, 10^(-138/20) / sqrt 2 FS/√Hz, in scientific notation ("${rowCells("m-spec", "Noise density (FS/√Hz)")[0]}"; 1 = 8.90e-08)`,
          rowCells("m-spec", "Noise density (FS/√Hz)")[0] === "8.90e-08" ? 1 : 0, 1, 0);
    check("  THD keeps its two rows, % and dB (1 = yes)",
          rowCells("m-spec", "THD (%)").length > 0 && rowCells("m-spec", "THD (dB)").length > 0 ? 1 : 0, 1, 0);

    // the spectrogram's own Level axis, and the 3D window's context
    elements["sg-laxis"].value = "lin"; fire("sg-laxis");
    const sgs = run("sgScale()");
    check("spectrogram linear: its scale (1 = linear, FS rms, reference 1/sqrt 2, a top above zero)",
          sgs.lin === true && sgs.linUnit === "FS rms" && sgs.ref === Math.SQRT1_2 && sgs.aTop > 0 ? 1 : 0, 1, 0);
    check("  the 3D window opens with it (1 = laxis lin)", run("wfContext().laxis") === "lin" ? 1 : 0, 1, 0);
    elements["sg-laxis"].value = "db"; fire("sg-laxis");
    check("spectrogram in dB again (1 = no linear scale)", run("sgScale().lin") ? 0 : 1, 1, 0);

    elements["spec-laxis"].value = "db"; fire("spec-laxis");
    deliver(frame(2, 3, 4097, 2, 0, 48000 / 8192, new Float32Array(3 * 4097).fill(-120)));
    texts("specPlot");
    calReadout();
    check("dB again: no linear axis, Save CSV as before, the level in dBFS (1 = yes)",
          !run("specMap.lin") && elements["spec-csv"].href === "/api/trace/spectrum.csv" &&
          cellNum("m-spec", "Level (dBFS)", 0) === -20 ? 1 : 0, 1, 0);
}
// Full scale takes no prefix: a small value stays in FS with its decimals, and the axis and the list read as before.
prefixReadout([0.0006, 0.0016], -138);
elements.vrange.value = "0.001"; fire("vrange");
ylab = scopeYLabels();
st = texts("scopePlot");
check("full scale: a small AC RMS stays in FS without a prefix (1 = AC RMS (FS), 0.00060 and 0.00160)",
      rowCells("m-wave", "AC RMS (FS)").join("|") === "0.00060|0.00160" ? 1 : 0, 1, 0);
check("full scale: no prefixed unit in the tables (1 = none)",
      /[kmnp\u00b5](V|Pa|FS)\b/.test(elements["m-wave"].innerHTML + elements["m-spec"].innerHTML) ? 0 : 1, 1, 0);
check(`full scale: the axis at +-0.001 FS as before (1 = -0.0010 to 0.0010 FS; "${ylab.join(" ")}")`,
      ylab.join(" ") === "-0.0010 -0.0005 0.0000 0.0005 0.0010" && st.includes("FS") ? 1 : 0, 1, 0);
check("full scale: the range's text and the heading as in index.html (1 = \u00b10.001 FS)",
      elements.vrange.options.find(o => o.value === "0.001").text === "\u00b10.001 FS" &&
      elements["scope-y-val"].textContent === "\u00b10.001 FS" ? 1 : 0, 1, 0);
elements.vrange.value = "1"; fire("vrange");

// ---- the main page's findings of the UI audit (ui_audit.md, MAIN-3, 4, 5, 11, 12, 14, 17, 20) -------------------------
console.log("the main page's reserved lines and kept rows");
const fresh = over => Object.assign(JSON.parse(JSON.stringify(baseState)), over || {});
deliver(JSON.stringify(fresh()));
// MAIN-3: the scope's heading holds the run state alone, in a slot of fixed width; the missed frames on a line of their
// own in the caution colour, gone when the gateway's count starts again (Reset counters); the persistence's count apart
deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 1234, segments: 4,
                        run_state: "running"}));
check(`MAIN-3: the heading's run state alone ("${elements["scope-info"].textContent}"; 1 = triggered)`,
      elements["scope-info"].textContent === "triggered" && elements["scope-info"].title === "triggered" ? 1 : 0, 1, 0);
check(`MAIN-3: the missed frames on their own line, in the caution colour ("${elements["scope-missed"].textContent}"; 1 = yes)`,
      elements["scope-missed"].textContent === "1234 frames missed by the gateway" &&
      /<p id="scope-missed" class="small msg-line status-warning"><\/p>/.test(html) &&
      /Reset counters/.test(elements["scope-missed"].title) ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "readout", peaks: [], triggered: false, missed_frames: 0, segments: 4, run_state: "running"}));
check("MAIN-3: the gateway's count back at 0 (Reset counters): the line empty, kept (1 = yes)",
      elements["scope-missed"].textContent === "" && !elements["scope-missed"].hidden &&
      elements["scope-info"].textContent === "waiting for a trigger" ? 1 : 0, 1, 0);
check("MAIN-3: persistence off: no count in the heading (1 = its box hidden)", elements["scope-persist"].hidden ? 1 : 0, 1, 0);
elements.persist.value = "records:8";
fire("persist");
check(`MAIN-3: persistence on: its count in a box of its own, "-" before a picture ("${elements["scope-persist"].textContent}"; 1 = yes)`,
      !elements["scope-persist"].hidden && elements["scope-persist"].textContent === "persistence of - traces" &&
      /class="fw" style="width:7ch"/.test(elements["scope-persist"].innerHTML) ? 1 : 0, 1, 0);
elements.persist.value = "off";
fire("persist");
{
    const css = fs.readFileSync(path.join(WEB, "index.css"), "utf8");
    const rule = sel => (new RegExp(sel.replace(/[.#>]/g, c => "\\" + c) + "\\s*\\{([^}]*)\\}").exec(css) || [])[1] || "";
    check("MAIN-3: the run state's slot takes 13 em whatever its text, cut with an ellipsis (1 = yes)",
          /flex:\s*0 1 13em/.test(rule(".plot-head > #scope-info")) && /text-overflow:\s*ellipsis/.test(rule(".plot-head > #scope-info"))
          ? 1 : 0, 1, 0);
    check("MAIN-5: the averaging's and the cross-spectrum's summaries one line, cut, of fixed width (1 = yes)",
          /white-space:\s*nowrap/.test(rule("#avg-sum, #cross-sum")) && /text-overflow:\s*ellipsis/.test(rule("#avg-sum, #cross-sum")) &&
          /width:\s*calc\(100% - \d+px\)/.test(rule("#avg-sum, #cross-sum")) ? 1 : 0, 1, 0);
    check("MAIN-20: the vertical range's box cut with an ellipsis, not run over its + button (1 = yes)",
          /overflow:\s*hidden/.test(rule("#scope-y-val")) && /text-overflow:\s*ellipsis/.test(rule("#scope-y-val")) ? 1 : 0, 1, 0);
    check("MAIN-17 (c): the spectrogram's heading line shrinks, cut with an ellipsis (1 = yes)",
          /min-width:\s*0/.test(rule(".plot-head > #sgram-info")) &&
          /text-overflow:\s*ellipsis/.test(rule(".plot-head > #sgram-info")) ? 1 : 0, 1, 0);
    check("the spectrum's margin column over its panel, its pairs 6 px apart, a line too wide cut with an ellipsis " +
          "(1 = yes)",
          /position:\s*relative/.test(rule("#scope-panel, #spectrum-panel, #spectrogram-panel")) &&
          /position:\s*absolute/.test(rule(".plot-side")) && /gap:\s*6px/.test(rule(".plot-side .value")) &&
          /text-overflow:\s*ellipsis/.test(rule(".plot-side > a, .plot-side .value > div > div")) ? 1 : 0, 1, 0);
    check("the cursor readouts over their panels, 11 px figures that wrap between whole parts, out of the pointer's " +
          "way, none in a minimized panel (1 = yes)",
          ["position: absolute", "font-size: 11px", "white-space: normal", "pointer-events: none"]
              .every(d => rule(".plot > .cursor-readout").includes(d)) &&
          /white-space:\s*nowrap/.test(rule(".plot > .cursor-readout .ro-part")) &&
          /display:\s*none/.test(rule(".panel.minimized > .cursor-readout")) ? 1 : 0, 1, 0);
}
// MAIN-4: the markup's reserved lines
{
    const at = t => html.indexOf(t);
    check("MAIN-4: the Spectrum panel's reply below its form, before the averaging (1 = yes)",
          at('id="spec-msg"') > at('id="spec-triggered"') && at('id="spec-msg"') < at('id="avg-box"') ? 1 : 0, 1, 0);
    check("MAIN-4: the sources' state line reserved for two lines, never hidden (1 = yes)",
          /<p id="src-state" class="small value msg-line-2"><\/p>/.test(html) && !elements["src-state"].hidden ? 1 : 0, 1, 0);
    check("MAIN-20: the Input and Output panels are not hidden in the markup (1 = yes)",
          /<div class="panel" id="in-panel">/.test(html) && /<div class="panel" id="out-panel">/.test(html) ? 1 : 0, 1, 0);
    check("MAIN-20: the three 'filtered' marks keep their room, hidden by their visibility (count)",
          (html.match(/<span class="small accent-text filtered-mark slot-hidden">filtered<\/span>/g) || []).length, 3, 0);
}
// MAIN-4: the device list's refresh note in the Settings dialog, on a line of its own
fire("dev-refresh");
check("MAIN-4: Refresh asks for the device list (1 = yes)", sent.filter(m => m.type === "devices").pop().action === "refresh"
      ? 1 : 0, 1, 0);
deliver(JSON.stringify(fresh({devices: {refreshes: 1, inputs: [{id: "a", name: "A", default: true, in_use: true}],
                                        outputs: [{id: "b", name: "B", default: true, in_use: true}]}})));
check(`MAIN-4: the note on the dialog's own line ("${elements["dev-refresh-note"].textContent}"; 1 = yes)`,
      elements["dev-refresh-note"].textContent === "Device list refreshed: 1 inputs, 1 outputs." &&
      !/refreshed/.test(elements["proc-reply"].textContent) && !/refreshed/.test(elements["dev-reply"].textContent) ?
      1 : 0, 1, 0);
// MAIN-5: the summaries' titles
check("MAIN-5: the averaging's and the cross-spectrum's summaries carry their text as title (1 = yes)",
      elements["avg-sum"].title === elements["avg-sum"].textContent && elements["avg-sum"].title.startsWith("Averaging:") &&
      elements["cross-sum"].title === elements["cross-sum"].textContent ? 1 : 0, 1, 0);
// MAIN-14: the cross-spectrum's line keeps its figures, the explanation is the bubble's
run("state").spectrum.cross = "real";
deliver(JSON.stringify({type: "readout", peaks: [], triggered: false, missed_frames: 0, segments: 100, target: 0,
                        complete: false, hold: false, data_seconds: 1.08, run_state: "running"}));
check(`MAIN-14: the cross-spectrum's line: its figures only ("${elements["cross-info"].textContent}"; 1 = yes)`,
      elements["cross-info"].textContent === "Noise the two channels do not share: about 10.0 dB below one channel's own " +
      "floor; worth 100.0 independent frames." && /<p id="cross-info" class="small value msg-line-2"/
          .test(html) ? 1 : 0, 1, 0);
run("state").spectrum.cross = "off";
// MAIN-14: the accent colour behind the Engine panel's information icon; the input's line without the mode
check("MAIN-14: the accent colour's source behind the Engine panel's icon, not in the panel (1 = yes)",
      elements["engine-about"].textContent === "The pages' accent colour is the Windows accent colour of the gateway's " +
      "computer, read when the gateway started." && !elements["engine-about-i"].hidden &&
      !/accent colour/i.test(elements.engine.textContent) ? 1 : 0, 1, 0);
check(`MAIN-14: the input's line without the mode ("${elements["in-line"].textContent}"; 1 = yes)`,
      elements["in-line"].textContent === "48000 Hz, 2 channels, float32." ? 1 : 0, 1, 0);
// MAIN-6: every counter listed, also at zero
check("MAIN-6: the Engine panel lists every input counter, also at zero (1 = gap events, at 0, listed)",
      /<td>gap events<\/td><td class="num">0<\/td>/.test(elements.engine.innerHTML) &&
      (elements.engine.innerHTML.match(/<tr>/g) || []).length === Object.keys(counters).length - 1 ? 1 : 0, 1, 0);

console.log("messages kept until the next action (MAIN-11, MAIN-12)");
// MAIN-11 (1): a refused entry of the trigger level: the note and the entry stay over a state message
deliver(JSON.stringify(fresh()));
const nScope = sent.filter(m => m.type === "scope").length;
elements.tlevel.value = "";
fire("tlevel");
const scopeNote = "refused here: enter a valid value for tlevel";
check(`MAIN-11: an empty trigger level is refused here ("${elements["scope-msg"].textContent}"; 1 = yes, nothing sent)`,
      elements["scope-msg"].textContent === scopeNote && /status-error/.test(elements["scope-msg"].className) &&
      sent.filter(m => m.type === "scope").length === nScope ? 1 : 0, 1, 0);
deliver(JSON.stringify(fresh()));
check("MAIN-11: a state message keeps the note and the entry (1 = yes)",
      elements["scope-msg"].textContent === scopeNote && elements.tlevel.value === "" ? 1 : 0, 1, 0);
elements.span.value = "0.02";
fire("span");
check("MAIN-11: another field sent meanwhile sends the gateway's level, not a default (FS)",
      sent.filter(m => m.type === "scope").pop().level, baseState.scope.level, 0);
docEvent("pointerdown");
check("MAIN-11: the next click on the page takes the note away, its line kept (1 = yes)",
      elements["scope-msg"].textContent === "" && /msg-line/.test(elements["scope-msg"].className) &&
      !/status-error/.test(elements["scope-msg"].className) ? 1 : 0, 1, 0);
deliver(JSON.stringify(fresh()));
check("MAIN-11: and the field follows the gateway again (FS)", parseFloat(elements.tlevel.value), baseState.scope.level, 0);
elements.span.value = "0.01";
fire("span");
// MAIN-11 (2): a source started with no output ticked: the note under its Start button, kept over a state
queryAll["#src-outs input"] = [{checked: false}, {checked: false}];
elements["src-slot"].value = "0";
fire("src-start");
deliver(JSON.stringify(fresh()));
check(`MAIN-11: "Tick at least one output." under the source's Start button, kept over a state (1 = yes)`,
      elements["src-msg"].textContent === "Tick at least one output." && /status-error/.test(elements["src-msg"].className) &&
      !/Tick/.test(elements["src-state"].textContent) ? 1 : 0, 1, 0);
docEvent("keydown");
check("MAIN-11: gone at the next key press (1 = yes)", elements["src-msg"].textContent === "" ? 1 : 0, 1, 0);
delete queryAll["#src-outs input"];
// the tone's own refusal, likewise
queryAll["#outs input"] = [{checked: false}, {checked: false}];
fire("tone-toggle");
deliver(JSON.stringify(fresh()));
check("MAIN-11: the tone's \"Tick at least one output.\" in the error colour, kept over a state (1 = yes)",
      elements["tone-msg"].textContent === "Tick at least one output." && /status-error/.test(elements["tone-msg"].className)
      ? 1 : 0, 1, 0);
docEvent("pointerdown");
check("MAIN-12: gone at the next click (1 = yes)", elements["tone-msg"].textContent === "" ? 1 : 0, 1, 0);
delete queryAll["#outs input"];
// MAIN-11 (3): "the last change was not sent" stays in the header until the next action
{
    const said = [];
    sandbox.ScmHeader = {notSent: () => said.push("not sent"), retrying: () => said.push("retrying"), gateway() {}};
    run("ws").readyState = 3;
    fire("counters-reset");
    run("ws").onclose();
    check(`MAIN-11: a change made without a connection: "not sent", then no "retrying" over it (${said.join(", ")}; 1 = yes)`,
          said.join() === "not sent" ? 1 : 0, 1, 0);
    docEvent("pointerdown");
    run("ws").onclose();
    check(`MAIN-11: after the next action the next attempt says "retrying" (${said.join(", ")}; 1 = yes)`,
          said.join() === "not sent,retrying" ? 1 : 0, 1, 0);
    // MAIN-12: while the gateway is not reachable the tone's and the sources' summaries say "unknown"
    const playingState = fresh();
    playingState.tone = Object.assign({}, playingState.tone, {on: true, applied_dbfs: -20});
    run("ws").readyState = 1;
    deliver(JSON.stringify(playingState));
    check(`MAIN-12: connected, the summaries say what plays ("${elements["sum-tone"].textContent}", ` +
          `"${elements["sum-sources"].textContent}"; 1 = yes)`,
          /^Playing/.test(elements["sum-tone"].textContent) && /playing/.test(elements["sum-sources"].textContent) ? 1 : 0, 1, 0);
    check(`MAIN-19: the tone's level says peak ("${elements["sum-tone"].textContent}"; 1 = yes)`,
          / at -20\.0 dBFS peak$/.test(elements["sum-tone"].textContent) ? 1 : 0, 1, 0);
    // (the stand-in's lists have no option texts, so the window shows by its value here)
    check(`MAIN-19: the spectrum's summary: points, then a separator before the window, whose name holds a comma ("${
          elements["sum-spectrum"].textContent}"; 1 = yes)`,
          /^\d+ points \u00b7 \S/.test(elements["sum-spectrum"].textContent) ? 1 : 0, 1, 0);
    run("ws").readyState = 3;
    intervals.forEach(fn => fn());
    check(`MAIN-12: not reachable: both summaries "unknown", in the plain colour (1 = yes)`,
          elements["sum-tone"].textContent === "unknown" && elements["sum-sources"].textContent === "unknown" &&
          !/accent/.test(elements["sum-tone"].className + elements["sum-sources"].className) &&
          /^no data since \d\d:\d\d:\d\d: the gateway is not reachable$/.test(elements["sum-tone"].title) ? 1 : 0, 1, 0);
    check("MAIN-12: the sources' line emptied, not repeating that the gateway is not reachable (1 = yes)",
          elements["src-state"].textContent === "" && !elements["src-state"].hidden ? 1 : 0, 1, 0);
    run("unitsChanged()");
    check("MAIN-12: a redraw meanwhile (new units) keeps them unknown (1 = yes)",
          elements["sum-tone"].textContent === "unknown" ? 1 : 0, 1, 0);
    run("ws").readyState = 1;
    deliver(JSON.stringify(fresh()));
    intervals.forEach(fn => fn());
    check("MAIN-12: connected again, the summaries from the state (1 = 'Off', 'playing')",
          elements["sum-tone"].textContent === "Off" && /playing/.test(elements["sum-sources"].textContent) ? 1 : 0, 1, 0);
    delete sandbox.ScmHeader;
}
// MAIN-12: the reply to Reset counters that the gateway keeps for good goes at the next action, until Reset again
const refusedCounters = () => fresh({counters_message: "input counters: no such stream open"});
deliver(JSON.stringify(refusedCounters()));
check("MAIN-12: the counters' refusal shows (1 = yes)",
      elements["counters-msg"].textContent === "input counters: no such stream open" ? 1 : 0, 1, 0);
docEvent("pointerdown");
deliver(JSON.stringify(refusedCounters()));
check("MAIN-12: after the next click, the same stored refusal is not shown again (1 = empty)",
      elements["counters-msg"].textContent === "" ? 1 : 0, 1, 0);
docEvent("pointerdown");
fire("counters-reset");
deliver(JSON.stringify(refusedCounters()));
check("MAIN-12: Reset counters again: its refusal shows again (1 = yes)",
      elements["counters-msg"].textContent === "input counters: no such stream open" ? 1 : 0, 1, 0);
deliver(JSON.stringify(fresh()));

console.log("the panels without a stream, the scope's margin (MAIN-20, MAIN-17)");
const noStreams = fresh({input: null, output: null,
                         devices: {refreshes: 1, inputs: [{id: "a", name: "A", default: true, in_use: false}],
                                   outputs: [{id: "b", name: "B", default: true, in_use: false}]}});
deliver(JSON.stringify(noStreams));
check("MAIN-20: without streams the Input and Output panels stay (1 = not hidden)",
      !elements["in-panel"].hidden && !elements["out-panel"].hidden ? 1 : 0, 1, 0);
check(`MAIN-20: their lines say so ("${elements["in-line"].textContent}", "${elements["out-line"].textContent}"; 1 = yes)`,
      elements["in-line"].textContent === "No input stream." && elements["out-line"].textContent === "No output stream." &&
      elements["proc-summary"].textContent === "none" && elements["out-summary"].textContent === "none" ? 1 : 0, 1, 0);
check("MAIN-20: the Settings dialog's device lists offer the engine's devices without a stream (options)",
      elements["in-device"].options.length + elements["out-device"].options.length, 2, 0);
deliver(JSON.stringify(fresh()));

// The Output panel's volume line (app.js, volumeText): the level in dB and the slider's position on every platform
// where the system gives the volume, with the calibration page's words for the slider at 0 and for no level.
console.log("the Output panel's volume line");
{
    const withVolume = volume => fresh({output: Object.assign(JSON.parse(JSON.stringify(baseState.output)), {volume})});
    const cases = [
        [{known: true, mute: false, db: -12.3, scalar: 0.6}, "Volume: -12.30 dB, slider at 60 %."],
        [{known: true, mute: true, db: -758, scalar: 0}, "Volume: slider at 0, muted."],
        [{known: true, mute: false, db: null, scalar: 0.25}, "Volume: slider at 25 %."],
        [{known: true, mute: false, db: 1.5, scalar: 1}, "Volume: +1.50 dB, slider at 100 %."],
        [{known: false, mute: false, db: null, scalar: null}, "Volume: not readable."],
    ];
    for (const [v, want] of cases) {
        deliver(JSON.stringify(withVolume(v)));
        const got = elements["out-volume"].textContent;
        check(`the volume line for ${JSON.stringify(v)} ("${got}"; 1 = "${want}", the same in its title)`,
              got === want && elements["out-volume"].title === want ? 1 : 0, 1, 0);
    }
    deliver(JSON.stringify(fresh({output: null})));
    check(`without an output stream the volume line is empty ("${elements["out-volume"].textContent}"; 1 = yes)`,
          elements["out-volume"].textContent === "" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(fresh()));
}
check("MAIN-20: the y range's box carries its text as title (1 = yes)",
      elements["scope-y-val"].title === elements["scope-y-val"].textContent && elements["scope-y-val"].title !== "" ? 1 : 0, 1, 0);
check("MAIN-17 (d): at +-1 FS the scope keeps its 60 px left margin (px)", run("scopePlot.m.l"), 60, 0);
elements.vrange.value = "0.001"; fire("vrange");
check("MAIN-17 (d): at +-0.001 FS the margin holds '-0.0010' (px, 7 x 7.2 + 10 rounded up)", run("scopePlot.m.l"), 61, 0);
elements.vrange.value = "1"; fire("vrange");
check("MAIN-17 (d) and Section 9.9: back at +-1 FS, a range chosen, the margin follows its labels again (px)",
      run("scopePlot.m.l"), 60, 0);
// Section 9.9, keepAxes: drawn again with its axes unchanged, the scope paints its plot area alone (no tick label and
// no unit, the texts of the margins); with its margins' record reset (as after a resize) it paints them again
for (const [name, word] of [["scopePlot", "scope"], ["specPlot", "spectrum"]]) {
    const all = texts(name).filter(t => /^[-\u2212]?\d/.test(t));
    run(name + ".ctx").texts = [];
    sandbox.requestDraw();
    const again = (run(name + ".ctx").texts || []).filter(t => /^[-\u2212]?\d/.test(t));
    check(`Section 9.9: the ${word} drawn in full has its tick labels (count)`, all.length > 3 ? 1 : 0, 1, 0);
    check(`Section 9.9: drawn again with the same axes, the ${word} draws no tick label (count)`, again.length, 0, 0);
    check(`Section 9.9: after its margins' record is reset the ${word} draws them all again (count)`,
          texts(name).filter(t => /^[-\u2212]?\d/.test(t)).length, all.length, 0);
}
// the spectrum's margin column (interfaces.md, Section 9.2): Save CSV and the FFT's lines out of the heading, after the
// canvas; the column 64 px wide from 6 px right of the plot area (the 800 px stand-in canvas, its right margin 70 px)
check("the spectrum's heading holds neither the FFT's line nor Save CSV; both in the margin column after the canvas " +
      "(1 = yes)", /<canvas id="spectrum"><\/canvas>\s*<span id="spec-cursor" class="small cursor-readout"><\/span>\s*<div id="spec-side" class="plot-side small"><a id="spec-csv" [^>]*>Save CSV<\/a><div id="spec-info" class="value"><\/div><\/div>/.test(html) &&
      !/<div class="plot-head"><h2>Spectrum<\/h2>[^\n]*id="spec-(info|csv)"/.test(html) ? 1 : 0, 1, 0);
check(`the margin column placed: left ${elements["spec-side"].style.left}, width ${elements["spec-side"].style.width} ` +
      "(1 = 736px and 64px)", elements["spec-side"].style.left === "736px" && elements["spec-side"].style.width === "64px"
      ? 1 : 0, 1, 0);

// ---- the FFT length and window in their dialog (fftdialog.js; interfaces.md, Section 8.7) -----------------------------
console.log("FFT length and window");
{
    // the stand-in's elements have no dialog methods: the dialog's own, as a browser gives them
    elements["fft-dialog"].show = function () { this.open = true; };
    elements["fft-dialog"].close = function () { this.open = false; };
    deliver(JSON.stringify(state0));  // 48 kHz input; spectrum 8192 points, flat top, overlap 50 %; spectrogram 2048, Hann, 75 %
    elements["rta-on"].checked = false;
    run("updateSpecInfo()");
    check(`the spectrum's length button reads "8192 points" ("${elements["nfft-pick"].textContent}")`,
          elements["nfft-pick"].textContent === "8192 points" ? 1 : 0, 1, 0);
    check(`the spectrum's line: bin 5.859 Hz, ENBW 22.09 Hz (flat top, 3.770 bins) ("${elements["spec-res"].textContent}")`,
          elements["spec-res"].textContent === "bin 5.859 Hz · ENBW 22.09 Hz" ? 1 : 0, 1, 0);
    check(`the spectrogram's line: bin 23.44 Hz, ENBW 35.16 Hz (Hann, 1.5 bins) ("${elements["sg-res"].textContent}")`,
          elements["sg-res"].textContent === "bin 23.44 Hz · ENBW 35.16 Hz" ? 1 : 0, 1, 0);
    check(`the spectrum's margin: points over 8192, then ENBW over 22.09 Hz ("${elements["spec-info"].innerHTML}")`,
          elements["spec-info"].innerHTML.startsWith(
              "<div><div>points</div><div>8192</div></div><div><div>ENBW</div><div>22.09 Hz</div></div>") ? 1 : 0, 1, 0);
    check(`the margin's title: points, bin and ENBW ("${elements["spec-info"].title}")`,
          elements["spec-info"].title.startsWith("8192 points · bin 5.859 Hz · ENBW 22.09 Hz") ? 1 : 0, 1, 0);
    check(`the folded spectrum box's summary gives the ENBW ("${elements["sum-spectrum"].textContent}")`,
          elements["sum-spectrum"].textContent.endsWith("· ENBW 22.09 Hz") ? 1 : 0, 1, 0);

    // The windows (framework_plan.md, Section 63): Heinzel's flat tops first in the spectrum's list, HFT144D the
    // default in index.html, SciPy's flat top kept; the same three in the spectrogram's list; HFT144D's ENBW line.
    const specWindows = elements["window"].options.map(o => o.value).join(", ");
    check(`the spectrum's window list ("${specWindows}")`,
          specWindows === "hft144d, hft116d, hft90d, flattop, blackmanharris7, albrecht7, blackmanharris, hann, rect"
              ? 1 : 0, 1, 0);
    check("index.html selects HFT144D as the spectrum's window (1 = yes)",
          /<select id="window" hidden>\s*<option value="hft144d" selected>Flat top, HFT144D<\/option>/.test(html) ? 1 : 0,
          1, 0);
    const sgWindows = elements["sg-window"].options.map(o => o.value).join(", ");
    check(`the spectrogram's window list ("${sgWindows}")`,
          sgWindows === "hann, blackmanharris, albrecht7, hft144d, hft116d, hft90d, flattop, rect" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0, {spectrum: Object.assign({}, state0.spectrum, {window: "hft144d"})})));
    run("updateSpecInfo()");
    check(`the spectrum's line with HFT144D: bin 5.859 Hz, ENBW 26.59 Hz (4.5386 bins) ("${elements["spec-res"].textContent}")`,
          elements["spec-res"].textContent === "bin 5.859 Hz \u00b7 ENBW 26.59 Hz" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(state0));
    run("updateSpecInfo()");

    fire("spec-fft-up");
    check("spectrum heading doubles the FFT length", sent.at(-1).nfft, 16384, 0);
    check("spectrogram length is independent", Number(elements["sg-fft-val"].textContent), 2048, 0);
    fire("spec-fft-dn");
    fire("sg-fft-dn");
    check("spectrogram heading halves the FFT length", sent.at(-1).nfft, 1024, 0);
    fire("sg-fft-up");
    check("FFT length in the dialog follows the heading", Number(elements["sg-nfft"].value), 2048, 0);
    const beforeLevels = sent.length;
    fire("spec-top-dn");
    fire("spec-bottom-up");
    fire("sg-top-dn");
    fire("sg-bottom-up");
    check("spectrum upper limit", Number(elements.ytop.value), -20, 0);
    check("spectrum lower limit", Number(elements.ybottom.value), -140, 0);
    check("spectrogram upper limit", Number(elements["sg-top"].value), -20, 0);
    check("spectrogram lower limit", Number(elements["sg-bottom"].value), -120, 0);
    fire("spec-top-up");
    fire("spec-bottom-dn");
    fire("sg-top-up");
    fire("sg-bottom-dn");
    check("top limit disables further increases", elements["spec-top-up"].disabled ? 1 : 0, 1, 0);
    check("display limits send no commands", sent.length, beforeLevels, 0);
    fire("nfft-pick");
    check("the length button opens the dialog (1 = yes)", elements["fft-dialog"].open ? 1 : 0, 1, 0);
    check("the spectrum's dialog hides the spectrogram's row limit and combining (1 = yes)",
          elements["fft-maxrows"].hidden && elements["fft-combine"].hidden ? 1 : 0, 1, 0);
    let tbl = elements["fft-table"].innerHTML;
    check("the spectrum's table: a row per length, 1024 to 524288", (tbl.match(/<tr data-n=/g) || []).length, 10, 0);
    check("the 262144 row: bin 0.1831 Hz, ENBW 0.6904 Hz, segment 5.46 s, a new frame every 2.73 s (1 = yes)",
          /<tr data-n="262144">.*?0\.1831 Hz.*?0\.6904 Hz.*?5\.46 s.*?2\.73 s/.test(tbl) ? 1 : 0, 1, 0);
    check(`the basis line: the input's rate and the overlap set on the page ("${elements["fft-basis"].textContent}")`,
          /^At 48000 Hz \(input\); .*ENBW 3\.77 bins; overlap 50 %\.$/.test(elements["fft-basis"].textContent) ? 1 : 0, 1, 0);
    check("the spectrum's table heads its last column 'New frame every' (1 = yes)",
          tbl.includes("<th>New frame every</th>") ? 1 : 0, 1, 0);
    let n0 = sent.length;
    run("FftDialog.pick(65536)");
    let sm = sent.filter(m => m.type === "spectrum").pop();
    check("a row applies its length: the spectrum's settings sent with 65536 points (1 = yes)",
          sent.length === n0 + 1 && sm.nfft === 65536 && elements["nfft"].value === "65536" ? 1 : 0, 1, 0);
    check(`the button follows ("${elements["nfft-pick"].textContent}")`,
          elements["nfft-pick"].textContent === "65536 points" ? 1 : 0, 1, 0);
    elements["fft-window"].value = "hann";
    fire("fft-window");
    sm = sent.filter(m => m.type === "spectrum").pop();
    check("the dialog's window list applies a window: the spectrum sent with Hann (1 = yes)",
          sm.window === "hann" && elements["window"].value === "hann" ? 1 : 0, 1, 0);
    check(`the line follows: 65536 points with Hann, bin 0.7324 Hz, ENBW 1.099 Hz ("${elements["spec-res"].textContent}")`,
          elements["spec-res"].textContent === "bin 0.7324 Hz · ENBW 1.099 Hz" ? 1 : 0, 1, 0);

    fire("sg-nfft-pick");
    tbl = elements["fft-table"].innerHTML;
    check("the spectrogram's button retargets the open dialog: a row per length, 16 to 1048576",
          (tbl.match(/<tr data-n=/g) || []).length, 17, 0);
    check("the spectrogram's table heads its last column 'New row every' (1 = yes)",
          tbl.includes("<th>New row every</th>") ? 1 : 0, 1, 0);
    check("the 2048 row is marked current and a new row comes every 10.7 ms at 75 % overlap (1 = yes)",
          /<tr data-n="2048" class="current".*?10\.7 ms/.test(tbl) ? 1 : 0, 1, 0);
    check(`the spectrogram's basis line: overlap 75 %, at most 100 rows a second, power mean ` +
          `("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.endsWith("overlap 75 %; at most 100 rows a second, power mean.") ? 1 : 0,
          1, 0);
    // the row limit and the combining (framework_plan.md, Section 156.7): in the spectrogram's dialog only; at 25 rows
    // a second the 93.75 FFTs a second of 2048 points and 75 % overlap go four to a row, 4 x 512 / 48000 s = 42.7 ms
    check("the spectrogram's dialog shows the row limit and the combining (1 = yes)",
          !elements["fft-maxrows"].hidden && !elements["fft-combine"].hidden ? 1 : 0, 1, 0);
    elements["fft-maxrows"].value = "25";
    fire("fft-maxrows");
    let gr = sent.filter(m => m.type === "spectrogram").pop();
    check("the row limit 25 sent with the spectrogram's settings (1 = yes)",
          gr.max_rows === 25 && gr.combine === "mean" && elements["sg-maxrows"].value === "25" ? 1 : 0, 1, 0);
    tbl = elements["fft-table"].innerHTML;
    check("at 25 rows a second the 2048 row gives a new row every 42.7 ms (1 = yes)",
          /<tr data-n="2048" class="current".*?42\.7 ms/.test(tbl) ? 1 : 0, 1, 0);
    elements["fft-combine"].value = "peak";
    fire("fft-combine");
    gr = sent.filter(m => m.type === "spectrogram").pop();
    check("the peak hold sent, the limit kept (1 = yes)", gr.combine === "peak" && gr.max_rows === 25 ? 1 : 0, 1, 0);
    check(`the basis line names them ("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.endsWith("at most 25 rows a second, peak hold.") ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0,
        {spectrogram: Object.assign({}, state0.spectrogram, {max_rows: 10, combine: "mean"})})));
    check("the state followed into the lists: 10 rows a second, power mean (1 = yes)",
          elements["sg-maxrows"].value === "10" && elements["sg-combine"].value === "mean" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0,
        {spectrogram: Object.assign({}, state0.spectrogram, {max_rows: 100, combine: "mean"})})));
    n0 = sent.length;
    run("FftDialog.pick(4096)");
    const gm = sent.filter(m => m.type === "spectrogram").pop();
    check("a row applies its length: the spectrogram's settings sent with 4096 points (1 = yes)",
          sent.length === n0 + 1 && gm.nfft === 4096 && elements["sg-nfft"].value === "4096" ? 1 : 0, 1, 0);
    docEvent("keydown", {key: "Escape"});
    check("Escape shuts the dialog (1 = yes)", elements["fft-dialog"].open ? 0 : 1, 1, 0);
}

// ---- the persistence pictures (interfaces.md, Section 24.5) ----------------------------------------------------------
// The zero-run decoding against codings worked out by hand, a coded and an uncoded picture fed through the connection,
// each pixel's colour against the formula of Section 24.5 (channel colour: the channel's colour with opacity v; colour
// map: the map's colour at round(255 s), s = (v / 255)^2, opacity 255 min(1, s / 0.2)), the canvases kept from one
// picture to the next of the same size, and the views asked for while the tab is hidden.
console.log("persistence pictures");
{
    const hexBytes = h => Uint8Array.from(h.match(/../g).map(x => parseInt(x, 16)));
    const d = run("zeroRunsDecode")(hexBytes("030405060007030109"), 11);
    check(`decoding 03 04 05 06 00 07 03 01 09 gives 3 zeros, 5 6 0 7, 3 zeros, 9 ("${Array.from(d).join(" ")}"; 1 = yes)`,
          Array.from(d).join(" ") === "0 0 0 5 6 0 7 0 0 0 9" ? 1 : 0, 1, 0);
    const d2 = run("zeroRunsDecode")(hexBytes("a09c010101"), 20001);
    check("decoding a09c01 01 01: a run of 20000 zeros (a three-byte count), then 1 (1 = yes)",
          d2[20000] === 1 && d2.subarray(0, 20000).every(v => v === 0) ? 1 : 0, 1, 0);
    let threw = 0;
    try { run("zeroRunsDecode")(hexBytes("0304050600070301"), 11); } catch (e) { threw = 1; }
    check("a coding cut short is refused (1 = refused)", threw, 1, 0);
    threw = 0;
    try { run("zeroRunsDecode")(hexBytes("030405060007030109"), 12); } catch (e) { threw = 1; }
    check("a coding that fills fewer bytes than the picture has is refused (1 = refused)", threw, 1, 0);

    // A coding as the gateway's (a token per stretch of zeros and of lit bytes; the gateway also keeps short gaps in
    // the literal, which the decoder reads the same way).
    const code = b => {
        const out = [];
        const varint = n => { while (n >= 128) { out.push((n & 127) | 128); n >>>= 7; } out.push(n); };
        let i = 0;
        while (i < b.length) {
            let z = i;
            while (z < b.length && b[z] === 0) z++;
            let e = z;
            while (e < b.length && b[e] !== 0) e++;
            varint(z - i); varint(e - z);
            for (let k = z; k < e; k++) out.push(b[k]);
            i = e;
        }
        return Uint8Array.from(out);
    };
    const picture = (w, h, ch, bytes, coded, seq) => {
        const body = coded ? code(bytes) : bytes, buf = new ArrayBuffer(64 + body.length), dv = new DataView(buf);
        dv.setUint32(0, 7, true); dv.setUint32(4, ch, true); dv.setUint32(8, w * h, true);
        dv.setUint32(12, coded ? 65536 : 0, true); dv.setFloat64(16, -0.001, true); dv.setFloat64(24, 0.01 / w, true);
        dv.setUint32(32, w, true); dv.setUint32(36, h, true); dv.setUint32(40, 1, true); dv.setUint32(44, 1, true);
        dv.setFloat64(48, 321, true); dv.setFloat64(56, seq, true);
        new Uint8Array(buf, 64).set(body);
        return buf;
    };
    // 2 channels of 16 x 8 pixels: a band of bytes 1 to 255 in rows 2 to 5, zeros elsewhere
    const W = 16, H = 8, bytes = new Uint8Array(2 * W * H);
    for (let c = 0; c < 2; c++)
        for (let y = 2; y < 6; y++)
            for (let x = 0; x < W; x++) bytes[c * W * H + y * W + x] = 1 + ((c * 97 + y * 31 + x * 17) % 255);
    run("rgbCache.set('--ch1', [200, 40, 10]); rgbCache.set('--ch2', [10, 120, 250])");  // the channels' colours
    elements.persist.value = "records:32";
    fire("persist");
    const seq = run("persistSeq");
    deliver(picture(W, H, 2, bytes, true, seq));
    const f = run("persistFrame");
    check("a coded picture: flagged (bit 16, flags & 65536), its points W H (1 = yes)",
          (f.flags & 65536) && f.points === W * H ? 1 : 0, 1, 0);
    const diff = Array.from(f.bytes).reduce((a, v, i) => a + (v !== bytes[i]), 0);
    check("a coded picture: bytes differing from the picture's after decoding", diff, 0, 0);
    check("a coded picture of the settings in force is drawn (1 = shown)", run("persistShown() !== null") ? 1 : 0, 1, 0);
    // The heading's count (plan Section 81): from a gateway without bit 19 the traces counted; with bit 19 the traces
    // the picture holds, a 64-bit float after the rows touched, the bytes from offset 96.
    run("persistCount()");
    check(`the scope's count without bit 19: the traces counted, 321 ("${elements["scope-persist"].textContent}"; 1 = yes)`,
          elements["scope-persist"].textContent === "persistence of 321 traces" ? 1 : 0, 1, 0);
    {
        const body = code(bytes), buf = new ArrayBuffer(96 + body.length), dv = new DataView(buf);
        new Uint8Array(buf).set(new Uint8Array(picture(W, H, 2, bytes, true, seq), 0, 64));
        dv.setUint32(12, 65536 | (1 << 17) | (1 << 19), true);
        dv.setFloat64(48, 400, true);
        dv.setFloat64(64, 1, true); dv.setFloat64(72, 0, true); dv.setUint32(80, 0, true); dv.setUint32(84, H, true);
        dv.setFloat64(88, 32, true);
        new Uint8Array(buf, 96).set(body);
        deliver(buf);
    }
    run("persistCount()");
    const fh = run("persistFrame");
    check(`the scope's count with bit 19: the traces held, 32 of 400 counted ("${elements["scope-persist"].textContent}"; 1 = yes)`,
          elements["scope-persist"].textContent === "persistence of 32 traces" && fh.records === 400 &&
          fh.framesHeld === 32 && /persistence of 32 traces/.test(elements["scope-persist"].title) ? 1 : 0, 1, 0);
    check("  its bytes read after the count (bytes that differ)",
          Array.from(fh.bytes).reduce((a, v, i) => a + (v !== bytes[i]), 0), 0, 0);
    // The expected pixels, composited here on their own: each channel's colour (r, g, b, a bytes), a later channel's
    // over an earlier one's, source-over without premultiplying, every component rounded.
    const over = (t, b) => {
        const at = t[3] / 255, ab = b[3] / 255, wb = ab * (1 - at), a = at + wb;
        if (a <= 0) return [0, 0, 0, 0];
        return [0, 1, 2].map(k => Math.round((t[k] * at + b[k] * wb) / a)).concat([Math.round(255 * a)]);
    };
    const expected = (b, colourOf) => {
        const out = new Uint8Array(4 * W * H);
        for (let i = 0; i < W * H; i++) {
            let px = [0, 0, 0, 0];
            for (let c = 0; c < 2; c++) {
                const v = b[c * W * H + i];
                if (v === 0) continue;
                const col = colourOf(c, v);
                px = px[3] === 0 ? col : over(col, px);
            }
            out.set(px, 4 * i);
        }
        return out;
    };
    const differing = (got, want) => want.reduce((a, v, k) => a + (got[k] !== v), 0);
    const img = run("persistImage");
    check("one canvas for the channels, of the picture's size (1 = yes)",
          img.cv.width === W && img.cv.height === H ? 1 : 0, 1, 0);
    const rgb = [[200, 40, 10], [10, 120, 250]];
    const byChannel = (c, v) => [...rgb[c], v];
    check("channel colour: pixel components differing from (the channel's colour, opacity v), channel 2 over channel 1",
          differing(img.cv.pixels[0], expected(bytes, byChannel)), 0, 0);
    const cv0 = img.cv;
    elements["persist-colour"].value = "map";
    run("requestDraw('scope')");
    const map = run(`COLORMAPS[$("sg-cmap").value]`), q = new Uint8ClampedArray(4);  // the map the page has selected
    const byMap = (c, v) => {
        const s = (v / 255) * (v / 255), e = map[Math.min(255, Math.round(s * 255))];
        q[0] = 255 * e[0]; q[1] = 255 * e[1]; q[2] = 255 * e[2]; q[3] = 255 * Math.min(1, s / 0.2);
        return Array.from(q);
    };
    check(`colour map (${elements["sg-cmap"].value}): pixel components differing from the map's colour at round(255 s), opacity 255 min(1, s / 0.2), channel 2 over channel 1`,
          differing(run("persistImage").cv.pixels[0], expected(bytes, byMap)), 0, 0);
    elements["persist-colour"].value = "channel";
    const bytes2 = bytes.map(v => (v ? 255 - v + 1 : 0));
    for (let x = 0; x < W; x += 3) bytes2[W * H + 3 * W + x] = 0;  // channel 2 dark in some pixels channel 1 lights
    deliver(picture(W, H, 2, bytes2, false, seq));
    const f2 = run("persistFrame");
    check("an uncoded picture (no bit 16): its bytes as they came (bytes differing)",
          Array.from(f2.bytes).reduce((a, v, i) => a + (v !== bytes2[i]), 0), 0, 0);
    check("a second picture of the same size draws on the same canvas (1 = kept)",
          run("persistImage").cv === cv0 ? 1 : 0, 1, 0);
    check("and its pixels follow the new bytes (components differing from the composite)",
          differing(run("persistImage").cv.pixels[0], expected(bytes2, byChannel)), 0, 0);
    deliver(picture(W, H, 2, bytes2, true, seq));
    check("the same picture coded: the same pixels (components differing from the composite)",
          differing(run("persistImage").cv.pixels[0], expected(bytes2, byChannel)), 0, 0);
    deliver(picture(W + 4, H, 2, new Uint8Array(2 * (W + 4) * H), true, seq));
    check("a picture of another size gets a canvas of its size (1 = yes)",
          run("persistImage").cv.width === W + 4 && run("persistImage").cv !== cv0 ? 1 : 0, 1, 0);
    // A scope frame alone does not redraw the scope while a picture is shown; a picture does.
    elements.scope.getContext("2d").calls.drawImage = 0;
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));
    const afterScope = elements.scope.getContext("2d").calls.drawImage || 0;
    deliver(picture(W + 4, H, 2, new Uint8Array(2 * (W + 4) * H), true, seq));
    check(`while a picture is shown: a scope frame draws nothing, a picture draws itself (${afterScope} then ${elements.scope.getContext("2d").calls.drawImage || 0} drawImage calls; 1 = yes)`,
          afterScope === 0 && (elements.scope.getContext("2d").calls.drawImage || 0) === 1 ? 1 : 0, 1, 0);

    // The page's fade and the rows touched (bit 17 of the flags, Section 24.5). A picture with bit 17 carries its fade
    // F at publication, the rate lambda (per second) and the rows touched, and its bytes are those of fade 1. The page
    // fades it from the moment it came, F(t) = F exp(-lambda t), through faded colour tables (index i becomes
    // round(i sqrt(F(t)))), draws it again at its own frames until its brightest pixel lies below half a step, and
    // clears and uploads only the rows touched (putImageData's dirty rectangle). The page's clock and its animation
    // frames are stood in for here: a frame runs when pump() says, and canvases made from here on keep a screen that
    // takes only the rows each upload names.
    let clockMs = 5000;
    sandbox.performance = {now: () => clockMs};
    const frames = [];
    sandbox.requestAnimationFrame = cb => { frames.push(cb); };
    // the page's timers on the same clock: a fading picture asks for its next redraw at most 100 ms on (app.js,
    // FADE_REDRAW_MS), which the pump runs when due, before the frames it asks for
    const timers = [];
    sandbox.setTimeout = (fn, ms) => { timers.push({at: clockMs + (ms || 0), fn}); return timers.length; };
    const pump = () => {
        for (const t of timers.splice(0)) { if (t.at <= clockMs) t.fn(); else timers.push(t); }
        const due = frames.splice(0); due.forEach(cb => cb(clockMs)); return due.length;
    };
    const asked = () => frames.length + timers.length;  // a frame or a timer asked for
    const uploads = [], createElement = sandbox.document.createElement;
    sandbox.document.createElement = tag => {
        const el = createElement(tag);
        if (tag !== "canvas") return el;
        const getContext = el.getContext;
        el.getContext = () => {
            const cx = getContext();
            if (!el.recording) {
                el.recording = true;
                const put = cx.putImageData;
                cx.putImageData = (pic, x, y, dx = 0, dy = 0, dw = pic.width, dh = pic.height) => {
                    el.screen = el.screen || new Uint8ClampedArray(4 * pic.width * pic.height);
                    uploads.push([dy, dh, dx, dw]);
                    el.screen.set(pic.data.subarray(4 * dy * pic.width, 4 * (dy + dh) * pic.width), 4 * dy * pic.width);
                    return put(pic, x, y);
                };
            }
            return cx;
        };
        return el;
    };
    // A picture with bit 17: the 32 bytes after the header (generation 2, `rec` traces counted), then the fade, the
    // rate and the rows touched, then the bytes from offset 88.
    const pictureV2 = (w, h, ch, b, coded, sq, fade, rate, first, end, rec) => {
        const body = coded ? code(b) : b, buf = new ArrayBuffer(88 + body.length), dv = new DataView(buf);
        dv.setUint32(0, 7, true); dv.setUint32(4, ch, true); dv.setUint32(8, w * h, true);
        dv.setUint32(12, (coded ? 65536 : 0) | 131072, true); dv.setFloat64(16, -0.001, true); dv.setFloat64(24, 0.01 / w, true);
        dv.setUint32(32, w, true); dv.setUint32(36, h, true); dv.setUint32(40, 2, true); dv.setUint32(44, 5, true);
        dv.setFloat64(48, rec, true); dv.setFloat64(56, sq, true);
        dv.setFloat64(64, fade, true); dv.setFloat64(72, rate, true); dv.setUint32(80, first, true); dv.setUint32(84, end, true);
        new Uint8Array(buf, 88).set(body);
        return buf;
    };
    elements.persist.value = "seconds:2";
    fire("persist");
    pump();
    const seq3 = run("persistSeq"), W3 = 24, H3 = 10, lam = Math.log(255) / 2, F0 = 0.9;
    // One channel, rows 3 to 6 lit with shares s from (1/96)^1.5 to 1, sent as the engine's bytes of fade 1,
    // round(255 sqrt(s)); the engine's faded bytes would be round(255 sqrt(F s)).
    const shares = new Float64Array(W3 * H3), b3 = new Uint8Array(W3 * H3);
    for (let k = 0; k < 4 * W3; k++) {
        const s = Math.pow((k + 1) / (4 * W3), 1.5);
        shares[3 * W3 + k] = s;
        b3[3 * W3 + k] = Math.floor(255 * Math.sqrt(s) + 0.5);
    }
    const engineFaded = (F, sh) => Array.from(sh, s => (s > 0 ? Math.floor(255 * Math.sqrt(F * s) + 0.5) : 0));
    deliver(pictureV2(W3, H3, 1, b3, true, seq3, F0, lam, 3, 7, 400));
    const f3 = run("persistFrame");
    check(`bit 17: the fade, its rate and the rows touched as sent (${f3.fade}, ${f3.rate}, ${f3.rowFirst} to ${f3.rowEnd}; 1 = yes)`,
          f3.fade === F0 && f3.rate === lam && f3.rowFirst === 3 && f3.rowEnd === 7 && f3.bytes[3 * W3 + 4 * W3 - 1] === 255 ? 1 : 0,
          1, 0);
    pump();
    const cv3 = run("persistImage").cv;
    // Channel colour: a pixel's opacity is its index, so the page's index can be read off the screen.
    const against = (F, b, sh) => {
        const g = Math.sqrt(F), e = engineFaded(F, sh);
        let rule = 0, far = 0, apart = 0, colour = 0;
        for (let i = 0; i < W3 * H3; i++) {
            const a = cv3.screen[4 * i + 3], want = Math.round(b[i] * g), dd = Math.abs(a - e[i]);
            rule += a !== want;
            far += dd > 1;
            apart += dd === 1;
            if (a > 0) colour += cv3.screen[4 * i] !== 200 || cv3.screen[4 * i + 1] !== 40 || cv3.screen[4 * i + 2] !== 10;
        }
        return {rule, far, apart, colour};
    };
    let cmp = against(F0, b3, shares);
    check(`fade 0.9 at arrival: pixels off the page's rule, opacity round(b sqrt(F)) in the channel's colour (${cmp.colour} off its colour)`,
          cmp.rule + cmp.colour, 0, 0);
    check(`fade 0.9: pixels more than one step from the engine's faded bytes round(255 sqrt(F s)) (${cmp.apart} of 96 one step apart)`,
          cmp.far, 0, 0);
    check(`a new canvas: the upload takes only the rows touched, 3 to 6 (${JSON.stringify(uploads)}; 1 = yes)`,
          uploads.length === 1 && uploads[0].join(" ") === `3 4 0 ${W3}` ? 1 : 0, 1, 0);
    check("a fading picture asks for its next redraw (frames and timers asked for)", asked(), 1, 0);
    clockMs += 250;
    pump();
    const F1 = F0 * Math.exp(-lam * 0.25);
    cmp = against(F1, b3, shares);
    check(`0.25 s later, without a new picture: the fade F exp(-lambda t) = ${F1.toFixed(4)}, pixels off the page's rule`,
          cmp.rule + cmp.colour, 0, 0);
    check(`0.25 s later: pixels more than one step from the engine's faded bytes (${cmp.apart} of 96 one step apart)`,
          cmp.far, 0, 0);
    check(`a step of the fade uploads the rows touched only (${JSON.stringify(uploads[1])}; 1 = yes)`,
          uploads.length === 2 && uploads[1].join(" ") === `3 4 0 ${W3}` ? 1 : 0, 1, 0);
    // The colour map faded through its table: each pixel the map's colour at index round(b sqrt(F)), and that index
    // within one step of the engine's faded byte.
    elements["persist-colour"].value = "map";
    run("requestDraw('scope')");
    pump();
    {
        const g = Math.sqrt(F1), e = engineFaded(F1, shares);
        const colourOf = v => (v === 0 ? [0, 0, 0, 0] : byMap(0, v));
        let rule = 0, far = 0;
        for (let i = 0; i < W3 * H3; i++) {
            const got = Array.from(cv3.screen.subarray(4 * i, 4 * i + 4)), same = c => c.every((v, k) => v === got[k]);
            rule += !same(colourOf(Math.round(b3[i] * g)));
            far += ![e[i] - 1, e[i], e[i] + 1].some(v => v >= 0 && v <= 255 && same(colourOf(v)));
        }
        check("colour map, faded: pixels differing from the map's colour at index round(b sqrt(F))", rule, 0, 0);
        check("colour map, faded: pixels whose colour is not that of an index within one step of the engine's faded byte",
              far, 0, 0);
    }
    elements["persist-colour"].value = "channel";
    // Another picture, rows 5 to 8 lit at fade 1: the rows of the earlier one (3 to 6) are cleared, and the upload is
    // the union, rows 3 to 8; the screen then shows the new picture everywhere.
    const shares4 = new Float64Array(W3 * H3), b4 = new Uint8Array(W3 * H3);
    for (let k = 0; k < 4 * W3; k++) {
        shares4[5 * W3 + k] = Math.pow((4 * W3 - k) / (4 * W3), 2);
        b4[5 * W3 + k] = Math.floor(255 * Math.sqrt(shares4[5 * W3 + k]) + 0.5);
    }
    uploads.length = 0;
    deliver(pictureV2(W3, H3, 1, b4, false, seq3, 1, lam, 5, 9, 401));
    pump();
    cmp = against(1, b4, shares4);
    check(`an uncoded picture of rows 5 to 8: the upload is the union with the earlier rows, 3 to 8 (${JSON.stringify(uploads)}; 1 = yes)`,
          uploads.length === 1 && uploads[0].join(" ") === `3 6 0 ${W3}` ? 1 : 0, 1, 0);
    check("and the screen shows the new picture everywhere (pixels off the rule, the earlier rows cleared)",
          cmp.rule + cmp.colour, 0, 0);
    // Left alone, the picture fades at the page's frames (one each 100 ms here) until round(255 sqrt(F)) = 0, after
    // ln(4 x 255^2) / lambda = 4.500 s, so at the frame of 4.6 s, and then asks for no more frames; the last upload
    // clears its rows.
    let tDark = 0;
    for (let n = 0; n < 100 && asked(); n++) {
        clockMs += 100;
        pump();
        tDark = (n + 1) * 0.1;
    }
    const tStop = Math.log(4 * 255 * 255) / lam;
    check(`faded out: the last frame drawn at ${tDark.toFixed(1)} s, the first after ln(4 x 255^2) / lambda = ${tStop.toFixed(4)} s (s)`,
          tDark, (Math.floor(tStop / 0.1) + 1) * 0.1, 1e-9);
    check("faded out: no redraw asked for afterwards (frames and timers asked for)", asked(), 0, 0);
    check("faded out: lit pixels on the screen", cv3.screen.reduce((a, v, k) => a + (k % 4 === 3 && v > 0), 0), 0, 0);
    check(`faded out: the last upload cleared rows 5 to 8 (${JSON.stringify(uploads[uploads.length - 1])}; 1 = yes)`,
          uploads[uploads.length - 1].join(" ") === `5 4 0 ${W3}` ? 1 : 0, 1, 0);
    // A picture that does not fade with time (in records, or infinite) asks for no further frame.
    deliver(pictureV2(W3, H3, 1, b4, true, seq3, 1, 0, 5, 9, 402));
    pump();
    check("a picture with rate 0 is drawn once and asks for no further redraw (frames and timers asked for)", asked(), 0, 0);
    // Held plots (Hold plots): the fade stops where it was, and no frame is asked for.
    run("state").running = false;
    const held = pictureV2(W3, H3, 1, b4, true, seq3, 1, lam, 5, 9, 403);
    deliver(held);
    pump();
    const heldFrames = frames.length;
    clockMs += 1000;
    run("requestDraw('scope')");
    pump();
    cmp = against(1, b4, shares4);
    check(`held: no frame asked for (${heldFrames}), and 1 s later a redraw shows the picture as it was (pixels off fade 1)`,
          heldFrames + cmp.rule, 0, 0);
    run("state").running = true;
    run("requestDraw('scope')");
    pump();
    cmp = against(Math.exp(-lam), b4, shares4);
    check("running again: the fade of the time since the picture came, exp(-lambda 1 s) (pixels off the rule)",
          cmp.rule, 0, 0);
    // The same picture again 0.5 s later (as the gateway sends its newest when the tab shows again): its fade runs on
    // from when it first came, exp(-lambda 1.5 s), rather than starting again at 1.
    clockMs += 500;
    deliver(held.slice(0));
    pump();
    cmp = against(Math.exp(-lam * 1.5), b4, shares4);
    check(`the same picture again: it keeps the moment it first came (fade ${Math.exp(-lam * 1.5).toFixed(4)}; pixels off the rule)`,
          cmp.rule, 0, 0);
    // Another picture (one trace more) starts from its own fade, here 1.
    deliver(pictureV2(W3, H3, 1, b4, true, seq3, 1, lam, 5, 9, 404));
    pump();
    cmp = against(1, b4, shares4);
    check("a picture with one trace more: its own fade from its arrival, 1 (pixels off the rule)", cmp.rule, 0, 0);
    // The stand-ins go: persistence off, the frame asked for run, the page's own clock and frames again.
    elements.persist.value = "off";
    fire("persist");
    pump();
    sandbox.requestAnimationFrame = cb => cb();
    sandbox.setTimeout = () => {};
    delete sandbox.performance;
    sandbox.document.createElement = createElement;
    elements.persist.value = "off";
    fire("persist");

    // The tab hidden: no scope, persistence, spectrum or, with no 3D window open, spectrogram rows asked for
    // (framework_plan.md, Section 186.5, the way H2); the readout still.
    const wasSg = elements["show-spectrogram"].checked;
    elements["show-spectrogram"].checked = true;
    sandbox.document.hidden = true;
    docEvent("visibilitychange");
    let vm1 = sent.filter(m => m.type === "views").pop();
    check(`hidden tab: the scope, persistence, spectrum and spectrogram not asked for, the readout still (${JSON.stringify(vm1)}; 1 = yes)`,
          !vm1.scope && !vm1.persist && !vm1.spectrum && vm1.spectrogram === false && !run("wfOpen()") &&
          vm1.readout ? 1 : 0, 1, 0);
    sandbox.document.hidden = false;
    docEvent("visibilitychange");
    vm1 = sent.filter(m => m.type === "views").pop();
    check(`shown again: the views as the panels say, the spectrogram's rows too (${JSON.stringify(vm1)}; 1 = yes)`,
          vm1.scope === elements["show-scope"].checked && vm1.persist === elements["show-scope"].checked &&
          vm1.spectrum === elements["show-spectrum"].checked && vm1.spectrogram === true ? 1 : 0, 1, 0);
    elements["show-spectrogram"].checked = wasSg;
}

// ---- the tone generator's frequency knob (knob.js; interfaces.md, Section 8.8) ---------------------------------------
console.log("the tone generator's frequency knob");
{
    elements["knob-dialog"].show = function () { this.open = true; };
    elements["knob-dialog"].close = function () { this.open = false; };
    deliver(JSON.stringify(state0));  // the tone off at 1000 Hz; a 48 kHz output
    elements["freq"].dataset = {};
    elements["freq"].value = "1000";
    fire("freq-knob");
    check("the tone's knob button opens the dialog, not as a modal one (1 = yes)", elements["knob-dialog"].open ? 1 : 0, 1, 0);
    check(`the dialog's title ("${elements["knob-title"].textContent}")`,
          elements["knob-title"].textContent === "Tone 1: frequency" ? 1 : 0, 1, 0);
    check(`1000 Hz at a 48 kHz output: five digits above the point, three below ("${elements["knob-digits"].textContent}")`,
          elements["knob-digits"].textContent === "01000.000" ? 1 : 0, 1, 0);
    check(`the tone off: the dialog says Start tone plays it ("${elements["knob-note"].textContent}")`,
          elements["knob-note"].textContent === "The tone is off: Start tone plays this frequency." ? 1 : 0, 1, 0);
    let n0 = sent.length;
    fire("knob-plus");
    check(`the tone off, +: the field ("${elements["freq"].value}")`, elements["freq"].value === "1001.000" ? 1 : 0, 1, 0);
    check("the tone off, +: nothing sent (messages)", sent.length - n0, 0, 0);
    check("the tone off, +: the field kept for Start tone, marked as edited (1 = yes)",
          elements["freq"].dataset.edited ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0, {tone: {on: true, freq_hz: 1001, dbfs: -20, channels: 1,
                                                             applied_dbfs: -20, message: ""}})));
    check(`the tone playing: the dialog says a step retunes it ("${elements["knob-note"].textContent}")`,
          elements["knob-note"].textContent === "Each step retunes the tone, its phase running on." ? 1 : 0, 1, 0);
    queryAll["#outs input"] = [{checked: true}, {checked: false}];
    run("Knob.choose(-1)");
    check(`the 100 mHz digit chosen ("${elements["knob-step"].textContent}")`,
          elements["knob-step"].textContent === "Step 100 mHz" ? 1 : 0, 1, 0);
    n0 = sent.length;
    fire("knob-plus");
    const m = sent[sent.length - 1];
    check("the tone playing, +: one tone message with 1001.1 Hz, on, marked continuous (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.on === true && m.freq_hz === 1001.1 &&
          m.continuous === true ? 1 : 0, 1, 0);
    delete queryAll["#outs input"];
    fire("knob-close");
    check("Close shuts the dialog (1 = open)", elements["knob-dialog"].open ? 1 : 0, 0, 0);
}

// ---- the tone generator's level knob (knob.js; interfaces.md, Section 8.8) -------------------------------------------
console.log("the tone generator's level knob");
{
    run("globalThis.__setTimeout = setTimeout; setTimeout = f => { f(); return 1; }");
    deliver(JSON.stringify(state0));  // the tone off at -20 dBFS
    elements["level"].dataset = {};
    elements["level"].value = "-20";
    fire("level-knob");
    const kt = id => elements[id].textContent;
    check(`the level's dialog: title, unit, digits with their sign ("${kt("knob-title")}", "${kt("knob-unit")}", "${kt("knob-digits")}")`,
          kt("knob-title") === "Tone 1: peak level" && kt("knob-unit") === "dBFS" && kt("knob-digits") === "−020.00" ? 1 : 0,
          1, 0);
    check(`the step's words in the unit ("${kt("knob-step")}")`, kt("knob-step") === "Step 1 dBFS" ? 1 : 0, 1, 0);
    let n0 = sent.length;
    fire("knob-plus");
    check(`the tone off, +: -19.00 kept for Start tone, nothing sent, marked as edited ("${elements["level"].value}")`,
          elements["level"].value === "-19.00" && sent.length === n0 && elements["level"].dataset.edited ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0, {tone: {on: true, freq_hz: 1000, dbfs: -19, channels: 1,
                                                             applied_dbfs: -19, message: ""}})));
    queryAll["#outs input"] = [{checked: true}, {checked: false}];
    n0 = sent.length;
    fire("knob-plus");
    let m = sent[sent.length - 1];
    check("the tone playing, +: the tone message with -18 dBFS, not marked continuous (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.dbfs === -18 && m.continuous === undefined ? 1 : 0, 1, 0);
    run("Knob.choose(2)");
    fire("knob-minus");
    fire("knob-minus");
    m = sent[sent.length - 1];
    check(`the 100 dB digit down twice from -18: stops at -160 dBFS and says so ("${kt("knob-note")}")`,
          elements["level"].value === "-160.00" && m.dbfs === -160 &&
          kt("knob-note") === "At the smallest value, -160.00 dBFS." ? 1 : 0, 1, 0);
    elements["level"].value = "-0.5";
    run("Knob.choose(0)");
    fire("knob-plus");
    check(`from -0.5 dBFS, +1 dB: stops at 0 dBFS, its sign blank ("${kt("knob-digits")}")`,
          elements["level"].value === "0.00" && kt("knob-digits") === " 000.00" &&
          kt("knob-note") === "At the largest value, 0.00 dBFS." ? 1 : 0, 1, 0);
    // the Unit list: the level as its absolute value in FS
    check(`the level offers dBFS and FS in the Unit list (1 = yes)`,
          !elements["knob-form"].hidden && elements["knob-unit"].hidden &&
          elements["knob-form"].innerHTML === '<option value="0">dBFS</option><option value="1">FS</option>' ? 1 : 0, 1, 0);
    elements["knob-form"].value = "1";
    fire("knob-form");
    check(`in FS: 0 dBFS reads 1.000000, the 0.001 FS digit chosen ("${kt("knob-digits")}", "${kt("knob-step")}")`,
          kt("knob-digits") === "1.000000" && kt("knob-step") === "Step 0.001 FS" ? 1 : 0, 1, 0);
    elements["level"].value = "-20";
    run("Knob.refresh()");
    check(`in FS: -20 dBFS reads 0.100000 ("${kt("knob-digits")}")`, kt("knob-digits") === "0.100000" ? 1 : 0, 1, 0);
    run("Knob.choose(-6)");
    n0 = sent.length;
    fire("knob-plus");
    const lin = +(20 * Math.log10(0.100001)).toFixed(6);
    m = sent[sent.length - 1];
    check(`+1e-6 FS: the dBFS field holds 20 log10(0.100001) to six decimals ("${elements["level"].value}")`,
          elements["level"].value === String(lin) ? 1 : 0, 1, 0);
    check("  and it is sent (dBFS)", sent.length - n0 === 1 ? m.dbfs : NaN, 20 * Math.log10(0.100001), 1e-6);
    elements["knob-form"].value = "0";
    fire("knob-form");
    check(`back in dBFS: the digits ("${kt("knob-digits")}")`, kt("knob-digits") === "−020.00" ? 1 : 0, 1, 0);
    delete queryAll["#outs input"];
    fire("knob-close");
    run("setTimeout = globalThis.__setTimeout");
}

// REN-3: the empty plots name an input that gives only zeros, as the gateway's status says, and say "no data" again
// once it gives anything else
{
    deliver(JSON.stringify(Object.assign({}, state0, {status: "input silent: every sample zero", level: "warning"})));
    check(`REN-3: the empty plots' text while the input is silent ("${run("noDataText()")}"; 1 = 'input silent')`,
          run("noDataText()") === "input silent" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(state0));
    check(`REN-3: the empty plots' text once the input gives samples again ("${run("noDataText()")}"; 1 = 'no data')`,
          run("noDataText()") === "no data" ? 1 : 0, 1, 0);
}

// ---- the active inputs (framework_plan.md, Sections 145.11 to 145.13) --------------------------------------------------
console.log("the active inputs: the lists and the ticks");
{
    const three = fresh({input: Object.assign({}, baseState.input, {channels: 3}),
                         scope: Object.assign({}, baseState.scope, {channel: 1}),
                         active: {input_device: "Analog", inputs: [1, 3], output_device: "", outputs: []}});
    deliver(JSON.stringify(three));
    const texts = id => [...(elements[id].options || [])].map(o => o.text).join("|");
    check(`the trigger's list: inputs 1 and 3, input 2 in use marked ("${texts("tchan")}")`,
          texts("tchan") === "Channel 1|Channel 2 (not active)|Channel 3" ? 1 : 0, 1, 0);
    check(`the spectrogram's list: the active inputs ("${texts("sg-chan")}")`,
          texts("sg-chan") === "Channel 1|Channel 3" ? 1 : 0, 1, 0);
    check("the scope's ticks: inputs 1 and 3 drawn, input 2 not (1 = yes)",
          run("scopeShows(0) && !scopeShows(1) && scopeShows(2)") ? 1 : 0, 1, 0);
    deliver(JSON.stringify(fresh()));
}

// ---- the cross row, band power, clipped frames, spectrogram slices and pulse rows (framework_plan.md, Section 51) ---
console.log("the cross row, band power, clipped frames, slices and pulse rows");
{
    const specState = over => fresh({spectrum: Object.assign({}, baseState.spectrum, over)});
    // A spectrum frame of two channels and the cross row: the cross row holds a correlation peaking at lag +37 frames
    // (index 37 + (points - 1) / 2), the channels -120 dBFS.
    const points = 4097, half = (points - 1) / 2;
    const vals = new Float32Array(3 * points).fill(-120);
    for (let i = 0; i < points; i++) vals[2 * points + i] = Math.exp(-0.5 * ((i - half - 37) / 3) ** 2);
    const corrFrame = () => frame(2, 3, points, 2, 0, 48000 / 8192, vals);
    const sctx = elements.spectrum.getContext("2d");
    const crossStrokes = ctx => (ctx.strokes || []).filter(s => s === "--cross").length;

    // the real part: the spectrum draws the cross row, and the cursor names it
    deliver(JSON.stringify(specState({cross: "real"})));
    sctx.strokes = [];
    deliver(corrFrame());
    check("cross form real: the spectrum draws the cross row (strokes in --cross, at least 1)",
          crossStrokes(sctx) >= 1 ? 1 : 0, 1, 0);
    run("hover = {plot: 'spectrum', x: 400, y: 100}; specCursor()");
    check("cross form real: the spectrum's cursor reads the cross row (1 = 'Cross' in it)",
          /Cross/.test(elements["spec-cursor"].innerHTML) ? 1 : 0, 1, 0);

    // the correlation forms moved to the correlation page (framework_plan.md, Section 145.9): the list offers none
    check("the cross list offers no correlation form (count)",
          [...(elements.cross.options || [])].filter(o => /correlation/.test(o.value)).length, 0, 0);

    // clipped frames left out: the box sends reject_overload, the line gives the count
    elements["avg-reject"].checked = true;
    let n0 = sent.length;
    fire("avg-reject");
    const sm = sent.slice(n0).filter(m => m.type === "spectrum").pop();
    check("Leave out clipped FFT frames sends reject_overload true (1 = yes)", sm && sm.reject_overload === true ? 1 : 0, 1, 0);
    deliver(JSON.stringify(specState({cross: "off", reject_overload: true})));
    deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 8, target: 0,
        run_state: "running", rejected: 5}));
    check(`the count left out ("${elements["avg-rejected"].textContent}")`,
          /Clipped FFT frames left out:\s*5$/.test(elements["avg-rejected"].textContent) ? 1 : 0, 1, 0);
    deliver(JSON.stringify(specState({cross: "off", reject_overload: false})));
    check("another page's change follows into the box (1 = unchecked)", elements["avg-reject"].checked ? 0 : 1, 1, 0);

    // band power: 900 to 1100 Hz over five bins at -10 dBFS inside and one just outside
    const df = 48000 / 8192, bvals = new Float32Array(2 * points).fill(-300);
    const kIn = [154, 155, 156, 157, 158], kOut = 188;  // 902.3 .. 925.8 Hz in, 1101.6 Hz out
    for (const k of kIn) bvals[k] = -10;
    bvals[kOut] = -10;
    for (const k of kIn) bvals[points + k] = -30;
    elements["band-on"].checked = true;
    elements["band-lo"].value = "900"; elements["band-hi"].value = "1100";
    fire("band-on");
    const raf = sandbox.requestAnimationFrame, pending = [], sum = sandbox.bandPowers;
    let sums = 0;
    sandbox.requestAnimationFrame = cb => pending.push(cb);
    sandbox.bandPowers = (...args) => { sums++; return sum(...args); };
    deliver(frame(2, 2, points, 0, 0, df, new Float32Array(bvals.length)));
    deliver(frame(2, 2, points, 0, 0, df, bvals));
    check("band power waits for the display frame", sums, 0, 0);
    sandbox.requestAnimationFrame = raf;
    for (const cb of pending) cb();
    check("only the latest spectrum is integrated for band power", sums, 1, 0);
    sandbox.bandPowers = sum;
    const enbw = run("spectrumEnbw()"), want = 10 * Math.log10(5 * 0.1 / enbw);
    check(`band power, channel 1: 10 log10(5 x 0.1 / ENBW ${enbw.toFixed(4)}) dBFS`,
          run("bandPowers(specFrame, 900, 1100)[0].db"), want, 1e-9);
    check("band power, channel 2: 20 dB lower", run("bandPowers(specFrame, 900, 1100)[1].db"), want - 20, 1e-9);
    const bi = elements["band-info"].textContent;
    check(`the box's line ("${bi}"): ${want.toFixed(2)} dBFS and the rms ${(Math.pow(10, want / 20) / Math.SQRT2).toFixed(4)} FS`,
          bi.includes(want.toFixed(2) + " dBFS") && bi.includes((Math.pow(10, want / 20) / Math.SQRT2).toFixed(4)) ? 1 : 0, 1, 0);
    check(`the summary ("${elements["band-sum"].textContent}")`,
          elements["band-sum"].textContent === "Band power: 900 Hz to 1.1 kHz" ? 1 : 0, 1, 0);
    elements["band-hi"].value = "800";
    fire("band-hi");
    check(`edges the wrong way round are named ("${elements["band-info"].textContent}")`,
          /upper edge/.test(elements["band-info"].textContent) ? 1 : 0, 1, 0);
    elements["band-on"].checked = false;
    elements["band-hi"].value = "1100";
    fire("band-on");

    // spectrogram slices: the point under the pointer, a click holds it, another releases it
    elements["sg-slices"].checked = true;
    fire("sg-slices");
    check("Slices at the cursor shows the slices' box (1 = shown)", elements["sg-slices-box"].hidden ? 0 : 1, 1, 0);
    const P = run("sgramPlot"), x = P.m.l + P.pw / 2, y = P.m.t + P.ph / 4;
    elements.spectrogram.dispatch("pointermove", {clientX: x, clientY: y});
    const info = elements["sg-slice-info"].textContent;
    check(`under the pointer: the slices' line names a row and a bin ("${info}")`,
          /^Row .* s, bin .* Hz; a click holds it$/.test(info) || run("sg.count") === 0 ? 1 : 0, 1, 0);
    elements.spectrogram.dispatch("click", {clientX: x, clientY: y});
    check("a click holds the point (1 = held)", run("sgPin") ? 1 : 0, 1, 0);
    const held = run("JSON.stringify(sgPin)");
    elements.spectrogram.dispatch("pointermove", {clientX: x + 50, clientY: y + 30});
    check("the held point stays while the pointer moves (1 = same)", run("JSON.stringify(sgPin)") === held ? 1 : 0, 1, 0);
    // the pointer is at half the plot's width and a quarter of its height: in the waterfall (frequency across, time
    // down) the frequency at half the axis and a quarter of the span's age; in the classic layout (time across, the
    // newest at the right, frequency up) the frequency at three quarters of the axis and half the span's age
    const pt = JSON.parse(held), sm2 = run("sgMap"), wf = elements["sg-orient"].value === "waterfall";
    check(`the held point is the pointer's frequency (Hz, ${wf ? "waterfall" : "classic"} layout)`,
          pt.fr, sm2.ax.at(wf ? 0.5 : 0.75), 1e-9 * sm2.ax.fmax);
    check("and its age (s)", pt.age, sm2.span * (wf ? 0.25 : 0.5), 1e-9);
    elements.spectrogram.dispatch("click", {clientX: x, clientY: y});
    check("another click releases it (1 = released)", run("sgPin") ? 0 : 1, 1, 0);
    elements["sg-slices"].checked = false;
    fire("sg-slices");
    check("off: the box hidden again (1 = hidden)", elements["sg-slices-box"].hidden ? 1 : 0, 1, 0);

    // pulse rows of the waveform table, times with the row's prefix
    const wave = {mean: 0.05, rms: 0.287, ac_rms: 0.283, max: 0.4527, min: -0.3515, pp: 0.8042, crest: 1.576,
                  rms_dbfs: -7.83, freq_hz: 1000.294, low: -0.347487, high: 0.448719, rise_s: 0.000293927,
                  fall_s: 0.00029452, overshoot_pct: 0.505051, width_s: 0.000499084, duty_pct: 49.9231};
    deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 4, target: 0,
        complete: false, hold: false, data_seconds: 1, source: "engine", run_state: "running",
        measurements: {waveform: [wave, Object.assign({}, wave, {rise_s: null, duty_pct: null})], spectrum: []}}));
    const cellOf = (label, c) => (mtCellsOf("m-wave", label)[c] || {}).t;
    for (const [label, c, want2] of [["Low level (FS)", 0, "-0.3475"], ["High level (FS)", 0, "0.4487"],
                                    ["Rise time (µs)", 0, "293.927"], ["Rise time (µs)", 1, "-"],
                                    ["Fall time (µs)", 0, "294.520"], ["Overshoot (%)", 0, "0.51"],
                                    ["Pulse width (µs)", 0, "499.084"], ["Duty cycle (%)", 0, "49.92"],
                                    ["Duty cycle (%)", 1, "-"]])
        check(`pulse row ${label}, channel ${c + 1}: "${cellOf(label, c)}" (1 = "${want2}")`,
              cellOf(label, c) === want2 ? 1 : 0, 1, 0);

    // Spectrum Stop/Run and Single frame controls (including Single while stopped)
    {
        const specBin = () => {
            const buf = new ArrayBuffer(32 + 4 * 4);
            const dv = new DataView(buf);
            dv.setUint32(0, 2, true); dv.setUint32(4, 1, true); dv.setUint32(8, 4, true); dv.setUint32(12, 0, true);
            dv.setFloat64(16, 0, true); dv.setFloat64(24, 100, true);
            new Float32Array(buf, 32).set([-20, -40, -60, -80]);
            return buf;
        };
        const lastSent = () => sent.length ? sent[sent.length - 1] : null;
        deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 1, target: 0,
            complete: false, hold: false, data_seconds: 0.1, source: "engine", run_state: "running",
            measurements: {waveform: [], spectrum: []}}));
        check("spectrum running: button reads Stop spectrum (1 = yes)",
              elements["spec-run"].textContent === "Stop spectrum" ? 1 : 0, 1, 0);
        let before = sent.length;
        fire("spec-run");
        check("Stop spectrum sends action stop (1 = yes)",
              sent.length === before + 1 && lastSent().type === "spectrum" && lastSent().action === "stop" ? 1 : 0, 1, 0);
        deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 1, target: 0,
            complete: false, hold: true, data_seconds: 0.1, source: "engine", run_state: "running",
            measurements: {waveform: [], spectrum: []}}));
        check("spectrum stopped: button reads Run spectrum (1 = yes)",
              elements["spec-run"].textContent === "Run spectrum" ? 1 : 0, 1, 0);
        before = sent.length;
        fire("spec-single");
        check("Single frame while stopped sends continue (unholds without restart; 1 = yes)",
              sent.length === before + 1 && lastSent().type === "spectrum" && lastSent().action === "continue" ? 1 : 0, 1, 0);
        // Next binary spectrum frame arrives -> drawn and immediately sends action stop
        before = sent.length;
        deliver(specBin());
        check("after one new spectrum frame arrives, Single frame sends action stop (1 = yes)",
              sent.length === before + 1 && lastSent().type === "spectrum" && lastSent().action === "stop" ? 1 : 0, 1, 0);
        // Run spectrum resumes cleanly
        deliver(JSON.stringify({type: "readout", peaks: [], triggered: true, missed_frames: 0, segments: 1, target: 0,
            complete: false, hold: true, data_seconds: 0.1, source: "engine", run_state: "running",
            measurements: {waveform: [], spectrum: []}}));
        before = sent.length;
        fire("spec-run");
        check("Run spectrum while stopped sends continue (1 = yes)",
              sent.length === before + 1 && lastSent().type === "spectrum" && lastSent().action === "continue" ? 1 : 0, 1, 0);
    }
}

// ---- the triggered averages: the Scope panel's Averaging and the spectrum's vector modes (framework_plan.md, Section 52)
console.log("the triggered averages");
{
    const lastOf = type => sent.filter(m => m.type === type).pop();
    // the Scope's Averaging list sends its settings
    elements.savg.value = "linear:count";
    elements["savg-count"].value = "16";
    fire("savg");
    let m = lastOf("scope_average");
    check("Averaging linear, 16 triggers: sent mode, length and count (1 = yes)",
          m && m.mode === "linear" && m.length_by === "count" && m.count === 16 ? 1 : 0, 1, 0);
    fire("savg-restart");
    check("Restart averaging sends action restart (1 = yes)", lastOf("scope_average").action === "restart" ? 1 : 0, 1, 0);
    // the state's scope_average decides what the list shows, on every page
    const withAvg = sa => fresh({scope_average: Object.assign({mode: "off", length_by: "count", count: 64, hold: false,
                                                               message: ""}, sa)});
    deliver(JSON.stringify(withAvg({mode: "exponential", count: 8, hold: true})));
    check(`the state's exponential average of 8, stopped: the list ("${elements.savg.value}"), the count ` +
          `("${elements["savg-count"].value}"), the button ("${elements["savg-hold"].textContent}")`,
          elements.savg.value === "exponential:count" && elements["savg-count"].value === "8" &&
          elements["savg-hold"].textContent === "Continue averaging" ? 1 : 0, 1, 0);
    fire("savg-hold");
    check("Continue averaging sends action continue (1 = yes)", lastOf("scope_average").action === "continue" ? 1 : 0, 1, 0);
    // the count in the Scope's heading, from the readout
    deliver(JSON.stringify(withAvg({mode: "linear", count: 64})));
    const readout = extra => JSON.stringify(Object.assign({type: "readout", peaks: [], triggered: true, missed_frames: 0,
        segments: 4, target: 0, run_state: "running"}, extra));
    deliver(readout({scope_average: {mode: "linear", records: 37, target: 64, complete: false, held: false, skipped: 2,
                                     showing: true}}));
    const head = elements["scope-avg"].textContent.replace(/\s+/g, " ");
    check(`the heading's count ("${head}"; 1 = 'averaged 37 of 64 traces')`,
          !elements["scope-avg"].hidden && head === "averaged 37 of 64 traces" ? 1 : 0, 1, 0);
    check(`  its title names the traces not added ("${elements["scope-avg"].title}")`,
          /2 triggered traces not added/.test(elements["scope-avg"].title) ? 1 : 0, 1, 0);
    deliver(readout({scope_average: {mode: "linear", records: 0, target: 64, complete: false, held: false, skipped: 0,
                                     showing: false}}));
    check(`no record yet: "${elements["scope-avg"].textContent}"`,
          elements["scope-avg"].textContent === "averaging: waiting for a trigger" ? 1 : 0, 1, 0);
    deliver(readout({scope_average: {mode: "linear", records: 64, target: 64, complete: true, held: false, skipped: 0,
                                     showing: true},
        measurements: {waveform: [{mean: 0, rms: 0.35, ac_rms: 0.35, max: 0.5, min: -0.5, pp: 1, crest: 1.41,
                                   rms_dbfs: -3, freq_hz: 1000}], spectrum: []}, source: "engine"}));
    check(`the measurements' source names the average ("${elements["m-source"].textContent}")`,
          /triggered average/.test(elements["m-source"].textContent) ? 1 : 0, 1, 0);
    deliver(JSON.stringify(withAvg({mode: "off"})));
    deliver(readout({}));
    check("averaging off: the heading's box hidden (1 = hidden)", elements["scope-avg"].hidden ? 1 : 0, 1, 0);

    // the spectrum's vector modes: listed only with Trigger with scope; sent as vector with the power average's name
    const vecOpts = () => elements.avg.options.filter(o => o.value[0] === "v");
    elements["spec-triggered"].checked = false;
    fire("spec-triggered");
    check("not triggered: the three vector modes hidden (1 = yes)",
          vecOpts().length === 3 && vecOpts().every(o => o.hidden) ? 1 : 0, 1, 0);
    elements["spec-triggered"].checked = true;
    fire("spec-triggered");
    check("triggered: the vector modes listed (1 = yes)", vecOpts().every(o => !o.hidden) ? 1 : 0, 1, 0);
    elements.avg.value = "vlinear:count";
    fire("avg");
    m = lastOf("spectrum");
    check("Vector, FFT frames sends average linear, vector true, triggered (1 = yes)",
          m.average === "linear" && m.vector === true && m.triggered === true && m.length_by === "count" ? 1 : 0, 1, 0);
    elements["spec-triggered"].checked = false;
    fire("spec-triggered");
    m = lastOf("spectrum");
    check(`unticking Trigger with scope turns it into Linear, FFT frames ("${elements.avg.value}"), sent without vector`,
          elements.avg.value === "linear:count" && m.vector === false ? 1 : 0, 1, 0);
    // the averaging line of a vector average
    deliver(JSON.stringify(fresh({spectrum: Object.assign({}, baseState.spectrum,
        {average: "linear", length_by: "count", count: 64, triggered: true, vector: true})})));
    deliver(readout({segments: 64, target: 64, equivalent_segments: 64, complete: true}));
    const st = elements["avg-state"].textContent.replace(/\s+/g, " ");
    check(`vector average of 64: the line ("${st}"; 1 = 64 of 64 and 18.1 dB)`,
          /Vector: 64 of 64 FFT frames; noise not locked to the trigger about 18\.1 dB down, complete/.test(st) ? 1 : 0, 1, 0);
}

// ---- Reopen after a lost device (framework_plan.md, Section 61) --------------------------------------------------------
deliver(JSON.stringify(state0));
check("Reopen: disabled while the input and the output run (1 = yes)",
      elements["in-reopen"].disabled === true && elements["out-reopen"].disabled === true ? 1 : 0, 1, 0);
const lostIn = JSON.parse(JSON.stringify(state0));
lostIn.input.state = "device lost";
deliver(JSON.stringify(lostIn));
check("Reopen: the input's enabled once its device is lost, the output's still disabled (1 = yes)",
      elements["in-reopen"].disabled === false && elements["out-reopen"].disabled === true ? 1 : 0, 1, 0);
let nReopen = sent.length;
const qReopen = confirms.length;
fire("in-reopen");
check("Reopen asks first, saying the kept results are replaced (1 = yes)",
      confirms.length === qReopen + 1 && /save what you need first/.test(confirms[qReopen]) ? 1 : 0, 1, 0);
const reIn = sent.slice(nReopen).filter(m => m.type === "input").pop();
check("  then sends the input in the mode shown, on the device selected (1 = yes)",
      reIn && reIn.action === elements["in-mode"].value && reIn.device === elements["in-device"].value ? 1 : 0, 1, 0);
check("  the button reads Reopen input after a loss (1 = yes)",
      elements["in-reopen"].textContent === "Reopen input" ? 1 : 0, 1, 0);
const lostOut = JSON.parse(JSON.stringify(state0));
lostOut.output.state = "error";
deliver(JSON.stringify(lostOut));
check("Reopen: the output's enabled once its stream failed (1 = yes)", elements["out-reopen"].disabled === false ? 1 : 0, 1, 0);
nReopen = sent.length;
fire("out-reopen");
const reOut = sent.slice(nReopen).filter(m => m.type === "output").pop();
check("  and sends the output in the mode shown, on the device selected (1 = yes)",
      reOut && reOut.device === elements["out-device"].value && reOut.mode === elements["out-mode"].value ? 1 : 0, 1, 0);
deliver(JSON.stringify(state0));
check("Reopen: disabled again once both run (1 = yes)",
      elements["in-reopen"].disabled === true && elements["out-reopen"].disabled === true ? 1 : 0, 1, 0);
// both lost (plan Section 61.5): one button, Reopen input and output, in place of the two; it asks as the input's
// does and sends the input's request, then the output's
const lostBoth = JSON.parse(JSON.stringify(state0));
lostBoth.input.state = "device lost";
lostBoth.output.state = "device lost";
deliver(JSON.stringify(lostBoth));
check("both lost: one button shown and enabled, the two hidden (1 = yes)",
      elements["both-reopen"].hidden === false && elements["both-reopen"].disabled === false &&
      elements["in-reopen"].hidden === true && elements["out-reopen"].hidden === true ? 1 : 0, 1, 0);
nReopen = sent.length;
const qBoth = confirms.length;
fire("both-reopen");
const reBoth = sent.slice(nReopen).filter(m => m.type === "input" || m.type === "output");
check("  it asks first, saying the kept results are replaced (1 = yes)",
      confirms.length === qBoth + 1 && /save what you need first/.test(confirms[qBoth]) ? 1 : 0, 1, 0);
check("  then sends the input's request and the output's, in that order (1 = yes)",
      reBoth.length === 2 && reBoth[0].type === "input" && reBoth[0].device === elements["in-device"].value &&
      reBoth[1].type === "output" && reBoth[1].device === elements["out-device"].value ? 1 : 0, 1, 0);
deliver(JSON.stringify(state0));
check("  both running again: the two buttons back, the one hidden (1 = yes)",
      elements["both-reopen"].hidden === true && elements["in-reopen"].hidden === false &&
      elements["out-reopen"].hidden === false ? 1 : 0, 1, 0);
// no input open, the device list holding one (plan Section 62): "Open", which opens the device selected
const noIn = JSON.parse(JSON.stringify(state0));
delete noIn.input;
noIn.devices = {inputs: [{id: "in-1", name: "USB interface", in_use: false}], outputs: [], refreshes: 2};
deliver(JSON.stringify(noIn));
check("Open: enabled while no input is open and the list holds a device, and reads Open input (1 = yes)",
      elements["in-reopen"].disabled === false && elements["in-reopen"].textContent === "Open input" ? 1 : 0, 1, 0);
nReopen = sent.length;
const qOpen = confirms.length;
fire("in-reopen");
const opened = sent.slice(nReopen).filter(m => m.type === "input").pop();
check("  it opens the device selected without asking (1 = yes)",
      opened && opened.device === elements["in-device"].value && confirms.length === qOpen ? 1 : 0, 1, 0);
noIn.devices.inputs = [];
deliver(JSON.stringify(noIn));
check("  and stays disabled while the list holds none (1 = yes)", elements["in-reopen"].disabled === true ? 1 : 0, 1, 0);
deliver(JSON.stringify(state0));

// ---- channels 1 and 2 by default on a stream with more (framework_plan.md, Section 68) ------------------------------
console.log("channels 1 and 2 by default on a stream with more");
{
    // a plot's tickboxes with no choice made (nothing kept in the browser, none ticked on the page)
    run('globalThis.t67 = channelTicks("t67", "test", () => {})');
    const shown = n => Array.from({length: n}, (_, c) => c).filter(c => run(`t67.shows(${c})`)).map(c => c + 1).join(",");
    const box = n => Object.entries(elements).filter(([, e]) => e.id === `t67-ch-${n}`).at(-1);
    const tick = (n, on) => { const [key, e] = box(n); e.checked = on; (listeners[key] || []).forEach(fn => fn()); };
    run("t67.build(6)");
    check(`six channels, no choice made: channels ${shown(6)} shown (1 = "1,2")`, shown(6) === "1,2" ? 1 : 0, 1, 0);
    check("  their boxes: 1 and 2 ticked, 3 to 6 unticked (1 = yes)",
          [0, 1].every(n => box(n)[1].checked) && [2, 3, 4, 5].every(n => !box(n)[1].checked) ? 1 : 0, 1, 0);
    run("t67.build(2)");
    check(`two channels, no choice made: both shown (${shown(2)})`, shown(2) === "1,2" ? 1 : 0, 1, 0);
    run("t67.build(6)");
    check(`six again: the default again (${shown(6)}; 1 = "1,2")`, shown(6) === "1,2" ? 1 : 0, 1, 0);
    tick(3, true);
    check(`channel 4 ticked: channels ${shown(6)} shown (1 = "1,2,4")`, shown(6) === "1,2,4" ? 1 : 0, 1, 0);
    run("t67.build(8)");
    check(`a choice made stays when the count changes (eight channels: ${shown(8)}; 1 = "1,2,4,7,8")`,
          shown(8) === "1,2,4,7,8" ? 1 : 0, 1, 0);
}
{
    // the Measurements tables and the largest-tones line follow the plots' choice
    const sbox = (name, n) => Object.entries(elements).filter(([, e]) => e.id === `${name}-ch-${n}`).at(-1);
    const stick = (name, n, on) => {
        const [key, e] = sbox(name, n);
        e.checked = on;
        (listeners[key] || []).forEach(fn => fn());
    };
    run("scopeChannelBoxes(4)");
    run("specTicks.build(4)");
    for (const name of ["scope", "spec"]) for (let n = 0; n < 4; n++) stick(name, n, true);
    const chs = [0, 1, 2, 3];
    deliver(JSON.stringify({type: "readout", triggered: true, missed_frames: 0, segments: 4, target: 0,
        complete: false, hold: false, data_seconds: 1.0, source: "engine", run_state: "running",
        peaks: chs.map(c => ({channel: c, freq_hz: 1000, level_dbfs: -20})),
        measurements: {
            waveform: chs.map(() => ({mean: 0, rms: 0.07, ac_rms: 0.07, max: 0.1, min: -0.1, pp: 0.2, crest: 1.414,
                                      rms_dbfs: -20, freq_hz: 1000})),
            spectrum: chs.map(() => ({f1_hz: 1000, level_dbfs: -20, harmonics: [{n: 2, dbc: -80}], thd_pct: 0.01,
                thd_db: -80, thdn_pct: 0.02, thdn_db: -74, sinad_db: 74, snr_db: 75, enob: 12, noise_dbfs: -95,
                noise_density_db: -140, noise_a_dbfs: -97, snr_a_db: 77, band_hz: [20, 20000]}))}}));
    const columns = id => mtCols(id).length - 1;  // the first column holds the labels
    const peakChannels = () => [...elements["peaks"].innerHTML.matchAll(/Channel (\d+)/g)].map(x => +x[1]).join(",");
    check("four channels shown in both plots: four columns in both tables",
          columns("m-wave") === 4 && columns("m-spec") === 4 ? 4 : -1, 4, 0);
    check(`  and the largest-tones line lists all four (${peakChannels()})`, peakChannels() === "1,2,3,4" ? 1 : 0, 1, 0);
    stick("scope", 3, false);
    stick("spec", 3, false);
    check("channel 4 unticked beside Scope and Spectrum: its column goes at once (columns)", columns("m-spec"), 3, 0);
    stick("spec", 2, false);
    check("channel 3 unticked beside Spectrum only: its column stays, as the scope shows it (columns)",
          columns("m-spec"), 3, 0);
    check(`  and the largest-tones line lists the spectrum's channels only (${peakChannels()}; 1 = "1,2")`,
          peakChannels() === "1,2" ? 1 : 0, 1, 0);
    stick("scope", 2, false);
    check("channel 3 unticked beside both: two columns, and both tables keep one width",
          columns("m-wave") === 2 && columns("m-spec") === 2 &&
          elements["m-wave"].style.width === elements["m-spec"].style.width ? 2 : -1, 2, 0);
    for (const name of ["scope", "spec"]) for (let n = 0; n < 2; n++) stick(name, n, false);
    check("no channel shown in either plot: both tables empty (1 = yes)",
          elements["m-wave"].innerHTML === "" && elements["m-spec"].innerHTML === "" ? 1 : 0, 1, 0);
    for (const name of ["scope", "spec"]) for (let n = 0; n < 4; n++) stick(name, n, true);
}

// ---- deflated persistence pictures (bit 18; interfaces.md, Section 24.5) -----------------------------------------------
// The gateway deflates a picture's zero-run coding with zlib-ng in the zlib format; the page inflates it with
// DecompressionStream before it takes the picture. The inflation finishes only after the synchronous checks above, so
// these run last: a deflated picture taken once inflated, with the picture's bytes; an older deflated picture that
// finishes after a newer one has come, dropped; a damaged one left out.

// ---- the X–Y window (framework_plan.md, Section 76; interfaces.md, Section 33) ---------------------------------------
console.log("the X–Y window");
{
    sandbox.performance = {now: () => clock.t};  // an earlier block deletes its own clock
    const lastPixels = () => sent.filter(m => m.type === "scope").at(-1).pixels;
    const xyMessage = (data, origin = "http://127.0.0.1:8765", source = xyWindow) =>
        (winListeners.message || []).forEach(fn => fn({origin, data, source}));
    const before = lastPixels();
    elements["span"].value = "0.01";
    fire("scope-xy");
    check("X–Y: the button opens /static/xy.html in the window named scm-xy (1 = yes)",
          xyOpened.length === 1 && xyOpened[0].url === "/static/xy.html" && xyOpened[0].name === "scm-xy" ? 1 : 0, 1, 0);
    check("X–Y: opened, the scope asks for every frame of a 10 ms span at 48 kHz, 480 frames: 241 points (pixels)",
          lastPixels(), Math.max(before, 241), 0);
    const vals = new Float32Array(2 * 480).map((_, i) => i < 480 ? Math.sin(i / 10) : Math.cos(i / 10));
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));
    const m = xyPosted.at(-1);
    check("X–Y: a scope trace is posted to the window (1 = yes)", m && m.m.type === "scm-xy-trace" ? 1 : 0, 1, 0);
    check("X–Y: to this page's origin only (1 = yes)", m && m.origin === "http://127.0.0.1:8765" ? 1 : 0, 1, 0);
    check("X–Y: with every value of both channels (values that differ)",
          m.m.data.length === 960 ? m.m.data.reduce((k, v, i) => k + (v !== vals[i] ? 1 : 0), 0) : -1, 0, 0);
    check("X–Y: channels, points and the min-max mark (1 = 2, 480, false)",
          m.m.channels === 2 && m.m.points === 480 && m.m.minmax === false ? 1 : 0, 1, 0);
    check("X–Y: each channel's factor and unit as the page shows them (1 = [1, 1], [FS, FS])",
          JSON.stringify(m.m.factors) === "[1,1]" && JSON.stringify(m.m.units) === '["FS","FS"]' ? 1 : 0, 1, 0);
    deliver(frame(1, 2, 480, 1, -0.001, 2 / 48000, vals));
    check("X–Y: a trace of minima and maxima is posted marked as such (1 = yes)", xyPosted.at(-1).m.minmax ? 1 : 0, 1, 0);
    elements["span"].value = "1";
    run("sendScope()");
    check("X–Y: a 1 s span asks for 48 000 frames: 24 001 points (pixels)", lastPixels(), 24001, 0);
    elements["span"].value = "2.7";
    run("sendScope()");
    check("X–Y: a 2.7 s span asks for 129 600 frames: 64 801 points (pixels)", lastPixels(), 64801, 0);
    elements["span"].value = "10";
    run("sendScope()");
    check("X–Y: a 10 s span cannot come unreduced: no more than the plot's own points (pixels)", lastPixels(), before, 0);
    elements["span"].value = "0.01";
    run("sendScope()");
    clock.t += 4000;  // no hello for 4 s: the window counts as gone
    run("xyCheck()");
    check("X–Y: no hello for 3 s, the points fall back to the plot's own (pixels)", lastPixels(), before, 0);
    const n = xyPosted.length;
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));
    check("X–Y: and no trace is posted (traces posted)", xyPosted.length - n, 0, 0);
    xyMessage({type: "scm-xy-hello"});
    check("X–Y: a hello makes it open again and posts the newest trace at once (traces posted)", xyPosted.length - n, 1, 0);
    check("X–Y: with the points it needs (pixels)", lastPixels(), Math.max(before, 241), 0);
    xyMessage({type: "scm-xy-hello"}, "http://elsewhere.example");
    xyMessage({type: "scm-xy-bye"}, "http://elsewhere.example");
    check("X–Y: hellos and byes from another origin change nothing (pixels)", lastPixels(), Math.max(before, 241), 0);
    xyMessage({type: "scm-xy-bye"});
    check("X–Y: a bye from the window: the points fall back (pixels)", lastPixels(), before, 0);
    xyMessage({type: "scm-xy-hello"});
    xyWindow.closed = true;
    run("xyCheck()");
    check("X–Y: a closed window: the points fall back (pixels)", lastPixels(), before, 0);
    xyWindow.closed = false;
    xyMessage({type: "scm-xy-bye"});

    // The window's colour grading, computed in the engine (interfaces.md, Section 33.5).
    const grade = {on: true, length_by: "seconds", length: 2, width: 400, height: 300, x: 0, y: 1,
                   x_range: [-0.5, 0.5], y_range: [-0.25, 0.25], seq: 3};
    const count = type => sent.filter(q => q.type === type).length;
    const lastSent = type => sent.filter(q => q.type === type).at(-1);
    const nXY = count("xy_persist");
    xyMessage({type: "scm-xy-hello", grade});
    let g = lastSent("xy_persist");
    check("X–Y grading: a hello with settings sends them to the gateway (messages)", count("xy_persist") - nXY, 1, 0);
    check("X–Y grading: as the message xy_persist with every field (1 = yes)",
          g && g.on === true && g.width === 400 && g.height === 300 && g.x === 0 && g.y === 1 &&
          JSON.stringify(g.x_range) === "[-0.5,0.5]" && JSON.stringify(g.y_range) === "[-0.25,0.25]" &&
          g.seq === 3 && g.length_by === "seconds" && g.length === 2 ? 1 : 0, 1, 0);
    check("X–Y grading: the view xy_persist asked for (1 = yes)", lastSent("views").xy_persist === true ? 1 : 0, 1, 0);
    xyMessage({type: "scm-xy-hello", grade});
    check("X–Y grading: the same settings at the next hello send nothing more (messages)", count("xy_persist") - nXY, 1, 0);
    sandbox.document.hidden = true;
    docEvent("visibilitychange");
    check("X–Y: the tab hidden, the scope's view still asked for while the window is open (1 = yes)",
          lastSent("views").scope === true ? 1 : 0, 1, 0);
    sandbox.document.hidden = false;
    docEvent("visibilitychange");
    // The X–Y window hidden itself (framework_plan.md, Section 156.18): its hello says so; a minute without a hello, as
    // a hidden page's timer may run, it still counts as open, its grading kept on and its points kept, but it is handed
    // no trace and neither the traces nor its picture are asked for on its account. Shown again: both asked for again
    // and the newest trace posted at once.
    {
        const nG = count("xy_persist"), scopeTicked = elements["show-scope"].checked;
        xyMessage({type: "scm-xy-hello", grade, hidden: true});
        clock.t += 60000;
        run("xyCheck()");
        check("X–Y hidden: a minute without a hello, still open (1 = yes)", run("xyOpen()") ? 1 : 0, 1, 0);
        check("  its grading kept on: no xy_persist sent (messages)", count("xy_persist") - nG, 0, 0);
        check("  the points it needs kept (pixels)", lastPixels(), Math.max(before, 241), 0);
        elements["show-scope"].checked = false;
        run("sendViews()");
        check("  the scope unticked: the traces not asked for on its account, nor its picture (1 = yes)",
              lastSent("views").scope === false && lastSent("views").xy_persist === false ? 1 : 0, 1, 0);
        const nT = xyPosted.length;
        deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));
        check("  a trace that comes is not posted to it (traces posted)", xyPosted.length - nT, 0, 0);
        xyMessage({type: "scm-xy-hello", grade, hidden: false});
        check("X–Y shown again: the traces and its picture asked for again (1 = yes)",
              lastSent("views").scope === true && lastSent("views").xy_persist === true ? 1 : 0, 1, 0);
        check("  and the newest trace posted at once (traces posted)", xyPosted.length - nT, 1, 0);
        check("  its grading as it was: no xy_persist sent (messages)", count("xy_persist") - nG, 0, 0);
        elements["show-scope"].checked = scopeTicked;
        run("sendViews()");
    }
    // A picture of kind 9, 8 x 4 bytes, zero-run coded: two zeros, three lit bytes (17, 255, 3), the rest zero; its
    // fade 0.9 and rate ln 255 / 2 per second, rows touched 0 and 1 (end), the page's seq 3.
    const lit = new Uint8Array(32);
    lit.set([17, 255, 3], 2);
    const coded = [2, 3, 17, 255, 3, 27, 0];
    const picBuf = new ArrayBuffer(88 + coded.length), pv = new DataView(picBuf);
    pv.setUint32(0, 9, true); pv.setUint32(4, 1, true); pv.setUint32(8, 32, true);
    pv.setUint32(12, (1 << 16) | (1 << 17), true); pv.setFloat64(16, -0.5, true); pv.setFloat64(24, 0.125, true);
    pv.setUint32(32, 8, true); pv.setUint32(36, 4, true); pv.setUint32(40, 5, true); pv.setUint32(44, 15, true);
    pv.setFloat64(48, 4800, true); pv.setFloat64(56, 3, true);
    pv.setFloat64(64, 0.9, true); pv.setFloat64(72, Math.log(255) / 2, true);
    pv.setUint32(80, 0, true); pv.setUint32(84, 1, true);
    new Uint8Array(picBuf, 88).set(coded);
    const nP = xyPosted.length;
    deliver(picBuf);
    const pm = xyPosted.at(-1);
    check("X–Y grading: a picture of kind 9 is posted to the window (1 = yes)",
          xyPosted.length - nP === 1 && pm.m.type === "scm-xy-picture" ? 1 : 0, 1, 0);
    check("X–Y grading: its 32 bytes decoded from the zero-run coding (bytes that differ)",
          pm.m.bytes && pm.m.bytes.length === 32 ? pm.m.bytes.reduce((k, v, i) => k + (v !== lit[i] ? 1 : 0), 0) : -1, 0, 0);
    check("X–Y grading: its size, seq, fade, rate, rows and X's range (1 = as sent)",
          pm.m.w === 8 && pm.m.h === 4 && pm.m.seq === 3 && Math.abs(pm.m.fade - 0.9) < 1e-12 &&
          Math.abs(pm.m.rate - Math.log(255) / 2) < 1e-12 && pm.m.rowFirst === 0 && pm.m.rowEnd === 1 &&
          pm.m.x0 === -0.5 && pm.m.dx === 0.125 ? 1 : 0, 1, 0);
    check("X–Y grading: posted to this page's origin, its bytes handed over (1 = yes)",
          pm.origin === "http://127.0.0.1:8765" && pm.transfer && pm.transfer[0] === pm.m.bytes.buffer ? 1 : 0, 1, 0);
    check("X–Y grading: without bit 19, no frames held (1 = null)", pm.m.framesHeld === null ? 1 : 0, 1, 0);
    // With bit 19 the picture carries the frames it holds after the rows touched, a 64-bit float, and its bytes start
    // at 96 (interfaces.md, Section 33.5).
    const heldBuf = new ArrayBuffer(96 + coded.length), hv = new DataView(heldBuf);
    new Uint8Array(heldBuf).set(new Uint8Array(picBuf, 0, 88));
    hv.setUint32(12, (1 << 16) | (1 << 17) | (1 << 19), true);
    hv.setFloat64(48, 9600, true);
    hv.setFloat64(88, 96000, true);
    new Uint8Array(heldBuf, 96).set(coded);
    deliver(heldBuf);
    const ph = xyPosted.at(-1);
    check("X–Y grading: with bit 19 the frames held posted to the window, the bytes read after them (1 = yes)",
          ph !== pm && ph.m.framesHeld === 96000 && ph.m.records === 9600 && ph.m.bytes && ph.m.bytes.length === 32 &&
          ph.m.bytes.every((v, i) => v === lit[i]) ? 1 : 0, 1, 0);
    xyMessage({type: "scm-xy-hello", grade: null});
    g = lastSent("xy_persist");
    check("X–Y grading: a hello without settings turns it off at the gateway (1 = off sent)",
          count("xy_persist") - nXY === 2 && g.on === false ? 1 : 0, 1, 0);
    check("X–Y grading: off, the view xy_persist no longer asked for (1 = yes)",
          lastSent("views").xy_persist === false ? 1 : 0, 1, 0);
    const nP2 = xyPosted.length;
    deliver(picBuf);
    check("X–Y grading: off, a picture is not posted (pictures)", xyPosted.length - nP2, 0, 0);
    xyMessage({type: "scm-xy-hello", grade});
    xyMessage({type: "scm-xy-bye"});
    check("X–Y grading: the window going turns it off at the gateway (1 = off sent)",
          lastSent("xy_persist").on === false && count("xy_persist") - nXY === 4 ? 1 : 0, 1, 0);
    run("xyWin = null");  // the later blocks run without the window, and without the clock, as before this block
    delete sandbox.performance;
}

// ---- the 3D waterfall window (framework_plan.md, Section 80; interfaces.md, Section 35) ------------------------------
// The stand-in window.open gives the X-Y block's window, which records what the page posts to it; the waterfall's
// messages are told apart by their type.
console.log("the 3D waterfall window");
{
    sandbox.performance = {now: () => clock.t};
    const lastSent = type => sent.filter(q => q.type === type).at(-1);
    const wfMessage = (data, origin = "http://127.0.0.1:8765", source = xyWindow) =>
        (winListeners.message || []).forEach(fn => fn({origin, data, source}));
    const posts = type => xyPosted.filter(p => p.m && p.m.type === type);
    // A frame of spectrogram rows (interfaces.md, Section 8): 1025 bins of 23.4375 Hz, 10.67 ms between rows, input 1.
    // coded: the levels as the gateway sends them, 16-bit integers of 0.01 dB with the header's flag bit 21
    // (framework_plan.md, Section 162); otherwise 32-bit floats
    const rowsFrame = (nrows, flagBytes, level, coded = false) => {
        const bins = 1025, pad = (4 - nrows % 4) % 4, size = coded ? 2 : 4;
        const buf = new ArrayBuffer(56 + nrows + pad + size * nrows * bins), dv = new DataView(buf);
        dv.setUint32(0, 3, true); dv.setUint32(4, 1, true); dv.setUint32(8, bins, true);
        dv.setUint32(12, coded ? 1 << 21 : 0, true);
        dv.setFloat64(16, 0, true); dv.setFloat64(24, 48000 / 2048, true);
        dv.setUint32(32, nrows, true); dv.setUint32(36, 0, true); dv.setFloat64(40, 512 / 48000, true);
        dv.setFloat64(48, 1.0, true);
        new Uint8Array(buf, 56, nrows).set(flagBytes);
        const d = coded ? new Int16Array(buf, 56 + nrows + pad, nrows * bins)
                        : new Float32Array(buf, 56 + nrows + pad, nrows * bins);
        for (let i = 0; i < d.length; i++) {
            const v = level(Math.floor(i / bins));
            d[i] = coded ? Math.round(100 * v) : v;
        }
        return buf;
    };
    // The zoom spectrum window (framework_plan.md, Section 99.11; interfaces.md, Section 40.5): the spectrum's Zoom
    // opens it, and the frequency under the spectrum's cursor goes to it on the browser channel scm-spectrum-cursor.
    // The spectrum's Zoom is a link to /zoom (plan Section 99.17): a plain click opens the window of 1200 by 820 pixels
    const nZoom = xyOpened.length;
    fire("spec-zoom");
    check("zoom spectrum: the spectrum's Zoom opens /zoom in the window named scm-zoom (1 = yes)",
          xyOpened.length - nZoom === 1 && xyOpened.at(-1).url === "/zoom" &&
          xyOpened.at(-1).name === "scm-zoom" && xyOpened.at(-1).features === "popup,width=1200,height=820" ? 1 : 0, 1, 0);
    (listeners["spec-zoom"] || []).forEach(fn => fn({button: 0, ctrlKey: true}));
    check("zoom spectrum: Ctrl and a click leaves the link to the browser (1 = no pop-up)",
          xyOpened.length - nZoom === 1 ? 1 : 0, 1, 0);
    check("zoom spectrum: a link to /zoom in the window scm-zoom, not a button (1 = yes)",
          /<a id="spec-zoom" class="small" href="\/zoom" target="scm-zoom"/.test(fs.readFileSync(path.join(WEB, "index.html"),
          "utf8")) ? 1 : 0, 1, 0);
    const cursorCh = channelsOpened.find(c => c.name === "scm-spectrum-cursor");
    check("zoom spectrum: the page opens the browser channel scm-spectrum-cursor (1 = yes)", cursorCh ? 1 : 0, 1, 0);
    if (cursorCh && run("specMap")) {
        const nPosted = cursorCh.posted.length;
        clock.t += 100;
        run("hover = {plot: 'spectrum', x: 400, y: 100}; specCursor()");
        const cm = cursorCh.posted.at(-1);
        const want = run("specMap.ax.at((400 - specPlot.m.l) / specPlot.pw)");
        check("zoom spectrum: a cursor over the spectrum is posted on the channel (1 = yes)",
              cursorCh.posted.length - nPosted === 1 && cm.type === "cursor" ? 1 : 0, 1, 0);
        check("  its frequency, the cursor's (Hz)", cm ? cm.hz : NaN, want, 1e-9);
        run("specCursor()");
        check("  the same frequency again is not posted again", cursorCh.posted.length - nPosted, 1, 0);
        run("hover = null");
    }
    elements["show-spectrogram"].checked = false;
    run("sendViews()");
    check("3D waterfall: the spectrogram unticked and no window, its rows not asked for (1 = yes)",
          lastSent("views").spectrogram === false ? 1 : 0, 1, 0);
    const nOpen = xyOpened.length;
    fire("sg-3d");
    check("3D waterfall: the button opens /static/waterfall.html in the window named scm-waterfall (1 = yes)",
          xyOpened.length - nOpen === 1 && xyOpened.at(-1).url === "/static/waterfall.html" &&
          xyOpened.at(-1).name === "scm-waterfall" ? 1 : 0, 1, 0);
    check("3D waterfall: opened, the spectrogram's rows asked for with the spectrogram unticked (1 = yes)",
          lastSent("views").spectrogram === true ? 1 : 0, 1, 0);
    // with the tab hidden too (framework_plan.md, Section 186.5, the way H2): the window builds its stack from the rows
    sandbox.document.hidden = true;
    run("sendViews()");
    check("3D waterfall open, the main page's tab hidden: the rows still asked for, for the window (1 = yes)",
          lastSent("views").spectrogram === true ? 1 : 0, 1, 0);
    sandbox.document.hidden = false;
    run("sendViews()");
    const n0 = posts("scm-wf-rows").length;
    deliver(rowsFrame(3, [0, 1, 0], r => -100 + r));
    const rp = posts("scm-wf-rows").at(-1);
    check("3D waterfall: a frame of rows is posted to the window (rows messages)", posts("scm-wf-rows").length - n0, 1, 0);
    check("3D waterfall: to this page's origin, its flags and data handed over (1 = yes)",
          rp.origin === "http://127.0.0.1:8765" && rp.transfer && rp.transfer[0] === rp.m.flags.buffer &&
          rp.transfer[1] === rp.m.data.buffer ? 1 : 0, 1, 0);
    check("3D waterfall: the rows as they came, 3 of 1025 bins, flags 0 1 0, levels -100 -99 -98 (1 = yes)",
          rp.m.history === false && rp.m.rows === 3 && rp.m.bins === 1025 && Array.from(rp.m.flags).join() === "0,1,0" &&
          rp.m.data[0] === -100 && rp.m.data[1025] === -99 && rp.m.data[2 * 1025 + 7] === -98 ? 1 : 0, 1, 0);
    check("3D waterfall: with the bin width, the row interval and the channel (1 = yes)",
          rp.m.dx === 48000 / 2048 && Math.abs(rp.m.rowInterval - 512 / 48000) < 1e-15 && rp.m.channel === 0 ? 1 : 0, 1, 0);
    const n16 = posts("scm-wf-rows").length;
    deliver(rowsFrame(2, [0, 0], r => -100.25 - r, true));
    const rp16 = posts("scm-wf-rows").at(-1);
    check("3D waterfall: rows of 16-bit codes (Section 162) go to the window as 32-bit floats in dB, -100.25 and " +
          "-101.25 (1 = yes)", posts("scm-wf-rows").length - n16 === 1 && rp16.m.data instanceof Float32Array &&
          rp16.m.data.length === 2 * 1025 && rp16.m.data[0] === -100.25 && rp16.m.data[1025 + 9] === -101.25 ? 1 : 0,
          1, 0);
    const sc = run("sgScale()");
    check("3D waterfall: with the spectrogram's level offset, shift and unit (1 = yes)",
          rp.m.off === sc.off && rp.m.shift === sc.shift && rp.m.unit === sc.unit ? 1 : 0, 1, 0);
    check("3D waterfall: with the lowest and highest frequency (0: the default) and the rate, not the axis's kind (1 = yes)",
          rp.m.fLo >= 0 && rp.m.fHi >= 0 && rp.m.rate === run("inputRate()") && !("log" in rp.m) ? 1 : 0, 1, 0);
    // Seven rows of known levels, a break before the third; the window asks for 3 slices of 2 rows each: the newest row
    // and every 2nd back from it, rows 7, 5 and 3 of the frame, the oldest first, the slice of rows 2 and 3 flagged.
    deliver(rowsFrame(7, [0, 0, 1, 0, 0, 0, 0], r => -50 - r));
    const nH = posts("scm-wf-rows").length;
    wfMessage({type: "scm-wf-hello", seq: 5, slices: 3, every: 2});
    const hp = posts("scm-wf-rows").at(-1);
    check("3D waterfall: a hello asking for slices is answered with them (rows messages)",
          posts("scm-wf-rows").length - nH, 1, 0);
    check("3D waterfall: marked as the answer to that request (1 = history, seq 5)",
          hp.m.history === true && hp.m.seq === 5 ? 1 : 0, 1, 0);
    check("3D waterfall: every 2nd row back from the newest, 3 of them, the oldest first (1 = -52, -54, -56)",
          hp.m.rows === 3 && hp.m.data.length === 3 * 1025 && hp.m.data[0] === -52 && hp.m.data[1025] === -54 &&
          hp.m.data[2050] === -56 ? 1 : 0, 1, 0);
    check("3D waterfall: a slice flagged when one of its 2 rows follows a break (1 = flags 1 0 0)",
          Array.from(hp.m.flags).join() === "1,0,0" ? 1 : 0, 1, 0);
    const nC = posts("scm-wf-context").length;
    wfMessage({type: "scm-wf-hello", seq: 5, slices: 0, every: 2});
    check("3D waterfall: a hello asking for no slices is answered with the context alone (1 = yes)",
          posts("scm-wf-context").length - nC === 1 && posts("scm-wf-context").at(-1).m.rate === run("inputRate()") ? 1 : 0,
          1, 0);
    const nAll = xyPosted.length;
    wfMessage({type: "scm-wf-hello", seq: 6, slices: 3, every: 1}, "http://elsewhere.example");
    check("3D waterfall: a hello from another origin is not answered (messages)", xyPosted.length - nAll, 0, 0);
    wfMessage({type: "scm-wf-bye"});
    check("3D waterfall: a bye: the rows no longer asked for, the spectrogram unticked (1 = yes)",
          lastSent("views").spectrogram === false ? 1 : 0, 1, 0);
    const nR = posts("scm-wf-rows").length;
    deliver(rowsFrame(1, [0], () => -60));
    check("3D waterfall: gone, no rows posted (rows messages)", posts("scm-wf-rows").length - nR, 0, 0);
    wfMessage({type: "scm-wf-hello", seq: 7, slices: 0, every: 1});
    check("3D waterfall: a hello finds the window again, the rows asked for (1 = yes)",
          lastSent("views").spectrogram === true ? 1 : 0, 1, 0);
    // The window hidden (framework_plan.md, Section 156.18): its hello says so; a minute without a hello, as a hidden
    // page's timer may run, it still counts as open, the rows asked for and handed to it, since they build its stack.
    wfMessage({type: "scm-wf-hello", seq: 7, slices: 0, every: 1, hidden: true});
    clock.t += 60000;
    run("wfCheck()");
    check("3D waterfall hidden: a minute without a hello, the rows still asked for (1 = yes)",
          lastSent("views").spectrogram === true && run("wfOpen()") ? 1 : 0, 1, 0);
    const nHid = posts("scm-wf-rows").length;
    deliver(rowsFrame(1, [0], () => -61));
    check("  and still handed to it (rows messages)", posts("scm-wf-rows").length - nHid, 1, 0);
    wfMessage({type: "scm-wf-hello", seq: 7, slices: 0, every: 1, hidden: false});
    clock.t += 4000;  // no hello for 4 s: the window counts as gone
    run("wfCheck()");
    check("3D waterfall: no hello for 3 s, the rows no longer asked for (1 = yes)",
          lastSent("views").spectrogram === false ? 1 : 0, 1, 0);
    elements["show-spectrogram"].checked = true;
    run("sendViews()");
    run("wfWin = null");  // the later blocks run without the window and the clock
    delete sandbox.performance;
}

// A page loaded afresh sends the scope's settings at its first state, before it has filled its channel lists: an empty
// list must send the gateway's channel, not channel 1 (framework_plan.md, Section 86.3). With no input open the lists
// stay empty, and a change of the spectrum or the spectrogram must keep the gateway's pair and channel as well.
{
    console.log("a page loaded afresh keeps the gateway's channels");
    const lastSent = type => sent.filter(q => q.type === type).at(-1);
    const fresh = JSON.parse(JSON.stringify(state0));
    fresh.scope.channel = 1;
    fresh.spectrogram.channel = 1;
    fresh.spectrum.pair = [1, 0];
    const emptyLists = () => {  // as a browser has them before the first state: no options, an empty value
        for (const id of ["tchan", "sg-chan", "cross-a", "cross-b"]) { elements[id].options = []; elements[id].value = ""; }
    };
    emptyLists();
    run("synced = false");
    const n0 = sent.length;
    deliver(JSON.stringify(fresh));
    const first = sent.slice(n0).find(m => m.type === "scope");
    check("the first state's scope message keeps the gateway's trigger channel (channel index; 1 = channel 2)",
          first ? first.channel : -1, 1, 0);
    check("  and the trigger channel list then shows it (channel index)", Number(elements.tchan.value), 1, 0);
    deliver(JSON.stringify(Object.assign(JSON.parse(JSON.stringify(fresh)), {input: null})));
    emptyLists();
    run("sendScope()");
    check("no input open: a scope change keeps the gateway's trigger channel (channel index)",
          lastSent("scope").channel, 1, 0);
    run("sendSpectrogram()");
    check("no input open: a spectrogram change keeps the gateway's channel (channel index)",
          lastSent("spectrogram").channel, 1, 0);
    run("sendSpectrum()");
    check("no input open: a spectrum change keeps the gateway's cross pair (1 = [1, 0])",
          lastSent("spectrum").pair.join() === "1,0" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(state0));  // the later blocks run on the first state's channels again
    check("  the first state's channels back for the later blocks (1 = trigger 0, pair [0, 1])",
          elements.tchan.value === "0" && lastSent("scope") && elements["cross-a"].value === "0" &&
          elements["cross-b"].value === "1" ? 1 : 0, 1, 0);
}

// The spectrum's views kept by the gateway, and the spectrum's and the spectrogram's settings followed at every state
// (framework_plan.md, Section 86.14).
{
    console.log("the spectrum's views and settings kept by the gateway");
    const lastSent = type => sent.filter(q => q.type === type).at(-1);
    const views = () => sent.filter(q => q.type === "spectrum_view");
    // a fresh page and a gateway holding no views: the page's own go out
    run("synced = false");
    const n0 = views().length;
    deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: null})));
    const seed = views().slice(n0)[0];
    check("a gateway holding no views gets the page's own (1 = power, octave bands off, band power off)",
          seed && seed.units === "power" && seed.octave_bands.on === false && seed.band_power.on === false ? 1 : 0, 1, 0);
    // views the gateway holds come into the controls
    const held = {units: "density", octave_bands: {on: true, bands: 6}, band_power: {on: true, lo_hz: 100, hi_hz: 2000}};
    const n1 = views().length;
    deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: held})));
    check("views from the gateway: density, octave bands on, band power 100 Hz to 2 kHz (1 = yes)",
          elements["spec-units"].value === "density" && elements["rta-on"].checked === true &&
          elements["band-on"].checked === true && Number(elements["band-lo"].value) === 100 &&
          Number(elements["band-hi"].value) === 2000 ? 1 : 0, 1, 0);
    check("  and not sent back (messages)", views().length - n1, 0, 0);
    elements["band-hi"].value = "3000";
    (listeners["band-hi"] || []).forEach(fn => fn());
    const after = views().at(-1);
    check("a change of the band sends the band power alone (1 = band power to 3 kHz, no other view)",
          after && after.band_power.hi_hz === 3000 && !("units" in after) && Object.keys(after).length === 2 ? 1 : 0, 1, 0);
    {
        // RACE-13 (race_audit.md): a band edge typed with the focus while a state comes is sent when the field is left
        const heldR = Object.assign({}, held, {band_power: {on: true, lo_hz: 100, hi_hz: 3000}});
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: heldR})));
        sandbox.document.activeElement = elements["band-lo"];
        elements["band-lo"].value = "250";
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: heldR})));  // a state while it is typed
        sandbox.document.activeElement = null;
        let n = views().length;
        (listeners["band-lo"] || []).forEach(fn => fn());  // the blur's change
        let got = views().slice(n);
        check("RACE-13: a band edge typed while a state comes is sent when the field is left (1 = 250 Hz, the band alone)",
              got.length === 1 && got[0].band_power.lo_hz === 250 && Object.keys(got[0]).length === 2 ? 1 : 0, 1, 0);
        const held250 = Object.assign({}, heldR, {band_power: {on: true, lo_hz: 250, hi_hz: 3000}});
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: held250})));
        check("  and stays once the gateway holds it (Hz)", Number(elements["band-lo"].value), 250, 0);
        // RACE-14: a state built before the gateway read a change does not put the old band back
        sandbox.__followNow = 1000;
        elements["band-lo"].value = "300";
        (listeners["band-lo"] || []).forEach(fn => fn());
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: held250})));  // built before it read 300
        check("RACE-14: a stale state leaves a band edge just sent in the field (Hz)", Number(elements["band-lo"].value),
              300, 0);
        n = views().length;
        elements["rta-bands"].value = "12";
        (listeners["rta-bands"] || []).forEach(fn => fn());
        got = views().slice(n);
        check("  the next change sends only its own view (1 = octave bands, no band power)",
              got.length === 1 && got[0].octave_bands && !("band_power" in got[0]) ? 1 : 0, 1, 0);
        delete sandbox.__followNow;
    }
    // the spectrum's averaging, cross form and the spectrogram set elsewhere come in at a later state
    const st = JSON.parse(JSON.stringify(state0));
    st.spectrum.average = "exponential";
    st.spectrum.length_by = "count";
    st.spectrum.count = 16;
    st.spectrum.cross = "magnitude";
    st.spectrogram.nfft = 4096;
    st.spectrum_view = held;
    deliver(JSON.stringify(st));
    check("a later state's averaging is followed (1 = exponential, 16)",
          elements.avg.value === "exponential:count" && Number(elements["avg-count"].value) === 16 ? 1 : 0, 1, 0);
    check("  its cross form and the spectrogram's FFT length too (1 = magnitude, 4096)",
          elements.cross.value === "magnitude" && elements["sg-nfft"].value === "4096" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: {units: "power", octave_bands:
        {on: false, bands: 3}, band_power: {on: false, lo_hz: 20, hi_hz: 20000}}})));  // back for the later blocks
    check("  the first state's settings back for the later blocks (1 = linear, off, power)",
          elements.avg.value.startsWith("linear") && elements.cross.value === "off" &&
          elements["spec-units"].value === "power" ? 1 : 0, 1, 0);
    void lastSent;
}

(async () => {
    console.log("deflated persistence pictures");
    const settle = async () => { for (let i = 0; i < 100; i++) await new Promise(r => setImmediate(r)); };
    const code = b => {  // the zero-run coding, a token per stretch of zeros and of lit bytes
        const out = [];
        const varint = n => { while (n >= 128) { out.push((n & 127) | 128); n >>>= 7; } out.push(n); };
        let i = 0;
        while (i < b.length) {
            let z = i;
            while (z < b.length && b[z] === 0) z++;
            let e = z;
            while (e < b.length && b[e] !== 0) e++;
            varint(z - i); varint(e - z);
            for (let k = z; k < e; k++) out.push(b[k]);
            i = e;
        }
        return Uint8Array.from(out);
    };
    const W = 24, H = 10, C = 2;
    const picture = (body, flags, records, seq) => {
        const buf = new ArrayBuffer(64 + body.length), dv = new DataView(buf);
        dv.setUint32(0, 7, true); dv.setUint32(4, C, true); dv.setUint32(8, W * H, true); dv.setUint32(12, flags, true);
        dv.setFloat64(16, -0.001, true); dv.setFloat64(24, 0.01 / W, true);
        dv.setUint32(32, W, true); dv.setUint32(36, H, true); dv.setUint32(40, 1, true); dv.setUint32(44, 1, true);
        dv.setFloat64(48, records, true); dv.setFloat64(56, seq, true);
        new Uint8Array(buf, 64).set(body);
        return buf;
    };
    const bytes = new Uint8Array(C * W * H);
    for (let c = 0; c < C; c++)
        for (let y = 3; y < 7; y++)
            for (let x = 0; x < W; x++) bytes[c * W * H + y * W + x] = 1 + ((c * 53 + y * 29 + x * 13) % 255);
    const seq = run("persistSeq");
    const deflated = zlib.deflateSync(code(bytes), {level: 1});
    check(`the gateway's form: zlib format, first byte 0x78 (deflate, 32 KiB window; ${deflated[0].toString(16)})`,
          deflated[0], 0x78, 0);
    deliver(picture(deflated, 65536 | 262144, 777, seq));
    check("a deflated picture is not taken before it is inflated (1 = not yet)",
          run("persistFrame") && run("persistFrame").records === 777 ? 0 : 1, 1, 0);
    await settle();
    const f = run("persistFrame");
    check("a deflated picture is taken once inflated (its traces counted)", f ? f.records : -1, 777, 0);
    const diff = f ? Array.from(f.bytes).reduce((a, v, i) => a + (v !== bytes[i]), 0) : -1;
    check("a deflated picture: bytes differing from the picture's after inflating and decoding", diff, 0, 0);
    // An older deflated picture still inflating when a newer one (zero-run coded only) comes is dropped.
    deliver(picture(deflated, 65536 | 262144, 778, seq));
    deliver(picture(code(bytes), 65536, 779, seq));
    await settle();
    check("an older deflated picture that finishes after a newer one: dropped (the newer one's traces counted)",
          run("persistFrame").records, 779, 0);
    // A damaged deflated picture is left out (the page warns on its console) and the last good one stays.
    const warn = console.warn;
    let warned = 0;
    console.warn = () => { warned++; };
    deliver(picture(Uint8Array.from([0x78, 0x01, 1, 2, 3, 4, 5]), 65536 | 262144, 780, seq));
    await settle();
    console.warn = warn;
    check("a damaged deflated picture: left out (the last good one's traces counted)", run("persistFrame").records,
          779, 0);
    check("  and the page warned once on its console (warnings)", warned, 1, 0);

    // ---- Shut down (the Settings dialog, settings.js; the gateway's POST /shutdown; interfaces.md, Section 8) ------
    // Asked first; declined, nothing is sent. A refusal shows on the line under the button as an error. Accepted, the
    // dialog posts an empty JSON body to /shutdown, shows the gateway's reply and tells the header, and the page no
    // longer connects when its socket closes. A running recording is named in the question.
    console.log("Shut down");
    // the header's flag (header.js, not run here): set by the dialog, read by the page before it connects again
    sandbox.ScmHeader = {isShutDown: false, shutDown() { this.isShutDown = true; }, notSent() {}, retrying() {},
                         gateway() {}};
    const line = elements["shutdown-msg"];
    const confirmSaved = sandbox.confirm;
    let asked = [];
    sandbox.confirm = text => { asked.push(text); return false; };
    fire("shutdown");
    await settle();
    check("declined: nothing sent (requests)", fetches.length, 0, 0);
    check("  the question names what stops (1 = it names the engine and the gateway)",
          asked.length === 1 && /engine and the gateway stop/.test(asked[0]) ? 1 : 0, 1, 0);
    run("state").record = {running: [{alive: true, name: "rec", streams: []}]};
    asked = [];
    fire("shutdown");
    await settle();
    check("with a recording running, the question says it ends (1 = yes)",
          asked.length === 1 && /recording that is running ends/.test(asked[0]) ? 1 : 0, 1, 0);
    run("state").record = {running: []};
    sandbox.confirm = text => { asked.push(text); return true; };
    fetchReply = () => ({ok: false, status: 503, json: async () => ({message: "Engine disconnected."})});
    fire("shutdown");
    await settle();
    check("accepted: one POST to /shutdown with a JSON body (1 = yes)",
          fetches.length === 1 && fetches[0].url === "/shutdown" && fetches[0].options.method === "POST" &&
          fetches[0].options.headers["Content-Type"] === "application/json" ? 1 : 0, 1, 0);
    check(`a refusal shows under the button as an error ("${line.textContent}"; 1 = yes)`,
          line.textContent === "Not shut down: Engine disconnected." && /status-error/.test(line.className) ? 1 : 0,
          1, 0);
    check("  and the page still reconnects after a refusal (1 = not shut down)", sandbox.ScmHeader.isShutDown ? 0 : 1, 1, 0);
    fetchReply = () => ({ok: true, status: 200, json: async () => ({engine: true,
                                                                    message: "The engine and the gateway stop."})});
    fire("shutdown");
    await settle();
    check(`the gateway's reply shows under the button ("${line.textContent}"; 1 = yes)`,
          line.textContent === "The engine and the gateway stop." && !/status-error/.test(line.className) ? 1 : 0, 1, 0);
    check("  the header is told, and the button is off (1 = yes)",
          sandbox.ScmHeader.isShutDown && elements.shutdown.disabled === true ? 1 : 0, 1, 0);
    const timers = [];
    const setTimeoutSaved = sandbox.setTimeout;
    sandbox.setTimeout = (fn, ms) => { timers.push(ms); return 1; };
    run("ws").onclose();
    sandbox.setTimeout = setTimeoutSaved;
    check("once shut down, the closed socket is not opened again (reconnections scheduled)", timers.length, 0, 0);
    sandbox.confirm = confirmSaved;

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
})();
