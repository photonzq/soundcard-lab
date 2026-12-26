"use strict";
// The 3D waterfall's drawing, shared by the 3D waterfall window (waterfall.js; framework_plan.md, Section 80) and the
// zoom spectrum window's 3D view (zoomspectrum.js; framework_plan.md, Section 99.9): spectra drawn one behind another
// in an oblique view, the newest slice at the back (top right) and each older one a step (-dx, dy) of whole device
// pixels toward the front (bottom left), the plan's Eqs. (295) and (296), and design B of its Section 80.3: a new slice
// copies the picture one step toward the front and is drawn behind what is there with destination-over; a repaint
// draws every slice back to front with source-over. The functions are those of waterfall.js before it was shared, with
// what they read from that window's controls as arguments. Loaded after plot.js (cssVar, TRACES, FONT, lineAt,
// logFrequencyLabel, niceStep, fmt) and units.js (CalUnits, Engineering), and colormaps.js (COLORMAPS).
const Wf3d = (() => {
    // The plan's Eqs. (295) and (296) in device pixels of the plot area, W by H, for the n slices drawn (z: {n, i0},
    // the slices the Z range draws, slice i0 at the back): a slice takes hs = round(eta H); the steps share the rest,
    // dy = max(1, floor((H - hs) / (n - 1))), the floor keeping the back slice's full height in the plot area;
    // dx = round(dy tan(angle)), at most what leaves the frequency axis half the width, Mw = W - (n - 1) dx. The front
    // slice's baseline is the plot area's last row, the back slice's (n - 1) dy above it. under: the margins left of
    // the plot area and below it that the picture also covers, {l, b} in CSS px (plan Section 142.4, case B), so that
    // the slices past the front sink on under the labels; the picture is then PW = W + L by PH = H + B device pixels,
    // the plot area's left edge at x = L in it. Without under the picture is the plot area.
    function geometry(P, z, eta, angleDeg, under) {
        const W = Math.max(2, Math.round(P.pw * P.dpr)), H = Math.max(2, Math.round(P.ph * P.dpr));
        const L = under ? Math.max(0, Math.round(under.l * P.dpr)) : 0;
        const B = under ? Math.max(0, Math.round(under.b * P.dpr)) : 0;
        const n = z.n, steps = Math.max(1, n - 1);
        const hs = Math.max(1, Math.round(eta * H));
        const dy = Math.max(1, Math.floor((H - hs) / steps));
        const want = Math.round(dy * Math.tan((angleDeg || 0) * Math.PI / 180));
        const dx = Math.max(0, Math.min(want, Math.floor(W / 2 / steps)));
        const yFront = H - 1;
        return {W, H, L, B, PW: W + L, PH: H + B, n, i0: z.i0, hs, dy, dx, Mw: W - (n - 1) * dx, yFront,
                y0: yFront - (n - 1) * dy, dpr: P.dpr, angle: Math.atan2(dx, dy) * 180 / Math.PI};
    }

    // The places past the front of the stack whose slice still shows (Section 80.8, Eq. 369; with the margins,
    // Section 142.4): a slice at place k (0 at the back) has its baseline at y0 + k dy, its full height hs above it and
    // its left end at (n - 1 - k) dx, so the j-th place past the front, k = n - 1 + j, still shows while
    // j dy < hs + the line's width + B (its top above the picture's last row, B under the plot area's) and
    // j dx < Mw + L (its right end right of the picture's left edge, L left of the plot area's). One place more than
    // can show at most (shown).
    function spill(g) {
        const line = Math.max(1, Math.round(g.dpr));
        const down = Math.ceil((g.hs + line + g.B) / g.dy), left = g.dx > 0 ? Math.ceil((g.Mw + g.L) / g.dx) : Infinity;
        return Math.max(0, Math.min(down, left));
    }

    // The last place past the front whose slice can show in the plot box, which crops the picture (plan Sections
    // 142.3 and 142.5): its line, of width w, reaches w / 2 beyond the curve and the curve's last point lies half a
    // pixel inside the slice's right end, so the j-th place shows while j dy < hs + 1 + w/2 and
    // j dx < Mw + max(0, (w - 1) / 2). The picture reaches further, under the margins (L, B), so that spill(g) keeps
    // more places than show; at most spill(g) for line widths up to 3 device pixels.
    function shown(g) {
        const w = Math.max(1, Math.round(g.dpr));
        const down = Math.ceil((g.hs + 1 + w / 2) / g.dy) - 1;
        const left = g.dx > 0 ? Math.ceil((g.Mw + Math.max(0, (w - 1) / 2)) / g.dx) - 1 : Infinity;
        return Math.max(0, Math.min(down, left, spill(g)));
    }

    // For each of Mw pixel columns of a slice over the frequency axis ax (plot.js, freqAxisOf, or any {at(u)}), as the
    // main page's spectrogram (app.js, sgColumns): the bins whose centres fall in it, of which the largest is drawn, or
    // where the bins are wider than a pixel the two around its centre and the weight for interpolating. Bin i lies at
    // f0 + i dx (Hz).
    function columns(Mw, bins, dx, ax, f0 = 0) {
        const lo = new Int32Array(Mw), hi = new Int32Array(Mw), w = new Float32Array(Mw);
        for (let c = 0; c < Mw; c++) {
            const fa = ax.at(c / Mw) - f0, fb = ax.at((c + 1) / Mw) - f0;
            const ia = Math.ceil(fa / dx), ib = Math.ceil(fb / dx) - 1;
            if (ib >= ia) {
                lo[c] = Math.max(0, ia); hi[c] = Math.min(bins - 1, ib);
            } else {
                const u = Math.min(bins - 1.000001, Math.max(0, (ax.at((c + 0.5) / Mw) - f0) / dx));
                lo[c] = Math.floor(u); hi[c] = -1; w[c] = u - Math.floor(u);
            }
        }
        return {lo, hi, w, ax};
    }

    // The heights of a slice per pixel column, 0 at its baseline and 1 at its full height, from the column's level
    // (columns) in the units shown: in dB, (L - Bottom) / (Top - Bottom); linear, the level's amplitude between Y's from
    // and Top's, (A - A_from) / (A_top - A_from) = (10^((L - Top) / 20) - rel) / (1 - rel) (plan Eq. 301), which from
    // zero is Eq. (300): zero amplitude at the baseline, a level 6.02 dB below Top at half the height. Above Top at the
    // full height; below the floor, or below Y's from, at the baseline.
    function heights(slice, C, sc, out) {
        const r = slice.data, k = 1 / (sc.top - sc.bottom);
        for (let c = 0; c < out.length; c++) {
            let v;
            if (C.hi[c] >= 0) {
                v = -Infinity;
                for (let i = C.lo[c]; i <= C.hi[c]; i++) if (r[i] > v) v = r[i];
            } else {
                const i = C.lo[c], w = C.w[c];
                v = (1 - w) * r[i] + w * r[i + 1];
            }
            v += sc.off;
            const s = sc.floor !== null && v < sc.floor ? 0 :
                Math.min(1, Math.max(0, sc.lin ? (Math.pow(10, (v - sc.top) / 20) - sc.rel) / (1 - sc.rel) : (v - sc.bottom) * k));
            out[c] = s >= 0 ? s : 0;  // no level (NaN) at the baseline
        }
        return out;
    }

    // The levels of a slice per pixel column (columns), in dBFS before the offset, reduced as heights reduces them: the
    // largest of the column's bins, or the two around its centre interpolated; -1e30 where there is none. The WebGL
    // drawing turns them into heights in its shader, with the scale (wf3dgl.js; framework_plan.md, Section 156.11).
    function levels(slice, C, out) {
        const r = slice.data;
        for (let c = 0; c < out.length; c++) {
            let v;
            if (C.hi[c] >= 0) {
                v = -Infinity;
                for (let i = C.lo[c]; i <= C.hi[c]; i++) if (r[i] > v) v = r[i];
            } else {
                const i = C.lo[c], w = C.w[c];
                v = (1 - w) * r[i] + w * r[i + 1];
            }
            out[c] = Number.isFinite(v) ? v : -1e30;
        }
        return out;
    }

    const rgbCache = new Map();
    function cssRgb(color) {  // [r, g, b] of a CSS colour, as xy.js's
        if (!rgbCache.has(color)) {
            const cv = document.createElement("canvas");
            cv.width = cv.height = 1;
            const cx = cv.getContext("2d");
            cx.fillStyle = color;
            cx.fillRect(0, 0, 1, 1);
            const d = cx.getImageData(0, 0, 1, 1).data;
            rgbCache.set(color, [d[0], d[1], d[2]]);
        }
        return rgbCache.get(color);
    }
    // The colour that a share t of rgb over the background bg gives, as an opaque CSS colour.
    const mix = (bg, rgb, t) => `rgb(${bg.map((v, i) => Math.round(v + (rgb[i] - v) * t)).join(", ")})`;

    // The stroke and the fill of a slice whose baseline lies at yb: one colour, the channel's for the line and that
    // colour at 15 % over the plot's background for the fill; or by level, a vertical gradient through the colour map
    // from the baseline to the slice's full height, the fill the same at 40 % over the background. Lines with their
    // hidden parts removed are filled with the background itself, so that they hide what lies behind them as a filled
    // slice does. A slice with a break among its rows takes the marker colour. L: {draw, colour, cmap, line, marker, bg,
    // lineRgb, markerRgb}.
    function styles(cx, L, yb, hs, brk) {
        const bg = mix(L.bg, L.bg, 0), lines = L.draw === "lines";
        if (brk) return {stroke: L.marker, fill: lines ? bg : mix(L.bg, L.markerRgb, 0.15)};
        if (L.colour !== "map") return {stroke: L.line, fill: lines ? bg : mix(L.bg, L.lineRgb, 0.15)};
        const map = COLORMAPS[L.cmap] || COLORMAPS.viridis;
        const ramp = share => {
            const gr = cx.createLinearGradient(0, yb, 0, yb - hs);
            for (let i = 0; i <= 8; i++) {
                const e = map[Math.round(i / 8 * 255)];
                gr.addColorStop(i / 8, mix(L.bg, [255 * e[0], 255 * e[1], 255 * e[2]], share));
            }
            return gr;
        };
        return {stroke: ramp(1), fill: lines ? bg : ramp(0.4)};
    }

    // Slice k of the stack (0 the newest, at the back) into the picture's context, from its heights h: the curve
    // stroked, and the polygon closed down to its baseline filled. behind (destination-over): the stroke first, so that
    // the fill lies behind its own line; otherwise (source-over, back to front) the fill first.
    function drawSlice(cx, g, k, h, st, behind) {
        const xo = g.L + (g.n - 1 - k) * g.dx, yb = g.y0 + k * g.dy;  // g.L: the plot area's left edge in the picture
        const curve = () => {
            cx.beginPath();
            for (let c = 0; c < h.length; c++) {
                const x = xo + c + 0.5, y = yb - h[c] * g.hs;
                if (c === 0) cx.moveTo(x, y); else cx.lineTo(x, y);
            }
        };
        const area = () => {
            cx.beginPath();
            cx.moveTo(xo, yb + 0.5);
            for (let c = 0; c < h.length; c++) cx.lineTo(xo + c + 0.5, yb - h[c] * g.hs);
            cx.lineTo(xo + h.length, yb + 0.5);
            cx.closePath();
        };
        cx.lineWidth = Math.max(1, Math.round(g.dpr));
        cx.lineJoin = "round";
        cx.strokeStyle = st.stroke;
        cx.fillStyle = st.fill;
        if (behind) { curve(); cx.stroke(); area(); cx.fill(); }
        else { area(); cx.fill(); curve(); cx.stroke(); }
    }

    function canvasOf(w, h, old) {
        const cv = old ? old.cv : document.createElement("canvas");
        if (cv.width !== w) cv.width = w;
        if (cv.height !== h) cv.height = h;
        return {cv, cx: old ? old.cx : cv.getContext("2d")};
    }

    // The amplitude that a level in the units shown stands for, for a linear Level axis: A = A_ref 10^(L/20), with the
    // unit's reference, an rms value as on the main page (app.js, linearOf; framework_plan.md, Section 96): 1/sqrt 2 FS
    // for dBFS (0 dBFS is a full-scale sine, of rms 1/sqrt 2 FS), 1 V for dBV and sqrt(0.6) V = 0.7746 V for dBu, 20 µPa
    // for dB SPL; a density keeps its "/√Hz" (app.js, perHz), a level per bin reads "rms".
    const LINEAR = {"dBFS": ["FS", Math.SQRT1_2], "dBV": ["V", 1], "dBu": ["V", Math.sqrt(0.6)], "dB SPL": ["Pa", 20e-6]};
    function linearOf(unit) {
        const i = unit.indexOf("/"), base = i < 0 ? unit : unit.slice(0, i), rest = i < 0 ? " rms" : unit.slice(i);
        const e = LINEAR[base] || LINEAR.dBFS;
        return {unit: e[0] + rest, ref: e[1]};
    }

    // The floor of the stack under the picture: the front and back baselines joined at both ends, and a line from front
    // to back at each frequency of the axis's grid.
    function drawFloor(c, P, g, ax) {
        const X = x => P.m.l + x / g.dpr, Y = y => P.m.t + y / g.dpr, back = (g.n - 1) * g.dx;
        c.lineWidth = 1;
        c.strokeStyle = cssVar("--grid");
        c.beginPath();
        for (const t of ax.ticks) {
            const u = ax.frac(t.f) * g.Mw;
            c.moveTo(X(u), Y(g.yFront)); c.lineTo(X(u + back), Y(g.y0));
        }
        c.stroke();
        c.strokeStyle = cssVar("--frame");
        c.beginPath();
        c.moveTo(X(0), Y(g.yFront)); c.lineTo(X(g.Mw), Y(g.yFront));
        c.lineTo(X(g.Mw + back), Y(g.y0)); c.lineTo(X(back), Y(g.y0)); c.closePath();
        c.stroke();
    }

    // The axes' labels: the frequencies under the front slice, as the main page's (frequencyGrid), with their unit at
    // the axis's end; the level scale at the back slice's right end, where the times start (framework_plan.md, Section
    // 156.15), a line on the plot area's right edge from the back slice's baseline to its full height, its labels in
    // the right margin, a label within 14 px of that baseline left out so that the first time (or a page's first delay)
    // keeps the corner, and its unit above the plot area at the scale, where Plot.frame puts a y unit, as the back
    // slice's top lies at or near the plot area's top (at most n - 2 device pixels below it, Eq. 296's step being
    // rounded down): levels in dB from Bottom to Top, or amplitudes from Y's from to Top's in steps of 1, 2 or 5 times
    // a power of ten (linearTicks), with the unit's prefix (CalUnits.prefix: mV, µPa; FS takes none); and the times at
    // the slices' right ends, from the back slice's age (0 at the newest) toward the front, each kept 16 px from the
    // last; dt is the time between two slices (s), 0 for none.
    function drawLabels(c, P, g, ax, sc, unit, dt) {
        const X = x => P.m.l + x / g.dpr, Y = y => P.m.t + y / g.dpr;
        c.font = FONT;
        c.fillStyle = cssVar("--text2");
        const density = (g.Mw / g.dpr) / Math.log10(ax.fmax / ax.fmin);
        c.textAlign = "center"; c.textBaseline = "top";
        for (const t of ax.ticks) {
            const label = ax.log ? logFrequencyLabel(t.f, density) : t.label, x = X(ax.frac(t.f) * g.Mw);
            if (label !== null && P.roomX(x, label)) c.fillText(label, x, P.m.t + P.ph + 6);
        }
        c.textAlign = "right";
        c.fillText(ax.unit, X(g.Mw), P.m.t + P.ph + 18);
        const xr = P.m.l + P.pw, yb = Y(g.y0), ht = g.hs / g.dpr;  // the plot area's right edge, the back baseline
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(xr - 0.5, yb); c.lineTo(xr - 0.5, yb - ht); c.stroke();
        c.textAlign = "left"; c.textBaseline = "middle";
        const tick = (frac, text) => {  // frac: 0 at the baseline, 1 at the full height
            const y = yb - frac * ht;
            const ly = lineAt(y, P.dpr);
            c.beginPath(); c.moveTo(xr, ly); c.lineTo(xr + 4, ly); c.stroke();
            if (yb - y >= 14 && P.roomY(y)) c.fillText(text, xr + 6, y);
        };
        let shownUnit = unit;
        if (sc.lin) {
            const p = CalUnits.prefix(sc.aTop, sc.unit), t = linearTicks(sc.aFrom, sc.aTop, 5);
            for (const a of t.values) tick((a - sc.aFrom) / (sc.aTop - sc.aFrom), fmt(a / p.scale, t.step / p.scale));
            shownUnit = p.unit;
        } else {
            const span = sc.top - sc.bottom, st = span > 100 ? 40 : 20;
            for (let v = Math.ceil(sc.bottom / st) * st; v <= sc.top + 1e-9; v += st)
                tick((v - sc.bottom) / span, fmt(v, st));
        }
        c.textAlign = "right"; c.textBaseline = "bottom";
        c.fillText(shownUnit, xr, P.m.t - 5);
        if (dt > 0) {
            // ages from the back slice's, t0 = i0 dt, over the n slices drawn; place q = (t - t0) / dt from the back
            const t0 = g.i0 * dt, total = (g.n - 1) * dt, step = niceStep(Math.max(total, dt), 4);
            const tu = Engineering.time(Math.max(t0 + total, step));
            c.textAlign = "left"; c.textBaseline = "middle";
            let lastY = null, first = true;
            for (let t = Math.ceil(t0 / step - 1e-9) * step; t <= (t0 + total) * (1 + 1e-9) + 1e-12; t += step) {
                const q = (t - t0) / dt, x = X(g.Mw + (g.n - 1 - q) * g.dx), y = Y(g.y0 + q * g.dy);
                if (lastY !== null && Math.abs(y - lastY) < 16) continue;
                lastY = y;
                const ly = lineAt(y, P.dpr);
                c.beginPath(); c.moveTo(x + 1, ly); c.lineTo(x + 5, ly); c.stroke();
                c.fillText(fmt(-t / tu.scale, step / tu.scale) + (first ? ` ${tu.unit}` : ""), x + 7, y);
                first = false;
            }
        }
    }

    // A buffer of n floats for a slice's heights, kept from one slice to the next (heights fills it, drawSlice reads it
    // at once), so that a new slice allocates nothing.
    let hbuf = new Float32Array(0);
    const buffer = n => (hbuf.length === n ? hbuf : (hbuf = new Float32Array(n)));

    // The picture moved k steps toward the front, (-k dx, k dy), from pic into spare (design B, plan Section 80.3), in one
    // copy with the operation "copy": by the HTML Standard's drawing model the image is composited over the whole canvas
    // with everything outside it transparent, so the copy also leaves the rest of the spare canvas clear and needs no clear
    // of the whole canvas before it (plan Section 150.4, case F). The bands that the copy leaves uncovered, k dy rows at
    // the top and k dx columns at the right, are cleared after it besides, a few rows and columns, so that a browser that
    // kept what lay there would still show them clear. k steps at once give the pixels of k single steps: the copy moves
    // whole pixels, and a pixel that leaves at the left or the bottom never comes back.
    function shift(spare, pic, g, k) {
        const s = spare.cx;
        s.globalCompositeOperation = "copy";
        s.drawImage(pic.cv, -k * g.dx, k * g.dy);
        s.globalCompositeOperation = "source-over";
        s.clearRect(0, 0, g.PW, Math.min(g.PH, k * g.dy));
        if (g.dx > 0) s.clearRect(Math.max(0, g.PW - k * g.dx), 0, Math.min(g.PW, k * g.dx), g.PH);
    }

    // The k slices that the shift brings to the places 0 to k - 1 at the back, slices i0 to i0 + k - 1 (newest first),
    // drawn behind what is there with destination-over, from the front one to the back one, so that each lies behind the
    // one in front of it, as k single shifts would have drawn them; places past those kept (n + spill) are not drawn, and
    // a place whose slice does not exist (fewer slices than i0 + k) is left empty.
    function drawBehind(cx, slices, g, C, sc, L, k) {
        const h = buffer(g.Mw);
        cx.globalCompositeOperation = "destination-over";
        for (let q = Math.min(k, g.n + spill(g)) - 1; q >= 0; q--) {
            const s = slices[g.i0 + q];
            if (s) drawSlice(cx, g, q, heights(s, C, sc, h), styles(cx, L, g.y0 + q * g.dy, g.hs, s.brk), true);
        }
        cx.globalCompositeOperation = "source-over";
    }

    // A stack of slices drawn by design B: pic and spare the two canvases, key what the picture was drawn with.
    // repaint: every slice drawn again, back to front with source-over (design A), slice i0 + k at place k, the stack's
    // n and the places past its front that still show (spill), where the shift has them. add: k new slices made every
    // slice k slices older (the caller has put them at slices[0] to slices[k - 1]), so the picture moves k steps toward
    // the front and the slices that now come to the back, from slice i0, are drawn there behind what is there (shift,
    // drawBehind); false when the picture cannot take them so (none yet, or drawn with other settings), and every slice
    // is then to be drawn again.
    function stack() {
        return {pic: null, spare: null, key: "",
            repaint(slices, g, C, sc, L, key) {
                this.pic = canvasOf(g.PW, g.PH, this.pic);
                this.spare = canvasOf(g.PW, g.PH, this.spare);
                const cx = this.pic.cx;
                cx.globalCompositeOperation = "source-over";
                cx.clearRect(0, 0, g.PW, g.PH);
                const h = buffer(g.Mw), n = Math.min(slices.length - g.i0, g.n + spill(g));
                for (let k = 0; k < n; k++) {
                    const s = slices[g.i0 + k];
                    drawSlice(cx, g, k, heights(s, C, sc, h), styles(cx, L, g.y0 + k * g.dy, g.hs, s.brk), false);
                }
                this.key = key;
            },
            add(slices, g, C, sc, L, key, k = 1) {
                if (!this.pic || key !== this.key) return false;
                shift(this.spare, this.pic, g, k);
                [this.pic, this.spare] = [this.spare, this.pic];
                drawBehind(this.pic.cx, slices, g, C, sc, L, k);
                return true;
            }};
    }

    return {geometry, spill, shown, columns, heights, levels, cssRgb, mix, styles, drawSlice, canvasOf, linearOf,
            drawFloor, drawLabels, buffer, shift, drawBehind, stack};
})();
