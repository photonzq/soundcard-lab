// Runs the generator filter's editor (web/genfilter.js, with web/plot.js and the shared web/filterblocks.js and
// web/polezero.js) in Node against a stand-in for the browser's
// document, canvas and dialog (notes/framework/interfaces.md, Section 25.5), and checks: the dialog it builds and its
// information icons (Section 9.3); that it opens without being modal and shuts with Close and with Escape; that blocks
// of every kind are added, edited, bypassed, moved and removed; the genfilter messages it sends (preview, apply, off)
// with the slot's name; what it shows of a genfilter_view (the design line, the problems, the plots drawn); the
// text of the rows' filter boxes and the applied filter from the state's generator.filters; the map of poles and
// zeros in each plane and the blocks' roots listed under it (framework_plan.md, Section 32.6); Revert; and the FRA slot
// held while a measurement runs. It also checks the pages' markup: genfilter.js loaded on the Generator page before its
// own script and header.js, no filter lines in its dialogs nor on the FRA page, which no longer loads the editor. No
// browser, gateway or engine is used.
//
//     node frontend/checks/genfilter_page_check.js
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
const yes = (name, ok) => check(`${name} (1 = yes)`, ok ? 1 : 0, 1, 0);

// ---- stand-ins -----------------------------------------------------------------------------------------------------
function mockContext() {
    const calls = {};
    return new Proxy({calls}, {
        get(o, k) {
            if (k in o) return o[k];
            if (k === "measureText") return s => ({width: 7 * String(s).length});
            return () => { calls[k] = (calls[k] || 0) + 1; };
        },
        set(o, k, v) { o[k] = v; return true; },
    });
}

