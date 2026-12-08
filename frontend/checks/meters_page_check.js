// Runs the Meters page's script (web/plot.js, then web/meters.js) in Node against a stand-in for the document, the
// canvas, the local storage and the WebSocket, feeds it the gateway's messages (meters, readout, state), operates its
// controls and panels, and checks what each panel shows, what the page sends and which layout it keeps. No browser
// and no gateway are used.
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

// ---- a small document: elements, markup and the selectors the script uses ------------------------------------------
const VOID = new Set(["input", "br", "meta", "link", "img", "hr"]);

function mockContext() {
    const calls = {};
    const ctx = new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            return (...args) => { calls[k] = (calls[k] || 0) + 1; };  // eslint-disable-line no-unused-vars
        },
        set(t, k, v) { t[k] = v; return true; },
    });
    ctx.calls = calls;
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
        this.id = a.id || "";
        this.className = a.class || "";
        this.type = a.type || "";
        this.hidden = "hidden" in a;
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
            contains: c => list().includes(c),
        };
    }
    get innerHTML() { return ""; }
    set innerHTML(html) {
        for (const c of this.children) c.parentNode = null;
        this.children = [];
        this.options = [];
        this.selectedIndex = -1;
        parseInto(this, html);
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
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    fire(type, ev) { (this.listeners[type] || []).forEach(fn => fn(Object.assign({preventDefault() {}}, ev || {}))); }
    *walk() { for (const c of this.children) { yield c; yield* c.walk(); } }
    querySelectorAll(sel) {
        const parts = sel.trim().split(/\s+/);
        return [...this.walk()].filter(e => matchesPath(e, parts));
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
    getContext() { return this.ctx || (this.ctx = mockContext()); }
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
        const v = e.dataset[am[1]];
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
const scripts = ["plot.js", "meters.js"].map(f => [f, fs.readFileSync(path.join(WEB, f), "utf8")]);

// One page: its document, its socket, what it sent; `store` is the local storage, kept across pages to check a reload.
function openPage(store) {
    const body = new El("body");
    parseInto(body, pageHtml.slice(pageHtml.indexOf("<body>") + 6, pageHtml.indexOf("</body>")));
    const byId = id => { for (const e of body.walk()) if (e.id === id) return e; return null; };
    const page = {body, byId, sent: [], socket: null};
    class FakeSocket {
        constructor(url) { this.url = url; this.readyState = 1; page.socket = this; }
        send(m) { page.sent.push(JSON.parse(m)); }
    }
    FakeSocket.OPEN = 1;
    const sandbox = {
        console, JSON, Object, Array, Math, Number, String, parseFloat, parseInt, isFinite,
        document: {getElementById: byId, createElement: tag => new El(tag), documentElement: body},
        getComputedStyle: () => ({getPropertyValue: () => "#3366cc"}),
        window: {devicePixelRatio: 1, addEventListener() {}},
        location: {host: "127.0.0.1:8765"},
        WebSocket: FakeSocket,
        Option: function Option(text, value) {
            const o = new El("option", {value: String(value)});
            o.textContent = text;
            return o;
        },
        setTimeout: () => 0,
        localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }},
    };
    vm.createContext(sandbox);
    for (const [f, text] of scripts) vm.runInContext(text, sandbox, {filename: f});
    page.deliver = m => page.socket.onmessage({data: JSON.stringify(m)});
    page.panels = () => byId("mt-grid").children;
    page.last = () => page.sent[page.sent.length - 1];
    return page;
}

const titleOf = p => p.querySelector(".meter-title").textContent;
const textOf = p => p.querySelector(".meter-value .num").textContent;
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
const store = {};
const A = openPage(store);

console.log("the page");
const looked = [...scripts[1][1].matchAll(/\$\("([\w-]+)"\)/g)].map(m => m[1]);
const missing = [...new Set(looked)].filter(id => !A.byId(id));
check(`every element the script looks up exists in meters.html (missing: ${missing.join(", ") || "none"})`,
      missing.length, 0, 0);
check("the shared header: page links with Meters, Stop output, header.js (1 = yes)",
      A.body.querySelector("nav.page-links") && pageHtml.includes('href="/meters"') && A.body.querySelector(".stop-engine") &&
      pageHtml.includes("/static/header.js") && !pageHtml.includes("/static/stop.js") ? 1 : 0, 1, 0);
check("with nothing stored, the four default panels", A.panels().length, 4, 0);
check("their titles: RMS, sound level A Fast, peak to peak, peak frequency (1 = yes)",
      A.panels().map(titleOf).join(" | ") ===
      "Ch 1 · RMS | Ch 1 · LAF | Ch 1 · Peak to peak | Ch 1 · Peak frequency" ? 1 : 0, 1, 0);

A.socket.onopen();
const views = A.sent[0];
check("on connecting it asks for the meters view and no traces (1 = yes)",
      views.type === "views" && views.meters === true && !views.scope && !views.spectrum && !views.spectrogram ? 1 : 0, 1, 0);
