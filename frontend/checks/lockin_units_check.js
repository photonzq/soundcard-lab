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
// At the end the page is run whole (units.js and lockin.js, with stand-in elements read from lockin.html and a
// stand-in WebSocket that keeps what the page sends): the strip chart's y scale written with its SI prefix and unit,
// as the axis is, in a box wide enough for every value of its list; the reference number's bounds, tones 1 to 4 and
// PLLs 1 and 2 as the engine has them; and each panel's Set, Start, Measure and Restart, which check their fields
// before they send, then clear "not applied: press …" (naming the panel's button: "Set demodulator", "Start PLL",
// "Set fast demodulator", "Set controller"; LCK-26), and name a field left empty instead of sending a default;
// and the lines and tables that hold still (ui_audit.md): the note's place (LCK-5), the rows kept with "-" while no data
// come (LCK-7), the points' count in the Save CSV link's title (LCK-9), the states of the controller, the fast
// demodulators and the PLLs apart from their numbers (LCK-11 to LCK-13), the statistics' heading (LCK-15), the output
// rate (LCK-23) and the history line written only when it changes (LCK-34); and the PLL's and the fast demodulator's
// replies under the number selected (LCK-3), the filter as set in the form (LCK-4), the statistics' refusals by their
// mark on a line of their own (LCK-8), the Feedback box's and the demodulators' disagreement with the engine on lines of
// their own (LCK-10, LCK-14), the loop in one wording (LCK-16), the offset's failures (LCK-17), canvas text from measured
// widths (LCK-21), a change not sent said on the panel's line (LCK-28) and one text for the empty plots (LCK-32).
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

