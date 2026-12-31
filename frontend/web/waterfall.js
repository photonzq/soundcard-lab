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
// The drawing is the shared 3D view's (wf3dview.js; framework_plan.md, Sections 181.4 to 181.6), which this window
// describes the stack to at each frame and hands its new slices; the FRA page's decay views draw through it too.
// Canvas 2D (plan Section 80.3, design B; wf3d.js, Wf3d.stack) keeps the slices in a transparent picture. A new slice
// copies the picture one step toward the front into a second canvas and is drawn at the back with the compositing
// operation destination-over, so that it shows only where no nearer slice has painted (the stroke first, then the fill,
// which so lies behind its own line). A slice that leaves the front goes on sinking down and to the left with each new
// slice until it has left the picture (spill): the window keeps those slices too, so that a repaint shows them where
// the shift has them and the pile at the bottom left moves all the way out instead of vanishing at each repaint
// (framework_plan.md, Section 80.8). The stored picture extends under the left and bottom margins. Only the part
// inside the frame is copied to the plot (Section 142.5).
// Every slice is drawn again, back to front with source-over (design A), after a change of the settings, the plot's
// size or the main page's units or axis, and once when no new slice has come for 1 s.
//
// Drawing by WebGL2 (framework_plan.md, Sections 156.11 to 156.13; wf3dgl.js), as the display settings choose
// (display.js, wf: Settings, 3D drawing): the plot area is a WebGL canvas (plot.js, useGl; sgramgl.js, area), the
// slices' levels reduced to its columns are kept in a ring texture, and every slice is drawn again at every frame with
// a depth test, so that no picture is moved or kept; the oblique view looks as the 2D drawing's. Only this drawing has
// the perspective view (Look, View), turned by dragging while the gimbal button over the plot is on. The labels that
// fall inside the plot area, and in the perspective view all of them, are page text over it, so that no 2D canvas lies
// over the picture.
//
// Slices dropped while they could still show, other than by the user's own action (Clear, or a setting of this
// window), are reported in the console and on the side panel's message line with their count, the cause and the time
// of day (Section 142.4, case C): a count kept that fell with the plot's size, a stack rebuilt from the main page's
// rows that this window asked for when it opened, or rows of other settings.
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
//                    frequency; 0 for the default ends), fftWindow (the window's name) and held (the display held);
//                    bg, the text naming the background subtracted from the rows, "" for raw rows, and bgBottom, the
//                    main page's Bottom entry at the background's 5th percentile while it subtracts, null otherwise.
//
// The background (framework_plan.md, Section 172.7): while the main page's spectrogram subtracts its background, the
// rows come subtracted (the user's S1). Each slice keeps whether it came so (sub); the slices already in the stack when
// the subtraction starts or stops stay as they came (R2), so that the stack can hold both: the heading's mark, the line
// under Clear and a picture of the plot say in how many of the slices held it is subtracted. While it is subtracted,
// Bottom takes an entry of its own at the main page's (WB2), not kept across reloads, and the entry chosen before comes
// back when it stops, if the background's is still chosen.

const $ = id => document.getElementById(id);
// This window has no connection of its own: the header writes the gateway's status from its own (header.js).
globalThis.scmStatusFromHeader = true;
// The margins (CSS px): the level scale's labels on the left, the slices' times on the right; the top and the bottom
// are plot.js's own. The picture covers the left and lower ones (geometry).
const MARGIN_L = 64, MARGIN_R = 72;
const plot = new Plot($("wf"), MARGIN_R, () => { wfView.repaint(); requestDraw.now("wf"); });
plot.m.l = MARGIN_L;
const requestDraw = ScmDisplay.scheduler(["wf"], () => draw());
// The drawing (wf3dview.js): by WebGL or in 2D as Settings' 3D drawing chooses (display.js, wf), the perspective view as
// Look's View chooses, its camera kept by the browser under scm-wf-camera, turned with the gimbal button over the plot.
const wfView = Wf3dView.create(plot, {
    setting: "wf", name: "3D waterfall", request: () => requestDraw("wf"),
    perspective: () => $("wf-view").value === "perspective", cameraKey: "scm-wf-camera",
    gimbal: $("wf-gimbal"), reset: $("wf-reset-view"), angle: $("wf-angle"),
});

