// A mock of the impedance page's calibration panel (impedance_plan.md, Section 8.1), to show how the correction's
// equation looks with the terms of skipped steps greyed out. It renders each mode's display form with KaTeX as MathML
// (output "mathml": the browser draws it natively, no KaTeX script, style sheet or fonts are needed on the page) and
// writes one HTML file per case. The controls are the browser's own; colour marks only a skipped step (the caution
// colour) and the greyed terms. The statuses are placeholders, not measurements.
//
//     node impedance_panel_mock.js <path to katex.min.js> <output folder>
"use strict";
const fs = require("fs");
const path = require("path");
const katex = require(process.argv[2]);
const out = process.argv[3];

const GREY = "#A0A0A0";

// The display forms (Eqs. 28 and 29 of the plan): every parameter as its own term, under the step that measures it.
// A skipped step's term is drawn grey, with the value that stands in for it.
function term(sym, step, skipped) {
    const t = String.raw`\underbrace{${sym}}_{\text{${step}}}`;
    return skipped ? String.raw`\textcolor{${GREY}}{${t}}` : t;
}

function seriesTex(skip) {
    const thru = term(String.raw`H_\mathrm{thru}`, "thru", skip.thru);
    const r = term("R'", "load", skip.load);
    const y = term(String.raw`Y_\mathrm{sh}`, "open", skip.open);
    const zl = term("Z_L", "short", skip.short);
    return String.raw`Z = \left[\,\frac{1}{${r}}\left(\frac{${thru}}{H_m} - 1\right) - ${y}\right]^{-1} - ${zl}`;
}

function shuntTex(skip) {
    const thru = term(String.raw`H_\mathrm{thru}`, "thru", skip.thru);
    const r = term("R'", "load", skip.load);
    const yp = term("Y_p", "open", skip.open);
    const zl = term("Z_L", "short", skip.short);
    return String.raw`Z = \left[\left(${r}\left(\frac{${thru}}{H_m} - 1\right) - ${zl}\right)^{-1} - ${yp}\right]^{-1}`;
}

// Text with $...$ spans rendered as inline MathML.
function withMath(text) {
    return text.split("$").map((part, i) => i % 2 ?
        katex.renderToString(part, {output: "mathml", throwOnError: true}) : part).join("");
}

// What a skipped step leaves in the result, and what stands in for its term (impedance_plan.md, Table 4).
const WARN = {
    series: {
        thru: String.raw`Thru not used: the channels' gain ratio is taken as 1. With the load used it is absorbed into ` +
              String.raw`the standards, whose parameters are then not physical; without the load the mismatch ` +
              String.raw`(0.1 dB typical) is a scale error amplified by $(R + Z)/R$.`,
        open: String.raw`Open not used: $Y_\mathrm{sh}$ is taken as the input type's stated resistance alone. Input ` +
              String.raw`2's capacitance and the stray across the clips stay in the result, an error of about ` +
              String.raw`$Z\,Y_\mathrm{sh}$, which grows with $|Z|$.`,
        short: String.raw`Short not used: $Z_L$ is taken as 0. The return lead's resistance and inductance add to ` +
               String.raw`every result in full; at a few ohms that is the largest error left.`,
        load: String.raw`Load not used: $R'$ is the nominal $R$ as entered. The resistor's tolerance and the lead to ` +
              String.raw`the high clip scale every result.`,
    },
    shunt: {
        thru: String.raw`Thru not used: the channels' gain ratio is taken as 1. With the load used it is absorbed into ` +
              String.raw`the standards, whose parameters are then not physical; without the load the mismatch is a ` +
              String.raw`scale error amplified by $(R + Z)/Z$.`,
        open: String.raw`Open not used: $Y_p$ is taken as 0. The stray across the clips stays in parallel with the ` +
              String.raw`device, an error of about $Z\,Y_p$, which grows with $|Z|$ and frequency.`,
        short: String.raw`Short not used: $Z_L$ is taken as 0. Usually negligible against a large $Z$.`,
        load: String.raw`Load not used: $R'$ is $R$ in parallel with the input type's stated resistance. Input 2's ` +
              String.raw`cable capacitance $C$ stays, a phase error of about $\omega R C$.`,
    },
};

