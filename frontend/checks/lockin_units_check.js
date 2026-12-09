// Checks the lock-in page's physical units (notes/framework/interfaces.md, Section 22.6; framework_plan.md, Eqs. 75,
// 76 and 79): the conversion of each demodulator's X, Y, R and phase by the factor c = K_in H_eq(h f_r) that the
// gateway gives per demodulator (`cal`, [re, im]), its levels in dBV, dBu and dB SPL, the statistics' means and
// standard deviations, and what stays in full scale: a demodulator without a factor, one set before the gateway
// started, a ratio, and every demodulator while full scale is chosen. It also checks the SI prefixes of values in V
// and Pa: a readout row whose R, X and Y share one prefix and its Unit cell, the prefix kept near 1 mV, a statistics
// row, a plot axis's prefix with its tick labels, an axis shared with full scale, and full scale without prefixes.
// units.js is run whole with stand-ins for the browser; the page's conversion and formatting (demodUnits,
// readoutValues, statsValues, axisScale, ticks and the functions they use) are cut from web/lockin.js. No browser,
// gateway or engine is used.
//
//     node frontend/checks/lockin_units_check.js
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
// A one-line definition "const name = ...;".
function cutLine(src, name) {
    const m = new RegExp(`^const ${name} = .*$`, "m").exec(src);
    if (!m) throw new Error(`${name} not found`);
    return m[0];
}

// ---- units.js whole, and the page's conversion cut from lockin.js ---------------------------------------------------
const store = {};
const element = () => ({hidden: false, textContent: "", className: "", title: "", setAttribute() {}});
function Option(text, value) { return {text, value}; }
const sandbox = {
    Math, Number, String, Array, JSON, Map, Set, Object, Infinity, NaN, isFinite, Option,
    localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }},
    location: {pathname: "/lockin"},
    document: {createElement: element},
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(WEB, "units.js"), "utf8") + "\nthis.CalUnits = CalUnits;", sandbox);
const src = fs.readFileSync(path.join(WEB, "lockin.js"), "utf8");
vm.runInContext(["let snap = null, cfg = null;",
                 ...["dbOf", "dbRatio", "deg", "engineOnly", "isRatio", "takesPrefix", "readKept", "devText"]
                     .map(n => cutLine(src, n)),
                 ...["unitsIdentity", "unitsComplex", "demodUnits", "paPerVolt", "plotUnit", "axisScale", "rowPrefix",
                     "readoutValues", "statsValues", "fixedText", "sciText", "prefixedText", "fmt", "ticks"]
                     .map(n => cut(src, n)),
                 "this.demodUnits = demodUnits; this.plotUnit = plotUnit; this.deg = deg;",
                 "this.readoutValues = readoutValues; this.statsValues = statsValues; this.axisScale = axisScale;",
                 "this.ticks = ticks;",
                 "this.put = (s, c) => { snap = s; cfg = c; };"].join("\n"), sandbox);
const {CalUnits, demodUnits, plotUnit, put, readoutValues, statsValues, axisScale, ticks} = sandbox;

// The page's select, stood in for: units.js fills its options and reads its value on "change".
const select = {value: "", title: "", options: [], listeners: [],
    replaceChildren(...o) { this.options = o; }, after(el) { this.warn = el; },
    addEventListener(type, fn) { if (type === "change") this.listeners.push(fn); }};
function choose(sys) { select.value = sys; select.listeners.forEach(fn => fn()); }
CalUnits.attach(select, {kinds: ["input"]});

// ---- the test case --------------------------------------------------------------------------------------------------
// Inputs 1 and 2 (channels 0 and 1) have K = 2.5 V/FS and L_FS = 120 dB SPL; input 3 has K = 1.1 V/FS and no L_FS.
// The equaliser's response at the demodulator's frequency is 0.9 at 20 degrees, so c = 2.25 V/FS at 20 degrees.
const K = 2.5, HEQ = 0.9, ARG = 20 * Math.PI / 180, LFS = 120;
const cal = [K * HEQ * Math.cos(ARG), K * HEQ * Math.sin(ARG)];
const BENCH = {name: "bench", volume_ok: true, volume_message: "", outputs: [], inputs: [
    {channel: 0, k_v_per_fs: K, fs_spl_db: LFS}, {channel: 1, k_v_per_fs: K, fs_spl_db: LFS},
    {channel: 2, k_v_per_fs: 1.1, fs_spl_db: null}]};
