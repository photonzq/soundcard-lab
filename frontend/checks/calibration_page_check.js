// Runs the Calibration page's script (web/plot.js, then web/calibration.js) in Node against a stand-in for the document,
// the canvas, the local storage and the WebSocket (interfaces.md, Section 22.5), feeds it the gateway's state and
// calibration_view messages, operates its controls and checks what each panel shows and what the page sends: the
// tone, the reading, the factors, the sound pressure, the curves and their settings, the compensation, the file, the
// Windows volume warning, and each panel's reply line (the gateway's calibration.messages by origin and level). No
// browser and no gateway are used.
//
//     node frontend/checks/calibration_page_check.js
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

// ---- a small document: the elements the script finds by id or makes ------------------------------------------------
class El {
    constructor(tag, id = "") {
        this.tagName = tag.toUpperCase();
        this.id = id;
        this.children = [];
        this.parentNode = null;
        this.listeners = {};
        this.textContent = "";
        this.className = "";
        this.title = "";
        this.hidden = false;
        this.checked = false;
        this.type = "";
        this._value = "";
        this.options = [];
        this.selectedIndex = -1;
        this.files = [];
        this.offsetParent = {};
        this.dataset = {};
        if (this.tagName === "CANVAS") this.ctx = new Proxy({setLineDash() {}, measureText: () => ({width: 20})}, {
            get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; }});
    }
    get value() {
        if (this.tagName !== "SELECT") return this._value;
        return this.selectedIndex >= 0 ? this.options[this.selectedIndex].value : "";
    }
    set value(v) {
        if (this.tagName === "SELECT") this.selectedIndex = this.options.findIndex(o => o.value === String(v));
        else this._value = v === null || v === undefined ? "" : String(v);
    }
    append(...items) {
        for (const c of items) {
            if (typeof c === "string") { this.textContent += c; continue; }
            c.parentNode = this;
            if (c.tagName === "OPTION" && this.tagName === "SELECT") {
                this.options.push(c);
                if (this.selectedIndex < 0) this.selectedIndex = 0;
            } else this.children.push(c);
        }
    }
    replaceChildren(...items) {
        this.children = [];
        this.options = [];
        this.selectedIndex = -1;
        this.textContent = "";  // the text nodes go too
        this.append(...items);
    }
    after(c) { this.sibling = c; }
    setAttribute(k, v) { this[k] = v; }
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    fire(type) { (this.listeners[type] || []).forEach(fn => fn({preventDefault() {}})); }
    *walk() { for (const c of this.children) { yield c; yield* c.walk(); } }
    contains(n) { return n === this || [...this.walk()].includes(n); }
    text() { return this.textContent + this.children.map(c => c.text()).join(""); }
    getContext() { return this.ctx; }
    getBoundingClientRect() { return {left: 0, top: 0, width: 900, height: 300}; }
}

const html = fs.readFileSync(path.join(WEB, "calibration.html"), "utf8");
const byIdMap = new Map();
for (const m of html.matchAll(/<(\w+)\b([^>]*\bid="([\w-]+)"[^>]*)>/g)) {
    const el = new El(m[1], m[3]);
    if (/\bhidden\b/.test(m[2])) el.hidden = true;
    byIdMap.set(m[3], el);
}
for (const s of html.matchAll(/<select\b[^>]*\bid="([\w-]+)"[^>]*>([\s\S]*?)<\/select>/g))
    for (const m of s[2].matchAll(/<option value="([^"]*)"[^>]*>([^<]*)<\/option>/g)) {
        const o = new El("option");
        o._value = m[1];
        o.value = m[1];
        o.textContent = m[2];
        byIdMap.get(s[1]).append(o);
    }
for (const m of html.matchAll(/<input\b[^>]*\bid="([\w-]+)"[^>]*\bvalue="([^"]*)"/g)) byIdMap.get(m[1])._value = m[2];
const page = {sent: [], socket: null, confirms: [], answer: true, active: null, selection: null, timers: [],
              stored: {}, fraEntries: null, fraAborted: 0};
// The FRA page's measurement history in this browser (fra_history.js; interfaces.md, Section 30.6), as From FRA reads
// it: #1 unsorted, with 20 Hz twice (the first kept) and a missing phase; #2 two-channel; #3 incomplete; #5 one point.
const FRA_ENTRIES = [
    {id: 1, no: 1, result: {type: "fra_result", run: 12, method: "stepped", response: 1, reference: -1,
                            rows: [[1000, 20, 20000, 20], [0, -1.5, -3, -1.4], [0, 10, -20, null]]}},
    {id: 2, no: 2, result: {type: "fra_result", run: 13, response: 0, reference: 1, normalized: true, norm_deg: -3,
                            rows: [[20, 1000], [0, 0], [0, 0]]}},
    {id: 3, no: 3, result: {type: "fra_result", run: 14, response: 0, reference: -1, partial: true,
                            rows: [[20, 1000], [0, 0], [0, 0]]}},
    {id: 4, no: 5, result: {type: "fra_result", run: 15, response: 0, reference: -1, rows: [[1000], [0], [0]]}},
];
page.fraEntries = FRA_ENTRIES;
// A stand-in for the browser's IndexedDB that holds page.fraEntries as the FRA history's store, or no database at all
// when page.fraEntries is null; then the opening asks for an upgrade, which the page must undo (page.fraAborted).
const fakeIndexedDB = {
    open(name) {
        const req = {};
        setImmediate(() => {
            if (name !== "scm-fra-history" || page.fraEntries === null) {
                req.transaction = {abort() { page.fraAborted++; }};
                if (req.onupgradeneeded) req.onupgradeneeded();
                if (req.onerror) req.onerror();
                return;
            }
            req.result = {
                objectStoreNames: {contains: n => n === "entries"},
                transaction: () => ({objectStore: () => ({getAll() {
                    const r = {};
                    setImmediate(() => { r.result = page.fraEntries.slice(); if (r.onsuccess) r.onsuccess(); });
                    return r;
                }})}),
                close() {},
            };
            if (req.onsuccess) req.onsuccess();
        });
        return req;
    },
};
// An id written in the HTML, or one the script gave an element it built into a table.
const getById = id => {
    if (byIdMap.has(id)) return byIdMap.get(id);
    for (const root of byIdMap.values()) for (const e of root.walk()) if (e.id === id) return e;
    return null;
};
class FakeSocket {
    constructor(url) {
        this.url = url;
        this.readyState = 1;
        this.listeners = {};
        page.socket = this;
    }
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
    send(m) { page.sent.push(JSON.parse(m)); }
    emit(t, ev) { (this.listeners[t] || []).forEach(fn => fn(ev)); }
}
FakeSocket.OPEN = 1;
const sandbox = {
    console, JSON, Object, Array, Math, Number, String, parseFloat, parseInt, isFinite, Set, Map, Proxy,
    document: {
        getElementById: getById, createElement: tag => new El(tag), createElementNS: (ns, tag) => new El(tag),
        documentElement: new El("html"),
        get activeElement() { return page.active; },
    },
    confirm: text => { page.confirms.push(text); return page.answer; },
    getSelection: () => page.selection,  // the user's selection, for setText in plot.js (null: none)
    getComputedStyle: () => ({getPropertyValue: () => "#3366cc"}),
    window: {devicePixelRatio: 1, addEventListener() {}},
    location: {host: "127.0.0.1:8765", protocol: "http:", pathname: "/calibration"},
    WebSocket: FakeSocket,
    Option: function Option(text, value) {
        const o = new El("option");
        o.textContent = text;
        o._value = String(value);
        return o;
    },
    setTimeout: fn => page.timers.push(fn),  // the timer's number; run by runTimersFrom only
    clearTimeout: id => { if (id) page.timers[id - 1] = null; },
    requestAnimationFrame: cb => cb(),
    ResizeObserver: class { observe() {} },
    localStorage: {getItem: () => null, setItem: (k, v) => { page.stored[k] = v; }},
    indexedDB: fakeIndexedDB,
};
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "replies.js", "units.js", "calibration.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});

const deliver = m => page.socket.emit("message", {data: JSON.stringify(m)});
const last = () => page.sent[page.sent.length - 1];
// The timers the page set from mark on (a reconnect set earlier is left alone).
const runTimersFrom = mark => { for (let i = mark; i < page.timers.length; i++) { const fn = page.timers[i];
    page.timers[i] = null; if (fn) fn(); } };
const rowsOf = id => getById(id).children;
const buttonIn = (row, text) => [...row.walk()].find(e => e.tagName === "BUTTON" && e.textContent === text);
const fieldIn = (row, n) => [...row.walk()].filter(e => e.tagName === "INPUT")[n];

function state(cal, extra = {}) {
    return Object.assign({type: "state", level: "ok", status: "running",
                          input: {channels: 2, volume: {known: true, db: 16.25, mute: false}},
                          output: {channels: 2, volume: {known: true, db: -11.56, mute: true}}, calibration: cal}, extra);
}
// The gateway's reply per panel (interfaces.md, Section 22.4): {text, level, channel}, empty where the panel has none.
const PANELS = ["file", "outputs", "inputs", "spl", "curves", "compensation"];
const NO_REPLY = {text: "", level: "ok", channel: null};
const msgs = (over = {}) => Object.assign(Object.fromEntries(PANELS.map(p => [p, NO_REPLY])), over);
const CAL = {
    name: "bench", note: "line in", f_cal_hz: 1000, instruments: "DMM", files: ["bench", "old"],
    outputs: [{channel: 0, k_v_per_fs: 1.5, date: "2026-12-09"}],
    inputs: [{channel: 0, k_v_per_fs: 2.0, fs_spl_db: 120.0, date: "2026-12-09",
              curve: {source: "mic", file: "rew.cal", points: 10, f_lo: 20, f_hi: 20000, range_rule: "hold",
                      boost_limit_db: 6, biquads: 9, max_error_db: 0.071, fs: 48000}}],
    compensation: {on: true, tolerance_db: 0.1, loaded: [0]},
    volume_ok: false, volume_message: "Windows' volume differs from the calibration's: input +16.25 dB",
    message: "input 1: curve of 10 points read",
    messages: msgs({curves: {text: "input 1: curve of 10 points read", level: "ok", channel: 0}}),
    reading: {input: 1, level_dbfs: -12.5, x_rms_fs: 0.1678, clipped: false},
};
// A panel's reply line as the page shows it.
const line = p => {
    const e = getById(`cal-${p}-msg`);
    return {text: e.textContent, title: e.title, error: /status-error/.test(e.className),
            warning: /status-warning/.test(e.className), kept: !e.hidden, cls: e.className};
};
const allEmpty = () => PANELS.every(p => line(p).text === "" && line(p).kept);

console.log("1. Opening: the page asks for the calibration view");
page.socket.emit("open");
check("first message is views with calibration true", page.sent[0]?.type === "views" && page.sent[0]?.calibration === true ? 1 : 0, 1, 0);
// ui_audit.md, CAL-7: each panel that sends requests has its reply on a reserved line under it, the last element of the
// panel (the sound pressure's under its own panel since CAL-1); the line at the bottom of the side column is gone.
// One line in the wide column, two in the side column (style.css, .msg-line and .msg-line-2).
{
    const sectionOf = h2 => (html.split(/<section\b/).find(s => s.includes("<h2>" + h2)) || "").replace(/\r\n/g, "\n");
    const lineTag = (p, cls) => `<p id="cal-${p}-msg" class="small ${cls}" role="status"></p>`;
    for (const [h2, ids, cls] of [["Outputs", ["outputs"], "msg-line"], ["Inputs", ["inputs"], "msg-line"],
                                  ["Sound pressure", ["spl"], "msg-line"],
                                  ["Response curves", ["curves"], "msg-line"],
                                  ["Calibration file", ["file"], "msg-line-2"],
                                  ["Compensation", ["compensation"], "msg-line-2"]]) {
        const sec = sectionOf(h2), end = sec.indexOf("</section>");
        const tail = ids.map(p => lineTag(p, cls)).join("\n            ");
        check(`CAL-7: the ${h2} panel ends with its reply line${ids.length > 1 ? "s" : ""} (${ids.join(", ")}, ` +
              `${cls}) (1 = yes)`, end > 0 && sec.slice(0, end).trimEnd().endsWith(tail) ? 1 : 0, 1, 0);
    }
    check("CAL-7: the reply line at the bottom of the side column is gone (1 = gone)",
          html.includes('id="cal-message"') ? 0 : 1, 1, 0);
    check("each reply line in the layout, never hidden by the attribute (count of reply lines with hidden)",
          PANELS.filter(p => !line(p).kept).length, 0, 0);
}
// The explanations sit behind information icons (interfaces.md, Section 9.3), not in paragraphs on the page.
check("an information icon in each of the nine panels' headings",
      [...html.matchAll(/<h2>[^<]*<button type="button" class="info" id="cal-[\w-]+-about-i"/g)].length, 9, 0);