// ---- the page run whole -----------------------------------------------------------------------------------------------
// Stand-in elements for every tag with an id in lockin.html, with its type, value, bounds and classes, the options of
// its lists and the labels of its fields (badFields names a field by its label). A number field's checkValidity
// applies min, max and step as a browser does. Listeners are kept per element and event type, so that a click runs
// every listener the page gave the button, in the order it gave them.
const pageHtml = fs.readFileSync(path.join(WEB, "lockin.html"), "utf8");
const pageEls = {}, pageLabels = {};
function tagAttrs(text) {
    const a = {};
    for (const m of text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}
const textNode = s => ({nodeType: 3, nodeName: "#text", data: String(s), cloneNode() { return this; }});
const node = n => (typeof n === "object" && n !== null ? n : textNode(n));
function canvasContext() {
    return new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "measureText") return s => ({width: 7 * String(s).length});
            return () => {};
        },
        set(t, k, v) { t[k] = v; return true; },
    });
}
function pageElement(tag, a = {}) {
    const str = k => (typeof a[k] === "string" ? a[k] : "");
    const el = {
        tagName: tag.toUpperCase(), nodeName: tag.toUpperCase(), nodeType: 1, id: str("id"), type: str("type"),
        value: str("value"), min: str("min"), max: str("max"), step: str("step"), className: str("class"),
        title: str("title"), disabled: a.disabled !== undefined, hidden: a.hidden !== undefined, textContent: "",
        checked: a.checked !== undefined,  // a tickbox as the page has it (the Plots panel's Show; plan Section 92)
        dataset: {}, style: {}, options: [], childNodes: [], attributes: [], parentElement: {hidden: false},
        listeners: {},
        addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
        dispatch(type, ev = {}) {
            for (const fn of this.listeners[type] || []) fn(Object.assign({target: this, key: "", preventDefault() {}}, ev));
        },
        click() { this.dispatch("click"); },
        add(o) { this.options.push(o); if (this.options.length === 1 && this.value === "") this.value = o.value; },
        replaceChildren(...k) {
            this.childNodes = k.map(node);
            if (this.tagName === "SELECT") {
                this.options = k;
                if (k.length && !k.some(o => o.value === this.value)) this.value = k[0].value;
            }
        },
        append(...k) { this.childNodes.push(...k.map(node)); },
        appendChild(k) { this.childNodes.push(node(k)); return k; },
        replaceChild(n, o) { const i = this.childNodes.indexOf(o); if (i >= 0) this.childNodes[i] = n; },
        after() {}, cloneNode() { return this; }, contains: () => false,
        // attributes kept, so that a link's address the page sets can be read back (the Zoom spectrum link)
        setAttribute(k, v) { (this.attrs || (this.attrs = {}))[k] = String(v); },
        getAttribute(k) { return this.attrs && k in this.attrs ? this.attrs[k] : null; },
        removeAttribute(k) { if (this.attrs) delete this.attrs[k]; }, hasAttribute: () => false,
        getContext() { return this.ctx || (this.ctx = canvasContext()); },
        getBoundingClientRect: () => ({left: 0, top: 0, width: 600, height: 300}),
        checkValidity() {
            if (this.type !== "number" || String(this.value).trim() === "") return true;
            const v = Number(this.value), lo = String(this.min) === "" ? NaN : Number(this.min);
            if (!Number.isFinite(v)) return false;
            if (Number.isFinite(lo) && v < lo) return false;
            if (String(this.max) !== "" && v > Number(this.max)) return false;
            if (String(this.step) !== "" && this.step !== "any") {
                const k = (v - (Number.isFinite(lo) ? lo : 0)) / Number(this.step);
                if (Math.abs(k - Math.round(k)) > 1e-9) return false;
            }
            return true;
        },
    };
    el.classList = {
        list: () => el.className.split(/\s+/).filter(Boolean),
        add(...c) { el.className = [...new Set([...this.list(), ...c])].join(" "); },
        remove(...c) { el.className = this.list().filter(x => !c.includes(x)).join(" "); },
        toggle(c, on) { const want = on === undefined ? !this.contains(c) : Boolean(on); if (want) this.add(c); else this.remove(c); return want; },
        contains(c) { return this.list().includes(c); },
    };
    Object.defineProperty(el, "textContent", {
        get() { return this._text !== undefined ? this._text : this.childNodes.map(n => n.textContent || n.data || "").join(""); },
        set(v) { this._text = String(v); this.childNodes = []; },
    });
    Object.defineProperty(el, "innerHTML", {
        get() { return this._html || ""; },
        set(v) { this._html = String(v); this.textContent = String(v).replace(/<[^>]*>/g, ""); },
    });
    Object.defineProperty(el, "children", {get() { return this.childNodes.filter(n => n.nodeType === 1); }});
    if (el.id) pageEls[el.id] = el;
    return el;
}
for (const m of pageHtml.matchAll(/<(\w+)\b([^>]*\bid="[\w-]+"[^>]*)>/g)) pageElement(m[1], tagAttrs(m[2]));
for (const m of pageHtml.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
    const el = pageEls[tagAttrs(m[1]).id];
    el.options = [...m[2].matchAll(/<option value="([^"]*)"( selected)?>([^<]*)/g)]
        .map(o => ({value: o[1], text: o[3], selected: Boolean(o[2])}));
    el.value = (el.options.find(o => o.selected) || el.options[0] || {value: ""}).value;
}
for (const m of pageHtml.matchAll(/<label\b([^>]*)>([\s\S]*?)<\/label>/g)) {
    const a = tagAttrs(m[1]);
    if (typeof a.for !== "string") continue;
    const el = a.id ? pageEls[a.id] : pageElement("label", a);
    el.textContent = m[2].replace(/<[^>]*>/g, "");
    pageLabels[a.for] = el;
}
const pageSent = [], pageFrames = [], pageSockets = [];
class PageSocket {
    constructor() { this.readyState = 1; pageSockets.push(this); }
    send(m) { pageSent.push(JSON.parse(m)); }
}
PageSocket.OPEN = 1;
const pageStore = {};
const zoomOpened = [];  // window.open's calls: the Zoom spectrum link's pop-up
const pageSandbox = {
    console,
    window: {devicePixelRatio: 1, open: (url, name, features) => { zoomOpened.push({url, name, features}); return {focus() {}}; }},
    location: {host: "127.0.0.1:8765", pathname: "/lockin"},
    localStorage: {getItem: k => (k in pageStore ? pageStore[k] : null), setItem: (k, v) => { pageStore[k] = String(v); }},
    document: {
        addEventListener(type, fn) { this[type] = fn; },
        getElementById: id => pageEls[id] || null,
        createElement: tag => {
            const e = pageElement(tag);
            if (tag === "template") e.content = pageElement("div");
            return e;
        },
        querySelector: sel => {
            const m = /^label\[for="([\w-]+)"\]$/.exec(sel);
            return m ? pageLabels[m[1]] || null : null;
        },
        documentElement: {},
        activeElement: null,
    },
    getComputedStyle: () => ({getPropertyValue: name => name}),  // a colour reads as its variable's name
    ResizeObserver: class { observe() {} },
    requestAnimationFrame: cb => { pageFrames.push(cb); },
    setInterval: () => 0,
    setTimeout: () => 0,
    WebSocket: PageSocket,
    Option: function (text, value) { return {text, value}; },
};
vm.createContext(pageSandbox);
for (const f of ["display.js", "units.js", "replies.js", "knob.js", "lockin.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), pageSandbox, {filename: f});
const page = code => vm.runInContext(code, pageSandbox);
page("ws").onopen();
pageSent.length = 0;
const sentNow = () => pageSent.splice(0);
const sentText = list => list.map(m => `${m.type} ${m.action}`).join("; ") || "nothing";
function typeIn(id, v) {  // a value typed into a field: its input and change events
    const el = pageEls[id];
    el.value = String(v);
    el.dispatch("input");
    el.dispatch("change");
}
function chooseIn(id, v) {
    pageEls[id].value = String(v);
    pageEls[id].dispatch("change");
}
const text = id => pageEls[id].textContent;

// ---- the strip chart's y scale: its prefix and unit (LCK-22) ---------------------------------------------------------
console.log("the page run whole: the strip chart's y scale in the unit above the plot (dBV chosen)");
page(`CalUnits.update({calibration: ${JSON.stringify(BENCH)}})`);
chooseIn("li-units", "dbv");
// demodulator 1 on input 1 with K = 2.5 V/FS; demodulator 2 on input 3, no factor in the snapshot (FS rms)
const pageCfg = on => ({demods: Array.from({length: 8}, (_, j) => ({on: on.includes(j), input: "single", a: j === 1 ? 2 : 0,
                                                                    b: 1, ratio_to: -1}))});
const pageSnap = on => ({demods: Array.from({length: 8}, (_, j) => ({enabled: on.includes(j), cal: j === 0 ? [K, 0] : null}))});
const yBox = (v, quantity, on = [0]) => {
    pageEls["li-quantity"].value = quantity;
    return page(`cfg = ${JSON.stringify(pageCfg(on))}; snap = ${JSON.stringify(pageSnap(on))};
                 stripScale = ${JSON.stringify(v)}; refreshStripY(); document.getElementById("li-y-val").textContent`);
};
checkText("X and Y, 2 mV: the box", yBox(0.002, "xy"), "±2 mV");
checkText("X and Y, 2 mV: the axis's unit above the plot", page("plotUnit(enabled(), axisScale(enabled(), 0.002))"),
          "mV rms");
checkText("R, 2 mV: the box (0 to the value)", yBox(0.002, "r"), "2 mV");
checkText("X and Y, 0.5 mV: the box", yBox(5e-4, "xy"), "±500 µV");
checkText("X and Y, 1 V: the box", yBox(1, "xy"), "±1 V");
checkText("X and Y, 2 mV, with demodulator 2 in FS rms on the same axis: the box in the axis's base units",
          yBox(0.002, "xy", [0, 1]), "±0.002");
// Auto with no trace yet: a dash, not the word Auto beside the Auto button (ui_audit.md, REN-6)
checkText("Auto, no trace yet: the box", yBox("auto", "xy"), "\u2013");
checkText("θ: the fixed scale", yBox(0.002, "theta"), "±180°");
page("snap = null");
chooseIn("li-units", "spl");
checkText("sound pressure chosen, 0.5 Pa: the box", yBox(0.5, "xy"), "±500 mPa");
checkText("sound pressure chosen, 0.5 Pa: the axis's unit above the plot",
          page("plotUnit(enabled(), axisScale(enabled(), 0.5))"), "mPa rms");
page("snap = null");
chooseIn("li-units", "fs");
checkText("full scale chosen, 2 mFS: the box, no prefix", yBox(0.002, "xy"), "±0.002 FS");
checkText("full scale chosen, 0.5 mFS: the box", yBox(5e-4, "xy"), "±5e-4 FS");
// every value of the list, in each unit and for both quantities, fits the box, whose width stays fixed
const boxCh = Number(/id="li-y-val"[^>]*width:\s*([\d.]+)ch/.exec(pageHtml)[1]);
let longest = "";
for (const sys of ["fs", "dbv", "spl"]) {
    page("snap = null");
    chooseIn("li-units", sys);
    for (const v of page("STRIP_SCALES"))
        for (const q of ["r", "xy"]) {
            const t = yBox(v, q);
            if (t.length > longest.length) longest = t;
        }
}
check(`the longest text of the list ("${longest}") fits the box of ${boxCh} characters (characters over)`,
      Math.max(0, longest.length - boxCh), 0, 0);
page("snap = null; cfg = null; stripScale = 'auto'");
chooseIn("li-units", "fs");

// ---- the reference number's bounds (LCK-30) -----------------------------------------------------------------------------
console.log("the page run whole: the reference number");
const engineTones = Number(/kMaxTones = (\d+)/.exec(fs.readFileSync(path.join(__dirname, "..", "..", "engine", "src",
                                                                             "gen_commands.h"), "utf8"))[1]);
const enginePlls = Number(/kMaxPlls = (\d+)/.exec(fs.readFileSync(path.join(__dirname, "..", "..", "engine", "src",
                                                                           "lockin.h"), "utf8"))[1]);
chooseIn("li-ref", "generator");
check(`a generator tone: the field's max is the engine's number of tones (${engineTones})`, Number(pageEls["li-refn"].max),
      engineTones, 0);
check("a generator tone: the label's title names tones 1 to 4 (1 = yes)",
      /tones 2 to 4/.test(pageLabels["li-refn"].title) ? 1 : 0, 1, 0);
chooseIn("li-ref", "pll");
check(`a PLL: the field's max is the engine's number of PLLs (${enginePlls})`, Number(pageEls["li-refn"].max), enginePlls, 0);
checkText("a PLL: the label", pageLabels["li-refn"].textContent, "PLL number");
check("a PLL: the label's title names PLLs 1 and 2 (1 = yes)", /PLL 1 or 2/.test(pageLabels["li-refn"].title) ? 1 : 0, 1, 0);
typeIn("li-refn", 3);
sentNow();
pageEls["li-set"].click();
checkText("PLL 3: Set sends nothing", sentText(sentNow()), "nothing");
checkText("PLL 3: the note names the field", text("li-msg"), "Enter a valid value for: PLL number.");
chooseIn("li-ref", "generator");
typeIn("li-refn", 5);
pageEls["li-set"].click();
checkText("tone 5: Set sends nothing", sentText(sentNow()), "nothing");
checkText("tone 5: the note names the field", text("li-msg"), "Enter a valid value for: Tone (1: the tone generator).");
typeIn("li-refn", 4);
pageEls["li-set"].click();
let sent = sentNow();
checkText("tone 4: Set sends the demodulator's set", sentText(sent), "lockin set");
check("tone 4: the reference index sent (tone 4 is index 3)", sent.length ? sent[0].settings.ref_index : -1, 3, 0);
checkText("tone 4: the demodulator's form no longer says not applied", text("li-pending"), "");

// ---- each panel checks, sends, then clears (LCK-27); Restart's target (LCK-25) ----------------------------------------
console.log("the page run whole: the panels' buttons check their fields, send, then clear the note");
// The note names the panel's button (ui_audit.md, LCK-26).
const NOT_APPLIED = "not applied: press Set demodulator";
const forms = [
    {name: "fast demodulator", set: "li-f-set", pending: "li-f-pending", msg: "li-f-msg", field: "li-f-tau", good: 0.01,
     action: "fast_set", note: "not applied: press Set fast demodulator"},
    {name: "controller", set: "li-c-set", pending: "li-c-pending", msg: "li-c-msg", field: "li-c-kp", good: 0.5,
     action: "ctl_set", note: "not applied: press Set controller"},
    {name: "PLL", set: "li-pset", pending: "li-p-pending", msg: "li-p-msg", field: "li-pbw", good: 20, action: "pll_set",
     note: "not applied: press Start PLL"},
];
for (const f of forms) {
    typeIn(f.field, "");
    checkText(`${f.name}: an edited field says so`, text(f.pending), f.note);
    sentNow();
    pageEls[f.set].click();
    checkText(`${f.name}, a field left empty: the button sends nothing (no default in its place)`, sentText(sentNow()),
              "nothing");
    checkText(`${f.name}, a field left empty: the note stays, nothing was applied`, text(f.pending), f.note);
    check(`${f.name}, a field left empty: the reply line names it ("${text(f.msg)}"; 1 = yes)`,
          text(f.msg) === `Enter a valid value for: ${pageLabels[f.field].textContent.trim()}.` ? 1 : 0, 1, 0);
    // the gateway's refusal of an earlier Set, in the error colour on the reply line, as showReplies writes it
    pageEls[f.msg].textContent = `${f.name} 1: refused: an earlier setting`;
    pageEls[f.msg].className = "small status-error";
    typeIn(f.field, f.good);
    pageEls[f.set].click();
    sent = sentNow();
    checkText(`${f.name}, valid after a refusal: the button sends`, sentText(sent), `lockin ${f.action}`);
    checkText(`${f.name}, valid after a refusal: the note goes`, text(f.pending), "");
}
check("PLL: the loop bandwidth typed is sent (Hz)", sent.length ? sent[0].settings.bandwidth : NaN, 20, 0);

console.log("the page run whole: the output rate, Restart and the offset");
typeIn("li-tau", 0.2);
typeIn("li-rate", "");
pageEls["li-set"].click();
checkText("rate left empty: Set sends nothing", sentText(sentNow()), "nothing");
checkText("rate left empty: the note names the rate", text("li-msg"), "Enter a valid value for: Rate asked for (Sa/s).");
checkText("rate left empty: the demodulator's form still says not applied", text("li-pending"), NOT_APPLIED);
chooseIn("li-demod", "2");
pageEls["li-reset"].click();
sent = sentNow();
checkText("Restart: sends the reset", sentText(sent), "lockin reset");
check("Restart: the selected demodulator's index (demodulator 3)", sent.length ? sent[0].index : -1, 2, 0);
check("Restart with the rate left empty: no rate in the message (1 = none)", sent.length && !("rate" in sent[0]) ? 1 : 0,
      1, 0);
typeIn("li-rate", 200);
pageEls["li-reset"].click();
sent = sentNow();
check("Restart with a rate: the rate in the message (Sa/s)", sent.length ? sent[0].rate : NaN, 200, 0);
typeIn("li-d-sec", "");
pageEls["li-d-measure"].click();
checkText("offset Measure, burst length left empty: sends nothing", sentText(sentNow()), "nothing");
checkText("offset Measure, burst length left empty: the note", text("li-d-msg"),
          "Enter a valid value for: Burst length (s).");
// the gateway's next state with its offset (no message): the page's own note stays a while
page(`delta = {frames: 0, rate: 48000, source: "none", measuring: false, stale: false, message: "", level_db: -20,
               seconds: null, input: null}; showDelta()`);
checkText("offset Measure: the note stays over the next state message", text("li-d-msg"),
          "Enter a valid value for: Burst length (s).");
typeIn("li-d-sec", 0.5);
pageEls["li-d-measure"].click();
sent = sentNow();
checkText("offset Measure, valid: sends the measurement", sentText(sent), "delta measure");
check("offset Measure, valid: the burst length sent (s)", sent.length ? sent[0].seconds : NaN, 0.5, 0);
typeIn("li-d-frames", "");
pageEls["li-d-set"].click();
checkText("offset Set, frames left empty: sends nothing", sentText(sentNow()), "nothing");
checkText("offset Set, frames left empty: the note", text("li-d-msg"), "Enter a valid value for: Set by hand (frames).");
typeIn("li-d-frames", 1234.5);
pageEls["li-d-set"].click();
sent = sentNow();
checkText("offset Set, valid: sends the offset", sentText(sent), "delta set");
check("offset Set, valid: the frames sent", sent.length ? sent[0].frames : NaN, 1234.5, 0);

// ---- LCK-31: output rate and means show "not applied" until Set, then follow the gateway again ---------------------
console.log("the page run whole: output rate and means pending state (LCK-31) and stale feedback / clear (LCK-29)");
chooseIn("li-demod", "0");
typeIn("li-rate", 250);
checkText("editing output rate shows not applied", text("li-pending"), NOT_APPLIED);
pageEls["li-set"].click();
sent = sentNow();
checkText("Set after rate edit sends demodulator set", sentText(sent), "lockin set");
checkText("Set clears pending note including rate", text("li-pending"), "");
check("rate touched flag cleared after Set (1 = cleared)", pageEls["li-rate"].dataset.touched ? 0 : 1, 1, 0);

// ---- LCK-29: stale data stops Feedback summary claiming "acting"; Clear / all off empties strip count --------------
page(`cfg = {rate: 100, means: 2, stats_window: 30,
             demods: Array.from({length: 8}, () => ({on: false, input: "single", a: 0, b: 1, ref: "oscillator",
                 ref_index: 0, freq_hz: 1000, harmonic: 1, phase_deg: 0, poles: 4, tau: 0.1, periods: 1, ratio_to: -1})),
             plls: Array.from({length: 2}, () => ({on: false, channel: 0, f_start: 1000, bandwidth: 10, lock_limit: 0.05, min_amplitude: 1e-4})),
             fast: [{on: true, input: 0, ref: "oscillator", tone: 0, freq_hz: 1000, harmonic: 1, phase_deg: 0, poles: 1, tau: 0.005},
                    {on: false, input: 0, ref: "oscillator", tone: 0, freq_hz: 1000, harmonic: 1, phase_deg: 0, poles: 1, tau: 0.005}],
             ctl: {on: true, demod: 0, quantity: "r", actuator: "amplitude", tone: 0, setpoint: 0.01, kp: 0, ki: 1, out_min: 0, out_max: 0.5, slew: 0}};
      snap = {demods: Array.from({length: 8}, () => ({enabled: false})),
              plls: [{enabled: false}, {enabled: false}],
              fast: [{enabled: true, valid: true}, {enabled: false, valid: false}],
              ctl: {on: true, quantity: "r", actuator: "amplitude", outside: false, no_tone: false, held: false, limited: false}};
      staleSince = null; feedbackSummary()`);
check("live Feedback summary says acting (1 = yes)",
      pageEls["li-fb-sum"].childNodes.some(n => /acting/.test(n.textContent || "")) ? 1 : 0, 1, 0);
page(`engineSeen = false; checkStale()`);
check("stale Feedback summary no longer says acting (1 = yes)",
      pageEls["li-fb-sum"].childNodes.some(n => /no data since/.test(n.textContent || "")) &&
      !pageEls["li-fb-sum"].childNodes.some(n => /acting/.test(n.textContent || "")) ? 1 : 0, 1, 0);
page(`engineSeen = true; checkStale(); document.getElementById("li-chart-info").textContent = "500 points";
      histClear(); drawStrip()`);
checkText("strip heading count cleared when no points / no demodulator on", text("li-chart-info"), "");

// ---- replies by origin and kind (interfaces.md, Section 8.3; ui_audit.md, decision 4, LCK-2, LCK-3) -------------
// A panel's reply shows only when the state's replies name this page's connection or do not tag it (the gateway's own), and only
// a refusal; the demodulator's reply only under the demodulator it names, the one selected.
console.log("the page run whole: replies by origin and kind");
{
    page("snap = null; for (const k of Object.keys(notes)) delete notes[k];");
    const deliverL = m => page("ws").onmessage({data: JSON.stringify(m)});
    deliverL({type: "page", id: 2});
    check("the page message is taken: this page is connection 2", page("ScmReplies.page"), 2, 0);
    const demod = {on: false, input: "single", a: 0, b: 1, ref: "oscillator", ref_index: 0, freq_hz: 1000, harmonic: 1,
                   phase_deg: 0, poles: 4, tau: 0.1, periods: 1, ratio_to: -1, enbw: 0, settle_s: 0};
    const lcfg = messages => ({rate: 100, means: 2, stats_window: 30, messages,
        demods: Array.from({length: 8}, () => Object.assign({}, demod)),
        plls: Array.from({length: 2}, () => ({on: false, channel: 0, f_start: 1000, bandwidth: 10, lock_limit: 0.05,
                                              min_amplitude: 1e-4})),
        fast: Array.from({length: 2}, () => ({on: false, input: 0, ref: "oscillator", tone: 0, freq_hz: 1000, harmonic: 1,
                                              phase_deg: 0, poles: 1, tau: 0.005})),
        ctl: {on: false, demod: 0, quantity: "r", actuator: "amplitude", tone: 0, setpoint: 0.01, kp: 0, ki: 1, out_min: 0,
              out_max: 0.5, slew: 0}});
    const delta = message => ({frames: 1234.5, source: "measured", stale: false, measuring: false, rate: 48000,
                               ratio: 5, quality: 0.9, message, level_db: -20, seconds: 1, input: 0});
    const stateL = (messages, replies, deltaMsg) => {
        const s = {type: "state", status: "running", level: "ok", engine: {pid: 1}, lockin: lcfg(messages),
                   delta: delta(deltaMsg || ""), output: {channels: 2}};
        if (replies !== undefined) s.replies = replies;
        deliverL(s);
    };
    chooseIn("li-demod", "0");
    const REF1 = "demodulator 1: refused: demodulator settings out of range; the settings in force stay";
    stateL({demod: REF1}, {"lockin.messages.demod": 2});
    checkText("this page's refusal for demodulator 1, selected: under the Demodulator panel", text("li-msg"), REF1);
    check("  in the error colour (1 = yes)", /status-error/.test(pageEls["li-msg"].className) ? 1 : 0, 1, 0);
    stateL({demod: REF1}, {"lockin.messages.demod": 7});
    checkText("the same refusal of page 7's request (the Impedance page's spot): not shown (LCK-3)", text("li-msg"), "");
    stateL({demod: REF1}, {});
    checkText("no tag in a tagging state, the gateway's own: shown", text("li-msg"), REF1);
    stateL({demod: REF1}, {"lockin.messages.demod": -2});
    checkText("a reply tagged -2, a request over an HTTP route: not shown", text("li-msg"), "");
    stateL({demod: REF1});
    checkText("a state without replies: shown as before", text("li-msg"), REF1);
    stateL({demod: "demodulator 8: refused: no lock-in or no such demod"}, {"lockin.messages.demod": 2});
    checkText("this page's refusal for demodulator 8 while 1 is selected: not under demodulator 1 (LCK-3)",
              text("li-msg"), "");
    stateL({demod: "demodulator 1: ENBW 1.2345 Hz, settles in 0.46 s, output rate 100.0 Sa/s"}, {"lockin.messages.demod": 2});
    checkText("this page's plain confirmation 'demodulator 1: ENBW …': not shown (LCK-2)", text("li-msg"), "");
    // Auto phase's reservations (framework_plan.md, Sections 58.1 and 58.2): the wait with the time left, and its end
    // without applying, in the caution colour; "phase offset set", a plain confirmation, clears the line
    const APW = "demodulator 1: Auto phase averaging the newest 10 time constants, 13 s left";
    stateL({demod: APW}, {"lockin.messages.demod": 2});
    checkText("Auto phase waiting for demodulator 1: the time left shown (plan 58.1)", text("li-msg"), APW);
    check("  in the caution colour (1 = yes)", /status-warning/.test(pageEls["li-msg"].className) ? 1 : 0, 1, 0);
    stateL({demod: "demodulator 1: phase offset set"}, {"lockin.messages.demod": 2});
    checkText("Auto phase applied: 'phase offset set' not shown, the line cleared (LCK-2)", text("li-msg"), "");
    check("  no colour left (1 = yes)", /status-(warning|error)/.test(pageEls["li-msg"].className) ? 0 : 1, 1, 0);
    const APC = "demodulator 1: Auto phase cancelled: the filter started again";
    stateL({demod: APC}, {"lockin.messages.demod": 2});
    checkText("Auto phase cancelled while it waited: shown", text("li-msg"), APC);
    check("  in the caution colour (1 = yes)", /status-warning/.test(pageEls["li-msg"].className) ? 1 : 0, 1, 0);
    const APOFF = "demodulator 1: refused: Auto phase needs the demodulator on; the phase offset stays";
    stateL({demod: APOFF}, {"lockin.messages.demod": 2});
    checkText("Auto phase for a demodulator that is off: the gateway's refusal shown", text("li-msg"), APOFF);
    check("  in the error colour (1 = yes)", /status-error/.test(pageEls["li-msg"].className) ? 1 : 0, 1, 0);
    stateL({demod: "demodulator 2: Auto phase averaging the newest 10 time constants, 5 s left"},
           {"lockin.messages.demod": 2});
    checkText("Auto phase waiting for demodulator 2 while 1 is selected: not shown (LCK-3)", text("li-msg"), "");
    stateL({pll: "PLL 1: PLL started"}, {"lockin.messages.pll": 2});
    checkText("this page's plain 'PLL 1: PLL started': not shown (LCK-2)", text("li-p-msg"), "");
    stateL({pll: "PLL 1: refused: no lock-in, or no such PLL"}, {"lockin.messages.pll": 2});
    checkText("this page's PLL refusal: shown", text("li-p-msg"), "PLL 1: refused: no lock-in, or no such PLL");
    stateL({ctl: "controller: controller set"}, {"lockin.messages.ctl": 2});
    checkText("this page's plain 'controller: controller set': not shown (LCK-2)", text("li-c-msg"), "");
    stateL({}, {"delta.message": 2}, "measured 1234.500 frames (25.719 ms); 0.5 ms beyond the time stamps");
    checkText("this page's plain 'measured … frames (… ms); …': not shown (LCK-2)", text("li-d-msg"), "");
    const DREF = "the burst's frames were not found in both rings";
    stateL({}, {"delta.message": 2}, DREF);
    checkText("this page's failed measurement of the offset: shown", text("li-d-msg"), DREF);
    check("  in the error colour (1 = yes)", /status-error/.test(pageEls["li-d-msg"].className) ? 1 : 0, 1, 0);
    stateL({}, {"delta.message": 5}, DREF);
    checkText("the same failure of the main page's request (page 5): not shown", text("li-d-msg"), "");
}
// ---- lines and tables that hold still (ui_audit.md, LCK-5, 7, 9, 11, 12, 13, 15, 23, 34) ---------------------------
console.log("the page run whole: lines and tables that hold still (LCK-5, 7, 9, 11, 12, 13, 15, 23, 34)");
const lockinCss = fs.readFileSync(path.join(WEB, "lockin.css"), "utf8");
const pendTag = /<p id="li-pending" class="([^"]*)"/.exec(pageHtml);
check("LCK-5: the demodulator's note has a reserved line of its own, not a place in the full button row (1 = yes)",
      pendTag && /\bmsg-line\b/.test(pendTag[1]) && !/<span id="li-pending"/.test(pageHtml) ? 1 : 0, 1, 0);
