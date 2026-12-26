// Runs the Meters page's script (web/plot.js, web/units.js, web/meters.js, then the status line of web/header.js, the
// header's status the page writes) in Node against a stand-in for the
// document, the canvas, the local storage and the WebSocket, feeds it the gateway's messages (meters, readout, state),
// operates its controls, panels and trend plot, and checks what each panel shows, which traces the trend plot keeps
// and draws, what the page sends and which layout it keeps, and the readings in physical units with a stand-in
// calibration (interfaces.md, Section 22.6), values in V and Pa with their SI prefixes. The page's clock is the
// check's, so that times are exact. No browser and no gateway are used.
//
//     node frontend/checks/meters_page_check.js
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

// ---- a small document: elements, markup and the selectors the script uses ------------------------------------------
const VOID = new Set(["input", "br", "meta", "link", "img", "hr"]);

function mockContext() {
    const calls = {}, texts = [];  // texts: what fillText wrote, such as the axes' units
    const ctx = new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            return (...args) => {
                calls[k] = (calls[k] || 0) + 1;
                if (k === "fillText") texts.push(String(args[0]));
            };
        },
        set(t, k, v) { t[k] = v; return true; },
    });
    ctx.calls = calls;
    ctx.texts = texts;
    return ctx;
}

class El {
    constructor(tag, a = {}) {
        this.tagName = tag.toUpperCase();
        this.children = [];
        this.parentNode = null;
        this.listeners = {};
        this.dataset = {};
        this.style = {setProperty(k, v) { this[k] = String(v); }};
        this.id = a.id || "";
        this.className = a.class || "";
        this.title = typeof a.title === "string" ? a.title : "";
        this.type = a.type || "";
        this.hidden = "hidden" in a;
        this.open = "open" in a;
        this.checked = "checked" in a;
        this.selected = "selected" in a;
        this.draggable = false;
        this.textContent = "";
        this._value = typeof a.value === "string" ? a.value : "";
        this.options = [];
        this.selectedIndex = -1;
        for (const k of Object.keys(a)) {
            if (k.startsWith("data-")) {
                this.dataset[k.slice(5).replace(/-(\w)/g, (_, c) => c.toUpperCase())] = a[k] === true ? "" : a[k];
            }
        }
        if (this.tagName === "CANVAS") { this.clientWidth = 210; this.clientHeight = 40; this.width = 300; this.height = 150; }
    }
    get value() {
        if (this.tagName !== "SELECT") return this._value;
        return this.selectedIndex >= 0 ? this.options[this.selectedIndex].value : "";
    }
    set value(v) {
        if (this.tagName === "SELECT") this.selectedIndex = this.options.findIndex(o => o.value === String(v));
        else this._value = String(v);
    }
    add(o) {  // a select's option; the first one added, or one marked selected, becomes the selected one
        this.options.push(o);
        if (o.selected || this.selectedIndex < 0) this.selectedIndex = this.options.length - 1;
    }
    get classList() {
        const el = this, list = () => el.className.split(/\s+/).filter(Boolean);
        return {
            add: c => { if (!list().includes(c)) el.className = [...list(), c].join(" "); },
            remove: c => { el.className = list().filter(x => x !== c).join(" "); },
            toggle: (c, on) => {
                const want = on === undefined ? !list().includes(c) : Boolean(on);
                el.className = want ? [...new Set([...list(), c])].join(" ") : list().filter(x => x !== c).join(" ");
                return want;
            },
            contains: c => list().includes(c),
        };
    }
    get innerHTML() { return this._html || ""; }
    set innerHTML(html) {
        this._html = html;
        for (const c of this.children) c.parentNode = null;
        this.children = [];
        this.options = [];
        this.selectedIndex = -1;
        parseInto(this, html);
        this.textContent = String(html).replace(/<[^>]*>/g, "");  // as a browser: the text of the children too
    }
    appendChild(c) {
        c.remove();
        c.parentNode = this;
        this.children.push(c);
        return c;
    }
    insertBefore(c, ref) {
        c.remove();
        const i = this.children.indexOf(ref);
        c.parentNode = this;
        this.children.splice(i < 0 ? this.children.length : i, 0, c);
        return c;
    }
    remove() {
        const p = this.parentNode;
        if (p) { p.children.splice(p.children.indexOf(this), 1); this.parentNode = null; }
    }
    after(c) {  // units.js puts its warning right after the units list
        c.remove();
        c.parentNode = this.parentNode;
        this.parentNode.children.splice(this.parentNode.children.indexOf(this) + 1, 0, c);
    }
    replaceChildren(...nodes) {  // units.js fills its list of units this way
        for (const c of this.children) c.parentNode = null;
        this.children = [];
        this.options = [];
        this.selectedIndex = -1;
        for (const n of nodes) { if (n.tagName === "OPTION") this.add(n); else this.appendChild(n); }
    }
    setAttribute(k, v) {
        this.attrs = Object.assign(this.attrs || {}, {[k]: String(v)});
        if (k.startsWith("data-")) this.dataset[k.slice(5).replace(/-(\w)/g, (_, c) => c.toUpperCase())] = String(v);
    }
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    fire(type, ev) { (this.listeners[type] || []).forEach(fn => fn(Object.assign({preventDefault() {}}, ev || {}))); }
    *walk() { for (const c of this.children) { yield c; yield* c.walk(); } }
    querySelectorAll(sel) {
        const parts = sel.trim().split(/\s+/);
        return [...this.walk()].filter(e => matchesPath(e, parts));
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
    getContext() { return this.ctx || (this.ctx = mockContext()); }
    getBoundingClientRect() {
        return this.tagName === "CANVAS" ? {left: 0, top: 0, width: 900, height: 260} : {left: 0, top: 0, width: 0, height: 0};
    }
    click() { this.clicked = (this.clicked || 0) + 1; }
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
        const v = e.dataset[am[1].replace(/-(\w)/g, (_, ch) => ch.toUpperCase())];  // data-a-b is dataset.aB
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

const pageHtml = fs.readFileSync(path.join(WEB, "meters.html"), "utf8");
const scripts = ["display.js", "plot.js", "replies.js", "follow.js", "units.js", "csvtime.js", "meters.js", "histogram.js"].map(f => [f, fs.readFileSync(path.join(WEB, f), "utf8")]);
// The shared header's status line (web/header.js, its part "the status line"), through which the page writes the
// header's status (interfaces.md, Section 8.3); it runs after the page's scripts, as header.js loads last.
const headerJs = fs.readFileSync(path.join(WEB, "header.js"), "utf8");
const statusPart = "(() => { const $ = id => document.getElementById(id);\n" + headerJs.slice(
    headerJs.indexOf("    // ---- the status line"), headerJs.indexOf("    // ---- the current page")) + "})();";
const metersJs = scripts.find(([f]) => f === "meters.js")[1];

// One page: its document, its socket, what it sent; `store` is the local storage, kept across pages to check a reload.
function openPage(store) {
    const body = new El("body");
    parseInto(body, pageHtml.slice(pageHtml.indexOf("<body>") + 6, pageHtml.indexOf("</body>")));
    const byId = id => { for (const e of body.walk()) if (e.id === id) return e; return null; };
    const page = {body, byId, sent: [], socket: null, frames: [], blobs: [], confirms: [], answer: true};
    class FakeDate extends Date {
        constructor(...a) { if (a.length) super(...a); else super(clock * 1000); }
        static now() { return clock * 1000; }
    }
    class FakeSocket {
        constructor(url) { this.url = url; this.readyState = 1; page.socket = this; }
        send(m) { page.sent.push(JSON.parse(m)); }
    }
    FakeSocket.OPEN = 1;
    const sandbox = {
        console, JSON, Object, Array, Math, Number, String, parseFloat, parseInt, isFinite,
        document: {addEventListener() {}, getElementById: byId, documentElement: body,
                   createElement: tag => { const e = new El(tag); (page.created ||= []).push(e); return e; }},
        // the page asks before it throws something away (usability review 5.1): the questions are kept, and
        // page.answer is the reply
        confirm: text => { page.confirms.push(text); return page.answer; },
        getComputedStyle: () => ({getPropertyValue: () => "#3366cc"}),
        window: {devicePixelRatio: 1, addEventListener() {}},
        location: {host: "127.0.0.1:8765", pathname: "/meters"},  // units.js keeps the choice per page by its path
        WebSocket: FakeSocket,
        Option: function Option(text, value) {
            const o = new El("option", {value: String(value)});
            o.textContent = text;
            return o;
        },
        setTimeout: () => 0, clearTimeout: () => {},
        setInterval: () => 0,
        Date: FakeDate,
        Blob,
        URL: {createObjectURL: b => { page.blobs.push(b); return "blob:trend"; }, revokeObjectURL() {}},
        ResizeObserver: class { observe() {} unobserve() {} },
        requestAnimationFrame: cb => { page.frames.push(cb); return page.frames.length; },
        localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }},
    };
    vm.createContext(sandbox);
    for (const [f, text] of scripts) vm.runInContext(text, sandbox, {filename: f});
    // The stand-in gateway never echoes the layout the page sends, which follow.js would hold back for 3 s
    // (race_audit.md, RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last;
    // a check of the hold stops the clock by setting __followNow.
    vm.runInContext("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();",
                    sandbox);
    vm.runInContext(statusPart, sandbox, {filename: "header.js, the status line"});
    page.deliver = m => page.socket.onmessage({data: JSON.stringify(m)});
    page.ev = expr => vm.runInContext(expr, sandbox);  // the script's own variables, such as `trend`
    page.flush = () => page.frames.splice(0).forEach(cb => cb());  // run the animation frames asked for
    page.panels = () => byId("mt-grid").children;
    page.last = () => page.sent[page.sent.length - 1];
    return page;
}

// The text of an element and of everything inside it, as a browser's textContent gives it (this stand-in's textContent
// holds an element's own text only): an information bubble written in heads and items (framework_plan.md, 78.6)
const allText = e => [e.textContent, ...e.children.map(allText)].join(" ");
const titleOf = p => p.querySelector(".meter-title").textContent;
const textOf = p => p.querySelector(".meter-value .num .fw").textContent;
const shown = p => {  // the number a panel shows, or NaN for the dash of no value
    const t = textOf(p).replace("−", "-");
    return t === "–" ? NaN : parseFloat(t);
};
const unitOf = p => p.querySelector(".meter-value .unit").textContent;
const setting = (p, f, value) => {
    const c = p.querySelector(`[data-f="${f}"]`);
    if (c.type === "checkbox") c.checked = value; else c.value = value;
    c.fire("change");
};
const panelTitled = (page, title) => page.panels().find(p => titleOf(p) === title);

// ---- the gateway's messages -----------------------------------------------------------------------------------------
const NO_LEVELS = {zf: null, zs: null, af: null, as: null, cf: null, cs: null, zeq: null, aeq: null, ceq: null,
                   zfmax: null, afmax: null, cfmax: null};
function channel(over) {
    return Object.assign({
        rms: 0.5 / Math.SQRT2, mean: 0.001, ac_rms: 0.3535, peak: 0.5, max: 0.5, min: -0.499, pkpk: 0.999,
        crest: Math.SQRT2, peak_hold: 0.6, max_hold: 0.6, min_hold: -0.6, leq_seconds: 12.3, interval_s: 0.1,
        levels: {zf: -6.02, zs: -6.1, af: -7.5, as: -7.6, cf: -6.2, cs: -6.3, zeq: -6.05, aeq: -7.55, ceq: -6.24,
                 zfmax: -5.9, afmax: -7.4, cfmax: -6.1},
        valid: true, break: false, clipped: false,
    }, over || {});
}
function metersMsg(over0, over1) {
    const quiet = {rms: 0, mean: 0, ac_rms: 0, peak: 0, max: 0, min: 0, pkpk: 0, crest: 0, levels: NO_LEVELS};
    return {type: "meters", first_index: 0, end_index: 4800, sample_rate: 48000, interval_s: 0.1,
            channels: [channel(over0), channel(Object.assign(quiet, over1 || {}))]};
}
const READOUT = {type: "readout", peaks: [], measurements: {
    spectrum: [{f1_hz: 1000.004, thd_pct: 0.0123, thdn_pct: 0.02, snr_db: 95.1}, null],
    waveform: [{freq_hz: 999.99}, {freq_hz: null}]}};

// ---- checks ---------------------------------------------------------------------------------------------------------
let clock = 1.8e9;  // the page's clock, in seconds since 1970
const store = {};
const A = openPage(store);

console.log("the page");
const looked = [...metersJs.matchAll(/\$\("([\w-]+)"\)/g)].map(m => m[1]);
const missing = [...new Set(looked)].filter(id => !A.byId(id));
check(`every element the script looks up exists in meters.html (missing: ${missing.join(", ") || "none"})`,
      missing.length, 0, 0);
check("the shared header: page links with Meters, Stop output, header.js (1 = yes)",
      A.body.querySelector("nav.page-links") && pageHtml.includes('href="/meters"') && A.body.querySelector(".stop-engine") &&
      pageHtml.includes("/static/header.js") && !pageHtml.includes("/static/stop.js") ? 1 : 0, 1, 0);
check("the toolbar has Snapshot and Save CSV of the meters, and save.js loads before header.js (1 = yes)",
      A.body.querySelector("[data-snapshot]") && A.body.querySelector("[data-snapshot-msg]") &&
      pageHtml.includes('href="/api/trace/meters.csv" download') &&
      pageHtml.indexOf("/static/save.js") > pageHtml.indexOf("/static/meters.js") &&
      pageHtml.indexOf("/static/save.js") < pageHtml.indexOf("/static/header.js") ? 1 : 0, 1, 0);
check("plot.js, replies.js, follow.js, units.js, csvtime.js, then meters.js (1 = yes)",
      /<script src="\/static\/plot\.js"><\/script>\s*<script src="\/static\/replies\.js"><\/script>\s*<script src="\/static\/follow\.js"><\/script>\s*<script src="\/static\/units\.js"><\/script>\s*<script src="\/static\/csvtime\.js"><\/script>\s*<script src="\/static\/meters\.js">/
          .test(pageHtml) ? 1 : 0, 1, 0);
check("the toolbar has a list of units with the label Units (1 = yes)",
      A.byId("mt-units") && A.byId("mt-units").parentNode.querySelectorAll("label").some(l => l.textContent === "Units")
      ? 1 : 0, 1, 0);
check("with nothing stored, the four default panels", A.panels().length, 4, 0);
check("their titles: RMS, sound level A Fast, peak to peak, peak frequency (1 = yes)",
      A.panels().map(titleOf).join(" | ") ===
      "Ch 1 · RMS | Ch 1 · LAF | Ch 1 · Peak to peak | Ch 1 · Peak frequency" ? 1 : 0, 1, 0);

check("with nothing stored, the trend plot holds RMS and LAF of channel 1 (1 = yes)",
      A.ev("trend.traces.map(t => t.reading + t.ch + t.unit).join()") === "rms0dBFS,level0dBFS" ? 1 : 0, 1, 0);
check("its summary states the traces and the span (1 = yes)",
      A.byId("mt-tr-sum").textContent === "Trend plot: 2 traces, the last 1 min" ? 1 : 0, 1, 0);
check("each trace is listed with a remove button (1 = yes)",
      (A.byId("mt-tr-list").innerHTML.match(/data-remove=/g) || []).length === 2 &&
      A.byId("mt-tr-list").innerHTML.includes("Ch 1 · LAF (dBFS)") ? 1 : 0, 1, 0);
check("a trace's remove button: '×' titled 'Remove Ch 1 · LAF', not the Close glyph (SHR-18; 1 = yes)",
      A.byId("mt-tr-list").innerHTML.includes('title="Remove Ch 1 · LAF" aria-label="Remove Ch 1 · LAF" ' +
                                              'class="trace-remove">×</button>') &&
      !A.byId("mt-tr-list").innerHTML.includes("&#xE8BB;") ? 1 : 0, 1, 0);
{
    const p = A.panels()[0], set = p.querySelector(".meter-set"), rm = p.querySelector(".meter-close");
    check(`a panel's buttons: the Settings glyph titled 'Settings', '×' titled 'Remove ${titleOf(p)}' (SHR-18; 1 = yes)`,
          ["\uE713", "&#xE713;"].includes(set.textContent) && set.title === "Settings" && rm.textContent === "×" &&
          rm.title === `Remove ${titleOf(p)}` ? 1 : 0, 1, 0);
}
A.socket.onopen();
const views = A.sent[0];
check("on connecting it asks for the meters view and no traces (1 = yes)",
      views.type === "views" && views.meters === true && !views.scope && !views.spectrum && !views.spectrogram ? 1 : 0, 1, 0);
// the layout, the interval, the fit and the trend traces wait for the first state (plan Section 86.14)
check("on connecting nothing more goes out before the first state (messages)", A.sent.length, 1, 0);
A.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});
{
    const seeded = A.sent.slice(1);
    const lay = seeded.find(m => m.type === "meters" && m.layout);
    check("a gateway that holds no layout: the page sends its own, 4 panels and 2 traces (1 = yes)",
          lay && lay.layout.panels.length === 4 && lay.layout.trend.traces.length === 2 ? 1 : 0, 1, 0);
    const iv = seeded.find(m => m.type === "meters" && "interval_s" in m);
    check("then sets the update interval, 100 ms by default (s)", iv ? iv.interval_s : NaN, 0.1, 0);
}

console.log("readings");
A.deliver({type: "state", status: "running, with breaks in the input", level: "warning",
           status_detail: "2 gap events"});
check("the gateway's warning is shown in the header in its colour, the detail in the title (1 = yes)",
      A.byId("status").textContent === "running, with breaks in the input" &&
      A.byId("status").className === "status-warning" &&
      A.byId("status").title === "running, with breaks in the input (2 gap events)" ? 1 : 0, 1, 0);
A.deliver({type: "state", status: "engine running", level: "ok"});
check("the gateway's status at the level ok is not shown: the header's status is empty (1 = yes)",
      A.byId("status").textContent === "" && A.byId("status").className === "" ? 1 : 0, 1, 0);