check("no explanatory paragraphs left (only the Export line and the live readouts)",
      [...html.matchAll(/<p class="small">/g)].length, 1, 0);
check("the page's scripts in order: plot.js, calibration.js, header.js",
      html.indexOf("/static/plot.js") < html.indexOf("/static/calibration.js") &&
      html.indexOf("/static/calibration.js") < html.indexOf("/static/header.js") ? 1 : 0, 1, 0);

console.log("2. The state: rows per channel, factors, sound pressure, curves, compensation, volume warning");
deliver(state(CAL));
check("two output rows", rowsOf("cal-outputs").length, 2, 0);
check("two input rows", rowsOf("cal-inputs").length, 2, 0);
check("two curve rows", rowsOf("cal-curves").length, 2, 0);
check("output 1's factor shown in V/FS", /1\.50000 V\/FS/.test(getById("cal-out-k-0")?.textContent || "") ? 1 : 0, 1, 0);
check("output 2 without a factor shows '-', not an en dash (CAL-13)", getById("cal-out-k-1")?.textContent === "-" ? 1 : 0,
      1, 0);
check("input 1 without a reading shows '-' (CAL-13)", getById("cal-in-read-0")?.textContent === "-" ? 1 : 0, 1, 0);
check("no en dash for a missing value anywhere in the script (count of \\u2013 in calibration.js)",
      (fs.readFileSync(path.join(WEB, "calibration.js"), "utf8").match(/–/g) || []).length, 0, 0);
check("input 1's full-scale sine in dB SPL", /120\.00 dB SPL/.test(getById("cal-in-spl-0")?.textContent || "") ? 1 : 0, 1, 0);
check("the reading shown on input 2", /-12\.500 dBFS/.test(getById("cal-in-read-1")?.textContent || "") ? 1 : 0, 1, 0);
check(`input 1's curve summary, short: kind by name, range as "20 Hz to 20 kHz" (CAL-2, CAL-13) ` +
      `("${getById("cal-curve-0")?.textContent}")`,
      getById("cal-curve-0")?.textContent === "Microphone file, 20 Hz to 20 kHz" ? 1 : 0, 1, 0);
check("its tooltip gives the whole description",
      /10 points from 20 Hz to 20000 Hz; its equaliser has 9 biquads, within 0\.071 dB of the target over the curve's range/
          .test(getById("cal-curve-0")?.title || "") ? 1 : 0, 1, 0);
check("input 2 has no curve", getById("cal-curve-1")?.textContent === "none" ? 1 : 0, 1, 0);
check("the curve's rule shown", getById("cal-rule-0")?.value === "hold" ? 1 : 0, 1, 0);
check("the curve's boost limit shown", Number(getById("cal-limit-0")?.value), 6, 0);
check("compensation box ticked", getById("cal-comp-on").checked ? 1 : 0, 1, 0);
check("compensation says loaded on input 1", /Loaded on input 1/.test(getById("cal-comp-info").textContent) ? 1 : 0, 1, 0);
check("CAL-3: the volume warning on its own line", /differs/.test(getById("cal-volume-warn").textContent) &&
      !/differs/.test(getById("cal-volume").textContent) ? 1 : 0, 1, 0);
check("CAL-3: the warning in the warning colour", /status-warning/.test(getById("cal-volume-warn").className) ? 1 : 0, 1, 0);
check("the volume line names the input's level", /Input: \+16\.25 dB/.test(getById("cal-volume").textContent) ? 1 : 0, 1, 0);
check("the files listed", getById("cal-files").options.length, 2, 0);
check("the file's name in its field", getById("cal-name").value === "bench" ? 1 : 0, 1, 0);
check("the curves panel's plain confirmation (\"input 1: curve of 10 points read\", level ok) is not shown; every " +
      "reply line empty and kept (1 = yes)", allEmpty() ? 1 : 0, 1, 0);

console.log("3. The outputs: the tone and the factor");
const out0 = rowsOf("cal-outputs")[0];
// CAL-11: one button per output row, "Start tone" or "Stop tone" from the state, as on the main page
check("CAL-11: one tone button per row, 'Start tone' while tone 1 does not play there, no 'Tone on' or 'Off' (1 = yes)",
      buttonIn(out0, "Start tone") && !buttonIn(out0, "Tone on") && !buttonIn(out0, "Off") ? 1 : 0, 1, 0);
buttonIn(out0, "Start tone").fire("click");
let m = last();
check("tone on: output 1 at 1 kHz and -10 dBFS",
      m.type === "calibration" && m.action === "tone" && m.output === 0 && m.on === true && m.freq_hz === 1000 &&
      m.dbfs === -10 ? 1 : 0, 1, 0);
deliver(state(CAL, {tone: {on: true, channels: 1, applied_dbfs: -10}}));
check("CAL-11: tone 1 plays on output 1: its button reads 'Stop tone' (1 = yes)", buttonIn(out0, "Stop tone") ? 1 : 0, 1, 0);
buttonIn(out0, "Stop tone").fire("click");
check("tone off", last().action === "tone" && last().on === false ? 1 : 0, 1, 0);
deliver(state(CAL));
fieldIn(out0, 1).value = "0.5303";
buttonIn(out0, "Set K").fire("click");
m = last();
check("set_output sends the DMM's reading", m.action === "set_output" ? m.v_dmm : NaN, 0.5303, 0);
// The level typed is not the one that played when the engine held the tone at its level limit (ui_audit CAL-16): Set K
// sends no level, and the gateway takes the peak the tone plays at on that output.
check("set_output sends no tone level, the gateway takes the one played (1 = no a_fs)", "a_fs" in m ? 0 : 1, 1, 0);
fieldIn(out0, 0).value = "-3";
buttonIn(out0, "Set K").fire("click");
check("a level typed after Start tone is not sent with Set K (1 = no a_fs)",
      last().action === "set_output" && !("a_fs" in last()) ? 1 : 0, 1, 0);
fieldIn(out0, 0).value = "";
let sentBefore = page.sent.length;
buttonIn(out0, "Start tone").fire("click");
check("an empty level: Start tone sends nothing (count)", page.sent.length - sentBefore, 0, 0);
check("and the page names the field under the Outputs panel, as a refusal (1 = yes)",
      /^refused here: enter output 1's tone level, -60 to 0 dBFS peak$/.test(line("outputs").text) &&
      line("outputs").error ? 1 : 0, 1, 0);
check("no other panel's line shows it (1 = yes)",
      PANELS.every(p => p === "outputs" || line(p).text === "") ? 1 : 0, 1, 0);
deliver(state(CAL));
check("the page's refusal stays through a state message (1 = yes)",
      /^refused here/.test(line("outputs").text) ? 1 : 0, 1, 0);
fieldIn(out0, 0).value = "5";
buttonIn(out0, "Start tone").fire("click");
check("a level above 0 dBFS: Start tone sends nothing (count)", page.sent.length - sentBefore, 0, 0);
fieldIn(out0, 0).value = "-10";
buttonIn(out0, "Start tone").fire("click");
check("a valid level is sent again", last().action === "tone" ? last().dbfs : NaN, -10, 0);
const HELD = "output 1: held at the level limit, -6.02 dBFS peak";
deliver(state(Object.assign({}, CAL, {messages: msgs({outputs: {text: HELD, level: "warning", channel: 0}})})));
check("CAL-8: the next request clears the page's refusal: the gateway's warning shows under the Outputs panel, in " +
      "the caution colour (1 = yes)", line("outputs").text === HELD && line("outputs").warning ? 1 : 0, 1, 0);

console.log("4. The inputs: the reading, the factor, the sound pressure");
const in1 = rowsOf("cal-inputs")[1];
buttonIn(in1, "Read").fire("click");
m = last();
check("read input 2 at the calibration frequency", m.action === "read" && m.input === 1 ? m.freq_hz : NaN, 1000, 0);
fieldIn(in1, 0).value = "0.2";
buttonIn(in1, "Set K").fire("click");
check("set_input sends the DMM's reading", last().action === "set_input" ? last().v_dmm : NaN, 0.2, 0);
// The last reading goes with a factor or an offset only when it is that input's (ui_audit CAL-17); the state's reading
// is of input 2.
check("set_input on input 2 sends input 2's reading (x_rms_fs)", last().x_rms_fs, 0.1678, 0);

// Plan Section 95: the reading averaged over the newest N seconds, N from the Input reading panel, kept in the browser
console.log("4a. The averages of a reading and the DMM's value in V pp (plan Section 95)");
check("the averages start at 1 (the field's value)", Number(getById("cal-avg").value), 1, 0);
buttonIn(in1, "Read").fire("click");
check("Read sends averages 1 and seconds 1", last().action === "read" && last().seconds === 1 ? last().averages : NaN,
      1, 0);
getById("cal-avg").value = "5";
getById("cal-avg").fire("change");
buttonIn(in1, "Read").fire("click");
check("Read sends the averages typed (5)", last().action === "read" ? last().averages : NaN, 5, 0);
check(`the averages kept in the browser (${page.stored["scm-ui:calibration:averages"]}) (1 = "5")`,
      page.stored["scm-ui:calibration:averages"] === "5" ? 1 : 0, 1, 0);
for (const bad of ["11", "2.5", "0", ""]) {
    getById("cal-avg").value = bad;
    const n = page.sent.length;
    buttonIn(in1, "Read").fire("click");
    check(`averages "${bad}": nothing sent, refused under the Inputs panel (1 = yes)`,
          page.sent.length === n && line("inputs").error && line("inputs").text ===
          "refused here: enter the Averages (s) under Input reading, a whole number from 1 to 10" ? 1 : 0, 1, 0);
}
getById("cal-avg").value = "1";
deliver(state(Object.assign({}, CAL, {reading: Object.assign({}, CAL.reading, {averages: 5})})));
check(`an averaged reading's title names its seconds ("${getById("cal-in-read-1").title}") (1 = yes)`,
      getById("cal-in-read-1").title === "-12.500 dBFS, 0.167800 FS rms, the mean of 5 readings of 1 s" &&
      getById("cal-in-read-1").textContent === "-12.500 dBFS" ? 1 : 0, 1, 0);