check("LCK-5: the other panels' notes take the rest of their rows and never wrap them (flex: 1 1 0; 1 = yes)",
      /#li-p-pending, #li-f-pending, #li-c-pending \{ flex: 1 1 0; min-width: 0;/.test(lockinCss) ? 1 : 0, 1, 0);
typeIn("li-tau", 0.3);
checkText("LCK-5: the note's full text is its title", pageEls["li-pending"].title, NOT_APPLIED);
// LCK-26: each button names what it acts on; where a pair no longer fits one row of the side column, its second row is
// a row of its own (.li-row2)
for (const [id, label] of [["li-set", "Set demodulator"], ["li-off", "Demodulator off"], ["li-pset", "Start PLL"],
                           ["li-poff", "Stop PLL"], ["li-f-set", "Set fast demodulator"],
                           ["li-f-off", "Fast demodulator off"], ["li-c-set", "Set controller"],
                           ["li-c-off", "Controller off"]]) {
    const m = new RegExp(`<button id="${id}"[^>]*>([^<]*)</button>`).exec(pageHtml);
    checkText(`LCK-26: the button ${id} names what it acts on`, m ? m[1] : "(missing)", label);
}
check("LCK-26: Auto phase and Restart on a row of their own under Set demodulator and Demodulator off (1 = yes)",
      /Demodulator off<\/button><\/div>\s*<div class="buttons li-row2"><button id="li-auto"/.test(pageHtml) ? 1 : 0, 1, 0);
check("LCK-26: Fast demodulator off on a row of its own, the note beside Set fast demodulator (1 = yes)",
      /Set fast demodulator<\/button>\s*<span id="li-f-pending"[^>]*><\/span><\/div>\s*<div class="buttons li-row2"><button id="li-f-off"/
          .test(pageHtml) ? 1 : 0, 1, 0);
// a demodulator, a PLL, a fast demodulator and the controller that are on, as the gateway's state and snapshot give them
const liveCfg = {rate: 100, means: 2, stats_window: 30,
    demods: Array.from({length: 8}, (_, j) => ({on: j === 0, input: "single", a: 0, b: 1, ref: "oscillator", ref_index: 0,
        freq_hz: 1000, harmonic: 1, phase_deg: 0, poles: 4, tau: 0.1, periods: 1, ratio_to: -1, enbw: 0.625, settle_s: 1})),
    plls: [0, 1].map(p => ({on: p === 0, channel: 1, f_start: 1000, bandwidth: 10, lock_limit: 0.05, min_amplitude: 1e-4})),
    fast: [0, 1].map(j => ({on: j === 0, input: 0, ref: "oscillator", tone: 0, freq_hz: 1000, harmonic: 1, phase_deg: 0,
        poles: 1, tau: 0.005})),
    ctl: {on: true, demod: 0, quantity: "r", actuator: "amplitude", tone: 0, setpoint: 0.01, kp: 0, ki: 1, out_min: 0,
          out_max: 0.5, slew: 0}};
const liveSnap = (over = {}) => Object.assign({type: "lockin", calibration: null,
    demods: Array.from({length: 8}, (_, j) => ({enabled: j === 0, x: X, y: Y, r: R, phase: TH, ref_hz: 1000, enbw: 0.625,
        settled: true, overload: false, ref_missing: false, cal: null, rate: 100, mean_x: X, mean_y: Y, std_x: 0.002,
        std_y: 0.001})),
    plls: [{enabled: true, channel: 1, locked: true, freq_hz: 1000.0123, phase_err: 0.0012, amplitude: 0.1,
            locked_s: 12.34}, {enabled: false}],
    fast: [{enabled: true, valid: true, r: R, x: X, y: Y, phase: TH, enbw: 12.5}, {enabled: false}],
    ctl: {on: true, quantity: "r", actuator: "amplitude", outside: false, no_tone: false, held: false, limited: false,
          measured: 0.05, error: 0.001, output: 0.25, out_min: 0, out_max: 0.5}}, over);
// The stand-in's morphing (showNodes) copies neither the text set by textContent nor the title, which a browser's
// does: the lines and tables are emptied before each snapshot, so that each is laid anew.
const LIVE_IDS = ["li-read", "li-stats", "li-pll-read", "li-f-read", "li-c-read"];
const fresh = () => { for (const id of LIVE_IDS) { pageEls[id].childNodes = []; delete pageEls[id]._text; } };
const snapshotIn = s => { fresh(); page(`engineSeen = true; showSnapshot(${JSON.stringify(s)})`); };
const noData = () => { fresh(); page("engineSeen = false; checkStale()"); };
page(`cfg = ${JSON.stringify(liveCfg)}; delta = null; holding = false; staleSince = null; engineSeen = true`);
snapshotIn(liveSnap());
const cellsOf = id => pageEls[id].childNodes.map(tr => tr.childNodes.map(td => td.textContent));
checkText("LCK-23: the output rate with one decimal", text("li-info"), "output rate 100.0 Sa/s");
check("LCK-23: the output rate takes the heading's free room, so the Save CSV link after it never moves (1 = yes)",
      /id="li-info" class="[^"]*\bshrink\b/.test(pageHtml) ? 1 : 0, 1, 0);
