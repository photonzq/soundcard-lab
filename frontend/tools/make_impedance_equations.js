// Writes frontend/web/impedance_equations.js: the impedance page's correction equations and the symbols' definitions,
// rendered once as MathML (notes/framework/impedance_plan.md, Section 8.1). Each mode's display form (Eq. 28 for the
// series mode, Eq. 29 for the shunt mode) has every calibration parameter as its own term under the step that
// measures it; a skipped step's term is greyed through \textcolor, which KaTeX's MathML output turns into a mathcolor
// attribute, written here as the class imp-grey, which impedance.css colours with the palette's disabled text colour
// (ui_audit.md, IMP-23). With four steps that may each be skipped, each mode has 16 forms, 32 in all, keyed by a mask (bit 0 thru,
// bit 1 open, bit 2 short, bit 3 load: set when the step is skipped). The browser draws MathML itself, so the page
// needs no KaTeX script, style sheet or font while it runs.
//
//     node frontend/tools/make_impedance_equations.js <path to katex.min.js>
//
// KaTeX (MIT licence) is used only here, to typeset; the output is MathML text.
"use strict";
const fs = require("fs");
const path = require("path");

const katex = require(path.resolve(process.argv[2]));
const OUT = path.join(__dirname, "..", "web", "impedance_equations.js");
const GREY = "#A0A0A0";
const STEPS = ["thru", "open", "short", "load"];

const tex = (s, display = false) => katex.renderToString(s, {output: "mathml", displayMode: display, throwOnError: true})
    .replaceAll(`mathcolor="${GREY}"`, 'class="imp-grey"');
// Text with $...$ spans rendered as inline MathML.
const withMath = text => text.split("$").map((part, i) => i % 2 ? tex(part) : part).join("");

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

// What a skipped step leaves in the result, and what stands in for its term (impedance_plan.md, Table 3).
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
        load: String.raw`Load not used: $R'$ is $R$ as entered. The resistor's tolerance and the lead to the high ` +
              String.raw`clip scale every result.`,
    },
    shunt: {
        thru: String.raw`Thru not used: the channels' gain ratio is taken as 1. With the load used it is absorbed into ` +
              String.raw`the standards, whose parameters are then not physical; without the load the mismatch is a ` +
              String.raw`scale error amplified by $(R + Z)/Z$.`,
        open: String.raw`Open not used: $Y_p$ is taken as 0. The stray across the clips stays in parallel with the ` +
              String.raw`device, an error of about $Z\,Y_p$, which grows with $|Z|$ and frequency.`,
        short: String.raw`Short not used: $Z_L$ is taken as 0. Usually negligible against a large $Z$.`,
        load: String.raw`Load not used: $R'$ is $R$ as entered in parallel with the input type's stated resistance. ` +
              String.raw`The cable capacitance of U2's input $C$ stays, a phase error of about $\omega R C$.`,
    },
};

const HOW = {
    thru: "U2's probe on U1's node",
    open: "clips open, leads in place",
    short: "clips joined by a short wire",
    load: String.raw`the standard $Z_\mathrm{std}$ at the clips`,
};

// The symbols of each display form (impedance_plan.md, Section 8.1): the symbol, what it is, the step that measures it
// (null: measured in every case), what stands in when that step is skipped, and the key of the value the page shows.
const DEFS = {
    series: [
        ["Z", "the device's impedance, corrected", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio",
         "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$ sits, that is ` +
         String.raw`$R$ with its own reactance and the lead to the high clip; solved by the load step from ` +
         String.raw`$Z_\mathrm{std}$, never entered`, "load", String.raw`taken as $R$ as entered`, "r_eff"],
        [String.raw`Y_\mathrm{sh}`, "the admittance from the high clip to ground beside the device: U2's input with its " +
         "cable, and the stray across the clips", "open",
         String.raw`taken as $1/R_\mathrm{in2}$, the stated resistance of U2's input type`, "y"],
        ["Z_L", "the impedance in series with the device: the return lead and the shared ground", "short",
         String.raw`taken as $0$`, "z_l"],
    ],
    shunt: [
        ["Z", "the device's impedance, corrected", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio",
         "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$ sits, that is ` +
         String.raw`$R$ in parallel with U2's input and its cable; solved by the load step from $Z_\mathrm{std}$, never ` +
         String.raw`entered`, "load",
         String.raw`taken as $R \parallel R_\mathrm{in2}$, with the stated resistance of U2's input type`, "r_eff"],
        ["Z_L", "the impedance between the low clip and U2's sense point", "short", String.raw`taken as $0$`, "z_l"],
        ["Y_p", "the stray admittance across the clips", "open", String.raw`taken as $0$`, "y"],
    ],
};

const out = {equations: {series: [], shunt: []}, defs: {}, warn: {}, how: {}, labels: {}};
for (const mode of ["series", "shunt"]) {
    for (let mask = 0; mask < 16; ++mask) {
        const skip = Object.fromEntries(STEPS.map((s, i) => [s, (mask >> i & 1) === 1]));
        out.equations[mode].push(tex(mode === "series" ? seriesTex(skip) : shuntTex(skip), true));
    }
    out.defs[mode] = DEFS[mode].map(([sym, what, step, standin, value]) =>
        ({sym: tex(sym), what: withMath(what), step, standin: withMath(standin), value}));
    out.warn[mode] = Object.fromEntries(STEPS.map(s => [s, withMath(WARN[mode][s])]));
}
out.how = Object.fromEntries(STEPS.map(s => [s, withMath(HOW[s])]));
out.labels = {
    r: withMath("Reference resistor $R$"),
    std: withMath(String.raw`Load standard $Z_\mathrm{std}$`),
    u1: withMath("$U_1$ input"),
    u2: withMath("$U_2$ input"),
};

const head = "// Generated by frontend/tools/make_impedance_equations.js from KaTeX " + katex.version +
    " (MIT licence): the impedance page's\n// correction equations (Eqs. 28 and 29 of notes/framework/impedance_plan.md) " +
    "for every combination of skipped steps,\n// the symbols' definitions and the warnings, as MathML. Do not edit; " +
    "run the generator again.\n";
fs.writeFileSync(OUT, head + "\"use strict\";\nconst IMPEDANCE_MATH = " + JSON.stringify(out, null, 0) + ";\n");
console.log(`wrote ${OUT}: ${out.equations.series.length + out.equations.shunt.length} equations, ` +
            `${fs.statSync(OUT).size} bytes`);
