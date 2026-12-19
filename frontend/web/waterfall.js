"use strict";
// The 3D waterfall (notes/framework/framework_plan.md, Section 80; interfaces.md, Section 35): the main page's
// spectrogram rows drawn one behind another in an oblique view, the newest slice at the back (top right) and each older
// one a step (-dx, dy) of whole device pixels toward the front (bottom left), the plan's Eqs. (295) and (296). The main
// page opens this page in a window of its own (/static/waterfall.html) and hands it every spectrogram row it receives
// with window.postMessage (app.js, the 3D waterfall window), with the level offset, the unit and the range of
// frequencies it shows them with; this page never asks the gateway for anything. While the window is open the main
// page asks for the spectrogram's rows even with its spectrogram unticked. The window's own Frequency axis and Level
// axis are each logarithmic or linear: frequencies on a logarithmic or a linear scale, levels in dB or as amplitudes.
//
// Drawing (plan Section 80.3, design B): the slices are kept as a picture of the plot area's device pixels with a
// transparent background. A new slice copies the picture one step toward the front into a second canvas and is drawn
// at the back with the compositing operation destination-over, so that it shows only where no nearer slice has painted
// (the stroke first, then the fill, which so lies behind its own line). A slice that leaves the front goes on sinking
// down and to the left with each new slice until it has left the picture (spill): the window keeps those slices too,
// so that a repaint shows them where the shift has them and the pile at the bottom left moves all the way out instead
// of vanishing at each repaint (framework_plan.md, Section 80.8). Every slice is drawn again, back to front with
// source-over (design A), after a change of the settings, the plot's size or the main page's units or axis, and once
// when no new slice has come for 1 s.
//
// Messages, both ways at this origin only:
//   to the opener    {type: "scm-wf-hello", seq, slices, every} once a second, and soon after the slices are wanted
//                    (slices: the slices wanted from the rows the main page keeps, 0 when none, each the newest of
//                    `every` rows; seq numbers the request), {type: "scm-wf-bye"} when the window closes
//   from the opener  {type: "scm-wf-rows", history, seq, bins, dx, rowInterval, channel, rows, flags (Uint8Array, bit 0:
//                    the data before the row do not follow on), data (Float32Array, rows x bins in dBFS, the oldest
//                    first), and the context}; with history the answer to the request numbered seq, its rows the slices
//                    themselves, every `every`-th kept row back from the newest, each flagged when one of its `every`
//                    rows follows a break; and {type: "scm-wf-context", and the context} at each hello that wants no
//                    slices. The context: rate, off and shift (the level offset from dBFS and the shift of the scale's
//                    ends, as the main page's spectrogram has them, sgScale), unit, fLo and fHi (its lowest and highest
//                    frequency; 0 for the default ends), fftWindow (the window's name) and held (the display held).

const $ = id => document.getElementById(id);
// This window has no connection of its own: the header writes the gateway's status from its own (header.js).
globalThis.scmStatusFromHeader = true;
const plot = new Plot($("wf"), 72, () => { repaintDue = true; requestDraw.now("wf"); });
const requestDraw = ScmDisplay.scheduler(["wf"], () => draw());

let context = null;     // the newest context from the main page (above)
let src = null;         // the rows' settings: {bins, dx, rowInterval, channel}
let slices = [];        // newest first: {data (Float32Array of bins, dBFS), brk (a break among its rows)}
let sinceSlice = 0;     // rows since the newest slice
let brkSince = false;   // a break among those rows
let lastSliceAt = -Infinity, lastRowsAt = -Infinity;
let historySeq = 0;     // the number of the request for slices from the main page's kept rows
let historyWant = 0;    // the slices that request asks for, 0 when none is open
let historyWhy = "";    // "every": take the answer whatever it holds; "more": only if it fills more slices
let helloQueued = false;
let repaintDue = true;  // every slice to be drawn again at the next draw
let stoppedDrawn = true;  // every slice drawn again since the slices stopped coming
let pic = null, spare = null;  // {cv, cx}: the picture and the canvas it is copied into, in device pixels
let picKey = "";        // what the picture was drawn with: the geometry, the columns, the scale and the look
let cols = null;        // the bins of each pixel column of the frequency axis (columns)
let openerNote = "";    // the side panel's message about the main page (hello)
let linFrom = 0;        // Y's from on a linear Level axis: the amplitude at the baseline, in the linear unit; not kept
let yNote = "";         // why the last value typed in Y was not taken, until a value is taken

const N = () => parseInt($("wf-slices").value, 10) || 60;
const every = () => parseInt($("wf-every").value, 10) || 1;
const num = id => { const v = String($(id).value).trim(); return v === "" ? NaN : parseFloat(v); };  // NaN: empty