CalUnits.update({calibration: BENCH});
// X = 0.03, Y = -0.04 FS rms: R = 0.05 FS rms at theta = atan2(-0.04, 0.03) = -53.13 degrees
const X = 0.03, Y = -0.04, R = 0.05, TH = Math.atan2(Y, X);
const demod = (on, c, extra = {}) => Object.assign({enabled: on, x: X, y: Y, r: R, phase: TH, cal: c,
    mean_x: X, mean_y: Y, std_x: 0.002, std_y: 0.001}, extra);
const setting = (on, extra = {}) => Object.assign({on, input: "single", a: 0, b: 1, ratio_to: -1}, extra);
// demodulator 1: input 1 with the factor; 2: input 3 without a factor (null); 3: a ratio to demodulator 1;
// 4: running in the engine but set before the gateway started; 5: input 1 - input 2; 6: input 1 - input 3
put({demods: [demod(true, cal), demod(true, null), demod(true, null), demod(true, cal), demod(true, cal),
              demod(true, cal), demod(false, null), demod(false, null)], calibration: "bench"},
    {demods: [setting(true), setting(true, {a: 2}), setting(true, {ratio_to: 0}), setting(false),
              setting(true, {input: "difference", a: 0, b: 1}), setting(true, {input: "difference", a: 0, b: 2}),
              setting(false), setting(false)]});

// ---- full scale is the default ----------------------------------------------------------------------------------------
console.log("full scale, the default");
checkText("the choice starts in full scale", CalUnits.system(), "fs");
checkText("offered with this calibration", select.options.map(o => o.value).join(","), "fs,dbv,dbu,spl");
let u = demodUnits(0);
checkText("demodulator with a factor, full scale chosen: unit", `${u.linear}; ${u.level}`, "FS rms; dBFS");
check("full scale chosen: X unchanged (FS rms)", u.x(X, Y), X, 0);
check("full scale chosen: R in dBFS, 20 log10(sqrt 2 R) = -23.0103", u.db(R), -23.0103, 1e-4);

// ---- volts --------------------------------------------------------------------------------------------------------
console.log("volts, dBV");
choose("dbv");
checkText("the choice is dBV", CalUnits.system(), "dbv");
u = demodUnits(0);
checkText("demodulator 1 (input 1, factor given): unit", `${u.linear}; ${u.level}`, "V rms; dBV");
// references from the polar form: R_V = |c| R = 2.25 x 0.05 = 0.1125 V, theta_V = theta + 20 degrees
const RV = 0.1125, THV = TH + ARG;
check("R in V rms, |c| R = 2.25 x 0.05", u.r(R), RV, 1e-15);
check("X in V rms, R_V cos(theta + 20 deg)", u.x(X, Y), RV * Math.cos(THV), 1e-15);
check("Y in V rms, R_V sin(theta + 20 deg)", u.y(X, Y), RV * Math.sin(THV), 1e-15);
check("R from the converted X and Y equals |c| R (V rms)", Math.hypot(u.x(X, Y), u.y(X, Y)), RV, 1e-15);
check("phase (degrees): -53.1301 + 20", sandbox.deg(u.phase(TH)), -53.130102 + 20, 1e-6);
check("phase wraps to +-180: 170 deg + 20 deg reads -170 deg", sandbox.deg(u.phase(170 * Math.PI / 180)), -170, 1e-9);
check("R in dBV, 20 log10(0.1125) = -18.97695", u.db(R), -18.97695, 1e-5);
check("R in dBV against dBFS + 20 log10(K / sqrt 2) + 20 log10 |H_eq| (Eq. 76)", u.db(R),
      20 * Math.log10(Math.SQRT2 * R) + 20 * Math.log10(K / Math.SQRT2) + 20 * Math.log10(HEQ), 1e-12);

console.log("volts, dBu");
choose("dbu");
u = demodUnits(0);
checkText("demodulator 1: unit", `${u.linear}; ${u.level}`, "V rms; dBu");
check("R in dBu, -18.97695 + 2.21849 = -16.75846", u.db(R), -16.75846, 1e-5);
check("R in V rms is the same as with dBV", u.r(R), RV, 1e-15);

