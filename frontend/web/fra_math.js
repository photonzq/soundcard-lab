"use strict";
// The frequency-response page's calculations on a measured response, kept apart from the page so that a check can run
// them in Node (frontend/checks/fra_math_check.js): the group delay, the loop margins and a fractional-octave mean of
// linear values (notes/framework/framework_plan.md, Section 28; notes/framework/interfaces.md, Section 21).

// An angle in degrees brought to [-180, 180).
function wrap180(deg) {
    return deg - 360 * Math.floor((deg + 180) / 360);
}

// The group delay tau_g = -(1/360) dphi/df in seconds, phi in degrees and f in hertz, at every point where the point
// and a neighbour are finite: the central difference over both neighbours where both are finite, else the one-sided
// difference. By default each step of the phase is taken as the wrapped difference, so a wrapped or an unwrapped
// phase gives the same delay as long as the phase moves by less than 180 degrees between neighbouring points. With
// `continuous` the phase is taken as given, a phase unwrapped on a denser grid (the gateway's unwrapped row): a
// step of more than half a turn between two points of the reduced grid then keeps its turns, where the wrapped
// difference would lose them; a missing point still breaks the segment (fra_impulse_review.md, finding 2).
function groupDelay(freqs, phaseDeg, continuous = false) {
    const n = freqs.length;
    const ok = i => i >= 0 && i < n && Number.isFinite(freqs[i]) && Number.isFinite(phaseDeg[i]);
    const out = new Array(n).fill(null);
    for (let i = 0; i < n; ++i) {
        if (!ok(i)) continue;
        const a = ok(i - 1) ? i - 1 : i, b = ok(i + 1) ? i + 1 : i;
        if (a === b) continue;
        let dphi = 0;  // the phase from a to b, step by step
        for (let k = a; k < b; ++k) {
            const step = phaseDeg[k + 1] - phaseDeg[k];
            dphi += continuous ? step : wrap180(step);
        }
        const df = freqs[b] - freqs[a];
        if (df !== 0) out[i] = -dphi / (360 * df);
    }
    return out;
}

// The loop margins of a measured loop response H: every gain crossover (|H| = 0 dB) with its phase margin, the phase
// at the crossover minus the critical phase (-180 degrees when H is the loop gain, 0 degrees when H is minus the loop
// gain, as the ratio across an injection point gives), wrapped to [-180, 180); and every phase crossover (the phase
// at the critical phase, modulo 360 degrees) with its gain margin, -|H| in dB there. Crossings are found between
// neighbouring finite points and placed by linear interpolation against log f, of the magnitude in dB and of the
// phase step. The smallest of each margin is returned as phase and gain, null where the response has no crossing.
// With `continuous` the phase is taken as given between neighbouring points (an unwrapped phase), and every critical
// phase plus a whole number of turns that it passes is a phase crossover; by default the phase follows the shortest
// arc, which misses a crossing when the phase moves by more than half a turn between points (fra_impulse_review.md,
// finding 2).
function loopMargins(freqs, magDb, phaseDeg, criticalDeg, continuous = false) {
    const gainCross = [], phaseCross = [];
    const ok = i => Number.isFinite(freqs[i]) && freqs[i] > 0 && Number.isFinite(magDb[i]) &&
        Number.isFinite(phaseDeg[i]);
    for (let i = 0; i + 1 < freqs.length; ++i) {
        if (!ok(i) || !ok(i + 1)) continue;
        const la = Math.log10(freqs[i]), lb = Math.log10(freqs[i + 1]);
        const ma = magDb[i], mb = magDb[i + 1];
        // the phase step: as given for a continuous phase, else the shortest arc from one point to the next
        const step = continuous ? phaseDeg[i + 1] - phaseDeg[i] : wrap180(phaseDeg[i + 1] - phaseDeg[i]);
        const da = wrap180(phaseDeg[i] - criticalDeg), db = da + step;
        if ((ma > 0 && mb <= 0) || (ma < 0 && mb >= 0)) {
            const t = ma / (ma - mb);
            gainCross.push({freq: 10 ** (la + t * (lb - la)), margin: wrap180(da + t * step)});
        }
        // every critical phase plus a whole number of turns between da and db (only k = 0 can lie there for a step
        // of the shortest arc)
        for (let k = Math.ceil((Math.min(da, db) - 180) / 360); 360 * k - 180 <= Math.max(da, db) + 180; ++k) {
            const ca = da - 360 * k, cb = db - 360 * k;
            if ((ca > 0 && cb <= 0) || (ca < 0 && cb >= 0)) {
                const t = ca / (ca - cb);
                phaseCross.push({freq: 10 ** (la + t * (lb - la)), margin: -(ma + t * (mb - ma))});
            }
        }
    }
    const least = list => list.length ? list.reduce((a, b) => (b.margin < a.margin ? b : a)) : null;
    return {gainCrossings: gainCross, phaseCrossings: phaseCross, phase: least(gainCross), gain: least(phaseCross)};
}

