"use strict";
// The zoom spectrum window (framework_plan.md, Section 99, as decided in 99.9, 99.11 and 99.17; notes/framework/
// interfaces.md, Section 40.5), served at /zoom. The main page's spectrum heading (Zoom) and the Lock-in page's
// demodulator panel (Zoom spectrum, with that demodulator chosen) link to it and open it in the window named
// scm-zoom. It has a connection of its own to the gateway: it
// asks for the view "zoom", whose binary messages of kind 10 bring the engine's average and record in progress and of
// kind 11 its completed records' rows, sets the zoom with the page message "zoom", and sets the tapped demodulator's
// reference with the Lock-in page's own message "lockin", so that the Lock-in page follows. The main page sends the
// frequency under its spectrum cursor on the browser channel "scm-spectrum-cursor" while the mouse hovers over its
// spectrum; this window keeps the last one for the centre "Spectrum cursor".
//
// What it draws: the last completed record (the average Off, the newest row) or the average (the RMS average of the
// completed records) as the trace, the record in progress lighter beside it while Record in progress is ticked, and
// a progress bar of its fill with its text in a fixed slot (plan Section 99.15), in the Status panel at the top of the side
// column with the zoom's state and facts (plan Section 140); a spectrogram of the rows, one per completed record, and a 3D view of them
// drawn by the 3D waterfall's code (wf3d.js), each folding to its heading. Levels in the main spectrum's units
// (units.js), per line or as a density, or relative to each trace's centre line, dBc and dBc/Hz; the frequency axis as
// the offset from the centre, or absolute.

const $ = id => document.getElementById(id);
const KIND_ZOOM = 10, KIND_ZOOM_ROWS = 11;
const FLAG_COMPLETE = 1 << 3, FLAG_HELD = 1 << 6, ROWS_HISTORY = 1 << 16;
const DEMODS = 8, PLLS = 2;
const SPAN_SHARE = 25 / 32;   // the span over the output rate (plan Eq. 371)
const FLAT_SHARE = 0.47;      // the top of the converter's flat band over fs (plan Eq. 376)
const ROWS_KEPT = 400;        // rows this window keeps at most
const PAGE_PATH = location.pathname.replace(/\/+$/, "") || "/";  // as header.js and units.js key the kept values
const FOLD_KEY = v => "scm-ui:" + PAGE_PATH + ":minimized-" + v;
// The window at /zoom (plan Section 99.17): the values kept under its old address, /static/zoomspectrum.html, copied
// once to the new one where it has none, before they are read: splitter.js and header.js load after this script, and
// units.js reads its kept unit only when this script attaches the unit list below.
(function carryKeptValues() {
    const OLD = "scm-ui:/static/zoomspectrum.html:", NEW = "scm-ui:" + PAGE_PATH + ":";
    if (NEW === OLD) return;
    try {
        const keys = [];
        for (let i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i));
        for (const k of keys)
            if (k && k.startsWith(OLD) && localStorage.getItem(NEW + k.slice(OLD.length)) === null)
                localStorage.setItem(NEW + k.slice(OLD.length), localStorage.getItem(k));
    } catch (_) { /* no storage: nothing kept */ }
})();

const plot = new Plot($("zs"), 16, () => requestDraw("zs"));
const sgPlot = new Plot($("zs-sg"), 16, () => requestDraw("sg"));
const d3Plot = new Plot($("zs-3d"), 72, () => { d3RepaintDue = true; requestDraw("d3"); });
const requestDraw = ScmDisplay.scheduler(["zs", "sg", "d3"], d => {
    if (d.has("zs")) drawMain();
    if (d.has("sg")) drawSg();
    if (d.has("d3")) draw3d();
});

let ws = null;
let state = null;            // the newest state message
let frame = null;            // the newest kind 10 message, decoded
let frameAt = -Infinity;     // when it came (performance.now)
let rows = [];               // the rows, newest first: {data (Float32Array, dBFS), q, end (input index), brk}
let rowCtx = null;           // the rows' setting: {generation, epoch, L, N, m, rpr, rowSeconds, firstOut, tau, rate, x0, dx}
let spectrumCursorHz = null;         // the main page's spectrum cursor, the last one it sent
let yAuto = true, yTop = 0, yBottom = -160;
let hoverX = null;           // the pointer over the zoom's plot (CSS pixels from the canvas's left), or null
let sentAt = -Infinity;      // when this window last sent the zoom's settings: the state's echo awaited 3 s
let d3RepaintDue = true;
let lastRowAt = -Infinity, restDrawn = true;  // the 3D view drawn again once when no row has come for 1 s
const d3 = Wf3d.stack();
let d3Cols = null;
let localMsgAt = -Infinity;  // when this window last said something on the Zoom panel's line itself
// Each view's Clear (plan Section 99.15): the newest row it no longer draws, {generation, epoch, q}, or null; rows of
// another setting or start are all drawn
const clearMarks = {sg: null, d3: null};

const num = id => { const v = String($(id).value).trim(); return v === "" ? NaN : parseFloat(v); };
// The Zoom panel's line: this window's own words stay 5 s before the gateway's reply takes the line again.
function sayLocal(text) {
    localMsgAt = performance.now();
    say("zs-msg", text, "status-error");
}
function say(id, text, cls) {
    const el = $(id);
    if (el.textContent !== text) el.textContent = text;
    if (/^zs-r-|^zs-msg$|^zs-avg-info$|^zs-demod-info$/.test(id) && el.title !== text) el.title = text;  // a cut line whole
    if (cls !== undefined) {
        const c = el.className.replace(/\bstatus-(ok|warning|error)\b/g, "").trim();
        const want = (c + (cls ? " " + cls : "")).trim();
        if (el.className !== want) el.className = want;
    }
}

// ---- the settings ---------------------------------------------------------------------------------------------------

const inputRate = () => (state && state.input && state.input.rate > 0 ? state.input.rate : 0);
const stagesNow = () => parseInt($("zs-span").value, 10) || 10;
const pointsNow = () => parseInt($("zs-lines").value, 10) || 2048;
const demodNow = () => parseInt($("zs-demod").value, 10) || 0;
const lineSpacing = (rate, m, N) => (rate > 0 ? rate / Math.pow(2, m) / N : NaN);
// Updates a second by default (plan Section 99.8): 10 while the lines lie more than 1 Hz apart, 3 at 1 Hz and below.
function autoRate(rate = inputRate(), m = stagesNow(), N = pointsNow()) {
    const df = lineSpacing(rate, m, N);
    return Number.isFinite(df) && df <= 1 ? 3 : 10;
}
function rateNow() {
    const v = num("zs-rate");
    return v >= 0.1 && v <= 30 ? v : autoRate();
}
// The band rule (plan Eq. 376): S/2 < f_z < 0.47 fs - S/2; null, or why not.
function bandProblem(centre, rate = inputRate(), m = stagesNow()) {
    if (!(rate > 0) || !Number.isFinite(centre)) return null;
    const half = SPAN_SHARE * rate / Math.pow(2, m) / 2, top = FLAT_SHARE * rate;
    if (centre > half && centre < top - half) return null;
    return `The band ${hz(centre - half)} to ${hz(centre + half)} must lie above 0 Hz and below ${hz(top)}, ` +
        "0.47 of the input's rate (the converter's flat band): choose another centre or a narrower span.";
}
const hz = f => Engineering.frequency(f, 6);