let uid = 0;
function makeElement(tag) {
    const classes = new Set(), listeners = {};
    const el = {
        tagName: tag.toUpperCase(), children: [], style: {}, dataset: {}, attrs: {}, hidden: false, value: "",
        checked: false, disabled: false, options: [], open: false, _text: "", uid: uid++,
        get className() { return [...classes].join(" "); },
        set className(v) { classes.clear(); String(v).split(/\s+/).filter(x => x).forEach(c => classes.add(c)); },
        classList: {contains: c => classes.has(c)},
        get textContent() { return this._text + this.children.map(c => typeof c === "string" ? c : c.textContent).join(""); },
        set textContent(v) { this._text = String(v); this.children = []; },
        setAttribute(k, v) { this.attrs[k] = String(v); },
        getAttribute(k) { return this.attrs[k]; },
        addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
        fire(type, ev) { (listeners[type] || []).forEach(fn => fn(ev || {})); },
        append(...xs) { for (const x of xs) this.children.push(x); },
        replaceChildren(...xs) { this.children = xs; },
        add(opt) { this.options.push(opt); if (this.options.length === 1) this.value = opt.value; },
        show() { this.open = true; },
        showModal() { this.open = true; this.modal = true; },
        close() { if (!this.open) return; this.open = false; this.fire("close"); },
        getBoundingClientRect() { return {left: 900, top: 120, right: 1380, bottom: 700, width: 480, height: 580}; },
    };
    if (tag === "canvas") {
        el.offsetParent = {};
        el.getContext = () => (el.ctx = el.ctx || mockContext());
        el.getBoundingClientRect = () => ({width: 540, height: 130});
    }
    return el;
}
const all = el => el.children.filter(c => typeof c !== "string").flatMap(c => [c, ...all(c)]);
const body = makeElement("body");
const docListeners = {};
const timers = [];
let clock = 1000;
const sent = [];
const sandbox = {
    console, Math, JSON, Object, Array, Number, String, Infinity, isFinite, parseFloat, parseInt, Proxy, Map, Set,
    window: {devicePixelRatio: 1, innerWidth: 1600, innerHeight: 1000},
    document: {
        body, documentElement: {},
        createElement: tag => makeElement(tag),
        addEventListener: (type, fn) => { (docListeners[type] = docListeners[type] || []).push(fn); },
        querySelector: () => null,  // no information bubble is open
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    requestAnimationFrame: cb => cb(),
    ResizeObserver: class { observe() {} },
    Option: function (text, value) { this.text = text; this.value = value; },
    setTimeout: (fn, ms) => { timers.push(fn); return timers.length; },
    clearTimeout: id => { if (id) timers[id - 1] = null; },
    Date: {now: () => clock},
};
vm.createContext(sandbox);
for (const f of ["display.js", "plot.js", "replies.js", "units.js", "coeffparse.js", "filterblocks.js", "polezero.js", "genfilter.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const run = code => vm.runInContext(code, sandbox);
run("GenFilter").init({send: m => sent.push(JSON.parse(JSON.stringify(m)))});
const GF = run("GenFilter");
const dlg = GF.dialog;
const byId = id => all(dlg).find(e => e.id === id);
const lastOf = action => sent.filter(m => m.type === "genfilter" && m.action === action).pop();
const later = () => { clock += 500; };  // past the 100 ms between two previews
const keydown = key => {
    const ev = {key, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }};
    (docListeners.keydown || []).forEach(fn => fn(ev));
    return ev;
};

// ---- the dialog and its information icons --------------------------------------------------------------------------
console.log("the editor's dialog");
yes("the dialog is put in the page's body when the script loads, closed", body.children.includes(dlg) && !dlg.open);
const icons = all(dlg).filter(e => e.tagName === "BUTTON" && e.className === "info");
check("information icons: about the filter, the kinds, the phase, the map", icons.length, 4, 0);
for (const b of icons) {
    const pop = byId(b.dataset.info);
    yes(`${b.id}: its bubble ${b.dataset.info} is a span of class info-pop, popover manual, with text, and the icon's id ` +
        "is the bubble's with -i", pop && pop.tagName === "SPAN" && pop.className === "info-pop" &&
        pop.attrs.popover === "manual" && pop.textContent.length > 40 && b.id === `${b.dataset.info}-i` &&
        b.attrs["aria-label"] === "Information");
}
const ids = all(dlg).map(e => e.id).filter(Boolean);
check("ids in the dialog repeated", ids.length - new Set(ids).size, 0, 0);
const kindSel = byId("gf-kind");
check("the kinds offered to add", kindSel.options.length, 9, 0);
yes("in the contract's order: highpass, lowpass, peaking, notch, lowshelf, highshelf, graphic, response, coefficients",
    kindSel.options.map(o => o.value).join() ===
        "highpass,lowpass,peaking,notch,lowshelf,highshelf,graphic,response,coefficients");

// ---- opening ----------------------------------------------------------------------------------------------------------
console.log("opening for tone 2 (slot tone1)");
const state = {type: "state", fra_phase: "idle", generator: {filters: {}, filter_messages: {}}};
GF.update(state);
const anchor = {getBoundingClientRect: () => ({left: 520, top: 200, right: 1000, bottom: 600})};
GF.open("tone1", "Tone 2", anchor);
yes("open, and not modal (opened with show)", dlg.open && !dlg.modal);
yes("titled 'Filter: Tone 2'", byId("gf-title").textContent === "Filter: Tone 2");
check("placed to the right of the dialog it was opened from, 12 px apart (left px)", parseFloat(dlg.style.left),
      1000 + 12, 0);
check("  level with it (top px)", parseFloat(dlg.style.top), 200, 0);
GF.open("tone1", "Tone 2", {getBoundingClientRect: () => ({left: 820, top: 200, right: 1300, bottom: 600})});
check("  to its left where the window has no room on its right (left px)", parseFloat(dlg.style.left), 820 - 480 - 12, 0);
{
    // GEN-20: a settings dialog open at 512 to 900 px (the Generator page puts it right of the diagram), the editor
    // opened from a filter box on the diagram at 300 to 420 px: right of the box it would cover the dialog, so it goes
    // right of the dialog, 912 px; in a window too narrow for that, 12 px left of the dialog where that fits.
    const settings = {getBoundingClientRect: () => ({left: 512, top: 150, right: 900, bottom: 650, width: 388, height: 500})};
    sandbox.document.querySelectorAll = sel => (sel === "dialog[open]" ? [settings, dlg] : []);
    const box = {getBoundingClientRect: () => ({left: 300, top: 260, right: 420, bottom: 300})};
    GF.open("tone1", "Tone 2", box);
    const L = () => parseFloat(dlg.style.left);
    const clear = () => L() >= 900 || L() + 480 <= 512;
    check("GEN-20: beside its box it would cover the settings dialog; it goes right of the dialog (left px)", L(), 912, 0);
    yes("GEN-20: and covers no part of it", clear());
    sandbox.window.innerWidth = 1300;
    GF.open("tone1", "Tone 2", box);
    check("GEN-20: a window of 1300 px has no room right of the dialog: the editor goes 12 px left of it, " +
          "512 - 480 - 12 (left px)", L(), 20, 0);
    yes("GEN-20: still clear of the dialog (the editor ends at 500 px, the dialog starts at 512)", clear());
    sandbox.window.innerWidth = 1600;
    // the settings dialog opened after the editor: the page asks the editor to move clear of it
    sandbox.document.querySelectorAll = () => [];
    GF.open("tone1", "Tone 2", box);
    check("GEN-20: no other dialog open: beside its box as before (left px)", L(), 420 + 12, 0);
    sandbox.document.querySelectorAll = sel => (sel === "dialog[open]" ? [settings, dlg] : []);
    GF.avoidDialogs();
    check("GEN-20: a dialog opened afterwards: avoidDialogs moves the editor right of it (left px)", L(), 912, 0);
    sandbox.document.querySelectorAll = () => [];
    GF.close();
    GF.open("tone1", "Tone 2", anchor);
}
let m = lastOf("preview");
yes("a preview is asked for at once, for slot tone1, with no blocks", m && m.slot === "tone1" && m.blocks.length === 0);
yes("the applied line says none", byId("gf-applied").textContent === "Applied: none");

// ---- blocks -----------------------------------------------------------------------------------------------------------
console.log("blocks");
const add = kind => { later(); kindSel.value = kind; byId("gf-add").fire("click"); };
const rows = () => all(byId("gf-blocks")).filter(e => e.className === "gf-block");
const fieldOf = (row, label) => {
    const lab = all(row).find(e => e.tagName === "LABEL" && e.textContent === label);
    return lab ? all(row).find(e => e.id === lab.htmlFor) : null;
};
for (const k of ["peaking", "highpass", "lowpass", "notch", "lowshelf", "highshelf", "graphic", "response"]) add(k);
check("eight blocks added, one row each", rows().length, 8, 0);
m = lastOf("preview");
yes("each addition asks for a preview with the blocks in order",
    m.blocks.map(b => b.kind).join() === "peaking,highpass,lowpass,notch,lowshelf,highshelf,graphic,response");
yes("a peaking block starts at 1 kHz, Q 1, +6 dB, not bypassed",
    m.blocks[0].freq_hz === 1000 && m.blocks[0].q === 1 && m.blocks[0].gain_db === 6 && m.blocks[0].bypass === false);
yes("the notch has no gain field", fieldOf(rows()[3], "Gain (dB)") === null && fieldOf(rows()[3], "Q") !== null);
yes("the high-pass offers Butterworth and Bessel only", fieldOf(rows()[1], "Type").options.map(o => o.value).join() ===
    "butterworth,bessel");
yes("the low-pass offers the step-invariant Bessel and the Gaussian FIR as well",
    fieldOf(rows()[2], "Type").options.map(o => o.value).join() === "butterworth,bessel,bessel_step,gaussian");
// a field typed: the block takes it and a preview goes after the 100 ms
later();
let f = fieldOf(rows()[0], "Gain (dB)");
f.value = "-3.5";
f.fire("input");
check("Gain typed -3.5: sent in the preview (dB)", lastOf("preview").blocks[0].gain_db, -3.5, 0);
const nPrev = sent.length;
f.value = "-4";
f.fire("input");  // within 100 ms of the last: waits for the timer
check("a second change within 100 ms waits (messages sent)", sent.length - nPrev, 0, 0);
timers.splice(0).forEach(fn => fn && fn());
check("and goes when the timer fires (dB)", lastOf("preview").blocks[0].gain_db, -4, 0);
later();
const ty = fieldOf(rows()[2], "Type");
ty.value = "gaussian";
ty.fire("change");
yes("a Gaussian low-pass: its order is disabled, its type sent", fieldOf(rows()[2], "Order").disabled &&
    lastOf("preview").blocks[2].type === "gaussian");
later();
const ord = fieldOf(rows()[1], "Order");
ord.value = "6";
ord.fire("change");
check("the high-pass's order 6 sent as a number", lastOf("preview").blocks[1].order, 6, 0);
// the graphic equaliser: octave bands, then third-octave bands
let gRow = rows()[6];
let gains = all(gRow).filter(e => e.tagName === "INPUT" && e.type === "number");
check("graphic: 10 octave gains", gains.length, 10, 0);
yes("labelled by the nominal centres 31.5 Hz to 16 kHz", gains[0].attrs["aria-label"] === "Gain at 31.5 Hz (dB)" &&
    gains[9].attrs["aria-label"] === "Gain at 16k Hz (dB)");
later();
gains[5].value = "4";
gains[5].fire("input");
check("the 1 kHz band at +4 dB in the preview", lastOf("preview").blocks[6].gains_db[5], 4, 0);
later();
const bands = fieldOf(gRow, "Bands");
bands.value = "3";
bands.fire("change");
gRow = rows()[6];
check("third-octave bands: 31 gains in the row", all(gRow).filter(e => e.tagName === "INPUT" && e.type === "number").length,
      31, 0);
m = lastOf("preview");
yes("and in the preview, 3 bands per octave, 31 gains at 0 dB", m.blocks[6].bands_per_octave === 3 &&
    m.blocks[6].gains_db.length === 31 && m.blocks[6].gains_db.every(g => g === 0));
// the response's points and taps
later();
const pts = fieldOf(rows()[7], "Points (Hz dB, …)");
yes("the response's points shown as '20 0, 20000 0'", pts.value === "20 0, 20000 0");
pts.value = "20 3, 1000 0; 20000 -6";
pts.fire("input");
yes("typed points sent as pairs [[20, 3], [1000, 0], [20000, -6]]",
    JSON.stringify(lastOf("preview").blocks[7].points) === "[[20,3],[1000,0],[20000,-6]]");
later();
const taps = fieldOf(rows()[7], "Taps");
taps.value = "1023";
taps.fire("input");
check("taps 1023 sent", lastOf("preview").blocks[7].taps, 1023, 0);
// bypass, move, remove
const buttonsOf = row => all(row).filter(e => e.tagName === "BUTTON");
later();
const bp = all(rows()[3]).find(e => e.tagName === "INPUT" && e.type === "checkbox");
bp.checked = true;
bp.fire("change");
yes("Bypass on the notch: sent with bypass true, the block kept", lastOf("preview").blocks[3].bypass === true &&
    lastOf("preview").blocks.length === 8);
yes("Up is disabled on the first block, Down on the last", buttonsOf(rows()[0])[0].disabled &&
    buttonsOf(rows()[7])[1].disabled && !buttonsOf(rows()[3])[0].disabled);
later();
buttonsOf(rows()[3])[0].fire("click");  // the notch up
yes("Up on block 4 (the notch): it is block 3 now", lastOf("preview").blocks.map(b => b.kind).slice(1, 4).join() ===
    "highpass,notch,lowpass");
later();
buttonsOf(rows()[0])[1].fire("click");  // the peaking down
yes("Down on block 1 (the peaking): it is block 2 now", lastOf("preview").blocks.map(b => b.kind).slice(0, 2).join() ===
    "highpass,peaking");
yes("the rows are numbered again in the new order", rows()[0].children[0].children[0].textContent === "1. High-pass" &&
    rows()[1].children[0].children[0].textContent === "2. Peaking");
later();
buttonsOf(rows()[4])[2].fire("click");  // remove the low shelf
m = lastOf("preview");
yes("Remove on block 5 (the low shelf): 7 blocks, no low shelf", m.blocks.length === 7 &&
    !m.blocks.some(b => b.kind === "lowshelf"));
yes("'Not applied.' is shown while the blocks differ from the applied filter", !byId("gf-note").hidden &&
    byId("gf-note").textContent === "Not applied.");

// ---- the gateway's view --------------------------------------------------------------------------------------------------
console.log("a preview's view");
const grid = Array.from({length: 600}, (_, i) => 10 * Math.pow(21600 / 10, i / 599));
const viewMsg = over => Object.assign({type: "genfilter_view", slot: "tone1", fs: 48000, output: true, ok: true,
    summary: "peaking 1 kHz", sections: 5, parallel: 0, taps: 255, delay_ms: 2.65625, streaming_ok: true, problems: [],
    f: grid, mag_db: grid.map(x => -3 * Math.log10(x)), phase_deg: grid.map(() => 10), gd_ms: grid.map(() => 2.65625)},
    over || {});
const mag = byId("gf-mag");
GF.view(viewMsg());
yes("the design line: '5 sections, 255 taps, delay 2.656 ms'", byId("gf-design").textContent ===
    "5 sections, 255 taps, delay 2.656 ms");
yes("no problems: the line empty, so it takes no room (the user's choice, reversing GEN-18)",
    byId("gf-problems").textContent === "" && byId("gf-problems").className.split(" ").includes("gf-line"));
// each plot's trace joins its 600 points (599 lineTo); its grid lines add some more
yes("the magnitude is drawn (at least 599 lineTo calls)", (mag.ctx.calls.lineTo || 0) >= 599);
yes("the phase and group delay are drawn", (byId("gf-phase").ctx.calls.lineTo || 0) >= 599 &&
    (byId("gf-gd").ctx.calls.lineTo || 0) >= 599);
GF.view(viewMsg({slot: "source0", sections: 9}));
yes("a view of another slot is ignored", byId("gf-design").textContent.startsWith("5 sections"));
GF.view(viewMsg({taps: 2047, delay_ms: 21.3, streaming_ok: false,
                 problems: ["block 6 (graphic equaliser): the band at 19.95 kHz lies at or above 0.45 times the " +
                            "sample rate and is left out"]}));
yes("problems and the streaming warning shown in full, as a warning, with the text as title",
    !byId("gf-problems").hidden &&
    byId("gf-problems").textContent.includes("19.95 kHz") && byId("gf-problems").textContent.includes("1023 taps") &&
    byId("gf-problems").className === "small gf-line status-warning" &&
    byId("gf-problems").title === byId("gf-problems").textContent);
GF.view(viewMsg({ok: false, summary: "refused", sections: 0, taps: 0, f: [], mag_db: [], phase_deg: [], gd_ms: [],
                 problems: ["block 2 (peaking): Q must lie between 0.1 and 100"]}));
yes("a refused design: the reason in the error colour", byId("gf-problems").className === "small gf-line status-error" &&
    byId("gf-problems").textContent.startsWith("block 2 (peaking)"));
GF.view(viewMsg({output: false}));
yes("without an output stream the design line says so", byId("gf-design").textContent.endsWith(
    "designed at 48 kHz: no output stream"));

// The editor keeps no room for its messages and lets its blocks grow (the user's choice, reversing ui_audit.md,
// GEN-18): each status line and the roots' list carry .gf-line, none of the reserved-line classes, their text as title;
// an empty .gf-line takes no room; the roots' list and the block list have no height of their own and do not scroll.
{
    for (const id of ["gf-applied", "gf-design", "gf-problems", "gf-pz-list", "gf-note", "gf-msg"]) {
        const e = byId(id), cls = e ? e.className.split(" ") : [];
        yes(`${id}: a .gf-line, no reserved line (msg-line, msg-line-2), its text as title`, !!e &&
            cls.includes("gf-line") && !cls.includes("msg-line") && !cls.includes("msg-line-2") && e.title === e.textContent);
    }
    const css = ["style.css", "generator.css"].map(f => fs.readFileSync(path.join(WEB, f), "utf8")).join("\n");
    const rule = sel => (new RegExp("\\n" + sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " \\{([^}]*)\\}").exec(css) || [])[1];
    yes("an empty .gf-line takes no room (display: none)", /display:\s*none/.test(rule(".gf-line:empty") || ""));
    yes("a .gf-line has no height of its own", !/(min-)?height:/.test(rule(".gf-line") || ""));
    yes("the roots' list has no height of its own and does not scroll",
        !/height:|overflow/.test(rule(".gf-pz-list") || ""));
    yes("the block list is not held to a share of the dialog, nor scrolls on its own (no rule of its own)",
        !/\.gf-blocks\s*\{/.test(css));
    yes("the buttons' row covers the dialog's bottom edge while it scrolls: no bottom padding on the dialog, " +
        "the row padded instead", [...css.matchAll(/\ndialog\.gf-dialog \{([^}]*)\}/g)].some(m => /padding-bottom:\s*0/.test(m[1])) &&
        /padding-bottom:\s*1em/.test(rule("dialog.gf-dialog > .dialog-buttons") || ""));
}

// ---- the map of poles and zeros ------------------------------------------------------------------------------------------
console.log("the map of poles and zeros");
// The roots of a fourth-order Butterworth high-pass at 20 Hz, a notch at 50 Hz with Q 30 and a low-pass pole pair at
// 20 kHz, as the gateway gives them: z = exp(2 pi (sigma + j omega) / fs) from s / 2 pi in hertz.
const zOf = (sx, sy) => [Math.exp(2 * Math.PI * sx / 48000) * Math.cos(2 * Math.PI * sy / 48000),
                         Math.exp(2 * Math.PI * sx / 48000) * Math.sin(2 * Math.PI * sy / 48000)];
const both = (sx, sy, blk) => [[...zOf(sx, sy), blk], [...zOf(sx, -sy), blk]];
const roots = {
    poles: [...both(-7.654, 18.478, 0), ...both(-18.478, 7.654, 0), ...both(-0.833, 49.993, 1),
            ...both(-7000, 19000, 2)],
    zeros: [[1, 0, 0], [1, 0, 0], [1, 0, 0], [1, 0, 0], ...both(0, 50, 1)],
    fir_zeros: 254, parallel_zeros: false,
    blocks: [{block: 0, kind: "highpass", poles: [{f: 20, q: 0.5412, real: false, n: 1}, {f: 20, q: 1.3066, real: false,
              n: 1}], zeros: [{f: 0, q: null, real: true, n: 4}]},
             {block: 1, kind: "notch", poles: [{f: 50, q: 30.0, real: false, n: 1}],
              zeros: [{f: 50, q: null, real: false, n: 1}]},
             {block: 2, kind: "lowpass", poles: [{f: 20248, q: 0.723, real: false, n: 1}], zeros: []}]};
GF.view(viewMsg({roots}));
let pz = GF.debug().pzDrawn;
yes("log radius, the default: 8 poles drawn, the high-pass's 4 zeros at the centre as one, the notch's 2: 3 zeros, " +
    "none beyond", GF.debug().pzMode === "log" && pz.poles === 8 && pz.zeros === 3 && pz.beyond === 0);
yes("the map's canvas drawn on (arcs for the rings and the zeros)", (byId("gf-pz").ctx.calls.arc || 0) >= 3 + 5);
const pzText = byId("gf-pz-list").textContent;
yes("the blocks' roots listed: '1. High-pass: poles 20 Hz Q 0.541, 20 Hz Q 1.31; zeros 0 Hz ×4'",
    pzText.split("\n")[0] === "1. High-pass: poles 20 Hz Q 0.541, 20 Hz Q 1.31; zeros 0 Hz ×4");
yes("  and '2. Notch: poles 50 Hz Q 30; zeros 50 Hz'", pzText.split("\n")[1] === "2. Notch: poles 50 Hz Q 30; zeros 50 Hz");
yes("  and the FIR's zeros said to be left out", pzText.includes("The FIR's 254 zeros are left out of the map."));
yes("the roots' list: its full text is also its title", byId("gf-pz-list").title === pzText);
const modeSel = byId("gf-pz-mode");
check("the planes offered", modeSel.options.length, 5, 0);
modeSel.value = "100";
modeSel.fire("change");
pz = GF.debug().pzDrawn;
yes("s-plane to 100 Hz: the low-pass pair at 20 kHz beyond the radius (2), the rest drawn",
    GF.debug().pzMode === "100" && pz.beyond === 2 && pz.poles === 6);
modeSel.value = "z";
modeSel.fire("change");
pz = GF.debug().pzDrawn;
yes("z-plane: none beyond, and roots near z = 1 fall on few places (fewer than 8 pole markers)",
    pz.beyond === 0 && pz.poles < 8);
modeSel.value = "log";
modeSel.fire("change");
GF.view(viewMsg({ok: false, summary: "refused", sections: 0, taps: 0, f: [], mag_db: [], phase_deg: [], gd_ms: [],
                 roots: {poles: [], zeros: [], fir_zeros: 0, parallel_zeros: false, blocks: []},
                 problems: ["block 2 (peaking): Q must lie between 0.1 and 100"]}));
yes("a refused design: no roots drawn and none listed", GF.debug().pzDrawn.poles === 0 &&
    byId("gf-pz-list").textContent === "");
GF.view(viewMsg({roots}));

// ---- apply, off, the state ------------------------------------------------------------------------------------------------
console.log("apply, off and the state");
byId("gf-apply").fire("click");
m = lastOf("apply");
yes("Apply sends genfilter apply for tone1 with the 7 blocks", m && m.slot === "tone1" && m.blocks.length === 7);
// the gateway's copy of the blocks: the same fields in its own order
const applied = m.blocks.map(b => Object.fromEntries(Object.entries(b).reverse()));
const rowBefore = rows()[0];
state.generator.filters.tone1 = {blocks: applied, summary: "high-pass 20 Hz (Butterworth, order 6); …", sections: 9,
    parallel: 0, taps: 1023, delay_ms: 10.65, streaming_ok: true, message: "applied", loaded: true, fs: 48000,
    in_engine: true};
state.generator.filter_messages.tone1 = "applied: high-pass 20 Hz (Butterworth, order 6); …";
GF.update(state);
yes("the gateway's copy of the blocks just applied leaves the block list as it is (not drawn again)",
    rows()[0] === rowBefore);
yes("the applied line shows the state's summary", byId("gf-applied").textContent ===
    "Applied: high-pass 20 Hz (Butterworth, order 6); …");
yes("'Not applied.' goes once the blocks are the applied ones, its line empty and taking no room",
    byId("gf-note").textContent === "" && byId("gf-note").className.split(" ").includes("gf-line"));
yes("the gateway's plain confirmation 'applied: …' is not shown, its line kept (ui_audit.md, GEN-19)",
    byId("gf-msg").textContent === "" && !byId("gf-msg").hidden);
// the row's filter box (Section 25.5): the applied blocks in short, then the sections, taps and delay
// (the low shelf was removed and the notch bypassed above)
let bx = GF.box("tone1");
yes(`the filter box: the active blocks in short ('${bx.lines[0].text}')`, bx.lines[0].text ===
    "High-pass 20 Hz, peaking 1 kHz -4 dB, low-pass 10 kHz, high shelf 10 kHz -6 dB, third-octave equaliser, " +
    "FIR from 3 points" && bx.lines[0].cls === "" && bx.title === state.generator.filters.tone1.summary);
yes(`  then sections, taps and delay ('${bx.lines[1].text}')`, bx.lines[1].text === "9 sections, 1023 taps, 10.7 ms" &&
    bx.lines[1].cls === "");
yes("  with room for its curve, not dimmed, and no curve before the gateway's answer",
    bx.curve === true && bx.dim === false && GF.thumb("tone1") === null);
bx = GF.box("source5");
yes("a slot without a filter: 'No filter', dimmed (class none), no second line, 'No filter' as its title",
    bx.lines[0].text === "No filter" && bx.lines[0].cls === "none" && bx.lines[1].text === "" && bx.title === "No filter");
yes("  and no room for a curve", !bx.curve && GF.thumb("source5") === null);
state.generator.filters.tone1.loaded = false;
GF.update(state);
bx = GF.box("tone1");
// the warning first, so that the box's ellipsis cuts the figures and not the warning (ui_audit.md, GEN-6)
yes(`a filter the engine does not have: 'Not loaded' first on line 2, as a warning ('${bx.lines[1].text}')`,
    bx.lines[1].text === "Not loaded · 9 sections, 1023 taps, 10.7 ms" && bx.lines[1].cls === "status-warning");
yes("  and its title says so after the summary",
    bx.title === state.generator.filters.tone1.summary + " (not loaded)");
yes("  and its curve is dimmed", bx.curve === true && bx.dim === true);
state.generator.filters.tone1.loaded = true;
state.generator.filters.source7 = {blocks: [{kind: "notch", bypass: true, freq_hz: 50, q: 5},
                                            {kind: "peaking", bypass: true, freq_hz: 1000, q: 1, gain_db: 3}],
                                   summary: "all blocks bypassed", sections: 0, parallel: 0, taps: 0, delay_ms: 0,
                                   streaming_ok: true, message: "", loaded: true};
state.generator.engine_slots = ["tone3"];
GF.update(state);
bx = GF.box("source7");
yes("every block bypassed: said dimmed, with the number of blocks, and no room for a curve",
    bx.lines[0].text === "All blocks bypassed" && bx.lines[0].cls === "none" && bx.lines[1].text === "2 blocks" &&
    !bx.curve);
bx = GF.box("tone3");
yes("a filter the engine has but the gateway does not know: a warning, no second line, what to do in its title",
    bx.lines[0].text === "Filter of an earlier session" && bx.lines[0].cls === "status-warning" &&
    bx.lines[1].text === "" && bx.title === "Filter of an earlier session: Off or Apply replaces it.");
delete state.generator.filters.source7;
state.generator.engine_slots = [];
// another page applies a new filter: blocks not changed here follow it
const other = [{kind: "notch", bypass: false, freq_hz: 50, q: 5}];
state.generator.filters.tone1 = Object.assign({}, state.generator.filters.tone1, {blocks: other, summary: "notch 50 Hz, Q 5"});
later();
GF.update(state);
yes("blocks unchanged here follow a filter another page applied", rows().length === 1 &&
    GF.debug().blocks[0].kind === "notch" && lastOf("preview").blocks[0].freq_hz === 50);
later();
add("peaking");
yes("Revert is offered once the blocks differ", !byId("gf-revert").disabled);
later();
byId("gf-revert").fire("click");
yes("Revert: the applied blocks again", rows().length === 1 && lastOf("preview").blocks.length === 1);
byId("gf-off").fire("click");
m = lastOf("off");
yes("Off sends genfilter off for tone1", m && m.slot === "tone1");
state.generator.filter_messages.tone1 = "refused: a streaming source plays";
GF.update(state);
yes("a refusal from the gateway in the error colour", byId("gf-msg").className === "small gf-line status-error" &&
    byId("gf-msg").textContent === "refused: a streaming source plays");
// The slot's reply (interfaces.md, Section 8.3; ui_audit.md, decision 4, GEN-19): a refusal or a warning only, and
// only when the state's replies name this page's connection or do not tag it (the gateway's own), never one tagged for another page or -2.
const gfSaid = (text, replies) => {
    state.generator.filter_messages.tone1 = text;
    if (replies === undefined) delete state.replies; else state.replies = replies;
    GF.update(state);
    const e = byId("gf-msg");
    return {text: e.textContent, cls: e.className};
};
let gs = gfSaid("kept; loaded when the engine has an output stream");
yes("'kept; loaded when the engine has an output stream': a warning, in the caution colour",
    gs.text.startsWith("kept;") && gs.cls === "small gf-line status-warning");
const LEFT = "applied: third-octave equaliser; block 1 (Graphic equaliser): the band at 20 kHz lies at or above 0.45 " +
    "times the sample rate and is left out";
gs = gfSaid(LEFT);
yes("'applied: …' with a band left out: a warning", gs.text === LEFT && gs.cls === "small gf-line status-warning");
for (const plain of ["off", "loaded for 48000 Hz: notch 50 Hz, Q 5", "every block bypassed: plays unfiltered"]) {
    gs = gfSaid(plain);
    yes(`the plain '${plain}' is not shown`, gs.text === "" && gs.cls === "small gf-line");
}
gs = gfSaid("not loaded at 44100 Hz: the design is not stable");
yes("'not loaded at 44100 Hz: …' after a new rate: a refusal", gs.cls === "small gf-line status-error");
run('ScmReplies.hello({type: "page", id: 3})');
check("the page message is taken: connection 3", run("ScmReplies.page"), 3, 0);
const REF = "refused: a streaming source plays";
gs = gfSaid(REF, {"generator.filter_messages.tone1": 8});
yes("a refusal of page 8's request: not shown", gs.text === "");
gs = gfSaid(REF, {"generator.filter_messages.tone1": 3});
yes("the same refusal of this page's request: shown, error colour", gs.text === REF &&
    gs.cls === "small gf-line status-error");
gs = gfSaid(REF, {"generator.filter_messages.source2": 8});
yes("another slot's tag leaves this slot's reply untagged, the gateway's own: shown", gs.text === REF);
gs = gfSaid(REF, {});
yes("a reply without a tag in a tagging state (a reload at a new rate): shown", gs.text === REF);
gs = gfSaid(REF, {"generator.filter_messages.tone1": -2});
yes("a reply tagged -2, a request over an HTTP route: not shown", gs.text === "");
gs = gfSaid(REF);
yes("a state without replies: shown as before", gs.text === REF);

// ---- closing, other slots, the FRA ------------------------------------------------------------------------------------
console.log("closing, other slots and the FRA's stimulus");
let ev = keydown("Escape");
yes("Escape shuts the editor and is taken (the page's own Escape leaves its dialogs)", !dlg.open && ev.defaultPrevented);
ev = keydown("Escape");
yes("with the editor shut, Escape is left to the page", !ev.defaultPrevented);
GF.open("source2", "Source 3", anchor);
yes("Source 3: slot source2, no blocks of its own yet", GF.debug().slot === "source2" && rows().length === 0 &&
    lastOf("preview").slot === "source2");
later();
add("lowpass");
GF.open("tone1", "Tone 2", anchor);
yes("back on tone1: its blocks as left", GF.debug().blocks.length === 1 && GF.debug().blocks[0].kind === "notch");
GF.open("source2", "Source 3", anchor);
yes("and on source2: the low-pass added there, kept while the page is open", GF.debug().blocks.length === 1 &&
    GF.debug().blocks[0].kind === "lowpass");
byId("gf-close").fire("click");
yes("Close shuts it", !dlg.open);
state.fra_phase = "measuring";
GF.update(state);
GF.open("fra", "FRA stimulus", anchor);
yes("the FRA's slot while a measurement runs: Apply and Off disabled, said in view, of its stimulus (GEN-23)",
    byId("gf-apply").disabled && byId("gf-off").disabled &&
    byId("gf-note").textContent === "The measurement runs: the filter of its stimulus cannot change until it ends.");
yes("its previews name slot fra", lastOf("preview").slot === "fra");
state.fra_phase = "complete";
GF.update(state);
yes("after the measurement: Apply enabled again", !byId("gf-apply").disabled);

// ---- the coefficients block (interfaces.md, Section 32) -------------------------------------------------------------------
console.log("the coefficients block");
const nBefore = rows().length;
add("coefficients");
const cRow = () => rows()[nBefore];
let cb = lastOf("preview").blocks[nBefore];
yes("a coefficients block starts as one tap of 1, gain 1, designed at the view's rate (48 kHz)",
    cb && cb.kind === "coefficients" && cb.form === "fir" && cb.fir.join() === "1" && cb.gain === 1 && cb.fs_hz === 48000);
const areas = () => all(cRow()).filter(e => e.tagName === "TEXTAREA");
const cStatus = () => all(cRow()).find(e => e.tagName === "P" && e.className.includes("coeff-status"));
const formSel = all(cRow()).find(e => e.tagName === "SELECT" && e.id.endsWith("-form"));
const typeInto = (area, text) => { later(); area.value = text; area.fire("input"); timers.splice(0).forEach(fn => fn && fn()); };
typeInto(areas()[0], "[0.5, -0.25,\n 0.125]");
cb = lastOf("preview").blocks[nBefore];
yes("taps pasted as a Python list are sent: 0.5, -0.25, 0.125", cb.fir.join() === "0.5,-0.25,0.125");
yes("the line under the box says what was read: '3 taps'", cStatus().textContent === "3 taps" &&
    !cStatus().className.includes("status-warning"));
later();
formSel.value = "zpk";
formSel.fire("change");
cb = lastOf("preview").blocks[nBefore];
yes("the form zeros, poles and gain: two boxes, the block's taps dropped, no zeros or poles yet",
    areas().length === 2 && !("fir" in cb) && cb.zeros.length === 0 && cb.poles.length === 0);
typeInto(areas()[1], "0.9000 + 0.1000i\n0.9000 - 0.1000i");
cb = lastOf("preview").blocks[nBefore];
yes("poles as MATLAB shows them are read as a conjugate pair", JSON.stringify(cb.poles) === "[[0.9,0.1],[0.9,-0.1]]");
const nSent = sent.length;
typeInto(areas()[0], "0.5, x");
yes("a zero that is not a number: named on the line as a warning, nothing sent, the zeros kept",
    cStatus().textContent.startsWith('Not read: line 1: "x" is not a number') &&
    cStatus().className.includes("status-warning") && sent.length === nSent && cb.zeros.length === 0);
later();
formSel.value = "sos";
formSel.fire("change");
typeInto(areas()[0], "% exported\nSOS Matrix:\n1 2 1 1 -0.5 0.25\n1 0 -1 2 0.1 0\nScale Values:\n0.5\n0.2");
cb = lastOf("preview").blocks[nBefore];
yes("sections with MATLAB's scale values: two rows, the gain their product 0.1",
    cb.sos.length === 2 && cb.sos[1].join() === "1,0,-1,2,0.1,0" && Math.abs(cb.gain - 0.1) < 1e-15);
const cIds = all(dlg).map(e => e.id).filter(Boolean);
check("ids in the dialog repeated, with the coefficients block", cIds.length - new Set(cIds).size, 0, 0);
GF.view(viewMsg({slot: lastOf("preview").slot, taps: 64, delay_ms: null}));
yes("a design that is not linear phase: '5 sections, 64 taps, not linear phase'",
    byId("gf-design").textContent === "5 sections, 64 taps, not linear phase");

// ---- the pages' markup and wiring ---------------------------------------------------------------------------------------
console.log("the pages");
const gen = fs.readFileSync(path.join(WEB, "generator.html"), "utf8");
const fra = fs.readFileSync(path.join(WEB, "fra.html"), "utf8");
const order = (html, names) => names.map(n => html.indexOf(`/static/${n}`)).every((p, i, a) => p >= 0 && (i === 0 || p > a[i - 1]));
yes("generator.html loads plot.js, coeffparse.js, filterblocks.js, polezero.js, genfilter.js, generator.js, header.js " +
    "in that order", order(gen, ["plot.js", "coeffparse.js", "filterblocks.js", "polezero.js", "genfilter.js",
                                 "generator.js", "header.js"]));
yes("the Generator page's dialogs have no filter lines", !/id="(t|d)-filter/.test(gen));
yes("the FRA page has no filter line and does not load the editor", !/fra-gf-|genfilter/.test(fra));
const genJs = fs.readFileSync(path.join(WEB, "generator.js"), "utf8");
const fraJs = fs.readFileSync(path.join(WEB, "fra.js"), "utf8");
yes("generator.js opens the editor from a row's filter box, beside it",
    genJs.includes("GenFilter.open(slotOf(i), rowName(i), box)"));
yes("generator.js passes state and genfilter_view messages on", genJs.includes("GenFilter.update(m)") &&
    genJs.includes('m.type === "genfilter_view") GenFilter.view(m)'));
yes("fra.js does not use the editor", !/GenFilter/.test(fraJs));

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