A.deliver({type: "state", status: "engine running", level: "ok", meters_message: "interval refused: no meters",
           meters_interval: 0.5});
check("a refused interval shows in the toolbar in the error colour (1 = yes)",
      A.byId("mt-msg").textContent === "interval refused: no meters" && /status-error/.test(A.byId("mt-msg").className)
      ? 1 : 0, 1, 0);
check("the interval select shows the interval in force (s)", parseFloat(A.byId("mt-interval").value), 0.5, 0);
A.deliver({type: "state", status: "engine running", level: "ok", meters_message: "", meters_interval: 0.1});
A.deliver(metersMsg());
const [rms, level, pkpk, pf] = A.panels();
check("the first meters message gives each trace one value (RMS of the 0.5 sine, dBFS)",
      A.ev("trend.traces[0].vs.length === 1 ? trend.traces[0].vs[0] : NaN"), 20 * Math.log10(0.5), 1e-9);
check("and LAF its value (dB)", A.ev("trend.traces[1].vs[0]"), -7.5, 1e-9);
check("RMS of a sine of amplitude 0.5 in dBFS (20 log10 of rms times sqrt 2)", shown(rms), 20 * Math.log10(0.5), 0.005);
check("RMS unit shown", unitOf(rms) === "dBFS" ? 1 : 0, 1, 0);
check("sound level, A Fast (dB, the engine's value)", shown(level), -7.5, 0.05);
check("peak to peak (FS, four digits)", shown(pkpk), 0.999, 0.00005);
check("peak frequency before any readout (NaN = the dash)", Number.isNaN(shown(pf)) ? 1 : 0, 1, 0);
const whyOf = p => p.querySelector(".meter-value .num").title;
check(`MTR-28: a panel drawn before the page connected says so ("${whyOf(pf)}") (1 = yes)`,
      whyOf(pf) === "Connecting to the gateway" ? 1 : 0, 1, 0);
A.ev("checkStale()");  // the page's pass once a second
check(`MTR-28: connected, the dash's reason in the number's title ("${whyOf(pf)}") (1 = no measurement yet)`,
      whyOf(pf) === "No measurement has come from the gateway yet" ? 1 : 0, 1, 0);
check("MTR-28: a reading of the engine's meters with a value has no such title (1 = empty)", whyOf(rms) === "" ? 1 : 0,
      1, 0);
check("the channel lists offer both input channels",
      A.byId("mt-add-ch").options.length + rms.querySelector('[data-f="ch"]').options.length, 4, 0);
check(`MTR-19: the info line says only how long Leq and Max (Fast) have run ("${A.byId("mt-info").textContent}"; 1 = yes)`,
      A.byId("mt-info").textContent === "Leq and Max (Fast) over 12.3 s" ? 1 : 0, 1, 0);
A.deliver(READOUT);
check("peak frequency from the readout's spectrum (Hz, two digits)", shown(pf), 1000.00, 0.005);
check("MTR-28: with a value the reason's title is empty (1 = yes)", whyOf(pf) === "" ? 1 : 0, 1, 0);

console.log("adding, setting and closing panels");
A.byId("mt-add-ch").value = "1";
A.byId("mt-add-reading").value = "thd";
A.byId("mt-add").fire("click");
check("Add meter: a fifth panel", A.panels().length, 5, 0);
const thd2 = A.panels()[4];
check("its title names channel 2 and THD (1 = yes)", titleOf(thd2) === "Ch 2 · THD" ? 1 : 0, 1, 0);
check("channel 2 has no fundamental: the dash (1 = yes)", Number.isNaN(shown(thd2)) ? 1 : 0, 1, 0);
check(`MTR-28: its reason ("${whyOf(thd2)}") (1 = names channel 2's measurement band)`,
      whyOf(thd2) === "Channel 2: the main page's measurement band holds too few bins, or no signal" ? 1 : 0, 1, 0);
A.byId("mt-add-ch").value = "1";
A.byId("mt-add-reading").value = "freq";
A.byId("mt-add").fire("click");
const freq2 = A.panels()[A.panels().length - 1];
check(`MTR-28: a frequency the readout leaves empty ("${whyOf(freq2)}") (1 = names the reading and channel)`,
      Number.isNaN(shown(freq2)) &&
      whyOf(freq2) === "The main page's measurements give no frequency (crossings) for channel 2" ? 1 : 0, 1, 0);
freq2.querySelector(".meter-close").fire("click");
setting(thd2, "ch", "0");
check("set to channel 1: THD from the readout (%)", shown(thd2), 0.0123, 0.0005);
check("the title follows the channel (1 = yes)", titleOf(thd2) === "Ch 1 · THD" ? 1 : 0, 1, 0);

setting(level, "weighting", "c");
setting(level, "time", "s");
check("sound level set to C Slow: the engine's C Slow value (dB)", shown(level), -6.3, 0.05);
check("its title is LCS, its tooltip says it in words (1 = yes)", titleOf(level) === "Ch 1 · LCS" &&
      level.querySelector(".meter-title").title === "Channel 1: sound level, C weighting, Slow time weighting" ? 1 : 0, 1, 0);
setting(level, "time", "eq");
check("Leq: the engine's C Leq (dB, one digit)", shown(level), -6.2, 0.001);
setting(level, "time", "fmax");
check("Max (Fast): the engine's largest C Fast level (dB)", shown(level), -6.1, 0.05);
setting(level, "ch", "1");
check("a channel with no signal at all shows the dash (1 = yes)", Number.isNaN(shown(level)) ? 1 : 0, 1, 0);
check("the weighting and time settings appear only on the sound level panel (1 = yes)",
      rms.querySelectorAll("[data-level]").every(e => e.hidden) &&
      level.querySelectorAll("[data-level]").every(e => !e.hidden) ? 1 : 0, 1, 0);

setting(rms, "unit", "FS");
check("RMS in FS (two digits)", shown(rms), 0.35, 0.005);
A.byId("mt-add-ch").value = "0";
A.byId("mt-add-reading").value = "peak";
A.byId("mt-add").fire("click");
const peak = A.panels()[5];
setting(peak, "unit", "dBFS");
check("peak in dBFS is 20 log10 of the peak itself, not times sqrt 2", shown(peak), 20 * Math.log10(0.5), 0.0005);
A.byId("mt-add-reading").value = "crest";
A.byId("mt-add").fire("click");
const crest = A.panels()[6];
check("crest factor as a ratio, no unit shown (1 = yes)",
      Math.abs(shown(crest) - Math.SQRT2) < 0.0005 && unitOf(crest) === "" ? 1 : 0, 1, 0);
setting(crest, "unit", "dB");
check("crest factor in dB", shown(crest), 20 * Math.log10(Math.SQRT2), 0.0005);
check("a unit the reading cannot take is not offered (1 = DC has FS only)",
      (() => {
          A.byId("mt-add-reading").value = "mean";
          A.byId("mt-add").fire("click");
          const p = A.panels()[7];
          const ok = p.querySelector('[data-f="unit"]').options.map(o => o.value).join() === "FS";
          p.querySelector(".meter-close").fire("click");
          return ok;
      })() ? 1 : 0, 1, 0);

const before = A.panels().length;
pkpk.querySelector(".meter-close").fire("click");
check("Close: one panel fewer", A.panels().length, before - 1, 0);
check("the closed panel is gone from the stored layout (1 = yes)",
      !JSON.parse(store["scm.meters.v1"]).panels.some(p => p.reading === "pkpk") ? 1 : 0, 1, 0);

console.log("history line");
setting(rms, "history", true);
check("History on: the canvas is shown (1 = yes)", !rms.querySelector("canvas").hidden ? 1 : 0, 1, 0);
A.deliver(metersMsg({rms: 0.30}));
A.deliver(metersMsg({rms: 0.32}));
A.flush();
check("two intervals in one frame draw both points (lineTo calls for two points)",
      rms.querySelector("canvas").ctx.calls.lineTo || 0, 1, 0);

console.log("moving panels");
const order = () => A.panels().map(titleOf).join(" | ");
const lastPanel = A.panels()[A.panels().length - 1], firstPanel = A.panels()[0];
const transfer = {data: "", setData(t, v) { this.data = v; }, getData() { return this.data; }};
// only the head moves a panel (usability review 7), so that the value can be selected
lastPanel.querySelector(".meter-head").fire("dragstart", {dataTransfer: transfer});
firstPanel.fire("drop", {dataTransfer: transfer});
lastPanel.querySelector(".meter-head").fire("dragend");
check("a panel dropped on the first one moves before it (1 = yes)", A.panels()[0] === lastPanel ? 1 : 0, 1, 0);
check("the stored layout has the new order (1 = yes)",
      JSON.parse(store["scm.meters.v1"]).panels[0].reading === "crest" ? 1 : 0, 1, 0);
check("the drag style is removed after the drag (1 = yes)", !lastPanel.classList.contains("dragging") ? 1 : 0, 1, 0);

console.log("toolbar");
A.byId("mt-interval").value = "0.5";
A.byId("mt-interval").fire("change");
check("a new interval is sent (s)", A.last().type === "meters" ? A.last().interval_s : NaN, 0.5, 0);
check("and stored (1 = yes)", JSON.parse(store["scm.meters.v1"]).interval === "0.5" ? 1 : 0, 1, 0);
A.answer = false;
const nSentBefore = A.sent.length;
A.byId("mt-reset").fire("click");
check("Reset Leq and holds asks first, and a No sends nothing (messages sent)", A.sent.length - nSentBefore, 0, 0);
check("the question names the history lines (1 = yes)",
      (A.confirms[A.confirms.length - 1] || "").includes("history line") ? 1 : 0, 1, 0);
check("MTR-22: it names what the page shows, Leq, Max (Fast) and the peak hold, not 'max and min holds' (1 = yes)",
      /^Reset Leq, Max \(Fast\) and the peak hold in the engine/.test(A.confirms[A.confirms.length - 1] || "") &&
      !/max and min/.test(A.confirms[A.confirms.length - 1] || "") ? 1 : 0, 1, 0);
A.answer = true;
A.byId("mt-reset").fire("click");
check("Reset Leq and holds sends the reset (1 = yes)", A.last().type === "meters" && A.last().action === "reset" ? 1 : 0, 1, 0);
A.deliver(metersMsg({}, {clipped: true, break: true}));
check("MTR-1: a break shows in its own cell, in the caution colour (1 = yes)",
      A.byId("mt-break").textContent === "a break in the data" &&
      /status-warning/.test(A.byId("mt-break").className) ? 1 : 0, 1, 0);
check("MTR-1: the info line keeps its text, without the break or the clipping (1 = yes)",
      A.byId("mt-info").textContent === "Leq and Max (Fast) over 12.3 s" ? 1 : 0, 1, 0);
check("MTR-1: the clipping is said nowhere in the status strip (the header's badge says it) (1 = yes)",
      !A.byId("mt-info").parentNode.textContent.includes("full scale") ? 1 : 0, 1, 0);
clock += 2;
A.deliver(metersMsg());
clock += 2;
A.deliver(metersMsg());
A.ev("checkStale()");
check("MTR-1: 4 s after the break, with intervals without one, its note is held (1 = shown)",
      A.byId("mt-break").textContent === "a break in the data" ? 1 : 0, 1, 0);
clock += 1.5;
A.deliver(metersMsg());
check("MTR-1: 5.5 s after it, the note goes, its cell kept (1 = empty)", A.byId("mt-break").textContent === "" ? 1 : 0, 1, 0);
{
    const style = pageHtml.slice(pageHtml.indexOf("<style>"), pageHtml.indexOf("</style>"));
    const strip = (/\.meter-status-strip \{([^}]*)\}/.exec(style) || [])[1] || "";
    const cells = A.byId("mt-info").parentNode.children.map(e => e.id || (e.dataset.snapshotMsg !== undefined ? "snapshot" : "?"));
    check(`MTR-1: the strip is a grid of three columns of fixed width and rows of 16 px (1 = yes)`,
          /display:\s*grid/.test(strip) && /grid-template-columns:\s*repeat\(3, minmax\(0, 1fr\)\)/.test(strip) &&
          /grid-auto-rows:\s*16px/.test(strip) ? 1 : 0, 1, 0);
    check(`MTR-1: six cells, one per kind (${cells.join(", ")}) (1 = yes)`,
          cells.join() === "mt-info,mt-break,mt-units-warn,mt-msg,mt-harm-msg,snapshot" ? 1 : 0, 1, 0);
    check("MTR-1: every cell one line cut with an ellipsis (1 = the strip's span rule)",
          /\.meter-status-strip > span \{[^}]*white-space:\s*nowrap[^}]*overflow:\s*hidden[^}]*text-overflow:\s*ellipsis/
              .test(style) ? 1 : 0, 1, 0);
    // MTR-7: the Units list's width holds its longest option. "Pascals (dB SPL, Pa)" measures 8.565 em of text
    // at 14 px in Segoe UI, Segoe UI Variable and Selawik alike (fontTools, the fonts' advance widths); the list adds its
    // padding, border and arrow, about 26 px (1.9 em), and Noto Sans is about 6 % wider (Section 9's table).
    const w = /#mt-units \{\s*width:\s*([\d.]+)em;/.exec(style);
    check("MTR-7: the Units list has a fixed width in em (em)", w ? parseFloat(w[1]) : NaN, 11, 0);
    check("MTR-7: it holds the longest option in Noto Sans with the list's own parts (em, 8.565 x 1.06 + 1.9 <= width)",
          Math.min(8.565 * 1.06 + 1.9, w ? parseFloat(w[1]) : 0), 8.565 * 1.06 + 1.9, 1e-9);
    // MTR-8: Reset Leq and holds and its information icon in one group
    const reset = A.byId("mt-reset"), icon = A.byId("mt-help-i");
    check("MTR-8: Reset and its information icon share one inline group (1 = yes)",
          reset.parentNode === icon.parentNode && /meter-group/.test(reset.parentNode.className) ? 1 : 0, 1, 0);
}

console.log("trend plot");
const nTraces = () => A.ev("trend.traces.length");
const addTraceVia = (ch, reading, unit, weighting, time) => {
    A.byId("mt-tr-ch").value = String(ch);
    A.byId("mt-tr-reading").value = reading;
    A.byId("mt-tr-reading").fire("change");
    if (weighting) A.byId("mt-tr-weighting").value = weighting;
    if (time) A.byId("mt-tr-time").value = time;
    if (unit) A.byId("mt-tr-unit").value = unit;
    A.byId("mt-tr-add").fire("click");
};
A.byId("mt-tr-reading").value = "level";
A.byId("mt-tr-reading").fire("change");
check("a sound level shows the weighting and time lists (1 = yes)", !A.byId("mt-tr-level").hidden ? 1 : 0, 1, 0);
check("MTR-27: labelled Weighting and Time, as a panel's settings (1 = yes)",
      A.byId("mt-tr-level").querySelectorAll("label").map(l => l.textContent).join() === "Weighting,Time" &&
      A.byId("mt-tr-weighting").parentNode === A.byId("mt-tr-level") &&
      A.byId("mt-tr-time").parentNode === A.byId("mt-tr-level") ? 1 : 0, 1, 0);
addTraceVia(0, "peak_freq", "Hz");
check("Add trace: the peak frequency of channel 1 is a third trace", nTraces(), 3, 0);
check("the other readings hide the weighting and time lists with their labels (1 = yes)",
      A.byId("mt-tr-level").hidden ? 1 : 0, 1, 0);
const nRms = A.ev("trend.traces[0].vs.length");
clock += 0.2;
A.deliver(READOUT);
check("a readout gives the peak frequency trace its value (Hz)", A.ev("trend.traces[2].vs[0]"), 1000.004, 1e-9);
check("and adds nothing to the meters' traces (values of RMS before and after)", A.ev("trend.traces[0].vs.length"), nRms, 0);
A.flush();
const plot = A.byId("mt-tr-plot");
check("two units: the plot keeps a right margin for the second axis (px)", A.ev("trendPlot.m.r"), 64, 0);
check("the plot strokes its traces (stroke calls, at least 3)", Math.min(plot.ctx.calls.stroke || 0, 3), 3, 0);
addTraceVia(0, "thd", "%");
check("a third unit is refused: still three traces", nTraces(), 3, 0);
check("and the reason is shown (1 = names the two axes)",
      A.byId("mt-tr-info").textContent.includes("two axes, in dBFS and Hz") ? 1 : 0, 1, 0);
addTraceVia(0, "peak_freq", "Hz");
check("the same trace twice is refused (1 = yes)",
      nTraces() === 3 && A.byId("mt-tr-info").textContent === "That trace is already plotted." ? 1 : 0, 1, 0);
const pfId = A.ev("trend.traces[2].id");
A.byId("mt-tr-list").fire("click", {target: {dataset: {remove: String(pfId)}}});
check("its remove button takes the trace away", nTraces(), 2, 0);
check("and the stored layout follows (1 = two traces stored)",
      JSON.parse(store["scm.meters.v1"]).trend.traces.length === 2 ? 1 : 0, 1, 0);
const crestPanel = A.panels().find(p => titleOf(p) === "Ch 1 · Crest factor");
A.byId("mt-trend-box").open = false;  // folded: the panel's button opens it, so that its answer is seen
crestPanel.querySelector('[data-act="trend"]').fire("click");
check("a panel's Add to trend opens the folded trend box (1 = open)", A.byId("mt-trend-box").open ? 1 : 0, 1, 0);
check("a panel's Add to trend adds its reading in its unit (1 = crest factor in dB)",
      A.ev("trend.traces[2].reading + ' ' + trend.traces[2].unit") === "crest dB" ? 1 : 0, 1, 0);
addTraceVia(0, "level", "dBFS", "z", "f");
addTraceVia(0, "level", "dBFS", "c", "f");
addTraceVia(0, "level", "dBFS", "a", "s");
check("six traces in the six colours of the palette (1 = all different)",
      nTraces() === 6 && A.ev("new Set(trend.traces.map(t => t.color)).size") === 6 ? 1 : 0, 1, 0);