// The Span list, m = 1 to 20 at the input's rate (rebuilt when the rate changes, the m chosen kept).
let spanRate = -1;
function buildSpans() {
    const rate = inputRate();
    if (rate === spanRate && $("zs-span").options.length) return;
    spanRate = rate;
    const sel = $("zs-span"), keep = sel.value || "10";
    sel.innerHTML = "";
    for (let m = 1; m <= 20; m++) {
        const text = rate > 0 ? `${spanText(SPAN_SHARE * rate / Math.pow(2, m))} (m = ${m})` : `m = ${m}`;
        sel.add(new Option(text, String(m)));
    }
    sel.value = keep;
    if (!sel.value) sel.value = "10";
}
// A frequency for a list or a line: four significant figures with its prefix (kHz, Hz, mHz, µHz).
function spanText(f) {
    const units = [[1e3, "kHz"], [1, "Hz"], [1e-3, "mHz"], [1e-6, "µHz"]];
    for (const [s, u] of units) if (f >= s * 0.9995) return `${Number((f / s).toPrecision(4))} ${u}`;
    return `${Number((f / 1e-6).toPrecision(4))} µHz`;
}
function timeText(s) {
    if (!Number.isFinite(s)) return "-";
    if (s < 120) return `${Number(s.toPrecision(3))} s`;
    if (s < 7200) return `${Number((s / 60).toPrecision(3))} min`;
    return `${Number((s / 3600).toPrecision(3))} h`;
}

// A time for the progress text's fixed slot: three significant digits in µs, ms, s, min or h, padded on the left with
// no-break spaces to 8 characters, which the slot's monospace font draws one digit wide each.
function fixedTime(s) {
    if (!Number.isFinite(s) || s < 0) return "-".padStart(8, "\u00A0");
    const [v, u] = s < 1e-3 ? [s * 1e6, "µs"] : s < 1 ? [s * 1e3, "ms"] : s < 120 ? [s, "s"] :
        s < 7200 ? [s / 60, "min"] : [s / 3600, "h"];
    return `${Number(v.toPrecision(3))} ${u}`.padStart(8, "\u00A0");
}
const fixedCount = n => String(n).padStart(5, "\u00A0");  // up to N = 16 384, five digits

for (let j = 0; j < DEMODS; j++) $("zs-demod").add(new Option(`${j + 1}`, `${j}`));
buildSpans();

// The lock-in's settings of demodulator j and PLL p, and generator tone t's frequency, from the state.
const demodCfg = j => (state && state.lockin && state.lockin.demods ? state.lockin.demods[j] : null);
const pllCfg = p => (state && state.lockin && state.lockin.plls ? state.lockin.plls[p] : null);
function toneOf(t) {
    if (!state) return null;
    return t === 0 ? state.tone : (state.tones || [])[t - 1] || null;
}
const inputOf = j => { const d = demodCfg(j); return d ? (d.a || 0) : 0; };

function showDemod() {
    const j = demodNow(), d = demodCfg(j);
    if (!d) { say("zs-demod-info", ""); return; }
    const input = d.input === "difference" ? `inputs ${d.a + 1} − ${d.b + 1}` : `input ${d.a + 1}`;
    const ref = d.ref === "generator" ? `tone ${d.ref_index + 1}` : d.ref === "pll" ? `PLL ${d.ref_index + 1}` :
        `oscillator ${hz(d.freq_hz)}`;
    say("zs-demod-info", `${d.on ? "On" : "Off"}: ${input}, harmonic ${d.harmonic || 1}, ${ref}`);
}

// The Centre from the chosen demodulator (framework_plan.md, Sections 99.19 and 99.20, as the user chose): a
// demodulator that is on (the "(on)" of the Lock-in page's list) gives the box its centre when the Demodulator changes,
// by the list, the address or the state, and once at the window's first state: an oscillator's frequency times the
// harmonic. A generator tone or a PLL has no fixed frequency: the box is emptied and disabled and names it ("PLL 2")
// while the demodulator is on with it, and Start keeps that reference. A demodulator that is off leaves the box as it
// was, for Start to set it on at that centre; nothing is changed while the box has the focus.
let centreFollowed = false;  // the first state's centre taken
let ownCentre = null;        // the box's own value while it names a tone or a PLL, given back when it is free again
const refName = d => (!d || !d.on ? "" : d.ref === "generator" ? `Tone ${(d.ref_index || 0) + 1}` :
    d.ref === "pll" ? `PLL ${(d.ref_index || 0) + 1}` : "");
// the box naming the chosen demodulator's tone or PLL, at every state, or free again
function showCentreRef() {
    const box = $("zs-centre"), name = refName(demodCfg(demodNow()));
    if (name) {
        if (!box.disabled) {
            ownCentre = box.value;
            box.value = "";
            box.disabled = true;
        }
        if (box.placeholder !== name) box.placeholder = name;
    } else if (box.disabled) {
        box.disabled = false;
        box.placeholder = "";
        if (ownCentre !== null) box.value = ownCentre;
        ownCentre = null;
    }
}
// the chosen demodulator's centre in the box when it is on with an oscillator; false before the first state
function followDemod() {
    if (!state) return false;
    showCentreRef();
    const d = demodCfg(demodNow()), box = $("zs-centre");
    if (d && d.on && d.ref === "oscillator" && d.freq_hz > 0 && document.activeElement !== box)
        box.value = String(Number((d.freq_hz * (d.harmonic > 0 ? d.harmonic : 1)).toPrecision(12)));
    return true;
}

function showFrom() {
    const from = $("zs-from").value;
    $("zs-typed-row").hidden = from !== "typed";
    $("zs-tone-row").hidden = from !== "tone";
    $("zs-pll-row").hidden = from !== "pll";
    $("zs-cursor-row").hidden = from !== "cursor";
    $("zs-count-row").hidden = $("zs-records").value !== "count";
    showCursor();
}
function showCursor() {
    say("zs-cursor-row", spectrumCursorHz === null ? "No cursor from the main page yet: hover over its spectrum." :
        `The main page's cursor: ${Engineering.cursorFrequency(spectrumCursorHz, 0.001)}`);
}
function showRate() {
    const el = $("zs-rate"), a = `${autoRate()}`;
    if (el.placeholder !== a) el.placeholder = a;
}

// ---- sending ----------------------------------------------------------------------------------------------------------

