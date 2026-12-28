// Runs the impedance page's script (web/plot.js, web/impedance_equations.js, web/impedance.js and web/save.js) in Node
// against a stand-in for the browser's document, canvas, WebSocket and fetch, feeds it the gateway's messages (state
// with its impedance field, impedance_status and impedance_spot), and checks what the page shows and allows: Cancel only
// for this page's own sweep, every Measure greyed while another page's run holds the engine, the progress bar only for
// this page's runs, a calibration step whose frequencies are missing (an imported set) shown without stopping the
// page, the spot heading keeping its class that cuts it with an ellipsis, with the full text as its title, the steps'
// status in three lines (IMP-14), a skipped step named so in the definitions (IMP-29), Snapshot without a sweep (IMP-36),
// the cursor readout's default (IMP-18), and numbers beyond the SI prefixes and times of day in 24 hours (IMP-33). Then
// each panel's reply (interfaces.md, Section 13.1; ui_audit.md, IMP-2): on its own reserved line (the Sweep panel's,
// the Fixture calibration panel's, the sets', the spot's) or in its step's row, only this page's own (replies by origin), only
// a refusal or a warning by the gateway's level, never in another panel; the progress on a line of its own, so that a
// warning of other signals stays (IMP-3); the device's other settings with the result and the skipped-steps line kept
// in its room (IMP-15); the Snapshot reply through save.js, not overwritten (IMP-5); a file that cannot be imported
// named until the next action on the sets panel (IMP-6); Import ZMA (framework_plan.md, Section 169): the file sent as
// device_import, one too large refused on the Sweep panel's line, an imported file's result bar and the readouts it
// has none for. No browser, gateway or engine is used; drawing calls are
// recorded, not rendered.
//
//     node frontend/checks/impedance_page_check.js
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
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value "${value}", reference "${reference}"`);
}

// ---- stand-ins ----------------------------------------------------------------------------------------------------
function mockContext() {
    return new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "measureText") return text => ({width: 7 * String(text).length});
            return () => {};
        },
        set(t, k, v) { t[k] = v; return true; },
    });
}

// An element: value, state, text, classes (classList kept in step with className), children for the few the page
// builds (the outputs' boxes, the calibration steps' rows), listeners by event type.
const elements = {};
function element(id, props = {}) {
    const el = {id, tagName: props.tagName || "", value: "", checked: false, textContent: "", title: "", hidden: false,
        disabled: false, style: {}, dataset: {}, options: [], children: [], offsetParent: {}, max: 1, listeners: {},
        className: "",
        addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
        dispatch(type, ev = {}) { for (const fn of this.listeners[type] || []) fn(Object.assign({target: this}, ev)); },
        replaceChildren(...kids) {
            this.children = kids;
            this.options = kids.filter(k => k && k.isOption);
            if (this.options.length && !this.options.some(o => o.value === this.value)) this.value = this.options[0].value;
        },
        append(...kids) { this.children.push(...kids); },
        get childElementCount() { return this.children.filter(k => typeof k === "object").length; },
        querySelectorAll(sel) {
            const out = [], walk = e => { for (const k of e.children || []) if (typeof k === "object") {
                if (k.tagName === sel) out.push(k);
                walk(k);
            } };
            walk(this);
            return out;
        },
        getContext() { return this.ctx || (this.ctx = mockContext()); },
        getBoundingClientRect: () => ({left: 0, top: 0, width: 600, height: 240}),
        setAttribute() {}, click() { this.dispatch("click"); },
    };
    el.classList = {
        list: () => el.className.split(/\s+/).filter(Boolean),
        add(...c) { el.className = [...new Set([...this.list(), ...c])].join(" "); },
        remove(...c) { el.className = this.list().filter(x => !c.includes(x)).join(" "); },
        toggle(c, on) {
            const want = on === undefined ? !this.contains(c) : Boolean(on);
            if (want) this.add(c); else this.remove(c);
            return want;
        },
        contains(c) { return this.list().includes(c); },
    };
    Object.defineProperty(el, "innerHTML", {
        get() { return this._html || ""; },
        set(v) { this._html = String(v); this.textContent = String(v).replace(/<[^>]*>/g, ""); },
    });
    Object.assign(el, props);
    if (id) elements[id] = el;
    return el;
}

// Element defaults from impedance.html: the classes, value and state of every tag with an id, the selected option of
// every list.
const html = fs.readFileSync(path.join(WEB, "impedance.html"), "utf8");
function attrsOf(text) {
    const a = {};
    for (const m of text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}
for (const m of html.matchAll(/<(\w+)\b([^>]*\bid="[\w-]+"[^>]*)>/g)) {
    const a = attrsOf(m[2]);
    const props = {tagName: m[1], className: typeof a.class === "string" ? a.class : "", hidden: a.hidden !== undefined,
                   disabled: a.disabled !== undefined, title: typeof a.title === "string" ? a.title : "", attrs: a};
    const vis = typeof a.style === "string" && /visibility:\s*hidden/.test(a.style);
    if (vis) props.style = {visibility: "hidden"};
    if (m[1] === "input" && a.type === "checkbox") props.checked = a.checked !== undefined;
    else if (typeof a.value === "string") props.value = a.value;
    if (typeof a.max === "string") props.max = Number(a.max);
    element(a.id, props);
}
for (const m of html.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
    const a = attrsOf(m[1]);
    const opts = [...m[2].matchAll(/<option value="([^"]*)"( selected)?/g)].map(o => ({value: o[1], isOption: true,
                                                                                    selected: Boolean(o[2])}));
    const sel = opts.find(o => o.selected) || opts[0];
    Object.assign(elements[a.id], {options: opts, value: sel ? sel.value : ""});
}

const sockets = [];
class FakeSocket {
    constructor() { this.readyState = 1; this.sent = []; this.listeners = {}; sockets.push(this); }
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    send(m) { this.sent.push(JSON.parse(m)); }
    fire(type, ev = {}) { for (const fn of this.listeners[type] || []) fn(ev); }
}
FakeSocket.OPEN = 1;
const intervals = [];
const selected = {};
function Option(text, value) { return {text, value, isOption: true}; }
// The elements of impedance.html that carry an attribute, for a selector "[name]" (save.js finds the Snapshot button
// and its line so).
const byAttr = sel => {
    const name = (sel.match(/^\[([\w-]+)\]$/) || [])[1];
    return name ? Object.values(elements).filter(e => e.attrs && e.attrs[name] !== undefined) : null;
};
// The gateway's answer to POST /api/snapshot (files.cpp, files_snapshot_route), and the requests the page made.
let snapshotAnswer = {message: "", level: "ok"};
const fetched = [];
const sandbox = {
    console,
    window: {devicePixelRatio: 1},
    location: {host: "127.0.0.1:8765", pathname: "/impedance", protocol: "http:"},
    document: {
        getElementById: id => elements[id] || element(id),
        createElement: tag => element("", {tagName: tag}),
        querySelector: sel => (byAttr(sel) ? byAttr(sel)[0] || null :
            selected[sel] || (selected[sel] = element("", {}))),
        querySelectorAll: sel => byAttr(sel) || [],
        documentElement: {},
        activeElement: null,
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => cb(),
    setTimeout: () => {}, clearTimeout: () => {},
    setInterval: fn => { intervals.push(fn); return intervals.length; },
    WebSocket: FakeSocket,
    Option,
    TextEncoder,  // the size of a ZMA file's message (Import ZMA, Section 169)
    confirm: () => true,
    fetch: async (url, opts) => {
        fetched.push(`${(opts && opts.method) || "GET"} ${url}`);
        return {json: async () => snapshotAnswer};
    },
};
vm.createContext(sandbox);
// in the order impedance.html loads them (header.js's status line below)
for (const f of ["display.js", "plot.js", "replies.js", "units.js", "impedance_equations.js",
                 "auto_level_ui.js", "colormaps.js", "nyquist_popup.js", "impedance.js", "save.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
// The shared header's status line (web/header.js, its part "the status line"), through which the page writes the
// header's status and its own state (interfaces.md, Section 8.3); it runs after the page's scripts, as header.js loads
// last.
const headerJs = fs.readFileSync(path.join(WEB, "header.js"), "utf8");
vm.runInContext("(() => { const $ = id => document.getElementById(id);\n" + headerJs.slice(
    headerJs.indexOf("    // ---- the status line"), headerJs.indexOf("    // ---- the current page")) + "})();",
    sandbox, {filename: "header.js, the status line"});
const pageState = () => (sandbox.ScmHeader.last || {}).pageState;
const $ = name => elements["imp-" + name];
const socket = sockets[sockets.length - 1];
socket.fire("open");
// A message from the gateway; an exception thrown by the page's handler is returned (null when there is none).
function deliver(m) {
    try { socket.fire("message", {data: JSON.stringify(m)}); return null; } catch (e) { return e; }
}

// ---- the gateway's messages ----------------------------------------------------------------------------------------
// The state as the gateway sends it, with the impedance field of gateway/src/impedance.cpp (impedance_state): two
// running streams of one rate and two inputs, and the FRA's phase as last polled. `said` gives panels' replies as
// {panel: [text, level]} (device, thru, open, short, load, calibration, sets and spot), `replies` the state's tags.
const stream = dir => ({direction: dir, device: "test device", state: "running", rate: 48000, channels: 2});
const step = (extra = {}) => Object.assign({measured: false, skipped: false, measured_at: null, points: 0, f_lo: null,
                                            f_hi: null, check: "", differs: [], found: ""}, extra);
const PANELS = ["device", "thru", "open", "short", "load", "calibration", "sets"];
function stateMsg({phase = "idle", pending = null, steps = {}, said = {}, spotOn = false, replies} = {}) {
    const s = {type: "state", status: "running", level: "ok", engine: {pid: 1}, fra_available: true, fra_phase: phase,
        input: stream("input"), output: stream("output"),
        impedance: {
            cfg: {mode: "series", u1: 0, u2: 1, input_type: "line", outputs: 1, dbfs: -20, low_hz: 20, high_hz: 20000,
                  points: 21, settle_ms: 70, dwell_ms: 240, r: {ohm: 100, extra: "c", c_pf: 0, l_nh: 0},
                  std: {ohm: 1000, extra: "c", c_pf: 0.5, l_nh: 0},
                  skip: {thru: false, open: false, short: false, load: false}, interp: "linear", spot_hz: 1000,
                  spot_tau: 0.1, set_name: "", set_comment: ""},
            steps: Object.assign({thru: step(), open: step(), short: step(), load: step()}, steps),
            used: [], pending, device: null,
            spot: {on: spotOn, message: said.spot ? said.spot[0] : "", level: said.spot ? said.spot[1] : "ok",
                   demods: [7, 8]},
            sets: [],
            messages: Object.fromEntries(PANELS.map(p => [p, said[p] ? said[p][0] : ""])),
            levels: Object.fromEntries(PANELS.map(p => [p, said[p] ? said[p][1] : "ok"])),
            message: "", level: "ok", input_types: {mic: 3000, line: 60000, instrument: 1e6},
            limits: {ratio_low: 0.01, ratio_high: 100, coherence: 0.9},
        }};
    if (replies !== undefined) s.replies = replies;
    return s;
}
const STEPS = ["thru", "open", "short", "load"];
const stepsDisabled = () => STEPS.filter(s => elements["imp-measure-" + s].disabled).length;

// ---- IMP-20: Cancel and Measure while a sweep runs -------------------------------------------------------------------
console.log("a sweep that holds the engine (IMP-20)");
let err = deliver(stateMsg());
check("idle: the state is shown without an exception (1 = none)", err ? 0 : 1, 1, 0);
check("idle: Cancel greyed (1 = yes)", $("cancel").disabled ? 1 : 0, 1, 0);
check("idle: Measure device usable (0 = not greyed)", $("measure").disabled ? 1 : 0, 0, 0);
check("idle: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 0, 0);
deliver(stateMsg({phase: "measuring"}));
check("the FRA page's run measuring: Cancel greyed, it is not this page's run (1 = yes)", $("cancel").disabled ? 1 : 0, 1, 0);
check("the FRA page's run measuring: Measure device greyed (1 = yes)", $("measure").disabled ? 1 : 0, 1, 0);
check("the FRA page's run measuring: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 4, 0);
checkText("the FRA page's run measuring: the page's message", $("message").textContent,
          "The FRA page's measurement holds the engine.");
deliver(stateMsg({phase: "measuring", said: {device: ["The device's sweep is in (run 5).", "ok"]}}));
checkText("the FRA page's run measuring after an earlier ok message: the page still says FRA holds the engine",
          $("message").textContent, "The FRA page's measurement holds the engine.");
deliver(stateMsg({phase: "measuring", said: {device: ["The FRA page's measurement holds the engine.", "error"]}}));
check("the FRA page's run measuring, this page's Measure device refused: the refusal, in the error colour (1 = yes)",
      $("message").textContent === "The FRA page's measurement holds the engine." &&
      $("message").classList.contains("status-error") ? 1 : 0, 1, 0);
deliver(stateMsg({phase: "aligning"}));
check("the FRA page's run aligning: Cancel greyed (1 = yes)", $("cancel").disabled ? 1 : 0, 1, 0);
checkText("the FRA page's run aligning: the header shows no state of this page's", pageState(), "");
check("the FRA page's run aligning: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 4, 0);
deliver(stateMsg({phase: "analyzing"}));
check("the FRA page's impulse run analyzing: Cancel greyed (1 = yes)", $("cancel").disabled ? 1 : 0, 1, 0);
check("the FRA page's impulse run analyzing: Measure device greyed (1 = yes)", $("measure").disabled ? 1 : 0, 1, 0);
check("the FRA page's impulse run analyzing: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 4, 0);
deliver(stateMsg({phase: "measuring", pending: "thru", said: {thru: ["Measuring the thru: 21 steps.", "ok"]}}));
check("this page's thru measuring: Cancel usable (0 = not greyed)", $("cancel").disabled ? 1 : 0, 0, 0);
checkText("this page's thru measuring: the header's status line says measuring", pageState(), "measuring");
checkText("and the line shows it while nothing is wrong", elements.status.textContent, "measuring");
check("this page's thru measuring: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 4, 0);
// IMP-28: an empty number field sends nothing and gets the gateway's value back
socket.sent.length = 0;
$("level").value = "";
$("level").dispatch("change");
check(`IMP-28: an empty stimulus peak sends no settings (${socket.sent.length} sent)`, socket.sent.length, 0, 0);
checkText("IMP-28: and gets the gateway's value back", String($("level").value), "-20");
$("points").value = "";
$("points").dispatch("change");
check(`IMP-28: an empty number of points sends no settings (${socket.sent.length} sent)`, socket.sent.length, 0, 0);
$("points").value = "31";
$("points").dispatch("change");
checkText("IMP-28: a number is sent as before", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "settings", points: 31}));
socket.sent.length = 0;
$("cancel").click();
checkText("this page's run: Cancel sends the page's cancel", socket.sent.map(m => `${m.type} ${m.action}`).join("; "),
          "impedance cancel");
deliver(stateMsg({phase: "complete"}));
check("the run complete: Cancel greyed again (1 = yes)", $("cancel").disabled ? 1 : 0, 1, 0);
checkText("the run complete: the header's page state gone", pageState(), "");
check("the run complete: the steps' Measure buttons usable (count of 4 greyed)", stepsDisabled(), 0, 0);

// ---- IMP-19: the progress bar ---------------------------------------------------------------------------------------
console.log("the progress bar (IMP-19)");
deliver({type: "impedance_status", run: 7, phase: "measuring", done: 10, total: 21, message: "ok", role: null});
check("the FRA page's run, 10 of 21 steps: the bar stays empty (value)", $("progress").value, 0, 0);
deliver({type: "impedance_status", run: 8, phase: "measuring", done: 3, total: 21, message: "ok", role: "thru"});
check("this page's thru, 3 of 21 steps: value", $("progress").value, 3, 0);
check("this page's thru, 3 of 21 steps: max", $("progress").max, 21, 0);
deliver({type: "impedance_status", run: 8, phase: "cancelled", done: 10, total: 21, message: "cancelled", role: "thru"});
check("this page's run cancelled (with role still set): the bar empty again (value)", $("progress").value, 0, 0);
deliver({type: "impedance_status", run: 8, phase: "complete", done: 21, total: 21, message: "ok", role: "thru"});
check("this page's run complete (with role still set): the bar empty again (value)", $("progress").value, 0, 0);
deliver({type: "impedance_status", run: 8, phase: "complete", done: 21, total: 21, message: "ok", role: null});
check("after the run (no role): the bar empty again (value)", $("progress").value, 0, 0);

// ---- IMP-35: a step without frequencies -------------------------------------------------------------------------------
console.log("an imported step whose frequencies are all missing (IMP-35)");
const now = Date.now() / 1000;
elements["imp-set-info"].textContent = "";
err = deliver(stateMsg({steps: {thru: step({measured: true, measured_at: now - 12, points: 21})}}));
check(`the state is shown without an exception (1 = none${err ? "; " + err.message : ""})`, err ? 0 : 1, 1, 0);
const thruText = elements["imp-status-thru"].textContent;
check(`the thru's status starts "measured 12 s ago, 21 points", with no "null" or "NaN" ("${thruText}"; 1 = yes)`,
      thruText.startsWith("measured 12 s ago, 21 points") && !/null|NaN|undefined/.test(thruText) ? 1 : 0, 1, 0);