// A fractional-octave mean of linear values (the group delay): each finite value replaced by the mean of the values
// within 1/(2 b) octave either side, weighted by a raised cosine of the distance in octaves and by each point's share
// of the log-frequency axis, as the magnitude's smoothing does with powers.
function smoothFractionalOctaveLinear(freqs, values, bandsPerOctave) {
    const b = Number(bandsPerOctave);
    if (!(b > 0)) return values;
    const idx = [];
    for (let i = 0; i < freqs.length; ++i) if (freqs[i] > 0 && Number.isFinite(values[i])) idx.push(i);
    if (idx.length < 2) return values;
    const n = idx.length;
    const u = idx.map(i => Math.log2(freqs[i]));
    const du = u.map((_, i) => Math.max(i === 0 ? u[1] - u[0] : i === n - 1 ? u[n - 1] - u[n - 2] :
        0.5 * (u[i + 1] - u[i - 1]), 1e-12));
    const out = values.slice();
    const half = 0.5 / b;
    let lo = 0, hi = 0;
    for (let i = 0; i < n; ++i) {
        while (lo < n && u[lo] < u[i] - half) ++lo;
        while (hi < n && u[hi] <= u[i] + half) ++hi;
        let num = 0, den = 0;
        for (let j = lo; j < hi; ++j) {
            const w = 0.5 * (1 + Math.cos(Math.PI * (u[j] - u[i]) / half)) * du[j];
            num += w * values[idx[j]];
            den += w;
        }
        if (den > 0) out[idx[i]] = num / den;
    }
    return out;
}

// The gain in physical units (notes/framework/framework_plan.md, Eq. 82; interfaces.md, Section 22.6). A response
// measured in full-scale units, H_FS, becomes
//     against the generator:    H = (K_in,response / K_out,output) H_FS        V/V
//     with a reference input:   H = (K_in,response / K_in,reference) H_FS      V/V
// since the input reads K_in y volts for y FS and the output plays K_out x volts for x FS. Under the sound-pressure
// choice a response input with L_FS reads in pascals, its factor sqrt(2) p0 10^(L_FS / 20) Pa/FS, so the gain becomes
// Pa/V, a loudspeaker's sensitivity, over the output's K or the reference input's K, both in volts. The phase does not
// change. A response with no stimulus behind it, the waveform an external trigger caught on one input (output null),
// converts by the response input's factor alone, to V or Pa.
//
// sys: the page's choice ("fs", "dbv", "dbu" or "spl"); sel: {response, reference (-1 for the generator), output (the
// measurement's output channel, or null), outputs (the mask the stimulus played on, optional), normalized};
// factor(ch, kind, sys): FS to V or Pa for a channel, null where the calibration lacks it (CalUnits.factor). Returns
// ratio, the factor on |H|, and db = 20 log10(ratio); num and den, the two factors (den 1 for a waveform); unit and
// dbUnit, the labels of a linear and a dB value; physical, whether the gain converted; missing, what the calibration
// lacks ("output 2 has no K"); differing, the other outputs of the mask whose K differs from the output used, the
// mask's lowest, whose rendered samples are the measurement's reference.
function fraGainScale(sys, sel, factor) {
    const waveform = sel.reference < 0 && (sel.output === null || sel.output === undefined);
    // The full-scale choice keeps the page's own labels, "dB" and none on the impulse, as before calibration existed.
    const fsLabels = {ratio: 1, db: 0, unit: "", dbUnit: "dB", physical: false, missing: [], differing: []};
    if (!sys || sys === "fs") return fsLabels;
    // Normalized at 1 kHz, the gain is H(f) / H(1 kHz) of one input over one output: the factors cancel.
    if (sel.normalized) return fsLabels;
    const volts = sys === "spl" ? "dbv" : sys;  // the denominator is in volts in every choice: an output has no dB SPL
    const missing = [];
    const num = factor(sel.response, "input", sys);
    if (!num) missing.push(`input ${sel.response + 1} has no ${sys === "spl" ? "L_FS" : "K"}`);
    let den = 1;
    if (sel.reference >= 0) {
        den = factor(sel.reference, "input", volts);
        if (!den) missing.push(`input ${sel.reference + 1} has no K`);
    } else if (!waveform) {
        den = factor(sel.output, "output", volts);
        if (!den) missing.push(`output ${sel.output + 1} has no K`);
    }
    if (missing.length) {  // one factor missing: the whole gain stays in full scale, and its unit says so
        const unit = waveform ? "FS" : "FS/FS";
        return {ratio: 1, db: 0, unit, dbUnit: waveform ? "dB re 1 FS" : "dB re FS/FS", physical: false, missing,
                differing: []};
    }
    const differing = [];
    if (sel.reference < 0 && !waveform && sel.outputs) {
        for (let c = 0; c < 32; ++c)
            if (c !== sel.output && (sel.outputs >>> c & 1) && factor(c, "output", volts) !== den) differing.push(c);
    }
    const unit = (sys === "spl" ? "Pa" : "V") + (waveform ? "" : "/V");
    return {ratio: num / den, db: 20 * Math.log10(num / den), num, den, unit, dbUnit: "dB re 1 " + unit,
            physical: true, missing: [], differing};
}