addTraceVia(0, "level", "dBFS", "c", "s");
check("a seventh is refused (1 = six traces and the reason)",
      nTraces() === 6 && A.byId("mt-tr-info").textContent === "At most 6 traces; remove one first." ? 1 : 0, 1, 0);
clock += 0.1;
A.deliver(metersMsg());
clock += 0.1;
A.deliver(metersMsg({levels: Object.assign({}, channel().levels, {zf: -5.5})}));
check("LZF trace: the two values in order (dB)", A.ev("trend.traces[3].vs[1] - trend.traces[3].vs[0]"), 0.52, 1e-9);
const csvParts = csvSplit(A.ev("trendCsv()")), csv = csvParts.rest;
check("CSV: the time lines, written and the first value's time as time zero (interfaces.md, Section 37) (1 = yes)",
      timeLinesOk(csvParts.time, true), 1, 0);
check("CSV: a header and one row per value (rows)", csv.length - 2,
      A.ev("trend.traces.reduce((n, t) => n + t.ts.length, 0)"), 0);
check("CSV: the header names the columns (1 = yes)", csv[0] === "time_utc,seconds,trace,value,unit" ? 1 : 0, 1, 0);
check("CSV: the first row starts at 0 s and rows run in time order (1 = yes)",
      csv[1].split(",")[1] === "0.000" &&
      csv.slice(1, -1).every((r, i, a) => i === 0 || r.split(",")[0] >= a[i - 1].split(",")[0]) ? 1 : 0, 1, 0);
check("CSV: a trace is named in words, quoted (1 = yes)",
      csv.some(r => r.includes('"Channel 1: sound level, Z weighting, Fast time weighting",-5.5,dBFS')) ? 1 : 0, 1, 0);
A.byId("mt-tr-csv").fire("click");
check("Save CSV hands the browser one file (1 = a Blob)", A.blobs.length === 1 ? 1 : 0, 1, 0);
check("MTR-10: no plain confirmation 'Saved …': the trend's line is empty (1 = yes)",
      A.byId("mt-tr-info").textContent === "" ? 1 : 0, 1, 0);
A.byId("mt-tr-span").value = "300";
A.byId("mt-tr-span").fire("change");
check("a span of 5 min is stored and stated (1 = yes)",
      JSON.parse(store["scm.meters.v1"]).trend.span === 300 &&
      A.byId("mt-tr-sum").textContent === "Trend plot: 6 traces, the last 5 min" ? 1 : 0, 1, 0);
clock += 3700;
A.deliver(metersMsg());
check("values older than an hour are dropped (age of the oldest RMS value, s, at most 3600)",
      Math.min(A.ev("nowS() - trend.traces[0].ts[0]"), 3600), A.ev("nowS() - trend.traces[0].ts[0]"), 0);
const nAsked = A.confirms.length;
A.byId("mt-tr-clear").fire("click");
check("Clear asks first while the trend holds values (questions)", A.confirms.length - nAsked, 1, 0);
check("MTR-23: the question points to the trend's own Save CSV, not the toolbar's (1 = yes)",
      (A.confirms[A.confirms.length - 1] || "").includes("The gateway's log behind the trend's Save CSV is a separate buffer") ? 1 : 0, 1, 0);
check("Clear empties every trace (values left)", A.ev("trend.traces.reduce((n, t) => n + t.ts.length, 0)"), 0, 0);
check("and keeps the traces", nTraces(), 6, 0);

console.log("reload");
const kept = order();
const B = openPage(store);
check("a reloaded page restores the panels in their order (1 = yes)", B.panels().map(titleOf).join(" | ") === kept ? 1 : 0, 1, 0);
check("and the interval (1 = yes)", B.byId("mt-interval").value === "0.5" ? 1 : 0, 1, 0);
B.socket.onopen();
B.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});  // a gateway started again
check("and asks a gateway that holds no layout for that interval (s)",
      (B.sent.find(m => m.type === "meters" && "interval_s" in m) || {}).interval_s, 0.5, 0);
const lv = panelTitled(B, "Ch 2 · LCFmax");
check("a panel's settings survive the reload (1 = the LCFmax panel on channel 2)", lv ? 1 : 0, 1, 0);
check("the trend plot's traces and span survive the reload (1 = six traces, 5 min)",
      B.ev("trend.traces.length") === 6 && B.byId("mt-tr-span").value === "300" ? 1 : 0, 1, 0);
B.answer = false;
const nBefore = B.panels().length;
B.byId("mt-default").fire("click");
check("Default panels asks first, and a No keeps the panels (panels)", B.panels().length, nBefore, 0);
B.byId("mt-monitor").fire("click");
check("declining input monitoring preserves panels", B.panels().length, nBefore, 0);
B.answer = true;
B.byId("mt-monitor").fire("click");
B.deliver(metersMsg({}, {clipped: true}));
check("two channels with RMS, peak and DC", B.panels().length, 6, 0);
check("only channel 2 peak flags clipping", B.panels().filter(p => p.classList.contains("meter-clipped"))
      .map(titleOf).join() === "Ch 2 · Peak" ? 1 : 0, 1, 0);
B.byId("mt-default").fire("click");
check("Default panels brings back the four", B.panels().length, 4, 0);

// ---- frozen and stale readings (usability review 3.1) ----------------------------------------------------------------
A.deliver(Object.assign({}, READOUT, {hold: true}));
const pfPanel = A.panels().find(p => titleOf(p) === "Ch 1 · Peak frequency");
const heldMark = p => p.querySelector(".meter-held");
check("MTR-9: a readout reading says held in its head's own slot, the unit unchanged (1 = yes)",
      pfPanel && !heldMark(pfPanel).classList.contains("slot-hidden") && heldMark(pfPanel).textContent === "held" &&
      unitOf(pfPanel) === "Hz" ? 1 : 0, 1, 0);
check("MTR-9: the slot's title says why (1 = yes)", /average is held/.test(heldMark(pfPanel).title) ? 1 : 0, 1, 0);
A.deliver(Object.assign({}, READOUT, {hold: false}));
check("and not once it runs again: the slot hidden by its visibility, kept in the head (1 = yes)",
      pfPanel && heldMark(pfPanel).classList.contains("slot-hidden") && heldMark(pfPanel).parentNode &&
      !/held/.test(unitOf(pfPanel)) ? 1 : 0, 1, 0);

// ---- physical units (interfaces.md, Section 22.6; plan, Eqs. 75, 76 and 79) -----------------------------------------
// A stand-in for the state's `calibration` (scm_client/calibrationweb.py, state()): input 1 has K = 2.5 V/FS and
// L_FS = 120 dB SPL, input 2 has neither. Channel 1 carries the sine of amplitude 0.5 (rms 0.3536 FS, LAF -7.5 dBFS),
// channel 2 an rms value of 0.1 FS. A fresh page with its own storage, so that the pages above are not touched.
console.log("physical units");
const K1 = 2.5, LFS1 = 120, P0 = 20e-6;
const DBU = -20 * Math.log10(Math.sqrt(0.6));  // dBu - dBV (Eq. 76)
const calOf = (k, lfs, over) => Object.assign({
    name: "bench", note: "", f_cal_hz: 1000, files: ["bench"], instruments: "", outputs: [],
    inputs: [{channel: 0, k_v_per_fs: k, fs_spl_db: lfs, date: null, curve: null},
             {channel: 1, k_v_per_fs: null, fs_spl_db: null, date: null, curve: null}],
    compensation: {on: false, tolerance_db: 0.1, loaded: []}, volume_ok: true, volume_message: "", volume: {},
    devices: {}, message: "", reading: null}, over || {});
const stateWith = cal => ({type: "state", status: "engine running", level: "ok", calibration: cal});
const cstore = {};
const C = openPage(cstore);
C.socket.onopen();
const units = C.byId("mt-units");
const choose = sys => { units.value = sys; units.fire("change"); };
const ch2 = {rms: 0.1, levels: channel().levels};
C.deliver(metersMsg({}, ch2));
C.deliver(READOUT);
const addVia = (ch, reading, unit, digits) => {
    C.byId("mt-add-ch").value = String(ch);
    C.byId("mt-add-reading").value = reading;
    C.byId("mt-add").fire("click");
    const p = C.panels()[C.panels().length - 1];
    if (unit) setting(p, "unit", unit);
    if (digits !== undefined) setting(p, "digits", String(digits));
    return p;
};
const [cRms, cLaf, cPkpk, cPf] = C.panels();
const cRmsV = addVia(0, "rms", "FS", 5), cPeak = addVia(0, "peak", "dBFS", 3), cMean = addVia(0, "mean", "FS", 5);
const cCrest = addVia(0, "crest", "ratio", 4), c2Rms = addVia(1, "rms", "dBFS", 3), c2RmsV = addVia(1, "rms", "FS", 4);
setting(cRms, "history", true);
const xr = 0.5 / Math.SQRT2;  // channel 1's rms value, FS

check("with no calibration the units list offers full scale alone (1 = yes)",
      units.options.map(o => o.value).join() === "fs" && units.value === "fs" ? 1 : 0, 1, 0);
C.deliver(stateWith(calOf(K1, LFS1)));
check("a calibration with K and L_FS offers full scale, dBV, dBu and SPL (1 = yes)",
      units.options.map(o => o.value).join() === "fs,dbv,dbu,spl" ? 1 : 0, 1, 0);
check("full scale stays until the user picks other units (1 = RMS still in dBFS)",
      units.value === "fs" && unitOf(cRms) === "dBFS" ? 1 : 0, 1, 0);

choose("dbv");
check("dBV: the choice is kept for this page (1 = yes)", cstore["scm-ui:/meters:units"] === "dbv" ? 1 : 0, 1, 0);
check("dBV: RMS level of channel 1, 20 log10(sqrt 2 x) + 20 log10(K / sqrt 2) = 20 log10(K x) (dBV)",
      shown(cRms), 20 * Math.log10(K1 * xr), 0.005);
check("dBV: its unit (1 = dBV)", unitOf(cRms) === "dBV" ? 1 : 0, 1, 0);
check("dBV: LAF of channel 1, the engine's -7.5 dBFS plus 20 log10(K / sqrt 2) (dBV)",
      shown(cLaf), -7.5 + 20 * Math.log10(K1 / Math.SQRT2), 0.05);
check("dBV: a peak kept in dB is shown as its value, K times 0.5 FS, not as a level (V)",
      unitOf(cPeak) === "V" ? shown(cPeak) : NaN, K1 * 0.5, 0.000005);
check("dBV: the peak's unit list holds one entry, V (1 = yes)",
      [...cPeak.querySelectorAll("select")].some(s => s.options.length === 1 && s.options[0].textContent === "V") ? 1 : 0,
      1, 0);
// values in V take the SI prefix that puts them in [1, 1000): K x_rms = 0.884 V reads 883.88 mV, the DC 2.5 mV
check("V: RMS of channel 1, K x_rms (Eq. 75), written in mV (mV)",
      unitOf(cRmsV) === "mV" ? shown(cRmsV) : NaN, K1 * xr * 1e3, 0.000005);
check("V: peak to peak, K times 0.999 FS (V)", unitOf(cPkpk) === "V" ? shown(cPkpk) : NaN, K1 * 0.999, 0.00005);
check("V: the DC, K times 0.001 FS, written in mV (mV)", unitOf(cMean) === "mV" ? shown(cMean) : NaN,
      K1 * 0.001 * 1e3, 0.000005);
check("V: the units read mV, V and mV (1 = yes)",
      unitOf(cRmsV) === "mV" && unitOf(cPkpk) === "V" && unitOf(cMean) === "mV" ? 1 : 0, 1, 0);
check("the crest factor stays a ratio, no unit (ratio)", unitOf(cCrest) === "" ? shown(cCrest) : NaN, Math.SQRT2, 0.00005);
check("the peak frequency stays in Hz (Hz)", unitOf(cPf) === "Hz" ? shown(cPf) : NaN, 1000.00, 0.005);
check("channel 2 has no K: its RMS level stays in dBFS and says so (dBFS)",
      unitOf(c2Rms) === "dBFS" ? shown(c2Rms) : NaN, 20 * Math.log10(Math.SQRT2 * 0.1), 0.0005);
check("and its RMS value stays in FS (FS)", unitOf(c2RmsV) === "FS" ? shown(c2RmsV) : NaN, 0.1, 0.00005);
check("the unit's tooltip says why channel 2 stays in full scale (1 = yes)",
      /Channel 2 has no factor K/.test(c2Rms.querySelector(".meter-value .unit").title) ? 1 : 0, 1, 0);
check("a panel's unit list names the units shown (1 = dBV, V on channel 1; dBFS, FS on channel 2)",
      cRms.querySelector('[data-f="unit"]').options.map(o => o.textContent).join() === "dBV,V" &&
      c2Rms.querySelector('[data-f="unit"]').options.map(o => o.textContent).join() === "dBFS,FS" ? 1 : 0, 1, 0);
check("and keeps the full-scale unit as its value (1 = the stored layout still says dBFS)",
      JSON.parse(cstore["scm.meters.v1"]).panels[0].unit === "dBFS" ? 1 : 0, 1, 0);
clock += 0.1;
C.deliver(metersMsg({}, ch2));
check("the history line keeps full-scale values (dBFS)", C.ev("panels[0].hist.at(-1)"),
      20 * Math.log10(0.5), 1e-9);
check("the trend keeps full-scale values too (dBFS)", C.ev("trend.traces[0].vs[trend.traces[0].vs.length - 1]"),
      20 * Math.log10(0.5), 1e-9);
check("the trend's list names the units shown (1 = RMS and LAF in dBV)",
      C.byId("mt-tr-list").innerHTML.includes("Ch 1 · RMS (dBV)") &&
      C.byId("mt-tr-list").innerHTML.includes("Ch 1 · LAF (dBV)") ? 1 : 0, 1, 0);
const cPlot = C.byId("mt-tr-plot");
cPlot.ctx.texts.length = 0;
C.flush();
check("the trend's axis is labelled dBV, not dBFS (1 = yes)",
      cPlot.ctx.texts.includes("dBV") && !cPlot.ctx.texts.includes("dBFS") ? 1 : 0, 1, 0);
const rangeV = C.ev("trendAuto.get('dBV')");
check("and its range holds the converted values, not the full-scale ones (1 = yes)",
      rangeV && rangeV.ymin <= -7.5 + 20 * Math.log10(K1 / Math.SQRT2) && rangeV.ymax >= 20 * Math.log10(K1 * xr) &&
      rangeV.ymin > -7.5 ? 1 : 0, 1, 0);
const cCsv = csvSplit(C.ev("trendCsv()")).rest;
check("CSV in dBV: the header adds the full-scale value and the calibration (1 = yes)",
      cCsv[0] === "time_utc,seconds,trace,value,unit,value_fs,unit_fs,calibration" ? 1 : 0, 1, 0);
const rmsRow = cCsv.find(r => r.includes('"Channel 1: rms"')).split(",");
check("CSV in dBV: an RMS row's value (dBV)", parseFloat(rmsRow[3]), 20 * Math.log10(K1 * xr), 1e-9);
check("CSV in dBV: its unit, its full-scale value and unit, and the calibration's name (1 = yes)",
      rmsRow[4] === "dBV" && Math.abs(parseFloat(rmsRow[5]) - 20 * Math.log10(0.5)) < 1e-9 && rmsRow[6] === "dBFS" &&
      rmsRow.slice(7).join(",").includes("calibration bench") ? 1 : 0, 1, 0);

// the trend's axes go by the unit shown: channel 2's RMS level stays in dBFS and takes the second axis
const addTraceC = (ch, reading, unit) => {
    C.byId("mt-tr-ch").value = String(ch);
    C.byId("mt-tr-ch").fire("change");
    C.byId("mt-tr-reading").value = reading;
    C.byId("mt-tr-reading").fire("change");
    if (unit) C.byId("mt-tr-unit").value = unit;
    C.byId("mt-tr-add").fire("click");
};
addTraceC(1, "rms", "dBFS");
check("a new trace's unit list names channel 2's units in full scale (1 = dBFS, FS)",
      C.byId("mt-tr-unit").options.map(o => o.textContent).join() === "dBFS,FS" ? 1 : 0, 1, 0);
check("channel 2's RMS level joins as a second axis, in dBFS (traces)", C.ev("trend.traces.length"), 3, 0);
addTraceC(0, "peak_freq", "Hz");
check("a third unit shown is refused, and the reason names dBV and dBFS (1 = yes)",
      C.ev("trend.traces.length") === 3 && C.byId("mt-tr-info").textContent.includes("two axes, in dBV and dBFS")
      ? 1 : 0, 1, 0);
choose("fs");
addTraceC(0, "peak_freq", "Hz");
check("in full scale the three levels share one axis, and the peak frequency joins (traces)", C.ev("trend.traces.length"),
      4, 0);
choose("dbv");
{
    const chip = C.byId("mt-tr-list").children.find(e => e.textContent.startsWith("Ch 1 · Peak frequency"));
    check("MTR-11: back in dBV the third unit's trace keeps a chip of its usual text, 'Ch 1 · Peak frequency (Hz)' (1 = yes)",
          chip && chip.textContent === "Ch 1 · Peak frequency (Hz)" ? 1 : 0, 1, 0);
    check("MTR-11: in the disabled colour, the reason in its title (1 = yes)",
          chip && /\bnot-drawn\b/.test(chip.className) &&
          /Not drawn: the plot has two axes, in dBV and dBFS/.test(chip.title) ? 1 : 0,
          1, 0);
    const style = pageHtml.slice(pageHtml.indexOf("<style>"), pageHtml.indexOf("</style>"));
    check("MTR-11: the chip list keeps room for two rows of chips (px)",
          parseFloat((/\.trend-list \{[^}]*min-height:\s*(\d+)px/.exec(style) || [])[1]), 44, 0);
}
clock += 0.1;
C.deliver(metersMsg({}, ch2));  // a value for channel 2's new trace, so that its axis has a range to draw
cPlot.ctx.texts.length = 0;
C.flush();
check("and the plot draws the dBV and dBFS axes only (1 = yes)",
      cPlot.ctx.texts.includes("dBV") && cPlot.ctx.texts.includes("dBFS") && !cPlot.ctx.texts.includes("Hz") ? 1 : 0,
      1, 0);

