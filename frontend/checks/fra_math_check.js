// Checks of the frequency-response page's calculations (web/fra_math.js) on responses whose group delay and loop
// margins are known exactly or found here by bisection on the formula: an integrator with a pure delay, the same loop
// read as an injection ratio, a first-order low-pass, and an integrator with a weakly damped resonance whose magnitude
// crosses 0 dB three times. Then the gain and the level sweep's axes in physical units (interfaces.md, Section 22.6;
// plan, Eqs. 76, 79 and 82), through the shared units.js run as the page runs it, against references found by another
// route, through the volts and pascals of a played and a read sine. Each check prints its value, the reference, the
// error and the tolerance. No browser.
//
//     node frontend/checks/fra_math_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear, fraGainScale, levelAxisOffsets,
       gateErrorSpans} = require(path.join(__dirname, "..", "web", "fra_math.js"));

const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}
const logGrid = (f1, f2, perDecade) => {
    const n = Math.round(Math.log10(f2 / f1) * perDecade);
    return Array.from({length: n + 1}, (_, i) => f1 * 10 ** (i / perDecade));
};
const deg = rad => rad * 180 / Math.PI;

console.log("1. An integrator with a pure delay, T = (wc/s) exp(-s tau): fc = 1 kHz, tau = 125 us, 50 points a decade" +
    " from 10 Hz to 40 kHz, where the phase moves by less than 180 degrees between points");
{
    const fc = 1000, tau = 125e-6;
    const f = logGrid(10, 4e4, 50);
    const mag = f.map(x => 20 * Math.log10(fc / x));
    const phase = f.map(x => -90 - 360 * x * tau);  // unwrapped
    const m = loopMargins(f, mag, phase, -180);
    check("gain crossovers found", m.gainCrossings.length, 1, 0);
    check("gain crossover (Hz)", m.phase.freq, fc, 1e-6);
    // the phase is linear in f, interpolated against log f: the error is at most about 360 f tau (ln r)^2 / 8
    const r = Math.log(10) / 50;
    check("phase margin (deg), exactly 90 - 360 fc tau = 45", m.phase.margin, 45, 360 * fc * tau * r * r / 8 + 1e-9);
    // phase crossovers where -90 - 360 f tau = -180 - 360 k: f = (k + 1/4) / tau = 2, 10, 18, 26 and 34 kHz below 40
    check("phase crossovers found (2, 10, 18, 26, 34 kHz)", m.phaseCrossings.length, 5, 0);
    // there the phase error bound is 360 f tau (ln r)^2 / 8 at f = 2 kHz, and the slope 360 tau degrees per hertz
    const dfc = 360 * 2000 * tau * r * r / 8 / (360 * tau);
    check("least gain margin at the first phase crossover (Hz), 1/(4 tau) = 2 kHz", m.gain.freq, 2000, dfc);
    check("least gain margin (dB), 20 log10(2) = 6.0206", m.gain.margin, 20 * Math.log10(2),
        20 * Math.log10(1 + dfc / 2000));
    const w = loopMargins(f, mag, phase.map(wrap180), -180);
    check("the same from the phase wrapped to +-180: phase margin (deg)", w.phase.margin, m.phase.margin, 1e-9);
    check("the same from the phase wrapped to +-180: gain margin (dB)", w.gain.margin, m.gain.margin, 1e-9);
    const inv = loopMargins(f, mag, phase.map(p => wrap180(p + 180)), 0);
    check("as an injection ratio, H = -T, critical 0 deg: phase margin (deg)", inv.phase.margin, m.phase.margin, 1e-9);
    check("as an injection ratio, H = -T, critical 0 deg: gain margin (dB)", inv.gain.margin, m.gain.margin, 1e-9);
    const tg = groupDelay(f, phase.map(wrap180));
    const worst = Math.max(...tg.map(v => Math.abs(v - tau)));
    check("group delay at every point (largest error, s), exactly tau", worst, 0, 1e-12);
}

