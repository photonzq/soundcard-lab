// The meters page (notes/framework/interfaces.md, Section 19): one small panel per reading, added, closed, set and
// moved by the user, the layout kept in the browser's local storage. The engine computes the meters on every sample
// (message "meters"); the peak frequency, the frequency from crossings and the distortion figures come from the
// gateway's measurements in the readout (Section 18). A trend plot at the bottom draws chosen readings against time.
// With Harmonics ticked, a table under the toolbar shows the engine's coherent harmonic readings of each channel
// (Section 26.6).
// The readings show in full-scale units, or in volts or sound pressure where the calibration in force allows and the
// user picks them in the toolbar (units.js; Section 22.6): see "physical units" below.
"use strict";

const $ = id => document.getElementById(id);
const STORE = "scm.meters.v1";
const HISTORY = 300;  // values kept for a panel's history line

// Readings: label, where the value comes from, and the units it can be shown in. "dBFS" and "FS" name what a reading
// is in full-scale terms, a level referred to a full-scale sine or a value in full-scale units; the page shows them in
// the units chosen (shownUnit below), and a panel or trace keeps "dBFS" or "FS" whatever the choice.
const READINGS = {
    rms: {label: "RMS", src: "meters", key: "rms", units: ["dBFS", "FS"]},
    ac_rms: {label: "AC RMS", src: "meters", key: "ac_rms", units: ["dBFS", "FS"]},
    mean: {label: "DC (mean)", src: "meters", key: "mean", units: ["FS"]},
    peak: {label: "Peak", src: "meters", key: "peak", units: ["FS", "dBFS"]},
    pkpk: {label: "Peak to peak", src: "meters", key: "pkpk", units: ["FS"]},
    max: {label: "Maximum", src: "meters", key: "max", units: ["FS"]},
    min: {label: "Minimum", src: "meters", key: "min", units: ["FS"]},
    crest: {label: "Crest factor", src: "meters", key: "crest", units: ["ratio", "dB"]},
    level: {label: "Sound level", src: "level", units: ["dBFS"]},
    peak_hold: {label: "Peak hold", src: "meters", key: "peak_hold", units: ["FS", "dBFS"]},
    peak_freq: {label: "Peak frequency", src: "spectrum", key: "f1_hz", units: ["Hz"]},
    freq: {label: "Frequency (crossings)", src: "waveform", key: "freq_hz", units: ["Hz"]},
    thd: {label: "THD", src: "spectrum", key: "thd_pct", units: ["%"]},
    thdn: {label: "THD+N", src: "spectrum", key: "thdn_pct", units: ["%"]},
    snr: {label: "SNR", src: "spectrum", key: "snr_db", units: ["dB"]},
};
const WEIGHTINGS = {z: "Z", a: "A", c: "C"};
const TIMES = {f: "Fast", s: "Slow", eq: "Leq", fmax: "Max (Fast)"};
// The symbols of IEC 61672-1 that sound level meters show: L, the frequency weighting, then the time weighting.
const TIME_SYMBOLS = {f: "F", s: "S", eq: "eq", fmax: "Fmax"};
const TIME_WORDS = {f: "Fast time weighting", s: "Slow time weighting", eq: "equivalent level since the reset",
                    fmax: "largest Fast level since the reset"};
const DEFAULTS = [
    {reading: "rms", ch: 0, unit: "dBFS", digits: 2, history: true},
    {reading: "level", ch: 0, weighting: "a", time: "f", unit: "dBFS", digits: 1, history: true},
    {reading: "pkpk", ch: 0, unit: "FS", digits: 4, history: false},
    {reading: "peak_freq", ch: 0, unit: "Hz", digits: 2, history: false},
];

let ws = null;
let channels = 1;
let panels = [];
let nextId = 1;
let lastMeters = null, lastReadout = null;

const TREND_COLORS = ["--ch1", "--ch2", "--ch3", "--ch4", "--cross", "--marker"];  // style.css, Section 9
const TREND_KEEP_S = 3600;  // values kept per trace, whatever span is shown
const SPANS = {30: "30 s", 60: "1 min", 300: "5 min", 900: "15 min", 3600: "1 h"};
const DEFAULT_TRACES = [{reading: "rms", ch: 0, unit: "dBFS"},
                        {reading: "level", ch: 0, weighting: "a", time: "f", unit: "dBFS"}];
const trend = {span: 60, traces: [], nextId: 1};
let trendPlot = null, trendPending = false;
const nowS = () => Date.now() / 1000;
const traceSpec = t => ({reading: t.reading, ch: t.ch, unit: t.unit, weighting: t.weighting, time: t.time});
const sameTrace = (a, b) => a.reading === b.reading && a.ch === b.ch && a.unit === b.unit &&
    (a.reading !== "level" || (a.weighting === b.weighting && a.time === b.time));
// Whether a message from `source` ("meters" or "readout") carries a reading.
const feeds = (reading, source) => {
    const src = READINGS[reading].src;
    return source === "meters" ? (src === "meters" || src === "level") : (src === "spectrum" || src === "waveform");
};

// ---- data that stopped coming, and readings that are frozen (usability review 3.1) ---------------------------------
// A reading is "live", "held" (its source still answers but does not change: the main page's spectrum average held or
// complete, or its scope stopped) or "stale" (the gateway connection lost, or nothing from its source for a while). A
// stale value shows as "-", a held one with "held", and the trend takes points only from live readings.
let lastMetersAt = 0, lastReadoutAt = 0, staleSince = null, lastState = null;

function staleText() {
    const why = !ws || ws.readyState !== WebSocket.OPEN ? "the gateway is not reachable" : "nothing from the engine";
    return `no data since ${new Date(staleSince).toTimeString().slice(0, 8)}: ${why}`;
}

function sourceState(src) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "stale";
    if (src === "meters" || src === "level") {
        const interval = parseFloat($("mt-interval").value) || 0.1;
        return lastMetersAt && Date.now() - lastMetersAt > Math.max(2000, 4000 * interval) ? "stale" : "live";
    }
    if (!lastReadout) return "live";  // nothing yet: the panel shows "-" anyway
    if (Date.now() - lastReadoutAt > 2000) return "stale";
    if (src === "spectrum" && (lastReadout.hold || lastReadout.complete)) return "held";
    if (src === "waveform" && lastReadout.run_state === "stopped") return "held";
    return "live";
}

// Once a second: the panels again (a value that stopped coming becomes "-"), the toolbar's note, and the break's note
// once its 5 s are over.
function checkStale() {
    panels.forEach(render);
    const was = staleSince;
    const stale = sourceState("meters") === "stale";
    if (stale && !staleSince) staleSince = lastMetersAt || Date.now();
    if (!stale) staleSince = null;
    if (staleSince) {
        $("mt-info").textContent = staleText();
        $("mt-info").title = $("mt-info").textContent;
        $("mt-info").className = "small status-error";
    }
    showBreak();
    if (staleSince !== was) {
        showHarmonics();
        scheduleTrend();
    }
}

