// Checks the information icons (notes/framework/interfaces.md, Section 9.3). In every page: each icon (a button of class
// "info") names an existing bubble of class "info-pop" with popover="manual", ids are not repeated, and an icon whose
// bubble the page's script fills is hidden at first. The behaviour in header.js, cut from its source and run with
// stand-in elements: the bubble shows on hover and goes a moment after the pointer leaves, a click pins it, a click
// elsewhere or Escape closes it, a second click on the icon closes it, another icon's bubble replaces it, and a click
// on an icon does not fold the box of a summary it sits in. No dialog opens with the focus on an icon, whose bubble
// would then show (interfaces.md, Section 9.10, item 4): in a page's markup, a dialog's element with autofocus or,
// without one, its first element that Tab reaches is not an icon; a script that builds a floating dialog holding icons
// names an element with autofocus (a reading of its source, which this check does not run). No browser, gateway or
// engine is used.
//
//     node frontend/checks/info_icons_check.js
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

// ---- the markup of every page ---------------------------------------------------------------------------------------
const attrs = tag => Object.fromEntries([...tag.matchAll(/([\w-]+)(?:="([^"]*)")?/g)].map(m => [m[1], m[2] ?? true]));
for (const page of fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort()) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
    const repeated = ids.filter((id, i) => ids.indexOf(id) !== i);
    const icons = [...html.matchAll(/<button\b([^>]*\bclass="info"[^>]*)>/g)].map(m => attrs(m[1]));
    if (!icons.length && !repeated.length) continue;
    console.log(page);
    check(`ids repeated (${repeated.join(", ") || "none"})`, repeated.length, 0, 0);
    for (const a of icons) {
        const pop = new RegExp(`<(\\w+)\\b([^>]*\\bid="${a["data-info"]}"[^>]*)>([^<]*)<(/?)`).exec(html);
        const pa = pop ? attrs(pop[2]) : {};
        check(`${a.id}: its bubble ${a["data-info"]} exists, of class info-pop, popover manual (1 yes)`,
              pop && String(pa.class).split(" ").includes("info-pop") && pa.popover === "manual" ? 1 : 0, 1, 0);
        check(`${a.id}: id is the bubble's id with -i (1 yes)`, a.id === `${a["data-info"]}-i` ? 1 : 0, 1, 0);
        // a bubble that is empty in the page (its closing tag follows at once) is written by the script, and its icon
        // starts hidden; one that opens with an equation is not empty
        if (pop && !pop[3].trim() && pop[4] === "/") check(`${a.id}: empty bubble, icon hidden at first (1 yes)`, a.hidden ? 1 : 0, 1, 0);
    }
    // A dialog opens with the focus on its element with autofocus or, without one, on its first element that Tab
    // reaches (HTML, the dialog focusing steps and the focus delegate): not hidden, disabled or out of the order
    // (tabindex="-1"). That element is not an information icon (ui_audit.md, the bubble that opened with seven
    // dialogs).
    for (const [, da, body] of html.matchAll(/<dialog\b([^>]*)>([\s\S]*?)<\/dialog>/g)) {
        const d = attrs(da);
        const auto = /<[\w-]+\b[^>]*\bautofocus\b/.test(body);
        let first = null;
        for (const [, tag, ta] of body.matchAll(/<(button|select|input|textarea|summary|a)\b([^>]*)>/g)) {
            const a = attrs(ta);
            if (a.hidden || a.disabled || a.tabindex === "-1" || (tag === "input" && a.type === "hidden") ||
                (tag === "a" && !a.href)) continue;
            first = {tag, a};
            break;
        }
        const onIcon = !auto && !!first && first.tag === "button" && String(first.a.class).split(" ").includes("info");
        const where = auto ? "its element with autofocus" : first ? first.a.id || first.tag : "the dialog itself";
        check(`${d.id}: opens with the focus on ${where}, not on an information icon (1 yes)`, onIcon ? 0 : 1, 1, 0);
    }
}

// ---- the dialogs that scripts build ---------------------------------------------------------------------------------
// A script that builds a floating dialog holding information icons names an element with autofocus, the title where
// the dialog's first element that Tab reaches would be an icon: a reading of the script's source.
console.log("scripts that build floating dialogs with information icons");
for (const file of fs.readdirSync(WEB).filter(f => f.endsWith(".js")).sort()) {
    const js = fs.readFileSync(path.join(WEB, file), "utf8");
    const builds = /<dialog\b[^>]*\bclass="[^"]*\bfloating\b/.test(js) ||
        /node\("dialog",\s*\{[^}]*className:\s*"floating\b/.test(js);
    const icons = /class="info"|className:\s*"info"|\binfoIcon\(/.test(js);
    if (!builds || !icons) continue;
    check(`${file}: names an element with autofocus (1 yes)`, /\bautofocus\b/.test(js) ? 1 : 0, 1, 0);
}

// ---- the behaviour in header.js ------------------------------------------------------------------------------------
const src = fs.readFileSync(path.join(WEB, "header.js"), "utf8");
const start = src.indexOf("    // ---- information icons");
const code = src.slice(start, src.lastIndexOf("})();"));
const timers = [];
const docListeners = {};
function element(id, rect) {
    const listeners = {};
    return {id, dataset: {}, open: false, style: {}, offsetWidth: 200, offsetHeight: 60, attrs: {}, children: [],
        setAttribute(k, v) { this.attrs[k] = v; },
        matches(sel) { return sel === ":popover-open" && this.open; },
        showPopover() { if (this.open) throw new Error("already open"); this.open = true; },
        hidePopover() { if (!this.open) throw new Error("already closed"); this.open = false; },
        getBoundingClientRect: () => rect || {left: 100, top: 100, right: 124, bottom: 120},
        contains(t) { return t === this; },
        closest(sel) { return sel === "button.info" && this.isIcon ? this : null; },
        addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
        fire(t, ev) { const e = Object.assign({preventDefault() { e.prevented = true; }}, ev); (listeners[t] || []).forEach(f => f(e)); return e; }};
}
const els = {};
for (const [b, p] of [["a-i", "a"], ["b-i", "b"]]) {
    els[b] = Object.assign(element(b), {isIcon: true});
    els[b].dataset.info = p;
    els[p] = element(p);
}
const elsewhere = element("panel");
const sandbox = {
    $: id => els[id],
    document: {querySelectorAll: sel => sel === "button.info" ? [els["a-i"], els["b-i"]] : [],
               addEventListener(t, fn) { (docListeners[t] = docListeners[t] || []).push(fn); }},
    setTimeout: (fn, ms) => { timers.push({fn, ms}); return timers.length; },
    clearTimeout: id => { if (id && timers[id - 1]) timers[id - 1].fn = null; },
    innerWidth: 1280, innerHeight: 720, Math,
};
vm.createContext(sandbox);
vm.runInContext(code, sandbox);
const runTimers = () => { for (const t of timers.splice(0)) if (t.fn) t.fn(); };
const doc = (t, ev) => (docListeners[t] || []).forEach(f => f(ev));
const A = els["a-i"], a = els.a, B = els["b-i"], b = els.b;

console.log("header.js behaviour");
check("icon described by its bubble (1 yes)", A.attrs["aria-describedby"] === "a" ? 1 : 0, 1, 0);
A.fire("mouseenter");
check("hover shows the bubble (1 open)", a.open ? 1 : 0, 1, 0);
check("bubble placed below the icon, top 124 px", parseFloat(a.style.top), 124, 0);
A.fire("mouseleave");
check("just after leaving, the bubble stays for the delay (1 open)", a.open ? 1 : 0, 1, 0);
check("the delay is 300 ms", timers.length ? timers[timers.length - 1].ms : -1, 300, 0);
a.fire("mouseenter");
runTimers();
check("pointer moved onto the bubble: it stays (1 open)", a.open ? 1 : 0, 1, 0);
a.fire("mouseleave");
runTimers();
check("pointer left the bubble: it goes after the delay (0 closed)", a.open ? 1 : 0, 0, 0);
const ev = A.fire("click");
check("click pins the bubble (1 open)", a.open ? 1 : 0, 1, 0);
check("click on an icon does not fold a summary's box (default prevented, 1 yes)", ev.prevented ? 1 : 0, 1, 0);
A.fire("mouseleave");
runTimers();
check("pinned: leaving does not close it (1 open)", a.open ? 1 : 0, 1, 0);
doc("pointerdown", {target: a});
check("pinned: a click inside the bubble keeps it (1 open)", a.open ? 1 : 0, 1, 0);
doc("pointerdown", {target: elsewhere});
check("pinned: a click elsewhere closes it (0 closed)", a.open ? 1 : 0, 0, 0);
A.fire("click");
const escEv = {key: "Escape", prevented: false, stopped: false,
    preventDefault() { this.prevented = true; }, stopPropagation() { this.stopped = true; }};
doc("keydown", escEv);
check("pinned: Escape closes it (0 closed)", a.open ? 1 : 0, 0, 0);
check("Escape closing a bubble stops propagation and prevents default (1 yes)", escEv.prevented && escEv.stopped ? 1 : 0, 1, 0);
A.fire("click");
doc("pointerdown", {target: A});
A.fire("click");
check("pinned: a second click on the icon closes it (0 closed)", a.open ? 1 : 0, 0, 0);
A.fire("click");
B.fire("click");
check("another icon: the first bubble closes (0 closed)", a.open ? 1 : 0, 0, 0);
check("another icon: its own bubble shows (1 open)", b.open ? 1 : 0, 1, 0);
doc("keydown", {key: "Escape"});
// near the bottom of the window the bubble goes above the icon
els["a-i"].getBoundingClientRect = () => ({left: 1250, top: 690, right: 1274, bottom: 710});
A.fire("mouseenter");
check("near the bottom: bubble above the icon, top 690 - 60 - 4 = 626 px", parseFloat(a.style.top), 626, 0);
check("near the right edge: bubble kept inside, left 1280 - 200 - 8 = 1072 px", parseFloat(a.style.left), 1072, 0);

console.log(failed.length ? `FAILED: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