console.log("4b. Turns between points (fra_impulse_review.md, finding 2): a delay of 10 ms at the last two points of the" +
    " reduced grid from 20 Hz to 20 kHz, bins 13601 and 13653 of a 32768-point FFT at 48 kHz, 76.17 Hz apart");
{
    const df = 48000 / 32768, tau = 0.010;
    const f = [13601 * df, 13653 * df];
    const phase = f.map(x => -360 * x * tau);  // continuous, as the gateway unwraps it
    const cont = groupDelay(f, phase, true);
    check("the continuous phase: the delay at the last point (s), exactly 10 ms", cont[1], tau, 1e-12);
    const wrapped = groupDelay(f, phase);
    check("the wrapped differences lose a turn there (s), -85.78 / (360 x 76.17) = -3.128 ms, as the review computes",
        wrapped[1], -85.78125 / (360 * 76.171875), 1e-9);
    const gap = groupDelay([f[0], (f[0] + f[1]) / 2, f[1]], [phase[0], null, phase[1]], true);
    check("a missing point breaks the segment: no delay at the points beside it (1 = none)",
        gap[0] === null && gap[2] === null ? 1 : 0, 1, 0);
    // margins: from 1 to 3 kHz the gain falls from +5 to -5 dB and the phase from -170 to -620 degrees, passing -180 and
    // -540: two phase crossovers, where the shortest arc (a step of -90 degrees) sees one
    const ff = [1000, 3000], mag = [5, -5], ph = [-170, -620];
    check("margins on the continuous phase: both phase crossovers (-180 and -540 degrees)",
        loopMargins(ff, mag, ph, -180, true).phaseCrossings.length, 2, 0);
    check("margins on the shortest arc: one, as before", loopMargins(ff, mag, ph, -180).phaseCrossings.length, 1, 0);
}

console.log("2. A first-order low-pass at 1 kHz: tau_g = (1 / (2 pi fp)) / (1 + (f / fp)^2), 100 points a decade");
{
    const fp = 1000;
    const f = logGrid(10, 1e5, 100);
    const phase = f.map(x => -deg(Math.atan(x / fp)));
    const tg = groupDelay(f, phase);
    let worst = 0;
    for (let i = 1; i + 1 < f.length; ++i) {
        const ref = 1 / (2 * Math.PI * fp) / (1 + (f[i] / fp) ** 2);
        worst = Math.max(worst, Math.abs(tg[i] / ref - 1));
    }
    // a central difference over a step of ln r either side errs by about (ln r)^2 / 6 times the third derivative's
    // share; for this response it stays below (ln r)^2 = 5.3e-4
    check("largest relative error of the central differences", worst, 0, (Math.log(10) / 100) ** 2);
    check("no margin: no gain crossover in a response below 0 dB", loopMargins(f, f.map(x =>
        -10 * Math.log10(1 + (x / fp) ** 2)), phase, -180).gainCrossings.length, 0, 0);
}

console.log("3. An integrator and a resonance, T = (wc/s) / (1 + 2 z s/wn + s^2/wn^2): fc = 100 Hz, fn = 1 kHz, z = 0.04");
{
    const fc = 100, fn = 1000, z = 0.04;
    const H = x => {  // magnitude (linear) and phase (deg, continuous) of T at f = x
        const u = x / fn;
        const re = 1 - u * u, im = 2 * z * u;
        return {mag: (fc / x) / Math.hypot(re, im), phase: -90 - deg(Math.atan2(im, re))};
    };
    const bisect = (g, a, b) => {
        let ga = g(a);
        for (let k = 0; k < 200; ++k) {
            const c = 0.5 * (a + b), gc = g(c);
            if ((gc > 0) === (ga > 0)) { a = c; ga = gc; } else b = c;
        }
        return 0.5 * (a + b);
    };
    const g = x => Math.log(H(x).mag);
    const roots = [bisect(g, 50, 200), bisect(g, 800, 1000), bisect(g, 1000, 1200)];
    const f = logGrid(10, 1e4, 1000);
    const m = loopMargins(f, f.map(x => 20 * Math.log10(H(x).mag)), f.map(x => H(x).phase), -180);
    check("gain crossovers found", m.gainCrossings.length, 3, 0);
    for (const [k, root] of roots.entries()) {
        const c = m.gainCrossings[k] ?? {freq: NaN, margin: NaN};
        check(`crossover ${k + 1} (Hz)`, c.freq, root, 1e-3 * root);
        check(`crossover ${k + 1}: phase margin (deg)`, c.margin, wrap180(H(root).phase + 180), 0.05);
    }
    check("least phase margin, at the crossover above the resonance (deg)", m.phase.margin,
        wrap180(H(roots[2]).phase + 180), 0.05);
    check("one phase crossover, at the resonance (Hz)", m.phaseCrossings.length === 1 ? m.gain.freq : NaN, fn, 0.1);
    check("gain margin there (dB), -20 log10(fc / (2 z fn)) = -1.94", m.gain.margin,
        -20 * Math.log10(fc / (2 * z * fn)), 0.01);
}