// A break in the engine's data (a channel's `break` in a meters message): its own cell of the status strip, in the
// caution colour, held for 5 s after the last interval that had one, so that a break seen for one interval is still
// read (ui_audit.md, MTR-1). The clipping of the input is the header's "Input clipping", held the same 5 s, and is not
// repeated here.
const BREAK_HOLD_MS = 5000;
let lastBreakAt = 0;
function showBreak() {
    const on = lastBreakAt > 0 && Date.now() - lastBreakAt < BREAK_HOLD_MS && !staleSince;
    const text = on ? "a break in the data" : "";
    const el = $("mt-break");
    if (el.textContent !== text) el.textContent = text;
    el.title = on ? `a break in the data, the last at ${new Date(lastBreakAt).toTimeString().slice(0, 8)}` : "";
}

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        return true;
    }
    globalThis.ScmHeader?.notSent();  // not dropped in silence: the change did not reach the gateway (header.js)
    return false;
}

function save() {
    // the layout only: not the element, the history line, the SI prefix shown last or the value's width in characters
    // (render), which belong to the view
    const keep = panels.map(({id, el, hist, lastPrefix, chars, ...p}) => p);  // eslint-disable-line no-unused-vars
    localStorage.setItem(STORE, JSON.stringify({interval: $("mt-interval").value, panels: keep,
                                                harmonics: harmSetting(),
                                                trend: {span: trend.span, traces: trend.traces.map(traceSpec)}}));
}

function load() {
    let s = null;
    try { s = JSON.parse(localStorage.getItem(STORE) || "null"); } catch { s = null; }
    if (s && s.interval) $("mt-interval").value = s.interval;
    if (s && s.harmonics) {
        $("mt-harm-on").checked = s.harmonics.on === true;
        if (["0", "1", "2", "3"].includes(String(s.harmonics.tone))) $("mt-harm-tone").value = String(s.harmonics.tone);
        if (["periods", "hann"].includes(s.harmonics.window)) $("mt-harm-window").value = s.harmonics.window;
    }
    (s && Array.isArray(s.panels) ? s.panels : DEFAULTS).forEach(p => addPanel(p, false));
    if (s && s.trend && SPANS[s.trend.span]) {
        trend.span = s.trend.span;
        $("mt-tr-span").value = String(s.trend.span);
    }
    (s && s.trend && Array.isArray(s.trend.traces) ? s.trend.traces : DEFAULT_TRACES).forEach(t => addTrace(t, false));
    renderTraceList();
}

// A panel's title, short enough for a narrow panel, and its tooltip in words.
function title(p) {
    const r = READINGS[p.reading];
    const what = p.reading === "level" ? `L${WEIGHTINGS[p.weighting]}${TIME_SYMBOLS[p.time]}` : r.label;
    return `Ch ${p.ch + 1} · ${what}`;
}

function longTitle(p) {
    const r = READINGS[p.reading];
    const extra = p.reading === "level" ? `, ${WEIGHTINGS[p.weighting]} weighting, ${TIME_WORDS[p.time]}` : "";
    return `Channel ${p.ch + 1}: ${r.label.toLowerCase()}${extra}`;
}

// The value of a panel's reading from the latest messages, in its unit in full-scale terms (dBFS, FS, a ratio, Hz,
// %), or null. valueOf below gives it in the units shown.
function valueFs(p) {
    const r = READINGS[p.reading];
    let v = null;
    if (sourceState(r.src) === "stale") return null;
    if (r.src === "meters" || r.src === "level") {
        const c = lastMeters && lastMeters.channels[p.ch];
        if (!c) return null;
        v = r.src === "level" ? c.levels[(p.weighting || "a") + (p.time || "f")] : c[r.key];
    } else {
        const m = lastReadout && lastReadout.measurements;
        const list = m ? (r.src === "spectrum" ? m.spectrum : m.waveform) : null;
        const c = list && list[p.ch];
        v = c ? c[r.key] : null;
    }
    if (v === null || v === undefined || !Number.isFinite(v)) return null;
    if (p.unit === "dBFS" && r.src === "meters") {
        // rms values: 20 log10(x sqrt(2)), a full-scale sine at 0 dBFS (AES17); peaks: 20 log10(x)
        const k = (r.key === "peak" || r.key === "peak_hold") ? 1 : Math.SQRT2;
        return v > 0 ? 20 * Math.log10(v * k) : null;
    }
    if (p.unit === "dB" && r.key === "crest") return v > 0 ? 20 * Math.log10(v) : null;
    return v;
}

// ---- physical units (interfaces.md, Section 22.6) -------------------------------------------------------------------
// The engine's readings are in full-scale units (Section 19.1), and so are the values this page keeps: the panels'
// history lines and the trend's values. The page converts a value only when it shows or exports it, with the
// calibration in force and the units chosen in the toolbar, so that a new choice or a new calibration redraws
// everything at once, the trend's past values included. Which conversion a reading takes follows from its unit in
// full-scale terms:
//   "dBFS", a level referred to a full-scale sine: the rms values as 20 log10(sqrt 2 x_rms), the sound levels and
//     Leq (Section 19.1). They take the channel's offset: + 20 log10(K / sqrt 2) for dBV, 2.2185 dB more for dBu
//     (plan, Eq. 76), + L_FS for dB SPL (Eq. 79). A peak kept in dB, 20 log10(peak) dBFS, is shown as its value
//     instead, 10^(L/20) FS times the factor in V or Pa: a peak in dBV would need the convention of a sine with that
//     peak, so dB is kept for the rms levels and a peak reads as a value (the user's decision; plan Table 57).
//   "FS", a value in full-scale units: the rms and ac rms values, the mean, the peak, the maximum, the minimum, the
//     peak to peak and the peak hold. They take the channel's factor: V = K x (Eq. 75), in Pa sqrt 2 p0 10^(L_FS / 20)
//     per FS, so that a full-scale sine's rms value, 1/sqrt 2 FS, is the pressure of L_FS dB SPL.
// Ratios (the crest factor, also in dB, THD, THD+N, SNR) and frequencies stay as they are. A channel that the
// calibration cannot convert in the units chosen stays in full scale and its unit says so (units.js).
// A value in V or Pa is shown with an SI prefix that puts it in [1, 1000), 2.000 mV rather than 0.002 V (units.js,
// CalUnits.prefix): a panel keeps the prefix it showed last while the value stays near it (panelPrefix), and the
// trend's axis takes the prefix of its range. The prefix is only how a value is written: the values kept stay in
// full-scale terms, conversions give base units, and the trend's CSV keeps V and Pa, so that a file is read alike
// whatever the prefix on screen. Levels in dB, full-scale units, ratios, Hz and % take no prefix.

// The peaks offered in dB (Peak, Peak hold), and whether one kept in dB is shown as a value in V or Pa: physical
// units are chosen and the channel has the factor they need.
const PEAKS = ["peak", "peak_hold"];
function peakAsValue(unit, ch, reading) {
    return unit === "dBFS" && PEAKS.includes(reading) && CalUnits.system() !== "fs" &&
        CalUnits.factor(ch, "input") !== null;
}

// The units a reading offers for channel `ch`: a peak shown as a value has one, the unit it is kept in (both would
// read V).
function unitsFor(reading, ch, kept) {
    const r = READINGS[reading];
    return peakAsValue("dBFS", ch, reading) ? [r.units.includes(kept) ? kept : r.units[0]] : r.units;
}

// The unit a reading of channel `ch`, kept as `unit`, is shown in.
function shownUnit(unit, ch, reading) {
    if (peakAsValue(unit, ch, reading)) return CalUnits.linearUnit(ch, "input");
    if (unit === "dBFS") return CalUnits.levelUnit(ch, "input");
    if (unit === "FS") return CalUnits.linearUnit(ch, "input");
    return unit;
}