function send(m) {
    if (!ws || ws.readyState !== 1) return false;
    ws.send(JSON.stringify(m));
    return true;
}
function zoomFields() {
    const count = $("zs-records").value === "count" ? Math.max(1, Math.round(num("zs-count") || 1)) : 0;
    return {demod: demodNow(), stages: stagesNow(), points: pointsNow(), window: $("zs-window").value, count,
            rate: rateNow()};
}
function sendZoom(action = "set") {
    sentAt = performance.now();
    return send(Object.assign({type: "zoom", action}, zoomFields()));
}
// The average Off (plan Section 99.15): the window draws the newest row; the engine's average, kept until Clear, is
// not drawn.
const avgOff = () => $("zs-records").value === "off";

// Start (or a new centre): the tapped demodulator's reference set as the Centre says, through the Lock-in page's own
// message, then the zoom. A centre that breaks the band rule, a PLL that is off or no cursor yet is said and nothing is
// sent. Single does the same with the zoom's action single: the gateway ends the acquisition and switches it off.
function start(action = "set") {
    const j = demodNow(), d = demodCfg(j), h = d && d.harmonic > 0 ? d.harmonic : 1;
    // a tone or a PLL that the box names (showCentreRef, Section 99.20): the demodulator's own reference, kept
    const own = $("zs-from").value === "typed" && $("zs-centre").disabled && !!refName(d);
    const from = own ? (d.ref === "pll" ? "pll" : "tone") : $("zs-from").value;
    let lockin = null, centre = null;
    if (from === "typed" || from === "cursor") {
        centre = from === "typed" ? num("zs-centre") : spectrumCursorHz;
        if (!(centre > 0)) {
            sayLocal(from === "typed" ? "Type a centre above 0 Hz." :
                "No cursor from the main page yet: hover over its spectrum first.");
            return false;
        }
        const f = centre / h;
        lockin = d && d.on && d.ref === "oscillator" ? {type: "lockin", action: "retune", index: j, freq_hz: f} :
            {type: "lockin", action: "set", index: j, settings: {ref: "oscillator", freq_hz: f}};
    } else if (from === "tone") {
        const t = own ? d.ref_index || 0 : parseInt($("zs-tone").value, 10) || 0, tone = toneOf(t);
        if (tone && tone.freq_hz > 0) centre = h * tone.freq_hz;
        lockin = {type: "lockin", action: "set", index: j, settings: {ref: "generator", ref_index: t}};
    } else {
        const p = own ? d.ref_index || 0 : parseInt($("zs-pll").value, 10) || 0, pc = pllCfg(p);
        if (!pc || !pc.on) {
            sayLocal(`PLL ${p + 1} is off: start it on the Lock-in page first.`);
            return false;
        }
        lockin = {type: "lockin", action: "set", index: j, settings: {ref: "pll", ref_index: p}};
    }
    const bad = centre === null ? null : bandProblem(centre);
    if (bad) {
        sayLocal(bad);
        return false;
    }
    // marked as the zoom's, so that a demodulator it switches on goes off when the zoom leaves it (Section 99.20)
    if (!send(Object.assign(lockin, {by: "zoom"}))) return false;
    localMsgAt = -Infinity;
    say("zs-msg", "", "");
    return sendZoom(action);
}

// ---- following the gateway ----------------------------------------------------------------------------------------------

// A field the state sets (while the zoom is on), unless it has the focus or this window sent its settings less than
// 3 s ago (the state may not show them yet).
function follow(id, v) {
    const el = $(id);
    if (v === undefined || v === null || document.activeElement === el || performance.now() - sentAt < 3000) return;
    const s = String(v);
    if (el.value !== s && Array.from(el.options || [{value: s}]).some(o => o.value === s)) el.value = s;
}
function showState(m) {
    state = m;
    // the header's status line (header.js): the gateway's warnings and errors only, in place of the markup's first
    // text, "connecting to the gateway", which stays until a page passes its state on (interfaces.md, Section 8.3)
    globalThis.ScmHeader?.connection(ws, m);
    CalUnits.update(m);
    buildSpans();
    const z = m.zoom || {};
    const demodBefore = $("zs-demod").value;
    if (z.on) {
        follow("zs-demod", z.demod);
        follow("zs-span", z.stages);
        follow("zs-lines", z.points);
        follow("zs-window", z.window);
        if (performance.now() - sentAt >= 3000 && document.activeElement !== $("zs-records")) {
            // the engine knows a Count or none; Off, the window's own, and Until Clear both send none, so none leaves
            // either as it is
            if (z.count > 0) follow("zs-records", "count");
            else if ($("zs-records").value === "count") follow("zs-records", "clear");
            if (z.count > 0 && document.activeElement !== $("zs-count")) $("zs-count").value = String(z.count);
        }
    }
    $("zs-on").textContent = z.on ? "Set" : "Start";
    $("zs-off").disabled = !z.on;
    $("zs-clear").disabled = $("zs-stop").disabled = !z.on || avgOff();
    $("zs-single").disabled = !!z.single;  // a single acquisition under way
    const msg = z.message && ScmReplies.mine(m, "zoom.message") ? z.message : "";
    if (performance.now() - localMsgAt > 5000) say("zs-msg", msg, z.level === "error" ? "status-error" : "");
    // the Centre from the chosen demodulator: at the first state, and when the state moved the Demodulator
    if (!centreFollowed || $("zs-demod").value !== demodBefore) centreFollowed = followDemod();
    else showCentreRef();
    showDemod();
    showFrom();
    showRate();
    showReading();
    requestDraw("zs");
}

// ---- the frames -----------------------------------------------------------------------------------------------------------

function takeTraces(buf) {
    const v = new DataView(buf), L = v.getUint32(8, true);
    if (buf.byteLength < 136 + 8 * L) return;
    const u = o => v.getUint32(o, true), f = o => v.getFloat64(o, true);
    frame = {flags: u(12), x0: f(16), dx: f(24), centre: f(32), rate: f(40), enbwLines: f(48), progEnbwHz: f(56),
             tag: f(64), first: f(72), end: f(80), records: u(88), count: u(92), n: u(96), N: u(100), state: u(104),
             demod: u(108), m: u(112), window: u(116), info: u(120), lost: u(124), generation: u(128), epoch: u(132), L,
             avg: new Float32Array(buf.slice(136, 136 + 4 * L)), prog: new Float32Array(buf.slice(136 + 4 * L, 136 + 8 * L))};
    frameAt = performance.now();
    $("zs-stop").textContent = frame.flags & FLAG_HELD ? "Continue" : "Stop";
    showProgress();
    showReading();
    requestDraw("zs");
}

