// Runs the generator page's script (web/plot.js, web/units.js, web/filterblocks.js, web/polezero.js, web/genfilter.js,
// web/genmod.js and web/generator.js) in Node against
// a stand-in for the browser's document, canvas and WebSocket, feeds it the gateway's messages (state, preview frames
// of kinds 5 and 6, the output readout), operates its controls, and checks the diagram it builds, the messages it sends
// and what it draws, and the dialogs' filter lines (the editor itself: genfilter_page_check.js). It also checks the
// fixed geometry of the diagram (ui_audit.md, GEN-1 to GEN-8): the rows' two summary lines, the three lines under the
// diagram, the blocks' width from their heads with a stand-in font's widths, and the rules of generator.css that keep
// each line one line tall; and the rows' modulation (interfaces.md, Section 42.3): the boxes, the dialog's fields,
// units and messages, the replies and warnings, the trigger on a modulator and the spans of 2 to 10 s. No browser
// and no engine are used; drawing calls are recorded, not rendered.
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
// The layout's widths (scrollWidth, offsetWidth, clientWidth) of a stand-in element: none, as without a layout, unless
// a check below sets a stand-in font's widths here (the blocks' width from their heads, ui_audit.md GEN-5).
let measure = () => undefined;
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
        after(x) { this.next = x; },  // units.js puts its warning after the Units list
        replaceChildren(...xs) { this.children = xs; if (this.tagName === "SELECT") this.options = xs; },
        showModal() { this.open = true; this.modal = true; },
        getBoundingClientRect() { return {left: 0, top: 300, right: 500, bottom: 354, width: 500, height: 54}; },
        close() { this.open = false; fire(this, "close"); },
        get scrollWidth() { return measure(this, "scrollWidth"); },
        get offsetWidth() { return measure(this, "offsetWidth"); },
        get clientWidth() { return measure(this, "clientWidth"); },
    };
    return Object.assign(el, props || {});
}
function descendants(el) {
    const out = [];
    for (const c of el.children) if (typeof c !== "string") { out.push(c); out.push(...descendants(c)); }
    return out;
}
// The HTML of the elements a page script built into el with createElement (generator.js builds its readout table so,
// and then writes only the cells whose text changed): each tag with its class and style, then its text and children,
// as the browser would serialise them, so that the checks read the table as they read markup.
function htmlOf(el) {
    if (typeof el === "string") return el;
    const tag = el.tagName.toLowerCase(), style = Object.entries(el.style).map(([k, v]) => `${k}: ${v}`).join("; ");
    const open = `<${tag}${el.className ? ` class="${el.className}"` : ""}${style ? ` style="${style}"` : ""}>`;
    return tag === "col" ? open : `${open}${el._text}${el.children.map(htmlOf).join("")}</${tag}>`;
}
const innerHtmlOf = el => el.children.map(htmlOf).join("");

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
    location: {host: "127.0.0.1:8765", pathname: "/generator"},
    localStorage: {items: new Map(), getItem(k) { return this.items.has(k) ? this.items.get(k) : null; },
                   setItem(k, v) { this.items.set(k, String(v)); }},
    document: {
        getElementById: id => elements[id] || (elements[id] = makeElement("div", {id})),
        createElement: tag => {
            const e = makeElement(tag, {id: "created-" + (created++)});
            if (tag === "canvas") {  // the filter editor's plots (genfilter.js)
                e.offsetParent = {};
                e.getContext = () => (e.ctx = e.ctx || mockContext(e));
            }
            return e;
        },
        createElementNS: (ns, tag) => makeElement(tag, {ns}),
        querySelectorAll: sel => {
            const m = /^\[data-([\w-]+)\]$/.exec(sel);
            if (m) return Object.values(elements).concat(labels).filter(e => e.dataset[m[1]] !== undefined);
            if (sel === "details[id]") return Object.values(elements).filter(e => e.tagName === "DETAILS");
            return [];
        },
        documentElement: {},
        body: makeElement("body", {id: "body"}),  // genfilter.js puts its dialog here
        // the page's own listeners (Escape anywhere shuts the open dialog, usability review 9)
        addEventListener: (type, fn) => { (docListeners[type] = docListeners[type] || []).push(fn); },
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => cb(),
    setInterval: fn => { intervals.push(fn); return intervals.length; },  // run by the checks when they need it
    setTimeout: () => {},
    clearTimeout: () => {},  // the filter editor's waiting preview (genfilter.js)
    WebSocket: FakeSocket,
    Option: function (text, value) { this.text = text; this.value = value; },
};
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "replies.js", "units.js", "fftdialog.js", "knob.js", "coeffparse.js", "filterblocks.js", "polezero.js", "genfilter.js", "genmod.js", "generator.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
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
        tones: [[1000, -20]], channels: 0xFFFFFFFF, on: false, burst_period: 0, burst_on: 0, applied_db: null, info: null,
        message: "", playing: false}, over || {});
}
function stateMsg(output, sources, tone) {
    return JSON.stringify({type: "state", status: "running", level: "ok", running: true,
        engine: {pid: 1, heartbeat_ms: 100}, input: stream("input", 2), output,
        tone: Object.assign({on: false, freq_hz: 1000, dbfs: -20, channels: 0xFFFFFFFF, applied_dbfs: null, message: ""}, tone || {}),
        scope: {}, spectrum: {}, spectrogram: {}, measure: {}, engine_live: true, events: [], accent_source: "UISettings",
        preview: {span: 0.005, trigger: "auto", channel: 0, level: 0, nfft: 8192, window: "blackmanharris7", average: 8,
                  pixels: 1000, open: true, rate: 48000, bin_hz: 48000 / 8192},
        sources, generator: {rows: ALL_ROWS, added: ALL_ROWS.slice(1, -1), filters: {}, filter_messages: {},
                             engine_slots: []}});
}
// Every row shown, in the order of the slot numbers the checks below use: the tone generator, sources 1 to 8, tones 2
// to 4, the FRA stimulus (Section 25.5).
const ALL_ROWS = ["tone0", ...Array.from({length: 8}, (_, k) => `source${k}`), "tone1", "tone2", "tone3", "fra"];
// Source 3 (number 2) plays a square on output 2 only; source 5 (number 4) plays pink noise on every output (the full
// mask, 0xFFFFFFFF; a mask of 0 is no output, framework_plan.md Section 119).
const srcs = Array.from({length: 8}, (_, k) => source(k));
srcs[2] = source(2, {on: true, playing: true, channels: 2, applied_db: -20});
srcs[4] = source(4, {kind: "pink", on: true, playing: true, channels: 0xFFFFFFFF, applied_db: -30, level_db: -30});
deliver(stateMsg(stream("output", 2), srcs));

const d = elements.diagram;
const all = descendants(d);
const junctions = all.filter(e => e.className?.split(" ").includes("junction"));
check("diagram for two outputs: 13 rows (tone 1, 8 sources, tones 2 to 4, FRA) x 2 crossings", junctions.length, 26, 0);
const junc = (i, j) => junctions[i * 2 + j];
check("source 3 routed to output 2 only (1 = boxes off, on)", !junc(3, 0).checked && junc(3, 1).checked ? 1 : 0, 1, 0);
check("source 5 with the full mask shown on both outputs (1 = yes)", junc(5, 0).checked && junc(5, 1).checked ? 1 : 0, 1, 0);
check("the tone, the full mask, shown on both outputs (1 = yes)", junc(0, 0).checked && junc(0, 1).checked ? 1 : 0, 1, 0);
const onBoxes = all.filter(e => e.tagName === "INPUT" && e.type === "checkbox" && !e.className?.split(" ").includes("junction"));
check("one On box per row", onBoxes.length, 13, 0);
check("On boxes ticked for the playing sources 3 and 5 only (1 = yes)",
      onBoxes.map((b, i) => b.checked === (i === 3 || i === 5)).every(x => x) ? 1 : 0, 1, 0);
// Each row's two summary lines (ui_audit.md, GEN-4): what it plays, then how much; the rows' lines come first in the
// diagram, two per row, then the output device's three.
const texts = all.filter(e => e.className === "small block-text");
const lineOf = (list, k) => [list[2 * k], list[2 * k + 1]].map(e => e.textContent);
check("two summary lines per row and the output device's three (count)", texts.length, 2 * 13 + 3, 0);
check("source 3's block reads 'Square, 1 kHz' over '-20.0 dBFS' (1 = yes)",
      lineOf(texts, 3).join("|") === "Square, 1 kHz|-20.0 dBFS" ? 1 : 0, 1, 0);
check("source 5's block reads 'Pink noise' over '-30.0 dBFS' (1 = yes)",
      lineOf(texts, 5).join("|") === "Pink noise|-30.0 dBFS" ? 1 : 0, 1, 0);
check("each line's title is its full text (1 = yes)",
      texts.every(e => e.title === e.textContent) ? 1 : 0, 1, 0);
check("the FRA stimulus, the gateway sending no fra_out, reads 'Set on the FRA page' over an empty line (1 = yes)",
      lineOf(texts, 12).join("|") === "Set on the FRA page|" ? 1 : 0, 1, 0);
check("the output device's state first, then its format (1 = yes, the title the same)",
      texts[26].textContent === "test device" && texts[27].textContent ===
      "Running · 48000 Hz, 2 channels, float32, Shared, buffer 480 frames" && texts[27].title === texts[27].textContent ?
      1 : 0, 1, 0);
// The geometry before any layout is measured (the stand-in has none): blocks 230 px wide and 70 px high, rows 78 px
// apart from the first row's top at 66 px, the filter boxes 20 px right of the blocks.
const blocks0 = all.filter(e => e.className?.split(" ").includes("block") && e.children.some(k => k.className === "block-head"));
check("the blocks' width without a layout to measure, G.bwMin (px)", parseFloat(blocks0[0].style.width), 230, 0);
check("the blocks' height, a head and two summary lines (px)", parseFloat(blocks0[0].style.height), 70, 0);
check("the rows' pitch: the second row's top less the first's (px)",
      parseFloat(blocks0[1].style.top) - parseFloat(blocks0[0].style.top), 78, 0);
check("the first row's top (px)", parseFloat(blocks0[0].style.top), 66, 0);
check("the filter boxes as high as the blocks and 20 px right of them (1 = yes)",
      all.filter(e => e.className === "block filter-box").every(b => b.style.height === "70px" &&
          b.style.left === `${230 + 20}px`) ? 1 : 0, 1, 0);
// The three lines under the diagram (GEN-1): always there, never hidden, the refusals and warnings empty here.
const diagLines = ["diag-playing", "diag-refusals", "diag-warnings"].map(id => elements[id]);
check("under the diagram: 'Playing: Source 3, Source 5.', no refusal, no warning (1 = yes)",
      diagLines[0].textContent === "Playing: Source 3, Source 5." && diagLines[1].textContent === "" &&
      diagLines[2].textContent === "" ? 1 : 0, 1, 0);
check("the three lines stay shown while empty, none hidden (1 = yes)", diagLines.every(e => !e.hidden) ? 1 : 0, 1, 0);
check("in the markup, the three lines in #diag-state, the refusals in the error colour and the warnings in the caution " +
      "colour (1 = yes)", /<div id="diag-state" class="diag-state">\s*<p id="diag-playing" class="small"><\/p>\s*<p id="diag-refusals" class="small status-error"><\/p>\s*<p id="diag-warnings" class="small status-warning"><\/p>\s*<\/div>/.test(html) ? 1 : 0, 1, 0);
// Each kind of line keeps one line's height whether or not it has text (generator.css), and the rows' lines, the
// filter boxes' lines and the dialogs' state lines are reserved and cut with an ellipsis.
const css = fs.readFileSync(path.join(WEB, "generator.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");  // no comments
const rule = sel => { const m = new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{([^}]*)\\}").exec(css);
                      return m ? m[1] : ""; };
const has = (body, ...decls) => decls.every(dcl => body.split(";").map(s => s.trim()).includes(dcl));
check("generator.css: each line under the diagram 16 px tall, on one line, cut with an ellipsis, no margin (1 = yes)",
      has(rule(".diag-state > p"), "margin: 0", "height: 16px", "white-space: nowrap", "overflow: hidden",
          "text-overflow: ellipsis") ? 1 : 0, 1, 0);
check("generator.css: a row's summary line and a filter box's line at least 16 px, on one line, cut with an ellipsis " +
      "(1 = yes)", [".block-text", ".filter-text"].every(s => has(rule(s), "min-height: 16px",
          "white-space: nowrap", "overflow: hidden", "text-overflow: ellipsis")) ? 1 : 0, 1, 0);
// The name shrinks and does not grow: grown, its scrollWidth would be the head's free space, not the name's width, and
// each build would measure the blocks 1 px wider than the last.
check("generator.css: a row's name gives way with an ellipsis and does not grow, its buttons never shrink (1 = yes)",
      has(rule(".block-head > .block-name"), "flex: 0 1 auto", "min-width: 0", "overflow: hidden", "white-space: nowrap",
          "text-overflow: ellipsis") && has(rule(".block-buttons"), "flex: none") ? 1 : 0, 1, 0);
check("generator.css: the dialogs' state lines 32 px, two lines at most (1 = yes)",
      has(rule("#d-state, #t-state"), "height: 32px", "-webkit-line-clamp: 2", "overflow: hidden") ? 1 : 0, 1, 0);
const svg = all.find(e => e.tagName === "SVG");
const lines = svg.children.filter(e => e.tagName === "LINE");
const liveLines = lines.filter(e => e.attrs.class === "wire live");
// Live: the wires of rows 3 and 5, and on each bus a segment from its lowest playing row up to the sum block and one
// from the sum block up to the output's symbol: 2 + 2 x 2.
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
// A tone or a source may be left with no output and stay on, to modulate another row (framework_plan.md, Section
// 119): unticking its last box sends mask 0 without 'on'.
n0 = sent.length;
junc(3, 1).checked = false;
fire(junc(3, 1), "change");
m = sent[sent.length - 1];
check("unticking the last output of source 3: source message with channels 0 and no 'on', no refusal (1 = yes)",
      sent.length === n0 + 1 && m.type === "source" && m.slot === 2 && m.channels === 0 && !("on" in m) &&
      elements["diag-refusals"].textContent === "" ? 1 : 0, 1, 0);
// the gateway's state with source 3 on no output: no box ticked, its On box ticked, named so on the line of what
// plays, its wire live from its block to its modulation box's right edge and on no bus
srcs[2] = source(2, {on: true, playing: true, channels: 0, applied_db: -20});
deliver(stateMsg(stream("output", 2), srcs));
{
    const allN = descendants(d), jN = allN.filter(e => e.className?.split(" ").includes("junction"));
    const onN = allN.filter(e => e.tagName === "INPUT" && e.type === "checkbox" &&
                             !e.className?.split(" ").includes("junction"));
    check("source 3 on no output: both its boxes unticked, its On box ticked (1 = yes)",
          !jN[3 * 2].checked && !jN[3 * 2 + 1].checked && onN[3].checked ? 1 : 0, 1, 0);
    check(`the line of what plays names it ('${elements["diag-playing"].textContent}', 1 = 'Playing: Source 3 (no ` +
          "output), Source 5.')", elements["diag-playing"].textContent === "Playing: Source 3 (no output), Source 5." ?
          1 : 0, 1, 0);
    const svgN = allN.find(e => e.tagName === "SVG");
    const liveN = svgN.children.filter(e => e.tagName === "LINE" && e.attrs.class === "wire live");
    const rowsN = liveN.filter(e => e.attrs.y1 === e.attrs.y2).sort((a, b) => a.attrs.y1 - b.attrs.y1);
    check("wires in the accent colour: the rows of sources 3 and 5, and two segments on each bus (count)",
          liveN.length, 6, 0);
    check("source 3's live wire ends before the buses, at its modulation box (1 = yes)",
          rowsN.length === 2 && rowsN[0].attrs.x2 < rowsN[1].attrs.x2 ? 1 : 0, 1, 0);
}
srcs[2] = source(2, {on: true, playing: true, channels: 2, applied_db: -20});
deliver(stateMsg(stream("output", 2), srcs));
// The FRA stimulus (row 12) may be left with no output: the FRA's external mode, its Stepped sine playing nothing
// (framework_plan.md, Sections 176.8 to 176.10). Unticking its last output sends the mask 0, refused by nothing.
n0 = sent.length;
junc(12, 0).checked = false;
fire(junc(12, 0), "change");
m = sent[sent.length - 1];
check("unticking the FRA stimulus's last output: fra_outputs with mask 0, no refusal (1 = yes)",
      sent.length === n0 + 1 && m.type === "fra_outputs" && m.mask === 0 &&
      elements["diag-refusals"].textContent === "" ? 1 : 0, 1, 0);
// The page's own refusal, here a refused Add (rowsReply), on the refusals line, not on the line of what plays.
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: false, message: "no free source slot"}));
check("the page's refusal on the refusals line, not on the line of what plays (1 = yes)",
      elements["diag-refusals"].textContent === "No free source slot." &&
      elements["diag-refusals"].title === elements["diag-refusals"].textContent &&
      elements["diag-playing"].textContent === "Playing: Source 3, Source 5." ? 1 : 0, 1, 0);
// GEN-3: the page's own refusal goes at the next action on the page, a press of the pointer or of a key anywhere.
(docListeners.pointerdown || []).forEach(fn => fn({type: "pointerdown"}));
check("a pointer pressed anywhere on the page clears the page's refusal, the line keeps its place (1 = yes)",
      elements["diag-refusals"].textContent === "" && !elements["diag-refusals"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: false, message: "no free source slot"}));
(docListeners.keydown || []).forEach(fn => fn({key: "Tab", defaultPrevented: false}));
check("a key pressed clears it too (1 = yes)", elements["diag-refusals"].textContent === "" ? 1 : 0, 1, 0);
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
const isSettings = e => e.tagName === "BUTTON" && /^(Settings|FRA page)/.test(e.textContent);  // not remove, not a box
const buttons = all.filter(isSettings);
check("one Settings button per row (the FRA row's opens the FRA page)", buttons.length, 13, 0);
fire(buttons[3], "click");
check("Settings of source 3: the dialog opens, titled Source 3 (1 = yes)",
      elements["src-dialog"].open && elements["d-title"].textContent === "Source 3" ? 1 : 0, 1, 0);