// ---- the ranges (the Ranges panel) ------------------------------------------------------------------------------------

// The frequencies drawn: X's from and to where typed, otherwise the main page's lowest and highest frequency (0: the
// axis's default end); a from at or above its to is not taken (bad), and the main page's range is drawn.
function xRange() {
    const lo = num("wf-xlo"), hi = num("wf-xhi");
    const bad = Number.isFinite(lo) && Number.isFinite(hi) && lo >= hi;
    return {lo: !bad && Number.isFinite(lo) ? lo : context.fLo, hi: !bad && Number.isFinite(hi) ? hi : context.fHi,
            bad, typed: Number.isFinite(lo) || Number.isFinite(hi)};
}

// The slices drawn (plan Eq. 302): those whose age, i times the time between slices for the i-th newest, lies from Z's
// from to its to, i from i0 = ceil(from / dt) to i1 = floor(to / dt) within the stack's N; while both are empty, the
// whole stack. n = i1 - i0 + 1 slices fill the stack's depth, slice i0 at the back. A from at or above its to is not
// taken (bad), and the whole stack is drawn.
function zRange() {
    const n = N(), dt = sliceSeconds(), span = (n - 1) * dt;
    const lo = num("wf-zlo"), hi = num("wf-zhi"), typed = Number.isFinite(lo) || Number.isFinite(hi);
    const from = Number.isFinite(lo) && lo > 0 ? lo : 0, to = Number.isFinite(hi) ? Math.min(hi, span) : span;
    const bad = typed && Number.isFinite(lo) && Number.isFinite(hi) && lo >= hi;
    if (bad || !typed || !(dt > 0)) return {i0: 0, i1: n - 1, n, from: 0, to: span, bad, typed};
    const i0 = Math.min(n - 1, Math.ceil(from / dt - 1e-9));
    const i1 = Math.max(i0, Math.min(n - 1, Math.floor(to / dt + 1e-9)));
    return {i0, i1, n: i1 - i0 + 1, from: i0 * dt, to: i1 * dt, bad, typed};
}

// ---- the geometry -----------------------------------------------------------------------------------------------------

// The plan's Eqs. (295) and (296) in device pixels of the plot area, W by H, for the n slices the Z range draws (zRange;
// the stack's N while Z is Auto): a slice takes hs = round(eta H); the steps share the rest,
// dy = max(1, floor((H - hs) / (n - 1))), the floor keeping the back slice's full height in the picture;
// dx = round(dy tan(angle)), at most what leaves the frequency axis half the width, Mw = W - (n - 1) dx. The front
// slice's baseline is the picture's last row, the back slice's (n - 1) dy above it; i0 is the index of the slice drawn
// at the back.
function geometry(P) {
    const W = Math.max(2, Math.round(P.pw * P.dpr)), H = Math.max(2, Math.round(P.ph * P.dpr));
    const z = zRange(), n = z.n, steps = Math.max(1, n - 1), eta = (parseFloat($("wf-height").value) || 55) / 100;
    const hs = Math.max(1, Math.round(eta * H));
    const dy = Math.max(1, Math.floor((H - hs) / steps));
    const want = Math.round(dy * Math.tan((parseFloat($("wf-angle").value) || 0) * Math.PI / 180));
    const dx = Math.max(0, Math.min(want, Math.floor(W / 2 / steps)));
    const yFront = H - 1;
    return {W, H, n, i0: z.i0, hs, dy, dx, Mw: W - (n - 1) * dx, yFront, y0: yFront - (n - 1) * dy, dpr: P.dpr,
            angle: Math.atan2(dx, dy) * 180 / Math.PI};
}

// The places past the front of the stack whose slice still shows (Section 80.8): a slice at place k (0 at the back) has
// its baseline at y0 + k dy, its full height hs above it and its left end at (n - 1 - k) dx, so the j-th place past the
// front, k = n - 1 + j, still shows while j dy < hs + the line's width (its top above the picture's last row) and
// j dx < Mw (its right end right of the picture's left edge).
function spill(g) {
    const line = Math.max(1, Math.round(g.dpr));
    const down = Math.ceil((g.hs + line) / g.dy), left = g.dx > 0 ? Math.ceil(g.Mw / g.dx) : Infinity;
    return Math.max(0, Math.min(down, left));
}
// The slices kept: those the Z range draws from i0, and those past the front that still show; at least N.
const keepCount = () => {
    const g = geometry(plot);
    return Math.max(N(), g.i0 + g.n + spill(g));
};