let context = null;     // the newest context from the main page (above)
let src = null;         // the rows' settings: {bins, dx, rowInterval, channel}
let slices = [];        // newest first: {data (Float32Array of bins, dBFS), brk (a break among its rows), sub (the
                        // background subtracted from it, Section 172.7)}
let lastBg = "";        // the text of the last background the rows came less (context.bg), kept after it stops
let bgPrevBottom = null, bgBottomSet = null;  // Bottom's entry before the background's, and the background's (WB2)
let bgMarkShown = false;  // the heading's mark shown (showInfo)
let sinceSlice = 0;     // rows since the newest slice
let brkSince = false;   // a break among those rows
let lastSliceAt = -Infinity, lastRowsAt = -Infinity;
let historySeq = 0;     // the number of the request for slices from the main page's kept rows
let historyWant = 0;    // the slices that request asks for, 0 when none is open
let historyWhy = "";    // "every": take the answer whatever it holds; "more": only if it fills more slices
let historyByUser = false;  // that request made by a change of this window's settings (wantHistory)
let helloQueued = false;
let stoppedDrawn = true;  // every slice drawn again since the slices stopped coming
let staleDrawn = false;   // whether the last frame showed the stale mark (the one-second timer's test)
let wfDrawn = null;       // the last frame's geometry, frequency axis, level scale and view, for a picture's bar
let cols = null;        // the bins of each pixel column of the frequency axis (columns)
let openerNote = "";    // the side panel's message about the main page (hello)
let linFrom = 0;        // Y's from on a linear Level axis: the amplitude at the baseline, in the linear unit; not kept
let yNote = "";         // why the last value typed in Y was not taken, until a value is taken
let dropNote = "";      // the side panel's line about the last slices dropped while they could still show (reportDrop)
let keptWith = {shows: 0, keep: 0, W: 0, H: 0};  // the geometry the slices were last kept with (noteKept)
let sliceGen = 0;       // one more whenever the slices are replaced as a whole: the WebGL ring is then filled again
let colsOther = null;   // the columns for the other count asked for (columnsFor)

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
// this window's Height and Angle (wf3d.js, Wf3d.geometry); i0 is the index of the slice drawn at the back. The picture
// covers the plot area and the margins left of it and below it (Section 142.4, case B).
function geometry(P) {
    const eta = (parseFloat($("wf-height").value) || 55) / 100, angle = parseFloat($("wf-angle").value) || 0;
    return Wf3d.geometry(P, zRange(), eta, angle, {l: P.m.l, b: P.m.b});
}

// The places past the front of the stack whose slice still shows (Section 80.8; wf3d.js, Wf3d.spill).
const spill = Wf3d.spill;
// The slices kept: those the Z range draws from i0, and those past the front that still show; at least N.
const keepOf = g => Math.max(N(), g.i0 + g.n + spill(g));
const keepCount = () => keepOf(geometry(plot));

// ---- slices dropped while they could still show (Section 142.4, case C) ----------------------------------------------

// The geometry the slices are kept with, after each new slice and each change of this window's settings: the slices
// held up to index `shows` can show in the plot box (Wf3d.shown: the stack and the places past its front that can).
function noteKept(g) {
    keptWith = {shows: g.i0 + g.n + Wf3d.shown(g), keep: keepOf(g), W: g.W, H: g.H};
}