checkText("the page went on to the sets after the steps (their line)", elements["imp-set-info"].textContent,
          "No set saved yet.");
err = null;
for (const fn of intervals) try { fn(); } catch (e) { err = e; }
check("the steps' ages every 5 s run without an exception (1 = none)", err ? 0 : 1, 1, 0);
err = deliver(stateMsg({steps: {open: step({measured: true, measured_at: now - 30, points: 21, f_lo: 20, f_hi: 20000})}}));
const openText = elements["imp-status-open"].textContent;
check(`a step with its frequencies: the range is shown ("${openText}"; 1 = 20.00 Hz to 20.00 kHz)`,
      !err && openText.includes("20.00 Hz to 20.00 kHz") ? 1 : 0, 1, 0);

// ---- IMP-11: the spot heading -----------------------------------------------------------------------------------------
console.log("the spot reading's heading (IMP-11)");
deliver(stateMsg({spotOn: true}));
const spot = (extra = {}) => Object.assign({type: "impedance_spot", time: now, freq_hz: 1000, settled: true,
    overload: false, ref_missing: false, window_s: 30, flags: 0, spread_ohm: 0.01,
    now: {abs: 100, phase_deg: 1, rs: 100, xs: 1, cs: 1e-6, ls: 1e-3, gp: 0.01, bp: 1e-4, cp: 1e-9, lp: 1, rp: 100,
          q: 0.01, d: 100},
    mean: {abs: 100, phase_deg: 1, rs: 100, xs: 1, cs: 1e-6, ls: 1e-3, gp: 0.01, bp: 1e-4, cp: 1e-9, lp: 1, rp: 100,
           q: 0.01, d: 100}}, extra);