// The conversion from full-scale terms to the units shown, for one channel's readings kept as `unit` (interfaces.md,
// Section 22.6): a level plus the channel's offset, a value times its factor, anything else as it is. A channel the
// calibration cannot convert has neither, and its values pass unchanged under the full-scale unit that shownUnit names.
function converter(unit, ch, reading) {
    if (peakAsValue(unit, ch, reading)) {
        const f = CalUnits.factor(ch, "input");
        return v => 10 ** (v / 20) * f;
    }
    if (unit === "dBFS") {
        const o = CalUnits.offset(ch, "input") ?? 0;
        return v => v + o;
    }
    if (unit === "FS") {
        const f = CalUnits.factor(ch, "input") ?? 1;
        return v => v * f;
    }
    return v => v;
}

const toShown = (v, unit, ch, reading) => (v === null ? null : converter(unit, ch, reading)(v));

// The value of a panel's reading in the units shown, or null.
function valueOf(p) {
    return toShown(valueFs(p), p.unit, p.ch, p.reading);
}

// Whether a reading of channel `ch` kept as `unit` stays in full scale although physical units are chosen: the same
// test as the unit's own in units.js (levelUnit, linearUnit).
function staysFs(unit, ch) {
    if (CalUnits.system() === "fs") return false;
    if (unit === "dBFS") return CalUnits.offset(ch, "input") === null;
    return unit === "FS" && CalUnits.factor(ch, "input") === null;
}

// Why a channel's readings stay in full scale, for a tooltip.
function staysFsWhy(ch) {
    const needs = CalUnits.system() === "spl" ? "sound pressure offset (L_FS)" : "factor K in V/FS";
    return `Channel ${ch + 1} has no ${needs} in the calibration in force, so this reading stays in full scale`;
}

// The tooltip of a panel's unit: why its value does not change, why it stays in full scale, or the units and the
// calibration it is shown in.
function unitNote(p, held) {
    if (held) return "The main page's average is held or complete, or its scope stopped: this value does not change";
    if (CalUnits.system() === "fs" || (p.unit !== "dBFS" && p.unit !== "FS")) return "";
    if (staysFs(p.unit, p.ch)) return staysFsWhy(p.ch);
    return CalUnits.describe();
}

function format(v, digits) {
    return v === null ? "-" : fixedText(v, digits);
}

// The panel's value in a fixed-width box (interfaces.md, Section 9): integer digits and sign by the unit's range, the
// panel's own decimals, so that the number holds still; a value beyond the range widens the box. A value in volts or
// pascals is written with its SI prefix (panelPrefix), its number in [1, 1000), so three integer digits hold it
// whatever the prefix and the box keeps its width when the prefix changes; `unit` is the unit without the prefix.
const UNIT_WIDTH = {dBFS: [3, true], dB: [3, true], FS: [1, true], ratio: [3, false], Hz: [5, false], "%": [3, false],
                    dBV: [3, true], dBu: [3, true], "dB SPL": [3, true], V: [3, true], Pa: [3, true]};
function valueBox(v, unit, digits) {
    const [int, signed] = UNIT_WIDTH[unit] || [4, true];
    return fnum(v, int, digits, signed);
}

// The width in characters of the box valueBox gives (fnum in plot.js), for the panel's fitted size (MTR-9): the box's
// own width, which fnum keeps whatever the value (a longer value is fitted in it; ui_audit.md, LAY-1), so that the
// digits keep their size as the values change.
function valueChars(unit, digits) {
    const [int, signed] = UNIT_WIDTH[unit] || [4, true];
    return Math.max(5, (signed ? 1 : 0) + int + (digits > 0 ? digits + 1 : 0));  // fnum's least box for a fitted value
}

// The width in characters of the unit for the panel's fitted size: the longest the setting can show, a prefix counted
// on volts and pascals (mV, mPa), so that a change of prefix does not change the digits' size (LAY-2).
function unitChars(p, shown) {
    if (p.unit === "ratio") return 0;
    return shown.length + (shown === "V" || shown === "Pa" ? 1 : 0);
}

// The SI prefix a panel's value is written with (units.js, CalUnits.prefix): {scale, unit}, the unit prefixed for V
// and Pa and as it is for every other unit. The panel keeps the prefix it showed last while the value's magnitude stays
// within 0.9 to 1100 of it, so that a value near 1 mV does not switch between mV and µV at every update. A missing
// value or a zero keeps the last prefix as well, so that the unit holds while the data stop; another unit shown (other
// units chosen, a channel that stays in full scale) or new settings choose afresh.
function panelPrefix(p, v, shown) {
    const last = p.lastPrefix && p.lastPrefix.unit === shown ? p.lastPrefix.scale : undefined;
    const mag = v === null ? 0 : Math.abs(v);
    const pre = CalUnits.prefix(mag > 0 ? mag : last, shown, last);  // the last scale itself keeps the last prefix
    p.lastPrefix = {unit: shown, scale: pre.scale};
    return pre;
}

function addPanel(p, store = true) {
    const r = READINGS[p.reading];
    if (!r) return;
    const panel = {id: nextId++, ch: 0, unit: r.units[0], digits: 3, history: false, weighting: "a", time: "f", ...p};
    if (!r.units.includes(panel.unit)) panel.unit = r.units[0];
    const el = document.createElement("div");
    el.className = "panel meter";
    el.dataset.id = panel.id;
    // Only the head moves the panel, so that the value below can be selected and copied (usability review 7). Its
    // buttons: the Settings glyph (U+E713, titled "Settings"), which leaves the title its room, and "×" with the
    // title "Remove …" for removing the panel, as an item is removed on every page; the Close glyph is only for
    // closing a plot panel (ui_audit.md, SHR-18).
    el.innerHTML = `
        <div class="meter-head" draggable="true" title="Drag the head to move the panel">
            <span class="meter-title small"></span>
            <span class="meter-held small status-warning slot-hidden">held</span>
            <span class="meter-buttons"><button type="button" class="meter-set" title="Settings" aria-label="Settings">&#xE713;</button><button type="button" class="meter-close" title="Remove" aria-label="Remove">×</button></span>
        </div>
        <div class="meter-value"><span class="num">-</span><span class="unit small"></span></div>
        <canvas hidden></canvas>
        <div class="meter-settings small" hidden>
            <label>Channel</label><select data-f="ch"></select>
            <label>Unit</label><select data-f="unit"></select>
            <label data-level>Weighting</label><select data-f="weighting" data-level></select>
            <label data-level>Time</label><select data-f="time" data-level></select>
            <label>Digits</label><select data-f="digits"></select>
            <label>History</label><input type="checkbox" data-f="history">
            <label>Trend</label><button type="button" data-act="trend">Add to trend</button>
        </div>`;
    panel.el = el;
    panel.hist = [];
    panels.push(panel);
    $("mt-grid").appendChild(el);
    fillSettings(panel);
    el.querySelector(".meter-close").addEventListener("click", () => {
        panels = panels.filter(q => q !== panel);
        el.remove();
        save();
    });
    el.querySelector('[data-act="trend"]').addEventListener("click", () => {
        $("mt-trend-box").open = true;  // the trend's answer (added, or why not) is written inside that box
        addTrace(traceSpec(panel));
    });
    el.querySelector(".meter-set").addEventListener("click", () => {
        const s = el.querySelector(".meter-settings");
        s.hidden = !s.hidden;
    });
    el.querySelectorAll(".meter-settings [data-f]").forEach(c => c.addEventListener("change", () => {
        const f = c.dataset.f;
        panel[f] = c.type === "checkbox" ? c.checked : (f === "ch" || f === "digits" ? parseInt(c.value, 10) : c.value);
        panel.hist = [];
        panel.lastPrefix = null;  // the prefix is chosen afresh for the new settings' value
        fillSettings(panel);
        render(panel);
        save();
    }));
    const head = el.querySelector(".meter-head");
    head.addEventListener("dragstart", ev => {
        el.classList.add("dragging");
        ev.dataTransfer.setData("text/plain", String(panel.id));
        if (ev.dataTransfer.setDragImage) ev.dataTransfer.setDragImage(el, 12, 12);  // the whole panel moves
    });
    head.addEventListener("dragend", () => el.classList.remove("dragging"));
    el.addEventListener("dragover", ev => ev.preventDefault());
    el.addEventListener("drop", ev => {
        ev.preventDefault();
        const from = panels.find(q => String(q.id) === ev.dataTransfer.getData("text/plain"));
        if (!from || from === panel) return;
        panels = panels.filter(q => q !== from);
        panels.splice(panels.indexOf(panel), 0, from);
        $("mt-grid").insertBefore(from.el, el);
        save();
    });
    render(panel);
    if (store) save();
}