choose("dbu");
check("dBu: RMS level of channel 1, the dBV value plus 2.2185 dB (Eq. 76) (dBu)", shown(cRms),
      20 * Math.log10(K1 * xr) + DBU, 0.005);
check("dBu: the units read dBu for the levels and V, here mV, for the values (1 = yes)",
      unitOf(cRms) === "dBu" && unitOf(cLaf) === "dBu" && unitOf(cRmsV) === "mV" ? 1 : 0, 1, 0);
check("dBu: LAF of channel 1 (dBu)", shown(cLaf), -7.5 + 20 * Math.log10(K1 / Math.SQRT2) + DBU, 0.05);
check("dBu: the RMS value is still K x_rms (mV)", shown(cRmsV), K1 * xr * 1e3, 0.000005);

choose("spl");
check("SPL: RMS level of channel 1, 20 log10(sqrt 2 x) + L_FS (Eq. 79) (dB SPL)", shown(cRms),
      20 * Math.log10(0.5) + LFS1, 0.005);
check("SPL: LAF of channel 1, -7.5 + L_FS (dB SPL)", shown(cLaf), -7.5 + LFS1, 0.05);
check("SPL: RMS value in Pa, x sqrt 2 p0 10^(L_FS / 20) (Pa)", shown(cRmsV),
      xr * Math.SQRT2 * P0 * 10 ** (LFS1 / 20), 0.000005);
check("SPL: the units read dB SPL and Pa (1 = yes)",
      unitOf(cRms) === "dB SPL" && unitOf(cLaf) === "dB SPL" && unitOf(cRmsV) === "Pa" ? 1 : 0, 1, 0);
check("SPL: channel 2 stays in dBFS, and the tooltip names the missing L_FS (1 = yes)",
      unitOf(c2Rms) === "dBFS" && /L_FS/.test(c2Rms.querySelector(".meter-value .unit").title) ? 1 : 0, 1, 0);

choose("dbv");
C.deliver(stateWith(calOf(2 * K1, LFS1)));
check("a new K redraws at once, before the next meters message (V)", shown(cRmsV), 2 * K1 * xr, 0.000005);
C.deliver(stateWith(calOf(2 * K1, LFS1, {volume_ok: false, volume_message: "Windows' input volume differs from the file's"})));
const warn = C.body.querySelector(".units-warning");
check("the volume warning shows beside the units list (1 = yes)",
      warn && !warn.hidden && warn.textContent === "Windows' input volume differs from the file's." ? 1 : 0, 1, 0);
check("it is written into the status strip's reserved cell, with the full text as its title (1 = yes)",
      warn === C.byId("mt-units-warn") && warn.title === "Windows' input volume differs from the file's." ? 1 : 0, 1, 0);
check("no element is added after the units list, so the toolbar keeps its items (1 = none)",
      C.body.querySelectorAll(".units-warning").length === 1 ? 1 : 0, 1, 0);
C.deliver(stateWith(calOf(null, null)));
check("a calibration without K: the warning's cell is emptied but kept, not hidden (1 = yes)",
      !warn.hidden && warn.textContent === "" && warn.title === "" ? 1 : 0, 1, 0);
check("a calibration without K: the page falls back to full scale (1 = RMS in dBFS, list full scale alone)",
      unitOf(cRms) === "dBFS" && units.options.map(o => o.value).join() === "fs" ? 1 : 0, 1, 0);
check("and its value is the full-scale one again (dBFS)", shown(cRms), 20 * Math.log10(0.5), 0.005);
check("the choice is kept for a calibration that allows it again (1 = still dbv in storage)",
      cstore["scm-ui:/meters:units"] === "dbv" ? 1 : 0, 1, 0);
const D = openPage(cstore);
D.socket.onopen();
D.deliver(metersMsg({}, ch2));
check("a reloaded page shows full scale until a calibration comes (1 = RMS in dBFS)",
      unitOf(D.panels()[0]) === "dBFS" ? 1 : 0, 1, 0);
D.deliver(stateWith(calOf(K1, LFS1)));
check("and its kept choice, dBV, once one does (dBV)",
      D.byId("mt-units").value === "dbv" && unitOf(D.panels()[0]) === "dBV" ? shown(D.panels()[0]) : NaN,
      20 * Math.log10(K1 * xr), 0.005);

// ---- SI prefixes on values in V and Pa (units.js, CalUnits.prefix) --------------------------------------------------
// A value in V or Pa is written with the prefix that puts it in [1, 1000); a panel keeps the prefix it showed last
// while the value stays within 0.9 to 1100 of it; the trend's axis takes the prefix of its range; the trend's CSV keeps
// V and Pa. A fresh page with its own storage and the stand-in calibration, channel 1 at small rms values x (K x in V, so
// 0.0008 FS is 2 mV), channel 2 at 0.0004 FS with no factor.
console.log("SI prefixes");
const estore = {};
const E = openPage(estore);
E.socket.onopen();
const eUnits = E.byId("mt-units");
const chooseE = sys => { eUnits.value = sys; eUnits.fire("change"); };
const small = x => {  // a meters message with channel 1 at rms x and peak sqrt 2 x, a sine
    clock += 0.1;
    E.deliver(metersMsg({rms: x, peak: Math.SQRT2 * x}, {rms: 0.0004, levels: channel().levels}));
};
const addE = (ch, reading, unit, digits) => {
    E.byId("mt-add-ch").value = String(ch);
    E.byId("mt-add-reading").value = reading;
    E.byId("mt-add").fire("click");
    const p = E.panels()[E.panels().length - 1];
    if (unit) setting(p, "unit", unit);
    if (digits !== undefined) setting(p, "digits", String(digits));
    return p;
};
// the width of a panel's fixed-width box, in characters of the monospaced font
const boxWidth = p => parseInt(p.querySelector(".meter-value .num .fw").style.width, 10);
small(0.0008);
// added in full scale, where a peak still offers dBFS (under physical units it offers its value alone)
const eRmsV = addE(0, "rms", "FS", 4), ePeak = addE(0, "peak", "dBFS", 4), e2RmsV = addE(1, "rms", "FS", 4);
E.deliver(stateWith(calOf(K1, LFS1)));
chooseE("dbv");
check("dBV: an RMS value of 2 mV, K x with x = 0.0008 FS, reads 2.0000 mV (mV)",
      unitOf(eRmsV) === "mV" ? shown(eRmsV) : NaN, K1 * 0.0008 * 1e3, 0.00005);
check("its box holds a sign, three integer digits and four decimals, a number in [1, 1000) (characters)",
      boxWidth(eRmsV), 1 + 3 + 1 + 4, 0);
check("a peak kept in dB reads as its value with a prefix, K sqrt 2 x (mV)",
      unitOf(ePeak) === "mV" ? shown(ePeak) : NaN, K1 * Math.SQRT2 * 0.0008 * 1e3, 0.00005);
check("channel 2 stays in full scale and takes no prefix: 0.0004 FS, not 400 µFS (FS)",
      unitOf(e2RmsV) === "FS" ? shown(e2RmsV) : NaN, 0.0004, 0.00005);
small(0.00038);  // K x = 0.95 mV
check("just below 1 mV the panel keeps mV, 0.9500 mV rather than 950 µV (mV)",
      unitOf(eRmsV) === "mV" ? shown(eRmsV) : NaN, K1 * 0.00038 * 1e3, 0.00005);
const eFresh = addE(0, "rms", "FS", 4);
check("a new panel with the same value has no prefix to keep and writes 950.0000 µV (µV)",
      unitOf(eFresh) === "µV" ? shown(eFresh) : NaN, K1 * 0.00038 * 1e6, 0.00005);
eFresh.querySelector(".meter-close").fire("click");
small(0.0002);  // K x = 0.5 mV, below 0.9 mV
check("a clear change, to 0.5 mV, switches to µV: 500.0000 µV (µV)",
      unitOf(eRmsV) === "µV" ? shown(eRmsV) : NaN, K1 * 0.0002 * 1e6, 0.00005);
check("and the box keeps its width when the prefix changes (characters)", boxWidth(eRmsV), 1 + 3 + 1 + 4, 0);
small(0.0008);  // K x = 2 mV, beyond 1100 µV
check("back at 2 mV the panel switches to mV again (mV)", unitOf(eRmsV) === "mV" ? shown(eRmsV) : NaN, 2, 0.00005);
check("the prefix shown last is not stored with the layout (1 = yes)",
      JSON.parse(estore["scm.meters.v1"]).panels.every(p => !("lastPrefix" in p)) ? 1 : 0, 1, 0);

chooseE("spl");
check("SPL: the same 0.0008 FS, x sqrt 2 p0 10^(L_FS / 20) = 22.6 mPa, reads in mPa (mPa)",
      unitOf(eRmsV) === "mPa" ? shown(eRmsV) : NaN, 0.0008 * Math.SQRT2 * P0 * 10 ** (LFS1 / 20) * 1e3, 0.00005);
check("in mPa the box has the same width (characters)", boxWidth(eRmsV), 1 + 3 + 1 + 4, 0);

// the trend: an RMS value trace of channel 1 in V beside the default RMS and LAF levels in dBV, at 2 mV and 2.25 mV
chooseE("dbv");
E.byId("mt-tr-ch").value = "0";
E.byId("mt-tr-ch").fire("change");
E.byId("mt-tr-reading").value = "rms";
E.byId("mt-tr-reading").fire("change");
E.byId("mt-tr-unit").value = "FS";
E.byId("mt-tr-add").fire("click");
check("the RMS value joins the trend as a second axis, in V (traces)",
      E.ev("trend.traces.length === 3 && unitLabel(trend.traces[2].unit, 0, 'rms') === 'V' ? 3 : 0"), 3, 0);
small(0.0008);
small(0.0009);
const ePlot = E.byId("mt-tr-plot"), eTexts = () => ePlot.ctx.texts;
const MV_TICKS = ["1.9", "2.0", "2.1", "2.2", "2.3", "2.4"];  // niceRange(2.0, 2.25 mV, 5): 1.9 to 2.4 mV in 0.1 mV
eTexts().length = 0;
E.flush();
const eRange = E.ev("trendAuto.get('V')");
check("the V axis keeps its range in V, so that the traces keep their shape: lower end 1.9 mV (V)",
      eRange ? eRange.ymin : NaN, 0.0019, 1e-12);
check("the right axis is labelled mV, not V (1 = yes)",
      eTexts().includes("mV") && !eTexts().includes("V") ? 1 : 0, 1, 0);
check("and its ticks read 1.9 to 2.4, in mV, not 0.0019 to 0.0024 (1 = yes)",
      MV_TICKS.every(t => eTexts().includes(t)) && !eTexts().includes("0.0019") ? 1 : 0, 1, 0);
const dbIds = E.ev("trend.traces.filter(t => t.unit === 'dBFS').map(t => t.id)");
dbIds.forEach(id => E.byId("mt-tr-list").fire("click", {target: {dataset: {remove: String(id)}}}));
eTexts().length = 0;
E.flush();
check("alone on the plot, the V axis is the left one, labelled mV with the same ticks (1 = yes)",
      E.ev("trend.traces.length") === 1 && eTexts().includes("mV") && !eTexts().includes("V") &&
      MV_TICKS.every(t => eTexts().includes(t)) ? 1 : 0, 1, 0);
// a CSV row: time, seconds, the trace in words (quoted, it may hold commas), value, unit, and so on
const csvRow = r => /^[^,]*,[^,]*,"(?:[^"]|"")*",([^,]*),([^,]*)/.exec(r);
const eCsv = csvSplit(E.ev("trendCsv()")).rest.slice(1, -1).map(csvRow);
const eLast = eCsv[eCsv.length - 1];
check("CSV: the RMS value trace's last row is 0.00225 in V, not 2.25 in mV (V)",
      eLast && eLast[2] === "V" ? parseFloat(eLast[1]) : NaN, K1 * 0.0009, 1e-12);
check("CSV: every row is in V, none in a prefixed unit (1 = yes)",
      eCsv.length > 0 && eCsv.every(m => m && m[2] === "V") ? 1 : 0, 1, 0);

chooseE("fs");
check("full scale: the RMS value reads 0.0009 FS, no prefix (FS)",
      unitOf(eRmsV) === "FS" ? shown(eRmsV) : NaN, 0.0009, 0.00005);
eTexts().length = 0;
E.flush();
const fsCsv = csvSplit(E.ev("trendCsv()")).rest;
check("full scale: the axis reads FS and the CSV FS, with no prefix (1 = yes)",
      eTexts().includes("FS") && !eTexts().some(t => /^[kmµnp]FS$/.test(t)) &&
      fsCsv[0] === "time_utc,seconds,trace,value,unit" &&
      fsCsv.slice(1, -1).map(csvRow).every(m => m && m[2] === "FS") ? 1 : 0, 1, 0);

// ---- the harmonic readings (interfaces.md, Section 26.6) ---------------------------------------------------------------
// The Harmonics setting in the toolbar, sent on connecting and on every change and kept with the page's settings; the
// table of the readings per channel, "no reading" while the tone is off or changing, the level in the units chosen.
console.log("harmonic readings");
const hstore = {};
const H = openPage(hstore);
H.socket.onopen();
H.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});  // the first state (86.14)
const harmMsgs = () => H.sent.filter(m => m.type === "meters" && m.harmonics);
check("on connecting the setting is sent: off, tone 1 (0), whole periods (1 = yes)",
      harmMsgs().length === 1 && JSON.stringify(harmMsgs()[0].harmonics) === '{"on":false,"tone":0,"window":"periods"}'
      ? 1 : 0, 1, 0);
check("off: the table is hidden, the tone and window lists disabled (1 = yes)",
      H.byId("mt-harm").hidden && H.byId("mt-harm-tone").disabled && H.byId("mt-harm-window").disabled ? 1 : 0, 1, 0);
const hon = H.byId("mt-harm-on");
hon.checked = true;
hon.fire("change");
check("Harmonics ticked: sent on with tone 0 and whole periods (1 = yes)",
      JSON.stringify(harmMsgs().at(-1).harmonics) === '{"on":true,"tone":0,"window":"periods"}' ? 1 : 0, 1, 0);
check("  and kept with the page's settings (1 = yes)",
      JSON.parse(hstore["scm.meters.v1"]).harmonics.on === true ? 1 : 0, 1, 0);
{
    const rows = H.byId("mt-harm-table").querySelectorAll("tr");
    const cells = rows.map(r => r.querySelectorAll("td").map(e => e.textContent).join("|"));
    check(`MTR-16: before any meters message, the header and a row with the message (${cells.join(" / ")}) (1 = yes)`,
          rows.length === 2 && rows[0].querySelectorAll("th").length === 10 && cells[1] === "Ch 1|waiting for the meters"
          ? 1 : 0, 1, 0);
    const heads = rows[0].querySelectorAll("th").map(e => e.textContent);
    check(`MTR-16: each harmonic's column names its unit (${heads.slice(6).join(", ")}) (1 = yes)`,
          heads.slice(6).join() === "2nd (dBc),3rd (dBc),4th (dBc),5th (dBc)" ? 1 : 0, 1, 0);
}
H.byId("mt-harm-tone").value = "2";
H.byId("mt-harm-tone").fire("change");
H.byId("mt-harm-window").value = "hann";
H.byId("mt-harm-window").fire("change");
check("tone 3 and Hann: sent as tone 2 and hann (1 = yes)",
      JSON.stringify(harmMsgs().at(-1).harmonics) === '{"on":true,"tone":2,"window":"hann"}' ? 1 : 0, 1, 0);
const HARM = {reading: true, on: true, freq_hz: 1000.0, level_dbfs: -20.5, phase_deg: 12.5, thd_db: -60.0,
              thd_pct: 0.1, hd_dbc: [-70.0, -61.0, null, -90.0], periods: 100};
const NOREAD = {reading: false, on: true, freq_hz: null, level_dbfs: null, phase_deg: null, thd_db: null, thd_pct: null,
                hd_dbc: [null, null, null, null], periods: null};
H.deliver(metersMsg({harmonics: HARM}, {harmonics: NOREAD}));
// a cell's text with that of the boxes inside it (the stand-in keeps each element's own text apart, trimmed)
const deep = e => [...e.children.map(deep), e.textContent].filter(Boolean).join(" ");
const rowsOf = () => H.byId("mt-harm-table").querySelectorAll("tr").map(r => r.querySelectorAll("td").map(deep));
const hr = rowsOf();
check("the table: a heading row and a row per channel, shown", !H.byId("mt-harm").hidden ? hr.length : -1, 3, 0);
// the fundamental's unit in its heading, every channel being in dBFS (interfaces.md, Section 9.4; ui_audit.md, LAY-3)
const harmHeads = () => H.byId("mt-harm-table").querySelectorAll("th").map(deep);
check("  channel 1: f, the fundamental in dBFS, the phase, THD in dB and %, harmonics 2 to 5 (1 = yes)",
      JSON.stringify(hr[1]) === JSON.stringify(["Ch 1", "1000.00", "-20.50", "12.50", "-60.00", "0.1000", "-70.0",
                                                "-61.0", "-", "-90.0"]) && harmHeads()[2] === "Fundamental (dBFS)" ? 1 : 0,
      1, 0);
console.log(`    (row: ${hr[1].join(" | ")})`);
check(`  channel 2: no reading, naming the tone ("${hr[2][1]}") (1 = yes)`,
      hr[2].length === 2 && hr[2][1] === "no reading (tone 3 off or changing)" ? 1 : 0, 1, 0);