err = deliver(spot());
const info = $("spot-info");
check("settled: no exception (1 = none)", err ? 0 : 1, 1, 0);
check(`settled: the heading keeps shrink, small and value ("${info.className}"; 1 = yes)`,
      ["shrink", "small", "value"].every(c => info.classList.contains(c)) ? 1 : 0, 1, 0);
checkText("settled: the full text as the heading's title", info.title, info.textContent);
const stripBefore = vm.runInContext("strip.length", sandbox);
deliver(spot({settled: false}));
// a reading before the lock-in settled is discarded (impedance_plan.md, Section 9.4)
check("settling: the reading not added to the strip chart (readings added)", vm.runInContext("strip.length", sandbox) - stripBefore, 0, 0);
check("settling: the table shows '-' for its values (1 = no number of the reading)",
      /<td class="num">-<\/td>/.test($("spot-table").innerHTML) && !/100\.00/.test($("spot-table").innerHTML) ? 1 : 0, 1, 0);
check(`settling: shrink kept and the caution colour ("${info.className}"; 1 = yes)`,
      info.classList.contains("shrink") && info.classList.contains("status-warning") &&
      !info.classList.contains("status-error") ? 1 : 0, 1, 0);
deliver(spot({overload: true}));
check(`overload: shrink kept and the error colour, not the caution colour ("${info.className}"; 1 = yes)`,
      info.classList.contains("shrink") && info.classList.contains("status-error") &&
      !info.classList.contains("status-warning") ? 1 : 0, 1, 0);
checkText("overload: the title follows the text", info.title, info.textContent);
err = deliver(spot({freq_hz: null, ref_missing: true}));
check(`a reading without a frequency: no exception (1 = none${err ? "; " + err.message : ""})`, err ? 0 : 1, 1, 0);
// IMP-30: spot flags are named even before any device sweep has provided result.flag_names
deliver(spot({flags: 1 | 64}));
check(`spot flags named without a device sweep ("${info.textContent}"; 1 = yes)`,
      info.textContent.includes("flags: ratio, input loading") ? 1 : 0, 1, 0);
// plan Section 57: Start saving / Stop saving on the Spot panel drives the lock-in's recording on disk
deliver(stateMsg({spotOn: true}));
check("saving: the button disabled without the lock-in's history on disk (1 = yes)", $("spot-rec").disabled ? 1 : 0, 1, 0);
// the Spot reading folds and opens; x clears its readings and asks the gateway to start the mean again (Section 9.5)
check("Spot reading open at the start (1 = not folded, the button shows the down arrow)",
      !$("spot-panel").className.includes("folded") && $("spot-fold").textContent === "\u25BE" ? 1 : 0, 1, 0);
$("spot-fold").click();
check("fold: folded to its heading (1 = class folded, the button shows the right arrow)",
      $("spot-panel").className.includes("folded") && $("spot-fold").textContent === "\u25B8" ? 1 : 0, 1, 0);
$("spot-fold").click();
check("open again (1 = not folded)", $("spot-panel").className.includes("folded") ? 0 : 1, 1, 0);
deliver(spot());
check("before x: the strip chart holds readings (1 = some)", vm.runInContext("strip.length", sandbox) > 0 ? 1 : 0, 1, 0);
socket.sent.length = 0;
$("spot-clear").click();
check("x: the strip chart emptied (readings)", vm.runInContext("strip.length", sandbox), 0, 0);
checkText("x: the gateway asked to start the spot's mean again", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "spot_clear"}));
const recState = rec => Object.assign(stateMsg({spotOn: true}), {lockin: {history_recording: rec, history_kept: 0}});
deliver(recState(false));
check("saving off: the button enabled (1 = yes)", $("spot-rec").disabled ? 0 : 1, 1, 0);
checkText("saving off: its label", $("spot-rec").textContent, "Start saving");
socket.sent.length = 0;
$("spot-rec").click();
checkText("saving off: a click asks the lock-in to save", JSON.stringify(socket.sent),
          JSON.stringify([{type: "lockin", history_record: true}]));
deliver(recState(true));
checkText("saving on: its label", $("spot-rec").textContent, "Stop saving");
socket.sent.length = 0;
$("spot-rec").click();
checkText("saving on: a click asks the lock-in to stop", JSON.stringify(socket.sent),
          JSON.stringify([{type: "lockin", history_record: false}]));
// IMP-31: a result with no frequencies clears old cursor readouts
$("abs-cursor").textContent = "1.000 kHz: 100.00 Ω";
$("nyquist-cursor").textContent = "1.000 kHz: 100.00 Ω, 0.0000 Ω j";
deliver({type: "impedance_result", f: []});
checkText("empty result clears |Z| cursor readout", $("abs-cursor").textContent, "");
checkText("empty result clears Nyquist cursor readout", $("nyquist-cursor").textContent, "");

// IMP-9: the phantom-power line keeps its one line of room for the other input types (visibility, not hidden).
const micState = stateMsg();
micState.impedance.cfg.input_type = "mic";
deliver(micState);
check("IMP-9: a microphone input shows the phantom-power line (1 = shown)",
      $("phantom").style.visibility === "" && !$("phantom").hidden ? 1 : 0, 1, 0);
deliver(stateMsg());
check("IMP-9: a line input hides it by visibility, its room kept (1 = yes)",
      $("phantom").style.visibility === "hidden" && !$("phantom").hidden ? 1 : 0, 1, 0);
// U2's type Custom (impedance_plan.md, Section 8.3): its resistance beside the list while Custom is chosen
check("Custom: a line input shows no resistance field (1 = row without the class custom)",
      $("type-row").className === "imp-type-row" ? 1 : 0, 1, 0);
socket.sent.length = 0;
$("input-type").value = "custom";
$("input-type").dispatch("change");
checkText("Custom chosen: the settings sent", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "settings", input_type: "custom"}));
check("Custom chosen: the row shows the resistance field at once (1 = class custom)",
      $("type-row").className === "imp-type-row custom" ? 1 : 0, 1, 0);
const customState = stateMsg();
customState.impedance.cfg.input_type = "custom";
customState.impedance.cfg.input_ohm = 60000;
deliver(customState);
checkText("Custom in the state: the field holds the gateway's resistance", String($("input-ohm").value), "60000");
check("Custom in the state: no phantom-power line (1 = hidden by visibility)",
      $("phantom").style.visibility === "hidden" ? 1 : 0, 1, 0);
socket.sent.length = 0;
$("input-ohm").value = "12000";
$("input-ohm").dispatch("change");
checkText("12000 entered: input_ohm sent", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "settings", input_ohm: 12000}));
// RACE-14 (race_audit.md, option 14-B): a member of a resistor's group goes alone, so that a member a stale state put
// back is not sent with it
socket.sent.length = 0;
$("std-c").value = "0.9";
$("std-c").dispatch("change");
checkText("RACE-14: a resistor's member is sent alone (the standard's C)", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "settings", std: {c_pf: 0.9}}));
socket.sent.length = 0;
$("input-ohm").value = "-5";
$("input-ohm").dispatch("change");
check(`-5 entered: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);
checkText("-5 entered: the field gets the gateway's value back", String($("input-ohm").value), "60000");
$("input-ohm").value = "";
$("input-ohm").dispatch("change");
check(`an empty field: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);
deliver(stateMsg());
check("Line again in the state: the field hidden (1 = row without the class custom)",
      $("type-row").className === "imp-type-row" ? 1 : 0, 1, 0);

// ---- each panel's reply (interfaces.md, Sections 8.3 and 13.1; ui_audit.md, decision 4, IMP-2, IMP-4, IMP-17) -------
// A panel's reply shows on its own line or in its step's row only when the state's replies name this page's connection
// for its path or do not tag it (the gateway's own), only a refusal (level error, the error colour) or a warning (level
// warning, the caution colour) by the gateway's level whatever its words, and never in another panel.
console.log("each panel's reply: by origin, by level, in its own panel (IMP-2, IMP-4, IMP-17)");
const LINES = {device: "message", calibration: "cal-message", sets: "sets-message", spot: "spot-message"};
// the Sweep panel's line grows with its text and is hidden while empty (impedance_plan.md, Section 9.3)
const RESERVED = {device: "imp-msg-grow", calibration: "msg-line", sets: "msg-line-2", spot: "msg-line"};
const pathOf = panel => panel === "spot" ? "impedance.spot.message" : "impedance.messages." + panel;
// a step's row: its three lines as [class, text]
const rowLines = s => [...elements["imp-status-" + s].innerHTML.matchAll(/<div class="([^"]*)">([^<]*)<\/div>/g)]
    .map(m => [m[1], m[2]]);