function fillSettings(p) {
    const el = p.el, r = READINGS[p.reading];
    const fill = (f, items, value) => {
        const s = el.querySelector(`[data-f="${f}"]`);
        s.innerHTML = "";
        items.forEach(([v, t]) => s.add(new Option(t, String(v))));
        s.value = String(value);
    };
    fill("ch", Array.from({length: Math.max(channels, p.ch + 1)}, (_, c) => [c, `${c + 1}`]), p.ch);
    fill("unit", unitsFor(p.reading, p.ch, p.unit).map(u => [u, shownUnit(u, p.ch, p.reading)]), p.unit);  // kept in full-scale terms, named as shown
    fill("weighting", Object.entries(WEIGHTINGS), p.weighting);
    fill("time", Object.entries(TIMES), p.time);
    fill("digits", [0, 1, 2, 3, 4, 5, 6].map(d => [d, `${d}`]), p.digits);
    el.querySelector('[data-f="history"]').checked = !!p.history;
    el.querySelectorAll("[data-level]").forEach(e => { e.hidden = p.reading !== "level"; });
    el.querySelector(".meter-title").textContent = title(p);
    el.querySelector(".meter-title").title = longTitle(p);
    const rm = el.querySelector(".meter-close");  // "Remove" and what it removes (SHR-18)
    rm.title = `Remove ${title(p)}`;
    rm.setAttribute("aria-label", rm.title);
    el.querySelector(".meter-value .unit").textContent = p.unit === "ratio" ? "" : shownUnit(p.unit, p.ch, p.reading);
    el.querySelector("canvas").hidden = !p.history;
}

function drawHistory(p) {
    const cv = p.el.querySelector("canvas");
    if (cv.hidden) return;
    const w = cv.clientWidth, h = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
        cv.width = Math.round(w * dpr);
        cv.height = Math.round(h * dpr);
    }
    const g = cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    const v = p.hist.filter(x => x !== null);
    if (v.length < 2) return;
    let lo = Math.min(...v), hi = Math.max(...v);
    if (hi - lo < 1e-12) { lo -= 0.5; hi += 0.5; }
    g.strokeStyle = cssVar(TRACES[p.ch % TRACES.length]) || "currentColor";
    g.lineWidth = 1.5;
    g.beginPath();
    let started = false;
    p.hist.forEach((x, i) => {
        if (x === null) { started = false; return; }
        // the newest value at the right edge, older ones to its left, as on a strip chart
        const X = ((HISTORY - p.hist.length + i) / (HISTORY - 1)) * w, Y = h - 2 - ((x - lo) / (hi - lo)) * (h - 4);
        if (started) g.lineTo(X, Y); else { g.moveTo(X, Y); started = true; }
    });
    g.stroke();
}

// Why a reading taken from the main page's measurements (Section 18 of interfaces.md: peak frequency, frequency, THD,
// THD+N, SNR) shows "-", for its number's title (ui_audit.md, MTR-28); "" while it has a value, and for the engine's
// readings, whose loss the status strip states.
function missingWhy(p) {
    const r = READINGS[p.reading];
    if (r.src !== "spectrum" && r.src !== "waveform") return "";
    if (!ws || ws.readyState === 0) return "Connecting to the gateway";  // 0: the socket is still connecting
    if (ws.readyState !== WebSocket.OPEN) return "The gateway is not reachable";
    if (!lastReadout) return "No measurement has come from the gateway yet";
    if (sourceState(r.src) === "stale")
        return `No measurement from the gateway since ${new Date(lastReadoutAt).toTimeString().slice(0, 8)}`;
    const m = lastReadout.measurements;
    const list = m ? (r.src === "spectrum" ? m.spectrum : m.waveform) : null;
    if (!list || !list.length)
        return `The main page's measurements hold no ${r.src === "spectrum" ? "spectrum" : "trace of the input"}`;
    if (p.ch >= list.length) return `The main page's measurements hold no channel ${p.ch + 1}`;
    if (!list[p.ch]) return `Channel ${p.ch + 1}: the main page's measurement band holds too few bins, or no signal`;
    const what = r.label.replace(/^[A-Z][a-z]/, s => s.toLowerCase());  // "peak frequency", "THD"
    return `The main page's measurements give no ${what} for channel ${p.ch + 1}`;
}

// A panel's value, its unit and its "held" (ui_audit.md, MTR-9): "held" in room of its own in the panel's head, shown by
// its visibility, never added to the unit; the number's size fitted to the panel by the stylesheet's container query
// (meters.html) from the widths of its box and its unit in characters, set here when they change.
function render(p) {
    p.el.classList.toggle("meter-clipped", p.reading === "peak" && sourceState("meters") === "live" &&
        !!lastMeters?.channels[p.ch]?.clipped);
    const v = valueOf(p), shown = shownUnit(p.unit, p.ch, p.reading), pre = panelPrefix(p, v, shown);
    const num = p.el.querySelector(".meter-value .num"), scaled = v === null ? null : v / pre.scale;
    showIn(num, valueBox(scaled, shown, p.digits));  // a selection stays (review 7)
    const why = v === null ? missingWhy(p) : "";
    if (num.title !== why) num.title = why;
    const held = v !== null && sourceState(READINGS[p.reading].src) === "held";
    const unit = p.el.querySelector(".meter-value .unit"), unitText = p.unit === "ratio" ? "" : pre.unit;
    setText(unit, unitText);
    unit.title = unitNote(p, false);
    const mark = p.el.querySelector(".meter-held");
    mark.classList.toggle("slot-hidden", !held);
    mark.title = held ? unitNote(p, true) : "";
    const numCh = valueChars(shown, p.digits), unitCh = unitChars(p, shown), chars = `${numCh} ${unitCh}`;
    if (p.chars !== chars) {
        p.chars = chars;
        const box = p.el.querySelector(".meter-value");
        box.style.setProperty("--num-ch", String(numCh));
        box.style.setProperty("--unit-ch", String(unitCh));
    }
    drawHistory(p);
}