H.deliver(stateWith(calOf(K1, LFS1)));
H.byId("mt-units").value = "dbv";
H.byId("mt-units").fire("change");
const hv = rowsOf()[1];
check("in dBV: the fundamental plus 20 log10(K / sqrt 2) (dBV)", parseFloat(hv[2]), -20.5 + 20 * Math.log10(K1 / Math.SQRT2),
      0.006);
check(`  its unit dBV, in its cell or in the heading ("${hv[2]}", "${harmHeads()[2]}"; 1 = yes)`,
      / dBV$/.test(hv[2]) || harmHeads()[2] === "Fundamental (dBV)" ? 1 : 0, 1, 0);
H.deliver({type: "state", status: "engine running", level: "ok",
           meters_harmonics: {on: true, tone: 2, window: "hann", active: false, message: "harmonics refused: no meters"}});
check("a refusal from the engine shows beside the setting (1 = yes)",
      H.byId("mt-harm-msg").textContent === "harmonics refused: no meters" ? 1 : 0, 1, 0);
H.deliver(metersMsg({harmonics: null}, {harmonics: null}));
check("an engine without the readings: the table says so (1 = yes)",
      H.byId("mt-harm-table").querySelectorAll("tr").length === 3 &&
      H.byId("mt-harm-table").querySelectorAll("th").length === 10 &&
      rowsOf()[1].join("|") === "Ch 1|this engine gives no harmonic readings" &&
      rowsOf()[2].join("|") === "Ch 2|this engine gives no harmonic readings" ? 1 : 0, 1, 0);
const H2 = openPage(hstore);
H2.socket.onopen();
H2.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});  // a gateway started again
check("a reloaded page keeps the setting: ticked, tone 3, Hann, and sends it (1 = yes)",
      H2.byId("mt-harm-on").checked && H2.byId("mt-harm-tone").value === "2" && H2.byId("mt-harm-window").value === "hann" &&
      JSON.stringify(H2.sent.find(m => m.harmonics).harmonics) === '{"on":true,"tone":2,"window":"hann"}' ? 1 : 0, 1, 0);

// MTR-15: off in the engine vs stale harmonic table; MTR-20: Reset while disconnected keeps history.
H.deliver(metersMsg({harmonics: NOREAD}, {harmonics: NOREAD}));
H.deliver({type: "state", status: "engine running", level: "ok",
           meters_harmonics: {on: false, tone: 2, window: "hann", active: false, message: ""}});
check("MTR-15: harmonics off in engine says so (1 = yes)",
      rowsOf()[1][1] === "off in the engine" ? 1 : 0, 1, 0);
H.deliver(metersMsg({harmonics: HARM}, {harmonics: HARM}));
H.deliver({type: "state", status: "engine running", level: "ok",
           meters_harmonics: {on: true, tone: 2, window: "hann", active: true, message: ""}});
H.socket.readyState = 3;
H.ev("checkStale()");
check("MTR-15: stale harmonic table shows '-' cells (1 = yes)",
      rowsOf()[1].slice(1).every(v => v === "-") ? 1 : 0, 1, 0);
H.ev("panels[0].hist = [1, 2, 3]");
H.byId("mt-reset").fire("click");
check("MTR-20: Reset while disconnected keeps panel history (count)", H.ev("panels[0].hist.length"), 3, 0);
check("MTR-20: disconnected send updates #status (1 = yes)",
      H.byId("status").textContent === "the gateway is not reachable; the last change was not sent" ? 1 : 0, 1, 0);

// ---- replies by origin and kind (interfaces.md, Section 8.3; ui_audit.md, decision 4, MTR-2) -------------------------
// The toolbar shows the gateway's reply to this page's own interval, reset or harmonics request only, and only a
// refusal; a refusal for want of meters goes once meters arrive again.
console.log("replies by origin and kind");
{
    const R = openPage({});
    R.socket.onopen();
    R.deliver({type: "page", id: 12});
    check("the page message is taken: this page is connection 12", R.ev("ScmReplies.page"), 12, 0);
    const st = (meters_message, replies, harm) => {
        const s = {type: "state", status: "engine running", level: "ok", meters_message, meters_interval: 0.1};
        if (harm !== undefined) s.meters_harmonics = {on: true, tone: 2, window: "hann", active: false, message: harm};
        if (replies !== undefined) s.replies = replies;
        R.deliver(s);
        return R.byId("mt-msg");
    };
    let e = st("reset refused: no lock-in", {meters_message: 4});
    check("a refusal of page 4's request: not shown, its slot kept (1 = empty)", e.textContent === "" && !e.hidden ? 1 : 0, 1, 0);
    e = st("reset refused: no lock-in", {meters_message: 12});
    check("the same refusal of this page's request: shown, error colour (1 = yes)",
          e.textContent === "reset refused: no lock-in" && /status-error/.test(e.className) ? 1 : 0, 1, 0);
    e = st("reset refused: no lock-in", {});
    check("no tag in a tagging state, the gateway's own: shown (1 = yes)",
          e.textContent === "reset refused: no lock-in" ? 1 : 0, 1, 0);
    e = st("reset refused: no lock-in", {meters_message: -2});
    check("a reply tagged -2, a request over an HTTP route: not shown (1 = empty)", e.textContent === "" ? 1 : 0, 1, 0);
    e = st("reset refused: no lock-in");
    check("a state without replies: shown as before (1 = yes)", e.textContent === "reset refused: no lock-in" ? 1 : 0, 1, 0);
    e = st("Leq and holds started again", {meters_message: 12});
    check("this page's plain 'Leq and holds started again': not shown (1 = empty; MTR-2)", e.textContent === "" ? 1 : 0, 1, 0);
    clock += 1;
    e = st("interval refused: no meters", {meters_message: 12});
    check("'interval refused: no meters' of this page's request: shown (1 = yes)",
          e.textContent === "interval refused: no meters" ? 1 : 0, 1, 0);
    clock += 1;
    R.deliver(metersMsg());
    e = st("interval refused: no meters", {meters_message: 12});
    check("once meters arrive again, the 'no meters' refusal goes (1 = empty; MTR-2)", e.textContent === "" ? 1 : 0, 1, 0);
    st("", {"meters_harmonics.message": 4}, "harmonics refused: no meters");
    check("the harmonics' refusal of page 4's request: not shown (1 = empty)",
          R.byId("mt-harm-msg").textContent === "" ? 1 : 0, 1, 0);
    st("", {}, "harmonics refused: no meters");
    check("the harmonics' refusal without a tag in a tagging state (a new engine without meters): shown (1 = yes)",
          R.byId("mt-harm-msg").textContent === "harmonics refused: no meters" ? 1 : 0, 1, 0);
    clock += 1;
    R.deliver(metersMsg());
    st("", {}, "harmonics refused: no meters");
    check("  and gone once meters arrive again (1 = empty; MTR-2)", R.byId("mt-harm-msg").textContent === "" ? 1 : 0, 1, 0);
    clock += 1;
    // the gateway's words since MTR-4: the engine's "meters are off (code 80)" without its command code (meters.cpp,
    // page_reply; gateway/checks/data/filter_meters.json)
    st("", {"meters_harmonics.message": 12}, "harmonics refused: meters are off");
    check("the harmonics' refusal of this page's request: shown, with no command code (1 = yes)",
          R.byId("mt-harm-msg").textContent === "harmonics refused: meters are off" &&
          R.byId("mt-harm-msg").title === "harmonics refused: meters are off" ? 1 : 0, 1, 0);
}
// MTR-18: the Units choice has an information icon, as on the other pages with units.
console.log("the units' information icon, the stale clock from the connection, the readout's reasons");
const unitsLabel = A.byId("mt-units").parentNode.querySelectorAll("label").find(l => l.textContent === "Units");
const unitsIcon = unitsLabel && unitsLabel.querySelector("button.info");
const unitsPop = A.byId("mt-units-about");
check("MTR-18: an information icon in the Units label, naming its bubble (1 = yes)",
      unitsIcon && unitsIcon.id === "mt-units-about-i" && unitsIcon.dataset.info === "mt-units-about" ? 1 : 0, 1, 0);
check("MTR-18: the bubble says how the readings convert and where the factors are set (1 = yes)",
      unitsPop && /info-pop/.test(unitsPop.className) && /Calibration page/.test(unitsPop.textContent) &&
      /Volts \(dBV, V\), Volts \(dBu, V\) and Pascals \(dB SPL, Pa\)/.test(unitsPop.textContent) ? 1 : 0, 1, 0);

// MTR-21: a page to which no meters message comes says so a few intervals after it connected.
const S = openPage({});
const hhmmss = s => new Date(s * 1000).toTimeString().slice(0, 8);
const connectedAt = clock;
S.socket.onopen();
clock += 1;
S.ev("checkStale()");
check("MTR-21: 1 s after connecting with no meters yet: nothing said (1 = empty)", S.byId("mt-info").textContent === "" ? 1 : 0,
      1, 0);
clock += 2;
S.ev("checkStale()");
check(`MTR-21: 3 s after connecting: "${S.byId("mt-info").textContent}" in the error colour (1 = yes)`,
      S.byId("mt-info").textContent === `no data since ${hhmmss(connectedAt)}: nothing from the engine` &&
      /status-error/.test(S.byId("mt-info").className) ? 1 : 0, 1, 0);
S.deliver(metersMsg());
check("MTR-21: the first meters message clears it (1 = the info line, not in the error colour)",
      /^Leq and Max \(Fast\) over/.test(S.byId("mt-info").textContent) && !/status-error/.test(S.byId("mt-info").className) ? 1 : 0,
      1, 0);

// MTR-28: readouts that stopped coming, and a lost connection.
S.deliver(READOUT);
const readAt = clock;
const sPf = S.panels().find(p => titleOf(p) === "Ch 1 · Peak frequency");
check("MTR-28: a live readout: a value, no reason (1 = yes)", !Number.isNaN(shown(sPf)) && whyOf(sPf) === "" ? 1 : 0, 1, 0);
clock += 3;
S.ev("checkStale()");
check(`MTR-28: readouts stopped 3 s ago: "${whyOf(sPf)}" (1 = names the time of the last)`,
      Number.isNaN(shown(sPf)) && whyOf(sPf) === `No measurement from the gateway since ${hhmmss(readAt)}` ? 1 : 0, 1, 0);
S.socket.readyState = 3;
S.ev("checkStale()");
check(`MTR-28: the connection lost: "${whyOf(sPf)}" (1 = says the gateway is not reachable)`,
      whyOf(sPf) === "The gateway is not reachable" ? 1 : 0, 1, 0);

// MTR-9: a panel's number fitted to the panel. The page sets the widths of the number's box and of its unit in
// characters; the stylesheet's container query sizes the number from them. Model of that rule, with its constants read
// from meters.html: size = clamp(12, (W - 6 - unit * 9.8) / (0.61 * num), 32) px; the row's width is then
// num * 0.61 * size + 6 + unit * 9.8 px, which must fit the panel's 196 px of content at its least width (210 px
// minus its padding and outline), for the cases the audit names.
console.log("MTR-9: the value fitted to its panel; MTR-13: the trend's margins from its labels");
{
    const style = pageHtml.slice(pageHtml.indexOf("<style>"), pageHtml.indexOf("</style>"));
    const valueRule = (/\.meter-value \{([^}]*)\}/.exec(style) || [])[1] || "";
    const f = /clamp\((\d+)px, calc\(\(100cqi - (\d+)px - var\(--unit-ch, 0\) \* ([\d.]+)px\) \/ \(([\d.]+) \* var\(--num-ch, 8\)\)\), (\d+)px\)/
        .exec(valueRule);
    check("MTR-9: the value's size is the container query's rule, the panel its container (1 = yes)",
          f && /\.meter \{[^}]*container-type:\s*inline-size/.test(style) ? 1 : 0, 1, 0);
    const [lo, gap, unitPx, charEm, hi] = f ? f.slice(1).map(Number) : [12, 6, 9.8, 0.61, 32];
    const size = (W, num, unit) => Math.min(hi, Math.max(lo, (W - gap - unit * unitPx) / (charEm * num)));
    const row = (W, num, unit) => num * charEm * size(W, num, unit) + gap + unit * unitPx;
    for (const [what, num, unit] of [["peak frequency, 2 decimals, Hz", 8, 2], ["RMS in dBFS, 4 decimals", 9, 4],
                                     ["RMS in mPa, 4 decimals", 9, 3], ["sound level in dB SPL, 2 decimals", 7, 6]])
        check(`MTR-9: ${what}: the row's width within 196 px (px; number ${size(196, num, unit).toFixed(1)} px)`,
              Math.min(row(196, num, unit), 196), row(196, num, unit), 1e-9);
    const P = openPage({});
    P.socket.onopen();
    P.deliver(metersMsg());
    const rmsP = P.panels().find(p => titleOf(p) === "Ch 1 · RMS");
    setting(rmsP, "digits", "4");
    const box = rmsP.querySelector(".meter-value");
    check(`MTR-9: RMS in dBFS with 4 decimals: the widths set (num ${box.style["--num-ch"]}, unit ${box.style["--unit-ch"]}; 1 = 9 and 4)`,
          box.style["--num-ch"] === "9" && box.style["--unit-ch"] === "4" ? 1 : 0, 1, 0);
    const pfP = P.panels().find(p => titleOf(p) === "Ch 1 · Peak frequency");
    P.deliver(READOUT);
    const pbox = pfP.querySelector(".meter-value");
    check(`MTR-9: peak frequency with 2 decimals: the widths set (num ${pbox.style["--num-ch"]}, unit ${pbox.style["--unit-ch"]}; 1 = 8 and 2)`,
          pbox.style["--num-ch"] === "8" && pbox.style["--unit-ch"] === "2" ? 1 : 0, 1, 0);
    check("MTR-9: the stored layout does not keep the widths (1 = no 'chars')",
          !Object.values(JSON.parse(P.ev("localStorage.getItem(STORE)")).panels).some(p => "chars" in p) ? 1 : 0, 1, 0);

    // MTR-13: a trend of the peak frequency near 1000.005 Hz; its tick labels are wider than the 60 px margin left
    // for the usual labels, and the margin follows them (labelMargin in plot.js: the widest label, 6 px to the plot,
    // 4 px to the edge; 7.2 px a character where the stand-in canvas does not measure).
    for (const id of P.ev("trend.traces.map(t => t.id)")) P.byId("mt-tr-list").fire("click", {target: {dataset: {remove: String(id)}}});
    P.byId("mt-tr-ch").value = "0";
    P.byId("mt-tr-reading").value = "peak_freq";
    P.byId("mt-tr-reading").fire("change");
    P.byId("mt-tr-add").fire("click");
    for (const f1 of [1000.004, 1000.006, 1000.005]) {
        clock += 0.2;
        P.deliver(Object.assign({}, READOUT, {measurements: {spectrum: [{f1_hz: f1}], waveform: []}}));
    }
    const tp = P.byId("mt-tr-plot");
    tp.ctx.texts.length = 0;
    P.flush();
    const labels = tp.ctx.texts.filter(t => /^1000\.\d+$/.test(t));
    const widest = Math.max(...labels.map(t => t.length));
    check(`MTR-13: the axis labels read ${labels.join(", ")}`, labels.length >= 2 ? 1 : 0, 1, 0);
    check("MTR-13: the left margin holds the widest label (px, 7.2 a character + 10)", P.ev("trendPlot.m.l"),
          Math.max(60, Math.ceil(widest * 7.2 + 10)), 0);
    check("MTR-13: wider than the fixed 60 px it was (1 = yes)", P.ev("trendPlot.m.l") > 60 ? 1 : 0, 1, 0);
    check("MTR-13: one axis: the right margin stays 16 px (px)", P.ev("trendPlot.m.r"), 16, 0);
    check("MTR-13: labelMargin keeps the least margin for short labels (px)", P.ev("labelMargin(trendPlot, ['-20', '0'], 60)"),
          60, 0);
    // Section 9.9: with a key the margin never shrinks while the key stays; another key starts from its own labels
    check("Section 9.9: a key keeps the widest margin drawn under it ('-0.00004', then '0' and '1'; px)",
          P.ev("labelMargin(trendPlot, ['-0.00004'], 60, 'k'), labelMargin(trendPlot, ['0', '1'], 60, 'k')"),
          Math.ceil(8 * 7.2 + 10), 0);
    check("Section 9.9: another key starts from its own labels (px)",
          P.ev("labelMargin(trendPlot, ['0', '1'], 60, 'k2')"), 60, 0);
}