checkText("LCK-15: the statistics' heading cell, the unit and the window", text("li-stats-head"), "Unit (30 s)");
check("LCK-15: the rest in the cell's bubble (1 = yes)",
      /over the last 30 s, the strip chart's Time span \(s\)\. They cover a shorter time when they started again since then: at Clear, at Set demodulator or Restart/.test(text("li-stats-unit-help")) ? 1 : 0,
      1, 0);
const pllLine = () => pageEls["li-pll-read"].childNodes.map(p => p.textContent).join("|");
const pllNumbers = () => pageEls["li-pll-read"].childNodes[0].childNodes[1].innerHTML;
checkText("LCK-13: a locked PLL, its state at the end", pllLine(),
          "PLL 1 on input 2: 1000.0123 Hz, phase error 0.0012 rad rms, amplitude -16.99 dBFS; locked for 12.3 s");
const lockedNumbers = pllNumbers();
snapshotIn(liveSnap({plls: [Object.assign({}, liveSnap().plls[0], {locked: false}), {enabled: false}]}));
checkText("LCK-13: the same PLL not locked, its state at the end", pllLine(),
          "PLL 1 on input 2: 1000.0123 Hz, phase error 0.0012 rad rms, amplitude -16.99 dBFS; not locked");
check("LCK-13: the numbers' boxes before the state are the same whatever the state (1 = yes)",
      pllNumbers() === lockedNumbers ? 1 : 0, 1, 0);
const fastLines = () => pageEls["li-f-read"].childNodes.map(n => n.textContent);
checkText("LCK-12: the fast demodulator's state on a line of its own", fastLines()[0], "Fast 1: valid");
check(`LCK-12: its numbers on the next line, "FS rms" once ("${fastLines()[1]}"; count)`,
      (fastLines()[1].match(/FS rms/g) || []).length, 1, 0);
const fastNumbers = pageEls["li-f-read"].childNodes[1].childNodes[0].innerHTML;
const ctlLines = () => pageEls["li-c-read"].childNodes.map(n => n.textContent);
checkText("LCK-11: the controller's state on a line of its own", ctlLines()[0], "acting");
checkText("LCK-11: its numbers on the next line", ctlLines()[1],
          "measured 5.0000e-02, error 1.0000e-03 FS rms; amplitude 2.5000e-01 FS peak");
const ctlNumbers = pageEls["li-c-read"].childNodes[1].childNodes[0].innerHTML;
snapshotIn(liveSnap({fast: [Object.assign({}, liveSnap().fast[0], {valid: false}), {enabled: false}],
                     ctl: Object.assign({}, liveSnap().ctl, {held: true})}));
checkText("LCK-12: settling, its state line", fastLines()[0], "Fast 1: settling");
check("LCK-12: settling, the numbers' line the same as when valid (1 = yes)",
      pageEls["li-f-read"].childNodes[1].childNodes[0].innerHTML === fastNumbers ? 1 : 0, 1, 0);
checkText("LCK-11: held, its state line", ctlLines()[0], "held: no valid fast output");
check("LCK-11: held, the numbers' line the same as when acting (1 = yes)",
      pageEls["li-c-read"].childNodes[1].childNodes[0].innerHTML === ctlNumbers ? 1 : 0, 1, 0);
// LCK-9: the strip chart holds 50 frames of demodulator 1; its heading says nothing, the link's title the count
page(`(() => { const ch = 16, n = 50, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
    dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
    dv.setFloat64(16, 0, true); dv.setFloat64(24, 0.01, true);
    histClear(); addFrames(buf); drawStrip(); })()`);
checkText("LCK-9: the strip chart's heading without the count", text("li-chart-info"), "");
check(`LCK-9: the count in the Save CSV link's title ("${pageEls["li-strip-csv"].title}"; 1 = yes)`,
      pageEls["li-strip-csv"].title.endsWith("clearing one leaves the other. The strip chart holds 50 points.") ? 1 : 0, 1, 0);
page("holding = true; drawStrip(); holding = false");
checkText("LCK-9: held, the heading says so", text("li-chart-info"), "held");
// LCK-7: no data: the rows stay with "-" and the state "no data"
noData();
const rows = cellsOf("li-read");
check("LCK-7: no data: the readout table keeps its row (rows)", rows.length, 1, 0);
checkText("LCK-7: no data: R, its dB, theta, X, Y, the reference and the ENBW", rows[0].slice(1, 8).join(" "),
          "- - - - - - -");
checkText("LCK-7: no data: the State cell", rows[0][10], "no data");
check("LCK-7: no data: the State cell's title says since when and why (1 = yes)",
      /^no data since \d\d:\d\d:\d\d: no engine$/.test(pageEls["li-read"].childNodes[0].childNodes[10].title) ? 1 : 0, 1, 0);
const srows = cellsOf("li-stats");
checkText("LCK-7: no data: the statistics row kept, its values '-'", srows.length + ": " + srows[0].slice(1, 5).join(" "),
          "1: - - - -");
check("LCK-7: no data: the PLL line kept, its values '-' and its state 'no data' (1 = yes)",
      pllLine() === "PLL 1 on input 2: - Hz, phase error - rad rms, amplitude - dBFS; no data" ? 1 : 0, 1, 0);
checkText("LCK-7: no data: the fast demodulator's state line", fastLines()[0], "Fast 1: no data");
checkText("LCK-7: no data: the controller's state line", ctlLines()[0], "no data");
snapshotIn(liveSnap({plls: [{enabled: false}, {enabled: false}]}));
checkText("LCK-7: data again: the State cell", cellsOf("li-read")[0][10], "settled");
noData();
checkText("LCK-7: no data with no PLL on: no PLL line repeats it", pllLine(), "");
page("engineSeen = true; staleSince = null");
// LCK-34: the history line, written only when it changes; the frame limit's note on its own line
page(`cfg.history_s = 600; cfg.history_frames = 60000; cfg.history_kept = 1234; cfg.history_capped = false; showHistory()`);
checkText("LCK-34: the history line", text("li-hist-info"), "room for 60000 frames, 1234 kept so far");
pageEls["li-hist-info"].innerHTML = "(as written before)";
page("showHistory()");
checkText("LCK-34: an unchanged history: the line is not written again", text("li-hist-info"), "(as written before)");
page("cfg.history_kept = 1300; cfg.history_capped = true; showHistory()");
checkText("LCK-34: the history fills: the line written again, without the note", text("li-hist-info"),
          "room for 60000 frames, 1300 kept so far");
checkText("LCK-34: the frame limit's note on its own line", text("li-hist-cap"), "Shortened by the gateway's frame limit.");

