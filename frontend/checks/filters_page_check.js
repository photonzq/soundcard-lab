// Runs the Filters page's script (web/plot.js and web/filters.js) in Node against a stand-in for the browser's document,
// canvas and WebSocket, feeds it the gateway's state message (field `filter`) and a filter_view, operates its controls,
// and checks the messages it sends: that a corner of a side that is on is checked before a preview or Apply is sent
// (interfaces.md, Section 8.3; ui_audit.md, FLT-14), an empty corner or one outside 0.1 Hz to 0.45 times the sample rate
// being named with its range on the reply line instead of being sent as null, which the gateway would replace with
// its default corner. Also: the line of the filter in force for the channel chosen (FLT-18), the group delay's unit
// (FLT-20), the Impulse and Step headings with their captions behind information icons (FLT-11), the button that
// switches the filter off at once named by what it acts on (FLT-17) and the presets' reasons behind the Preset list's
// information icon (FLT-13). No browser, gateway or engine is used.
//
//     node frontend/checks/filters_page_check.js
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
function mockContext() {
    return new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "measureText") return s => ({width: 7 * String(s).length});
            return () => {};
        },
        set(t, k, v) { t[k] = v; return true; },
    });
}

// Element defaults from filters.html: the value and state of every input, the options of every list.
const html = fs.readFileSync(path.join(WEB, "filters.html"), "utf8");
const elements = {};
const listeners = {};
function element(id, props) {
    const el = Object.assign({id, value: "", checked: false, disabled: false, hidden: false, textContent: "",
        className: "", title: "", style: {}, dataset: {}, options: [], offsetParent: {}, children: [],
        append(...xs) { this.children.push(...xs); },
        replaceChildren(...xs) { this.children = xs; },
        setAttribute() {},
        addEventListener(type, fn) { ((listeners[id] = listeners[id] || {})[type] = listeners[id][type] || []).push(fn); },
        add(opt) { this.options.push(opt); if (this.options.length === 1) this.value = opt.value; }}, props);
    Object.defineProperty(el, "innerHTML", {
        get() { return this._html || ""; },
        set(v) { this._html = v; if (v === "") this.options = []; },
    });
    elements[id] = el;
    return el;
}
function attrsOf(text) {
    const a = {};
    for (const m of text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}
for (const m of html.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
    const opts = [...m[2].matchAll(/<option value="([^"]*)"/g)].map(o => ({value: o[1]}));
    element(attrsOf(m[1]).id, {value: opts.length ? opts[0].value : "", options: opts});
}
for (const m of html.matchAll(/<input\b([^>]*)>/g)) {
    const a = attrsOf(m[1]);
    if (!a.id) continue;
    if (a.type === "checkbox") element(a.id, {checked: a.checked !== undefined});
    else element(a.id, {value: typeof a.value === "string" ? a.value : ""});
}
for (const m of html.matchAll(/<\w+\b([^>]*\bid="[\w-]+"[^>]*)>/g)) {
    const a = attrsOf(m[1]);
    if (!elements[a.id]) element(a.id, {});
}
for (const id of ["f-mag", "f-phase", "f-gd", "f-imp", "f-step"]) {
    const c = elements[id];
    c.getContext = () => (c.ctx = c.ctx || mockContext());
    c.getBoundingClientRect = () => ({left: 0, top: 0, width: 700, height: 200});
}

// The elements the coefficients' editor makes (coeffparse.js): found by their id once it is set, their listeners kept
// by that id as filters.html's elements' are.
function made(tag) {
    const el = element("", {tagName: tag.toUpperCase(),
        addEventListener(type, fn) { const k = this.id; ((listeners[k] = listeners[k] || {})[type] = listeners[k][type] || []).push(fn); },
        click() {}});
    delete elements[""];
    let own = "";
    Object.defineProperty(el, "id", {get() { return own; }, set(v) { own = v; elements[v] = el; }, configurable: true});
    return el;
}
const sent = [];
let clock = 0;
class FakeSocket {
    constructor() { this.readyState = 1; }
    send(m) { sent.push(JSON.parse(m)); }
}
FakeSocket.OPEN = 1;
const sandbox = {
    console, Math, JSON, Object, Array, Number, String, Infinity, isFinite, parseFloat, parseInt, Proxy, Map, Set,
    window: {devicePixelRatio: 1, addEventListener() {}},
    location: {host: "127.0.0.1:8765"},
    document: {getElementById: id => elements[id] || element(id, {}), documentElement: {}, createElement: made},
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    requestAnimationFrame: cb => cb(),
    ResizeObserver: class { observe() {} },
    performance: {now: () => (clock += 1000)},  // every preview is past the 100 ms between two
    setTimeout: () => 0,
    clearTimeout: () => {},
    WebSocket: FakeSocket,
    Option: function (text, value) { this.text = text; this.value = value; },
};
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "replies.js", "units.js", "coeffparse.js", "filters.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
const deliver = m => run("ws").onmessage({data: JSON.stringify(m)});
const fire = (id, type) => ((listeners[id] || {})[type] || []).forEach(fn => fn({}));
const last = action => sent.filter(m => m.type === "filter" && m.action === action).pop();
const msg = () => elements["f-msg"];

// ---- the state ----------------------------------------------------------------------------------------------------
// The stand-in gateway gives each reply its level (filter.level; ui_audit.md, FLT-5), as input_filter.cpp does.
const stateMsg = (message, level) => ({type: "state", status: "running", level: "ok", input: {channels: 2, rate: 48000},
    filter: {side_types: {highpass: ["butterworth", "bessel"], lowpass: ["butterworth", "bessel", "bessel_step", "gaussian"]},
             types: {butterworth: "Butterworth", bessel: "Bessel", bessel_step: "Bessel, step-invariant",
                     gaussian: "Gaussian FIR"},
             limits: {min_corner_hz: 0.1, max_corner_fs: 0.45, max_order: 8},
             presets: {audio: "Audio band, 20 Hz to 20 kHz"},
             preset_settings: {audio: {highpass: {on: true, type: "butterworth", order: 4, corner_hz: 20},
                                       lowpass: {on: true, type: "butterworth", order: 8, corner_hz: 20000}}},
             channels: {}, summary: "no filter", fs: 0, message: message || "", level: level || "ok", engine: {}}});

console.log("filters page");
run("ws").onopen();
check("its socket asks for the filter view (1 = yes)", sent.length && sent[0].type === "views" && sent[0].filter ? 1 : 0, 1, 0);
deliver(stateMsg());
let m = last("preview");
check("the first state sends a preview with both sides off (1 = yes)",
      m && !m.highpass.on && !m.lowpass.on ? 1 : 0, 1, 0);
elements["f-highpass-on"].checked = true;
fire("f-highpass-on", "change");
m = last("preview");
check("ticking the high-pass previews it at the corner in the field, 20 Hz (1 = yes)",
      m.highpass.on && m.highpass.corner_hz === 20 ? 1 : 0, 1, 0);

// A corner of a side that is on, empty or out of range: named with its range, nothing sent (FLT-14).
function refused(what, text, act) {
    const n = sent.length;
    act();
    check(`${what}: nothing sent (messages)`, sent.length - n, 0, 0);
    check(`  "${text}" on the reply line in the error colour (1 = yes)`,
          msg().textContent === text && msg().className.includes("status-error") ? 1 : 0, 1, 0);
}
const typeCorner = (side, v) => () => { elements[`f-${side}-corner`].value = v; fire(`f-${side}-corner`, "input"); };
refused("an empty high-pass corner", "High-pass corner: 0.1 Hz to 21600 Hz", typeCorner("highpass", ""));
deliver(stateMsg());
check("  the refusal stays through the next state message (1 = yes)",
      msg().textContent === "High-pass corner: 0.1 Hz to 21600 Hz" ? 1 : 0, 1, 0);
refused("Apply with the empty corner", "High-pass corner: 0.1 Hz to 21600 Hz", () => fire("f-apply", "click"));
refused("a high-pass corner of 0.05 Hz", "High-pass corner: 0.1 Hz to 21600 Hz", typeCorner("highpass", "0.05"));
refused("a high-pass corner of 30 kHz", "High-pass corner: 0.1 Hz to 21600 Hz", typeCorner("highpass", "30000"));
elements["f-highpass-corner"].value = "20";
elements["f-lowpass-on"].checked = true;
elements["f-lowpass-corner"].value = "";
refused("an empty low-pass corner", "Low-pass corner: 0.1 Hz to 21600 Hz", () => fire("f-lowpass-on", "change"));
elements["f-highpass-corner"].value = "";
refused("both corners empty", "High-pass corner: 0.1 Hz to 21600 Hz; Low-pass corner: 0.1 Hz to 21600 Hz",
        typeCorner("lowpass", ""));

// Right again: sent, and the refusal gone.
elements["f-highpass-corner"].value = "20";
typeCorner("lowpass", "20000")();
m = last("preview");
check("with both corners right the preview is sent with them (1 = yes)",
      m.highpass.on && m.highpass.corner_hz === 20 && m.lowpass.on && m.lowpass.corner_hz === 20000 ? 1 : 0, 1, 0);
check("  and the reply line is empty again (1 = yes)", msg().textContent === "" ? 1 : 0, 1, 0);
fire("f-apply", "click");
m = last("apply");
check("Apply sends the corners typed (1 = yes)",
      m && m.highpass.corner_hz === 20 && m.lowpass.corner_hz === 20000 ? 1 : 0, 1, 0);
deliver(stateMsg("refused: the low-pass corner must lie above the high-pass corner", "error"));
check("the gateway's reply shows on the line when the page has none (1 = yes)",
      msg().textContent.startsWith("refused:") && msg().className.includes("status-error") ? 1 : 0, 1, 0);

// A side that is off is not checked; the range follows the sample rate of the gateway's view.
elements["f-lowpass-on"].checked = false;
elements["f-lowpass-corner"].value = "";
const nOff = sent.length;
fire("f-lowpass-on", "change");
m = last("preview");
check("a side switched off with an empty corner still previews (1 = yes)",
      sent.length - nOff === 1 && !m.lowpass.on && m.highpass.corner_hz === 20 ? 1 : 0, 1, 0);
deliver({type: "filter_view", fs: 44100, applied: null, preview: null});
refused("at 44.1 kHz a high-pass corner of 20 kHz", "High-pass corner: 0.1 Hz to 19845 Hz", typeCorner("highpass", "20000"));
typeCorner("highpass", "19845")();
check("at 44.1 kHz a corner of 19845 Hz, 0.45 times the rate, is sent (1 = yes)",
      last("preview").highpass.corner_hz === 19845 && msg().textContent.startsWith("refused:") ? 1 : 0, 1, 0);

// FLT-7: engine slot set by Calibration equaliser alone (filter.active === false) does not say "Running in the engine".
const eqOnly = stateMsg("");
eqOnly.filter.active = false;
eqOnly.filter.engine = {"0": {set: true, settled: true, other_rate: false}};
deliver(eqOnly);
check("FLT-7: equaliser-only slot leaves #f-engine empty (1 = empty)", elements["f-engine"].textContent === "" ? 1 : 0, 1, 0);

// FLT-16: Revert clears the Preset selection.
elements["f-preset"].value = "audio";
fire("f-revert", "click");
check("FLT-16: Revert clears Preset select (1 = empty)", elements["f-preset"].value === "" ? 1 : 0, 1, 0);

// FLT-15: Apply while disconnected reports not sent.
run("ws").readyState = 3;
fire("f-apply", "click");
check("FLT-15: Apply while disconnected says not sent (1 = yes)",
      msg().textContent === "the gateway is not reachable; the last change was not sent" ? 1 : 0, 1, 0);

// FLT-3: the line that says the settings differ from the applied filter keeps its room (visibility, not hidden).
const side = (on, corner) => ({on, type: "butterworth", order: 2, corner_hz: corner});
const cfgA = {highpass: side(true, 20), lowpass: side(false, 20000)};
const cfgB = {highpass: side(true, 40), lowpass: side(false, 20000)};
deliver({type: "filter_view", fs: 48000, applied: {cfg: cfgA}, preview: {cfg: cfgB}});
check("FLT-3: settings unlike the applied filter show the line (1 = shown)",
      elements["f-diff"].style.visibility === "" && !elements["f-diff"].hidden ? 1 : 0, 1, 0);
deliver({type: "filter_view", fs: 48000, applied: {cfg: cfgA}, preview: {cfg: cfgA}});
check("FLT-3: the same settings hide it by visibility, its room kept (1 = yes)",
      elements["f-diff"].style.visibility === "hidden" && !elements["f-diff"].hidden ? 1 : 0, 1, 0);

// Replies by origin and kind (interfaces.md, Section 8.3; ui_audit.md, decision 4, FLT-4, FLT-5, FLT-6, SHR-6): the reply
// line shows the gateway's refusal of this page's own Apply or Switch off, and a request of this page's that the gateway
// could not understand, each when the state's replies name this page's connection or do not tag it at all (the
// gateway's own, such as a reload at a new rate; or a state without replies), never one tagged for another page or for
// an HTTP route (-2); the plain confirmations "applied: …" and "no filter" are not shown.
console.log("replies by origin and kind");
run("ws").readyState = 1;
deliver({type: "page", id: 4});
check("the page message is taken: this page is connection 4", run("ScmReplies.page"), 4, 0);
fire("f-revert", "click");  // settings that a preview may send: the page's own refusal goes
const flt = (message, replies, extra, level) => {
    const s = Object.assign(stateMsg(message, level), extra || {});
    if (replies !== undefined) s.replies = replies;
    deliver(s);
    return {text: msg().textContent, error: msg().className.includes("status-error"), kept: !msg().hidden};
};
let fr = flt("applied: high-pass 20 Hz (Butterworth, order 4); settles in 0.192 s", {"filter.message": 4});
check("this page's plain 'applied: …; settles in …': not shown, the line kept (1 = yes; FLT-4)",
      fr.text === "" && fr.kept ? 1 : 0, 1, 0);
fr = flt("no filter", {"filter.message": 4});
check("this page's plain 'no filter': not shown (1 = yes; FLT-5)", fr.text === "" ? 1 : 0, 1, 0);
fr = flt("refused: words that read like a refusal", {"filter.message": 4}, undefined, "ok");
check("FLT-5: a reply at the level ok is not shown, whatever its words (1 = empty)", fr.text === "" ? 1 : 0, 1, 0);
fr = flt("a reply taken with a reservation", {"filter.message": 4}, undefined, "warning");
check("FLT-5: a reply at the level warning: shown in the caution colour (1 = yes)",
      fr.text === "a reply taken with a reservation" && !fr.error && msg().className.includes("status-warning") ? 1 : 0, 1, 0);
const NOSTABLE = "the design is not stable";
fr = flt(NOSTABLE, {"filter.message": 4}, undefined, "error");
check("this page's 'the design is not stable': shown, error colour (1 = yes; FLT-5)",
      fr.text === NOSTABLE && fr.error ? 1 : 0, 1, 0);
const MIXED = "applied: compensation, 3 biquads; input 2: the filter and the equaliser need more than 16 sections";
fr = flt(MIXED, {"filter.message": 4}, undefined, "error");
check("an input that could not load among applied ones: shown as a refusal (1 = yes)", fr.text === MIXED && fr.error ? 1 : 0,
      1, 0);
fr = flt("refused: no input filter", {"filter.message": 9}, undefined, "error");
check("a refusal of the Calibration page's compensation (page 9): not shown here (1 = empty; FLT-6)", fr.text === "" ? 1 : 0,
      1, 0);
fr = flt("refused: no input filter", {}, undefined, "error");
check("no tag in a tagging state (the gateway's own, a reload of the filters at a new rate): shown (1 = yes)",
      fr.text === "refused: no input filter" && fr.error ? 1 : 0, 1, 0);
fr = flt("refused: no input filter", {"filter.message": -2}, undefined, "error");
check("a reply tagged -2, a request over an HTTP route: not shown (1 = empty)", fr.text === "" ? 1 : 0, 1, 0);
fr = flt("refused: no input filter", undefined, undefined, "error");
check("a state without replies: shown as before (1 = yes)", fr.text === "refused: no input filter" ? 1 : 0, 1, 0);
const REQ = "12:00:00: a filter request was not understood (ValueError: invalid literal for int() with base 10: 'x')";
fr = flt("", {request_message: 4}, {request_message: REQ});
check("this page's request not understood: on the reply line, error colour (1 = yes; SHR-6)",
      fr.text === REQ && fr.error ? 1 : 0, 1, 0);
fr = flt("", {request_message: 2}, {request_message: REQ});
check("page 2's request not understood: not shown here (1 = empty)", fr.text === "" ? 1 : 0, 1, 0);
fr = flt(NOSTABLE, undefined, {request_message: REQ}, "error");
check("a state without replies: both, the request first (1 = yes)", fr.text === REQ + " " + NOSTABLE ? 1 : 0, 1, 0);
deliver(stateMsg());
// FLT-18: with one channel chosen, the line of the filter in force names that channel's filter, as the readouts do.
run("ws").readyState = 1;
const perChannel = stateMsg("");
perChannel.filter.active = true;
perChannel.filter.summary = "different on each channel";
perChannel.filter.channels = {"0": {summary: "high-pass 20 Hz (Butterworth, order 4)",
                                    cfg: {highpass: side(true, 20), lowpass: side(false, 20000)}}};
deliver(perChannel);
const applied = () => elements["f-applied"].textContent;
check(`FLT-18: the same filter on every channel: the gateway's summary ("${applied()}") (1 = yes)`,
      applied() === "Applied: different on each channel" ? 1 : 0, 1, 0);
elements["f-same"].checked = false;
fire("f-same", "change");
check(`FLT-18: input 1 chosen: its own filter ("${applied()}") (1 = yes)`,
      applied() === "Input 1: high-pass 20 Hz (Butterworth, order 4)" && elements["f-applied"].title === applied()
          ? 1 : 0, 1, 0);
elements["f-channel"].value = "1";
fire("f-channel", "change");
check(`FLT-18: input 2 chosen, which has none: ("${applied()}") (1 = 'Input 2: no filter')`,
      applied() === "Input 2: no filter" ? 1 : 0, 1, 0);
deliver(perChannel);
check("FLT-18: the next state message keeps the chosen channel's line (1 = yes)", applied() === "Input 2: no filter" ? 1 : 0,
      1, 0);
// FLT-17: the button that acts at once names what it switches off, and says in its title that it needs no Apply
check(`FLT-17: input 2 chosen: the button reads 'Switch off input 2' ("${elements["f-off"].textContent}") (1 = yes)`,
      elements["f-off"].textContent === "Switch off input 2" ? 1 : 0, 1, 0);
let n0 = sent.length;
fire("f-off", "click");
m = last("off");
check("FLT-17: Switch off input 2 sends off for input 2 alone, at once (1 = yes)",
      sent.length === n0 + 1 && m && JSON.stringify(m.channels) === "[1]" ? 1 : 0, 1, 0);
elements["f-same"].checked = true;
fire("f-same", "change");
check("FLT-18: back to the same filter on every channel: 'Applied: …' again (1 = yes)",
      applied() === "Applied: different on each channel" ? 1 : 0, 1, 0);
check(`FLT-17: every channel: the button reads 'Switch off' ("${elements["f-off"].textContent}") (1 = yes)`,
      elements["f-off"].textContent === "Switch off" ? 1 : 0, 1, 0);
n0 = sent.length;
fire("f-off", "click");
m = last("off");
check("FLT-17: Switch off sends off for every channel (no channels) (1 = yes)",
      sent.length === n0 + 1 && m && !("channels" in m) ? 1 : 0, 1, 0);
check("FLT-17: its title says it acts at once, without Apply (1 = yes)",
      /<button type="button" id="f-off" title="Acts at once: switches the filter off without Apply">Switch off<\/button>/
          .test(html) && !html.includes("All off") ? 1 : 0, 1, 0);

// FLT-13: the presets' short labels come from the gateway; what each sets and why are in the Preset list's bubble,
// written from the gateway's settings; no commercial instrument is named
const presetText = elements["f-preset-about"].textContent;
check(`FLT-13: the Preset list's bubble ("${presetText}") (1 = yes)`,
      presetText === "A preset fills in the High-pass and Low-pass panels, leaving the Imported coefficients and the " +
      "channels as they are; Apply loads them. Audio band, 20 Hz to 20 kHz: high-pass Butterworth, order 4, corner " +
      "(-3 dB) at 20 Hz; low-pass Butterworth, order 8, corner (-3 dB) at 20 kHz. The audio band." ? 1 : 0, 1, 0);
check("FLT-13: its icon shown once the bubble is written (1 = yes)", elements["f-preset-about-i"].hidden ? 0 : 1, 1, 0);
const filtersJs = fs.readFileSync(path.join(WEB, "filters.js"), "utf8");
check("FLT-13: no commercial instrument named on the page (1 = yes)",
      ![html, filtersJs].some(t => /APx|Audio Precision|HP's|Hewlett|Keysight|Agilent/.test(t)) ? 1 : 0, 1, 0);

// FLT-20: the group delay's axis is logarithmic and its ticks read in s, ms and µs: its unit says "s, log scale".
const gdTexts = [];
elements["f-gd"].getContext().fillText = text => gdTexts.push(String(text));
elements["f-show-gd"].checked = true;
fire("f-show-gd", "change");
check(`FLT-20: the group delay's unit (${gdTexts.filter(t => /s/.test(t) && !/^[\d.]+ ?[mµ]?s$/.test(t)).join(" | ")}) ` +
      "(1 = 's, log scale', no 'log10')", gdTexts.includes("s, log scale") && !gdTexts.some(t => /log10/.test(t)) ? 1 : 0,
      1, 0);

// FLT-11: the Impulse and Step plots' headings are their titles alone; the captions sit behind information icons.
const head = id => (new RegExp(`<div class="panel plot" id="${id}">\\s*<div class="plot-head">([\\s\\S]*?)</div>`)
    .exec(html) || [])[1] || "";
for (const [id, title, bubble] of [["f-imp-panel", "Impulse response", "f-imp-about"],
                                   ["f-step-panel", "Step response", "f-step-about"]]) {
    const h = head(id);
    check(`FLT-11: ${title}: the heading holds its title and an information icon, no caption (1 = yes)`,
          h.startsWith(`<h2>${title}<button type="button" class="info" id="${bubble}-i" data-info="${bubble}"`) &&
          !/<span class="small">/.test(h) ? 1 : 0, 1, 0);
    check(`FLT-11: ${title}: its bubble says what the plot shows, samples along the top (1 = yes)`,
          new RegExp(`id="${bubble}" class="info-pop[^"]*" popover="manual">[^]*?samples along the top`).test(h) ? 1 : 0, 1, 0);
}

// FLT-2: the engine's line is one reserved line: empty while the filter runs as applied, "Settling …" while it settles,
// a filter set for another sample rate in the caution colour.
console.log("the engine's line, the readouts, the cursor's readout, one-line labels");
const engineLine = engine => {
    const s = stateMsg("");
    s.filter.active = true;
    s.filter.engine = {"0": Object.assign({set: true, settled: true, other_rate: false}, engine)};
    deliver(s);
    return {text: elements["f-engine"].textContent, cls: elements["f-engine"].className};
};
let el2 = engineLine({});
check(`FLT-2: the filter running as applied: the engine's line empty ("${el2.text}") (1 = yes)`,
      el2.text === "" && el2.cls === "small msg-line" ? 1 : 0, 1, 0);
el2 = engineLine({settled: false});
check("FLT-2: settling: 'Settling after the last change.' in the text colour (1 = yes)",
      el2.text === "Settling after the last change." && !/status-/.test(el2.cls) ? 1 : 0, 1, 0);
el2 = engineLine({other_rate: true});
check("FLT-2: set for another rate: said in the caution colour on its one line (1 = yes)",
      el2.text.startsWith("Set for another sample rate:") && el2.cls === "small msg-line status-warning" ? 1 : 0, 1, 0);
check("FLT-2: the line is one reserved line in the markup (1 = yes)", /<p id="f-engine" class="small msg-line"><\/p>/.test(html) ? 1 : 0,
      1, 0);

// FLT-8: the readouts are a fixed table of six rows, a column per filter, numbers in fixed formats, "-" for none, and
// the edited filter's problem on the two reserved lines under it.
const roIds = [...html.matchAll(/id="f-ro-(\w+)-a"/g)].map(m => m[1]);
check(`FLT-8: six rows in the markup (${roIds.join(", ")}) (1 = yes)`,
      roIds.join(",") === "enbw,settle,hp,lp,over,rise" && /<p id="f-problem" class="small msg-line-2 status-error"><\/p>/.test(html)
          ? 1 : 0, 1, 0);
const F = [10, 100, 1000, 10000];
const plotsA = {f: F, mag_db: [-40, -3.01, 0, -1], phase_deg: [170, 90, 0, -45], group_delay_s: [0.01, 0.002, 0.0005, 0.0001],
                enbw_hz: 19980.4567, settle_s: 0.0005, gain_at_corner_db: {highpass: -3.0103, lowpass: -3},
                lowpass_overshoot_pct: 0.34, lowpass_rise_s: 1.8e-5};
deliver({type: "filter_view", fs: 48000, applied: {cfg: cfgA, summary: "high-pass 20 Hz (Butterworth, order 2)", plots: plotsA},
         preview: {cfg: cfgB, summary: "high-pass 40 Hz", problems: ["the design is not stable"], plots: null}});
const ro = id => elements[`f-ro-${id}`].textContent;
check(`FLT-8: the applied column (${["enbw", "settle", "hp", "lp", "over", "rise"].map(r => ro(r + "-a")).join(" | ")}) (1 = fixed formats)`,
      ro("enbw-a") === "19980.5" && ro("settle-a") === "0.500" && ro("hp-a") === "-3.01" && ro("lp-a") === "-3.00" &&
      ro("over-a") === "0.34" && ro("rise-a") === "0.018" ? 1 : 0, 1, 0);
// LAY-8: the units in the rows' names, the values fitted to 10 characters
// the names read with their non-breaking spaces (REN-17) as spaces
const roHtml = html.replace(/&nbsp;/g, " ");
check("LAY-8: each row's name carries its unit (1 = Hz, ms, dB, dB, %, ms)",
      /Noise bandwidth \(Hz\)/.test(roHtml) && /Settles to 80 dB \(ms\)/.test(roHtml) && /high-pass corner \(dB\)</.test(roHtml) &&
      /low-pass corner \(dB\)</.test(roHtml) && /overshoot \(%\)</.test(roHtml) && /10 to 90 % \(ms\)</.test(roHtml) ? 1 : 0, 1, 0);
check("REN-17: '10 to 90 %' and each unit kept with the word before it (1 = yes)",
      /10&nbsp;to&nbsp;90&nbsp;%&nbsp;\(ms\)/.test(html) && /corner&nbsp;\(dB\)/.test(html) ? 1 : 0, 1, 0);
check(`LAY-8: a settling time of 1234.5678 s fitted to 10 characters, a decimal dropped ("${run("fMs(1234.5678)")}"; ` +
      "1 = 1234567.80)", run("fMs(1234.5678)") === "1234567.80" ? 1 : 0, 1, 0);
check("FLT-8: the edited column with a problem: every row '-', the problem under the table (1 = yes)",
      ["enbw", "settle", "hp", "lp", "over", "rise"].every(r => ro(r + "-e") === "-") &&
      elements["f-problem"].textContent === "Being edited: the design is not stable" ? 1 : 0, 1, 0);
check("FLT-8: each column's heading names its filter in its title (1 = yes)",
      elements["f-ro-applied"].title === "high-pass 20 Hz (Butterworth, order 2)" && elements["f-ro-edited"].title === "high-pass 40 Hz"
          ? 1 : 0, 1, 0);
const noLp = Object.assign({}, plotsA, {gain_at_corner_db: {highpass: -3.0103}, lowpass_overshoot_pct: undefined, lowpass_rise_s: undefined});
deliver({type: "filter_view", fs: 48000, applied: {cfg: cfgA, summary: "high-pass 20 Hz", plots: noLp},
         preview: {cfg: cfgA, summary: "high-pass 20 Hz", problems: [], plots: noLp}});
check("FLT-8: without a low-pass its rows read '-', the rows stay (1 = yes)",
      ro("lp-a") === "-" && ro("over-e") === "-" && ro("rise-a") === "-" && ro("hp-e") === "-3.01" &&
      elements["f-problem"].textContent === "" ? 1 : 0, 1, 0);

// FLT-9: the cursor's readout in the heading of the plot the pointer is on, in fixed formats, "being edited" as the legend.
deliver({type: "filter_view", fs: 48000, applied: {cfg: cfgA, summary: "a", plots: plotsA},
         preview: {cfg: cfgB, summary: "b", problems: [], plots: plotsA}});
run("hoverF = 1000; hoverPlot = 'phase'; cursorReadout();");
const curText = id => elements[id].innerHTML.replace(/<[^>]*>/g, "");
check(`FLT-9: on the Phase plot, its heading reads it ("${curText("f-cursor-phase")}") (1 = yes)`,
      curText("f-cursor-phase") === "1000.0 Hz: applied 0.00 dB, 0.0°, 500.000 µs; being edited 0.00 dB, 0.0°, 500.000 µs" &&
      elements["f-cursor-phase"].title === curText("f-cursor-phase") && curText("f-cursor") === "" ? 1 : 0, 1, 0);
check("FLT-9: the numbers in fixed-width boxes (1 = yes)",
      (elements["f-cursor-phase"].innerHTML.match(/class="fw"/g) || []).length === 7 ? 1 : 0, 1, 0);
run("hoverF = 100; hoverPlot = 'mag'; cursorReadout();");
check(`FLT-9: on the Magnitude plot ("${curText("f-cursor")}") (1 = there, the Phase heading empty)`,
      curText("f-cursor").startsWith("100.0 Hz: applied -3.01 dB, 90.0°, 2.000 ms; being edited") &&
      curText("f-cursor-phase") === "" ? 1 : 0, 1, 0);
run("hoverF = null; hoverPlot = null; cursorReadout();");
check("FLT-9: the pointer gone: every heading's readout empty (1 = yes)",
      curText("f-cursor") + curText("f-cursor-phase") + curText("f-cursor-gd") === "" ? 1 : 0, 1, 0);

// FLT-12: the corner labels and the same-filter tick box on one line each (cut with an ellipsis, the text as title).
check("FLT-12: the corner labels are one line, with their titles (1 = yes)",
      (html.match(/<label for="f-(high|low)pass-corner" class="f-oneline" title="Corner, -3 dB \(Hz\)">/g) || []).length === 2
          ? 1 : 0, 1, 0);
check("FLT-12: the same-filter tick box on one line across the form (1 = yes)",
      /<label class="small f-oneline f-wide" title="The same filter on every channel"><input type="checkbox" id="f-same" checked> The same filter on every channel<\/label>/
          .test(html) && /\.form > \.f-wide \{ grid-column: 1 \/ -1; \}/.test(html) ? 1 : 0, 1, 0);

// FLT-19: the descriptions per side, and the Gaussian FIR's Order row hidden
elements["f-highpass-on"].checked = true;
elements["f-highpass-type"].value = "butterworth";
fire("f-highpass-type", "change");
check("FLT-19: the high-pass Butterworth's description gives its undershoot, not a low-pass overshoot (1 = yes)",
      /undershoots by 35 % of the step at order 4/.test(elements["f-highpass-desc"].textContent) &&
          !/16 %/.test(elements["f-highpass-desc"].textContent) ? 1 : 0, 1, 0);
elements["f-lowpass-on"].checked = true;
elements["f-lowpass-type"].value = "butterworth";
fire("f-lowpass-type", "change");
check("FLT-19: the low-pass Butterworth's keeps its overshoot (1 = yes)",
      /16 % at order 8/.test(elements["f-lowpass-desc"].textContent) ? 1 : 0, 1, 0);
check("FLT-19: with Butterworth the Order row shows (1 = yes)",
      !elements["f-lowpass-order"].hidden && !elements["f-lowpass-order-label"].hidden ? 1 : 0, 1, 0);
elements["f-lowpass-type"].value = "gaussian";
fire("f-lowpass-type", "change");
check("FLT-19: with the Gaussian FIR the Order row is hidden, list and label (1 = yes)",
      elements["f-lowpass-order"].hidden && elements["f-lowpass-order-label"].hidden ? 1 : 0, 1, 0);
elements["f-lowpass-type"].value = "butterworth";
fire("f-lowpass-type", "change");

// The imported coefficients (interfaces.md, Section 32): the editor's fields in the panel, sent with the sides.
console.log("imported coefficients");
m = last("preview");
check("while the panel is off the preview carries imported: {on: false} (1 = yes)",
      m.imported && m.imported.on === false && Object.keys(m.imported).length === 1 ? 1 : 0, 1, 0);
check("its fields are disabled while it is off (1 = yes)",
      elements["f-co-form"].disabled && elements["f-co-fir"].disabled && elements["f-co-gain"].disabled ? 1 : 0, 1, 0);
elements["f-co-on"].checked = true;
fire("f-co-on", "change");
m = last("preview");
check("ticked: enabled, and the preview carries one tap of 1 designed at the input's rate, 48 kHz (1 = yes)",
      !elements["f-co-fir"].disabled && m.imported.on && m.imported.form === "fir" && m.imported.fir.join() === "1" &&
          m.imported.fs_hz === 48000 && m.imported.gain === 1 ? 1 : 0, 1, 0);
elements["f-co-fir"].value = "b = [0.25 0.5 0.25];";
fire("f-co-fir", "input");
m = last("preview");
check("taps typed as MATLAB writes them are sent: 0.25, 0.5, 0.25 (1 = yes)",
      m.imported.fir.join() === "0.25,0.5,0.25" ? 1 : 0, 1, 0);
elements["f-co-gain"].value = "0.5 4";
fire("f-co-gain", "input");
check("a gain of several numbers is their product, 2 (1 = yes)", last("preview").imported.gain === 2 ? 1 : 0, 1, 0);
elements["f-co-form"].value = "sos";
fire("f-co-form", "change");
m = last("preview");
check("another form: a box for the sections, the taps dropped from what is sent (1 = yes)",
      elements["f-co-sos"] && m.imported.form === "sos" && !("fir" in m.imported) ? 1 : 0, 1, 0);
elements["f-co-sos"].value = "1, 2, 1, 1, -0.5, 0.25";
fire("f-co-sos", "input");
fire("f-apply", "click");
m = last("apply");
check("Apply sends the sections with the sides (1 = yes)",
      m && m.imported.on && m.imported.sos.length === 1 && m.imported.sos[0].join() === "1,2,1,1,-0.5,0.25" &&
          m.highpass.on ? 1 : 0, 1, 0);
const st = stateMsg();
st.filter.channels = {0: {summary: "imported FIR, 2 taps", cfg: {highpass: {on: false}, lowpass: {on: false},
    imported: {on: true, form: "fir", fs_hz: 48000, gain: 3, label: "lp.csv", fir: [1, -2]}}}};
deliver(st);
fire("f-revert", "click");
m = last("preview");
check("Revert to an applied filter with an imported part: ticked, its taps in the box and sent (1 = yes)",
      elements["f-co-on"].checked && elements["f-co-fir"].value === "1\n-2" && elements["f-co-gain"].value === "3" &&
          m.imported.fir.join() === "1,-2" && m.imported.label === "lp.csv" ? 1 : 0, 1, 0);
// A filter applied elsewhere (another page, a preset; plan Section 86.14) comes into a form that shows the filter applied
// before, and leaves an edit pending as it is.
{
    const applied = cfg => { const s = stateMsg(); s.filter.channels = {0: {summary: "x", cfg}}; return s; };
    const hp = (corner, on = true) => ({highpass: {on, type: "butterworth", order: 2, corner_hz: corner},
                                        lowpass: {on: false}});
    deliver(applied(hp(30)));
    fire("f-revert", "click");
    deliver({type: "filter_view", fs: 48000, applied: {cfg: hp(30)}, preview: {cfg: hp(30)}});  // the form as applied
    deliver(applied(hp(80)));
    check("a filter applied elsewhere comes into a form that showed the applied one (corner, Hz)",
          Number(elements["f-highpass-corner"].value), 80, 0);
    deliver({type: "filter_view", fs: 48000, applied: {cfg: hp(80)}, preview: {cfg: hp(55)}});  // an edit pending
    elements["f-highpass-corner"].value = "55";
    deliver(applied(hp(120)));
    check("  an edit pending stays as typed (corner, Hz)", Number(elements["f-highpass-corner"].value), 55, 0);
}
const html2 = fs.readFileSync(path.join(WEB, "filters.html"), "utf8");
check("filters.html loads coeffparse.js before filters.js (1 = yes)",
      html2.indexOf("/static/coeffparse.js") > 0 && html2.indexOf("/static/coeffparse.js") < html2.indexOf("/static/filters.js")
          ? 1 : 0, 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
