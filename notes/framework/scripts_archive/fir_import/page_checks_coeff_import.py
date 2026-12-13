"""The page checks for the coefficient import (plan Section 63): genfilter_page_check.js and generator_page_check.js
load coeffparse.js, offer nine kinds, and genfilter_page_check.js checks the coefficients block (FIR taps typed,
zeros and poles in MATLAB's form, a line that cannot be read, sections with scale values, a view without a constant
delay); filters_page_check.js gains document.createElement for the fields the editor makes, loads coeffparse.js and
checks the panel Imported coefficients. Run once from the repository's root."""
from pathlib import Path


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("frontend/checks/genfilter_page_check.js", [
    ("""for (const f of ["display.js", "plot.js", "replies.js", "units.js", "filterblocks.js", "polezero.js", "genfilter.js"])""",
     """for (const f of ["display.js", "plot.js", "replies.js", "units.js", "coeffparse.js", "filterblocks.js", "polezero.js", "genfilter.js"])"""),
    ("""check("the kinds offered to add", kindSel.options.length, 8, 0);
yes("in the contract's order: highpass, lowpass, peaking, notch, lowshelf, highshelf, graphic, response",
    kindSel.options.map(o => o.value).join() === "highpass,lowpass,peaking,notch,lowshelf,highshelf,graphic,response");""",
     """check("the kinds offered to add", kindSel.options.length, 9, 0);
yes("in the contract's order: highpass, lowpass, peaking, notch, lowshelf, highshelf, graphic, response, coefficients",
    kindSel.options.map(o => o.value).join() ===
        "highpass,lowpass,peaking,notch,lowshelf,highshelf,graphic,response,coefficients");"""),
    ("""// ---- the pages' markup and wiring ---------------------------------------------------------------------------------------
console.log("the pages");""",
     """// ---- the coefficients block (interfaces.md, Section 32) -------------------------------------------------------------------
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
typeInto(areas()[0], "[0.5, -0.25,\\n 0.125]");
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
typeInto(areas()[1], "0.9000 + 0.1000i\\n0.9000 - 0.1000i");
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
typeInto(areas()[0], "% exported\\nSOS Matrix:\\n1 2 1 1 -0.5 0.25\\n1 0 -1 2 0.1 0\\nScale Values:\\n0.5\\n0.2");
cb = lastOf("preview").blocks[nBefore];
yes("sections with MATLAB's scale values: two rows, the gain their product 0.1",
    cb.sos.length === 2 && cb.sos[1].join() === "1,0,-1,2,0.1,0" && Math.abs(cb.gain - 0.1) < 1e-15);
const cIds = all(dlg).map(e => e.id).filter(Boolean);
check("ids in the dialog repeated, with the coefficients block", cIds.length - new Set(cIds).size, 0, 0);
GF.view(viewMsg({slot: lastOf("preview").slot, taps: 64, delay_ms: null}));
yes("a design that is not linear phase: '5 sections, 64 taps, not linear phase'",
    byId("gf-design").textContent === "5 sections, 64 taps, not linear phase");

// ---- the pages' markup and wiring ---------------------------------------------------------------------------------------
console.log("the pages");"""),
    ("""yes("generator.html loads plot.js, filterblocks.js, polezero.js, genfilter.js, generator.js, header.js in that order",
    order(gen, ["plot.js", "filterblocks.js", "polezero.js", "genfilter.js", "generator.js", "header.js"]));""",
     """yes("generator.html loads plot.js, coeffparse.js, filterblocks.js, polezero.js, genfilter.js, generator.js, header.js " +
    "in that order", order(gen, ["plot.js", "coeffparse.js", "filterblocks.js", "polezero.js", "genfilter.js",
                                 "generator.js", "header.js"]));"""),
])

edit("frontend/checks/generator_page_check.js", [
    ("""for (const f of ["display.js", "plot.js", "replies.js", "units.js", "fftdialog.js", "knob.js", "filterblocks.js", "polezero.js", "genfilter.js", "generator.js"])""",
     """for (const f of ["display.js", "plot.js", "replies.js", "units.js", "fftdialog.js", "knob.js", "coeffparse.js", "filterblocks.js", "polezero.js", "genfilter.js", "generator.js"])"""),
])

edit("frontend/checks/filters_page_check.js", [
    ("""    document: {getElementById: id => elements[id] || element(id, {}), documentElement: {}},""",
     """    document: {getElementById: id => elements[id] || element(id, {}), documentElement: {}, createElement: made},"""),
    ("""const sent = [];
let clock = 0;""",
     """// The elements the coefficients' editor makes (coeffparse.js): found by their id once it is set, their listeners kept
// by that id as filters.html's elements' are.
function made(tag) {
    const el = element("", {tagName: tag.toUpperCase(), children: [],
        append(...xs) { this.children.push(...xs); },
        replaceChildren(...xs) { this.children = xs; },
        addEventListener(type, fn) { const k = this.id; ((listeners[k] = listeners[k] || {})[type] = listeners[k][type] || []).push(fn); },
        click() {}});
    delete elements[""];
    let own = "";
    Object.defineProperty(el, "id", {get() { return own; }, set(v) { own = v; elements[v] = el; }, configurable: true});
    return el;
}
const sent = [];
let clock = 0;"""),
    ("""for (const f of ["display.js", "plot.js", "replies.js", "units.js", "filters.js"])""",
     """for (const f of ["display.js", "plot.js", "replies.js", "units.js", "coeffparse.js", "filters.js"])"""),
])
