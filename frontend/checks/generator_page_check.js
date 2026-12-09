// Runs the generator page's script (web/plot.js and web/generator.js) in Node against a stand-in for the browser's
// document, canvas and WebSocket, feeds it the gateway's messages (state, preview frames of kinds 5 and 6, the output
// readout), operates its controls, and checks the diagram it builds, the messages it sends and what it draws. No
// browser and no engine are used; drawing calls are recorded, not rendered.
//
//     node frontend/checks/generator_page_check.js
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
    const t = {canvas, strokes: [], texts: []};
    const ctx = new Proxy(t, {
        get(o, k) {
            if (k in o) return o[k];
            if (k === "fillText") return (s) => { o.texts.push(s); };
            return () => { calls[k] = (calls[k] || 0) + 1; };
        },
        set(o, k, v) {
            if (k === "strokeStyle") o.strokes.push(v);
            o[k] = v;
            return true;
        },
    });
    ctx.calls = calls;
    return ctx;
}

const elements = {};
const listeners = new Map();  // element -> {type: [fn]}
let created = 0;
function on(el, type, fn) {
    if (!listeners.has(el)) listeners.set(el, {});
    const l = listeners.get(el);
    (l[type] = l[type] || []).push(fn);
}
function fire(el, type) {
    const l = listeners.get(el);
    ((l && l[type]) || []).forEach(fn => fn());
}
function makeElement(tag, props) {
    const classes = new Set();
    const el = {
        tagName: tag.toUpperCase(), children: [], style: {}, dataset: {}, attrs: {}, hidden: false, value: "",
        checked: false, title: "", options: [], open: false, _text: "",
        get className() { return [...classes].join(" "); },
        set className(v) { classes.clear(); String(v).split(/\s+/).filter(x => x).forEach(c => classes.add(c)); },
        classList: {toggle(c, f) { if (f === undefined ? !classes.has(c) : f) classes.add(c); else classes.delete(c); },
                    contains: c => classes.has(c), add: c => classes.add(c)},
        get textContent() { return this._text + this.children.map(c => typeof c === "string" ? c : c.textContent).join(""); },
        set textContent(v) { this._text = String(v); this.children = []; },
        get innerHTML() { return this._html || ""; },
        set innerHTML(v) { this._html = v; this.textContent = String(v).replace(/<[^>]*>/g, ""); if (v === "") { this.options = []; this.children = []; } },
        get firstChild() { return this.children[0] || null; },
        setAttribute(k, v) { this.attrs[k] = v; if (k === "class") this.className = v; },
        getAttribute(k) { return this.attrs[k]; },
        addEventListener(type, fn) { on(this, type, fn); },
        append(...xs) { for (const x of xs) this.children.push(x); },
        removeChild(c) { this.children.splice(this.children.indexOf(c), 1); },
        add(opt) { this.options.push(opt); if (this.options.length === 1) this.value = opt.value; },
        show() { this.open = true; },
        showModal() { this.open = true; this.modal = true; },
        getBoundingClientRect() { return {left: 0, top: 300, right: 500, bottom: 354, width: 500, height: 54}; },
        close() { this.open = false; fire(this, "close"); },
    };
    return Object.assign(el, props || {});
}
function descendants(el) {
    const out = [];
    for (const c of el.children) if (typeof c !== "string") { out.push(c); out.push(...descendants(c)); }
    return out;
}

