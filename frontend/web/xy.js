"use strict";
// The X–Y display (notes/framework/framework_plan.md, Section 76; interfaces.md, Section 33): one input against
// another, sample by sample, from the main page's scope. The main page opens this page in a window of its own
// (/static/xy.html) and hands it every scope trace it receives with window.postMessage, with each channel's factor and
// unit as it shows them (app.js, the X–Y window). This page never asks the gateway for traces: the scope's settings,
// the number of points included, are shared by every page, and the main page asks for every frame while this window is
// open. It says hello to its opener once a second; the main page forwards traces while the hellos come. It closes
// with the main page, and stays open across a reload of it.
//
// Its persistence, a colour-graded picture of every frame of the stream, is computed in the engine (Section 33.5): the
// settings go with each hello, the main page passes them to the gateway, and the pictures come back the same way.
//
// Messages, both ways at this origin only:
//   to the opener    {type: "scm-xy-hello", grade} once a second and at once when the persistence's settings change
//                    (grade: {on, length_by, length, width, height, x, y, x_range, y_range, seq} in FS, or null when
//                    off), {type: "scm-xy-bye"} when the window closes
//   from the opener  {type: "scm-xy-trace", channels, points, minmax, x0, dx, rate, data (Float32Array, channel after
//                    channel), factors (per channel, values = data * factor), units (per channel), stopped, held,
//                    gradeMessage}, and {type: "scm-xy-picture", w, h, bytes (Uint8Array, row by row from the top),
//                    fade, rate, rowFirst, rowEnd, generation, records, framesHeld, seq, x0, dx}

const $ = id => document.getElementById(id);
// This window has no connection of its own: the header writes the gateway's status from its own (header.js).
globalThis.scmStatusFromHeader = true;
const XY_MAX_FRAMES = 131072;  // the gateway takes at most 65 536 pixels, the engine sends 2 points a pixel unreduced
let trace = null;           // the newest trace message
let lastTraceAt = 0;        // performance.now() of its arrival
let autoX = null, autoY = null, autoKey = "";  // the auto ranges kept between traces (autoRange's hysteresis)
let drawn = null;           // the axes of the last draw: {x: [a, b], y: [c, d], px, py} for the cursor readout
let home = null;            // the ranges before any zoom of the last draw, {x, y, equal}, for the scale controls
let hoverAt = null;         // the pointer over the plot area, CSS pixels from the canvas's left and top
let openerNote = "";        // the side panel's message about the main page (hello), shown before unitsNote
let unitsNote = "";         // its message about equal scales the units do not allow (draw)

const plot = new Plot($("xy"), 18, () => requestDraw.now("xy"), {keepAxes: true});
const zoom = zoomButtons("xy", new Zoom(plot, {equal: true, onChange: () => requestDraw("xy")}));
const requestDraw = ScmDisplay.scheduler(["xy"], () => draw());

// ---- the channels ---------------------------------------------------------------------------------------------------