function takeRows(buf) {
    const v = new DataView(buf), n = v.getUint32(4, true), L = v.getUint32(8, true), flags = v.getUint32(12, true);
    if (buf.byteLength < 96 + 8 * n + 4 * n * L) return;
    const u = o => v.getUint32(o, true), f = o => v.getFloat64(o, true);
    const ctx = {L, x0: f(16), dx: f(24), centre: f(32), rate: f(40), rowSeconds: f(48), firstOut: f(56), tau: f(64),
                 rpr: u(72), N: u(76), m: u(80), generation: u(84), epoch: u(88)};
    const same = rowCtx && rowCtx.generation === ctx.generation && rowCtx.epoch === ctx.epoch && rowCtx.L === L;
    if (!same || (flags & ROWS_HISTORY)) {  // another setting, a new start, or the rows kept: the rows anew
        rows = [];
        d3RepaintDue = true;
    }
    rowCtx = ctx;
    const data = new Float32Array(buf.slice(96 + 8 * n, 96 + 8 * n + 4 * n * L));
    for (let i = 0; i < n; i++) {
        const q = f(96 + 8 * i);
        if (rows.length && q <= rows[0].q) continue;  // sent before
        const brk = rows.length > 0 && q - rows[0].q !== ctx.rpr;
        const end = ctx.firstOut + ((q + 1) * ctx.N - 1) * Math.pow(2, ctx.m) - ctx.tau;
        addRow({data: data.slice(i * L, (i + 1) * L), q, end, brk});
    }
    showSgInfo();
    requestDraw("sg");
    requestDraw("d3");
    if (avgOff()) {  // the average Off draws the newest row: the plot and the Average panel's line follow it
        showReading();
        requestDraw("zs");
    }
}

// A new row: the newest at the front; the 3D view's picture moves one step and the row is drawn at its back (design B
// of the 3D waterfall), or everything is drawn again at the next draw. The shift draws only the slice at the back,
// slice 0 of this view's rows, so only that one is handed over (plan Section 150.3).
function addRow(row) {
    rows.unshift(row);
    lastRowAt = performance.now();
    restDrawn = false;
    if (rows.length > ROWS_KEPT) rows.length = ROWS_KEPT;
    if (d3RepaintDue || !d3.pic || !rowCtx || $("zs-3d-panel").classList.contains("minimized")) { d3RepaintDue = true; return; }
    const P = d3Plot, g = d3Geometry(P), ax = xAxis(rowCtx), C = d3Columns(g, ax), sc = d3Scale(), L = look();
    if (!d3.add(newest3d(), g, C, sc, L, d3Key(g, C, sc, L))) d3RepaintDue = true;
}

// ---- levels and axes ---------------------------------------------------------------------------------------------------

function chanOffset(ch) {  // dB added to a level in dBFS, or null where the channel stays in dBFS (as app.js's)
    const o = CalUnits.offset(ch, "input");
    return Number.isFinite(o) ? o : null;
}
const lvlUnit = ch => (chanOffset(ch) === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level);
const densConverts = ch => CalUnits.system() !== "fs" && chanOffset(ch) !== null;
const traceChannel = () => inputOf(frame ? frame.demod : demodNow());
const isLevel = v => Number.isFinite(v) && v > -299;

// A trace's lines (dBFS per line, the power scaling) in the level shown, into out; returns the unit. enbwHz: the
// window's noise bandwidth in Hz for that trace (a whole record's, or the record in progress's).
function levels(src, enbwHz, out) {
    const mode = $("zs-level").value, ch = traceChannel(), c = src[(src.length - 1) >> 1];
    let off = 0, unit = "dBFS";
    const dens = enbwHz > 0 ? -10 * Math.log10(enbwHz) : NaN;
    if (mode === "line") { off = chanOffset(ch) ?? 0; unit = lvlUnit(ch); }
    else if (mode === "density") {
        off = (densConverts(ch) ? chanOffset(ch) : 0) + dens;
        unit = densConverts(ch) ? lvlUnit(ch) + "/√Hz" : "dBFS/√Hz";
    } else if (mode === "dbc") { off = isLevel(c) ? -c : NaN; unit = "dBc"; }
    else { off = isLevel(c) ? -c + dens : NaN; unit = "dBc/Hz"; }
    for (let i = 0; i < src.length; i++) out[i] = isLevel(src[i]) ? src[i] + off : NaN;
    return unit;
}
const levelUnit = () => {
    const mode = $("zs-level").value, ch = traceChannel();
    return mode === "line" ? lvlUnit(ch) : mode === "density" ? (densConverts(ch) ? lvlUnit(ch) + "/√Hz" : "dBFS/√Hz") :
        mode === "dbc" ? "dBc" : "dBc/Hz";
};

// The frequency axis over the lines of a setting s ({L, x0, dx, centre}): the offset from the centre, or the absolute
// frequency; linear, with ticks at a nice step and their labels in the axis's unit (Hz, or mHz and µHz for a narrow
// offset span); an object as plot.js's freqAxisOf gives (at, frac, ticks, unit, log, fmin, fmax), which the 3D view's
// drawing takes.
function xAxis(s) {
    const abs = $("zs-faxis").value === "absolute";
    const base = abs ? s.centre : 0, lo = base + s.x0, hi = base + s.x0 + (s.L - 1) * s.dx, span = hi - lo;
    // the largest unit in which the span is at least 1, the smallest otherwise (absolute frequencies stay in Hz)
    const units = abs ? [[1, "Hz"]] : [[1, "Hz"], [1e-3, "mHz"], [1e-6, "µHz"]];
    const [scale, unit] = units.find(([sc]) => span / sc >= 1) || units[units.length - 1];
    const step = niceStep(span / scale, 6) * scale, ticks = [];
    for (let k = Math.ceil(lo / step - 1e-9); k * step <= hi + step * 1e-9; k++) {
        const f = k * step;
        ticks.push({f, label: fmt(f / scale, step / scale)});
    }
    return {lo, hi, scale, unit: abs ? "Hz" : (scale === 1 ? "Hz" : unit) + " from the centre", ticks, log: false,
            fmin: lo, fmax: hi, base, at: u => lo + u * (hi - lo), frac: f => (span > 0 ? (f - lo) / span : 0.5)};
}

// The level scale: Auto from the traces shown (10 dB steps, at most 200 dB), or Top and Bottom as the heading's steps
// set them.
function yRange(arrays) {
    if (!yAuto) return {top: yTop, bottom: yBottom};
    let mx = -Infinity, mn = Infinity;
    for (const a of arrays) for (const v of a) if (Number.isFinite(v)) { if (v > mx) mx = v; if (v < mn) mn = v; }
    if (!Number.isFinite(mx)) return {top: 0, bottom: -160};
    const top = 10 * Math.ceil((mx + 3) / 10);
    let bottom = 10 * Math.floor((mn - 3) / 10);
    if (top - bottom < 20) bottom = top - 20;
    if (top - bottom > 200) bottom = top - 200;
    yTop = top;
    yBottom = bottom;
    return {top, bottom};
}
function stepScale(which, dir) {
    if (yAuto) yAuto = false;
    if (which === "top") yTop = Math.max(yBottom + 10, yTop + 10 * dir);
    else yBottom = Math.min(yTop - 10, yBottom + 10 * dir);
    showScale();
    d3RepaintDue = true;
    requestDraw("zs"); requestDraw("sg"); requestDraw("d3");
}
function showScale() {
    say("zs-top-val", `${yTop}`);
    say("zs-bottom-val", `${yBottom}`);
    $("zs-y-auto").disabled = yAuto;
}