// The standard error of an averaged reading in its title, in ppm as the gateway's reply gives it (plan Section
// 95.11): two digits, whole ppm from 99.5 up, "less than 0.001" below 0.001 ppm; none when the state has none.
for (const [u, said] of [[3.14e-6, "3.1"], [1 / 3, "333333"], [9.96e-5, "100"], [1e-10, "less than 0.001"],
                         [5e-8, "0.05"]]) {
    deliver(state(Object.assign({}, CAL, {reading: Object.assign({}, CAL.reading, {averages: 5, std_error: u})})));
    const want = `-12.500 dBFS, 0.167800 FS rms, the mean of 5 readings of 1 s, standard error ${said} ppm`;
    check(`standard error ${u}: the title ends "${getById("cal-in-read-1").title.slice(-34)}" (1 = "${said} ppm")`,
          getById("cal-in-read-1").title === want && getById("cal-in-read-1").textContent === "-12.500 dBFS" ? 1 : 0,
          1, 0);
}
deliver(state(Object.assign({}, CAL, {reading: Object.assign({}, CAL.reading, {averages: 1, std_error: null})})));
check(`one second, std_error null: no standard error in the title (1 = none)`,
      getById("cal-in-read-1").title.includes("standard error") ? 0 : 1, 1, 0);
deliver(state(CAL));
// The DMM's value in V pp (Eq. 359 of the plan): each field fills the other as it is typed; Set K takes the one typed
// last, converted exactly.
{
    const vr = fieldIn(in1, 0), vp = fieldIn(in1, 1);
    vr.value = "1";
    vr.fire("input");
    check(`1 V rms writes ${vp.value} V pp (1 = "2.82843")`, vp.value === "2.82843" ? 1 : 0, 1, 0);
    vp.value = "1";
    vp.fire("input");
    check(`1 V pp writes ${vr.value} V rms (1 = "0.353553")`, vr.value === "0.353553" ? 1 : 0, 1, 0);
    buttonIn(in1, "Set K").fire("click");
    check("Set K after V pp was typed sends 1/(2√2) V rms, not the field's rounded value",
          last().action === "set_input" ? last().v_dmm : NaN, 1 / (2 * Math.SQRT2), 1e-15);
    vr.value = "0.2";
    vr.fire("input");
    buttonIn(in1, "Set K").fire("click");
    check("Set K after V rms was typed again sends it as typed", last().action === "set_input" ? last().v_dmm : NaN,
          0.2, 0);
    vp.value = "";
    vp.fire("input");
    check("clearing V pp clears V rms (1 = yes)", vr.value === "" ? 1 : 0, 1, 0);
    const o1 = rowsOf("cal-outputs")[0], or = fieldIn(o1, 1), op = fieldIn(o1, 2);
    op.value = "2";
    op.fire("input");
    buttonIn(o1, "Set K").fire("click");
    check(`an output's 2 V pp writes ${or.value} V rms and Set K sends 2/(2√2)`,
          last().action === "set_output" && or.value === "0.707107" ? last().v_dmm : NaN, Math.SQRT1_2, 1e-15);
    vr.value = "0.2";
    vr.fire("input");
}
const spl1 = rowsOf("cal-spl")[1];  // the sound pressure's controls, in their own panel (CAL-1)
const setButtons = [...spl1.walk()].filter(e => e.tagName === "BUTTON" && e.textContent === "Set");
setButtons[0].fire("click");
check("set_spl sends the calibrator's level (94 by default)", last().action === "set_spl" ? last().l_cal_db : NaN, 94, 0);
check("set_spl on input 2 sends input 2's reading (level_dbfs)", last().level_dbfs, -12.5, 0);
const in0 = rowsOf("cal-inputs")[0];
fieldIn(in0, 0).value = "0.2";
buttonIn(in0, "Set K").fire("click");
check("set_input on input 1 sends no reading, the last being input 2's (1 = none)",
      last().action === "set_input" && last().input === 0 && !("x_rms_fs" in last()) ? 1 : 0, 1, 0);
[...rowsOf("cal-spl")[0].walk()].filter(e => e.tagName === "BUTTON" && e.textContent === "Set")[0].fire("click");
check("set_spl on input 1 sends no reading (1 = none)",
      last().action === "set_spl" && last().input === 0 && !("level_dbfs" in last()) ? 1 : 0, 1, 0);
fieldIn(spl1, 1).value = "12.5";
setButtons[1].fire("click");
check("set_sensitivity in V/Pa from mV/Pa", last().action === "set_sensitivity" ? last().s_v_per_pa : NaN, 0.0125, 1e-15);
fieldIn(spl1, 1).value = "";
sentBefore = page.sent.length;
setButtons[1].fire("click");
check("CAL-19: set_sensitivity with an empty field sends nothing and says so under the Sound pressure panel (1 = yes)",
      page.sent.length === sentBefore &&
      line("spl").text === "refused here: enter input 2's microphone sensitivity, above 0 mV/Pa" && line("spl").error
          ? 1 : 0, 1, 0);
fieldIn(spl1, 1).value = "12.5";
setButtons[1].fire("click");
check("CAL-19: with the field right it is sent again, and the page's refusal goes (1 = yes)",
      last().action === "set_sensitivity" && line("spl").text === "" ? 1 : 0, 1, 0);

console.log("5. The curves: from the FRA, settings, removal");
const c0 = rowsOf("cal-curves")[0];
check("From FRA has its measurement box beside it, 1 at first (1 = yes)",
      getById("cal-fra-no-0")?.value === "1" && getById("cal-fra-no-0").type === "number" ? 1 : 0, 1, 0);
getById("cal-rule-0").value = "taper";
getById("cal-limit-0").value = "";
buttonIn(c0, "Apply").fire("click");
m = last();
check("curve_settings: taper", m.action === "curve_settings" && m.range_rule === "taper" ? 1 : 0, 1, 0);
check("curve_settings: an empty limit is none (null)", m.boost_limit_db === null ? 1 : 0, 1, 0);
getById("cal-limit-0").value = "6";
buttonIn(c0, "Apply").fire("click");
check("curve_settings: a limit of 6 dB", last().boost_limit_db, 6, 0);
// SHR-18: removing an item is "×" with a title that names it
check("SHR-18: the curve's remove button is '×', titled 'Remove input 1's curve' (1 = yes)",
      buttonIn(c0, "\u00D7") && buttonIn(c0, "\u00D7").title === "Remove input 1's curve" && !buttonIn(c0, "Remove") ? 1 : 0,
      1, 0);
buttonIn(c0, "\u00D7").fire("click");
check("× clears the curve", last().action === "curve_settings" && last().clear === true ? 1 : 0, 1, 0);

console.log("6. The compensation and the file");
getById("cal-comp-on").checked = false;
getById("cal-comp-on").fire("change");
check("compensation off", last().action === "compensation" && last().on === false ? 1 : 0, 1, 0);
getById("cal-comp-tol").value = "0.05";
getById("cal-comp-apply").fire("click");
check("compensation with a tolerance", last().action === "compensation" ? last().tolerance_db : NaN, 0.05, 0);
getById("cal-name").value = " new name ";
getById("cal-save").fire("click");
m = last();
check("save sends the trimmed name and the note", m.action === "file" && m.op === "save" && m.name === "new name" &&
      m.note === "line in" ? 1 : 0, 1, 0);
getById("cal-files").value = "old";
page.answer = false;
const before = page.sent.length;
getById("cal-delete").fire("click");
check("delete asks first and sends nothing when declined", page.sent.length - before, 0, 0);
page.answer = true;
getById("cal-delete").fire("click");
check("delete sends the file's name when confirmed", last().op === "delete" && last().name === "old" ? 1 : 0, 1, 0);
getById("cal-fcal").value = "997";
getById("cal-fcal").fire("change");
check("a new calibration frequency is sent as a setting", last().op === "settings" ? last().f_cal_hz : NaN, 997, 0);
buttonIn(out0, "Start tone").fire("click");
check("the tone then plays at the new frequency", last().freq_hz, 997, 0);

console.log("7. Typed values survive the state messages; a new channel count rebuilds the rows");
fieldIn(rowsOf("cal-outputs")[0], 1).value = "0.777";
deliver(state(CAL));
check("the DMM field keeps its value", Number(fieldIn(rowsOf("cal-outputs")[0], 1).value), 0.777, 0);
deliver(state(CAL, {output: {channels: 4}}));
check("four output rows after the output changed", rowsOf("cal-outputs").length, 4, 0);
deliver(state(Object.assign({}, CAL, {volume_ok: true})));
check("no warning when the volume matches", /status-warning/.test(getById("cal-volume").className) ? 1 : 0, 0, 0);

console.log("8. The plot of the target and the equaliser");
const f = Array.from({length: 50}, (_, i) => 10 * 2200 ** (i / 49));
deliver({type: "calibration_view", fs: 48000, inputs: [{channel: 0, f, target_db: f.map(x => Math.log10(x)),
                                                       realised_db: f.map(x => Math.log10(x) + 0.01)}]});
check("the plot names input 1", /input 1/.test(getById("cal-plot-info").text()) ? 1 : 0, 1, 0);
// CAL-10: the key is each input's name in the colour of its traces (TRACES of plot.js: input n in --ch(n)), one line
const keys = () => getById("cal-plot-info").children.map(k => `${k.className}:${k.textContent}`).join(" | ");
deliver({type: "calibration_view", fs: 48000, inputs: [0, 1].map(channel => ({channel, f, target_db: f.map(() => 0),
                                                                             realised_db: f.map(() => 0.01)}))});
check(`CAL-10: coloured keys, one per input in its traces' colour (${keys()}) (1 = yes)`,
      keys() === "trace-key-1:input 1 | trace-key-2:input 2" &&
      getById("cal-plot-info").title === "input 1, input 2" ? 1 : 0, 1, 0);
check("CAL-10: the key sits on one line cut with an ellipsis (class shrink of the plot heading) (1 = yes)",
      /<span id="cal-plot-info" class="small shrink"><\/span>/.test(html) ? 1 : 0, 1, 0);
deliver({type: "calibration_view", fs: 48000, inputs: []});
check("no curve: the plot's key is empty", getById("cal-plot-info").text() === "" &&
      getById("cal-plot-info").children.length === 0 ? 1 : 0, 1, 0);


// ui_audit CAL-18: a state message comes at least once a second, and a field the user changed was put back before
// it was sent, so that Save could write under the old name.
console.log("9. A changed field keeps the user's value until it is sent and the state carries it");
for (let i = 0; i < 3; i++) deliver(state(CAL));  // the values sent above settle (a sent value waits three states)
const typeInto = (el, value) => { page.active = el; el.value = value; el.fire("input"); page.active = null; };
const nameEl = getById("cal-name");
check("the name follows the state before an edit", nameEl.value === "bench" ? 1 : 0, 1, 0);
typeInto(nameEl, "bench 2");
deliver(state(CAL));
deliver(state(CAL));
check("a name typed and left keeps through two state messages (1 = kept)", nameEl.value === "bench 2" ? 1 : 0, 1, 0);
getById("cal-save").fire("click");
check("Save sends the typed name, not the state's", last().op === "save" && last().name === "bench 2" ? 1 : 0, 1, 0);
deliver(state(CAL));  // a state sent before the gateway took the request
check("a state still carrying the old name does not put it back (1 = kept)", nameEl.value === "bench 2" ? 1 : 0, 1, 0);
deliver(state(Object.assign({}, CAL, {name: "bench 2"})));
deliver(state(Object.assign({}, CAL, {name: "loaded elsewhere"})));
check("once the state carried it, the name follows the gateway again",
      nameEl.value === "loaded elsewhere" ? 1 : 0, 1, 0);
const noteEl = getById("cal-note"), instEl = getById("cal-instruments");
typeInto(noteEl, "typed note");
typeInto(instEl, "DMM, calibrator");
deliver(state(CAL));
check("a note and instruments typed keep through a state message (1 = kept)",
      noteEl.value === "typed note" && instEl.value === "DMM, calibrator" ? 1 : 0, 1, 0);
