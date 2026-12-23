// Checks of the FRA page's curve fit in the page (web/fra_fit.js; framework_plan.md, Section 111.15): the forms of a
// table against the 35670A's own example and against the function they stand for, the frequency scale, the gain's
// correction when a root far above the band is deleted, the roots typed in, the synthesis, the warning for a resonance
// with too few points, the map's s-plane mode (web/polezero.js), the dialog's stand-in without a document, and a fit's
// band (framework_plan.md, Section 146.5): its words, the region from a view, the view around a band, an entry's band
// and a curve split at its band. Each check prints its value, the reference, the error and the tolerance. No browser.
//
//     node frontend/checks/fra_fit_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const FraFit = require(path.join(__dirname, "..", "web", "fra_fit.js"));
const M = FraFit.math;

const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, ` +
                `tolerance ${tolerance}`);
}
function checkText(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${JSON.stringify(value)}, reference ${JSON.stringify(reference)}`);
}
// H(s) of a table at a complex s, directly from Eq. 449 (no delay)
function H(t, s) {
    let n = {re: t.gain, im: 0}, d = {re: 1, im: 0};
    const mul = (a, b) => ({re: a.re * b.re - a.im * b.im, im: a.re * b.im + a.im * b.re});
    for (const z of M.expand(t.zeros)) n = mul(n, {re: s.re - z.re, im: s.im - z.im});
    for (const p of M.expand(t.poles)) d = mul(d, {re: s.re - p.re, im: s.im - p.im});
    const den = d.re * d.re + d.im * d.im;
    return {re: (n.re * d.re + n.im * d.im) / den, im: (n.im * d.re - n.re * d.im) / den};
}

console.log("1. The 35670A's example of the pole-residue form (OG p. 15-7): H(s) = 1e6 (s + 600) / ((s + 250)" +
    " (s + 500 - 2000j) (s + 500 + 2000j)); Eq. 461 at s = -250 gives 1e6 x 350 / (250^2 + 2000^2) = 86.154");
const ex = {gain: 1e6, delay: 0, zeros: [[-600, 0]], poles: [[-250, 0], [-500, 2000]]};
{
    const r = M.residues(ex, 1);
    check("the poles' terms (the real pole and the pair's upper member)", r.terms.length, 2, 0);
    const real = r.terms.find(x => x.pole.im === 0);
    check("the residue at -250, as the 35670A's table gives it (86.154)", real.residue.re,
        1e6 * 350 / (250 ** 2 + 2000 ** 2), 1e-9);
    check("  rounded to three decimals", Math.round(real.residue.re * 1000) / 1000, 86.154, 0);
    check("  its imaginary part", real.residue.im, 0, 1e-12);
    check("no polynomial part with fewer zeros than poles", r.poly.length, 0, 0);
    // the identity of Eq. 461: H(s) equals the sum of r_k / (s - p_k) over every pole, at points off the poles
    let worst = 0;
    for (const s of [{re: 0, im: 100}, {re: -30, im: 1700}, {re: 200, im: -50}]) {
        const h = H(ex, s);
        let sum = {re: 0, im: 0};
        for (const term of r.terms) {
            const conj = c => ({re: c.re, im: -c.im});
            for (const [p, res] of term.pole.im === 0 ? [[term.pole, term.residue]] :
                [[term.pole, term.residue], [conj(term.pole), conj(term.residue)]]) {
                const dr = s.re - p.re, di = s.im - p.im, den = dr * dr + di * di;
                sum = {re: sum.re + (res.re * dr + res.im * di) / den, im: sum.im + (res.im * dr - res.re * di) / den};
            }
        }
        worst = Math.max(worst, Math.hypot(sum.re - h.re, sum.im - h.im) / Math.hypot(h.re, h.im));
    }
    check("H(s) = the sum of the residues' terms at three points, largest relative difference", worst, 0, 1e-12);
}