const NAMES = {thru: "Thru", open: "Open", short: "Short", load: "Load"};
const HOW = {
    thru: "input 2's probe on input 1's node",
    open: "clips open, leads in place",
    short: "clips joined by a short wire",
    load: String.raw`the standard $Z_\mathrm{std}$ at the clips`,
};

// The symbols of each display form, defined under the equation (impedance_plan.md, Section 8.1): the symbol, what it
// is, and the step that measures it (null: measured in every case). A skipped step's line is greyed and says what
// stands in for the term (Table 3 of the plan).
const DEFS = {
    series: [
        ["Z", "the device's impedance, corrected", null, ""],
        ["H_m", "the measured ratio of input 2 to input 1 at this frequency", null, ""],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio",
         "thru", String.raw`taken as $1$`],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$ sits, that is ` +
         String.raw`$R$ with its own reactance and the lead to the high clip; solved by the load step from ` +
         String.raw`$Z_\mathrm{std}$, never entered`, "load", String.raw`taken as $R$ as entered`],
        [String.raw`Y_\mathrm{sh}`, "the admittance from the high clip to ground beside the device: input 2 with its " +
         "cable, and the stray across the clips", "open",
         String.raw`taken as $1/R_\mathrm{in2}$, the stated resistance of input 2's type`],
        ["Z_L", "the impedance in series with the device: the return lead and the shared ground", "short",
         String.raw`taken as $0$`],
    ],
    shunt: [
        ["Z", "the device's impedance, corrected", null, ""],
        ["H_m", "the measured ratio of input 2 to input 1 at this frequency", null, ""],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio",
         "thru", String.raw`taken as $1$`],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$ sits, that is ` +
         String.raw`$R$ in parallel with input 2 and its cable; solved by the load step from $Z_\mathrm{std}$, never ` +
         String.raw`entered`, "load",
         String.raw`taken as $R \parallel R_\mathrm{in2}$, with the stated resistance of input 2's type`],
        ["Z_L", "the impedance between the low clip and input 2's sense point", "short", String.raw`taken as $0$`],
        ["Y_p", "the stray admittance across the clips", "open", String.raw`taken as $0$`],
    ],
};

function definitions(mode, skip) {
    const rows = DEFS[mode].map(([sym, what, step, standin]) => {
        const skipped = step && skip[step];
        const from = step ? `from the ${step}` : "";
        const tail = skipped ? `<span class="warn">not measured: ${withMath(standin)}</span>` : from;
        return `<tr${skipped ? " class=\"skipped\"" : ""}><td class="sym">` +
               `${katex.renderToString(sym, {output: "mathml", throwOnError: true})}</td>` +
               `<td>${withMath(what)}</td><td>${tail}</td></tr>`;
    }).join("\n");
    return `<table class="defs"><caption>where</caption>\n${rows}\n</table>`;
}

// The values the user enters (impedance_plan.md, Section 8.2), each a resistance alone, with a capacitance in
// parallel or with an inductance in series; the numbers are example entries, not measurements. The reference R is
// used as such only when the load is skipped; the load standard Z_std is the known part clipped on in the load step.
const ENTRIES = {
    series: {r: ["100", "alone", ""], std: ["100.02", "+ L", "12"]},
    shunt: {r: ["10000", "alone", ""], std: ["9998", "∥ C", "0.6"]},
};