// Elements of generator.html with an id: the selected option of every list, the value of every input, data-* of all.
const html = fs.readFileSync(path.join(WEB, "generator.html"), "utf8");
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
for (const m of html.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
    const a = attrsOf(m[1]);
    const opts = [...m[2].matchAll(/<option value="([^"]*)"( selected)?>([^<]*)/g)];
    const sel = opts.find(o => o[2]) || opts[0];
    elements[a.id] = makeElement("select", {id: a.id, value: sel ? sel[1] : "", dataset: datasetOf(a),
                                            options: opts.map(o => ({value: o[1], text: o[3]}))});
}
for (const m of html.matchAll(/<input\b([^>]*)>/g)) {
    const a = attrsOf(m[1]);
    if (!a.id) continue;
    elements[a.id] = makeElement("input", {id: a.id, type: a.type, value: typeof a.value === "string" ? a.value : "",
                                           dataset: datasetOf(a)});
}
for (const m of html.matchAll(/<(\w+)\b([^>]*\bid="[\w-]+"[^>]*)>/g)) {
    const a = attrsOf(m[2]);
    if (!elements[a.id]) elements[a.id] = makeElement(m[1], {id: a.id, dataset: datasetOf(a)});
}
// The labels of the fields shown or hidden with their field (data-kind, data-pvtrig) take part in showFields too.
const labels = [];
for (const m of html.matchAll(/<label\b([^>]*\bdata-[\w-]+="[^"]*"[^>]*)>/g)) {
    const a = attrsOf(m[1]);
    labels.push(makeElement("label", {dataset: datasetOf(a), htmlFor: a.for}));
}
for (const id of ["ptime", "pfreq"]) {
    const c = elements[id];
    c.offsetParent = {};
    c.getBoundingClientRect = () => ({width: 800, height: 300});
    c.getContext = () => (c.ctx = c.ctx || mockContext(c));
}

const sent = [];
const intervals = [];
class FakeSocket {
    constructor() { this.readyState = 1; }
    send(m) { sent.push(JSON.parse(m)); }
}
FakeSocket.OPEN = 1;

const docListeners = {};
const sandbox = {
    console, Math, JSON, Object, Array, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array,
    DataView, ArrayBuffer, Infinity, parseFloat, parseInt, String, Number, Proxy, isFinite,
    window: {devicePixelRatio: 1, innerHeight: 1000},
    location: {host: "127.0.0.1:8765"},
    document: {
        getElementById: id => elements[id] || (elements[id] = makeElement("div", {id})),
        createElement: tag => makeElement(tag, {id: "created-" + (created++)}),
        createElementNS: (ns, tag) => makeElement(tag, {ns}),
        querySelectorAll: sel => {
            const m = /^\[data-([\w-]+)\]$/.exec(sel);
            if (m) return Object.values(elements).concat(labels).filter(e => e.dataset[m[1]] !== undefined);
            if (sel === "details[id]") return Object.values(elements).filter(e => e.tagName === "DETAILS");
            return [];
        },
        documentElement: {},
        // the page's own listeners (Escape anywhere shuts the open dialog, usability review 9)
        addEventListener: (type, fn) => { (docListeners[type] = docListeners[type] || []).push(fn); },
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => cb(),
    setInterval: fn => { intervals.push(fn); return intervals.length; },  // run by the checks when they need it
    setTimeout: () => {},
    WebSocket: FakeSocket,
    Option: function (text, value) { this.text = text; this.value = value; },
};
vm.createContext(sandbox);
for (const f of ["plot.js", "generator.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
const deliver = data => run("ws").onmessage({data});
const last = type => sent.filter(m => m.type === type).pop();

// ---- the gateway's messages -----------------------------------------------------------------------------------------
console.log("generator page");
run("ws").onopen();
const v = last("views");
check("on opening: asks for the preview only (1 = out_scope and out_spectrum, no scope, spectrum, spectrogram)",
      v && v.out_scope && v.out_spectrum && !v.scope && !v.spectrum && !v.spectrogram ? 1 : 0, 1, 0);

const counters = {packets: 10, gap_events: 0, gap_frames: 0, refused_packets: 0, discontinuities: 1, timestamp_errors: 0,
                  silent_packets: 0, repeated_packets: 0, position_corrections: 0, clipped_samples: 0, time_mismatches: 0};
const stream = (dir, ch) => ({slot: dir === "input" ? 0 : 1, direction: dir, device: "test device", state: "running",
                              share_mode: "shared", wait_mode: "event", rate: 48000, channels: ch, format: "float32",
                              buffer_frames: 480, measured_rate_hz: 48000.1, session: 1, counters});
function source(k, over) {
    return Object.assign({kind: "wave", sub: 0, freq: 1000, freq2: 10000, level_db: -20, value: 0, duty: 0.5,
        phase_deg: 0, seed: 1, period: 65536, order: 16, length: 1, fade_ms: 10, repeat: 0, ramp_ms: 10,
        tones: [[1000, -20]], channels: 0, on: false, burst_period: 0, burst_on: 0, applied_db: null, info: null,
        message: "", playing: false}, over || {});
}
function stateMsg(output, sources, tone) {
    return JSON.stringify({type: "state", status: "running", level: "ok", running: true,
        engine: {pid: 1, heartbeat_ms: 100}, input: stream("input", 2), output,
        tone: Object.assign({on: false, freq_hz: 1000, dbfs: -20, channels: 0, applied_dbfs: null, message: ""}, tone || {}),
        scope: {}, spectrum: {}, spectrogram: {}, measure: {}, engine_live: true, events: [], accent_source: "UISettings",
        preview: {span: 0.005, trigger: "auto", channel: 0, level: 0, nfft: 8192, window: "blackmanharris7", average: 8,
                  pixels: 1000, open: true, rate: 48000, bin_hz: 48000 / 8192},
        sources});
}
// Source 3 (number 2) plays a square on output 2 only; source 5 (number 4) plays pink noise on every output (mask 0).
const srcs = Array.from({length: 8}, (_, k) => source(k));
srcs[2] = source(2, {on: true, playing: true, channels: 2, applied_db: -20});
srcs[4] = source(4, {kind: "pink", on: true, playing: true, channels: 0, applied_db: -30, level_db: -30});
deliver(stateMsg(stream("output", 2), srcs));

const d = elements.diagram;
const all = descendants(d);
const junctions = all.filter(e => e.className === "junction");
check("diagram for two outputs: 13 rows (tone 1, 8 sources, tones 2 to 4, FRA) x 2 crossings", junctions.length, 26, 0);
const junc = (i, j) => junctions[i * 2 + j];
check("source 3 routed to output 2 only (1 = boxes off, on)", !junc(3, 0).checked && junc(3, 1).checked ? 1 : 0, 1, 0);
check("source 5 with mask 0 shown on both outputs (1 = yes)", junc(5, 0).checked && junc(5, 1).checked ? 1 : 0, 1, 0);
check("the tone, mask 0, shown on both outputs (1 = yes)", junc(0, 0).checked && junc(0, 1).checked ? 1 : 0, 1, 0);
const onBoxes = all.filter(e => e.tagName === "INPUT" && e.type === "checkbox" && e.className !== "junction");
check("one On box per row", onBoxes.length, 13, 0);
check("On boxes ticked for the playing sources 3 and 5 only (1 = yes)",
      onBoxes.map((b, i) => b.checked === (i === 3 || i === 5)).every(x => x) ? 1 : 0, 1, 0);
const texts = all.filter(e => e.className === "small block-text");
check("source 3's block reads 'Square, 1 kHz, -20.0 dBFS' (1 = yes)",
      texts[3].textContent === "Square, 1 kHz, -20.0 dBFS" ? 1 : 0, 1, 0);
check("source 5's block reads 'Pink noise, -30.0 dBFS' (1 = yes)", texts[5].textContent === "Pink noise, -30.0 dBFS" ? 1 : 0, 1, 0);
const svg = all.find(e => e.tagName === "SVG");
const lines = svg.children.filter(e => e.tagName === "LINE");
const liveLines = lines.filter(e => e.attrs.class === "wire live");
// Live: the wires of rows 3 and 5, and on each bus a segment from its topmost playing row to the sum and one from the
// sum to the output device: 2 + 2 x 2.
check("wires in the accent colour for what plays", liveLines.length, 6, 0);
check("idle wires: 13 rows and 2 segments per bus", lines.length - liveLines.length, 13 + 4, 0);
const pv = last("preview");
check("after the first state: the preview settings with this page's plot width are sent (1 = yes)",
      pv && pv.nfft === 8192 && pv.window === "blackmanharris7" && pv.trigger === "auto" && pv.pixels === 726 ? 1 : 0, 1, 0);

// ---- the diagram's controls ------------------------------------------------------------------------------------------
let n0 = sent.length;
junc(3, 0).checked = true;
fire(junc(3, 0), "change");
let m = sent[sent.length - 1];
check("ticking output 1 of source 3: source message with channels 3 and no 'on' (1 = yes)",
      sent.length === n0 + 1 && m.type === "source" && m.slot === 2 && m.channels === 3 && !("on" in m) ? 1 : 0, 1, 0);
n0 = sent.length;
junc(3, 1).checked = false;
fire(junc(3, 1), "change");
check("unticking the last output of source 3: refused, box ticked again, no message (1 = yes)",
      sent.length === n0 && junc(3, 1).checked && elements["diag-state"].textContent.includes("keeps at least one output") ? 1 : 0, 1, 0);
onBoxes[1].checked = true;
fire(onBoxes[1], "change");
m = sent[sent.length - 1];
check("ticking source 1's On box: start message for number 0 (1 = yes)",
      m.type === "source" && m.slot === 0 && m.on === true ? 1 : 0, 1, 0);
onBoxes[0].checked = true;
fire(onBoxes[0], "change");
m = sent[sent.length - 1];
check("ticking the tone's On box: tone on (1 = yes)", m.type === "tone" && m.on === true ? 1 : 0, 1, 0);
junc(0, 1).checked = false;
fire(junc(0, 1), "change");
m = sent[sent.length - 1];
check("unticking output 2 of the tone: tone message with channels 1 (1 = yes)",
      m.type === "tone" && m.channels === 1 && !("on" in m) ? 1 : 0, 1, 0);

// ---- the source dialog -------------------------------------------------------------------------------------------------
const buttons = all.filter(e => e.tagName === "BUTTON");
check("one Settings button per row (the FRA row's opens the FRA page)", buttons.length, 13, 0);
fire(buttons[3], "click");
check("Settings of source 3: the dialog opens, titled Source 3 (1 = yes)",
      elements["src-dialog"].open && elements["d-title"].textContent === "Source 3" ? 1 : 0, 1, 0);
check("the dialog is not modal (1 = opened with show)", elements["src-dialog"].modal ? 0 : 1, 1, 0);
check("the dialog floats right of the diagram panel, level with the block (left, top in px)",
      parseFloat(elements["src-dialog"].style.left) * 10000 + parseFloat(elements["src-dialog"].style.top), 512 * 10000 + 300, 0);
check("the dialog's button reads Stop for a playing source (1 = yes)", elements["d-start"].textContent === "Stop" ? 1 : 0, 1, 0);
check("only the square's fields shown (1 = duty shown, sweep length hidden)",
      !elements["d-duty"].hidden && elements["d-length"].hidden ? 1 : 0, 1, 0);
elements["d-freq"].value = "2000";
fire(elements["d-freq"], "change");
m = sent[sent.length - 1];
check("a changed frequency is sent at once, without outputs and without 'on' (1 = yes)",
      m.type === "source" && m.slot === 2 && m.freq === 2000 && !("channels" in m) && !("on" in m) ? 1 : 0, 1, 0);
elements["d-kind"].value = "sweep";
fire(elements["d-kind"], "change");
check("kind changed to a sweep: its length shown, the duty hidden (1 = yes)",
      !elements["d-length"].hidden && elements["d-duty"].hidden ? 1 : 0, 1, 0);
check("the sweep's labels follow their fields (1 = 'Length (s)' label shown)",
      labels.filter(l => l.htmlFor === "d-length").every(l => !l.hidden) ? 1 : 0, 1, 0);
fire(elements["d-start"], "click");
m = sent[sent.length - 1];
check("the dialog's Stop: source 3 off (1 = yes)", m.type === "source" && m.slot === 2 && m.on === false ? 1 : 0, 1, 0);
fire(buttons[0], "click");
check("Settings of the tone while the source dialog is open: the tone dialog only (1 = yes)",
      elements["tone-dialog"].open && !elements["src-dialog"].open ? 1 : 0, 1, 0);
(docListeners.keydown || []).forEach(fn => fn({key: "Escape", defaultPrevented: false}));
check("Escape on the page, wherever the focus is, shuts the tone dialog (1 = yes)",
      !elements["tone-dialog"].open ? 1 : 0, 1, 0);
fire(buttons[3], "click");
fire(elements["d-close"], "click");
check("Close shuts the source dialog (1 = yes)", !elements["src-dialog"].open ? 1 : 0, 1, 0);

// ---- the preview -----------------------------------------------------------------------------------------------------
function frame(kind, channels, points, flags, x0, dx, values) {
    const buf = new ArrayBuffer(32 + 4 * channels * points), dv = new DataView(buf);
    dv.setUint32(0, kind, true); dv.setUint32(4, channels, true); dv.setUint32(8, points, true);
    dv.setUint32(12, flags, true); dv.setFloat64(16, x0, true); dv.setFloat64(24, dx, true);
    new Float32Array(buf, 32).set(values);
    return buf;
}
const tctx = elements.ptime.getContext("2d"), fctx = elements.pfreq.getContext("2d");
tctx.strokes.length = 0; fctx.strokes.length = 0;
deliver(frame(5, 2, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(480).map((_, i) => 0.1 * Math.sin(i / 7.6))));
check("a kind-5 frame is drawn in the time plot in --ch1 and --ch2 (1 = yes)",
      tctx.strokes.includes("--ch1") && tctx.strokes.includes("--ch2") ? 1 : 0, 1, 0);
check("the trigger's marker drawn in --marker (1 = yes)", tctx.strokes.includes("--marker") ? 1 : 0, 1, 0);
deliver(frame(6, 2, 4097, 0, 0, 48000 / 8192, new Float32Array(2 * 4097).fill(-150)));
check("a kind-6 frame is drawn in the spectrum plot in --ch1 and --ch2 (1 = yes)",
      fctx.strokes.includes("--ch1") && fctx.strokes.includes("--ch2") ? 1 : 0, 1, 0);
const before = run("timeFrame");
deliver(frame(1, 2, 240, 0, 0, 1 / 48000, new Float32Array(480)));
deliver(frame(4, 2, 240, 0, 0, 1 / 48000, new Float32Array(480)));
check("kind-1 and kind-4 frames (the main page's scope, the lock-in) are ignored (1 = yes)",
      run("timeFrame") === before ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "out_readout", seconds: 0.5, triggered: true, segments: 8, missed_frames: 0,
    bin_hz: 48000 / 8192, enbw_bins: 2.0,
    channels: [{rms_dbfs: -20.0, peak: 0.1, crest: Math.SQRT2, mean: 0, freq_hz: 1000, tone_hz: 1000, tone_dbfs: -20},
               {rms_dbfs: -30.0, peak: 0.12, crest: 3.8, mean: 0.0001, freq_hz: null, tone_hz: 2400, tone_dbfs: -61}]}));
const table = elements["pv-table"].innerHTML;
check("the readout table has a column per output and the rms of output 1 (1 = yes)",
      table.includes("Out 1") && table.includes("Out 2") && table.includes("-20.00") ? 1 : 0, 1, 0);
check("the time plot's line says triggered (1 = yes)", elements["pt-info"].textContent === "triggered" ? 1 : 0, 1, 0);
elements["pv-trig"].value = "free";
fire(elements["pv-trig"], "change");
m = last("preview");
check("free running: preview message with trigger free (1 = yes)", m.trigger === "free" ? 1 : 0, 1, 0);
check("free running: the trigger level and its label hidden (1 = yes)",
      elements["pv-level"].hidden && labels.filter(l => l.htmlFor === "pv-level").every(l => l.hidden) ? 1 : 0, 1, 0);
check("the preview box's summary states free running (1 = yes)",
      elements["pv-sum"].textContent.includes("free running") ? 1 : 0, 1, 0);
check("the trigger choices: free running and outputs 1 and 2", elements["pv-trig"].options.length, 3, 0);

// ---- no output stream --------------------------------------------------------------------------------------------------
deliver(stateMsg(null, Array.from({length: 8}, (_, k) => source(k))));
const all2 = descendants(d);
check("no output stream: no crossings", all2.filter(e => e.className === "junction").length, 0, 0);
check("no output stream: the sum block says so (1 = yes)",
      all2.some(e => e.textContent === "No output stream") ? 1 : 0, 1, 0);
check("no output stream: only free running is offered", elements["pv-trig"].options.length, 1, 0);

// ---- tone locked to an FFT bin in the tone dialog ---------------------------------------------------------------------
elements["t-lock-bin"].checked = true;
fire(elements["t-lock-bin"], "change");
m = last("tone");
check("generator tone dialog: ticking lock to FFT bin sends lock_fft_bin true (1 = yes)",
      m && m.lock_fft_bin === true ? 1 : 0, 1, 0);
// The snapped frequency is shown to 0.001 Hz with its bin; unlocked tones keep the short form.
const locked = {freq_hz: 1517.578125, requested_freq_hz: 1520, lock_fft_bin: true, fft_bin: 259, dbfs: -30,
                applied_dbfs: -30, on: true};
check("locked tone: summary shows 1517.578 Hz (bin 259) (1 = yes)",
      run(`toneSummary(${JSON.stringify(locked)})`).includes("1517.578 Hz (bin 259)") ? 1 : 0, 1, 0);
check("unlocked tone: summary keeps four significant figures (1 = yes)",
      run(`toneSummary(${JSON.stringify(Object.assign({}, locked, {lock_fft_bin: false, fft_bin: null, freq_hz: 1520}))})`)
          .includes("1.52 kHz") ? 1 : 0, 1, 0);

// ---- preview auto-zoom by default; ±1 FS from the vertical range (the heading's y buttons step that list) ------------
check("preview defaults to auto-zoom (pv-vrange auto) (1 = yes)", elements["pv-vrange"].value === "auto" ? 1 : 0, 1, 0);
const bAuto = run("previewYBounds({data: new Float32Array([-0.1, 0.1])})");
// 1.1 x 0.2 / 8 = 0.0275 rounds up to a grid step of 0.05: 8 steps centred on 0 run from -0.2 to 0.2 (niceRange).
check("preview auto-zoom ymin, nice step 0.05", bAuto.ymin, -0.2, 1e-6);
check("preview auto-zoom ymax, nice step 0.05", bAuto.ymax, 0.2, 1e-6);
elements["pv-vrange"].value = "1";
fire(elements["pv-vrange"], "change");
const bFs = run("previewYBounds({data: new Float32Array([-0.1, 0.1])})");
check("vertical range ±1 FS sets range to [-1, 1] (1 = yes)", bFs.ymin === -1 && bFs.ymax === 1 ? 1 : 0, 1, 0);
elements["pv-vrange"].value = "auto";
fire(elements["pv-vrange"], "change");
const bBack = run("previewYBounds({data: new Float32Array([-0.1, 0.1])})");
check("vertical range back to Auto zooms again, ymax", bBack.ymax, 0.2, 1e-6);

// ---- Reset counters in the output box (command 66 through the gateway's counters message) ----------------------------
fire(elements["out-counters-reset"], "click");
const cr = sent.filter(m => m.type === "counters").pop();
check("Reset counters sends a counters reset for the output (1 = yes)",
      cr && cr.action === "reset" && cr.streams === "output" ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(stateMsg(stream("output", 2), srcs)),
                                     {counters_message: "output counters reset at 12:00:00"})));