check("then sets the update interval, 100 ms by default (s)", A.sent[1].type === "meters" ? A.sent[1].interval_s : NaN, 0.1, 0);

console.log("readings");
A.deliver({type: "state", status: "engine running", level: "ok"});
check("the gateway's status is shown in its colour (1 = yes)",
      A.byId("status").textContent === "engine running" && A.byId("status").className === "status-ok" ? 1 : 0, 1, 0);
A.deliver(metersMsg());
const [rms, level, pkpk, pf] = A.panels();
check("RMS of a sine of amplitude 0.5 in dBFS (20 log10 of rms times sqrt 2)", shown(rms), 20 * Math.log10(0.5), 0.005);
check("RMS unit shown", unitOf(rms) === "dBFS" ? 1 : 0, 1, 0);
check("sound level, A Fast (dB, the engine's value)", shown(level), -7.5, 0.05);
check("peak to peak (FS, four digits)", shown(pkpk), 0.999, 0.00005);
check("peak frequency before any readout (NaN = the dash)", Number.isNaN(shown(pf)) ? 1 : 0, 1, 0);
check("the channel lists offer both input channels",
      A.byId("mt-add-ch").options.length + rms.querySelector('[data-f="ch"]').options.length, 4, 0);
check("the info line states channels, interval and Leq time (1 = yes)",
      A.byId("mt-info").textContent === "2 input channels; interval 100 ms; Leq over 12.3 s" ? 1 : 0, 1, 0);
A.deliver(READOUT);
check("peak frequency from the readout's spectrum (Hz, two digits)", shown(pf), 1000.00, 0.005);

console.log("adding, setting and closing panels");
A.byId("mt-add-ch").value = "1";
A.byId("mt-add-reading").value = "thd";
A.byId("mt-add").fire("click");
check("Add meter: a fifth panel", A.panels().length, 5, 0);
const thd2 = A.panels()[4];
check("its title names channel 2 and THD (1 = yes)", titleOf(thd2) === "Ch 2 · THD" ? 1 : 0, 1, 0);
check("channel 2 has no fundamental: the dash (1 = yes)", Number.isNaN(shown(thd2)) ? 1 : 0, 1, 0);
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
check("each new interval draws the line (lineTo calls for two points)",
      rms.querySelector("canvas").ctx.calls.lineTo || 0, 1, 0);

console.log("moving panels");
const order = () => A.panels().map(titleOf).join(" | ");
const lastPanel = A.panels()[A.panels().length - 1], firstPanel = A.panels()[0];
const transfer = {data: "", setData(t, v) { this.data = v; }, getData() { return this.data; }};
lastPanel.fire("dragstart", {dataTransfer: transfer});
firstPanel.fire("drop", {dataTransfer: transfer});
lastPanel.fire("dragend");
check("a panel dropped on the first one moves before it (1 = yes)", A.panels()[0] === lastPanel ? 1 : 0, 1, 0);
check("the stored layout has the new order (1 = yes)",
      JSON.parse(store["scm.meters.v1"]).panels[0].reading === "crest" ? 1 : 0, 1, 0);
check("the drag style is removed after the drag (1 = yes)", !lastPanel.classList.contains("dragging") ? 1 : 0, 1, 0);

console.log("toolbar");
A.byId("mt-interval").value = "0.5";
A.byId("mt-interval").fire("change");
check("a new interval is sent (s)", A.last().type === "meters" ? A.last().interval_s : NaN, 0.5, 0);
check("and stored (1 = yes)", JSON.parse(store["scm.meters.v1"]).interval === "0.5" ? 1 : 0, 1, 0);
A.byId("mt-reset").fire("click");
check("Reset Leq and holds sends the reset (1 = yes)", A.last().type === "meters" && A.last().action === "reset" ? 1 : 0, 1, 0);
A.deliver(metersMsg({}, {clipped: true, break: true}));
check("the info line reports full scale and a break (1 = yes)",
      A.byId("mt-info").textContent.includes("a channel reached full scale") &&
      A.byId("mt-info").textContent.includes("a break in the data") ? 1 : 0, 1, 0);

console.log("reload");
const kept = order();
const B = openPage(store);
check("a reloaded page restores the panels in their order (1 = yes)", B.panels().map(titleOf).join(" | ") === kept ? 1 : 0, 1, 0);
check("and the interval (1 = yes)", B.byId("mt-interval").value === "0.5" ? 1 : 0, 1, 0);
B.socket.onopen();
check("and asks the gateway for that interval (s)", B.sent[1].interval_s, 0.5, 0);
const lv = panelTitled(B, "Ch 2 · LCFmax");
check("a panel's settings survive the reload (1 = the LCFmax panel on channel 2)", lv ? 1 : 0, 1, 0);
B.byId("mt-default").fire("click");
check("Default panels brings back the four", B.panels().length, 4, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