function entry(id, label, value, form, extra, note) {
    const opts = ["alone", "∥ C", "+ L"].map(o => `<option${o === form ? " selected" : ""}>${o}</option>`).join("");
    const unit = form === "∥ C" ? "pF" : form === "+ L" ? "nH" : "";
    return `<tr><td>${withMath(label)}</td><td><input id="${id}" type="number" value="${value}" style="width: 6em"> Ω</td>` +
           `<td><select>${opts}</select></td>` +
           `<td>${unit ? `<input type="number" value="${extra}" style="width: 4em"> ${unit}` : ""}</td>` +
           `<td class="note">${withMath(note)}</td></tr>`;
}

function entries(mode) {
    const e = ENTRIES[mode];
    return `<table class="entries">\n` +
        entry("r", "Reference resistor $R$", ...e.r, "used as such only when the load is skipped") + "\n" +
        entry("std", "Load standard $Z_\\mathrm{std}$", ...e.std, "the known part clipped on in the load step") +
        "\n</table>";
}

function saving() {
    return `<div class="save"><label>Calibration set <input type="text" value="speaker jig" style="width: 9em"></label> ` +
        `<button type="button">Save</button> <select><option>Load a saved set...</option>` +
        `<option>speaker jig</option><option>SMD tweezers</option></select> <button type="button">Load</button> ` +
        `<button type="button">Export file</button></div>` +
        `<p class="note">Saved with the interface, the inputs and their types, the sample rate, the mode, $R$ and the ` +
        `standard's value; a loaded set that does not match the present settings is marked.</p>`;
}

function page(mode, skip) {
    const tex = mode === "series" ? seriesTex(skip) : shuntTex(skip);
    const math = katex.renderToString(tex, {output: "mathml", displayMode: true, throwOnError: true});
    const rows = ["thru", "open", "short", "load"].map(k => {
        const used = !skip[k];
        const status = used ? "<span>measured, stored with the settings</span>"
                            : "<span class=\"warn\">not used</span>";
        return `<tr><td><label><input type="checkbox"${used ? " checked" : ""}> ${NAMES[k]}</label></td>` +
               `<td>${withMath(HOW[k])}</td><td><button type="button">Measure</button></td><td>${status}</td></tr>`;
    }).join("\n");
    const warnings = ["thru", "open", "short", "load"].filter(k => skip[k])
        .map(k => `<li class="warn">${withMath(WARN[mode][k])}</li>`).join("\n");
    const title = mode === "series" ? "Series mode (low impedances)" : "Shunt mode (high impedances)";
    return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Impedance calibration mock</title>
<style>
body { font-family: "Segoe UI", sans-serif; font-size: 14px; margin: 12px; width: 760px; }
table { border-collapse: collapse; }
td { padding: 3px 10px 3px 0; }
.warn { color: #9D5D00; }
.eq { margin: 10px 0; font-size: 22px; }
ul { margin: 4px 0; padding-left: 20px; }
h2 { font-size: 15px; margin: 4px 0 8px; }
.defs { margin: 0 0 6px; }
.defs caption { text-align: left; padding-bottom: 2px; }
.defs td { padding: 1px 12px 1px 0; vertical-align: top; }
.defs td.sym { text-align: right; font-size: 16px; }
.defs tr.skipped td { color: #A0A0A0; }
.defs tr.skipped td .warn { color: #9D5D00; }
.entries td { padding: 2px 8px 2px 0; }
.note { color: inherit; font-size: 13px; }
.save { margin: 6px 0 2px; }
p.note { margin: 2px 0 6px; }
</style></head><body>
<h2>Calibration: ${title}</h2>
${entries(mode)}
<table>
${rows}
</table>
${withMath(saving())}
<div class="eq">${math}</div>
${definitions(mode, skip)}
<ul>
${warnings}
</ul>
</body></html>
`;
}

fs.mkdirSync(out, {recursive: true});
const cases = [
    ["series_short_skipped", "series", {short: true}],
    ["shunt_thru_skipped", "shunt", {thru: true}],
];
for (const [name, mode, skip] of cases) {
    fs.writeFileSync(path.join(out, `impedance_panel_${name}.html`), page(mode, skip));
    console.log(`wrote impedance_panel_${name}.html`);
}