check("the gateway's reply shows under the button (1 = yes)",
      elements["out-counters-msg"].textContent === "output counters reset at 12:00:00" ? 1 : 0, 1, 0);

// ---- replies under the diagram: refusals and warnings only (usability review 2.6) -----------------------------------
const rs = JSON.parse(stateMsg(stream("output", 2), srcs));
rs.tone.message = "tone set";
rs.sources[2].message = "refused: 1 to 4 tones";
rs.sources[4].message = "held at the level limit";
deliver(JSON.stringify(rs));
const kids = elements["diag-state"].children || [];
check("a plain confirmation is left out, a refusal and a warning shown (count)", kids.length, 2, 0);
check("the refusal in the error colour (1 = yes)",
      kids.some(k => k.className === "status-error" && k.textContent.includes("Source 3: refused: 1 to 4 tones")) ? 1 : 0, 1, 0);
check("the warning in the caution colour (1 = yes)",
      kids.some(k => k.className === "status-warning" && k.textContent.includes("level limit")) ? 1 : 0, 1, 0);
// ---- an empty dialog field is named, not sent (usability review 2.8) ------------------------------------------------
const nSrc = sent.filter(m => m.type === "source").length;
elements["d-level"].value = "";
fire(elements["d-level"], "change");
check("an empty level in the dialog sends nothing (count of source messages)",
      sent.filter(m => m.type === "source").length - nSrc, 0, 0);
