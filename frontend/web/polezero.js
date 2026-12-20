// The map of a filter's poles and zeros (framework_plan.md, Section 32.6; interfaces.md, Section 25.5), drawn with
// plot.js. The gateway gives each root z of the digital filter (genfilter.roots); the map shows it either in the
// s-plane in hertz, mapped by s = fs ln z (framework_plan.md, Eq. 99) and divided by 2 pi, or in the z-plane. In the
// s-plane the radius is logarithmic from 0.1 Hz at the centre to fs/2 at the edge, so that roots from a fraction of a
// hertz to the top of the band are seen together at their true angle (the angle from the frequency axis sets Q), or
// linear up to 100 Hz, 1 kHz or 10 kHz. Poles are crosses, zeros circles, and roots that fall on one place are drawn
// once with their count. list() gives each block's roots as a natural frequency and a Q. A view with s: true holds roots
// already in the s-plane, s / 2 pi in hertz, as the FRA page's curve fit gives them (framework_plan.md, Section
// 111.15): no z-plane then, and the log radius ends at view.edge (Hz) in place of fs/2.
"use strict";

const PoleZero = (() => {
    const MODES = [["log", "s-plane, log radius"], ["100", "s-plane to 100 Hz"], ["1000", "s-plane to 1 kHz"],
                   ["10000", "s-plane to 10 kHz"], ["z", "z-plane"]];
    const F_MIN = 0.1;  // Hz at the centre of the log radius: roots at or below it lie there
    const Z_EDGE = 1.15;  // the z-plane's disk reaches |z| = 1.15
    const TWO_PI = 2 * Math.PI;
    const DECADES = [1, 10, 100, 1000, 10000, 100000];

    // s / 2 pi in hertz of the z-plane root (re, im): s = fs ln z (Eq. 99).
    function sHz(re, im, fs) {
        return {x: fs * Math.log(Math.hypot(re, im)) / TWO_PI, y: fs * Math.atan2(im, re) / TWO_PI};
    }

    const logRho = (r, fs) => Math.min(1, Math.log10(r / F_MIN) / Math.log10(fs / 2 / F_MIN));

    // Where a root lies on the map's disk of radius 1: {u, v}, or null beyond a linear radius. sPlane: (re, im) is s / 2 pi
    // in hertz already.
    function onDisk(re, im, fs, mode, sPlane) {
        if (mode === "z") {
            if (!sPlane) return {u: re / Z_EDGE, v: im / Z_EDGE};
            mode = "log";  // no z-plane for roots given in the s-plane
        }
        const s = sPlane ? {x: re, y: im} : sHz(re, im, fs), r = Math.hypot(s.x, s.y);
        if (!isFinite(r)) return {u: -1, v: 0};  // z = 0: a pure delay, at sigma = -infinity
        if (mode === "log") {
            if (!(r > F_MIN)) return {u: 0, v: 0};
            const rho = logRho(r, fs);
            return {u: rho * s.x / r, v: rho * s.y / r};
        }
        const R = Number(mode);
        return r > R * (1 + 1e-9) ? null : {u: s.x / R, v: s.y / R};
    }

    const hz = f => f < 1e-6 ? "0 Hz" : f >= 1000 ? `${+(f / 1000).toPrecision(3)} kHz` : `${+f.toPrecision(3)} Hz`;
    const DIAG = Math.SQRT1_2;  // the rings are labelled along 45 degrees right of the frequency axis, where no root
    // of a stable section's poles, nor of the designs' zeros (inside or on the unit circle), falls

    // Draw the map of view.roots on the Plot P, in the mode given (one of MODES' keys). Returns what was drawn, for
    // the checks: {poles, zeros, beyond} (markers drawn, after merging those on one place; roots beyond the radius).
    function draw(P, view, mode) {
        const out = {poles: 0, zeros: 0, beyond: 0};
        if (!P.visible) return out;
        P.begin();
        const sPlane = !!(view && view.s);
        if (sPlane && mode === "z") mode = "log";
        // the log radius ends at fs/2, or at the view's edge for roots given in the s-plane
        const c = P.ctx, fs = sPlane ? 2 * (view.edge > 0 ? view.edge : 24000) : view && view.fs ? view.fs : 48000;
        // The map in units of the disk's radius: at home the disk fills the plot's shorter side less 4 px about the
        // area's centre; where the plot has a Zoom (interfaces.md, Section 9.8; equal scales) it is drawn over the view.
        const R0 = Math.max(10, Math.min(P.pw, P.ph) / 2 - 4);
        const zv = P.zoom ? P.zoom.view({x: [-P.pw / (2 * R0), P.pw / (2 * R0)], y: [-P.ph / (2 * R0), P.ph / (2 * R0)]})
            : null;
        const R = zv ? P.pw / (zv.x[1] - zv.x[0]) : R0;
        const cx = zv ? P.m.l - zv.x[0] * R : P.m.l + P.pw / 2, cy = zv ? P.m.t + zv.y[1] * R : P.m.t + P.ph / 2;
        const X = u => cx + u * R, Y = v => cy - v * R;
        P.clip();
        const ring = (rho, strong) => {
            c.strokeStyle = cssVar(strong ? "--frame" : "--grid");
            c.lineWidth = 1;
            c.beginPath();
            c.arc(cx, cy, rho * R, 0, TWO_PI);
            c.stroke();
        };
        const label = (text, x, y) => {
            c.fillStyle = cssVar("--text2");
            c.textAlign = "left";
            c.textBaseline = "bottom";
            c.fillText(text, x, y);
        };
        // the axes: the real axis across, the frequency axis (s) or the imaginary axis (z) up
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.beginPath();
        c.moveTo(X(-1), cy); c.lineTo(X(1), cy);
        c.moveTo(cx, Y(-1)); c.lineTo(cx, Y(1));
        c.stroke();
        let unit;
        if (mode === "z") {
            ring(1 / Z_EDGE, true);
            ring(0.5 / Z_EDGE, false);
            label("1", X(1 / Z_EDGE) + 3, cy - 2);
            label("j", cx + 3, Y(1 / Z_EDGE) - 2);
            unit = "z (unit circle)";
        } else if (mode === "log") {
            // a decade's ring is labelled unless it lies within 12 px of the edge's, which is labelled with fs/2
            for (const f of DECADES) {
                if (f >= fs / 2) break;
                const rho = logRho(f, fs);
                ring(rho, false);
                if ((1 - rho) * R >= 12) label(hz(f), X(rho * DIAG) + 2, Y(rho * DIAG) - 1);
            }
            ring(1, true);
            label(sPlane ? hz(fs / 2) : `${hz(fs / 2)} (fs/2)`, X(DIAG) + 2, Y(DIAG) - 1);
            unit = "Hz, log radius";
        } else {
            const Rhz = Number(mode);
            for (const k of [1, 2, 3, 4]) {
                ring(k / 4, k === 4);
                label(hz(Rhz * k / 4), X(k / 4 * DIAG) + 2, Y(k / 4 * DIAG) - 1);
            }
            unit = "Hz";
        }
        // the markers, those on one place drawn once with their count
        const spots = new Map();
        const roots = view && view.roots ? view.roots : {poles: [], zeros: []};
        for (const [list, kind] of [[roots.zeros || [], "z"], [roots.poles || [], "p"]]) {
            for (const r of list) {
                const d = onDisk(r[0], r[1], fs, mode, sPlane);
                if (!d) { out.beyond++; continue; }
                const px = Math.round(X(d.u)), py = Math.round(Y(d.v)), key = `${kind},${px},${py}`;
                const e = spots.get(key);
                if (e) e.n++;
                else spots.set(key, {kind, px, py, n: 1});
            }
        }
        c.lineWidth = 1.5;
        for (const s of spots.values()) {
            if (s.kind === "p") {
                c.strokeStyle = cssVar("--ch1");
                c.beginPath();
                c.moveTo(s.px - 4, s.py - 4); c.lineTo(s.px + 4, s.py + 4);
                c.moveTo(s.px - 4, s.py + 4); c.lineTo(s.px + 4, s.py - 4);
                c.stroke();
                out.poles++;
            } else {
                c.strokeStyle = cssVar("--ch2");
                c.beginPath();
                c.arc(s.px, s.py, 4, 0, TWO_PI);
                c.stroke();
                out.zeros++;
            }
            if (s.n > 1) label(String(s.n), s.px + 5, s.py - 4);
        }
        P.unclip();
        if (out.beyond) label(`${out.beyond} beyond the radius`, P.m.l + 4, P.m.t + P.ph - 2);
        P.frame(unit, "");
        if (!roots.poles.length && !roots.zeros.length) P.message("no poles or zeros");
        return out;
    }

    // One root group {f, q, real, n} in words: "20 Hz Q 0.541", "5 kHz (real)", "50 Hz", with "×4" for four.
    function rootText(e) {
        let t = hz(e.f);
        if (e.real && e.f > 1e-9) t += " (real)";
        else if (e.q !== null && e.q !== undefined) t += ` Q ${+e.q.toPrecision(3)}`;
        return e.n > 1 ? `${t} ×${e.n}` : t;
    }

    // Each block's roots in one line: "1. High-pass: poles 20 Hz Q 0.541, 20 Hz Q 1.31; zeros 0 Hz ×4", then what the
    // map leaves out (the FIR's zeros, the parallel group's zeros).
    function list(view) {
        const roots = view && view.roots;
        if (!roots) return [];
        const out = (roots.blocks || []).map(b => {
            const name = (typeof FilterBlocks !== "undefined" && FilterBlocks.KIND_NAMES[b.kind]) || b.kind;
            const parts = [];
            if (b.poles.length) parts.push(`poles ${b.poles.map(rootText).join(", ")}`);
            if (b.zeros.length) parts.push(`zeros ${b.zeros.map(rootText).join(", ")}`);
            return `${b.block + 1}. ${name}: ${parts.join("; ")}`;
        });
        if (roots.parallel_zeros) out.push("The step-invariant Bessel's zeros are not computed; its poles are shown.");
        if (roots.fir_zeros) out.push(`The FIR's ${roots.fir_zeros} zeros are left out of the map.`);
        return out;
    }

    return {MODES, F_MIN, sHz, onDisk, draw, list, rootText};
})();
