// Checks the scale controls in the plot headings (notes/framework/interfaces.md, Section 9.2): the 1-2-5 list
// (steps125), one step from a value in the list, between two values, from the range Auto drew and at the ends
// (scaleStep), and the control's buttons (scaleControl) with stand-in elements, in both copies of the code, plot.js
// and lockin.js. It also checks that the lists the headings step (Time span and Vertical range on the main page and in
// the generator's Preview settings) hold an unbroken 1-2-5 sequence, and that every part a page's script names is in
// its HTML. The functions are taken from the pages' own source; no browser, gateway or engine is used.
//
//     node frontend/checks/scale_controls_check.js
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

// A function's source, from "function name(" to its closing brace at the start of a line.
function cut(src, name) {
    const i = src.indexOf(`function ${name}(`);
    if (i < 0) throw new Error(`${name} not found`);
    const end = /\r?\n}/.exec(src.slice(i));
    return src.slice(i, i + end.index + end[0].length);
}

// Stand-in elements: a value, a disabled flag, a text, and click listeners that the check fires.
function standIns() {
    const els = {};
    const get = id => els[id] || (els[id] = {id, disabled: false, textContent: "", value: "", listeners: [],
        classList: (() => { const s = new Set(); return {toggle: (c, on) => (on ? s.add(c) : s.delete(c)), contains: c => s.has(c)}; })(),
        addEventListener(type, fn) { if (type === "click") this.listeners.push(fn); },
        click() { for (const fn of this.listeners) fn(); }});
    return {els, document: {getElementById: get}};
}

for (const file of ["plot.js", "lockin.js"]) {
    console.log(file);
    const src = fs.readFileSync(path.join(WEB, file), "utf8");
    const {els, document} = standIns();
    const sandbox = {Math, Number, String, Array, document};
    vm.createContext(sandbox);
    vm.runInContext(["steps125", "scaleStep", "scaleControl", "setField"].map(n => cut(src, n)).join("\n") +
        "\nthis.steps125 = steps125; this.scaleStep = scaleStep; this.scaleControl = scaleControl;", sandbox);
    const {steps125, scaleStep, scaleControl} = sandbox;

    // the list: 1 ms to 1 s has ten values, written as plainly as list options
    const l = steps125(1e-3, 1);
    check("steps125(1e-3, 1): count", l.length, 10, 0);
    checkText("steps125(1e-3, 1): values", l.join(","), "0.001,0.002,0.005,0.01,0.02,0.05,0.1,0.2,0.5,1");
    const wide = steps125(1e-9, 10);
    check("steps125(1e-9, 10): count (10 decades and the end value)", wide.length, 31, 0);
    checkText("steps125(1e-9, 10): first and last", `${wide[0]},${wide[wide.length - 1]}`, "1e-9,10");
    const spans = steps125(1, 10000);
    checkText("steps125(1, 10000): first and last", `${spans[0]},${spans[spans.length - 1]}`, "1,10000");

    // one step
    check("scaleStep: 0.01 up", scaleStep(l, 0.01, 1), 0.02, 0);
    check("scaleStep: 0.01 down", scaleStep(l, 0.01, -1), 0.005, 0);
    check("scaleStep: 0.03 (between) up", scaleStep(l, 0.03, 1), 0.05, 0);
    check("scaleStep: 0.03 (between) down", scaleStep(l, 0.03, -1), 0.02, 0);
    check("scaleStep: 30 s typed, up", scaleStep(spans, 30, 1), 50, 0);
    check("scaleStep: 30 s typed, down", scaleStep(spans, 30, -1), 20, 0);
    check("scaleStep: 1 up is past the end (null as -1)", scaleStep(l, 1, 1) === null ? -1 : 0, -1, 0);
    check("scaleStep: 0.001 down is past the end (null as -1)", scaleStep(l, 0.001, -1) === null ? -1 : 0, -1, 0);
    check("scaleStep: no value yet (null as -1)", scaleStep(l, null, 1) === null ? -1 : 0, -1, 0);
    check("scaleStep: a value with rounding noise, 0.1 * 3 = 0.30000000000000004, down", scaleStep(l, 0.1 * 3, -1), 0.2, 0);

    // the control: a y axis with Auto, the range Auto draws being 0.3 (half height)
    let value = "auto";
    const sets = [];
    const refresh = scaleControl("t-y", {values: () => l, get: () => value, set: v => { sets.push(v); value = v; },
        text: v => v === "auto" ? "Auto" : `±${v} FS`, auto: () => 0.3});
    refresh();
    // while Auto holds, the box shows the list's value at or above the range Auto draws, greyed (ui_audit.md, REN-6)
    checkText("control: box with Auto in force (the range 0.3, the list's 0.5)", els["t-y-val"].textContent, "±0.5 FS");
    check("control: the box greyed while Auto holds (1 yes)", els["t-y-val"].classList &&
          els["t-y-val"].classList.contains("auto-range") ? 1 : 0, 1, 0);
    check("control: Auto greyed with Auto in force (1 yes)", els["t-y-auto"].disabled ? 1 : 0, 1, 0);
    els["t-y-dn"].click();
    check("control: - from Auto at 0.3 gives 0.2", value, 0.2, 0);
    checkText("control: box after the step", els["t-y-val"].textContent, "±0.2 FS");
    check("control: Auto usable again (0 not greyed)", els["t-y-auto"].disabled ? 1 : 0, 0, 0);
    els["t-y-up"].click(); els["t-y-up"].click();
    check("control: + twice from 0.2 gives 1", value, 1, 0);
    check("control: + greyed at the end of the list (1 yes)", els["t-y-up"].disabled ? 1 : 0, 1, 0);
    els["t-y-up"].click();
    check("control: + at the end sets nothing (sets so far)", sets.length, 3, 0);
    els["t-y-auto"].click();
    checkText("control: Auto puts auto in force", String(value), "auto");

    // an axis with a fixed scale for now (the lock-in page's theta): both buttons greyed, the fixed text shown
    let fixed = true;
    const r2 = scaleControl("t-f", {values: () => l, get: () => 0.1, set: () => {}, text: v => String(v),
        fixed: () => fixed, fixedText: "±180°"});
    r2();
    checkText("fixed axis: box", els["t-f-val"].textContent, "±180°");
    check("fixed axis: - greyed (1 yes)", els["t-f-dn"].disabled ? 1 : 0, 1, 0);
    check("fixed axis: + greyed (1 yes)", els["t-f-up"].disabled ? 1 : 0, 1, 0);
    fixed = false; r2();
    check("fixed axis released: - usable (0)", els["t-f-dn"].disabled ? 1 : 0, 0, 0);
}