// ---- the zoom's plot ------------------------------------------------------------------------------------------------------

const scratch = {avg: new Float32Array(0), prog: new Float32Array(0)};
const sized = (k, n) => (scratch[k].length === n ? scratch[k] : (scratch[k] = new Float32Array(n)));

// A trace across the plot area: a line through the lines' points, or where they are denser than the pixels, each
// pixel column's lowest to highest value joined (an envelope), so that no peak goes missing.
function tracePath(c, P, vals, ax, s, top, bottom, color, width) {
    const L = vals.length, Y = v => P.m.t + P.ph * (top - v) / (top - bottom);
    const X = i => P.m.l + P.pw * ax.frac(ax.base + s.x0 + i * s.dx);
    c.strokeStyle = color;
    c.lineWidth = width;
    c.lineJoin = "round";
    c.beginPath();
    let pen = false;
    const cols = Math.max(1, Math.round(P.pw * P.dpr));
    if (L <= 2 * cols) {
        for (let i = 0; i < L; i++) {
            const v = vals[i];
            if (!Number.isFinite(v)) { pen = false; continue; }
            const x = X(i), y = Y(v);
            if (pen) c.lineTo(x, y); else c.moveTo(x, y);
            pen = true;
        }
    } else {
        for (let col = 0; col < cols; col++) {
            const i0 = Math.floor(col * L / cols), i1 = Math.max(i0 + 1, Math.floor((col + 1) * L / cols));
            let lo = Infinity, hi = -Infinity;
            for (let i = i0; i < i1; i++) { const v = vals[i]; if (Number.isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } }
            if (!Number.isFinite(lo)) { pen = false; continue; }
            const x = P.m.l + (col + 0.5) / P.dpr;
            if (pen) c.lineTo(x, Y(hi)); else c.moveTo(x, Y(hi));
            c.lineTo(x, Y(lo));
            pen = true;
        }
    }
    c.stroke();
}

function look() {
    const line = cssVar(TRACES[traceChannel() % TRACES.length]), marker = cssVar("--marker");
    return {draw: $("zs-draw").value, colour: $("zs-colour").value, cmap: $("zs-cmap").value, line, marker,
            bg: Wf3d.cssRgb(cssVar("--plot")), lineRgb: Wf3d.cssRgb(line), markerRgb: Wf3d.cssRgb(marker)};
}

function drawMain() {
    const P = plot, c = P.ctx;
    if (!P.visible) return;
    P.m.l = 64; P.m.r = 16;
    P.begin();
    if (!frame || !frame.L) {
        const on = state && state.zoom && state.zoom.on;
        P.message(on ? "Waiting for the zoom's first result" : "Choose a demodulator and a centre, then Start");
        P.frame("", "");
        return;
    }
    const s = frame, L = s.L, wholeEnbw = s.enbwLines * s.dx;
    const avg = sized("avg", L), prog = sized("prog", L);
    // the solid trace: the last completed record (the average Off) or the average; none before the first record
    const last = avgOff() ? lastRow() : null;
    const solid = avgOff() ? (last ? last.data : null) : (s.records > 0 ? s.avg : null);
    let unit = levelUnit();
    if (solid) unit = levels(solid, wholeEnbw, avg); else avg.fill(NaN);
    const showProg = $("zs-live").checked && (s.info & 4) !== 0;
    if (showProg) levels(s.prog, s.progEnbwHz, prog); else prog.fill(NaN);
    const {top, bottom} = yRange([avg, prog]);
    showScale();
    const ax = xAxis(s);
    for (const t of ax.ticks) P.gridX(ax.frac(t.f) * P.pw, t.label);
    const span = top - bottom, st = niceStep(span, 8);
    for (let v = Math.ceil(bottom / st) * st; v <= top + 1e-9; v += st) P.gridY(P.ph * (top - v) / span, fmt(v, st));
    P.clip();
    // the centre line: offset 0
    const xc = P.m.l + P.pw * ax.frac(ax.base);
    c.strokeStyle = cssVar("--grid");
    c.setLineDash([4, 4]);
    c.beginPath(); c.moveTo(lineAt(xc, P.dpr), P.m.t); c.lineTo(lineAt(xc, P.dpr), P.m.t + P.ph); c.stroke();
    c.setLineDash([]);
    const Lk = look();
    if (showProg) tracePath(c, P, prog, ax, s, top, bottom, Wf3d.mix(Lk.bg, Lk.lineRgb, 0.4), 1);
    if (solid) tracePath(c, P, avg, ax, s, top, bottom, Lk.line, 1.5);
    if (hoverX !== null) {  // the readout's line
        c.strokeStyle = cssVar("--frame");
        c.beginPath(); c.moveTo(lineAt(hoverX, P.dpr), P.m.t); c.lineTo(lineAt(hoverX, P.dpr), P.m.t + P.ph); c.stroke();
    }
    P.unclip();
    if (!solid && !showProg) P.message("The first record is still filling");
    P.frame(ax.unit, unit);
    if ((s.flags & FLAG_HELD) && !avgOff()) P.held("average stopped");
    const on = state && state.zoom && state.zoom.on;
    const quiet = performance.now() - frameAt > Math.max(3000, 3000 / rateNow());
    if (on && quiet) P.stale("no new result for 3 s");
    else if (s.state !== 2) P.stale(stateText(s));
    showReadout(ax, avg, prog, unit);
}

// The cursor readout in its six slots of fixed width (plan Section 140.2): the frequency with its unit, the level's
// name, value and unit, the record in progress's name and value; a slot without a value is left empty, and the whole
// line is the readout's title.
const READOUT_SLOTS = ["zs-ro-f", "zs-ro-avg-name", "zs-ro-avg", "zs-ro-unit", "zs-ro-prog-name", "zs-ro-prog"];
function sayReadout(texts) {
    READOUT_SLOTS.forEach((id, k) => { const t = texts[k] || ""; if ($(id).textContent !== t) $(id).textContent = t; });
    const line = texts.filter(Boolean).join(" ");
    if ($("zs-readout").title !== line) $("zs-readout").title = line;
}