check("the dialog is not modal (1 = opened with show)", elements["src-dialog"].modal ? 0 : 1, 1, 0);
check("the dialog floats right of the diagram, level with the block (left, top in px)",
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
const table = innerHtmlOf(elements["pv-table"]);
check("the readout table has a column per output, headed Output 1 and Output 2 (GEN-23), and the rms of output 1 (1 = yes)",
      table.includes(">Output 1<") && table.includes(">Output 2<") && table.includes("-20.00") ? 1 : 0, 1, 0);
check("the time plot's line says triggered (1 = yes)", elements["pt-info"].textContent === "triggered" ? 1 : 0, 1, 0);
check(`the spectrum's line gives points, bin and ENBW (1 = yes; "${elements["pf-info"].textContent}")`,
      /^8192 points \u00b7 bin 5\.859 Hz \u00b7 ENBW 15\.42 Hz \u00b7 FFT frames averaged +\d+$/.test(elements["pf-info"].textContent) ?
      1 : 0, 1, 0);  // the count last, in its box (ui_audit.md, REN-5)
{
    // GEN-15, GEN-16: the data stop (the connection lost): the table keeps its rows and columns with "-" in every
    // cell, and the headings drop "triggered" and the bin width, which described the last data
    const rowsOfTable = h => (h.match(/<tr>/g) || []).length;
    const numCells = h => [...h.matchAll(/<td class="num">([^<]*)<\/td>/g)].map(m => m[1]);
    run("ws").readyState = 3;
    run("checkStale()");
    const st = innerHtmlOf(elements["pv-table"]);
    check(`GEN-15: stale, the table keeps its rows (rows; ${rowsOfTable(table)} before)`, rowsOfTable(st), rowsOfTable(table), 0);
    check("GEN-15: and its columns, every cell '-' (1 = yes)",
          numCells(st).length === numCells(table).length && numCells(st).every(t => t === "-") &&
          st.includes(">Output 1<") && st.includes(">Output 2<") ? 1 : 0, 1, 0);
    check(`GEN-16: the time plot's heading drops "triggered" ("${elements["pt-info"].textContent}"; 1 = empty)`,
          elements["pt-info"].textContent === "" ? 1 : 0, 1, 0);
    check(`GEN-16: the spectrum's heading drops the bin width ("${elements["pf-info"].textContent}"; 1 = empty)`,
          elements["pf-info"].textContent === "" && elements["pf-info"].title === "" ? 1 : 0, 1, 0);
    check("the note says since when (1 = yes)", /^no data since \d\d:\d\d:\d\d: the gateway is not reachable$/
          .test(elements["pv-meas-note"].textContent) ? 1 : 0, 1, 0);
    run("ws").readyState = 1;
    run("checkStale()");
    deliver(JSON.stringify({type: "out_readout", seconds: 0.5, triggered: true, segments: 8, missed_frames: 0,
        bin_hz: 48000 / 8192, enbw_bins: 2.0, channels: [{rms_dbfs: -20.0, peak: 0.1, crest: Math.SQRT2, mean: 0,
        freq_hz: 1000, tone_hz: 1000, tone_dbfs: -20}, {rms_dbfs: -30.0, peak: 0.12, crest: 3.8, mean: 0.0001,
        freq_hz: null, tone_hz: 2400, tone_dbfs: -61}]}));
    check("data again: the values and the headings back (1 = yes)",
          innerHtmlOf(elements["pv-table"]) === table && elements["pt-info"].textContent === "triggered" ? 1 : 0, 1, 0);
}
elements["pv-trig"].value = "free";
fire(elements["pv-trig"], "change");
m = last("preview");
check("free running: preview message with trigger free (1 = yes)", m.trigger === "free" ? 1 : 0, 1, 0);
check("free running: the trigger level and its label hidden (1 = yes)",
      elements["pv-level"].hidden && labels.filter(l => l.htmlFor === "pv-level").every(l => l.hidden) ? 1 : 0, 1, 0);
check("the preview box's summary states free running (1 = yes)",
      elements["pv-sum"].textContent.includes("free running") ? 1 : 0, 1, 0);
check(`the summary names the window as the list does, 'Blackman-Harris, 7 terms' (MAIN-19; "${elements["pv-sum"].textContent}")`,
      elements["pv-sum"].textContent.includes("; FFT 8192 points, Blackman-Harris, 7 terms, ENBW 15.42 Hz; ") ? 1 : 0, 1, 0);
// The FFT length and window in their dialog (fftdialog.js; interfaces.md, Section 8.7): 48 kHz output, 8192 points,
// Blackman-Harris with 7 terms (ENBW 2.6319 bins), the preview's fixed overlap of one half.
check(`the length button reads "8192 points" ("${elements["pv-nfft-pick"].textContent}")`,
      elements["pv-nfft-pick"].textContent === "8192 points" ? 1 : 0, 1, 0);
check(`the window button reads the window's name ("${elements["pv-window-pick"].textContent}")`,
      elements["pv-window-pick"].textContent === "Blackman-Harris, 7 terms" ? 1 : 0, 1, 0);
check(`the line under them: bin and ENBW ("${elements["pv-res"].textContent}")`,
      elements["pv-res"].textContent === "bin 5.859 Hz \u00b7 ENBW 15.42 Hz" ? 1 : 0, 1, 0);
fire(elements["pv-nfft-pick"], "click");
check("the length button opens the dialog, not as a modal one (1 = yes)",
      elements["fft-dialog"].open && !elements["fft-dialog"].modal ? 1 : 0, 1, 0);
{
    const tbl = elements["fft-table"].innerHTML;
    const rows = (tbl.match(/<tr data-n=/g) || []).length;
    check("the table has a row per length the preview offers (1024 to 65536)", rows, 7, 0);
    check("the current length's row is marked (1 = yes)", /<tr data-n="8192" class="current"/.test(tbl) ? 1 : 0, 1, 0);
    check("the 65536 row: bin 0.7324 Hz, ENBW 1.928 Hz, segment 1.37 s, a new frame every 683 ms (1 = yes)",
          /<tr data-n="65536">.*?0\.7324 Hz.*?1\.928 Hz.*?1\.37 s.*?683 ms/.test(tbl) ? 1 : 0, 1, 0);
    check(`the basis line names the output's rate and the fixed overlap ("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.startsWith("At 48000 Hz (output); Blackman-Harris, 7 terms, ENBW 2.63 bins; " +
                                                       "overlap 50 % (fixed)") ? 1 : 0, 1, 0);
}
{
    const n0 = sent.length;
    run("FftDialog.pick(16384)");
    const m = last("preview");
    check("a row applies its length: the preview's settings sent with 16384 points (1 = yes)",
          sent.length === n0 + 1 && m.nfft === 16384 && elements["pv-nfft"].value === "16384" ? 1 : 0, 1, 0);
    check("the dialog stays open and marks the new length (1 = yes)",
          elements["fft-dialog"].open && /<tr data-n="16384" class="current"/.test(elements["fft-table"].innerHTML) ? 1 : 0,
          1, 0);
    check(`the button follows ("${elements["pv-nfft-pick"].textContent}")`,
          elements["pv-nfft-pick"].textContent === "16384 points" ? 1 : 0, 1, 0);
    elements["fft-window"].value = "hann";
    fire(elements["fft-window"], "change");
    const w = last("preview");
    check("the dialog's window list applies a window: sent with Hann (1 = yes)",
          w.window === "hann" && elements["pv-window"].value === "hann" ? 1 : 0, 1, 0);
    check(`the line follows: 16384 points with Hann, bin 2.930 Hz, ENBW 4.395 Hz ("${elements["pv-res"].textContent}")`,
          elements["pv-res"].textContent === "bin 2.930 Hz \u00b7 ENBW 4.395 Hz" ? 1 : 0, 1, 0);
    fire(elements["fft-close"], "click");
    check("Close shuts the dialog (1 = yes)", elements["fft-dialog"].open ? 0 : 1, 1, 0);
    // back to the settings the later checks expect
    run("FftDialog.open(PV_FFT, null)");
    run("FftDialog.pick(8192)");
    elements["fft-window"].value = "blackmanharris7";
    fire(elements["fft-window"], "change");
    fire(elements["fft-close"], "click");
}
check("the trigger choices: free running and outputs 1 and 2, before the phase choices (count of free and auto:)",
      elements["pv-trig"].options.filter(o => !/^gen:/.test(o.value)).length, 3, 0);

// ---- the tone dialog's frequency knob (knob.js; interfaces.md, Section 8.8) ----------------------------------------
{
    elements["knob-dialog"].show = function () { this.open = true; };
    elements["knob-dialog"].close = function () { this.open = false; };
    fire(buttons[0], "click");  // the tone generator's settings: the tone dialog for tone 1
    elements["t-freq"].value = "1000";
    fire(elements["t-freq-knob"], "click");
    check("the tone dialog's knob button opens the knob dialog, not as a modal one (1 = yes)",
          elements["knob-dialog"].open ? 1 : 0, 1, 0);
    check(`its title ("${elements["knob-title"].textContent}")`,
          elements["knob-title"].textContent === "Tone 1: frequency" ? 1 : 0, 1, 0);
    check(`1000 Hz at a 48 kHz output: five digits above the point, three below ("${elements["knob-digits"].textContent}")`,
          elements["knob-digits"].textContent === "01000.000" ? 1 : 0, 1, 0);
    const n0 = sent.length;
    fire(elements["knob-plus"], "click");
    const m = sent[sent.length - 1];
    check(`+: the field ("${elements["t-freq"].value}")`, elements["t-freq"].value === "1001.000" ? 1 : 0, 1, 0);
    check("+: the tone's frequency sent with 1001 Hz, marked continuous and without the phase, for tone 1 (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.freq_hz === 1001 && m.index === undefined &&
          m.continuous === true && m.phase_deg === undefined ? 1 : 0, 1, 0);
    fire(elements["knob-close"], "click");
    check("Close shuts the knob dialog (1 = open)", elements["knob-dialog"].open ? 1 : 0, 0, 0);
    (docListeners.keydown || []).forEach(fn => fn({key: "Escape", defaultPrevented: false}));
}

// ---- the output's clipping state at the limiter's symbol, with no count shown -----------------------------------------
// clipping while the output's clipped samples rose within the last 5 s, as the header's badge (header.js, HOLD_MS); a
// falling count (a counters reset) ends it at once
console.log("clipping state");
const sumOf = () => descendants(d).find(e => e.className === "block sum-block");
const limOf = () => sumOf().children.find(e => e.tagName === "SVG");
const limRed = () => limOf().classList.contains("status-error");
const limTip = () => limOf().children.find(e => e.tagName === "TITLE").textContent;
const outWith = n => Object.assign(stream("output", 2), {counters: Object.assign({}, counters, {clipped_samples: n})});
run("globalThis.__dateNow = Date.now");
run("Date.now = () => 1000000");
deliver(stateMsg(outWith(0), srcs));
check("the strip holds the sigma and the limiter's symbol only, no count (children: span, svg; 1 = yes)",
      sumOf().children.length === 2 && sumOf().children[0].className === "sum-sign" && limOf() ? 1 : 0, 1, 0);
check("no clipped samples: not clipping, the symbol in its normal colour (1 = yes)",
      !limRed() && limTip() === "Level limit on each output: not clipping" ? 1 : 0, 1, 0);
deliver(stateMsg(outWith(9), srcs));
check("the count rises: the symbol in the error colour, its tooltip and the strip's say clipping, no number (1 = yes)",
      limRed() && limTip() === "Level limit on each output: clipping" && /the output clips/.test(sumOf().title) &&
      !/\d/.test(sumOf().title.split(";")[0]) ? 1 : 0, 1, 0);
run("Date.now = () => 1004000");
deliver(stateMsg(outWith(9), srcs));
check("no rise for 4 s: still in the error colour, held 5 s (1 = yes)", limRed() ? 1 : 0, 1, 0);
run("Date.now = () => 1005500");
deliver(stateMsg(outWith(9), srcs));
check("no rise for 5.5 s: back to the normal colour, not clipping (1 = yes)",
      !limRed() && limTip() === "Level limit on each output: not clipping" ? 1 : 0, 1, 0);
run("Date.now = () => 1006000");
deliver(stateMsg(outWith(0), srcs));
check("a counters reset (the count falls): not clipping (1 = yes)", !limRed() ? 1 : 0, 1, 0);
deliver(stateMsg(outWith(3), srcs));
check("a rise after the reset: clipping again (1 = yes)", limRed() ? 1 : 0, 1, 0);
run("Date.now = () => 1007000");
deliver(stateMsg(outWith(0), srcs));
check("the counters reset 1 s after that rise, within the 5 s hold: not clipping at once (1 = yes)", !limRed() ? 1 : 0,
      1, 0);
run("Date.now = globalThis.__dateNow");

// ---- no output stream --------------------------------------------------------------------------------------------------
deliver(stateMsg(null, Array.from({length: 8}, (_, k) => source(k))));
const all2 = descendants(d);
check("no output stream: no crossings", all2.filter(e => e.className?.split(" ").includes("junction")).length, 0, 0);
check("no output stream: the sum block says so (1 = tooltip 'No output stream', the symbol greyed, not red)",
      sumOf().title === "No output stream" && limOf().classList.contains("no-output") && !limRed() &&
      limTip() === "Level limit on each output: no output stream" ? 1 : 0, 1, 0);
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
check("locked tone: its first line 'Sine, 1517.578 Hz (bin 259)', its level on the second (1 = yes)",
      run(`toneSummary(${JSON.stringify(locked)})`).join("|") === "Sine, 1517.578 Hz (bin 259)|-30.0 dBFS" ? 1 : 0, 1, 0);
check("unlocked tone: summary keeps four significant figures (1 = 'Sine, 1.52 kHz')",
      run(`toneSummary(${JSON.stringify(Object.assign({}, locked, {lock_fft_bin: false, fft_bin: null, freq_hz: 1520}))})`)[0]
          === "Sine, 1.52 kHz" ? 1 : 0, 1, 0);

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
check("the plain confirmation \"output counters reset at 12:00:00\" is not shown, its line kept (1 = empty)",
      elements["out-counters-msg"].textContent === "" && !elements["out-counters-msg"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(stateMsg(stream("output", 2), srcs)),
                                     {counters_message: "output counters: no such stream open"})));
check("the engine's refusal shows under the button, in the error colour (1 = yes)",
      elements["out-counters-msg"].textContent === "output counters: no such stream open" &&
      /status-error/.test(elements["out-counters-msg"].className) ? 1 : 0, 1, 0);
// GEN-22: the folded box's summary names its counters, not the device, its format or state (the diagram's lines)
check(`GEN-22: the Output stream box's summary ("${elements["out-sum"].textContent}") names the counts above zero ` +
      "but the packets, not the device (1 = yes)",
      elements["out-sum"].textContent === "Output stream counters: discontinuities 1" &&
      !elements["out-sum"].textContent.includes("test device") && !elements["out-sum"].textContent.includes("running") &&
      elements["out-sum"].title === elements["out-sum"].textContent ? 1 : 0, 1, 0);
{
    const quiet = JSON.parse(stateMsg(stream("output", 2), srcs));
    quiet.output.counters = Object.assign({}, counters, {discontinuities: 0, packets: 250});
    deliver(JSON.stringify(quiet));
    check(`GEN-22: with no count above zero but the packets: "${elements["out-sum"].textContent}" (1 = yes)`,
          elements["out-sum"].textContent === "Output stream counters" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign(JSON.parse(stateMsg(stream("output", 2), srcs)),
                                         {counters_message: "output counters: no such stream open"})));
}

// ---- replies under the diagram: refusals and warnings only (usability review 2.6) -----------------------------------
const rs = JSON.parse(stateMsg(stream("output", 2), srcs));
rs.tone.message = "tone set";
rs.sources[2].message = "refused: 1 to 4 tones";
rs.sources[4].message = "held at the level limit";
deliver(JSON.stringify(rs));
check("a plain confirmation is left out: the refusal alone on the refusals line (1 = 'Source 3: refused: 1 to 4 tones.')",
      elements["diag-refusals"].textContent === "Source 3: refused: 1 to 4 tones." ? 1 : 0, 1, 0);
check("the warning alone on the warnings line (1 = 'Source 5: held at the level limit.')",
      elements["diag-warnings"].textContent === "Source 5: held at the level limit." &&
      elements["diag-warnings"].title === elements["diag-warnings"].textContent ? 1 : 0, 1, 0);
check("the line of what plays carries neither (1 = 'Playing: Source 3, Source 5.')",
      elements["diag-playing"].textContent === "Playing: Source 3, Source 5." ? 1 : 0, 1, 0);
const textsR = descendants(d).filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
check("source 5's row in the caution colour, pointing at the warning; source 3's, refused, not (1 = yes)",
      /status-warning/.test(textsR[10].className) && /status-warning/.test(textsR[11].className) &&
      !/status-warning/.test(textsR[6].className) ? 1 : 0, 1, 0);
// The user's report: "Playing: Tone generator. … Tone generator: held at the level limit." on one line. The warning
// goes to a line of its own; the row's summary stays as it was, the level limit not in it.
const rsT = JSON.parse(stateMsg(stream("output", 2), Array.from({length: 8}, (_, k) => source(k)),
                                {on: true, applied_dbfs: -0.5, dbfs: 3, message: "held at the level limit"}));
deliver(JSON.stringify(rsT));
const textsT = descendants(d).filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
check("the tone held at the level limit: 'Playing: Tone generator.' alone on its line (1 = yes)",
      elements["diag-playing"].textContent === "Playing: Tone generator." ? 1 : 0, 1, 0);
check("and 'Tone generator: held at the level limit.' on the warnings line, no refusal (1 = yes)",
      elements["diag-warnings"].textContent === "Tone generator: held at the level limit." &&
      elements["diag-refusals"].textContent === "" ? 1 : 0, 1, 0);
check("the tone's row: 'Sine, 1 kHz' over the level it plays, '-0.5 dBFS', in the caution colour (1 = yes)",
      textsT[0].textContent === "Sine, 1 kHz" && textsT[1].textContent === "-0.5 dBFS" &&
      textsT.slice(0, 2).every(e => /status-warning/.test(e.className)) ? 1 : 0, 1, 0);
deliver(JSON.stringify(rs));
// ---- an empty dialog field is named, not sent (usability review 2.8) ------------------------------------------------
const nSrc = sent.filter(m => m.type === "source").length;
elements["d-level"].value = "";
fire(elements["d-level"], "change");
check("an empty level in the dialog sends nothing (count of source messages)",
      sent.filter(m => m.type === "source").length - nSrc, 0, 0);
check("and the dialog names the field (1 = yes)", /d-level|level/i.test(elements["d-msg"].textContent) ? 1 : 0, 1, 0);
elements["d-level"].value = "-20";
// ---- plan Section 126.7: the duty's ends refused with their reason; a square set by its pulse width ------------------
const kindWas = elements["d-kind"].value;
const sourceSets = () => sent.filter(m => m.type === "source").length;  // sentOf comes later
elements["d-kind"].value = "wave";
fire(elements["d-kind"], "change");
elements["d-shape"].value = "0";
elements["d-freq"].value = "1000";
for (const v of ["0", "100"]) {
    elements["d-duty"].value = v;
    const n0 = sourceSets();
    fire(elements["d-duty"], "change");
    check(`duty ${v} %: refused with its reason, nothing sent (1 = yes)`,
          sourceSets() === n0 && elements["d-msg"].textContent.includes("between 0 and 100 %") ? 1 : 0, 1, 0);
}
elements["d-duty"].value = "50";
elements["d-pwidth"].value = "10";
elements["d-punit"].value = "us";
fire(elements["d-pwidth"], "input");
check("a width of 10 us at 1000 Hz: the duty field shows 1 % and takes no typing (1 = yes)",
      elements["d-duty"].value === "1" && elements["d-duty"].disabled === true ? 1 : 0, 1, 0);
fire(elements["d-pwidth"], "change");
const pulseMsg = sent.filter(m => m.type === "source").pop();
check("  sent with its width and unit (1 = 10 us)", pulseMsg.pulse_width === 10 && pulseMsg.pulse_unit === "us" ? 1 : 0,
      1, 0);
elements["d-pwidth"].value = "2000";
const nWide = sourceSets();
fire(elements["d-pwidth"], "change");
check("2000 us at 1000 Hz, a period of 1 ms: refused, nothing sent (1 = yes)",
      sourceSets() === nWide && elements["d-msg"].textContent.includes("shorter than the period") ? 1 : 0, 1, 0);
elements["d-shape"].value = "1";
fire(elements["d-shape"], "change");
check("a triangle: the width's fields disabled, the duty typed again (1 = yes)",
      elements["d-pwidth"].disabled === true && elements["d-punit"].disabled === true &&
      elements["d-duty"].disabled === false ? 1 : 0, 1, 0);
elements["d-pwidth"].value = "";
elements["d-shape"].value = "0";
fire(elements["d-shape"], "change");
elements["d-kind"].value = kindWas;
fire(elements["d-kind"], "change");
// ---- the FRA beside the tone and the sources (Section 8.5) --------------------------------------------------------------
// Rows: 0 tone 1, 1 to 8 the sources, 9 to 11 tones 2 to 4, 12 the FRA stimulus.
const fraState = JSON.parse(stateMsg(stream("output", 2), srcs));
fraState.fra_phase = "measuring";
fraState.tones = [{on: false, freq_hz: 2000, dbfs: -20, channels: 0xFFFFFFFF, applied_dbfs: null, message: ""},
                  {on: false, freq_hz: 3000, dbfs: -20, channels: 0xFFFFFFFF, applied_dbfs: null, message: ""},
                  {on: false, freq_hz: 4000, dbfs: -20, channels: 0xFFFFFFFF, applied_dbfs: null, message: ""}];
fraState.fra_out = {outputs: 1, playing: true, shared: {"1": ["source 5"]}};  // source 5 plays on every output
deliver(JSON.stringify(fraState));
const allF = descendants(d);
const onF = allF.filter(e => e.tagName === "INPUT" && e.type === "checkbox" && !e.className?.split(" ").includes("junction"));
const juncF = allF.filter(e => e.className?.split(" ").includes("junction"));
check("the FRA row's On box shows the measurement playing and cannot be switched (1 = yes)",
      onF[12].checked && onF[12].disabled ? 1 : 0, 1, 0);
check("the sources' On boxes stay usable during the measurement (1 = yes)", !onF[1].disabled && !onF[3].disabled ? 1 : 0, 1, 0);
check("the FRA row is routed to output 1 only (1 = yes)", juncF[24].checked && !juncF[25].checked ? 1 : 0, 1, 0);
check("the active FRA route is highlighted", juncF[24].className.includes("playing") &&
      !juncF[25].className.includes("playing") ? 1 : 0, 1, 0);
const textsF = allF.filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
check("while the measurement plays, source 5's row, which shares output 1, in the caution colour, its summary as " +
      "before (1 = yes)", lineOf(textsF, 5).join("|") === "Pink noise|-30.0 dBFS" &&
      /status-warning/.test(textsF[10].className) ? 1 : 0, 1, 0);
check("the FRA row reads 'Measuring', in the caution colour (1 = yes)",
      lineOf(textsF, 12).join("|") === "Measuring|" && /status-warning/.test(textsF[24].className) ? 1 : 0, 1, 0);
// The user's decision (ui_audit.md, the FRA shown as running): no FRA text on this page, the FRA page has it; the
// rows' caution colour alone marks the sharing ("Playing:" may name the diagram's own FRA stimulus row).
check("the lines under the diagram carry no text of the FRA's sharing while the measurement plays (1 = yes)",
      !/shared|Other sources|driven output|response contains/.test(diagLines.map(e => e.textContent).join(" ")) &&
      elements["diag-warnings"].textContent === "" ? 1 : 0, 1, 0);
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
check("tone 2's row shows its phase of 90 degrees after its level, on its second line (1 = '-20.0 dBFS, 90°')",
      lineOf(descendants(d).filter(e => typeof e.className === "string" && e.className.startsWith("small block-text")),
             9)[1] === "-20.0 dBFS, 90°" ? 1 : 0, 1, 0);
const btnsF = descendants(d).filter(isSettings);
fire(btnsF[9], "click");  // tone 2's Settings
elements["t-phase"].value = "45";
nF = sent.length;
fire(elements["t-phase"], "change");
mF = sent[sent.length - 1];
check("tone 2's dialog sends its phase with its number (1 = yes)",
      sent.length === nF + 1 && mF.type === "tone" && mF.index === 1 && mF.phase_deg === 45 ? 1 : 0, 1, 0);
// After the measurement the gateway still lists source 5 on output 1 (fra_out.shared follows what plays, whatever the
// FRA's phase): the rows say nothing of the FRA while it does not play (the user's report, ui_audit.md).
fraState.fra_phase = "complete";
fraState.fra_out = {outputs: 1, playing: false, shared: {"1": ["source 5"]}};
deliver(JSON.stringify(fraState));
const textsC = descendants(d).filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
check("after the measurement, the lines say what plays and have no FRA note and no warning (1 = yes)",
      /Playing|Nothing plays/.test(elements["diag-playing"].textContent) && elements["diag-warnings"].textContent === "" &&
      !/Other sources|driven output|response contains/.test(diagLines.map(e => e.textContent).join(" ")) ? 1 : 0, 1, 0);
check("after the measurement, source 5's block has no FRA text and no caution colour (1 = yes)",
      !/FRA/.test(lineOf(textsC, 5).join(" ")) && !/status-warning/.test(textsC[10].className) ? 1 : 0, 1, 0);
check("after the measurement, the FRA row reads 'Idle' and has no caution colour (1 = yes)",
      lineOf(textsC, 12).join("|") === "Idle|" && !/status-warning/.test(textsC[24].className) ? 1 : 0, 1, 0);
// No measurement at all (phase idle) and the tone generator on output 1, the FRA's default output.
fraState.fra_phase = "idle";
fraState.tone = Object.assign({}, fraState.tone, {on: true, channels: 1});
fraState.fra_out = {outputs: 1, playing: false, shared: {"1": ["tone 1", "source 5"]}};
deliver(JSON.stringify(fraState));
const textsI = descendants(d).filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
check("no measurement: the tone generator's block says nothing of the FRA (1 = yes)",
      !/FRA/.test(lineOf(textsI, 0).join(" ")) && !/status-warning/.test(textsI[0].className) ? 1 : 0, 1, 0);
check("no measurement: the FRA row reads 'Idle' (1 = yes)", lineOf(textsI, 12).join("|") === "Idle|" ? 1 : 0, 1, 0);
check("no measurement: no FRA note and no warning under the diagram (1 = yes)",
      elements["diag-warnings"].textContent === "" &&
      !/Other sources|driven output|response contains/.test(diagLines.map(e => e.textContent).join(" ")) ? 1 : 0, 1, 0);
fraState.tone = Object.assign({}, fraState.tone, {on: false, channels: 0xFFFFFFFF});
fraState.fra_out = {outputs: 1, playing: false, shared: {"1": ["source 5"]}};
deliver(JSON.stringify(fraState));

// ---- physical units (interfaces.md, Section 22.6) ----------------------------------------------------------------------
// A stand-in calibration: output 1 has K = 2 V/FS, output 2 none. A sine of peak a FS on output 1 is 2a/sqrt 2 V rms,
// so a level in dBFS reads 20 log10(2/sqrt 2) = 3.0103 dB more in dBV and 2.2185 dB more again in dBu (plan, Eq. 76).
console.log("physical units");
const DBV1 = 20 * Math.log10(2 / Math.SQRT2), DBU = -20 * Math.log10(Math.sqrt(0.6));
const calOut = (k1, k2, volumeOk = true) => ({name: "bench", note: "", f_cal_hz: 1000, files: [], inputs: [],
    outputs: [{channel: 0, k_v_per_fs: k1, date: null}, {channel: 1, k_v_per_fs: k2, date: null}],
    compensation: {on: false, tolerance_db: 0.1, loaded: []}, volume_ok: volumeOk,
    volume_message: volumeOk ? "" : "Windows' output volume differs from the calibration's", message: "", reading: null});
// Source 1 a square on output 1, source 2 pink noise on both outputs, source 3 a square on output 2, source 4 DC 0.25 FS
// on output 1; the tone on both outputs.
const srcU = Array.from({length: 8}, (_, k) => source(k));
srcU[0] = source(0, {on: true, playing: true, channels: 1});
srcU[1] = source(1, {kind: "pink", level_db: -30, on: true, playing: true, channels: 0xFFFFFFFF});
srcU[2] = source(2, {channels: 2});
srcU[3] = source(3, {kind: "dc", value: 0.25, channels: 1});
// Sources 5 to 8, off, on output 1: a triangle of symmetry 30 %, a pulse of duty 10 %, a sawtooth at -80 dBFS and a
// maximum-length sequence, for the rms beside their peak.
srcU[4] = source(4, {sub: 1, duty: 0.3, channels: 1});
srcU[5] = source(5, {sub: 0, duty: 0.1, channels: 1});
srcU[6] = source(6, {sub: 2, level_db: -80, channels: 1});
srcU[7] = source(7, {kind: "mls", channels: 1});
const unitState = (k1, k2, over) => JSON.stringify(Object.assign(JSON.parse(stateMsg(stream("output", 2), srcU,
    {on: true, dbfs: -20})), {calibration: calOut(k1, k2)}, over || {}));
// Each row's two summary lines: lines [what, how much], their texts joined by ", " as textContent (the one line the
// rows had before the second line, less the warnings), and the class of the first.
const blockTexts = () => {
    const t = descendants(d).filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
    return Array.from({length: Math.floor(t.length / 2)}, (_, k) => {
        const lines = [t[2 * k].textContent, t[2 * k + 1].textContent];
        return {lines, textContent: lines.filter(x => x).join(", "), className: t[2 * k].className};
    });
};
const sentOf = type => sent.filter(x => x.type === type).length;
const choose = sys => { elements.units.value = sys; fire(elements.units, "change"); };
deliver(unitState(2, null));
check("with output 1's factor the Units list offers full scale, dBV and dBu (count)", elements.units.options.length, 3, 0);
check("full scale stays the default: the list on fs and source 1 in dBFS (1 = yes)",
      elements.units.value === "fs" && blockTexts()[1].textContent === "Square, 1 kHz, -20.0 dBFS" ? 1 : 0, 1, 0);
let nSent = sentOf("source") + sentOf("tone");
choose("dbv");
check("choosing dBV sends nothing: the levels played stay (messages)", sentOf("source") + sentOf("tone") - nSent, 0, 0);
check("the choice is kept for this page (1 = 'dbv' under scm-ui:/generator:units)",
      run("localStorage").getItem("scm-ui:/generator:units") === "dbv" ? 1 : 0, 1, 0);
let bt = blockTexts();
check("source 1, a square of duty 50 % at -20 dBFS on output 1: 'Square, 1 kHz' over '-17.0 dBV, 400 mV p-p, " +
      "200 mV rms' (1 = yes)", bt[1].lines.join("|") === "Square, 1 kHz|-17.0 dBV, 400 mV p-p, 200 mV rms" ? 1 : 0, 1, 0);
// The rms beside the peak in a block's line, read back from its text: K a times the wave's rms per unit peak.
const peakRmsOf = t => {
    const m = /, ([\d.]+) (µV|mV|V) (?:peak|p-p), ([\d.]+) (µV|mV|V) rms$/.exec(t);
    const s = {"µV": 1e-6, mV: 1e-3, V: 1}, f = m ? [parseFloat(m[1]) * s[m[2]], parseFloat(m[3]) * s[m[4]]] : [NaN, NaN];
    return {peak: f[0], rms: f[1], text: t};
};
let pr = peakRmsOf(bt[5].textContent);
check("source 5, triangle of symmetry 30 %: its line's rms (V), 2 x 0.1 / sqrt 3 to four figures", pr.rms,
      0.2 / Math.sqrt(3), 5e-5);
check("and its text reads 'Triangle, 1 kHz, -17.0 dBV, 200 mV peak, 115.5 mV rms' (1 = yes)",
      pr.text === "Triangle, 1 kHz, -17.0 dBV, 200 mV peak, 115.5 mV rms" ? 1 : 0, 1, 0);
pr = peakRmsOf(bt[6].textContent);
check("source 6, pulse of duty 10 %: its line's rms (V), 2 x 0.1 x 2 sqrt(0.1 x 0.9) = 0.12", pr.rms, 0.12, 5e-5);
check("and its line gives the peak to peak, 2 K a = 0.4 V, not K a (V)", / p-p, /.test(pr.text) ? pr.peak : NaN, 0.4, 0);
pr = peakRmsOf(bt[7].textContent);
check("source 7, sawtooth at -80 dBFS: '200 µV peak, 115.5 µV rms', with the micro prefix (1 = yes)",
      pr.text === "Sawtooth, 1 kHz, -77.0 dBV, 200 µV peak, 115.5 µV rms" ? 1 : 0, 1, 0);
check("its rms (V), 2 x 1e-4 / sqrt 3", pr.rms, 2e-4 / Math.sqrt(3), 5e-8);
pr = peakRmsOf(bt[8].textContent);
check("source 8, maximum-length sequence: rms equal to its peak, 200 mV (V)", pr.rms, 0.2, 0);
check("and its text reads 'Maximum-length sequence, order 16, -17.0 dBV, 200 mV peak, 200 mV rms' (1 = yes)",
      pr.text === "Maximum-length sequence, order 16, -17.0 dBV, 200 mV peak, 200 mV rms" ? 1 : 0, 1, 0);
check("tone 1, -20 dBFS, converts with output 1: '-17.0 dBV, 141.4 mV rms' (1 = yes)",
      bt[0].textContent.startsWith("Sine, 1 kHz, -17.0 dBV, 141.4 mV rms") ? 1 : 0, 1, 0);
check("source 2 on both outputs: its row in the caution colour, the warning not in its summary (1 = yes)",
      bt[2].lines.join("|") === "Pink noise|-27.0 dBV, 44.72 mV rms" && bt[2].className.includes("status-warning") ?
      1 : 0, 1, 0);
// the tone generator and tones 2 to 4 play on both outputs too (the full mask): one warning, the rows named in their
// order
check(`and the warnings line says once that output 2 has no factor, naming the rows ('${
      elements["diag-warnings"].textContent}', 1 = yes)`, elements["diag-warnings"].textContent ===
      "Tone generator, Source 2, Tone 2, Tone 3, Tone 4: output 2 has no factor." ? 1 : 0, 1, 0);
check("source 3 on output 2, which has no factor, stays in dBFS without a note (1 = yes)",
      bt[3].textContent === "Square, 1 kHz, -20.0 dBFS" && !bt[3].className.includes("status-warning") ? 1 : 0, 1, 0);
check("source 4, DC 0.25 FS on output 1, reads K x 0.25 = 500 mV (1 = yes)", bt[4].textContent === "DC, 500 mV" ? 1 : 0, 1, 0);
check("the bubble beside Units names output 2 as without a factor (1 = yes)",
      /Output 2 has no calibration factor/.test(elements["units-about"].textContent) ? 1 : 0, 1, 0);

// The source dialog of source 1 in dBV, then in dBu: the field shows the level, its limits are converted, what it sends
// stays in dBFS.
const btnU = descendants(d).filter(isSettings);
fire(btnU[1], "click");
check("source 1's level field in dBV: -20 dBFS + 3.0103 dB (shown to 0.01 dB)", parseFloat(elements["d-level"].value),
      -20 + DBV1, 0.005);
check("its label reads 'Level (dBV)' and its step is any (1 = yes)",
      elements["d-level-lab"].textContent === "Level (dBV)" && elements["d-level"].step === "any" ? 1 : 0, 1, 0);
check("its maximum, 0 dBFS in dBV rounded up to 0.01 dB", parseFloat(elements["d-level"].max), 3.02, 0);
check("the square's peak to peak beside it, 2 x 2 x 0.1 FS (V)", parseFloat(elements["d-volts"].value), 0.4, 1e-12);
check("that field shown, labelled 'Peak to peak (V)', maximum 2 K = 4 V (1 = yes)",
      !elements["d-volts"].hidden && elements["d-volts-lab"].textContent === "Peak to peak (V)" &&
      elements["d-volts"].max === "4" ? 1 : 0, 1, 0);
check("the dialog's units icon shown, its bubble naming output 1 and K (1 = yes)",
      !elements["d-units-i"].hidden && /output 1, the first this source plays on.*K = 2 V\/FS/.test(
          elements["d-units"].textContent) && elements["d-units-warn"].hidden ? 1 : 0, 1, 0);
// The rms below the peak in the dialog follows its own shape, duty and level fields.
const vrms = () => {
    const m = /^([\d.]+) (µV|mV|V)$/.exec(elements["d-vrms"].textContent);
    return m ? parseFloat(m[1]) * {"µV": 1e-6, mV: 1e-3, V: 1}[m[2]] : NaN;
};
check("the square's rms below its peak, shown with its label, '200 mV' (1 = yes)",
      !elements["d-vrms"].hidden && !elements["d-vrms-lab"].hidden && elements["d-vrms"].textContent === "200 mV" ? 1 : 0,
      1, 0);
elements["d-duty"].value = "10";
fire(elements["d-duty"], "change");
check("duty typed as 10 %: the rms (V), 2 x 0.1 x 2 sqrt(0.1 x 0.9)", vrms(), 0.12, 5e-5);
elements["d-shape"].value = "1";
fire(elements["d-shape"], "change");
check("shape changed to a triangle: the rms (V), 2 x 0.1 / sqrt 3, the symmetry of 10 % not counting", vrms(),
      0.2 / Math.sqrt(3), 5e-5);
check("and the field turns into its peak, 'Peak (V)', 0.2 V (V)", elements["d-volts-lab"].textContent === "Peak (V)" ?
      parseFloat(elements["d-volts"].value) : NaN, 0.2, 1e-12);
elements["d-shape"].value = "2";
fire(elements["d-shape"], "change");
check("a sawtooth: the rms (V), 2 x 0.1 / sqrt 3", vrms(), 0.2 / Math.sqrt(3), 5e-5);
elements["d-shape"].value = "0";
fire(elements["d-shape"], "change");
elements["d-duty"].value = "50";
fire(elements["d-duty"], "change");
check("back to a square of duty 50 %: the rms (V), half the peak to peak, 0.2", vrms(), 0.2, 0);
check("and the field gives the peak to peak again, 0.4 V (V)", elements["d-volts-lab"].textContent === "Peak to peak (V)" ?
      parseFloat(elements["d-volts"].value) : NaN, 0.4, 1e-12);
nSent = sentOf("source");
choose("dbu");
check("dBu: the field shows -20 + 3.0103 + 2.2185 dB without sending (1 = no message)",
      sentOf("source") === nSent ? 1 : 0, 1, 0);
check("dBu: the level shown", parseFloat(elements["d-level"].value), -20 + DBV1 + DBU, 0.005);
check("dBu: the maximum, 5.2288 dB rounded up", parseFloat(elements["d-level"].max), 5.23, 0);
elements["d-level"].value = "0";
fire(elements["d-level"], "change");
check("0 dBu typed sends -(3.0103 + 2.2185) dBFS", last("source").level_db, -(DBV1 + DBU), 1e-9);
check("and the peak to peak beside it follows: 2 x 2 x 10^(-5.2288/20) V", parseFloat(elements["d-volts"].value),
      4 * 10 ** (-(DBV1 + DBU) / 20), 5e-4);
elements["d-volts"].value = "1";
fire(elements["d-volts"], "change");
check("a peak to peak of 1 V typed sends 20 log10(1/(2 K)) = 20 log10(1/4) dBFS", last("source").level_db,
      20 * Math.log10(0.25), 1e-9);
check("and the level field shows it in dBu", parseFloat(elements["d-level"].value), 20 * Math.log10(0.25) + DBV1 + DBU, 0.005);
elements["d-volts"].value = "0.0035";
fire(elements["d-volts"], "change");
check("a peak to peak of 0.0035 V typed sends 20 log10(0.0035/4) dBFS", last("source").level_db,
      20 * Math.log10(0.0035 / 4), 1e-9);
check("the field keeps plain V, '0.0035', while the rms below reads '1.75 mV', half of it for a square (1 = yes)",
      elements["d-volts"].value === "0.0035" && elements["d-vrms"].textContent === "1.75 mV" ? 1 : 0, 1, 0);
elements["d-level"].value = elements["d-level"].max;
fire(elements["d-level"], "change");
check("the field's maximum typed sends full scale, not the 0.0012 dB above it that its rounding holds",
      last("source").level_db, 0, 0);
deliver(unitState(2, null));  // the gateway's state again: source 1 at -20 dBFS
elements["d-freq"].value = "1500";
fire(elements["d-freq"], "change");
check("an unchanged level, shown rounded in dBu, is sent back as the exact dBFS", last("source").level_db, -20, 0);
// A level typed and not yet sent when a new calibration arrives keeps the level it was typed as, shown in the new K.
elements["d-level"].value = "-10";
fire(elements["d-level"], "input");  // typed: the field is edited
deliver(unitState(4, null));
check("-10 dBu typed at K = 2, shown again at K = 4: -10 + 20 log10(4/2) dB", parseFloat(elements["d-level"].value),
      -10 + 20 * Math.log10(2), 0.005);
fire(elements["d-level"], "change");
check("and sent as the dBFS it was typed as, -10 - 5.2288", last("source").level_db, -10 - DBV1 - DBU, 1e-9);
deliver(unitState(2, null));
nSent = sentOf("source");
choose("fs");
check("back in full scale: '-20' with the page's limits, max 0 and any step, nothing sent (1 = yes)",
      elements["d-level"].value === "-20" && elements["d-level"].max === "0" && elements["d-level"].step === "any" &&
      elements["d-volts"].hidden && elements["d-units-i"].hidden && sentOf("source") === nSent ? 1 : 0, 1, 0);
check("in full scale no rms row: the square's level stays a peak in dBFS (1 = rms and its label hidden)",
      elements["d-vrms"].hidden && elements["d-vrms-lab"].hidden ? 1 : 0, 1, 0);
choose("dbv");
fire(btnU[3], "click");
check("source 3, on output 2 without a factor: its level stays in dBFS and its bubble says why (1 = yes)",
      elements["d-level"].value === "-20" && elements["d-level-lab"].textContent === "Peak level (dBFS)" &&
      !elements["d-units-i"].hidden && /has no calibration factor/.test(elements["d-units"].textContent) ? 1 : 0, 1, 0);
// the source dialog's level knob, in dBFS (knob.js; interfaces.md, Section 8.8)
{
    run("globalThis.__setTimeout = setTimeout; setTimeout = f => { f(); return 1; }");
    fire(elements["d-level-knob"], "click");
    check(`source 3's level knob: unit dBFS, digits "−020.00" ("${elements["knob-unit"].textContent}", "${elements["knob-digits"].textContent}")`,
          elements["knob-unit"].textContent === "dBFS" && elements["knob-digits"].textContent === "−020.00" ? 1 : 0, 1, 0);
    const n0 = sentOf("source");
    fire(elements["knob-plus"], "click");
    check("+: source 3's settings sent with -19 dB (1 = yes)",
          sentOf("source") === n0 + 1 && last("source").level_db === -19 ? 1 : 0, 1, 0);
    fire(elements["knob-close"], "click");
    run("setTimeout = globalThis.__setTimeout");
}
fire(btnU[4], "click");
check("source 4's DC value in V: K x 0.25 FS", parseFloat(elements["d-value"].value), 0.5, 1e-12);
check("a DC source has no rms row (1 = hidden)", elements["d-vrms"].hidden ? 1 : 0, 1, 0);
check("its limits are +-K: max 2 and min -2 (1 = yes)",
      elements["d-value"].max === "2" && elements["d-value"].min === "-2" ? 1 : 0, 1, 0);
elements["d-value"].value = "-1";
fire(elements["d-value"], "change");
check("-1 V typed sends -1/K FS", last("source").value, -0.5, 1e-12);
fire(elements["d-close"], "click");

// The tone dialog: tone 1 plays on both outputs and converts with output 1.
fire(btnU[0], "click");
check("tone 1's level in dBV", parseFloat(elements["t-level"].value), -20 + DBV1, 0.005);
check("its rms beside it, 2 x 0.1 / sqrt 2 V", parseFloat(elements["t-volts"].value), 0.2 / Math.SQRT2, 5e-5);
check("and the warning under the fields, visible, that output 2 has no factor (1 = yes)",
      !elements["t-units-warn"].hidden && elements["t-units-warn"].textContent === "Output 2 has no factor." ? 1 : 0, 1, 0);
// the tone dialog's level knobs in dBV and in volts (knob.js; interfaces.md, Section 8.8)
{
    run("globalThis.__setTimeout = setTimeout; setTimeout = f => { f(); return 1; }");
    fire(elements["t-level-knob"], "click");
    const lv0 = parseFloat(elements["t-level"].value);
    const signedDigits = (v, ints, d) => (v < 0 ? "−" : v > 0 ? "+" : " ") + Math.abs(v).toFixed(d).padStart(ints + 1 + d, "0");
    check(`the level knob in dBV: unit and digits ("${elements["knob-unit"].textContent}", "${elements["knob-digits"].textContent}")`,
          elements["knob-unit"].textContent === "dBV" && elements["knob-digits"].textContent === signedDigits(lv0, 3, 2) ? 1 : 0,
          1, 0);
    fire(elements["knob-plus"], "click");
    check(`+1 dB in dBV: the field ("${elements["t-level"].value}")`, parseFloat(elements["t-level"].value), lv0 + 1, 1e-9);
    check("  sent in dBFS, less 20 log10(2/sqrt 2) dB (dBFS)", last("tone").dbfs, lv0 + 1 - DBV1, 1e-9);
    // the Unit list: the dBV field as V rms
    check("the dBV field offers V rms in the Unit list (1 = yes)",
          elements["knob-form"].innerHTML === '<option value="0">dBV</option><option value="1">V rms</option>' ? 1 : 0, 1, 0);
    elements["knob-form"].value = "1";
    fire(elements["knob-form"], "change");
    const x0 = Number(elements["knob-digits"].textContent);
    check(`  in V rms: 10^(L/20) V, the 1 mV digit chosen ("${elements["knob-digits"].textContent}", "${elements["knob-step"].textContent}")`,
          Math.abs(x0 - 10 ** (parseFloat(elements["t-level"].value) / 20)) < 5e-7 &&
          elements["knob-step"].textContent === "Step 1 mV" ? 1 : 0, 1, 0);
    fire(elements["knob-plus"], "click");
    check("  +1 mV: sent as 20 log10(V) - 20 log10(2/sqrt 2) dBFS", last("tone").dbfs, 20 * Math.log10(x0 + 0.001) - DBV1, 1e-5);
    elements["knob-form"].value = "0";
    fire(elements["knob-form"], "change");
    fire(elements["t-volts-knob"], "click");
    check(`the volts knob: unit "V rms" ("${elements["knob-unit"].textContent}")`,
          elements["knob-unit"].textContent === "V rms" ? 1 : 0, 1, 0);
    check("the volts field offers dBV in the Unit list (1 = yes)",
          elements["knob-form"].innerHTML === '<option value="0">V rms</option><option value="1">dBV</option>' ? 1 : 0, 1, 0);
    run("Knob.choose(-6)");
    check(`  the microvolt digit ("${elements["knob-step"].textContent}")`, elements["knob-step"].textContent === "Step 1 µV" ? 1 : 0,
          1, 0);
    const v0 = parseFloat(elements["t-volts"].value), want = Math.round((v0 + 1e-6) * 1e6) / 1e6;
    fire(elements["knob-plus"], "click");
    check(`  +1 uV: the field kept to the microvolt ("${elements["t-volts"].value}")`,
          elements["t-volts"].value === want.toFixed(6) ? 1 : 0, 1, 0);
    check("  sent as 20 log10(V / (K / sqrt 2)) dBFS", last("tone").dbfs, 20 * Math.log10(want / (2 / Math.SQRT2)), 1e-9);
    check("  the dBV field written from it (dBV)", parseFloat(elements["t-level"].value),
          20 * Math.log10(want / (2 / Math.SQRT2)) + DBV1, 0.005);
    fire(elements["knob-close"], "click");
    run("setTimeout = globalThis.__setTimeout");
}
elements["t-volts"].value = "0.5";
fire(elements["t-volts"], "change");
check("0.5 V rms typed sends 20 log10(sqrt 2 x 0.5 / 2) dBFS (Eq. 77)", last("tone").dbfs,
      20 * Math.log10(Math.SQRT2 * 0.5 / 2), 1e-9);
nSent = sentOf("tone");
elements["t-volts"].value = "0";
fire(elements["t-volts"], "change");
check("0 V typed: nothing sent, the field named (1 = yes)",
      sentOf("tone") === nSent && /Level \(V rms\)/.test(elements["t-msg"].textContent) ? 1 : 0, 1, 0);
fire(elements["t-close"], "click");

// The preview: in full scale while output 2 has no factor; in V and dBV once both have one, each with its own.
const yUnit = ctx => ctx.texts[ctx.texts.length - 2];  // frame() writes the y unit, then the x unit
tctx.texts.length = 0;
deliver(frame(5, 2, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(480).map((_, i) => 0.1 * Math.sin(i / 7.6))));
check("output 2 without a factor: the time plot stays in FS (1 = yes)", yUnit(tctx) === "FS" ? 1 : 0, 1, 0);
deliver(unitState(2, 1));
check("both factors: the bubble names no output without one (1 = yes)",
      !/no calibration factor/.test(elements["units-about"].textContent) ? 1 : 0, 1, 0);
check("both factors: the warnings line says output 2 plays 20 log10(2/1) = 6.02 dB lower than the level shown (1 = yes)",
      elements["diag-warnings"].textContent ===
      "Tone generator, Source 2, Tone 2, Tone 3, Tone 4: output 2 plays 6.02 dB lower." &&
      blockTexts()[2].className.includes("status-warning") ? 1 : 0, 1, 0);
tctx.texts.length = 0; fctx.texts.length = 0;
deliver(frame(5, 2, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(480).map((_, i) => 0.1 * Math.sin(i / 7.6))));
deliver(frame(6, 2, 4097, 0, 0, 48000 / 8192, new Float32Array(2 * 4097).fill(-150)));
const autoTop = run("previewAuto").ymax;  // the automatic range drawn: ±0.1 FS on output 1 times K = 2, below 1 V
check("the time plot in mV, the prefix of its range below 1 V, and the spectrum in dBV (1 = yes)",
      autoTop < 1 && yUnit(tctx) === "mV" && yUnit(fctx) === "dBV" ? 1 : 0, 1, 0);
check("its top tick label is the range's top in mV, without decimals (1 = yes)",
      tctx.texts.includes(String(Math.round(autoTop * 1000))) ? 1 : 0, 1, 0);
check("Spectrum bottom's -100 dB below a top of 10 dBV reads '-90 dBV' (1 = yes)",
      elements["pv-bottom"].options.find(o => o.value === "-100").text === "-90 dBV" ? 1 : 0, 1, 0);
// The preview's spectrum opens from 100 Hz to half the rate and from its top down 150 dB (README, Generator page)
check(`the preview spectrum's defaults: lowest frequency ${elements["pv-fmin"].value} Hz, bottom ` +
      `${elements["pv-bottom"].value} dB (1 = 100 Hz and -150 dB)`,
      elements["pv-fmin"].value === "100" && elements["pv-bottom"].value === "-150" ? 1 : 0, 1, 0);
check("the lowest frequency offers Auto, 10, 20 and 100 Hz", elements["pv-fmin"].options.map(o => o.value).join(",") ===
      "auto,10,20,100" ? 1 : 0, 1, 0);
check("the highest frequency offers 10 kHz, 20 kHz and half the rate, half the rate first chosen",
      elements["pv-fmax"].options.map(o => o.value).join(",") === "10000,20000,half" &&
      elements["pv-fmax"].value === "half" ? 1 : 0, 1, 0);
check("Vertical range in V, ranges past 1 offered (1 = '±1 V', '±20 V' shown)",
      elements["pv-vrange"].options.find(o => o.value === "1").text === "±1 V" &&
      !elements["pv-vrange"].options.find(o => o.value === "20").hidden ? 1 : 0, 1, 0);
run("previewAuto = null");
const bV = run("previewYBounds({data: new Float32Array([-0.1, 0.1]), channels: 1, points: 2})");
check("auto range of +-0.1 FS on output 1 in V: +-0.2 V in 8 steps of 0.1", bV.ymax, 0.4, 1e-9);
deliver(JSON.stringify({type: "out_readout", seconds: 0.5, triggered: true, segments: 8, missed_frames: 0,
    bin_hz: 48000 / 8192, enbw_bins: 2.0,
    channels: [{rms_dbfs: -20.0, peak: 0.1, crest: Math.SQRT2, mean: 0.01, freq_hz: 1000, tone_hz: 1000, tone_dbfs: -20},
               {rms_dbfs: -30.0, peak: 0.12, crest: 3.8, mean: 0, freq_hz: null, tone_hz: 2400, tone_dbfs: -61}]}));
const tableV = innerHtmlOf(elements["pv-table"]);
check("readout rows in dBV and in mV, the prefix of the largest peak: 'RMS (dBV)', 'Peak (mV)', 'DC (mV)' (1 = yes)",
      tableV.includes("RMS (dBV)") && tableV.includes("Peak (mV)") && tableV.includes("DC (mV)") &&
      !tableV.includes("FS") ? 1 : 0, 1, 0);
check("output 1's rms: -20 + 3.0103 = -16.99 dBV, and output 2's with K = 1: -30 - 3.0103 = -33.01 (1 = yes)",
      tableV.includes("-16.99") && tableV.includes("-33.01") ? 1 : 0, 1, 0);
// The cells of a row of the table, in the order of the outputs.
const rowCells = (html, name) => {
    const r = new RegExp(`<tr><td>${name.replace(/[()]/g, "\\$&")}</td>(.*?)</tr>`).exec(html);
    return r ? [...r[1].matchAll(/<td class="num">([^<]*)<\/td>/g)].map(x => x[1]) : [];
};
let cells = rowCells(tableV, "Peak (mV)");
check("output 1's peak 2 x 0.1 V in mV, to four figures, '200.0'", parseFloat(cells[0]), 200, 0);
check("output 2's peak 1 x 0.12 V in the same row's mV, '120.0' (1 = yes)", cells[1] === "120.0" ? 1 : 0, 1, 0);
cells = rowCells(tableV, "DC (mV)");
check("output 1's DC 2 x 0.01 V in the peak's mV, one decimal more, '20.00' (1 = yes)",
      cells[0] === "20.00" && cells[1] === "0.00" ? 1 : 0, 1, 0);
// A small output: peaks of 3.5 mV and 1 mV, a DC of 1 µV; then the peak falls to 0.92 mV (the mV kept, as it is above
// 0.9 mV), then to 0.8 mV (the prefix moves to µV).
const readout = (p1, p2, mean) => deliver(JSON.stringify({type: "out_readout", seconds: 0.5, triggered: true,
    segments: 8, missed_frames: 0, bin_hz: 48000 / 8192, enbw_bins: 2.0,
    channels: [{rms_dbfs: -50.0, peak: p1, crest: Math.SQRT2, mean, freq_hz: 1000, tone_hz: 1000, tone_dbfs: -50},
               {rms_dbfs: -60.0, peak: p2, crest: Math.SQRT2, mean: 0, freq_hz: 1000, tone_hz: 1000, tone_dbfs: -60}]}));
readout(0.00175, 0.001, 0.0000005);
let tab = innerHtmlOf(elements["pv-table"]);
cells = rowCells(tab, "Peak (mV)");
check("peaks of 2 x 0.00175 V and 1 x 0.001 V read '3.500' and '1.000' in mV (1 = yes)",
      cells[0] === "3.500" && cells[1] === "1.000" ? 1 : 0, 1, 0);
check("a DC of 1 µV reads '0.0010' mV, against the 3.5 mV peak (1 = yes)",
      rowCells(tab, "DC (mV)")[0] === "0.0010" ? 1 : 0, 1, 0);
readout(0.00046, 0.0004, 0);
cells = rowCells(innerHtmlOf(elements["pv-table"]), "Peak (mV)");
check("a peak falling to 0.92 mV keeps mV, '0.9200' (1 = yes)", cells[0] === "0.9200" ? 1 : 0, 1, 0);
readout(0.0004, 0.0004, 0);
tab = innerHtmlOf(elements["pv-table"]);
cells = rowCells(tab, "Peak (µV)");
check("a peak falling to 0.8 mV moves to µV, '800.0' and '400.0' (1 = yes)",
      cells[0] === "800.0" && cells[1] === "400.0" && !tab.includes("Peak (mV)") ? 1 : 0, 1, 0);
elements["pv-trig"].value = "auto:0";
fire(elements["pv-trig"], "change");
check("the trigger level's limits on output 1 in V: max 2 (1 = yes, label 'Trigger level (V)')",
      elements["pv-level"].max === "2" && elements["pv-level-lab"].textContent === "Trigger level (V)" ? 1 : 0, 1, 0);
elements["pv-level"].value = "0.5";
fire(elements["pv-level"], "change");
check("a trigger level of 0.5 V on output 1 is sent as 0.25 FS", last("preview").level, 0.25, 1e-12);
elements["pv-trig"].value = "auto:1";
fire(elements["pv-trig"], "change");
check("on output 2 (K = 1) the same 0.25 FS shows as 0.25 V and is sent unchanged (1 = yes)",
      elements["pv-level"].value === "0.25" && last("preview").level === 0.25 ? 1 : 0, 1, 0);
deliver(JSON.stringify(Object.assign(JSON.parse(unitState(2, 1)), {calibration: calOut(2, 1, false)})));
check("a Windows volume unlike the calibration's: the warning shows on its reserved line, its text as title (1 = yes)",
      !elements["units-warn"].hidden && /volume/.test(elements["units-warn"].textContent) &&
      elements["units-warn"].title === elements["units-warn"].textContent ? 1 : 0, 1, 0);
check("and nothing is inserted after the Units list (GEN-21) (1 = none)", elements.units.next ? 0 : 1, 1, 0);
choose("fs");
check("full scale again: the warning's line is emptied but kept (1 = yes)",
      !elements["units-warn"].hidden && elements["units-warn"].textContent === "" ? 1 : 0, 1, 0);
tctx.texts.length = 0;
deliver(frame(5, 2, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(480)));
check("back in full scale: the plot in FS and the trigger level 0.25 FS again (1 = yes)",
      yUnit(tctx) === "FS" && elements["pv-level"].value === "0.25" ? 1 : 0, 1, 0);

// ---- SI prefixes on the preview: in V, and none in full scale -----------------------------------------------------
console.log("SI prefixes");
const vr = value => { elements["pv-vrange"].value = value; fire(elements["pv-vrange"], "change"); };
const optText = value => elements["pv-vrange"].options.find(o => o.value === value).text;
tctx.texts.length = 0;
vr("0.005");
check("full scale: the range ±0.005 FS keeps its FS, the plot's unit FS (1 = yes)",
      optText("0.005") === "±0.005 FS" && yUnit(tctx) === "FS" ? 1 : 0, 1, 0);
check("its labels in FS with the decimals the 2.5 steps need: -0.0025 and 0.0050 (1 = yes)",
      tctx.texts.includes("-0.0025") && tctx.texts.includes("0.0050") ? 1 : 0, 1, 0);
readout(0.0035, 0.001, 0);
tab = innerHtmlOf(elements["pv-table"]);
check("full scale: the readout's peak '0.0035' under 'Peak (FS)' and 'DC (FS)', no prefix (1 = yes)",
      rowCells(tab, "Peak (FS)")[0] === "0.0035" && tab.includes("DC (FS)") && !/mFS|\(mV\)|\(V\)/.test(tab) ? 1 : 0, 1, 0);
// Volts with K = 0.05 V/FS on both outputs: full scale is 50 mV.
choose("dbv");
deliver(unitState(0.05, 0.05));
vr("auto");
tctx.texts.length = 0;
deliver(frame(5, 2, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(480)));
const fsr = run("fullScale(previewUnits())");
check("silence in V: the range is full scale, the largest K rounded up (V)", run("previewAuto").ymax, fsr, 0);
check("and the plot reads it in mV: unit 'mV', labels -50, -25, 0, 25 and 50 (1 = yes)",
      fsr === 0.05 && yUnit(tctx) === "mV" && ["-50", "-25", "0", "25", "50"].every(t => tctx.texts.includes(t)) ? 1 : 0,
      1, 0);
check("Vertical range's texts with prefixes: '±5 mV', '±500 mV', '±1 V', '±20 V' (1 = yes)",
      optText("0.005") === "±5 mV" && optText("0.5") === "±500 mV" && optText("1") === "±1 V" &&
      optText("20") === "±20 V" ? 1 : 0, 1, 0);
tctx.texts.length = 0;
vr("0.005");
check("the range ±5 mV: unit 'mV', labels -5.0, -2.5, 0.0, 2.5 and 5.0 (1 = yes)",
      yUnit(tctx) === "mV" && ["-5.0", "-2.5", "0.0", "2.5", "5.0"].every(t => tctx.texts.includes(t)) ? 1 : 0, 1, 0);
check("the heading's y value reads '±5 mV' (1 = yes)", elements["pv-y-val"].textContent === "±5 mV" ? 1 : 0, 1, 0);
elements["pv-trig"].value = "auto:0";
fire(elements["pv-trig"], "change");
elements["pv-level"].value = "0.0035";
fire(elements["pv-level"], "change");
check("a trigger level of 0.0035 V typed on output 1 (K = 0.05) is sent as 0.07 FS", last("preview").level, 0.07, 1e-12);
check("its field keeps plain V, '0.0035', and the preview's summary says 'at 3.5 mV' (1 = yes)",
      elements["pv-level"].value === "0.0035" && /trigger on output 1 at 3\.5 mV;/.test(elements["pv-sum"].textContent) ?
          1 : 0, 1, 0);

// ---- the rms of the waves against the waveforms of engine/src/generator.cpp -------------------------------------------
// The page's peakRms (rms per unit peak a) against the rms of the ideal waveform as wave_value defines it, without its
// band-limiting corrections, from a million points of one cycle: the square or pulse of duty d at 2(1 - d) for the
// fraction d and -2d for the rest, the triangle from -1 to 1 over the fraction d and back, the sawtooth 2 phi - 1; and
// of a maximum-length sequence of order 10 from the Galois register of gen_add_mls (taps 10 and 7).
console.log("rms of the waves");
function idealRms(shape, d) {
    const N = 1000000;
    let ss = 0;
    for (let i = 0; i < N; i++) {
        const phi = (i + 0.5) / N;
        const v = shape === 0 ? (phi < d ? 2 * (1 - d) : -2 * d) :
            shape === 1 ? (phi < d ? -1 + 2 * phi / d : 1 - 2 * (phi - d) / (1 - d)) : 2 * phi - 1;
        ss += v * v;
    }
    return Math.sqrt(ss / N);
}
for (const [name, shape, d] of [["square, duty 50 %: 1", 0, 0.5], ["pulse, duty 10 %: 2 sqrt(0.09) = 0.6", 0, 0.1],
                                ["pulse, duty 25 %: 2 sqrt(0.1875)", 0, 0.25],
                                ["triangle, symmetry 50 %: 1/sqrt 3", 1, 0.5], ["triangle, symmetry 20 %: 1/sqrt 3", 1, 0.2],
                                ["sawtooth: 1/sqrt 3", 2, 0.5]])
    check(`rms per unit peak of the ${name}`, run(`peakRms("wave", ${shape}, ${d})`), idealRms(shape, d), 1e-6);
let reg = 1, ss = 0;
const mlsLen = 1023;
for (let i = 0; i < mlsLen; i++) {
    const bit = reg & 1, v = bit ? 1 : -1;
    ss += v * v;
    reg >>= 1;
    if (bit) reg ^= (1 << 9) | (1 << 6);
}
check("rms per unit peak of a maximum-length sequence: 1", run(`peakRms("mls", 0, 0.5)`), Math.sqrt(ss / mlsLen), 0);
check("no rms for a duty the engine refuses (100 %) or for a noise (1 = both null)",
      run(`peakRms("wave", 0, 1)`) === null && run(`peakRms("pink", 0, 0.5)`) === null ? 1 : 0, 1, 0);
// ---- the rows and their filter boxes (interfaces.md, Section 25.5) -------------------------------------------------
console.log("rows and filter boxes");
const rowsState = (rows, gen, srcOver) => {
    const s = JSON.parse(stateMsg(stream("output", 2), Array.from({length: 8}, (_, k) => source(k, (srcOver || {})[k]))));
    s.generator = Object.assign({rows, added: rows.filter(r => r !== "tone0" && r !== "fra"), filters: {},
                                 filter_messages: {}, engine_slots: []}, gen || {});
    return s;
};
for (const id of ["src-dialog", "tone-dialog"]) if (elements[id].open) elements[id].close();
deliver(JSON.stringify(rowsState(["tone0", "fra"])));
const dg = () => descendants(elements.diagram);
const rowNames = () => dg().filter(e => e.className.split(" ").includes("block-name")).map(e => e.textContent.trim());
const boxes = () => dg().filter(e => e.tagName === "BUTTON" && e.className.split(" ").includes("filter-box"));
const boxLines = k => boxes()[k].children.filter(c => c.tagName === "DIV").map(c => [c.textContent, c.className]);
// a box's curve (the svg at its right end) and the points of its line
const curveOf = k => boxes()[k].children.find(c => c.tagName === "SVG");
const pointsOf = k => curveOf(k).children[0].attrs.points;
const xyOf = k => pointsOf(k).split(" ").filter(p => p).map(p => p.split(",").map(Number));
const boxAsks = () => sent.filter(x => x.type === "genfilter" && x.action === "preview");
// a genfilter_view as the gateway answers it: the preview's grid, 600 points from 10 Hz to 0.45 fs at 48 kHz
const fGrid = Array.from({length: 600}, (_, k) => 10 * Math.pow(21600 / 10, k / 599));
const curveView = (slot, summary, mag) => ({type: "genfilter_view", slot, fs: 48000, output: true, ok: true, summary,
    sections: 2, parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, problems: [], f: fGrid, mag_db: mag,
    phase_deg: fGrid.map(() => 0), gd_ms: fGrid.map(() => 0), roots: {poles: [], zeros: [], blocks: []}});
const settingsOf = name => dg().filter(e => e.tagName === "BUTTON" && e.attrs["aria-label"] === `${name} settings`)[0];
const removeOf = name => dg().filter(e => e.className === "row-remove" && e.attrs["aria-label"] === `Remove ${name}`)[0];
check("one row at first: the tone generator, and the FRA stimulus below (1 = those two rows)",
      rowNames().join("|") === "Tone generator|FRA stimulus" ? 1 : 0, 1, 0);
check("neither has a remove button (count)", dg().filter(e => e.className === "row-remove").length, 0, 0);
check("a filter box per row (count)", boxes().length, 2, 0);
check("a slot without a filter: 'No filter', dimmed (1 = yes)",
      boxLines(0)[0][0] === "No filter" && /\bnone\b/.test(boxLines(0)[0][1]) ? 1 : 0, 1, 0);
check("the Add button is in the diagram, enabled, its reason's icon hidden (1 = yes)",
      dg().includes(elements["row-add-box"]) && !elements["row-add"].disabled && elements["row-add-full-i"].hidden ? 1 : 0,
      1, 0);
check("Add sits between the last row and the stimulus's (top px: first row at 66, + 78)",
      parseFloat(elements["row-add-box"].style.top), 66 + 78, 0);
let nR = sent.length;
fire(elements["row-add"], "click");
let mR = sent[sent.length - 1];
check("Add sends generator_rows add (1 = yes)",
      sent.length === nR + 1 && mR.type === "generator_rows" && mR.action === "add" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: true, slot: "tone1", message: ""}));