check("and the dialog names the field (1 = yes)", /d-level|level/i.test(elements["d-msg"].textContent) ? 1 : 0, 1, 0);
elements["d-level"].value = "-20";
// ---- the FRA beside the tone and the sources (Section 8.5) --------------------------------------------------------------
// Rows: 0 tone 1, 1 to 8 the sources, 9 to 11 tones 2 to 4, 12 the FRA excitation.
const fraState = JSON.parse(stateMsg(stream("output", 2), srcs));
fraState.fra_phase = "measuring";
fraState.tones = [{on: false, freq_hz: 2000, dbfs: -20, channels: 0, applied_dbfs: null, message: ""},
                  {on: false, freq_hz: 3000, dbfs: -20, channels: 0, applied_dbfs: null, message: ""},
                  {on: false, freq_hz: 4000, dbfs: -20, channels: 0, applied_dbfs: null, message: ""}];
fraState.fra_out = {outputs: 1, playing: true, shared: {"1": ["source 5"]}};  // source 5 plays on every output
deliver(JSON.stringify(fraState));
const allF = descendants(d);
const onF = allF.filter(e => e.tagName === "INPUT" && e.type === "checkbox" && e.className !== "junction");
const juncF = allF.filter(e => e.className === "junction");
check("the FRA row's On box shows the measurement playing and cannot be switched (1 = yes)",
      onF[12].checked && onF[12].disabled ? 1 : 0, 1, 0);