function onUpdate(source) {
    panels.forEach(p => {
        if (!feeds(p.reading, source)) return;
        // The history line keeps full-scale values: its range follows its values, so that a factor or an offset
        // would draw the same line, and a new choice of units leaves it as it is.
        const v = valueFs(p);
        if (p.history) {
            p.hist.push(v);
            if (p.hist.length > HISTORY) p.hist.shift();
        }
        render(p);
    });
    trendSample(source);
}

// A reply line's text: the gateway's reply stored at `path`, when it answers this page's own request (replies.js;
// interfaces.md, Section 8.3) and is a refusal (meters.cpp: "reset refused: …", "interval refused: …", "harmonics
// refused: …"); "" otherwise. A refusal for want of meters ("… refused: no meters") goes once a meters message has
// come after it (ui_audit.md, MTR-2). `line` keys when each text was first seen.
const replySeen = {};
function shownRefusal(line, m, path, text) {
    const t = text && ScmReplies.mine(m, path) && /refused/.test(text) ? text : "";
    if (!replySeen[line] || replySeen[line].text !== t) replySeen[line] = {text: t, at: Date.now()};
    return /no meters$/.test(t) && lastMetersAt > replySeen[line].at ? "" : t;
}

function showState(m) {
    lastState = m;
    globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only (header.js)
    // the engine's reply to this page's own interval or reset (replies.js), a refusal only, in the error colour
    // (usability review 2.4): "Leq and holds started again" is a plain confirmation and not shown, and a refusal for
    // want of meters ("interval refused: no meters") goes once meters arrive again (ui_audit.md, MTR-2)
    const msg = shownRefusal("mt-msg", m, "meters_message", m.meters_message);
    $("mt-msg").textContent = msg;
    $("mt-msg").title = msg;
    $("mt-msg").className = "small" + (msg ? " status-error" : "");
    // the interval in force, also after a refusal or a change from another Meters page
    const sel = $("mt-interval"), v = m.meters_interval != null ? String(m.meters_interval) : null;
    if (v && document.activeElement !== sel && sel.value !== v && [...sel.options].some(o => o.value === v))
        sel.value = v;
    // the harmonic readings' refusal by the engine, if any, of this page's own request (Section 26.6)
    const hm = shownRefusal("mt-harm-msg", m, "meters_harmonics.message", m.meters_harmonics && m.meters_harmonics.message);
    if ($("mt-harm-msg").textContent !== hm) { $("mt-harm-msg").textContent = hm; $("mt-harm-msg").title = hm; }
    showHarmonics();
    globalThis.ScmHistogram?.state(m.histogram);
    // the calibration in force: units.js offers what it allows and calls unitsChanged when the units shown change
    CalUnits.update(m);
}

// A new choice of units or a new calibration (interfaces.md, Section 22.6): every panel, the trend's lists, axes and
// plot again at once, from the full-scale values kept. The trend's axes forget the ranges they kept, which belong to
// the units before, and fit the values as now shown.
function unitsChanged() {
    panels.forEach(p => {
        fillSettings(p);
        render(p);
    });
    fillTrendUnits();
    trendAuto.clear();
    renderTraceList();
    scheduleTrend();
    showHarmonics();
    globalThis.ScmHistogram?.redraw();
}

function showMeters(m) {
    lastMeters = m;
    lastMetersAt = Date.now();
    staleSince = null;
    $("mt-info").className = "small value";
    if (m.channels.length !== channels) {
        channels = m.channels.length;
        refillChannels();
        fillTrendUnits();  // the new trace's channel may have changed, and with it the units it is named in
    }
    // what the toolbar's lists do not say: how long Leq and Max (Fast) have run since the reset (ui_audit.md, MTR-19);
    // the channels and the interval are in the lists, a break has its own cell (showBreak), and the input's clipping
    // is the header's badge (MTR-1)
    showIn($("mt-info"), "Leq and Max (Fast) over " +
        `${fnum(m.channels.length ? m.channels[0].leq_seconds : 0, 5, 1, false)} s`);
    $("mt-info").title = $("mt-info").textContent;
    if (m.channels.some(x => x.break)) lastBreakAt = Date.now();
    showBreak();
    onUpdate("meters");
    showHarmonics();
}

// ---- the harmonic readings (interfaces.md, Section 26.6) ------------------------------------------------------------
// The setting goes to the gateway, which has the engine compute them only while a Meters page is open with it on.
// The table: per channel the tone's frequency, the fundamental's level in the units chosen (its offset, Eq. 76 or
// 79; dBFS where the channel cannot be converted), its phase against the tone, THD in dB and % and harmonics 2 to
// 5 in dBc, or "no reading" for an interval in which the tone was off or changing.
function harmSetting() {
    return {on: $("mt-harm-on").checked, tone: parseInt($("mt-harm-tone").value, 10), window: $("mt-harm-window").value};
}

function sendHarmonics() {
    send({type: "meters", harmonics: harmSetting()});
    save();
    showHarmonics();
}