check("the reply before the state shows the row: no dialog yet (1 = yes)", elements["tone-dialog"].open ? 0 : 1, 1, 0);
deliver(JSON.stringify(rowsState(["tone0", "tone1", "fra"])));
check("the new row shown, Tone 2, between the tone generator and the stimulus (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|FRA stimulus" ? 1 : 0, 1, 0);
check("and its settings open at once, with Sine in its Kind list (1 = yes)",
      elements["tone-dialog"].open && elements["t-title"].textContent === "Tone 2" && !elements["t-kind"].hidden &&
      elements["t-kind"].value === "sine" ? 1 : 0, 1, 0);
check("an added row has a remove button, the tone generator none (count)",
      dg().filter(e => e.className === "row-remove").length, 1, 0);
check("the remove button: '×', titled 'Remove Tone 2' (SHR-18; 1 = yes)",
      (r => r && r.textContent === "×" && r.title === "Remove Tone 2")(removeOf("Tone 2")) ? 1 : 0, 1, 0);
fire(elements["row-add"], "click");
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: true, slot: "source0", message: ""}));
const filt = {source0: {blocks: [{kind: "highpass", bypass: false, type: "butterworth", order: 2, corner_hz: 20},
                                 {kind: "peaking", bypass: false, freq_hz: 1000, q: 1, gain_db: 6}],
                        summary: "high-pass 20 Hz (Butterworth, order 2); peaking 1 kHz, +6 dB, Q 1", sections: 2,
                        parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, message: "applied", loaded: true},
              tone1: {blocks: [{kind: "response", bypass: false, points: [[100, 0], [10000, -6]], taps: 255}],
                      summary: "FIR from 2 points, 255 taps", sections: 0, parallel: 0, taps: 255, delay_ms: 2.65625,
                      streaming_ok: true, message: "", loaded: false},
              fra: {blocks: [{kind: "notch", bypass: true, freq_hz: 50, q: 5}], summary: "all blocks bypassed",
                    sections: 0, parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, message: "", loaded: true}};
