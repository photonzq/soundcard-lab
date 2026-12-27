// The scope's trace between its samples (framework_plan.md, Sections 155.3 and 155.11; interfaces.md, Section 9.13): the
// band-limited waveform that the samples stand for, read by three half-band steps to a grid of eight points a frame and
// a Catmull-Rom cubic between the grid's points. Each step is a sinc with Kaiser's window read at the half points of
// the stream before it, its taps normalised so that 0 Hz passes unchanged: 32 taps (H 16, beta 5) on the samples, 8
// (H 4, beta 7) on the 2x stream and 6 (H 3, beta 7.25) on the 4x stream. Up to 0.45 of the sample rate the steps and
// the cubic stay within about 6.5e-3 of the waveform (0.057 dB); the cubic's error is set by the band against the grid,
// not by the pixels, so a trace zoomed far in stays as exact. The grid starts 15 + 1.5 + 0.5 frames after the first
// sample given and ends as far before the last, so a span drawn whole needs about 17 frames beyond each end, and the
// cubic one point more: the engine sends 20 (RESF_MARGIN; interfaces.md, Section 8).
"use strict";

globalThis.ScmBandLimit = (() => {
    // I0, the modified Bessel function of order zero, by its series (Kaiser's window).
    function i0(x) {
        let sum = 1, term = 1;
        const q = x * x / 4;
        for (let k = 1; k < 60; k++) {
            term *= q / (k * k);
            sum += term;
            if (term < 1e-17 * sum) break;
        }
        return sum;
    }

    // The weight of each pair of points j + 1/2 away on either side of a half point, normalised (2 sum w = 1).
    function taps(H, beta) {
        const w = new Float64Array(H);
        let sum = 0;
        for (let j = 0; j < H; j++) {
            const u = j + 0.5, r = u / H;
            w[j] = Math.sin(Math.PI * u) / (Math.PI * u) * i0(beta * Math.sqrt(1 - r * r)) / i0(beta);
            sum += 2 * w[j];
        }
        for (let j = 0; j < H; j++) w[j] /= sum;
        return w;
    }

    const STEPS = [taps(16, 5), taps(4, 7), taps(3, 7.25)];

    // One half-band step on points a unit apart: the points from x[H - 1] to x[n - H] and the half points between them,
    // 2k - 1 of them for k = n - 2H + 1, the first at x[H - 1]; null when there are too few.
    function step(x, w, buffer) {
        const H = w.length, n = x.length, k = n - 2 * H + 1;
        if (k < 2) return null;
        const length = 2 * k - 1;
        const out = buffer && buffer.length === length ? buffer : new Float64Array(length);
        for (let i = 0; i < k; i++) {
            const p = H - 1 + i;
            out[2 * i] = x[p];
            if (i < k - 1) {
                let y = 0;
                for (let j = 0; j < H; j++) y += w[j] * (x[p - j] + x[p + 1 + j]);
                out[2 * i + 1] = y;
            }
        }
        return out;
    }

    // The grid of eight points a frame of samples x (the first at time x0, dx apart): {y, t0, dt}, or null.
    // Only the intermediate stages may alias scratch storage. The final grid
    // belongs to this channel and survives reconstruction of the other channels.
    function grid(x, x0, dx, scratch) {
        let s = x, off = 0, unit = 1;
        for (let i = 0; i < STEPS.length; i++) {
            const w = STEPS[i], reuse = scratch && i < STEPS.length - 1;
            const out = step(s, w, reuse && scratch[i]);
            if (!out) return null;
            if (reuse) scratch[i] = out;
            off += (w.length - 1) * unit;
            unit /= 2;
            s = out;
        }
        return {y: s, t0: x0 + off * dx, dt: unit * dx};
    }

    // The grid's first and last times at which the cubic has a point on either side.
    function reach(g) {
        return [g.t0 + g.dt, g.t0 + (g.y.length - 2) * g.dt];
    }

    // The Catmull-Rom cubic through the grid at time t (inside reach(g)).
    function at(g, t) {
        const y = g.y, u = (t - g.t0) / g.dt;
        const i = Math.min(Math.max(Math.floor(u), 1), y.length - 3), m = u - i;
        const y0 = y[i - 1], y1 = y[i], y2 = y[i + 1], y3 = y[i + 2];
        return y1 + 0.5 * m * (y2 - y0 + m * (2 * y0 - 5 * y1 + 4 * y2 - y3 + m * (3 * (y1 - y2) + y3 - y0)));
    }

    return {taps, grid, reach, at};
})();