typeInto(noteEl, "line in");  // the user puts the gateway's value back
deliver(state(CAL));
deliver(state(Object.assign({}, CAL, {note: "changed elsewhere"})));
check("a field put back to the gateway's value follows it again", noteEl.value === "changed elsewhere" ? 1 : 0, 1, 0);
const fcalEl = getById("cal-fcal");
typeInto(fcalEl, "500");
deliver(state(CAL));
check("a calibration frequency typed keeps through a state message", Number(fcalEl.value), 500, 0);
fcalEl.fire("change");
check("and is sent as a setting", last().op === "settings" ? last().f_cal_hz : NaN, 500, 0);
deliver(state(Object.assign({}, CAL, {f_cal_hz: 500})));
deliver(state(CAL));
check("carried, the frequency follows the gateway again (1000)", Number(fcalEl.value), 1000, 0);
const ruleEl = getById("cal-rule-0"), limEl = getById("cal-limit-0");
ruleEl.value = "taper";
ruleEl.fire("change");
typeInto(limEl, "3");
deliver(state(CAL));
check("a rule chosen and a limit typed keep through a state message (1 = kept)",
      ruleEl.value === "taper" && limEl.value === "3" ? 1 : 0, 1, 0);
buttonIn(rowsOf("cal-curves")[0], "Apply").fire("click");
check("Apply sends the chosen rule and limit (1 = taper, 3 dB)",
      last().range_rule === "taper" && last().boost_limit_db === 3 ? 1 : 0, 1, 0);
deliver(state(CAL));
deliver(state(CAL));
check("two states that do not carry them: the values sent stay (1 = kept)",
      ruleEl.value === "taper" && limEl.value === "3" ? 1 : 0, 1, 0);
deliver(state(CAL));
check("at the third, values the gateway did not take give way to its own (1 = hold, 6 dB)",
      ruleEl.value === "hold" && Number(limEl.value) === 6 ? 1 : 0, 1, 0);
const tolEl = getById("cal-comp-tol");
typeInto(tolEl, "0.05");
deliver(state(CAL));
check("a tolerance typed keeps through a state message", Number(tolEl.value), 0.05, 0);
const comp = tol => Object.assign({}, CAL, {compensation: {on: true, tolerance_db: tol, loaded: [0]}});
getById("cal-comp-apply").fire("click");
check("Apply sends it", last().action === "compensation" ? last().tolerance_db : NaN, 0.05, 0);
deliver(state(comp(0.05)));
deliver(state(comp(0.2)));
check("carried, the tolerance follows the gateway again (0.2)", Number(tolEl.value), 0.2, 0);
typeInto(nameEl, "unsaved name");
getById("cal-files").value = "old";
getById("cal-load").fire("click");
deliver(state(Object.assign({}, CAL, {name: "old"})));
check("Load: the loaded file's name replaces one typed and not saved", nameEl.value === "old" ? 1 : 0, 1, 0);

// Replies by origin and level, each under its own panel (interfaces.md, Sections 8.3 and 22.4; ui_audit.md, decision
// 4, CAL-7, CAL-8, CAL-20): a panel's line shows the gateway's reply at calibration.messages.<panel> only when the
// state's replies name this page's connection for its path (calibration.messages.<panel>.text), do not tag it (the
// gateway's own) or are absent, never one tagged for another page or -2 (an HTTP route); and only when the gateway's
// level makes it a refusal (error colour) or a warning (caution colour), never a plain confirmation (level ok). The
// page reads the level, not the words.
console.log("9b. Replies by origin and level, each under its own panel");
buttonIn(rowsOf("cal-outputs")[0], "Start tone").fire("click");  // a request sent: the outputs panel's own refusal goes
deliver({type: "page", id: 7});
check("the page message is taken: this page is connection 7", vm.runInContext("ScmReplies.page", sandbox), 7, 0);
const PATH = p => `calibration.messages.${p}.text`;
const withReply = (p, reply, replies) =>
    state(Object.assign({}, CAL, {messages: msgs({[p]: reply})}), replies === undefined ? {} : {replies});
const REFUSALS = {
    file: "refused: choose a saved calibration", outputs: "refused: output 1: enter the DMM's reading in V rms",
    inputs: "refused: there is no input 3", spl: "refused: read input 1 first",
    curves: "refused: input 2 has no curve", compensation: "refused: the tolerance must be 0.005 to 3 dB",
};
const CLASS = {file: "msg-line-2", outputs: "msg-line", inputs: "msg-line", spl: "msg-line", curves: "msg-line",
               compensation: "msg-line-2"};
let r;
for (const p of PANELS) {
    const refusal = {text: REFUSALS[p], level: "error", channel: null};
    deliver(withReply(p, refusal, {[PATH(p)]: 3}));
    r = line(p);
    check(`${p}: a refusal answering page 3's request is not shown here (1 = empty, its line kept)`,
          r.text === "" && r.kept ? 1 : 0, 1, 0);
    deliver(withReply(p, refusal, {[PATH(p)]: 7}));
    r = line(p);
    check(`${p}: the same answering this page's request: shown under its panel in the error colour, its full text as ` +
          `title, on its ${CLASS[p]} (1 = yes)`,
          r.text === REFUSALS[p] && r.title === REFUSALS[p] && r.error && !r.warning &&
          r.cls.split(" ").includes(CLASS[p]) ? 1 : 0, 1, 0);
    check(`${p}: no other panel's line shows it (1 = yes)`,
          PANELS.every(q => q === p || line(q).text === "") ? 1 : 0, 1, 0);
    deliver(withReply(p, refusal, {[PATH(p)]: -2}));
    check(`${p}: a reply tagged -2, a request over an HTTP route: not shown (1 = empty)`, line(p).text === "" ? 1 : 0,
          1, 0);
    deliver(withReply(p, refusal, {"tone.message": 7}));
    check(`${p}: a reply the gateway made on its own (no tag for its path): shown, as on every page with the panel ` +
          "(1 = yes)", line(p).text === REFUSALS[p] && line(p).error ? 1 : 0, 1, 0);
    deliver(withReply(p, refusal, {"calibration.message": 7, [PATH(p)]: 3}));
    check(`${p}: the last reply's tag (calibration.message) does not decide a panel's line (1 = empty)`,
          line(p).text === "" ? 1 : 0, 1, 0);
    deliver(withReply(p, {text: "refused: words of a refusal", level: "ok", channel: 0}, {[PATH(p)]: 7}));
    check(`${p}: a reply at the level ok is not shown, whatever its words (1 = empty, its line kept)`,
          line(p).text === "" && line(p).kept ? 1 : 0, 1, 0);
    deliver(withReply(p, {text: "a reply with a reservation", level: "warning", channel: 0}, {[PATH(p)]: 7}));
    check(`${p}: a reply at the level warning: shown in the caution colour, whatever its words (1 = yes)`,
          line(p).text === "a reply with a reservation" && line(p).warning && !line(p).error ? 1 : 0, 1, 0);
}
deliver(withReply("inputs", {text: REFUSALS.inputs, level: "error", channel: 2}));
check("a state without replies (a gateway that does not tag): shown as before (1 = yes)",
      line("inputs").text === REFUSALS.inputs && line("inputs").error ? 1 : 0, 1, 0);
deliver(state(Object.assign({}, CAL, {message: REFUSALS.spl, messages: msgs()}), {replies: {"calibration.message": 7}}));
check("the last reply alone (calibration.message) shows on no line (1 = every line empty)", allEmpty() ? 1 : 0, 1, 0);
// The gateway's own texts at their levels (calibration.cpp): plain confirmations hidden, warnings in the caution colour
const CLIPPED = "input 2: -0.100 dBFS at 1000.00 Hz, rms 0.69 FS; the input clipped";
const SENS = "input 1: curve of 10 points read; its Sens Factor is kept but not used (it holds for its own USB " +
             "microphone's input volume)";
const COMP = "compensation on: input 1, 9 biquads, \u00b10.071 dB; refused: not stable";
const OWN_EQ = "input 1: invalid curve or sample rate";
for (const [p, text, level, shown, what] of [
    ["outputs", "output 1: K = 1.5 V/FS", "ok", false, "a factor set"],
    ["outputs", "tone set", "ok", false, "the tone on"],
    ["outputs", HELD, "warning", true, "the tone held at the level limit (CAL-8)"],
    ["inputs", CLIPPED, "warning", true, "a reading of an input that clipped (CAL-8)"],
    ["spl", "input 1: a full-scale sine is 120.00 dB SPL", "ok", false, "an offset set"],
    ["curves", SENS, "warning", true, "a microphone file's Sens Factor kept but not used"],
    ["file", "settings kept (save to write the file)", "ok", false, "the calibration frequency kept"],
    ["compensation", COMP, "warning", true, "the compensation with a filter the engine refused"],
    ["compensation", "compensation on: input 1, 9 biquads, \u00b10.071 dB", "ok", false, "the compensation on"]]) {
    deliver(withReply(p, {text, level, channel: 0}, {[PATH(p)]: 7}));
    check(`${p}: ${what}: ${shown ? "shown in the caution colour" : "not shown"} (1 = yes)`,
          (shown ? line(p).text === text && line(p).warning : line(p).text === "") ? 1 : 0, 1, 0);
}
deliver(withReply("compensation", {text: OWN_EQ, level: "warning", channel: 0}, {}));
check("the gateway's own equaliser failure at a new rate (no tag), under the Compensation panel: a warning (1 = yes)",
      line("compensation").text === OWN_EQ && line("compensation").warning ? 1 : 0, 1, 0);
// CAL-8: the reading's own cell says "clipped" in the caution colour too
deliver(state(Object.assign({}, CAL, {reading: {input: 1, level_dbfs: -0.1, x_rms_fs: 0.69, clipped: true}})));
check("CAL-8: the reading cell of an input that clipped, in the caution colour (1 = yes)",
      /, clipped$/.test(getById("cal-in-read-1").textContent) &&
      /status-warning/.test(getById("cal-in-read-1").className) ? 1 : 0, 1, 0);
deliver(state(CAL));
check("a reading that did not clip: the cell in the text colour (1 = yes)",
      /status-warning/.test(getById("cal-in-read-1").className) ? 0 : 1, 1, 0);
// A request the page could not send is refused under the panel that sent it, and the next request from that panel
// clears it (interfaces.md, Section 8.3: where the user acted)
page.socket.readyState = 3;
fieldIn(rowsOf("cal-inputs")[0], 0).value = "0.2";
buttonIn(rowsOf("cal-inputs")[0], "Set K").fire("click");
check("not reachable: Set K's refusal under the Inputs panel, in the error colour (1 = yes)",
      line("inputs").text === "refused here: the gateway is not reachable; the last change was not sent" &&
      line("inputs").error ? 1 : 0, 1, 0);
check("not reachable: no other panel's line shows it (1 = yes)",
      PANELS.every(p => p === "inputs" || line(p).text === "") ? 1 : 0, 1, 0);
getById("cal-comp-apply").fire("click");
check("not reachable: Apply's refusal under the Compensation panel, the Inputs panel's kept (1 = yes)",
      /^refused here: the gateway is not reachable/.test(line("compensation").text) &&
      /^refused here: the gateway is not reachable/.test(line("inputs").text) ? 1 : 0, 1, 0);
page.socket.readyState = 1;
buttonIn(rowsOf("cal-inputs")[0], "Set K").fire("click");
deliver(state(CAL));
check("sent again: the Inputs panel's refusal goes, the Compensation panel's stays until its own next request " +
      "(1 = yes)", line("inputs").text === "" && /^refused here/.test(line("compensation").text) ? 1 : 0, 1, 0);
getById("cal-comp-apply").fire("click");
deliver(state(CAL));
check("and goes with it (1 = every line empty)", allEmpty() ? 1 : 0, 1, 0);