// ---- the findings fixed with this section (ui_audit.md, LCK-3, 4, 8, 10, 14, 16, 17, 21, 28, 32) -------------------
console.log("the page run whole: replies under the number selected (LCK-3), the filter's row (LCK-4), statistics (LCK-8)," +
            " sync lines (LCK-10, LCK-14), the loop (LCK-16), the offset (LCK-17), canvas text (LCK-21, LCK-32), not sent" +
            " (LCK-28)");
{
    page("for (const k of Object.keys(notes)) delete notes[k]; staleSince = null; engineSeen = true");
    const deliverL = m => page("ws").onmessage({data: JSON.stringify(m)});
    const demodRow = on => ({on, input: "single", a: 0, b: 1, ref: "oscillator", ref_index: 0, freq_hz: 1000, harmonic: 1,
                             phase_deg: 0, poles: 4, tau: 0.1, periods: 1, ratio_to: -1, enbw: on ? 0.625 : 0,
                             settle_s: on ? 1 : 0});
    const demodsOn = js => Array.from({length: 8}, (_, j) => demodRow(js.includes(j)));
    const fastRow = on => ({on, input: 0, ref: "oscillator", tone: 0, freq_hz: 1000, harmonic: 1, phase_deg: 0, poles: 1,
                            tau: 0.005});
    const lcfg2 = (over = {}) => Object.assign({rate: 100, means: 2, stats_window: 30, messages: {}, demods: demodsOn([0]),
        plls: [0, 1].map(() => ({on: false, channel: 0, f_start: 1000, bandwidth: 10, lock_limit: 0.05, min_amplitude: 1e-4})),
        fast: [fastRow(false), fastRow(false)],
        ctl: {on: false, demod: 0, quantity: "r", actuator: "amplitude", tone: 0, setpoint: 0.01, kp: 0, ki: 1, out_min: 0,
              out_max: 0.5, slew: 0}}, over);
    const deltaRec = (over = {}) => Object.assign({frames: 1234.5, source: "measured", stale: false, measuring: false,
        rate: 48000, ratio: 5, quality: 0.9, message: "", level_db: -20, seconds: 1, input: 0, loop_ms: 12.34,
        crossover_hz: 14.2, queue_ms: 8.1, outside_ms: 0.24}, over);
    const stateM = (lockin, replies = {}, delta = deltaRec()) => deliverL({type: "state", status: "running", level: "ok",
        engine: {pid: 1}, lockin, delta, output: {channels: 2}, replies});
    const kids = id => pageEls[id].childNodes.map(n => n.textContent || n.data || "").join("");

    // the history behind Save CSV in hours, its line, the gateway's error, and Clear CSV (framework_plan.md, Section 54)
    stateM(lcfg2({history_s: 36000, history_frames: 3600000, history_kept: 1234, history_capped: false,
                  history_bytes: 2500000, history_error: ""}));
    check(`history: 36000 s shown as 10 h ("${pageEls["li-hist"].value}")`, Number(pageEls["li-hist"].value), 10, 0);
    checkText("history: the summary in hours", text("li-hist-sum"), "History for Save CSV: 10 h");
    check(`history: its line names the size on disk ("${text("li-hist-info")}"; 1 = yes)`,
          /2\.5 MB on disk/.test(text("li-hist-info").replace(/\s+/g, " ")) ? 1 : 0, 1, 0);
    sentNow();
    typeIn("li-hist", 2000);
    let hs = sentNow().filter(m => m.type === "lockin" && m.history_s !== undefined).pop();
    check("history: 2000 h typed is held at 1000 h and sent in seconds", hs ? hs.history_s : NaN, 3600000, 0);
    typeIn("li-hist", 0.5);
    hs = sentNow().filter(m => m.type === "lockin" && m.history_s !== undefined).pop();
    check("history: 0.5 h sent as 1800 s", hs ? hs.history_s : NaN, 1800, 0);
    stateM(lcfg2({history_s: 36000, history_frames: 0, history_kept: 600, history_capped: true, history_bytes: 0,
                  history_error: "the history could not be written to D:\\data\\lockin_history (the disk may be full); " +
                                 "Save CSV gives the last 10 minutes, kept in memory"}));
    check(`history: the gateway's error on the warning line ("${text("li-hist-cap")}"; 1 = yes)`,
          /^The history could not be written to .* kept in memory\.$/.test(text("li-hist-cap")) ? 1 : 0, 1, 0);
    let asked = "";
    pageSandbox.confirm = q => { asked = q; return false; };
    pageEls["li-strip-clear"].dispatch("click");
    check("Clear CSV answered No: nothing sent", sentNow().filter(m => m.history_clear).length, 0, 0);
    check(`  the question names the frames and the strip chart's separate buffer (1 = yes)`,
          /600 frames/.test(asked) && /separate buffer/.test(asked) ? 1 : 0, 1, 0);
    pageSandbox.confirm = () => true;
    pageEls["li-strip-clear"].dispatch("click");
    check("Clear CSV answered Yes: history_clear sent", sentNow().filter(m => m.type === "lockin" && m.history_clear === true).length, 1, 0);
    check("  its hover text says the buffers are separate (1 = yes)",
          /separate buffers/.test(pageEls["li-strip-clear"].title) && /not cleared/.test(pageEls["li-strip-clear"].title) ? 1 : 0, 1, 0);

    // Start saving / Stop saving: off when the gateway starts (framework_plan.md, Section 56)
    check("saving: a gateway without history_recording leaves the button disabled (1 = yes)",
          pageEls["li-strip-rec"].disabled ? 1 : 0, 1, 0);
    const recCfg = (rec, kept) => lcfg2({history_s: 36000, history_frames: 3600000, history_kept: kept,
        history_capped: false, history_bytes: kept ? 1000 : 0, history_error: "", history_recording: rec,
        history_recent: 600});
    stateM(recCfg(false, 0));
    check("saving off: the button enabled (1 = yes)", pageEls["li-strip-rec"].disabled ? 0 : 1, 1, 0);
    checkText("saving off: the button", text("li-strip-rec"), "Start saving");
    checkText("saving off: the summary", text("li-hist-sum"), "History for Save CSV: 10 h, not saving");
    checkText("saving off, nothing recorded: what Save CSV gives", text("li-hist-info"),
              "not saving: Save CSV gives the last 10 minutes kept in memory");
    sentNow();
    pageEls["li-strip-rec"].dispatch("click");
    check("Start saving sends history_record true",
          sentNow().filter(m => m.type === "lockin" && m.history_record === true).length, 1, 0);
    stateM(recCfg(true, 50));
    checkText("saving: the button", text("li-strip-rec"), "Stop saving");
    checkText("saving: the summary", text("li-hist-sum"), "History for Save CSV: 10 h, saving");
    check(`saving: the line names the frames kept ("${text("li-hist-info")}"; 1 = yes)`,
          /50 kept so far/.test(text("li-hist-info").replace(/\s+/g, " ")) ? 1 : 0, 1, 0);
    pageEls["li-strip-rec"].dispatch("click");
    check("Stop saving sends history_record false",
          sentNow().filter(m => m.type === "lockin" && m.history_record === false).length, 1, 0);
    stateM(recCfg(false, 50));
    check(`saving stopped with frames recorded: the line still names them (1 = yes)`,
          /50 kept so far/.test(text("li-hist-info").replace(/\s+/g, " ")) ? 1 : 0, 1, 0);
    check("the button's hover text: off at the start, kept on stop, continued with a gap (1 = yes)",
          /off when the gateway starts/.test(pageEls["li-strip-rec"].title) &&
          /keeps what was written/.test(pageEls["li-strip-rec"].title) &&
          /continues it, with a gap/.test(pageEls["li-strip-rec"].title) ? 1 : 0, 1, 0);

    // LCK-3: the PLL's and the fast demodulator's replies under the number selected, as the demodulator's
    chooseIn("li-pll", "0");
    chooseIn("li-f-n", "0");
    const PLL2 = "PLL 2: refused: no lock-in, or no such PLL", FAST2 = "fast demodulator 2: refused: tau out of range";
    stateM(lcfg2({messages: {pll: PLL2, fast: FAST2}}), {"lockin.messages.pll": 2, "lockin.messages.fast": 2});
    checkText("LCK-3: PLL 2's refusal while PLL 1 is selected: not under PLL 1", text("li-p-msg"), "");
    checkText("LCK-3: fast demodulator 2's refusal while 1 is selected: not under 1", text("li-f-msg"), "");
    chooseIn("li-pll", "1");
    checkText("LCK-3: PLL 2 chosen: its refusal shown", text("li-p-msg"), PLL2);
    chooseIn("li-f-n", "1");
    checkText("LCK-3: fast demodulator 2 chosen: its refusal shown", text("li-f-msg"), FAST2);
    chooseIn("li-pll", "0");
    chooseIn("li-f-n", "0");
    checkText("LCK-3: back to PLL 1: not shown", text("li-p-msg"), "");

    // LCK-4: the filter as set, a row of the form after the time constant, "-" while the demodulator is off
    const fi = pageHtml.indexOf('id="li-filter-info"'), formOpen = pageHtml.lastIndexOf('<div class="form">', fi);
    check("LCK-4: the filter as set is a row of the form, after Time constant (s) and before Periods averaged (1 = yes)",
          pageHtml.indexOf('id="li-tau"') < fi && fi < pageHtml.indexOf('for="li-periods"') &&
          formOpen > pageHtml.lastIndexOf("</div>", fi) ? 1 : 0, 1, 0);
    check("LCK-4: the row spans both columns of the form (1 = yes)",
          /#li-filter-info \{ grid-column: 1 \/ -1;/.test(lockinCss) ? 1 : 0, 1, 0);
    chooseIn("li-demod", "0");
    stateM(lcfg2());
    checkText("LCK-4: demodulator 1, on: its filter as set", text("li-filter-info"),
              "As set: ENBW 0.6250 Hz, settles to 99 % in 1.00 s");
    chooseIn("li-demod", "1");
    checkText("LCK-4: demodulator 2, off: '-'", text("li-filter-info"), "As set: -");
    chooseIn("li-demod", "0");

    // LCK-8: "statistics: no lock-in" is a window the gateway keeps, not a refusal; a refusal is marked "refused: "
    stateM(lcfg2({messages: {stats: "statistics: no lock-in"}}), {"lockin.messages.stats": 2});
    checkText("LCK-8: 'statistics: no lock-in', a request the gateway took: not shown", text("li-stats-msg"), "");
    const SREF = "statistics: refused: statistics window out of range";
    stateM(lcfg2({messages: {stats: SREF}}), {"lockin.messages.stats": 2});
    checkText("LCK-8: a refused statistics request: shown", text("li-stats-msg"), SREF);
    check("  in the error colour (1 = yes)", /status-error/.test(pageEls["li-stats-msg"].className) ? 1 : 0, 1, 0);
    stateM(lcfg2({messages: {demod: "demodulator 1: ENBW 0.6250 Hz, settles in 1.00 s, output rate 100.0 Sa/s; " +
                                    "not locked yet"}}), {"lockin.messages.demod": 2});
    checkText("LCK-8: a reply with 'not ' but no 'refused: ' is no refusal: not shown", text("li-msg"), "");
    const chartHead = pageHtml.slice(pageHtml.indexOf("<h2>Strip chart</h2>"), pageHtml.indexOf('<canvas id="li-strip">'));
    check("LCK-8: the statistics' line is not in the strip chart's heading but under the statistics table (1 = yes)",
          !/li-stats-msg/.test(chartHead) && pageHtml.indexOf('id="li-stats-msg"') > pageHtml.indexOf('id="li-stats"') ?
          1 : 0, 1, 0);
    check("LCK-8: its line's room reserved (min-height in lockin.css; 1 = yes)",
          /#li-stats-msg \{\s*min-height: 16px;/.test(lockinCss) ? 1 : 0, 1, 0);
    stateM(lcfg2());

    // LCK-14: the sync line: said once, on a reserved line, singular and plural right
    stateM(lcfg2({demods: demodsOn([0, 2])}));
    snapshotIn(liveSnap());
    checkText("LCK-14: one demodulator on in the gateway, not running in the engine: singular", text("li-sync"),
              "Demodulator 3 is on in the gateway's settings but not running in the engine (it may have been restarted): " +
              "Set it again.");
    check("LCK-14: its full text as its title, on a reserved line never hidden by the attribute (1 = yes)",
          pageEls["li-sync"].title === text("li-sync") && !pageEls["li-sync"].hidden &&
          /<p id="li-sync" class="[^"]*\bmsg-line\b[^"]*">/.test(pageHtml) && !/id="li-sync"[^>]*\bhidden\b/.test(pageHtml) ?
          1 : 0, 1, 0);
    stateM(lcfg2({demods: demodsOn([0, 2, 4])}));
    snapshotIn(liveSnap());
    checkText("LCK-14: two: plural", text("li-sync"),
              "Demodulators 3 and 5 are on in the gateway's settings but not running in the engine (it may have been " +
              "restarted): Set them again.");
    stateM(lcfg2());
    const s2 = liveSnap();
    s2.demods[1] = Object.assign({}, s2.demods[0]);  // demodulator 2 runs in the engine; the gateway has it off
    snapshotIn(s2);
    checkText("LCK-14: a demodulator set before this gateway started: not on the sync line", text("li-sync"), "");
    checkText("LCK-14: said in its row's Input, reference cell", (cellsOf("li-read")[1] || [])[9],
              "set before this gateway started: input and reference not known here");
    chooseIn("li-demod", "1");
    check(`LCK-14: its form's note says what the form holds, not again that it was set before ("${text("li-msg")}"; 1 = yes)`,
          text("li-msg") === "The form shows the engine's reference frequency (1000.0000 Hz, as harmonic 1), filter and " +
          "time constant; check the input, reference kind, harmonic and phase before Set demodulator." ? 1 : 0, 1, 0);
    chooseIn("li-demod", "0");
    snapshotIn(liveSnap());

    // LCK-10: the Feedback box's disagreement with the engine on a line of its own, not in the summary
    const fbOn = lcfg2({fast: [fastRow(true), fastRow(false)], ctl: Object.assign({}, lcfg2().ctl, {on: true})});
    stateM(fbOn);
    snapshotIn(liveSnap({fast: [{enabled: false}, {enabled: false}], ctl: Object.assign({}, liveSnap().ctl, {on: false})}));
    checkText("LCK-10: the disagreement on a line of its own", text("li-fb-sync"),
              "Fast demodulator 1 and the controller are set on in the gateway but not running in the engine " +
              "(restarted?): Set them again.");
    check("LCK-10: the folded summary does not carry it (1 = yes)", !/not running/.test(kids("li-fb-sum")) ? 1 : 0, 1, 0);
    snapshotIn(liveSnap({ctl: Object.assign({}, liveSnap().ctl, {on: false})}));
    checkText("LCK-10: the controller alone: singular", text("li-fb-sync"),
              "The controller is set on in the gateway but not running in the engine (restarted?): Set it again.");
    check("LCK-10: on a reserved line after the Feedback box, never hidden by the attribute (1 = yes)",
          /<\/details>\s*<p id="li-fb-sync" class="[^"]*\bmsg-line-2\b[^"]*">/.test(pageHtml) &&
          !pageEls["li-fb-sync"].hidden ? 1 : 0, 1, 0);
    noData();
    checkText("LCK-10: no data: the line empty", text("li-fb-sync"), "");
    page("engineSeen = true; staleSince = null");
    stateM(lcfg2());
    snapshotIn(liveSnap());
    checkText("LCK-10: all agree: the line empty", text("li-fb-sync"), "");

    // LCK-16: one wording for the loop, on the offset's line and in the Feedback box
    stateM(lcfg2(), {}, deltaRec());
    checkText("LCK-16: the offset's loop line", text("li-d-loop"), "Loop about 12.3 ms, crossover about 14 Hz.");
    checkText("LCK-16: the Feedback box's loop line, the same wording", text("li-fb-loop"), text("li-d-loop"));
    check("LCK-16: the offset's bubble gives the loop's parts and what the crossover is (1 = yes)",
          /^The loop is the time from a change of the output to its arrival at the input, the sum of the output queue \(8\.1 ms\).*The crossover is 1\/\(8 T\), T being the loop: the highest frequency/.test(text("li-d-loop-about")) ?
          1 : 0, 1, 0);

    // LCK-17: the offset's failures in the error colour; "measured …" not kept as current once the streams reopen
    for (const fail of ["measurement failed: the input stream In could not be opened",
                        "not accepted: the peak is 1.20 times the next, below 2, at 1234.500 frames"]) {
        stateM(lcfg2(), {"delta.message": 2}, deltaRec({message: fail}));
        check(`LCK-17: the offset's failure "${fail.slice(0, 22)}…" shown, in the error colour (1 = yes)`,
              text("li-d-msg") === fail && /status-error/.test(pageEls["li-d-msg"].className) ? 1 : 0, 1, 0);
    }
    stateM(lcfg2(), {"delta.message": 2}, deltaRec({stale: true,
        message: "measured 1234.500 frames (25.719 ms); 0.5 ms beyond the time stamps"}));
    checkText("LCK-17: the streams reopened: 'measured …' not shown as current", text("li-d-msg"), "");
    check("LCK-17: the offset's state says it is stale, in the error colour (1 = yes)",
          pageEls["li-d-stat"].childNodes.some(n => /^stale: the streams were reopened$/.test(n.textContent || "") &&
                                               n.className === "status-error") ? 1 : 0, 1, 0);

    // LCK-21 and LCK-32: canvas text from measured widths, on canvases that record what they draw
    const recCtx = () => {
        const texts = [];
        return new Proxy({texts}, {
            get(t, k) {
                if (k in t) return t[k];
                if (k === "measureText") return s => ({width: 7 * String(s).length});
                if (k === "fillText") return (s, x, y) => { texts.push({s: String(s), x, y, align: t.textAlign}); };
                return () => {};
            },
            set(t, k, v) { t[k] = v; return true; },
        });
    };
    // the recorder stands for the plot's three contexts (the plot area's, the margins', both: plot.js and lockin.js,
    // framework_plan.md, Section 153), one canvas here
    const drawOn = (plot, size, draw) => {
        const ctx = recCtx();
        pageSandbox.__ctx = ctx;
        page(`${plot}.ctx = ${plot}.mctx = ${plot}.actx = __ctx; ${size ? `${plot}.w = ${size}; ${plot}.h = ${size};` : ""} ${draw}()`);
        return ctx.texts;
    };
    // demodulator 1: X between 4.0e-5 and 4.1e-5 FS rms, Y 0, over 50 frames
    pageEls["li-quantity"].value = "r";
    page(`holding = false; stripAuto = polarAuto = phasorAuto = null; (() => {
        const ch = 16, n = 50, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
        dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
        dv.setFloat64(16, 100, true); dv.setFloat64(24, 0.01, true);
        const d = new Float32Array(buf, 32, ch * n);
        for (let k = 0; k < n; k++) d[k] = 4e-5 + 1e-6 * (k % 2);
        histClear(); addFrames(buf); })()`);
    const yLabels = (texts, x) => texts.filter(t => t.align === "right" && Math.abs(t.x - x) < 1e-9).map(t => t.s);
    let texts = drawOn("strip", 0, "drawStrip");
    let ml = page("strip.m.l"), labs = yLabels(texts, ml - 6), widest = Math.max(0, ...labs.map(s => s.length));
    check(`LCK-21: the strip chart's left margin from its widest y label ("${labs.join(", ")}"), 7 px a character + 10 (px)`,
          ml, Math.max(60, 7 * widest + 10), 0);
    check("LCK-21: that label's left edge inside the canvas (px from the edge, at least 4)",
          Math.min(4, ml - 6 - 7 * widest), 4, 0);
    check("LCK-21: labels that long need more than the old 60 px (1 = yes)", 7 * widest + 10 > 60 ? 1 : 0, 1, 0);
    // the margin kept (labelMargin's key; interfaces.md, Section 9.9): the same history at 0.25 and 0.35 FS has short
    // labels, and drawn on the same canvas the strip chart keeps its wider margin, so that its plot area, time axis and
    // grid stay put as the range follows the data; after Clear (a new history) the margin follows its labels again
    const mlWide = page("strip.m.l");
    page(`for (let i = 0; i < chart.v.length; i++) if (chart.v[i] > 0) chart.v[i] = chart.v[i] > 4.05e-5 ? 0.35 : 0.25;
          stripAuto = null; drawStrip()`);
    check("Section 9.9: the strip chart keeps its margin when its labels get shorter (px)", page("strip.m.l"), mlWide, 0);
    page(`(() => {
        const ch = 16, n = 50, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
        dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
        dv.setFloat64(16, 100, true); dv.setFloat64(24, 0.01, true);
        const d = new Float32Array(buf, 32, ch * n);
        for (let k = 0; k < n; k++) d[k] = k % 2 ? 0.35 : 0.25;
        histClear(); addFrames(buf); stripAuto = null; drawStrip(); })()`);
    check("Section 9.9: after Clear the margin follows its short labels again, the least 60 px (px)",
          page("strip.m.l"), 60, 0);
    // Section 152: the band the strip chart paints again at every frame starts at least one CSS pixel before its
    // plot area's near edges and ends at least one past its far ones, so that the grid's lines at the edges lie in
    // it; a grid value a rounding error outside an edge is drawn on the edge
    {
        const g = page("(() => { const b = strip.band(); return {b, l: strip.m.l, t: strip.m.t, r: strip.m.l + strip.pw, " +
                       "bot: strip.m.t + strip.ph}; })()");
        check("Section 152: the strip chart's band starts a CSS pixel or more left of the plot area (1 = yes)",
              g.l - g.b.L >= 1 ? 1 : 0, 1, 0);
        check("Section 152: ... and a CSS pixel or more above it (1 = yes)", g.t - g.b.T >= 1 ? 1 : 0, 1, 0);
        check("Section 152: ... and ends a CSS pixel or more past its far edges (1 = yes)",
              g.b.R - g.r >= 1 && g.b.B - g.bot >= 1 ? 1 : 0, 1, 0);
        check("Section 152: a grid value 1e-12 px left of the edge goes on the edge (px)", page("onEdge(-1e-12, 100)"),
              0, 0);
        check("Section 152: ... and one 1e-12 px past the far edge on that edge (px)", page("onEdge(100 + 1e-12, 100)"),
              100, 0);
        check("Section 152: a value inside the plot area stays (px)", page("onEdge(37.25, 100)"), 37.25, 0);
    }
    texts = drawOn("polar", 220, "drawPolar");
    ml = page("polar.m.l");
    // the square as square() places it: on whole pixels, an odd number of them a side, centred in the plot area
    const squareOf = plot => page(`(() => { const P = ${plot}, most = Math.max(1, Math.floor(Math.min(P.pw, P.ph)));
        const side = most % 2 ? most : most - 1;
        return {side, ox: Math.floor(P.m.l + (P.pw - side) / 2), oy: Math.floor(P.m.t + (P.ph - side) / 2)}; })()`);
    const sqx = squareOf("polar").ox;
    labs = yLabels(texts, sqx - 6);
    widest = Math.max(0, ...labs.map(s => s.length));
    check(`LCK-21: the X-Y plot's labels ("${labs.join(", ")}") inside the 220 px canvas (px from the edge, at least 4)`,
          Math.min(4, sqx - 6 - 7 * widest), 4, 0);
    // The same history has Y = 0 exactly, as at a phase of 0: its trace and newest point must lie on the X axis. The
    // axis went through the nearest whole pixel plus a half, up to a pixel below the value, so that the points showed
    // above it; now a value goes to the square's pixel centres and at home 0 to the centre of the middle row and column.
    {
        const ops = [];
        const rec = new Proxy({texts: []}, {
            get(t, k) {
                if (k in t) return t[k];
                if (k === "measureText") return s => ({width: 7 * String(s).length});
                if (k === "moveTo" || k === "lineTo" || k === "arc") return (...a) => { ops.push([k, ...a]); };
                return () => {};
            },
            set(t, k, v) { t[k] = v; return true; },
        });
        pageSandbox.__ctx = rec;
        page("polar.ctx = polar.mctx = polar.actx = __ctx; polar.w = 220; polar.h = 220; drawPolar()");
        const sq = squareOf("polar"), midX = sq.ox + sq.side / 2, midY = sq.oy + sq.side / 2;
        check(`the X-Y plot's square on whole pixels with an odd side (${sq.ox}, ${sq.oy}, side ${sq.side}; 1 = yes)`,
              Number.isInteger(sq.ox) && Number.isInteger(sq.oy) && sq.side % 2 === 1 ? 1 : 0, 1, 0);
        // the grid lines as drawn, a moveTo and a lineTo across the square or up it; the ticks run from -r to r, an odd
        // number of them, so the middle line of each set is the axis; the rest of the path is the trace
        const grid = new Set(), across = [], up = [];
        for (let i = 0; i + 1 < ops.length; i++) {
            const a = ops[i], b = ops[i + 1];
            if (a[0] !== "moveTo" || b[0] !== "lineTo") continue;
            if (a[2] === b[2] && b[1] - a[1] > 50) { across.push(a[2]); grid.add(i).add(i + 1); }
            if (a[1] === b[1] && b[2] - a[2] > 50) { up.push(a[1]); grid.add(i).add(i + 1); }
        }
        across.sort((p, q) => p - q); up.sort((p, q) => p - q);
        const axisY = across[(across.length - 1) / 2], axisX = up[(up.length - 1) / 2];
        check(`the X axis through the centre of the middle row (y ${axisY} against ${midY})`, axisY, midY, 0);
        check(`the Y axis through the centre of the middle column (x ${axisX} against ${midX})`, axisX, midX, 0);
        const trace = ops.filter((o, i) => o[0] !== "arc" && !grid.has(i));
        check(`the trace at Y = 0: its ${trace.length} points on the X axis as drawn (largest distance, px)`,
              trace.length && axisY !== undefined ? Math.max(...trace.map(o => Math.abs(o[2] - axisY))) : 99, 0, 0);
        const dot = ops.filter(o => o[0] === "arc").at(-1);
        check("the newest point at Y = 0 on the X axis as drawn (distance of its centre, px)",
              dot && axisY !== undefined ? dot[2] - axisY : 99, 0, 0);
        const z = page("({l: polarSquare.m.l, t: polarSquare.m.t, pw: polarSquare.pw})");
        check("the zoom reads the same mapping back: its square from the outer pixels' centres (1 = yes)",
              z.l === sq.ox + 0.5 && z.t === sq.oy + 0.5 && z.pw === sq.side - 1 ? 1 : 0, 1, 0);
    }
    // the stale line: a shorter text on the 220 px canvases, the whole one on the strip chart
    page("staleSince = Date.now(); staleWhy = 'the gateway is not reachable'");
    texts = drawOn("polar", 220, "drawPolar");
    check(`LCK-21: no data, X-Y plot of 220 px: the shorter stale text ("${texts.filter(t => /^no data/.test(t.s))
          .map(t => t.s).join("|")}"; 1 = yes)`,
          texts.some(t => /^no data since \d\d:\d\d:\d\d$/.test(t.s)) && !texts.some(t => /reachable/.test(t.s)) ? 1 : 0, 1, 0);
    const box = texts.find(t => /^no data since/.test(t.s)), half = box ? (7 * box.s.length + 12) / 2 : 999;
    check("LCK-21: its box inside the 220 px canvas, moved towards the middle as needed (px outside)",
          box ? Math.max(0, half - box.x, box.x + half - 220) : 99, 0, 0);
    texts = drawOn("phasor", 220, "drawPhasor");
    check("LCK-21: no data, phasors of 220 px: the shorter stale text (1 = yes)",
          texts.some(t => /^no data since \d\d:\d\d:\d\d$/.test(t.s)) && !texts.some(t => /reachable/.test(t.s)) ? 1 : 0, 1, 0);
    texts = drawOn("strip", 0, "drawStrip");
    check("LCK-21: no data, the strip chart of 600 px: the whole stale text (1 = yes)",
          texts.some(t => t.s === page("staleText()")) ? 1 : 0, 1, 0);
    page("staleSince = null; staleWhy = ''");
    // the phasors on 220 px with two units on the axis: the angles inside the canvas, the unit cut short of "90°"
    page(`CalUnits.update({calibration: ${JSON.stringify(BENCH)}})`);
    chooseIn("li-units", "dbv");
    page(`cfg = Object.assign(${JSON.stringify(lcfg2())}, ${JSON.stringify(pageCfg([0, 1]))});
          snap = Object.assign(${JSON.stringify(liveSnap())}, {demods: ${JSON.stringify(pageSnap([0, 1]).demods.map(d =>
          Object.assign(d, {r: 0.01, phase: 0.3})))}})`);
    texts = drawOn("phasor", 220, "drawPhasor");
    const at = s => texts.find(t => t.s === s);
    const a180 = at("180°");
    check("LCK-21: the phasors' \"180°\" inside the 220 px canvas (px from the edge, at least 0)",
          a180 ? Math.min(0, a180.x - 7 * 4) : -99, 0, 0);
    const rText = texts.find(t => /^R \(/.test(t.s)), a90 = at("90°");
    check(`LCK-21: the phasors' unit ("${rText && rText.s}") cut short of "90°" (px of overlap)`,
          rText && a90 ? Math.max(0, (a90.x + 7 * 3 / 2) - (rText.x - 7 * rText.s.length)) : 99, 0, 0);
    check("LCK-21: cut with an ellipsis, as two units do not fit (1 = yes)", rText && /…$/.test(rText.s) ? 1 : 0, 1, 0);
    chooseIn("li-units", "fs");
    // LCK-32: one text on the three plots while nothing is on
    page(`snap = Object.assign(${JSON.stringify(liveSnap())}, {demods: ${JSON.stringify(liveSnap().demods.map(d =>
          Object.assign(d, {enabled: false})))}}); histClear()`);
    const empty = ["strip:drawStrip", "polar:drawPolar", "phasor:drawPhasor"].map(pd => {
        const [plot, draw] = pd.split(":");
        // a square too small for the text draws it on two lines (REN-9): its lines joined with a space
        return drawOn(plot, 0, draw).filter(t => /output|demodulator on|lock-in/.test(t.s)).map(t => t.s).join(" ");
    });
    checkText("LCK-32: the three plots' text while they have nothing, one wording", empty.join(" / "),
              "no lock-in output yet / no lock-in output yet / no lock-in output yet");
    snapshotIn(liveSnap());

    // LCK-28: a change not sent is said on the panel's own reply line, until that panel sends again
    page("ws").readyState = 3;
    sentNow();
    pageEls["li-poff"].click();
    const NOT_SENT = "the gateway is not reachable; the last change was not sent";
    checkText("LCK-28: PLL Stop while the gateway is not reachable: said on the PLL's reply line", text("li-p-msg"), NOT_SENT);
    check("  in the error colour, nothing sent (1 = yes)",
          /status-error/.test(pageEls["li-p-msg"].className) && sentNow().length === 0 ? 1 : 0, 1, 0);
    pageEls["li-clear"].click();
    checkText("LCK-28: Clear not sent: said under the statistics table", text("li-stats-msg"), NOT_SENT);
    typeIn("li-d-frames", 1000);
    pageEls["li-d-set"].click();
    checkText("LCK-28: the offset's Set not sent: said on its line", text("li-d-msg"), NOT_SENT);
    page("ws").readyState = 1;
    stateM(lcfg2());
    checkText("LCK-28: the next state message keeps the PLL's note (no request of that panel since)", text("li-p-msg"),
              NOT_SENT);
    checkText("LCK-28: and the offset's", text("li-d-msg"), NOT_SENT);
    pageEls["li-poff"].click();
    checkText("LCK-28: PLL Stop sent again", sentText(sentNow()), "lockin pll_off");
    stateM(lcfg2({messages: {pll: "PLL 1: PLL stopped"}}), {"lockin.messages.pll": 2});
    checkText("LCK-28: the PLL's line follows the gateway again (a plain confirmation: empty)", text("li-p-msg"), "");
    checkText("LCK-28: the statistics' line keeps its note until Clear or the span is sent", text("li-stats-msg"), NOT_SENT);
}

// ---- the frequency knob (knob.js; interfaces.md, Section 8.8) --------------------------------------------------------
console.log("the page run whole: the frequency knob");
{
    page("globalThis.__now = 1e12; Date.now = () => globalThis.__now;" +
         "globalThis.__timers = []; setTimeout = (f, ms) => { __timers.push(f); return __timers.length; };");
    const later = ms => page(`globalThis.__now += ${ms}`);
    const fireTimers = () => page("__timers.splice(0).forEach(f => f())");
    const dlg = pageEls["knob-dialog"];
    dlg.show = function () { this.open = true; };
    dlg.close = function () { this.open = false; };
    const deliverK = m => page("ws").onmessage({data: JSON.stringify(m)});
    const demodRow = (on, freq = 1000) => ({on, input: "single", a: 0, b: 1, ref: "oscillator", ref_index: 0,
        freq_hz: freq, harmonic: 1, phase_deg: 0, poles: 4, tau: 0.1, periods: 1, ratio_to: -1, enbw: on ? 0.625 : 0,
        settle_s: on ? 1 : 0});
    const fastRow = on => ({on, input: 0, ref: "oscillator", tone: 0, freq_hz: 1000, harmonic: 1, phase_deg: 0, poles: 1,
                            tau: 0.005});
    const stateK = (freq = 1000) => deliverK({type: "state", status: "running", level: "ok", engine: {pid: 1},
        input: {rate: 48000, channels: 2}, output: {channels: 2}, replies: {},
        delta: {frames: 1234.5, source: "measured", stale: false, measuring: false, rate: 48000, ratio: 5, quality: 0.9,
                message: "", level_db: -20, seconds: 1, input: 0},
        lockin: {rate: 100, means: 2, stats_window: 30, messages: {},
                 demods: Array.from({length: 8}, (_, j) => demodRow(j === 0, freq)),
                 plls: [0, 1].map(() => ({on: false, channel: 0, f_start: 1000, bandwidth: 10, lock_limit: 0.05,
                                          min_amplitude: 1e-4})),
                 fast: [fastRow(true), fastRow(false)],
                 ctl: {on: false, demod: 0, quantity: "r", actuator: "amplitude", tone: 0, setpoint: 0.01, kp: 0, ki: 1,
                       out_min: 0, out_max: 0.5, slew: 0}}});
    const lastSent = () => { const s = sentNow(); return s.length ? s[s.length - 1] : null; };
    const said = m => (m ? `${m.type} ${m.action} ${m.index} ${m.freq_hz}` : "nothing");
    const digitAt = p => ({closest: () => ({dataset: {p: String(p)}})});
    for (const id of ["li-freq", "li-tau", "li-harm", "li-pf", "li-f-freq"]) delete pageEls[id].dataset.edited;
    chooseIn("li-demod", "0");
    chooseIn("li-f-n", "0");
    stateK();
    sentNow();

    pageEls["li-freq-knob"].click();
    check("the demodulator's knob button opens the dialog, not as a modal one (1 = yes)", dlg.open ? 1 : 0, 1, 0);
    checkText("the dialog's title", text("knob-title"), "Demodulator 1: frequency");
    checkText("1000 Hz at 48 kHz: five digits above the point, three below", text("knob-digits"), "01000.000");
    check("a frequency: no Unit list (1 = hidden)", pageEls["knob-form"].hidden ? 1 : 0, 1, 0);
    checkText("the hertz digit chosen first", text("knob-step"), "Step 1 Hz");
    checkText("on a fixed oscillator, nothing else waiting: a step retunes at once", text("knob-note"),
              "Each step retunes the demodulator at once.");

    pageEls["knob-plus"].click();
    checkText("+: the field", pageEls["li-freq"].value, "1001.000");
    checkText("+: retune sent at once", said(lastSent()), "lockin retune 0 1001");
    check("+: the field not marked as edited (1 = marked)", pageEls["li-freq"].dataset.edited ? 1 : 0, 0, 0);
    checkText("+: nothing waits for Set", text("li-pending"), "");

    later(10);
    pageEls["knob-plus"].click();
    pageEls["knob-plus"].click();
    checkText("two more steps within 50 ms: nothing sent yet", said(lastSent()), "nothing");
    later(40);
    fireTimers();
    checkText("when the 50 ms are up: the last value sent, once", said(lastSent()), "lockin retune 0 1003");

    later(100);
    pageEls["knob-digits"].dispatch("click", {target: digitAt(-3)});
    checkText("a click on the millihertz digit chooses it", text("knob-step"), "Step 1 mHz");
    for (let i = 0; i < 3; ++i) pageEls["knob-digits"].dispatch("wheel", {target: digitAt(-3), deltaY: -100});
    fireTimers();
    checkText("the wheel up three times over it: the field", pageEls["li-freq"].value, "1003.003");
    checkText("  and the last value sent", said(lastSent()), "lockin retune 0 1003.003");
    pageEls["knob-digits"].dispatch("wheel", {target: digitAt(-2), deltaY: 100});
    fireTimers();
    checkText("the wheel down over the 10 mHz digit: chooses it and steps it", pageEls["li-freq"].value, "1002.993");
    check("  the digit chosen (power of ten)", page("Knob.chosen()"), -2, 0);
    dlg.dispatch("keydown", {key: "ArrowLeft"});
    checkText("ArrowLeft: the next digit up", text("knob-step"), "Step 100 mHz");
    later(100);
    dlg.dispatch("keydown", {key: "ArrowUp"});
    checkText("ArrowUp: one step of it", pageEls["li-freq"].value, "1003.093");
    later(100);
    dlg.dispatch("keydown", {key: "ArrowDown"});
    checkText("ArrowDown: one step back", pageEls["li-freq"].value, "1002.993");
    sentNow();

    stateK(1000);
    checkText("a state that has not caught up: the field keeps the knob's value", pageEls["li-freq"].value, "1002.993");
    later(2000);
    stateK(1002.993);
    checkText("1.5 s after the last step the field follows the state again", pageEls["li-freq"].value, "1002.993");
    stateK(1500);
    checkText("  a frequency set elsewhere comes into the field", String(pageEls["li-freq"].value), "1500");
    checkText("  and into the open dialog", text("knob-digits"), "01500.000");

    pageEls["knob-digits"].dispatch("click", {target: digitAt(4)});
    for (let i = 0; i < 3; ++i) { later(100); pageEls["knob-plus"].click(); }
    checkText("the 10 kHz digit up three times from 1500 Hz: stops at the largest value below 24 kHz",
              pageEls["li-freq"].value, "23999.999");
    checkText("  and says so", text("knob-note"), "At the largest value, 23999.999 Hz.");
    later(100);
    pageEls["knob-minus"].click();
    checkText("-: the note goes back to what a step does", text("knob-note"), "Each step retunes the demodulator at once.");
    sentNow();

    later(2000);
    stateK(1000);
    typeIn("li-tau", 0.2);
    later(100);
    pageEls["knob-digits"].dispatch("click", {target: digitAt(0)});
    pageEls["knob-plus"].click();
    checkText("another change of the form waiting: nothing sent", said(lastSent()), "nothing");
    check("  the field marked as edited (1 = yes)", pageEls["li-freq"].dataset.edited ? 1 : 0, 1, 0);
    checkText("  the panel says Set applies it", text("li-pending"), "not applied: press Set demodulator");
    checkText("  and so does the dialog", text("knob-note"), "Not applied: press Set demodulator.");
    chooseIn("li-ref", "pll");
    check("a PLL reference: the knob's button disabled with the field (1 = disabled)",
          pageEls["li-freq-knob"].disabled ? 1 : 0, 1, 0);
    chooseIn("li-ref", "oscillator");

    later(2000);
    pageEls["li-f-freq-knob"].click();
    checkText("the fast demodulator's button: the dialog's title", text("knob-title"), "Fast demodulator 1: frequency");
    checkText("  the hertz digit chosen again for another field", text("knob-step"), "Step 1 Hz");
    pageEls["knob-plus"].click();
    checkText("  +: fast_retune sent at once", said(lastSent()), "lockin fast_retune 0 1001");

    pageEls["li-pf-knob"].click();
    checkText("the PLL's start frequency: the dialog says Start PLL applies it", text("knob-note"),
              "Not applied: press Start PLL (0 Hz: the PLL finds the frequency).");
    later(100);
    pageEls["knob-plus"].click();
    checkText("  +: nothing sent", said(lastSent()), "nothing");
    checkText("  the field", pageEls["li-pf"].value, "1001.000");
    checkText("  the PLL panel says Start PLL applies it", text("li-p-pending"), "not applied: press Start PLL");
    // the phase offsets (the user's request: the same knob as the frequencies; Section 16.9)
    later(2000);
    page("for (const f of Object.values(FORMS)) for (const id of f.fields) delete $(id).dataset.edited; 0");
    stateK(1000);
    sentNow();
    const saidP = m => (m ? `${m.type} ${m.action} ${m.index} ${m.phase_deg}` : "nothing");
    pageEls["li-phase-knob"].click();
    checkText("the phase knob: the dialog's title", text("knob-title"), "Demodulator 1: phase offset");
    checkText("  -180 to 180 degrees: a sign and three digits above the point, three below", text("knob-digits"),
              " 000.000");
    checkText("  the degree digit chosen first, written as 1°", text("knob-step"), "Step 1°");
    checkText("  a running demodulator set here: a step turns its phase at once", text("knob-note"),
              "Each step turns the demodulator's phase at once.");
    pageEls["knob-plus"].click();
    checkText("+: the field", pageEls["li-phase"].value, "1.000");
    checkText("+: phase sent at once", saidP(lastSent()), "lockin phase 0 1");
    check("+: the field not marked as edited (1 = marked)", pageEls["li-phase"].dataset.edited ? 1 : 0, 0, 0);
    pageEls["knob-digits"].dispatch("click", {target: digitAt(2)});
    later(100);
    pageEls["knob-plus"].click();
    later(100);
    pageEls["knob-plus"].click();
    fireTimers();
    checkText("the 100° digit up twice from 1°: 201° goes round to -159°", pageEls["li-phase"].value, "-159.000");
    checkText("  and that is sent", saidP(lastSent()), "lockin phase 0 -159");
    checkText("  no bound is reported: a phase has none", text("knob-note"),
              "Each step turns the demodulator's phase at once.");
    later(100);
    pageEls["knob-minus"].click();
    checkText("the 100° digit down from -159°: -259° goes round to 101°", pageEls["li-phase"].value, "101.000");
    checkText("  and that is sent", saidP(lastSent()), "lockin phase 0 101");
    later(2000);
    typeIn("li-tau", 0.3);
    later(100);
    pageEls["knob-plus"].click();
    checkText("another change of the form waiting: nothing sent", saidP(lastSent()), "nothing");
    check("  the field marked as edited (1 = yes)", pageEls["li-phase"].dataset.edited ? 1 : 0, 1, 0);
    checkText("  the dialog says Set applies it", text("knob-note"), "Not applied: press Set demodulator.");
    later(2000);
    pageEls["li-f-phase-knob"].click();
    checkText("the fast demodulator's phase knob: the dialog's title", text("knob-title"),
              "Fast demodulator 1: phase offset");
    pageEls["knob-plus"].click();
    checkText("  +: fast_phase sent at once", saidP(lastSent()), "lockin fast_phase 0 1");
    pageEls["knob-close"].click();
    check("Close shuts the dialog (1 = open)", dlg.open ? 1 : 0, 0, 0);
}

// ---- the readout table's values kept to their columns (interfaces.md, Section 9.4) --------------------------------
// The columns' room less their space: R in dB and the phase 8 characters, the reference 10, the ENBW 9.
console.log("the readout values kept to their columns");
for (const [v, dec, max, want] of [[-28.63, 2, 8, "-28.63"], [148.9, 2, 8, "148.90"], [-1234.567, 2, 8, "-1234.57"],
                                   [1020, 4, 10, "1020.0000"], [192000.12345, 4, 10, "192000.123"],
                                   [0.781, 4, 9, "0.7810"], [12345.6789, 4, 9, "12345.679"],
                                   [123456789012, 4, 10, "1.2346e+11"], [-Infinity, 2, 8, "-inf"], [null, 2, 8, "-"]]) {
    const got = page(`lockinFit(${v}, ${dec}, ${max})[0]`);
    checkText(`lockinFit(${v}, ${dec}, ${max})`, got, want);
}
check("and the tooltip holds the value to ten significant figures (192000.1235)", Number(page("lockinFit(192000.12345, 4, 10)[1]")),
      192000.1235, 0);

console.log("history in a background tab and reduced strip paths");
page("holding = false; histClear(); document.hidden = true");
pageSent.length = 0;
pageSandbox.document.visibilitychange();
const frameBuf = new ArrayBuffer(32 + 8 * 8);
const header = new DataView(frameBuf);
header.setUint32(0, 4, true);
header.setUint32(4, 2, true);
header.setUint32(8, 8, true);
header.setFloat64(24, 0.01, true);
new Float32Array(frameBuf, 32).set([1, -8, 7, 2, NaN, -1, 2, 0]);
page("ws").onmessage({data: frameBuf});
pageSandbox.document.hidden = false;
pageSandbox.document.visibilitychange();
check("the hidden page kept all eight frames", page("chart.n"), 8, 0);
check("switching tabs did not unsubscribe the lock-in", pageSent.filter(m => m.lockin === false).length, 0, 0);
const reduced = page("stripReduce([[0, x => x]], 0, chart.n, 0, 1, 1, false)");
check("one column retains the minimum", reduced.lo, -8, 0);
check("one column retains the maximum", reduced.hi, 7, 0);
check("a missing value splits the path in two",
      page("stripPts.slice(0, " + reduced.starts[1] * 3 + ").filter((v, i) => i % 3 === 2 && v === 1).length"), 2, 0);
// A missing X must not hide a valid Y. Compare the combined reduction with
// independent lines, including a phase wrap and a missed frame across ring wrap.
check("shared columns retain each line's own breaks and extrema", page(`(() => {
    const save = {...chart};
    try {
        Object.assign(chart, {n: 6, cap: 6, head: 3, ch: 2,
            t: [4, 5, 6, 0, 1, 2], d: [1, 1, 1, 1, 1, 1],
            v: [4, 170, 5, -170, 6, 50, 1, 5, NaN, 20, 3, 1]});
        const one = [0, x => x], two = [0, (x, y) => y];
        const paths = lines => {
            const r = stripReduce(lines, 1, 6, 1, 6, 2, true);
            return Array.from(stripPts.slice(0, r.starts[lines.length] * 3));
        };
        return JSON.stringify(paths([one, two])) === JSON.stringify([...paths([one]), ...paths([two])]) ? 1 : 0;
    } finally { Object.assign(chart, save); }
})()`), 1, 0);
check("a missing value cannot poison the X-Y scale",
      page("xyExtent([0], [unitsIdentity('FS', 'dBFS', dbOf)], 0, chart.n)"), 8, 0);

// ---- the PLL lines and the Show tickboxes (framework_plan.md, Section 92) ------------------------------------------
console.log("the PLL lines and the Show tickboxes");
{
    // a canvas context that keeps the texts written and the points of each path
    const rec = {texts: [], pts: []};
    pageSandbox.__pllCtx = new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "fillText") return s => rec.texts.push(String(s));
            if (k === "moveTo" || k === "lineTo") return (x, y) => rec.pts.push([x, y]);
            if (k === "measureText") return s => ({width: 7 * String(s).length});
            return () => {};
        },
        set(t, k, v) { t[k] = v; return true; },
    });
    const n = 40, f = k => 12000.0001234 + 1e-3 * k;
    const fr = page(`(() => {
        const ch = 24, n = ${n}, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
        dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
        dv.setFloat64(16, 200, true); dv.setFloat64(24, 0.01, true);
        const d = new Float32Array(buf, 32, ch * n).fill(NaN);
        const sums = [];
        for (let k = 0; k < n; k++) {
            const fk = 12000.0001234 + 1e-3 * k, hi = Math.fround(fk);
            d[k] = 4e-5;                              // X of demodulator 1
            d[n + k] = 0;                             // its Y
            d[16 * n + k] = hi;                       // PLL 1: the frequency's two parts, the lock, the phase error
            d[17 * n + k] = Math.fround(fk - hi);
            d[18 * n + k] = 1;
            d[19 * n + k] = 0.002;
            sums.push(hi + Math.fround(fk - hi));
        }
        holding = false; stripAuto = null; stripZoom.reset("x"); stripZoom.reset("y");
        snap = Object.assign({}, snap || {}, {demods: Array.from({length: 8}, (_, j) => Object.assign({}, (snap && snap.demods && snap.demods[j]) || {}, {enabled: j === 0})),
                                              plls: [{enabled: true, channel: 1}, {enabled: false}]});
        histClear(); addFrames(buf);
        return sums;
    })()`);
    pageEls["li-quantity"].value = "pllf";
    page("stripPts.fill(NaN); strip.ctx = strip.mctx = strip.actx = __pllCtx; drawStrip()");  // only this draw's points are finite
    check(`PLL frequency: the legend says PLL 1 (${rec.texts.filter(t => t.startsWith("PLL")).join(", ")}; 1 = yes)`,
          rec.texts.includes("PLL 1") ? 1 : 0, 1, 0);
    const vals = page("Array.from(stripPts.slice(0, 3 * 400)).filter((v, i) => i % 3 === 1)").filter(Number.isFinite);
    const want = fr.slice(fr.length - vals.length);
    let worst = 0;
    for (const v of vals) worst = Math.max(worst, Math.min(...fr.map(x => Math.abs(x - v))));
    check(`PLL frequency: every point drawn is a frame's f_hi + f_lo (${vals.length} points; largest distance, Hz)`,
          vals.length >= 2 ? worst : 1, 0, 1e-9);
    check("  and the points span the drift of 39 mHz over the 40 frames (Hz)", Math.max(...vals) - Math.min(...vals),
          fr[fr.length - 1] - fr[0], 1e-6);
    check("  one 32-bit float alone would read 12000 Hz exactly; the line's first point differs from it (1 = yes)",
          Math.abs(Math.min(...vals) - 12000) > 1e-5 ? 1 : 0, 1, 0);
    // the axis's unit: the strip chart's frame writes it through Plot.frame, which this stand-in context records
    check("PLL frequency: no demodulator's legend on the chart (1 = none)", rec.texts.some(t => /^R \d/.test(t)) ? 0 : 1, 1, 0);
    // PLL 1 unticked: the plot says so
    pageEls["li-show-p1"].checked = false;
    rec.texts.length = 0;
    page("strip.ctx = strip.mctx = strip.actx = __pllCtx; drawStrip()");
    check(`PLL 1 unticked: the plot says "no PLL ticked in PLLs shown" (${rec.texts.slice(0, 3).join(" | ")}; 1 = yes)`,
          rec.texts.some(t => t.includes("no PLL ticked in PLLs shown")) ? 1 : 0, 1, 0);
    pageEls["li-show-p1"].checked = true;
    // the phase error: one line, its values 0.002 rad
    pageEls["li-quantity"].value = "pllerr";
    page("stripPts.fill(NaN); strip.ctx = strip.mctx = strip.actx = __pllCtx; stripAuto = null; drawStrip()");
    const errs = page("Array.from(stripPts.slice(0, 3 * 400)).filter((v, i) => i % 3 === 1)").filter(Number.isFinite);
    check("PLL phase error: the points are the frames' 0.002 rad (largest distance)",
          errs.length ? Math.max(...errs.map(v => Math.abs(v - Math.fround(0.002)))) : 1, 0, 1e-12);
    // the demodulators' tickboxes: shownDemods follows them, and the X-Y plot draws from it
    check("Show: demodulator 1 ticked, on: shown (1 = yes)", page("shownDemods().join()") === "0" ? 1 : 0, 1, 0);
    pageEls["li-show-d1"].checked = false;
    check("Show: demodulator 1 unticked: none shown (1 = none)", page("shownDemods().length") === 0 ? 1 : 0, 1, 0);
    pageEls["li-quantity"].value = "r";
    rec.texts.length = 0;
    page("strip.ctx = strip.mctx = strip.actx = __pllCtx; drawStrip()");
    check("  and the strip chart says \"no demodulator ticked in Demodulators shown\" (1 = yes)",
          rec.texts.some(t => t.includes("no demodulator ticked in Demodulators shown")) ? 1 : 0, 1, 0);
    pageEls["li-show-d1"].checked = true;
    void want;
}

