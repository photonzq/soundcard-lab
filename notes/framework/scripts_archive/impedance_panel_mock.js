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
    load: "known resistor at the clips",
};

function page(mode, skip) {
    const tex = mode === "series" ? seriesTex(skip) : shuntTex(skip);
    const math = katex.renderToString(tex, {output: "mathml", displayMode: true, throwOnError: true});
    const rows = ["thru", "open", "short", "load"].map(k => {
        const used = !skip[k];
        const status = used ? "<span>measured, stored with the settings</span>"
                            : "<span class=\"warn\">not used</span>";
        return `<tr><td><label><input type="checkbox"${used ? " checked" : ""}> ${NAMES[k]}</label></td>` +
               `<td>${HOW[k]}</td><td><button type="button">Measure</button></td><td>${status}</td></tr>`;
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
</style></head><body>
<h2>Calibration: ${title}</h2>
<table>
${rows}
</table>
<div class="eq">${math}</div>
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