// The X and Y lists follow the trace's channel count; a choice kept in the browser (data-persist) stays while that
// channel exists. Defaults: input 1 along X, input 2 along Y.
// The X and Y lists: the active inputs (framework_plan.md, Section 145.12), an input in use that they leave out kept and
// marked "(not active)" (Section 145.13); built again only when what they offer changes.
function channelLists(n) {
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                      : Array.from({length: n}, (_, c) => c + 1)).map(c => c - 1);
    for (const [id, dflt] of [["xy-x", 0], ["xy-y", Math.min(1, n - 1)]]) {
        const sel = $(id);
        const keep = sel.value !== "" ? parseInt(sel.value, 10)
                                      : (sel.dataset.restored ? parseInt(sel.dataset.restored, 10) : dflt);
        const extra = Number.isFinite(keep) && keep >= 0 && keep < n && !act.includes(keep) ? keep : -1;
        const key = `${n}|${act.join(",")}|${extra}`;
        if (sel.dataset.chans === key) continue;
        sel.dataset.chans = key;
        const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
        sel.replaceChildren(...all.map(c => new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`,
                                                       String(c))));
        sel.value = String(all.includes(keep) ? keep : all.includes(dflt) ? dflt : (all[0] ?? 0));
    }
}
const inputOf = axis => parseInt($(axis === "x" ? "xy-x" : "xy-y").value, 10);
const unitOf = axis => (trace && trace.units[inputOf(axis)]) || "";

// ---- the ranges -----------------------------------------------------------------------------------------------------

// The range of a series of values: [min, max] of the finite ones, or null.
function bounds(v) {
    let lo = Infinity, hi = -Infinity;
    for (let i = 0; i < v.length; i++) {
        const a = v[i];
        if (a < lo) lo = a;
        if (a > hi) hi = a;
    }
    return lo <= hi ? [lo, hi] : null;
}

// Equal scales: one unit takes the same number of pixels on both axes. Both ranges keep their centres and the axis
// that needs more units per pixel sets the scale; the other widens (as the FRA page's Nyquist plot does).
function equalize(x, y, pw, ph) {
    const cx = (x[0] + x[1]) / 2, cy = (y[0] + y[1]) / 2;
    const u = Math.max((x[1] - x[0]) / pw, (y[1] - y[0]) / ph);
    return {x: [cx - u * pw / 2, cx + u * pw / 2], y: [cy - u * ph / 2, cy + u * ph / 2], u};
}

// The auto range of one axis, {lo, hi}: the trace's extent with 5 % room either side, its ends rounded out to a grid
// step of 1, 2 or 5 times a power of ten (niceStep, about 8 steps over the extent), so that the trace fills most of the
// axis. (The shared niceRange spans a fixed 8 steps, as the scope's grid needs, which can leave a trace 40 % of the
// axis: +-0.8 gets +-2, here +-1.0.) As niceRange does, the last range is kept while the trace stays inside it and
// fills a third of it, so that the axes do not move with every trace, and a flat trace gets 1 % of its value either
// side.
function autoRange(lo, hi, prev) {
    if (!(hi - lo > 1e-9 * Math.max(Math.abs(lo), Math.abs(hi)))) {
        const pad = lo !== 0 ? Math.abs(lo) * 0.01 : 1e-5;
        lo -= pad; hi += pad;
    }
    if (prev && prev.lo <= lo && prev.hi >= hi && hi - lo >= (prev.hi - prev.lo) / 3) return prev;
    const room = (hi - lo) * 0.05, step = niceStep(hi - lo + 2 * room, 8);
    return {lo: Math.floor((lo - room) / step) * step, hi: Math.ceil((hi + room) / step) * step};
}

// ---- the scale controls ---------------------------------------------------------------------------------------------
// The heading's x and y controls (interfaces.md, Section 9.2): each axis Auto or ±v about zero, v stepping through 1,
// 2 and 5 times a power of ten in the axis's unit (FS, V or Pa, as the main page shows it), from 1e-9 to 10, as the
// Lock-in page's y scale does. On equal scales the two act as one: v sets the plot's shorter axis and the longer one
// follows at 1:1, and its box shows its own half-range. While the side panel's Range is By hand, its four values are in
// force and the boxes show each axis's half-width; a press of − or + (or Auto) goes back to the heading's scales, the
// pressed axis from its half-width to the next value, the other at the value at or above its own half-width. Another
// unit on either axis sets both back to Auto. The values are not kept: a reloaded window starts at Auto.
const SCALE_VALUES = steps125(1e-9, 10);
let scaleX = "auto", scaleY = "auto", scaleEq = "auto";
let scaleUnits = "";  // the axes' units the values were set in
const byHand = () => $("xy-range").value === "hand";
const equalOn = () => $("xy-scale").value === "equal" && !!trace && unitOf("x") === unitOf("y");
const shorterAxis = () => (plot.pw <= plot.ph ? "x" : "y");
const longRatio = () => Math.max(plot.pw, plot.ph) / Math.max(1, Math.min(plot.pw, plot.ph));
function handHalf(axis) {
    const lo = parseFloat($(axis === "x" ? "xy-xlo" : "xy-ylo").value), hi = parseFloat($(axis === "x" ? "xy-xhi" : "xy-yhi").value);
    return Number.isFinite(lo) && Number.isFinite(hi) && hi > lo ? (hi - lo) / 2 : NaN;
}
function scaleText(axis, v) {
    const p = CalUnits.prefix(Math.abs(v), unitOf(axis));
    return `±${Number((v / p.scale).toPrecision(3))} ${p.unit}`.trim();
}
const atOrAbove = v => SCALE_VALUES.find(s => s >= v * (1 - 1e-9)) ?? SCALE_VALUES[SCALE_VALUES.length - 1];
function scaleOptions(axis) {
    return {
        values: () => SCALE_VALUES,
        get() {
            if (byHand()) {
                const h = handHalf(axis);
                return Number.isFinite(h) ? h : "auto";
            }
            return equalOn() ? scaleEq : axis === "x" ? scaleX : scaleY;
        },
        set(v) {
            const other = axis === "x" ? "y" : "x";
            if (byHand()) {  // leaving By hand: the other axis at the value at or above its half-width
                const h = handHalf(other);
                if (axis === "x") scaleY = Number.isFinite(h) ? atOrAbove(h) : "auto";
                else scaleX = Number.isFinite(h) ? atOrAbove(h) : "auto";
                $("xy-range").value = "auto";
                $("xy-range").dispatchEvent(new Event("change"));
            }
            if (equalOn()) scaleEq = v;
            else if (axis === "x") scaleX = v;
            else scaleY = v;
            zoom.home();
            requestDraw("xy");
        },
        // on equal scales the longer axis shows its own half-range: v times the plot's aspect, or with Auto the value
        // at or above its own half-range, as every Auto box shows (interfaces.md, Section 9.2)
        text(v) {
            if (equalOn() && !byHand() && axis !== shorterAxis()) {
                if (scaleEq === "auto" && home) {
                    const r = axis === "x" ? home.x : home.y;
                    return scaleText(axis, atOrAbove((r[1] - r[0]) / 2));
                }
                return scaleText(axis, v * longRatio());
            }
            return scaleText(axis, v);
        },
        // with Auto in force, the half-range Auto draws now: the axis's own, or on equal scales the shorter axis's
        auto() {
            if (!home) return null;
            const a = equalOn() ? shorterAxis() : axis, r = a === "x" ? home.x : home.y;
            return (r[1] - r[0]) / 2;
        },
    };
}
const refreshX = scaleControl("xy-x-scale", scaleOptions("x"));
const refreshY = scaleControl("xy-y-scale", scaleOptions("y"));

// The ranges before any zoom: by hand (the side panel's four values), or each axis Auto (autoRange over the trace) or
// ±v as the heading sets it; then equal scales where asked and both axes share one unit.
function homeRanges(samples, ux, uy) {
    const asked = $("xy-scale").value === "equal", equal = asked && ux === uy;
    let x, y;
    if (byHand()) {
        const val = id => parseFloat($(id).value);
        x = [val("xy-xlo"), val("xy-xhi")];
        y = [val("xy-ylo"), val("xy-yhi")];
        for (const r of [x, y]) {
            if (!(Number.isFinite(r[0]) && Number.isFinite(r[1]) && r[1] > r[0])) return {error: "By hand: each axis needs a lower value below its upper one."};
        }
    } else {
        const key = `${$("xy-x").value}|${$("xy-y").value}|${ux}|${uy}|${$("xy-scale").value}`;
        if (key !== autoKey) { autoX = autoY = null; autoKey = key; }
        const vx = equal ? scaleEq : scaleX, vy = equal ? scaleEq : scaleY;
        if (vx === "auto" || vy === "auto") {
            // Keep the sample bounds. The axes still follow Auto hysteresis,
            // manual settings and the current aspect ratio on every draw.
            if (!samples.bounds) samples.bounds = [bounds(samples.xv), bounds(samples.yv)];
            const [bx, by] = samples.bounds;
            if (!bx || !by) return {error: "The trace holds no finite value."};
            autoX = autoRange(bx[0], bx[1], autoX);
            autoY = autoRange(by[0], by[1], autoY);
        }
        // on equal scales with a value, ±v on both before equalizing: the shorter axis keeps ±v, the longer widens
        x = vx === "auto" ? [autoX.lo, autoX.hi] : [-vx, vx];
        y = vy === "auto" ? [autoY.lo, autoY.hi] : [-vy, vy];
    }
    const r = equal ? equalize(x, y, plot.pw, plot.ph) : {x, y};
    return {x: r.x, y: r.y, equal, unitsDiffer: asked && ux !== uy};
}

// ---- the persistence, computed in the engine ----------------------------------------------------------------------
// Settings from the side panel and from the axes drawn (interfaces.md, Section 33.5): the picture covers the view, its
// size is the plot area's in CSS pixels (the width a multiple of 4; 16 to 1600 by 16 to 800, drawn stretched to the
// plot beyond that), and its ranges are the axes in full scale, the axes divided by each channel's factor. Each change
// gets a new number (seq), which the pictures carry back, so that a picture of older settings is not shown.
let gradeSeq = 0;
let gradeKey = "";        // the settings last numbered, as JSON text without the number
let grade = null;         // the settings in force with their number, or null while off
let picture = null;       // the newest picture of the settings in force (scm-xy-picture), with `arrived`
let heldFade = null;      // the fade at which a held trace stopped the picture's fade
let gradeWanted = false;  // the panel's On and Off (the user's choice: three buttons, On, Off and Clear); not kept
const gradeOn = () => gradeWanted;
// Turning the persistence on holds the axes (the user's choice, framework_plan.md, Section 76.8): an axis on Auto
// would restart the picture at each new fit, which a fluctuating signal makes several times a second, so each axis on
// Auto takes the 1-2-5 value at or above the extent from zero of the range Auto drew last, which holds that range. On
// equal scales the shared value is the one that holds both axes. The picture then restarts only on a deliberate change:
// a step, Auto pressed again, a zoom, By hand, another input or a new window size. Clear holds them again from a
// fresh fit.
let holdPending = false;  // the axes are to be held at the next draw that has ranges (On, Clear)
function holdAxes() {
    if (!home || byHand()) return;
    const far = r => Math.max(Math.abs(r[0]), Math.abs(r[1]));
    if (home.equal) {
        if (scaleEq !== "auto") return;
        const s = shorterAxis(), rs = s === "x" ? home.x : home.y, rl = s === "x" ? home.y : home.x;
        scaleEq = atOrAbove(Math.max(far(rs), far(rl) / longRatio()));
    } else {
        if (scaleX === "auto") scaleX = atOrAbove(far(home.x));
        if (scaleY === "auto") scaleY = atOrAbove(far(home.y));
    }
}

function gradeUpdate(view, kx, ky) {
    if (!gradeOn() || !view || !trace) {
        if (grade !== null) { grade = null; gradeKey = ""; picture = null; hello(); }
        return;
    }
    const fs = (r, k) => { const a = r[0] / k, b = r[1] / k; return a < b ? [a, b] : [b, a]; };
    const P = plot, v = $("xy-persist-length").value;
    const s = {on: true, length_by: v === "inf" ? "infinite" : "seconds", length: v === "inf" ? 2 : parseFloat(v),
               width: Math.min(1600, Math.max(16, Math.floor(P.pw / 4) * 4)), height: Math.min(800, Math.max(16, Math.round(P.ph))),
               x: inputOf("x"), y: inputOf("y"), x_range: fs(view.x, kx), y_range: fs(view.y, ky)};
    const key = JSON.stringify(s);
    if (key === gradeKey) return;
    gradeKey = key;
    grade = Object.assign(s, {seq: ++gradeSeq});
    picture = null;
    hello();  // at once, not only at the next of the hellos once a second
}

// The colour tables of 256 entries, as the main page's persistence colours a channel (app.js, persistTable): the
// channel's colour with opacity v / 255 (v the byte, 255 sqrt of the pixel's share of the brightest), or the colour
// map's entry for the share s = (v / 255)^2 with opacity min(1, s / 0.2), so that pixels below a fifth of the
// brightest fade into the background. Byte 0 stays transparent.
const gradeTables = new Map(), rgbCache = new Map();
function cssRgb(color) {  // [r, g, b] of a CSS colour, as app.js's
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
function gradeTable(colour, mapName, yi) {
    const rgb = colour === "map" ? null : cssRgb(cssVar(TRACES[yi % TRACES.length]));
    const key = colour === "map" ? `map:${mapName}` : `rgb:${rgb.join(",")}`;
    let t = gradeTables.get(key);
    if (t) return t;
    const map = COLORMAPS[mapName] || COLORMAPS.viridis, px = new Uint8ClampedArray(4 * 256);
    for (let v = 1; v < 256; v++) {
        const o = 4 * v;
        if (colour === "map") {
            const s = (v / 255) * (v / 255), e = map[Math.min(255, Math.round(s * 255))];
            px[o] = 255 * e[0]; px[o + 1] = 255 * e[1]; px[o + 2] = 255 * e[2];
            px[o + 3] = 255 * Math.min(1, s / 0.2);
        } else {
            px[o] = rgb[0]; px[o + 1] = rgb[1]; px[o + 2] = rgb[2]; px[o + 3] = v;
        }
    }
    t = new Uint32Array(px.buffer);
    gradeTables.set(key, t);
    return t;
}

// The picture faded to now: F(t) = F exp(-rate t), t the seconds since it came (Section 24.5), stopped where Hold
// (a held trace) found it, as the main page's persistence stops; a stopped scope does not stop it, since the engine's
// picture counts every frame, triggered or not. A byte b is shown through the table's entry round(b sqrt(F(t))). The
// image is coloured again only when the picture, the colouring or that index map changes. Returns whether the
// picture still fades.
let gradeImage = null;  // {cv, cx, img, px, picture, key}
const gradeIndex = new Uint8Array(256);
function drawPicture(P, yi) {
    const pic = picture;
    let F = pic.fade;
    if (pic.rate > 0) F *= Math.exp(-pic.rate * (performance.now() - pic.arrived) / 1000);
    if (trace && trace.held) {
        if (heldFade === null) heldFade = F;
        F = heldFade;
    } else heldFade = null;
    const g = Math.sqrt(Math.max(0, F)), m = gradeIndex;
    for (let i = 0; i < 256; i++) m[i] = Math.round(i * g);
    const colour = $("xy-colour").value, mapName = $("xy-cmap").value;
    const key = `${colour}|${mapName}|${yi}|${m.join(",")}`;
    if (!gradeImage || gradeImage.cv.width !== pic.w || gradeImage.cv.height !== pic.h) {
        const cv = document.createElement("canvas");
        cv.width = pic.w;
        cv.height = pic.h;
        const cx = cv.getContext("2d"), img = cx.createImageData(pic.w, pic.h);
        gradeImage = {cv, cx, img, px: new Uint32Array(img.data.buffer), picture: null, key: ""};
    }
    const G = gradeImage;
    if (G.picture !== pic || G.key !== key) {
        const table = gradeTable(colour, mapName, yi), b = pic.bytes, px = G.px, W = pic.w;
        px.fill(0);
        for (let i = pic.rowFirst * W, e = pic.rowEnd * W; i < e; i++) if (b[i]) px[i] = table[m[b[i]]];
        G.cx.putImageData(G.img, 0, 0);
        G.picture = pic;
        G.key = key;
    }
    const c = P.ctx, smooth = c.imageSmoothingEnabled;
    c.imageSmoothingEnabled = false;
    c.drawImage(G.cv, P.m.l, P.m.t, P.pw, P.ph);
    c.imageSmoothingEnabled = smooth;
    return pic.rate > 0 && heldFade === null && Math.round(255 * g) > 0;
}

// ---- drawing --------------------------------------------------------------------------------------------------------

// The multiples of step from a to b, as linearTicks gives them for its own step.
function ticksAt(a, b, step) {
    const values = [];
    for (let v = Math.ceil(a / step - 1e-9) * step; v <= b + step * 1e-9; v += step) values.push(Math.abs(v) < step * 1e-9 ? 0 : v);
    return {step, values};
}

function say(id, text) {
    const el = $(id);
    if (el.textContent !== text) el.textContent = text;
}

// The side panel's one message line: the main page's state first, since without it no new trace comes.
function showNote() {
    say("xy-message", openerNote || unitsNote);
}

// A persistence fade can paint the same trace many times. Keep just one pair
// and reuse its storage on the next acquisition, even if the axes have changed.
let converted;
function traceSamples(xi, yi, kx, ky) {
    const n = trace.points, prev = converted;
    if (prev && prev.trace === trace && prev.xi === xi && prev.yi === yi && prev.kx === kx && prev.ky === ky)
        return prev;
    const reuse = prev && prev.xv.length === n;
    const xv = reuse ? prev.xv : new Float64Array(n), yv = reuse ? prev.yv : new Float64Array(n);
    for (let i = 0; i < n; i++) {
        xv[i] = trace.data[xi * n + i] * kx;
        yv[i] = trace.data[yi * n + i] * ky;
    }
    converted = {trace, xi, yi, kx, ky, xv, yv};
    return converted;
}

function draw() {
    const P = plot, c = P.ctx;
    if (!P.visible) return;
    const nothing = text => {
        P.m.l = 60;
        P.begin();
        P.frame("", "");
        P.message(text);
        drawn = null;
        home = null;
        say("xy-cursor", "");
        say("xy-trace", "");  // the frames and rms would describe a trace not shown
        say("xy-stats", "");
        unitsNote = "";
        showNote();
        refreshX();
        refreshY();
    };
    if (!trace) {
        nothing(window.opener ? "Waiting for a trace from the main page" :
            "Open the X–Y display from the main page's scope (its X–Y button)");
        return;
    }
    // A trace of minima and maxima cannot be drawn one input against another; with the persistence on, the engine's
    // picture is drawn instead, which has every frame, and the trace sets only the auto ranges.
    if (trace.minmax && !gradeOn()) {
        nothing(`The trace has more than ${String(XY_MAX_FRAMES).replace(/\B(?=(\d{3})+$)/g, " ")} frames: ` +
            "shorten the main page's time span");
        return;
    }
    const n = trace.points, xi = inputOf("x"), yi = inputOf("y");
    if (!(xi < trace.channels && yi < trace.channels)) { nothing("No such input in the trace"); return; }
    const kx = trace.factors[xi], ky = trace.factors[yi], ux = trace.units[xi], uy = trace.units[yi];
    if (`${ux}|${uy}` !== scaleUnits) {  // another unit: the heading's values meant other quantities
        scaleX = scaleY = scaleEq = "auto";
        scaleUnits = `${ux}|${uy}`;
    }
    const samples = traceSamples(xi, yi, kx, ky), {xv, yv} = samples;
    if (holdPending && gradeOn() && home) {  // the persistence turned on: hold the ranges of the last draw
        holdAxes();
        holdPending = false;
    }
    const hr = homeRanges(samples, ux, uy);
    if (hr.error) { nothing(hr.error); return; }
    const first = home === null;
    home = hr;
    if (first && holdPending) { requestDraw("xy"); }  // the first ranges: held at the next draw, before any setting
    zoom.equal = hr.equal;
    const view = zoom.view({x: hr.x, y: hr.y});
    const [x0, x1] = view.x, [y0, y1] = view.y;
    const px = CalUnits.prefix(Math.max(Math.abs(x0), Math.abs(x1)), ux);
    const py = CalUnits.prefix(Math.max(Math.abs(y0), Math.abs(y1)), uy);
    // equal scales: one grid step on both axes, so that the grid's cells are square; otherwise a step of its own
    const wx = x1 - x0, wy = y1 - y0;
    const step = hr.equal ? niceStep(Math.max(wx, wy), 8) : 0;
    const tx = hr.equal ? ticksAt(x0, x1, step) : linearTicks(x0, x1, 6),
        ty = hr.equal ? ticksAt(y0, y1, step) : linearTicks(y0, y1, 6);
    const yLabels = ty.values.map(v => fmt(v / py.scale, ty.step / py.scale));
    P.m.l = labelMargin(P, yLabels, 60, `${py.unit}|${$("xy-range").value}|${view.yZoomed ? "zoom" : "home"}`);
    P.begin();
    const X = v => (v - x0) / wx * P.pw, Y = v => (y1 - v) / wy * P.ph;
    for (const v of tx.values) P.gridX(X(v), fmt(v / px.scale, tx.step / px.scale));
    ty.values.forEach((v, k) => P.gridY(Y(v), yLabels[k]));
    if (!(holdPending && gradeOn())) gradeUpdate(view, kx, ky);  // not with ranges that are about to be held
    P.clip();
    c.strokeStyle = cssVar("--zero");  // the zero lines, where the ranges hold them
    c.lineWidth = 1;
    if (x0 < 0 && x1 > 0) { const zx = lineAt(P.m.l + X(0), P.dpr); c.beginPath(); c.moveTo(zx, P.m.t); c.lineTo(zx, P.m.t + P.ph); c.stroke(); }
    if (y0 < 0 && y1 > 0) { const zy = lineAt(P.m.t + Y(0), P.dpr); c.beginPath(); c.moveTo(P.m.l, zy); c.lineTo(P.m.l + P.pw, zy); c.stroke(); }
    let fading = false;
    if (grade && picture && picture.seq === grade.seq) {
        fading = drawPicture(P, yi);  // the engine's picture of every frame, in place of the trace
    } else if (!trace.minmax) {
        const colour = cssVar(TRACES[yi % TRACES.length]);
        if ($("xy-draw").value === "points") {
            c.fillStyle = colour;
            for (let i = 0; i < n; i++) c.fillRect(P.m.l + X(xv[i]) - 0.75, P.m.t + Y(yv[i]) - 0.75, 1.5, 1.5);
        } else {
            c.strokeStyle = colour;
            c.lineWidth = 1;
            c.beginPath();
            for (let i = 0; i < n; i++) {
                const sx = P.m.l + X(xv[i]), sy = P.m.t + Y(yv[i]);
                if (i === 0) c.moveTo(sx, sy); else c.lineTo(sx, sy);
            }
            c.stroke();
        }
    }
    P.unclip();
    if (trace.held) P.held();
    else if (trace.stopped) P.held("stopped");
    if (performance.now() - lastTraceAt > 3000 && !trace.stopped && !trace.held) P.stale("no new trace for 3 s");
    P.frame(`X, input ${xi + 1} (${px.unit})`, `Y, input ${yi + 1} (${py.unit})`);
    drawn = {x: [x0, x1], y: [y0, y1], px, py};
    if (trace.minmax) {
        say("xy-trace", `${n / 2} pairs of minima and maxima`);
        say("xy-stats", "");
        unitsNote = hr.unitsDiffer ? "Equal scales need one unit on both axes; these axes keep their own." : "";
        showNote();
    } else showStats(samples, n, hr);
    showGrade();
    cursorText();
    refreshX();
    refreshY();
    if (fading) requestDraw("xy");  // the picture fades with time: the next frame the display allows
}

// The trace's frames and span, the rms of each axis about its mean and their correlation coefficient
// r = sum(dx dy) / sqrt(sum(dx^2) sum(dy^2)), which for two sines of one frequency is the cosine of their phase
// difference.
function traceStats({xv, yv}, n) {
    // Centre in a second pass to preserve small variations on a large DC level.
    let mx = 0, my = 0;
    for (let i = 0; i < n; i++) { mx += xv[i]; my += yv[i]; }
    mx /= n; my /= n;
    let sxx = 0, syy = 0, sxy = 0;
    for (let i = 0; i < n; i++) {
        const dx = xv[i] - mx, dy = yv[i] - my;
        sxx += dx * dx; syy += dy * dy; sxy += dx * dy;
    }
    const r = sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : NaN;
    return {rmsX: Math.sqrt(sxx / n), rmsY: Math.sqrt(syy / n), r};
}

function showStats(samples, n, hr) {
    if (!samples.stats) samples.stats = traceStats(samples, n);
    const {rmsX, rmsY, r} = samples.stats;
    const span = n * trace.dx, t = Engineering.time(span);
    say("xy-trace", `${n} frames, ${(span / t.scale).toPrecision(4)} ${t.unit}`);
    const rx = CalUnits.prefix(rmsX, unitOf("x")), ry = CalUnits.prefix(rmsY, unitOf("y"));
    say("xy-stats", `rms X ${(rmsX / rx.scale).toPrecision(4)} ${rx.unit}, Y ${(rmsY / ry.scale).toPrecision(4)} ${ry.unit}` +
        (Number.isFinite(r) ? `, r = ${r.toFixed(4).replace(/^-(0\.0+)$/, "$1")}` : ""));
    unitsNote = hr.unitsDiffer ? "Equal scales need one unit on both axes; these axes keep their own." : "";
    showNote();
}

// The persistence's line: the frames the picture of the settings in force holds, as the engine counts them (its
// frames_held; interfaces.md, Section 33.5): with a length in seconds those of the last length, with an infinite one
// every frame since Clear or the last change of the settings; from a gateway without that count, the frames counted.
// Until that picture comes, the gateway's or the engine's reply to the settings (the main page passes it on with the
// traces), which says why when they were not taken.
function showGrade() {
    const msg = trace && trace.gradeMessage ? trace.gradeMessage : "";
    let text = "";
    if (grade && picture && picture.seq === grade.seq) {
        const held = Number.isFinite(picture.framesHeld);
        const frames = `${Math.round(held ? picture.framesHeld : picture.records).toLocaleString("en-US").replace(/,/g, " ")} frames`;
        text = !held ? `${frames} counted` : grade.length_by === "seconds" ? `${frames} in the last ${grade.length} s`
            : `${frames} since Clear`;
    }
    else if (grade && msg) text = msg;
    else if (grade) text = "waiting for the engine's picture";
    say("xy-persist-info", text);
}

// The values under the pointer, in the axes' units.
function cursorText() {
    if (!drawn || !hoverAt) { say("xy-cursor", ""); return; }
    const P = plot, fx = (hoverAt.x - P.m.l) / P.pw, fy = (hoverAt.y - P.m.t) / P.ph;
    if (fx < 0 || fx > 1 || fy < 0 || fy > 1) { say("xy-cursor", ""); return; }
    const vx = drawn.x[0] + fx * (drawn.x[1] - drawn.x[0]), vy = drawn.y[1] - fy * (drawn.y[1] - drawn.y[0]);
    const sx = (drawn.x[1] - drawn.x[0]) / P.pw / drawn.px.scale, sy = (drawn.y[1] - drawn.y[0]) / P.ph / drawn.py.scale;
    say("xy-cursor", `X ${fmt(vx / drawn.px.scale, sx)} ${drawn.px.unit}, Y ${fmt(vy / drawn.py.scale, sy)} ${drawn.py.unit}`);
}

plot.canvas.addEventListener("pointermove", e => { hoverAt = {x: e.offsetX, y: e.offsetY}; cursorText(); });
plot.canvas.addEventListener("pointerleave", () => { hoverAt = null; cursorText(); });

// ---- the side panel -------------------------------------------------------------------------------------------------

function showHand() {
    $("xy-hand").hidden = !byHand();
    $("xy-xlo-label").textContent = `X from (${unitOf("x")})`;
    $("xy-xhi-label").textContent = `X to (${unitOf("x")})`;
    $("xy-ylo-label").textContent = `Y from (${unitOf("y")})`;
    $("xy-yhi-label").textContent = `Y to (${unitOf("y")})`;
    $("xy-cmap-row").hidden = $("xy-colour").value !== "map";
}
for (const id of ["xy-x", "xy-y", "xy-scale", "xy-range", "xy-draw", "xy-xlo", "xy-xhi", "xy-ylo", "xy-yhi",
                  "xy-persist-length", "xy-colour", "xy-cmap"]) {
    $(id).addEventListener("change", () => {
        if (id === "xy-x" || id === "xy-y" || id === "xy-scale" || id === "xy-range") zoom.home();
        showHand();
        requestDraw("xy");
    });
}
// The persistence's three buttons: On (the axes held at the next draw), Off, and Clear, which sets the heading's axes
// back to Auto, fits them afresh to the trace (no hysteresis from the last fit), holds them there and numbers the
// settings anew, so that the engine starts the picture again; with By hand it starts the picture again over the ranges
// typed.
function showGradeButtons() {
    $("xy-persist-on").disabled = gradeWanted;
    $("xy-persist-off").disabled = !gradeWanted;
    $("xy-persist-clear").disabled = !gradeWanted;
}
$("xy-persist-on").addEventListener("click", () => {
    gradeWanted = true;
    holdPending = true;
    showGradeButtons();
    requestDraw.now("xy");
});
$("xy-persist-off").addEventListener("click", () => {
    gradeWanted = false;
    holdPending = false;
    showGradeButtons();
    requestDraw.now("xy");
});
$("xy-persist-clear").addEventListener("click", () => {
    if (!byHand()) {
        scaleX = scaleY = scaleEq = "auto";
        autoX = autoY = null;
        home = null;  // the next draw fits afresh, and the one after holds that fit (draw)
        holdPending = true;
    }
    zoom.home();
    gradeKey = "";
    requestDraw.now("xy");
});
showGradeButtons();
// header.js restores the channel lists before they hold their options: the value restored is kept for channelLists
for (const id of ["xy-x", "xy-y"]) {
    try {
        const v = localStorage.getItem(`scm-ui:${location.pathname.replace(/\/+$/, "") || "/"}:${id}`);
        if (v !== null) $(id).dataset.restored = v;
    } catch (_) { /* no storage: the defaults */ }
}

// ---- the opener -----------------------------------------------------------------------------------------------------

function takeTrace(m) {
    if (!(m.data instanceof Float32Array) || m.data.length !== m.channels * m.points) return;
    trace = m;
    lastTraceAt = performance.now();
    channelLists(m.channels);
    showHand();
    requestDraw("xy");
}

function takePicture(m) {
    if (!(m.bytes instanceof Uint8Array) || m.bytes.length !== m.w * m.h || !grade || m.seq !== grade.seq) return;
    picture = Object.assign({}, m, {arrived: performance.now()});
    requestDraw("xy");
}

window.addEventListener("message", ev => {
    if (ev.origin !== location.origin || !ev.data || typeof ev.data !== "object") return;
    if (ev.data.type === "scm-xy-trace") takeTrace(ev.data);
    else if (ev.data.type === "scm-xy-picture") takePicture(ev.data);
});

// Whether the window was opened by a page, kept from the start: a browser may give `window.opener` as null once that
// page is closed, and a closed main page is then told apart from no main page by this.
const hadOpener = !!window.opener;
// The hello says whether this window is hidden (`hidden`), and goes at once when it hides and when it shows again: a
// hidden page's timer may run once a minute (the browser's throttling of hidden pages), and the main page then counts
// the window as open without the 3 s rule, its grading kept on, and hands it no traces or pictures until it shows
// again, when the newest come at once (framework_plan.md, Section 156.18).
function hello() {
    if (window.opener && !window.opener.closed) {
        openerNote = "";
        try {
            window.opener.postMessage({type: "scm-xy-hello", grade, hidden: document.hidden === true}, location.origin);
        } catch (_) { /* opener gone */ }
    } else {
        // the main page is closed (not reloaded: a reload keeps the opener open): this window closes with it, and
        // the message stays where the browser keeps the window open
        if (hadOpener) window.close();
        openerNote = hadOpener ? "The main page is closed: no new traces come." :
            "This window was not opened from the main page: open it from the main page's scope (its X–Y button).";
    }
    showNote();
}
hello();
setInterval(() => {
    hello();
    if (trace) requestDraw("xy");  // the stale mark after 3 s without a trace
}, 1000);
document.addEventListener("visibilitychange", hello);
window.addEventListener("pagehide", () => {
    if (window.opener && !window.opener.closed) {
        try { window.opener.postMessage({type: "scm-xy-bye"}, location.origin); } catch (_) { /* opener gone */ }
    }
});
showHand();
requestDraw("xy");
