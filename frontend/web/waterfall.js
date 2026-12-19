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
// Drawing (plan Section 80.3, design B; its functions shared with the zoom spectrum window in wf3d.js): the slices are
// kept as a picture of the plot area's device pixels with a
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

// The plan's Eqs. (295) and (296) for the n slices the Z range draws (zRange; the stack's N while Z is Auto), with
// this window's Height and Angle (wf3d.js, Wf3d.geometry); i0 is the index of the slice drawn at the back.
function geometry(P) {
    return Wf3d.geometry(P, zRange(), (parseFloat($("wf-height").value) || 55) / 100, parseFloat($("wf-angle").value) || 0);
}

// The places past the front of the stack whose slice still shows (Section 80.8; wf3d.js, Wf3d.spill).
const spill = Wf3d.spill;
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
// for interpolating (wf3d.js, Wf3d.columns), kept until the axis or the plot's width changes.
function columns(g) {
    const ax = axis(), key = `${g.Mw}|${src.bins}|${src.dx}|${ax.log}|${ax.fmin}|${ax.fmax}`;
    if (cols && cols.key === key) return cols;
    cols = Object.assign(Wf3d.columns(g.Mw, src.bins, src.dx, ax), {key});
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

// The amplitude that a level in the units shown stands for, for the linear Level axis (wf3d.js, Wf3d.linearOf).
const linearOf = Wf3d.linearOf;

// The heights of a slice per pixel column, 0 at its baseline and 1 at its full height (wf3d.js, Wf3d.heights; plan
// Eqs. 300 and 301).
const heights = Wf3d.heights;

// ---- the look ---------------------------------------------------------------------------------------------------------

const cssRgb = Wf3d.cssRgb, mix = Wf3d.mix;  // wf3d.js

function look() {
    const line = cssVar(TRACES[(src ? src.channel : 0) % TRACES.length]), marker = cssVar("--marker");
    return {draw: $("wf-draw").value, colour: $("wf-colour").value, cmap: $("wf-cmap").value, line, marker,
            bg: cssRgb(cssVar("--plot")), lineRgb: cssRgb(line), markerRgb: cssRgb(marker)};
}

// The stroke and the fill of a slice, and a slice drawn into the picture (wf3d.js, Wf3d.styles and Wf3d.drawSlice).
const styles = Wf3d.styles, drawSlice = Wf3d.drawSlice;

// ---- the picture --------------------------------------------------------------------------------------------------------

const canvasOf = Wf3d.canvasOf;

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

// The floor of the stack under the picture, and the axes' labels with the slices' times (wf3d.js, Wf3d.drawFloor and
// Wf3d.drawLabels), the time between slices this window's (sliceSeconds).
const drawFloor = Wf3d.drawFloor;
function drawLabels(c, P, g, ax, sc, unit) {
    Wf3d.drawLabels(c, P, g, ax, sc, unit, sliceSeconds());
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