console.log("4. The fractional-octave mean of linear values");
{
    const f = logGrid(10, 1e5, 50);
    const flat = smoothFractionalOctaveLinear(f, f.map(() => 3.5), 3);
    check("a constant stays constant (largest error)", Math.max(...flat.map(v => Math.abs(v - 3.5))), 0, 1e-12);
    const ramp = f.map(x => Math.log2(x));
    const s = smoothFractionalOctaveLinear(f, ramp, 3);
    let worst = 0;
    for (let i = 0; i < f.length; ++i)  // away from the ends by more than half a band (1/6 octave)
        if (f[i] > 10 * 2 ** (1 / 6) && f[i] < 1e5 / 2 ** (1 / 6)) worst = Math.max(worst, Math.abs(s[i] - ramp[i]));
    check("a ramp in log f is kept inside the band (largest error)", worst, 0, 1e-9);
    const gaps = smoothFractionalOctaveLinear(f, ramp.map((v, i) => (i % 7 === 3 ? null : v)), 3);
    check("missing points stay missing", gaps.filter(v => v === null).length, ramp.filter((_, i) => i % 7 === 3).length, 0);
}

// The shared units.js, as the page loads it: its CalUnits object, fed a state message's calibration. Its conversions
// take the unit system as an argument, so no page or stored choice is needed here.
const CalUnits = vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "units.js"), "utf8") +
    "\n;CalUnits;", vm.createContext({}));