// every panel's line and every step's third line that shows text, other than the panel named
const elsewhere = panel => Object.entries(LINES).filter(([p, id]) => p !== panel && $(id).textContent).map(([p]) => p)
    .concat(STEPS.filter(s => s !== panel && rowLines(s)[2][1]));
{
    deliver({type: "page", id: 11});
    check("the page message is taken: this page is connection 11", vm.runInContext("ScmReplies.page", sandbox), 11, 0);
    const REF = "The sweep was refused: FRA needs input and output";
    for (const [panel, id] of Object.entries(LINES)) {
        const el = $(id), path = pathOf(panel);
        const show = (text, level, replies) => { deliver(stateMsg({said: {[panel]: [text, level]}, replies})); return el; };
        checkText(`${panel}: a refusal of page 3's request: not shown`, show(REF, "error", {[path]: 3}).textContent, "");
        show(REF, "error", {[path]: 11});
        checkText(`${panel}: the same refusal of this page's request: shown on its line`, el.textContent, REF);
        check(`${panel}:   in the error colour, ${panel === "device" ? "shown and growing with its text" : "its room kept"} ` +
              `(${RESERVED[panel]}), the full text as its title (1 = yes)`,
              el.classList.contains("status-error") && el.classList.contains(RESERVED[panel]) && el.title === REF &&
              !el.hidden ? 1 : 0, 1, 0);
        if (panel === "device")
            check("device: a reply not shown leaves the line hidden, taking no room (1 = hidden)",
                  show(REF, "error", {[path]: 3}).hidden ? 1 : 0, 1, 0);
        show(REF, "error", {[path]: 11});
        checkText(`${panel}:   and in no other panel`, elsewhere(panel).join(", "), "");
        checkText(`${panel}: a reply to an older connection's request (2): not shown (IMP-4)`,
                  show(REF, "error", {[path]: 2}).textContent, "");
        checkText(`${panel}: a reply without a tag in a tagging state, the gateway's own: shown`,
                  show(REF, "error", {}).textContent, REF);
        checkText(`${panel}: a reply tagged -2, a request over an HTTP route: not shown`,
                  show(REF, "error", {[path]: -2}).textContent, "");
        checkText(`${panel}: a state without replies: shown`, show(REF, "error").textContent, REF);
        checkText(`${panel}: this page's plain confirmation at the level ok: not shown (IMP-17)`,
                  show("Done (run 12).", "ok", {[path]: 11}).textContent, "");
        checkText(`${panel}: words that sound like a warning at the level ok: not shown (the level decides)`,
                  show("3 points had too little signal; other sources are active.", "ok", {[path]: 11}).textContent, "");
        show("Something to note.", "warning", {[path]: 11});
        check(`${panel}: a reply at the level warning: shown in the caution colour (1 = yes)`,
              el.textContent === "Something to note." && el.classList.contains("status-warning") &&
              !el.classList.contains("status-error") ? 1 : 0, 1, 0);
    }
    // a step's reply in its own row, its third line, with its full text leading the warnings in the title
    for (const s of STEPS) {
        const path = pathOf(s);
        deliver(stateMsg({said: {[s]: [REF, "error"]}, replies: {[path]: 3}}));
        checkText(`${s}: a refusal of page 3's request: not in its row`, rowLines(s)[2][1], "");
        deliver(stateMsg({said: {[s]: [REF, "error"]}, replies: {[path]: 11}}));
        const lines = rowLines(s);
        check(`${s}: this page's refusal: three lines still, the third the refusal in the error colour (1 = yes)`,
              lines.length === 3 && lines[2][1] === REF && /status-error/.test(lines[2][0]) ? 1 : 0, 1, 0);
        check(`${s}:   the refusal in the row's title (1 = yes)`,
              elements["imp-status-" + s].title.split("\n").includes(REF) ? 1 : 0, 1, 0);
        checkText(`${s}:   and in no other panel`, elsewhere(s).join(", "), "");
        deliver(stateMsg({said: {[s]: ["The " + s + " is in (run 12).", "ok"]}, replies: {[path]: 11}}));
        checkText(`${s}: this page's plain confirmation: not in its row (IMP-17)`, rowLines(s)[2][1], "");
    }
    // a measured step with its own warning (the first warning) gives the third line back once its reply is plain
    deliver(stateMsg({steps: {thru: step({measured: true, points: 21, check: "the thru's gain lies far from 1"})},
                      said: {thru: [REF, "error"]}, replies: {[pathOf("thru")]: 11}}));
    checkText("thru: this page's refusal takes the third line from the step's first warning", rowLines("thru")[2][1], REF);
    deliver(stateMsg({steps: {thru: step({measured: true, points: 21, check: "the thru's gain lies far from 1"})},
                      said: {thru: ["The thru is in (run 13).", "ok"]}, replies: {[pathOf("thru")]: 11}}));
    checkText("thru: with a plain reply the third line is the step's first warning again", rowLines("thru")[2][1],
              "the thru's gain lies far from 1");
    deliver(stateMsg());
}

// ---- IMP-3: the progress on a line of its own, the warning of other signals kept ------------------------------------
console.log("the progress and a warning of other signals on the driven outputs (IMP-3)");
{
    const OTHER = "Output 1 also plays the tone generator: the impedance measured includes it.";
    deliver(stateMsg({phase: "measuring", pending: "device", said: {device: [OTHER, "warning"]},
                      replies: {"impedance.messages.device": 11}}));
    deliver({type: "impedance_status", run: 9, phase: "aligning", done: 0, total: 21, message: "ok", role: "device"});
    checkText("this page's device sweep aligning: the progress line", $("progress-text").textContent,
              "Starting the device's sweep…");
    deliver({type: "impedance_status", run: 9, phase: "measuring", done: 3, total: 21, message: "ok", role: "device"});
    checkText("this page's device sweep, 3 of 21 steps: the progress line", $("progress-text").textContent,
              "Measuring the device: 3 of 21 steps.");
    deliver({type: "impedance_status", run: 9, phase: "measuring", done: 4, total: 21, message: "ok", role: "device"});
    check("4 of 21 steps: the warning still on the Sweep panel's line, in the caution colour (1 = yes)",
          $("message").textContent === OTHER && $("message").classList.contains("status-warning") ? 1 : 0, 1, 0);
    checkText("  and the progress beside it, on its own line", $("progress-text").textContent,
              "Measuring the device: 4 of 21 steps.");
    deliver({type: "impedance_status", run: 9, phase: "complete", done: 21, total: 21, message: "ok", role: "device"});
    checkText("the run complete: the progress line empty", $("progress-text").textContent, "");
    deliver(stateMsg({phase: "measuring", pending: "open", said: {open: [OTHER, "warning"]},
                      replies: {"impedance.messages.open": 11}}));
    deliver({type: "impedance_status", run: 10, phase: "measuring", done: 7, total: 21, message: "ok", role: "open"});
    checkText("this page's open sweep, 7 of 21 steps: the progress line", $("progress-text").textContent,
              "Measuring the open: 7 of 21 steps.");
    check("  the warning in the open's row, its third line, in the caution colour (1 = yes)",
          rowLines("open")[2][1] === OTHER && /status-warning/.test(rowLines("open")[2][0]) ? 1 : 0, 1, 0);
    checkText("  and not on the Sweep panel's line", $("message").textContent, "");
    deliver(stateMsg({phase: "measuring"}));
    deliver({type: "impedance_status", run: 11, phase: "measuring", done: 5, total: 21, message: "ok", role: null});
    checkText("the FRA page's run: no progress text here", $("progress-text").textContent, "");
    deliver({type: "impedance_status", run: 11, phase: "complete", done: 21, total: 21, message: "ok", role: null});
    deliver(stateMsg());
}

// ---- IMP-15: the device's other settings with the result; the skipped-steps line keeps its room ---------------------
console.log("the device's other settings and the skipped-steps line (IMP-15)");
{
    const sweepAt = html.indexOf("<h2>Sweep</h2>");
    const sweepPanel = html.slice(sweepAt, html.indexOf("</section>", sweepAt));
    check("the device's other settings sit in the Sweep panel (1 = yes)",
          sweepPanel.includes('id="imp-device-differs"') ? 1 : 0, 1, 0);
    const st = stateMsg();
    st.impedance.device = {measured_at: now, run: 3, differs: ["the sample rate was 44100"]};
    deliver(st);
    const dd = $("device-differs");
    checkText("a device's sweep with other settings: the line", dd.textContent,
              "The device's sweep was measured with other settings: the sample rate was 44100.");
    check("  shown, in the caution colour, on a line that grows with its text, the full text as title (1 = yes)",
          !dd.hidden && dd.classList.contains("status-warning") && dd.classList.contains("imp-msg-grow") &&
          dd.title === dd.textContent ? 1 : 0, 1, 0);
    deliver(stateMsg());
    check("without other settings: empty and hidden, taking no room (impedance_plan.md 9.3; 1 = yes)",
          dd.textContent === "" && dd.hidden ? 1 : 0, 1, 0);
    const wl = $("warn-line");
    check("steps not used: the skipped-steps line shown (1 = yes)",
          wl.style.visibility === "" && !wl.hidden && /^Not used: thru, open, short, load/.test($("warn-text").textContent)
              ? 1 : 0, 1, 0);
    const all = stateMsg();
    all.impedance.used = ["thru", "open", "short", "load"];
    deliver(all);
    check("every step used: the line hidden by its visibility, its room kept (1 = yes)",
          wl.style.visibility === "hidden" && !wl.hidden && wl.classList.contains("msg-line") ? 1 : 0, 1, 0);
    deliver(stateMsg());
}
// ---- IMP-14, IMP-29, IMP-36: the steps' status lines, the definitions of a skipped step, Snapshot -------------------
console.log("the calibration steps' status, the definitions, Snapshot (IMP-14, IMP-29, IMP-36)");
const stepState = stateMsg({steps: {
    thru: step({measured: true, measured_at: now - 12, points: 21, f_lo: 20, f_hi: 20000, found: "gain ratio +0.012 dB",
                check: "the thru's gain lies far from 1", differs: ["points 31, now 21"]}),
    open: step({measured: true, skipped: true, measured_at: now - 30, points: 21, found: "Y_sh: 1 MΩ"}),
    short: step(), load: step({skipped: true})}});