// The level sweep's levels at the connectors (interfaces.md, Sections 21.2 and 22.6; plan, Eqs. 76 and 79): the
// generator's level, dBFS at its output (the mask's lowest), and the response input's measured level, each the level in
// dBFS plus an offset; a channel the calibration cannot convert stays in dBFS with offset 0. Under the sound-pressure
// choice the input reads in dB SPL and the output, which has no dB SPL, in dBV, the volts of the gain's Pa/V.
// offset(ch, kind, sys): the offset in dB or null (CalUnits.offset).
function levelAxisOffsets(sys, output, response, offset) {
    const names = {fs: "dBFS", dbv: "dBV", dbu: "dBu", spl: "dB SPL"};
    const s = names[sys] ? sys : "fs";
    const outSys = s === "spl" ? "dbv" : s;
    const o = output === null || output === undefined ? null : offset(output, "output", outSys);
    const i = response === null || response === undefined ? null : offset(response, "input", s);
    return {output: o === null ? {db: 0, unit: "dBFS"} : {db: o, unit: names[outSys]},
            input: i === null ? {db: 0, unit: "dBFS"} : {db: i, unit: names[s]}};
}

// ---- the measurement history's 1k Norm switch (framework_plan.md, Section 88; interfaces.md, Section 30.6) ----

// A response's value at f0 from its points (frequencies in Hz, gain in dB, phase in degrees, wrapped or not): the
// point at f0 itself when one has both a gain and a phase; otherwise the gain and the phase interpolated linearly
// against log f between the nearest such points below and above f0, the phase stepping the shorter way round between
// the two. Returns {db, deg, kind: "measured" or "interpolated", f1, f2} (f1, f2 the points used), {lo, hi} (the
// frequencies the points cover) when they do not lie on both sides of f0, or null when no point has both values.
function responseAt(freqs, db, deg, f0) {
    let lo = Infinity, hi = -Infinity, below = -1, above = -1;
    for (let i = 0; i < freqs.length; ++i) {
        const f = freqs[i];
        if (!(f > 0) || !Number.isFinite(db[i]) || !Number.isFinite(deg[i])) continue;
        lo = Math.min(lo, f);
        hi = Math.max(hi, f);
        if (Math.abs(f / f0 - 1) < 1e-9) return {db: db[i], deg: deg[i], kind: "measured", f1: f, f2: f};
        if (f < f0 && (below < 0 || f > freqs[below])) below = i;
        if (f > f0 && (above < 0 || f < freqs[above])) above = i;
    }
    if (!(lo <= hi)) return null;
    if (below < 0 || above < 0) return {lo, hi};
    const t = Math.log(f0 / freqs[below]) / Math.log(freqs[above] / freqs[below]);
    return {db: db[below] + t * (db[above] - db[below]), deg: deg[below] + t * wrap180(deg[above] - deg[below]),
            kind: "interpolated", f1: freqs[below], f2: freqs[above]};
}