// The frequency axis over the front slice's Mw columns (plot.js, freqAxisOf): logarithmic or linear as the window's
// Frequency axis says, over X's range (xRange: the main page's lowest and highest frequency while X is Auto; from 20 Hz
// on a logarithmic axis and from 0 Hz on a linear one where the lowest is Auto or 0).
function axis() {
    const r = xRange();
    return freqAxisOf($("wf-faxis").value !== "lin", context.rate, src.dx, r.lo, r.hi);
}

// For each pixel column of a slice, as the main page's spectrogram (app.js, sgColumns): the bins whose centres fall in
// it, of which the largest is drawn, or where the bins are wider than a pixel the two around its centre and the weight
// for interpolating.
function columns(g) {
    const ax = axis(), key = `${g.Mw}|${src.bins}|${src.dx}|${ax.log}|${ax.fmin}|${ax.fmax}`;
    if (cols && cols.key === key) return cols;
    const lo = new Int32Array(g.Mw), hi = new Int32Array(g.Mw), w = new Float32Array(g.Mw);
    for (let c = 0; c < g.Mw; c++) {
        const fa = ax.at(c / g.Mw), fb = ax.at((c + 1) / g.Mw);
        const ia = Math.ceil(fa / src.dx), ib = Math.ceil(fb / src.dx) - 1;
        if (ib >= ia) {
            lo[c] = Math.max(0, ia); hi[c] = Math.min(src.bins - 1, ib);
        } else {
            const u = Math.min(src.bins - 1.000001, Math.max(0, ax.at((c + 0.5) / g.Mw) / src.dx));
            lo[c] = Math.floor(u); hi[c] = -1; w[c] = u - Math.floor(u);
        }
    }
    cols = {key, lo, hi, w, ax};
    return cols;
}

// The level scale and the floor in the units the main page shows: a list's value plus the shift, as the main page's
// spectrogram moves its colour scale with the channel's full-scale level; a row's level v (dBFS) shows as v + off.
// lin: the Level axis is linear (amplitudes) rather than in dB; then aTop is Top's amplitude, aFrom Y's from (linFrom,
// taken while it lies from 0 to below aTop) and rel their ratio, all in the unit linear (linearOf).
function scale() {
    const shift = context ? context.shift : 0, off = context ? context.off : 0, f = $("wf-floor").value;
    const sc = {top: parseFloat($("wf-top").value) + shift, bottom: parseFloat($("wf-bottom").value) + shift,
                floor: f === "none" ? null : parseFloat(f) + shift, off, lin: $("wf-laxis").value === "lin", rel: 0};
    if (sc.lin) {
        const L = linearOf(context ? context.unit : "dBFS");
        sc.unit = L.unit;
        sc.aTop = L.ref * Math.pow(10, sc.top / 20);
        sc.aFrom = linFrom > 0 && linFrom < sc.aTop ? linFrom : 0;
        sc.rel = sc.aFrom / sc.aTop;
    }
    return sc;
}

// The amplitude that a level in the units shown stands for, for the linear Level axis: A = A_ref 10^(L/20), with the
// unit's reference, an rms value as on the main page (app.js, linearOf; framework_plan.md, Section 96): 1/sqrt 2 FS
// for dBFS (0 dBFS is a full-scale sine, of rms 1/sqrt 2 FS), 1 V for dBV and sqrt(0.6) V = 0.7746 V for dBu, 20 µPa
// for dB SPL; a density keeps its "/√Hz" (app.js, perHz), a level per bin reads "rms".
const LINEAR = {"dBFS": ["FS", Math.SQRT1_2], "dBV": ["V", 1], "dBu": ["V", Math.sqrt(0.6)], "dB SPL": ["Pa", 20e-6]};
function linearOf(unit) {
    const i = unit.indexOf("/"), base = i < 0 ? unit : unit.slice(0, i), rest = i < 0 ? " rms" : unit.slice(i);
    const e = LINEAR[base] || LINEAR.dBFS;
    return {unit: e[0] + rest, ref: e[1]};
}

// The heights of a slice per pixel column, 0 at its baseline and 1 at its full height, from the column's level
// (columns) in the units shown: in dB, (L - Bottom) / (Top - Bottom); linear, the level's amplitude between Y's from
// and Top's, (A - A_from) / (A_top - A_from) = (10^((L - Top) / 20) - rel) / (1 - rel) (plan Eq. 301), which from zero
// is Eq. (300): zero amplitude at the baseline, a level 6.02 dB below Top at half the height. Above Top at the full
// height; below the floor, or below Y's from, at the baseline.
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

// ---- the look ---------------------------------------------------------------------------------------------------------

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

