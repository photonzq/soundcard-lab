// Runs the Sweeps page's script (web/plot.js, web/units.js, web/fra_math.js, web/sweeps.js, then the status line of
// web/header.js) in Node against a stand-in for the document parsed from sweeps.html, the canvas, the local storage and
// the WebSocket, feeds it the gateway's messages (state, sweep_reply, sweep_status, sweep_result), operates its
// controls, and checks the messages it sends (interfaces.md, Section 26.3), the curves it draws (one per inner sweep, a
// dash pattern per series), the axes, the readings beside the plots, the units of a stand-in calibration, the CSV, the
// header's link and status line ("sweeping" only while the sweeper runs), the Plots dialog, which is not modal, and
// what holds still (ui_audit.md): the stop rules and Units held while a sweep runs (SWP-19), one count of steps measured
// and skipped with the progress bar (SWP-18), the key built once from the settings with its note in a slot of its own
// (SWP-9), the plots' short texts cut to fit (SWP-12), the rates' mismatch on the warning line and the device line
// empty while the header says the gateway is not reachable (SWP-4), the stop rules' hyphen-minus (SWP-10), the twin
// tones' short labels (SWP-15), the cursor readout without the curve's name (SWP-16), a field error that goes once the
// field is corrected (SWP-17) and Save CSV's title while the sweep runs (SWP-23). The
// results fed are computed here from the device of framework_plan.md, Section 33.2, y = 0.5 x - 0.2 x^3. No browser,
// gateway or engine is used; drawing calls are recorded, not rendered.
//
//     node frontend/checks/sweeps_page_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const WEB = path.join(__dirname, "..", "web");
const failed = [];
let passed = 0;
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name); else passed++;
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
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
const yes = (name, cond) => check(name + " (1 = yes)", cond ? 1 : 0, 1, 0);

// ---- a small document: elements, markup and the selectors the script uses ------------------------------------------
const VOID = new Set(["input", "br", "meta", "link", "img", "hr"]);

// A canvas's context records what is drawn: the texts, every stroke with its colour, dash pattern and the segments
// in its path, and the dash patterns set.
function mockContext() {
    const rec = {texts: [], strokes: [], dashes: [], calls: {}};
    let segs = 0, dash = [];
    const ctx = new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "rec") return rec;
            return (...args) => {
                rec.calls[k] = (rec.calls[k] || 0) + 1;
                if (k === "fillText") rec.texts.push(String(args[0]));
                else if (k === "beginPath") segs = 0;
                else if (k === "lineTo") segs++;
                else if (k === "setLineDash") { dash = args[0]; rec.dashes.push(JSON.stringify(args[0])); }
                else if (k === "stroke") rec.strokes.push({color: t.strokeStyle, dash: JSON.stringify(dash), segs});
                else if (k === "measureText") return {width: 7 * String(args[0]).length};
                return undefined;
            };
        },
        set(t, k, v) { t[k] = v; return true; },
    });
    return ctx;
}

class El {
    constructor(tag, a = {}) {
        this.tagName = tag.toUpperCase();
        this.children = [];
        this.parentNode = null;
        this.listeners = {};
        this.dataset = {};
        this.style = {};
        this.attrs = {};
        this.id = a.id || "";
        this.className = a.class || "";
        this.type = a.type || "";
        this.hidden = "hidden" in a;
        this.checked = "checked" in a;
        this.selected = "selected" in a;
        this.disabled = "disabled" in a;
        this.open = false;
        this.textContent = "";
        this._value = typeof a.value === "string" ? a.value : "";
        this.options = [];
        this.selectedIndex = -1;
        for (const k of Object.keys(a)) {
            this.attrs[k] = a[k];
            if (k.startsWith("data-"))
                this.dataset[k.slice(5).replace(/-(\w)/g, (_, c) => c.toUpperCase())] = a[k] === true ? "" : a[k];
        }
    }
    get value() {
        if (this.tagName !== "SELECT") return this._value;
        return this.selectedIndex >= 0 ? this.options[this.selectedIndex].value : "";
    }
    set value(v) {
        if (this.tagName === "SELECT") this.selectedIndex = this.options.findIndex(o => o.value === String(v));
        else this._value = String(v);
    }
    add(o) {
        this.options.push(o);
        o.parentNode = this;
        if (o.selected || this.selectedIndex < 0) this.selectedIndex = this.options.length - 1;
    }
    get offsetParent() {  // null while the element or one around it is hidden, as a browser's
        for (let e = this; e; e = e.parentNode) if (e.hidden) return null;
        return {};
    }
    get nextElementSibling() {
        const p = this.parentNode;
        return p ? p.children[p.children.indexOf(this) + 1] || null : null;
    }
    get innerHTML() { return this._html || ""; }
    set innerHTML(html) {
        this._html = html;
        for (const c of this.children) c.parentNode = null;
        this.children = [];
        this.options = [];
        this.selectedIndex = -1;
        parseInto(this, html);
        this.textContent = String(html).replace(/<[^>]*>/g, "");
    }
    appendChild(c) {
        if (c.parentNode) c.remove();
        c.parentNode = this;
        this.children.push(c);
        return c;
    }
    append(...xs) { for (const x of xs) if (typeof x === "string") this.textContent += x; else this.appendChild(x); }
    remove() {
        const p = this.parentNode;
        if (p) { p.children.splice(p.children.indexOf(this), 1); this.parentNode = null; }
    }
    after(c) {
        c.parentNode = this.parentNode;
        this.parentNode.children.splice(this.parentNode.children.indexOf(this) + 1, 0, c);
    }
    replaceChildren(...nodes) {
        for (const c of this.children) c.parentNode = null;
        this.children = [];
        this.options = [];
        this.selectedIndex = -1;
        this.textContent = "";
        for (const n of nodes) { if (n.tagName === "OPTION") this.add(n); else this.appendChild(n); }
    }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return this.attrs[k]; }
    hasAttribute(k) { return k in this.attrs; }
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    fire(type, ev) { (this.listeners[type] || []).forEach(fn => fn(Object.assign({preventDefault() {}}, ev || {}))); }
    dispatchEvent(ev) { this.fire(ev.type, ev); }
    *walk() { for (const c of this.children) { yield c; yield* c.walk(); } }
    querySelectorAll(sel) {
        const parts = sel.trim().split(/\s+/);
        return [...this.walk()].filter(e => matchesPath(e, parts));
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
    getContext() { return this.ctx || (this.ctx = mockContext()); }
    getBoundingClientRect() {
        return this.tagName === "CANVAS" ? {left: 0, top: 0, width: 800, height: 240} :
            {left: 900, top: 40, right: 960, bottom: 60, width: 60, height: 20};
    }
    show() { this.open = true; }
    showModal() { this.open = true; this.modal = true; }
    close() { this.open = false; this.fire("close"); }
    click() { this.clicked = (this.clicked || 0) + 1; }
    get text() { return [...this.children.map(c => c.text), this.textContent].filter(Boolean).join(" "); }
}

function matches(e, simple) {
    const m = /^([a-z]\w*)?((?:\.[\w-]+)*)((?:\[[^\]]+\])*)$/i.exec(simple);
    if (!m) throw new Error("selector not supported by the stand-in: " + simple);
    if (m[1] && e.tagName !== m[1].toUpperCase()) return false;
    const classes = e.className.split(/\s+/);
    for (const c of (m[2].match(/\.[\w-]+/g) || [])) if (!classes.includes(c.slice(1))) return false;
    for (const at of (m[3].match(/\[[^\]]+\]/g) || [])) {
        const am = /^\[data-([\w-]+)(?:="([^"]*)")?\]$/.exec(at);
        if (!am) throw new Error("attribute selector not supported by the stand-in: " + at);
        const v = e.dataset[am[1].replace(/-(\w)/g, (_, ch) => ch.toUpperCase())];
        if (v === undefined || (am[2] !== undefined && v !== am[2])) return false;
    }
    return true;
}

function matchesPath(e, parts) {
    if (!matches(e, parts[parts.length - 1])) return false;
    let i = parts.length - 2;
    for (let a = e.parentNode; a && i >= 0; a = a.parentNode) if (matches(a, parts[i])) i--;
    return i < 0;
}