// The lists the headings step: an unbroken 1-2-5 sequence (each value 2, 2.5 or 2 times the one before)
function options(html, id) {
    const m = new RegExp(`<select id="${id}"[^>]*>([\\s\\S]*?)</select>`).exec(html);  // other attributes may follow
    return [...m[1].matchAll(/<option value="([^"]*)"/g)].map(o => parseFloat(o[1])).filter(v => v > 0)
        .sort((a, b) => a - b);
}
const pages = {"index.html": ["span", "vrange"], "generator.html": ["pv-span", "pv-vrange"]};
for (const [page, ids] of Object.entries(pages)) {
    console.log(page);
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    for (const id of ids) {
        const v = options(html, id);
        let breaks = 0;
        for (let i = 1; i < v.length; i++) {
            const r = v[i] / v[i - 1];
            if (!(Math.abs(r - 2) < 1e-9 || Math.abs(r - 2.5) < 1e-9)) breaks++;
        }
        check(`${id}: steps outside 1-2-5 among ${v.length} values`, breaks, 0, 0);
    }
}

// Every part a script names is in its page
const parts = {"index.html": ["scope-x", "scope-y"], "generator.html": ["pv-x", "pv-y"], "lockin.html": ["li-x", "li-y"]};
for (const [page, names] of Object.entries(parts)) {
    console.log(`${page}: the controls' parts`);
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    for (const n of names) {
        const want = n.endsWith("-y") ? ["dn", "val", "up", "auto"] : n === "li-x" ? ["dn", "up"] : ["dn", "val", "up"];
        const missing = want.filter(p => !html.includes(`id="${n}-${p}"`));
        check(`${n}: parts missing (${missing.join(", ") || "none"})`, missing.length, 0, 0);
    }
}

console.log(failed.length ? `FAILED: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