function showReadout(ax, avg, prog, unit) {
    if (hoverX === null || !frame) { sayReadout([]); return; }
    const P = plot, s = frame, u = (hoverX - P.m.l) / P.pw;
    if (u < 0 || u > 1) { sayReadout([]); return; }
    const f = ax.at(u), i = Math.max(0, Math.min(s.L - 1, Math.round((f - ax.base - s.x0) / s.dx)));
    const fl = ax.base + s.x0 + i * s.dx;
    const a = Number.isFinite(avg[i]), p = Number.isFinite(prog[i]);
    sayReadout([`${fmt(fl / ax.scale, s.dx / ax.scale / 10)} ${ax.unit.split(" ")[0]}`,
                a ? (avgOff() ? "last record" : "average") : "", a ? avg[i].toFixed(1) : "", a || p ? unit : "",
                p ? "in progress" : "", p ? prog[i].toFixed(1) : ""]);
}

function stateText(s) {
    const j = s.demod + 1;
    switch (s.state) {
    case 0: return "the zoom is off";
    case 1: return "settling: the chain fills after a start";
    case 3: return `demodulator ${j} is off`;
    case 4: return `demodulator ${j} has no reference`;
    case 5: return "the band lies outside the input's";
    default: return "";
    }
}

function showProgress() {
    if (!frame) return;
    const s = frame, fout = s.rate / Math.pow(2, s.m);
    $("zs-progress").value = s.N > 0 ? s.n / s.N : 0;
    say("zs-progress-text", `${fixedCount(s.n)} of ${fixedCount(s.N)}, ${fixedTime(s.n / fout)} of ${fixedTime(s.N / fout)}`);
}

function showReading() {
    const s = frame;
    const on = state && state.zoom && state.zoom.on;
    if (!s) {
        say("zs-r-centre", ""); say("zs-r-span", ""); showResolution("", "", "");
        say("zs-r-state", on ? "Waiting for the zoom's first result." : "The zoom is off.", "");
        say("zs-avg-info", "");
        say("zs-r-avg", "");
        return;
    }
    const fout = s.rate / Math.pow(2, s.m), d = demodCfg(s.demod);
    const ref = d ? (d.ref === "generator" ? `locked to tone ${d.ref_index + 1}` : d.ref === "pll" ?
        `following PLL ${d.ref_index + 1}` : "a fixed oscillator") : "";
    say("zs-r-centre", `Centre ${Engineering.cursorFrequency(s.centre, s.dx / 10)}, demodulator ${s.demod + 1}${ref ? ", " + ref : ""}`);
    say("zs-r-span", `Span ${spanText(SPAN_SHARE * fout)}, lines ${spanText(s.dx)} apart; output ${spanText(fout).replace("Hz", "Sa/s")} (m = ${s.m})`);
    showResolution(s.info & 4 ? spanText(s.progEnbwHz) : "-", spanText(s.enbwLines * s.dx), timeText(s.N / fout));
    const clips = [(s.info & 1) && "an averaged record held a clipped sample", (s.info & 2) && "the record in progress holds one"]
        .filter(Boolean);
    const lost = s.lost ? `${s.lost} record${s.lost === 1 ? "" : "s"} lost (the engine's worker fell behind)` : "";
    const text = [s.state === 2 ? "Running" : stateText(s).replace(/^./, ch => ch.toUpperCase()), ...clips, lost]
        .filter(Boolean).join("; ") + ".";
    say("zs-r-state", text, s.state === 2 && !clips.length && !lost ? "" : "status-warning");
    const last = avgOff() ? lastRow() : null;
    const avg = avgOff() ? (last ? "Off: the last completed record is drawn" +
        (rowCtx && rowCtx.rpr > 1 ? `, the average of ${rowCtx.rpr} records as its row is` : "") :
        "Off: no record completed yet") : s.records === 0 ? "No record averaged yet" :
        `${s.records} record${s.records === 1 ? "" : "s"} averaged` +
        (s.flags & FLAG_COMPLETE ? `: complete` : s.count ? ` of ${s.count}` : "") + (s.flags & FLAG_HELD ? ", stopped" : "");
    say("zs-avg-info", avg + ".");
    say("zs-r-avg", avg + ".");  // the Status panel's line (plan Section 140)
}

// The resolution readout: the record in progress's and a whole record's in slots of fixed width (plan Section 99.15),
// the record's length after them; the whole line is the paragraph's title.
function showResolution(now, whole, rec) {
    for (const [id, t] of [["zs-r-res-now", now], ["zs-r-res-whole", whole], ["zs-r-res-rec", rec]])
        if ($(id).textContent !== t) $(id).textContent = t;
    const title = now || whole ? `Resolution ${now} now, ${whole} whole; record ${rec}` : "";
    if ($("zs-r-res").title !== title) $("zs-r-res").title = title;
}

// The newest row of the frame's setting and start: the last completed record when the average is Off.
function lastRow() {
    const s = frame;
    if (!s || !rowCtx || !rows.length) return null;
    return rowCtx.generation === s.generation && rowCtx.epoch === s.epoch && rowCtx.L === s.L ? rows[0] : null;
}

// The rows a view draws: those newer than its Clear's mark, or all of them for a mark of another setting or start.
function shownRows(v) {
    const k = clearMarks[v];
    if (!k || !rowCtx || k.generation !== rowCtx.generation || k.epoch !== rowCtx.epoch) return rows;
    let n = 0;
    while (n < rows.length && rows[n].q > k.q) n++;
    return n === rows.length ? rows : rows.slice(0, n);
}
// Clear on a view: its mark at the newest row, and the gateway's kept rows dropped, so that a reload does not bring
// them back; the other view and the last record keep theirs.
function clearView(v) {
    clearMarks[v] = rows.length && rowCtx ? {generation: rowCtx.generation, epoch: rowCtx.epoch, q: rows[0].q} : null;
    send({type: "zoom", action: "clear_rows"});
    if (v === "d3") d3RepaintDue = true;
    showSgInfo();
    requestDraw(v);
}

// ---- the spectrogram ------------------------------------------------------------------------------------------------------

// A row's levels in the level shown, kept with the row until the level, the units or the window's bandwidth change.
function rowLevels(row) {
    const key = `${$("zs-level").value}|${CalUnits.system()}|${chanOffset(traceChannel())}|${frame ? frame.enbwLines : 0}`;
    if (row.levelKey !== key) {
        row.levels = row.levels && row.levels.length === row.data.length ? row.levels : new Float32Array(row.data.length);
        levels(row.data, frame && rowCtx ? frame.enbwLines * rowCtx.dx : NaN, row.levels);
        row.levelKey = key;
    }
    return row.levels;
}

function showSgInfo() {
    if (!rowCtx) { say("zs-sg-info", ""); say("zs-3d-info", ""); return; }
    const sgRows = shownRows("sg"), d3Rows = shownRows("d3");
    const text = `${sgRows.length} row${sgRows.length === 1 ? "" : "s"}, ${timeText(rowCtx.rowSeconds)} each` +
        (rowCtx.rpr > 1 ? ` (${rowCtx.rpr} records)` : "");
    say("zs-sg-info", text);
    say("zs-3d-info", `${Math.min(d3Rows.length, slicesN())} of ${slicesN()} slices`);
}