check("the sources' On boxes stay usable during the measurement (1 = yes)", !onF[1].disabled && !onF[3].disabled ? 1 : 0, 1, 0);
check("the FRA row is routed to output 1 only (1 = yes)", juncF[24].checked && !juncF[25].checked ? 1 : 0, 1, 0);
const textsF = allF.filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
check("source 5's block warns that it shares output 1 with the FRA (1 = yes)",
      /shares output 1 with the FRA excitation/.test(textsF[5].textContent) && /status-warning/.test(textsF[5].className) ? 1 : 0,
      1, 0);
check("the FRA row names what shares its output (1 = yes)", /shared with source 5 on output 1/.test(textsF[12].textContent) ? 1 : 0, 1, 0);
check("the line under the diagram warns of other sources on the driven output (1 = yes)",
      /Other sources are active on the FRA's driven output 1/.test(elements["diag-state"].textContent) ? 1 : 0, 1, 0);
let nF = sent.length;
juncF[25].checked = true;
fire(juncF[25], "change");
let mF = sent[sent.length - 1];
check("ticking output 2 of the FRA row: fra_outputs with mask 3 (1 = yes)",
      sent.length === nF + 1 && mF.type === "fra_outputs" && mF.mask === 3 ? 1 : 0, 1, 0);
nF = sent.length;
onF[9].checked = true;
fire(onF[9], "change");
mF = sent[sent.length - 1];
check("switching on tone 2: a tone message with index 1 (1 = yes)",
      sent.length === nF + 1 && mF.type === "tone" && mF.index === 1 && mF.on === true ? 1 : 0, 1, 0);
nF = sent.length;
juncF[2 * 10 + 1].checked = false;
fire(juncF[2 * 10 + 1], "change");
mF = sent[sent.length - 1];
check("taking tone 3 off output 2: a tone message with index 2 and channels 1 (1 = yes)",
      sent.length === nF + 1 && mF.type === "tone" && mF.index === 2 && mF.channels === 1 ? 1 : 0, 1, 0);
// Phases at output frame 0 (Section 8.6): a tone's row shows its phase, and the tone dialog sends it.
fraState.tones[0].phase_deg = 90;
deliver(JSON.stringify(fraState));
check("tone 2's row shows its phase of 90 degrees (1 = yes)", /, 90°$/.test(descendants(d).filter(e =>
      typeof e.className === "string" && e.className.startsWith("small block-text"))[9].textContent) ? 1 : 0, 1, 0);
const btnsF = descendants(d).filter(e => e.tagName === "BUTTON");
fire(btnsF[9], "click");  // tone 2's Settings
elements["t-phase"].value = "45";
nF = sent.length;
fire(elements["t-phase"], "change");
mF = sent[sent.length - 1];
check("tone 2's dialog sends its phase with its number (1 = yes)",
      sent.length === nF + 1 && mF.type === "tone" && mF.index === 1 && mF.phase_deg === 45 ? 1 : 0, 1, 0);
fraState.fra_phase = "complete";
fraState.fra_out = {outputs: 1, playing: false, shared: {}};
deliver(JSON.stringify(fraState));
check("after the measurement, no warning and the line says what plays (1 = yes)",
      /Playing|Nothing plays/.test(elements["diag-state"].textContent) &&
      !/Other sources are active/.test(elements["diag-state"].textContent) ? 1 : 0, 1, 0);
console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