// ---- what stays in full scale or a ratio ----------------------------------------------------------------------------
console.log("demodulators that are not converted (dBu chosen)");
u = demodUnits(1);
checkText("demodulator 2, null factor: unit", `${u.linear}; ${u.level}`, "FS rms; dBFS");
check("null factor: R unchanged (FS rms)", u.r(R), R, 0);
check("null factor: Y unchanged (FS rms)", u.y(X, Y), Y, 0);
check("null factor: phase unchanged (rad)", u.phase(TH), TH, 0);
check("null factor: R in dBFS, -23.0103", u.db(R), -23.0103, 1e-4);
u = demodUnits(2);
checkText("demodulator 3, a ratio: unit", `${u.linear}; ${u.level}`, "ratio; dB");
check("ratio: X unchanged", u.x(X, Y), X, 0);
check("ratio: R in dB without sqrt 2, 20 log10(0.05) = -26.0206", u.db(R), -26.0206, 1e-4);
u = demodUnits(3);
checkText("demodulator 4, set before the gateway started (input not known): unit", `${u.linear}; ${u.level}`,
          "FS rms; dBFS");
check("set before the gateway started: R unchanged although the gateway gave a factor", u.r(R), R, 0);
checkText("plot unit of demodulators 1 to 3", plotUnit([0, 1, 2]), "V rms (1), FS rms (2), ratio (3)");
checkText("plot unit of demodulator 1 alone", plotUnit([0]), "V rms");

// ---- the statistics ---------------------------------------------------------------------------------------------------
console.log("statistics (dBV chosen)");
choose("dbv");
// a real factor (no equaliser): the deviations scale by K exactly
put({demods: [demod(true, [K, 0])]}, {demods: [setting(true)]});
u = demodUnits(0);
check("real factor: X std x K = 0.002 x 2.5 (V rms)", u.sx(0.002, 0.001), 0.005, 1e-15);
check("real factor: Y std x K = 0.001 x 2.5 (V rms)", u.sy(0.002, 0.001), 0.0025, 1e-15);
check("real factor: X mean x K (V rms)", u.x(X, Y), K * X, 1e-15);
// a rotating factor, with X and Y varying independently: samples X = X0 + a cos(2 pi k / N), Y = Y0 + b sin(2 pi k / N)
// over whole periods have no covariance, standard deviations a / sqrt 2 and b / sqrt 2; the converted samples' own
// deviations are the reference
put({demods: [demod(true, cal)]}, {demods: [setting(true)]});
u = demodUnits(0);
const N = 1000, A = 0.004, B = 0.0015, xs = [], ys = [];
for (let k = 0; k < N; k++) {
    const x = X + A * Math.cos(2 * Math.PI * k / N), y = Y + B * Math.sin(2 * Math.PI * k / N);
    xs.push(u.x(x, y)); ys.push(u.y(x, y));
}
const sd = v => { const mu = v.reduce((s, q) => s + q, 0) / v.length;
                  return Math.sqrt(v.reduce((s, q) => s + (q - mu) ** 2, 0) / v.length); };
check("rotating factor: X std in V from sigma_x, sigma_y, against the converted samples", u.sx(A / Math.SQRT2, B / Math.SQRT2),
      sd(xs), 1e-12);
check("rotating factor: Y std in V likewise", u.sy(A / Math.SQRT2, B / Math.SQRT2), sd(ys), 1e-12);

// ---- sound pressure --------------------------------------------------------------------------------------------------
console.log("sound pressure (dB SPL)");
choose("spl");
put({demods: [demod(true, cal), demod(true, [1.1, 0]), demod(false, null), demod(false, null), demod(true, cal),
              demod(true, cal), demod(false, null), demod(false, null)]},
    {demods: [setting(true), setting(true, {a: 2}), setting(false), setting(false),
              setting(true, {input: "difference", a: 0, b: 1}), setting(true, {input: "difference", a: 0, b: 2}),
              setting(false), setting(false)]});
u = demodUnits(0);
checkText("demodulator 1 (input 1 with L_FS): unit", `${u.linear}; ${u.level}`, "Pa rms; dB SPL");
// Eq. (79): L_SPL = L_dBFS + L_FS, here with the equaliser's |H_eq| at the frequency: -23.0103 + 120 - 0.91515
check("R in dB SPL against dBFS + L_FS + 20 log10 |H_eq| (Eq. 79)", u.db(R),
      20 * Math.log10(Math.SQRT2 * R) + LFS + 20 * Math.log10(HEQ), 1e-9);
