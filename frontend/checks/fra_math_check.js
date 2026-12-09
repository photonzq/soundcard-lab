// Checks of the frequency-response page's calculations (web/fra_math.js) on responses whose group delay and loop
// margins are known exactly or found here by bisection on the formula: an integrator with a pure delay, the same loop
// read as an injection ratio, a first-order low-pass, and an integrator with a weakly damped resonance whose magnitude
// crosses 0 dB three times. Each check prints its value, the reference, the error and the tolerance. No browser.
//
//     node frontend/checks/fra_math_check.js
"use strict";
const path = require("path");
const {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear} = require(path.join(__dirname, "..", "web",
    "fra_math.js"));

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

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