const nAsk0 = boxAsks().length;
deliver(JSON.stringify(rowsState(["tone0", "tone1", "source0", "fra"], {filters: filt})));
check("Add again: Source 1 shown below Tone 2, and its settings open (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|Source 1|FRA stimulus" && elements["src-dialog"].open &&
      !elements["tone-dialog"].open && elements["d-title"].textContent === "Source 1" ? 1 : 0, 1, 0);
check("Add moved below the new row (top px: 66 + 3 x 78)", parseFloat(elements["row-add-box"].style.top), 66 + 3 * 78, 0);
check("Source 1's box: the blocks in short, then the sections (1 = yes)",
      boxLines(2)[0][0] === "High-pass 20 Hz, peaking 1 kHz +6 dB" && boxLines(2)[1][0] === "2 sections" &&
      boxes()[2].title === filt.source0.summary ? 1 : 0, 1, 0);
check("Tone 2's box: 'Not loaded' first, as a warning, then its taps and delay (1 = yes)",
      boxLines(1)[0][0] === "FIR from 2 points" && boxLines(1)[1][0] === "Not loaded · 255 taps, 2.66 ms" &&
      /status-warning/.test(boxLines(1)[1][1]) && boxes()[1].title === filt.tone1.summary + " (not loaded)" ? 1 : 0, 1, 0);
check("every filter box has a title (1 = yes)", boxes().every(b => b.title !== "") ? 1 : 0, 1, 0);
check("the stimulus's box: every block bypassed, said dimmed (1 = yes)",
      boxLines(3)[0][0] === "All blocks bypassed" && /\bnone\b/.test(boxLines(3)[0][1]) && boxLines(3)[1][0] === "1 block" ?
      1 : 0, 1, 0);

// the boxes' curves (interfaces.md, Section 25.5): asked for as previews of the applied blocks, one slot at a time
console.log("filter curves in the boxes");
let asks = boxAsks().slice(nAsk0);
check("with filters applied, the boxes ask for one preview: Source 1's applied blocks (1 = yes)",
      asks.length === 1 && asks[0].slot === "source0" &&
      JSON.stringify(asks[0].blocks) === JSON.stringify(filt.source0.blocks) ? 1 : 0, 1, 0);
const hasCurve = k => boxes()[k].className.split(" ").includes("has-curve");
check("boxes with an active filter keep the curve's room, the empty and the all-bypassed ones not (1 = yes)",
      hasCurve(1) && hasCurve(2) && !hasCurve(0) && !hasCurve(3) ? 1 : 0, 1, 0);
check("Tone 2's curve is dimmed, its filter not loaded; Source 1's not (1 = yes)",
      curveOf(1).classList.contains("none") && !curveOf(2).classList.contains("none") ? 1 : 0, 1, 0);
check("no line before the answer (1 = yes)", pointsOf(2) === "" ? 1 : 0, 1, 0);
// a high-pass at 20 Hz, a +6 dB peak at 1 kHz, and one level sent as null (no output at all)
const magS = fGrid.map(f => -10 * Math.log10(1 + Math.pow(20 / f, 4)) + 6 * Math.exp(-Math.pow(Math.log2(f / 1000), 2)));
magS[300] = null;
deliver(JSON.stringify(curveView("source0", filt.source0.summary, magS)));
let xy = xyOf(2);
check(`the answer draws Source 1's curve, ${xy.length} points within 48 x 36 px (1 = more than 20, all inside)`,
      xy.length > 20 && xy.every(([x, y]) => x >= 1 && x <= 47 && y >= 1 && y <= 35) ? 1 : 0, 1, 0);
check("the null level reaches the bottom (largest y, px)", Math.max(...xy.map(p => p[1])), 35, 0.05);
check("the +6 dB peak: 1 + 34 x (12 - 6)/72 = 3.83 px from the top (smallest y, px)",
      Math.min(...xy.map(p => p[1])), 1 + 34 * 6 / 72, 0.1);
asks = boxAsks().slice(nAsk0);
check("then Tone 2's filter is asked for (1 = yes)", asks.length === 2 && asks[1].slot === "tone1" ? 1 : 0, 1, 0);
deliver(JSON.stringify(curveView("tone1", "another filter's summary", fGrid.map(() => 0))));
asks = boxAsks().slice(nAsk0);
check("an answer that is not the applied filter's is not drawn, and Tone 2 is asked for once more (1 = yes)",
      pointsOf(1) === "" && asks.length === 3 && asks[2].slot === "tone1" ? 1 : 0, 1, 0);
deliver(JSON.stringify(curveView("tone1", "another filter's summary", fGrid.map(() => 0))));
deliver(JSON.stringify(rowsState(["tone0", "tone1", "source0", "fra"], {filters: filt})));
check("after a second miss Tone 2 is left without a curve and not asked for again; a new state asks nothing (count)",
      boxAsks().length - nAsk0, 3, 0);
check("Source 1's curve stays through the new state (1 = yes)", xyOf(2).length === xy.length ? 1 : 0, 1, 0);
// the line stays 1 px inside its 48 x 36 px whatever an answer holds (generator.js, curvePoints)
const cp = run("curvePoints");
const inside = s => s.split(" ").filter(p => p).map(p => p.split(",").map(Number))
    .every(([x, y]) => Number.isFinite(x) && Number.isFinite(y) && x >= 1 && x <= 47 && y >= 1 && y <= 35);
const fBad = fGrid.slice(), mBad = magS.slice();
Object.assign(fBad, {0: 0, 5: -100, 10: NaN, 15: Infinity, 20: null, 25: "1000"});
Object.assign(mBad, {30: Infinity, 31: -Infinity, 32: NaN, 33: "x", 34: 1e308, 35: -1e308, 36: undefined});
const big = Array.from({length: 100000}, (_, k) => 1 + k), bigM = big.map(() => (Math.random() - 0.5) * 1000);
for (const [name, f, mg] of [["zero, negative, NaN, infinite and text frequencies; infinite, NaN, text and huge levels",
                              fBad, mBad],
                             ["a grid in falling order", fGrid.slice().reverse(), magS.slice().reverse()],
                             ["fewer levels than frequencies", fGrid, magS.slice(0, 100)],
                             ["100 000 random levels within +-500 dB", big, bigM]]) {
    const s = cp(f, mg);
    check(`${name}: every point inside, 1 px from the edges (1 = yes; ${s.split(" ").filter(p => p).length} points)`,
          s !== "" && inside(s) ? 1 : 0, 1, 0);
}
check("no line from one point, empty lists, equal frequencies or no lists at all (1 = yes)",
      cp([1000], [0]) === "" && cp([], []) === "" && cp([5, 5, 5], [0, 0, 0]) === "" && cp(null, null) === "" &&
      cp("f", "m") === "" ? 1 : 0, 1, 0);

fire(boxes()[2], "click");
let gm = sent.filter(x => x.type === "genfilter").pop();
check("a click on Source 1's box opens the filter editor, not modal, for slot source0, titled Filter: Source 1 (1 = yes)",
      run("GenFilter.isOpen()") && !run("GenFilter.dialog").modal && gm && gm.slot === "source0" &&
      gm.action === "preview" && gm.blocks.length === 2 &&
      descendants(run("GenFilter.dialog")).find(e => e.id === "gf-title").textContent === "Filter: Source 1" ? 1 : 0, 1, 0);
// another page applies new blocks to Source 1 while its editor is open: the box asks nothing (the editor's previews
// would replace its request), and the editor's preview of the applied blocks gives the box its curve
const filtB = JSON.parse(JSON.stringify(filt));
filtB.source0.blocks[1].gain_db = 3;
filtB.source0.summary = "high-pass 20 Hz (Butterworth, order 2); peaking 1 kHz, +3 dB, Q 1";
deliver(JSON.stringify(rowsState(["tone0", "tone1", "source0", "fra"], {filters: filtB})));
check("new blocks applied while the editor is open: the old curve goes, no box request waits (1 = yes)",
      pointsOf(2) === "" && run("GenFilter.debug().thumbBusy") === null ? 1 : 0, 1, 0);
deliver(JSON.stringify(curveView("source0", filtB.source0.summary, magS.map(v => v === null ? null : v - 3))));
check("the editor's preview of the applied blocks gives Source 1's box its curve (1 = yes)",
      xyOf(2).length > 20 ? 1 : 0, 1, 0);
deliver(JSON.stringify(rowsState(["tone0", "tone1", "source0", "fra"], {filters: filt})));
const esc = {key: "Escape", defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }};
(docListeners.keydown || []).forEach(fn => fn(esc));  // one event for every listener, as the browser has
check("Escape shuts the editor first, the source dialog stays (1 = yes)",
      !run("GenFilter.isOpen()") && elements["src-dialog"].open ? 1 : 0, 1, 0);
fire(boxes()[3], "click");
gm = sent.filter(x => x.type === "genfilter").pop();
check("the stimulus's box: slot fra (1 = yes)", gm && gm.slot === "fra" && run("GenFilter.debug().slot") === "fra" ? 1 : 0,
      1, 0);
fire(boxes()[0], "click");
gm = sent.filter(x => x.type === "genfilter").pop();
check("the tone generator's box: slot tone0 (1 = yes)", gm && gm.slot === "tone0" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "genfilter_view", slot: "tone0", fs: 48000, output: true, ok: true, summary: "no filter",
                        sections: 0, parallel: 0, taps: 0, delay_ms: 0, streaming_ok: true, problems: [], f: [],
                        mag_db: [], phase_deg: [], gd_ms: []}));
check("a genfilter_view reaches the editor (1 = yes)",
      run("GenFilter.debug().view") && run("GenFilter.debug().view").slot === "tone0" ? 1 : 0, 1, 0);
run("GenFilter").close();
// a change of kind: Sine on Source 1 moves it to a tone slot, and back
nR = sent.length;
elements["d-kind"].value = "sine";
fire(elements["d-kind"], "change");
mR = sent[sent.length - 1];
check("Sine chosen for Source 1: generator_rows convert of source0 to sine, nothing else sent (1 = yes)",
      sent.length === nR + 1 && mR.type === "generator_rows" && mR.action === "convert" && mR.slot === "source0" &&
      mR.kind === "sine" ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "generator_rows_reply", action: "convert", ok: true, from: "source0", slot: "tone2",
                        message: ""}));
check("the reply shuts the source dialog (1 = yes)", elements["src-dialog"].open ? 0 : 1, 1, 0);
deliver(JSON.stringify(rowsState(["tone0", "tone1", "tone2", "fra"])));
check("the row is Tone 3 now, in Source 1's place, and its settings open (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|Tone 3|FRA stimulus" && elements["tone-dialog"].open &&
      elements["t-title"].textContent === "Tone 3" ? 1 : 0, 1, 0);