CalUnits.update({calibration: {
    name: "check", volume_ok: true, volume_message: "",
    outputs: [{channel: 0, k_v_per_fs: 1.6}, {channel: 1, k_v_per_fs: 1.6}, {channel: 2, k_v_per_fs: 0.8},
              {channel: 3, k_v_per_fs: 1.0}],
    inputs: [{channel: 0, k_v_per_fs: 2.5, fs_spl_db: null}, {channel: 1, k_v_per_fs: 2.0, fs_spl_db: 120},
             {channel: 2, k_v_per_fs: null, fs_spl_db: null}],
}});
const P0 = 20e-6;  // Pa, 0 dB SPL
const dB = x => 20 * Math.log10(x);
function same(name, value, reference) {  // a unit or a text: equal or not
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value "${value}", reference "${reference}", error ` +
        `${ok ? 0 : "differs"}, tolerance exact`);
}

console.log("5. The gain in physical units, plan Eq. (82): outputs K = 1.6, 1.6, 0.8 and 1.0 V/FS; inputs K = 2.5 and" +
    " 2.0 V/FS, input 2 with L_FS = 120 dB SPL, input 3 with neither");
{
    // a sine of peak a = 0.5 FS on output 1, read at the response input with H_FS = 0.8: the volts at each connector
    const a = 0.5, h = 0.8, kOut = 1.6, kIn = 2.5, kIn2 = 2.0;
    const vOut = kOut * a / Math.SQRT2, vIn = kIn * h * a / Math.SQRT2;  // V rms, Eq. (75)
    for (const sys of ["dbv", "dbu"]) {
        const g = fraGainScale(sys, {response: 0, reference: -1, output: 0, outputs: 1}, CalUnits.factor);
        check(`against the generator, ${sys}: |H| in V/V over |H_FS|, (V_in / V_out) / H_FS`, g.ratio, vIn / vOut / h,
            1e-12);
        check(`against the generator, ${sys}: the dB added, 20 log10(2.5 / 1.6) = 3.876`, g.db, dB(vIn / vOut / h),
            1e-12);
        same(`against the generator, ${sys}: unit`, g.dbUnit, "dB re 1 V/V");
    }
    {
        // two inputs read y_ref and y_resp = h y_ref FS rms of the same tone: H_V = (K_resp y_resp) / (K_ref y_ref)
        const yRef = 0.3, yResp = h * yRef;
        const g = fraGainScale("dbv", {response: 1, reference: 0, output: 2, outputs: 4}, CalUnits.factor);
        check("with a reference input: |H| in V/V over |H_FS|, (V_resp / V_ref) / H_FS = 2.0 / 2.5, the output's K" +
            " unused", g.ratio, (kIn2 * yResp) / (kIn * yRef) / h, 1e-12);
        same("with a reference input: unit", g.unit, "V/V");
    }
    {
        const g = fraGainScale("dbu", {response: 2, reference: -1, output: 0, outputs: 1}, CalUnits.factor);
        check("a response input without K: the gain stays in full scale, factor", g.ratio, 1, 0);
        same("a response input without K: unit", g.dbUnit, "dB re FS/FS");
        same("a response input without K: what is missing", g.missing.join("; "), "input 3 has no K");
        const o = fraGainScale("dbv", {response: 0, reference: -1, output: 5, outputs: 32}, CalUnits.factor);
        check("an output without K: factor", o.ratio, 1, 0);
        same("an output without K: what is missing", o.missing.join("; "), "output 6 has no K");
        const r = fraGainScale("dbv", {response: 0, reference: 2, output: 0, outputs: 1}, CalUnits.factor);
        same("a reference input without K: unit", r.unit + "; " + r.missing.join("; "), "FS/FS; input 3 has no K");
    }
    {
        // Pa/V: the same full-scale sine of peak 1 on output 1 is K_out / sqrt(2) V rms (Eq. 75); read with H_FS = 1 on
        // input 2 it is a sine of peak 1 FS, 0 dBFS, so L_FS dB SPL (Eq. 79), p0 10^(L_FS / 20) Pa rms
        const lfs = 120;
        const pRms = P0 * 10 ** (lfs / 20), vRms = kOut / Math.SQRT2;
        const g = fraGainScale("spl", {response: 1, reference: -1, output: 0, outputs: 1}, CalUnits.factor);
        check("sound pressure against the generator: Pa/V, p_rms / V_rms = 17.678", g.ratio, pRms / vRms, 1e-9);
        check("sound pressure against the generator: dB re 1 Pa/V, as (dB SPL - 93.98 dB) - dBV = 24.95", g.db,
            (lfs + dB(P0)) - dB(vRms), 1e-9);
        same("sound pressure against the generator: unit", g.dbUnit, "dB re 1 Pa/V");
        // with a reference input reading the drive voltage, y_ref = 0.3 FS rms, K_ref y_ref V; the response input reads
        // the same y_ref FS rms (H_FS = 1), a sine of peak sqrt(2) y_ref, so 20 log10(sqrt(2) y_ref) + L_FS dB SPL
        const r = fraGainScale("spl", {response: 1, reference: 0, output: 0, outputs: 1}, CalUnits.factor);
        const yRef = 0.3, pResp = P0 * 10 ** ((dB(Math.SQRT2 * yRef) + lfs) / 20);
        check("sound pressure with a reference input: Pa/V over the reference input's K, p / (K_ref y_ref)", r.ratio,
            pResp / (kIn * yRef), 1e-9);
        const n = fraGainScale("spl", {response: 0, reference: -1, output: 0, outputs: 1}, CalUnits.factor);
        same("sound pressure on an input without L_FS: unit and what is missing", n.unit + "; " + n.missing.join("; "),
            "FS/FS; input 1 has no L_FS");
    }
    {
        const n = fraGainScale("dbv", {response: 0, reference: -1, output: 0, outputs: 1, normalized: true},
            CalUnits.factor);
        check("a gain normalized at 1 kHz: the factors cancel", n.ratio, 1, 0);
        same("a gain normalized at 1 kHz: unit", n.dbUnit, "dB");
        const f = fraGainScale("fs", {response: 0, reference: -1, output: 0, outputs: 1}, CalUnits.factor);
        same("full scale, the default: the page's own labels", f.dbUnit + "|" + f.unit + "|" + f.ratio, "dB||1");
    }
    {
        const g = fraGainScale("dbv", {response: 0, reference: -1, output: 0, outputs: 0b111}, CalUnits.factor);
        check("outputs 1 to 3 played: the gain uses output 1's K", g.ratio, kIn / kOut, 1e-12);
        same("outputs 1 to 3 played: the outputs whose K differs (from 0)", g.differing.join(","), "2");
    }
    {
        // the waveform an external trigger caught on one input, y FS: K_in y volts
        const g = fraGainScale("dbv", {response: 0, reference: -1, output: null}, CalUnits.factor);
        check("an external trigger's waveform on one input: V per FS, K_in", g.ratio, kIn, 1e-12);
        same("an external trigger's waveform on one input: unit", g.unit + "; " + g.dbUnit, "V; dB re 1 V");
    }
}

console.log("6. The level sweep's axes at the connectors, plan Eqs. (76) and (79)");
{
    const U0 = Math.sqrt(0.6);  // V rms, 0 dBu
    // a sine of peak a FS is 20 log10(a) dBFS and K a / sqrt(2) V rms (Eq. 75), so the offset is dBu minus dBFS
    const dbuOffset = k => dB(k * 0.37 / Math.SQRT2 / U0) - dB(0.37);
    const u = levelAxisOffsets("dbu", 0, 0, CalUnits.offset);
    check("generator axis in dBu, output 1, K = 1.6 V/FS (dB added)", u.output.db, dbuOffset(1.6), 1e-9);
    same("generator axis in dBu: unit", u.output.unit, "dBu");
    check("input axis in dBu, input 1, K = 2.5 V/FS (dB added)", u.input.db, dbuOffset(2.5), 1e-9);
    check("K = 1 V/FS: a full-scale sine is -0.792 dBu (plan, Section 29.2)",
        levelAxisOffsets("dbu", 3, null, CalUnits.offset).output.db, -0.792, 5e-4);
    check("K = 1 V/FS in dBV: a full-scale sine is -3.010 dBV (plan, Section 29.2)",
        levelAxisOffsets("dbv", 3, null, CalUnits.offset).output.db, -3.010, 5e-4);
    // a stimulus field set to -20 dBu on output 1 sends this minus the offset: the peak a = sqrt(2) V / K_out
    const sent = -20 - u.output.db;
    check("a level field at -20 dBu sends 20 log10(sqrt(2) 0.7746 V 10^(-20/20) / 1.6) dBFS", sent,
        dB(Math.SQRT2 * U0 * 10 ** (-20 / 20) / 1.6), 1e-9);
    check("the same through units.js's dbfsFromLevel", CalUnits.dbfsFromLevel(-20, 0, "output", "dbu"), sent, 1e-12);
    // one point of a sweep: generator -20 dBFS, input -16.124 dBFS, gain_db their difference
    const gen = -20, inp = -16.124, gainDb = inp - gen;
    const g = fraGainScale("dbu", {response: 0, reference: -1, output: 0, outputs: 1}, CalUnits.factor);
    check("the input's dBu minus the generator's dBu equals the gain in dB re 1 V/V", (inp + u.input.db) -
        (gen + u.output.db), gainDb + g.db, 1e-9);
    const s = levelAxisOffsets("spl", 0, 1, CalUnits.offset);
    same("sound pressure: the units of the axes, output and input", s.output.unit + "; " + s.input.unit, "dBV; dB SPL");
    check("sound pressure: input 2's axis adds L_FS (dB)", s.input.db, 120, 0);
    const p = fraGainScale("spl", {response: 1, reference: -1, output: 0, outputs: 1}, CalUnits.factor);
    check("sound pressure: (dB SPL - dBV) - 20 log10(1 Pa / 20 uPa) equals the gain in dB re 1 Pa/V",
        (inp + s.input.db) - (gen + s.output.db) + dB(P0), gainDb + p.db, 1e-9);
    const m = levelAxisOffsets("dbu", 5, 2, CalUnits.offset);
    same("channels without K stay in dBFS: units", m.output.unit + "; " + m.input.unit, "dBFS; dBFS");
    check("channels without K stay in dBFS: offsets", Math.abs(m.output.db) + Math.abs(m.input.db), 0, 0);
    const f = levelAxisOffsets("fs", 0, 0, CalUnits.offset);
    same("full scale, the default: units", f.output.unit + "; " + f.input.unit, "dBFS; dBFS");
}

console.log("9. The history's 1k Norm switch (framework_plan.md, Section 88): the value at 1 kHz measured or interpolated" +
    " against log f, normalizing, and a normalization undone");
{
    const {responseAt, normalizeRows, denormalizeRows} = require(path.join(__dirname, "..", "web", "fra_math.js"));
    // the FRA form's default grid, 100 Hz to 10 kHz in 20 points: 1 kHz falls between 885.9 Hz and 1128.8 Hz
    const f = Array.from({length: 20}, (_, k) => 10 ** (2 + 2 * k / 19));
    const cdb = h => 20 * Math.log10(Math.hypot(h[0], h[1])), cdeg = h => deg(Math.atan2(h[1], h[0]));
    const div = (a, b) => { const d = b[0] * b[0] + b[1] * b[1]; return [(a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d]; };
    const lp1 = x => div([1, 0], [1, x / 1000]);                     // 1 / (1 + j f/fc), fc = 1 kHz
    const res2 = (x, q, f0) => div([1, 0], [1 - (x / f0) ** 2, x / f0 / q]);  // 1 / (s^2 + s/Q + 1), s = j f/f0
    // [name, H(f), interpolated dB and degrees, the true ones at 1 kHz] for the four examples of the plan's Table 210,
    // the references computed with NumPy (scripts_archive/fra_norm/fra_norm_examples.py)
    const cases = [["first-order low-pass at 1 kHz", lp1, -3.042114, -45, -3.010300, -45],
                   ["second order, Q = 1, at 1 kHz", x => res2(x, 1, 1000), -0.249103, -90, 0, -90],
                   ["second order, Q = 5, at 1 kHz", x => res2(x, 5, 1000), 10.042115, -90, 13.979400, -90],
                   ["second order, Q = 5, at 3 kHz", x => res2(x, 5, 3000), 1.033559, -4.356031, 0.998690, -4.289153]];
    for (const [name, h, idb, ideg, tdb, tdeg] of cases) {
        const v = responseAt(f, f.map(x => cdb(h(x))), f.map(x => cdeg(h(x))), 1000);
        same(`${name}: interpolated`, v.kind, "interpolated");
        check(`${name}: the points used (Hz, 885.9 and 1128.8, summed)`, v.f1 + v.f2, 2014.704682, 1e-5);
        check(`${name}: the interpolated gain (dB)`, v.db, idb, 1e-5);
        check(`${name}: the interpolated phase (deg)`, v.deg, ideg, 1e-5);
        check(`${name}: the true gain at 1 kHz (dB), for the error`, cdb(h(1000)), tdb, 1e-5);
        check(`${name}: the true phase at 1 kHz (deg), for the error`, cdeg(h(1000)), tdeg, 1e-5);
    }
    const g = f.concat([1000]), lpdb = g.map(x => cdb(lp1(x))), lpdeg = g.map(x => cdeg(lp1(x)));
    const m = responseAt(g, lpdb, lpdeg, 1000);
    same("a measured 1 kHz point is used as it is", m.kind, "measured");
    check("  its gain (dB)", m.db, -3.0103, 1e-4);
    // a phase that crosses +-180 degrees between the two points steps the shorter way round (points 1.1 times either
    // side of 1 kHz, so that t = 1/2)
    const w = responseAt([1000 / 1.1, 1100], [0, 0], [170, -170], 1000);
    check("a phase across 180 degrees: interpolated between 170 and -170 (deg; 180 or -180)", Math.abs(w.deg), 180, 1e-6);
    const out = responseAt([2000, 5000, 20000], [0, 1, 2], [0, 0, 0], 1000);
    check("a run from 2 kHz to 20 kHz: no value at 1 kHz, its range given (Hz, lo + hi)", out.lo + out.hi, 22000, 0);
    check("  and nothing else (1 = no kind)", out.kind === undefined ? 1 : 0, 1, 0);
    check("no point with both a gain and a phase: null (1 = yes)", responseAt([1000], [null], [0], 1000) === null ? 1 : 0, 1, 0);
    // normalizing (plan Section 115): H1 reads 0 dB at 1 kHz and keeps its phase; H2's gain divided by its own gain at
    // 1 kHz; then undone
    const rows = [f, f.map(x => cdb(lp1(x))), f.map(x => cdeg(lp1(x))), f.map(x => cdb(lp1(x)) + 6),
                  f.map(x => cdeg(lp1(x)) + 30)];
    const un = f.map(x => cdeg(lp1(x)) - 360);  // an unwrapped phase of its own, on another branch
    const n = normalizeRows(rows, [[1, 2], [3, 4]], 1000, un);
    const n1 = responseAt(f, n.rows[1], n.rows[2], 1000), n2 = responseAt(f, n.rows[3], n.rows[4], 1000);
    check("normalized: H1 at 1 kHz, interpolated again (dB)", n1.db, 0, 1e-9);
    check("normalized: H1's phase at 1 kHz as measured, -45 degrees, the low-pass's at its corner (deg)",
          n1.deg, cdeg(lp1(1000)), 1e-9);
    check("normalized: the phase rows as measured (deg, the largest change of H1's and H2's)",
          Math.max(...[2, 4].flatMap(r => n.rows[r].map((x, k) => Math.abs(x - rows[r][k])))), 0, 0);
    check("normalized: the unwrapped phase kept as it is (deg, the largest change)",
          Math.max(...n.unwrapped.map((x, k) => Math.abs(x - un[k]))), 0, 0);
    check("normalized: H2 by its own gain at 1 kHz (dB)", n2.db, 0, 1e-9);
    check("normalized: the point at 885.9 Hz (dB), its gain less the value at 1 kHz",
          n.rows[1][9], cdb(lp1(f[9])) - (-3.042114), 1e-5);
    const d = denormalizeRows(n.rows, n.at.db, 0, undefined);  // the gateway's norm_deg for such a result: 0
    check("undone with the value divided by: H1 as before (dB, the largest error)",
          Math.max(...d.rows[1].map((x, k) => Math.abs(x - rows[1][k]))), 0, 1e-9);
    check("undone: H1's phase as before (deg, the largest error)",
          Math.max(...d.rows[2].map((x, k) => Math.abs(wrap180(x - rows[2][k])))), 0, 1e-9);
    check("a range without 1 kHz is not normalized (1 = a problem)",
          normalizeRows([[2000, 5000], [0, 1], [0, 0]], [[1, 2]], 1000).problem.lo, 2000, 0);
}

{
    // The frequencies a gate distorts (fra_impulse_review.md, finding 1, option D): points 1, 2, 4, 8, 16 and 32 Hz with
    // the gate's error passing 0.1 dB at 1 Hz, 1 degree at 16 Hz and missing at 32 Hz: two spans, from 1 Hz to
    // sqrt(1 x 2) Hz and from sqrt(8 x 16) Hz to 32 Hz, the last two points joined; none where all lie within.
    const f = [1, 2, 4, 8, 16, 32];
    const spans = gateErrorSpans(f, [0.2, 0.05, 0, -0.1, 0, 0], [0, 0, -1, 0.5, 1.5, null], 0.1, 1);
    check("gate error spans: two", spans.length, 2, 0);
    check("gate error spans: the first from 1 Hz (Hz)", spans.length === 2 ? spans[0][0] : -1, 1, 0);
    check("gate error spans: the first to sqrt(2) Hz (Hz)", spans.length === 2 ? spans[0][1] : -1, Math.SQRT2, 1e-12);
    check("gate error spans: the second from sqrt(128) Hz (Hz)", spans.length === 2 ? spans[1][0] : -1, Math.sqrt(128),
          1e-12);
    check("gate error spans: the second to 32 Hz (Hz)", spans.length === 2 ? spans[1][1] : -1, 32, 0);
    check("gate error spans: none where every point lies within", gateErrorSpans(f, f.map(() => 0.1), f.map(() => -1)).length,
          0, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