function look() {
    const line = cssVar(TRACES[(src ? src.channel : 0) % TRACES.length]), marker = cssVar("--marker");
    return {draw: $("wf-draw").value, colour: $("wf-colour").value, cmap: $("wf-cmap").value, line, marker,
            bg: cssRgb(cssVar("--plot")), lineRgb: cssRgb(line), markerRgb: cssRgb(marker)};
}

// The stroke and the fill of a slice whose baseline lies at yb: one colour, the channel's for the line and that colour
// at 15 % over the plot's background for the fill; or by level, a vertical gradient through the colour map from the
// baseline to the slice's full height, the fill the same at 40 % over the background. Lines with
// their hidden parts removed are filled with the background itself, so that they hide what lies behind them as a
// filled slice does. A slice with a break among its rows takes the marker colour.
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

// Slice k of the stack (0 the newest, at the back) into the picture's context, from its heights h: the curve stroked,
// and the polygon closed down to its baseline filled. behind (destination-over): the stroke first, so that the fill
// lies behind its own line; otherwise (source-over, back to front) the fill first.
function drawSlice(cx, g, k, h, st, behind) {
    const xo = (g.n - 1 - k) * g.dx, yb = g.y0 + k * g.dy;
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

// ---- the picture --------------------------------------------------------------------------------------------------------

function canvasOf(w, h, old) {
    const cv = old ? old.cv : document.createElement("canvas");
    if (cv.width !== w) cv.width = w;
    if (cv.height !== h) cv.height = h;
    return {cv, cx: old ? old.cx : cv.getContext("2d")};
}

const pictureKey = (g, C, sc, L) => [g.W, g.H, g.n, g.i0, g.hs, g.dy, g.dx, C.key, sc.top, sc.bottom, sc.floor, sc.off,
                                     sc.lin, sc.rel, L.draw, L.colour, L.cmap, L.line, L.marker, L.bg.join(",")].join("|");

// Every slice drawn again, back to front with source-over (plan Section 80.3, design A): slice i0 + k at place k, the
// stack's n and the places past its front that still show (spill), where the shift has them.
function repaint(g, C, sc, L, key) {
    pic = canvasOf(g.W, g.H, pic);
    spare = canvasOf(g.W, g.H, spare);
    const cx = pic.cx;
    cx.globalCompositeOperation = "source-over";
    cx.clearRect(0, 0, g.W, g.H);
    const h = new Float32Array(g.Mw), n = Math.min(slices.length - g.i0, g.n + spill(g));
    for (let k = 0; k < n; k++) {
        const s = slices[g.i0 + k];
        drawSlice(cx, g, k, heights(s, C, sc, h), styles(cx, L, g.y0 + k * g.dy, g.hs, s.brk), false);
    }
    picKey = key;
    repaintDue = false;
}

// A new slice (design B): every slice one slice older, so the picture moves one step toward the front, the slices past
// the front sinking on until they leave it, and the slice that now comes to the back, slice i0 (the new one itself
// while Z starts at the newest), is drawn there behind what is there. Where the picture cannot take it so (none yet,
// or drawn with other settings), every slice is drawn again at the next draw.
function addSlice(slice) {
    slices.unshift(slice);
    const keep = keepCount();
    if (slices.length > keep) slices.length = keep;
    lastSliceAt = performance.now();
    stoppedDrawn = false;
    if (repaintDue || !pic || !src || !context) { repaintDue = true; return; }
    const g = geometry(plot);
    const C = columns(g), sc = scale(), L = look();
    if (pictureKey(g, C, sc, L) !== picKey) { repaintDue = true; return; }
    const s = spare.cx;
    s.globalCompositeOperation = "source-over";
    s.clearRect(0, 0, g.W, g.H);
    s.drawImage(pic.cv, -g.dx, g.dy);
    [pic, spare] = [spare, pic];
    const back = slices[g.i0];
    if (!back) return;
    pic.cx.globalCompositeOperation = "destination-over";
    drawSlice(pic.cx, g, 0, heights(back, C, sc, new Float32Array(g.Mw)), styles(pic.cx, L, g.y0, g.hs, back.brk), true);
    pic.cx.globalCompositeOperation = "source-over";
}

// ---- drawing ------------------------------------------------------------------------------------------------------------

function say(id, text) {
    const el = $(id);
    if (el.textContent !== text) el.textContent = text;
}

function showNote() {
    say("wf-message", openerNote);
}

const nfftOf = bins => 2 * (bins - 1);
const sliceSeconds = () => (src ? every() * src.rowInterval : 0);

// The side panel's lines: the slices held of N, the time between slices and the stack's span, the slices drawn where Z
// draws part of the stack, and the angle drawn where whole pixels make it differ from the one chosen by more than half
// a degree (the whole line in its tooltip, as the panel cuts it); the rows' channel, FFT length and window.
function showInfo(g) {
    if (!src) { say("wf-info", ""); say("wf-source", ""); return; }
    const dt = sliceSeconds(), t = Engineering.time(Math.max(dt, 1e-9)), n = N();
    const total = (n - 1) * dt, tt = Engineering.time(Math.max(total, 1e-9));
    const asked = parseFloat($("wf-angle").value) || 0;
    const part = g && g.n < n ? `; ${g.n} drawn` : "";
    const text = `${Math.min(slices.length, n)} of ${n} slices ${(dt / t.scale).toPrecision(3)} ${t.unit} apart, ` +
        `over ${(total / tt.scale).toPrecision(3)} ${tt.unit}` + part +
        (g && Math.abs(g.angle - asked) > 0.5 ? `; ${g.angle.toFixed(1)}° drawn` : "");
    say("wf-info", text);
    if ($("wf-info").title !== text) $("wf-info").title = text;
    say("wf-source", `Input ${src.channel + 1}, ${nfftOf(src.bins)}-point FFT` +
        (context && context.fftWindow ? `, ${context.fftWindow}` : ""));
}

// The floor of the stack under the picture: the front and back baselines joined at both ends, and a line from front to
// back at each frequency of the axis's grid.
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

// The axes' labels: the frequencies under the front slice, as the main page's (frequencyGrid), with their unit at the
// axis's end; the level scale at the front slice's left edge, a line from its baseline to its full height, with the
// unit above it: levels in dB from Bottom to Top, or amplitudes from Y's from to Top's in steps of 1, 2 or 5 times a
// power of ten (linearTicks), with the unit's prefix (CalUnits.prefix: mV, µPa; FS takes none); and the times at the
// slices' right ends, from the back slice's age (0 at the newest) toward the front, each kept 16 px from the last.
function drawLabels(c, P, g, ax, sc, unit) {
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
    const yb = Y(g.yFront), ht = g.hs / g.dpr;
    c.strokeStyle = cssVar("--frame");
    c.lineWidth = 1;
    c.beginPath(); c.moveTo(P.m.l + 0.5, yb); c.lineTo(P.m.l + 0.5, yb - ht); c.stroke();
    c.textAlign = "right"; c.textBaseline = "middle";
    const tick = (frac, text) => {  // frac: 0 at the baseline, 1 at the full height
        const y = yb - frac * ht;
        const ly = lineAt(y, P.dpr);
        c.beginPath(); c.moveTo(P.m.l - 4, ly); c.lineTo(P.m.l, ly); c.stroke();
        if (P.roomY(y)) c.fillText(text, P.m.l - 6, y);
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
    c.textBaseline = "bottom";
    c.fillText(shownUnit, P.m.l - 6, yb - ht - 10);
    const dt = sliceSeconds();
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

function draw() {
    const P = plot, c = P.ctx;
    if (!P.visible) return;
    P.m.l = 64; P.m.r = 72;
    P.begin();
    if (!context || !src || slices.length === 0) {
        P.message(window.opener ? "Waiting for the spectrogram's rows from the main page" :
            "Open the 3D waterfall from the main page's spectrogram (its 3D button)");
        P.frame("", "");
        showInfo(null);
        showNote();
        showRanges(null, null);
        return;
    }
    const g = geometry(P), C = columns(g), sc = scale(), L = look(), key = pictureKey(g, C, sc, L);
    if (repaintDue || key !== picKey || !pic) repaint(g, C, sc, L, key);
    drawFloor(c, P, g, C.ax);
    const smooth = c.imageSmoothingEnabled;
    c.imageSmoothingEnabled = false;
    c.drawImage(pic.cv, P.m.l, P.m.t, g.W / g.dpr, g.H / g.dpr);
    c.imageSmoothingEnabled = smooth;
    drawLabels(c, P, g, C.ax, sc, context.unit || "dBFS");
    if (context.held) P.held();
    else if (performance.now() - lastRowsAt > Math.max(3000, 3000 * src.rowInterval)) P.stale("no new row for 3 s");
    P.frame("", "");
    showInfo(g);
    showNote();
    showRanges(C.ax, sc);
}

// ---- the side panel ---------------------------------------------------------------------------------------------------

// The level lists in the units the main page shows, as its spectrogram's (app.js, relabel): each value plus the shift.
function relabel() {
    const shift = context ? context.shift : 0, unit = context ? context.unit : "dBFS";
    for (const id of ["wf-floor", "wf-top", "wf-bottom"]) {
        for (const o of $(id).options || []) {
            if (o.value === "none") continue;
            const t = `${parseFloat(o.value) + shift} ${unit}`;
            if (o.text !== t) o.text = t;
        }
    }
    refreshTop();
    refreshBottom();
}

// The Ranges panel's Top and Bottom steps (interfaces.md, Section 9.2) go through their lists, as the main page's
// spectrogram's do (app.js, spectralScale), a typed value among them (typedOption). fixed: while it holds, the control
// shows a dash and its buttons are off, as Bottom on a linear Level axis.
function listScale(id, fixed) {
    const select = $(id), sorted = () => Array.from(select.options).sort((a, b) => Number(a.value) - Number(b.value));
    return scaleControl(id, {
        values: () => sorted().map((_, i) => i + 1),
        get: () => sorted().findIndex(o => o.value === select.value) + 1,
        set: pos => setField(select, sorted()[pos - 1].value),
        text: pos => {
            const o = sorted()[pos - 1];
            return o ? (o.text || o.value).split(" ")[0] : "-";
        },
        fixed: fixed || (() => false),
        fixedText: "–",
    });
}
const linearLevels = () => $("wf-laxis").value === "lin";
const refreshTop = listScale("wf-top"), refreshBottom = listScale("wf-bottom", linearLevels);

// A level typed in Y's from or to that is not one of Top's or Bottom's 20 dB steps: the list takes it as an option of
// its own (marked typed, labelled by relabel), chosen at once, so that the list, its steps and the browser's keeping of
// it (data-persist) hold it as they hold the others; it goes once another value is chosen. value: the list's value, in
// dB from the shifted full scale, rounded to 0.01 dB.
function typedOption(sel, value) {
    const v = String(Math.round(value * 100) / 100);
    let opt = Array.from(sel.options).find(o => parseFloat(o.value) === parseFloat(v));
    if (!opt) {
        opt = typeof Option === "function" ? new Option(v, v) : Object.assign(document.createElement("option"),
                                                                                {text: v, value: v});
        opt.dataset.typed = "1";
        const after = Array.from(sel.options).find(o => parseFloat(o.value) > parseFloat(v));
        sel.add(opt, after || null);
    }
    return opt.value;
}
function dropTyped(sel) {
    for (const o of Array.from(sel.options)) if (o.dataset && o.dataset.typed && o.value !== sel.value) o.remove();
}

// The Ranges panel: X's and Z's fields show their range in force, greyed (as placeholders), while they are empty; Y's
// fields always show the level scale in the units shown: in dB, Bottom and Top (each list's value plus the shift); on a
// linear Level axis, Y's from (linFrom) and Top's amplitude, in the linear unit. A field being typed in is left alone.
// The message line names a range that is not taken.
const fieldNum = v => (Number.isFinite(v) ? String(Number(v.toPrecision(6))) : "");
function showField(id, value, placeholder) {
    const el = $(id);
    if (document.activeElement === el) return;
    if (placeholder) { if (el.placeholder !== value) el.placeholder = value; }
    else if (el.value !== value) el.value = value;
}
function showRanges(ax, sc) {
    if (ax) { showField("wf-xlo", fieldNum(ax.fmin), true); showField("wf-xhi", fieldNum(ax.fmax), true); }
    const z = zRange();
    showField("wf-zlo", fieldNum(z.from), true);
    showField("wf-zhi", fieldNum(z.to), true);
    const s = sc || scale(), unit = s.lin ? s.unit : (context ? context.unit : "dBFS");
    showField("wf-ylo", fieldNum(s.lin ? s.aFrom : s.bottom), false);
    showField("wf-yhi", fieldNum(s.lin ? s.aTop : s.top), false);
    say("wf-y-label", `Y (${unit})`);
    const notes = yNote ? [yNote] : [];
    if (context && xRange().bad) notes.push("X: from lies at or above to; the main page's range is drawn.");
    if (z.bad) notes.push("Z: from lies at or above to; the whole stack is drawn.");
    if (s.lin && linFrom > 0 && !(linFrom < s.aTop)) notes.push("Y: from lies at or above Top's amplitude; zero is drawn.");
    say("wf-range-msg", notes.join(" "));
}

// Y typed: in dB, from sets Bottom and to sets Top, each a value of its list or a typed one, which must keep from below
// to; on a linear Level axis, from sets linFrom (from zero to below Top's amplitude) and to sets Top to the level of that
// amplitude, 20 log10(A / A_ref), above zero only. A value not taken is put back.
function takeY(which) {
    const v = num(which === "lo" ? "wf-ylo" : "wf-yhi"), s = scale(), shift = context ? context.shift : 0;
    let ok = Number.isFinite(v);
    if (ok && s.lin) {
        if (which === "lo") { ok = v >= 0 && v < s.aTop; if (ok) linFrom = v; }
        else {
            const L = linearOf(context ? context.unit : "dBFS");
            ok = v > 0 && v > s.aFrom;
            if (ok) setField($("wf-top"), typedOption($("wf-top"), 20 * Math.log10(v / L.ref) - shift));
        }
    } else if (ok) {
        ok = which === "lo" ? v < s.top : v > s.bottom;
        const id = which === "lo" ? "wf-bottom" : "wf-top";
        if (ok) setField($(id), typedOption($(id), v - shift));
    }
    yNote = ok ? "" : which === "lo" ? "Y: from must lie below to; not taken." : "Y: to must lie above from; not taken.";
    repaintDue = true;
    $(which === "lo" ? "wf-ylo" : "wf-yhi").blur?.();
    requestDraw.now("wf");
}
for (const [id, which] of [["wf-ylo", "lo"], ["wf-yhi", "hi"]]) $(id).addEventListener("change", () => takeY(which));

// Auto: X and Z back to empty (the main page's range, the whole stack), Y back to the lists' defaults (Top 0 and Bottom
// -140, from the shifted full scale) and to zero on a linear Level axis.
function autoRange(ids) {
    for (const id of ids) { $(id).value = ""; $(id).dispatchEvent(new Event("change")); }
}
$("wf-x-auto").addEventListener("click", () => autoRange(["wf-xlo", "wf-xhi"]));
$("wf-z-auto").addEventListener("click", () => autoRange(["wf-zlo", "wf-zhi"]));
$("wf-y-auto").addEventListener("click", () => {
    linFrom = 0;
    for (const id of ["wf-top", "wf-bottom"]) {
        const sel = $(id), dflt = Array.from(sel.options).find(o => o.defaultSelected);
        if (dflt) setField(sel, dflt.value);
    }
    repaintDue = true;
    requestDraw.now("wf");
});
// A level kept in the browser that is not one of the list's steps (a typed one): the list takes it as an option before
// header.js, which loads after this script, sets the kept values.
function restoreTyped() {
    for (const id of ["wf-top", "wf-bottom"]) {
        try {
            const v = localStorage.getItem(`scm-ui:${location.pathname.replace(/\/+$/, "") || "/"}:${id}`);
            if (v !== null && Number.isFinite(parseFloat(v))) typedOption($(id), parseFloat(v));
        } catch (_) { /* no storage: the defaults */ }
    }
}
restoreTyped();

// Slices wanted from the rows the main page keeps: N slices of `every` rows. why "every": the slices' spacing changed,
// so the answer is taken whatever it holds; "more": more slices are wanted, so it is taken only if it fills more. The
// hello goes out once the page's script and the restored settings have run (helloSoon), not once per setting.
function wantHistory(why) {
    historyWant = N();
    historyWhy = why;
    historySeq++;
    helloSoon();
}
function helloSoon() {
    if (helloQueued) return;
    helloQueued = true;
    setTimeout(() => { helloQueued = false; hello(); }, 0);
}

for (const id of ["wf-slices", "wf-every", "wf-angle", "wf-height", "wf-draw", "wf-colour", "wf-cmap", "wf-faxis",
                  "wf-laxis", "wf-floor", "wf-top", "wf-bottom", "wf-xlo", "wf-xhi", "wf-zlo", "wf-zhi"]) {
    $(id).addEventListener("change", () => {
        if (id === "wf-every") wantHistory("every");
        else if (id === "wf-slices") {
            if (slices.length > keepCount()) slices.length = keepCount();
            if (slices.length < N()) wantHistory("more");
        }
        if (id === "wf-top" || id === "wf-bottom") { dropTyped($(id)); relabel(); }
        $("wf-cmap-row").hidden = $("wf-colour").value !== "map";
        $("wf-bottom").disabled = linearLevels();
        repaintDue = true;
        refreshTop();
        refreshBottom();
        requestDraw("wf");
    });
}
$("wf-clear").addEventListener("click", () => {  // the stack starts again from the next row
    slices = [];
    sinceSlice = 0;
    brkSince = false;
    historyWant = 0;
    repaintDue = true;
    requestDraw.now("wf");
});

// ---- the opener -------------------------------------------------------------------------------------------------------

const CONTEXT_KEYS = ["rate", "off", "shift", "unit", "fLo", "fHi", "fftWindow", "held"];
function takeContext(m) {
    const next = {};
    for (const k of CONTEXT_KEYS) next[k] = m[k];
    if (!(next.rate > 0)) return;
    // the window opens with the main page's spectrogram Level axis (framework_plan.md, Section 96.11, G2); changed
    // here it stays the window's until the window opens again
    if (!context && (m.laxis === "lin" || m.laxis === "db") && $("wf-laxis").value !== m.laxis) setField($("wf-laxis"), m.laxis);
    const changed = !context || CONTEXT_KEYS.some(k => context[k] !== next[k]);
    if (context && (next.unit !== context.unit || next.shift !== context.shift)) linFrom = 0;  // another linear unit
    context = next;
    if (changed) { relabel(); requestDraw("wf"); }
}

const sameSource = m => !!src && src.bins === m.bins && src.dx === m.dx && src.rowInterval === m.rowInterval &&
    src.channel === m.channel;

// Rows from the main page. The answer to the request in force holds the slices themselves, the oldest first: it
// rebuilds the stack (with "more" only if it holds more slices than the stack). New rows add a slice at every
// `every`-th row, marked when a row since the slice before follows a break; rows of other settings (bins, bin width,
// row interval, channel) start the stack again.
function takeRows(m) {
    if (!(m.data instanceof Float32Array) || !(m.flags instanceof Uint8Array) || !(m.bins > 1) ||
        m.data.length !== m.rows * m.bins || m.flags.length !== m.rows) return;
    takeContext(m);
    if (m.history) {
        if (m.seq !== historySeq || historyWant === 0) return;  // an older request's answer, or one cleared
        historyWant = 0;
        if (historyWhy === "more" && sameSource(m) && m.rows <= slices.length) return;
        src = {bins: m.bins, dx: m.dx, rowInterval: m.rowInterval, channel: m.channel};
        slices = [];
        for (let j = m.rows - 1; j >= 0 && slices.length < N(); j--)
            slices.push({data: m.data.slice(j * m.bins, (j + 1) * m.bins), brk: (m.flags[j] & 1) !== 0});
        sinceSlice = 0;
        brkSince = false;
        repaintDue = true;
        if (m.rows) { lastRowsAt = lastSliceAt = performance.now(); stoppedDrawn = false; }
        requestDraw("wf");
        return;
    }
    if (!sameSource(m)) {
        src = {bins: m.bins, dx: m.dx, rowInterval: m.rowInterval, channel: m.channel};
        slices = [];
        sinceSlice = 0;
        brkSince = false;
        repaintDue = true;
    }
    if (m.rows) lastRowsAt = performance.now();
    for (let j = 0; j < m.rows; j++) {
        if (m.flags[j] & 1) brkSince = true;
        if (++sinceSlice < every()) continue;
        addSlice({data: m.data.slice(j * m.bins, (j + 1) * m.bins), brk: brkSince});
        sinceSlice = 0;
        brkSince = false;
    }
    requestDraw("wf");
}

window.addEventListener("message", ev => {
    if (ev.origin !== location.origin || !ev.data || typeof ev.data !== "object") return;
    if (ev.data.type === "scm-wf-rows") takeRows(ev.data);
    else if (ev.data.type === "scm-wf-context") takeContext(ev.data);
});

// Whether the window was opened by a page, kept from the start: a browser may give `window.opener` as null once that
// page is closed, and a closed main page is then told apart from no main page by this.
const hadOpener = !!window.opener;
function hello() {
    if (window.opener && !window.opener.closed) {
        openerNote = "";
        try {
            window.opener.postMessage({type: "scm-wf-hello", seq: historySeq, slices: historyWant, every: every()},
                                      location.origin);
        } catch (_) { /* opener gone */ }
    } else {
        // the main page is closed (not reloaded: a reload keeps the opener open): this window closes with it, and
        // the message stays where the browser keeps the window open
        if (hadOpener) window.close();
        openerNote = hadOpener ? "The main page is closed: no new rows come." :
            "This window was not opened from the main page: open it from the main page's spectrogram (its 3D button).";
    }
    showNote();
}
wantHistory("every");
setInterval(() => {
    hello();
    // the slices stopped: every slice drawn again once, as the SR785 draws its records again when paused
    if (!stoppedDrawn && slices.length && performance.now() - lastSliceAt > 1000) { stoppedDrawn = true; repaintDue = true; }
    if (src) requestDraw("wf");  // the stale mark after 3 s without a row
}, 1000);
window.addEventListener("pagehide", () => {
    if (window.opener && !window.opener.closed) {
        try { window.opener.postMessage({type: "scm-wf-bye"}, location.origin); } catch (_) { /* opener gone */ }
    }
});
$("wf-cmap-row").hidden = $("wf-colour").value !== "map";
$("wf-bottom").disabled = linearLevels();
relabel();
requestDraw("wf");