console.log("2. The polynomial part when the zeros are as many as the poles or more, and the polynomial form");
{
    // H(s) = 3 (s + 1)(s + 2)(s + 5) / (s + 4): quotient 3 (s^2 + 4 s + 1) ... checked by the identity instead
    const t = {gain: 3, delay: 0, zeros: [[-1, 0], [-2, 0], [-5, 0]], poles: [[-4, 0]]};
    const r = M.residues(t, 1);
    check("the polynomial part has Z - P + 1 = 3 coefficients", r.poly.length, 3, 0);
    // residue at -4: 3 (-3)(-2)(1) = 18; quotient of 3 (s^3 + 8 s^2 + 17 s + 10) by (s + 4): 3 s^2 + 12 s + 3, remainder 18
    check("the residue at -4: 3 (-4 + 1)(-4 + 2)(-4 + 5) = 18", r.terms[0].residue.re, 18, 1e-12);
    check("c0 = 3", r.poly[0], 3, 1e-12);
    check("c1 = 12", r.poly[1], 12, 1e-12);
    check("c2 = 3", r.poly[2], 3, 1e-12);
    const p = M.polynomial(ex, 1);
    // (s + 250)(s^2 + 1000 s + 500^2 + 2000^2) = s^3 + 1250 s^2 + (4.25e6 + 2.5e5) s + 1.0625e9
    check("the denominator's b0 = 250 x 4.25e6", p.den[0], 1.0625e9, 1e-3);
    check("  b1 = 4.25e6 + 250 x 1000", p.den[1], 4.5e6, 1e-6);
    check("  b2 = 1250", p.den[2], 1250, 1e-9);
    check("  b3 = 1 (monic)", p.den[3], 1, 0);
    check("the numerator's a0 = 600", p.num[0], 600, 1e-12);
    check("the gain K = 1e6 with the scale 1", p.gain, 1e6, 0);
    const r2 = M.residues({gain: 1, delay: 0, zeros: [], poles: [[-10, 0], [-10, 0]]}, 1);
    check("two poles that coincide: the residues refused (1 = yes)", r2.repeated ? 1 : 0, 1, 0);
}

console.log("3. The frequency scale (Eq. 463): a pole at -1 Hz with the scale 1/(2 pi) = 0.159155 reads -6.28318, as the" +
    " 35670A shows a root in rad/s");
{
    const t = {gain: 1, delay: 0, zeros: [], poles: [[-1, 0]]};
    checkText("the root shown in the scaled unit", M.rootText(t.poles[0], 0.159155), "-6.28318");
    check("K' = K scale^(Z - P) = 0.159155^-1", M.scaledGain(t, 0.159155), 1 / 0.159155, 1e-12);
    // the response is the same in s' = s / scale with K' and the scaled roots
    const sc = 0.159155, f = 3;
    const sPrime = {re: 0, im: f / sc}, kp = M.scaledGain(t, sc);
    const hs = kp / Math.hypot(sPrime.re + 1 / sc, sPrime.im), h = 1 / Math.hypot(1, f);
    check("|H| at 3 Hz from the scaled table equals the table's", hs, h, 1e-12);
}

console.log("4. A root deleted far above the band corrects the gain (Eq. 464), so that the band keeps its response");
{
    const band = 1000, fIn = 200;  // the band's top and a frequency inside it
    const cases = [["a real pole at -1 MHz", {gain: 5, delay: 0, zeros: [], poles: [[-100, 0], [-1e6, 0]]}, "poles", 1],
                   ["a pair of poles at |p| = 2 MHz", {gain: 5, delay: 0, zeros: [], poles: [[-100, 0], [-1e6, 1.7e6]]},
                    "poles", 1],
                   ["a real zero at -1 MHz", {gain: 5, delay: 0, zeros: [[-1e6, 0]], poles: [[-100, 0]]}, "zeros", 0],
                   ["a pair of zeros at |z| = 2 MHz", {gain: 5, delay: 0, zeros: [[-1e6, 1.7e6]], poles: [[-100, 0]]},
                    "zeros", 0]];
    for (const [name, t, side, index] of cases) {
        const d = M.deleteRoot(t, side, index, band);
        const before = M.synth(t, [fIn]), after = M.synth(d.table, [fIn]);
        const rel = Math.hypot(after.re[0] - before.re[0], after.im[0] - before.im[0]) /
            Math.hypot(before.re[0], before.im[0]);
        // the rest of the factor is about |s| / |root| = 200 Hz / 1 MHz or so
        check(`${name}: the response at 200 Hz kept, relative difference`, rel, 0, 1e-3);
    }
    const inBand = M.deleteRoot({gain: 5, delay: 0, zeros: [], poles: [[-100, 0], [-500, 0]]}, "poles", 1, band);
    check("a pole inside the band: no correction (factor 1)", inBand.factor, 1, 0);
    const marked = {gain: 5, delay: 0, zeros: [], poles: [[-100, 0], [-1e6, 0], [-300, 400]],
                    pole_fixed: [false, true, false]};
    checkText("a table's fixed marks follow the deletion (the fixed pole deleted)",
              JSON.stringify(M.deleteRoot(marked, "poles", 1, band).table.pole_fixed), "[false,false]");
}