// The table keeps its header and a row per channel whatever it has to say (ui_audit.md, MTR-16): a message for every
// channel (before the first meters message, or from an engine without the readings) or for one channel (no reading
// in the interval) goes in that channel's row, so that the table's height changes only with the number of channels.
// Each harmonic's column names its unit.
function showHarmonics() {
    const on = $("mt-harm-on").checked;
    $("mt-harm-tone").disabled = $("mt-harm-window").disabled = !on;
    $("mt-harm").hidden = !on;
    if (!on) return;
    const chans = lastMeters ? lastMeters.channels : [];
    const table = $("mt-harm-table");
    const offInEngine = Boolean(lastState && lastState.meters_harmonics && lastState.meters_harmonics.on === false);
    const tone = `tone ${parseInt($("mt-harm-tone").value, 10) + 1}`;
    // the fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-3): each column as wide as its cells' number box
    // (fnum keeps its width) and a character of space, in characters of the monospaced font; the fundamental's unit in
    // its heading where every channel shares it, else in a slot after each value as wide as the longest unit
    const n = Math.max(1, chans.length || channels);
    const units = Array.from({length: n}, (_, ch) => CalUnits.offset(ch, "input") === null ? "dBFS" :
        CalUnits.levelUnit(ch, "input"));
    const shared = new Set(units).size === 1, slot = shared ? 0 : Math.max(...units.map(u => u.length)) + 1;
    const widths = [8, 9, 12 + slot, 8, 8, 8, 7, 7, 7, 7];  // the fundamental's 12 hold its heading's one long word
    table.style.width = `${widths.reduce((a, b) => a + b, 0)}ch`;
    const cols = "<colgroup>" + widths.map(w => `<col style="width: ${w}ch">`).join("") + "</colgroup>";
    const fund = shared ? `Fundamental (${units[0]})` : "Fundamental";
    let html = cols + "<tr><th>Channel</th><th class=\"num\">f (Hz)</th><th class=\"num\">" + fund + "</th>" +
        "<th class=\"num\">Phase (°)</th><th class=\"num\">THD (dB)</th><th class=\"num\">THD (%)</th>" +
        "<th class=\"num\">2nd (dBc)</th><th class=\"num\">3rd (dBc)</th><th class=\"num\">4th (dBc)</th>" +
        "<th class=\"num\">5th (dBc)</th></tr>";
    const said = text => Array.from({length: Math.max(1, chans.length || channels)}, (_, ch) =>
        `<tr><td>Ch ${ch + 1}</td><td colspan="9">${text}</td></tr>`).join("");
    if (!chans.length) { showIn(table, html + said("waiting for the meters")); return; }
    if (chans.every(c => c.harmonics === null || c.harmonics === undefined)) {
        showIn(table, html + said("this engine gives no harmonic readings"));
        return;
    }
    chans.forEach((c, ch) => {
        if (staleSince) {
            html += `<tr><td>Ch ${ch + 1}</td>${'<td class="num">-</td>'.repeat(9)}</tr>`;
            return;
        }
        const h = c.harmonics;
        if (!h || !h.reading) {
            const why = offInEngine ? "off in the engine" : `no reading (${tone} off or changing)`;
            html += `<tr><td>Ch ${ch + 1}</td><td colspan="9">${why}</td></tr>`;
            return;
        }
        const off = CalUnits.offset(ch, "input");
        const unit = off === null ? "dBFS" : CalUnits.levelUnit(ch, "input");
        const lv = h.level_dbfs === null ? null : h.level_dbfs + (off || 0);
        html += `<tr><td>Ch ${ch + 1}</td><td class="num">${fnum(h.freq_hz, 5, 2, false)}</td>` +
            `<td class="num">${fnum(lv, 3, 2, true)}${shared ? "" : `<span class="mt-harm-unit">${unit}</span>`}</td>` +
            `<td class="num">${fnum(h.phase_deg, 3, 2, true)}</td>` +
            `<td class="num">${fnum(h.thd_db, 3, 2, true)}</td><td class="num">${fnum(h.thd_pct, 2, 4, false)}</td>` +
            h.hd_dbc.map(v => `<td class="num">${fnum(v, 3, 1, true)}</td>`).join("") + "</tr>";
    });
    showIn(table, html);
}

function refillChannels() {
    const s = $("mt-add-ch"), keep = s.value;
    s.innerHTML = "";
    for (let c = 0; c < channels; c++) s.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (keep && parseInt(keep, 10) < channels) s.value = keep;
    const tc = $("mt-tr-ch"), tkeep = tc.value;
    tc.innerHTML = "";
    for (let c = 0; c < channels; c++) tc.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (tkeep && parseInt(tkeep, 10) < channels) tc.value = tkeep;
    panels.forEach(fillSettings);
    globalThis.ScmHistogram?.channels(channels);
}