// ---- the histogram of the samples (histogram.js; interfaces.md, Section 29) --------------------------------------------
console.log("the histogram of the samples");
{
    const histJs = scripts.find(([f]) => f === "histogram.js")[1];
    const H = openPage({});
    const lookedH = [...histJs.matchAll(/\$\("([\w-]+)"\)/g)].map(m => m[1]);
    const missingH = [...new Set(lookedH)].filter(id => !H.byId(id));
    check(`every element histogram.js looks up exists in meters.html (missing: ${missingH.join(", ") || "none"})`,
          missingH.length, 0, 0);
    H.socket.onopen();
    // the first state: a gateway no page has set the histogram of (seq 0) gets this page's settings (plan Section 86.14)
    H.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null,
               histogram: {bins: 256, lo: -1, hi: 1, window_s: 0, hold: false, seq: 0, message: ""}});
    const views = () => H.sent.filter(m => m.type === "views").pop();
    check("the panel closed: the views ask for no histogram (1 = none)", views().histogram === false ? 1 : 0, 1, 0);
    const first = H.sent.filter(m => m.type === "histogram").pop();
    check(`on connecting, the page's settings are sent with number 1 (${JSON.stringify(first)})`,
          first && first.seq === 1 && first.bins === 256 && first.lo === -1 && first.hi === 1 && first.window_s === 0 ? 1 : 0, 1, 0);
    H.byId("mt-hist-box").open = true;
    H.byId("mt-hist-box").fire("toggle");
    check("the panel opened: the views ask for the histogram (1 = yes)", views().histogram === true ? 1 : 0, 1, 0);

    // a message of kind 8: 2 channels of 64 bins over full scale, settings number 1; channel 1's bin b holds b samples
    // and 100 lie below the range; channel 2 holds 5 in every bin
    const frame = (seqN, lo, bins, ch0, ch1, held) => {
        const C = 2, buf = new ArrayBuffer(80 + C * 96 + C * bins * 8), dv = new DataView(buf);
        const dx = -2 * lo / bins;
        dv.setUint32(0, 8, true); dv.setUint32(4, C, true); dv.setUint32(8, bins, true); dv.setUint32(12, held ? 1 : 0, true);
        dv.setFloat64(16, lo, true); dv.setFloat64(24, dx, true);
        [seqN, 12.5, 48000, 0, 0, 0].forEach((v, i) => dv.setFloat64(32 + 8 * i, v, true));
        [ch0, ch1].forEach((st, c) => [st.n, st.mean, st.sd, st.rms, st.min, st.max, st.skew, st.exkurt, st.below,
                                        st.above, st.fs, 0].forEach((v, i) => dv.setFloat64(80 + c * 96 + 8 * i, v, true)));
        for (let b = 0; b < bins; b++) {
            dv.setFloat64(80 + C * 96 + b * 8, b, true);
            dv.setFloat64(80 + C * 96 + (bins + b) * 8, 5, true);
        }
        return buf;
    };
    const st0 = {n: 2116, mean: 0.01, sd: 0.1, rms: 0.1005, min: -0.4, max: 0.45, skew: 0.02, exkurt: -0.1, below: 100,
                 above: 0, fs: 0};
    const st1 = {n: 320, mean: -0.002, sd: 0.002, rms: 0.0028, min: -0.01, max: 0.008, skew: 0, exkurt: 0.05, below: 0,
                 above: 0, fs: 0};
    H.socket.onmessage({data: frame(1, -1, 64, st0, st1, false)});
    H.flush();
    check("the message of the settings in force is read (seq 1)", H.ev("ScmHistogram.current ? ScmHistogram.current.seq : -1"), 1, 0);
    check("the channel list: all channels and the two (options)", H.byId("mt-hist-ch").options.length, 3, 0);
    const table = H.byId("mt-hist-stats").innerHTML;
    check("the table has a column per channel (1 = Channel 1 and Channel 2 headed)",
          table.includes("<th>Channel 1</th>") && table.includes("<th>Channel 2</th>") ? 1 : 0, 1, 0);
    check("the table's mean in channel 1, 0.0100 FS (1 = shown)", /<th>Mean<\/th><td[^>]*><span class="fw" style="width:10ch">0\.0100<\/span>/.test(table) ? 1 : 0, 1, 0);
    check("the table's widths in characters (1 = a colgroup of 15ch and 10 + 1 + 2 + 1 ch)",
          table.includes('<col style="width:15ch">') && table.includes('<col style="width:14ch">') ? 1 : 0, 1, 0);
    // Eq. (136): bin 10 of channel 1 holds 10; density 10 / (N dx) with N = 2116 and dx = 2/64; cumulative
    // (100 + 0 + 1 + ... + 10) / N
    const rows = H.ev("ScmHistogram.csv()").split("\r\n");
    const head = rows.find(r => r.startsWith("bin,")).split(",");
    const r10 = rows.find(r => r.startsWith("10,")).split(",").map(Number);
    const col = name => r10[head.indexOf(name)];
    check("CSV: channel 1's count in bin 10", col("count_channel_1"), 10, 0);
    check("CSV: its density, c / (N dx) (per FS)", col("density_channel_1_per_FS"), 10 / (2116 * 2 / 64), 1e-12);
    check("CSV: its cumulative share, (below + counts up to bin 10) / N", col("cumulative_channel_1"), (100 + 55) / 2116, 1e-12);
    check("CSV: bin 10's lower edge, -1 + 10 x 2/64 (FS)", col("lower_fs"), -1 + 10 * 2 / 64, 1e-12);
    const ctx = H.byId("mt-hist-plot").ctx;
    check("the normal curve is drawn dashed (setLineDash called)", (ctx.calls.setLineDash || 0) > 0 ? 1 : 0, 1, 0);
    // channel 1's largest count is 63: the axis to 63 x 1.05 = 66.15, rounded up to a whole step of 10, 70, labelled
    const yc = ctx.texts.filter(t => /^[0-9]+$/.test(t)).map(Number).filter(v => v > 2);
    check(`the counts' axis ends on a labelled tick (largest of ${JSON.stringify(yc)})`, Math.max(...yc), 70, 0);
    const info = H.byId("mt-hist-info").textContent;
    check(`the status fits its 34 characters ("${info}", characters)`, Math.min(info.length, 34), info.length, 0);
    // the cumulative distribution's axis from 0 to 1, whatever the counts' axis was before
    ctx.texts.length = 0;
    H.byId("mt-hist-show").value = "cdf";
    H.byId("mt-hist-show").fire("change");
    H.flush();
    const yt = ctx.texts.filter(t => /^[0-9.]+$/.test(t)).map(Number).filter(v => v <= 2);
    check(`the cumulative distribution's axis ends at 1 (largest tick of ${JSON.stringify(yt)})`, Math.max(...yt), 1, 0);
    H.byId("mt-hist-show").value = "counts";
    H.byId("mt-hist-show").fire("change");
    H.flush();

    // an older message (number 0) is not taken; a newer one (another page's settings, number 5) is, and the lists follow
    H.socket.onmessage({data: frame(0, -0.5, 64, st0, st1, false)});
    check("a message of earlier settings (number 0) is not taken", H.ev("ScmHistogram.current.seq"), 1, 0);
    H.socket.onmessage({data: frame(5, -0.1, 128, st0, st1, true)});
    check("another page's newer settings (number 5) are taken", H.ev("ScmHistogram.current.seq"), 5, 0);
    check(`  and the range follows them ("${H.byId("mt-hist-span").value}")`, H.byId("mt-hist-span").value === "0.1" ? 1 : 0, 1, 0);
    check(`  and the bins ("${H.byId("mt-hist-bins").value}")`, H.byId("mt-hist-bins").value === "128" ? 1 : 0, 1, 0);
    check("  and Hold (1 = ticked)", H.byId("mt-hist-hold").checked ? 1 : 0, 1, 0);

    // Fit: the smallest span holding |mean| + 6 deviations of every channel shown: channel 2 alone, 0.002 + 0.012 = 0.014
    // -> 0.02; both channels, 0.01 + 0.6 = 0.61 -> 1
    H.byId("mt-hist-ch").value = "1";
    H.byId("mt-hist-ch").fire("change");
    check("Fit with channel 2 shown: the span 0.02 FS", H.ev("ScmHistogram.fitSpan()"), 0.02, 0);
    H.byId("mt-hist-fit").fire("click");
    const fitMsg = H.sent.filter(m => m.type === "histogram").pop();
    check(`Fit sends the span, numbered after 5 (${JSON.stringify(fitMsg)})`,
          fitMsg.lo === -0.02 && fitMsg.hi === 0.02 && fitMsg.seq === 6 ? 1 : 0, 1, 0);
    H.byId("mt-hist-ch").value = "all";
    H.byId("mt-hist-ch").fire("change");
    H.socket.onmessage({data: frame(6, -0.02, 128, st0, st1, false)});
    check("Fit with both channels shown: full scale", H.ev("ScmHistogram.fitSpan()"), 1, 0);
    H.byId("mt-hist-clear").fire("click");
    check("Clear sends the action (1 = yes)", H.last().type === "histogram" && H.last().action === "clear" ? 1 : 0, 1, 0);
    H.byId("mt-hist-hold").checked = true;
    H.byId("mt-hist-hold").fire("change");
    check("Hold sends hold: true (1 = yes)", H.last().hold === true ? 1 : 0, 1, 0);
    H.deliver({type: "state", status: "engine running", level: "ok",
               histogram: {bins: 128, lo: -0.02, hi: 0.02, window_s: 0, hold: true, seq: 7,
                           message: "range refused: from -1 to 1 FS, its low end below its high end"}});
    check("the gateway's refusal is shown (1 = in its cell)",
          H.byId("mt-hist-msg").textContent.startsWith("range refused") ? 1 : 0, 1, 0);
    H.byId("mt-hist-box").open = false;
    H.byId("mt-hist-box").fire("toggle");
    check("the panel closed again: no histogram asked for (1 = none)", views().histogram === false ? 1 : 0, 1, 0);
}

console.log("series storage and reduction");
const storage = A.ev(`(() => {
    const d = new Series();
    for (let i = 0; i < 1800; ++i) d.push(i, 2 * i);
    d.dropBefore(1600);
    for (let i = 1800; i < 2300; ++i) d.push(i, 2 * i);
    const r = new Ring(3);
    for (const v of [4, -3, 2, 1, null]) r.push(v);
    return [d.length, d.t[d.a], d.v[d.b - 1], r.range().lo, r.range().hi, r.finite];
})()`);
check("trend keeps every sample after growth and compaction", storage[0], 700, 0);
check("trend retains the first kept timestamp", storage[1], 1600, 0);
check("trend retains the last value", storage[2], 4598, 0);
check("history ring forgets its old minimum", storage[3], 1, 0);
check("history ring forgets its old maximum", storage[4], 2, 0);
check("history ring excludes missing readings", storage[5], 2, 0);

// ---- the gateway's log behind the trend's Save CSV (plan Section 55; interfaces.md, Section 19.7) ---------------------
console.log("the gateway's log of the trend's traces");
const check_text_eq = (name, value, ref) => check(`${name} (value ${value}, reference ${ref}; 1 = equal)`, value === ref ? 1 : 0, 1, 0);
const lstore = {};
const L = openPage(lstore);
L.socket.onopen();
L.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});  // the first state (86.14)
const logMsgs = () => L.sent.filter(m => m.type === "meters" && m.log_traces);
const firstLog = logMsgs()[0];
check("on connecting the page names its trend traces to the gateway (traces)", firstLog ? firstLog.log_traces.length : -1,
      L.ev("trend.traces.length"), 0);
check("  after the interval and the harmonics, so that their order stays (1 = yes)",
      L.sent.indexOf(firstLog) > L.sent.findIndex(m => m.type === "meters" && m.harmonics) ? 1 : 0, 1, 0);
check_text_eq("  each with its key, reading, channel, unit, weighting, time and title",
      JSON.stringify(firstLog && firstLog.log_traces[1]),
      JSON.stringify({key: "level|0|dBFS|a|f", reading: "level", ch: 0, unit: "dBFS", weighting: "a", time: "f",
                      title: "Channel 1: sound level, A weighting, Fast time weighting"}));
L.ev("removeTrace(trend.traces[0].id)");
check("a trace removed: the list again, one shorter (traces)", logMsgs().length === 2 ? logMsgs()[1].log_traces.length : -1,
      1, 0);
L.ev("viewsChanged()");
check("  and not again while it stays the same (messages)", logMsgs().length, 2, 0);
L.deliver({type: "state", status: "engine running", level: "ok"});
check("a gateway without the log: the line says Save CSV writes this page's hour, the length is off (1 = yes)",
      L.byId("mt-log-info").textContent === "Save CSV writes this page's last hour (the gateway keeps no log)" &&
      L.byId("mt-log-h").disabled === true ? 1 : 0, 1, 0);
// the log's length and status sit in the trend's tools right of Clear CSV, in no folding box (plan Section 55.5)
const toolsHtml = pageHtml.slice(pageHtml.indexOf('id="mt-tr-ch"'), pageHtml.indexOf('id="mt-tr-list"'));
const toolAt = id => toolsHtml.indexOf(`id="${id}"`);
check("the log's length and its two status lines follow Clear CSV in the trend's tools, no folding box (1 = yes)",
      toolAt("mt-log-clear") > 0 && toolAt("mt-log-clear") < toolAt("mt-log-h") &&
      toolAt("mt-log-h") < toolAt("mt-log-info") && toolAt("mt-log-info") < toolAt("mt-log-err") &&
      !toolsHtml.includes("<details") && !pageHtml.includes("mt-log-box") && !pageHtml.includes("mt-log-sum") ? 1 : 0,
      1, 0);
check("  the trend's replies in its plot's heading, not on a line of their own under the tools (1 = yes)",
      toolAt("mt-tr-info") === -1 &&
      /<div class="plot-head"><span id="mt-tr-info"[^>]*><\/span><\/div>\s*<canvas id="mt-tr-plot">/.test(pageHtml) ? 1 : 0,
      1, 0);
const logState = over => ({type: "state", status: "engine running", level: "ok",
                           meters_log: Object.assign({seconds: 36000, kept: 1234, bytes: 5.2e6, traces: 1, error: ""},
                                                     over || {})});
L.deliver(logState());
check("the gateway's log: 10 h in the length's box, which is on (1 = yes)",
      L.byId("mt-log-h").value === "10" && L.byId("mt-log-h").disabled === false ? 1 : 0, 1, 0);
check("  the values kept, the traces and the megabytes on disk, as text and not as markup (1 = yes)",
      L.byId("mt-log-info").textContent === "1234 values kept, 1 trace logged now, 5.2 MB on disk" &&
      L.byId("mt-log-info").title === "1234 values kept, 1 trace logged now, 5.2 MB on disk" &&
      (L.byId("mt-log-info").innerHTML.match(/class="fw"/g) || []).length === 2 ? 1 : 0, 1, 0);
const nBlobs = L.blobs.length, nCreated = (L.created || []).length;
L.byId("mt-tr-csv").fire("click");
const link = (L.created || [])[nCreated];
check("Save CSV takes the gateway's log from disk, in full scale (1 = yes)",
      link && link.href === "/api/trace/meters_log.csv" && link.clicked === 1 && L.blobs.length === nBlobs ? 1 : 0, 1, 0);
L.deliver(logState({kept: 0}));
L.byId("mt-tr-csv").fire("click");
check("  with nothing kept anywhere it says so (1 = yes)", L.byId("mt-tr-info").textContent === "Nothing to save yet." ? 1 : 0,
      1, 0);
L.deliver(logState({error: "the log could not be written to D:/data/meters_log (the disk may be full)"}));
check("a log that cannot be written: the reason on its own line (1 = yes)",
      L.byId("mt-log-err").textContent === "The log could not be written to D:/data/meters_log (the disk may be full). " +
      "Save CSV writes the last hour this page holds." ? 1 : 0, 1, 0);
L.ev("trendSample('meters')");
L.deliver(metersMsg());
L.byId("mt-tr-csv").fire("click");
check("  and Save CSV writes this page's own hour (1 = a Blob)", L.blobs.length === nBlobs + 1 ? 1 : 0, 1, 0);
check("  saying so, with no time of the error known (1 = yes)", L.byId("mt-tr-info").textContent ===
      "Saved this page's last hour only: the log on disk stopped at an unknown time with a write error." ? 1 : 0, 1, 0);
// with the time of the first value not written (framework_plan.md, Section 138): the line and the file's header
L.deliver(logState({error: "the log could not be written to D:/data/meters_log (the disk may be full)",
                    error_time: Date.UTC(2025, 11, 13, 5, 6, 7) / 1000}));
L.byId("mt-tr-csv").fire("click");
const stoppedAt = L.ev("CsvTime.iso(Date.UTC(2025, 11, 13, 5, 6, 7) / 1000)");
check("  with its time: the line names it (1 = yes)", L.byId("mt-tr-info").textContent ===
      `Saved this page's last hour only: the log on disk stopped at ${stoppedAt.slice(11, 19)} with a write error.` ?
      1 : 0, 1, 0);
check("  and the file's header line says what the file holds (1 = yes)",
      L.ev("trendCsv()").split("\r\n").includes("# log_error: the log could not be written to D:/data/meters_log " +
          `(the disk may be full), at ${stoppedAt}; this file holds the Meters page's last hour`) ? 1 : 0, 1, 0);
L.deliver(logState());
const nSent = L.sent.length, nQ = L.confirms.length;
L.answer = false;
L.byId("mt-log-clear").fire("click");
check("Clear CSV asks first; No sends nothing (messages)", L.sent.length - nSent, 0, 0);
check("  the question names the separate buffer (1 = yes)",
      (L.confirms[nQ] || "").startsWith("Delete the gateway's log behind the trend's Save CSV (1234 values)? This cannot be undone.") &&
      (L.confirms[nQ] || "").includes("The trend plot on this page is a separate buffer and keeps its values.") ? 1 : 0, 1, 0);
L.answer = true;
L.byId("mt-log-clear").fire("click");
check("  Yes sends log_clear (1 = yes)", L.sent.length === nSent + 1 && L.sent[nSent].log_clear === true ? 1 : 0, 1, 0);
const hours = L.byId("mt-log-h");
hours.value = "2000";
hours.fire("change");
check("hours above 1000 are held at 1000 and sent in seconds (s)", L.sent[L.sent.length - 1].log_s, 3600000, 0);
check("  the box shows 1000 (1 = yes)", hours.value === "1000" ? 1 : 0, 1, 0);
hours.value = "0.5";
hours.fire("change");
check("half an hour sent as 1800 s (s)", L.sent[L.sent.length - 1].log_s, 1800, 0);
const SEP = "The trend plot on this page and the gateway's log behind the trend's Save CSV are separate buffers: " +
            "each keeps its own values, and clearing one leaves the other.";
check("the hover texts of Save CSV, Clear and Clear CSV say the buffers are separate (1 = yes)",
      ["mt-tr-csv", "mt-tr-clear", "mt-log-clear"].every(id => L.byId(id).title.includes(SEP)) ? 1 : 0, 1, 0);
// Start saving / Stop saving: off when the gateway starts (plan Section 56)
L.deliver(logState({recording: false, kept: 0, bytes: 0}));
check("saving off: the button reads Start saving and is enabled (1 = yes)",
      L.byId("mt-log-rec").textContent === "Start saving" && !L.byId("mt-log-rec").disabled ? 1 : 0, 1, 0);
