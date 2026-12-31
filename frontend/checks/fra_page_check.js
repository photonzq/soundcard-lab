// Runs the FRA page's script (web/plot.js, web/units.js, web/fra_math.js and web/fra.js) in Node against a stand-in
// for the browser's document, canvas and WebSocket, feeds it the gateway's messages (state, fra_status, fra_result,
// fra_reply, fra_gate), and checks:
// - shared-output wording by fra_out.playing (idle vs playing, plural outputs, multiple signals, hidden in external mode),
// - stepped-sine progress keyed on the phase rather than the engine's exact wording, and no duplicate warning from fra_reply,
// - stimulus level formatted to 2 decimals (FRA-6),
// - filtered-input note driven by the displayed result for both stepped (`filtered`) and impulse (`filter_corrected`) (FRA-9),
// - stale results cleared when the engine restarts during a gateway disconnection (FRA-19),
// - the header's status line: empty while all is well, "measuring" while this page's run aligns, measures or
//   analyzes, the gateway's warnings after it, the lost connection in one wording (interfaces.md, Section 8.3),
//   said nowhere else on the page (FRA-18),
// - the magnitude readout's unit once (FRA-18), the impulse's peak and the gate's numbers in boxes (FRA-16), and the
//   impulse plot and gate panel kept with the old impulse until the new one's samples are here (FRA-12),
// - the rates' mismatch on the warning line above Run, not on the device line (FRA-8), the page's own field problems
//   gone once the fields are fixed and the setup bubble written only when its text changes (FRA-19), and the impulse
//   plot's left margin from its measured y labels, with the gate form's label column (FRA-15),
// - the 1k Norm switch dividing the gain only, the phase as measured, a run kept from before with its phase divided
//   shown with its phase added back, and the phase unwrapped alike either way (Section 115),
// - the list's Save .m and Save .py: the measurement as the list shows it, with its own fit where it has one, and
//   without the model when the fit's reference is gone (Section 116),
// - the curve fit's data with a reference marked: H over the reference, the reference interpolated against log f,
//   nothing beyond its span, each point's SNR from both (Section 114); the gain as the 1k Norm switches show it, with
//   the dB it is raised by (Section 115); and a table's response as a model of the measurement as measured
//   (asMeasuredModel),
// - Import… (Section 169): a file with a phase added as a measurement, one without a phase added once the gateway's
//   minimum phase of its gain comes, a reply that failed and a file refused named on the note line,
// - a Start, Minimum dwell, Sweep, Trigger timeout and Decay tail of 0 and a trigger level under 1e-5 FS refused by
//   the page in the engine's words, only for the fields the method uses (FRA-23), a curve fit's entry named as a model
//   in the result bar, not as the old Store's response (FRA-22), and the Distortion bubble naming Save harm. (FRA-21),
// - the pictures' bar (framework_plan.md, Section 170.10): a stepped run's and an impulse's "Settings:" line in full,
//   the same on every plot, and the "Shown:" line of the magnitude, phase, group delay, Stimulus level, distortion and
//   impulse plots, following their Scale, Smoothing, View and Wrap,
// - H_r, the third estimate of a run with a reference input (framework_plan.md, Section 175.7): at the cursor, on the
//   magnitude picture's Shown line, in the CSV after the coherence, and divided by its own gain at 1 kHz by the 1k Norm
//   switch; none for a run without its rows,
// - the external mode (framework_plan.md, Sections 176.8 to 176.12): no output ticked, its fields and the reasons Run
//   is disabled, a free run's start, status line and result bar, its result's curves (H1 solid and H2 dashed and no
//   H_r on the magnitude and the phase, one curve on the coherence and the SNR, all without markers, and no dots in
//   the Nyquist pop-up), and the External trigger's hits and window.
//
//     node frontend/checks/fra_page_check.js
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
// A CSV's text split into its time lines (interfaces.md, Section 37) and the lines after them.
function csvSplit(text) {
    const lines = text.split("\r\n");
    let k = 0;
    while (k < lines.length && /^# (written|written_unix|time_zero|time_zero_unix): /.test(lines[k])) k++;
    return {time: lines.slice(0, k), rest: lines.slice(k)};
}
// 1 when the time lines are "written" and "written_unix" (and, with a time zero, "time_zero" and "time_zero_unix"),
// each ISO text a local time with its offset, to the millisecond, that reads back as its Unix seconds.
function timeLinesOk(time, withZero) {
    const keys = withZero ? ["written", "written_unix", "time_zero", "time_zero_unix"] : ["written", "written_unix"];
    if (time.length !== keys.length) return 0;
    for (let i = 0; i < keys.length; i += 2) {
        if (!time[i].startsWith(`# ${keys[i]}: `) || !time[i + 1].startsWith(`# ${keys[i + 1]}: `)) return 0;
        const iso = time[i].slice(`# ${keys[i]}: `.length), unix = time[i + 1].slice(`# ${keys[i + 1]}: `.length);
        if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d\d:\d\d$/.test(iso) || !/^-?\d+\.\d{3}$/.test(unix)) return 0;
        if (Math.abs(Date.parse(iso) / 1000 - Number(unix)) > 5e-4) return 0;
    }
    return 1;
}

function mockContext() {
    const texts = [];  // what fillText wrote (the marks of the sweep's harmonics in the impulse plot)
    return new Proxy({texts}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "measureText") return text => ({width: 7 * String(text).length});
            // the texts drawn (the axis labels', the harmonics' marks), on whatever array the canvas holds now: a check
            // may reset it by assignment
            if (k === "fillText") return text => { (t.texts = t.texts || []).push(String(text)); };
            return () => {};
        },
        // the stroke colours set, on whatever array the canvas holds now (a check may reset it by assignment)
        set(t, k, v) { if (k === "strokeStyle") (t.strokes = t.strokes || []).push(String(v)); t[k] = v; return true; },
    });
}

const elements = {};
const allElements = [];
function element(id, props = {}) {
    const el = {
        id, tagName: (props.tagName || "div").toLowerCase(), value: "", checked: false, hidden: false, disabled: false,
        title: "", className: "", style: {}, dataset: {}, options: [], children: [], offsetParent: {}, max: 1,
        selectedIndex: 0, attrs: {}, listeners: {},
        // listeners in the browser's order: those for the capture phase first, each kind in the order added
        addEventListener(type, fn, opts) {
            const capture = opts === true || !!(opts && opts.capture);
            (this.listeners[type] = this.listeners[type] || []).push({fn, capture});
        },
        dispatch(type, ev = {}) {
            const list = this.listeners[type] || [];
            for (const l of [...list.filter(x => x.capture), ...list.filter(x => !x.capture)])
                l.fn(Object.assign({target: this}, ev));
        },
        replaceChildren(...kids) {
            this.children = kids;
            this._text = undefined;
            if (this.tagName === "select") {
                this.options = kids.filter(k => k && k.isOption);
                if (this.options.length && !this.options.some(o => o.value === this.value)) this.value = this.options[0].value;
            }
        },
        append(...kids) { this.children.push(...kids); this._text = undefined; },
        after(n) { this.nextElementSibling = n; },
        get childElementCount() { return this.children.filter(k => typeof k === "object").length; },
        hasAttribute(a) { return a in this.attrs; },
        getAttribute(a) { return a in this.attrs ? String(this.attrs[a]) : null; },
        setAttribute(a, v) { this.attrs[a] = String(v); },
        removeAttribute(a) { delete this.attrs[a]; },
        matches(sel) { return sel.split(",").map(s => s.trim()).includes(this.tagName); },
        querySelector(sel) {
            const m = /^option\[value="([^"]*)"\]$/.exec(sel);
            if (m) return this.options.find(o => o.value === m[1]) || {textContent: ""};
            return null;
        },
        // a list's chosen option, as the browser's selectedOptions gives it
        get selectedOptions() { return this.options.filter(o => o.value === this.value).slice(0, 1); },
        querySelectorAll(sel) {
            const out = [], walk = e => {
                for (const k of e.children || []) if (typeof k === "object") {
                    if (k.tagName === sel) out.push(k);
                    walk(k);
                }
            };
            walk(this);
            return out;
        },
        getContext() { return this.ctx || (this.ctx = mockContext()); },
        getBoundingClientRect: () => ({left: 0, top: 0, width: 600, height: 240}),
        reportValidity: () => true,
        click() { this.dispatch("click"); },
    };
    el.classList = {
        list: () => el.className.split(/\s+/).filter(Boolean),
        add(...c) { el.className = [...new Set([...this.list(), ...c])].join(" "); },
        remove(...c) { el.className = this.list().filter(x => !c.includes(x)).join(" "); },
        toggle(c, on) { const want = on === undefined ? !this.contains(c) : Boolean(on); if (want) this.add(c); else this.remove(c); return want; },
        contains(c) { return this.list().includes(c); },
    };
    Object.defineProperty(el, "textContent", {
        get() {
            if (this._text !== undefined) return this._text;
            return this.children.map(k => (typeof k === "string" ? k : k.textContent || "")).join("");
        },
        set(v) { this._text = String(v); this.children = []; },
    });
    Object.defineProperty(el, "innerHTML", {
        get() { return this._html || ""; },
        set(v) { this._html = String(v); this.textContent = String(v).replace(/<[^>]*>/g, ""); },
    });
    Object.assign(el, props);
    if (id) elements[id] = el;
    allElements.push(el);
    return el;
}

const html = fs.readFileSync(path.join(WEB, "fra.html"), "utf8");
function attrsOf(text) {
    const a = {};
    for (const m of text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}
for (const m of html.matchAll(/<(\w+)\b([^>]*\bid="[\w-]+"[^>]*)>/g)) {
    const a = attrsOf(m[2]);
    const props = {tagName: m[1], className: typeof a.class === "string" ? a.class : "", hidden: a.hidden !== undefined,
                   disabled: a.disabled !== undefined, title: typeof a.title === "string" ? a.title : "", attrs: a};
    if (typeof a.type === "string") props.type = a.type;  // as a browser gives every input (the setup's boxes, 86.14)
    if (m[1] === "input" && a.type === "checkbox") props.checked = a.checked !== undefined;
    else if (typeof a.value === "string") props.value = a.value;
    if (typeof a.max === "string") props.max = Number(a.max);
    element(a.id, props);
}
for (const m of html.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
    const a = attrsOf(m[1]);
    const opts = [...m[2].matchAll(/<option value="([^"]*)"( selected)?>([^<]*)/g)].map(o => ({
        value: o[1], textContent: o[3], text: o[3], isOption: true, selected: Boolean(o[2]),
    }));
    const sel = opts.find(o => o.selected) || opts[0];
    Object.assign(elements[a.id], {options: opts, value: sel ? sel.value : ""});
}

const sockets = [], timers = [];
class FakeSocket {
    constructor() { this.readyState = 1; this.sent = []; this.listeners = {}; sockets.push(this); }
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    send(m) { this.sent.push(JSON.parse(m)); }
    fire(type, ev = {}) { for (const fn of this.listeners[type] || []) fn(ev); }
}
FakeSocket.OPEN = 1;
function Option(text, value) { return {text, textContent: text, value, isOption: true}; }
const store = {};
const sandbox = {
    console,
    window: {devicePixelRatio: 1},
    location: {host: "127.0.0.1:8765", pathname: "/fra", protocol: "http:"},
    localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); },
                   removeItem: k => { delete store[k]; }},
    document: {
        addEventListener() {},
        getElementById: id => elements[id] || element(id),
        createElement: tag => element("", {tagName: tag}),
        querySelector: () => null,
        querySelectorAll: sel => {
            const want = sel.split(",").map(s => s.trim().replace(/^\[|\]$/g, ""));
            return allElements.filter(e => want.some(w => e.hasAttribute(w)));
        },
        documentElement: {},
        activeElement: null,
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => cb(),
    setTimeout: fn => { timers.push(fn); return timers.length; },
    WebSocket: FakeSocket,
    Option,
    fetch: async () => ({ok: false}),
};
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "replies.js", "follow.js", "units.js", "csvtime.js", "fra_math.js", "fra_history.js",
                 "fra_import.js", "refine_ui.js", "auto_level_ui.js",
                 "polezero.js", "fra_fit.js", "fra_export.js", "wf3d.js", "sgramgl.js",
                 "wf3dgl.js", "wf3dview.js", "fra_decay.js", "colormaps.js",
                 "nyquist_popup.js", "fra.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
// The stand-in gateway never echoes the settings the page sends, which follow.js would hold back for ScmFollow.HOLD_MS
// (race_audit.md, RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last. The
// checks of the hold itself stop the clock by setting __followNow.
vm.runInContext("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();", sandbox);
// The shared header's status line (web/header.js, its part "the status line"), through which the page writes the
// header's status (interfaces.md, Section 8.3); it runs after the page's scripts, as header.js loads last.
const headerJs = fs.readFileSync(path.join(WEB, "header.js"), "utf8");
vm.runInContext("(() => { const $ = id => document.getElementById(id);\n" + headerJs.slice(
    headerJs.indexOf("    // ---- the status line"), headerJs.indexOf("    // ---- the current page")) + "})();",
    sandbox, {filename: "header.js, the status line"});
const $ = name => elements["fra-" + name];
const deliver = m => sockets[sockets.length - 1].fire("message", {data: JSON.stringify(m)});
// Every new measurement is shown and kept shown (the history, interfaces.md, Section 30.6): where a check reads one
// measurement's values, every other one is hidden first.
const onlyNewest = () => vm.runInContext("(() => { const l = FraHistory.last(); " +
    "for (const e of FraHistory.shown()) if (!l || e.id !== l.id) FraHistory.toggle(e.id); })()", sandbox);
sockets[sockets.length - 1].fire("open");

const stream = dir => ({direction: dir, device: "test device", state: "running", rate: 48000, channels: 2,
                        processing: {mode: "shared", raw_active: true}});
const stateMsg = ({pid = 100, phase = "idle", playing = false, shared = {}, filtered = false, inputs = null} = {}) => ({
    type: "state", status: "running", level: "ok", engine: pid ? {pid} : null, fra_available: true, fra_phase: phase,
    input: stream("input"), output: stream("output"), filter: {active: filtered},
    fra_out: {outputs: 1, playing, shared}, ...(inputs ? {generator: {inputs}} : {}),
});
// A reserved line is shown by its visibility and keeps its room when hidden (ui_audit.md, FRA-2, FRA-9).
const shown = id => !$(id).hidden && $(id).style.visibility !== "hidden";
// The shared-output note: its text, and the static link to the Generator page after it.
const sharedText = () => $("shared-text").textContent + " Generator page";

// ---- FRA-1 / shared-output note wording -------------------------------------------------------------------------------
console.log("shared-output note wording (FRA-1)");
deliver(stateMsg({playing: false, shared: {"1": ["tone 1"]}}));
check("idle with the tone generator on output 1: note visible (0 = not hidden)", shown("shared") ? 0 : 1, 0, 0);
checkText("idle with the tone generator on output 1: worded as conditional, by the row's name (GEN-23)", sharedText(),
          "Output 1 also plays the tone generator: a run's response would contain it. Generator page");
deliver(stateMsg({phase: "measuring", playing: true, shared: {"1": ["tone 1"]}}));
checkText("measuring with the tone generator on output 1: worded as active", sharedText(),
          "Output 1 also plays the tone generator: the response contains it. Generator page");
deliver(stateMsg({phase: "measuring", playing: true, shared: {"1": ["source 5"], "2": ["source 5"]}}));
checkText("two outputs sharing Source 5: grouped plural clause", sharedText(),
          "Outputs 1 and 2 also play Source 5: the response contains it. Generator page");
deliver(stateMsg({playing: false, shared: {"1": ["tone 1", "source 5"]}}));
checkText("two signals on output 1: plural pronoun", sharedText(),
          "Output 1 also plays the tone generator and Source 5: a run's response would contain them. Generator page");
deliver(stateMsg({playing: false, shared: {"2": ["tone 3"]}}));
checkText("the gateway's tone 3 is the Generator page's Tone 3 (GEN-23)", sharedText(),
          "Output 2 also plays Tone 3: a run's response would contain it. Generator page");
$("method").value = "impulse";
$("excitation").value = "6";
deliver(stateMsg({playing: false, shared: {"1": ["tone 1"]}}));
check("external trigger mode: shared-output note hidden, no room kept (1 = hidden)",
      $("shared").hidden ? 1 : 0, 1, 0);
$("method").value = "stepped";
$("excitation").value = "0";
deliver(stateMsg({playing: false, shared: {}}));
check("no shared signals: note hidden, no room kept, its text empty (1 = hidden)",
      $("shared").hidden && $("shared-text").textContent === "" ? 1 : 0, 1, 0);
// The pass-through rows by the generator's names (Input 1 and Input 2 are the slots generator.inputs names).
deliver(stateMsg({playing: true, phase: "measuring", shared: {"1": ["source 7", "source 3"]},
                  inputs: ["source6", "source7"]}));
checkText("a pass-through row is named by its input, other sources by their row's name", $("shared-text").textContent,
          "Output 1 also plays input 1 and Source 3: the response contains them.");
check("the note's title holds the text and the link's name (1 = yes)",
      $("shared").title === "Output 1 also plays input 1 and Source 3: the response contains them. Generator page" ?
      1 : 0, 1, 0);
deliver(stateMsg({playing: false, shared: {}}));

// ---- FRA-4: stepped progress keyed on phase, no duplicate warning in fra_reply ---------------------------------------
console.log("stepped progress and fra_reply (FRA-4)");
deliver({type: "fra_reply", action: "start", ok: true, run: 1, total: 20, message: "Aligning output and input.",
         warning: "Output 1 also plays the tone generator: the response contains it."});
checkText("fra_reply start: message does not append duplicate shared warning", $("message").textContent,
          "Aligning output and input.");
deliver({type: "fra_status", run: 1, phase: "measuring", done: 7, total: 20, message: "Arbitrary text."});
checkText("stepped measuring: step counter keyed on phase, not exact text", $("message").textContent,
          "Measured 7 of 20 steps.");
// a normalized run of 12 points takes 13 steps: the line stays short, its title says why (ACT-3; the user's choice)
{
    const [norm, points] = [$("normalize").checked, $("points").value];
    $("normalize").checked = true;
    $("points").value = "12";
    deliver({type: "fra_status", run: 1, phase: "measuring", done: 5, total: 13, message: "Arbitrary text."});
    checkText("normalized run: the line counts the steps only", $("message").textContent, "Measured 5 of 13 steps.");
    checkText("normalized run: the 1 kHz reference said on hover, in the title", $("message").title,
              "Measured 5 of 13 steps: the points asked for and the 1 kHz reference.");
    $("normalize").checked = norm;
    $("points").value = points;
}
deliver({type: "fra_status", run: 1, phase: "complete", done: 20, total: 20, message: "Measurement complete."});

// ---- FRA-6 & FRA-9: level formatting and filtered-input note ---------------------------------------------------------
console.log("level formatting (FRA-6) and filtered-input note (FRA-9)");
const steppedRes = {
    type: "fra_result", run: 1, method: "stepped", output: 0, response: 0, reference: -1, normalized: false,
    level_dbfs: -28.572899295555, settle_ms: 70, dwell_ms: 240, sample_rate: 48000, filtered: true,
    rows: [[100, 1000], [0, 0], [0, 0], [null, null], [null, null], [null, null], [-80, -80], [-85, -85], [-90, -90], [-95, -95]],
};
deliver(steppedRes);
check("FRA-6: stimulus level formatted to 2 decimals (1 = yes)",
      $("result-info").textContent.includes("-28.57 dBFS") && !$("result-info").textContent.includes("-28.57289") ? 1 : 0, 1, 0);
check("FRA-9: filtered stepped result shows filtered-note (0 = not hidden)", shown("filtered-note") ? 0 : 1, 0, 0);
// The SNR panel (framework_plan.md, Section 45): hidden for a result without row 10, shown with it
check("SNR: a stepped result without the SNR row hides the SNR panel (1 = hidden)", $("snr-panel").hidden ? 1 : 0, 1, 0);
deliver({...steppedRes, rows: [...steppedRes.rows, [42.5, 61.25]]});
check("SNR: a stepped result with the SNR row shows the SNR panel (1 = shown)", $("snr-panel").hidden ? 0 : 1, 1, 0);
{
    // The SNR's scale (the user's choice): 0 dB at the bottom, the top the next 10 dB above the highest point (61.25 dB:
    // 70 dB), a label every 10 dB. The texts the SNR canvas drew at its last draw, from its last frame call on.
    const ctx = elements["fra-snr"].getContext();
    ctx.texts = [];
    elements["fra-snr"].dispatch("pointerleave");
    const drawn = ctx.texts;
    const labels = ["0", "10", "20", "30", "40", "50", "60", "70"];
    check("SNR scale: the labels 0 to 70 dB every 10 dB drawn (count of the eight found)",
          labels.filter(l => drawn.includes(l)).length, 8, 0);
    check("SNR scale: no label between the 10 dB steps or past them (count of 5, 45, 65 and 80 found)",
          ["5", "45", "65", "80"].filter(l => drawn.includes(l)).length, 0, 0);
}
// The Stimulus level panel (framework_plan.md, Section 143.7): hidden for a stepped run without the automatic level
// (its row 12 missing), shown with it; the result bar gives the drives' range, the CSV the drive and the marks.
deliver({...steppedRes, rows: [...steppedRes.rows, [42.5, 61.25], [-20, -20], [null, null]]});
check("Stimulus level: a stepped run without the automatic level hides the panel (1 = hidden)",
      $("drive-panel").hidden ? 1 : 0, 1, 0);
deliver({...steppedRes, rows: [...steppedRes.rows, [42.5, 61.25], [-12.5, -0.5], [0, 1]]});
check("Stimulus level: a run with the automatic level shows the panel (1 = shown)", $("drive-panel").hidden ? 0 : 1,
      1, 0);