stepState.impedance.used = ["thru"];
deliver(stepState);
const lines = s => (elements["imp-status-" + s].innerHTML.match(/<div class="imp-step-line/g) || []).length;
check("IMP-14: every step's status has three lines whatever it holds (thru, open, short, load; lines over 12)",
      lines("thru") + lines("open") + lines("short") + lines("load"), 12, 0);
checkText("IMP-14: a measured step with a parameter, a check and other settings: its three lines",
          [...elements["imp-status-thru"].innerHTML.matchAll(/>([^<]*)<\/div>/g)].map(m => m[1]).join(" | "),
          "measured 12 s ago, 21 points, 20.00 Hz to 20.00 kHz | gain ratio +0.012 dB | the thru's gain lies far from 1");
checkText("IMP-14: every line and warning in full in the status's title (its lines joined by ' / ')",
          elements["imp-status-thru"].title.split("\n").join(" / "),
          "measured 12 s ago, 21 points, 20.00 Hz to 20.00 kHz / gain ratio +0.012 dB / the thru's gain lies far from 1 / " +
          "measured with other settings: points 31, now 21");
checkText("IMP-14: a skipped step that was measured: its lines", elements["imp-status-open"].textContent,
          "measured 30 s ago, 21 pointsskipped: the reading is kept but not used");
const defRows = $("defs").innerHTML.split("</tr>");
check("IMP-29: the definitions call a measured but skipped step (the open) skipped, not 'not measured' (1 = yes)",
      /admittance/.test(defRows[4]) && />skipped: taken as/.test(defRows[4]) ? 1 : 0, 1, 0);
check("IMP-29: and a step not measured (the short) not measured (1 = yes)",
      /in series with the device/.test(defRows[5]) && />not measured: taken as/.test(defRows[5]) ? 1 : 0, 1, 0);
check("IMP-29: and a skipped step never measured (the load) skipped (1 = yes)",
      /effective reference/.test(defRows[3]) && />skipped: taken as/.test(defRows[3]) ? 1 : 0, 1, 0);
deliver({type: "impedance_result", f: []});
deliver(stateMsg());
check("IMP-36: Snapshot usable without a device sweep, as on every other page (0 = not greyed)",
      $("snapshot").disabled ? 1 : 0, 0, 0);
check("IMP-36: Save result CSV and Save ZMA still wait for a sweep (1 = greyed)", $("csv").disabled && $("zma").disabled ? 1 : 0,
      1, 0);

// ---- IMP-18, IMP-33: the cursor readout's default text, numbers beyond the prefixes, times ------------------------
console.log("the cursor readout's default, si() beyond the prefixes, the times (IMP-18, IMP-33)");
const run = code => vm.runInContext(code, sandbox);
checkText("IMP-33: 25 TΩ with its prefix", run("si(2.5e13, 'Ω')"), "25.000 TΩ");
// four significant figures in scientific notation, so that "-1.234e+16 Ω" keeps to a table column's 12 characters (LAY-4)
checkText("IMP-33: 1e15 Ω beyond the prefixes: the exponent, not '1.0000e+6 GΩ'", run("si(1e15, 'Ω')"), "1.000e+15 Ω");
checkText("IMP-33: -3e16 Ω", run("si(-3e16, 'Ω')"), "-3.000e+16 Ω");
checkText("IMP-33: 1e-18 F below the prefixes", run("si(1e-18, 'F')"), "1.000e-18 F");
checkText("IMP-33: 999.4 GΩ keeps its prefix", run("si(999.4e9, 'Ω')"), "999.40 GΩ");
const keys = ["abs", "phase_deg", "rs", "xs", "cs", "ls", "gp", "bp", "cp", "lp", "rp", "q", "d"];
deliver({type: "impedance_result", run: 3, measured_at: now, mode: "series", r: {ohm: 100}, used: ["thru"], skipped: [],
         set_name: "", f: [100, 1000, 10000], rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])),
         raw_re: [100, 100, 100], raw_im: [0, 0, 0], flags: [0, 0, 0], flag_names: {}, z_re: [1, 2, 3], z_im: [0, 0, 0],
         params: {}, coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5], h_im: [0, 0, 0]});
// the uncorrected trace only while Uncorrected is ticked, off by default (impedance_plan.md, Section 9.4)
check("Uncorrected: off by default (1 = unticked)", $("show-raw").checked ? 0 : 1, 1, 0);
checkText("Uncorrected off: the |Z| readout names no dashed trace", $("abs-cursor").textContent, "");
$("show-raw").checked = true;
$("show-raw").dispatch("change");
run("drawResponse()");
checkText("IMP-18: the |Z| readout's default names no equation the page does not show", $("abs-cursor").textContent,
          "dashed: uncorrected");
// a partial sweep (impedance_plan.md, Section 9.6): drawn, the bar says how far it has come, Save and Clear wait; once
// its run stopped it says incomplete; the complete sweep that follows takes its place
{
    const partialRes = {type: "impedance_result", run: 9, measured_at: now, mode: "series", r: {ohm: 100},
        used: ["thru"], skipped: [], set_name: "", f: [100, 1000],
        rep: Object.fromEntries(keys.map(k => [k, [1, 2]])), raw_re: [100, 100], raw_im: [0, 0], flags: [0, 0],
        flag_names: {}, z_re: [1, 2], z_im: [0, 0], params: {}, coherence: [1, 1], h_re: [0.5, 0.5], h_im: [0, 0],
        partial: true};
    deliver({type: "impedance_status", run: 9, phase: "measuring", done: 2, total: 31, role: "device"});
    deliver(partialRes);
    checkText("a partial sweep while it measures: the bar says how far", $("result-info").textContent.split(" · ").slice(0, 2).join(" · "),
              "Run 9 · measuring: 2 of 31 points");
    check("  Save result CSV, Save ZMA and Clear wait (1 = all greyed)",
          $("csv").disabled && $("zma").disabled && $("clear").disabled ? 1 : 0, 1, 0);
    checkText("  the plots span the band set for the sweep, 20 Hz to 20 kHz", JSON.stringify(run("sweepHome(result)")),
              JSON.stringify([20, 20000]));
    deliver({type: "impedance_status", run: 9, phase: "cancelled", done: 2, total: 31, role: "device"});
    check("cancelled: the bar says incomplete (1 = yes)", /^Run 9 · incomplete: 2 points/.test($("result-info").textContent) ? 1 : 0, 1, 0);
    deliver(Object.assign({}, partialRes, {partial: undefined, f: [100, 1000, 10000],
        rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])), raw_re: [100, 100, 100], raw_im: [0, 0, 0],
        flags: [0, 0, 0], z_re: [1, 2, 3], z_im: [0, 0, 0], coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5],
        h_im: [0, 0, 0]}));
    check("the complete sweep that follows: the bar names its run and time (1 = yes)",
          /^Run 9 at /.test($("result-info").textContent) ? 1 : 0, 1, 0);
    check("  and Save result CSV is usable (0 = enabled)", $("csv").disabled ? 1 : 0, 0, 0);
    // the dwell after the run (impedance_plan.md, Section 9.8): the range while it measures and once complete, one
    // value where the points dwelt alike to the millisecond; the sweeps above, without dwell_ms, give none
    check(`a sweep whose dwell is not known: no dwell on the bar ("${$("result-info").textContent}"; 1 = none)`,
          /ms\/point/.test($("result-info").textContent) ? 0 : 1, 1, 0);
    deliver({type: "impedance_status", run: 10, phase: "measuring", done: 2, total: 31, role: "device"});
    deliver(Object.assign({}, partialRes, {run: 10, dwell_ms: 240, dwell_max_ms: 800}));
    checkText("the dwell: the range after the run while it measures",
              $("result-info").textContent.split(" · ").slice(0, 3).join(" · "),
              "Run 10 · 240–800 ms/point · measuring: 2 of 31 points");
    deliver({type: "impedance_status", run: 10, phase: "complete", done: 31, total: 31, role: "device"});
    const complete10 = Object.assign({}, partialRes, {partial: undefined, run: 10, f: [100, 1000, 10000],
        rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])), raw_re: [100, 100, 100], raw_im: [0, 0, 0],
        flags: [0, 0, 0], z_re: [1, 2, 3], z_im: [0, 0, 0], coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5],
        h_im: [0, 0, 0], dwell_ms: 240, dwell_max_ms: 800});
    deliver(complete10);
    check(`the dwell: the range after the run and its time once complete ("${$("result-info").textContent}"; 1 = yes)`,
          /^Run 10 at \d\d:\d\d:\d\d · 240–800 ms\/point · series mode · /.test($("result-info").textContent)
          ? 1 : 0, 1, 0);
    deliver(Object.assign({}, complete10, {dwell_max_ms: 240.2}));
    check(`the dwell: one value where the points dwelt alike to the millisecond ("${$("result-info").textContent}"; ` +
          "1 = yes)", /^Run 10 at \d\d:\d\d:\d\d · 240 ms\/point · series mode · /.test($("result-info").textContent)
          ? 1 : 0, 1, 0);
    // the run-3 sweep the checks below expect, back
    deliver(Object.assign({}, partialRes, {partial: undefined, run: 3, f: [100, 1000, 10000],
        rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])), raw_re: [100, 100, 100], raw_im: [0, 0, 0],
        flags: [0, 0, 0], z_re: [1, 2, 3], z_im: [0, 0, 0], coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5],
        h_im: [0, 0, 0]}));
}
// Clear after Snapshot: usable with a sweep shown, asks, then sends the clear of the device's sweep
check("Clear: usable with a sweep shown (0 = enabled)", $("clear").disabled ? 1 : 0, 0, 0);
socket.sent.length = 0;
$("clear").click();
checkText("Clear: the clear of the device's sweep sent after the question", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "clear", role: "device"}));
sandbox.confirm = () => false;
socket.sent.length = 0;
$("clear").click();
check(`Clear answered Cancel: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);
sandbox.confirm = () => true;
// IMP-32: a click pins the cursor; the pointer leaving and moving keep it; another click releases it
$("abs").dispatch("pointermove", {offsetX: 60, offsetY: 20});
const atFollow = $("defs-at").textContent;
check(`IMP-32: the cursor follows the pointer ("${atFollow}"; 1 = yes)`, /^\(values at .* Hz\)$/.test(atFollow) ? 1 : 0, 1, 0);
$("abs").dispatch("click", {offsetX: 60, offsetY: 20});
$("abs").dispatch("pointerleave");
$("abs").dispatch("pointermove", {offsetX: 0, offsetY: 20});
checkText("IMP-32: pinned by a click, it stays through the pointer leaving and moving", $("defs-at").textContent,
          atFollow.replace(/\)$/, ", pinned)"));
check(`IMP-32: the |Z| readout keeps its value ("${$("abs-cursor").textContent}"; 1 = yes)`,
      / Hz: /.test($("abs-cursor").textContent) ? 1 : 0, 1, 0);
$("abs").dispatch("click", {offsetX: 60, offsetY: 20});
checkText("IMP-32: another click releases it at the pointer", $("defs-at").textContent, atFollow);
$("abs").dispatch("pointerleave");
checkText("IMP-32: released, the pointer leaving clears it", $("defs-at").textContent, "(values at the cursor)");
// the stimulus level at the cursor (framework_plan.md, Section 143.8): a sweep made with the automatic level
// carries each point's, which the plots' readouts end with; a sweep without it names none
{
    const auto = {type: "impedance_result", run: 21, measured_at: now, mode: "series", r: {ohm: 100}, used: ["thru"],
        skipped: [], set_name: "", f: [100, 1000, 10000], rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])),
        raw_re: [100, 100, 100], raw_im: [0, 0, 0], flags: [0, 0, 0], flag_names: {}, z_re: [1, 2, 3],
        z_im: [0, 0, 0], params: {}, coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5], h_im: [0, 0, 0],
        drive_dbfs: [-12.5, -3, null]};
    deliver(auto);
    run("cursor = 1; drawResponse()");
    check(`the stimulus at the cursor: the |Z| readout ends with it ("${$("abs-cursor").textContent}"; 1 = yes)`,
          $("abs-cursor").textContent.endsWith(", Stim. -3.0 dBFS") ? 1 : 0, 1, 0);
    check(`  and the phase readout ("${$("phase-cursor").textContent}"; 1 = yes)`,
          $("phase-cursor").textContent.endsWith(", Stim. -3.0 dBFS") ? 1 : 0, 1, 0);
    checkText("  the readout's own text before it", $("abs-cursor").textContent.split(", Stim.")[0].split(": ")[0],
              run("cursorFrequency(result.f, 1)"));
    run("cursor = 2; drawResponse()");
    check(`  a point without one names none ("${$("abs-cursor").textContent}"; 1 = none)`,
          $("abs-cursor").textContent.includes("Stim.") ? 0 : 1, 1, 0);
    deliver(Object.assign({}, auto, {run: 22, drive_dbfs: undefined}));
    run("cursor = 1; drawResponse()");
    check(`  a sweep made without the automatic level names none ("${$("abs-cursor").textContent}"; 1 = none)`,
          $("abs-cursor").textContent.includes("Stim.") ? 0 : 1, 1, 0);
    run("cursor = null; drawResponse()");
    deliver(Object.assign({}, auto, {run: 3, drive_dbfs: undefined}));  // run 3 shown again, as the checks after need
}
check(`IMP-33: the result's time in 24 hours, hh:mm:ss ("${$("result-info").textContent}"; 1 = yes)`,
      /^Run 3 at \d\d:\d\d:\d\d · series mode/.test($("result-info").textContent) ? 1 : 0, 1, 0);