nR = sent.length;
elements["t-kind"].value = "white";
fire(elements["t-kind"], "change");
mR = sent[sent.length - 1];
check("White noise chosen for Tone 3: convert of tone2 to white (1 = yes)",
      sent.length === nR + 1 && mR.action === "convert" && mR.slot === "tone2" && mR.kind === "white" ? 1 : 0, 1, 0);
const why = "refused: no free source slot (sources 1 to 8); remove a row first";
deliver(JSON.stringify({type: "generator_rows_reply", action: "convert", ok: false, from: "tone2", slot: "tone2",
                        message: why}));
check("a refusal: the tone dialog stays, its Kind back on Sine (1 = yes)",
      elements["tone-dialog"].open && elements["t-kind"].value === "sine" ? 1 : 0, 1, 0);
const rsR = rowsState(["tone0", "tone1", "tone2", "fra"]);
rsR.tones = [2000, 3000, 4000].map((f, k) => ({on: false, freq_hz: f, dbfs: -20, channels: 0xFFFFFFFF, applied_dbfs: null,
                                               phase_deg: 0, message: k === 1 ? why : ""}));
deliver(JSON.stringify(rsR));
check("the gateway's reason, the row's message, in the dialog's state line and on the refusals line (1 = yes)",
      elements["t-state"].textContent === `Off (${why})` && /status-error/.test(elements["t-state"].className) &&
      elements["t-state"].title === elements["t-state"].textContent &&
      elements["diag-refusals"].textContent === `Tone 3: ${why}.` ? 1 : 0, 1, 0);
fire(settingsOf("Tone generator"), "click");
check("the tone generator's dialog has no Kind list (1 = yes)",
      elements["tone-dialog"].open && elements["t-kind"].hidden && elements["t-kind-lab"].hidden ? 1 : 0, 1, 0);
nR = sent.length;
fire(removeOf("Tone 3"), "click");
mR = sent[sent.length - 1];
check("Tone 3's remove button: generator_rows remove of tone2 (1 = yes)",
      sent.length === nR + 1 && mR.type === "generator_rows" && mR.action === "remove" && mR.slot === "tone2" ? 1 : 0, 1, 0);
fire(settingsOf("Tone 3"), "click");
deliver(JSON.stringify(rowsState(["tone0", "tone1", "fra"])));
check("the row gone from the state: gone from the diagram, and its open dialog shut (1 = yes)",
      rowNames().join("|") === "Tone generator|Tone 2|FRA stimulus" && !elements["tone-dialog"].open ? 1 : 0, 1, 0);
// a slot that plays without a row of its own is shown by the gateway; every slot shown: Add disabled
const every = ["tone0", "tone1", "tone2", "tone3", ...Array.from({length: 8}, (_, k) => `source${k}`), "fra"];
deliver(JSON.stringify(rowsState(every)));
check("every tone and source slot shown: 13 rows, Add disabled, its reason's icon shown (1 = yes)",
      rowNames().length === 13 && elements["row-add"].disabled && !elements["row-add-full-i"].hidden ? 1 : 0, 1, 0);
