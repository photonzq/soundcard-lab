// Checks web/bgsub.js, the background subtracted from the main page's spectrum and spectrogram (framework_plan.md,
// Sections 172.1, 172.3 and 172.5), in Node: the mean and the median of a background, the median's noise correction,
// the subtraction (Eq. 568) on dB levels and on the rows' codes of 0.01 dB, the floor where nothing positive is left,
// the percentile Bottom takes, the median's store over a long measurement, and on simulated noise the residue's
// scatter that Eq. (569) gives. Each check prints its value, the reference, the error and the tolerance.
//
//     node frontend/checks/bgsub_check.js
"use strict";
const path = require("path");
const BgSub = require(path.join(__dirname, "..", "web", "bgsub.js"));

const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}
const db = p => 10 * Math.log10(p);

// A seeded generator (a 32-bit linear congruential one, Numerical Recipes' constants 1664525 and 1013904223) and
// exponential draws of mean mu: the power of one segment of Gaussian noise in a bin (chi^2 with 2 degrees of freedom).
let seed = 12345;
const uniform = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) + 0.5) / 4294967296;
const expo = mu => -mu * Math.log(uniform());

console.log("the mean, from dB frames");
{
    const m = BgSub.start({type: "mean", seconds: 1, key: "k", rows: 2, bins: 3});
    BgSub.feed(m, Float32Array.from([-20, -30, -300, -10, -50, -60]), false, 0.5);
    const done = BgSub.feed(m, Float32Array.from([-20, -40, -300, -10, -50, -80]), false, 0.5);
    check("the length covered after two frames of 0.5 s (1 = done)", done ? 1 : 0, 1, 0);
    const bg = BgSub.finish(m, new Date());
    check("bin 0: the mean of 0.01 and 0.01", bg.power[0], 0.01, 1e-12);
    check("bin 1: the mean of 1e-3 and 1e-4", bg.power[1], 5.5e-4, 1e-12);
    check("bin 2: two floors give no power", bg.power[2], 0, 0);
    check("row 2, bin 2: the mean of 1e-6 and 1e-8", bg.power[5], 5.05e-7, 1e-15);

    console.log("the subtraction on dB levels (Eq. 568)");
    const out = BgSub.subtractLevels(bg, Float32Array.from([-10, -30, -40, -10, -60, -300]));
    check("0.1 less 0.01 is -10.458 dB", out[0], db(0.09), 1e-4);
    check("1e-3 less 5.5e-4 is -33.468 dB", out[1], db(4.5e-4), 1e-4);
    check("against no background the level stays (-40 dB)", out[2], -40, 1e-4);
    check("below the background: the floor, -300", out[4], -300, 0);
    check("a floor stays the floor", out[5], -300, 0);
}

console.log("the median of single segments and its noise correction");
{
    check("the ratio for one segment is ln 2", BgSub.medianRatio(1), Math.LN2, 0);
    check("for 11 segments, Wilson-Hilferty against scipy.stats.chi2.median(22)/22 = 0.96987",
          BgSub.medianRatio(11), 0.96987, 2e-4);
    check("for 2 segments, against scipy.stats.chi2.median(4)/4 = 0.83917", BgSub.medianRatio(2), 0.83917, 0.004);
    const m = BgSub.start({type: "median", seconds: 5, key: "k", rows: 1, bins: 1, kf: 1});
    for (const L of [-60, -50, -40, -30, -20]) BgSub.feed(m, Float32Array.from([L]), false, 1);
    const bg = BgSub.finish(m, new Date());
    check("five frames: the middle one (-40 dB) over ln 2", bg.power[0], 1e-4 / Math.LN2, 1e-12);
    const u = BgSub.start({type: "median", seconds: 4, key: "k", rows: 1, bins: 1, kf: null});
    for (const L of [-60, -50, -40, -30]) BgSub.feed(u, Float32Array.from([L]), false, 1);
    const ub = BgSub.finish(u, new Date());
    check("four frames uncorrected (kf null): the mean of the two middle powers", ub.power[0], (1e-5 + 1e-4) / 2, 1e-15);
}

console.log("the median's store over a long measurement, on simulated noise");
{
    const bins = 64, frames = 2001, mu = 1e-6, n = bins;
    const med = BgSub.start({type: "median", seconds: frames, key: "k", rows: 1, bins, kf: 1});
    const mean = BgSub.start({type: "mean", seconds: frames, key: "k", rows: 1, bins});
    const row = new Int16Array(n);
    for (let f = 0; f < frames; f++) {
        for (let i = 0; i < n; i++) row[i] = BgSub.codeOf(db(expo(mu)));
        BgSub.feed(med, row, true, 1);
        BgSub.feed(mean, row, true, 1);
    }
    const bm = BgSub.finish(med, new Date()), bn = BgSub.finish(mean, new Date());
    check("frames counted", bm.frames, frames, 0);
    check("frames kept for the median, at most MAX_FRAMES (256): kept / 256 between 0.5 and 1 (0.75 +- 0.25)",
          bm.kept / BgSub.MAX_FRAMES, 0.75, 0.25);
    const avg = a => a.reduce((s, v) => s + v, 0) / a.length;
    check("the corrected median's mean over the bins, in dB relative to the noise's mean (0 +- 0.25 dB)",
          db(avg(Array.from(bm.power)) / mu), 0, 0.25);
    check("the mean's, in dB relative to the noise's mean (0 +- 0.1 dB)", db(avg(Array.from(bn.power)) / mu), 0, 0.1);
    const plain = BgSub.finish(Object.assign({}, med, {kf: null}), new Date());
    check("uncorrected, the median reads ln 2 low: -1.59 dB (+- 0.3 dB)", db(avg(Array.from(plain.power)) / mu),
          db(Math.LN2), 0.3);
}