const d0 = new Date((now - 200000) * 1000), two = n => String(n).padStart(2, "0");
const stamp = `${d0.getFullYear()}-${two(d0.getMonth() + 1)}-${two(d0.getDate())} ${two(d0.getHours())}:` +
              `${two(d0.getMinutes())}:${two(d0.getSeconds())}`;
deliver(stateMsg({steps: {thru: step({measured: true, measured_at: now - 200000, points: 21})}}));
checkText("IMP-33: a step measured over a day and a half ago: the date and time, whatever the locale",
          elements["imp-status-thru"].textContent, `measured ${stamp}, 21 points`);
check("IMP-33: no locale-dependent time in impedance.js (toLocale...; count)",
      (fs.readFileSync(path.join(WEB, "impedance.js"), "utf8").match(/toLocale\w*String/g) || []).length, 0, 0);

// ---- IMP-5, IMP-6: the Snapshot reply through save.js; a file that cannot be imported ------------------------------
// Both wait for the page's promises (save.js's fetch, the file's text), so they run last.
const settle = () => new Promise(resolve => setImmediate(resolve));
(async () => {
    console.log("the Snapshot reply through save.js (IMP-5)");
    const page = fs.readFileSync(path.join(WEB, "impedance.html"), "utf8");
    const scripts = [...page.matchAll(/<script src="\/static\/([\w.]+)"><\/script>/g)].map(m => m[1]);
    const at = name => scripts.indexOf(name);
    check("impedance.html loads save.js after impedance.js and before header.js (1 = yes)",
          at("save.js") > at("impedance.js") && at("save.js") < at("header.js") ? 1 : 0, 1, 0);
    check("impedance.js no longer posts the snapshot itself (count of /api/snapshot)",
          (fs.readFileSync(path.join(WEB, "impedance.js"), "utf8").match(/\/api\/snapshot/g) || []).length, 0, 0);
    const snapMsg = elements["imp-snapshot-msg"];
    check("the Snapshot button and its line are the ones save.js finds (1 = yes)",
          sandbox.document.querySelector("[data-snapshot]") === $("snapshot") &&
          sandbox.document.querySelector("[data-snapshot-msg]") === snapMsg ? 1 : 0, 1, 0);
    snapshotAnswer = {message: "No result to keep yet.", level: "error"};
    fetched.length = 0;
    $("snapshot").click();
    await settle();
    checkText("Snapshot: one POST /api/snapshot", fetched.join("; "), "POST /api/snapshot");
    checkText("Snapshot refused: the reply on its own line", snapMsg.textContent, "No result to keep yet.");
    check("  in the error colour (1 = yes)", snapMsg.classList.contains("status-error") ? 1 : 0, 1, 0);
    deliver(stateMsg({said: {device: ["The sweep was refused: no engine", "error"]}}));
    deliver({type: "impedance_status", run: 12, phase: "measuring", done: 2, total: 21, message: "ok", role: "device"});
    deliver(stateMsg({phase: "measuring", pending: "device"}));
    checkText("after a state, a status and a refusal of Measure device: the Snapshot reply kept", snapMsg.textContent,
              "No result to keep yet.");
    check("  and not on the Sweep panel's line (1 = yes)", $("message").textContent.includes("No result") ? 0 : 1, 1, 0);
    deliver({type: "impedance_status", run: 12, phase: "complete", done: 21, total: 21, message: "ok", role: "device"});
    deliver(stateMsg());
    snapshotAnswer = {message: "Took snapshot 3.", level: "ok"};
    $("snapshot").click();
    await settle();
    check("Snapshot taken: its reply, not in the error colour (1 = yes)",
          snapMsg.textContent === "Took snapshot 3." && !snapMsg.classList.contains("status-error") ? 1 : 0, 1, 0);

    console.log("a file that cannot be imported (IMP-6)");
    const sets = $("sets-message");
    $("set-file").files = [{name: "bench.json", text: async () => "{not json"}];
    $("set-file").dispatch("change");
    await settle();
    check(`a file that is not JSON: named on the sets' line, in the error colour ("${sets.textContent}"; 1 = yes)`,
          sets.textContent.startsWith("The file could not be read as a fixture calibration set: ") &&
          sets.classList.contains("status-error") && sets.title === sets.textContent ? 1 : 0, 1, 0);
    const failure = sets.textContent;
    for (let k = 0; k < 3; k++) deliver(stateMsg());
    for (const fn of intervals) fn();
    checkText("after three states and the 5-s refresh: still there", sets.textContent, failure);
    checkText("IMP-28: the page's own reason in its words, not the parser's", failure,
              "The file could not be read as a fixture calibration set: it is not JSON.");
    const LOAD_NONE = "The set was not loaded: there is no saved set nope";
    deliver(stateMsg({said: {sets: [LOAD_NONE, "error"]}, replies: {"impedance.messages.sets": 11}}));
    checkText("an older refusal of the sets in the state: the newer failure stays", sets.textContent, failure);
    checkText("the set's description line keeps its own text", $("set-info").textContent, "No set saved yet.");
    $("set-save").click();
    checkText("the next action on the panel (Save set): the failure gone, the gateway's reply shown",
              sets.textContent, LOAD_NONE);
    deliver(stateMsg({said: {sets: ["Saved the fixture calibration set bench.", "ok"]}, replies: {"impedance.messages.sets": 11}}));
    checkText("the save's plain confirmation: the line empty", sets.textContent, "");

    console.log("the open findings: the icon after 'where', the input types, the greyed terms, the spot's stale values, " +
                "lines written only when they change");
    // IMP-13: "where", its icon, then the frequency that changes with the pointer: the icon does not move
    check("IMP-13: the icon sits right after 'where', before the text that changes (1 = yes)",
          /<div class="small imp-defs-head">where<button type="button" class="info" id="imp-defs-help-i"[^>]*>&#xE946;<\/button><div id="imp-defs-help" class="info-pop" popover="manual"><\/div> <span id="imp-defs-at">\(values at the cursor\)<\/span><\/div>/
              .test(html) ? 1 : 0, 1, 0);
    checkText("IMP-13: the changing part alone in its span", $("defs-at").textContent, "(values at the cursor)");
    // IMP-22: the input types' short texts
    check("IMP-22: 'Mic (3 kΩ)', 'Line (60 kΩ)', 'Instrument (1 MΩ)' (1 = yes)",
          /<option value="mic">Mic \(3 kΩ\)<\/option>\s*<option value="line">Line \(60 kΩ\)<\/option>\s*<option value="instrument">Instrument \(1 MΩ\)<\/option>/
              .test(html) && !html.includes("stated)") ? 1 : 0, 1, 0);
    // IMP-26, IMP-27, IMP-34: the buttons name what they act on, the FRA page's words for the stimulus, and the
    // fixture's calibration told from the Calibration page
    const buttonText = id => (new RegExp(`<button id="imp-${id}"[^>]*>([^<]*)</button>`).exec(html) || [])[1];
    for (const [id, label] of [["csv", "Save result CSV"], ["spot-csv", "Save spot CSV"], ["spot-start", "Start spot"],
                               ["spot-stop", "Stop spot"], ["set-export", "Export set"],
                               ["set-export-current", "Export present steps"]])
        checkText(`IMP-26: the button imp-${id} names what it acts on`, buttonText(id) || "(missing)", label);
    check("IMP-27: 'Stimulus outputs' and 'Stimulus peak (dBFS)', no 'Drive' (1 = yes)",
          html.includes("<span>Stimulus outputs</span>") && />Stimulus peak \(dBFS\)<\/label>/.test(html) &&
          !html.includes("Drive peak") ? 1 : 0, 1, 0);
    check("IMP-34: the headings 'Fixture calibration' and 'Fixture calibration sets' (1 = yes)",
          /<h2>Fixture calibration<button[^>]*id="imp-cal-help-i"/.test(html) &&
          /<h2>Fixture calibration sets<button[^>]*id="imp-sets-help-i"/.test(html) &&
          !/<h2>Calibration/.test(html) ? 1 : 0, 1, 0);
    // IMP-23: the greyed terms in the palette's disabled colour
    const css = fs.readFileSync(path.join(WEB, "impedance.css"), "utf8");
    check("IMP-23: impedance.css gives the greyed terms the disabled text colour (1 = yes)",
          /\.imp-eq \.imp-grey \{ color: var\(--text-disabled\); \}/.test(css) && !/#A0A0A0/i.test(css) &&
          !/mathcolor=\\"#A0A0A0/i.test(fs.readFileSync(path.join(WEB, "impedance_equations.js"), "utf8")) ? 1 : 0, 1, 0);
    // IMP-31: the spot's values after Stop and while no data come
    deliver(stateMsg({spotOn: true}));
    deliver(spot({freq_hz: 1000}));
    const spotInfo = $("spot-info"), spotTableEl = $("spot-table");
    check(`IMP-31: a live reading: values, no stale mark ("${spotInfo.textContent}") (1 = yes)`,
          !spotTableEl.className.includes("imp-stale") && /100\.00 Ω/.test(spotTableEl.innerHTML) &&
          spotInfo.textContent.startsWith("1.000 kHz, settled") ? 1 : 0, 1, 0);
    deliver(stateMsg({spotOn: false}));
    check(`IMP-31: after Stop the last reading is marked ("${spotInfo.textContent}") (1 = yes)`,
          /^stopped; the last reading came at \d\d:\d\d:\d\d: 1\.000 kHz, settled/.test(spotInfo.textContent) &&
          spotTableEl.className === "imp-readout imp-stale" && /100\.00 Ω/.test(spotTableEl.innerHTML) &&
          !spotInfo.classList.contains("status-error") ? 1 : 0, 1, 0);
    deliver(stateMsg({spotOn: true}));
    deliver(spot({freq_hz: 1000}));
    socket.readyState = 3;
    socket.fire("close");
    check(`IMP-31: the gateway gone: every value '-', since when and why ("${spotInfo.textContent}") (1 = yes)`,
          /^no data since \d\d:\d\d:\d\d: the gateway is not reachable$/.test(spotInfo.textContent) &&
          spotInfo.classList.contains("status-error") && !/Ω/.test(spotTableEl.innerHTML.replace(/<td>[^<]*<\/td>/g, "")) &&
          spotTableEl.innerHTML.includes('<td class="num">-</td>') ? 1 : 0, 1, 0);
    socket.readyState = 1;
    deliver(stateMsg({spotOn: true}));
    deliver(spot({freq_hz: 1000}));
    check("IMP-31: readings again: live (1 = yes)",
          spotInfo.textContent.startsWith("1.000 kHz") && !spotInfo.classList.contains("status-error") ? 1 : 0, 1, 0);
    // IMP-38: the live lines written only when they change
    let writes = 0;
    const dev = $("devices");
    let devText = dev.textContent;
    Object.defineProperty(dev, "textContent", {get: () => devText, set: v => { writes++; devText = v; }, configurable: true});
    deliver(stateMsg());
    deliver(stateMsg());
    deliver(stateMsg());
    check("IMP-38: the devices line is not written again while it stays the same (writes)", writes, 0, 0);
    const lab = $("input-type-label");
    let labText = lab.textContent, labWrites = 0;
    Object.defineProperty(lab, "textContent", {get: () => labText, set: v => { labWrites++; labText = v; }, configurable: true});
    deliver(stateMsg());
    deliver(stateMsg());
    check("IMP-38: the input type's label is not written again while it stays the same (writes)", labWrites, 0, 0);

    // ---- Section 49: Loudspeaker Thiele-Small collapsible panel -----------------------------------------------------
    console.log("Loudspeaker Thiele-Small panel (Section 49)");
    deliver({type: "impedance_result", f: []});
    check("T/S: Use sweep buttons disabled without a device sweep (1 = disabled)",
          $("ts-cap-free").disabled && $("ts-cap-loaded").disabled ? 1 : 0, 1, 0);
    check("T/S: Save T/S CSV disabled without a result (1 = disabled)", $("ts-csv").disabled ? 1 : 0, 1, 0);
    check("T/S: Added mass / box inputs hidden in Free-air mode (1 = hidden)",
          $("ts-mass").hidden && $("ts-vb").hidden && $("ts-loaded-row").hidden ? 1 : 0, 1, 0);
    deliver({type: "impedance_result", run: 4, measured_at: now, mode: "series", r: {ohm: 10}, used: ["thru"], skipped: [],
             set_name: "", f: [20, 42, 100, 1000], rep: Object.fromEntries(keys.map(k => [k, [8, 60, 8, 12]])),
             raw_re: [8, 60, 8, 10], raw_im: [2, 0, -2, 10], flags: [0, 0, 0, 0], flag_names: {},
             z_re: [8, 60, 8, 10], z_im: [2, 0, -2, 10], params: {}, coherence: [1, 1, 1, 1],
             h_re: [0.5, 0.8, 0.5, 0.5], h_im: [0, 0, 0, 0]});
    check("T/S: Use sweep enabled once a device sweep is present (0 = enabled)",
          $("ts-cap-free").disabled ? 1 : 0, 0, 0);
    socket.sent.length = 0;
    $("ts-cap-free").click();
    checkText("T/S: clicking Use sweep sends capture_free", JSON.stringify(socket.sent.at(-1) || {}),
              JSON.stringify({type: "impedance_ts", action: "capture_free"}));
    socket.sent.length = 0;
    $("ts-method").value = "mass";
    $("ts-method").dispatch("change");
    check("T/S: switching to Added mass shows Madd input and loaded row (1 = shown)",
          !$("ts-mass").hidden && $("ts-vb").hidden && !$("ts-loaded-row").hidden ? 1 : 0, 1, 0);
    checkText("T/S: method change sends impedance_ts settings", JSON.stringify(socket.sent.at(-1) || {}),
              JSON.stringify({type: "impedance_ts", action: "settings", method: "mass"}));
    socket.sent.length = 0;
    $("ts-dd").value = "132";
    $("ts-dd").dispatch("change");
    checkText("T/S: entering Dd clears Sd and sends both", JSON.stringify(socket.sent.at(-1) || {}),
              JSON.stringify({type: "impedance_ts", action: "settings", diameter_mm: 132, sd_cm2: null}));
    err = deliver({
        type: "impedance_ts",
        cfg: {method: "mass", fit_mode: "model", re_ohm: 6.2, diameter_mm: 132, sd_cm2: null, added_mass_g: 20, box_volume_l: null},
        free: {run: 4, measured_at: now - 5, points: 41, f_lo: 20, f_hi: 20000},
        loaded: {run: 5, measured_at: now - 2, points: 41, f_lo: 20, f_hi: 20000},
        result: {
            ok: true, tier: 2, method_used: "mass", fit_used: "model", re_source: "entered", used_lr2: false,
            rms_error_pct: 0.12, re_ohm: 6.2, fs_hz: 41.94, zmax_ohm: 67.3, r0: 10.85, f1_hz: 36.2, f2_hz: 48.7,
            qms: 5.58, qes: 0.567, qts: 0.515, le_mh: 1.8, le_1k_mh: 1.75, le_10k_mh: 1.8, r2_ohm: null, l2_mh: null,
            ebp_hz: 73.9, fs_loaded_hz: 28.9, zmax_loaded_ohm: 49.5, qms_loaded: 8.1, qes_loaded: 0.82, qts_loaded: 0.75,
            compliance_shift_pct: 0.2, sd_cm2: 136.8, mms_g: 18.0, cms_mm_per_n: 0.80, rms_kg_per_s: 0.85,
            vas_l: 21.25, bl_tm: 7.20, eta0_pct: 0.27, spl_1w_db: 86.5, spl_283v_db: 87.6, warnings: [],
            fit_f: [20, 42, 100, 1000], fit_abs: [8, 60, 8, 12], fit_phase_deg: [14, 0, -14, 45],
        },
        message: "", level: "ok",
    });
    check("T/S: impedance_ts message renders without exception (1 = none)", err ? 0 : 1, 1, 0);
    check("T/S: Save T/S CSV enabled when result ok (0 = enabled)", $("ts-csv").disabled ? 1 : 0, 0, 0);
    check("T/S: Clear buttons enabled when sweeps captured (0 = enabled)",
          $("ts-clr-free").disabled || $("ts-clr-loaded").disabled ? 1 : 0, 0, 0);
    check("T/S: readout table shows fs, Qts, Vas, Bl, SPL (1 = yes)",
          /41\.94 Hz/.test($("ts-table").innerHTML) && /0\.515/.test($("ts-table").innerHTML) &&
          /21\.25 L/.test($("ts-table").innerHTML) && /7\.200 T·m/.test($("ts-table").innerHTML) &&
          /87\.60 dB/.test($("ts-table").innerHTML) ? 1 : 0, 1, 0);
    checkText("T/S: |Z| cursor hint notes T/S fit overlay when active", $("abs-cursor").textContent,
              "dashed: uncorrected / T/S fit");

    // ---- the Nyquist pop-up's curves (framework_plan.md, Section 144.7; interfaces.md, Section 9.12) ----------------
    // The page's accessor of the pop-up (nyquist_popup.js, whose dialog needs a document: checked in a browser by
    // nyquist_popup_render_check.py): the corrected impedance on top, the uncorrected one and the T/S fit's while ticked.
    console.log("the Nyquist pop-up's curves (Section 144.7)");
    {
        const run = code => vm.runInContext(code, sandbox);
        let c = run("nyquistCurves()");
        check("Uncorrected and the T/S overlay ticked: the uncorrected, the fit's, the corrected (count)", c.length, 3, 0);
        check("  the corrected last: solid, the cursor's, its decades labelled, a dot at each point (1 = yes)",
              !c[2].dash && c[2].main && c[2].labelled && c[2].dots ? 1 : 0, 1, 0);
        check("  its parts z_re and z_im at 42 Hz (60 + 0j, Ω)", c[2].re[1] + c[2].im[1], 60, 0);
        checkText("  the uncorrected dashed in the second trace colour", (c[0].dash ? "dashed " : "") + c[0].colour,
                  "dashed --ch2");
        checkText("  the fit's dashed in the third", (c[1].dash ? "dashed " : "") + c[1].colour, "dashed --ch3");
        check("  the fit's real part at 1 kHz: 12 cos 45° (Ω)", c[1].re[3], 12 * Math.cos(Math.PI / 4), 1e-12);
        check("  the fit's imaginary part at 20 Hz: 8 sin 14° (Ω)", c[1].im[0], 8 * Math.sin(14 * Math.PI / 180), 1e-12);
        $("show-raw").checked = false;
        $("show-raw").dispatch("change");
        $("ts-overlay").checked = false;
        $("ts-overlay").dispatch("change");
        c = run("nyquistCurves()");
        check("both unticked: the corrected impedance alone (count)", c.length, 1, 0);
        // a flagged point as the panel marks it: the suppression bit, a representation's, left out
        deliver({type: "impedance_result", run: 6, measured_at: now, mode: "series", r: {ohm: 10}, used: ["thru"],
                 skipped: [], set_name: "", f: [20, 42, 100], rep: Object.fromEntries(keys.map(k => [k, [8, 60, 8]])),
                 raw_re: [8, 60, 8], raw_im: [2, 0, -2], flags: [8, 2, 0], flag_names: {2: "no signal", 8: "suppression"},
                 z_re: [8, 60, 8], z_im: [2, 0, -2], params: {}, coherence: [1, 1, 1], h_re: [0.5, 0.8, 0.5],
                 h_im: [0, 0, 0]});
        c = run("nyquistCurves()");
        checkText("  the flags of its points: suppression left out, no signal kept", JSON.stringify(c[0].flags), "[0,2,0]");
        deliver({type: "impedance_result", f: []});
        check("no sweep: no curves (count)", run("nyquistCurves().length"), 0, 0);
    }

    // ---- Import ZMA (framework_plan.md, Section 169; interfaces.md, Section 13.1) ----------------------------------
    console.log("Import ZMA (Section 169)");
    {
        const run = code => vm.runInContext(code, sandbox);
        deliver(stateMsg());
        check("idle: Import ZMA usable (0 = not greyed)", $("zma-import").disabled ? 1 : 0, 0, 0);
        deliver(stateMsg({phase: "measuring", pending: "device"}));
        check("the device being swept: Import ZMA greyed (1 = yes)", $("zma-import").disabled ? 1 : 0, 1, 0);
        deliver(stateMsg({phase: "measuring", pending: "thru"}));
        check("a step being measured: Import ZMA usable (0 = not greyed)", $("zma-import").disabled ? 1 : 0, 0, 0);
        deliver(stateMsg());
        socket.sent.length = 0;
        const zmaText = "Freq Mag Phase\r\n100 8 0\r\n1000 10 90\r\n";
        $("zma-file").files = [{name: "cone.zma", text: async () => zmaText}];
        $("zma-file").dispatch("change");
        await settle();
        checkText("a file chosen: its text and name sent as device_import", JSON.stringify(socket.sent),
                  JSON.stringify([{type: "impedance", action: "device_import", name: "cone.zma", text: zmaText}]));
        socket.sent.length = 0;
        $("zma-file").files = [{name: "big.zma", text: async () => "1000 8 0\n".repeat(120000)}];
        $("zma-file").dispatch("change");
        await settle();
        check(`a file of 1.08 MB: nothing sent (${socket.sent.length} sent)`, socket.sent.length, 0, 0);
        checkText("  refused on the Sweep panel's line", $("message").textContent,
                  "Not imported: big.zma is too large to send, 1.1 MiB as a message, 1 MiB at most.");
        check("  in the error colour (1 = yes)", $("message").classList.contains("status-error") ? 1 : 0, 1, 0);
        for (let k = 0; k < 2; k++) deliver(stateMsg());
        checkText("  after two states: still there", $("message").textContent,
                  "Not imported: big.zma is too large to send, 1.1 MiB as a message, 1 MiB at most.");
        $("measure").click();
        checkText("  Measure device clicked: gone", $("message").textContent, "");
        const nulls = [null, null, null];
        deliver({type: "impedance_result", run: 0, measured_at: now, imported: {name: "cone.zma", points: 3},
                 mode: "series", r: {ohm: 100}, std: {ohm: 1000}, used: [], skipped: [], set_name: "",
                 f: [100, 1000, 10000], rep: Object.fromEntries(keys.map(k => [k, [8, 10, 12]])),
                 raw_re: nulls, raw_im: nulls, coherence: nulls, flags: [0, 0, 0], flag_names: {},
                 z_re: [8, 0, 0], z_im: [0, 10, -12], h_re: nulls, h_im: nulls,
                 params: {r_eff_re: nulls, r_eff_im: nulls, y_re: nulls, y_im: nulls, z_l_re: nulls, z_l_im: nulls,
                          h_thru_re: nulls, h_thru_im: nulls}});
        const bar = $("result-info").textContent;
        check(`an imported file's result bar names it ("${bar}"; 1 = yes)`,
              bar.startsWith("Imported from cone.zma at ") &&
              bar.endsWith(" · 3 points · |Z| and phase as the file gives them, no calibration applied") ? 1 : 0, 1, 0);
        check("  Save result CSV and Save ZMA usable (0 = greyed none)",
              ($("csv").disabled ? 1 : 0) + ($("zma").disabled ? 1 : 0), 0, 0);
        checkText("  the measured ratio at the cursor: none", run("paramText('h_m', 1)"), "-");
        $("show-raw").checked = true;
        $("show-raw").dispatch("change");
        check("  Uncorrected ticked: the corrected impedance alone in the Nyquist pop-up (count)",
              run("nyquistCurves().length"), 1, 0);
        $("show-raw").checked = false;
        $("show-raw").dispatch("change");
        checkText("  a T/S capture of it named by the file",
                  run(`tsSweepText({run: 0, imported: "cone.zma", measured_at: null, points: 3, f_lo: 100,
                                    f_hi: 10000})`).split(",")[0], "imported cone.zma");
        deliver({type: "impedance_result", f: []});
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exitCode = failed.length ? 1 : 0;
})();