check("R in dB SPL, 96.0746", u.db(R), 96.0746, 1e-4);
check("R in Pa rms, 20 uPa x 10^(96.0746 / 20) = 1.27279", u.r(R), 1.27279, 1e-5);
check("phase gains the equaliser's 20 degrees (degrees)", sandbox.deg(u.phase(TH)), -53.130102 + 20, 1e-6);
u = demodUnits(1);
checkText("demodulator 2 (input 3: K but no L_FS): unit", `${u.linear}; ${u.level}`, "FS rms; dBFS");
check("input without L_FS: R unchanged (FS rms)", u.r(R), R, 0);
u = demodUnits(4);
checkText("demodulator 5, input 1 - input 2, both with L_FS: unit", `${u.linear}; ${u.level}`, "Pa rms; dB SPL");
check("input 1 - input 2: R in Pa rms as for input 1", u.r(R), 1.27279, 1e-5);
u = demodUnits(5);
checkText("demodulator 6, input 1 - input 3 (no L_FS on input 3): unit", `${u.linear}; ${u.level}`, "FS rms; dBFS");

// ---- a calibration without factors: the choice falls back to full scale -------------------------------------------------
console.log("a calibration without factors");
CalUnits.update({calibration: {name: "", volume_ok: true, volume_message: "", outputs: [], inputs: []}});
checkText("dB SPL wanted, nothing offered: full scale in force", CalUnits.system(), "fs");
u = demodUnits(0);
checkText("demodulator 1 with a factor in the snapshot: unit", `${u.linear}; ${u.level}`, "FS rms; dBFS");

// ---- SI prefixes on values in V and Pa ------------------------------------------------------------------------------
// Demodulator 1 on input 1 with a real factor K = 2.5 V/FS (no equaliser), R_V = 12.3456 mV at X_V = 0.6 R_V,
// Y_V = -0.8 R_V; deviations 2 uV for X and 0.2 uV for Y. Demodulator 2 on input 3 without a factor in the snapshot
// (FS rms), demodulator 3 a ratio to demodulator 1.
console.log("SI prefixes, readout row (dBV chosen)");
CalUnits.update({calibration: BENCH});
choose("dbv");
const RV2 = 12.3456e-3;
const vrow = rv => demod(true, [K, 0], {r: rv / K, x: 0.6 * rv / K, y: -0.8 * rv / K, mean_x: 0.6 * rv / K,
                                       mean_y: -0.8 * rv / K, std_x: 2e-6 / K, std_y: 2e-7 / K});
put({demods: [vrow(RV2), demod(true, null), demod(true, null), demod(false, null), demod(false, null),
              demod(false, null), demod(false, null), demod(false, null)]},
    {demods: [setting(true), setting(true, {a: 2}), setting(true, {ratio_to: 0}), setting(false), setting(false),
              setting(false), setting(false), setting(false)]});
let rv = readoutValues(0, vrow(RV2), demodUnits(0));
checkText("R 12.3456 mV: Unit cell", rv.unit, "mV rms; dBV");
checkText("R 12.3456 mV: R text, five significant digits", rv.r, "12.346");
checkText("X shares R's prefix and decimals: X text", rv.x, "7.407");
checkText("Y shares R's prefix and decimals: Y text", rv.y, "-9.876");
check("R read back in mV rms", parseFloat(rv.r), 1e3 * RV2, 5e-4);
check("X read back in mV rms, 0.6 R_V", parseFloat(rv.x), 1e3 * 0.6 * RV2, 5e-4);
check("Y read back in mV rms, -0.8 R_V", parseFloat(rv.y), -1e3 * 0.8 * RV2, 5e-4);
rv = readoutValues(1, demod(true, null), demodUnits(1));
checkText("demodulator 2 without a factor: Unit cell, no prefix", rv.unit, "FS rms; dBFS");
checkText("demodulator 2 without a factor: R in sciText", rv.r, "5.0000e-02");
rv = readoutValues(2, demod(true, null), demodUnits(2));
checkText("demodulator 3, a ratio: Unit cell, no prefix", rv.unit, "ratio; dB");

console.log("SI prefixes, statistics row (dBV chosen)");
let sv = statsValues(0, vrow(RV2), demodUnits(0));
checkText("statistics row: Unit cell, the readout row's prefix", sv.unit, "mV rms");
checkText("X mean with the row's decimals", sv.mx, "7.407");
checkText("Y mean with the row's decimals", sv.my, "-9.876");
checkText("X std 2 uV, its own five digits", sv.sx, "0.0020000");
checkText("Y std 0.2 uV, below a thousandth of the unit: sciText", sv.sy, "2.0000e-04");
check("X std read back in V rms", parseFloat(sv.sx) * 1e-3, 2e-6, 1e-15);

