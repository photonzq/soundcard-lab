// A background subtracted from the main page's spectrum and spectrogram (framework_plan.md, Sections 172.3 and 172.5):
// measured from the frames or rows that arrive over a set length as the mean or the median of their power in each bin
// and row, and subtracted in power before the levels are drawn (Eq. 568). No DOM here: app.js runs the switches, the
// dialog and the Bottom entry; frontend/checks/bgsub_check.js checks this file in Node.
//
// Levels come as dB (the spectrum's frames, 32-bit floats of dBFS) or as 16-bit codes of 0.01 dB (the spectrogram's
// rows; interfaces.md, Section 8; framework_plan.md, Section 162). A code q is the power 10^(q/1000) in full-scale
// units, and -32768 stands for a level that is not positive. A background holds each bin's power in full-scale units,
// row after row, so that the units, the calibration offsets and the density view apply after the subtraction as
// before it.
"use strict";

const BgSub = (() => {
    const FLOOR_DB = -300;   // the frames' level for a value that is not positive (interfaces.md, Section 8)
    const NO_CODE = -32768;  // the rows' code for it (framework_plan.md, Section 162)
    // The median keeps the frames' codes: at most MAX_FRAMES frames and MAX_CODES codes (32 MiB), a design choice that
    // bounds the page's memory and the sort at the end. Beyond them every second frame kept is dropped and the frames
    // still to come are taken at twice the stride, so that the frames kept stay spread over the whole length.
    const MAX_FRAMES = 256, MAX_CODES = 1 << 24;
    let POW = null;  // the power of every code, 10^(q/1000), made at first use
    const powers = () => POW || (POW = Float64Array.from({length: 65536}, (_, i) =>
        i === 0 ? 0 : Math.pow(10, (i - 32768) / 1000)));
    // a level in dB as a code of 0.01 dB, the floor and anything below -327.68 dB as NO_CODE
    const codeOf = db => !(db > -327.68) ? NO_CODE : db >= 327.67 ? 32767 : Math.round(db * 100);
    const codeOfPower = p => p > 0 ? codeOf(10 * Math.log10(p)) : NO_CODE;

    // The median of noise's power over its mean, for frames averaged over kf equivalent segments: that of chi^2 with
    // 2 kf degrees of freedom over 2 kf, exactly ln 2 for one segment, and from there Wilson and Hilferty's
    // (1 - 1/(9 kf))^3 (E. B. Wilson, M. M. Hilferty, "The distribution of chi-square", Proc. Natl. Acad. Sci. USA
    // 17(12), 684-688 (1931), https://doi.org/10.1073/pnas.17.12.684), within 0.4 % of scipy.stats.chi2.median from
    // kf = 2 on (framework_plan.md, Section 172.5).
    function medianRatio(kf) {
        return !(kf > 1) ? Math.LN2 : Math.pow(1 - 1 / (9 * kf), 3);
    }

    // A measurement: o.type "mean" or "median", o.seconds, o.key (the FFT settings it belongs to), o.rows and o.bins
    // of each frame; o.kf the frames' equivalent count for the median's noise correction, per row (an array) or for
    // every row, null where the frames are not means of segments (peak hold) and the median stays uncorrected; o.meta
    // what the caller wants back with the background.
    function start(o) {
        const n = o.rows * o.bins;
        const m = {type: o.type === "median" ? "median" : "mean", seconds: o.seconds, key: o.key, rows: o.rows,
                   bins: o.bins, kf: o.kf === undefined ? null : o.kf, meta: o.meta || {}, covered: 0, frames: 0,
                   sum: null, codes: null, kept: 0, cap: 0, stride: 1, tick: 0, fell: false};
        if (m.type === "median") {
            m.cap = Math.min(MAX_FRAMES, Math.floor(MAX_CODES / n));
            if (m.cap < 2) { m.type = "mean"; m.fell = true; }  // a frame too large to keep: the mean instead
        }
        if (m.type === "mean") m.sum = new Float64Array(n);
        return m;
    }

    // One frame (rows x bins levels, dB or codes) that covers `span` seconds of the measurement; true once the frames
    // have covered its length.
    function feed(m, levels, coded, span) {
        const n = m.rows * m.bins;
        if (!levels || levels.length < n) return false;
        m.frames++;
        if (m.sum) {
            const s = m.sum;
            if (coded) {
                const P = powers();
                for (let i = 0; i < n; i++) s[i] += P[levels[i] + 32768];
            } else {
                for (let i = 0; i < n; i++) if (levels[i] > FLOOR_DB) s[i] += Math.pow(10, levels[i] / 10);
            }
        } else if (m.tick++ % m.stride === 0) {
            if (m.kept === m.cap) {  // full: keep every second frame, and take every second one from now on
                const half = Math.ceil(m.kept / 2);
                for (let k = 1; k < half; k++) m.codes.copyWithin(k * n, 2 * k * n, 2 * k * n + n);
                m.kept = half;
                m.stride *= 2;
                m.tick = 1;
            }
            if (!m.codes || m.codes.length < (m.kept + 1) * n) {  // grow by doubling up to the cap
                const grown = new Int16Array(Math.min(m.cap, Math.max(8, 2 * m.kept)) * n);
                if (m.codes) grown.set(m.codes.subarray(0, m.kept * n));
                m.codes = grown;
            }
            const o = m.kept * n;
            if (coded) m.codes.set(levels.subarray ? levels.subarray(0, n) : levels.slice(0, n), o);
            else for (let i = 0; i < n; i++) m.codes[o + i] = codeOf(levels[i]);
            m.kept++;
        }
        m.covered += span;
        return m.covered >= m.seconds - 1e-9;
    }

    // The background a measurement gives: each bin's power, row after row (rows x bins), and what made it; `at` the
    // time it was finished.
    function finish(m, at) {
        const n = m.rows * m.bins, power = new Float64Array(n), ratios = new Float64Array(m.rows).fill(1);
        if (m.sum) {
            for (let i = 0; i < n; i++) power[i] = m.frames ? m.sum[i] / m.frames : 0;
        } else {
            for (let r = 0; r < m.rows; r++) {
                const kf = Array.isArray(m.kf) ? m.kf[r] : m.kf;
                if (kf !== null && kf !== undefined) ratios[r] = medianRatio(kf);
            }
            const P = powers(), K = m.kept, tmp = new Int16Array(K);
            for (let i = 0; i < n; i++) {
                for (let k = 0; k < K; k++) tmp[k] = m.codes[k * n + i];
                tmp.sort();
                // the middle code, or the mean of the two middle powers of an even count
                const p = (P[tmp[(K - 1) >> 1] + 32768] + P[tmp[K >> 1] + 32768]) / 2;
                power[i] = p / ratios[Math.floor(i / m.bins)];
            }
        }
        return {key: m.key, rows: m.rows, bins: m.bins, power, type: m.type, fell: m.fell, seconds: m.seconds,
                frames: m.frames, kept: m.sum ? m.frames : m.kept, kf: m.kf, ratios, meta: m.meta, at};
    }

    // Eq. (568) on a frame of dB levels (rows x bins, the background's shape): a new array, the floor where nothing
    // positive is left.
    function subtractLevels(bg, data) {
        const n = bg.rows * bg.bins, out = new Float32Array(data.length), b = bg.power;
        for (let i = 0; i < data.length; i++) {
            if (i >= n || !(data[i] > FLOOR_DB)) { out[i] = i >= n ? data[i] : FLOOR_DB; continue; }
            const p = Math.pow(10, data[i] / 10) - b[i];
            out[i] = p > 0 ? 10 * Math.log10(p) : FLOOR_DB;
        }
        return out;
    }

    // Eq. (568) on codes, by the difference of the two codes alone. With q the level's code and q_b the background's,
    // d = q - q_b in 0.01 dB, the level less the background is q + 1000 log10(1 - 10^(-d/1000)), a function of d only:
    // DIFF holds it for every d of 1 to 65535 (from -2638 at d = 1 to 0), so that a row costs a table look-up a bin
    // rather than a power and a logarithm (framework_plan.md, Section 172.6). The background is taken at its own code,
    // within 0.005 dB, which moves a result by at most 2 codes where the level stands 3 dB above the background, and by
    // more closer to it, where the result lies within the residue's scatter anyway (Section 172.1); d <= 0 leaves
    // nothing positive.
    let DIFF = null;
    const diffs = () => DIFF || (DIFF = Int16Array.from({length: 65536}, (_, d) =>
        d === 0 ? 0 : Math.round(1000 * Math.log10(1 - Math.pow(10, -d / 1000)))));
    const codesOf = bg => bg.codes || (bg.codes = Int16Array.from(bg.power, codeOfPower));
    const diffCode = (q, qb, T) => {
        if (q === NO_CODE) return NO_CODE;
        if (qb === NO_CODE) return q;
        const d = q - qb;
        if (d <= 0) return NO_CODE;
        const r = q + T[d];
        return r > NO_CODE ? r : NO_CODE;
    };
    // `count` codes of src from `from`, against the background's row `row` from bin 0, into out from `to`.
    function subtractCodes(bg, row, src, from, out, to, count) {
        const T = diffs(), c = codesOf(bg), o = row * bg.bins;
        for (let i = 0; i < count; i++) out[to + i] = diffCode(src[from + i], c[o + i], T);
    }
    function subtractCode(bg, row, bin, q) {
        return diffCode(q, codesOf(bg)[row * bg.bins + bin], diffs());
    }
    // The same exactly, from the background's power, for the checks' comparison.
    function subtractCodeExact(bg, row, bin, q) {
        return q === NO_CODE ? NO_CODE : codeOfPower(powers()[q + 32768] - bg.power[row * bg.bins + bin]);
    }

    // The level (dB) below which the fraction p of the background's bins lo to hi of a row lie; null without a
    // positive one.
    function percentileDb(bg, row, lo, hi, p) {
        const o = row * bg.bins, a = Math.max(0, lo), z = Math.min(bg.bins - 1, hi), v = [];
        for (let i = a; i <= z; i++) if (bg.power[o + i] > 0) v.push(bg.power[o + i]);
        if (!v.length) return null;
        v.sort((x, y) => x - y);
        return 10 * Math.log10(v[Math.min(v.length - 1, Math.floor(p * (v.length - 1)))]);
    }

    return {FLOOR_DB, NO_CODE, MAX_FRAMES, MAX_CODES, medianRatio, codeOf, start, feed, finish, subtractLevels,
            subtractCodes, subtractCode, subtractCodeExact, percentileDb};
})();

if (typeof module !== "undefined" && module.exports) module.exports = BgSub;
