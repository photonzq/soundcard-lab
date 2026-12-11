// Runs the impedance page's script (web/plot.js, web/impedance_equations.js and web/impedance.js) in Node against a
// stand-in for the browser's document, canvas and WebSocket, feeds it the gateway's messages (state with its
// impedance field, impedance_status and impedance_spot), and checks what the page shows and allows: Cancel only for
// this page's own sweep, every Measure greyed while another page's run holds the engine, the progress bar only for
// this page's runs, a calibration step whose frequencies are missing (an imported set) shown without stopping the
// page, the spot heading keeping its class that cuts it with an ellipsis, with the full text as its title, the steps'
// status in three lines (IMP-14), a skipped step named so in the definitions (IMP-29), Snapshot without a sweep (IMP-36),
// the cursor readout's default (IMP-18), and numbers beyond the SI prefixes and times of day in 24 hours (IMP-33). No
// browser, gateway or engine is used; drawing calls are recorded, not rendered.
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
                   disabled: a.disabled !== undefined, title: typeof a.title === "string" ? a.title : ""};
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
const sandbox = {
    console,
    window: {devicePixelRatio: 1},
    location: {host: "127.0.0.1:8765", pathname: "/impedance", protocol: "http:"},
    document: {
        getElementById: id => elements[id] || element(id),
        createElement: tag => element("", {tagName: tag}),
        querySelector: sel => selected[sel] || (selected[sel] = element("", {})),
        querySelectorAll: () => [],
        documentElement: {},
        activeElement: null,
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => cb(),
    setTimeout: () => {},
    setInterval: fn => { intervals.push(fn); return intervals.length; },
    WebSocket: FakeSocket,
    Option,
    confirm: () => true,
};
vm.createContext(sandbox);
for (const f of ["plot.js", "replies.js", "impedance_equations.js", "impedance.js"])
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
// running streams of one rate and two inputs, and the FRA's phase as last polled.
const stream = dir => ({direction: dir, device: "test device", state: "running", rate: 48000, channels: 2});
const step = (extra = {}) => Object.assign({measured: false, skipped: false, measured_at: null, points: 0, f_lo: null,
                                            f_hi: null, check: "", differs: [], found: ""}, extra);
function stateMsg({phase = "idle", pending = null, steps = {}, message = "", spotOn = false} = {}) {
    return {type: "state", status: "running", level: "ok", engine: {pid: 1}, fra_available: true, fra_phase: phase,
        input: stream("input"), output: stream("output"),
        impedance: {
            cfg: {mode: "series", u1: 0, u2: 1, input_type: "line", outputs: 1, dbfs: -20, low_hz: 20, high_hz: 20000,
                  points: 21, settle_ms: 70, dwell_ms: 240, r: {ohm: 100, extra: "c", c_pf: 0, l_nh: 0},
                  std: {ohm: 1000, extra: "c", c_pf: 0.5, l_nh: 0},
                  skip: {thru: false, open: false, short: false, load: false}, interp: "linear", spot_hz: 1000,
                  spot_tau: 0.1, set_name: "", set_comment: ""},
            steps: Object.assign({thru: step(), open: step(), short: step(), load: step()}, steps),
            used: [], pending, device: null, spot: {on: spotOn, message: "", demods: [7, 8]}, sets: [], message,
            level: "ok", input_types: {mic: 3000, line: 60000, instrument: 1e6},
            limits: {ratio_low: 0.01, ratio_high: 100, coherence: 0.9},
        }};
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
deliver(stateMsg({phase: "measuring", message: "The thru is in (run 5)."}));
checkText("the FRA page's run measuring after an earlier ok message: the page still says FRA holds the engine",
          $("message").textContent, "The FRA page's measurement holds the engine.");
deliver(stateMsg({phase: "aligning"}));
check("the FRA page's run aligning: Cancel greyed (1 = yes)", $("cancel").disabled ? 1 : 0, 1, 0);
checkText("the FRA page's run aligning: the header shows no state of this page's", pageState(), "");
check("the FRA page's run aligning: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 4, 0);
deliver(stateMsg({phase: "analyzing"}));
check("the FRA page's impulse run analyzing: Cancel greyed (1 = yes)", $("cancel").disabled ? 1 : 0, 1, 0);
check("the FRA page's impulse run analyzing: Measure device greyed (1 = yes)", $("measure").disabled ? 1 : 0, 1, 0);
check("the FRA page's impulse run analyzing: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 4, 0);
deliver(stateMsg({phase: "measuring", pending: "thru", message: "Measuring the thru: 21 steps."}));
check("this page's thru measuring: Cancel usable (0 = not greyed)", $("cancel").disabled ? 1 : 0, 0, 0);
checkText("this page's thru measuring: the header's status line says measuring", pageState(), "measuring");
checkText("and the line shows it while nothing is wrong", elements.status.textContent, "measuring");
check("this page's thru measuring: the steps' Measure buttons greyed (count of 4)", stepsDisabled(), 4, 0);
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
deliver(spot({settled: false}));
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

// ---- replies by origin and kind (interfaces.md, Section 8.3; ui_audit.md, decision 4, IMP-4, IMP-17, IMP-37) --------
// The gateway's reply shows only when the state's replies name this page's connection or do not tag it (the gateway's own), and
// only a refusal (error colour) or a warning (caution colour); the spot's line only the lock-in's refusal.
console.log("replies by origin and kind");
{
    deliver({type: "page", id: 11});
    check("the page message is taken: this page is connection 11", vm.runInContext("ScmReplies.page", sandbox), 11, 0);
    const said = (message, level, replies, spot) => {
        const s = stateMsg({message});
        s.impedance.level = level;
        if (spot !== undefined) s.impedance.spot.message = spot;
        if (replies !== undefined) s.replies = replies;
        deliver(s);
        return {text: $("message").textContent, cls: $("message").className, spot: $("spot-message").textContent,
                spotCls: $("spot-message").className};
    };
    const REF = "The sweep was refused: FRA needs input and output";
    let r = said(REF, "error", {"impedance.message": 3});
    checkText("a refusal of page 3's request: not shown", r.text, "");
    r = said(REF, "error", {"impedance.message": 11});
    checkText("the same refusal of this page's request: shown", r.text, REF);
    check("  in the error colour (1 = yes)", /status-error/.test(r.cls) ? 1 : 0, 1, 0);
    r = said(REF, "error", {"impedance.message": 2});
    checkText("a reply to a request made before this page connected (an older connection, 2): not shown (IMP-4)", r.text, "");
    r = said(REF, "error", {});
    checkText("a reply without a tag in a tagging state, the gateway's own: shown", r.text, REF);
    r = said(REF, "error", {"impedance.message": -2});
    checkText("a reply tagged -2, a request over an HTTP route: not shown", r.text, "");
    r = said(REF, "error");
    checkText("a state without replies: shown as before", r.text, REF);
    for (const plain of ["The thru is in (run 12).", "Spot measurement started.", "Saved the calibration set bench.",
                         "Measuring the device: 21 steps.", "Cancellation requested."]) {
        r = said(plain, "ok", {"impedance.message": 11});
        checkText(`this page's plain '${plain}': not shown (IMP-17)`, r.text, "");
    }
    const WARN = "The device's sweep is in (run 12); 3 points had too little signal.";
    r = said(WARN, "ok", {"impedance.message": 11});
    checkText("this page's device sweep with points of too little signal: shown", r.text, WARN);
    check("  in the caution colour (1 = yes)", /status-warning/.test(r.cls) ? 1 : 0, 1, 0);
    const SHARED = "Measuring the device: 21 steps. Other sources are active on the driven output (output 1: tone 1). The " +
        "response contains them: check the Generator page.";
    r = said(SHARED, "ok", {"impedance.message": 11});
    check("a sweep started while other sources play on its outputs: a warning (1 = yes)",
          r.text === SHARED && /status-warning/.test(r.cls) ? 1 : 0, 1, 0);
    const DESC = "Demodulators 8 and 7 of the lock-in measure U2/U1 at 1000 Hz; the tone plays on the outputs chosen.";
    r = said("", "ok", {"impedance.spot.message": 11}, DESC);
    checkText("the spot's description, a plain confirmation: not on the spot's line (IMP-17)", r.spot, "");
    const SREF = "demodulator 8: refused: no lock-in or no such demod";
    r = said("The lock-in refused the spot measurement: " + SREF, "error",
             {"impedance.message": 11, "impedance.spot.message": 11}, SREF);
    checkText("this page's refused spot start: the lock-in's refusal on the spot's line", r.spot, SREF);
    check("  in the error colour (1 = yes)", /status-error/.test(r.spotCls) ? 1 : 0, 1, 0);
    r = said("", "ok", {"impedance.spot.message": 3}, SREF);
    checkText("the same spot refusal of page 3's request: not shown", r.spot, "");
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
check("IMP-36: Save CSV and Save ZMA still wait for a sweep (1 = greyed)", $("csv").disabled && $("zma").disabled ? 1 : 0,
      1, 0);

// ---- IMP-18, IMP-33: the cursor readout's default text, numbers beyond the prefixes, times ------------------------
console.log("the cursor readout's default, si() beyond the prefixes, the times (IMP-18, IMP-33)");
const run = code => vm.runInContext(code, sandbox);
checkText("IMP-33: 25 TΩ with its prefix", run("si(2.5e13, 'Ω')"), "25.000 TΩ");
checkText("IMP-33: 1e15 Ω beyond the prefixes: the exponent, not '1.0000e+6 GΩ'", run("si(1e15, 'Ω')"), "1.0000e+15 Ω");
checkText("IMP-33: -3e16 Ω", run("si(-3e16, 'Ω')"), "-3.0000e+16 Ω");
checkText("IMP-33: 1e-18 F below the prefixes", run("si(1e-18, 'F')"), "1.0000e-18 F");
checkText("IMP-33: 999.4 GΩ keeps its prefix", run("si(999.4e9, 'Ω')"), "999.40 GΩ");
const keys = ["abs", "phase_deg", "rs", "xs", "cs", "ls", "gp", "bp", "cp", "lp", "rp", "q", "d"];
deliver({type: "impedance_result", run: 3, measured_at: now, mode: "series", r: {ohm: 100}, used: ["thru"], skipped: [],
         set_name: "", f: [100, 1000, 10000], rep: Object.fromEntries(keys.map(k => [k, [1, 2, 3]])),
         raw_re: [100, 100, 100], raw_im: [0, 0, 0], flags: [0, 0, 0], flag_names: {}, z_re: [1, 2, 3], z_im: [0, 0, 0],
         params: {}, coherence: [1, 1, 1], h_re: [0.5, 0.5, 0.5], h_im: [0, 0, 0]});
checkText("IMP-18: the |Z| readout's default names no equation the page does not show", $("abs-cursor").textContent,
          "dashed: uncorrected");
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

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