check("the dialogs have no filter lines (1 = no t-filter, d-filter in the page)",
      !/id="(t|d)-filter/.test(html) ? 1 : 0, 1, 0);

// ---- the inputs' rows (interfaces.md, Section 25.5) -----------------------------------------------------------------
console.log("the inputs' rows");
for (const id of ["src-dialog", "tone-dialog"]) if (elements[id].open) elements[id].close();
const INPUTS = ["source6", "source7"];
const passOver = on => ({6: {kind: "pass", sub: 0, input: 0, gain_db: 0, channels: 1, on, playing: on},
                         7: {kind: "pass", sub: 0, input: 1, gain_db: 0, channels: 2}});
const inState = (rows, on, inCh) => {
    const s = rowsState(rows, {inputs: INPUTS}, passOver(on));
    if (inCh !== undefined) s.input.channels = inCh;
    return s;
};
const ROWS_IN = [...INPUTS, "tone0", "source0", "fra"];
deliver(JSON.stringify(inState(ROWS_IN, false)));
check("an input stream of two channels: Input 1 and Input 2 first, then the other rows (1 = yes)",
      rowNames().join("|") === "Input 1|Input 2|Tone generator|Source 1|FRA stimulus" ? 1 : 0, 1, 0);
check("only Source 1 has a remove button; the inputs' rows stay (count)",
      dg().filter(e => e.className === "row-remove").length, 1, 0);
const inLabels = () => dg().filter(e => e.className.split(" ").includes("in-label"));
check("a microphone symbol and number per input at the left edge, input 1 above input 2 (1 = yes)",
      inLabels().map(e => e.title + ":" + e.textContent).join("|") === "Input 1:\uE7201|Input 2:\uE7202" &&
      inLabels().every(e => e.style.left === "2px") &&
      parseFloat(inLabels()[0].style.top) < parseFloat(inLabels()[1].style.top) ? 1 : 0, 1, 0);
const rowBlocks = () => dg().filter(e => e.className?.split(" ").includes("block") && (e.children || []).some(k => k.className === "block-head"));
// the blocks start right of the inputs' labelled lines (G.inLeft)
check("the rows' blocks moved right of the inputs' lines (left edge in px)",
      parseFloat(rowBlocks()[0].style.left), 42, 0);
check("every row's block at the same left edge (1 = yes)",
      rowBlocks().every(b => b.style.left === rowBlocks()[0].style.left) ? 1 : 0, 1, 0);
const outSyms = dg().filter(e => e.className.split(" ").includes("bus-label"));
check("a speaker symbol and number per output at the top of its bus (1 = yes)",
      outSyms.map(e => e.title + ":" + e.textContent).join("|") === "Output 1:\uE7671|Output 2:\uE7672" &&
      outSyms.every(e => e.style.top === "0px") ? 1 : 0, 1, 0);
const sumBlock = dg().find(e => e.className === "block sum-block");
check("the slim sum block between the outputs' symbols and the first row (1 = yes)",
      sumBlock && parseFloat(sumBlock.style.top) + parseFloat(sumBlock.style.height) <
      parseFloat(rowBlocks()[0].style.top) && parseFloat(sumBlock.style.top) > 0 ? 1 : 0, 1, 0);
check("the sum strip: a sigma and the limiter's curve, no count; its label says the state (1 = sigma, svg, no more)",
      sumBlock.children[0].textContent === "\u03A3" && sumBlock.children[1].tagName === "SVG" &&
      sumBlock.children.length === 2 &&
      /^Sum and level limit, (not )?clipping$/.test(sumBlock.attrs["aria-label"]) ? 1 : 0, 1, 0);
// its right edge 16 px right of output 2's bus (busX(1) = 42 + 230 + 20 + 200 + 20 + 200 + 40 + 52 + 12 = 816: the
// block, the filter box and the modulation box, framework_plan.md, Section 100.11), its least width the two buses'
// spacing plus 2 x 16 px
const diagramW = parseFloat(elements.diagram.style.width);
check("the sum strip's right edge (px from the diagram's left)", diagramW - parseFloat(sumBlock.style.right), 816 + 16, 0);
check("the sum strip's least width (px)", parseFloat(sumBlock.style.minWidth), 52 + 32, 0);
const outDev = dg().find(e => e.className === "out-device");
check("the output device's name, format and volume in the strip at the top left (1 = yes)",
      outDev && outDev.style.left === "0px" && outDev.style.top === "0px" &&
      parseFloat(outDev.style.width) <= diagramW - parseFloat(sumBlock.style.right) - parseFloat(sumBlock.style.minWidth) &&
      outDev.children.length === 3 ? 1 : 0, 1, 0);
check("no block at the bottom for the output device (count)",
      dg().filter(e => (e.children || []).some(k => k.textContent === "Output device")).length, 0, 0);
const svgLines = () => dg().find(e => e.tagName === "SVG").children.filter(e => e.tagName === "LINE");
// idle: 5 rows' wires, 2 segments on each of the 2 output buses, and per input one straight line into its block
check("idle wires with nothing playing: 5 rows + 2 x 2 output segments + 2 input lines",
      svgLines().length, 5 + 4 + 2, 0);
check("no wire in the accent colour (count)", svgLines().filter(e => e.attrs.class === "wire live").length, 0, 0);
deliver(JSON.stringify(inState(ROWS_IN, true)));
// Input 1 plays on output 1: its input's line, its row's wire, and output 1's two segments
check("Input 1 playing on output 1: wires in the accent colour (input 1 + row 1 + output 2)",
      svgLines().filter(e => e.attrs.class === "wire live").length, 4, 0);
check("Input 1's crossings: output 1 ticked, output 2 not (1 = yes)",
      (() => { const j = dg().filter(e => e.className?.split(" ").includes("junction")); return j[0].checked && !j[1].checked; })() ? 1 : 0, 1, 0);
// an input's row: the diagram shows its input, so its lines say only filtered or raw, and its gain (GEN-4)
check("Input 1 reads 'Filtered' over 'Gain 0.0 dB' (1 = yes)",
      lineOf(dg().filter(e => /block-text/.test(e.className)), 0).join("|") === "Filtered|Gain 0.0 dB" ? 1 : 0, 1, 0);
let nI = sent.length;
const inOn = dg().filter(e => e.tagName === "INPUT" && e.type === "checkbox" && !e.className?.split(" ").includes("junction"))[1];
inOn.checked = true;
fire(inOn, "change");
let mI = sent[sent.length - 1];
check("Input 2's On box: source message on for number 7 (1 = yes)",
      sent.length === nI + 1 && mI.type === "source" && mI.slot === 7 && mI.on === true ? 1 : 0, 1, 0);
fire(settingsOf("Input 1"), "click");
check("Input 1's settings: the source dialog titled Input 1 (1 = yes)",
      elements["src-dialog"].open && elements["d-title"].textContent === "Input 1" ? 1 : 0, 1, 0);
check("its Kind and Input fields hidden, Signal and Gain shown (1 = yes)",
      elements["d-kind"].hidden && elements["d-kind-lab"].hidden && elements["d-input"].hidden &&
      elements["d-input-lab"].hidden && !elements["d-ring"].hidden && !elements["d-gain"].hidden ? 1 : 0, 1, 0);
nI = sent.length;
elements["d-gain"].value = "-6";
fire(elements["d-gain"], "change");
mI = sent[sent.length - 1];
check("a gain typed in Input 1's dialog: source message for number 6, kind pass, input 0, -6 dB (1 = yes)",
      sent.length === nI + 1 && mI.type === "source" && mI.slot === 6 && mI.kind === "pass" && mI.input === 0 &&
      mI.gain_db === -6 ? 1 : 0, 1, 0);
// framework_plan.md, Section 30.8: a gain limit typed in the pass-through's box is kept, not refilled from the state,
// when another field of the dialog sends the source, and Set the pass-through sends it
elements["d-plimit"].value = "6.5";
fire(elements["d-plimit"], "input");
elements["d-gain"].value = "6";
fire(elements["d-gain"], "change");
const passState = Object.assign(inState(ROWS_IN, false), {passthrough: {margin_ms: 2, latency_ms: 0,
    gain_limit_db: 0, message: "", state: "off", L: null, D: null, latency_now_ms: null, missing: 0, least: null,
    headroom_ms: null, headroom_min_ms: null, drift: null, delta_measured: false, acoustic: false}});
deliver(JSON.stringify(passState));
check(`a limit of 6.5 dB typed, the gain sent, a state with 0 dB: the field keeps "${elements["d-plimit"].value}"` +
      " (1 = 6.5)", elements["d-plimit"].value === "6.5" ? 1 : 0, 1, 0);
fire(elements["d-pset"], "click");
const mPass = last("passthrough");
check("Set the pass-through sends the typed limit (dB)", mPass ? mPass.gain_limit_db : NaN, 6.5, 0);
passState.passthrough.gain_limit_db = 6.5;
deliver(JSON.stringify(passState));
fire(settingsOf("Source 1"), "click");
check("Source 1's settings: Kind shown, the pass-through not offered in it (1 = yes)",
      !elements["d-kind"].hidden && !elements["d-kind-lab"].hidden &&
      elements["d-kind"].options.find(o => o.value === "pass").hidden ? 1 : 0, 1, 0);
elements["src-dialog"].close();
deliver(JSON.stringify(inState(ROWS_IN, false, 1)));
check("an input stream of one channel: Input 1 only, and its line alone (1 = yes)",
      rowNames().join("|") === "Input 1|Tone generator|Source 1|FRA stimulus" &&
      inLabels().map(e => e.title).join("|") === "Input 1" ? 1 : 0, 1, 0);
check("with one input the blocks keep the same left edge (px)", parseFloat(rowBlocks()[0].style.left), 42, 0);
const inOverPlay = inState(ROWS_IN, false, 1);
inOverPlay.sources[7] = Object.assign(inOverPlay.sources[7], {on: true, playing: true});
deliver(JSON.stringify(inOverPlay));
check("Input 2 playing without its channel: shown anyway, so that nothing plays unseen (1 = yes)",
      rowNames().join("|") === "Input 1|Input 2|Tone generator|Source 1|FRA stimulus" ? 1 : 0, 1, 0);
const everyIn = [...INPUTS, "tone0", "tone1", "tone2", "tone3", ...Array.from({length: 6}, (_, k) => `source${k}`), "fra"];
deliver(JSON.stringify(inState(everyIn, false)));
check("every slot not kept for an input shown (13 rows): Add disabled, its reason's icon shown (1 = yes)",
      rowNames().length === 13 && elements["row-add"].disabled && !elements["row-add-full-i"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify(inState(everyIn.filter(r => r !== "source5"), false)));
check("one source slot free: Add enabled (1 = yes)", elements["row-add"].disabled ? 0 : 1, 1, 0);

// ---- a long summary, the dialogs' state lines (ui_audit.md, GEN-4, GEN-10 to GEN-12) ---------------------------------
console.log("long summaries and the dialogs' state lines");
for (const id of ["src-dialog", "tone-dialog"]) if (elements[id].open) elements[id].close();
const srcL = Array.from({length: 8}, (_, k) => source(k));
// source 1: a square in dBV with a phase and bursts, far more than a line holds; source 3 plays and its last reply is
// a plain confirmation; source 4, a multitone, was refused
srcL[0] = source(0, {channels: 1, phase_deg: 90, burst_period: 1, burst_on: 0.1});
srcL[2] = source(2, {on: true, playing: true, channels: 1, message: "source set"});
srcL[3] = source(3, {kind: "multitone", tones: [[1000, -20], [3000, -20]], info: 2.345, channels: 1,
                     message: "refused: 1 to 4 tones"});
const stL = (tone) => JSON.stringify(Object.assign(JSON.parse(stateMsg(stream("output", 2), srcL, tone)),
                                                   {calibration: calOut(2, 2)}));
deliver(stL({on: false, message: "tone off", channels: 1}));
let btL = blockTexts();
const tL = descendants(d).filter(e => typeof e.className === "string" && e.className.startsWith("small block-text"));
check("a long summary: its first line still 'Square, 1 kHz', the level, phase and bursts alone on the second (1 = yes)",
      btL[1].lines[0] === "Square, 1 kHz" &&
      btL[1].lines[1] === "-17.0 dBV, 400 mV p-p, 200 mV rms, 90°, bursts of 0.1 s every 1 s" ? 1 : 0, 1, 0);
check("that second line, longer than the about 35 characters a line holds, keeps its full text as its title (1 = yes)",
      btL[1].lines[1].length > 35 && tL[3].title === btL[1].lines[1] ? 1 : 0, 1, 0);
// two tones of -20 dBFS each: the sum's peak -13.98 dBFS, -10.97 dBV with K = 2 V (+3.01 dB), 2 x 0.1 x 2 V =
// 400 mV peak and half that rms (Eq. 488: sqrt(2 x 0.01 / 2) / 0.2 = 0.5)
check("a multitone: 'Multitone, 2 tones' over the peak of their sum, its peak and rms (1 = yes)",
      btL[4].lines.join("|") === "Multitone, 2 tones|-11.0 dBV, 400 mV peak, 200 mV rms" ? 1 : 0, 1, 0);
fire(settingsOf("Source 3"), "click");
check("source 3's dialog: 'Playing', the plain confirmation 'source set' left out, no colour (1 = yes)",
      elements["d-state"].textContent === "Playing" && elements["d-state"].className === "small value" &&
      elements["d-state"].title === "Playing" ? 1 : 0, 1, 0);
fire(settingsOf("Source 4"), "click");
check("source 4's dialog: 'Off', its crest factor, and the refusal, in the error colour (1 = yes)",
      elements["d-state"].textContent === "Off, crest factor 2.35 (refused: 1 to 4 tones)" &&
      /status-error/.test(elements["d-state"].className) ? 1 : 0, 1, 0);
fire(settingsOf("Tone generator"), "click");
check("the tone's dialog: 'Off', the confirmation 'tone off' left out (1 = yes)",
      elements["t-state"].textContent === "Off" && !/status-/.test(elements["t-state"].className) ? 1 : 0, 1, 0);
deliver(stL({on: true, applied_dbfs: -0.5, dbfs: 3, message: "held at the level limit", channels: 1}));
check("a tone held at the level limit: 'Playing (held at the level limit)' in the caution colour (1 = yes)",
      elements["t-state"].textContent === "Playing (held at the level limit)" &&
      /status-warning/.test(elements["t-state"].className) ? 1 : 0, 1, 0);
deliver(stL({on: true, lock_fft_bin: true, fft_bin: 21, freq_hz: 984.375, channels: 1, message: "tone set"}));
check("a tone locked to a bin: 'Playing, bin 21: 984.375 Hz' (1 = yes)",
      elements["t-state"].textContent === "Playing, bin 21: 984.375 Hz" ? 1 : 0, 1, 0);
// ---- replies by origin (interfaces.md, Section 8.3; ui_audit.md, decision 4, SHR-6, MAIN-8, MAIN-10) ----------------
// A reply stored in the state shows when the state's replies name this page's connection, do not tag it (the
// gateway's own) or are absent, never when they tag it for another page or -2 (an HTTP route); a request of this
// page's that the gateway could not understand goes on the refusals line.
console.log("replies by origin");
{
    deliver(JSON.stringify({type: "page", id: 6}));
    check("the page message is taken: this page is connection 6", run("ScmReplies.page"), 6, 0);
    // In a tagging state source 4's refusal (srcL) answers page 9's request unless a case tags it otherwise, so that the
    // refusals line holds only the reply a case is about; untagged replies are the gateway's own and shown everywhere.
    const ro = (replies, over, quiet = true) => {
        const s = JSON.parse(stateMsg(stream("output", 2), srcL, {on: false, channels: 1}));
        Object.assign(s, over || {});
        if (replies !== undefined) s.replies = Object.assign(quiet ? {"sources.3.message": 9} : {}, replies);
        deliver(JSON.stringify(s));
    };
    const refusals = () => elements["diag-refusals"].textContent;
    ro({"sources.3.message": 9});
    check("source 4's refusal of page 9's request: not on the refusals line, its line kept (1 = empty)",
          refusals() === "" && !elements["diag-refusals"].hidden ? 1 : 0, 1, 0);
    ro({"sources.3.message": 6});
    check("the same refusal of this page's request: 'Source 4: refused: 1 to 4 tones.' (1 = yes)",
          refusals() === "Source 4: refused: 1 to 4 tones." ? 1 : 0, 1, 0);
    ro({}, undefined, false);
    check("a reply without a tag in a tagging state, the gateway's own: shown, as on every page (1 = yes)",
          refusals() === "Source 4: refused: 1 to 4 tones." ? 1 : 0, 1, 0);
    ro({"sources.3.message": -2});
    check("a reply tagged -2, a request over an HTTP route: not shown (1 = empty)", refusals() === "" ? 1 : 0, 1, 0);
    const xt = f => [{on: false, freq_hz: 2000, dbfs: -20, channels: 1, applied_dbfs: null, message: ""},
                     {on: false, freq_hz: 3000, dbfs: -20, channels: 1, applied_dbfs: null, message: f},
                     {on: false, freq_hz: 4000, dbfs: -20, channels: 1, applied_dbfs: null, message: ""}];
    ro({"tones.1.message": 6}, {tones: xt("refused: output queue full")});
    check("tone 3's refusal by its path tones.1.message: 'Tone 3: refused: output queue full.' (1 = yes)",
          refusals() === "Tone 3: refused: output queue full." ? 1 : 0, 1, 0);
    ro({"tones.1.message": 9}, {tones: xt("refused: output queue full")});
    check("and of page 9's request: not shown (1 = empty)", refusals() === "" ? 1 : 0, 1, 0);
    ro({"tones.1.message": 6}, {tones: xt("in use by the sweep on the Sweeps page; the change was not made")});
    check("'in use by the sweep …; the change was not made' is a refusal (1 = on the refusals line)",
          refusals() === "Tone 3: in use by the sweep on the Sweeps page; the change was not made." ? 1 : 0, 1, 0);
    // a request the gateway could not understand (SHR-6): on this page's refusals line only when it is this page's
    const REQ = "12:00:00: a source request was not understood (ValueError: invalid literal for int() with base 10: 'x')";
    ro({request_message: 6}, {request_message: REQ});
    check("this page's request not understood: on the refusals line, whose markup gives the error colour (1 = yes)",
          refusals() === REQ ? 1 : 0, 1, 0);
    ro({request_message: 9}, {request_message: REQ});
    check("page 9's request not understood: not shown here (1 = empty)", refusals() === "" ? 1 : 0, 1, 0);
    ro(undefined, {request_message: REQ});
    check("a state without replies: shown, before the rows' refusals (1 = yes)",
          refusals() === REQ + " Source 4: refused: 1 to 4 tones." ? 1 : 0, 1, 0);
    // Reset counters: the main page's reset does not show under this page's button (MAIN-8)
    ro({counters_message: 9}, {counters_message: "input counters: no such stream open"});
    check("the main page's counters refusal: not under this page's Reset counters (1 = empty)",
          elements["out-counters-msg"].textContent === "" ? 1 : 0, 1, 0);
    ro({counters_message: 6}, {counters_message: "output counters: no such stream open"});
    check("this page's counters refusal: shown (1 = yes)",
          elements["out-counters-msg"].textContent === "output counters: no such stream open" ? 1 : 0, 1, 0);
    // the source dialog's state line and the pass-through's reply
    fire(settingsOf("Source 4"), "click");
    ro({"sources.3.message": 9});
    check("source 4's dialog with page 9's refusal: 'Off, crest factor 2.35' alone, no colour (1 = yes)",
          elements["d-state"].textContent === "Off, crest factor 2.35" && !/status-/.test(elements["d-state"].className) ?
          1 : 0, 1, 0);
    ro({"sources.3.message": 6});
    check("with this page's refusal: the refusal in the error colour (1 = yes)",
          elements["d-state"].textContent === "Off, crest factor 2.35 (refused: 1 to 4 tones)" &&
          /status-error/.test(elements["d-state"].className) ? 1 : 0, 1, 0);
    const pass = message => ({passthrough: {margin_ms: 2, latency_ms: 0, gain_limit_db: 0, message, state: "off", L: null,
        D: null, latency_now_ms: null, missing: 0, least: null, headroom_ms: null, headroom_min_ms: null, drift: null,
        delta_measured: false, acoustic: false}});
    ro({"passthrough.message": 6}, pass("refused: margin not in 0 to 50 ms"));
    check("this page's pass-through refusal: under the pass-through's settings, error colour (1 = yes)",
          elements["d-pmsg"].textContent === "refused: margin not in 0 to 50 ms" &&
          /status-error/.test(elements["d-pmsg"].className) ? 1 : 0, 1, 0);
    ro({"passthrough.message": 9}, pass("refused: margin not in 0 to 50 ms"));
    check("page 9's pass-through refusal: not shown (1 = empty)", elements["d-pmsg"].textContent === "" ? 1 : 0, 1, 0);
    ro({"passthrough.message": 6}, pass("pass-through set"));
    check("this page's plain 'pass-through set': not shown (1 = empty)", elements["d-pmsg"].textContent === "" ? 1 : 0, 1, 0);
    // GEN-10: the pass-through's live numbers in boxes of fixed width, so that its line keeps its length
    const playing = over => {
        const p = pass("");
        Object.assign(p.passthrough, {state: "playing", latency_now_ms: 12.34, L: 480, headroom_ms: 2.0,
                                      headroom_min_ms: 1.5, drift: -3, missing: 0, delta_measured: true}, over || {});
        return p;
    };
    const widths = () => [...elements["d-pstate"].innerHTML.matchAll(/class="fw" style="width:(\d+)ch"/g)].map(m => m[1]);
    ro({}, playing());
    const pst = elements["d-pstate"];
    check(`GEN-10: playing, the line's text ("${pst.textContent}") (1 = yes)`,
          pst.textContent === "Latency 12.3 ms, L 480 frames, headroom 2.0 ms (least 1.5 ms), drift -3 frames, " +
          "missing 0 frames" && pst.title === pst.textContent ? 1 : 0, 1, 0);
    const w1 = widths();
    check(`GEN-10: its six numbers in fixed-width boxes (widths ${w1.join(", ")} ch) (count)`, w1.length, 6, 0);
    ro({}, playing({latency_now_ms: 105.5, L: 48000, headroom_ms: 10.25, drift: 1200, missing: 1234567}));
    check(`GEN-10: other numbers, the same boxes (widths ${widths().join(", ")} ch) (1 = the same)`,
          widths().join() === w1.join() ? 1 : 0, 1, 0);
    elements["src-dialog"].close();
    ro(undefined);
}

// GEN-11: a dialog that grows past the window's bottom moves up, at most to 8 px below its top.
fire(settingsOf("Source 1"), "click");
const dlgS = elements["src-dialog"], rectS = dlgS.getBoundingClientRect;
dlgS.getBoundingClientRect = () => ({left: 512, top: 700, right: 900, bottom: 1100, width: 388, height: 400});
fire(elements["d-bursts"], "toggle");
check("Bursts unfolded takes the dialog 100 px past a 1000 px window: it moves up to 1000 - 400 - 8 (top px)",
      parseFloat(dlgS.style.top), 1000 - 400 - 8, 0);
dlgS.getBoundingClientRect = () => ({left: 512, top: 300, right: 900, bottom: 1500, width: 388, height: 1200});
fire(elements["d-pass"], "toggle");
check("a dialog taller than the window stops 8 px below its top and scrolls (top px)", parseFloat(dlgS.style.top), 8, 0);
dlgS.getBoundingClientRect = rectS;
dlgS.close();
elements["tone-dialog"].close();

// ---- the blocks' width from their heads (ui_audit.md, GEN-5) ----------------------------------------------------------
// A stand-in font of CHAR px a character: a name takes 20 px for its On box and its characters, a button 16 px of
// border and padding and its characters, buttons 4 px apart. A head needs the block's border and padding (bw less the
// head's clientWidth, 18 px), the name, the gap of 8 px and the buttons.
console.log("the blocks' width from their heads");
let CHAR = 8;
const nameW = e => 20 + CHAR * e.textContent.trim().length;
const buttonsW = e => e.children.reduce((w, b) => w + 16 + CHAR * b.textContent.length, 0) + 4 * (e.children.length - 1);
measure = (e, prop) => {
    const cls = String(e.className).split(" ");
    if (prop === "scrollWidth" && cls.includes("block-name")) return nameW(e);
    if (prop === "offsetWidth" && cls.includes("block-buttons")) return buttonsW(e);
    if (prop === "clientWidth" && cls.includes("block-head")) return run("G.bw") - 18;
    return undefined;
};
run("var builds = 0; const buildOnce = buildDiagram; buildDiagram = function (...a) { builds++; return buildOnce(...a); }");
const heads = () => rowBlocks().map(b => {
    const head = b.children.find(k => k.className === "block-head");
    return {name: nameW(head.children[0]), buttons: buttonsW(head.children[1]), width: parseFloat(b.style.width)};
});
run("builtRows = ''");  // the same rows built again, now with a layout to measure
run("builds = 0");
deliver(JSON.stringify(rowsState(["tone0", "tone1", "source0", "fra"])));
const widest = Math.max(...heads().map(h => 18 + h.name + 8 + h.buttons));
check("the widest head, 'Tone generator' (20 + 8 x 14) beside 'Settings…' (16 + 8 x 9), needs 18 + 132 + 8 + 88 (px)",
      widest, 246, 0);
check("the blocks take that width plus 1 px for rounding (px)", heads()[0].width, 247, 0);
check("every row's block at that width (1 = yes)", heads().every(h => h.width === 247) ? 1 : 0, 1, 0);
check("the width changed from 230 px: the diagram built twice for one state, once more with the new width (builds)",
      run("builds"), 2, 0);
check("every row's head fits with its buttons: rows whose name and buttons need more than the block (count)",
      heads().filter(h => 18 + h.name + 8 + h.buttons > h.width).length, 0, 0);
check("the filter boxes 20 px right of the wider blocks (1 = yes)",
      boxes().every(b => b.style.left === `${247 + 20}px`) ? 1 : 0, 1, 0);
run("builtRows = ''");
run("builds = 0");
deliver(JSON.stringify(rowsState(["tone0", "tone1", "source0", "fra"])));
check("built again with the width unchanged: one build (builds)", run("builds"), 1, 0);
// a font so wide that the heads would need more than 300 px: the blocks stop at 300 and the names give way
CHAR = 20;
run("builds = 0");
run("refitBlocks()");  // as when a font arrives after the build
check("a font that arrives later and widens the heads: the diagram built again once, at the new width (builds)",
      run("builds"), 1, 0);
check("heads needing 18 + 300 + 8 + 196 = 522 px: the blocks held at G.bwMax (px)", heads()[0].width, 300, 0);
check("no button is cut: in every row the buttons fit within the block beside the gap (count of rows that do not)",
      heads().filter(h => 18 + 8 + h.buttons > h.width).length, 0, 0);
check("the name gives way instead: the tone generator's name has 300 - 26 - 196 = 78 px of its 300 (px)",
      heads()[0].width - 26 - heads()[0].buttons, 78, 0);
check("and the rows keep their summaries after the refit (1 = 'Sine, 1 kHz' on the tone generator's first line)",
      blockTexts()[0].lines[0] === "Sine, 1 kHz" ? 1 : 0, 1, 0);
measure = () => undefined;

// ---- the preview triggered on the generator's phase (interfaces.md, Section 8.10) ---------------------------------------
console.log("the preview's phase trigger");
{
    for (const id of ["src-dialog", "tone-dialog"]) if (elements[id].open) elements[id].close();
    // the inputs' rows (sources 7 and 8, pass-throughs), the tone generator, tone 2 and sources 1 to 6 of several kinds:
    // a sawtooth, a sine, pink noise, a sweep, a multitone and a control output
    const PH_ROWS = ["source6", "source7", "tone0", "source0", "source1", "source2", "source3", "source4", "source5",
                     "tone1", "fra"];
    const KINDS = {0: {kind: "wave", sub: 2}, 1: {kind: "sine"}, 2: {kind: "pink"}, 3: {kind: "sweep"},
                   4: {kind: "multitone"}, 5: {kind: "control"}};
    const phState = (over, preview) => {
        const s = rowsState(PH_ROWS, {inputs: ["source6", "source7"]}, Object.assign({}, KINDS, passOver(false), over));
        Object.assign(s.preview, {trigger_used: "level", trigger_note: ""}, preview || {});
        return s;
    };
    elements.units.value = "fs";  // levels in full scale here; the trigger level in volts is checked above
    fire(elements.units, "change");
    const sel = elements["pv-trig"];
    const entries = () => sel.options.map(o => `${o.value}=${o.text}`).join("|");
    run("synced = true");
    deliver(JSON.stringify(phState()));
    const want = "free=Free running|auto:0=Output 1, rising edge|auto:1=Output 2, rising edge|" +
        "gen:tone:0=Tone 1, phase|gen:tone:1=Tone 2, phase|gen:tone:2=Tone 3, phase|gen:tone:3=Tone 4, phase|" +
        "gen:source:0=Source 1, phase|gen:source:1=Source 2, phase";
    check(`the Trigger list: free, two outputs, tones 1 to 4, and only the sawtooth's and the sine's source rows ` +
          `(1 = yes; "${entries()}")`, entries() === want ? 1 : 0, 1, 0);
    // every kind without a phase in place of the sawtooth: Source 1 not offered; a triangle and a square are
    const offered = over => run(`triggerEntries(${JSON.stringify(phState(over))})`).some(e => e.value === "gen:source:0");
    const noPhase = ["white", "pink", "sweep", "periodic", "multitone", "mls", "dc", "pass", "control"];
    check(`source 1 as ${noPhase.join(", ")}: never offered (count offered)`,
          noPhase.filter(k => offered({0: {kind: k}})).length, 0, 0);
    check("source 1 as a square or a triangle: offered (count of 2)",
          [0, 1].filter(sub => offered({0: {kind: "wave", sub}})).length, 2, 0);
    check("the inputs' rows (sources 7 and 8) are not offered, even with a sine (1 = none)",
          run(`triggerEntries(${JSON.stringify(phState({6: {kind: "sine"}}))})`)
              .some(e => /^gen:source:[67]$/.test(e.value)) ? 0 : 1, 1, 0);
    const opts0 = sel.options;
    deliver(JSON.stringify(phState()));
    check("the same entries again: the list is not rebuilt (1 = the same options)", sel.options === opts0 ? 1 : 0, 1, 0);

    // the fields by choice
    const shown = id => !elements[id].hidden && labels.filter(l => l.htmlFor === id).every(l => !l.hidden);
    const hidden = id => elements[id].hidden && labels.filter(l => l.htmlFor === id).every(l => l.hidden);
    const choose = v => { sel.value = v; fire(sel, "change"); };
    choose("free");
    check("free running: the phase and the level hidden (1 = yes)", hidden("pv-gphase") && hidden("pv-level") ? 1 : 0, 1, 0);
    choose("auto:1");
    check("Output 2, rising edge: the level shown, the phase hidden (1 = yes)",
          shown("pv-level") && hidden("pv-gphase") ? 1 : 0, 1, 0);
    elements["pv-level"].value = "0.25";
    fire(elements["pv-level"], "change");
    const ma = last("preview");
    check(`Output 2, rising edge: sent with exactly the level trigger's fields (1 = yes; ${JSON.stringify(ma)})`,
          Object.keys(ma).sort().join(",") === "average,channel,level,nfft,pixels,span,trigger,type,window" &&
          ma.trigger === "auto" && ma.channel === 1 && ma.level === 0.25 ? 1 : 0, 1, 0);
    choose("gen:tone:1");
    check("Tone 2, phase: the phase shown, the level shown too, as the fallback's (1 = yes)",
          shown("pv-gphase") && shown("pv-level") ? 1 : 0, 1, 0);
    check(`the level's label stays "Trigger level (FS)" ("${elements["pv-level-lab"].textContent}")`,
          elements["pv-level-lab"].textContent === "Trigger level (FS)" ? 1 : 0, 1, 0);
    elements["pv-gphase"].value = "90";
    fire(elements["pv-gphase"], "change");
    const mg = last("preview");
    check(`Tone 2 at 90 degrees: trigger generator, gen_ref tone, gen_number 1, gen_phase_deg 90, the fallback on ` +
          `output 2 at 0.25 FS (1 = yes; ${JSON.stringify(mg)})`,
          Object.keys(mg).sort().join(",") ===
              "average,channel,gen_number,gen_phase_deg,gen_ref,level,nfft,pixels,span,trigger,type,window" &&
          mg.trigger === "generator" && mg.gen_ref === "tone" && mg.gen_number === 1 && mg.gen_phase_deg === 90 &&
          mg.channel === 1 && mg.level === 0.25 ? 1 : 0, 1, 0);
    check(`the summary names the phase trigger and its fallback ("${elements["pv-sum"].textContent}")`,
          elements["pv-sum"].textContent.includes("trigger on Tone 2's phase at 90°, else on output 2 at 0.25 FS") ?
          1 : 0, 1, 0);
    choose("gen:source:1");
    const ms = last("preview");
    check("Source 2, phase: gen_ref source, gen_number 1 (its slot), the phase and fallback kept (1 = yes)",
          ms.trigger === "generator" && ms.gen_ref === "source" && ms.gen_number === 1 && ms.gen_phase_deg === 90 &&
          ms.channel === 1 ? 1 : 0, 1, 0);
    elements["pv-gphase"].value = "400";
    fire(elements["pv-gphase"], "change");
    check("a phase typed beyond 360 degrees is sent as 360", last("preview").gen_phase_deg, 360, 0);
    elements["pv-gphase"].value = "90";
    fire(elements["pv-gphase"], "change");

    // never rebuilt while the list has the focus; a phase choice that is no longer offered gives way
    run('document.activeElement = document.getElementById("pv-trig")');
    deliver(JSON.stringify(phState({1: {kind: "white"}})));
    check("Source 2 turned to white noise while the list has the focus: not rebuilt, the choice kept (1 = yes)",
          sel.options === opts0 && sel.value === "gen:source:1" ? 1 : 0, 1, 0);
    run("document.activeElement = null");
    let n0 = sent.length;
    deliver(JSON.stringify(phState({1: {kind: "white"}})));
    check("focus gone: rebuilt without Source 2, the choice now Output 2's rising edge, sent (1 = yes)",
          !entries().includes("gen:source:1") && sel.value === "auto:1" && sent.length === n0 + 1 &&
          last("preview").trigger === "auto" && last("preview").channel === 1 ? 1 : 0, 1, 0);
    choose("gen:tone:1");
    n0 = sent.length;
    deliver(JSON.stringify(phState({0: {kind: "wave", sub: 1}, 1: {kind: "white"}})));
    check("another change of the entries keeps a choice still offered (Tone 2), nothing sent (1 = yes)",
          sel.value === "gen:tone:1" && sent.length === n0 ? 1 : 0, 1, 0);

    // the fallback's note in the status line, whose room is kept
    deliver(JSON.stringify({type: "out_readout", seconds: 0.5, triggered: true, segments: 8, missed_frames: 0,
        bin_hz: 48000 / 8192, enbw_bins: 2.0, channels: [{rms_dbfs: -20, peak: 0.1, crest: Math.SQRT2, mean: 0,
        freq_hz: 1000, tone_hz: 1000, tone_dbfs: -20}, {rms_dbfs: -30, peak: 0.1, crest: 3, mean: 0, freq_hz: null,
        tone_hz: 1000, tone_dbfs: -30}]}));
    const note = "Tone 2 does not play: level trigger on output 2.";
    deliver(JSON.stringify(phState({1: {kind: "white"}}, {trigger: "generator", gen_ref: "tone", gen_number: 1,
        gen_phase_deg: 90, channel: 1, level: 0.25, trigger_used: "level", trigger_note: note})));
    const pt = elements["pt-info"];
    check(`the fallback: the note in the time plot's status line at once ("${pt.textContent}")`,
          pt.textContent === `triggered · ${note}` && pt.title === pt.textContent && !pt.hidden ? 1 : 0, 1, 0);
    tctx.strokes.length = 0;
    run("drawTime()");
    check("the fallback in use: the trigger's marker drawn (1 = yes)", tctx.strokes.includes("--marker") ? 1 : 0, 1, 0);
    deliver(JSON.stringify(phState({1: {kind: "white"}}, {trigger: "generator", gen_ref: "tone", gen_number: 1,
        gen_phase_deg: 90, channel: 1, level: 0.25, trigger_used: "generator", trigger_note: ""})));
    check(`the phase trigger in use: "triggered on Tone 2's phase", no note ("${pt.textContent}")`,
          pt.textContent === "triggered on Tone 2's phase" && !pt.hidden ? 1 : 0, 1, 0);
    // the held trace of a slow tone: the wait for the next phase crossing (next_trace_s), before any note
    const held = (s, note2) => deliver(JSON.stringify(phState({1: {kind: "white"}}, {trigger: "generator",
        gen_ref: "tone", gen_number: 1, gen_phase_deg: 90, channel: 1, level: 0.25, trigger_used: "generator",
        trigger_note: note2 || "", next_trace_s: s})));
    held(6.24);
    check(`next_trace_s 6.24: "next phase crossing in 6.2 s" after the usual text ("${pt.textContent}")`,
          pt.textContent === "triggered on Tone 2's phase · next phase crossing in 6.2 s" &&
          pt.title === pt.textContent && !pt.hidden ? 1 : 0, 1, 0);
    held(37.6);
    check(`next_trace_s 37.6: whole seconds above 10 s, "in 38 s" ("${pt.textContent}")`,
          pt.textContent === "triggered on Tone 2's phase · next phase crossing in 38 s" ? 1 : 0, 1, 0);
    held(null);
    check(`next_trace_s null: no wait shown ("${pt.textContent}")`,
          pt.textContent === "triggered on Tone 2's phase" && !pt.hidden ? 1 : 0, 1, 0);
    held(6.24, note);
    check(`the wait and the note together: the wait first ("${pt.textContent}")`,
          pt.textContent === `triggered on Tone 2's phase · next phase crossing in 6.2 s · ${note}` ? 1 : 0, 1, 0);
    held(null);
    // the line is one line in the heading that takes the room left and cuts its text: the note comes and goes without
    // moving anything (style.css)
    const style = fs.readFileSync(path.join(WEB, "style.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    const srule = sel2 => { const r = new RegExp(sel2.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{([^}]*)\\}").exec(style);
                            return r ? r[1] : ""; };
    check("the status line keeps its room: #pt-info of class shrink in the heading; style.css gives it flex 1 1 0, " +
          "min-width 0, overflow hidden, an ellipsis and no wrapping (1 = yes)",
          /<span id="pt-info" class="small value shrink"><\/span>/.test(html) &&
          has(srule(".plot-head > .cursor-readout, .plot-head > .shrink"), "flex: 1 1 0", "min-width: 0",
              "overflow: hidden", "text-overflow: ellipsis") && has(srule(".plot-head > *"), "white-space: nowrap") ?
          1 : 0, 1, 0);

    // restoring from the state: a phase trigger on Source 1 at 45 degrees, its fallback on output 2 at 0.1 FS
    run("synced = false");
    n0 = sent.length;
    deliver(JSON.stringify(phState({}, {trigger: "generator", gen_ref: "source", gen_number: 0, gen_phase_deg: 45,
                                         channel: 1, level: 0.1})));
    const mr = last("preview");
    check(`restored: Source 1, phase chosen, 45 degrees, level 0.1 (1 = yes; "${sel.value}", ` +
          `"${elements["pv-gphase"].value}", "${elements["pv-level"].value}")`,
          sel.value === "gen:source:0" && elements["pv-gphase"].value === "45" && elements["pv-level"].value === "0.1" &&
          shown("pv-gphase") ? 1 : 0, 1, 0);
    check("and sent back as such, the fallback on output 2 (1 = yes)",
          sent.length === n0 + 1 && mr.trigger === "generator" && mr.gen_ref === "source" && mr.gen_number === 0 &&
          mr.gen_phase_deg === 45 && mr.channel === 1 && mr.level === 0.1 ? 1 : 0, 1, 0);
    // a stored phase choice no longer offered (Source 3 plays pink noise) becomes the fallback's rising edge
    run("synced = false");
    deliver(JSON.stringify(phState({}, {trigger: "generator", gen_ref: "source", gen_number: 2, gen_phase_deg: 0,
                                         channel: 1, level: 0})));
    check(`restored with Source 3 (pink noise): Output 2, rising edge instead ("${sel.value}")`,
          sel.value === "auto:1" ? 1 : 0, 1, 0);
    // the information icon says what the phase trigger needs and when it falls back
    // the bubble holds its own head, text and item spans, so its end is the </span> that closes it, found by
    // counting the spans opened inside it; its text with every tag left out (equations' markup included)
    const bubble = (() => {
        const open = /<span id="pv-trig-help" class="info-pop[^"]*" popover="manual">/.exec(html);
        if (!open) return "";
        const tags = /<span\b[^>]*>|<\/span>/g;
        tags.lastIndex = open.index + open[0].length;
        let depth = 1, t;
        while ((t = tags.exec(html))) {
            depth += t[0] === "</span>" ? -1 : 1;
            if (depth === 0) return html.slice(open.index + open[0].length, t.index).replace(/<[^>]+>/g, "");
        }
        return "";
    })();
    check("the Trigger label's information icon: no signal needed, 0 degrees, the fallback to the last output chosen " +
          "at the level set (1 = yes)",
          /needs no signal at the outputs/.test(bubble) && /0 degrees is a sine's rising zero crossing, a square's rising edge/.test(bubble) &&
          /falls back to the rising edge of the output last chosen/.test(bubble) && /at the Trigger level/.test(bubble) ? 1 : 0, 1, 0);
    choose("free");
}

// ---- arbitrary waveform (kind = "table") ---------------------------------------------------------------------------
{
    console.log("arbitrary waveform (table)");
    const dKindOpts = elements["d-kind"].options.map(o => o.value);
    const tKindOpts = elements["t-kind"].options.map(o => o.value);
    check("table option in Source and Tone Kind lists (1 = yes)",
          dKindOpts.includes("table") && tKindOpts.includes("table") ? 1 : 0, 1, 0);

    // Mock fetch + canvas 2d context for d-tbl-wave
    const wcv = elements["d-tbl-wave"];
    wcv.width = 320;
    wcv.height = 54;
    wcv.getContext = () => (wcv.ctx = wcv.ctx || mockContext(wcv));
    const fetchCalls = [];
    sandbox.fetch = (url, opts) => {
        fetchCalls.push({url, opts});
        if (url === "/api/generator/files") {
            return Promise.resolve({json: () => Promise.resolve({
                ok: true, folder: "/tmp",
                files: [{name: "rec_in.json", label: "rec_in (recording, 48000 Hz, 2 ch)", kind: "recording"},
                        {name: "tone.wav", label: "tone.wav", kind: "wav"}]
            })});
        }
        if (url.startsWith("/api/generator/table/preview")) {
            return Promise.resolve({json: () => Promise.resolve({ok: true, samples: [0, 0.5, 1, 0.5, 0, -0.5, -1, -0.5]})});
        }
        const body = opts && opts.body ? JSON.parse(opts.body) : {};
        if (body.mode === "folder" && body.rate_mode === "refuse") {
            return Promise.resolve({json: () => Promise.resolve({ok: false, error: "file rate 44100 Hz does not match output 48000 Hz"})});
        }
        return Promise.resolve({json: () => Promise.resolve({
            ok: true, slot: body.slot, name: body.preset || body.file || "pasted samples", len: 256, peak: 1.0,
            sub: body.mode === "folder" ? 1 : 0,
            note: body.mode === "reprepare" ? `mode ${body.rate_mode}, norm ${body.normalize}` : "",
            preview: [0, 0.5, 1, 0.5, 0, -0.5, -1, -0.5],
        })});
    };

    const arbState = (s0) => {
        const ss = Array.from({length: 8}, (_, k) => source(k));
        ss[0] = source(0, Object.assign({
            kind: "table", sub: 0, freq: 1000, level_db: -20, phase_deg: 0, channels: 1, on: false, playing: false,
            table_name: "", table_format: "", table_source: "", table_rate_mode: "resample", table_channel: 0,
            table_normalize: true, table_len: 0, table_source_rate: 0, table_play_rate: 48000, table_peak: 0,
            table_raw_peak: 0, table_rms: 0, table_crest: 0, table_resampled: false, table_note: "",
        }, s0 || {}));
        return stateMsg(stream("output", 2), ss);
    };

    // Diagram summary when no waveform is loaded
    deliver(arbState());
    const sumNone = run("sourceSummary(state.sources[0])");
    check("summary with no table loaded (1 = yes)", sumNone[0] === "Arbitrary waveform (none loaded)" ? 1 : 0, 1, 0);

    // Loaded cycle waveform: summary + phase trigger offered
    deliver(arbState({
        table_name: "half_sine", table_format: "preset", table_len: 256, table_peak: 1, table_rms: 0.707,
        table_crest: 1.414, table_normalize: true, table_note: "resampled 44100 Hz to 48000 Hz", sub: 0, freq: 500,
    }));
    const sumCyc = run("sourceSummary(state.sources[0])");
    check("summary cycle table includes name and freq (1 = yes)",
          sumCyc[0] === "Arb (half_sine), 500 Hz" ? 1 : 0, 1, 0);
    const trigCyc = elements["pv-trig"].options.map(o => o.value);
    check("phase trigger offered for cycle table (1 = yes)", trigCyc.includes("gen:source:0") ? 1 : 0, 1, 0);
    // An arbitrary waveform's peak and rms in volts take the prepared table's peak and rms (plan Section 83.6): with
    // Normalise peak unticked, a table of raw peak 0.5 FS and rms 0.2 FS at a = 0.5 FS and K = 2 V/FS plays a peak of
    // 2 x 0.5 x 0.5 = 0.5 V and an rms of 2 x 0.5 x 0.2 = 0.2 V; a normalised table is as before.
    const rawTable = JSON.stringify({table_peak: 0.5, table_rms: 0.2, sub: 0});
    check("an unnormalised table: its rms per unit of level, the table's rms 0.2 (value)",
          run(`peakRms("table", 0, 0.5, ${rawTable})`), 0.2, 1e-12);
    check("  its peak per unit of level, the table's peak 0.5 (value)", run(`tablePeak("table", ${rawTable})`), 0.5, 1e-12);
    check("  Peak (V) at 0 dBFS, K x 0.5 = 1 V (V)", run(`voltsConv({k: 2}, "table", "0", 0.5).show(0)`), 1, 1e-12);
    const rawLine = run(`levelText(20 * Math.log10(0.5), "table", {volts: true, k: 2, off: 20 * Math.log10(2 / Math.SQRT2),
                                    unit: "dBV"}, ${rawTable})`);
    check(`  its level line gives 500 mV peak and 200 mV rms ("${rawLine}"; 1 = yes)`,
          /500 mV peak, 200 mV rms/.test(rawLine) ? 1 : 0, 1, 0);
    check("a normalised table: its rms per unit of level as before, 0.707 (value)",
          run(`peakRms("table", 0, 0.5, {table_peak: 1, table_rms: 0.707})`), 0.707, 1e-12);

    // Open Source 1 dialog and check fields visibility in cycle vs native mode
    run("openDialog(1)");
    check("table box shown in Source dialog (1 = yes)", !elements["d-tbl-box"].hidden ? 1 : 0, 1, 0);
    check("freq and phase shown in cycle mode (1 = yes)",
          !elements["d-freq"].hidden && !elements["d-phase"].hidden ? 1 : 0, 1, 0);
    check("d-tbl-info shows name, length, crest and note (1 = yes)",
          /half_sine/.test(elements["d-tbl-info"].textContent) &&
          /256 samples/.test(elements["d-tbl-info"].textContent) &&
          /crest 1\.41/.test(elements["d-tbl-info"].textContent) &&
          /resampled 44100/.test(elements["d-tbl-info"].textContent) ? 1 : 0, 1, 0);

    // Switch playback to native loop (sub=1): freq and phase hidden, message sent
    elements["d-tbl-play"].value = "1";
    fire(elements["d-tbl-play"], "change");
    check("freq and phase hidden in native loop mode (1 = yes)",
          elements["d-freq"].hidden && elements["d-phase"].hidden ? 1 : 0, 1, 0);
    const lastSrc = sent.filter(x => x.type === "source").pop();
    check("source message sent with kind=table, sub=1 (1 = yes)",
          lastSrc && lastSrc.kind === "table" && lastSrc.sub === 1 ? 1 : 0, 1, 0);

    // Native loop and once summaries + phase trigger removed for native mode
    deliver(arbState({table_name: "clip.wav", table_len: 4800, sub: 1}));
    check("summary native loop (1 = yes)", run("sourceSummary(state.sources[0])")[0] === "Arb (clip.wav), loop" ? 1 : 0, 1, 0);
    check("phase trigger NOT offered for native table (1 = yes)",
          !elements["pv-trig"].options.map(o => o.value).includes("gen:source:0") ? 1 : 0, 1, 0);
    deliver(arbState({table_name: "clip.wav", table_len: 4800, sub: 2}));
    check("summary native once (1 = yes)", run("sourceSummary(state.sources[0])")[0] === "Arb (clip.wav), once" ? 1 : 0, 1, 0);

    // Source selector toggles upload / folder / preset / text + fetches folder list
    elements["d-tbl-src"].value = "folder";
    fire(elements["d-tbl-src"], "change");
    check("folder mode fetches /api/generator/files (1 = yes)",
          fetchCalls.some(c => c.url === "/api/generator/files") ? 1 : 0, 1, 0);
    check("rate_mode shown in folder mode (1 = yes)", !elements["d-tbl-rate"].hidden ? 1 : 0, 1, 0);
    elements["d-tbl-src"].value = "preset";
    fire(elements["d-tbl-src"], "change");
    check("rate_mode hidden in preset mode (1 = yes)", elements["d-tbl-rate"].hidden ? 1 : 0, 1, 0);

    // Apply reply draws waveform on miniature canvas and handles error replies
    wcv.ctx = null;
    run('applyArbReply({ok: true, name: "sinc", len: 512, peak: 1, sub: 0, preview: [0, 0.5, 1, 0.5, 0]})');
    check("applyArbReply draws miniature waveform canvas (1 = yes)",
          wcv.ctx && wcv.ctx.calls.stroke >= 2 ? 1 : 0, 1, 0);
    run('applyArbReply({ok: false, error: "file rate 44100 Hz does not match output 48000 Hz"})');
    check("applyArbReply error shown with status-error (1 = yes)",
          /44100 Hz/.test(elements["d-tbl-msg"].textContent) &&
          elements["d-tbl-msg"].className.includes("status-error") ? 1 : 0, 1, 0);
    run('applyArbReply({ok: true, slot: 0, name: "dim30", len: 2560, peak: 1.0, sub: 0, freq: 150, note: "150 Hz cycle", preview: [0, 1, 0, -1]})');
    check("applyArbReply sets recommended preset cycle freq (150 Hz)", Number(elements["d-freq"].value), 150, 0);

    // Preset / text / reprepare POST calls
    const nFetch = fetchCalls.length;
    elements["d-tbl-preset"].value = "sinc";
    fire(elements["d-tbl-preset-btn"], "click");
    elements["d-tbl-text"].value = "0, 1, 0, -1";
    fire(elements["d-tbl-text-btn"], "click");
    elements["d-tbl-rate"].value = "native";
    fire(elements["d-tbl-rate"], "change");
    const postBodies = fetchCalls.slice(nFetch).filter(c => c.url === "/api/generator/table").map(c => JSON.parse(c.opts.body));
    check("preset, text and reprepare POST payloads sent (3)", postBodies.length, 3, 0);
    check("reprepare sends chosen rate_mode (1 = yes)",
          postBodies[2] && postBodies[2].mode === "reprepare" && postBodies[2].rate_mode === "native" ? 1 : 0, 1, 0);
    // the J-tests (plan Section 48.3): offered among the presets; their reply puts the level at 0 dB (gain 1), the
    // playback at native loop and the normalisation off, since the signal is defined by its exact values
    check("the J-test presets, 24 and 16 bit, offered (1 = yes)",
          ["jtest24", "jtest16"].every(v => elements["d-tbl-preset"].options.some(o => o.value === v)) ? 1 : 0, 1, 0);
    elements["d-level"].value = "-20";
    elements["d-tbl-norm"].checked = true;
    run('applyArbReply({ok: true, slot: 0, name: "jtest24", len: 192, peak: 0.5, sub: 1, level_db: 0, normalize: false, ' +
        'note: "J-test, 24 bit", preview: [-0.5, -0.5, 0.5, 0.5]})');
    check("a J-test's reply: level 0 dB, native loop, normalisation off (1 = yes)",
          Number(elements["d-level"].value) === 0 && elements["d-tbl-play"].value === "1" &&
          !elements["d-tbl-norm"].checked ? 1 : 0, 1, 0);
    elements["src-dialog"].close();
}

// ---- file playback (kind = "stream"; plan Section 48.2, interfaces.md Section 12.1) ---------------------------------
{
    console.log("file playback (stream)");
    check("'File playback' in the source dialog's Kind list, not the tone dialog's (1 = yes)",
          elements["d-kind"].options.map(o => o.value).includes("stream") &&
          !elements["t-kind"].options.map(o => o.value).includes("stream") ? 1 : 0, 1, 0);
    const fetched = [];
    sandbox.fetch = (url, opts) => {
        fetched.push({url, opts});
        return new Promise(() => {});  // never answered: the checks give the page its files directly
    };
    const strState = (s0, s1, s3) => {
        const ss = Array.from({length: 8}, (_, k) => source(k));
        const base = {kind: "stream", channels: 1, gain_db: 0, ramp_ms: 10, stream_file: "", stream_label: "",
                      stream_channel: "1", stream_with: -1, stream_rate_mode: "resample", stream_loop: false,
                      stream_lead: 0, stream_state: "stopped"};
        ss[0] = source(0, Object.assign({}, base, s0 || {}));
        if (s1) ss[1] = source(1, Object.assign({}, base, {stream_lead: 1}, s1));
        if (s3) ss[3] = source(3, Object.assign({}, base, {stream_lead: 3}, s3));
        return stateMsg(stream("output", 2), ss);
    };
    elements["d-str-pair"].checked = true;  // the page's HTML ticks it; the stand-in elements do not read "checked"
    deliver(strState());
    check("a row without a file reads 'File playback (no file chosen)' (1 = yes)",
          run("sourceSummary(state.sources[0])")[0] === "File playback (no file chosen)" ? 1 : 0, 1, 0);
    run(`streamFiles.set("talk.wav", {label: "talk.wav", channels: 2, rate: 44100, duration_s: 600});
         streamFiles.set("mono.wav", {label: "mono.wav", channels: 1, rate: 48000, duration_s: 5}); streamFilesLoaded = true;`);
    deliver(strState({stream_file: "talk.wav", stream_label: "talk.wav"}, null, {stream_file: "mono.wav"}));
    run("openDialog(1)");
    check("the file playback box shown, the level and frequency hidden, the ramp shown (1 = yes)",
          !elements["d-str-box"].hidden && elements["d-level"].hidden && elements["d-freq"].hidden &&
          !elements["d-ramp"].hidden ? 1 : 0, 1, 0);
    check("the folder's files listed with channels, rate and length (1 = yes)",
          elements["d-str-file"].options.some(o => o.text === "talk.wav (2 ch, 44.1 kHz, 10:00.0)") ? 1 : 0, 1, 0);
    check("a two-channel file: channels 1, 2 and the mix offered (1 = yes)",
          elements["d-str-ch"].options.map(o => o.value).join(" ") === "1 2 mix" ? 1 : 0, 1, 0);
    check("... and its second channel on a new row offered, ticked (1 = yes)",
          !elements["d-str-pair"].hidden && elements["d-str-pair"].checked ? 1 : 0, 1, 0);
    check("'Plays with' lists the other leading file row, Source 4 (1 = yes)",
          elements["d-str-with"].options.map(o => o.value + ":" + o.text).join("|") === "-1:Its own transport|3:Source 4" ? 1 : 0,
          1, 0);
    let n0 = sent.length;
    fire(elements["d-start"], "click");
    let m = sent[sent.length - 1];
    check("Start sends the row with on, its file, channel 1 and the second row asked for (1 = yes)",
          sent.length === n0 + 1 && m.type === "source" && m.kind === "stream" && m.on === true &&
          m.stream_file === "talk.wav" && m.stream_channel === "1" && m.stream_pair === true && m.stream_with === -1 ? 1 : 0,
          1, 0);
    elements["d-str-ch"].value = "2";
    n0 = sent.length;
    fire(elements["d-str-ch"], "change");
    m = sent[sent.length - 1];
    check("channel 2 chosen: sent at once without 'on', and no second row offered (1 = yes)",
          sent.length === n0 + 1 && m.stream_channel === "2" && !("on" in m) && m.stream_pair === false &&
          elements["d-str-pair"].hidden ? 1 : 0, 1, 0);
    elements["d-str-with"].value = "3";
    fire(elements["d-str-with"], "change");
    check("playing with another row hides the rate and Loop, which the leading row sets (1 = yes)",
          elements["d-str-rate"].hidden && elements["d-str-loop"].hidden && sent[sent.length - 1].stream_with === 3 ? 1 : 0,
          1, 0);
    elements["d-str-with"].value = "-1";
    elements["d-str-ch"].value = "1";
    fire(elements["d-str-with"], "change");
    // playing: the transport, the position and the summary
    deliver(strState({stream_file: "talk.wav", stream_label: "talk.wav", on: true, playing: true, stream_state: "playing",
                      stream_position_s: 12.34, stream_duration_s: 600, stream_fill_s: 4.2, stream_underruns: 0,
                      stream_format: "WAV PCM24", stream_file_rate: 44100, stream_file_channels: 2,
                      stream_note: "resampled from 44100 Hz to 48000 Hz", stream_paused: false},
                     {stream_file: "talk.wav", stream_label: "talk.wav", stream_channel: "2", stream_with: 0, stream_lead: 0,
                      on: true, stream_state: "playing", stream_position_s: 12.34, stream_duration_s: 600}));
    const sum0 = run("sourceSummary(state.sources[0])"), sum1 = run("sourceSummary(state.sources[1])");
    check("the playing row's summary: file and channel, then gain and position (1 = yes)",
          sum0[0] === "File talk.wav, ch 1" && sum0[1] === "Gain 0.0 dB, playing 0:12.3 / 10:00.0" ? 1 : 0, 1, 0);
    check("the row playing with it says so (1 = yes)",
          sum1[0] === "File talk.wav, ch 2" && sum1[1] === "Gain 0.0 dB, playing 0:12.3 / 10:00.0, with Source 1" ? 1 : 0,
          1, 0);
    check("the transport offers Pause while it plays (1 = yes)", elements["d-str-play"].textContent === "Pause" ? 1 : 0, 1, 0);
    check("the position and length shown", elements["d-str-pos"].textContent === "0:12.3 / 10:00.0" ? 1 : 0, 1, 0);
    check("the slider at the position (per mille)", Number(elements["d-str-seek"].value), 21, 0);
    check("the info line: format, rate note and read-ahead (1 = yes)",
          /WAV PCM24, 2 ch, 44\.1 kHz/.test(elements["d-str-info"].textContent) &&
          /resampled from 44100/.test(elements["d-str-info"].textContent) &&
          /4\.2 s read ahead, underruns 0/.test(elements["d-str-info"].textContent) ? 1 : 0, 1, 0);
    n0 = sent.length;
    fire(elements["d-str-play"], "click");
    m = sent[sent.length - 1];
    check("Pause sends the group's pause (1 = yes)",
          sent.length === n0 + 1 && m.type === "stream" && m.slot === 0 && m.action === "pause" ? 1 : 0, 1, 0);
    elements["d-str-seek"].value = "500";
    fire(elements["d-str-seek"], "input");
    check("dragging the slider shows where it would go, sending nothing (1 = yes)",
          sent.length === n0 + 1 && elements["d-str-pos"].textContent === "5:00.0 / 10:00.0" ? 1 : 0, 1, 0);
    fire(elements["d-str-seek"], "change");
    m = sent[sent.length - 1];
    check("releasing it seeks to 300 s (1 = yes)", m.type === "stream" && m.action === "seek" && m.position_s === 300 ? 1 : 0,
          1, 0);
    elements["d-str-loop"].checked = true;
    fire(elements["d-str-loop"], "change");
    m = sent[sent.length - 1];
    check("Loop sends the group's loop (1 = yes)", m.type === "stream" && m.action === "loop" && m.loop === true ? 1 : 0, 1, 0);
    deliver(strState({stream_file: "talk.wav", on: true, playing: true, stream_state: "paused", stream_paused: true,
                      stream_position_s: 300, stream_duration_s: 600}));
    check("paused: the transport offers Play (1 = yes)", elements["d-str-play"].textContent === "Play" ? 1 : 0, 1, 0);
    fire(elements["d-str-play"], "click");
    check("... which sends play (1 = yes)", sent[sent.length - 1].action === "play" ? 1 : 0, 1, 0);
    // sending a file from this computer: posted as it is to the upload route, named in the query
    elements["d-str-upload"].files = [{name: "my take.wav"}];
    fire(elements["d-str-send"], "click");
    const up = fetched.filter(c => c.url.startsWith("/api/generator/stream_upload")).pop();
    check("Send posts the file to /api/generator/stream_upload?name=my%20take.wav (1 = yes)",
          up && up.url === "/api/generator/stream_upload?name=my%20take.wav" && up.opts.method === "POST" &&
          up.opts.body.name === "my take.wav" ? 1 : 0, 1, 0);
    elements["src-dialog"].close();
}

// The output stream on the generator page (plan Section 105.1): the diagram's top left gives the device, its format
// and, where the system gives them, its volume and mute; the folded Output line that repeated them is gone. The
// device, mode and rate are chosen in the header's Settings dialog (settings.js, checked in page_logic_check.js), so the
// page has no lists of its own
{
    console.log("the output stream's volume and mute in the diagram");
    const before = JSON.stringify(run("state"));  // given back at the end
    const st = JSON.parse(before);
    const line = k => run(`outLines[${k}].textContent`);
    const volumeIs = (v, want, what) => {
        st.output.volume = v;
        deliver(JSON.stringify(st));
        check(`${what}: "${line(2)}" (1 = "${want}", its title the same)`,
              line(2) === want && run("outLines[2].title") === want ? 1 : 0, 1, 0);
    };
    st.output.device = "Speakers (USB DAC)";
    st.output.share_mode = "exclusive";
    volumeIs({known: true, db: -12.5, scalar: 0.45, mute: false}, "Volume: -12.50 dB, slider at 45 %",
             "the volume's level and slider");
    check(`  the device's line and the format's above it ("${line(0)}", "${line(1)}") (1 = yes)`,
          line(0) === "Speakers (USB DAC)" && /, Exclusive, buffer \d+ frames$/.test(line(1)) ? 1 : 0, 1, 0);
    volumeIs({known: true, db: -12.5, scalar: 0.45, mute: true}, "Volume: -12.50 dB, slider at 45 %, muted", "muted");
    volumeIs({known: true, db: 0, scalar: 1, mute: false}, "Volume: +0.00 dB, slider at 100 %", "full volume");
    volumeIs({known: true, db: -360, scalar: 0, mute: false}, "Volume: slider at 0", "below -120 dB");
    volumeIs({known: true, db: -6, mute: false}, "Volume: -6.00 dB", "a level without a slider");
    volumeIs({known: false, db: -12.5, scalar: 0.45, mute: true}, "", "a volume the system does not give");
    volumeIs(undefined, "", "a stream without volume fields");
    check("the folded Output line is gone (1 = no out-fold, out-summary or out-line)",
          !/id="out-(fold|summary|line)"/.test(html) ? 1 : 0, 1, 0);
    check("the page holds no device, mode or rate list and no Open or Reopen of its own (1 = yes)",
          !/id="out-(device|mode|rate|reopen|refresh|reply)"/.test(html) ? 1 : 0, 1, 0);
    st.output = null;
    deliver(JSON.stringify(st));
    check(`without an output stream: "${line(0)}" over two empty lines (1 = yes)`,
          line(0) === "The engine has no output stream" && line(1) === "" && line(2) === "" ? 1 : 0, 1, 0);
    deliver(before);
}

// The row a sweep of the Sweeps page holds while it runs (interfaces.md, Sections 8.1 and 26.3)
{
    console.log("the sweep's row");
    for (const id of ["src-dialog", "tone-dialog"]) if (elements[id].open) elements[id].close();
    const opened = [];
    sandbox.window.open = (url, name) => { opened.push([url, name]); };
    // one input channel; a sweep of one tone on the tone generator
    const sweeping = (slot, stimulus, outputs, f, level, inCh) => {
        const s = inState(ROWS_IN, false, inCh);
        s.sweep = {running: true, run: 4, phase: "measuring", done: 2, total: 7, slot, stimulus, outputs,
                   level_dbfs: level, freq_hz: f};
        return s;
    };
    const blockOf = name => dg().find(e => e.className.split(" ").includes("block") &&
        (e.children || []).some(k => k.className === "block-head" && k.textContent.includes(name)));
    const linesOf = b => b.children.filter(k => /block-text/.test(k.className)).map(k => k.textContent);
    const juncs = () => dg().filter(e => e.className.split(" ").includes("junction"));
    deliver(JSON.stringify(sweeping("tone0", "tone", 2, 1000, -20, 1)));
    check("a sweep on the tone generator: its row named Sweep stimulus (1 = 'Input 1|Sweep stimulus|Source 1|FRA stimulus')",
          rowNames().join("|") === "Input 1|Sweep stimulus|Source 1|FRA stimulus" ? 1 : 0, 1, 0);
    const held = blockOf("Sweep stimulus");
    const heldOn = held.children[0].children[0].children[0], heldBtn = held.children[0].children[1].children[0];
    check("the sweep's row: dashed (class held), its On box ticked and disabled, a Sweeps page button (1 = yes)",
          held.className.split(" ").includes("held") && heldOn.checked && heldOn.disabled &&
          heldBtn.textContent === "Sweeps page…" ? 1 : 0, 1, 0);
    check("the sweep's row reads the stimulus at the step and the step (1 = 'Tone, 1 kHz, -20.0 dBFS|Step 3 of 7')",
          linesOf(held).join("|") === "Tone, 1 kHz, -20.0 dBFS|Step 3 of 7" ? 1 : 0, 1, 0);
    check("the block's tooltip names the tone generator's slot (1 = yes)",
          /the tone generator's slot until it ends/.test(held.title) ? 1 : 0, 1, 0);
    // rows: Input 1, Sweep stimulus, Source 1, FRA stimulus; two outputs: the sweep's row's crossings are 2 and 3
    check("the sweep's crossings: output 2 only (its mask 2), both disabled; the others enabled (1 = yes)",
          !juncs()[2].checked && juncs()[3].checked && juncs()[2].disabled && juncs()[3].disabled &&
          !juncs()[0].disabled && !juncs()[4].disabled ? 1 : 0, 1, 0);
    let nS = sent.length;
    fire(heldBtn, "click");
    check("Sweeps page… opens the Sweeps page and sends nothing (1 = yes)",
          opened.length === 1 && opened[0][0] === "/sweeps" && sent.length === nS ? 1 : 0, 1, 0);
    fire(juncs()[2], "change");
    check("a crossing of the sweep's row sends nothing (count)", sent.length - nS, 0, 0);
    check("no settings dialog opened for the sweep's row (1 = yes)",
          !elements["tone-dialog"].open && !elements["src-dialog"].open ? 1 : 0, 1, 0);
    // the next step: the same rows, the lines follow
    const st2 = sweeping("tone0", "tone", 2, 2000, -10, 1);
    st2.sweep.done = 3;
    deliver(JSON.stringify(st2));
    check("the next step: the lines follow (1 = 'Tone, 2 kHz, -10.0 dBFS|Step 4 of 7')",
          linesOf(blockOf("Sweep stimulus")).join("|") === "Tone, 2 kHz, -10.0 dBFS|Step 4 of 7" ? 1 : 0, 1, 0);
    // two tones on the first free source slot, here Source 3 (engine source 2), not added to the page; two input
    // channels: both inputs' rows stay as they are
    deliver(JSON.stringify(sweeping("source2", "ccif", 1, 19000, -12)));
    check("a two-tone sweep on Source 3, not added: shown as Sweep stimulus before the FRA stimulus (1 = yes)",
          rowNames().join("|") === "Input 1|Input 2|Tone generator|Source 1|Sweep stimulus|FRA stimulus" ? 1 : 0,
          1, 0);
    check("its lines (1 = 'CCIF two tones, 19 kHz, -12.0 dBFS|Step 3 of 7')",
          linesOf(blockOf("Sweep stimulus")).join("|") === "CCIF two tones, 19 kHz, -12.0 dBFS|Step 3 of 7" ? 1 : 0,
          1, 0);
    check("its tooltip names Source 3's slot (1 = yes)",
          /on Source 3's slot until it ends/.test(blockOf("Sweep stimulus").title) ? 1 : 0, 1, 0);
    check("the sweep's row has no remove button; Source 1 keeps its own (1 = yes)",
          !blockOf("Sweep stimulus").children[0].children[1].children.some(k => k.className === "row-remove") &&
          dg().filter(e => e.className === "row-remove").length === 1 ? 1 : 0, 1, 0);
    check("both inputs' symbols stay (1 = 'Input 1|Input 2')",
          dg().filter(e => e.className.split(" ").includes("in-label")).map(e => e.title).join("|") ===
          "Input 1|Input 2" ? 1 : 0, 1, 0);
    // the sweep ends: every row is its own again, and Source 3, not added, goes
    const ended = inState(ROWS_IN, false);
    ended.sweep = {running: false, run: 4, phase: "complete", done: 7, total: 7, slot: null, stimulus: null,
                   outputs: null, level_dbfs: null, freq_hz: null};
    deliver(JSON.stringify(ended));
    check("the sweep ended: the rows are their own again (1 = 'Input 1|Input 2|Tone generator|Source 1|FRA stimulus')",
          rowNames().join("|") === "Input 1|Input 2|Tone generator|Source 1|FRA stimulus" ? 1 : 0, 1, 0);
    check("no row dashed and no crossing disabled (1 = yes)",
          !dg().some(e => e.className.split(" ").includes("held")) && !juncs().some(c => c.disabled) ? 1 : 0, 1, 0);
}

// ---- outputs 1 and 2 by default in the preview (framework_plan.md, Section 68.3) -----------------------------------
console.log("outputs 1 and 2 by default in the preview");
{
    // a stream of six outputs with no choice made: Preview settings' boxes, the plots and the readout table
    run("pvTimeTicks.build(6)");
    run("pvFreqTicks.build(6)");
    const shown = (ticks, n) => Array.from({length: n}, (_, c) => c).filter(c => run(`${ticks}.shows(${c})`))
        .map(c => c + 1).join(",");
    check(`six outputs, no choice made: the time plot shows outputs ${shown("pvTimeTicks", 6)} (1 = "1,2")`,
          shown("pvTimeTicks", 6) === "1,2" ? 1 : 0, 1, 0);
    check(`  and the spectrum outputs ${shown("pvFreqTicks", 6)} (1 = "1,2")`, shown("pvFreqTicks", 6) === "1,2" ? 1 : 0, 1, 0);
    const boxes = name => elements[name].children.filter(x => x && typeof x === "object").map(lab => lab.children[0]);
    check("  a box per output beside each plot's row, 1 and 2 ticked, 3 to 6 unticked (1 = yes)",
          boxes("pvt-chs").length === 6 && boxes("pvt-chs").map(b => (b.checked ? 1 : 0)).join("") === "110000" &&
          boxes("pvf-chs").map(b => (b.checked ? 1 : 0)).join("") === "110000" ? 1 : 0, 1, 0);
    const count = (ctx, key) => ctx.strokes.filter(s => s === key).length;
    tctx.strokes.length = 0;
    deliver(frame(5, 6, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(6 * 240).map((_, i) => 0.1 * Math.sin(i / 7.6))));
    check(`  the time plot draws outputs 1 and 2 once each, not 3 to 6 (--ch1 ${count(tctx, "--ch1")}, --ch3 ` +
          `${count(tctx, "--ch3")}; 1 = yes)`, count(tctx, "--ch1") === 1 && count(tctx, "--ch2") === 1 &&
          count(tctx, "--ch3") === 0 && count(tctx, "--ch4") === 0 ? 1 : 0, 1, 0);
    fctx.strokes.length = 0;
    deliver(frame(6, 6, 4097, 0, 0, 48000 / 8192, new Float32Array(6 * 4097).fill(-150)));
    check("  and so does the spectrum (1 = yes)", count(fctx, "--ch1") === 1 && count(fctx, "--ch2") === 1 &&
          count(fctx, "--ch3") === 0 ? 1 : 0, 1, 0);
    const six = Array.from({length: 6}, (_, c) => ({rms_dbfs: -20 - c, peak: 0.1, crest: Math.SQRT2, mean: 0,
                                                     freq_hz: 1000, tone_hz: 1000, tone_dbfs: -20 - c}));
    deliver(JSON.stringify({type: "out_readout", seconds: 0.5, triggered: true, segments: 8, missed_frames: 0,
        bin_hz: 48000 / 8192, enbw_bins: 2.0, channels: six}));
    const heads = () => [...innerHtmlOf(elements["pv-table"]).matchAll(/>Output (\d+)</g)].map(x => +x[1]).join(",");
    check(`  the readout table's columns: outputs ${heads()} (1 = "1,2")`, heads() === "1,2" ? 1 : 0, 1, 0);
    const tick = (name, k, on) => { const b = boxes(name)[k]; b.checked = on; fire(b, "change"); };
    tick("pvt-chs", 3, true);
    check(`output 4 ticked beside the time plot: the table at once has outputs ${heads()} (1 = "1,2,4")`,
          heads() === "1,2,4" ? 1 : 0, 1, 0);
    tctx.strokes.length = 0;
    deliver(frame(5, 6, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(6 * 240).map((_, i) => 0.1 * Math.sin(i / 7.6))));
    check("  and the time plot draws it (1 = --ch4 stroked)", count(tctx, "--ch4") === 1 ? 1 : 0, 1, 0);
    run("pvTimeTicks.build(8)");
    check(`  a choice made stays when the count changes (eight outputs: ${shown("pvTimeTicks", 8)}; 1 = "1,2,4,7,8")`,
          shown("pvTimeTicks", 8) === "1,2,4,7,8" ? 1 : 0, 1, 0);
    run("pvTimeTicks.build(6)");
    for (const k of [0, 1, 3]) tick("pvt-chs", k, false);
    tctx.texts.length = 0;
    deliver(frame(5, 6, 240, 0, -24 / 48000, 1 / 48000, new Float32Array(6 * 240)));
    check("no output ticked beside the time plot: it says so (1 = yes)",
          tctx.texts.some(s => /No output ticked/.test(s)) ? 1 : 0, 1, 0);
    run("showPreviewChannels({output: {channels: 1}})");
    check("one output: the two rows hidden, nothing to choose (1 = yes)",
          elements["pvt-lab"].hidden && elements["pvt-chs"].hidden && elements["pvf-lab"].hidden ? 1 : 0, 1, 0);
    run("showPreviewChannels({output: {channels: 2}})");
    check("  two outputs: the rows shown again (1 = yes)", !elements["pvt-lab"].hidden && !elements["pvf-chs"].hidden ? 1 : 0, 1, 0);
}

// ---- the rows' modulation (genmod.js; interfaces.md, Section 42.3; framework_plan.md, Section 105) -----------------
{
    console.log("the rows' modulation");
    const srcM = Array.from({length: 8}, (_, k) => source(k));
    srcM[2] = source(2, {on: true, playing: true, channels: 2, applied_db: -20});  // a square of 1 kHz at -20 dBFS
    srcM[4] = source(4, {kind: "pink", on: true, playing: true, channels: 0xFFFFFFFF, applied_db: -30, level_db: -30});
    const own = (type, depth, freq, shape = "sine") => ({type, source: "own", shape, depth, freq, phase_deg: 0, row: "",
                                                         input: 1, ring: "filtered"});
    const offPart = {type: "off", source: "own", shape: "sine", depth: 0, freq: 0, phase_deg: 0, row: "", input: 1,
                     ring: "filtered"};
    const withMod = (mod, extra) => {
        const st = JSON.parse(stateMsg(stream("output", 2), srcM, extra && extra.tone));
        st.generator.modulation = mod;
        st.generator.modulation_messages = (extra && extra.msgs) || {};
        if (extra && extra.replies) st.replies = extra.replies;
        if (extra && extra.rows) st.generator.rows = extra.rows;
        return JSON.stringify(st);
    };
    const set3 = {am: own("am", 0.3, 10), angle: own("fm", 50, 5), in_engine: true, held_by_sweep: false, warning: "",
                  top_hz: 1300};
    deliver(withMod({source2: set3}));
    const dgm = () => descendants(elements.diagram);
    const mboxes = () => dgm().filter(e => e.tagName === "BUTTON" && e.className.split(" ").includes("mod-box"));
    const mb = name => mboxes().find(b => b.attrs["aria-label"] === `${name}: modulation`);
    const fb = name => dgm().find(b => b.attrs && b.attrs["aria-label"] === `${name}: filter`);
    const linesOf = b => b.children.filter(c => typeof c !== "string").map(e => e.textContent);
    const clsOf = b => b.children.filter(c => typeof c !== "string").map(e => e.className);
    check("a modulation box on every row but the FRA stimulus's (count)", mboxes().length, 12, 0);
    check("the FRA stimulus has none (1 = yes)", mb("FRA stimulus") === undefined ? 1 : 0, 1, 0);
    check("Source 3's box: 'AM 30 % · sine 10 Hz' over 'FM ±50 Hz · sine 5 Hz' (1 = yes)",
          linesOf(mb("Source 3")).join("|") === "AM 30 % · sine 10 Hz|FM ±50 Hz · sine 5 Hz" ? 1 : 0, 1, 0);
    check("its title gives both parts and the FM index 10 (1 = yes)",
          mb("Source 3").title === "AM 30 % · sine 10 Hz; FM ±50 Hz · sine 5 Hz (index 10)" ? 1 : 0, 1, 0);
    check("Source 2's box: 'No modulation', dimmed, over an empty line (1 = yes)",
          linesOf(mb("Source 2")).join("|") === "No modulation|" && clsOf(mb("Source 2"))[0] === "small mod-text none" ? 1 : 0,
          1, 0);
    check("the box 20 px after the filter box on the row (left: the filter box's + 200 + 20 px)",
          parseFloat(mb("Source 3").style.left) - parseFloat(fb("Source 3").style.left), 220, 0);
    check("  level with it, as tall (top, height in px; 1 = same)",
          mb("Source 3").style.top === fb("Source 3").style.top && mb("Source 3").style.height === "70px" ? 1 : 0, 1, 0);

    // the dialog
    const GM = run("GenMod");
    const btn = text => descendants(GM.dialog).find(e => e.tagName === "BUTTON" && e.textContent === text);
    fire(mb("Source 3"), "click");
    check("a click on Source 3's box opens the modulation's dialog, not modal (1 = yes)",
          GM.dialog.open && !GM.dialog.modal ? 1 : 0, 1, 0);
    check("  titled 'Modulation: Source 3' (1 = yes)",
          descendants(GM.dialog).some(e => e.id === "gm-title" && e.textContent === "Modulation: Source 3") ? 1 : 0, 1, 0);
    const P = GM.parts;
    check("  the AM part filled: AM, own sine, 10 Hz, depth 30 % (1 = yes)",
          P.am.type.value === "am" && P.am.source.value === "own" && P.am.shapeF.control.value === "sine" &&
          P.am.freqF.control.value === "10" && P.am.depth.value === "30" && P.am.unit.value === "pct" ? 1 : 0, 1, 0);
    check("  the angle part filled: FM, 50 Hz, the index 10 under it (1 = yes)",
          P.angle.type.value === "fm" && P.angle.depth.value === "50" && P.angle.unit.value === "hz" &&
          P.angle.index.textContent === "index Δf/f_m 10" ? 1 : 0, 1, 0);
    check("  the own oscillator's fields shown, the row's and the input's hidden (1 = yes)",
          !P.am.freqF.control.hidden && !P.am.phaseF.control.hidden && P.am.rowF.control.hidden &&
          P.am.inputF.control.hidden && P.am.ringF.control.hidden ? 1 : 0, 1, 0);
    P.am.unit.value = "dbc";
    fire(P.am.unit, "change");
    check("AM in dBc: 30 % shows as each sideband's 20 log10(0.15) = -16.48 dBc (1 = yes)",
          P.am.depth.value === "-16.48" ? 1 : 0, 1, 0);
    P.angle.unit.value = "pct";
    fire(P.angle.unit, "change");
    check("FM in % of the carrier: 50 Hz on 1 kHz shows as 5 % (1 = yes)", P.angle.depth.value === "5" ? 1 : 0, 1, 0);
    P.angle.unit.value = "hz";
    fire(P.angle.unit, "change");
    fire(btn("Apply"), "click");
    let gmsg = last("genmod");
    check("Apply sends genmod for source2 with both parts (1 = yes)",
          gmsg && gmsg.slot === "source2" && gmsg.am.type === "am" && gmsg.am.source === "own" &&
          gmsg.am.shape === "sine" && gmsg.am.freq === 10 && gmsg.am.phase_deg === 0 && gmsg.angle.type === "fm" &&
          gmsg.angle.depth === 50 && gmsg.angle.freq === 5 ? 1 : 0, 1, 0);
    check("  the depth back from -16.48 dBc: 2 x 10^(-16.48/20)", gmsg.am.depth, 0.3, 5e-5);
    P.angle.type.value = "pm";
    fire(P.angle.type, "change");
    check("PM: the units become rad and degrees, the index line empty (1 = yes)",
          P.angle.unit.options.map(o => o.value).join(",") === "rad,deg" && P.angle.index.textContent === "" ? 1 : 0, 1, 0);
    P.angle.depth.value = "90";
    P.angle.unit.value = "deg";
    P.am.source.value = "row";
    fire(P.am.source, "change");
    check("another row as the AM signal: the Row list shown, the oscillator's fields hidden (1 = yes)",
          !P.am.rowF.control.hidden && P.am.freqF.control.hidden ? 1 : 0, 1, 0);
    check("  it lists the other rows, not Source 3 nor the FRA stimulus (count 11; 1 = no source2)",
          P.am.rowF.control.options.length * 10 + (P.am.rowF.control.options.some(o => o.value === "source2") ? 0 : 1), 111, 0);
    P.am.rowF.control.value = "tone1";
    fire(btn("Apply"), "click");
    gmsg = last("genmod");
    check("  sent: AM by row tone1, PM of 90 degrees as pi/2 rad (1 = yes)",
          gmsg.am.source === "row" && gmsg.am.row === "tone1" && !("freq" in gmsg.am) && gmsg.angle.type === "pm" ? 1 : 0, 1, 0);
    check("  the PM deviation (rad)", gmsg.angle.depth, Math.PI / 2, 1e-12);
    // the stated band of another row or an input (framework_plan.md, Section 129)
    check("  the Band field shown for another row, empty, and no band sent (1 = yes)",
          !P.am.bandF.control.hidden && P.am.bandF.control.value === "" && !("band_hz" in gmsg.am) ? 1 : 0, 1, 0);
    P.am.bandF.control.value = "3000";
    fire(btn("Apply"), "click");
    gmsg = last("genmod");
    check("  a band of 3000 Hz typed: sent as band_hz", gmsg.am.band_hz, 3000, 0);
    const beforeBand = sent.length;
    P.am.bandF.control.value = "-5";
    fire(btn("Apply"), "click");
    check("  a band below 0: nothing sent (messages)", sent.length - beforeBand, 0, 0);
    check("  the dialog says why (1 = yes)",
          descendants(GM.dialog).find(e => e.id === "gm-msg").textContent === "Not sent: Band: a number 0 or more, or empty"
              ? 1 : 0, 1, 0);
    P.am.bandF.control.value = "";
    const before = sent.length;
    P.am.depth.value = "abc";
    fire(btn("Apply"), "click");
    check("a depth that is not a number: nothing sent (messages)", sent.length - before, 0, 0);
    const msgLine = descendants(GM.dialog).find(e => e.id === "gm-msg");
    check("  the dialog says why, in the error colour (1 = yes)",
          msgLine.textContent === "Not sent: Depth: not a number" && msgLine.className === "small msg-line status-error" ? 1 : 0,
          1, 0);
    fire(btn("Off"), "click");
    gmsg = last("genmod");
    check("Off sends genmod off for source2 (1 = yes)", gmsg.slot === "source2" && gmsg.action === "off" ? 1 : 0, 1, 0);
    deliver(withMod({source2: set3}, {msgs: {source2: "refused: rows modulate each other in a loop; the previous setting stays"}}));
    check("a refusal for this page shows in the dialog in the error colour (1 = yes)",
          /^refused: rows modulate/.test(msgLine.textContent) && /status-error/.test(msgLine.className) ? 1 : 0, 1, 0);
    deliver(withMod({source2: set3}, {msgs: {source2: "refused: no row"},
                                      replies: {"generator.modulation_messages.source2": 99}}));
    check("  one tagged for another page does not (1 = empty)", msgLine.textContent === "" ? 1 : 0, 1, 0);
    deliver(withMod({source2: set3}, {msgs: {source2: "set"}}));
    check("  a plain confirmation is not shown (1 = empty)", msgLine.textContent === "" ? 1 : 0, 1, 0);

    // warnings: the gateway's band rule, and the page's peak against full scale
    const band = "lines above -140 dBc reach 23000 Hz, beyond 0.45 fs (21600 Hz): they fold back";
    deliver(withMod({source2: Object.assign({}, set3, {warning: band})}));
    check("the band rule's warning colours Source 3's box (1 = both lines status-warning)",
          clsOf(mb("Source 3")).every(c => c === "small mod-text status-warning") ? 1 : 0, 1, 0);
    check("  and is on the warnings line under the diagram (1 = yes)",
          elements["diag-warnings"].textContent.includes(`Source 3: modulation: ${band}.`) ? 1 : 0, 1, 0);
    const warnSpan = descendants(GM.dialog).find(e => e.id === "gm-warn");
    check("  and on the dialog's warnings line (1 = yes)", warnSpan.textContent === band ? 1 : 0, 1, 0);
    deliver(withMod({tone0: {am: own("am", 0.3, 10), angle: offPart, in_engine: true, held_by_sweep: false, warning: "",
                             top_hz: 1010}}, {tone: {dbfs: -1}}));
    const peak = "the modulated peak, 1.159 FS (1.279 dBFS), passes full scale: the level limit clips it";
    check("the tone at -1 dBFS with AM 30 %: 0.8913 x 1.3 FS passes full scale, said under the diagram (1 = yes)",
          elements["diag-warnings"].textContent.includes(`Tone generator: modulation: ${peak}.`) ? 1 : 0, 1, 0);
    check("  the tone's box in the caution colour (1 = yes)",
          clsOf(mb("Tone generator")).every(c => c === "small mod-text status-warning") ? 1 : 0, 1, 0);
    check("the band-limited square's peak: one harmonic is 4/pi", GM.shapePeak("square", 20000, 48000, 1000), 4 / Math.PI,
          1e-12);
    const saw = GM.shapePeak("sawtooth", 1000, 48000, 1000);
    check(`  a sawtooth of 20 harmonics overshoots by Gibbs's 9 % of its step (peak ${saw.toFixed(4)}; 1 = 1.08 to 1.2)`,
          saw > 1.08 && saw < 1.2 ? 1 : 0, 1, 0);
    check("  a triangle of 2160 harmonics (the edge kernel): 1", GM.shapePeak("triangle", 10, 48000, 0), 1, 0);
    check("the amplitude factor of AM 30 % by a sine: 1.3", GM.amFactor("tone0", own("am", 0.3, 10)), 1.3, 1e-12);
    check("  with the carrier suppressed: 0.3", GM.amFactor("tone0", own("dsb", 0.3, 10)), 0.3, 1e-12);

    // a noise row: no carrier, so no PM or FM
    fire(mb("Source 5"), "click");
    check("Source 5 (pink noise): PM and FM disabled in its dialog (1 = yes)",
          P.angle.type.options.filter(o => o.disabled).map(o => o.value).join(",") === "pm,fm" ? 1 : 0, 1, 0);
    fire(mb("Source 3"), "click");
    check("Source 3 (a square): PM and FM offered (1 = none disabled)",
          P.angle.type.options.some(o => o.disabled) ? 0 : 1, 1, 0);

    // the preview's trigger on a modulator and its spans
    deliver(withMod({source2: set3}));
    const trig = elements["pv-trig"];
    const mods = trig.options.filter(o => /^gen:mod:/.test(o.value)).map(o => `${o.value}=${o.text}`).join("|");
    check("the Trigger list offers Source 3's two modulators by row 6 and part (1 = yes)",
          mods === "gen:mod:6:0=Source 3, AM modulator's phase|gen:mod:6:1=Source 3, FM modulator's phase" ? 1 : 0, 1, 0);
    trig.value = "gen:mod:6:1";
    fire(trig, "change");
    let pm = last("preview");
    check("  chosen: the preview message names it (trigger generator, gen_ref mod, gen_number 6, gen_part 1; 1 = yes)",
          pm.trigger === "generator" && pm.gen_ref === "mod" && pm.gen_number === 6 && pm.gen_part === 1 ? 1 : 0, 1, 0);
    check("  the summary names the trigger (1 = yes)",
          /^Preview: 5 ms, trigger on Source 3's FM modulator's phase at 0°/.test(elements["pv-sum"].textContent) ? 1 : 0, 1, 0);
    trig.value = "gen:source:2";
    fire(trig, "change");
    pm = last("preview");
    check("  a source's phase sends no gen_part (1 = yes)", pm.gen_ref === "source" && !("gen_part" in pm) ? 1 : 0, 1, 0);
    check("the time spans offer 2, 5 and 10 s (1 = yes)",
          ["2", "5", "10"].every(v => elements["pv-span"].options.some(o => o.value === v)) ? 1 : 0, 1, 0);
    elements["pv-span"].value = "10";
    fire(elements["pv-span"], "change");
    pm = last("preview");
    check("  10 s chosen: span 10 sent, the summary says 10 s (1 = yes)",
          pm.span === 10 && /^Preview: 10 s,/.test(elements["pv-sum"].textContent) ? 1 : 0, 1, 0);
    elements["pv-span"].value = "0.005";
    fire(elements["pv-span"], "change");

    // a stated band in the state fills the Band field exactly; the own oscillator hides it
    fire(btn("Close"), "click");
    const byInput = {type: "am", source: "input", shape: "sine", depth: 0.5, freq: 0, phase_deg: 0, row: "", input: 2,
                     ring: "raw", band_hz: 12345};
    deliver(withMod({source2: {am: byInput, angle: offPart, in_engine: true, held_by_sweep: false, warning: "",
                               top_hz: null}}));
    fire(mb("Source 3"), "click");
    check("AM by an input with the band 12345 Hz stated: the Band field shows 12345, shown (1 = yes)",
          P.am.bandF.control.value === "12345" && !P.am.bandF.control.hidden ? 1 : 0, 1, 0);
    P.am.source.value = "own";
    fire(P.am.source, "change");
    check("  the own oscillator chosen: the Band field hidden (1 = yes)", P.am.bandF.control.hidden ? 1 : 0, 1, 0);
    fire(btn("Close"), "click");
    // the own oscillator's frequency and phase filled exactly, and sent back so by Apply (not 10010 Hz, 12.35 deg)
    deliver(withMod({source2: {am: Object.assign(own("am", 0.3, 10007), {phase_deg: 12.3456}), angle: offPart,
                               in_engine: true, held_by_sweep: false, warning: "", top_hz: null}}));
    fire(mb("Source 3"), "click");
    check("AM by the own sine of 10007 Hz at 12.3456 degrees: the fields show 10007 and 12.3456 (1 = yes)",
          P.am.freqF.control.value === "10007" && P.am.phaseF.control.value === "12.3456" ? 1 : 0, 1, 0);
    fire(btn("Apply"), "click");
    gmsg = last("genmod");
    check("  Apply without a change sends them back exactly (1 = yes)",
          gmsg.am.freq === 10007 && gmsg.am.phase_deg === 12.3456 ? 1 : 0, 1, 0);
    fire(btn("Close"), "click");
    deliver(withMod({source2: set3}));

    // Escape, and a row that goes
    fire(mb("Source 3"), "click");
    const esc2 = {key: "Escape", defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }};
    (docListeners.keydown || []).forEach(fn => fn(esc2));
    check("Escape shuts the modulation's dialog (1 = yes)", GM.dialog.open ? 0 : 1, 1, 0);
    fire(mb("Source 3"), "click");
    deliver(withMod({}, {rows: ALL_ROWS.filter(r => r !== "source2")}));
    check("its row removed (here or on another page): the dialog shuts (1 = yes)", GM.dialog.open ? 0 : 1, 1, 0);
    deliver(withMod({}));
}

// ---- the Margin bubble's two sentences on ASIO (framework_plan.md, Section 110.22) ----------------------------------
// shown only while the device lists hold an ASIO driver or the output runs on one; the states above list no device
{
    console.log("the Margin bubble's sentences on ASIO");
    const bubble = (html.match(/<span id="d-pmargin-help"[\s\S]*?<\/label>/) || [""])[0];
    check("the bubble holds them in a span of their own, hidden in the markup (1 = yes)",
          /<span id="d-pmargin-asio" hidden> On an ASIO driver the margin is left out/.test(bubble) ? 1 : 0, 1, 0);
    check("  and the page has no other ASIO text (1 = none)",
          /ASIO/.test(html.replace(/<span id="d-pmargin-asio" hidden>[\s\S]*?<\/span>/, "")) ? 0 : 1, 1, 0);
    // null where the markup lacks the span, so that each check below fails rather than the script
    const sentences = elements["d-pmargin-asio"] || {hidden: null};
    const base = JSON.parse(stateMsg(stream("output", 2), srcs));
    const dev = (dir, backend) => ({direction: dir, id: backend === "asio" ? "asio:Test" : `{${dir}}`,
                                    name: "Test", default: false, backend});
    const withDevices = (ins, outs, over) =>
        JSON.stringify(Object.assign({}, base, {devices: {inputs: ins, outputs: outs}}, over));
    check("  no device list in the state: hidden (1 = yes)", sentences.hidden === true ? 1 : 0, 1, 0);
    deliver(withDevices([dev("input", "system")], [dev("output", "system")]));
    check("  system devices only, as on Linux and Android: hidden (1 = yes)", sentences.hidden === true ? 1 : 0,
          1, 0);
    deliver(withDevices([dev("input", "system"), dev("input", "asio")], [dev("output", "asio")]));
    check("  an ASIO driver in the lists: shown (1 = yes)", sentences.hidden === false ? 1 : 0, 1, 0);
    deliver(withDevices([], [], {output: Object.assign(stream("output", 2), {asio: true})}));
    check("  the output on a driver while the lists are empty: shown (1 = yes)",
          sentences.hidden === false ? 1 : 0, 1, 0);
    deliver(withDevices([dev("input", "system")], [dev("output", "system")]));
    check("  the driver gone: hidden again (1 = yes)", sentences.hidden === true ? 1 : 0, 1, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