check("  the line says what Save CSV writes (1 = yes)",
      L.byId("mt-log-info").textContent === "not saving: Save CSV writes the last hour this page holds" ? 1 : 0, 1, 0);
const nBlobs2 = L.blobs.length;
L.byId("mt-tr-csv").fire("click");
check("  Save CSV with nothing recorded writes this page's hour (1 = a Blob)", L.blobs.length === nBlobs2 + 1 ? 1 : 0, 1, 0);
const nRec = L.sent.length;
L.byId("mt-log-rec").fire("click");
check("Start saving sends log_record true (1 = yes)", L.sent.length === nRec + 1 && L.sent[nRec].log_record === true ? 1 : 0, 1, 0);
L.deliver(logState({recording: true}));
check("saving: the button reads Stop saving (1 = yes)", L.byId("mt-log-rec").textContent === "Stop saving" ? 1 : 0,
      1, 0);
L.byId("mt-log-rec").fire("click");
check("Stop saving sends log_record false (1 = yes)", L.sent[L.sent.length - 1].log_record === false ? 1 : 0, 1, 0);
check("the button's hover text: off at the start, kept on stop, continued with a gap (1 = yes)",
      /off when the gateway starts/.test(L.byId("mt-log-rec").title) && /keeps what was written/.test(L.byId("mt-log-rec").title) &&
      /continues it, with a gap/.test(L.byId("mt-log-rec").title) ? 1 : 0, 1, 0);
// under dBV the link names the system of units alone: the gateway converts each value with the calibration of its
// time (framework_plan.md, Section 138)
L.deliver(Object.assign(stateWith(calOf(K1, LFS1)), {meters_log: logState().meters_log}));
L.byId("mt-units").value = "dbv";
L.byId("mt-units").fire("change");
const nC2 = (L.created || []).length;
L.byId("mt-tr-csv").fire("click");
const link2 = (L.created || [])[nC2];
check("dBV: the link names the system alone (1 = ?system=dbv)",
      link2 && link2.href === "/api/trace/meters_log.csv?system=dbv" ? 1 : 0, 1, 0);

// ---- the harmonic fit's readings as meters and trend traces (framework_plan.md, Sections 82.6 and 82.8) -------------
// Both lists offer them; a panel or trace that takes one has the engine compute the fit, also with the Harmonics box
// unticked, which the page keeps as the user left it; the values come from the meters message's harmonics, the dash
// and its reason while the tone is off or changing; a trace is named to the gateway's log and takes values as the
// meters come; with no panel or trace left the fit goes off again.
console.log("the harmonic fit's readings as meters and trend traces");
{
    const fstore = {};
    const F = openPage(fstore);
    F.socket.onopen();
    F.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});  // the first state (86.14)
    const FIT = ["thd_fit", "h2_fit", "h3_fit", "h4_fit", "h5_fit", "fund_fit", "phase_fit"];
    const listOf = id => F.byId(id).options.map(o => o.value);
    check("the fit's seven readings in the lists of meters and of trend traces (1 = yes)",
          FIT.every(k => listOf("mt-add-reading").includes(k) && listOf("mt-tr-reading").includes(k)) ? 1 : 0, 1, 0);
    const labelOf = k => F.byId("mt-add-reading").options.find(o => o.value === k).textContent;
    check(`  named as the fit's, apart from the spectrum's THD ("${labelOf("thd_fit")}", "${labelOf("thd")}") ` +
          "(1 = yes)", labelOf("thd_fit") === "THD (fit)" && labelOf("thd") === "THD" ? 1 : 0, 1, 0);
    const fHarm = () => F.sent.filter(m => m.type === "meters" && m.harmonics);
    check("no fit reading and the box unticked: the fit sent off (1 = yes)",
          fHarm().length === 1 && fHarm()[0].harmonics.on === false ? 1 : 0, 1, 0);
    const addFit = reading => {
        F.byId("mt-add-ch").value = "0";
        F.byId("mt-add-reading").value = reading;
        F.byId("mt-add").fire("click");
        return F.panels()[F.panels().length - 1];
    };
    const tf = addFit("thd_fit");
    check("a THD (fit) meter: the fit sent on, the box still unticked (1 = yes)",
          fHarm().at(-1).harmonics.on === true && !F.byId("mt-harm-on").checked ? 1 : 0, 1, 0);
    check("  the page keeps the box unticked (1 = yes)",
          JSON.parse(fstore["scm.meters.v1"]).harmonics.on === false ? 1 : 0, 1, 0);
    check("  the tone and window lists usable, the table still hidden (1 = yes)",
          !F.byId("mt-harm-tone").disabled && !F.byId("mt-harm-window").disabled && F.byId("mt-harm").hidden ? 1 : 0,
          1, 0);
    check(`  its title ("${titleOf(tf)}") (1 = yes)`, titleOf(tf) === "Ch 1 · THD (fit)" ? 1 : 0, 1, 0);
    F.deliver(metersMsg({harmonics: HARM}, {harmonics: NOREAD}));
    check("THD (fit) from the meters message's harmonics, in % (%)", shown(tf), 0.1, 1e-9);
    setting(tf, "unit", "dB");
    check("  in dB (dB)", shown(tf), -60.0, 1e-9);
    setting(tf, "ch", "1");
    check(`channel 2 without a reading: the dash and why ("${whyOf(tf)}") (1 = yes)`,
          Number.isNaN(shown(tf)) && whyOf(tf) === "No reading of the harmonic fit: tone 1 off or changing" ? 1 : 0,
          1, 0);
    setting(tf, "ch", "0");
    const h3 = addFit("h3_fit");
    check("3rd harmonic (fit), one decimal (dBc)", shown(h3), -61.0, 1e-9);
    check(`  its unit ("${unitOf(h3)}") (1 = dBc)`, unitOf(h3) === "dBc" ? 1 : 0, 1, 0);
    const h4 = addFit("h4_fit");
    check(`4th harmonic not read: the dash and why ("${whyOf(h4)}") (1 = yes)`,
          Number.isNaN(shown(h4)) &&
          whyOf(h4).startsWith("The harmonic fit gives no 4th harmonic for channel 1") ? 1 : 0, 1, 0);
    const fu = addFit("fund_fit");
    check("fundamental (fit) in dBFS, as the message gives it (dBFS)", shown(fu), -20.5, 1e-9);
    const ph = addFit("phase_fit");
    check("fundamental phase (fit) in degrees", shown(ph), 12.5, 1e-9);
    F.byId("mt-tr-ch").value = "0";
    F.byId("mt-tr-reading").value = "h2_fit";
    F.byId("mt-tr-reading").fire("change");
    F.byId("mt-tr-add").fire("click");
    const logged = F.sent.filter(m => m.type === "meters" && m.log_traces).at(-1);
    check("a 2nd harmonic (fit) trace named to the gateway's log, in dBc (1 = yes)",
          logged && logged.log_traces.some(t => t.reading === "h2_fit" && t.unit === "dBc") ? 1 : 0, 1, 0);
    clock += 0.1;
    F.deliver(metersMsg({harmonics: HARM}, {harmonics: NOREAD}));
    check("  the trend takes its value from the meters message (dBc)",
          F.ev("(s => s.length ? s.v[s.b - 1] : NaN)(trend.traces.find(t => t.reading === 'h2_fit').data)"),
          -70.0, 1e-9);
    for (const p of [tf, h3, h4, fu, ph]) p.querySelector(".meter-close").fire("click");
    check("the fit's panels removed, its trace left: the fit still on (1 = yes)",
          fHarm().at(-1).harmonics.on === true ? 1 : 0, 1, 0);
    F.ev("removeTrace(trend.traces.find(t => t.reading === 'h2_fit').id)");
    check("no panel or trace takes the fit: the fit sent off (1 = yes)",
          fHarm().at(-1).harmonics.on === false ? 1 : 0, 1, 0);
    check("  the tone and window lists disabled again (1 = yes)",
          F.byId("mt-harm-tone").disabled && F.byId("mt-harm-window").disabled ? 1 : 0, 1, 0);
    check("the information texts: the fit as a measurement of its own, the readings marked (fit) (1 = yes)",
          allText(F.byId("mt-harm-help")).includes("is a measurement of its own") &&
          allText(F.byId("mt-help")).includes("The readings marked (fit)") ? 1 : 0, 1, 0);
}

// ---- the layout kept by the gateway (plan Section 86.14; interfaces.md, Section 19.4) ---------------------------------
console.log("the layout kept by the gateway");
{
    const gstore = {};
    const Q = openPage(gstore);  // nothing stored: the four default panels
    Q.socket.onopen();
    const held = {panels: [{reading: "rms", ch: 1, unit: "dBFS", digits: 3, history: false, weighting: "a", time: "f"},
                           {reading: "peak_freq", ch: 0, unit: "Hz", digits: 2, history: true, weighting: "a", time: "f"}],
                  trend: {span: 300, traces: [{reading: "rms", ch: 1, unit: "dBFS", weighting: "a", time: "f"}]},
                  harmonics: {on: true, tone: 1, window: "hann"}};
    Q.deliver({type: "state", status: "engine running", level: "ok", meters_layout: held, meters_interval: 0.2,
               histogram: {bins: 1024, lo: -0.5, hi: 0.5, window_s: 10, hold: false, seq: 7, message: ""}});
    check("a gateway's layout replaces the page's: two panels, Ch 2 RMS first (1 = yes)",
          Q.panels().map(titleOf).join(" | ") === "Ch 2 · RMS | Ch 1 · Peak frequency" ? 1 : 0, 1, 0);
    check("  its trend: one trace and 5 min (1 = yes)", Q.ev("trend.traces.length") === 1 &&
          Q.byId("mt-tr-span").value === "300" ? 1 : 0, 1, 0);
    check("  its harmonic box: ticked, tone 2, Hann (1 = yes)", Q.byId("mt-harm-on").checked &&
          Q.byId("mt-harm-tone").value === "1" && Q.byId("mt-harm-window").value === "hann" ? 1 : 0, 1, 0);
    check("  the interval in force, 200 ms, not the page's own sent (1 = yes)", Q.byId("mt-interval").value === "0.2" &&
          !Q.sent.some(m => m.type === "meters" && "interval_s" in m) ? 1 : 0, 1, 0);
    check("  no layout of its own sent back (messages with a layout)", Q.sent.filter(m => m.layout).length, 0, 0);
    check("  the browser's copy follows: two panels stored (1 = yes)",
          JSON.parse(gstore["scm.meters.v1"]).panels.length === 2 ? 1 : 0, 1, 0);
    check("  the histogram follows the gateway's settings, nothing sent (1 = ±0.5 FS, 1024 bins, 10 s)",
          Q.byId("mt-hist-span").value === "0.5" && Q.byId("mt-hist-bins").value === "1024" &&
          Q.byId("mt-hist-window").value === "10" && !Q.sent.some(m => m.type === "histogram") ? 1 : 0, 1, 0);
    // a change here goes to the gateway as the whole layout
    Q.byId("mt-tr-span").value = "60";
    Q.byId("mt-tr-span").fire("change");
    const lay = Q.sent.filter(m => m.layout).at(-1);
    check("a change here sends the whole layout (1 = span 60 s, two panels)",
          lay && lay.layout.trend.span === 60 && lay.layout.panels.length === 2 ? 1 : 0, 1, 0);
    // a layout another page or a preset set comes in at the next state
    const other = Object.assign({}, held, {panels: [held.panels[1]], trend: {span: 60, traces: held.trend.traces}});
    const n0 = Q.sent.filter(m => m.layout).length;
    Q.deliver({type: "state", status: "engine running", level: "ok", meters_layout: other, meters_interval: 0.2});
    check("a later layout from the gateway is shown: one panel (1 = yes)",
          Q.panels().map(titleOf).join(" | ") === "Ch 1 · Peak frequency" ? 1 : 0, 1, 0);
    check("  and not sent back (messages with a layout)", Q.sent.filter(m => m.layout).length - n0, 0, 0);
    // RACE-14 (race_audit.md): a state built before the gateway read a layout sent here does not rebuild the panels
    Q.ev("globalThis.__followNow = 1000");
    Q.byId("mt-tr-span").value = "900";
    Q.byId("mt-tr-span").fire("change");
    const sent900 = Q.sent.filter(m => m.layout).at(-1);
    Q.deliver({type: "state", status: "engine running", level: "ok", meters_layout: other, meters_interval: 0.2});
    check("RACE-14: a stale state leaves the layout just sent (1 = span 900 s kept)",
          sent900 && sent900.layout.trend.span === 900 && Q.byId("mt-tr-span").value === "900" &&
          Q.ev("trend.span") === 900 ? 1 : 0, 1, 0);
    Q.ev("globalThis.__followNow = 1000 + 3500");
    Q.deliver({type: "state", status: "engine running", level: "ok", meters_layout: other, meters_interval: 0.2});
    check("  a layout the gateway still does not show gives way to its own after 3 s (1 = span 60 s)",
          Q.ev("trend.span") === 60 ? 1 : 0, 1, 0);
    Q.ev("delete globalThis.__followNow");
}

