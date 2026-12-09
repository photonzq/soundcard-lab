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
// difference. Each step of the phase is taken as the wrapped difference, so a wrapped or an unwrapped phase gives the
// same delay as long as the phase moves by less than 180 degrees between neighbouring points.
function groupDelay(freqs, phaseDeg) {
    const n = freqs.length;
    const ok = i => i >= 0 && i < n && Number.isFinite(freqs[i]) && Number.isFinite(phaseDeg[i]);
    const out = new Array(n).fill(null);
    for (let i = 0; i < n; ++i) {
        if (!ok(i)) continue;
        const a = ok(i - 1) ? i - 1 : i, b = ok(i + 1) ? i + 1 : i;
        if (a === b) continue;
        let dphi = 0;  // the phase from a to b, step by step
        for (let k = a; k < b; ++k) dphi += wrap180(phaseDeg[k + 1] - phaseDeg[k]);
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
function loopMargins(freqs, magDb, phaseDeg, criticalDeg) {
    const gainCross = [], phaseCross = [];
    const ok = i => Number.isFinite(freqs[i]) && freqs[i] > 0 && Number.isFinite(magDb[i]) &&
        Number.isFinite(phaseDeg[i]);
    for (let i = 0; i + 1 < freqs.length; ++i) {
        if (!ok(i) || !ok(i + 1)) continue;
        const la = Math.log10(freqs[i]), lb = Math.log10(freqs[i + 1]);
        const ma = magDb[i], mb = magDb[i + 1];
        const step = wrap180(phaseDeg[i + 1] - phaseDeg[i]);
        const da = wrap180(phaseDeg[i] - criticalDeg), db = da + step;
        if ((ma > 0 && mb <= 0) || (ma < 0 && mb >= 0)) {
            const t = ma / (ma - mb);
            gainCross.push({freq: 10 ** (la + t * (lb - la)), margin: wrap180(da + t * step)});
        }
        if ((da > 0 && db <= 0) || (da < 0 && db >= 0)) {
            const t = da / (da - db);
            phaseCross.push({freq: 10 ** (la + t * (lb - la)), margin: -(ma + t * (mb - ma))});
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

if (typeof module !== "undefined") module.exports = {wrap180, groupDelay, loopMargins, smoothFractionalOctaveLinear};