// ui_audit MTR-6, MAIN-9, CAL-4: the gateway sends each direction's volume apart, and a page warns only of the
// directions it converts (units.js, run here as the other pages load it).
console.log("10. units.js on the other pages: the volume warning names only the directions a page converts");
const UNITS = fs.readFileSync(path.join(WEB, "units.js"), "utf8") + "\n;CalUnits;";
function unitsPage(kinds) {
    const U = vm.runInContext(UNITS, vm.createContext({
        document: {createElement: tag => new El(tag)}, location: {pathname: "/a-page"},
        localStorage: {getItem: () => "dbv", setItem() {}}, Option: sandbox.Option}));
    const sel = new El("select");
    U.attach(sel, {kinds});
    return {U, warn: sel.sibling};
}
const LEAD = "Windows' volume differs from the calibration's: ";
const IN_PART = "input +3.00 dB (calibrated at +0.00 dB)", OUT_PART = "output -10.00 dB (calibrated at -6.00 dB)";
const volCal = (inOk, outOk, lead = LEAD) => ({name: "bench", outputs: [{channel: 0, k_v_per_fs: 1.5}],
    inputs: [{channel: 0, k_v_per_fs: 2.0, fs_spl_db: null}], volume_ok: inOk && outOk,
    volume_message: inOk && outOk ? "" : lead + [inOk ? "" : IN_PART, outOk ? "" : OUT_PART].filter(Boolean).join("; "),
    volume_input_ok: inOk, volume_input_message: inOk ? "" : lead + IN_PART,
    volume_output_ok: outOk, volume_output_message: outOk ? "" : lead + OUT_PART});
const shown = w => (w && !w.hidden ? w.textContent : "(hidden)");
{
    // SHR-4: the Units list has a fixed width that holds its longest option, the form's column deciding where narrower
    const U = vm.runInContext(UNITS, vm.createContext({
        document: {createElement: tag => new El(tag)}, location: {pathname: "/a-page"},
        localStorage: {getItem: () => "fs", setItem() {}}, Option: sandbox.Option}));
    const sel = new El("select");
    sel.style = {};
    U.attach(sel, {kinds: ["input"]});
    const before = sel.style.width;
    U.update({calibration: {name: "bench", outputs: [], inputs: [{channel: 0, k_v_per_fs: 2.0, fs_spl_db: 120}]}});
    check(`SHR-4: the Units list's width (${sel.style.width}, at most ${sel.style.maxWidth}) stays as "Pascals ` +
          `(dB SPL, Pa)" is offered (${sel.options.length} options) (1 = 11em, 100%)`,
          sel.style.width === "11em" && before === "11em" && sel.style.maxWidth === "100%" && sel.options.length === 4 ? 1 : 0,
          1, 0);
}
{
    const p = unitsPage(["input"]);
    p.U.update({calibration: volCal(true, false)});
    check("an input-only page in volts (Meters, main page), the output's volume moved: no warning (1 = hidden)",
          p.U.system() === "dbv" && shown(p.warn) === "(hidden)" ? 1 : 0, 1, 0);
    check("and its exports' note names no volume (1 = none)", /volume/.test(p.U.describe()) ? 0 : 1, 1, 0);
    p.U.update({calibration: volCal(false, true)});
    check("the same page, the input's volume moved: the input's warning (1 = yes)",
          shown(p.warn) === LEAD + IN_PART + "." ? 1 : 0, 1, 0);
    p.U.update({calibration: volCal(false, true, "The system volume differs from the calibration's: ")});
    check("off Windows the warning says the system volume, and the note puts it after a semicolon (1 = yes)",
          shown(p.warn).startsWith("The system volume differs") &&
          p.U.describe().endsWith("; the system volume differs from the calibration's: " + IN_PART) ? 1 : 0, 1, 0);
    p.U.update({calibration: {name: "bench", outputs: [], inputs: [{channel: 0, k_v_per_fs: 2.0, fs_spl_db: null}],
                              volume_ok: false, volume_message: LEAD + OUT_PART}});
    check("from a gateway without the parts, the warning of both as before (1 = shown)",
          shown(p.warn) === LEAD + OUT_PART + "." ? 1 : 0, 1, 0);
}
{
    const p = unitsPage(["output"]);
    p.U.update({calibration: volCal(true, false)});
    check("an output-only page (Generator), the output's volume moved: the output's warning (1 = yes)",
          shown(p.warn) === LEAD + OUT_PART + "." ? 1 : 0, 1, 0);
    p.U.update({calibration: volCal(false, true)});
    check("the same page, only the input's volume moved: no warning (1 = hidden)", shown(p.warn) === "(hidden)" ? 1 : 0,
          1, 0);
}
{
    const p = unitsPage(["input", "output"]);
    p.U.update({calibration: volCal(true, false)});
    check("a page of both (FRA, Sweeps), the output's volume moved: the output's warning (1 = yes)",
          shown(p.warn) === LEAD + OUT_PART + "." ? 1 : 0, 1, 0);
    p.U.update({calibration: volCal(false, false)});
    check("the same page, both moved: one warning naming both (1 = yes)",
          shown(p.warn) === LEAD + IN_PART + "; " + OUT_PART + "." ? 1 : 0, 1, 0);
    p.U.update({calibration: volCal(true, true)});
    check("the same page, neither moved: no warning (1 = hidden)", shown(p.warn) === "(hidden)" ? 1 : 0, 1, 0);
}