// The views this page asks for: the meters and the readout, and the histogram while its panel is open (histogram.js;
// interfaces.md, Section 29).
function sendViews() {
    send({type: "views", scope: false, spectrum: false, spectrogram: false, meters: true, readout: true,
          histogram: !!globalThis.ScmHistogram?.wanted()});
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";  // the histogram's messages (kind 8)
    ws.onopen = () => {
        // the stale clock starts at the first connection, so that a page to which no meters message ever comes says
        // so after a few intervals instead of nothing (ui_audit.md, MTR-21)
        if (!lastMetersAt) lastMetersAt = Date.now();
        sendViews();
        send({type: "meters", interval_s: parseFloat($("mt-interval").value)});
        send({type: "meters", harmonics: harmSetting()});  // the setting kept in this browser (Section 26.6)
        globalThis.ScmHistogram?.connected();  // the histogram's settings, last (histogram.js)
    };
    ws.onmessage = ev => {
        if (typeof ev.data !== "string") { globalThis.ScmHistogram?.frame(ev.data); return; }
        const m = JSON.parse(ev.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        else if (m.type === "state") showState(m);
        else if (m.type === "meters") showMeters(m);
        else if (m.type === "readout") { lastReadout = m; lastReadoutAt = Date.now(); onUpdate("readout"); }
    };
    ws.onclose = () => {
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}

// ---- the trend plot -------------------------------------------------------------------------------------------------
// Chosen readings as traces against time, at the bottom of the page: at most six, in the six colours of the page's
// palette (interfaces.md, Section 9), on at most two vertical axes, one per unit (the first on the left, the second on
// the right). Each trace keeps the values of the last hour, whatever span is shown, stamped with the time they arrived;
// Save CSV writes them all. The values are kept in full-scale terms and converted when drawn or saved (see "physical
// units" above); the axes go by the unit shown, so that a channel in dBV and one that stays in dBFS never share one.

function addTrace(spec, store = true) {
    const r = READINGS[spec.reading];
    if (!r) return false;
    const t = traceSpec({ch: 0, unit: r.units[0], ...spec});
    t.weighting = t.weighting || "a";  // a sound level's weightings, kept for every reading as panels keep them
    t.time = t.time || "f";
    if (!r.units.includes(t.unit)) t.unit = r.units[0];
    if (trend.traces.some(x => sameTrace(x, t))) return trendSay("That trace is already plotted."), false;
    if (trend.traces.length >= TREND_COLORS.length)
        return trendSay(`At most ${TREND_COLORS.length} traces; remove one first.`), false;
    const units = [...new Set(trend.traces.map(x => unitLabel(x.unit, x.ch, x.reading)))];
    if (!units.includes(unitLabel(t.unit, t.ch, t.reading)) && units.length >= 2)
        return trendSay(`The plot has two axes, in ${units[0]} and ${units[1]}; remove the traces of one first.`), false;
    const used = new Set(trend.traces.map(x => x.color));
    t.color = TREND_COLORS.find(c => !used.has(c));
    t.id = trend.nextId++;
    t.ts = [];
    t.vs = [];
    trend.traces.push(t);
    trendSay("");
    renderTraceList();
    if (store) save();
    scheduleTrend();
    return true;
}

function removeTrace(id) {
    trend.traces = trend.traces.filter(t => t.id !== id);
    trendSay("");
    renderTraceList();
    save();
    scheduleTrend();
}

function trendSay(text) {
    $("mt-tr-info").textContent = text;
    $("mt-tr-info").title = text;
}

// The unit of channel `ch`'s reading kept as `u`, as the trend names it on an axis, in a list and in a file.
function unitLabel(u, ch, reading) {
    return u === "ratio" ? "ratio" : shownUnit(u, ch, reading);
}

// The trend's vertical axes, by the unit shown, in the order of the traces: at most two. A third unit can arise only
// from a new choice of units, when one channel converts and another stays in full scale; its traces are listed, marked
// as not drawn, until the user removes a trace or chooses other units.
function trendAxes() {
    return [...new Set(trend.traces.map(t => unitLabel(t.unit, t.ch, t.reading)))].slice(0, 2);
}

// A trace whose unit has no axis (a third unit, after a new choice of units) keeps a chip of the same length in the
// disabled text colour, the reason in its title, so that the list does not wrap to another row for it (ui_audit.md,
// MTR-11); the list's room for two rows is kept in meters.html.
function renderTraceList() {
    const axes = trendAxes();
    $("mt-tr-list").innerHTML = trend.traces.map(t => {
        const u = unitLabel(t.unit, t.ch, t.reading), drawn = axes.includes(u);
        const tip = longTitle(t) + (staysFs(t.unit, t.ch) ? `. ${staysFsWhy(t.ch)}` : "") +
            (drawn ? "" : `. Not drawn: the plot has two axes, in ${axes[0]} and ${axes[1]}`);
        return `<span class="trace-chip${drawn ? "" : " not-drawn"}" title="${tip}"><span class="swatch" ` +
            `style="background: var(${t.color})"></span>${title(t)} (${u})<button type="button" ` +
            `data-remove="${t.id}" title="Remove ${title(t)}" aria-label="Remove ${title(t)}" class="trace-remove">×</button></span>`;
    }).join("");
    const n = trend.traces.length;
    $("mt-tr-sum").textContent = n ? `Trend plot: ${n} trace${n === 1 ? "" : "s"}, the last ${SPANS[trend.span]}`
                                   : "Trend plot: no traces";
}

// Appends the newest value of every trace that the message from `source` feeds.
function trendSample(source) {
    const now = nowS();
    for (const tr of trend.traces) {
        if (!feeds(tr.reading, source)) continue;
        if (sourceState(READINGS[tr.reading].src) !== "live") continue;  // no frozen value stamped as a new sample
        tr.ts.push(now);
        tr.vs.push(valueFs(tr));  // in full-scale terms: converted when drawn or saved
        if (tr.ts[0] < now - TREND_KEEP_S - 60) {  // values older than an hour leave in batches
            const k = tr.ts.findIndex(x => x >= now - TREND_KEEP_S);
            tr.ts.splice(0, k);
            tr.vs.splice(0, k);
        }
    }
    scheduleTrend();
}

function scheduleTrend() {
    if (trendPending) return;
    trendPending = true;
    requestAnimationFrame(() => { trendPending = false; drawTrend(); });
}

// The first index whose time is at or after t (times ascending).
function firstAt(ts, t) {
    let lo = 0, hi = ts.length;
    while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (ts[mid] < t) lo = mid + 1; else hi = mid;
    }
    return lo;
}

// One trace's path: where several values fall in one pixel column, the column's lowest and highest value; a value of
// null leaves a gap.
function tracePath(P, X, Y, tr, i0) {
    const c = P.ctx;
    c.beginPath();
    let col = null, lo = 0, hi = 0, started = false;
    const flush = () => {
        if (col === null) return;
        const x = P.m.l + col + 0.5;
        if (!started) { c.moveTo(x, P.m.t + Y(hi)); started = true; } else c.lineTo(x, P.m.t + Y(hi));
        if (lo !== hi) c.lineTo(x, P.m.t + Y(lo));
    };
    for (let i = i0; i < tr.ts.length; i++) {
        const v = tr.vs[i];
        if (v === null) { flush(); col = null; started = false; continue; }
        const xc = Math.floor(X(tr.ts[i]));
        if (xc !== col) { flush(); col = xc; lo = hi = v; } else { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    }
    flush();
}

const trendAuto = new Map();  // unit shown -> the automatic range last drawn; emptied when the units change

function drawTrend() {
    const P = trendPlot;
    if (!P || !P.visible) return;
    const now = nowS(), span = trend.span, t0 = now - span;
    const axes = trendAxes().map(unit => ({unit, lo: Infinity, hi: -Infinity}));
    // each trace's axis, or -1 for one in a third unit, and its conversion to the units shown (Section 22.6)
    const axisOf = new Map(trend.traces.map(t => [t, axes.findIndex(a => a.unit === unitLabel(t.unit, t.ch, t.reading))]));
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));
    for (const tr of trend.traces) {
        const a = axes[axisOf.get(tr)], conv = convOf.get(tr);
        if (!a) continue;
        for (let i = firstAt(tr.ts, t0); i < tr.ts.length; i++) {
            const v = tr.vs[i];
            if (v !== null) { const w = conv(v); a.lo = Math.min(a.lo, w); a.hi = Math.max(a.hi, w); }
        }
    }
    // each unit's axis in 5 nice steps, kept while its traces still fit (niceRange in plot.js). An axis in V or Pa
    // takes the SI prefix of its range (units.js, CalUnits.prefix): its tick values and its unit are written in that
    // prefix, while its range and the traces stay in the units shown, so that the traces keep their shape. The range's
    // own hysteresis keeps the prefix from changing at every frame.
    const scales = axes.map(a => {
        if (!(a.hi >= a.lo)) return null;  // no value in the span yet
        const r = niceRange(a.lo, a.hi, 5, trendAuto.get(a.unit));
        trendAuto.set(a.unit, r);
        const lo = r.ymin, hi = r.ymax, step = (hi - lo) / 5;
        const pre = CalUnits.prefix(Math.max(Math.abs(lo), Math.abs(hi)), a.unit);
        return {lo, hi, step, scale: pre.scale, unit: pre.unit, Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    });
    const ticks = s => {
        const out = [];
        for (let k = Math.ceil(s.lo / s.step - 1e-6); k * s.step <= s.hi + s.step * 1e-6; k++) out.push(k * s.step);
        return out;
    };
    const tickText = (s, v) => fmt(v / s.scale, s.step / s.scale);  // decimals by the step, both in the prefix
    // The margins from the tick labels as written (ui_audit.md, MTR-13): at least the 60 px on the left and 64 px on
    // the right of the second axis, more for a label such as "1000.005" of a peak frequency.
    const labelsOf = s => (s ? ticks(s).map(v => tickText(s, v)) : []);
    P.m.l = labelMargin(P, labelsOf(scales[0]), 60);
    P.m.r = axes.length > 1 ? labelMargin(P, labelsOf(scales[1]), 64) : 16;
    P.begin();
    const c = P.ctx;
    // time before now, in seconds, or in minutes for spans of five minutes and more
    const timeAxis = Engineering.time(span);
    const k = span >= 300 ? 60 : timeAxis.scale, xs = niceStep(span / k, 6);
    const X = t => (t - t0) / span * P.pw;
    for (let u = -Math.floor(span / k / xs + 1e-9) * xs; u <= 1e-9; u += xs) P.gridX(X(now + u * k), fmt(u, xs));
    if (scales[0]) for (const v of ticks(scales[0])) P.gridY(scales[0].Y(v), tickText(scales[0], v));
    P.frame(k === 60 ? "min" : timeAxis.unit, scales[0] ? scales[0].unit : axes.length ? axes[0].unit : "");
    if (scales[1]) {
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left";
        c.textBaseline = "middle";
        for (const v of ticks(scales[1])) c.fillText(tickText(scales[1], v), P.m.l + P.pw + 6, P.m.t + scales[1].Y(v));
        c.textBaseline = "bottom";
        c.textAlign = "right";
        c.fillText(scales[1].unit, P.m.l + P.pw, P.m.t - 5);
    }
    P.clip();
    for (const tr of trend.traces) {
        const s = scales[axisOf.get(tr)], conv = convOf.get(tr);
        if (!s) continue;
        c.strokeStyle = cssVar(tr.color);
        c.lineWidth = 1.5;
        // the column's lowest and highest kept values, converted: an offset or a positive factor keeps their order
        tracePath(P, X, v => s.Y(conv(v)), tr, Math.max(0, firstAt(tr.ts, t0) - 1));
        c.stroke();
    }
    P.unclip();
    if (!trend.traces.length) P.message("No traces: choose a channel and a reading above, then Add trace");
    else if (scales.every(s => !s)) P.message("Waiting for values");
    // no data: said once, on the toolbar's line (mt-info), not again over the plot (ui_audit.md, REN-18)
}

// Every trace's values, one row per value in time order: the time in UTC, the seconds from the first value, the
// trace in words, the value and its unit as shown, in V or Pa without an SI prefix whatever the panels and the axis
// write, so that every row of a file is in one unit and a program reads it alike. Under physical units each row also
// carries the value in full-scale terms, its unit, and the units and calibration in force (interfaces.md, Section
// 22.6: exports carry both units and the calibration's name); in full scale the file keeps its five columns.
function trendCsv() {
    const all = [];
    for (const tr of trend.traces) for (let i = 0; i < tr.ts.length; i++) all.push([tr.ts[i], tr, tr.vs[i]]);
    all.sort((a, b) => a[0] - b[0]);
    const first = all.length ? all[0][0] : 0;
    const physical = CalUnits.system() !== "fs";
    const cal = physical ? `,"${CalUnits.describe().replace(/"/g, '""')}"` : "";
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));
    const rows = ["time_utc,seconds,trace,value,unit" + (physical ? ",value_fs,unit_fs,calibration" : "")];
    for (const [t, tr, v] of all) {
        rows.push(`${new Date(t * 1000).toISOString()},${(t - first).toFixed(3)},"${longTitle(tr)}",` +
                  `${v === null ? "" : convOf.get(tr)(v)},${unitLabel(tr.unit, tr.ch, tr.reading)}` +
                  (physical ? `,${v === null ? "" : v},${tr.unit}${cal}` : ""));
    }
    return rows.join("\r\n") + "\r\n";
}