// count slices that could still show were dropped, for the cause given: said once in the console and kept on the side
// panel's message line, with the time of day, until the next such drop or Clear.
function reportDrop(count, cause) {
    if (!(count > 0)) return;
    const text = `${new Date().toTimeString().slice(0, 8)}: ${count} slice${count === 1 ? "" : "s"} that could still ` +
                 `show dropped: ${cause}.`;
    console.warn(`3D waterfall: ${text}`);
    dropNote = text;
    showNote();
}

// What changed in rows of other settings (sameSource), for reportDrop.
function sourceChange(m) {
    const parts = [];
    if (src.bins !== m.bins) parts.push(`${nfftOf(src.bins)}-point FFT to ${nfftOf(m.bins)}-point`);
    if (src.dx !== m.dx) parts.push(`bins of ${src.dx.toPrecision(4)} Hz to ${m.dx.toPrecision(4)} Hz`);
    if (src.rowInterval !== m.rowInterval)
        parts.push(`rows ${(1e3 * src.rowInterval).toPrecision(3)} ms apart to ` +
                   `${(1e3 * m.rowInterval).toPrecision(3)} ms`);
    if (src.channel !== m.channel) parts.push(`input ${src.channel + 1} to input ${m.channel + 1}`);
    return `rows of other settings came (${parts.join(", ")})`;
}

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
function columns(g) { return columnsFor(g.Mw); }
// For Mw pixel columns: the oblique view's g.Mw, and in the perspective view drawn by WebGL the plot area's width; the
// last two counts asked for are kept.
function columnsFor(Mw) {
    const ax = axis(), key = `${Mw}|${src.bins}|${src.dx}|${ax.log}|${ax.fmin}|${ax.fmax}`;
    if (cols && cols.key === key) return cols;
    if (colsOther && colsOther.key === key) { [cols, colsOther] = [colsOther, cols]; return cols; }
    colsOther = cols;
    cols = Object.assign(Wf3d.columns(Mw, src.bins, src.dx, ax), {key});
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

// ---- the look ---------------------------------------------------------------------------------------------------------

const cssRgb = Wf3d.cssRgb;  // wf3d.js

function look() {
    const line = cssVar(TRACES[(src ? src.channel : 0) % TRACES.length]), marker = cssVar("--marker");
    return {draw: $("wf-draw").value, colour: $("wf-colour").value, cmap: $("wf-cmap").value, line, marker,
            bg: cssRgb(cssVar("--plot")), lineRgb: cssRgb(line), markerRgb: cssRgb(marker)};
}

// ---- the stack described to the drawing (wf3dview.js) ------------------------------------------------------------------

// The perspective view's box height (Height: a share of its width) and the depth's ticks: the slices' ages from the
// back slice's, as the oblique view's labels give them (wf3d.js, Wf3d.drawLabels), z from -0.5 at the back slice to 0.5
// at the front one, the unit given with the first tick placed.
const perspectiveView = () => $("wf-view").value === "perspective";
const boxHeight = () => (parseFloat($("wf-height").value) || 55) / 100;
function depthTicks() {
    const ticks = [], dt = sliceSeconds(), z = zRange();
    let unit = "";
    if (dt > 0) {
        const n = z.n, t0 = z.i0 * dt, total = (n - 1) * dt, step = niceStep(Math.max(total, dt), 4);
        const tu = Engineering.time(Math.max(t0 + total, step));
        unit = tu.unit;
        for (let t = Math.ceil(t0 / step - 1e-9) * step; t <= (t0 + total) * (1 + 1e-9) + 1e-12; t += step)
            ticks.push({z: n > 1 ? -0.5 + (t - t0) / dt / (n - 1) : 0, text: fmt(-t / tu.scale, step / tu.scale)});
    }
    return {ticks, unit};
}
// The stack as the drawing takes it for the geometry g, the columns C of its front slice, the scale and the look: the
// slices kept (newest first, the back slice at g.i0), the ring's capacity (the slices kept, keepOf), sliceGen, the
// labels with the slices' times, and the perspective view's columns at the plot area's width, box height, level unit
// and depth.
function frameOf(g, C, sc, L) {
    const unit = (context && context.unit) || "dBFS";
    return {g, C, sc, L, slices, cap: keepOf(g), gen: sliceGen,
            labels: c => drawLabels(c, plot, g, C.ax, sc, unit),
            columnsFor, boxH: boxHeight(), levelUnit: unit, depth: depthTicks};
}

// A new slice kept: every slice one slice older. A new slice drains one slice from a full stack, past the last place
// kept, where it can no longer show; where the count kept fell with the plot's size since the last slice (keptWith),
// the slices dropped beyond it that could still show in that geometry are reported (Section 142.4, case C).
function keepSlice(slice, g) {
    slices.unshift(slice);
    const keep = keepOf(g);
    if (slices.length > keep) {
        reportDrop(Math.min(slices.length, keptWith.shows) - keep,
                   `the slices kept fell from ${keptWith.keep} to ${keep}, the plot being ${g.W} × ${g.H} px, ` +
                   `not ${keptWith.W} × ${keptWith.H} px`);
        slices.length = keep;
    }
    noteKept(g);
    lastSliceAt = performance.now();
    stoppedDrawn = false;
}

// New slices (design B), as many as one message of rows brings, the newest last in the list: each kept (keepSlice),
// then handed to the drawing (wf3dview.js, add): drawn by WebGL, into the ring; in 2D, the picture moved once, as many
// steps toward the front as slices came, the slices past the front sinking on until they leave it, and the slices that
// now come to the back, from slice i0 (the new ones themselves while Z starts at the newest), drawn there behind what
// is there (wf3d.js, Wf3d.stack's add; plan Section 150.4, case F: one shift a message instead of one a slice). Where
// the picture cannot take them so (none yet, or drawn with other settings), every slice is drawn again at the next
// draw. While the window is hidden (minimized, or behind another tab) the slices are kept alone, nothing reduced or
// drawn for a picture nobody sees: the first draw after it shows again fills the ring or draws the picture again from
// the slices kept (framework_plan.md, Section 156.18, the user's choice).
function addSlices(list) {
    if (!list.length) return;
    const g = geometry(plot);
    for (const s of list) keepSlice(s, g);
    if (document.hidden === true) {
        wfView.invalidate();
        return;
    }
    if (!src || !context) { wfView.repaint(); return; }
    wfView.add(list, frameOf(g, columns(g), scale(), look()));
}
const addSlice = slice => addSlices([slice]);  // one slice alone (the render check's timing)

// ---- drawing ------------------------------------------------------------------------------------------------------------

function say(id, text) {
    const el = $(id);
    if (el.textContent !== text) el.textContent = text;
}

// The side panel's message line: the note about the main page first, otherwise the last drop of slices that could still
// show (reportDrop); the whole text in its tooltip, as the line holds two lines.
function showNote() {
    const view = wfView.perspectiveRefused() ? "Perspective needs the WebGL drawing, which this window does " +
        "not have here (Settings, 3D drawing): drawn oblique." : "";
    const text = [openerNote, view, dropNote].filter(Boolean).join(" ");
    say("wf-message", text);
    if ($("wf-message").title !== text) $("wf-message").title = text;
}

const nfftOf = bins => 2 * (bins - 1);
const sliceSeconds = () => (src ? every() * src.rowInterval : 0);

// The side panel's lines: the slices held of N, the time between slices and the stack's span, the slices drawn where Z
// draws part of the stack, and the angle drawn where whole pixels make it differ from the one chosen by more than half
// a degree (the whole line in its tooltip, as the panel cuts it); the rows' channel, FFT length and window, and the
// background subtracted (bgText; Section 172.7), which the heading's mark also shows while any slice held has it.
function showInfo(g) {
    const bg = bgText(), mark = $("wf-bg-mark");
    if (bgMarkShown !== !!bg) {  // its room kept while hidden (slot-hidden), so that the heading does not move
        bgMarkShown = !!bg;
        mark.classList.toggle("slot-hidden", !bg);
    }
    if (mark.title !== bg) mark.title = bg;
    if (!src) { say("wf-info", ""); say("wf-source", ""); return; }
    const text = slicesText(g);
    say("wf-info", text);
    if ($("wf-info").title !== text) $("wf-info").title = text;
    const source = rowsText() + (bg ? `; ${bg}` : "");
    say("wf-source", source);
    if ($("wf-source").title !== source) $("wf-source").title = source;
}
// The side panel's lines as text, for the panel and for a picture's bar (plot.captureInfo): the slices held of N, their
// spacing and the stack's span, the slices drawn where Z draws part of it, the angle drawn where it differs; the rows'
// channel, FFT length and window.
function slicesText(g) {
    const dt = sliceSeconds(), t = Engineering.time(Math.max(dt, 1e-9)), n = N();
    const total = (n - 1) * dt, tt = Engineering.time(Math.max(total, 1e-9));
    const asked = parseFloat($("wf-angle").value) || 0;
    const part = g && g.n < n ? `; ${g.n} drawn` : "";
    return `${Math.min(slices.length, n)} of ${n} slices ${(dt / t.scale).toPrecision(3)} ${t.unit} apart, ` +
        `over ${(total / tt.scale).toPrecision(3)} ${tt.unit}` + part +
        (g && Math.abs(g.angle - asked) > 0.5 ? `; ${g.angle.toFixed(1)}° drawn` : "");
}
const rowsText = () => `Input ${src.channel + 1}, ${nfftOf(src.bins)}-point FFT` +
    (context && context.fftWindow ? `, ${context.fftWindow}` : "");

// The axes' labels with the slices' times (wf3d.js, Wf3d.drawLabels), the time between slices this window's
// (sliceSeconds), into the context the drawing gives (wf3dview.js): the plot's own in 2D, a stand-in that writes the
// labels inside the plot area as page text where WebGL draws.
function drawLabels(c, P, g, ax, sc, unit) {
    Wf3d.drawLabels(c, P, g, ax, sc, unit, sliceSeconds());
}

function draw() {
    const P = plot;
    if (!P.visible) return;
    P.m.l = MARGIN_L; P.m.r = MARGIN_R;
    P.begin();
    wfView.begin();
    if (!context || !src || slices.length === 0) {
        staleDrawn = false;
        wfDrawn = null;
        P.message(window.opener ? "Waiting for the spectrogram's rows from the main page" :
            "Open the 3D waterfall from the main page's spectrogram (its 3D button)");
        P.frame("", "");
        wfView.end();
        showInfo(null);
        showNote();
        showRanges(null, null);
        return;
    }
    const g = geometry(P), C = columns(g), sc = scale(), L = look();
    wfDrawn = {g, ax: C.ax, sc, persp: wfView.perspectiveOn()};
    // by WebGL or in 2D (wf3dview.js): the floor, the slices and the labels, in the perspective view at their
    // projected places
    wfView.draw(frameOf(g, C, sc, L));
    staleDrawn = staleShown();
    if (context.held) P.held();
    else if (staleDrawn) P.stale("no new row for 3 s");
    P.frame("", "");
    wfView.end();  // the frame recorded since begin(), drawn by WebGL where it draws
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
    wfView.repaint();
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
    wfView.repaint();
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
// byUser: asked for by a change of this window's settings, so that the slices the answer drops are not reported.
function wantHistory(why, byUser) {
    historyWant = N();
    historyWhy = why;
    historyByUser = !!byUser;
    historySeq++;
    helloSoon();
}
function helloSoon() {
    if (helloQueued) return;
    helloQueued = true;
    setTimeout(() => { helloQueued = false; hello(); }, 0);
}

for (const id of ["wf-slices", "wf-every", "wf-angle", "wf-height", "wf-draw", "wf-colour", "wf-cmap", "wf-faxis",
                  "wf-laxis", "wf-floor", "wf-top", "wf-bottom", "wf-xlo", "wf-xhi", "wf-zlo", "wf-zhi", "wf-view"]) {
    $(id).addEventListener("change", () => {
        if (id === "wf-every") wantHistory("every", true);
        else if (id === "wf-slices") {
            if (slices.length > keepCount()) slices.length = keepCount();
            if (slices.length < N()) wantHistory("more", true);
        }
        noteKept(geometry(plot));  // the slices a setting of the user's drops are not reported
        if (id === "wf-top" || id === "wf-bottom") { dropTyped($(id)); relabel(); }
        $("wf-cmap-row").hidden = $("wf-colour").value !== "map";
        $("wf-bottom").disabled = linearLevels();
        wfView.repaint();
        refreshTop();
        refreshBottom();
        requestDraw("wf");
    });
}
$("wf-clear").addEventListener("click", () => {  // the stack starts again from the next row
    slices = [];
    sliceGen++;
    sinceSlice = 0;
    brkSince = false;
    historyWant = 0;
    dropNote = "";  // the report of an earlier drop goes with the stack
    showNote();
    wfView.repaint();
    requestDraw.now("wf");
});

// ---- the opener -------------------------------------------------------------------------------------------------------

const CONTEXT_KEYS = ["rate", "off", "shift", "unit", "fLo", "fHi", "fftWindow", "held", "bg", "bgBottom"];
function takeContext(m) {
    const next = {};
    for (const k of CONTEXT_KEYS) next[k] = m[k];
    if (!(next.rate > 0)) return;
    next.bg = typeof next.bg === "string" ? next.bg : "";
    next.bgBottom = Number.isFinite(next.bgBottom) ? next.bgBottom : null;
    // the window opens with the main page's spectrogram Level axis (framework_plan.md, Section 96.11, G2); changed
    // here it stays the window's until the window opens again
    if (!context && (m.laxis === "lin" || m.laxis === "db") && $("wf-laxis").value !== m.laxis) setField($("wf-laxis"), m.laxis);
    const changed = !context || CONTEXT_KEYS.some(k => context[k] !== next[k]);
    if (context && (next.unit !== context.unit || next.shift !== context.shift)) linFrom = 0;  // another linear unit
    const bottomChanged = (context ? context.bgBottom : null) !== next.bgBottom;
    context = next;
    if (next.bg) lastBg = next.bg;
    if (bottomChanged) bgBottom(next.bgBottom);
    if (changed) { relabel(); requestDraw("wf"); }
}

// Bottom while the background is subtracted (framework_plan.md, Section 172.7, the user's WB2), as the main page's
// spectrogram's (app.js, bgBottom): an entry of its own at v, the main page's Bottom entry at the background's 5th
// percentile, in the same list units, chosen whenever v changes; marked data-transient, so that header.js keeps the
// entry chosen before across reloads. v null: the entry goes, and the one chosen before comes back if the background's
// was still chosen. Its value carries a decimal ("-127.0") and so never equals one of the list's own steps.
function bgBottom(v) {
    const sel = $("wf-bottom");
    let opt = Array.from(sel.options).find(o => o.dataset && o.dataset.bg);
    if (v === null) {
        const restore = bgPrevBottom !== null && sel.value === bgBottomSet;
        if (opt) opt.remove();
        // a typed value chosen before went with the change to the background's entry (dropTyped): typedOption puts it
        // back, and finds one of the list's own steps
        if (restore) setField(sel, typedOption(sel, parseFloat(bgPrevBottom)));
        bgPrevBottom = null;
        bgBottomSet = null;
        relabel();
        return;
    }
    if (bgPrevBottom === null) bgPrevBottom = sel.value;
    if (opt) opt.remove();  // placed again in the list's rising order below
    else {
        opt = document.createElement("option");
        opt.dataset.bg = "1";
        opt.dataset.transient = "1";
    }
    opt.value = v.toFixed(1);
    const after = Array.from(sel.options).find(o => Number(o.value) > v);
    sel.add(opt, after || null);
    bgBottomSet = opt.value;
    relabel();
    setField(sel, opt.value);
}

// In how many of the slices held the background is subtracted, with the last background's text (lastBg): "" in none,
// the text alone in all, and "in k of n slices" after it where the stack holds both (the user's R2).
function bgText() {
    const held = slices.slice(0, N()), k = held.reduce((n, s) => n + (s.sub ? 1 : 0), 0);
    if (!k) return "";
    const what = lastBg || "background subtracted";
    return k === held.length ? what : `${what}, in ${k} of ${held.length} slices`;
}
// A picture of the plot (capture.js; framework_plan.md, Section 170.13). Settings: the rows and the slices as the side
// panel's lines give them, the view (the angle drawn in the oblique view, Height in both) and how the slices are drawn
// and coloured. Shown: the ranges of X, Y and Z of the last frame drawn (wfDrawn, set by draw()), the axes' kinds, and
// the background subtracted (bgText). Before the first slice, the background alone, as before.
plot.captureInfo = () => {
    if (!context || !src || !wfDrawn) return {shown: bgText()};
    const opt = id => { const s = $(id), o = s.options[s.selectedIndex]; return o ? o.text : s.value; };
    const {g, ax, sc, persp: inPersp} = wfDrawn, asked = parseFloat($("wf-angle").value) || 0;
    const angle = Math.abs(g.angle - asked) > 0.5 ? g.angle.toFixed(1) : String(asked);
    const view = inPersp ? `perspective view, height ${opt("wf-height")}`
                         : `oblique view at ${angle}°, height ${opt("wf-height")}`;
    const look = ($("wf-draw").value === "lines" ? "lines" : "filled") + ", " +
        ($("wf-colour").value === "map" ? `coloured by level, ${opt("wf-cmap")}` : "in the channel's colour");
    const settings = `${rowsText()} · ${slicesText(g)} · ${view} · ${look}`;
    const unit = context.unit || "dBFS", num = v => String(Number(v.toPrecision(4)));
    const x = `X ${Engineering.frequency(ax.fmin)} to ${Engineering.frequency(ax.fmax)}, ` +
        `${$("wf-faxis").value === "lin" ? "linear" : "logarithmic"}`;
    const y = sc.lin ? `Y ${num(sc.aFrom)} to ${num(sc.aTop)} ${sc.unit}, linear`
                     : `Y ${num(sc.bottom)} to ${num(sc.top)} ${unit}`;
    const z = zRange(), t = Engineering.time(Math.max(z.to, 1e-9));
    const zs = `Z ${num(z.from / t.scale)} to ${num(z.to / t.scale)} ${t.unit}`;
    const bg = bgText();
    return {settings, shown: `${x} · ${y} · ${zs}` + (bg ? `; ${bg}` : "")};
};

// No row from the main page for 3 s, or for three row intervals where those are longer: the plot's stale mark.
const stale = () => performance.now() - lastRowsAt > Math.max(3000, 3000 * src.rowInterval);
// Whether a frame drawn now would show the stale mark: the slices drawn, not held by the main page, and stale.
const staleShown = () => !!context && !!src && slices.length > 0 && !context.held && stale();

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
        // the answer holds at most N slices: the pile past the stack's front goes (Section 142.2)
        if (!historyByUser)
            reportDrop(Math.min(slices.length, keptWith.shows) - Math.min(m.rows, N()),
                       "the stack was rebuilt from the main page's rows, asked for when this window opened");
        src = {bins: m.bins, dx: m.dx, rowInterval: m.rowInterval, channel: m.channel};
        slices = [];
        sliceGen++;
        for (let j = m.rows - 1; j >= 0 && slices.length < N(); j--)
            slices.push({data: m.data.slice(j * m.bins, (j + 1) * m.bins), brk: (m.flags[j] & 1) !== 0, sub: !!m.bg});
        sinceSlice = 0;
        brkSince = false;
        noteKept(geometry(plot));
        wfView.repaint();
        if (m.rows) { lastRowsAt = lastSliceAt = performance.now(); stoppedDrawn = false; }
        requestDraw("wf");
        return;
    }
    // a frame only where something shown changes: a slice added, the stack started again, or the stale mark gone with
    // this row (plan Section 150.4, case F); with One slice every above 1 most messages add none
    const restart = !sameSource(m), wasStale = !!src && stale();
    if (restart) {
        if (src) reportDrop(Math.min(slices.length, keptWith.shows), sourceChange(m));
        src = {bins: m.bins, dx: m.dx, rowInterval: m.rowInterval, channel: m.channel};
        slices = [];
        sliceGen++;
        sinceSlice = 0;
        brkSince = false;
        wfView.repaint();
    }
    if (m.rows) lastRowsAt = performance.now();
    const added = [];
    // A group can straddle two messages. Take its last spectrum and carry forward any break in the group,
    // even on a row skipped for display. History replies above already contain the selected slices.
    for (let j = 0; j < m.rows; j++) {
        if (m.flags[j] & 1) brkSince = true;
        if (++sinceSlice < every()) continue;
        added.push({data: m.data.slice(j * m.bins, (j + 1) * m.bins), brk: brkSince, sub: !!m.bg});
        sinceSlice = 0;
        brkSince = false;
    }
    addSlices(added);
    if (added.length || restart || (wasStale && m.rows)) requestDraw("wf");
}