console.log("the Zoom spectrum link (plan Section 99.17)");
{
    const html = fs.readFileSync(path.join(WEB, "lockin.html"), "utf8");
    check("a link to /zoom in the window scm-zoom, not a button (1 = yes)",
          /<a id="li-zoom" href="\/zoom\?demod=0" target="scm-zoom"/.test(html) ? 1 : 0, 1, 0);
    const z = pageEls["li-zoom"];
    pageEls["li-demod"].value = "3";
    pageEls["li-demod"].dispatch("change");
    check(`its address follows the demodulator selected ("${z.getAttribute("href")}") (1 = /zoom?demod=3)`,
          z.getAttribute("href") === "/zoom?demod=3" ? 1 : 0, 1, 0);
    const n0 = zoomOpened.length;
    let prevented = false;
    z.dispatch("click", {button: 0, preventDefault() { prevented = true; }});
    const o = zoomOpened[zoomOpened.length - 1];
    check("a plain click opens the window of 1200 by 820 pixels named scm-zoom with demodulator 4 (1 = yes)",
          zoomOpened.length === n0 + 1 && o.url === "/zoom?demod=3" && o.name === "scm-zoom" &&
          o.features === "popup,width=1200,height=820" && prevented ? 1 : 0, 1, 0);
    z.dispatch("click", {button: 0, ctrlKey: true, preventDefault() { prevented = false; }});
    check("Ctrl and a click leaves the link to the browser (1 = no pop-up)", zoomOpened.length === n0 + 1 ? 1 : 0, 1, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