console.log("5. Roots typed in: -20, -500 ± 2000j, -500+2000j, -500-2000j, the SR785's 3 j 7, and a refusal");
{
    const p = M.parseRoots("-20; -500 ± 2000j, -500+2000j; −500 − 2000j; 3 j 7; 1e3");
    checkText("the roots read", JSON.stringify(p.roots), JSON.stringify([[-20, 0], [-500, 2000], [-500, 2000], [-500, 2000],
                                                                       [3, 7], [1000, 0]]));
    checkText("a word refused", M.parseRoots("-20; pole").error, "\"pole\" is no root: write -20, or -500 ± 2000j");
    checkText("an empty field: no roots", JSON.stringify(M.parseRoots("").roots), "[]");
}

console.log("6. The synthesis (Eq. 449) against the direct formula, with a delay of 0.25 ms");
{
    const t = {gain: 1e6, delay: 0.25e-3, zeros: [[0, 0]], poles: [[-20, 0], [-100, 995]]};
    const f = [20, 300, 1000, 5000];
    const h = M.synth(t, f);
    let worst = 0;
    for (let i = 0; i < f.length; i++) {
        const direct = H({...t, delay: 0}, {re: 0, im: f[i]});
        const ph = -2 * Math.PI * f[i] * t.delay;
        const d = {re: direct.re * Math.cos(ph) - direct.im * Math.sin(ph),
                   im: direct.re * Math.sin(ph) + direct.im * Math.cos(ph)};
        worst = Math.max(worst, Math.hypot(h.re[i] - d.re, h.im[i] - d.im) / Math.hypot(d.re, d.im));
    }
    check("largest relative difference over 4 frequencies", worst, 0, 1e-14);
    const dd = M.dbDeg(M.synth({gain: 1, delay: 1e-3, zeros: [], poles: []}, [100, 300, 600]));
    check("a pure delay of 1 ms: the unwrapped phase at 600 Hz, -216 degrees", dd.unwrapped[2], -216, 1e-9);
}

console.log("7. A resonance with too few points in its half-power band (Section 111.5): Q 50 at 1 kHz");
{
    const t = {gain: 1, delay: 0, zeros: [], poles: [[-10, 999.95]]};
    const grid = Array.from({length: 20}, (_, i) => 100 * 100 ** (i / 19));
    const thin = M.thinResonances(t, grid, 100, 10000);
    check("on the default grid (20 points, 100 Hz to 10 kHz): warned", thin.length, 1, 0);
    check("  with no point in its half-power band", thin.length ? thin[0].n : -1, 0, 0);
    const dense = grid.concat(Array.from({length: 9}, (_, i) => 990 + 2.5 * i));
    check("with 9 points within 990 to 1010 Hz: not warned", M.thinResonances(t, dense, 100, 10000).length, 0, 0);
}