let sgImage = null;
function drawSg() {
    const P = sgPlot, c = P.ctx;
    if (!P.visible) return;
    P.m.l = 64; P.m.r = 16;
    P.begin();
    const rows = shownRows("sg");  // this view's rows: those after its Clear
    if (!rows.length || !rowCtx) {
        P.message("One row comes with each completed record");
        P.frame("", "");
        return;
    }
    const ax = xAxis(rowCtx), top = yTop, bottom = yBottom;  // the zoom plot's level scale
    const W = Math.max(1, Math.round(P.pw * P.dpr)), H = Math.max(1, Math.round(P.ph * P.dpr));
    const n = Math.min(rows.length, H);
    const C = Wf3d.columns(W, rowCtx.L, rowCtx.dx, ax, ax.base + rowCtx.x0);
    if (!sgImage || sgImage.cv.width !== W || sgImage.cv.height !== H) sgImage = Wf3d.canvasOf(W, H, sgImage);
    const img = sgImage.cx.createImageData(W, H), px = img.data;
    const map = COLORMAPS[$("zs-cmap").value] || COLORMAPS.viridis, span = top - bottom;
    const bg = Wf3d.cssRgb(cssVar("--plot"));
    for (let y = 0; y < H; y++) {
        const k = Math.floor(y * n / H), r = rowLevels(rows[k]);
        for (let col = 0; col < W; col++) {
            let v;
            if (C.hi[col] >= 0) { v = -Infinity; for (let i = C.lo[col]; i <= C.hi[col]; i++) if (r[i] > v) v = r[i]; }
            else { const i = C.lo[col], w = C.w[col]; v = (1 - w) * r[i] + w * r[i + 1]; }
            const o = 4 * (y * W + col);
            if (!Number.isFinite(v)) { px[o] = bg[0]; px[o + 1] = bg[1]; px[o + 2] = bg[2]; px[o + 3] = 255; continue; }
            const e = map[Math.max(0, Math.min(255, Math.round((v - bottom) / span * 255)))];
            px[o] = 255 * e[0]; px[o + 1] = 255 * e[1]; px[o + 2] = 255 * e[2]; px[o + 3] = 255;
        }
    }
    sgImage.cx.putImageData(img, 0, 0);
    const smooth = c.imageSmoothingEnabled;
    c.imageSmoothingEnabled = false;
    c.drawImage(sgImage.cv, P.m.l, P.m.t, P.pw, P.ph);
    c.imageSmoothingEnabled = smooth;
    // a row after a gap: a mark at its left edge
    c.fillStyle = cssVar("--marker");
    for (let k = 0; k < n; k++) if (rows[k].brk) c.fillRect(P.m.l, P.m.t + P.ph * k / n, 3, Math.max(1, P.ph / n));
    for (const t of ax.ticks) P.gridX(ax.frac(t.f) * P.pw, t.label);
    // the ages of the rows, from the newest row's end (0 at the top)
    const t0 = rows[0].end / rowCtx.rate, age = rows[n - 1] ? t0 - rows[n - 1].end / rowCtx.rate : 0;
    const total = Math.max(age, rowCtx.rowSeconds), tu = Engineering.time(total), step = niceStep(total / tu.scale, 4);
    for (let a = 0; a <= total / tu.scale + 1e-9; a += step) P.gridY(P.ph * a * tu.scale / total, fmt(-a, step));
    P.frame(ax.unit, tu.unit);
}

// ---- the 3D view (wf3d.js) --------------------------------------------------------------------------------------------------

const slicesN = () => parseInt($("zs-slices").value, 10) || 40;
function d3Geometry(P) {
    return Wf3d.geometry(P, {n: slicesN(), i0: 0}, (parseFloat($("zs-height").value) || 55) / 100,
                         parseFloat($("zs-angle").value) || 0);
}
function d3Columns(g, ax) {
    const key = `${g.Mw}|${rowCtx.L}|${rowCtx.dx}|${ax.lo}|${ax.hi}`;
    if (d3Cols && d3Cols.key === key) return d3Cols;
    d3Cols = Object.assign(Wf3d.columns(g.Mw, rowCtx.L, rowCtx.dx, ax, ax.base + rowCtx.x0), {key});
    return d3Cols;
}
const d3Scale = () => ({top: yTop, bottom: yBottom, floor: null, off: 0, lin: false, rel: 0});
const d3Key = (g, C, sc, L) => [g.W, g.H, g.n, g.hs, g.dy, g.dx, C.key, sc.top, sc.bottom, L.draw, L.colour, L.cmap,
                                L.line, L.marker, L.bg.join(","), $("zs-level").value, CalUnits.system()].join("|");
// The slices, newest first, as many as the stack and the places past its front show.
function slices3d(g) {
    const rows = shownRows("d3");  // this view's rows: those after its Clear
    const n = Math.min(rows.length, g.n + Wf3d.spill(g));
    const out = new Array(n);
    for (let k = 0; k < n; k++) out[k] = {data: rowLevels(rows[k]), brk: rows[k].brk};
    return out;
}
// The newest slice alone, for a new row's shift (addRow): a list of at most one.
function newest3d() {
    const r = shownRows("d3")[0];
    return r ? [{data: rowLevels(r), brk: r.brk}] : [];
}
function draw3d() {
    const P = d3Plot, c = P.ctx;
    if (!P.visible) return;
    P.m.l = 64; P.m.r = 72;
    P.begin();
    if (!shownRows("d3").length || !rowCtx) {
        P.message("One slice comes with each completed record");
        P.frame("", "");
        return;
    }
    const g = d3Geometry(P), ax = xAxis(rowCtx), C = d3Columns(g, ax), sc = d3Scale(), Lk = look();
    const key = d3Key(g, C, sc, Lk);
    if (d3RepaintDue || key !== d3.key || !d3.pic) {
        d3.repaint(slices3d(g), g, C, sc, Lk, key);
        d3RepaintDue = false;
    }
    Wf3d.drawFloor(c, P, g, ax);
    const smooth = c.imageSmoothingEnabled;
    c.imageSmoothingEnabled = false;
    c.drawImage(d3.pic.cv, P.m.l, P.m.t, g.W / g.dpr, g.H / g.dpr);
    c.imageSmoothingEnabled = smooth;
    Wf3d.drawLabels(P.actx, P, g, ax, sc, levelUnit(), rowCtx.rowSeconds);  // margins and plot area (Section 153)
    P.frame("", "");
}

// ---- the panels that fold ---------------------------------------------------------------------------------------------------