// The prefix a row showed last stays from 0.9 of it up to the next prefix, which takes over at 999.5 of it (units.js).
console.log("SI prefixes, hysteresis near 1 mV (readout row of demodulator 1, from mV)");
for (const [rvolt, unit, text, what] of [
    [1.05e-3, "mV rms; dBV", "1.0500", "1.05 mV"],
    [0.95e-3, "mV rms; dBV", "0.95000", "0.95 mV: mV kept (at least 0.9 of it)"],
    [0.85e-3, "µV rms; dBV", "850.00", "0.85 mV: below 0.9 mV, µV"],
    [0.95e-3, "µV rms; dBV", "950.00", "0.95 mV again: µV kept"],
    [0.9996e-3, "mV rms; dBV", "0.99960", "0.9996 mV: 999.6 µV reaches the next prefix, mV"],
    [0, "mV rms; dBV", "0.0000", "R = 0 (no signal): mV kept"],
    [1.05, "V rms; dBV", "1.0500", "1.05 V: no four integer digits in mV, V at once"]]) {
    rv = readoutValues(0, vrow(rvolt), demodUnits(0));
    checkText(`${what}: Unit cell`, rv.unit, unit);
    checkText(`${what}: R text`, rv.r, text);
}

console.log("SI prefixes, sound pressure (dB SPL chosen)");
choose("spl");
// Pa per V of input 1: sqrt 2 x 20 uPa x 10^(120 / 20) / 2.5 V/FS = 11.3137 Pa/V, so R = 0.139675 Pa rms
const RPA = Math.SQRT2 * 20e-6 * 10 ** (LFS / 20) / K * RV2;
rv = readoutValues(0, vrow(RV2), demodUnits(0));
checkText("R 0.139675 Pa rms: Unit cell (another unit chooses afresh)", rv.unit, "mPa rms; dB SPL");
check("R read back in mPa rms", parseFloat(rv.r), 1e3 * RPA, 5e-3);

console.log("SI prefixes, plot axes (dBV chosen)");
choose("dbv");
check("axis of demodulator 1 reaching 2 mV: scale 1e-3", axisScale([0], 2e-3), 1e-3, 0);
checkText("axis reaching 2 mV: unit", plotUnit([0], axisScale([0], 2e-3)), "mV rms");
checkText("axis -2 to 2 mV, step 1 mV: tick labels", ticks(-2e-3, 2e-3, 1e-3, 1e-3).map(t => t[1]).join(","),
          "-2,-1,0,1,2");
check("axis -2 to 2 mV: the first grid line stays at -0.002 V", ticks(-2e-3, 2e-3, 1e-3, 1e-3)[0][0], -2e-3, 1e-18);
check("axis of demodulator 1 reaching 0.5 mV: scale 1e-6", axisScale([0], 5e-4), 1e-6, 0);
checkText("axis reaching 0.5 mV: unit", plotUnit([0], 1e-6), "µV rms");
checkText("axis -0.5 to 0.5 mV, step 0.2 mV: tick labels", ticks(-5e-4, 5e-4, 2e-4, 1e-6).map(t => t[1]).join(","),
          "-400,-200,0,200,400");
check("axis shared by V rms, FS rms and a ratio: no prefix (scale 1)", axisScale([0, 1, 2], 2e-3), 1, 0);
checkText("axis shared with FS rms and a ratio: unit", plotUnit([0, 1, 2], axisScale([0, 1, 2], 2e-3)),
          "V rms (1), FS rms (2), ratio (3)");
checkText("axis shared with FS rms: tick labels in base units", ticks(-2e-3, 2e-3, 1e-3, 1).map(t => t[1]).join(","),
          "-0.002,-0.001,0.000,0.001,0.002");

console.log("full scale: no prefixes");
choose("fs");
rv = readoutValues(0, vrow(RV2), demodUnits(0));
checkText("full scale: Unit cell", rv.unit, "FS rms; dBFS");
checkText("full scale: R in sciText, 12.3456 mV / 2.5 = 4.93824e-3 FS rms", rv.r, "4.9382e-03");
checkText("full scale: X in sciText", rv.x, "2.9629e-03");
sv = statsValues(0, vrow(RV2), demodUnits(0));
checkText("full scale: statistics Unit cell", sv.unit, "FS rms");
checkText("full scale: X std in sciText, 2 uV / 2.5", sv.sx, "8.0000e-07");
check("full scale: axis reaching 0.002 FS, scale 1", axisScale([0], 2e-3), 1, 0);
checkText("full scale: axis unit", plotUnit([0], axisScale([0], 2e-3)), "FS rms");
checkText("full scale: tick labels", ticks(-2e-3, 2e-3, 1e-3, axisScale([0], 2e-3)).map(t => t[1]).join(","),
          "-0.002,-0.001,0.000,0.001,0.002");

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