console.log("8. The map in the s-plane (web/polezero.js): roots in hertz, the log radius ending at the view's edge");
{
    const sandbox = {console};
    vm.createContext(sandbox);
    const source = fs.readFileSync(path.join(__dirname, "..", "web", "polezero.js"), "utf8");
    vm.runInContext(source + "\nglobalThis.PZ = PoleZero;", sandbox);
    const pz = sandbox.PZ;
    const edge = 10000, fs2 = 2 * edge;
    const d = pz.onDisk(-100, 1000, fs2, "log", true);
    const r = Math.hypot(-100, 1000), rho = Math.log10(r / 0.1) / Math.log10(edge / 0.1);
    check("the radius on the disk, log10(|s| / 0.1 Hz) / log10(edge / 0.1 Hz)", Math.hypot(d.u, d.v), rho, 1e-12);
    check("the angle kept: v / u = Im / Re", d.v / d.u, 1000 / -100, 1e-12);
    const lin = pz.onDisk(-100, 500, fs2, "1000", true);
    check("to 1 kHz linear, a root at -100 + 500j Hz: u = -100 / 1000", lin.u, -0.1, 1e-15);
    check("  v = 500 / 1000", lin.v, 0.5, 1e-15);
    check("a root at 1005 Hz is beyond the 1 kHz radius (1 = left out)", pz.onDisk(-100, 1000, fs2, "1000", true) === null
        ? 1 : 0, 1, 0);
    const zl = pz.onDisk(-100, 1000, fs2, "z", true);
    check("no z-plane for roots in the s-plane: the mode z taken as the log radius (u as above)", zl.u, d.u, 0);
}

console.log("9. The dialog without a document (a page check's stand-in): the settings keep their defaults");
{
    const ui = FraFit.mount({send: () => false, measurement: () => null, entryOf: () => null, changed: () => {}});
    checkText("the kept settings at first", JSON.stringify(ui.value()), JSON.stringify(FraFit.DEFAULTS));
    ui.set({mode: "fixed", poles: 6});
    check("a setting followed (poles)", ui.value().poles, 6, 0);
    checkText("no overlay", String(ui.overlay()), "null");
    checkText("a synthesized entry's words", FraFit.synthesizedName({synthesized: {name: "fit of #5"}}), "fit of #5");
}

console.log("A fit's band (framework_plan.md, Section 146.5)");
{
    checkText("the band in words, both in Hz", M.bandText(201.587, 446.06), "201.6 to 446.1 Hz");
    checkText("  both in kHz", M.bandText(1500, 3800), "1.5 to 3.8 kHz");
    checkText("  across 1 kHz", M.bandText(500, 1200), "500 Hz to 1.2 kHz");
    checkText("  no band", M.bandText(NaN, 3), "");
    checkText("the region from a view, at four significant digits", JSON.stringify(M.regionFromView([198.7349, 452.016])),
              "[198.7,452]");
    checkText("  no view: none", String(M.regionFromView(null)), "null");
    checkText("  a view upside down: none", String(M.regionFromView([450, 200])), "null");
    const z = M.zoomAround(200, 450);
    check("the view around a band: its log span 1.2 times the band's", Math.log(z[1] / z[0]) / Math.log(450 / 200), 1.2,
          1e-12);
    check("  centred on the band's on a log scale (Hz)", Math.sqrt(z[0] * z[1]), Math.sqrt(200 * 450), 1e-9);
    checkText("an entry's band", JSON.stringify(M.entryBand({synthesized: {region: [201.6, 446.1]}})), "[201.6,446.1]");
    checkText("  an entry without one, or a measurement: none",
              `${M.entryBand({synthesized: {name: "table 1"}})} ${M.entryBand({rows: []})}`, "null null");
    const f = [100, 200, 300, 400, 500], v = [1, 2, 3, 4, 5];
    const sp = M.splitAtBand(f, v, [150, 420]);
    checkText("a curve split at its band: inside, the points within it", JSON.stringify(sp.inside), "[null,2,3,4,null]");
    checkText("  outside, the points beyond it up to the nearest inside, so that the parts join",
              JSON.stringify(sp.outside), "[1,2,null,4,5]");
    checkText("  a band without a point inside: all of it outside", JSON.stringify(M.splitAtBand(f, v, [210, 290]).outside),
              "[1,2,3,4,5]");
    checkText("the stand-in dialog draws the fits outside their bands (beyond)", String(FraFit.mount({}).beyond()),
              "true");
}

console.log(failed.length ? `${failed.length} checks failed` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