window.addEventListener("message", ev => {
    if (ev.origin !== location.origin || !ev.data || typeof ev.data !== "object") return;
    if (ev.data.type === "scm-wf-rows") takeRows(ev.data);
    else if (ev.data.type === "scm-wf-context") takeContext(ev.data);
});

// Whether the window was opened by a page, kept from the start: a browser may give `window.opener` as null once that
// page is closed, and a closed main page is then told apart from no main page by this.
const hadOpener = !!window.opener;
// The hello says whether this window is hidden (`hidden`), and goes at once when it hides and when it shows again: a
// hidden page's timer may run once a minute (the browser's throttling of hidden pages), and the main page then counts
// the window as open without the 3 s rule, so that the rows keep coming (framework_plan.md, Section 156.18).
function hello() {
    if (window.opener && !window.opener.closed) {
        openerNote = "";
        try {
            window.opener.postMessage({type: "scm-wf-hello", seq: historySeq, slices: historyWant, every: every(),
                                       hidden: document.hidden === true}, location.origin);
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
    // A frame only where what it shows changes with time (webgl_drawing_review.md, 3): every slice drawn again once
    // after the slices stopped, as the SR785 draws its records again when paused, and the stale mark after 3 s without
    // a row (a new row's frame takes it away). Any other frame would repeat the last one.
    let due = false;
    if (!stoppedDrawn && slices.length && performance.now() - lastSliceAt > 1000) {
        stoppedDrawn = true;
        wfView.repaint();
        due = true;
    }
    if (staleShown() !== staleDrawn) due = true;
    if (src && due) requestDraw("wf");
}, 1000);
document.addEventListener("visibilitychange", hello);
window.addEventListener("pagehide", () => {
    if (window.opener && !window.opener.closed) {
        try { window.opener.postMessage({type: "scm-wf-bye"}, location.origin); } catch (_) { /* opener gone */ }
    }
});
$("wf-cmap-row").hidden = $("wf-colour").value !== "map";
$("wf-bottom").disabled = linearLevels();
relabel();
wfView.apply();  // the drawing the display settings choose (Sections 156.11 and 181.6)
requestDraw("wf");