function attrsOf(text) {
    const a = {};
    for (const m of text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}

function parseInto(root, html) {
    const stack = [root];
    for (const m of html.matchAll(/<!--[\s\S]*?-->|<\/(\w+)\s*>|<(\w+)\b([^>]*)>|([^<]+)/g)) {
        const top = stack[stack.length - 1];
        if (m[1]) {
            const i = stack.map(e => e.tagName).lastIndexOf(m[1].toUpperCase());
            if (i > 0) stack.length = i;
        } else if (m[2]) {
            const tag = m[2].toLowerCase(), el = new El(tag, attrsOf(m[3]));
            if (tag === "option") top.add(el); else top.appendChild(el);
            if (!VOID.has(tag)) stack.push(el);
        } else if (m[4] && m[4].trim()) {
            top.textContent += m[4].trim();
        }
    }
}

const pageHtml = fs.readFileSync(path.join(WEB, "sweeps.html"), "utf8");
const scripts = ["display.js", "plot.js", "replies.js", "follow.js", "units.js", "csvtime.js", "fra_math.js", "refine_ui.js",
                 "auto_level_ui.js", "sweeps.js"].map(f => [f, fs.readFileSync(path.join(WEB, f), "utf8")]);
const sweepsJs = scripts.find(([f]) => f === "sweeps.js")[1];
// The shared header's status line (web/header.js, its part "the status line"), through which the page writes the
// header's status (interfaces.md, Section 8.3); it runs after the page's scripts, as header.js loads last.
const headerJs = fs.readFileSync(path.join(WEB, "header.js"), "utf8");
const statusPart = "(() => { const $ = id => document.getElementById(id);\n" + headerJs.slice(
    headerJs.indexOf("    // ---- the status line"), headerJs.indexOf("    // ---- the current page")) + "})();";

function openPage(store) {
    const body = new El("body");
    parseInto(body, pageHtml.slice(pageHtml.indexOf("<body>") + 6, pageHtml.indexOf("</body>")));
    const byId = id => { for (const e of body.walk()) if (e.id === id) return e; return null; };
    const page = {body, byId, sent: [], socket: null, blobs: [], docListeners: {}, timers: [], created: []};
    class FakeSocket {
        constructor(url) { this.url = url; this.readyState = 1; page.socket = this; }
        send(m) { page.sent.push(JSON.parse(m)); }
    }
    FakeSocket.OPEN = 1;
    const sandbox = {
        console, JSON, Object, Array, Math, Number, String, Map, Set, parseFloat, parseInt, isFinite, Infinity,
        document: {getElementById: byId, createElement: tag => { const e = new El(tag); page.created.push(e); return e; },
                   documentElement: body,
                   // markup a script adds at the end of the page (refine_ui.js's popup), parsed as the page's
                   body: Object.assign(body, {insertAdjacentHTML: (where, html) => parseInto(body, html)}),
                   querySelectorAll: sel => body.querySelectorAll(sel), activeElement: null,
                   addEventListener: (t, fn) => { (page.docListeners[t] = page.docListeners[t] || []).push(fn); }},
        getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
        window: {devicePixelRatio: 1},
        location: {host: "127.0.0.1:8765", pathname: "/sweeps"},
        WebSocket: FakeSocket,
        Option: function Option(text, value) {
            const o = new El("option", {value: String(value)});
            o.textContent = text;
            return o;
        },
        setTimeout: (fn, ms) => { page.timers.push(fn); return page.timers.length; },
        setInterval: () => 0,
        Event: class { constructor(t) { this.type = t; } },
        Blob: class { constructor(parts) { this.text = parts.join(""); page.blobs.push(this); } },
        URL: {createObjectURL: () => "blob:sweep", revokeObjectURL() {}},
        ResizeObserver: class { observe() {} },
        requestAnimationFrame: cb => { cb(); return 1; },
        localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }},
    };
    vm.createContext(sandbox);
    for (const [f, text] of scripts) vm.runInContext(text, sandbox, {filename: f});
    // The stand-in gateway never echoes the setup the page sends, which follow.js would hold back for 3 s
    // (race_audit.md, RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last;
    // a check of the hold stops the clock by setting __followNow.
    vm.runInContext("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();",
                    sandbox);
    vm.runInContext(statusPart, sandbox, {filename: "header.js, the status line"});
    page.deliver = m => page.socket.onmessage({data: JSON.stringify(m)});
    page.ev = expr => vm.runInContext(expr, sandbox);
    page.last = type => page.sent.filter(m => m.type === type).at(-1);
    page.set = (id, v) => {
        const e = byId(id);
        if (e.type === "checkbox") e.checked = v; else e.value = String(v);
        e.fire("change");
    };
    page.click = id => byId(id).fire("click");
    page.key = key => (page.docListeners.keydown || []).forEach(fn => fn({key, defaultPrevented: false}));
    return page;
}

// ---- the gateway's messages -----------------------------------------------------------------------------------------
const stream = (dir, ch) => ({slot: dir === "input" ? 0 : 1, direction: dir, device: dir === "input" ? "Line In" : "Line Out",
                              state: "running", rate: 48000, channels: ch, counters: {clipped_samples: 0}});
const state = over => Object.assign({type: "state", status: "running", level: "ok", engine: {pid: 1, heartbeat_ms: 100},
                                     input: stream("input", 2), output: stream("output", 2), calibration: null,
                                     filter: {active: false}, sweep: {running: false}}, over || {});
// The model of plan Section 33.2 at each level: B1 = g A - 3 c A^3 / 4, the third harmonic c A^3 / 4, noise in the band
// P_N = 7.49e-12 FS^2; a grid of two inner sweeps of level (100 Hz and 1 kHz), -60 to 0 dBFS in 2 dB steps.
const G = 0.5, C = 0.2, PN = 7.493e-12;
const db20 = x => 20 * Math.log10(x);
function point(index, outer, level, freq) {
    const a = 10 ** (level / 20), b1 = G * a - 0.75 * C * a ** 3, h3 = C * a ** 3 / 4;
    const thdn = 10 * Math.log10((h3 * h3 / 2 + PN) / (b1 * b1 / 2));
    return {index, outer, level_dbfs: level, freq_hz: freq, tones_hz: null, input_dbfs: db20(b1), gain_db: db20(b1 / a),
            phase_deg: 0.0, thdn_db: thdn, thdn_pct: 100 * 10 ** (thdn / 20), thd_db: db20(h3 / b1),
            thd_pct: 100 * h3 / b1, snr_db: 10 * Math.log10(b1 * b1 / 2 / PN), noise_dbfs: 10 * Math.log10(2 * PN),
            hd_dbc: [-130, db20(h3 / b1), -140, -150, null, null, null, null, null], imd_pct: null, d2_pct: null,
            d3_pct: null, ref_dbfs: level, clipped: false, stopped_by: null, frames: 24000};
}
const LEVELS = Array.from({length: 31}, (_, i) => -60 + 2 * i);
const FREQS = [100, 1000];
const points = FREQS.flatMap((f, j) => LEVELS.map((lv, i) => point(31 * j + i, j, lv, f)));
const reading = (outer, f) => ({outer, kind: "level", freq_hz: f, level_dbfs: null, steps: 31,
    small_signal_gain_db: -6.0232, compression_dbfs: -4.4273, compression_input_dbfs: -11.4505, thdn_target_pct: 1,
    thdn_target_dbfs: -10.13, least_thdn_db: -72.01, least_thdn_pct: 0.02508, least_thdn_dbfs: -28.0,
    least_thdn_hz: f, dynamic_range_db: 102.3, largest_unclipped_dbfs: 0.0, clipped_dbfs: null, stopped_by: null});
const settings = {levels: {start_dbfs: -60, stop_dbfs: 0, step_db: 2}, freqs: {start_hz: 100, stop_hz: 1000, per_decade: 1},
                  order: "levels_inner", stimulus: "tone", outputs: 1, response: 1, reference: 0, input: "raw",
                  settle_ms: 300, dwell_ms: 500, window: "periods", harmonics: 10, stops: {}, thdn_target_pct: 1,
                  levels_dbfs: LEVELS, freqs_hz: FREQS, band_hz: [20, 20000]};
const resultMsg = over => Object.assign({type: "sweep_result", run: 1, settings, sample_rate: 48000, phase: "complete",
                                         message: "Sweep complete.", total: 62, points,
                                         readings: [reading(0, 100), reading(1, 1000)]}, over || {});
// A stand-in for the state's calibration: output 1 with K = 1 V/FS, input 2 with K = 2 V/FS.
const CAL = {name: "bench", note: "", f_cal_hz: 1000, files: ["bench"], instruments: "",
             outputs: [{channel: 0, k_v_per_fs: 1.0, date: null}],
             inputs: [{channel: 0, k_v_per_fs: null, fs_spl_db: null, date: null, curve: null},
                      {channel: 1, k_v_per_fs: 2.0, fs_spl_db: null, date: null, curve: null}],
             compensation: {on: false, tolerance_db: 0.1, loaded: []}, volume_ok: true, volume_message: "", volume: {},
             devices: {}, message: "", reading: null};

// ---- checks ---------------------------------------------------------------------------------------------------------
const store = {};
const P = openPage(store);

console.log("the page");
const looked = [...sweepsJs.matchAll(/\$\("([\w-]+)"\)/g)].map(m => m[1]);
const missing = [...new Set(looked)].filter(id => !P.byId(id));
check(`every element the script looks up exists in sweeps.html (missing: ${missing.join(", ") || "none"})`,
      missing.length, 0, 0);
const links = P.body.querySelectorAll("nav.page-links a").map(a => a.attrs.href);
yes("the shared header: eleven links with /sweeps after /fra, Stop output, header.js last",
    links.length === 11 && links.indexOf("/sweeps") === links.indexOf("/fra") + 1 && !!P.body.querySelector(".stop-engine") &&
    pageHtml.indexOf("/static/header.js") > pageHtml.indexOf("/static/sweeps.js"));
yes("plot.js, units.js and fra_math.js load before sweeps.js",
    ["plot.js", "units.js", "fra_math.js", "sweeps.js"].map(f => pageHtml.indexOf(`/static/${f}`))
        .every((v, i, a) => v > 0 && (i === 0 || v > a[i - 1])));
const icons = P.body.querySelectorAll("button.info");
yes(`explanations behind information icons: ${icons.length}, each with its bubble (popover manual)`,
    icons.length >= 18 && icons.every(b => { const pop = P.byId(b.dataset.info); return pop && pop.attrs.popover === "manual" &&
                                                     pop.className.split(" ").includes("info-pop"); }));
yes("the dialog is not modal: sweeps.js never calls showModal, and the dialog floats",
    !/showModal/.test(sweepsJs) && P.byId("sw-plots-dialog").className === "floating");
yes("the level fields say peak: 'Start level, peak (dBFS)', 'Stop level, peak (dBFS)' (SWP-21)",
    pageHtml.includes('<label for="sw-lstart">Start level, peak (dBFS)</label>') &&
    pageHtml.includes('<label for="sw-lstop">Stop level, peak (dBFS)</label>'));
{
    // the setup's label column: the side column's 289 px of content (320 px less a 17 px scroll bar's room, the panel's
    // border and padding) less the field column and the 8 px gap, against "Start level, peak (dBFS)", 140 px in Segoe UI
    // Variable at 14 px (measured from the font's advances, which match the rendered 132.9 px of "Upper tone, start (Hz)"
    // within 0.1 px; other fonts differ by a few per cent)
    const col = /\.sweeps-main \.fra-settings \.form \{ grid-template-columns: 1fr (\d+)px; \}/.exec(pageHtml);
    const room = 289 - (col ? Number(col[1]) : 145) - 8;
    check(`the setup's label column (${room} px) holds "Start level, peak (dBFS)" on one line (px over)`,
          Math.max(0, 140 - room), 0, 0);
}
check("plots shown at first: received level, gain, THD+N", P.body.querySelectorAll("[data-quantity]")
    .filter(e => !e.hidden).length, 3, 0);