check("Stimulus level: the result bar gives the drives' range (1 = yes)",
      $("result-info").textContent.includes("at the automatic level, -12.50 to -0.50 dBFS") ? 1 : 0, 1, 0);
// The pictures' bar (framework_plan.md, Section 170.10): "Settings:" the measurement picked last in full, the same on
// every plot; "Shown:" what each plot draws and how its view is set
const barOf = id => vm.runInContext(`(plots.find(p => p.id === "${id}")?.plot ?? ${id}Plot).captureInfo()`, sandbox);
{
    const no = vm.runInContext("FraHistory.last().no", sandbox);
    const last = vm.runInContext("historyText(FraHistory.last())", sandbox);
    const settings = `Measurement ${no} · stepped sine, 100 Hz to 1 kHz, 2 points · Input 1 / stimulus · Output 1 at ` +
        "the automatic level, -12.50 to -0.50 dBFS · settle 70 ms, 240 ms/point · 48 kHz";
    for (const id of ["magnitude", "phase", "drive", "distortion"])
        checkText(`picture bar: the ${id} plot's Settings, a stepped run's in full`, barOf(id).settings, settings);
    checkText("picture bar: the magnitude's Shown: the measurement, the scale and smoothing, the gain's unit",
              barOf("magnitude").shown, `${last}; dB, no smoothing; gain in FS/FS`);
    checkText("picture bar: the phase's Shown: the measurement, its view, unwrapped", barOf("phase").shown,
              `${last}; measured phase; unwrapped`);
    checkText("picture bar: the Stimulus level's Shown: the measurement picked last", barOf("drive").shown, last);
    checkText("picture bar: the distortion's Shown: a stepped sine's harmonics", barOf("distortion").shown,
              `${last}; THD and the 2nd to 4th harmonics of the stepped sine`);
    const kept = [$("mag-scale").value, $("smooth").value, $("phase-kind").value, $("wrap-phase").checked];
    [$("mag-scale").value, $("smooth").value, $("phase-kind").value, $("wrap-phase").checked] = ["lin", "6", "excess", true];
    checkText("picture bar: the magnitude's Shown follows its Scale and Smoothing", barOf("magnitude").shown,
              `${last}; linear, 1/6 oct smoothing; gain in FS/FS`);
    checkText("picture bar: the phase's Shown follows its View and Wrap", barOf("phase").shown,
              `${last}; excess phase; wrapped at ±180°`);
    checkText("picture bar: the group delay's Shown: from the phase as viewed, with the smoothing",
              barOf("delay").shown, `${last}; from the excess phase; 1/6 oct smoothing`);
    [$("mag-scale").value, $("smooth").value, $("phase-kind").value, $("wrap-phase").checked] = kept;
}
{
    let blob = null;
    const kept = [sandbox.Blob, sandbox.URL];
    sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
    sandbox.URL = {createObjectURL: b => { blob = b; return "blob:fra"; }, revokeObjectURL() {}};
    vm.runInContext("saveResultCsv(result, 7)", sandbox);
    [sandbox.Blob, sandbox.URL] = kept;
    const lines = blob ? csvSplit(blob.text).rest : [];
    checkText("Stimulus level: the CSV's header ends in the drive and the mark", lines[0] || "",
              "frequency_hz,gain_db,phase_deg,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,snr_db,drive_dbfs,auto_level_mark");
    checkText("Stimulus level: the 1 kHz line, at the ceiling (mark 1)", lines[2] || "",
              "1000,0,0,-80,-85,-90,-95,61.25,-0.5,1");
}
{
    // The magnitude's automatic range may shrink to +-0.1 dB (the user's choice: flat interfaces): a curve within
    // +-0.02 dB is drawn on -0.10 to 0.10 dB in steps of 0.05 dB; a wide curve keeps the range it had (-30 to 5 dB:
    // -40 to 10 dB in steps of 10 dB).
    const ctx = elements["fra-magnitude"].getContext();
    const labelsFor = gains => {
        deliver({...steppedRes, run: 2, filtered: false, rows: [steppedRes.rows[0], gains, ...steppedRes.rows.slice(2)]});
        ctx.texts = [];
        elements["fra-magnitude"].dispatch("pointerleave");
        return ctx.texts;
    };
    let drawn = labelsFor([0.01, -0.02]);
    check(`magnitude of a flat curve: -0.10 to 0.10 dB every 0.05 dB (${drawn.filter(t => /^-?\d+(\.\d+)?$/.test(t))
          .join(" ")}; count of -0.10, -0.05, 0.05, 0.10 found)`,
          ["-0.10", "-0.05", "0.05", "0.10"].filter(l => drawn.includes(l)).length, 4, 0);
    check("magnitude of a flat curve: no wider label (count of -0.15, 0.15, -2, 2 found)",
          ["-0.15", "0.15", "-2", "2"].filter(l => drawn.includes(l)).length, 0, 0);
    drawn = labelsFor([-30, 5]);
    check("magnitude of a wide curve: -40 to 10 dB as before (count of -40, 10 found)",
          ["-40", "10"].filter(l => drawn.includes(l)).length, 2, 0);
    deliver(steppedRes);
}
{
    // The magnitude's Scale list (interfaces.md, Section 13): on Linear, 0 dB and -6.0206 dB are drawn as 1 and 0.5 in
    // FS/FS (full scale, no unit of its own) on an axis from 0.0 to 1.2 every 0.2, the next grid step above 1 with 2 %
    // to spare, and read at the cursor with two decimals; back on dB the axis and the readout are in dB again.
    const ctx = elements["fra-magnitude"].getContext();
    deliver({...steppedRes, run: 3, filtered: false, rows: [steppedRes.rows[0], [0, -6.020599913], ...steppedRes.rows.slice(2)]});
    onlyNewest();
    const drawnNow = () => {
        ctx.texts = [];
        elements["fra-magnitude"].dispatch("pointerleave");
        return ctx.texts;
    };
    const numbers = texts => texts.filter(t => /^-?\d+(\.\d+)?$/.test(t)).map(Number);
    $("mag-scale").value = "lin";
    $("mag-scale").dispatch("change");
    let drawn = drawnNow(), labels = numbers(drawn);
    check(`linear: the labels 0 to 1.2 every 0.2 drawn (labels ${drawn.filter(s => /^-?\d+(\.\d+)?$/.test(s)).join(" ")}; count of the seven found)`,
          ["0.0", "0.2", "0.4", "0.6", "0.8", "1.0", "1.2"].filter(l => drawn.includes(l)).length, 7, 0);
    check("linear: no label below 0 or past 1.2 (count of -0.2 and 1.4 found)",
          ["-0.2", "1.4"].filter(l => drawn.includes(l)).length, 0, 0);
    check("linear: the axis says FS/FS (1 = yes)", drawn.includes("FS/FS") ? 1 : 0, 1, 0);
    let timeDraws = 0;
    const drawTime = sandbox.drawTimeResponse;
    for (const grid of [[1, 10, 100, 1000], [1, 100, 10], [10, 10, 100], [0, 20, 100], [1]]) {
        for (const t of [-1, 0.5, 1, 1.5, 3, 4]) for (const log of [false, true]) {
            const dist = v => Math.abs(log ? Math.log10(v) - t : Math.log(v / 10 ** t));
            const best = grid.reduce((k, v, i) => dist(v) < dist(grid[k]) ? i : k, 0);
            check("frequency cursor agrees with scan on " + grid, sandbox.nearestFrequency(grid, log ? t : 10 ** t, log), best, 0);
        }
    }
    sandbox.drawTimeResponse = () => { timeDraws++; drawTime(); };
    elements["fra-magnitude"].dispatch("pointermove", {offsetX: 1000});
    sandbox.drawTimeResponse = drawTime;
    check("frequency cursor leaves the time response alone", timeDraws, 0, 0);
    const smooth = sandbox.smoothFractionalOctave, beforeSmooth = $("smooth").value;
    let runs = 0;
    sandbox.smoothFractionalOctave = (...args) => { ++runs; return smooth(...args); };
    $("smooth").value = "3";
    $("smooth").dispatch("change");
    const prepared = runs;
    elements["fra-magnitude"].dispatch("pointermove", {offsetX: 75});
    elements["fra-magnitude"].dispatch("pointermove", {offsetX: 1000});
    check("cursor moves reuse smoothed arrays", prepared > 0 && runs === prepared ? 1 : 0, 1, 0);
    $("smooth").value = "6";
    $("smooth").dispatch("change");
    check("changed smoothing rebuilds the arrays", runs > prepared ? 1 : 0, 1, 0);
    sandbox.smoothFractionalOctave = smooth;
    $("smooth").value = beforeSmooth;
    $("smooth").dispatch("change");
    checkText("linear: the readout at 1 kHz is 10^(-6.0206/20) = 0.50 FS/FS", $("magnitude-cursor").textContent,
              "1000.0 Hz, 0.50 FS/FS");
    $("mag-scale").value = "db";
    $("mag-scale").dispatch("change");
    drawn = drawnNow();
    labels = numbers(drawn);
    check(`dB again: a label below 0 (labels ${labels.join(" ")}; 1 = yes)`, labels.some(v => v < 0) ? 1 : 0, 1, 0);
    elements["fra-magnitude"].dispatch("pointermove", {offsetX: 1000});
    checkText("dB again: the readout at 1 kHz in dB", $("magnitude-cursor").textContent, "1000.0 Hz, -6.02 dB");
    elements["fra-magnitude"].dispatch("pointerleave");
    deliver(steppedRes);
}
// The minimize buttons of the secondary plots: a click folds the panel to its heading and is remembered; another
// unfolds it
check("fold: the SNR panel starts unfolded (1 = yes)", $("snr-panel").classList.contains("minimized") ? 0 : 1, 1, 0);
$("snr-min").dispatch("click");
check("fold: a click on the SNR panel's minimize button folds it (1 = yes)",
      $("snr-panel").classList.contains("minimized") ? 1 : 0, 1, 0);
checkText("fold: the folded panel's button says Restore", $("snr-min").title, "Restore");
checkText("fold: the folded state is remembered", String(store["scm-ui:/fra:minimized-snr"]), "1");
$("snr-min").dispatch("click");
check("fold: a second click unfolds it (1 = yes)", $("snr-panel").classList.contains("minimized") ? 0 : 1, 1, 0);
checkText("fold: the unfolded state is remembered", String(store["scm-ui:/fra:minimized-snr"]), "0");
$("distortion-min").dispatch("click");
check("fold: the Distortion panel folds as well (1 = yes)",
      $("distortion-panel").classList.contains("minimized") ? 1 : 0, 1, 0);
$("distortion-min").dispatch("click");
$("coherence-min").dispatch("click");
check("fold: the Coherence panel folds as well (1 = yes)",
      $("coherence-panel").classList.contains("minimized") ? 1 : 0, 1, 0);
$("coherence-min").dispatch("click");
deliver({...steppedRes, rows: [...steppedRes.rows, [null, null]]});
check("SNR: an SNR row with no value hides the SNR panel (1 = hidden)", $("snr-panel").hidden ? 1 : 0, 1, 0);
deliver(steppedRes);
check(`dwell: one value where every step dwelt the same ("240 ms/point" in "${$("result-info").textContent}"; 1 = yes)`,
      $("result-info").textContent.includes(" 240 ms/point") ? 1 : 0, 1, 0);
// The range through the line's own function: a further run delivered here would enter the history that the checks
// below rely on (FRA-9 then failed).
const dwellLine = d => vm.runInContext(`dwellText(${JSON.stringify(d)})`, sandbox);
check(`dwell: the range where the steps' dwells differ (plan Section 90; ` +
      `"${dwellLine({dwell_ms: 240, dwell_max_ms: 1600})}"; 1 = yes)`,
      dwellLine({dwell_ms: 240, dwell_max_ms: 1600}) === "240–1600 ms/point" ? 1 : 0, 1, 0);
check("dwell: equal to the millisecond, one value (1 = yes)",
      dwellLine({dwell_ms: 240, dwell_max_ms: 240.2}) === "240 ms/point" ? 1 : 0, 1, 0);
check("dwell: a result stored before, without dwell_max_ms, one value (1 = yes)",
      dwellLine({dwell_ms: 500}) === "500 ms/point" ? 1 : 0, 1, 0);
check("FRA-17: a single-input result is relative to the stimulus, the word generator not used (1 = yes)",
      $("result-info").textContent.includes("Input 1 / stimulus") && !$("result-info").textContent.includes("generator") ?
      1 : 0, 1, 0);
// Switch to impulse tab (no impulse result yet): filtered-note must hide instead of describing the stepped result.
$("method").value = "impulse";
$("method").dispatch("change");
check("FRA-9: switching to empty impulse tab hides filtered-note, no room kept (1 = hidden)",
      $("filtered-note").hidden ? 1 : 0, 1, 0);
// A gated impulse result carries filter_corrected: true (gateway fra_calc.cpp).
vm.runInContext(`showResult({type: "fra_result", run: 2, method: "impulse", excitation: 0, sweep_s: 2, at_peak: false,
    output: 0, response: 0, reference: -1, level_dbfs: -20.1234, sample_rate: 48000, filter_corrected: true, low_hz: 100,
    high_hz: 1000, rows: [[100, 1000], [0, 0], [0, 0], [null, null], [null, null], [null, null]]})`, sandbox);
check("FRA-9: impulse result with filter_corrected shows filtered-note (0 = not hidden)", shown("filtered-note") ? 0 : 1, 0, 0);
check("FRA-6: impulse stimulus level formatted to 2 decimals (1 = yes)",
      $("result-info").textContent.includes("-20.12 dBFS") ? 1 : 0, 1, 0);

// ---- FRA-19: engine restart across a disconnection clears old results ------------------------------------------------
console.log("engine restart across disconnection (FRA-19)");
$("method").value = "stepped";
$("method").dispatch("change");
check("before disconnect: stepped result is shown (1 = run 1)",
      vm.runInContext("steppedResult ? steppedResult.run : 0", sandbox), 1, 0);
sockets[sockets.length - 1].fire("close");
timers.at(-1)();  // reconnect
sockets[sockets.length - 1].fire("open");
// Same engine PID after reconnect: results stay.
deliver(stateMsg({pid: 100}));
check("reconnect to same engine PID: stepped result kept (1 = run 1)",
      vm.runInContext("steppedResult ? steppedResult.run : 0", sandbox), 1, 0);
// Disconnect again and reconnect to a new engine PID: old results must clear.
sockets[sockets.length - 1].fire("close");
timers.at(-1)();
sockets[sockets.length - 1].fire("open");
deliver(stateMsg({pid: 200}));
check("reconnect to new engine PID: stepped result cleared (1 = null)",
      vm.runInContext("steppedResult === null ? 1 : 0", sandbox), 1, 0);
check("reconnect to new engine PID: gated result cleared (1 = null)",
      vm.runInContext("gatedResult === null ? 1 : 0", sandbox), 1, 0);
// the measurement history keeps what was measured (Section 30.6): the one picked last stays shown, its number named
check("reconnect to new engine PID: the history keeps the measurement picked last (1 = its number named)",
      /^Measurement \d+ · /.test($("result-info").textContent) ? 1 : 0, 1, 0);

// ---- the header's status line (interfaces.md, Section 8.3; ui_audit.md, FRA-1) --------------------------------------
// The gateway's warnings and errors only, after "measuring" while this page's run aligns, measures or analyzes; the
// input stream running is not shown, so the header no longer reads "FRA running" while nothing is measured.
console.log("the header's status line (FRA-1)");
const line = elements.status;
checkText("idle, the input stream running: the status is empty", line.textContent + "|" + line.className, "|");
deliver({type: "fra_reply", action: "start", ok: true, run: 5, total: 20, message: "Aligning output and input."});
checkText("the run aligns: 'measuring' in the accent colour", line.textContent + "|" + line.className,
          "measuring|accent-text");
deliver({type: "fra_status", run: 5, phase: "measuring", done: 3, total: 20, message: ""});
checkText("the run measures: 'measuring'", line.textContent, "measuring");
deliver(Object.assign(stateMsg({pid: 200, phase: "measuring", playing: true}),
                      {status: "running, with breaks in the input", level: "warning", status_detail: "2 gap events"}));
checkText("and the input has breaks: both, in the caution colour",
          line.textContent + "|" + line.className, "measuring · running, with breaks in the input|status-warning");
checkText("  the counts in the title", line.title, "measuring · running, with breaks in the input (2 gap events)");
deliver({type: "fra_status", run: 5, phase: "complete", done: 20, total: 20, message: "Measurement complete."});
deliver(stateMsg({pid: 200}));
checkText("the run complete, all well: empty", line.textContent + "|" + line.className, "|");
deliver(stateMsg({pid: 200, phase: "measuring", playing: true}));
checkText("the state's fra_phase alone, without an fra_status: nothing here (the page's own run decides)",
          line.textContent, "");
sockets[sockets.length - 1].readyState = 3;
sockets[sockets.length - 1].fire("close");
checkText("the connection lost: the one wording, in the error colour", line.textContent + "|" + line.className,
          "the gateway is not reachable; retrying|status-error");
// FRA-18: said once on the page, in the header's status line; the device line and the message line do not repeat it
checkText("FRA-18: the connection lost: the device line does not repeat it", $("devices").textContent, "");
checkText("FRA-18: the connection lost: the message line does not repeat it", $("message").textContent, "");

// ---- the page message and the run's plain confirmations (interfaces.md, Section 8.3; ui_audit.md, FRA-3) ----------
// The FRA page keeps no reply in the state; it takes its connection's number like every page. "Cancellation
// requested." and "Measurement complete." are plain confirmations; the points with too little signal stay, in the
// caution colour; an end that is not a completion is said.
console.log("the page message and the run's plain confirmations (FRA-3)");
{
    sockets[sockets.length - 1].fire("open");
    deliver(stateMsg({pid: 200}));
    deliver({type: "page", id: 14});
    check("the page message is taken: this page is connection 14", vm.runInContext("ScmReplies.page", sandbox), 14, 0);
    $("method").value = "stepped";
    $("method").dispatch("change");
    const line = () => ({text: $("message").textContent, cls: $("message").className});
    deliver({type: "fra_reply", action: "start", ok: true, run: 9, total: 2, message: "Aligning output and input.", warning: ""});
    checkText("the run starting: its progress text stays", line().text, "Aligning output and input.");
    deliver({type: "fra_reply", action: "cancel", ok: true, message: "Cancellation requested.", run: null, total: null,
             warning: ""});
    checkText("the plain 'Cancellation requested.': not shown", line().text, "");
    deliver({type: "fra_status", run: 9, phase: "cancelled", done: 1, total: 2, message: "Measurement cancelled."});
    checkText("the run's end 'Measurement cancelled.': said", line().text, "Measurement cancelled.");
    deliver({type: "fra_reply", action: "start", ok: true, run: 10, total: 2, message: "Aligning output and input.", warning: ""});
    deliver({type: "fra_status", run: 10, phase: "failed", done: 0, total: 2, message: "No alignment signal found."});
    check("a failed run: said in the error colour (1 = yes)",
          line().text === "No alignment signal found." && /status-error/.test(line().cls) ? 1 : 0, 1, 0);
    deliver({type: "fra_reply", action: "start", ok: true, run: 11, total: 2, message: "Aligning output and input.", warning: ""});
    deliver({type: "fra_status", run: 11, phase: "complete", done: 2, total: 2, message: "Measurement complete."});
    check("the plain 'Measurement complete.': not shown, the line kept (1 = yes)",
          line().text === "" && !$("message").hidden && !/status-/.test(line().cls) ? 1 : 0, 1, 0);
    deliver(Object.assign({}, steppedRes, {run: 12, rows: steppedRes.rows.map((r, k) => k === 1 ? [0, null] : r)}));
    deliver({type: "fra_status", run: 12, phase: "complete", done: 2, total: 2, message: "Measurement complete."});
    check("a complete run with a point of too little signal: that alone, in the caution colour (1 = yes)",
          line().text === "1 points had insufficient signal." && /status-warning/.test(line().cls) ? 1 : 0, 1, 0);
}

