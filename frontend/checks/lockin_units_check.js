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
// before they send, then clear "not applied: press Set", and name a field left empty instead of sending a default;
// and the lines and tables that hold still (ui_audit.md): the note's place (LCK-5), the rows kept with "-" while no data
// come (LCK-7), the points' count in the Save CSV link's title (LCK-9), the states of the controller, the fast
// demodulators and the PLLs apart from their numbers (LCK-11 to LCK-13), the statistics' heading (LCK-15), the output
// rate (LCK-23) and the history line written only when it changes (LCK-34).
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
        setAttribute() {}, getAttribute: () => null, removeAttribute() {}, hasAttribute: () => false,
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
const pageSandbox = {
    console,
    window: {devicePixelRatio: 1},
    location: {host: "127.0.0.1:8765", pathname: "/lockin"},
    localStorage: {getItem: k => (k in pageStore ? pageStore[k] : null), setItem: (k, v) => { pageStore[k] = String(v); }},
    document: {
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
for (const f of ["units.js", "replies.js", "lockin.js"])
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
checkText("Auto: the box", yBox("auto", "xy"), "Auto");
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
const NOT_APPLIED = "not applied: press Set";
const forms = [
    {name: "fast demodulator", set: "li-f-set", pending: "li-f-pending", msg: "li-f-msg", field: "li-f-tau", good: 0.01,
     action: "fast_set"},
    {name: "controller", set: "li-c-set", pending: "li-c-pending", msg: "li-c-msg", field: "li-c-kp", good: 0.5,
     action: "ctl_set"},
    {name: "PLL", set: "li-pset", pending: "li-p-pending", msg: "li-p-msg", field: "li-pbw", good: 20, action: "pll_set"},
];
for (const f of forms) {
    typeIn(f.field, "");
    checkText(`${f.name}: an edited field says so`, text(f.pending), NOT_APPLIED);
    sentNow();
    pageEls[f.set].click();
    checkText(`${f.name}, a field left empty: the button sends nothing (no default in its place)`, sentText(sentNow()),
              "nothing");
    checkText(`${f.name}, a field left empty: the note stays, nothing was applied`, text(f.pending), NOT_APPLIED);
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
const styleCss = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
const pendTag = /<p id="li-pending" class="([^"]*)"/.exec(pageHtml);
check("LCK-5: the demodulator's note has a reserved line of its own, not a place in the full button row (1 = yes)",
      pendTag && /\bmsg-line\b/.test(pendTag[1]) && !/<span id="li-pending"/.test(pageHtml) ? 1 : 0, 1, 0);
check("LCK-5: the other panels' notes take the rest of their rows and never wrap them (flex: 1 1 0; 1 = yes)",
      /#li-p-pending, #li-f-pending, #li-c-pending \{ flex: 1 1 0; min-width: 0;/.test(styleCss) ? 1 : 0, 1, 0);
typeIn("li-tau", 0.3);
checkText("LCK-5: the note's full text is its title", pageEls["li-pending"].title, NOT_APPLIED);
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
      /over the last 30 s, the strip chart's time span, or since Clear or a Set/.test(text("li-stats-unit-help")) ? 1 : 0,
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
      pageEls["li-strip-csv"].title.endsWith("with the settings. The strip chart holds 50 points.") ? 1 : 0, 1, 0);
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

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