console.log("connecting and the setup");
P.socket.onopen();
const views = P.sent[0];
yes("on connecting it asks for the sweep view and no traces",
    views.type === "views" && views.sweep === true && !views.scope && !views.spectrum && !views.spectrogram);
P.deliver(state());
check("response input: one option per input", P.byId("sw-response").options.length, 2, 0);
check("reference input: None and one per input", P.byId("sw-reference").options.length, 3, 0);
check("output boxes: one per output", P.byId("sw-outputs").querySelectorAll("input").length, 2, 0);
yes("output 1 ticked at first", P.byId("sw-outputs").querySelectorAll("input")[0].checked &&
    !P.byId("sw-outputs").querySelectorAll("input")[1].checked);
yes("Run enabled with both streams running, Cancel not", !P.byId("sw-start").disabled && P.byId("sw-cancel").disabled);
yes(`the devices line ("${P.byId("sw-devices").textContent}")`, P.byId("sw-devices").textContent === "Line Out → Line In, 48000 Hz");
yes(`the steps line for -60 to 0 dBFS in 2 dB at one frequency ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 1 frequency: 31 steps, about 26 s");
yes("one frequency: no stop, per decade or order fields", P.byId("sw-fstop").hidden && P.byId("sw-fppd").hidden &&
    P.byId("sw-order").hidden);
// SWP-4: the rates' mismatch on the warning line, not appended to the device line
yes("SWP-4: the rates agree: the warning line empty", P.byId("sw-warning").textContent === "");
P.deliver(state({output: Object.assign(stream("output", 2), {rate: 44100})}));
yes(`SWP-4: rates that differ: the device line names the devices alone, not in the caution colour ` +
    `("${P.byId("sw-devices").textContent}")`, P.byId("sw-devices").textContent === "Line Out → Line In" &&
    !/status-/.test(P.byId("sw-devices").className));
yes(`SWP-4: the mismatch on the warning line ("${P.byId("sw-warning").textContent}"), its full text as its title`,
    P.byId("sw-warning").textContent === "Rates differ: output 44100 Hz, input 48000 Hz." &&
    P.byId("sw-warning").title === P.byId("sw-warning").textContent);
yes("SWP-4: and Run disabled", P.byId("sw-start").disabled);
P.deliver(state());
yes("SWP-4: the rates agree again: the warning line empty, kept in the layout, the device line with the rate",
    P.byId("sw-warning").textContent === "" && !P.byId("sw-warning").hidden &&
    P.byId("sw-devices").textContent === "Line Out → Line In, 48000 Hz" && !P.byId("sw-start").disabled);
P.set("sw-response", "1");
P.set("sw-reference", "0");
P.click("sw-start");
let s = P.last("sweep");
yes("Run sends the start: levels, one frequency, tone, outputs 1, response 2, reference 1, raw, periods, K 10",
    s && s.action === "start" && JSON.stringify(s.levels) === '{"start_dbfs":-60,"stop_dbfs":0,"step_db":2}' &&
    JSON.stringify(s.freqs) === '{"start_hz":1000}' && s.stimulus === "tone" && s.outputs === 1 && s.response === 1 &&
    s.reference === 0 && s.input === "raw" && s.window === "periods" && s.harmonics === 10 && s.settle_ms === 300 &&
    s.dwell_ms === 500 && s.thdn_target_pct === 1 && s.order === "levels_inner");
yes("  no stop rule but clipping: every limit null", Object.values(s.stops).every(v => v === null));
yes("while waiting for the reply: Run disabled", P.byId("sw-start").disabled);
P.deliver({type: "sweep_reply", action: "start", ok: false, message: "An FRA measurement is running.", run: null,
           total: null, warning: ""});
yes("a refusal shows in the error colour and Run is enabled again",
    P.byId("sw-message").textContent === "An FRA measurement is running." &&
    /status-error/.test(P.byId("sw-message").className) && !P.byId("sw-start").disabled);

P.set("sw-fmode", "range");
P.set("sw-fstart", "100");
P.set("sw-fstop", "10000");
P.set("sw-fppd", "1");
yes("a range of frequencies with several levels: stop, per decade and the order shown",
    !P.byId("sw-fstop").hidden && !P.byId("sw-fppd").hidden && !P.byId("sw-order").hidden);
yes(`  the steps line ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 78 s");
// each step dwells the longer of Dwell and 16 periods of its lowest tone (plan Section 90, Eqs. 338 and 339): from
// 10 Hz the first step takes 1.6 s, not 0.5 s, so 31 x (1.6 + 0.5 + 0.5 + 3 x 0.34) = 112.2 s
P.set("sw-fstart", "10");
P.set("sw-fstop", "1000");
yes(`  from 10 Hz the 10 Hz step dwells 16 periods, 1.6 s ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 1.9 min");
// SMPTE swept from 10 Hz: the 10 Hz step's lowest tone is the frequency swept, not the 60 Hz tone (with 60 Hz it
// would dwell 0.5 s, about 78 s in all)
P.set("sw-stimulus", "smpte");
P.set("sw-fstart", "10");
P.set("sw-fstop", "1000");
yes(`  SMPTE from 10 Hz: the 10 Hz step dwells 16 periods of 10 Hz ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 1.9 min");
P.set("sw-stimulus", "tone");
P.set("sw-fstart", "100");
P.set("sw-fstop", "10000");
P.set("sw-order", "freqs_inner");
P.set("sw-stop-thdn-on", true);
P.set("sw-stop-thdn", "-50");
P.set("sw-stop-w-on", true);
P.set("sw-stop-w", "0.5");
P.set("sw-stop-load", "8");
P.set("sw-input", "filtered");
P.set("sw-window", "hann");
P.click("sw-start");
s = P.last("sweep");
yes("the start of a grid: the frequency range, the order, the stops, filtered, Hann",
    JSON.stringify(s.freqs) === '{"start_hz":100,"stop_hz":10000,"per_decade":1}' && s.order === "freqs_inner" &&
    s.stops.thdn_db === -50 && s.stops.compression_db === null && s.stops.max_vrms === null && s.stops.max_w === 0.5 &&
    s.stops.load_ohm === 8 && s.input === "filtered" && s.window === "hann");
yes(`  the stop rules' summary ("${P.byId("sw-stops-sum").textContent}")`,
    P.byId("sw-stops-sum").textContent === "Stop rules: clipping, THD+N > -50 dB, 0.5 W into 8 Ω");
P.set("sw-stop-comp-on", true);
yes(`SWP-10: the compression rule in the summary with the hyphen-minus, no U+2212 ("${P.byId("sw-stops-sum").textContent}")`,
    P.byId("sw-stops-sum").textContent === "Stop rules: clipping, THD+N > -50 dB, gain -3 dB, 0.5 W into 8 Ω" &&
    !/\u2212/.test(P.byId("sw-stops-sum").textContent));
P.set("sw-stop-comp-on", false);
P.deliver({type: "sweep_reply", action: "start", ok: false, message: "x", run: null, total: null, warning: ""});
P.set("sw-stimulus", "smpte");
P.set("sw-fmode", "one");
P.set("sw-stimulus", "din");
yes(`DIN with one frequency: its upper tone, 8000 Hz, and the label ("${P.byId("sw-fstart-lab").textContent}")`,
    P.byId("sw-fstart").value === "8000" && P.byId("sw-fstart-lab").textContent === "Upper tone (Hz)");
P.set("sw-stimulus", "ccif");
yes(`CCIF: 19000 Hz, the lower tone ("${P.byId("sw-fstart-lab").textContent}")`,
    P.byId("sw-fstart").value === "19000" && P.byId("sw-fstart-lab").textContent === "Lower tone (Hz)");
P.set("sw-fmode", "range");
yes(`SWP-15: CCIF over a range: the short label ("${P.byId("sw-fstart-lab").textContent}")`,
    P.byId("sw-fstart-lab").textContent === "Lower tone, start (Hz)");
P.set("sw-stimulus", "din");
yes(`SWP-15: DIN over a range: the short label ("${P.byId("sw-fstart-lab").textContent}")`,
    P.byId("sw-fstart-lab").textContent === "Upper tone, start (Hz)");
P.set("sw-stimulus", "ccif");
P.set("sw-fmode", "one");
P.click("sw-start");
yes("its start names the stimulus ccif and the frequency", P.last("sweep").stimulus === "ccif" &&
    P.last("sweep").freqs.start_hz === 19000);
P.deliver({type: "sweep_reply", action: "start", ok: false, message: "x", run: null, total: null, warning: ""});
// no sweep started: a changed field still sends the setup to the gateway (plan Section 86.14), but no start goes out
const starts = () => P.sent.filter(m => m.type === "sweep" && m.action === "start").length;
const nSent = starts();
P.set("sw-lstart", "-10");
P.set("sw-lstop", "-20");
P.click("sw-start");
yes("a stop level below the start: said, nothing sent", starts() === nSent &&
    /status-error/.test(P.byId("sw-message").className));
P.set("sw-lstop", "0");
yes(`SWP-17: the stop level corrected: the field error goes ("${P.byId("sw-message").textContent}")`,
    P.byId("sw-message").textContent === "" && !/status-/.test(P.byId("sw-message").className));
P.set("sw-lstart", "-100");
P.set("sw-lstop", "0");
P.set("sw-lstep", "0.000005");
P.click("sw-start");
yes(`over 10^7 steps (the memory guard): said ("${P.byId("sw-message").textContent}"), nothing sent`,
    starts() === nSent && /at most 10000000/.test(P.byId("sw-message").textContent));
P.set("sw-lstep", "0.000009");
yes(`SWP-17: still over 10^7 steps: the error follows the fields ("${P.byId("sw-message").textContent}")`,
    P.byId("sw-message").textContent === "11111112 levels by 1 frequency make 11111112 steps; at most 10000000." &&
    /status-error/.test(P.byId("sw-message").className));
P.set("sw-lstep", "2");
yes("SWP-17: within 10^7 steps again: the error goes", P.byId("sw-message").textContent === "");
P.set("sw-reference", "1");
P.click("sw-start");
yes(`SWP-17: the same response and reference input: said ("${P.byId("sw-message").textContent}"), nothing sent`,
    starts() === nSent && P.byId("sw-message").textContent === "Choose different response and reference inputs.");
P.set("sw-reference", "0");
yes("SWP-17: another reference input chosen: the error goes", P.byId("sw-message").textContent === "");
P.set("sw-lstop", "-20");
P.click("sw-start");
P.deliver({type: "sweep_reply", action: "start", ok: false, message: "An FRA measurement is running.", run: null,
           total: null, warning: ""});
P.set("sw-lstop", "0");
yes("SWP-17: a refusal of the gateway's stays when a field changes (only the page's field errors go)",
    P.byId("sw-message").textContent === "An FRA measurement is running.");
P.set("sw-lstart", "-60");
P.set("sw-stimulus", "tone");
P.set("sw-stop-thdn-on", false);
P.set("sw-stop-w-on", false);
P.set("sw-input", "raw");

console.log("a sweep that runs");
P.set("sw-fmode", "range");
P.set("sw-fstart", "100");
P.set("sw-fstop", "1000");
P.set("sw-fppd", "1");
P.set("sw-order", "levels_inner");
P.click("sw-start");
P.deliver({type: "sweep_reply", action: "start", ok: true, message: "Sweep of 62 steps started.", run: 1, total: 62,
           warning: "Output 1 also plays Source 3: the response contains it."});
yes("started: Run disabled, Cancel enabled, the warning shown",
    P.byId("sw-start").disabled && !P.byId("sw-cancel").disabled && !P.byId("sw-warning").hidden);
yes("the plain 'Sweep of 62 steps started.' is not on the message line, kept empty (SWP-7)",
    P.byId("sw-message").textContent === "" && !P.byId("sw-message").hidden);
points.slice(0, 5).forEach((p, i) => P.deliver({type: "sweep_status", run: 1, phase: "measuring", done: i + 1,
                                                 total: 62, message: `Measured ${i + 1} steps.`, point: p}));
check("progress: steps done", P.byId("sw-progress").value, 5, 0);
yes(`SWP-23: Save CSV while the sweep runs says that it saves the points so far ("${P.byId("sw-export").title}")`,
    !P.byId("sw-export").disabled &&
    P.byId("sw-export").title === "Saves the points measured so far: the sweep is still running, and its readings come " +
    "when it ends.");
yes("'Measured 5 steps.' repeats the bar and is not shown (SWP-7)", P.byId("sw-message").textContent === "");
const lvlCtx = P.byId("sw-c-level").getContext();
lvlCtx.rec.strokes.length = 0;
P.ev("draw()");
yes("the received level is drawn from the points so far, one curve in the first colour",
    lvlCtx.rec.strokes.some(st => st.color === "--ch1" && st.segs === 4));
P.click("sw-cancel");
yes("Cancel sends the cancel", JSON.stringify(P.last("sweep")) === '{"type":"sweep","action":"cancel"}');
P.deliver({type: "sweep_reply", action: "cancel", ok: true, message: "Cancelling the sweep.", run: null, total: null,
           warning: ""});
yes("the plain 'Cancelling the sweep.' is not shown (SWP-7)", P.byId("sw-message").textContent === "");

console.log("a finished grid: two inner sweeps of level");
P.deliver({type: "sweep_status", run: 1, phase: "complete", done: 62, total: 62, message: "Sweep complete."});
yes("the plain 'Sweep complete.' is not shown (SWP-7)", P.byId("sw-message").textContent === "");
for (const id of ["sw-c-level", "sw-c-gain", "sw-c-thdn"]) P.byId(id).getContext().rec.strokes.length = 0;
P.deliver(resultMsg());
yes("done: Run enabled, Cancel disabled, Save CSV enabled",
    !P.byId("sw-start").disabled && P.byId("sw-cancel").disabled && !P.byId("sw-export").disabled);
yes("SWP-23: the sweep's result here: Save CSV's title no longer says partial", P.byId("sw-export").title === "");
for (const [id, name] of [["sw-c-level", "received level"], ["sw-c-gain", "gain"], ["sw-c-thdn", "THD+N"]]) {
    const st = P.byId(id).getContext().rec.strokes.filter(x => /^--ch/.test(x.color) && x.segs > 0);
    yes(`${name}: one curve per inner sweep, 30 segments each, in the first two colours`,
        st.length === 2 && st[0].color === "--ch1" && st[1].color === "--ch2" && st.every(x => x.segs === 30));
}
const keyText = P.byId("sw-key-chips").children.map(c => c.textContent);
yes(`the key names the inner sweeps by frequency (${keyText.join(", ")})`, keyText.join("|") === "100 Hz|1 kHz");
yes(`the result line, its words capitalised as labels (SWP-21; "${P.byId("sw-result-info").textContent}")`,
    P.byId("sw-result-info").textContent === "Sweep 1 · Tone · Input 2, reference 1 (Raw) · 62 of 62 steps measured · complete");
const lt = lvlCtx.rec.texts;
yes("the level plot's axes: dBFS across and up, ticks of the generator's level", lt.filter(t => t === "dBFS").length >= 2 &&
    lt.includes("-60") && lt.includes("0"));
const rd = P.byId("sw-readings").text;
yes("the readings: two blocks, by frequency", P.byId("sw-readings").querySelectorAll("div").length === 2 &&
    /100 Hz/.test(rd) && /1 kHz/.test(rd));
yes(`  with the compression point, the level at 1 % THD+N, the least THD+N and the dynamic range`,
    rd.includes("-4.43 dBFS") && rd.includes("-11.45 dBFS") && rd.includes("-10.13 dBFS") && rd.includes("-72.01 dB") &&
    rd.includes("102.30 dB") && rd.includes("0.0251 %"));
yes("  clipping named one way: 'Largest without clipping', no 'unclipped' or 'Clipped' (SWP-21)",
    rd.includes("Largest without clipping") && !/unclipped|Clipped/.test(rd));

console.log("the Plots dialog");
P.click("sw-plots-open");
const dlg = P.byId("sw-plots-dialog");
yes("Plots… opens the dialog, not modal", dlg.open && !dlg.modal);
P.key("Escape");
yes("Escape shuts it", !dlg.open);
P.click("sw-plots-open");
P.click("sw-plots-close");
yes("Close shuts it", !dlg.open);
P.set("sw-q-gain", false);
P.set("sw-q-harmonics", true);
P.set("sw-q-imd", true);
yes("unticking gain hides its plot; ticking harmonics and IMD shows theirs",
    P.byId("sw-p-gain").hidden && !P.byId("sw-p-harmonics").hidden && !P.byId("sw-p-imd").hidden);
yes("  the choice is kept across reloads (data-persist)", P.byId("sw-q-harmonics").dataset.persist !== undefined);
const hCtx = P.byId("sw-c-harmonics").getContext();
hCtx.rec.strokes.length = 0;
P.ev("draw()");
const hs = hCtx.rec.strokes.filter(x => /^--ch/.test(x.color) && x.segs > 0);
yes("harmonics 2 to 5: four dash patterns for each of the two curves (2nd, 3rd, 4th, 5th)",
    hs.length === 8 && new Set(hs.map(x => x.dash)).size === 4 && hs.filter(x => x.color === "--ch2").length === 4);
const iCtx = P.byId("sw-c-imd").getContext();
yes("intermodulation of a tone's sweep: no values, said", iCtx.rec.texts.includes("No values for this quantity"));

console.log("axes");
const xUnits = ctx => ctx.rec.texts;
P.set("sw-axis", "recv");
lvlCtx.rec.texts.length = 0;
lvlCtx.rec.strokes.length = 0;
P.ev("draw()");
yes("received level: drawn against itself, a line of 30 segments per curve",
    lvlCtx.rec.strokes.filter(x => x.segs === 30).length === 2);
P.set("sw-axis", "ref");
yes("reference level: the reference input's level", P.ev("axisOf(shown(), unitsOf(shown())).x(shown().points[0])") === -60);
P.set("sw-axis", "power");
lvlCtx.rec.texts.length = 0;
P.ev("draw()");
yes("power into a load without input 2's K: said on the plot",
    xUnits(lvlCtx).some(t => /^No K for input 2/.test(t)) && !P.byId("sw-load").hidden);
P.deliver(state({calibration: CAL}));
P.set("sw-load", "8");
lvlCtx.rec.texts.length = 0;
P.ev("draw()");
const pw = P.ev("axisOf(shown(), unitsOf(shown())).x(shown().points[30])");
const b1 = G - 0.75 * C;
check("with K = 2 V/FS, the power at 0 dBFS into 8 ohm, (K B1)^2 / (2 R) (W, plan Eq. 105)", pw, (2 * b1) ** 2 / 16,
      1e-12);
yes("  the axis in W, on a log scale", xUnits(lvlCtx).includes("W") && P.ev("axisOf(shown(), unitsOf(shown())).log"));
P.set("sw-axis", "freq");
const fres = resultMsg({run: 2, settings: Object.assign({}, settings, {order: "freqs_inner", levels_dbfs: [-20],
    freqs_hz: [100, 1000, 10000]}), points: [100, 1000, 10000].map((f, i) => point(i, 0, -20, f)),
    readings: [Object.assign(reading(0, 1000), {kind: "frequency", level_dbfs: -20, freq_hz: null})], total: 3});
lvlCtx.rec.texts.length = 0;
P.deliver(fres);
yes("a sweep of frequency against frequency: Hz on a log axis, ticks 100 to 10k",
    xUnits(lvlCtx).includes("Hz") && xUnits(lvlCtx).includes("1k") && xUnits(lvlCtx).includes("10k"));
yes(`  its key names the level ("${P.byId("sw-key-chips").children.map(c => c.textContent).join()}")`,
    P.byId("sw-key-chips").children[0].textContent === "-20.0 dBFS");
yes("  its readings give the least THD+N at a frequency, no compression row",
    /Least THD\+N/.test(P.byId("sw-readings").text) && !/compression/.test(P.byId("sw-readings").text));
P.deliver(resultMsg({run: 3}));
P.set("sw-axis", "gen");

console.log("units");
P.set("sw-units", "dbu");
lvlCtx.rec.texts.length = 0;
P.ev("draw()");
const DBU = -20 * Math.log10(Math.sqrt(0.6));
const offOut = 20 * Math.log10(1.0 / Math.SQRT2) + DBU, offIn = 20 * Math.log10(2.0 / Math.SQRT2) + DBU;
yes("dBu: the generator's axis and the received level in dBu", xUnits(lvlCtx).filter(t => t === "dBu").length >= 2);
const u = P.ev("unitsOf(shown())");
check("  the generator's offset, output 1's K = 1 V/FS (dB)", u.output.db, offOut, 1e-9);
check("  the received level's offset, input 2's K = 2 V/FS (dB)", u.input.db, offIn, 1e-9);
check("  the gain in V/V: + 20 log10(2 / 1) (dB)", u.gain.db, 20 * Math.log10(2), 1e-9);
yes("  the readings in dBu: the compression point at the generator and the input",
    P.byId("sw-readings").text.includes(`${(-4.4273 + offOut).toFixed(2)} dBu`) &&
    P.byId("sw-readings").text.includes(`${(-11.4505 + offIn).toFixed(2)} dBu`));

console.log("the CSV");
P.click("sw-export");
const csvParts = csvSplit(P.blobs.at(-1).text), csv = csvParts.rest;
check("Save CSV: the time lines, written (interfaces.md, Section 37) (1 = yes)", timeLinesOk(csvParts.time, false), 1, 0);
yes("Save CSV: the points' heading with the harmonics 2 to 10 and the dBu columns and the calibration",
    csv[0].startsWith("index,outer,level_dbfs,freq_hz,tone_low_hz,tone_high_hz,input_dbfs,gain_db,phase_deg,thdn_db") &&
    csv[0].includes("hd2_dbc") && csv[0].includes("hd10_dbc") && csv[0].includes("level_dbu") &&
    csv[0].includes("input_dbu") && csv[0].includes("gain_db_re_1_v_per_v") && csv[0].endsWith(",calibration"));
check("  one row per point, a blank line, the readings' heading and a row per inner sweep", csv.length,
      1 + 62 + 1 + 1 + 2 + 1, 0);
yes("  the readings' heading", csv[64].startsWith("outer,kind,freq_hz,level_dbfs,steps,small_signal_gain_db,compression_dbfs"));
const cols = csv[0].split(","), row = csv[31].split(",");
check("  a row's level_dbu: level_dbfs + the output's offset (dBu)", Number(row[cols.indexOf("level_dbu")]),
      Number(row[cols.indexOf("level_dbfs")]) + offOut, 1e-9);
const link = P.created.filter(e => e.tagName === "A").at(-1);
yes(`  downloaded as ${link && link.download}`, link && link.download === "sweep-run-3.csv" && link.clicked === 1);
P.set("sw-units", "fs");

console.log("the cursor");
P.byId("sw-c-level").fire("pointermove", {offsetX: 400, offsetY: 100});
yes(`SWP-16: the point under the pointer in the plot's head, without the curve's name ` +
    `("${P.byId("sw-p-level-cursor").textContent}")`,
    /^-?\d+\.\d dBFS, (100\.0 Hz|1000\.0 Hz): -?\d+\.\d\d dBFS$/.test(P.byId("sw-p-level-cursor").textContent));
yes("SWP-16: the readout's full text is its title", P.byId("sw-p-level-cursor").title ===
    P.byId("sw-p-level-cursor").textContent);
P.byId("sw-c-level").fire("pointerleave");
yes("and gone when it leaves", P.byId("sw-p-level-cursor").textContent === "");

// ---- SWP-19, SWP-18, SWP-9: the settings held while a sweep runs, one count, the key built once -------------------
console.log("a sweep with a stop rule (ui_audit.md, SWP-19, SWP-18, SWP-9)");
const stopInputs = () => P.byId("sw-stops-box").querySelectorAll("input");
yes("SWP-19: before a sweep: the stop rules and Units can be changed",
    stopInputs().length === 9 && stopInputs().every(e => !e.disabled) && !P.byId("sw-units").disabled);
P.click("sw-start");
P.deliver({type: "sweep_reply", action: "start", ok: true, message: "Sweep of 62 steps started.", run: 10, total: 62,
           warning: ""});
yes("SWP-19: while it runs: every stop rule's box and field and the Units list are held",
    stopInputs().every(e => e.disabled) && P.byId("sw-units").disabled);
const chips = () => P.byId("sw-key-chips").children;
const firstChip = chips()[0];
yes(`SWP-9: the key holds every inner sweep of the settings from the start, before any point (${chips().length} chips)`,
    chips().length === 2 && chips().map(c => c.textContent).join("|") === "100 Hz|1 kHz");
// inner sweep 1 (100 Hz) ends by the THD+N rule at its 20th step; the gateway passes its other 11 steps without a
// status (done counts the steps passed, sweeper.cpp), and inner sweep 2 (1 kHz) runs on
const stopped = points.slice(0, 20).map((p, i) => (i === 19 ? Object.assign({}, p, {stopped_by: "thdn"}) : p));
stopped.forEach((p, i) => P.deliver({type: "sweep_status", run: 10, phase: "measuring", done: i + 1, total: 62,
                                     message: "", point: p}));
P.deliver({type: "sweep_status", run: 10, phase: "measuring", done: 32, total: 62, message: "", point: points[31]});
const info = () => P.byId("sw-result-info").textContent;
yes(`SWP-18: while it runs, one count with the progress bar ("${info()}"; bar ${P.byId("sw-progress").value} of ` +
    `${P.byId("sw-progress").max})`,
    / · 21 of 62 steps measured, 11 skipped by stop rules$/.test(info()) && Number(P.byId("sw-progress").value) === 32 &&
    Number(P.byId("sw-progress").max) === 62);
yes("SWP-18: the counts in fixed-width boxes as wide as the total's digits (3 boxes of 2 characters)",
    (P.byId("sw-result-info").innerHTML.match(/class="fw" style="width:2ch"/g) || []).length === 3);
P.byId("sw-c-level").fire("pointermove", {offsetX: 400, offsetY: 100});
yes("SWP-9: the key is not built again as points come or the pointer moves (the same chips)", chips()[0] === firstChip);
P.byId("sw-c-level").fire("pointerleave");
P.deliver({type: "sweep_status", run: 10, phase: "complete", done: 62, total: 62, message: "Sweep complete."});
const done = stopped.concat(points.slice(31));
P.deliver(resultMsg({run: 10, points: done}));
yes(`SWP-18: complete, one count with the full bar ("${info()}")`,
    / · 51 of 62 steps measured, 11 skipped by stop rules · complete$/.test(info()) &&
    Number(P.byId("sw-progress").value) === 62);
yes("SWP-19: after the sweep: the stop rules and Units can be changed again",
    stopInputs().every(e => !e.disabled) && !P.byId("sw-units").disabled);
// a received level that falls at the last step of inner sweep 2: on the received level's axis that step is not
// drawn, and the note says so in its own slot beside the chips
const fell = done.map((p, i) => (i === done.length - 1 ? Object.assign({}, p, {input_dbfs: -100}) : p));
P.deliver(resultMsg({run: 11, points: fell}));
const chipsBefore = chips().slice();
P.set("sw-axis", "recv");
const note = P.byId("sw-key-note");
yes(`SWP-9: the note of the steps not drawn in its own slot ("${note.textContent}"), its full text as its title`,
    note.textContent === "1 step not drawn: the axis did not rise" && note.title === note.textContent);
yes("SWP-9: the chips stay as they were when the note comes", chips().length === 2 &&
    chips().every((c, i) => c === chipsBefore[i]));
P.set("sw-axis", "gen");
yes("SWP-9: the note's slot empty again, kept in the key", note.textContent === "" && note.parentNode === P.byId("sw-keys"));

console.log("a page that opens during a sweep");
const Q = openPage({});
Q.socket.onopen();
Q.deliver(state({sweep: {running: true, run: 4, phase: "measuring", done: 7, total: 62, slot: "tone0"}}));
yes("the state of a running sweep: Run disabled, Cancel enabled", Q.byId("sw-start").disabled &&
    !Q.byId("sw-cancel").disabled);
Q.deliver(resultMsg({run: 4, phase: "measuring", points: points.slice(0, 7), readings: []}));
check("the result so far is drawn: points", Q.ev("shown().points.length"), 7, 0);
yes("the readings wait for the end", /When the sweep ends/.test(Q.byId("sw-readings").text));

console.log("the state says whether a sweep runs (ui_audit.md, SWP-2)");
// The sweep ended and the page did not hear its last status: the state's sweep says it no longer runs.
Q.deliver(state({sweep: {running: false, run: 4, phase: "complete", done: 62, total: 62, slot: null}}));
yes("a sweep that ended without its last status reaching the page: Run enabled, Cancel disabled",
    !Q.byId("sw-start").disabled && Q.byId("sw-cancel").disabled);
check("  the progress follows the state: steps done", Q.byId("sw-progress").value, 62, 0);
// The gateway restarts during a sweep: its sweeper counts runs from 0 again (sweeper.cpp, sweep_init).
const R = openPage({});
R.socket.onopen();
R.deliver(state({sweep: {running: true, run: 4, phase: "measuring", done: 7, total: 62, slot: "tone0"}}));
R.deliver(resultMsg({run: 3}));  // the result of the sweep before, on show
R.socket.onclose();               // the gateway stops
R.timers.at(-1)();                // the page connects again
R.socket.onopen();
R.deliver(state({sweep: {running: false, run: 0, phase: "idle", done: 0, total: 0, slot: null}}));
yes("after a gateway restart (run 0, nothing runs): Run enabled, Cancel disabled",
    !R.byId("sw-start").disabled && R.byId("sw-cancel").disabled);
check("  the earlier gateway's result stays on show: its run", R.ev("shown().run"), 3, 0);
R.deliver(state({sweep: {running: true, run: 1, phase: "measuring", done: 0, total: 62, slot: "tone0"}}));
yes("the new gateway's sweep 1 runs: Run disabled, Cancel enabled", R.byId("sw-start").disabled &&
    !R.byId("sw-cancel").disabled);
R.deliver({type: "sweep_status", run: 1, phase: "measuring", done: 1, total: 62, message: "Measuring step 1.", point: points[0]});
check("  its status is taken, not dropped as older than run 4: steps done", R.byId("sw-progress").value, 1, 0);
check("  its points are drawn: the run shown", R.ev("shown().run"), 1, 0);
// A state message mid-sweep while the earlier gateway's result (run 3, earlier=true) is still held must not
// re-trigger the restart branch and wipe status.message or live.
R.deliver(state({sweep: {running: true, run: 1, phase: "measuring", done: 1, total: 62, slot: "tone0"}}));
check("  a later state mid-sweep keeps live points (not re-reset by earlier run 3)", R.ev("shown().run"), 1, 0);
check("  and keeps the sweep's status message (1 = kept)", R.ev('status.message === "Measuring step 1."') ? 1 : 0, 1, 0);
R.deliver({type: "sweep_status", run: 1, phase: "complete", done: 62, total: 62, message: "Sweep complete."});
R.deliver(resultMsg({run: 1}));
check("  its result replaces the earlier gateway's run 3: the run shown", R.ev("shown().run"), 1, 0);
yes("  and once it ends: Run enabled, Cancel disabled", !R.byId("sw-start").disabled && R.byId("sw-cancel").disabled);

// SWP-22: Run disabled when input and output sample rates differ.
R.deliver(state({input: {state: "running", device: "In", rate: 48000, channels: 2},
                 output: {state: "running", device: "Out", rate: 44100, channels: 2}}));
yes("SWP-22: differing sample rates disable Run", R.byId("sw-start").disabled);

// SWP-23: restored "filtered" input resets to "raw" when no input filter is active.
R.byId("sw-input").value = "filtered";
R.deliver(state({filter: {active: false}}));
yes("SWP-23: disabled filtered option resets input select to raw", R.byId("sw-input").value === "raw");

// SWP-17: #sw-warning clears once the sweep leaves measuring.
R.deliver({type: "sweep_reply", action: "start", ok: true, run: 2, total: 10, message: "Started.",
           warning: "Output 1 also plays Source 3: the response contains it."});
yes("SWP-17: warning shown while measuring", !R.byId("sw-warning").hidden && R.byId("sw-warning").text !== "");
R.deliver({type: "sweep_status", run: 2, phase: "complete", done: 10, total: 10, message: "Sweep complete."});
yes("SWP-17: warning cleared when sweep completes, its two lines kept",
    !R.byId("sw-warning").hidden && R.byId("sw-warning").text === "");
yes("SWP-6: the warning line reserves two lines in the markup (msg-line-2)",
    /id="sw-warning" class="[^"]*\bmsg-line-2\b/.test(fs.readFileSync(path.join(WEB, "sweeps.html"), "utf8")));

// The header's status line (interfaces.md, Section 8.3; ui_audit.md, SWP-1): the gateway's warnings and errors only,
// "sweeping" while the gateway's sweeper runs (state.sweep.running), not whenever the input stream runs.
console.log("the plots' own short texts (ui_audit.md, SWP-12)");
const E = openPage({});
E.socket.onopen();
E.deliver(state());
const eTexts = () => E.byId("sw-c-level").getContext().rec.texts;
yes(`SWP-12: no sweep yet: the plot says "No points" ("${eTexts().filter(t => /^No /.test(t)).join("|")}")`,
    eTexts().includes("No points") && !eTexts().some(t => /sweep yet/.test(t)));
eTexts().length = 0;
E.deliver(resultMsg({run: 1, phase: "failed", message: "The stimulus was refused at -60 dBFS, 1000 Hz: refused.",
                     points: [], readings: []}));
yes("SWP-12: a failed sweep without points: the plot says \"No points\", not the gateway's message",
    eTexts().includes("No points") && !eTexts().some(t => /refused/.test(t)));
const stub = "({measureText: t => ({width: 7 * t.length})})";
const textIs = (name, value, reference) => yes(`${name} ("${value}")`, value === reference);
textIs("SWP-12: a text wider than the plot is cut to fit, by the canvas's measure",
          E.ev(`fitSweepText(${stub}, "abcdefghij", 50)`), "abcdef…");
textIs("SWP-12: a text that fits stays whole", E.ev(`fitSweepText(${stub}, "No points", 63)`), "No points");

console.log("the header's status line");
const S = openPage({});
const line = S.byId("status");
yes(`before the first state: the page's first text stays ("${line.textContent}")`,
    line.textContent === "connecting to the gateway");
S.socket.onopen();
yes("connected, no state yet: still connecting", line.textContent === "connecting to the gateway");
yes("SWP-4: no state yet: the device line empty (the header says it connects)", S.byId("sw-devices").textContent === "");
S.deliver(state({}));
yes("the input stream runs, no sweep: the status is empty (not 'running')",
    line.textContent === "" && line.className === "");
const runningSweep = {running: true, run: 2, phase: "measuring", done: 3, total: 62, slot: "tone0"};
S.deliver(state({sweep: runningSweep}));
yes(`a sweep runs: "${line.textContent}", in the accent colour`,
    line.textContent === "sweeping" && line.className === "accent-text");
S.deliver(state({sweep: runningSweep, status: "running, with breaks in the input", level: "warning",
                 status_detail: "1 gap event"}));
yes(`and the input has breaks: "${line.textContent}", in the caution colour, the counts in the title`,
    line.textContent === "sweeping · running, with breaks in the input" && line.className === "status-warning" &&
    line.title === "sweeping · running, with breaks in the input (1 gap event)");
S.deliver(state({sweep: {running: false, run: 2, phase: "complete", done: 62, total: 62, slot: null}}));
yes("the sweep ended, all well: empty", line.textContent === "" && line.className === "");
S.deliver(state({fra_phase: "measuring", tone: {on: true}}));
yes("an FRA run or a tone elsewhere: nothing here", line.textContent === "");
S.socket.readyState = 3;
S.socket.onclose();
yes(`the connection lost: "${line.textContent}", in the error colour`,
    line.textContent === "the gateway is not reachable; retrying" && line.className === "status-error");
yes(`SWP-4: the connection lost: the device line does not repeat it ("${S.byId("sw-devices").textContent}")`,
    S.byId("sw-devices").textContent === "");

// ---- the page message and the sweep's ends (interfaces.md, Section 8.3; ui_audit.md, decision 4, SWP-7) -------------
// The Sweeps page keeps no reply in the state; it takes its connection's number like every page, and its message line
// says only refusals, failures and warnings: a stop rule or Stop output that ended the sweep, a stimulus not put back.
console.log("the page message and the sweep's ends");
{
    const T = openPage({});
    T.socket.onopen();
    T.deliver({type: "page", id: 8});
    check("the page message is taken: this page is connection 8", T.ev("ScmReplies.page"), 8, 0);
    const end = (phase, message) => {
        T.deliver({type: "sweep_status", run: 1, phase, done: 10, total: 10, message});
        return {text: T.byId("sw-message").textContent, cls: T.byId("sw-message").className};
    };
    const STOP = "Sweep complete: stopped by THD+N at -12 dBFS, 1000 Hz.";
    let e = end("complete", STOP);
    yes("a sweep a stop rule ended: said, in the caution colour", e.text === STOP && /status-warning/.test(e.cls));
    e = end("cancelled", "Stopped by Stop output.");
    yes("a sweep Stop output ended: said, in the caution colour", e.text === "Stopped by Stop output." &&
        /status-warning/.test(e.cls));
    e = end("cancelled", "Sweep cancelled.");
    yes("the end of a cancelled sweep 'Sweep cancelled.': said, without a colour, as the FRA page's end",
        e.text === "Sweep cancelled." && !/status-/.test(e.cls));
    const BACK = "Sweep cancelled. The stimulus's settings could not be put back: refused: no output stream.";
    e = end("cancelled", BACK);
    yes("a stimulus whose settings could not be put back: in the error colour", e.text === BACK && /status-error/.test(e.cls));
    e = end("failed", "The engine went away.");
    yes("a failed sweep: in the error colour", e.text === "The engine went away." && /status-error/.test(e.cls));
    T.deliver({type: "sweep_reply", action: "cancel", ok: false, message: "No sweep is running.", run: null, total: null,
               warning: ""});
    yes("a refused Cancel: in the error colour", T.byId("sw-message").textContent === "No sweep is running." &&
        /status-error/.test(T.byId("sw-message").className));
    yes("sweeps.js no longer says 'Starting the sweep…' on Run (SWP-7)", !/say\("Starting the sweep/.test(sweepsJs));
}

console.log("the setup kept by the gateway (plan Section 86.14)");
{
    // a fresh page whose gateway holds no setup yet sends its own, kept in the browser
    const store2 = {"scm-ui:/sweeps:sw-lstart": "-40", "scm-ui:/sweeps:outputs": "3"};
    const T = openPage(store2);
    T.set("sw-lstart", "-40");  // as header.js restores it from the browser's storage
    T.socket.onopen();
    T.deliver(state({sweep_settings: null}));
    const seed = T.sent.filter(m => m.type === "sweep" && m.action === "settings").at(-1);
    yes("a gateway with no setup: the page sends its own (start level -40, outputs 1 and 2)",
        seed && seed.settings.levels.start_dbfs === -40 && seed.settings.outputs === 3 &&
        seed.settings.response === 0 && seed.settings.reference === null);
    // a setup the gateway holds comes into the fields, Response and Reference included, and into the browser's copy
    const kept = {stimulus: "tone", outputs: 2, response: 1, reference: 0, input: "raw",
                  levels: {start_dbfs: -30, stop_dbfs: -6, step_db: 3}, freqs: {mode: "range", start_hz: 50,
                  stop_hz: 5000, per_decade: 5}, order: "freqs_inner", settle_ms: 200, dwell_ms: 400, window: "hann",
                  harmonics: 7, thdn_target_pct: 0.5, stops: {thdn_db: {on: true, value: -30}, compression_db:
                  {on: false, value: 2}, max_vrms: {on: false, value: 1}, max_w: {on: false, value: 0.1}, load_ohm: 16}};
    const n0 = T.sent.length;
    T.deliver(state({sweep_settings: kept}));
    yes("the fields follow the gateway's setup: levels, frequencies, order, window, harmonics",
        T.byId("sw-lstart").value === "-30" && T.byId("sw-lstop").value === "-6" && T.byId("sw-fmode").value === "range" &&
        T.byId("sw-fstop").value === "5000" && T.byId("sw-order").value === "freqs_inner" &&
        T.byId("sw-window").value === "hann" && T.byId("sw-harmonics").value === "7");
    yes("  Response 2 and Reference 1, kept by the gateway", T.byId("sw-response").value === "1" &&
        T.byId("sw-reference").value === "0");
    yes("  the THD+N rule on at -30 dB, the load 16 ohm", T.byId("sw-stop-thdn-on").checked === true &&
        T.byId("sw-stop-thdn").value === "-30" && T.byId("sw-stop-load").value === "16");
    yes("  the outputs: output 2 only, and the browser's copy follows (start level -30, outputs 2)",
        store2["scm-ui:/sweeps:outputs"] === "2" && store2["scm-ui:/sweeps:sw-lstart"] === "-30");
    yes("  following sends nothing back", T.sent.length === n0);
    T.set("sw-dwell", "650");
    const after = T.last("sweep");
    yes("a changed field sends that field alone (dwell 650 ms and nothing else)",
        after && after.action === "settings" && after.settings.dwell_ms === 650 &&
        Object.keys(after.settings).length === 1);
    // RACE-13 (race_audit.md): a Settle typed with the focus while a state comes is sent when the field is left
    const keptR = Object.assign({}, kept, {dwell_ms: 650});
    T.deliver(state({sweep_settings: keptR}));
    T.ev("document.activeElement = document.getElementById('sw-settle')");
    T.byId("sw-settle").value = "300";
    T.deliver(state({sweep_settings: keptR}));  // a state while the value is being typed
    T.ev("document.activeElement = null");
    let n = T.sent.length;
    T.byId("sw-settle").fire("change");
    let sent = T.sent.slice(n).filter(m => m.type === "sweep" && m.action === "settings");
    yes("RACE-13: a Settle typed while a state comes is sent when the field is left (300 ms, alone)",
        sent.length === 1 && sent[0].settings.settle_ms === 300 && Object.keys(sent[0].settings).length === 1);
    T.deliver(state({sweep_settings: Object.assign({}, keptR, {settle_ms: 300})}));
    yes("  and stays once the gateway holds it (300 ms)", T.byId("sw-settle").value === "300");
    // RACE-14: a state built before the gateway read a change does not put the old value back
    T.ev("globalThis.__followNow = 1000");
    T.set("sw-settle", "350");
    T.deliver(state({sweep_settings: Object.assign({}, keptR, {settle_ms: 300})}));  // built before it read 350
    yes("RACE-14: a stale state leaves a Settle just sent in the field (350 ms)", T.byId("sw-settle").value === "350");
    n = T.sent.length;
    T.set("sw-dwell", "700");
    sent = T.sent.slice(n).filter(m => m.type === "sweep" && m.action === "settings");
    yes("  the next change sends only its own field (dwell 700 ms, no Settle)",
        sent.length === 1 && sent[0].settings.dwell_ms === 700 && !("settle_ms" in sent[0].settings));
    T.ev("delete globalThis.__followNow");
}

console.log("the delay shared with the FRA page (framework_plan.md, Section 89.7)");
{
    const T = openPage({});
    T.socket.onopen();
    T.deliver(state({sweep_settings: null, fra_settings: {align_s: 2.5}}));
    const none = "No delay kept: a sweep without a reference input aligns first.";
    yes("the Align time follows the FRA's setting (2.5 s)", T.byId("sw-align").value === "2.5");
    yes("  in a form of its own, so that Run does not check it", T.byId("sw-align").getAttribute("form") === "sw-align-form");
    yes("no delay kept yet: the line says so", T.byId("sw-align-text").textContent === none);
    yes("  Align delay enabled with both streams, x disabled",
        !T.byId("sw-align-run").disabled && T.byId("sw-align-forget").disabled);
    T.set("sw-align", "3");
    const kept = T.last("fra");
    yes("a changed Align time goes to the FRA's settings (align_s 3)",
        kept && kept.action === "settings" && kept.settings.align_s === 3);
    // levels -60 to -1 dBFS in 2 dB steps: the highest played is -60 + 29 x 2 = -2 dBFS
    T.set("sw-lstart", "-60");
    T.set("sw-lstop", "-1");
    T.set("sw-lstep", "2");
    T.click("sw-align-run");
    const a = T.last("fra");
    yes("Align delay: sent with the time, the sweep's highest level (-2 dBFS), its outputs and response input",
        a && a.action === "align" && a.seconds === 3 && a.dbfs === -2 && a.outputs === 1 && a.response === 0 &&
        a.filtered === false);
    yes("  and disabled while the reply is awaited", T.byId("sw-align-run").disabled);
    T.deliver({type: "fra_reply", action: "align", ok: true, run: 7, total: 0, message: "Aligning output and input.",
               warning: ""});
    yes("the reply: the message line says it aligns", T.byId("sw-message").textContent === "Aligning output and input.");
    T.deliver(state({sweep_settings: null, fra_phase: "aligning"}));
    yes("  while the FRA aligns, Align delay disabled", T.byId("sw-align-run").disabled);
    T.deliver({type: "fra_status", run: 6, kind: "align", phase: "complete", done: 1, total: 0,
               message: "Delay aligned."});
    yes("another page's alignment does not write this page's line",
        T.byId("sw-message").textContent === "Aligning output and input.");
    T.deliver({type: "fra_status", run: 7, kind: "align", phase: "failed", done: 0, total: 0,
               message: "No alignment signal found."});
    yes("this page's alignment failing: said in the error colour",
        T.byId("sw-message").textContent === "No alignment signal found." &&
        /status-error/.test(T.byId("sw-message").className));
    T.deliver({type: "fra_status", run: 7, kind: "align", phase: "complete", done: 1, total: 0,
               message: "Delay aligned."});
    yes("this page's alignment done: 'Delay aligned.' without a colour",
        T.byId("sw-message").textContent === "Delay aligned." && !/status-/.test(T.byId("sw-message").className));
    T.deliver(state({sweep_settings: null, fra_phase: "complete"}));
    T.deliver({type: "fra_align", have: true, frames: 5137.25, ms: 107.0260417, quality: 0.987, at: 1765965600,
               output: 0, response: 0, filtered: false, by: "align", seconds: 3});
    const t = T.ev("new Date(1765965600 * 1000).toLocaleTimeString()");
    yes("the line: the delay in ms and in samples, its quality and when",
        T.byId("sw-align-text").textContent === `Delay kept: 107.026 ms (5137.25 frames), quality 0.987, ${t}`);
    yes("  its title says it is shared with the FRA page", /shared with the FRA page\.$/.test(T.byId("sw-align-text").title));
    yes("  x enabled", !T.byId("sw-align-forget").disabled);
    T.click("sw-align-forget");
    yes("x: sends forget", T.last("fra")?.action === "forget");
    T.deliver({type: "fra_reply", action: "forget", ok: true, run: null, total: null, message: "delay forgotten",
               warning: ""});
    T.deliver({type: "fra_align", have: false});
    yes("forgotten: the line says none, x disabled",
        T.byId("sw-align-text").textContent === none && T.byId("sw-align-forget").disabled);
    T.deliver({type: "fra_reply", action: "align", ok: false, run: null, total: null,
               message: "A sweep is running on the Sweeps page: cancel it first.", warning: ""});
    yes("a refused Align delay: in the error colour", /status-error/.test(T.byId("sw-message").className));
}

// ---- the automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 26.3) ----------------------
// The tick box and its gear in the setup, the popup beside the page (not modal; Close and Escape shut it), its settings
// in the kept form and the start message, the gateway's form into the popup; a result with a step added: the curve and
// the CSV in the order of the inner variable, and the result line counting the steps added beside the list's.
{
    const R = openPage({});
    R.deliver(state());
    const dlg = R.byId("sw-refine-dialog");
    yes("refinement: the tick box and the gear in the setup, the popup built floating beside the page",
        !!R.byId("sw-refine") && !!R.byId("sw-refine-gear") && !!dlg && dlg.className.split(" ").includes("floating"));
    R.click("sw-refine-gear");
    yes("  the gear opens the popup, not modal", dlg.open && !dlg.modal);
    R.key("Escape");
    yes("  Escape shuts it", !dlg.open);
    R.click("sw-refine-gear");
    R.click("sw-refine-close");
    yes("  Close shuts it", !dlg.open);
    const icons = dlg.querySelectorAll("button.info");
    yes(`  its settings explained behind information icons (${icons.length})`,
        icons.length >= 5 && icons.every(b => R.byId(b.dataset.info)?.attrs.popover === "manual"));
    R.set("sw-refine", true);
    R.set("sw-refine-threshold", "3");
    const kept = R.sent.filter(m => m.type === "sweep" && m.action === "settings").at(-1)?.settings;
    yes("  the tick box and a threshold of 3 dB go to the gateway's form",
        kept?.refine?.on === true && kept.refine.threshold_db === 3);
    R.set("sw-refine-quantity", "thdn");
    yes("  the phase step off while neither the phase test nor the phase is chosen", R.byId("sw-refine-phase-deg").disabled);
    R.set("sw-refine-phase", true);
    yes("  and on with the phase test", !R.byId("sw-refine-phase-deg").disabled);
    R.set("sw-refine-phase", false);
    R.click("sw-start");
    const m = R.sent.filter(x => x.type === "sweep" && x.action === "start").at(-1);
    yes("  the start message carries the rule's settings: on, 3 dB, 1/200, k 3, a cap of 200, THD+N, the phase and " +
        "trend tests off, 30 degrees",
        m?.refine?.on === true && m.refine.threshold_db === 3 && m.refine.finest === 200 && m.refine.k === 3 &&
        m.refine.cap === 200 && m.refine.quantity === "thdn" && m.refine.phase === false && m.refine.trend === false &&
        m.refine.phase_deg === 30);
    R.deliver({type: "sweep_reply", action: "start", ok: false, message: "x", run: null, total: null, warning: ""});
    R.deliver(state({sweep_settings: {refine: {on: false, threshold_db: 1, finest: 1000, k: 2, cap: 50, phase: true,
                                               phase_deg: 45, trend: true, quantity: "gain"}}}));
    yes("  the gateway's form into the box and the popup",
        !R.byId("sw-refine").checked && R.byId("sw-refine-threshold").value === "1" &&
        R.byId("sw-refine-finest").value === "1000" && R.byId("sw-refine-k").value === "2" &&
        R.byId("sw-refine-cap").value === "50" && R.byId("sw-refine-phase").checked &&
        R.byId("sw-refine-phase-deg").value === "45" && R.byId("sw-refine-trend").checked &&
        R.byId("sw-refine-quantity").value === "gain");
    // a sweep of frequency, three steps of the list (indexes 0 to 2) and one added at 316 Hz (index 3), measured after
    // the 1 kHz step that showed the change
    const fset = Object.assign({}, settings, {order: "freqs_inner", levels_dbfs: [-20], freqs_hz: [100, 1000, 10000],
                                              refine: {on: true, cap: 200}});
    const fp = [point(0, 0, -20, 100), point(1, 0, -20, 1000), point(3, 0, -20, 316.2), point(2, 0, -20, 10000)];
    R.deliver(resultMsg({run: 9, settings: fset, total: 3, added: 1, points: fp, readings: []}));
    const line = R.byId("sw-result-info").textContent;
    yes(`  the result line: the list's 3 of 3 steps measured and 1 added ("${line}")`,
        /3 of\s*3 steps measured,\s*1 added/.test(line.replace(/\u2007/g, " ")));
    R.click("sw-export");
    const rows = csvSplit(R.blobs.at(-1).text).rest.slice(1, 5).map(l => Number(l.split(",")[0]));
    yes(`  the CSV's steps in the order of frequency, the one added among the list's (indexes ${rows.join(", ")})`,
        rows.join(",") === "0,3,1,2");
}

// ---- the automatic level (framework_plan.md, Section 143.7; interfaces.md, Section 26.3) ---------------------------
// The gear beside Start level, the popup beside the page (not modal; Close and Escape shut it); switched on, both
// level fields show Auto, greyed, the step is greyed, the reference input is held only when one is chosen, and the
// settings go to the gateway's form and the start message; the gateway's form into the popup; a result made with
// it: the inner sweep named Automatic level, the Stimulus level plot shown, the marks in the CSV.
{
    const R = openPage({});
    R.deliver(state());
    const dlg = R.byId("sw-auto-dialog");
    const hidden = id => R.byId(id).className.split(" ").includes("auto-level-hide");
    yes("auto level: the gear beside Start level, the popup built floating beside the page",
        !!R.byId("sw-auto-gear") && !!dlg && dlg.className.split(" ").includes("floating"));
    R.click("sw-auto-gear");
    yes("  the gear opens the popup, not modal", dlg.open && !dlg.modal);
    R.key("Escape");
    yes("  Escape shuts it", !dlg.open);
    R.click("sw-auto-gear");
    R.click("sw-auto-close");
    yes("  Close shuts it", !dlg.open);
    const icons = dlg.querySelectorAll("button.info");
    yes(`  its settings explained behind information icons (${icons.length})`,
        icons.length >= 8 && icons.every(b => R.byId(b.dataset.info)?.attrs.popover === "manual"));
    yes("  off: the level fields show their values", !hidden("sw-lstart") && hidden("sw-lstart-auto") &&
        !hidden("sw-lstop") && hidden("sw-lstop-auto") && !R.byId("sw-lstep").disabled);
    yes("  the dBFS fields turn a positive entry negative (data-negative-level, max 0)",
        ["target", "ceiling", "other", "start"].every(n => R.byId("sw-auto-" + n).hasAttribute("data-negative-level") &&
                                                         R.byId("sw-auto-" + n).attrs.max === "0"));
    R.set("sw-auto-on", true);
    yes("  on: both level fields show Auto, greyed, and the step is greyed",
        hidden("sw-lstart") && !hidden("sw-lstart-auto") && R.byId("sw-lstart-auto").disabled &&
        R.byId("sw-lstart-auto").value === "Auto" && hidden("sw-lstop") && !hidden("sw-lstop-auto") &&
        R.byId("sw-lstep").disabled);
    yes("  the level fields keep their values", R.byId("sw-lstart").value !== "" && R.byId("sw-lstop").value !== "");
    yes("  the reference input offered only when one is chosen", R.byId("sw-reference").value !== "" ||
        R.byId("sw-auto-hold").options.find(o => o.value === "reference")?.disabled === true);
    R.set("sw-auto-target", "-3");
    const kept = R.sent.filter(m => m.type === "sweep" && m.action === "settings").at(-1)?.settings;
    yes("  switched on and a target of -3 dBFS go to the gateway's form",
        kept?.auto_level?.on === true && kept.auto_level.target_dbfs === -3);
    R.set("sw-auto-start", "-0.2");
    R.click("sw-start");
    yes("  a start above the drive's ceiling: no start, the popup opens on it",
        !R.sent.some(x => x.type === "sweep" && x.action === "start") && dlg.open);
    R.set("sw-auto-start", "-15.5");
    R.click("sw-start");
    const m = R.sent.filter(x => x.type === "sweep" && x.action === "start").at(-1);
    yes("  the start message carries its settings: on, the response input, -3 dBFS, 2 dB, -0.5 and -0.5 dBFS, " +
        "-15.5 dBFS, 4 measurements",
        m?.auto_level?.on === true && m.auto_level.hold === "response" && m.auto_level.target_dbfs === -3 &&
        m.auto_level.band_db === 2 && m.auto_level.ceiling_dbfs === -0.5 && m.auto_level.other_ceiling_dbfs === -0.5 &&
        m.auto_level.start_dbfs === -15.5 && m.auto_level.tries === 4);
    R.deliver({type: "sweep_reply", action: "start", ok: false, message: "x", run: null, total: null, warning: ""});
    R.deliver(state({sweep_settings: {auto_level: {on: false, hold: "response", target_dbfs: -6, band_db: 1,
                                                   ceiling_dbfs: -2, other_ceiling_dbfs: -3, start_dbfs: -30,
                                                   tries: 0}}}));
    yes("  the gateway's form into the popup, and off: the level fields back",
        !R.byId("sw-auto-on").checked && R.byId("sw-auto-target").value === "-6" &&
        R.byId("sw-auto-band").value === "1" && R.byId("sw-auto-ceiling").value === "-2" &&
        R.byId("sw-auto-other").value === "-3" && R.byId("sw-auto-start").value === "-30" &&
        R.byId("sw-auto-tries").value === "0" && !hidden("sw-lstart") && !R.byId("sw-lstep").disabled);
    // a sweep of frequency made with the automatic level: the 1 kHz point kept at the ceiling, the 10 kHz point left
    // out (no values, clipped)
    const aset = Object.assign({}, settings, {order: "freqs_inner", levels_dbfs: [-15.5], freqs_hz: [100, 1000, 10000],
                                              auto_level: {on: true, hold: "response"}});
    const ap = [point(0, 0, -1, 100), point(1, 0, -0.5, 1000), point(2, 0, -6, 10000)];
    ap[0].auto_level_mark = 0;
    ap[1].auto_level_mark = 1;
    Object.assign(ap[2], {auto_level_mark: 4, clipped: true, gain_db: null, input_dbfs: null});
    R.deliver(resultMsg({run: 12, settings: aset, total: 3, points: ap, readings: []}));
    yes("  a result made with it: the Stimulus level plot shown", !R.byId("sw-p-drive").hidden);
    yes("  the inner sweep named Automatic level", R.byId("sw-key-chips").text.includes("Automatic level"));
    R.click("sw-export");
    const csv = csvSplit(R.blobs.at(-1).text).rest;
    const head = csv[0].split(","), col = head.indexOf("auto_level_mark");
    yes("  the CSV's mark column after stopped_by", col === head.indexOf("stopped_by") + 1);
    yes(`  the marks 0, 1, 4 (${csv.slice(1, 4).map(l => l.split(",")[col]).join(", ")})`,
        csv.slice(1, 4).map(l => l.split(",")[col]).join(",") === "0,1,4");
    R.deliver(resultMsg({run: 13, settings: Object.assign({}, settings, {order: "freqs_inner", levels_dbfs: [-20],
        freqs_hz: [100, 1000]}), total: 2, points: [point(0, 0, -20, 100), point(1, 0, -20, 1000)], readings: []}));
    yes("  a sweep made without it: the Stimulus level plot hidden", R.byId("sw-p-drive").hidden);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : `${passed} of ${passed} checks pass`);
process.exit(failed.length ? 1 : 0);