function setFolded(v, on) {
    const panel = $(`zs-${v}-panel`), b = $(`zs-${v}-min`);
    panel.classList.toggle("minimized", on);
    try { localStorage.setItem(FOLD_KEY(v), on ? "1" : "0"); } catch (_) { /* not kept */ }
    b.textContent = on ? "\uE923" : "\uE921";  // Restore, Minimize (Segoe Fluent Icons)
    b.title = on ? "Restore" : "Minimize";
    b.setAttribute("aria-label", b.title);
    d3RepaintDue = true;
    requestDraw("zs"); requestDraw("sg"); requestDraw("d3");
}
for (const v of ["sg", "3d"]) {
    $(`zs-${v}-min`).addEventListener("click", () => setFolded(v, !$(`zs-${v}-panel`).classList.contains("minimized")));
    let saved = null;
    try { saved = localStorage.getItem(FOLD_KEY(v)); } catch (_) { /* none */ }
    if (saved === "1") setFolded(v, true);
}

// ---- the controls -------------------------------------------------------------------------------------------------------

const zoomOn = () => !!(state && state.zoom && state.zoom.on);
$("zs-on").addEventListener("click", () => start());
$("zs-single").addEventListener("click", () => start("single"));
$("zs-sg-clear").addEventListener("click", () => clearView("sg"));
$("zs-3d-clear").addEventListener("click", () => clearView("d3"));
$("zs-live").addEventListener("change", () => requestDraw("zs"));
$("zs-off").addEventListener("click", () => send({type: "zoom", action: "off"}));
$("zs-clear").addEventListener("click", () => send({type: "zoom", action: "clear"}));
$("zs-stop").addEventListener("click", () => send({type: "zoom", action: frame && (frame.flags & FLAG_HELD) ? "continue" : "stop"}));
// a new centre while the zoom runs: the reference and the zoom set again
for (const id of ["zs-from", "zs-tone", "zs-pll", "zs-demod"]) {
    $(id).addEventListener("change", () => {
        if (id === "zs-demod") followDemod();  // the new demodulator's centre in the box (Section 99.20)
        showFrom();
        showDemod();
        if (id !== "zs-from" && zoomOn() && performance.now() - sentAt > 300) start();
    });
}
$("zs-centre").addEventListener("change", () => { if (zoomOn() && $("zs-from").value === "typed") start(); });
// the record's settings while the zoom runs: the zoom set again (its update rate and count change in place)
for (const id of ["zs-span", "zs-lines", "zs-window", "zs-records", "zs-count", "zs-rate"]) {
    $(id).addEventListener("change", () => {
        showFrom();
        showRate();
        if (id === "zs-records") {  // Off or an average: the line, the plot and its buttons at once
            showReading();
            requestDraw("zs");
            $("zs-clear").disabled = $("zs-stop").disabled = !zoomOn() || avgOff();
        }
        if (zoomOn()) {
            const bad = id === "zs-span" && frame ? bandProblem(frame.centre) : null;
            if (bad) sayLocal(bad); else sendZoom();
        }
    });
}
$("zs-rate-auto").addEventListener("click", () => {
    $("zs-rate").value = "";
    $("zs-rate").dispatchEvent(new Event("change"));
});
for (const id of ["zs-level", "zs-faxis"]) {
    $(id).addEventListener("change", () => {
        yAuto = true;
        d3RepaintDue = true;
        requestDraw("zs"); requestDraw("sg"); requestDraw("d3");
    });
}
for (const id of ["zs-cmap", "zs-slices", "zs-angle", "zs-height", "zs-draw", "zs-colour"]) {
    $(id).addEventListener("change", () => { d3RepaintDue = true; showSgInfo(); requestDraw("sg"); requestDraw("d3"); });
}
$("zs-top-dn").addEventListener("click", () => stepScale("top", -1));
$("zs-top-up").addEventListener("click", () => stepScale("top", 1));
$("zs-bottom-dn").addEventListener("click", () => stepScale("bottom", -1));
$("zs-bottom-up").addEventListener("click", () => stepScale("bottom", 1));
$("zs-y-auto").addEventListener("click", () => { yAuto = true; d3RepaintDue = true; requestDraw("zs"); requestDraw("sg"); requestDraw("d3"); });
plot.canvas.addEventListener("mousemove", e => {
    const r = plot.canvas.getBoundingClientRect();
    hoverX = e.clientX - r.left;
    requestDraw("zs");
});
plot.canvas.addEventListener("mouseleave", () => { hoverX = null; requestDraw("zs"); });
CalUnits.attach($("zs-units"), {kinds: ["input"], warn: $("zs-units-warn")});
CalUnits.onChange(() => { yAuto = true; d3RepaintDue = true; requestDraw("zs"); requestDraw("sg"); requestDraw("d3"); });

// The demodulator named in the address (?demod=N, from 0: the Lock-in page's Zoom), after header.js has restored the
// kept fields, so that the address wins.
document.addEventListener("DOMContentLoaded", () => {
    const q = new URLSearchParams(location.search).get("demod");
    if (q !== null && /^[0-7]$/.test(q) && $("zs-demod").value !== q) {
        $("zs-demod").value = q;
        $("zs-demod").dispatchEvent(new Event("change"));
    }
});

// ---- the main page's spectrum cursor --------------------------------------------------------------------------------------

const cursorChannel = typeof BroadcastChannel === "function" ? new BroadcastChannel("scm-spectrum-cursor") : null;
if (cursorChannel) {
    cursorChannel.onmessage = ev => {
        const m = ev.data;
        if (!m || m.type !== "cursor" || !(m.hz > 0) || !Number.isFinite(m.hz)) return;
        spectrumCursorHz = m.hz;
        showCursor();
    };
}

// ---- the connection ------------------------------------------------------------------------------------------------------

function sendViews() {
    send({type: "views", scope: false, spectrum: false, spectrogram: false, readout: false, zoom: true});
}
function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";
    ws.onopen = sendViews;
    ws.onmessage = ev => {
        if (typeof ev.data === "string") {
            const m = JSON.parse(ev.data);
            if (m.type === "page") ScmReplies.hello(m);
            else if (m.type === "state") showState(m);
            return;
        }
        const kind = new DataView(ev.data).getUint32(0, true);
        if (kind === KIND_ZOOM) takeTraces(ev.data);
        else if (kind === KIND_ZOOM_ROWS) takeRows(ev.data);
    };
    ws.onclose = () => {
        if (globalThis.ScmHeader?.isShutDown) return;
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}
connect();
setInterval(() => {
    if (frame) requestDraw("zs");  // the stale mark after 3 s without a result
    // the rows stopped: every slice drawn again once, as the 3D waterfall window does (the picture then exact, not
    // only to the edges' rounding of design B)
    if (!restDrawn && rows.length && performance.now() - lastRowAt > 1000) {
        restDrawn = true;
        d3RepaintDue = true;
        requestDraw("d3");
    }
}, 1000);
showFrom();
showRate();
showScale();
requestDraw("zs"); requestDraw("sg"); requestDraw("d3");