// ---- the Note reading and the samples, s and RPM units (framework_plan.md, Section 93.9) ----------------------------
console.log("the Note reading and the samples, s and RPM units");
{
    const N = openPage({});
    N.socket.onopen();
    // channel 1's spectrum gives f1 Hz at `level` dBFS and its crossings xf Hz; channel 2's fundamental is at -70 dBFS
    const ro = (f1, level, xf, extra) => Object.assign({type: "readout", peaks: [], rate: 48000, measurements: {
        spectrum: [{f1_hz: f1, level_dbfs: level, thd_pct: 0.01, thdn_pct: 0.02, snr_db: 90},
                   {f1_hz: 440, level_dbfs: -70, thd_pct: 0.01, thdn_pct: 0.02, snr_db: 90}],
        waveform: [{freq_hz: xf}, {freq_hz: 440}]}}, extra || {});
    const optionsOf = el => el.options.map(o => o.value).join(",");
    const noteText = p => p.querySelector(".note-name").textContent + "|" + p.querySelector(".note-oct").textContent;
    const sides = p => p.querySelectorAll(".note-side .fw").map(e => e.textContent).join("|");
    const noteValue = () => N.ev("valueFs(panels.find(p => p.reading === 'note'))");
    check("Note in the lists of readings and of trend traces (1 = yes)",
          optionsOf(N.byId("mt-add-reading")).split(",").includes("note") &&
          optionsOf(N.byId("mt-tr-reading")).split(",").includes("note") ? 1 : 0, 1, 0);
    check("  no Note panel among the default panels (panels)",
          N.panels().filter(p => titleOf(p).includes("Note")).length, 0, 0);
    N.byId("mt-add-ch").value = "0";
    N.byId("mt-add-reading").value = "note";
    N.byId("mt-add").fire("click");
    const np = panelTitled(N, "Ch 1 · Note");
    check("a Note panel added, titled Ch 1 · Note (1 = yes)", np ? 1 : 0, 1, 0);
    check("  its settings: Source Peak frequency, A4 (Hz) 440, Gate (dBFS) -60, no Machine (1 = yes)",
          !np.querySelector('[data-f="source"]').hidden && np.querySelector('[data-f="source"]').value === "peak" &&
          np.querySelector('[data-f="ref"]').value === "440" && np.querySelector('[data-f="gate"]').value === "-60" &&
          np.querySelector('[data-f="kind"]').hidden && np.querySelector('[data-f="weighting"]').hidden ? 1 : 0, 1, 0);
    check("  its units: Note and Cents (1 = yes)", np.querySelector('[data-f="unit"]').options
          .map(o => `${o.value}:${o.textContent}`).join(",") === "note:Note,cents:Cents" ? 1 : 0, 1, 0);
    check("  a dash before any readout (1 = yes)", noteText(np) === "-|" && sides(np) === "-|-|-" ? 1 : 0, 1, 0);
    // 463 Hz: n = 12 log2(463 / 440) = 0.8821, N = 1, c = -11.79 cents, m = 70, A♯4; the note's own frequency
    // 440 x 2^(1/12) = 466.16 Hz, so 463 - 466.16 = -3.16 Hz
    N.deliver(ro(463.0, -20, 82.40689));
    check("463 Hz against A4 = 440 Hz names A♯ and octave 4 (1 = yes)", noteText(np) === "A♯|4" ? 1 : 0, 1, 0);
    check("  its side lines: 466.16 Hz, -11.8 cents with Digits 1, -3.16 Hz (1 = yes)",
          sides(np) === "466.16|-11.8|-3.16" ? 1 : 0, 1, 0);
    check("  the value kept with unit Note: the MIDI number", noteValue(), 70, 0);
    check("  the panel's markup: a Note class of its own and the octave as a subscript (1 = yes)",
          np.querySelector(".meter-value").className.includes("meter-note") &&
          np.querySelector(".note-oct").tagName === "SUB" ? 1 : 0, 1, 0);
    setting(np, "unit", "cents");
    check("unit Cents: the value kept is the offset, 100 (12 log2(463/440) - 1)", noteValue(),
          100 * (12 * Math.log2(463 / 440) - 1), 1e-9);
    check("  the panel looks the same (1 = yes)", noteText(np) === "A♯|4" && sides(np) === "466.16|-11.8|-3.16" ? 1 : 0,
          1, 0);
    setting(np, "unit", "note");
    // the gate, on the spectrum's fundamental level
    N.deliver(ro(463.0, -65, 82.40689));
    check("the fundamental at -65 dBFS, below the gate of -60: dashes (1 = yes)",
          noteText(np) === "-|" && sides(np) === "-|-|-" ? 1 : 0, 1, 0);
    check("  the reason in the title (1 = yes)",
          /-65\.0 dBFS, is below the gate, -60 dBFS/.test(np.querySelector(".meter-value .num").title) ? 1 : 0, 1, 0);
    check("  nothing kept (1 = none)", noteValue() === null ? 1 : 0, 1, 0);
    setting(np, "gate", "-80");
    check("a gate of -80 dBFS lets it through: A♯4 (1 = yes)", noteText(np) === "A♯|4" ? 1 : 0, 1, 0);
    setting(np, "gate", "abc");
    check("  a gate that is no number is refused: -80 kept and shown (1 = yes)",
          N.ev("panels.find(p => p.reading === 'note').gate") === -80 &&
          np.querySelector('[data-f="gate"]').value === "-80" ? 1 : 0, 1, 0);
    // the reference, any positive value
    setting(np, "ref", "442");
    N.deliver(ro(442.0, -20, 82.40689));
    check("A4 = 442 Hz: 442 Hz names A4 at 0 cents and 0 Hz (1 = yes)",
          noteText(np) === "A|4" && sides(np) === "442.00|0.0|0.00" ? 1 : 0, 1, 0);
    setting(np, "ref", "0");
    check("  an A4 of 0 Hz is refused: 442 kept", N.ev("panels.find(p => p.reading === 'note').ref"), 442, 0);
    setting(np, "ref", "440");
    // the nearest semitone, N = floor(n + 1/2)
    N.deliver(ro(440 * 2 ** (0.4999 / 12), -20, 82.40689));
    check("49.99 cents above A4 names A4, +50.0 with Digits 1 (1 = yes)",
          noteText(np) === "A|4" && sides(np).split("|")[1] === "+50.0" ? 1 : 0, 1, 0);
    // 440 x 2^(0.4999/12) - 440 = +12.89 Hz above the note: its "+" too, and "Δ=" before both offsets
    check("  the offset in hertz above the note has its + (1 = yes)", sides(np).split("|")[2] === "+12.89" ? 1 : 0, 1, 0);
    check("  both offsets read Δ= before their box (1 = yes)",
          np.querySelectorAll(".note-d").map(e => e.textContent.slice(0, 2)).join(",") === "Δ=,Δ=" ? 1 : 0, 1, 0);
    N.deliver(ro(440 * 2 ** (0.5001 / 12), -20, 82.40689));
    check("50.01 cents above A4 names A♯4, -50.0 (1 = yes)",
          noteText(np) === "A♯|4" && sides(np).split("|")[1] === "-50.0" ? 1 : 0, 1, 0);
    // past 127, and below 0: 20 Hz against A4 = 10 kHz, n = 12 log2(20/10000) = -107.59, N = -108, m = -39, A of
    // octave floor(-39/12) - 1 = -5
    N.deliver(ro(19912.13, -20, 82.40689));
    check("19 912.13 Hz names D♯10 (1 = yes)", noteText(np) === "D♯|10" ? 1 : 0, 1, 0);
    check("  its MIDI number past 127", noteValue(), 135, 0);
    setting(np, "ref", "10000");
    N.deliver(ro(20, -20, 82.40689));
    check("20 Hz against A4 = 10 kHz: A of octave -5, the minus sign typographic (1 = yes)",
          noteText(np) === "A|\u22125" ? 1 : 0, 1, 0);
    check("  its MIDI number below 0", noteValue(), -39, 0);
    setting(np, "ref", "440");
    // the source: the crossings
    setting(np, "source", "crossings");
    N.deliver(ro(463.0, -20, 82.40689));
    check("Source Frequency (crossings): 82.40689 Hz names E2, the panel titled Ch 1 · Note (crossings) (1 = yes)",
          noteText(np) === "E|2" && titleOf(np) === "Ch 1 · Note (crossings)" ? 1 : 0, 1, 0);
    check("  its MIDI number", noteValue(), 40, 0);
    // the frequency units of a Peak frequency panel
    const fp = panelTitled(N, "Ch 1 · Peak frequency");
    check("the Peak frequency's units: Hz, samples, s, RPM (1 = yes)",
          optionsOf(fp.querySelector('[data-f="unit"]')) === "Hz,samples,s,RPM" ? 1 : 0, 1, 0);
    check("  no Machine while in Hz, nor a Note's settings (1 = yes)", fp.querySelector('[data-f="kind"]').hidden &&
          fp.querySelector('[data-f="ref"]').hidden ? 1 : 0, 1, 0);
    setting(fp, "unit", "samples");
    check("in samples: 48000 / 463 = 103.67", shown(fp), 103.67, 0);
    check("  its unit samples (1 = yes)", unitOf(fp) === "samples" ? 1 : 0, 1, 0);
    setting(fp, "unit", "s");
    check("in s: 1 / 463 = 2.16 ms", shown(fp), 2.16, 0);
    check("  its unit ms (1 = yes)", unitOf(fp) === "ms" ? 1 : 0, 1, 0);
    setting(fp, "unit", "RPM");
    check("in RPM, one event per revolution: 60 x 463 = 27780", shown(fp), 27780, 0);
    check("  Machine and Events 1 shown (1 = yes)", !fp.querySelector('[data-f="kind"]').hidden &&
          fp.querySelector("[data-count]").textContent === "Events" &&
          fp.querySelector('[data-f="count"]').value === "1" ? 1 : 0, 1, 0);
    setting(fp, "kind", "four");
    setting(fp, "count", "4");
    check("a four-stroke engine of 4 cylinders: 60 x 463 / 2 = 13890", shown(fp), 13890, 0);
    check("  the count named Cylinders (1 = yes)", fp.querySelector("[data-count]").textContent === "Cylinders" ? 1 : 0,
          1, 0);
    setting(fp, "count", "2.5");
    check("  a count of 2.5 is refused: 4 kept", N.ev("panels.find(p => p.reading === 'peak_freq').count"), 4, 0);
    // the trend: a Note trace and an RPM trace, from their panels
    for (const id of N.ev("trend.traces.map(t => t.id)"))
        N.byId("mt-tr-list").fire("click", {target: {dataset: {remove: String(id)}}});
    np.querySelector('[data-act="trend"]').fire("click");
    fp.querySelector('[data-act="trend"]').fire("click");
    const nt = N.ev("trend.traces.find(t => t.reading === 'note')"), rt = N.ev("trend.traces.find(t => t.unit === 'RPM')");
    check("Add to trend: a Note trace with the panel's source, A4 and gate (1 = yes)",
          nt && nt.source === "crossings" && nt.ref === 440 && nt.gate === -80 && nt.unit === "note" ? 1 : 0, 1, 0);
    check("  and an RPM trace with the panel's machine (1 = yes)", rt && rt.kind === "four" && rt.count === 4 ? 1 : 0, 1, 0);
    const logged = N.sent.filter(m => m.log_traces).at(-1).log_traces;
    const ln = logged.find(t => t.reading === "note"), lr = logged.find(t => t.unit === "RPM");
    check("  sent to the gateway's log: the Note's key, settings and CSV unit (1 = yes)",
          ln && ln.key === "note|0|note|crossings|440|-80" && ln.source === "crossings" && ln.ref === 440 &&
          ln.gate === -80 && ln.csv_unit === "MIDI (A4=440 Hz)" ? 1 : 0, 1, 0);
    check("  the RPM trace's key, machine and CSV unit (1 = yes)",
          lr && lr.key === "peak_freq|0|RPM|four|4" && lr.kind === "four" && lr.count === 4 &&
          lr.csv_unit === "RPM (four-stroke, 4 cylinders)" ? 1 : 0, 1, 0);
    for (let i = 0; i < 3; i++) {
        clock += 0.2;
        N.deliver(ro(463.0, -20, 82.40689));
    }
    const plot = N.byId("mt-tr-plot");
    plot.ctx.texts.length = 0;
    N.flush();
    check("the trend's Note axis names its ticks: E2 among them, no fractional MIDI number (1 = yes)",
          plot.ctx.texts.includes("E2") && !plot.ctx.texts.some(t => /^\d+\.\d+$/.test(t) && +t > 30 && +t < 50) ? 1 : 0,
          1, 0);
    const rows = csvSplit(N.ev("trendCsv()")).rest;
    check("the page's CSV: a Note row of 40 in MIDI (A4=440 Hz) (1 = yes)",
          rows.some(r => r.endsWith(',40,MIDI (A4=440 Hz)')) ? 1 : 0, 1, 0);
    check("  an RPM row of 13890 with its machine, quoted for its comma (1 = yes)",
          rows.some(r => r.endsWith(',13890,"RPM (four-stroke, 4 cylinders)"')) ? 1 : 0, 1, 0);
    check("  the Note trace's title gives its source, A4 and gate (1 = yes)",
          rows.some(r => r.includes('"Channel 1: note of the frequency (crossings), A4 = 440 Hz, gate -80 dBFS"')) ? 1 : 0,
          1, 0);
    // a readout without the sample rate: no periodicity, and why
    setting(fp, "unit", "samples");
    N.deliver(ro(463.0, -20, 82.40689, {rate: null}));
    check("no rate in the readout: no periodicity, and the reason (1 = yes)", Number.isNaN(shown(fp)) &&
          fp.querySelector(".meter-value .num").title === "The gateway gives no sample rate for the periodicity" ? 1 : 0,
          1, 0);
    check("the information text describes the Note, its gate and the units (1 = yes)",
          allText(N.byId("mt-help")).includes("A Note panel names") &&
          allText(N.byId("mt-help")).includes("Gate (dBFS)") &&
          allText(N.byId("mt-help")).includes("Four-stroke engine") ? 1 : 0, 1, 0);
}

// ---- how the peaks are read: the gear Peaks from (interfaces.md, Section 19.4; plan Section 155.11) ------------------
// The gear's popup follows the gateway's meters_peaks and sends the user's choice; while the peaks are not the samples'
// the six readings it changes are named True …, in the panels, the lists and the trend's log; a Peak panel marks OVER.
console.log("the peaks: the gear, the names and OVER");
{
    const P = openPage({});
    const dlg = P.byId("mt-peaks-dialog"), gear = P.byId("mt-peaks-gear"), boxes = dlg.querySelectorAll("input");
    const ticked = () => boxes.map(b => `${b.type}:${b.value}:${b.checked ? 1 : 0}`).join(" ");
    check("the toolbar's gear: the Settings glyph, a refine-gear labelled Peaks and titled 'Peaks from' (1 = yes)",
          ["\uE713", "&#xE713;"].includes(gear.textContent) && gear.className === "refine-gear" &&
          gear.title === "Peaks from" && gear.parentNode.querySelectorAll("label").some(l => l.textContent === "Peaks")
          ? 1 : 0, 1, 0);
    check("its popup: a floating dialog, shut, titled Peaks from, with Close (1 = yes)",
          dlg.tagName === "DIALOG" && dlg.classList.contains("floating") && !dlg.open &&
          P.byId("mt-peaks-title").textContent === "Peaks from" && P.byId("mt-peaks-close") ? 1 : 0, 1, 0);
    check(`three choices, Four points a frame ticked before any state (${ticked()}) (1 = yes)`,
          ticked() === "radio:samples:0 radio:parabola:0 radio:oversample:1" ? 1 : 0, 1, 0);
    check("its information bubble gives each method's reading, cost and lag, and names True peak and OVER (1 = yes)",
          ["0.44 dB", "0.031 dB", "−0.085 and +0.033 dB", "24 multiplies", "18 frames", "True peak", "OVER"].every(
              s => allText(P.byId("mt-peaks-help")).includes(s)) ? 1 : 0, 1, 0);
    check("the readings' information text points to the gear (1 = yes)",
          allText(P.byId("mt-help")).includes("Peaks from, the gear beside Peaks") ? 1 : 0, 1, 0);
    dlg.show = function () { this.open = true; };  // the stand-in's dialog: show() and close() as a browser's
    dlg.close = function () { this.open = false; };
    gear.fire("click");
    check("the gear opens the popup with show(), not modal (1 = open)", dlg.open ? 1 : 0, 1, 0);
    P.byId("mt-peaks-close").fire("click");
    check("Close shuts it (1 = shut)", dlg.open ? 0 : 1, 1, 0);

    P.socket.onopen();
    P.deliver({type: "page", id: 7});
    for (const reading of ["peak", "crest"]) {  // a Peak and a Crest factor panel after the four default ones
        P.byId("mt-add-reading").value = reading;
        P.byId("mt-add").fire("click");
    }
    const [, , pkpkP, , peakP, crestP] = P.panels();
    const titles = () => P.panels().map(titleOf).join(" | ");
    const st = more => P.deliver(Object.assign({type: "state", status: "engine running", level: "ok"}, more));
    st({meters_layout: null, meters_peaks: "samples"});
    check(`the gateway's Samples: the popup follows, the names plain (${titles()}) (1 = yes)`,
          ticked() === "radio:samples:1 radio:parabola:0 radio:oversample:0" &&
          titles() === "Ch 1 · RMS | Ch 1 · LAF | Ch 1 · Peak to peak | Ch 1 · Peak frequency | Ch 1 · Peak | " +
                       "Ch 1 · Crest factor" ? 1 : 0, 1, 0);
    P.byId("mt-tr-reading").value = "peak";  // a trend trace of the peak, logged by the gateway with its title
    P.byId("mt-tr-reading").fire("change");
    P.byId("mt-tr-add").fire("click");
    const lastLog = () => {
        const logs = P.sent.filter(m => m.type === "meters" && m.log_traces);
        return logs.length ? logs[logs.length - 1].log_traces.map(t => t.title) : [];
    };
    check(`the trend's log names the trace 'Channel 1: peak' (${lastLog().join("; ")}) (1 = yes)`,
          lastLog().includes("Channel 1: peak") ? 1 : 0, 1, 0);
    st({meters_peaks: "oversample"});
    check(`four points a frame: True peak to peak, True peak, True crest factor; the others unchanged (${titles()}) ` +
          "(1 = yes)", titleOf(pkpkP) === "Ch 1 · True peak to peak" && titleOf(peakP) === "Ch 1 · True peak" &&
          titleOf(crestP) === "Ch 1 · True crest factor" && titleOf(P.panels()[0]) === "Ch 1 · RMS" &&
          ticked() === "radio:samples:0 radio:parabola:0 radio:oversample:1" ? 1 : 0, 1, 0);
    check("the panel's tooltip and its Remove button name it so too (1 = yes)",
          peakP.querySelector(".meter-title").title === "Channel 1: true peak" &&
          peakP.querySelector(".meter-close").title === "Remove Ch 1 · True peak" ? 1 : 0, 1, 0);
    const trueOptions = ["mt-add-reading", "mt-tr-reading"].map(id => P.byId(id).options.filter(
        o => o.textContent.startsWith("True ")).length);
    check(`both lists of readings name the six True … (${trueOptions.join(", ")}) (1 = six in each)`,
          trueOptions.every(n => n === 6) ? 1 : 0, 1, 0);
    check(`the trend's log is sent again with 'Channel 1: true peak' (${lastLog().join("; ")}) (1 = yes)`,
          lastLog().includes("Channel 1: true peak") ? 1 : 0, 1, 0);
    check("the trend's chip names it too (1 = yes)", P.byId("mt-tr-list").innerHTML.includes("Ch 1 · True peak (") ? 1 : 0,
          1, 0);

    // the user's choice: sent at once and named at once; a state built before the gateway read it does not undo it
    P.ev("globalThis.__followNow = 5e6");
    const before = P.sent.length;
    boxes.forEach(b => { b.checked = b.value === "samples"; });  // a click on Samples, as a browser ticks a radio
    boxes[0].fire("change");
    const out = P.sent.slice(before).filter(m => m.type === "meters" && "peaks" in m);
    check("choosing Samples sends {type: meters, peaks: samples} once (1 = yes)",
          out.length === 1 && out[0].peaks === "samples" ? 1 : 0, 1, 0);
    check("and the names are plain at once (1 = yes)", titleOf(peakP) === "Ch 1 · Peak" ? 1 : 0, 1, 0);
    st({meters_peaks: "oversample"});
    check("a state built before the gateway read the choice does not put Four points back (1 = yes)",
          ticked() === "radio:samples:1 radio:parabola:0 radio:oversample:0" && titleOf(peakP) === "Ch 1 · Peak" ? 1 : 0,
          1, 0);
    st({meters_peaks: "samples"});
    P.ev("globalThis.__followNow = undefined");
    st({meters_peaks: "parabola"});
    check("another page's or a preset's choice shows: A parabola ticked, the names True … (1 = yes)",
          ticked() === "radio:samples:0 radio:parabola:1 radio:oversample:0" && titleOf(peakP) === "Ch 1 · True peak"
          ? 1 : 0, 1, 0);

    // OVER on the Peak panel of the channel whose interval has it, as CLIP is shown
    P.deliver(metersMsg({over: true}));
    check("OVER: the interval's true peak above full scale with no sample there marks the Peak panel alone (1 = yes)",
          peakP.classList.contains("meter-over") && !crestP.classList.contains("meter-over") &&
          !peakP.classList.contains("meter-clipped") ? 1 : 0, 1, 0);
    clock += 0.1;
    P.deliver(metersMsg());
    check("the next interval without it clears the mark (1 = yes)", peakP.classList.contains("meter-over") ? 0 : 1, 1, 0);
    const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
    check("style.css shows OVER as CLIP, after the title in the error colour (1 = yes)",
          css.includes('.meter-over .meter-title::after { content: " OVER"; color: var(--error); font-weight: 600; }')
          ? 1 : 0, 1, 0);

    // the engine's refusal of this page's choice, in the toolbar's reply cell
    st({meters_peaks: "parabola", meters_message: "",
        meters_peaks_message: "peaks refused: method: 0 samples, 1 parabola, 2 4x",
        replies: {meters_peaks_message: 7}});
    check("a refusal of this page's choice shows in the reply cell, in the error colour (1 = yes)",
          P.byId("mt-msg").textContent === "peaks refused: method: 0 samples, 1 parabola, 2 4x" &&
          /status-error/.test(P.byId("mt-msg").className) ? 1 : 0, 1, 0);
    st({meters_peaks: "parabola", meters_message: "", meters_peaks_message: "peaks refused: no meters",
        replies: {meters_peaks_message: 3}});
    check("another page's: not shown (1 = empty)", P.byId("mt-msg").textContent === "" ? 1 : 0, 1, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