console.log("a frame too large for a median falls back to the mean");
{
    const m = BgSub.start({type: "median", seconds: 1, key: "k", rows: 3, bins: BgSub.MAX_CODES});
    check("the type taken is the mean (1 = yes)", m.type === "mean" && m.fell ? 1 : 0, 1, 0);
}

console.log("the subtraction on the rows' codes of 0.01 dB");
{
    const bg = {rows: 1, bins: 3, power: Float64Array.from([1e-6, 1e-6, 1e-6])};
    const src = Int16Array.from([-5000, -6000, BgSub.NO_CODE]), out = new Int16Array(3);
    BgSub.subtractCodes(bg, 0, src, 0, out, 0, 3);
    check("-50 dB less -60 dB is -50.458 dB, code -5046", out[0], Math.round(100 * db(1e-5 - 1e-6)), 0);
    check("-60 dB less -60 dB leaves nothing: the code -32768", out[1], BgSub.NO_CODE, 0);
    check("the code -32768 stays", out[2], BgSub.NO_CODE, 0);
    check("one bin alike (subtractCode)", BgSub.subtractCode(bg, 0, 0, -5000), out[0], 0);

    // the table of code differences against the power and the logarithm, over levels 0.01 to 60 dB above backgrounds
    // anywhere from -200 to -20 dB: at most 2 codes apart from 3 dB above the background on
    let worst3 = 0, worst = 0;
    const bins = 6000, many = {rows: 1, bins, power: new Float64Array(bins)}, lv = new Int16Array(bins);
    for (let i = 0; i < bins; i++) {
        const qb = -20000 + Math.floor(uniform() * 18000), d = 1 + (i % 6000);
        many.power[i] = Math.pow(10, (qb + uniform() - 0.5) / 1000);  // a background off the codes' grid
        lv[i] = qb + d;
    }
    for (let i = 0; i < bins; i++) {
        const e = Math.abs(BgSub.subtractCode(many, 0, i, lv[i]) - BgSub.subtractCodeExact(many, 0, i, lv[i]));
        if (1 + (i % 6000) >= 300) worst3 = Math.max(worst3, e); else worst = Math.max(worst, e);
    }
    check("the table against the exact result, 3 dB and more above the background (codes)", worst3, 0, 2);
    console.log(`  (closer than 3 dB the largest difference is ${worst} codes, within the residue's scatter)`);
}

console.log("the percentile Bottom takes (case B2)");
{
    const power = Float64Array.from({length: 101}, (_, i) => (i === 0 ? 0 : Math.pow(10, i / 10)));
    const bg = {rows: 1, bins: 101, power};
    // bins 1 to 100 hold 1 dB to 100 dB in steps of 1 dB; the 5th percentile of 100 values is the 5th (index
    // floor(0.05 x 99) = 4), 5 dB; bin 0 (0 Hz) left out by lo = 1
    check("the 5th percentile of 1 to 100 dB is 5 dB", BgSub.percentileDb(bg, 0, 1, 100, 0.05), 5, 1e-9);
    check("no positive bin: null (1 = yes)", BgSub.percentileDb(bg, 0, 0, 0, 0.05) === null ? 1 : 0, 1, 0);
}

console.log("the residue's scatter, Eq. (569), on simulated noise");
{
    // live spectrum one segment (K = 1), background the mean of 11 (K_b = 11): sigma / B = sqrt(1 + 1/11) = 1.0445
    const bins = 20000, B = 1e-6, Kb = 11;
    const bg = {rows: 1, bins, power: new Float64Array(bins)};
    for (let i = 0; i < bins; i++) {
        let s = 0;
        for (let k = 0; k < Kb; k++) s += expo(B);
        bg.power[i] = s / Kb;
    }
    let sum = 0, sum2 = 0, neg = 0;
    for (let i = 0; i < bins; i++) {
        const r = expo(B) - bg.power[i];
        sum += r; sum2 += r * r;
        if (r <= 0) neg++;
    }
    const sd = Math.sqrt(sum2 / bins - (sum / bins) ** 2);
    check("the residue's standard deviation over B, against sqrt(1 + 1/11) = 1.0445 (+- 3 %)", sd / B,
          Math.sqrt(1 + 1 / Kb), 0.03);
    check("its mean over B, 0 (+- 0.03)", sum / bins / B, 0, 0.03);
    // a residue of exponential noise less a nearly fixed mean is not positive where the draw is below the mean:
    // 1 - e^-1 = 0.632 of the bins for a fixed mean, a little less with the background's own scatter
    check("the share of bins at the floor, about 0.6 (+- 0.06)", neg / bins, 0.6, 0.06);
}

console.log(failed.length ? `${failed.length} checks failed` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
