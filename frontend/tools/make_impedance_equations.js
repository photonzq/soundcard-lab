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
        thru: String.raw`Thru not used: $H_\mathrm{thru}$, the channels' gain and phase ratio, is taken as 1. With the ` +
              String.raw`Load used it is absorbed into the parameters the Open, the Short and the Load find, which ` +
              String.raw`are then not physical; without the Load the mismatch (0.1 dB typical) is a scale error on ` +
              String.raw`$Z$, the device's impedance, amplified by $(R + Z)/R$, $R$ the Reference resistor.`,
        open: String.raw`Open not used: $Y_\mathrm{sh}$, the admittance from U2's node to ground beside the device, is ` +
              String.raw`taken as $1/R_\mathrm{in2}$ alone, $R_\mathrm{in2}$ the resistance Input U2's type states. ` +
              String.raw`U2's input capacitance and the stray across the clips stay in the result, a relative error ` +
              String.raw`of about $Z\,Y_\mathrm{sh}$, which grows with $|Z|$.`,
        short: String.raw`Short not used: $Z_L$, the impedance in series with the device, is taken as 0. The return ` +
               String.raw`lead's resistance and inductance add to every result in full; at a few ohms that is the ` +
               String.raw`largest error left.`,
        load: String.raw`Load not used: the effective reference $R'$ is $R$ as entered, the Reference resistor with ` +
              String.raw`its C or L. The resistor's tolerance and the lead to the device's clip at U2's node scale ` +
              String.raw`every result.`,
    },
    shunt: {
        thru: String.raw`Thru not used: $H_\mathrm{thru}$, the channels' gain and phase ratio, is taken as 1. With the ` +
              String.raw`Load used it is absorbed into the parameters the Open, the Short and the Load find, which ` +
              String.raw`are then not physical; without the Load the mismatch is a scale error on $Z$, the device's ` +
              String.raw`impedance, amplified by $(R + Z)/Z$, $R$ the Reference resistor.`,
        open: String.raw`Open not used: $Y_p$, the stray admittance across the clips, is taken as 0. The stray stays ` +
              String.raw`in parallel with the device, a relative error of about $Z\,Y_p$, which grows with $|Z|$ and ` +
              String.raw`frequency.`,
        short: String.raw`Short not used: $Z_L$, the impedance between the device's clip at U2's node and U2's ` +
               String.raw`probe, is taken as 0. Usually negligible against a large $Z$.`,
        load: String.raw`Load not used: the effective reference $R'$ is $R$ as entered, the Reference resistor, in ` +
              String.raw`parallel with $R_\mathrm{in2}$, the resistance Input U2's type states. The capacitance $C$ ` +
              String.raw`of U2's input and its cable stays, a phase error of about $\omega R C$, $\omega = 2\pi f$ ` +
              String.raw`at the test frequency $f$.`,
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
        ["Z", "the device's impedance, corrected: shown as $|Z|$ in Ω and its phase in degrees", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency: the stepped sine's ratio of the tone's complex " +
         "amplitudes on U2 input and U1 input, shown as magnitude and phase", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio, " +
         "measured by the Thru, shown in dB and degrees", "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$, the Reference ` +
         String.raw`resistor, sits, that is $R$ with its own reactance and the lead to the device's clip at U2's node; ` +
         String.raw`solved by the Load from $Z_\mathrm{std}$, the Load standard as entered, never entered itself; ` +
         String.raw`shown as magnitude in Ω and phase`, "load", String.raw`taken as $R$ as entered, with its C or L`,
         "r_eff"],
        [String.raw`Y_\mathrm{sh}`, "the admittance from U2's node to ground beside the device: U2's input with its " +
         "cable, and the stray across the clips; measured by the Open, shown as a resistance in parallel with a " +
         "capacitance", "open",
         String.raw`taken as $1/R_\mathrm{in2}$, $R_\mathrm{in2}$ the resistance of Input U2's type`, "y"],
        ["Z_L", "the impedance in series with the device: the return lead and the shared ground; measured by the " +
         "Short, shown as a resistance in series with an inductance", "short", String.raw`taken as $0$`, "z_l"],
    ],
    shunt: [
        ["Z", "the device's impedance, corrected: shown as $|Z|$ in Ω and its phase in degrees", null, "", "z"],
        ["H_m", "the measured ratio of U2 to U1 at this frequency: the stepped sine's ratio of the tone's complex " +
         "amplitudes on U2 input and U1 input, shown as magnitude and phase", null, "", "h_m"],
        [String.raw`H_\mathrm{thru}`, "the same ratio with both probes on one node: the channels' gain and phase ratio, " +
         "measured by the Thru, shown in dB and degrees", "thru", String.raw`taken as $1$`, "h_thru"],
        ["R'", String.raw`the effective reference: the impedance the fixture really presents where $R$, the Reference ` +
         String.raw`resistor, sits, that is $R$ in parallel with U2's input and its cable; solved by the Load from ` +
         String.raw`$Z_\mathrm{std}$, the Load standard as entered, never entered itself; shown as magnitude in Ω ` +
         String.raw`and phase`, "load",
         String.raw`taken as $R \parallel R_\mathrm{in2}$, $R$ as entered and $R_\mathrm{in2}$ the resistance of ` +
         String.raw`Input U2's type`, "r_eff"],
        ["Z_L", "the impedance between the device's clip at U2's node and the point U2's probe senses: measured by " +
         "the Short, shown as a resistance in series with an inductance", "short", String.raw`taken as $0$`, "z_l"],
        ["Y_p", "the stray admittance across the clips: measured by the Open, shown as a resistance in parallel " +
         "with a capacitance", "open", String.raw`taken as $0$`, "y"],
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