function saveCsv() {
    if (!trend.traces.some(t => t.ts.length)) return trendSay("Nothing to save yet.");
    const d = new Date(), p2 = n => String(n).padStart(2, "0");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([trendCsv()], {type: "text/csv"}));
    a.download = `meters-trend-${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-` +
                 `${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    trendSay("");  // the download is the answer: "Saved …" would be a plain confirmation (ui_audit.md, MTR-10)
}

// The unit list of a new trace: its values are the units in full-scale terms, its names the units shown for the
// channel chosen, so that it follows the channel and the units.
function fillTrendUnits() {
    const reading = $("mt-tr-reading").value, r = READINGS[reading], s = $("mt-tr-unit"), keep = s.value;
    const ch = parseInt($("mt-tr-ch").value || "0", 10);
    s.innerHTML = "";
    unitsFor(reading, ch, keep).forEach(u => s.add(new Option(unitLabel(u, ch, reading), u)));
    if (r.units.includes(keep)) s.value = keep;
    // a sound level's weightings, labelled as in a panel's settings, "Weighting" and "Time" (ui_audit.md, MTR-27)
    $("mt-tr-level").hidden = reading !== "level";
}

// ---- controls -------------------------------------------------------------------------------------------------------

Object.entries(READINGS).forEach(([k, r]) => $("mt-add-reading").add(new Option(r.label, k)));
refillChannels();
$("mt-add").addEventListener("click", () => {
    const reading = $("mt-add-reading").value;
    addPanel({reading, ch: parseInt($("mt-add-ch").value || "0", 10),
              digits: reading === "peak_freq" || reading === "freq" ? 2 : 3});
});
$("mt-interval").addEventListener("change", () => {
    send({type: "meters", interval_s: parseFloat($("mt-interval").value)});
    save();
});
// The three buttons that throw something away ask first and name what is lost (usability review 5.1).
$("mt-reset").addEventListener("click", () => {
    if (!confirm("Reset Leq, Max (Fast) and the peak hold in the engine, and clear every panel's history line " +
                 "(of all readings, also those the engine does not reset)?")) return;
    if (send({type: "meters", action: "reset"})) panels.forEach(p => { p.hist = []; });
});
function replacePanels(preset, description) {
    if (!confirm(`Replace the ${panels.length} panels on this page, with their settings and history lines, by the ` +
                 description + "?")) return;
    panels.forEach(p => p.el.remove());
    panels = [];
    preset.forEach(p => addPanel(p, false));
    save();
}
$("mt-default").addEventListener("click", () => replacePanels(DEFAULTS, "default panels"));
$("mt-monitor").addEventListener("click", () => replacePanels([0, 1].flatMap(ch => [
    {reading: "rms", ch, unit: "dBFS", digits: 2, history: true},
    {reading: "peak", ch, unit: "dBFS", digits: 2, history: true},
    {reading: "mean", ch, unit: "FS", digits: 4, history: false},
]), "RMS, peak and DC panels for inputs 1 and 2"));
window.addEventListener("resize", () => panels.forEach(drawHistory));
Object.entries(READINGS).forEach(([k, r]) => $("mt-tr-reading").add(new Option(r.label, k)));
Object.entries(WEIGHTINGS).forEach(([k, w]) => $("mt-tr-weighting").add(new Option(w, k)));
Object.entries(TIMES).forEach(([k, w]) => $("mt-tr-time").add(new Option(w, k)));
$("mt-tr-weighting").value = "a";
fillTrendUnits();
$("mt-tr-reading").addEventListener("change", fillTrendUnits);
$("mt-tr-ch").addEventListener("change", fillTrendUnits);  // a channel without a factor names its units in full scale
$("mt-tr-add").addEventListener("click", () => addTrace({
    reading: $("mt-tr-reading").value, ch: parseInt($("mt-tr-ch").value || "0", 10), unit: $("mt-tr-unit").value,
    weighting: $("mt-tr-weighting").value, time: $("mt-tr-time").value}));
$("mt-tr-list").addEventListener("click", ev => {
    const id = ev.target && ev.target.dataset ? ev.target.dataset.remove : undefined;
    if (id !== undefined) removeTrace(parseInt(id, 10));
});
$("mt-tr-span").addEventListener("change", () => {
    trend.span = parseInt($("mt-tr-span").value, 10);
    renderTraceList();
    save();
    scheduleTrend();
});
$("mt-tr-clear").addEventListener("click", () => {
    const n = trend.traces.reduce((s, t) => s + t.ts.length, 0);
    if (n && !confirm(`Clear the ${n} values of the trend? The traces stay and collect again; the trend's Save CSV ` +
                      "keeps the values first.")) return;
    trend.traces.forEach(t => { t.ts = []; t.vs = []; });
    trendSay("");
    scheduleTrend();
});
$("mt-tr-csv").addEventListener("click", saveCsv);
["mt-harm-on", "mt-harm-tone", "mt-harm-window"].forEach(id => $(id).addEventListener("change", sendHarmonics));
$("mt-trend-box").addEventListener("toggle", scheduleTrend);
trendPlot = new Plot($("mt-tr-plot"), 16, scheduleTrend);
setInterval(scheduleTrend, 1000);  // the time axis moves on while no values arrive
setInterval(checkStale, 1000);
// The units of the readings (interfaces.md, Section 22.6): full scale until the user picks others here; the choice
// takes effect once a state message brings a calibration that allows it, and unitsChanged redraws the page then.
CalUnits.attach($("mt-units"), {kinds: ["input"], warn: $("mt-units-warn")});
CalUnits.onChange(unitsChanged);
load();
showHarmonics();
connect();