(async () => {
    console.log("11. The volume line, the values kept for copying, the curves' kinds, the file panel's words");
    // CAL-23: each open stream's volume, "not readable" where the system gives no level, "slider at 0" below -120 dB
    const quiet = Object.assign({}, CAL, {volume_ok: true});
    const volText = () => getById("cal-volume").textContent;
    deliver(state(quiet, {input: {channels: 2, volume: {known: false, db: null, mute: false}}}));
    check(`CAL-23: an input whose volume cannot be read ("${volText()}") (1 = 'not readable', not 'No streams.')`,
          volText() === "Input: not readable; Output: -11.56 dB, muted." ? 1 : 0, 1, 0);
    deliver(state(quiet, {input: {channels: 2, volume: {known: true, db: -360, mute: false}}}));
    check(`CAL-23: PipeWire's slider at zero, -360 dB ("${volText()}") (1 = 'slider at 0')`,
          volText() === "Input: slider at 0; Output: -11.56 dB, muted." ? 1 : 0, 1, 0);
    deliver(state(quiet, {input: {channels: 2, volume: {known: true, db: -119.5, mute: false}}}));
    check(`CAL-23: -119.5 dB is still a level ("${volText()}") (1 = yes)`,
          volText().startsWith("Input: -119.50 dB;") ? 1 : 0, 1, 0);
    deliver(state(quiet, {input: null, output: null}));
    check(`CAL-23: no stream at all ("${volText()}") (1 = 'No streams.')`, volText() === "No streams." ? 1 : 0, 1, 0);
    deliver(state(CAL));

    // CAL-22: a value the user has selected is not written over by the state messages until the selection goes
    const kOut = getById("cal-out-k-0");
    const before = kOut.textContent;
    page.selection = {isCollapsed: false, rangeCount: 1, anchorNode: kOut, focusNode: kOut};
    const k2 = Object.assign({}, CAL, {outputs: [{channel: 0, k_v_per_fs: 2.0, date: "2026-12-10"}]});
    deliver(state(k2));
    check("CAL-22: a selected factor stays as it is through a state message (1 = yes)",
          kOut.textContent === before && /^1\.50000 V\/FS/.test(before) ? 1 : 0, 1, 0);
    page.selection = null;
    deliver(state(k2));
    check("CAL-22: once the selection goes, the new factor shows (1 = yes)", /^2\.00000 V\/FS/.test(kOut.textContent) ? 1 : 0,
          1, 0);
    deliver(state(CAL));

    // CAL-13: the curves' kinds by name
    const loop = Object.assign({}, CAL, {inputs: [Object.assign({}, CAL.inputs[0], {curve: Object.assign({},
        CAL.inputs[0].curve, {source: "loopback", file: "", f_lo: 10, f_hi: 24000, biquads: 6, max_error_db: 0.05})})]});
    deliver(state(loop));
    check(`CAL-13: a curve from the FRA ("${getById("cal-curve-0").textContent}") (1 = 'FRA loopback, 10 Hz to 24 kHz')`,
          getById("cal-curve-0").textContent === "FRA loopback, 10 Hz to 24 kHz" &&
          getById("cal-curve-0").title.startsWith("FRA loopback: 10 points") ? 1 : 0, 1, 0);
    deliver(state(CAL));

    // CAL-13: a curve file is labelled a microphone's by its sensitivity line (as the gateway reads one) or a .cal
    // name, not by "mic" anywhere in its name
    const fileIn = [...rowsOf("cal-curves")[1].walk()].find(e => e.tagName === "INPUT" && e.type === "file");
    const ROWS = "20 -1.2\n1000 0\n20000 -3.1\n";
    const kindFor = async (name, text) => {
        fileIn.files = [{name, text: async () => text}];
        const n = page.sent.length;
        fileIn.fire("change");
        for (let k = 0; k < 4 && page.sent.length === n; k++) await new Promise(r => setImmediate(r));
        const m = page.sent[page.sent.length - 1];
        return page.sent.length > n && m.action === "curve_preview" && m.from === "file" && m.input === 1 &&
            m.file === name && m.text === text ? m.source : "(none)";
    };
    for (const [name, text, want, what] of [
        ["7012345.txt", '"Sens Factor =-1.378dB, SERNO: 7012345"\n' + ROWS, "mic", "a miniDSP-style file named by its serial"],
        ["mic-90deg.txt", "* Sensitivity 4.2 dB\n" + ROWS, "mic", "a file with a Sensitivity line"],
        ["dynamic_response.csv", ROWS, "csv", "a plain curve whose name holds 'mic'"],
        ["rew_export.cal", ROWS, "mic", "a .cal file"],
        ["speaker.frd", ROWS, "csv", "a plain .frd curve"]]) {
        const got = await kindFor(name, text);
        check(`CAL-13: ${what} (${name}) is sent as "${got}" (1 = ${want})`, got === want ? 1 : 0, 1, 0);
    }

    // CAL-14: "Save CSV" as on the other pages, and the import row has a label
    check("CAL-14: the export line says 'Save CSV:' (1 = yes)",
          html.includes('<p class="small">Save CSV: <a href="/calibration/outputs.csv">') && !html.includes("Export CSV") ? 1 : 0,
          1, 0);
    check("CAL-14: the import row's list has a label (1 = yes)",
          /<label for="cal-import-part"[^>]*>Import CSV<\/label>\s*<select id="cal-import-part">/.test(html) ? 1 : 0, 1, 0);

    console.log("12. The open findings: the split table, the cells, the volume, the compensation, the tone, the file");
    deliver({type: "page", id: 7});
    const headers = id => ((new RegExp(`<thead><tr>(.*?)</tr></thead>\\s*<tbody id="${id}">`).exec(html) || [])[1] || "")
        .match(/<th>[^<]*<\/th>/g).map(t => t.replace(/<\/?th>/g, ""));
    check(`CAL-1: the Inputs table holds volts only (${headers("cal-inputs").join(" | ")}) (1 = yes)`,
          headers("cal-inputs").join("|") ===
          "Input||Reading|DMM (V rms)|Amplitude (V pp)||Factor|Full-scale sine" ? 1 : 0, 1, 0);
    check(`plan Section 95.6: the Outputs table's DMM value in V rms or V pp (${headers("cal-outputs").join(" | ")}) ` +
          "(1 = yes)", headers("cal-outputs").join("|") ===
          "Output|Tone (dBFS peak)||DMM (V rms)|Amplitude (V pp)||Factor|Full-scale sine" ? 1 : 0, 1, 0);
    check(`CAL-1: a Sound pressure panel of its own (${headers("cal-spl").join(" | ")}) (1 = yes)`,
          headers("cal-spl").join("|") === "Input|Calibrator (dB SPL)||Sensitivity (mV/Pa)||Full-scale sine" ? 1 : 0, 1, 0);
    check("CAL-1: the headers may wrap, the cells have fixed widths (1 = yes)",
          /\.cal-table th \{ white-space: normal; \}/.test(html) && /\.cal-cell-read \{ width: 11em; \}/.test(html) &&
          /\.cal-cell-k \{ width: 7em; \}/.test(html) ? 1 : 0, 1, 0);
    deliver(state(CAL));
    check("CAL-1: the reading's cell holds the level, the rms in its title (1 = yes)",
          getById("cal-in-read-1").textContent === "-12.500 dBFS" &&
          getById("cal-in-read-1").title === "-12.500 dBFS, 0.167800 FS rms" ? 1 : 0, 1, 0);
    check("CAL-2: the curve's cell is fixed (width, no min and max) and its title holds the rest (1 = yes)",
          /\.cal-cell-curve \{ width: 17em; \}/.test(html) && !/min-width: 16em/.test(html) &&
          /9 biquads, within 0\.071 dB/.test(getById("cal-curve-0").title) ? 1 : 0, 1, 0);
    // CAL-13: the full-scale sine in its own column, beside the factor
    check(`CAL-13: output 1's factor ("${getById("cal-out-k-0").textContent}") and full-scale sine ` +
          `("${getById("cal-out-fs-0").textContent}") apart (1 = yes)`,
          getById("cal-out-k-0").textContent === "1.50000 V/FS" && getById("cal-out-fs-0").textContent === "+0.51 dBV" &&
          getById("cal-in-fs-0").textContent === "+3.01 dBV" && getById("cal-in-fs-1").textContent === "-" ? 1 : 0, 1, 0);
    // CAL-3: the present volume, what the calibration was made at, and the warning, each on a line of its own
    const vol = Object.assign({}, CAL, {volume: {input: {db: 0, mute: false}, output: {db: -11.56, mute: true}}});
    deliver(state(vol));
    check(`CAL-3: "${getById("cal-volume-cal").textContent}" always shown, in the caution colour while they differ (1 = yes)`,
          getById("cal-volume-cal").textContent === "Calibrated at: input +0.00 dB; output -11.56 dB, muted" &&
          /status-warning/.test(getById("cal-volume-cal").className) &&
          getById("cal-volume").textContent === "Input: +16.25 dB; Output: -11.56 dB, muted." ? 1 : 0, 1, 0);
    deliver(state(Object.assign({}, vol, {volume_ok: true})));
    check("CAL-3: the same settings: the line in the text colour, the warning line empty and kept (1 = yes)",
          getById("cal-volume-cal").textContent.startsWith("Calibrated at: input") &&
          !/status-warning/.test(getById("cal-volume-cal").className) && getById("cal-volume-warn").textContent === "" &&
          !getById("cal-volume-warn").hidden ? 1 : 0, 1, 0);
    deliver(state(Object.assign({}, CAL, {volume_ok: true})));
    check("CAL-3: a calibration without volume settings: 'Calibrated at: -' (1 = yes)",
          getById("cal-volume-cal").textContent === "Calibrated at: -" ? 1 : 0, 1, 0);
    // CAL-6: a placeholder that fits, and the saved files' list with a title
    check("CAL-6: the instruments' placeholder is short (1 = yes)", /placeholder="DMM, calibrator, mic"/.test(html) ? 1 : 0, 1, 0);
    check(`CAL-6: the saved files' list has a title ("${getById("cal-files").title}") (1 = the file chosen)`,
          getById("cal-files").title === getById("cal-files").value && getById("cal-files").title !== "" ? 1 : 0, 1, 0);
    // CAL-9: the compensation's line
    const compText = () => getById("cal-comp-info").text();
    const compWith = (comp, inputs) => deliver(state(Object.assign({}, CAL, {compensation: comp}, inputs ? {inputs} : {})));
    compWith({on: false, tolerance_db: 0.1, loaded: []});
    check(`CAL-9: off: the line empty ("${compText()}") (1 = yes)`, compText() === "" ? 1 : 0, 1, 0);
    const curveOf = ch => Object.assign({}, CAL.inputs[0], {channel: ch});
    compWith({on: true, mode: "phase", loaded: [], phase_tolerance_deg: 1},
             [{...curveOf(0), curve: {...curveOf(0).curve, identity: true, biquads: 0, max_phase_deg: 0}}]);
    check("zero-section phase fit is not a missing filter", compText() === "Input 1: no filter needed" ? 1 : 0, 1, 0);
    compWith({on: true, tolerance_db: 0.1, loaded: [0, 1]}, [curveOf(0), curveOf(1)]);
    check(`CAL-9: two inputs loaded ("${compText()}") (1 = 'Loaded on inputs 1 and 2')`,
          compText() === "Loaded on inputs 1 and 2" ? 1 : 0, 1, 0);
    deliver(state(Object.assign({}, CAL, {compensation: {on: true, tolerance_db: 0.1, loaded: [0]},
                                          inputs: [curveOf(0), curveOf(1)],
                                          messages: msgs({compensation: {text: "input 2: the filter and the equaliser " +
                                                          "need more than 16 sections", level: "warning", channel: 1}})})));
    const warnSpan = getById("cal-comp-info").children.find(c => c.className === "status-warning");
    check(`CAL-9: a curve without an equaliser in the caution colour, the reason as its title ("${compText()}") (1 = yes)`,
          compText().startsWith("Loaded on input 1; ") && warnSpan && warnSpan.textContent === "Input 2: curve, no equaliser loaded" &&
          /more than 16 sections/.test(warnSpan.title) ? 1 : 0, 1, 0);
    compWith({on: true, tolerance_db: 0.1, loaded: []}, [Object.assign({}, CAL.inputs[0], {curve: null})]);
    check(`CAL-9: on without any curve ("${compText()}") (1 = yes)`, compText() === "On, but no input has a curve." ? 1 : 0, 1, 0);
    // CAL-11: each output row says whether tone 1 plays there
    deliver(state(CAL, {tone: {on: true, channels: 2, applied_dbfs: -6.02}}));
    check(`CAL-11: tone 1 on output 2: rows "${getById("cal-out-tone-0").textContent}", "${getById("cal-out-tone-1").textContent}" (1 = off, playing)`,
          getById("cal-out-tone-0").textContent === "off" && getById("cal-out-tone-1").textContent === "playing" &&
          /at -6\.02 dBFS peak/.test(getById("cal-out-tone-1").title) ? 1 : 0, 1, 0);
    deliver(state(CAL, {tone: {on: true, channels: 0xFFFFFFFF}}));
    check("CAL-11: tone 1 on every output (the full mask): both rows playing (1 = yes)",
          getById("cal-out-tone-0").textContent === "playing" && getById("cal-out-tone-1").textContent === "playing" ? 1 : 0, 1, 0);
    deliver(state(CAL, {tone: {on: true, channels: 0}}));
    check("CAL-11: tone 1 on with no output (channels 0, framework_plan.md Section 119): both rows off (1 = yes)",
          getById("cal-out-tone-0").textContent === "off" && getById("cal-out-tone-1").textContent === "off" ? 1 : 0, 1, 0);
    deliver(state(CAL, {tone: {on: false, channels: 3}}));
    check("CAL-11: tone 1 off: both rows off (1 = yes)",
          getById("cal-out-tone-0").textContent === "off" && getById("cal-out-tone-1").textContent === "off" ? 1 : 0, 1, 0);
    // CAL-11: one button per row from the state; a question before tone 1 moves from another output; Stop sent without
    // the outputs, so that the gateway does not move tone 1 to the row whose Stop was pressed
    const toneBtn = c => getById(`cal-out-btn-${c}`);
    check(`CAL-11: tone 1 off: both buttons 'Start tone' ("${toneBtn(0).textContent}", "${toneBtn(1).textContent}") (1 = yes)`,
          toneBtn(0).textContent === "Start tone" && toneBtn(1).textContent === "Start tone" ? 1 : 0, 1, 0);
    deliver(state(CAL, {tone: {on: true, channels: 0xFFFFFFFF}}));
    check("CAL-11: tone 1 on every output: both buttons 'Stop tone' (1 = yes)",
          toneBtn(0).textContent === "Stop tone" && toneBtn(1).textContent === "Stop tone" ? 1 : 0, 1, 0);
    deliver(state(CAL, {tone: {on: true, channels: 2, applied_dbfs: -6.02}}));
    check(`CAL-11: tone 1 on output 2: "${toneBtn(0).textContent}", "${toneBtn(1).textContent}" (1 = Start tone, Stop tone)`,
          toneBtn(0).textContent === "Start tone" && toneBtn(1).textContent === "Stop tone" &&
          /at -6\.02 dBFS peak/.test(toneBtn(1).title) ? 1 : 0, 1, 0);
    fieldIn(rowsOf("cal-outputs")[0], 0).value = "-10";
    page.confirms.length = 0;
    page.answer = false;
    let nTone = page.sent.length;
    toneBtn(0).fire("click");
    check(`CAL-11: Start tone on output 1 while tone 1 plays on output 2 asks first ("${page.confirms[0]}") (1 = yes)`,
          page.confirms.length === 1 && page.confirms[0] === "Tone 1 plays on output 2. Move it to output 1?" ? 1 : 0, 1, 0);
    check("CAL-11: declined: nothing sent (messages)", page.sent.length - nTone, 0, 0);
    page.answer = true;
    toneBtn(0).fire("click");
    check("CAL-11: confirmed: tone 1 started on output 1 (1 = yes)",
          page.sent.length === nTone + 1 && last().action === "tone" && last().on === true && last().output === 0 ? 1 : 0,
          1, 0);
    nTone = page.sent.length;
    page.confirms.length = 0;
    toneBtn(1).fire("click");
    check("CAL-11: Stop tone on output 2: off sent at once, no question, no channels (the gateway keeps tone 1's " +
          "outputs: gateway/checks/calibration_check.cpp) (1 = yes)",
          page.sent.length === nTone + 1 && page.confirms.length === 0 && last().action === "tone" && last().on === false &&
          !("channels" in last()) ? 1 : 0, 1, 0);
    deliver(state(CAL, {tone: {on: false, channels: 2}}));
    nTone = page.sent.length;
    toneBtn(0).fire("click");
    check("CAL-11: tone 1 off: Start tone asks nothing and starts it on output 1 (1 = yes)",
          page.confirms.length === 0 && page.sent.length === nTone + 1 && last().on === true && last().output === 0 ? 1 : 0,
          1, 0);
    // CAL-14: one name for sound pressure; a curve's CSV as the gateway serves it
    check("CAL-14: the import's option says 'Sound pressure (dB SPL)' (1 = yes)",
          html.includes('<option value="spl">Sound pressure (dB SPL)</option>') && !html.includes("Sound-pressure") ? 1 : 0, 1, 0);
    deliver(state(CAL));
    const csv0 = getById("cal-curve-csv-0"), csv1 = getById("cal-curve-csv-1");
    check("CAL-14: Save CSV of input 1's curve, the gateway's route; input 2 without a curve keeps its room hidden (1 = yes)",
          csv0 && csv0.href === "/calibration/curve-0.csv" && csv0.textContent === "Save CSV" && !/cal-csv-off/.test(csv0.className) &&
          csv1 && /cal-csv-off/.test(csv1.className) ? 1 : 0, 1, 0);
    // CAL-19: the fields checked before sending
    const refusedHere = (what, act, panel, text) => {
        const n = page.sent.length;
        act();
        check(`CAL-19: ${what}: nothing sent, "${line(panel).text}" (1 = yes)`,
              page.sent.length === n && line(panel).text === "refused here: " + text && line(panel).error ? 1 : 0, 1, 0);
    };
    const o0 = rowsOf("cal-outputs")[0], i0 = rowsOf("cal-inputs")[0], s0 = rowsOf("cal-spl")[0], cr0 = rowsOf("cal-curves")[0];
    fieldIn(o0, 1).value = "";
    refusedHere("an empty output DMM field", () => buttonIn(o0, "Set K").fire("click"), "outputs",
                "enter output 1's DMM reading, above 0 V rms or V pp");
    fieldIn(i0, 0).value = "0";
    refusedHere("an input DMM reading of 0", () => buttonIn(i0, "Set K").fire("click"), "inputs",
                "enter input 1's DMM reading, above 0 V rms or V pp");
    fieldIn(s0, 0).value = "150";
    refusedHere("a calibrator of 150 dB SPL", () => [...s0.walk()].find(e => e.textContent === "Set").fire("click"), "spl",
                "enter input 1's calibrator level, 40 to 140 dB SPL");
    getById("cal-limit-0").value = "40";
    refusedHere("a boost limit of 40 dB", () => buttonIn(cr0, "Apply").fire("click"), "curves",
                "input 1's boost limit: empty for none, or 0 to 30 dB");
    getById("cal-comp-tol").value = "5";
    refusedHere("a tolerance of 5 dB", () => getById("cal-comp-apply").fire("click"), "compensation",
                "enter the tolerance, 0.005 to 3 dB");
    getById("cal-fcal").value = "";
    fieldIn(o0, 0).value = "-10";
    refusedHere("Start tone with an empty calibration frequency", () => buttonIn(o0, "Start tone").fire("click"), "outputs",
                "enter the calibration frequency, 20 to 20000 Hz");
    refusedHere("Read with an empty calibration frequency", () => buttonIn(i0, "Read").fire("click"), "inputs",
                "enter the calibration frequency, 20 to 20000 Hz");
    refusedHere("a calibration frequency of none, changed", () => getById("cal-fcal").fire("change"), "file",
                "enter the calibration frequency, 20 to 20000 Hz");
    getById("cal-fcal").value = "1000";
    getById("cal-fcal").fire("change");
    fieldIn(o0, 1).value = "0.5";
    buttonIn(o0, "Set K").fire("click");
    fieldIn(i0, 0).value = "0.2";
    buttonIn(i0, "Set K").fire("click");
    fieldIn(s0, 0).value = "94";
    [...s0.walk()].find(e => e.textContent === "Set").fire("click");
    getById("cal-limit-0").value = "";
    buttonIn(cr0, "Apply").fire("click");
    getById("cal-comp-tol").value = "0.1";
    getById("cal-comp-apply").fire("click");
    check("CAL-19: with the fields right again, every panel's refusal goes (1 = every line empty)", allEmpty() ? 1 : 0, 1, 0);
    // CAL-24: the unsaved flag; New, Load and Remove ask only then; Delete says the file is removed; no file, no Load
    for (let i = 0; i < 3; i++) deliver(state(CAL));
    const flagShown = () => !/slot-hidden/.test(getById("cal-unsaved").className);
    check("CAL-24: a calibration as saved: no flag (1 = yes)", flagShown() ? 0 : 1, 1, 0);
    page.confirms.length = 0;
    page.answer = false;
    getById("cal-files").value = "old";
    let n0 = page.sent.length;
    getById("cal-load").fire("click");
    getById("cal-new").fire("click");
    buttonIn(cr0, "\u00D7").fire("click");
    check("CAL-24: nothing unsaved: Load, New and × ask nothing and are sent (questions, messages)",
          page.confirms.length * 10 + (page.sent.length - n0), 3, 0);
    deliver(state(Object.assign({}, CAL, {unsaved: true})));
    check("CAL-24: changes no file holds: the flag shows (1 = yes)", flagShown() ? 1 : 0, 1, 0);
    n0 = page.sent.length;
    getById("cal-load").fire("click");
    getById("cal-new").fire("click");
    buttonIn(cr0, "\u00D7").fire("click");
    check(`CAL-24: unsaved, declined: Load, New and × ask and send nothing (${page.confirms.length} questions)`,
          page.confirms.length === 3 && page.sent.length === n0 ? 1 : 0, 1, 0);
    check(`CAL-24: Load's question names what is lost ("${page.confirms[0]}") (1 = yes)`,
          page.confirms[0] === "Load the calibration old? The changes in the calibration bench that no file holds are lost." ? 1 : 0,
          1, 0);
    page.answer = true;
    getById("cal-delete").fire("click");
    check(`CAL-24: Delete's question says the file is removed ("${page.confirms.at(-1)}") (1 = yes)`,
          page.confirms.at(-1) === "Delete the calibration old? Its file in the data folder is removed." &&
          last().op === "delete" ? 1 : 0, 1, 0);
    deliver(state(CAL));
    typeInto(getById("cal-note"), "a note not saved");
    check("CAL-24: a note typed and not saved shows the flag too (1 = yes)", flagShown() ? 1 : 0, 1, 0);
    deliver(state(Object.assign({}, CAL, {files: []})));
    check("CAL-24: no saved file: Load and Delete disabled (1 = yes)",
          getById("cal-load").disabled && getById("cal-delete").disabled ? 1 : 0, 1, 0);
    deliver(state(CAL));
    check("CAL-24: files again: Load and Delete enabled (1 = yes)",
          !getById("cal-load").disabled && !getById("cal-delete").disabled ? 1 : 0, 1, 0);
    // No calibration (plan Section 29.10): the file operation clear, asked first only while work no file holds would be
    // lost; the note typed above is such work until the button forgets it
    page.confirms.length = 0;
    page.answer = false;
    n0 = page.sent.length;
    getById("cal-clear").fire("click");
    check(`No calibration, the note unsaved, declined: asks and sends nothing ("${page.confirms[0]}") (1 = yes)`,
          page.confirms.length === 1 && page.sent.length === n0 &&
          page.confirms[0] === "Put no calibration in force? The changes in the calibration bench that no file holds are lost." ? 1 : 0,
          1, 0);
    page.answer = true;
    getById("cal-clear").fire("click");
    check(`  accepted: sends the operation clear (${JSON.stringify(last())}) (1 = yes)`,
          page.sent.length === n0 + 1 && last().action === "file" && last().op === "clear" ? 1 : 0, 1, 0);
    deliver(state(CAL));
    page.confirms.length = 0;
    n0 = page.sent.length;
    getById("cal-clear").fire("click");
    check("No calibration, nothing unsaved: asks nothing and is sent (questions x 10 + messages)",
          page.confirms.length * 10 + (page.sent.length - n0), 1, 0);
    // CAL-25: the devices the calibration was made with, and a table without a stream
    const devs = {input: {id: "a", name: "Mic (USB)", rate: 48000}, output: {id: "b", name: "Speakers (USB)", rate: 48000}};
    deliver(state(Object.assign({}, CAL, {devices: devs})));
    check(`CAL-25: "${getById("cal-made").textContent}" (1 = names and the rate)`,
          getById("cal-made").textContent === "Made with: Mic (USB), Speakers (USB), 48 kHz" ? 1 : 0, 1, 0);
    deliver(state(Object.assign({}, CAL, {devices: {input: devs.input, output: Object.assign({}, devs.output, {rate: 44100})}})));
    check(`CAL-25: two rates ("${getById("cal-made").textContent}") (1 = each with its own)`,
          getById("cal-made").textContent === "Made with: Mic (USB) (48 kHz), Speakers (USB) (44.1 kHz)" ? 1 : 0, 1, 0);
    deliver(state(Object.assign({}, CAL, {devices: {}})));
    check("CAL-25: none known: 'Made with: -' (1 = yes)", getById("cal-made").textContent === "Made with: -" ? 1 : 0, 1, 0);
    deliver(state(CAL, {input: null, output: null}));
    check(`CAL-25: no streams: a row saying so in each table ("${getById("cal-inputs").children[0]?.text()}") (1 = yes)`,
          rowsOf("cal-inputs").length === 1 && getById("cal-inputs").children[0].text() === "No input stream." &&
          getById("cal-spl").children[0].text() === "No input stream." &&
          getById("cal-curves").children[0].text() === "No input stream." &&
          getById("cal-outputs").children[0].text() === "No output stream." ? 1 : 0, 1, 0);

    console.log("8b. A curve previewed before it applies, the small curves, the Show list (interfaces.md, Section 22.5)");
    {
        deliver(state(CAL));
        const pv = getById("cal-preview"), pvText = getById("cal-preview-text");
        const off = () => /cal-preview-off/.test(pv.className);
        // the stand-in document reads no classes from the page, so the row's class is checked in the HTML and given
        // to its element as the browser would
        check("no preview at first: the row's class hides Apply and Discard, the line one reserved line (1 = yes)",
              html.includes('<div id="cal-preview" class="cal-preview cal-preview-off">') &&
              html.includes('<span id="cal-preview-text" class="small msg-line" role="status"></span>') ? 1 : 0, 1, 0);
        pv.className = "cal-preview cal-preview-off";
        // a view with input 1's curve in force, for the key and the small curves
        const traces = (fn, deg) => ({f, target_db: f.map(x => -fn(x)), realised_db: f.map(x => -fn(x)),
                                      response_db: f.map(fn), compensated_db: f.map(() => 0.01),
                                      response_deg: f.map(() => deg), realised_deg: f.map(() => -deg),
                                      compensated_deg: f.map(() => 0)});
        deliver({type: "calibration_view", fs: 48000, inputs: [{channel: 0, ...traces(x => 5 * Math.sin(Math.log10(x)), null)}]});
        const thumb0 = getById("cal-thumb-0"), thumb1 = getById("cal-thumb-1");
        const thumbTitle = t => t.children.find(e => e.tagName === "TITLE")?.textContent ?? "(none)";
        check(`small curve of input 1 ("${thumbTitle(thumb0)}") (1 = drawn, scaled to ±6 dB)`,
              thumb0.children.length === 3 && thumbTitle(thumb0) === "input 1's curve, ±6 dB" ? 1 : 0, 1, 0);
        check("small curve of input 2, which has no curve: empty", thumb1.children.length, 0, 0);
        deliver({type: "calibration_view", fs: 48000, inputs: [{channel: 0, ...traces(x => 30 * Math.sin(Math.log10(x)), null)}]});
        check(`a curve beyond ±24 dB ("${thumbTitle(thumb0)}") (1 = clipped at the largest scale)`,
              thumbTitle(thumb0) === "input 1's curve, ±24 dB" ? 1 : 0, 1, 0);
        deliver({type: "calibration_view", fs: 48000, inputs: [{channel: 0, ...traces(x => 2 * Math.sin(Math.log10(x)), null)}]});
        check(`a flat curve ("${thumbTitle(thumb0)}") (1 = the smallest scale, ±3 dB)`,
              thumbTitle(thumb0) === "input 1's curve, ±3 dB" ? 1 : 0, 1, 0);

        // From FRA on input 2: measurement #1 of this browser's FRA history, sent as a loopback curve's text, sorted by
        // frequency with 20 Hz once; then the gateway's preview
        const c1 = rowsOf("cal-curves")[1];
        getById("cal-rule-1").value = "hold";
        getById("cal-limit-1").value = "";
        const FRA_TEXT = "20 -1.5 10\n1000 0 0\n20000 -3 -20\n";
        const fromFra = async () => {
            const n0 = page.sent.length;
            buttonIn(c1, "From FRA").fire("click");
            for (let k = 0; k < 8; k++) await new Promise(r => setImmediate(r));
            return page.sent.length > n0 ? last() : null;
        };
        let m = await fromFra();
        check("From FRA #1: curve_preview of input 2 as a loopback curve's text, the row's rule, no limit (1 = yes)",
              m && m.action === "curve_preview" && m.from === "file" && m.source === "loopback" &&
              m.file === "FRA #1, run 12" && m.text === FRA_TEXT && m.input === 1 && m.range_rule === "hold" &&
              m.boost_limit_db === null ? 1 : 0, 1, 0);
        const PREVIEW = {type: "calibration_preview", input: 1, source: "loopback", file: "FRA #1, run 12", run: null, points: 301,
                         f_lo: 20, f_hi: 20000, range_rule: "hold", boost_limit_db: null, biquads: 6, max_error_db: 0.081,
                         design_error: null, note: "", ...traces(x => Math.log10(x) - 3, 30)};
        deliver(Object.assign({}, PREVIEW, {input: 0}));  // an answer for another input than asked: not this preview
        check("a preview of another input than asked is not shown (1 = still none)", off() ? 1 : 0, 1, 0);
        deliver(PREVIEW);
        check(`the preview line ("${pvText.textContent}")`,
              pvText.textContent === "Preview of input 2: FRA #1, run 12, 301 points, 20 Hz to 20 kHz; 6 biquads within 0.081 dB" &&
              pvText.title === pvText.textContent && !off() && !/status-warning/.test(pvText.className) ? 1 : 0, 1, 0);
        check(`the key names the preview last (${keys()})`,
              keys() === "trace-key-1:input 1 | trace-key-2:preview of input 2" ? 1 : 0, 1, 0);
        // Apply: the measurement's text shown, with its rule and limit; the preview closes
        getById("cal-preview-apply").fire("click");
        m = last();
        check("Apply: curve_csv of FRA #1 for input 2 as a loopback curve, with the preview's rule and limit (1 = yes)",
              m.action === "curve_csv" && m.input === 1 && m.source === "loopback" && m.file === "FRA #1, run 12" &&
              m.text === FRA_TEXT && m.range_rule === "hold" && m.boost_limit_db === null ? 1 : 0, 1, 0);
        check("Apply closes the preview (1 = line empty, buttons hidden)", off() && pvText.textContent === "" ? 1 : 0, 1, 0);
        check(`after Apply the key has no preview (${keys()})`, keys() === "trace-key-1:input 1" ? 1 : 0, 1, 0);
        // the measurements From FRA refuses, on the curves panel's line, with nothing sent
        const refused = async (no, says) => {
            getById("cal-fra-no-1").value = no;
            const n0 = page.sent.length;
            buttonIn(c1, "From FRA").fire("click");
            for (let k = 0; k < 8; k++) await new Promise(r => setImmediate(r));
            check(`From FRA with ${JSON.stringify(no)} ("${line("curves").text}") (1 = refused here, nothing sent)`,
                  page.sent.length === n0 && line("curves").text === "refused here: " + says ? 1 : 0, 1, 0);
        };
        await refused("4", "input 2: the FRA page's list in this browser has no measurement #4");
        // Measurement #2 is two-channel (response 0, reference 1) and is now accepted directly
        {
            getById("cal-fra-no-1").value = "2";
            const n0 = page.sent.length;
            buttonIn(c1, "From FRA").fire("click");
            for (let k = 0; k < 8; k++) await new Promise(r => setImmediate(r));
            const pm = last();
            check("From FRA #2 (two-channel): accepted and sends curve_preview",
                  page.sent.length === n0 + 1 && pm.action === "curve_preview" && pm.source === "loopback" &&
                  pm.file === "FRA #2, run 13" && pm.response === 0 && pm.reference === 1 &&
                  pm.text === "20 0 -3\n1000 0 -3\n" ? 1 : 0, 1, 0);
            deliver({...PREVIEW, file: pm.file});
            getById("cal-preview-apply").fire("click");
            check("Apply keeps the FRA numerator and denominator even on the denominator row",
                  last().action === "curve_csv" && last().input === 1 && last().response === 0 &&
                  last().reference === 1 ? 1 : 0, 1, 0);
        }
        await refused("3", "input 2: FRA measurement #3 is incomplete; measure the loopback to the end");
        await refused("5", "input 2: FRA measurement #5 has too few points");
        await refused("1.5", "input 2's FRA measurement: a whole number from 1, as the FRA page's list numbers them");
        await refused("0", "input 2's FRA measurement: a whole number from 1, as the FRA page's list numbers them");
        page.fraEntries = null;  // a browser without the FRA history
        const abortedBefore = page.fraAborted;
        await refused("1", "input 2: the FRA page's list in this browser has no measurement #1");
        check("without the history the database's making is undone (number of openings undone)",
              page.fraAborted - abortedBefore, 1, 0);
        page.fraEntries = FRA_ENTRIES;

        // a file on input 1: its text kept for Apply; a preview without an equaliser is a caution
        const file0 = [...rowsOf("cal-curves")[0].walk()].find(e => e.tagName === "INPUT" && e.type === "file");
        const TEXT = "20 -1.2\n1000 0\n20000 -3.1\n";
        file0.files = [{name: "line.csv", text: async () => TEXT}];
        getById("cal-rule-0").value = "taper";
        getById("cal-limit-0").value = "4";
        const n0 = page.sent.length;
        file0.fire("change");
        for (let k = 0; k < 4 && page.sent.length === n0; k++) await new Promise(r => setImmediate(r));
        m = last();
        check("a file: curve_preview of input 1 with its text, the rule and the limit 4 dB (1 = yes)",
              m.action === "curve_preview" && m.from === "file" && m.input === 0 && m.source === "csv" &&
              m.file === "line.csv" && m.text === TEXT && m.range_rule === "taper" && m.boost_limit_db === 4 ? 1 : 0, 1, 0);
        deliver(Object.assign({}, PREVIEW, {input: 0, source: "csv", file: "line.csv", run: null, points: 3,
                                            range_rule: "taper", boost_limit_db: 4, biquads: null, max_error_db: null,
                                            design_error: "the input filter leaves no room for the equaliser",
                                            note: "applying also sets a full-scale sine of 120.00 dB SPL"}));
        check(`a preview without an equaliser ("${pvText.textContent}") (1 = said, in the caution colour)`,
              pvText.textContent === "Preview of input 1: line.csv, 3 points, 20 Hz to 20 kHz; no equaliser: the input " +
              "filter leaves no room for the equaliser; applying also sets a full-scale sine of 120.00 dB SPL" &&
              /status-warning/.test(pvText.className) ? 1 : 0, 1, 0);
        // a change of the previewed row's rule asks again at once; a limit, a moment after the last key and once valid
        let mark = page.timers.length, sent = page.sent.length;
        getById("cal-rule-0").value = "hold";
        getById("cal-rule-0").fire("change");
        m = last();
        check("the rule changed: the preview asked again with it and the same text (1 = yes)",
              page.sent.length === sent + 1 && m.action === "curve_preview" && m.range_rule === "hold" &&
              m.text === TEXT ? 1 : 0, 1, 0);
        sent = page.sent.length;
        getById("cal-limit-0").value = "50";
        getById("cal-limit-0").fire("input");
        runTimersFrom(mark);
        check("a limit of 50 dB typed: no new preview while it is not valid", page.sent.length, sent, 0);
        mark = page.timers.length;
        getById("cal-limit-0").value = "2.5";
        getById("cal-limit-0").fire("input");
        check("a limit of 2.5 dB typed: nothing sent before the moment passes", page.sent.length, sent, 0);
        runTimersFrom(mark);
        m = last();
        check("a limit of 2.5 dB: the preview asked again with it (1 = yes)",
              page.sent.length === sent + 1 && m.action === "curve_preview" && m.boost_limit_db === 2.5 ? 1 : 0, 1, 0);
        deliver(Object.assign({}, PREVIEW, {input: 0, source: "csv", file: "line.csv", run: null, points: 3,
                                            range_rule: "hold", boost_limit_db: 2.5}));
        getById("cal-preview-apply").fire("click");
        m = last();
        check("Apply of the file: curve_csv with its text, name, kind, rule and limit (1 = yes)",
              m.action === "curve_csv" && m.input === 0 && m.text === TEXT && m.file === "line.csv" && m.source === "csv" &&
              m.range_rule === "hold" && m.boost_limit_db === 2.5 ? 1 : 0, 1, 0);
        // Discard: nothing sent, the preview gone
        await fromFra();
        deliver(PREVIEW);
        sent = page.sent.length;
        getById("cal-preview-discard").fire("click");
        check("Discard: nothing sent and the preview gone (1 = yes)",
              page.sent.length === sent && off() && pvText.textContent === "" ? 1 : 0, 1, 0);

        // Show: the choice kept in the browser
        getById("cal-show").value = "eq";
        getById("cal-show").fire("change");
        check(`Show: the choice kept (${page.stored["scm-ui:calibration:show"]}) (1 = "eq" under scm-ui:calibration:show)`,
              page.stored["scm-ui:calibration:show"] === "eq" ? 1 : 0, 1, 0);
        check("Show offers three choices, the curve and result first",
              getById("cal-show").options.map(o => o.value).join(",") === "result,eq,all" ? 1 : 0, 1, 0);
        getById("cal-show").value = "result";
        deliver({type: "calibration_view", fs: 48000, inputs: []});
    }

    console.log("12. Phase compensation controls and readout");
    {
        const compMode = getById("cal-comp-mode");
        const compPtol = getById("cal-comp-ptol");
        const compPref = getById("cal-comp-pref");
        const compRchan = getById("cal-comp-rchan");
        check("default compensation mode is gain; phase controls hidden",
              compMode.value === "gain" && !getById("cal-comp-tol-wrap").hidden &&
              getById("cal-comp-ptol-wrap").hidden && getById("cal-comp-phase-row").hidden ? 1 : 0, 1, 0);

        compMode.value = "gain_phase";
        compMode.fire("change");
        check("gain_phase shows both tolerance inputs and phase reference",
              !getById("cal-comp-tol-wrap").hidden && !getById("cal-comp-ptol-wrap").hidden &&
              !getById("cal-comp-phase-row").hidden && getById("cal-comp-rchan-wrap").hidden ? 1 : 0, 1, 0);

        compPref.value = "match";
        compPref.fire("change");
        check("match channels shows reference input selector with Input 1..2",
              !getById("cal-comp-rchan-wrap").hidden && compRchan.options.length === 2 ? 1 : 0, 1, 0);

        compMode.value = "phase";
        compMode.fire("change");
        compPtol.value = "0.5";
        compPtol.fire("input");
        compRchan.value = "1";
        compRchan.fire("change");
        check("phase mode hides gain tolerance", getById("cal-comp-tol-wrap").hidden ? 1 : 0, 1, 0);

        compPref.value = "linear_match";
        compPref.fire("change");
        check("linear_match hides Reference input selector", getById("cal-comp-rchan-wrap").hidden ? 1 : 0, 1, 0);
        compPref.value = "match";
        compPref.fire("change");

        getById("cal-comp-apply").fire("click");
        const m = last();
        check("comp-apply sends mode, phase_tolerance_deg, phase_ref and phase_ref_channel",
              m.action === "compensation" && m.mode === "phase" && m.phase_tolerance_deg === 0.5 &&
              m.phase_ref === "match" && m.phase_ref_channel === 1 && m.tolerance_db === undefined ? 1 : 0, 1, 0);

        deliver(state(Object.assign({}, CAL, {
            compensation: {on: true, mode: "phase", tolerance_db: 0.1, phase_tolerance_deg: 0.5,
                           phase_ref: "match", phase_ref_channel: 1, loaded: [0]},
        })));
        deliver(state(Object.assign({}, CAL, {
            compensation: {on: true, mode: "gain_phase", tolerance_db: 0.1, phase_tolerance_deg: 1.0,
                           phase_ref: "match", phase_ref_channel: 1, loaded: [0]},
        })));
        check("state updates compensation phase controls",
              compMode.value === "gain_phase" && compPref.value === "match" && compRchan.value === "1" ? 1 : 0, 1, 0);
        // Reset back to gain only for cleanliness
        deliver(state(CAL));
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exitCode = failed.length ? 1 : 0;
})();