// A result's rows normalized at f0: the gain row of each [gain row, phase row] pair of `pairs` (H1, and H2 of a run
// with a reference input) divided by its own gain at f0 (responseAt), its dB less that value's dB. The phase rows stay
// as measured: dividing them by the phase at f0 too would turn the response by one angle at every frequency, which no
// response with real coefficients does (framework_plan.md, Sections 113.9 and 115); `unwrapped`, H1's unwrapped phase
// where the result has one, stays as it is too. Returns {rows, unwrapped, at} (at: H1's value at f0, its gain divided
// out and its phase not), or {problem} (responseAt's {lo, hi}, or null) when H1 has no value at f0; a later pair
// without one is left as it is.
function normalizeRows(rows, pairs, f0, unwrapped) {
    const out = rows.map(r => (Array.isArray(r) ? r.slice() : r));
    let at = null;
    for (let k = 0; k < pairs.length; ++k) {
        const [g, p] = pairs[k];
        if (!Array.isArray(rows[g]) || !Array.isArray(rows[p])) continue;
        const v = responseAt(rows[0], rows[g], rows[p], f0);
        if (!v || v.kind === undefined) {
            if (k === 0) return {problem: v};
            continue;
        }
        if (k === 0) at = v;
        out[g] = rows[g].map(x => (Number.isFinite(x) ? x - v.db : x));
    }
    return {rows: out, unwrapped: Array.isArray(unwrapped) ? unwrapped.slice() : unwrapped, at};
}

// A normalized result's rows as measured: H1's gain plus normDb and its phase plus normDeg, wrapped, normDb and normDeg
// being the value the gateway divided H1 by (its norm_db and norm_deg); `unwrapped` likewise. Returns {rows, unwrapped}.
function denormalizeRows(rows, normDb, normDeg, unwrapped) {
    const out = rows.map(r => (Array.isArray(r) ? r.slice() : r));
    out[1] = rows[1].map(x => (Number.isFinite(x) ? x + normDb : x));
    out[2] = rows[2].map(x => (Number.isFinite(x) ? wrap180(x + normDeg) : x));
    const un = Array.isArray(unwrapped) ? unwrapped.map(x => (Number.isFinite(x) ? x + normDeg : x)) : unwrapped;
    return {rows: out, unwrapped: un};
}

// The frequencies a gate distorts (fra_impulse_review.md, finding 1, option D): the spans [lo, hi] in Hz over the
// points where the gate's own error passes dbLimit in gain or degLimit in phase, or is missing. Each span reaches
// halfway, on a log scale, to the neighbouring point within the limits, and to the curve's end at its ends. freqs
// rising; errDb and errDeg one value per frequency.
function gateErrorSpans(freqs, errDb, errDeg, dbLimit = 0.1, degLimit = 1) {
    const n = Math.min(freqs.length, errDb.length, errDeg.length);
    const within = i => Number.isFinite(errDb[i]) && Math.abs(errDb[i]) <= dbLimit &&
        Number.isFinite(errDeg[i]) && Math.abs(errDeg[i]) <= degLimit;
    const spans = [];
    for (let i = 0; i < n;) {
        if (within(i)) { ++i; continue; }
        let j = i;
        while (j + 1 < n && !within(j + 1)) ++j;
        spans.push([i === 0 ? freqs[0] : Math.sqrt(freqs[i - 1] * freqs[i]),
                    j === n - 1 ? freqs[n - 1] : Math.sqrt(freqs[j] * freqs[j + 1])]);
        i = j + 1;
    }
    return spans;
}

if (typeof module !== "undefined") module.exports = {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear,
                                                     fraGainScale, levelAxisOffsets, responseAt, normalizeRows,
                                                     denormalizeRows, gateErrorSpans};