// ---- FRA-8: the rates' mismatch on the warning line; FRA-19: field problems that go, the setup bubble ----------------
console.log("the rates' mismatch on the warning line (FRA-8), field problems and the setup bubble (FRA-19)");
{
    timers.at(-1)();  // the page connects again (the connection was lost above)
    sockets[sockets.length - 1].fire("open");
    $("method").value = "stepped";
    $("method").dispatch("change");
    $("mode").value = "single";
    const rated = (rate, channels = 2) => Object.assign(stateMsg({pid: 200}), {
        output: Object.assign(stream("output"), {rate}), input: Object.assign(stream("input"), {channels})});
    deliver(rated(44100));
    checkText("FRA-8: rates that differ: the device line names the devices alone", $("devices").textContent,
              "test device → test device (shared raw)");
    checkText("FRA-8: the device line not in the caution colour", $("devices").className, "small");
    checkText("FRA-8: the mismatch on the warning line above Run", $("reference-warn").textContent,
              "Rates differ: output 44100 Hz, input 48000 Hz.");
    check("FRA-8: in the caution colour, its full text as its title, Run disabled (1 = yes)",
          /status-warning/.test($("reference-warn").className) &&
          $("reference-warn").title === $("reference-warn").textContent && $("start").disabled ? 1 : 0, 1, 0);
    $("mode").value = "pair";
    deliver(rated(44100, 1));
    checkText("FRA-8, FRA-10: two inputs with one capture channel as well: both reasons on the line",
              $("reference-warn").textContent,
              "Two capture channels are required. Rates differ: output 44100 Hz, input 48000 Hz.");
    check("  in the error colour (1 = yes)", /status-error/.test($("reference-warn").className) ? 1 : 0, 1, 0);
    $("mode").value = "single";
    deliver(rated(48000));
    checkText("FRA-8: the rates agree again: the warning line empty", $("reference-warn").textContent, "");
    check("  and hidden, no room kept (1 = hidden)", $("reference-warn").hidden ? 1 : 0, 1, 0);
    checkText("FRA-8: the device line with the rate again", $("devices").textContent,
              "test device → test device (shared raw), 48000 Hz");

    const socket = () => sockets[sockets.length - 1];
    const sentNow = () => socket().sent.filter(m => m.type === "fra" && m.action === "start").length;
    const before = sentNow();
    $("mode").value = "pair";
    $("mode").dispatch("change");
    $("response").value = "0";
    $("reference").value = "0";
    $("start").click();
    checkText("FRA-19: the same reference and response input: said", $("message").textContent,
              "Choose different reference and response inputs.");
    check("  in the error colour, its full text as its title, nothing sent (1 = yes)",
          /status-error/.test($("message").className) && $("message").title === $("message").textContent &&
          sentNow() === before ? 1 : 0, 1, 0);
    $("reference").value = "1";
    $("reference").dispatch("change");
    checkText("FRA-19: another reference input chosen: the message goes", $("message").textContent + "|" +
              $("message").className, "|small");
    $("mode").value = "single";
    $("mode").dispatch("change");
    $("low").value = "20000";
    $("start").click();
    checkText("FRA-19: a start frequency above the stop: said", $("message").textContent,
              "Stop frequency must be above start frequency.");
    $("high").value = "30000";
    $("high").dispatch("input");
    checkText("FRA-19: the stop frequency raised above it: the message goes", $("message").textContent, "");
    $("low").value = "100";  // the defaults again, from which each case below departs and to which it returns
    $("high").value = "10000";

    // FRA-23: the engine's bounds that a field's min cannot say, refused by the page in the engine's words, each
    // message gone once its field is fixed; a field that the method does not use is not checked
    console.log("fields the engine refuses, refused by the page first (FRA-23)");
    const fieldCase = (name, bad, good, text, label) => {
        const was = $(name).value;
        $(name).value = bad;
        $("start").click();
        checkText(`FRA-23: ${label}: said`, $("message").textContent, text);
        check("  in the error colour, nothing sent (1 = yes)",
              /status-error/.test($("message").className) && sentNow() === before ? 1 : 0, 1, 0);
        $(name).value = good;
        $(name).dispatch("input");
        checkText(`FRA-23: ${label}, corrected: the message goes`, $("message").textContent, "");
        $(name).value = was;
    };
    const noProblem = () => (vm.runInContext("fieldProblem() === null", sandbox) ? 1 : 0);
    fieldCase("low", "0", "100", "Start: above 0 Hz.", "a Start of 0 Hz");
    fieldCase("dwell", "0", "240", "Minimum dwell: above 0 ms.", "a Minimum dwell of 0 ms");
    $("method").value = "impulse";
    $("method").dispatch("change");
    $("excitation").value = "0";
    $("excitation").dispatch("change");
    $("dwell").value = "0";
    check("FRA-23: the impulse method: the stepped sine's dwell of 0 not checked (1 = no problem)", noProblem(), 1, 0);
    $("dwell").value = "240";
    fieldCase("sweep", "0", "2", "Sweep: above 0 s.", "a sweep of 0 s");
    fieldCase("tail", "0", "1", "Decay tail: above 0 s.", "a decay tail of 0 s");
    $("excitation").value = "2";
    $("excitation").dispatch("change");
    $("tail").value = "0";
    $("sweep").value = "0";
    check("FRA-23: periodic noise: the sweep's and the tail's 0 not checked (1 = no problem)", noProblem(), 1, 0);
    $("tail").value = "1";
    $("sweep").value = "2";
    $("excitation").value = "6";
    $("excitation").dispatch("change");
    fieldCase("timeout", "0", "10", "Trigger timeout: above 0 s.", "a trigger timeout of 0 s");
    fieldCase("tail", "0", "1", "Decay tail: above 0 s.", "an external trigger's decay tail of 0 s");
    fieldCase("trigger", "0", "0.05", "Trigger level: 1e-5 to 1 FS.", "a trigger level of 0");
    fieldCase("trigger", "0.000005", "-0.05", "Trigger level: 1e-5 to 1 FS.", "a trigger level of 5e-6 FS");
    $("trigger").value = "-0.05";
    check("FRA-23: a negative trigger level of 0.05 FS, a falling crossing: no problem (1 = yes)", noProblem(), 1, 0);
    $("trigger").value = "0.05";
    $("method").value = "stepped";
    $("method").dispatch("change");
    $("excitation").value = "0";
    $("excitation").dispatch("change");
    check("FRA-23: the defaults again: no problem (1 = yes)", noProblem(), 1, 0);

    // FRA-21: the Distortion plot's bubble names the list's Save harm., not the Save CSV the panel no longer has
    const distAt = html.indexOf('id="fra-dist-help"');
    const distHelp = html.slice(distAt, html.indexOf('id="', distAt + 4));  // up to the next element with an id
    check("FRA-21: the Distortion bubble names Save harm. and no Save CSV (1 = yes)",
          distHelp.includes("Save harm. in the Measurements panel") && !distHelp.includes("Save CSV") ? 1 : 0, 1, 0);
    $("low").value = "100";
    $("high").value = "10000";
    deliver({type: "fra_reply", action: "start", ok: true, run: 30, total: 2, message: "Aligning output and input.",
             warning: ""});
    deliver({type: "fra_status", run: 30, phase: "failed", done: 0, total: 2, message: "No alignment signal found."});
    $("low").dispatch("change");
    checkText("FRA-19: a run's failure stays when a field changes (only the page's field problems go)",
              $("message").textContent, "No alignment signal found.");

    // the setup bubble: written only when its text changes. The stand-in's text setter empties the children, so a
    // marker child stays only while nothing is written.
    const help = elements["fra-reference-help"], marker = {textContent: ""};
    deliver(stateMsg({pid: 200}));
    help.children.push(marker);
    deliver(stateMsg({pid: 200}));
    deliver(stateMsg({pid: 200}));
    check("FRA-19: two more state messages with the same setup: the bubble not written again (1 = yes)",
          help.children.includes(marker) ? 1 : 0, 1, 0);
    $("normalize").checked = !$("normalize").checked;
    $("normalize").dispatch("change");
    check("FRA-19: a setting that changes its text: written (1 = yes)", help.children.includes(marker) ? 0 : 1, 1, 0);
    checkText("FRA-17: not normalized, the gain is relative to the stimulus", help.textContent,
              "Gain is the response over the stimulus as played, in the ratio Units sets (FS/FS under Full scale: " +
              "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's delay " +
              "removed: the delay kept (Align delay), or else one found from a 0.35 s noise burst before the steps.");
    $("normalize").checked = !$("normalize").checked;
    $("normalize").dispatch("change");

    // FRA-15: the gate form's label column from the stylesheet: the side column's 289 px of content (320 px less a
    // 17 px scroll bar's room, the panel's border and padding) less the field column and the 8 px gap, against the
    // labels at 7.5 px a character, a generous average of the 14 px text in Segoe UI and Noto Sans (an estimate)
    const css = fs.readFileSync(path.join(WEB, "fra.css"), "utf8");
    const col = /#fra-gate-form \.form \{ grid-template-columns: 1fr (\d+)px; \}/.exec(css);
    const room = 289 - (col ? Number(col[1]) : 150) - 8;
    const gateLabels = [...html.slice(html.indexOf('<form id="fra-gate-form">'), html.indexOf("</form>",
        html.indexOf('<form id="fra-gate-form">'))).matchAll(/<label for="[\w-]+">([^<]*)<\/label>/g)].map(m => m[1]);
    const longest = gateLabels.reduce((a, b) => (b.length > a.length ? b : a), "");
    check(`FRA-15: the gate form's longest label ("${longest}") at 7.5 px a character fits its column of ${room} px ` +
          "(px over)", Math.max(0, 7.5 * longest.length - room), 0, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
// ---- FRA-18: the magnitude readout's unit once; FRA-16: the peak and the gate in boxes; FRA-12: the impulse kept -----
(async () => {
    const tick = () => new Promise(r => setImmediate(r));
    timers.at(-1)();  // the page connects again
    sockets[sockets.length - 1].fire("open");
    deliver(stateMsg({pid: 200}));
    console.log("the magnitude readout's unit once (FRA-18)");
    $("method").value = "stepped";
    $("method").dispatch("change");
    deliver({type: "fra_result", run: 6, method: "stepped", output: 0, response: 0, reference: 1, normalized: false,
             level_dbfs: -20, settle_ms: 70, dwell_ms: 240, sample_rate: 48000,
             rows: [[100, 1000], [-3, -3], [0, 0], [-3.1, -3.1], [0, 0], [1, 1]]});
    onlyNewest();
    elements["fra-magnitude"].dispatch("pointermove", {offsetX: 1000});
    checkText("FRA-18: H1 and H2 at the cursor, the unit once at the end", $("magnitude-cursor").textContent,
              "1000.0 Hz, H1 -3.00, H2 -3.10 dB");
    // H_r (framework_plan.md, Section 175.7): a run with a reference input and rows 13 and 14 draws it as a third curve,
    // named Hr at the cursor, on the pictures' Shown line and in the CSV after the coherence, and the 1k Norm switch
    // divides its gain by its own at 1 kHz, its phase as measured; the run above, without those rows, shows none
    {
        deliver({type: "fra_result", run: 7, method: "stepped", output: 0, response: 0, reference: 1, normalized: false,
                 level_dbfs: -20, settle_ms: 70, dwell_ms: 240, sample_rate: 48000,
                 rows: [[100, 1000], [-3, -3], [0, 0], [-3.1, -3.1], [0, 0], [1, 1], [null, null], [null, null],
                        [null, null], [null, null], [35.5, 58.25], [-20, -20], [null, null], [-2.5, -3.05], [1, 2]]});
        onlyNewest();
        elements["fra-magnitude"].dispatch("pointermove", {offsetX: 1000});
        checkText("H_r: H1, H2 and Hr at the cursor", $("magnitude-cursor").textContent,
                  "1000.0 Hz, H1 -3.00, H2 -3.10, Hr -3.05 dB");
        checkText("H_r: the magnitude picture's Shown names the three lines", barOf("magnitude").shown.split("; ")[1],
                  "H1 solid, H2 dashed, Hr dotted");
        let blob = null;
        const kept = [sandbox.Blob, sandbox.URL];
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { blob = b; return "blob:fra"; }, revokeObjectURL() {}};
        vm.runInContext("saveResultCsv(result, 8)", sandbox);
        [sandbox.Blob, sandbox.URL] = kept;
        const lines = blob ? csvSplit(blob.text).rest : [];
        checkText("H_r: the CSV's header, Hr after the coherence", lines[0] || "",
                  "frequency_hz,h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence,hr_db,hr_phase_deg,snr_db");
        checkText("H_r: the CSV's 1 kHz line", lines[2] || "", "1000,-3,0,-3.1,0,1,-3.05,2,58.25");
        const normed = vm.runInContext("normView(result, true, 8).result", sandbox);
        check("H_r: the 1k Norm switch, Hr's gain at 100 Hz over its own at 1 kHz (dB)", normed.rows[13][0], 0.55, 1e-9);
        check("H_r: the 1k Norm switch, Hr's phase at 100 Hz as measured (deg)", normed.rows[14][0], 1, 0);
    }
    deliver({type: "fra_result", run: 6, method: "stepped", output: 0, response: 0, reference: 1, normalized: false,
             level_dbfs: -20, settle_ms: 70, dwell_ms: 240, sample_rate: 48000,
             rows: [[100, 1000], [-3, -3], [0, 0], [-3.1, -3.1], [0, 0], [1, 1], [null, null], [null, null],
                    [null, null], [null, null], [35.5, 58.25]]});
    elements["fra-snr"].dispatch("pointermove", {offsetX: 1000});
    checkText("SNR: the value at the cursor, one trace with two inputs", $("snr-cursor").textContent,
              "1000.0 Hz, 58.25 dB");
    // a plot of one trace in the colour of the measurement picked last, its square in the list (the user's choice):
    // run 6 shown after another measurement, so that it takes the second colour, not the fixed colours' first
    {
        const other = vm.runInContext(`(() => {
            const six = FraHistory.last().id;
            FraHistory.toggle(six);
            const other = FraHistory.list().find(e => e.id !== six).id;
            if (!FraHistory.isShown(other)) FraHistory.toggle(other);
            FraHistory.toggle(six);
            return other;
        })()`, sandbox);
        const want = vm.runInContext("historyColourVar(FraHistory.last().id)", sandbox);
        check(`the measurement's colour is not the fixed colours' first (${want}; 1 = not --ch1)`, want !== "--ch1" ? 1 : 0, 1, 0);
        for (const id of ["snr", "coherence"]) {
            const ctx = elements["fra-" + id].getContext();
            ctx.strokes = [];
            vm.runInContext(`requestDraw.now("${id}")`, sandbox);
            check(`${id}: its trace in the measurement's colour (${want}; 1 = stroked with it)`,
                  ctx.strokes.includes(want) ? 1 : 0, 1, 0);
        }
        vm.runInContext(`FraHistory.toggle(${other})`, sandbox);  // run 6 shown alone again, picked last
    }

    console.log("the impulse response kept until the new one is here (FRA-12), its numbers in boxes (FRA-16)");
    // the fetch of an impulse's samples answers when the check lets it
    const answers = [];
    sandbox.fetch = () => new Promise(resolve => answers.push(n => resolve({ok: true,
        arrayBuffer: async () => new Float32Array(n).buffer})));
    // the impulse panel's and the gate panel's hidden state, every time the page sets it
    const hiddenLog = [];
    for (const id of ["fra-impulse-panel", "fra-gate-panel"]) {
        let h = elements[id].hidden;
        Object.defineProperty(elements[id], "hidden", {get: () => h, set: v => { h = v; hiddenLog.push(`${id} ${v}`); }});
    }
    $("method").value = "impulse";
    $("method").dispatch("change");
    const impulseMsg = run => ({type: "fra_impulse", run, first_frame: 0, end_frame: 4800, peak_frame: 48,
                                sample_rate: 48000, response: 0, reference: -1, output: 0, excitation: 0});
    const gated = (run, revision) => ({type: "fra_gate", run, revision, start_ms: -4, end_ms: 51, taper_ms: 1,
        gate_resolution_hz: 18.18, method: "impulse", excitation: 0, sweep_s: 2, at_peak: false, output: 0, response: 0,
        reference: -1, level_dbfs: -20, sample_rate: 48000, low_hz: 100, high_hz: 1000,
        rows: [[100, 1000], [0, 0], [0, 0], [null, null], [null, null], [null, null]]});
    const lastGate = () => sockets[sockets.length - 1].sent.filter(m => m.type === "fra" && m.action === "gate").at(-1);
    deliver(impulseMsg(7));
    answers.shift()(4800);
    await tick();
    check("the first impulse: its panel and the gate panel shown (1 = yes)",
          !$("impulse-panel").hidden && !$("gate-panel").hidden ? 1 : 0, 1, 0);
    check("  its gate asked for (run)", lastGate() ? lastGate().run : -1, 7, 0);
    deliver(gated(7, lastGate().revision));
    checkText("FRA-16: the gate's length and resolution", $("gate-message").textContent,
              "Gate 55.00 ms, resolution 1/T about 18.2 Hz");
    check("FRA-16: both in fixed-width boxes (count of boxes)", ($("gate-message").innerHTML.match(/class="fw"/g) || []).length,
          2, 0);
    checkText("FRA-16: the impulse's peak", $("impulse-info").textContent, "Peak 1.00 ms");
    check("FRA-16: the peak in a fixed-width box (1 = yes)", /class="fw"/.test($("impulse-info").innerHTML) ? 1 : 0, 1, 0);
    check("the gated result of run 7 on show (1 = yes)", vm.runInContext("FraHistory.last() ? FraHistory.last().result.run : 0", sandbox) === 7 && /^Measurement \d+ /.test($("result-info").textContent) ? 1 : 0, 1, 0);
    {
        // the pictures' bar of an impulse measurement (framework_plan.md, Section 170.10)
        const no = vm.runInContext("FraHistory.last().no", sandbox);
        const run7 = vm.runInContext("historyText(FraHistory.last())", sandbox);
        checkText("picture bar: an impulse's Settings in full, its gate and rate with them", barOf("magnitude").settings,
                  `Measurement ${no} · logarithmic sweep, 100 Hz to 1 kHz, 2.00 s · Input 1 / stimulus · Output 1 at ` +
                  "-20.00 dBFS · stimulus phase reference · gate -4.00 to 51.00 ms, taper 1.00 ms · 48 kHz");
        checkText("picture bar: the impulse plot's Shown: its measurement, the gate drawn and the view",
                  barOf("impulse").shown, `${run7}; gate -4.00 to 51.00 ms, taper 1.00 ms, phase relative to time ` +
                  "zero; the gate and 10 ms either side");
    }
    check("SNR: a gated result without snr_db hides the SNR panel (1 = hidden)", $("snr-panel").hidden ? 1 : 0, 1, 0);
    deliver({...gated(7, lastGate().revision), snr_db: [31.5, 44.75]});
    check("SNR: a gated result with snr_db shows the SNR panel (1 = shown)", $("snr-panel").hidden ? 0 : 1, 1, 0);
    {
        // the gate's own error (fra_impulse_review.md, finding 1, option D): 0.5 dB at 100 Hz and none at 1 kHz give
        // one span, from 100 Hz to sqrt(100 x 1000) = 316.23 Hz, drawn in grey on the magnitude
        deliver({...gated(7, lastGate().revision), snr_db: [31.5, 44.75], gate_error_db: [-0.5, 0],
                 gate_error_deg: [0, 0]});
        const spans = JSON.parse(vm.runInContext("JSON.stringify(gateErrorSpansOf(shownResult(FraHistory.last())))",
                                                 sandbox));
        check("gate error: one span (count)", spans.length, 1, 0);
        check("gate error: from 100 Hz (Hz)", spans.length ? spans[0][0] : -1, 100, 1e-9);
        check("gate error: to sqrt(100 x 1000) Hz (Hz)", spans.length ? spans[0][1] : -1, Math.sqrt(1e5), 1e-9);
        const ctx = elements["fra-magnitude"].getContext();
        const rects = [];
        ctx.fillRect = () => rects.push({style: ctx.fillStyle, alpha: ctx.globalAlpha});
        elements["fra-magnitude"].dispatch("pointerleave");
        delete ctx.fillRect;
        check("gate error: the span drawn in grey on the magnitude (count of grey rectangles)",
              rects.filter(r => r.alpha === 0.1 && String(r.style).includes("--text")).length, 1, 0);
        deliver({...gated(7, lastGate().revision), snr_db: [31.5, 44.75]});
    }
    hiddenLog.length = 0;
    deliver(impulseMsg(8));
    await tick();
    check("FRA-12: a new impulse being fetched: the impulse and gate panels stay (1 = yes)",
          !$("impulse-panel").hidden && !$("gate-panel").hidden ? 1 : 0, 1, 0);
    check("FRA-12: and the result of run 7 stays on show (1 = yes)", vm.runInContext("FraHistory.last() ? FraHistory.last().result.run : 0", sandbox) === 7 && /^Measurement \d+ /.test($("result-info").textContent) ? 1 : 0,
          1, 0);
    answers.shift()(4800);
    await tick();
    check("FRA-12: the new samples here: the new impulse's gate asked for (run)", lastGate().run, 8, 0);
    check("FRA-12: until its reply, the result of run 7 stays (1 = yes)",
          vm.runInContext("FraHistory.last() ? FraHistory.last().result.run : 0", sandbox) === 7 &&
          /^Measurement \d+ /.test($("result-info").textContent) ? 1 : 0, 1, 0);
    deliver(gated(8, lastGate().revision));
    check("FRA-12: the reply: the result of run 8 (1 = yes)", vm.runInContext("FraHistory.last() ? FraHistory.last().result.run : 0", sandbox) === 8 && /^Measurement \d+ /.test($("result-info").textContent) ? 1 : 0, 1, 0);
    checkText("FRA-12: the panels were never hidden on the way (hidden set true; none)",
              hiddenLog.filter(e => e.endsWith("true")).join(", ") || "none", "none");
    deliver(impulseMsg(9));
    answers.shift()(10);  // fewer samples than the impulse's frames
    await tick();
    check("FRA-12: a new impulse that cannot be read: its panels go (1 = hidden)",
          $("impulse-panel").hidden && $("gate-panel").hidden ? 1 : 0, 1, 0);
    checkText("  and the message says why", $("message").textContent, "Incomplete impulse recording.");

    console.log("the impulse plot's y labels not cut (FRA-15)");
    // an impulse from -4e-5 to 5e-5 FS: the axis -6e-5 to 6e-5 in steps of 2e-5, labels "-0.00006" to "0.00006", 8
    // characters at the stand-in's 7 px each
    sandbox.fetch = async () => ({ok: true, arrayBuffer: async () => {
        const a = new Float32Array(4800);
        a[48] = 5e-5;
        a[60] = -4e-5;
        return a.buffer;
    }});
    deliver(impulseMsg(10));
    await tick();
    await tick();
    const ml = vm.runInContext("impulsePlot.m.l", sandbox);
    check("FRA-15: the impulse plot's left margin from its widest y label, 56 px + 6 px + 4 px (px)", ml, 66, 0);
    check("FRA-15: the widest label's left edge inside the canvas (px from the edge, at least 4)",
          Math.min(4, ml - 6 - 7 * "-0.00006".length), 4, 0);
    sandbox.fetch = async () => ({ok: true, arrayBuffer: async () => {
        const a = new Float32Array(4800);
        a[48] = 0.5;
        return a.buffer;
    }});
    deliver(impulseMsg(11));
    await tick();
    await tick();
    check("FRA-15: labels that fit the 60 px margin keep it, as the other plots have (px)",
          vm.runInContext("impulsePlot.m.l", sandbox), 60, 0);

    // ---- the harmonics from a synchronised sweep (interfaces.md, Section 13.3) -----------------------------------------
    console.log("the harmonics from a synchronised sweep (Section 13.3)");
    {
        // an impulse kept from 0.5 s ahead of the origin, its peak at frame 48
        sandbox.fetch = async () => ({ok: true, arrayBuffer: async () => {
            const a = new Float32Array(28800);
            a[24048] = 0.5;
            return a.buffer;
        }});
        const sweepImpulse = run => ({type: "fra_impulse", run, first_frame: -24000, end_frame: 4800, peak_frame: 48,
                                      sample_rate: 48000, response: 0, reference: -1, output: 0, excitation: 0});
        const harmonicsMsg = (run, harmonics, message) => ({type: "fra_harmonics", run, low_hz: 100, high_hz: 1000,
            sample_rate: 48000, rate_constant_s: 0.43, highest: 5, window_ms: 76.8, pre_ms: 15.4, resolution_hz: 10.9,
            freq_hz: [100, 200, 400, 800], thd_dbc: harmonics.length ? [-40, -45, null, null] : [null, null, null, null],
            thd_noise_dbc: harmonics.length ? [-50, -51, null, null] : [null, null, null, null], noise_from_ms: 900,
            harmonics, cut: harmonics.length ? [5] : [], filter_corrected: false, message});
        const four = [
            {k: 2, low_hz: 154, high_hz: 477, offset_ms: -298, dbc: [-41, -46, null, null], noise_dbc: [-55, -56, null, null]},
            {k: 3, low_hz: 154, high_hz: 318, offset_ms: -472, dbc: [-46, -50, null, null], noise_dbc: [-52, -54, null, null]},
            {k: 4, low_hz: 154, high_hz: 239, offset_ms: -596, dbc: [null, null, null, null], noise_dbc: [null, null, null, null]},
            {k: 5, low_hz: 154, high_hz: 191, offset_ms: -692, dbc: [null, null, null, null], noise_dbc: [null, null, null, null]},
        ];
        const cutMessage = "Harmonic 5 cut: the response kept is too short. Shorten the tail or the sweep.";
        deliver(sweepImpulse(20));
        deliver(harmonicsMsg(20, four, cutMessage));
        await tick();
        await tick();
        deliver(gated(20, lastGate().revision));
        check("the Distortion plot shown for the sweep's harmonics (1 = shown)", $("distortion-panel").hidden ? 0 : 1, 1, 0);
        check("  Save harm. shown in the Measurements panel (1 = shown)", $("dist-csv").hidden ? 0 : 1, 1, 0);
        checkText("  the message on its line", $("dist-note").textContent, cutMessage);
        elements["fra-distortion"].dispatch("pointermove", {offsetX: 0});
        const readout = $("distortion-cursor").textContent.replace(/\s+/g, " ");
        check(`  the readout at 100 Hz on the harmonics' frequencies (1 = THD -40.00, 2nd -41.00, 3rd -46.00; "${readout}")`,
              /^100\.0 Hz, THD -40\.00, 2nd -41\.00, 3rd -46\.00/.test(readout) ? 1 : 0, 1, 0);
        check(`  and the 2nd harmonic's noise floor (1 = noise -55.00; "${readout}")`, / noise -55\.00 dBc$/.test(readout) ? 1 : 0,
              1, 0);
        check("  the key \"noise\" shown (1 = shown)", $("dist-noise-key").hidden ? 0 : 1, 1, 0);
        elements["fra-distortion"].dispatch("pointerleave", {});
        // the whole record shows the places of the 2nd and the 3rd harmonic (-298 and -472 ms); the 4th and the 5th lie
        // ahead of the record kept
        const ctx = elements["fra-impulse"].getContext("2d");
        if (!vm.runInContext("fullImpulse", sandbox)) $("zoom").click();
        ctx.texts.length = 0;
        vm.runInContext("drawImpulse()", sandbox);
        const marks = ctx.texts.filter(t => ["H1", "H2", "H3", "H4", "H5"].includes(t));
        checkText("the impulse plot marks the harmonics' places in the record, H1 over the peak (the labels drawn)",
                  marks.join(" "), "H2 H3 H1");
        const axisTexts = ["\u2190 earlier", "Time (ms)", "later \u2192"].filter(t => ctx.texts.includes(t));
        checkText("the impulse plot's time axis says which end is earlier and which later (the texts drawn)",
                  axisTexts.join(" | "), "\u2190 earlier | Time (ms) | later \u2192");
        // the Distortion plot's own CSV
        let blob = null;
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { blob = b; return "blob:harmonics"; }, revokeObjectURL() {}};
        $("dist-csv").click();
        const parts = blob ? csvSplit(blob.text) : {time: [], rest: []}, lines = parts.rest;
        check("the CSV's time lines: written, ISO and Unix (interfaces.md, Section 37) (1 = yes)",
              timeLinesOk(parts.time, false), 1, 0);
        checkText("the CSV's header", lines[0] || "", "frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc," +
                  "thd_noise_dbc,hd2_noise_dbc,hd3_noise_dbc,hd4_noise_dbc,hd5_noise_dbc");
        checkText("  its first row, empty where not read", lines[1] || "", "100,-40,-41,-46,,,-50,-55,-52,,");
        check("  a row for each frequency and the closing line break (lines)", lines.length, 6, 0);
        // a band without harmonics: the plot says why
        deliver(sweepImpulse(21));
        deliver(harmonicsMsg(21, [], "No harmonics: the band is less than an octave."));
        await tick();
        await tick();
        deliver(gated(21, lastGate().revision));
        check("no harmonics in the band: the Distortion plot still shown (1 = shown)",
              $("distortion-panel").hidden ? 0 : 1, 1, 0);
        checkText("  the message on its line", $("dist-note").textContent, "No harmonics: the band is less than an octave.");
        // another run's impulse without its harmonics yet: none shown
        deliver(sweepImpulse(22));
        await tick();
        await tick();
        check("another run's impulse, its harmonics not here yet: the Distortion plot hidden (1 = hidden)",
              $("distortion-panel").hidden ? 1 : 0, 1, 0);
        // a stepped measurement picked last keeps its own Distortion plot, without the sweep's controls
        deliver({...steppedRes, run: 23});
        check("a stepped measurement picked last: Save harm., the sweep's line and key \"noise\" hidden (1 = hidden)",
              $("dist-csv").hidden && $("dist-note").hidden && $("dist-noise-key").hidden ? 1 : 0, 1, 0);
        // run 23 hidden again and run 21's sweep, which run 23 hid, shown and picked last
        vm.runInContext("FraHistory.toggle(FraHistory.last().id); FraHistory.toggle(FraHistory.list().find(e => " +
                        "e.result.method === 'impulse' && e.result.run === 21).id)", sandbox);
    }

    // ---- room acoustics from the impulse response (interfaces.md, Section 13.4) ----------------------------------------
    console.log("room acoustics from the impulse response (Section 13.4)");
    {
        check("before fra_room arrives for run 22: Room acoustics panel hidden (1 = hidden)",
              $("room-panel").hidden ? 1 : 0, 1, 0);
        const roomMsg = (run, bands, message = "") => ({
            type: "fra_room", run, sample_rate: 48000, start_ms: 10.0, end_ms: 1000.0, decay_step_ms: 5.0,
            bands, message,
        });
        const sampleBands = [
            {label: "broadband", centre_hz: 0, low_hz: 100, high_hz: 10000, edt_s: 0.78, t20_s: 0.80, t30_s: 0.81,
             r_edt: -0.998, r_t20: -0.9995, r_t30: -0.9997, curvature_pct: 1.25, c50_db: 1.4, c80_db: 4.7, d50: 0.58,
             ts_ms: 57.9, inr_db: 60.2, crossing_ms: 15.0, note: "", decay_db: [0, -10, -20, -30, -40]},
            {label: "500", centre_hz: 500, low_hz: 354, high_hz: 707, edt_s: 0.75, t20_s: 0.79, t30_s: null,
             r_edt: -0.995, r_t20: -0.999, r_t30: null, curvature_pct: null, c50_db: 1.1, c80_db: 4.5, d50: 0.56,
             ts_ms: 59.1, inr_db: 38.4, crossing_ms: 12.0, note: "INR under 45 dB: no T30", decay_db: [0, -12, -24, -36]},
            {label: "1k", centre_hz: 1000, low_hz: 707.9, high_hz: 1412.5, edt_s: 0.792, t20_s: 0.799, t30_s: 0.802,
             r_edt: -0.999, r_t20: -0.9996, r_t30: -0.9998, curvature_pct: 0.375, c50_db: 1.21, c80_db: 4.65, d50: 0.569,
             ts_ms: 58.9, inr_db: 59.7, crossing_ms: 10.0, note: "", decay_db: [0, -15, -30, -45, -60]},
        ];
        const ctx = elements["fra-room-decay"].getContext("2d");
        ctx.texts.length = 0;
        deliver(gated(22, lastGate().revision));  // run 22's measurement, picked last: the room results follow it
        deliver(roomMsg(22, sampleBands));
        check("fra_room for run 22: Room acoustics panel shown (1 = shown)", $("room-panel").hidden ? 0 : 1, 1, 0);
        check("  3 band rows rendered", $("room-rows").children.length, 3, 0);
        checkText("  default band selected is 1k", $("room-band").value, "1k");
        const row500 = $("room-rows").children[1];
        const row1k = $("room-rows").children[2];
        checkText("  1k row label and T30", row1k.children[0].textContent + "|" + row1k.children[3].textContent, "1 kHz|0.802");
        checkText("  1k row D50 in percent", row1k.children[7].textContent, "56.9");
        checkText("  500 Hz row missing T30 shows '-' and warning note",
                  row500.children[3].textContent + "|" + row500.children[10].textContent,
                  "-|INR under 45 dB: no T30");
        check("  decay plot draws Lundeby crossing label (1 = yes)", ctx.texts.includes("crossing") ? 1 : 0, 1, 0);
        // cursor hover on decay curve
        elements["fra-room-decay"].dispatch("pointermove", {offsetX: 60});
        const cur = $("room-cursor").textContent.replace(/\s+/g, " ");
        check(`  decay cursor readout at t = 0 ("${cur}")`, /^1 kHz: 0\.0 ms, 0\.00 dB$/.test(cur) ? 1 : 0, 1, 0);
        elements["fra-room-decay"].dispatch("pointerleave", {});
        checkText("  decay cursor clears on pointerleave", $("room-cursor").textContent, "");
        // clicking Broadband row selects it
        $("room-rows").children[0].click();
        checkText("  clicking Broadband row selects broadband in dropdown", $("room-band").value, "broadband");
        check("  Broadband row has selected class (1 = yes)",
              $("room-rows").children[0].classList.contains("selected") ? 1 : 0, 1, 0);
        // folding Room acoustics panel
        $("room-min").dispatch("click");
        check("  Room acoustics panel folds on minimize click (1 = yes)",
              $("room-panel").classList.contains("minimized") ? 1 : 0, 1, 0);
        checkText("  fold state remembered", String(store["scm-ui:/fra:minimized-room"]), "1");
        $("room-min").dispatch("click");
        check("  second click restores panel (1 = yes)",
              $("room-panel").classList.contains("minimized") ? 0 : 1, 1, 0);
        // CSV export
        let roomBlob = null;
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { roomBlob = b; return "blob:room"; }, revokeObjectURL() {}};
        check("  Save room shown in the Measurements panel (1 = shown)", $("room-csv").hidden ? 0 : 1, 1, 0);
        $("room-csv").click();
        const rlines = roomBlob ? csvSplit(roomBlob.text).rest : [];
        checkText("  room CSV header", rlines[0] || "",
                  "band,centre_hz,low_hz,high_hz,edt_s,t20_s,t30_s,r_edt,r_t20,r_t30,curvature_pct,c50_db,c80_db,d50,ts_ms,inr_db,crossing_ms,note");
        check("  room CSV row count (header + 3 bands + trailing CRLF = 5)", rlines.length, 5, 0);
        check("  room CSV 500 Hz row has empty t30_s and note (1 = yes)",
              rlines[2].startsWith("500,500,354,707,0.75,0.79,,-0.995,-0.999,,,") &&
              rlines[2].endsWith(",INR under 45 dB: no T30") ? 1 : 0, 1, 0);
        // message shown in warning style when present
        deliver(roomMsg(22, sampleBands.slice(0, 1), "No octave band lies inside the band measured; widen the sweep's band."));
        checkText("  room message displayed on note line", $("room-note").textContent,
                  "No octave band lies inside the band measured; widen the sweep's band.");
        check("  room message uses warning class (1 = yes)", /status-warning/.test($("room-note").className) ? 1 : 0, 1, 0);
        // stepped mode hides the Room acoustics panel
        $("method").value = "stepped";
        $("method").dispatch("change");
        check("  stepped mode hides Room acoustics panel (1 = hidden)", $("room-panel").hidden ? 1 : 0, 1, 0);
        $("method").value = "impulse";
        $("method").dispatch("change");
        check("  impulse mode shows Room acoustics panel again (1 = shown)", $("room-panel").hidden ? 0 : 1, 1, 0);
    }

    // ---- the speech transmission index from the impulse response (interfaces.md, Section 13.6) -----------------------
    console.log("the speech transmission index from the impulse response (Section 13.6)");
    {
        const sock = sockets[sockets.length - 1];
        check("before fra_sti arrives for run 22: STI panel hidden (1 = hidden)", $("sti-panel").hidden ? 1 : 0, 1, 0);
        const mods = [0.63, 0.79, 1, 1.26, 1.58, 2, 2.51, 3.16, 3.98, 5.01, 6.31, 7.94, 10, 12.59];
        const labels = ["125", "250", "500", "1k", "2k", "4k", "8k"];
        const inrNote = "INR 15.0 dB under 20 dB: the response's noise lowers the transfer";
        const stiMsg = (run, sti, extra = {}) => ({
            type: "fra_sti", run, sample_rate: 48000, start_ms: 10, end_ms: 1000, low_hz: 20, high_hz: 20000,
            mod_hz: mods, sti_response: 0.7, sti, noise_applied: true, auditory_applied: true, absolute: true,
            speech_source: "curve", noise_source: "measured", levels_note: "", message: "",
            bands: labels.map((label, k) => ({
                label, centre_hz: 125 * 2 ** k, low_hz: 89.1 * 2 ** k, high_hz: 177.8 * 2 ** k, mti: 0.5 + 0.01 * k,
                mti_response: 0.6 + 0.01 * k, speech_db: 54 - k, noise_db: 40 - k, c_noise: 0.96, c_aud: 0.999,
                inr_db: k === 0 ? 15 : 55, note: k === 0 ? inrNote : "", m: Array(14).fill(0.8), m_eff: Array(14).fill(0.7),
            })),
            ...extra,
        });
        deliver(stiMsg(22, 0.612));
        check("fra_sti for run 22: STI panel shown (1 = shown)", $("sti-panel").hidden ? 0 : 1, 1, 0);
        check("  the index on its line (1 = yes)",
              $("sti-value").textContent.startsWith("STI 0.612 · response alone 0.700 · ") ? 1 : 0, 1, 0);
        check("  7 octave rows rendered", $("sti-rows").children.length, 7, 0);
        const r1k = $("sti-rows").children[3];
        checkText("  1 kHz row: label, MTI and response alone",
                  r1k.children[0].textContent + "|" + r1k.children[1].textContent + "|" + r1k.children[2].textContent,
                  "1 kHz|0.530|0.630");
        checkText("  125 Hz row: the INR's note", $("sti-rows").children[0].children[8].textContent, inrNote);
        check("  the transfer plot names the octaves (1 = yes)",
              elements["fra-sti-mtf"].getContext("2d").texts.includes("8k") ? 1 : 0, 1, 0);
        let stiBlob = null;
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { stiBlob = b; return "blob:sti"; }, revokeObjectURL() {}};
        check("  Save STI shown in the Measurements panel (1 = shown)", $("sti-csv").hidden ? 0 : 1, 1, 0);
        $("sti-csv").click();
        const slines = stiBlob ? csvSplit(stiBlob.text).rest : [];
        check("  STI CSV header: the octave's columns, then the 14 transfers and the 14 with the levels (1 = yes)",
              (slines[1] || "").startsWith("band,centre_hz,low_hz,high_hz,mti,mti_response,speech_db,noise_db,c_noise," +
                                           "c_aud,inr_db,m_0.63_hz,") && (slines[1] || "").split(",").length === 40 ? 1 : 0,
              1, 0);
        check("  STI CSV: the summary line, header and 7 octaves (1 = yes)",
              (slines[0] || "").startsWith("# sti,0.612,sti_response,0.7,") && slines.length >= 9 ? 1 : 0, 1, 0);
        deliver(stiMsg(22, null, {levels_note: "measure the speech, with the test noise playing, first"}));
        checkText("  no levels: the index not given, the response's alone", $("sti-value").textContent,
                  "STI not given · response alone 0.700");
        check("  no levels: the reason on the note line in the warning colour (1 = yes)",
              $("sti-note").textContent.includes("measure the speech") && /status-warning/.test($("sti-note").className)
                  ? 1 : 0, 1, 0);
        const nul7 = [null, null, null, null, null, null, null];
        deliver(Object.assign(stateMsg(), {sti: {
            measure_s: 12,
            speech: {source: "typed", dba: 66, typed_db: [60, 61, 62, 63, 64, 65, 66], measured_dbfs: [-20, -21, -22, -23,
                     -24, -25, -26], measured_at: null, measured_channel: 0},
            noise: {source: "none", typed_db: nul7, measured_dbfs: null, measured_at: null, measured_channel: null, file: "",
                    file_channel: "1", file_dbfs: null},
            status: {measuring: "noise", done_s: 3.25, total_s: 12.25, message: "", input: 0, input_fs_spl: null},
        }}));
        checkText("  the dialog follows the state: speech source", $("sti-speech-src").value, "typed");
        checkText("  speech level", $("sti-dba").value, "66");
        checkText("  measuring time", $("sti-time").value, "12");
        checkText("  speech measured at 1 kHz (dBFS)", $("sti-speech-measured_dbfs-3").textContent, "-23.0");
        checkText("  the progress line", $("sti-progress").textContent, "Measuring noise: 3.3 of 12.3 s");
        check("  while measuring: Measure noise off, Cancel on (2 = both)",
              ($("sti-measure-noise").disabled ? 1 : 0) + ($("sti-cancel").disabled ? 0 : 1), 2, 0);
        const n0 = sock.sent.length;
        $("sti-speech-src").value = "measured";
        $("sti-speech-src").dispatch("change");
        const s1 = sock.sent[n0];
        check("  a new speech source sent (1 = yes)",
              s1 && s1.type === "sti" && s1.action === "settings" && s1.speech.source === "measured" ? 1 : 0, 1, 0);
        $("sti-measure-noise").click();
        const s2 = sock.sent[sock.sent.length - 1];
        check("  Measure noise sends a measurement (1 = yes)",
              s2 && s2.type === "sti" && s2.action === "measure" && s2.what === "noise" ? 1 : 0, 1, 0);
    }

    // ---- the periodic stimuli: the level as the peak or the rms, the periods averaged, no decay tail -------------------
    // (interfaces.md, Section 13; framework_plan.md, Section 40)
    console.log("the periodic stimuli: the level as the peak or the rms, the periods averaged");
    {
        const socket = () => sockets[sockets.length - 1];
        const lastStart = () => socket().sent.filter(m => m.type === "fra" && m.action === "start").at(-1);
        deliver({type: "fra_status", run: 40, phase: "complete", done: 3, total: 3, message: ""});
        deliver(stateMsg({pid: 300}));
        $("method").value = "impulse";
        $("excitation").value = "0";
        $("excitation").dispatch("change");
        check("logarithmic sweep: no level choice, the decay tail shown (1 = yes)",
              $("level-kind").hidden && !$("tail").hidden && $("repeats").hidden ? 1 : 0, 1, 0);
        $("excitation").value = "2";
        $("excitation").dispatch("change");
        check("periodic white noise: the level choice and the periods averaged shown, the decay tail hidden (1 = yes)",
              !$("level-kind").hidden && !$("repeats").hidden && $("tail").hidden && $("tail").disabled ? 1 : 0, 1, 0);
        check("periods averaged: 1 to 65535 (the command's 16 bits)", Number($("repeats").max), 65535, 0);
        $("level-kind").value = "rms";
        $("level-kind").dispatch("change");
        $("level").value = "-20";
        $("level").dispatch("input");
        // the run's length as set, in the field's tooltip: (P + 1) periods of 2^order frames (2^order - 1 for the MLS)
        const runLength = (p, order, exc) => {
            $("repeats").value = String(p);
            $("order").value = String(order);
            $("excitation").value = String(exc);
            $("excitation").dispatch("change");
            $("repeats").dispatch("input");
            return $("repeats").title;
        };
        checkText("run length: 1000 periods of order 10 at 48 kHz, 1001 x 1024 / 48000 = 21.355 s", runLength(1000, 10, 2),
                  "The run as set lasts about 21.4 s (one lead-in period and the periods averaged)");
        checkText("run length: the MLS, 64 periods of order 17, 65 x 131071 / 48000 = 177.49 s", runLength(64, 17, 4),
                  "The run as set lasts about 2 min 57 s (one lead-in period and the periods averaged)");
        checkText("run length: 65535 periods of order 17, 65536 x 131072 / 48000 = 178957 s", runLength(65535, 17, 2),
                  "The run as set lasts about 49.7 h (one lead-in period and the periods averaged)");
        checkText("run length: none for the logarithmic sweep", runLength(16, 15, 0), "");
        // every Sequence order the field takes, 4 to 19 (plan Section 83.6; fra_impulse_review.md, finding 5)
        checkText("run length: 1 period of order 19, 2 x 524288 / 48000 = 21.85 s", runLength(1, 19, 2),
                  "The run as set lasts about 21.8 s (one lead-in period and the periods averaged)");
        check("Sequence order: up to 19, one period inside the impulse result", Number($("order").max), 19, 0);
        runLength(1, 15, 4);
        check("Sequence order: the MLS from 5, its order 4 being shorter than the gate", Number($("order").min), 5, 0);
        runLength(1, 15, 2);
        check("Sequence order: the periodic noises from 4", Number($("order").min), 4, 0);
        checkText("run length: given for order 4 too, 1001 x 16 / 48000 = 0.334 s", /^The run as set lasts about /.test(
            runLength(1000, 4, 2)) ? "given" : "none", "given");
        runLength(16, 15, 2);
        $("start").click();
        const m = lastStart();
        // (the stand-in's fields have no min and max properties, so the level sent is not checked here)
        check("start, level as the rms: sent level \"rms\", 16 periods, excitation 2 (1 = yes)",
              m && m.level === "rms" && m.repeats === 16 && m.excitation === 2 ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "start", ok: true, run: 41, total: 17, message: "Waiting for excitation.",
                 warning: ""});
        deliver({type: "fra_status", run: 41, phase: "measuring", done: 5, total: 17, message: "Recording the response."});
        checkText("measuring: the periods averaged so far and the time left, 11 x 32768 / 48000 = 7.509 s",
                  $("message").textContent, "Averaged 5 of 16 periods, about 7.5 s left.");
        deliver({type: "fra_status", run: 41, phase: "complete", done: 17, total: 17, message: ""});
        $("level-kind").value = "peak";
        $("level-kind").dispatch("change");
        $("start").click();
        check("start, level as the peak: sent level \"peak\" (1 = yes)", lastStart()?.level === "peak" ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "start", ok: true, run: 42, total: 17, message: "Waiting for excitation.",
                 warning: ""});
        deliver({type: "fra_status", run: 42, phase: "complete", done: 17, total: 17, message: ""});
        // the excitation beyond Start and Stop (fra_impulse_review.md, finding 1, option B): 0 to 4 octaves each, sent
        // with the start
        check("Excite below Start and above Stop: 0 to 4 octaves (sum of the four limits)",
              ["excite-below", "excite-above"].reduce((s, id) => s + Number($(id).getAttribute("min")) +
                                                       Number($(id).getAttribute("max")), 0), 8, 0);
        $("excite-below").value = "1";
        $("excite-above").value = "0.5";
        $("start").click();
        check("start: the margins sent, 1 and 0.5 octaves (1 = yes)",
              lastStart()?.excite_below_oct === 1 && lastStart()?.excite_above_oct === 0.5 ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "start", ok: true, run: 43, total: 17, message: "Waiting for excitation.",
                 warning: ""});
        deliver({type: "fra_status", run: 43, phase: "complete", done: 17, total: 17, message: ""});
        $("excite-below").value = "0";
        $("excite-above").value = "0";
    }

    // ---- results so far (interfaces.md, Section 13.2) ----------------------------------------------------------------
    console.log("results so far: a stepped run measuring, then cancelled");
    {
        $("method").value = "stepped";
        $("method").dispatch("change");
        $("normalize").checked = true;
        const info = () => $("result-info").textContent;
        const rowsOf = freqs => [freqs, freqs.map(() => -1), freqs.map(() => 10), freqs.map(() => null),
                                 freqs.map(() => null), freqs.map(() => null), freqs.map(() => -80), freqs.map(() => -85),
                                 freqs.map(() => -90), freqs.map(() => -95)];
        const part = (run, normalized, freqs) => ({type: "fra_result", run, method: "stepped", output: 0, response: 0,
            reference: -1, normalized, partial: true, level_dbfs: -20, settle_ms: 70, dwell_ms: 240, sample_rate: 48000,
            filtered: false, rows: rowsOf(freqs), ...(normalized ? {norm_db: 0, norm_deg: 0} : {})});  // as sent now
        deliver({type: "fra_reply", action: "start", ok: true, run: 60, total: 5, message: "Aligning output and input.",
                 warning: ""});
        deliver({type: "fra_status", run: 60, phase: "measuring", done: 2, total: 5, message: ""});
        deliver(part(60, false, [100, 300]));
        check(`two points so far: the bar says measuring, not yet normalized (1 = yes; "${info()}")`,
              info().includes(" · measuring: the result so far") &&
              info().includes("Input 1 / stimulus, gain normalized at 1 kHz once that point is measured") ? 1 : 0, 1, 0);
        deliver({type: "fra_status", run: 60, phase: "measuring", done: 3, total: 5, message: ""});
        deliver(part(60, true, [100, 300, 1000]));
        check(`the 1 kHz point measured: normalized, still measuring (1 = yes; "${info()}")`,
              info().includes("Input 1 · gain normalized at 1 kHz") && info().includes("measuring: the result so far") ?
                  1 : 0,
              1, 0);
        deliver({type: "fra_status", run: 60, phase: "cancelled", done: 3, total: 5, message: "Measurement cancelled."});
        checkText("cancelled: the status line says the points measured are kept", $("message").textContent,
                  "Measurement cancelled. The 3 points measured are kept.");
        check(`cancelled: the bar calls the result incomplete (1 = yes; "${info()}")`,
              info().includes(" · incomplete: what was measured before the run ended") &&
              !info().includes("measuring") ? 1 : 0, 1, 0);

        deliver({type: "fra_reply", action: "start", ok: true, run: 61, total: 5, message: "Aligning output and input.",
                 warning: ""});
        deliver({type: "fra_status", run: 61, phase: "measuring", done: 1, total: 5, message: ""});
        deliver(part(61, false, [100]));
        deliver({type: "fra_status", run: 61, phase: "cancelled", done: 1, total: 5, message: "Measurement cancelled."});
        check(`cancelled before the 1 kHz point: not normalized, and so said (1 = yes; "${info()}")`,
              info().includes(", not normalized: its 1 kHz point was not measured") ? 1 : 0, 1, 0);
        checkText("  and one point kept", $("message").textContent, "Measurement cancelled. The point measured is kept.");

        deliver({type: "fra_reply", action: "start", ok: true, run: 62, total: 2, message: "Aligning output and input.",
                 warning: ""});
        deliver({type: "fra_status", run: 62, phase: "complete", done: 2, total: 2, message: "Measurement complete."});
        const whole = part(62, true, [100, 1000]);
        delete whole.partial;
        deliver(whole);
        check(`a complete result: no note of a partial one (1 = yes; "${info()}")`,
              !info().includes("measuring:") && !info().includes("incomplete") ? 1 : 0, 1, 0);
    }

    // ---- loop plots, a stored response and limit lines (framework_plan.md, Section 51) ------------------------------
    console.log("loop plots, a stored response and limit lines (Section 51)");
    {
        const run = code => vm.runInContext(code, sandbox);
        const fr = [100, 316.2277660168, 1000, 3162.277660168, 10000];
        const none = () => fr.map(() => null);
        const res = (n, gains, phases) => ({type: "fra_result", run: n, method: "stepped", output: 0, response: 0,
            reference: -1, normalized: false, level_dbfs: -20, settle_ms: 70, dwell_ms: 240, sample_rate: 48000,
            rows: [fr, gains, phases, none(), none(), none(), none(), none(), none(), none()]});
        // the interpolation against log f, and the limits' file
        check("interpLog: halfway in log f between 0 and 2 dB is 1 dB", run("interpLog([100, 1000], [0, 2], 316.2277660168)"), 1, 1e-9);
        check("interpLog: beyond the last point there is none (1 = null)", run("interpLog([100, 1000], [0, 2], 1001)") === null ? 1 : 0, 1, 0);
        check("interpLog: next to a gap there is none (1 = null)", run("interpLog([100, 1000], [0, null], 500)") === null ? 1 : 0, 1, 0);
        const text = "frequency,upper,lower\n100,1,-1\n1000,2,\n10000,3,-3\n";
        const parsed = run(`JSON.stringify(parseLimits(${JSON.stringify(text)}))`);
        checkText("parseLimits: a line of names skipped, an empty field is no limit", parsed,
                  JSON.stringify({f: [100, 1000, 10000], upper: [1, 2, 3], lower: [-1, null, -3]}));
        checkText("parseLimits: an upper limit below the lower one is refused",
                  run(`parseLimits("100;1;2").error`), "line 1: the upper limit lies below the lower one");
        checkText("parseLimits: frequencies that do not rise are refused",
                  run(`parseLimits("1000\\t1\\n100\\t1").error`), "the frequencies must rise from line to line");

        // the verdict: 2.5 dB at 1 kHz is 0.5 dB above 2 dB; -4 dB at 10 kHz is 1 dB below -3 dB, the worst
        deliver(res(20, [0, 0, 2.5, 0, -4], [-90, -90, -90, -90, -90]));
        run(`applyLimits(parseLimits(${JSON.stringify(text)}), "mask.csv")`);
        checkText("limits: the run fails, the worst point named", $("limits-info").textContent,
                  "Limits mask.csv: fail at 2 of 5 points, worst 1.00 dB below at 10.000 kHz");
        check("  in the error colour (1 = yes)", $("limits-info").className.includes("status-error") ? 1 : 0, 1, 0);
        deliver(res(21, [0, 0, 0, 0, 0], [-10, -20, -30, -40, -50]));
        checkText("limits: the next run passes", $("limits-info").textContent, "Limits mask.csv: pass, 5 points");
        check("limits: the verdict line shown in the Limits panel (1 = shown)", $("limits-info").hidden ? 0 : 1, 1, 0);
        check("  in the success colour (1 = yes)", $("limits-info").className.includes("status-ok") ? 1 : 0, 1, 0);
        run(`applyLimits(parseLimits("x"), "empty.csv")`);
        checkText("limits: a file without limits is named and the old limits stay", $("limits-info").textContent,
                  "Limits not read from empty.csv: no limits in the file");
        // the limit lines on the linear scale: a segment from 0 dB to 6.0206 dB, straight in dB against log f as the
        // verdict reads it, is drawn in pieces mapped to the linear scale, so its point halfway in log f lies at
        // 10^(3.0103/20) = 1.4142, not at 1.5 where a straight line on the linear plot would put it
        const limitHalf = run(`(() => {
            const pts = [];
            const ctx = new Proxy({}, {get: (t, k) => (k === "lineTo" ? (x, y) => pts.push([x, y]) : k in t ? t[k] : () => {}),
                                       set: (t, k, v) => { t[k] = v; return true; }});
            const saved = limits;
            limits = {f: [100, 1000], upper: [0, 6.020599913], lower: [null, null]};
            drawLimits({m: {l: 0, t: 0}, ctx}, f => Math.log10(f) - 2, v => v, 1, 1e9, v => 10 ** (v / 20));
            limits = saved;
            const p = pts.find(([x]) => Math.abs(x - 0.5) < 1e-9);
            return p ? p[1] : NaN;
        })()`);
        check("limits on the linear scale: halfway in log f between 0 and 6.02 dB the line lies at 1.4142", limitHalf,
              Math.SQRT2, 1e-6);
        $("limits-clear").dispatch("click");
        checkText("limits: Clear forgets them", $("limits-info").textContent, "");
        check("limits: the verdict line hidden again, no room kept (1 = hidden)", $("limits-info").hidden ? 1 : 0, 1, 0);

        // ---- the measurement history (interfaces.md, Section 30.6) ----
        // run 21 is in the list, shown and picked last; run 22, 1 dB higher and 5 degrees later, comes after it
        const rowsNow = () => $("history-list").children;
        const rowText = id => (rowsNow().find(b => b.dataset && b.dataset.id === String(id)) || {textContent: ""}).textContent;
        const lastRun = () => run("FraHistory.last() ? FraHistory.last().result.run : 0");
        const idOf = runNo => run(`FraHistory.list().find(e => e.result.run === ${runNo} && !e.result.stored_only).id`);
        // a measurement's number in the history, which names it on the page (the user's choice)
        const noOf = runNo => run(`FraHistory.list().find(e => e.result.run === ${runNo} && !e.result.stored_only).no`);
        onlyNewest();
        check("history: run 21 picked last (its run)", lastRun(), 21, 0);
        deliver(res(22, [1, 1, 1, 1, 1], [-15, -25, -35, -45, -55]));
        check("history: a new measurement is picked last (run 22)", lastRun(), 22, 0);
        check("history: and shown alone, the one before hidden (count shown)", run("FraHistory.shown().length"), 1, 0);
        check("history: the list newest first (1 = run 22's row first)",
              rowsNow()[0].textContent.includes(`#${noOf(22)} stepped`) ? 1 : 0, 1, 0);
        check("history: run 22 numbered one above the largest number before it",
              noOf(22), run("Math.max(...FraHistory.list().filter(e => e.result.run !== 22).map(e => e.no))") + 1, 0);
        check("history: a shown row is ticked and its square coloured (1 = yes)",
              rowsNow()[0].textContent.includes("✓") && rowsNow()[0].innerHTML.includes("var(--ch") ? 1 : 0, 1, 0);
        check("history: the row picked last is outlined (1 = yes)", rowsNow()[0].className.includes("picked") ? 1 : 0, 1, 0);
        check("history: Save norm. off without a reference (1 = disabled)", $("hist-save-rel").disabled ? 1 : 0, 1, 0);
        check("the list Relative to Ref is gone: Ref and Scale take its place (1 = not in the page)",
              html.includes('id="fra-compare"') ? 0 : 1, 1, 0);
        // a click on run 21 hides it, another shows it and picks it last; Ref marks it
        const click21 = () => rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch("click");
        click21();
        check("history: a click shows a hidden measurement and picks it last (run 21)", lastRun(), 21, 0);
        check("history: the two shown have two colours (1 = differ)",
              run(`FraHistory.colour(${idOf(21)}) !== FraHistory.colour(${idOf(22)})`) ? 1 : 0, 1, 0);
        click21();
        check("history: a click hides a shown measurement (count shown)", run("FraHistory.shown().length"), 1, 0);
        check("history: its row loses its tick (1 = no tick)", rowText(idOf(21)).includes("✓") ? 0 : 1, 1, 0);
        click21();
        check("history: another click shows it and picks it last (run 21)", lastRun(), 21, 0);
        $("hist-ref").dispatch("click");
        check("history: Ref marks the measurement picked last (1 = run 21's row says Ref)",
              rowText(idOf(21)).endsWith("Ref") ? 1 : 0, 1, 0);
        check("history: Save norm. off while the reference is picked last (1 = disabled)",
              $("hist-save-rel").disabled ? 1 : 0, 1, 0);
        // run 22 picked last again: Difference and Ratio at the cursor, both shown, named by their runs
        const row22 = () => rowsNow().find(b => b.dataset.id === String(idOf(22)));
        row22().dispatch("click");
        row22().dispatch("click");
        check("history: run 22 picked last again", lastRun(), 22, 0);
        // with a measurement marked Ref the plots are relative to it, the magnitude's Scale choosing dB re Ref or
        // x Ref (plan Section 51.7)
        const at = (scale, id) => {
            $("mag-scale").value = scale;
            $("mag-scale").dispatch("change");
            run("cursor = 2; redraw()");
            return $(id + "-cursor").textContent;
        };
        const md = at("db", "magnitude"), pd = at("db", "phase");
        check("Ref marked: the reference covers both, no warning on the note line (1 = none)",
              $("history-note").className.includes("status-warning") ? 0 : 1, 1, 0);
        const [n21, n22] = [noOf(21), noOf(22)];
        checkText("Ref marked, Scale dB: each shown measurement's magnitude in dB re the reference", md,
                  `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB re Ref`);
        checkText("Ref marked: the phase re the reference", pd, `1000.0 Hz, #${n21} 0.00, #${n22} -5.00 ° re Ref`);
        const mr = at("lin", "magnitude");
        checkText("Ref marked, Scale Linear: 10^(1/20) = 1.12 times the reference", mr,
                  `1000.0 Hz, #${n21} 1.00, #${n22} 1.12 × Ref`);
        $("mag-scale").value = "db";
        $("mag-scale").dispatch("change");
        run(`FraHistory.toggleRef(${idOf(21)})`);  // Ref unmarked, as Ref again on run 21 does
        const mo = at("db", "magnitude");
        checkText("Ref unmarked: each measurement as measured", mo, `1000.0 Hz, #${n21} 0.00, #${n22} 1.00 dB`);
        run(`FraHistory.toggleRef(${idOf(21)})`);  // marked again for the checks that follow
        // Save and Save norm.: the files' names and contents
        let blob = null;
        const made = [];
        const createElement = sandbox.document.createElement;
        sandbox.document.createElement = tag => { const e = createElement(tag); if (tag === "a") made.push(e); return e; };
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { blob = b; return "blob:fra"; }, revokeObjectURL() {}};
        $("hist-save").dispatch("click");
        checkText("Save: run 22's CSV, named by its number", made.at(-1)?.download || "", `fra-${n22}.csv`);
        checkText("Save: its header", blob ? csvSplit(blob.text).rest[0] : "", "frequency_hz,gain_db,phase_deg");
        check("Save norm. on: a reference, and another measurement picked last (1 = enabled)",
              $("hist-save-rel").disabled ? 0 : 1, 1, 0);
        $("hist-save-rel").dispatch("click");
        const lines = blob ? csvSplit(blob.text).rest : [];
        checkText("Save norm.: its name names both measurements", made.at(-1)?.download || "", `fra-${n22}-re-${n21}.csv`);
        checkText("Save norm.: its header", lines[0] || "", "frequency_hz,gain_db_re_ref,gain_ratio_re_ref,phase_deg_re_ref");
        checkText("Save norm.: the 1 kHz line (1 dB, 10^(1/20), -5 degrees)", lines[3] || "", `1000,1,${10 ** (1 / 20)},-5`);
        sandbox.document.createElement = createElement;
        // the note line, and the state kept in localStorage
        checkText("history: the note line counts the list", $("history-note").textContent,
                  `${run("FraHistory.list().length")} measurements, 2 shown · kept for this page only`);
        check("history: the list's state kept in localStorage (1 = yes)",
              JSON.parse(store["scm-ui:/fra:history"] || "{}").ref === idOf(21) ? 1 : 0, 1, 0);
        // a measurement normalized at 1 kHz is marked 1k Norm
        deliver({...res(24, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]), normalized: true});
        check("history: a measurement normalized at 1 kHz is marked 1k Norm (1 = yes)",
              rowsNow()[0].textContent.includes("1k Norm") ? 1 : 0, 1, 0);
        // Delete removes the one picked last for good: sent again, it is not added
        const no24 = run("FraHistory.last().no");
        $("hist-del").dispatch("click");
        check("Delete: run 24 gone from the list (1 = gone)", run("FraHistory.list().some(e => e.result.run === 24)") ? 0 : 1, 1, 0);
        deliver({...res(24, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]), normalized: true});
        check("Delete: the same result sent again stays deleted (1 = not added)",
              run("FraHistory.list().some(e => e.result.run === 24)") ? 0 : 1, 1, 0);
        // the newest deleted, its number comes again: the next measurement is numbered from those left in the list
        deliver(res(25, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]));
        check("numbering: after the newest was deleted, the next measurement takes its number again",
              run("FraHistory.last().no"), no24, 0);
        $("hist-del").dispatch("click");
        // the reference deleted: the plots as measured again
        rowsNow().find(b => b.dataset.id === String(idOf(21))).dispatch("click");  // hidden by run 24: shown, picked
        $("hist-del").dispatch("click");
        check("Delete of the reference: no reference left (1 = none)", run("FraHistory.ref() === null") ? 1 : 0, 1, 0);
        // the response the old Store kept moves into the history once, as a measurement marked Ref
        run(`memory.set(STORED_KEY, {run: 7, method: "stepped", f: [100, 1000], db: [0, -1], deg: [0, -10]}); migrateStored(FraHistory)`);
        check("the old Store's response in the history, marked Ref (1 = yes)",
              rowsNow()[0].textContent.includes(`#${run("FraHistory.ref().no")} stored`) &&
              rowsNow()[0].textContent.endsWith("Ref") ? 1 : 0, 1, 0);
        check("  and taken from where Store kept it (1 = gone)", store["scm-ui:/fra:stored"] === undefined ? 1 : 0, 1, 0);
        checkText("  its result line", $("result-info").textContent,
                  `Measurement ${run("FraHistory.ref().no")} · kept by Store before the history: gain and phase of H1 only`);
        // a reference covering less than a measurement shown (the user's choice): with a reference marked, the note
        // line says the reference's range in the caution colour; the measurement spans 100 Hz to 10 kHz, the reference
        // 100 Hz to 1 kHz
        deliver(res(926, [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]));
        const [refNo, no926, refId] = [run("FraHistory.ref().no"), run("FraHistory.last().no"), run("FraHistory.ref().id")];
        checkText("Ref's range: the note line says it", $("history-note").textContent,
                  `Ref #${refNo} covers only 100 Hz to 1 kHz`);
        check("  in the caution colour (1 = yes)", $("history-note").className.includes("status-warning") ? 1 : 0, 1, 0);
        check("  its title names the measurement and where it has no value (1 = yes)",
              $("history-note").title.includes(`above 1 kHz for #${no926}.`) ? 1 : 0, 1, 0);
        run(`FraHistory.toggleRef(${refId})`);  // Ref unmarked
        check("  Ref unmarked: the note line counts the list again (1 = yes)",
              /^\d+ measurements?, \d+ shown/.test($("history-note").textContent) ? 1 : 0, 1, 0);
        check("  in the plain colour (1 = yes)", $("history-note").className.includes("status-warning") ? 0 : 1, 1, 0);
        $("hist-del").dispatch("click");  // run 926 gone
        run(`FraHistory.remove(${refId})`);
        onlyNewest();

        // Nyquist: -0.5 at 1 kHz is the nearest approach to -1, at 0.5, a sensitivity peak of 6.02 dB
        const half = 20 * Math.log10(0.5);
        deliver(res(23, [-40, -30, half, -30, -40], [180, 180, 180, 180, 180]));
        $("loop").value = "nyquist";
        $("loop").dispatch("change");
        check("Loop plot Nyquist shows its panel (1 = shown)", $("polar-panel").hidden ? 0 : 1, 1, 0);
        run('requestDraw("polar")');
        checkText("Nyquist: the nearest approach to -1 and the sensitivity's peak", $("polar-info").textContent,
                  "Nearest to \u22121: 0.500 at 1.000 kHz, sensitivity peak 6.02 dB");
        // the pointer on the 1 kHz point moves the cursor of every plot there
        const pts = run("JSON.stringify(polarMap.pts)");
        const q = JSON.parse(pts)[2], P = run("polarPlot");
        run("cursor = null");
        elements["fra-polar"].dispatch("pointermove", {offsetX: q[0] + P.m.l + 1, offsetY: q[1] + P.m.t - 1});
        check("the pointer on the 1 kHz point sets the cursor there (index)", run("cursor"), 2, 0);
        const pc = $("polar-cursor").textContent;
        check(`  the loop plot's readout: Re -0.5, Im 0 ("${pc}"; 1 = yes)`,
              pc.includes("Re -0.5000") && /Im\s+[-]?0\.0000/.test(pc) ? 1 : 0, 1, 0);
        // Nichols: the critical point at -180° and 0 dB is labelled
        $("loop").value = "nichols";
        $("loop").dispatch("change");
        const ctx = elements["fra-polar"].getContext();
        ctx.texts = [];
        run('requestDraw("polar")');
        checkText("Nichols: the title", $("polar-title").textContent, "Nichols plot");
        check(`Nichols: the critical point labelled -180° (texts ${ctx.texts.filter(t => t.endsWith("°")).join(" ")}; 1 = yes)`,
              ctx.texts.includes("-180°") || ctx.texts.includes("180°") ? 1 : 0, 1, 0);
        $("loop").value = "off";
        $("loop").dispatch("change");
        check("Loop plot Off hides the panel (1 = hidden)", $("polar-panel").hidden ? 1 : 0, 1, 0);
    }

    // ---- the stimulus level as set ------------------------------------------------------------------------------------
    // The level field has no minimum (47d10baa removed it): a level below 0 dBFS must go out as it is, not held at 0 dBFS
    // by a missing minimum read as 0.
    console.log("the stimulus level as set");
    {
        const sock = sockets[sockets.length - 1];
        const n2 = sock.sent.length;
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        $("method").value = "stepped";
        $("mode").value = "single";
        deliver(stateMsg());
        $("level").value = "-24";
        $("level").dispatch("input");
        $("start").click();
        const startMsg = sock.sent.slice(n2).find(q => q.type === "fra" && q.action === "start");
        check("Run sends the level as set, -24 dBFS, not 0 (dBFS)", startMsg ? startMsg.dbfs : NaN, -24, 1e-9);
        check("  and the field keeps no minimum (1 = none)", $("level").min === "" || $("level").min === undefined ? 1 : 0,
              1, 0);
    }

    // ---- the automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 13.7) -----------------
    // The tick box's state and the rule's settings go in the start message, which the gateway turns into code 89 for a
    // stepped run; the gateway's kept form sets them. (This stand-in document takes no added markup, so the popup is
    // not built and the settings keep their values: the Sweeps page's check covers the popup.)
    console.log("the automatic refinement (Section 108.10)");
    {
        const sock = sockets[sockets.length - 1];
        const lastStart = () => sock.sent.filter(q => q.type === "fra" && q.action === "start").at(-1);
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        $("method").value = "stepped";
        deliver(stateMsg());
        $("start").click();
        const off = lastStart()?.refine;
        check("Run sends the refinement off with the decided settings (1 = off, 2 dB, 1/200, k 3, cap 200, P 30, no " +
              "phase or trend test)", off && off.on === false && off.threshold_db === 2 && off.finest === 200 &&
              off.k === 3 && off.cap === 200 && off.phase_deg === 30 && off.phase === false && off.trend === false &&
              !("quantity" in off) ? 1 : 0, 1, 0);
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        deliver(Object.assign(stateMsg(), {fra_settings: {method: "stepped", refine: {on: true, threshold_db: 3,
            finest: 10, k: 2, cap: 50, phase: true, phase_deg: 45, trend: false}}}));
        check("the gateway's kept refinement ticks the box (1 = ticked)", $("refine").checked ? 1 : 0, 1, 0);
        $("start").click();
        const on = lastStart()?.refine;
        check("  and Run sends it as kept (1 = on, 3 dB, 1/10, k 2, cap 50, the phase test at 45 degrees)",
              on && on.on === true && on.threshold_db === 3 && on.finest === 10 && on.k === 2 && on.cap === 50 &&
              on.phase === true && on.phase_deg === 45 && on.trend === false ? 1 : 0, 1, 0);
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        // the automatic level (framework_plan.md, Section 143.7): Run sends it with the start, off with the user's
        // defaults until the gateway's kept setting turns it on, then as kept; with one input it holds the response
        const al = lastStart()?.auto_level;
        check("Run sends the automatic level off with the user's defaults (1 = off, the response input, -1 dBFS, " +
              "2 dB, ceilings -0.5 dBFS, start -15.5 dBFS, 4 measurements)", al && al.on === false &&
              al.hold === "response" && al.target_dbfs === -1 && al.band_db === 2 && al.ceiling_dbfs === -0.5 &&
              al.other_ceiling_dbfs === -0.5 && al.start_dbfs === -15.5 && al.tries === 4 ? 1 : 0, 1, 0);
        deliver(Object.assign(stateMsg(), {fra_settings: {method: "stepped", auto_level: {on: true,
            hold: "reference", target_dbfs: -3, band_db: 1, ceiling_dbfs: -1, other_ceiling_dbfs: -2,
            start_dbfs: -20, tries: 6}}}));
        $("start").click();
        const alOn = lastStart()?.auto_level;
        check("  and Run sends it as kept, the reference input read as the response with one input (1 = yes)",
              alOn && alOn.on === true && alOn.hold === ($("mode").value === "pair" ? "reference" : "response") &&
              alOn.target_dbfs === -3 && alOn.band_db === 1 && alOn.ceiling_dbfs === -1 &&
              alOn.other_ceiling_dbfs === -2 && alOn.start_dbfs === -20 && alOn.tries === 6 ? 1 : 0, 1, 0);
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        deliver(Object.assign(stateMsg(), {fra_settings: {auto_level: {on: false, hold: "response",
            target_dbfs: -1, band_db: 2, ceiling_dbfs: -0.5, other_ceiling_dbfs: -0.5, start_dbfs: -15.5,
            tries: 4}}}));
    }

    // ---- the setup kept by the gateway (framework_plan.md, Section 86.14) ------------------------------------------
    console.log("the setup kept by the gateway (Section 86.14)");
    {
        const sock = sockets[sockets.length - 1];
        const kept = {method: "impulse", excitation: 2, mode: "pair", response: 1, reference: 0, normalize: false,
                      low_hz: 50, high_hz: 15000, points: 33, level_dbfs: -30, level: "rms", settle_ms: 90,
                      dwell_ms: 300, sweep_s: 3, order: 16, repeats: 8, timeout_s: 12, trigger_level: 0.1, tail_s: 2,
                      filtered: false, gate: {start_ms: -2, end_ms: 40, taper_ms: 0.5, at_peak: false}};
        const withKept = over => Object.assign(stateMsg(), {fra_settings: Object.assign({}, kept, over || {})});
        deliver(withKept());
        check("the form follows the gateway: method, excitation, mode, response and reference (1 = yes)",
              $("method").value === "impulse" && $("excitation").value === "2" && $("mode").value === "pair" &&
              $("response").value === "1" && $("reference").value === "0" ? 1 : 0, 1, 0);
        check("  low, high, points, order, periods averaged and the level's kind (1 = yes)",
              $("low").value === "50" && $("high").value === "15000" && $("points").value === "33" &&
              $("order").value === "16" && $("repeats").value === "8" && $("level-kind").value === "rms" ? 1 : 0, 1, 0);
        check("  the level, shown in dBFS (dBFS)", Number($("level").value), -30, 1e-9);
        check("  the normalize box unticked (1 = unticked)", $("normalize").checked ? 0 : 1, 1, 0);
        const gate = vm.runInContext("lastGate", sandbox);
        check("  the gate kept for the next impulse response (1 = -2 to 40 ms, taper 0.5 ms, not at the peak)",
              gate && gate.start === -2 && gate.end === 40 && gate.taper === 0.5 && gate.atPeak === false ? 1 : 0, 1, 0);
        const n0 = sock.sent.length;
        deliver(withKept());
        check("an unchanged state sends nothing back (messages)", sock.sent.length - n0, 0, 0);
        $("low").value = "60";
        $("form").dispatch("change", {target: $("low")});
        const last = sock.sent[sock.sent.length - 1];
        check("a changed field sends that field alone, the new value (1 = low_hz 60 and nothing else)",
              last && last.type === "fra" && last.action === "settings" && last.settings.low_hz === 60 &&
              Object.keys(last.settings).length === 1 ? 1 : 0, 1, 0);
        const n1 = sock.sent.length;
        $("form").dispatch("change", {target: $("low")});
        check("  the same setup is not sent twice (messages)", sock.sent.length - n1, 0, 0);
        sandbox.document.activeElement = $("high");
        $("high").value = "17000";
        deliver(withKept({low_hz: 60}));
        check("a field with the focus keeps what is typed (1 = yes)", $("high").value === "17000" ? 1 : 0, 1, 0);
        sandbox.document.activeElement = null;
        deliver(withKept({low_hz: 60, level_dbfs: -12.5}));
        check("a level set elsewhere comes into the field (dBFS)", Number($("level").value), -12.5, 1e-9);
        // RACE-13 (race_audit.md): a value typed with the focus while a state comes is sent when the field is left
        const settled = () => withKept({low_hz: 60, high_hz: 17000, level_dbfs: -12.5});
        deliver(settled());
        sandbox.document.activeElement = $("level");
        $("level").value = "-20";
        $("level").dispatch("input");
        deliver(settled());  // a state while the value is being typed
        sandbox.document.activeElement = null;
        let n = sock.sent.length;
        $("form").dispatch("change", {target: $("level")});
        let sent = sock.sent.slice(n).filter(m => m.type === "fra" && m.action === "settings");
        check("RACE-13: a level typed while a state comes is sent when the field is left (1 = -20 dBFS, alone)",
              sent.length === 1 && sent[0].settings.level_dbfs === -20 && Object.keys(sent[0].settings).length === 1 ?
              1 : 0, 1, 0);
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -20}));  // the gateway's next state holds it
        check("  and stays once the gateway holds it (dBFS)", Number($("level").value), -20, 1e-9);
        // RACE-14: a state built before the gateway read the change neither puts the old level back nor lets the next
        // change send it; past ScmFollow.HOLD_MS the gateway's value wins again
        sandbox.__followNow = 1000;
        $("level").value = "-18";
        $("level").dispatch("input");
        $("form").dispatch("change", {target: $("level")});
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -20}));  // built before the gateway read -18
        check("RACE-14: a stale state leaves the level just sent in the field (dBFS)", Number($("level").value), -18, 1e-9);
        $("points").value = "40";
        n = sock.sent.length;
        $("form").dispatch("change", {target: $("points")});
        sent = sock.sent.slice(n).filter(m => m.type === "fra" && m.action === "settings");
        check("  the next change sends only its own field (1 = points 40, no level)",
              sent.length === 1 && sent[0].settings.points === 40 && !("level_dbfs" in sent[0].settings) ? 1 : 0, 1, 0);
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -18, points: 40}));  // the gateway shows both
        sandbox.__followNow = 1000 + 3500;
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -16, points: 40}));  // later set elsewhere
        check("  once the gateway has shown it, a later value from elsewhere comes in (dBFS)", Number($("level").value),
              -16, 1e-9);
        $("level").value = "-14";
        $("level").dispatch("input");
        $("form").dispatch("change", {target: $("level")});
        sandbox.__followNow = 4500 + 3100;  // the gateway never shows -14: after 3 s its value wins
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -16, points: 40}));
        check("  a sent value the gateway never shows gives way to its value after 3 s (dBFS)", Number($("level").value),
              -16, 1e-9);
        delete sandbox.__followNow;
    }

    console.log("the 1k Norm switch (framework_plan.md, Sections 88 and 115)");
    {
        const run = code => vm.runInContext(code, sandbox);
        const none = n => Array.from({length: n}, () => null);
        // a stepped result on its own frequencies; 1000/1.1 Hz and 1100 Hz lie 1.1 times either side of 1 kHz, so the
        // value there is the mean of theirs
        const res = (n, f, gains, phases, extra) => ({type: "fra_result", run: n, method: "stepped", output: 0,
            response: 0, reference: -1, normalized: false, level_dbfs: -20, settle_ms: 70, dwell_ms: 240,
            sample_rate: 48000, rows: [f, gains, phases, ...Array.from({length: 7}, () => none(f.length))], ...extra});
        const shownRow = r => JSON.stringify(run(`shownResult(FraHistory.last()).rows[${r}]`).map(v => +v.toFixed(9)));
        const lastRow = () => $("history-list").children.find(b => b.className.includes("picked")) || {textContent: "", title: ""};
        let blob = null;
        const made = [];
        const createElement = sandbox.document.createElement;
        sandbox.document.createElement = tag => { const e = createElement(tag); if (tag === "a") made.push(e); return e; };
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { blob = b; return "blob:fra"; }, revokeObjectURL() {}};

        // a measurement without a 1 kHz point, switched on: the value interpolated between 909 Hz and 1.1 kHz
        deliver(res(31, [100, 1000 / 1.1, 1100, 10000], [0, 2, 4, 6], [-10, -20, -30, -40]));
        check("1k Norm: on once a measurement is picked (1 = enabled)", $("hist-norm").disabled ? 0 : 1, 1, 0);
        check("1k Norm: not pressed for a measurement shown as measured (1 = false)",
              $("hist-norm").getAttribute("aria-pressed") === "false" ? 1 : 0, 1, 0);
        $("hist-norm").dispatch("click");
        checkText("1k Norm on: the gain less the value interpolated at 1 kHz, 3 dB", shownRow(1), "[-3,-1,1,3]");
        checkText("1k Norm on: the phase as measured, the gain alone divided (Section 115)", shownRow(2),
                  "[-10,-20,-30,-40]");
        checkText("1k Norm on: the phase unwrapped as when shown as measured", JSON.stringify(run(
                  "(() => { const r = shownResult(FraHistory.last()); return unwrapPhase(r.rows[2], phaseAnchor(r)); })()")),
                  "[-10,-20,-30,-40]");
        check("1k Norm on: where the phase unwraps from, none (-1)", run("phaseAnchor(shownResult(FraHistory.last()))"),
              -1, 0);
        check("1k Norm on: pressed (1 = true)", $("hist-norm").getAttribute("aria-pressed") === "true" ? 1 : 0, 1, 0);
        check("1k Norm on: the list marks it 1k Norm (1 = yes)", lastRow().textContent.includes("1k Norm") ? 1 : 0, 1, 0);
        check("1k Norm on: its title says between which points (1 = yes)",
              lastRow().title.includes("interpolated between 909 Hz and 1.1 kHz") ? 1 : 0, 1, 0);
        check("1k Norm on: the result line says it is interpolated (1 = yes)",
              $("result-info").textContent.includes("normalized at 1 kHz (interpolated)") ? 1 : 0, 1, 0);
        const id31 = run("FraHistory.last().id");
        check("1k Norm on: kept in this browser with the history's state (1 = yes)",
              JSON.parse(store["scm-ui:/fra:history"] || "{}").norm?.[id31] === true ? 1 : 0, 1, 0);
        $("hist-save").dispatch("click");
        // the CSV's first line that is not a comment: its header (interfaces.md, Sections 8.2 and 37)
        const headerOf = b => (b ? csvSplit(b.text).rest.find(l => !l.startsWith("#")) : "") || "";
        check("1k Norm on: Save writes the comment line (1 = yes)", blob && blob.text.includes(
              "# gain normalized at 1 kHz, interpolated between 909 Hz and 1.1 kHz by the 1k Norm switch") ? 1 : 0, 1, 0);
        checkText("1k Norm on: Save's header names the relative gain and the phase", headerOf(blob),
                  "frequency_hz,relative_gain_db,phase_deg");
        $("hist-norm").dispatch("click");
        checkText("1k Norm off again: the gain as measured", shownRow(1), "[0,2,4,6]");
        check("1k Norm off again: nothing kept for it (1 = none)",
              JSON.parse(store["scm-ui:/fra:history"] || "{}").norm?.[id31] === undefined ? 1 : 0, 1, 0);

        // a measurement from 2 kHz to 20 kHz: refused, the note line says why, nothing changes
        deliver(res(32, [2000, 5000, 20000], [0, 1, 2], [0, 0, 0]));
        const no32 = run("FraHistory.last().no");
        $("hist-norm").dispatch("click");
        checkText("1k Norm refused: the note line says why", $("history-note").textContent,
                  `#${no32} covers 2 kHz to 20 kHz, not 1 kHz: not normalized`);
        check("  in the caution colour (1 = yes)", $("history-note").className.includes("status-warning") ? 1 : 0, 1, 0);
        check("  and the measurement stays as measured (1 = not normalized)",
              run("shownResult(FraHistory.last()).normalized") ? 0 : 1, 1, 0);
        $("hist-save").dispatch("click");
        check("  the next action in the list ends the note (1 = the count again)",
              $("history-note").textContent.includes("measurements") ? 1 : 0, 1, 0);

        // a run normalized when measured before the gateway divided the gain only, its phase divided too: shown with
        // norm_deg added back to its phase; switched off, the gateway's norm_db and norm_deg added back
        deliver(res(33, [100, 1000, 10000], [-6, 0, 6], [30, 0, -30], {normalized: true, norm_db: 6, norm_deg: -30}));
        check("1k Norm: pressed for a measurement normalized when measured (1 = true)",
              $("hist-norm").getAttribute("aria-pressed") === "true" ? 1 : 0, 1, 0);
        checkText("1k Norm on, a run kept from before: the gain as kept", shownRow(1), "[-6,0,6]");
        checkText("1k Norm on, a run kept from before: the phase with norm_deg added back", shownRow(2), "[0,-30,-60]");
        check("  where its phase unwraps from, none (-1)", run("phaseAnchor(shownResult(FraHistory.last()))"), -1, 0);
        $("hist-norm").dispatch("click");
        checkText("1k Norm off: the gain plus norm_db", shownRow(1), "[0,6,12]");
        checkText("1k Norm off: the phase plus norm_deg", shownRow(2), "[0,-30,-60]");
        check("1k Norm off: no 1k Norm mark (1 = none)", lastRow().textContent.includes("1k Norm") ? 0 : 1, 1, 0);
        $("hist-save").dispatch("click");
        check("1k Norm off: Save says the normalization was undone (1 = yes)", blob && blob.text.includes(
              "# as measured: the run's normalization at 1 kHz undone by the 1k Norm switch") ? 1 : 0, 1, 0);
        checkText("1k Norm off: Save's header names the gain", headerOf(blob),
                  "frequency_hz,gain_db,phase_deg");

        // a run normalized when measured, from before the gateway sent the value it divided by: refused
        deliver(res(34, [100, 1000, 10000], [-6, 0, 6], [30, 0, -30], {normalized: true}));
        const no34 = run("FraHistory.last().no");
        $("hist-norm").dispatch("click");
        checkText("1k Norm refused for a run without norm_db: the note line", $("history-note").textContent,
                  `#${no34} was measured normalized, its 1 kHz value not kept`);
        check("  and it stays normalized (1 = yes)", run("shownResult(FraHistory.last()).normalized") ? 1 : 0, 1, 0);
        checkText("  its phase as kept, divided at 1 kHz", shownRow(2), "[30,0,-30]");
        check("  where its phase unwraps from: its 1 kHz point (index 1)", run("phaseAnchor(shownResult(FraHistory.last()))"),
              1, 0);
        $("hist-save").dispatch("click");
        checkText("  Save's header names its relative phase", headerOf(blob), "frequency_hz,relative_gain_db,relative_phase_deg");

        // a run the gateway normalized at 1 kHz now, its gain divided only: norm_deg 0
        deliver(res(35, [100, 1000, 10000], [-6, 0, 6], [10, -20, -40], {normalized: true, norm_db: 6, norm_deg: 0}));
        checkText("a run normalized by its gain when measured: shown as kept (deg)", shownRow(2), "[10,-20,-40]");
        $("hist-norm").dispatch("click");
        checkText("  switched off: the gain plus norm_db", shownRow(1), "[0,6,12]");
        checkText("  switched off: the phase as it was", shownRow(2), "[10,-20,-40]");
        $("hist-norm").dispatch("click");
        sandbox.document.createElement = createElement;
    }

    // ---- Align delay and the delay kept (framework_plan.md, Section 89; interfaces.md, Section 13.5) ----------------
    console.log("Align delay and the delay kept (framework_plan.md, Section 89)");
    {
        const sock = sockets[sockets.length - 1];
        const none = "No delay kept: the next stepped run aligns first.";
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        $("method").value = "stepped";
        $("mode").value = "single";
        deliver(stateMsg());
        $("mode").dispatch("change");
        check("stepped sine, one input: Align time, Align delay and the line shown (1 = yes)",
              !$("align").hidden && !$("align-run").hidden && !$("align-line").hidden ? 1 : 0, 1, 0);
        check("  Align delay enabled (1 = yes)", $("align-run").disabled ? 0 : 1, 1, 0);
        checkText("  no delay kept yet: the line", $("align-text").textContent, none);
        check("  x disabled with nothing to forget (1 = disabled)", $("align-forget").disabled ? 1 : 0, 1, 0);
        check("  the Align time in a form of its own, so that Run does not check it (1 = yes)",
              $("align").getAttribute("form") === "fra-align-form" ? 1 : 0, 1, 0);
        $("mode").value = "pair";
        $("mode").dispatch("change");
        check("two inputs: the field, the button and the line hidden (1 = yes)",
              $("align").hidden && $("align-run").hidden && $("align-line").hidden ? 1 : 0, 1, 0);
        check("  the hidden field disabled (1 = yes)", $("align").disabled ? 1 : 0, 1, 0);
        $("mode").value = "single";
        $("mode").dispatch("change");
        $("method").value = "impulse";
        $("method").dispatch("change");
        check("the impulse methods: hidden (1 = yes)",
              $("align").hidden && $("align-run").hidden && $("align-line").hidden ? 1 : 0, 1, 0);
        $("method").value = "stepped";
        $("method").dispatch("change");

        // Align delay sends the time, the level, the outputs and the response input
        $("align").value = "2.5";
        $("level").value = "-18";
        $("level").dispatch("input");
        const n0 = sock.sent.length;
        $("align-run").click();
        const msg = sock.sent.slice(n0).find(q => q.type === "fra" && q.action === "align");
        check("Align delay: sent (1 = yes)", msg ? 1 : 0, 1, 0);
        check("  the Align time (s)", msg ? msg.seconds : NaN, 2.5, 0);
        check("  the stimulus peak (dBFS)", msg ? msg.dbfs : NaN, -18, 1e-9);
        check("  the outputs (mask)", msg ? msg.outputs : NaN, 1, 0);
        check("  the response input (from 0)", msg ? msg.response : NaN, Number($("response").value), 0);
        check("  Align delay disabled while the reply is awaited (1 = disabled)", $("align-run").disabled ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "align", ok: true, run: 900, total: 0, message: "Aligning output and input.",
                 warning: ""});
        checkText("aligning: the run's line", $("message").textContent, "Aligning output and input.");
        check("  Run and Align delay disabled, Cancel enabled (1 = yes)",
              $("start").disabled && $("align-run").disabled && !$("cancel").disabled ? 1 : 0, 1, 0);
        deliver({type: "fra_status", run: 900, kind: "align", phase: "complete", done: 1, total: 0,
                 message: "Delay aligned."});
        checkText("complete: the alignment's end said on the run's line", $("message").textContent, "Delay aligned.");
        check("  Align delay enabled again (1 = yes)", $("align-run").disabled ? 0 : 1, 1, 0);
        deliver({type: "fra_align", have: true, frames: 5137.25, ms: 107.0260417, quality: 0.987, at: 1765965600,
                 output: 0, response: 1, filtered: false, by: "align", seconds: 2.5});
        const t = new Date(1765965600 * 1000).toLocaleTimeString();
        checkText("the line: the delay in ms and in samples, its quality and when", $("align-text").textContent,
                  `Delay kept: 107.026 ms (5137.25 frames), quality 0.987, ${t}`);
        check("  its title: by Align delay, the output and the input (1 = yes)",
              $("align-text").title.includes("from Align delay, 2.5 s, output 1 to input 2;") ? 1 : 0, 1, 0);
        check("  x enabled (1 = yes)", $("align-forget").disabled ? 0 : 1, 1, 0);
        deliver({type: "fra_status", run: 901, phase: "complete", done: 2, total: 2, message: "Measurement complete."});
        checkText("a stepped run's end: left to the result bar, as before", $("message").textContent, "");
        deliver({type: "fra_align", have: true, frames: 5140.5, quality: 0.5, at: 1765965700, output: 1, response: 0,
                 filtered: true, by: "run", seconds: 0.35});
        check("a run's own burst, no rate known: in samples only, the title says so (1 = yes)",
              $("align-text").textContent.startsWith("Delay kept: 5140.50 frames, quality 0.500, ") &&
              $("align-text").title.includes("from a run's own 0.35 s burst, output 2 to input 1 (filtered)") ? 1 : 0,
              1, 0);
        const n1 = sock.sent.length;
        $("align-forget").click();
        check("x: sends forget (1 = yes)",
              sock.sent.slice(n1).some(q => q.type === "fra" && q.action === "forget") ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "forget", ok: true, run: null, total: null, message: "delay forgotten",
                 warning: ""});
        deliver({type: "fra_align", have: false});
        checkText("forgotten: the line", $("align-text").textContent, none);
        check("  x disabled again (1 = disabled)", $("align-forget").disabled ? 1 : 0, 1, 0);
        check("  nothing said on the run's line by the reply (1 = empty)", $("message").textContent === "" ? 1 : 0, 1, 0);

        // the Align time kept with the setup (align_s)
        $("align").value = "3";
        $("form").dispatch("change", {target: $("align")});
        const last = sock.sent[sock.sent.length - 1];
        check("the Align time sent with the setup (s)", last && last.action === "settings" ? last.settings.align_s : NaN,
              3, 0);
        deliver(Object.assign(stateMsg(), {fra_settings: {align_s: 4}}));
        check("  and follows the gateway's (s)", Number($("align").value), 4, 0);

        // an engine restart: the delay was the old engine's
        deliver({type: "fra_align", have: true, frames: 1, ms: 0.02, quality: 1, at: 1765965800, output: 0, response: 0,
                 filtered: false, by: "align", seconds: 1});
        deliver(stateMsg({pid: 101}));
        checkText("an engine restart: the line says none", $("align-text").textContent, none);
    }

    // ---- the curve fit relative to the reference marked (framework_plan.md, Sections 114 and 115) --------------------
    console.log("the curve fit relative to the reference (Sections 114 and 115)");
    {
        const run = code => vm.runInContext(code, sandbox);
        // a measurement H and a reference R over a narrower span, R's points fewer: the fit takes H/R, R interpolated
        // against log f between its points, nothing beyond them, and each point's SNR from both
        const fH = [100, 200, 500, 1000, 2000, 5000, 10000], fR = [200, 1000, 5000];
        const hDb = [-1, -2, -3, -4, -5, -6, -7], hDeg = [-10, -20, -30, -40, -50, -60, -70];
        const hSnr = [40, 41, 42, 43, 44, 45, 46];
        const rDb = [1, 2, 4], rDeg = [5, 10, 20], rSnr = [30, 35, 40];
        const rows = (f, db, deg, snr) => [f, db, deg, ...Array.from({length: 7}, () => f.map(() => null)), snr];
        const own = (key, f, db, deg, snr) => ({type: "fra_result", run: 0, method: "stepped", output: 0, response: 0,
            reference: -1, normalized: false, stored_only: true, rows: rows(f, db, deg, snr)});
        const idR = run(`FraHistory.addOwn("check:refR", Date.now(), ${JSON.stringify(own("R", fR, rDb, rDeg, rSnr))},
                                           true).id`);
        const idH = run(`FraHistory.addOwn("check:refH", Date.now(), ${JSON.stringify(own("H", fH, hDb, hDeg, hSnr))},
                                           false).id`);
        const noR = run(`FraHistory.get(${idR}).no`);
        const m = () => JSON.parse(run("JSON.stringify(fitMeasurement())"));
        // R at f against log f, as interpLog takes it
        const at = (v, f) => {
            const k = fR.findIndex((x, i) => i + 1 < fR.length && f >= x && f <= fR[i + 1]);
            if (k < 0) return null;
            const u = Math.log10(f / fR[k]) / Math.log10(fR[k + 1] / fR[k]);
            return v[k] + (v[k + 1] - v[k]) * u;
        };
        let a = m();
        check("the picked measurement is H (1 = yes)", a && a.entry.id === idH ? 1 : 0, 1, 0);
        checkText("relative: the reference's id and number", JSON.stringify(a.relative), JSON.stringify({id: idR, no: noR}));
        let worst = 0, nulls = 0, snrWorst = 0;
        fH.forEach((f, i) => {
            const gDb = at(rDb, f) === null ? null : hDb[i] - at(rDb, f);
            if (gDb === null) { nulls += a.re[i] === null && a.im[i] === null ? 1 : 0; return; }
            const gDeg = hDeg[i] - at(rDeg, f), mag = 10 ** (gDb / 20), ph = gDeg * Math.PI / 180;
            worst = Math.max(worst, Math.abs(a.re[i] - mag * Math.cos(ph)), Math.abs(a.im[i] - mag * Math.sin(ph)));
            const s = -10 * Math.log10(10 ** (-hSnr[i] / 10) + 10 ** (-at(rSnr, f) / 10));
            snrWorst = Math.max(snrWorst, Math.abs(a.snr[i] - s));
        });
        check("H/R at H's frequencies within R's span: largest error of re and im", worst, 0, 1e-12);
        check("  none beyond R's span (points at 100 Hz and 10 kHz)", nulls, 2, 0);
        check("  each point's SNR from both, the noise powers adding: largest error (dB)", snrWorst, 0, 1e-9);
        check("  shown as measured: shown_db 0", a.shown_db, 0, 0);
        // the 1k Norm switches (Section 115): the data as shown, H/R raised by H's 1 kHz gain divided out (4 dB) and
        // lowered by R's (2 dB taken off R raises H/R by 2 dB), the phase as it was
        run(`FraHistory.setNorm(${idR}, true, false)`);
        let b = m();
        check("1k Norm on for R: shown_db, R's 2 dB at 1 kHz (dB)", b.shown_db, 2, 1e-12);
        check("  the data raised by it: largest error of re and im", Math.max(...a.re.flatMap((v, i) => (v === null ? [] :
              [Math.abs(b.re[i] - v * 10 ** 0.1), Math.abs(b.im[i] - a.im[i] * 10 ** 0.1)]))), 0, 1e-12);
        run(`FraHistory.setNorm(${idH}, true, false)`);
        b = m();
        check("and on for H: shown_db, 4 + 2 (dB)", b.shown_db, 6, 1e-12);
        check("  the phase as it was: largest change (deg)", Math.max(...a.re.flatMap((v, i) => (v === null ? [] :
              [Math.abs(Math.atan2(b.im[i], b.re[i]) - Math.atan2(a.im[i], v)) * 180 / Math.PI]))), 0, 1e-9);
        run(`FraHistory.setNorm(${idR}, false, false); FraHistory.setNorm(${idH}, false, false)`);
        // asMeasuredModel: a table's response times R as measured, at the response's own frequencies, its shown_db off
        const tb = JSON.parse(run(`JSON.stringify(asMeasuredModel({relative_to: {id: ${idR}, no: ${noR}}},
            {rows: [[500, 1000, 10000], [3, 3, 3], [175, 10, 10]], unwrapped_phase_deg: [175, 10, 10]}))`));
        check("asMeasuredModel: the gain at 500 Hz, R interpolated (dB)", tb.rows[1][0], 3 + at(rDb, 500), 1e-12);
        check("  the phase at 500 Hz, within +-180 (deg)", tb.rows[2][0], 175 + at(rDeg, 500) - 360, 1e-12);
        check("  and unwrapped (deg)", tb.unwrapped_phase_deg[0], 175 + at(rDeg, 500), 1e-12);
        check("  nothing beyond R's span (1 = null)", tb.rows[1][2] === null && tb.rows[2][2] === null ? 1 : 0, 1, 0);
        check("  no reference: the result itself (1 = yes)",
              run("(() => { const r = {rows: [[1], [2], [3]], unwrapped_phase_deg: [3]}; " +
                  "return asMeasuredModel({}, r) === r; })()")
                  ? 1 : 0, 1, 0);
        check("  a reference that is gone: null (1 = null)",
              run("asMeasuredModel({relative_to: {id: -5, no: 99}}, {rows: [[1], [2], [3]], unwrapped_phase_deg: [3]})") ===
                  null ? 1 : 0, 1, 0);
        const sh = JSON.parse(run(`JSON.stringify(asMeasuredModel({relative_to: {id: ${idR}, no: ${noR}}, shown_db: 6},
            {rows: [[1000], [3], [10]], unwrapped_phase_deg: [10]}))`));
        check("  with shown_db 6: the gain at 1 kHz, 3 + R's 2 - 6 (dB)", sh.rows[1][0], -1, 1e-12);
        const only = JSON.parse(run("JSON.stringify(asMeasuredModel({shown_db: 4}, " +
            "{rows: [[100, 1000], [1, 2], [-10, -20]], unwrapped_phase_deg: [-10, -20]}))"));
        checkText("  shown_db without a reference: the gain less it, the phase as it was", JSON.stringify(only.rows),
                  JSON.stringify([[100, 1000], [-3, -2], [-10, -20]]));
        // the measurement marked Ref itself, or no Ref: H as measured
        run(`FraHistory.toggleRef(${idH})`);
        a = m();
        check("H marked Ref itself: not relative (1 = yes)", a.relative === null ? 1 : 0, 1, 0);
        check("  H as measured at 1 kHz (re)", a.re[3], 10 ** (-4 / 20) * Math.cos(-40 * Math.PI / 180), 1e-12);
        run(`FraHistory.toggleRef(${idH})`);
        a = m();
        check("no Ref: not relative (1 = yes)", a.relative === null && a.re[0] !== null ? 1 : 0, 1, 0);
        run(`FraHistory.remove(${idH}); FraHistory.remove(${idR})`);
    }

    // ---- the list's Save .m and Save .py (framework_plan.md, Section 116) -----------------------------------------------
    console.log("the list's Save .m and Save .py (Section 116)");
    {
        const run = code => vm.runInContext(code, sandbox);
        const f = [100, 1000, 10000];
        const rows = [f, [0, -6, -20], [-5, -45, -85], ...Array.from({length: 7}, () => f.map(() => null)), [40, 50, 30]];
        const r = {type: "fra_result", run: 0, method: "stepped", output: 0, response: 1, reference: -1,
                   normalized: false, stored_only: true, level_dbfs: -20, rows};
        const id = run(`FraHistory.addOwn("check:script", Date.now(), ${JSON.stringify(r)}, false).id`);
        const no = run(`FraHistory.get(${id}).no`);
        let blob = null;
        const made = [];
        const createElement = sandbox.document.createElement;
        sandbox.document.createElement = tag => { const e = createElement(tag); if (tag === "a") made.push(e); return e; };
        sandbox.Blob = class { constructor(parts) { this.text = parts.join(""); } };
        sandbox.URL = {createObjectURL: b => { blob = b; return "blob:fra"; }, revokeObjectURL() {}};
        check("Save .m and Save .py enabled with a measurement picked (1 = yes)",
              !$("hist-save-m").disabled && !$("hist-save-py").disabled ? 1 : 0, 1, 0);
        $("hist-save-m").dispatch("click");
        checkText("Save .m: the file's name", made.length ? made.at(-1).download : "", `fra_${no}.m`);
        check("  a measurement without a fit: no model (1 = no z_hz)", blob && !blob.text.includes("z_hz") ? 1 : 0, 1, 0);
        check("  its gain as measured: H at 1 kHz is 10^(-6/20) at -45 deg (re)", Number((blob.text.match(
              /^H = complex\(\[\n\s*\S+\n\s*(\S+)/m) || [])[1]), 10 ** (-6 / 20) * Math.cos(-Math.PI / 4), 1e-15);
        // with the 1k Norm switch on, the data as the list shows them: the gain raised by 6 dB, the phase as measured
        run(`FraHistory.setNorm(${id}, true, false)`);
        $("hist-save-py").dispatch("click");
        checkText("Save .py: the file's name", made.at(-1).download, `fra_${no}.py`);
        check("  1k Norm on: H at 1 kHz of magnitude 1, its phase -45 deg (re)", Number((blob.text.match(
              /^H = np\.array\(\[\n\s*\S+, (\S+),/m) || [])[1]), Math.cos(-Math.PI / 4), 1e-15);
        check("  the comment says so (1 = yes)", blob.text.includes("(the 1k Norm switch), which raises it by 6 dB; " +
              "the phase is as measured.") ? 1 : 0, 1, 0);
        run(`FraHistory.setNorm(${id}, false, false)`);
        // its own fit: the model with it, the data in the fit's basis
        run(`FraHistory.setFit(${id}, {gain: 2, delay: 0.001, poles: [[-100, 0]], zeros: [], pole_fixed: [false],
             zero_fixed: [], why: "fixed", free_poles: 1, free_zeros: 0, steps: [[1, 0, 1]], chi2_nu: 1.5,
             region: [100, 10000], settings: {mode: "fixed", poles: 1, zeros: 0, test: "chi2", k: 3, s0: 2,
             weights: "snr", floor: 0, delay_mode: "entered", delay: 0.001}, shown_db: 0})`);
        $("hist-save-m").dispatch("click");
        check("its own fit: the model in the file (1 = K_hz 2 and T 0.001)",
              blob.text.includes("\nK_hz = 2;") && blob.text.includes("\nT = 0.001;") ? 1 : 0, 1, 0);
        check("  the fit's outcome and setup in the comments (1 = yes)", blob.text.includes(`% The model: the fit of #${no}.`) &&
              blob.text.includes("% Fixed Order: 1 pole and 0 zeros free, chi-square per degree of freedom 1.5") ?
              1 : 0, 1, 0);
        // a fit made over a reference that is gone: the measurement as the list shows it, without the model
        run(`FraHistory.setFit(${id}, {...FraHistory.get(${id}).fit, relative_to: {id: -9, no: 99}})`);
        $("hist-save-py").dispatch("click");
        check("a fit over a reference that is gone: no model, the reason in the comments (1 = yes)",
              !blob.text.includes("z_hz") && blob.text.includes("Its fit was made over #99, which is gone: the model is " +
              "left out.") ? 1 : 0, 1, 0);
        sandbox.document.createElement = createElement;
        run(`FraHistory.remove(${id})`);
    }

    // ---- the Nyquist pop-up's curves (framework_plan.md, Section 144.7; interfaces.md, Section 9.12) ----------------
    // The page's accessor of the pop-up (nyquist_popup.js, whose dialog needs a document: checked in a browser by
    // nyquist_popup_render_check.py): every measurement shown as the magnitude plot draws it, as real and imaginary parts.
    console.log("the Nyquist pop-up's curves, unit and readout (Section 144.7)");
    {
        const run = code => vm.runInContext(code, sandbox);
        const text = html => String(html).replace(/<[^>]*>/g, "");
        if (run("!!FraHistory.ref()")) run("FraHistory.toggleRef(FraHistory.ref().id)");
        const f4 = [10, 100, 1000, 10000];
        const a = {type: "fra_result", run: 0, method: "stepped", output: 0, response: 0, reference: 1, normalized: false,
                   stored_only: true, level_dbfs: -20,
                   rows: [f4, [0, -6, -20, -40], [0, -45, -90, -135], [-1, -7, -21, -41], [0, -40, -85, -130],
                          [1, 1, 1, 1]]};
        const b = {type: "fra_result", run: 0, method: "stepped", output: 0, response: 1, reference: -1,
                   normalized: false, stored_only: true, level_dbfs: -20, rows: [[10, 100, 1000], [-3, -3, -3], [10, 20, 30]]};
        const idA = run(`FraHistory.addOwn("check:nyquist-a", Date.now(), ${JSON.stringify(a)}, false).id`);
        run(`for (const e of FraHistory.shown()) if (e.id !== ${idA}) FraHistory.toggle(e.id); displayResult();`);
        let c = run("nyquistCurves()");
        check("one measurement with a reference input: H1 and H2 (count)", c.length, 2, 0);
        check("  H1 solid, the cursor's, its decades labelled, a dot at each point (1 = yes)",
              !c[0].dash && c[0].main && c[0].labelled && c[0].dots ? 1 : 0, 1, 0);
        check("  H2 dashed, not the cursor's, unlabelled, no dots (1 = yes)",
              c[1].dash && !c[1].main && !c[1].labelled && !c[1].dots ? 1 : 0, 1, 0);
        check("  H1 at 100 Hz: Re = 10^(-6/20) cos(-45°)", c[0].re[1], 10 ** (-6 / 20) * Math.cos(-Math.PI / 4), 1e-12);
        check("  H1 at 100 Hz: Im = 10^(-6/20) sin(-45°)", c[0].im[1], 10 ** (-6 / 20) * Math.sin(-Math.PI / 4), 1e-12);
        check("  H2 at 1 kHz: Re = 10^(-21/20) cos(-85°)", c[1].re[2], 10 ** (-21 / 20) * Math.cos(-85 * Math.PI / 180),
              1e-12);
        checkText("  the unit under full scale", run("nyquistUnit()"), "FS/FS");
        const idB = run(`FraHistory.addOwn("check:nyquist-b", Date.now(), ${JSON.stringify(b)}, false).id`);
        run("displayResult()");
        c = run("nyquistCurves()");
        check("a second measurement picked last: A's H1 and H2, then B's H1 on top (count)", c.length, 3, 0);
        check("  B last and the cursor's, A's curves not (1 = yes)", c[2].main && !c[0].main && !c[1].main ? 1 : 0, 1, 0);
        checkText("  A in its colour of the history", c[0].colour, run(`cssVar(historyColourVar(${idA}))`));
        checkText("  B in its own", c[2].colour, run(`cssVar(historyColourVar(${idB}))`));
        check("  the two colours differ (1 = yes)", c[0].colour !== c[2].colour ? 1 : 0, 1, 0);
        const noB = run(`FraHistory.get(${idB}).no`);
        const line = text(run(`nyquistReadout(1, ${JSON.stringify({f: 100, re: c[2].re[1], im: c[2].im[1]})})`));
        check(`  the readout "${line}": B's number, Re and Im in FS/FS, -3.00 dB and 20.0° (1 = yes)`,
              line.startsWith(`#${noB} 1`) && line.includes(" Hz, Re ") && line.includes(" FS/FS, ") &&
              line.includes("-3.00 dB, ") && line.endsWith(" 20.0°") ? 1 : 0, 1, 0);
        // the curve fit's response of the measurement picked last, as fra_fit.js gives it while it is shown
        run(`fitUi.overlay = () => ({result: {rows: [[10, 100, 1000], [-3, -3, -3], [10, 20, 30]],
             unwrapped_phase_deg: [10, 20, 30], reference: -1, normalized: false, method: "stepped"},
             label: "fit #${noB}", relative_to: null, shown_db: 0})`);
        c = run("nyquistCurves()");
        check("the fit shown: its response last, dashed in the text's colour, no dots (1 = yes)",
              c.length === 4 && c[3].dash && !c[3].dots && !c[3].main && c[3].colour === run('cssVar("--text")') ? 1 : 0,
              1, 0);
        check("  its point at 1 kHz: Re = 10^(-3/20) cos 30°", c[3].re[2], 10 ** (-3 / 20) * Math.cos(Math.PI / 6), 1e-12);
        run("fitUi.overlay = () => null");
        // A marked Ref: each measurement's H1 over it at its own frequencies, as the magnitude plot shows them
        run(`FraHistory.toggleRef(${idA})`);
        checkText("A marked Ref: the unit", run("nyquistUnit()"), "× Ref");
        c = run("nyquistCurves()");
        check("  H1 alone, of A and then B (count)", c.length, 2, 0);
        check("  A over itself: 1 at every point (largest distance from 1)",
              Math.max(...c[0].re.map((x, i) => Math.hypot(x - 1, c[0].im[i]))), 0, 1e-12);
        check("  B over A at 100 Hz: Re = 10^(3/20) cos 65°", c[1].re[1], 10 ** (3 / 20) * Math.cos(65 * Math.PI / 180),
              1e-12);
        check("  B over A at 1 kHz: Im = 10^(17/20) sin 120°", c[1].im[2],
              10 ** (17 / 20) * Math.sin(120 * Math.PI / 180), 1e-12);
        const rel = text(run(`nyquistReadout(1, ${JSON.stringify({f: 100, re: c[1].re[1], im: c[1].im[1]})})`));
        check(`  the readout "${rel}" in × Ref and dB re Ref (1 = yes)`,
              rel.includes(" × Ref, ") && rel.includes("3.00 dB re Ref, ") && rel.endsWith(" 65.0°") ? 1 : 0, 1, 0);
        run(`FraHistory.toggleRef(${idA})`);
        run(`FraHistory.remove(${idB}); FraHistory.remove(${idA}); displayResult();`);
        check("no measurement shown: no curves (count)", run("nyquistCurves().length"), 0, 0);
    }

    // ---- the curve fit over a band (framework_plan.md, Section 146.5) ---------------------------------------------
    // A measurement with two fits of the list over two bands and an older fit entry without its measurement's id, as
    // Add to the list makes them: the band shaded while a fit is picked, its curve split at its band, the dialog's
    // measurement, Zoom to band and Undo, a fit deleted alone, and Delete of the measurement taking its fits.
    console.log("the curve fit over a band: its entry, its band, the dialog's measurement, Delete (Section 146.5)");
    {
        const run = code => vm.runInContext(code, sandbox);
        if (run("!!FraHistory.ref()")) run("FraHistory.toggleRef(FraHistory.ref().id)");
        const f = [100, 200, 300, 400, 500, 600], db = [0, -1, -2, -3, -4, -5], deg = [0, -10, -20, -30, -40, -50];
        const m = {type: "fra_result", run: 0, method: "stepped", output: 0, response: 0, reference: -1,
                   normalized: false, stored_only: true, level_dbfs: -20, rows: [f, db, deg]};
        const idM = run(`FraHistory.addOwn("check:band-m", Date.now(), ${JSON.stringify(m)}, false).id`);
        const noM = run(`FraHistory.get(${idM}).no`);
        const fitOf = (region, fromId) => ({type: "fra_result", run: 0, method: "stepped", output: 0, response: 0,
            reference: -1, normalized: false, stored_only: true, rows: [f, db, deg], unwrapped_phase_deg: deg,
            synthesized: {name: `fit of #${noM}`, from: noM, ...(fromId === null ? {} : {from_id: fromId}),
                          table: {gain: 1, delay: 0, poles: [[-300, 0]], zeros: []}, region, shown_db: 0,
                          outcome: {why: "good", free_poles: 1, free_zeros: 0, chi2_nu: 1, steps: [[1, 0, 1]],
                                    cancelled: 0}}});
        const add = (key, r) => run(`FraHistory.addOwn("${key}", Date.now(), ${JSON.stringify(r)}, false, true).id`);
        const idA = add("check:band-a", fitOf([150, 420], idM)), idB = add("check:band-b", fitOf([450, 650], idM));
        const idOld = add("check:band-old", fitOf([150, 420], null));
        const noA = run(`FraHistory.get(${idA}).no`);
        run(`for (const e of FraHistory.shown()) if (![${idM}, ${idA}, ${idB}, ${idOld}].includes(e.id)) ` +
            "FraHistory.toggle(e.id)");
        run(`FraHistory.pick(${idA}); displayResult();`);
        checkText("FRA-22: a fit of the list picked: the result bar names the model, not the old Store",
                  $("result-info").textContent,
                  `Measurement ${noA} · fit of #${noM}: a model of 1 pole and 0 zeros, at the frequencies of #${noM}`);
        const fm = run("(() => { const m = fitMeasurement(); return m ? [m.entry.id, m.picked && m.picked.id] : null; })()");
        check("a fit of the list picked: the dialog fits the measurement it came from, the fit given as picked (1 = yes)",
              fm && fm[0] === idM && fm[1] === idA ? 1 : 0, 1, 0);
        const sb = run("(() => { const b = shadedBand(FraHistory.last(), null); return b && [b.lo, b.hi, b.colour]; })()");
        checkText("  its band shaded, in its colour", JSON.stringify(sb),
                  JSON.stringify([150, 420, run(`cssVar(historyColourVar(${idA}))`)]));
        const sp = run(`(() => { const r = shownResult(FraHistory.get(${idA}));
            return splitFit(r, [{f: r.rows[0], v: r.rows[1], colour: "c", dash: false, hollow: false, label: "",
                                 swept: false}]).map(x => ({v: x.v, dash: x.dash, swept: x.swept, readout: x.readout,
                                                           domain: x.domain, rv: x.readoutV})); })()`);
        check("  its curve as two series: dashed outside its band, then solid inside it (count)", sp.length, 2, 0);
        checkText("  outside: dashed, no markers, no readout, no range",
                  JSON.stringify([sp[0].dash, sp[0].swept, sp[0].readout, sp[0].domain]), "[true,true,false,false]");
        checkText("  the values outside, joined to the solid part at the band's own points", JSON.stringify(sp[0].v),
                  "[0,-1,null,-3,-4,-5]");
        checkText("  inside: the band's values, the readout over the whole curve", JSON.stringify([sp[1].v, sp[1].rv]),
                  JSON.stringify([[null, -1, -2, -3, null, null], db]));
        run(`FraHistory.pick(${idM}); displayResult();`);
        check("the measurement picked: no band shaded (1 = none)", run("shadedBand(FraHistory.last(), null) === null") ?
              1 : 0, 1, 0);
        check("  nor for the dialog's table over the whole span (1 = none)",
              run("shadedBand(FraHistory.last(), {band: [100, 600]}) === null") ? 1 : 0, 1, 0);
        checkText("  the dialog's table over a band: shaded in the text's colour",
                  JSON.stringify(run("(() => { const b = shadedBand(FraHistory.last(), {band: [200, 300]}); " +
                                     "return b && [b.lo, b.hi, b.colour]; })()")),
                  JSON.stringify([200, 300, run('cssVar("--text")')]));
        run(`FraHistory.pick(${idOld}); displayResult();`);
        check("an older fit entry, without its measurement's id, picked: nothing for the dialog to fit (1 = null)",
              run("fitMeasurement() === null") ? 1 : 0, 1, 0);
        const steps0 = run("responseZoom.steps.length");
        run("zoomFrequencies(184.4, 488)");
        checkText("Zoom to band: the frequency plots' view", JSON.stringify(run("responseZoom.x")), "[184.4,488]");
        check("  one more Undo step (count)", run("responseZoom.steps.length") - steps0, 1, 0);
        run("responseZoom.undo()");
        checkText("  Undo: the view before it", String(run("responseZoom.x")), "null");
        check("a fit of the list deleted alone: nothing else goes (count)", run(`FraHistory.remove(${idB}).length`), 0, 0);
        check("  its measurement and the other fit stay (1 = yes)",
              run(`!!FraHistory.get(${idM}) && !!FraHistory.get(${idA})`) ? 1 : 0, 1, 0);
        run(`FraHistory.pick(${idM}); displayResult();`);
        $("hist-del").dispatch("click");
        check("Delete of the measurement: its fit goes with it (1 = both gone)",
              run(`FraHistory.get(${idM}) === null && FraHistory.get(${idA}) === null`) ? 1 : 0, 1, 0);
        check("  the older entry without its measurement's id stays (1 = yes)", run(`!!FraHistory.get(${idOld})`) ? 1 : 0,
              1, 0);
        checkText("  the note line names what went", $("history-note").textContent, `Deleted #${noM} and its fit, #${noA}`);
        $("history-list").dispatch("click");
        check("  and gives it up at the next action in the list (1 = yes)",
              $("history-note").textContent.startsWith("Deleted") ? 0 : 1, 1, 0);
        run(`FraHistory.remove(${idOld}); displayResult();`);
    }

    // ---- Import… (framework_plan.md, Section 169; interfaces.md, Section 30.6) ------------------------------------
    console.log("Import… (Section 169)");
    {
        const run = code => vm.runInContext(code, sandbox);
        const sock = sockets[sockets.length - 1];
        const count = () => run("FraHistory.list().length");
        const last = () => run("FraHistory.last()");
        const note = () => $("history-note");
        const choose = async (name, text) => {
            $("hist-import-file").files = [{name, text: async () => text}];
            $("hist-import-file").dispatch("change");
            await tick();
            await tick();
        };
        const minPhaseSent = () => sock.sent.filter(m => m.type === "fra" && m.action === "min_phase" &&
                                                    String(m.id).startsWith("import:"));
        const n0 = count(), sent0 = minPhaseSent().length;
        await choose("woofer.frd", "* a comment\nFreq SPL Phase\n20 80 10\n100 85 -20\n1000 90 -170\n2000 88 170\n");
        check("an FRD file with a phase: one more measurement (count)", count() - n0, 1, 0);
        check("  no minimum phase asked for (count)", minPhaseSent().length - sent0, 0, 0);
        const a = last();
        checkText("  picked last, named by the file, drawn as a line, marked imported",
                  JSON.stringify([a.result.imported.name, a.result.imported.format, a.result.method, a.result.run]),
                  JSON.stringify(["woofer.frd", "FRD", "impulse", 0]));
        checkText("  its phase unwrapped", JSON.stringify(a.result.unwrapped_phase_deg), "[10,-20,-170,-190]");
        check(`  its row in the list ("${$("history-list").children[0].textContent}"; 1 = named so)`,
              $("history-list").children[0].textContent.includes(`#${a.no} imported · woofer.frd · `) ? 1 : 0, 1, 0);
        check(`  the note line ("${note().textContent}"; 1 = says what was imported)`,
              note().textContent.startsWith(`Imported woofer.frd as #${a.no}: 4 points, `) &&
              !note().className.includes("status-error") ? 1 : 0, 1, 0);
        checkText("  the result line", $("result-info").textContent,
                  `Measurement ${a.no} · imported from woofer.frd (FRD): 4 points, gain and phase`);
        check("  the curve fit's data: its 4 points, no SNR (1 = yes)",
              run("(() => { const m = fitMeasurement(); return m && m.f.length === 4 && " +
                  "(!m.snr || m.snr.every(v => v === null)); })()") ? 1 : 0, 1, 0);
        // a file without a phase: the gateway's minimum phase of its gain first
        await choose("tweeter.csv", "frequency,gain\n1000,0\n10000,-3\n20000,-10\n");
        const ask = minPhaseSent().at(-1);
        checkText("a file without a phase: the minimum phase asked for",
                  JSON.stringify(ask && [ask.f, ask.mag_db, "phase_deg" in ask]),
                  JSON.stringify([[1000, 10000, 20000], [0, -3, -10], false]));
        check("  nothing added yet (count)", count() - n0, 1, 0);
        checkText("  the note line while it waits", note().textContent,
                  "Importing tweeter.csv: computing the minimum phase of its gain…");
        deliver({type: "fra_min_phase", id: ask.id, ok: true, min_phase_deg: [-1, -20, -40], min_gd_s: [0, 0, 0]});
        check("  the reply: added (count)", count() - n0, 2, 0);
        const b = last();
        checkText("  with the minimum phase, marked so",
                  JSON.stringify([b.result.rows[2], b.result.imported.min_phase]), JSON.stringify([[-1, -20, -40], true]));
        check(`  the note line ("${note().textContent}"; 1 = says so)`,
              note().textContent.endsWith(", the phase its minimum phase") ? 1 : 0, 1, 0);
        checkText("  the result line", $("result-info").textContent,
                  `Measurement ${b.no} · imported from tweeter.csv (text): 3 points, gain and the minimum phase of its gain`);
        // a reply that failed, and a file refused: named on the note line in the error colour
        await choose("flat.txt", "100 1\n200 2\n");
        deliver({type: "fra_min_phase", id: minPhaseSent().at(-1).id, ok: false, error: "No convergence."});
        checkText("a minimum phase that failed: not imported, the reason", note().textContent,
                  "Not imported: flat.txt: its minimum phase could not be computed (No convergence.)");
        check("  in the error colour, nothing added (1 = yes)",
              note().className.includes("status-error") && count() - n0 === 2 ? 1 : 0, 1, 0);
        await choose("comma.txt", "100,5 1,0 2,0\n200 1 2\n");
        checkText("a file refused: the reason", note().textContent,
                  "Not imported: comma.txt: line 1 writes a decimal comma: the reader takes a decimal point");
        $("history-list").dispatch("click");
        check("  gone at the next action in the list (1 = yes)", note().textContent.startsWith("Not imported") ? 0 : 1, 1, 0);
        run(`FraHistory.remove(${a.id}); FraHistory.remove(${b.id}); displayResult();`);
    }

    // ---- the external mode (framework_plan.md, Sections 176.8 to 176.10; as built, Section 176.11) ----------------
    console.log("the external mode: no output ticked, an external result, the External trigger's hits");
    {
        const run = code => vm.runInContext(code, sandbox);
        const sock = sockets[sockets.length - 1];
        const outState = outputs => ({...stateMsg(), fra_out: {outputs, playing: false, shared: {}}});
        $("method").value = "stepped";
        $("mode").value = "single";
        deliver(outState(1));
        const boxes = $("output").querySelectorAll("input");
        const n0 = sock.sent.length;
        boxes[0].checked = false;
        boxes[0].dispatch("change");
        const m0 = sock.sent[sock.sent.length - 1];
        check("unticking the last output: fra_outputs with mask 0, the box left unticked (1 = yes)",
              sock.sent.length === n0 + 1 && m0.type === "fra_outputs" && m0.mask === 0 && !boxes[0].checked ? 1 : 0,
              1, 0);
        deliver(outState(0));
        check("no output ticked: the line that says so shown (1 = yes)", !$("no-output").hidden ? 1 : 0, 1, 0);
        check("  the Delay field shown and enabled (1 = yes)",
              !$("x-delay").hidden && !$("x-delay").disabled ? 1 : 0, 1, 0);
        check("  the fields that act on a stimulus hidden: peak, settle, points, refinement, align (1 = yes)",
              ["level", "settle", "points", "refine", "align"].every(id => $(id).hidden) ? 1 : 0, 1, 0);
        check("  the outputs' boxes kept, to tick one again (1 = yes)", !$("output").hidden ? 1 : 0, 1, 0);
        checkText("  one input: the reason Run is disabled", $("reference-warn").textContent,
                  "No output ticked: choose a reference input.");
        check("  one input: Run disabled (1 = yes)", $("start").disabled ? 1 : 0, 1, 0);
        $("mode").value = "pair";
        $("reference").value = "1";
        $("response").value = "0";
        deliver(outState(0));
        check("  two inputs: Run enabled, no reason given (1 = yes)",
              !$("start").disabled && $("reference-warn").hidden ? 1 : 0, 1, 0);
        $("x-delay").value = "2.5";
        const n1 = sock.sent.length;
        $("start").dispatch("click");
        const s1 = sock.sent.slice(n1).find(m => m.type === "fra" && m.action === "start");
        check("  Run: a stepped start, outputs 0, delay_s 0.0025 (1 = yes)",
              s1 && s1.method === "stepped" && s1.outputs === 0 && Math.abs(s1.delay_s - 0.0025) < 1e-12 ? 1 : 0, 1, 0);
        deliver({type: "fra_reply", action: "start", ok: true, run: 60, total: 0, message: "Averaging the inputs.",
                 warning: ""});
        deliver({type: "fra_status", run: 60, kind: "external", phase: "measuring", done: 37, total: 0,
                 message: "Averaging the inputs."});
        checkText("  a free run's status line", $("message").textContent,
                  "Averaged 37 segments; Cancel ends the run with the average.");
        // the free run's result: three bins, the counts under "external"
        const rows = Array.from({length: 15}, () => [null, null, null]);
        rows[0] = [93.75, 99.609375, 105.46875];
        rows[1] = [-6, -6.1, -6.2];
        rows[2] = [0, -1, -2];
        rows[3] = [-5.9, -6, -6.1];
        rows[4] = [0, -1, -2];
        rows[5] = [0.99, 0.98, 0.97];
        rows[10] = [29.75, 26.75, 25];
        deliver({type: "fra_result", run: 60, method: "stepped", level_dbfs: null, settle_ms: 0, dwell_ms: 170.6667,
                 dwell_max_ms: 170.6667, offset_frames: 0, sample_rate: 48000, output: -1, response: 0, reference: 1,
                 normalized: false, rows, filtered: false,
                 external: {mode: 1, segments: 186, equivalent: 176.26, rejected: 2, breaks: 1, missed: 0, nfft: 8192,
                            hop: 4096, bin_hz: 5.859375, delay_s: 0.0025, tau_w_s: 0, hits: 0, low_hz: 90,
                            high_hz: 110}});
        deliver({type: "fra_status", run: 60, kind: "external", phase: "complete", done: 186, total: 0,
                 message: "Averaging stopped."});
        onlyNewest();
        run("displayResult()");
        const bar = $("result-info").textContent;
        check(`  the result bar ("${bar}"; 1 = says what was averaged)`,
              bar.includes("no output, running free · Input 1 / Input 2 · 186 segments of 170.7 ms, worth 176.3") &&
              bar.includes("bins 5.859 Hz apart") && bar.includes("delay 2.500 ms") && bar.includes("2 left out") &&
              bar.includes("1 break") ? 1 : 0, 1, 0);
        check("  kept with its counts under external, which draws it as lines without markers (1 = yes)",
              run("(() => { const r = FraHistory.last().result; return !!r.external; })()") ? 1 : 0, 1, 0);
        // its curves (framework_plan.md, Section 176.12): H1 solid and H2 dashed, tagged for the readout, and no H_r,
        // whose rows it leaves empty; one curve on the coherence and on the SNR; every one a line without markers
        if (run("!!FraHistory.ref()")) run("FraHistory.toggleRef(FraHistory.ref().id)");
        $("phase-kind").value = "measured";
        run("drawResponse(new Set(plots.map(item => item.id)))");
        const curves = id => JSON.stringify(run(`(() => { const s = plots.find(item => item.id === "${id}").prepared;
            return ((s && s.series) || []).map(c => [c.label, !!c.dash, !!c.swept]); })()`));
        for (const id of ["magnitude", "phase"])
            checkText(`  its ${id} curves: H1 solid and H2 dashed, both without markers, no Hr`, curves(id),
                      JSON.stringify([["H1 ", false, true], ["H2 ", true, true]]));
        for (const id of ["coherence", "snr"])
            checkText(`  its ${id} curve: one, without markers`, curves(id), JSON.stringify([["", false, true]]));
        const ny = run("nyquistCurves()").map(c => [!!c.dash, !!c.dots]);
        checkText("  the Nyquist pop-up: H1 solid and H2 dashed, no dot at each bin", JSON.stringify(ny),
                  JSON.stringify([[false, false], [true, false]]));
        // the External trigger: Hits averaged and the Window time constant, and their problems in the engine's words
        $("method").value = "impulse";
        $("excitation").value = "6";
        deliver(outState(0));
        check("the External trigger: Hits averaged and Window time constant shown (1 = yes)",
              !$("hits").hidden && !$("tau-w").hidden ? 1 : 0, 1, 0);
        check("  no output ticked: Run not held back by it (1 = no reason given)",
              $("reference-warn").hidden ? 1 : 0, 1, 0);
        $("hits").value = "4";
        $("tau-w").value = "0.2";
        $("mode").value = "single";
        deliver(outState(0));
        $("start").dispatch("click");
        checkText("  four hits with one input: refused by the page", $("message").textContent,
                  "Averaging hits needs a reference input.");
        $("mode").value = "pair";
        deliver(outState(0));
        const n2 = sock.sent.length;
        $("start").dispatch("click");
        const s2 = sock.sent.slice(n2).find(m => m.type === "fra" && m.action === "start");
        check("  four hits with two inputs: the start carries hits 4 and tau_w_s 0.2 (1 = yes)",
              s2 && s2.excitation === 6 && s2.hits === 4 && s2.tau_w_s === 0.2 ? 1 : 0, 1, 0);
        // a log sweep with no output: Run disabled with the reason
        $("excitation").value = "0";
        deliver(outState(0));
        checkText("a log sweep with no output: the reason Run is disabled", $("reference-warn").textContent,
                  "No output is ticked: use the Stepped sine or External trigger.");
        check("  Run disabled (1 = yes)", $("start").disabled ? 1 : 0, 1, 0);
        $("method").value = "stepped";
        $("excitation").value = "0";
        $("mode").value = "single";
        $("hits").value = "1";
        $("tau-w").value = "0";
        deliver(outState(1));
        check("an output ticked again: the stimulus's fields back, the line and the Delay gone (1 = yes)",
              !$("level").hidden && !$("settle").hidden && $("no-output").hidden && $("x-delay").hidden ? 1 : 0, 1, 0);
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exitCode = failed.length ? 1 : 0;
})();
