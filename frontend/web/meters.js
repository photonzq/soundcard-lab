// The meters page (notes/framework/interfaces.md, Section 19): one small panel per reading, added, closed, set and
// moved by the user, the layout kept in the browser's local storage. The engine computes the meters on every sample
// (message "meters"); the peak frequency, the frequency from crossings and the distortion figures come from the
// gateway's measurements in the readout (Section 18). A trend plot at the bottom draws chosen readings against time.
// With Harmonics ticked, a table under the toolbar shows the engine's coherent harmonic readings of each channel
// (Section 26.6). A Note panel names the fundamental's note on the chromatic scale, and the two frequencies also read
// as a periodicity, a period and RPM (framework_plan.md, Section 93.9).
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
    peak_freq: {label: "Peak frequency", src: "spectrum", key: "f1_hz", units: ["Hz", "samples", "s", "RPM"]},
    freq: {label: "Frequency (crossings)", src: "waveform", key: "freq_hz", units: ["Hz", "samples", "s", "RPM"]},
    // The note of the Peak frequency or of the Frequency (crossings), as the panel's Source says, on the chromatic
    // scale (framework_plan.md, Section 93.9): unit "note" keeps the MIDI number, "cents" the offset from that note.
    // Its src names the readout's spectrum, which feeds it and gives its gate's level; srcOf gives a panel's own.
    note: {label: "Note", src: "spectrum", key: "f1_hz", units: ["note", "cents"]},
    thd: {label: "THD", src: "spectrum", key: "thd_pct", units: ["%"]},
    thdn: {label: "THD+N", src: "spectrum", key: "thdn_pct", units: ["%"]},
    snr: {label: "SNR", src: "spectrum", key: "snr_db", units: ["dB"]},
    // The engine's harmonic fit (interfaces.md, Section 26.6), from the meters message's harmonics, with the tone and
    // window of the Harmonics setting: a measurement of its own, not the main page's spectrum that THD above comes
    // from. THD in dB or %; key "hd_dbc.i" is harmonic i + 2 in dBc; the fundamental's level in dBFS, a level as the
    // others.
    thd_fit: {label: "THD (fit)", src: "harmonics", key: "thd", units: ["%", "dB"]},
    h2_fit: {label: "2nd harmonic (fit)", src: "harmonics", key: "hd_dbc.0", units: ["dBc"]},
    h3_fit: {label: "3rd harmonic (fit)", src: "harmonics", key: "hd_dbc.1", units: ["dBc"]},
    h4_fit: {label: "4th harmonic (fit)", src: "harmonics", key: "hd_dbc.2", units: ["dBc"]},
    h5_fit: {label: "5th harmonic (fit)", src: "harmonics", key: "hd_dbc.3", units: ["dBc"]},
    fund_fit: {label: "Fundamental (fit)", src: "harmonics", key: "level_dbfs", units: ["dBFS"]},
    phase_fit: {label: "Fundamental phase (fit)", src: "harmonics", key: "phase_deg", units: ["°"]},
};
// Whether a reading comes from the engine's harmonic fit, which the engine computes only while it is asked for.
const isFit = reading => READINGS[reading]?.src === "harmonics";
// The readings that the way of reading the peaks changes (the gear Peaks from; interfaces.md, Section 19.2; plan
// Section 155.11), and their names while the peaks are not the samples' but read between them, as the true peak of
// ITU-R BS.1770-4 is. labelOf gives a reading's name as the page shows it now: in the panels' titles, the lists of
// readings, the trend's traces and both CSV files.
const TRUE_LABELS = {peak: "True peak", max: "True maximum", min: "True minimum", pkpk: "True peak to peak",
                     crest: "True crest factor", peak_hold: "True peak hold"};
let truePeaks = false;  // the gateway's meters_peaks, or this page's choice not yet shown by it, is not "samples"
const labelOf = reading => (truePeaks && TRUE_LABELS[reading]) || READINGS[reading].label;
const WEIGHTINGS = {z: "Z", a: "A", c: "C"};
const TIMES = {f: "Fast", s: "Slow", eq: "Leq", fmax: "Max (Fast)"};
// The symbols of IEC 61672-1 that sound level meters show: L, the frequency weighting, then the time weighting.
const TIME_SYMBOLS = {f: "F", s: "S", eq: "eq", fmax: "Fmax"};
const TIME_WORDS = {f: "Fast time weighting", s: "Slow time weighting", eq: "equivalent level since the reset",
                    fmax: "largest Fast level since the reset"};

// ---- the Note reading and the samples, s and RPM units (framework_plan.md, Section 93.9) ----------------------------
// A Note panel takes its channel's Peak frequency (Source "peak") or Frequency (crossings) ("crossings") and names it
// on the chromatic scale against its reference A4, ref in Hz: n = 12 log2(f / ref) semitones from A4 (Eq. 346), the
// nearest N = floor(n + 1/2), so that a tone exactly 50 cents above a note names the note above, the offset
// c = 100 (n - N) cents, from -50 up to +50, the MIDI number m = 69 + N, counted on past 127 and below 0, its note
// NOTE_NAMES[m mod 12] and octave floor(m / 12) - 1 (Eq. 347), and the note's own frequency ref 2^(N / 12) (Eq. 352).
// Below its gate, a level in dBFS of the spectrum's fundamental on that channel (the readout's level_dbfs), it gives
// none. The gateway's log computes the same (meters_log.cpp, mlog_value).
const NOTE_NAMES = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"];
const SOURCES = {peak: "Peak frequency", crossings: "Frequency (crossings)"};
const NOTE_DEFAULTS = {source: "peak", ref: 440, gate: -60};
// The two frequencies also read in samples, the periodicity fs / f (Eq. 350), in s, the period 1 / f, and in RPM,
// 60 f / k (Eq. 351), k being the events per revolution of the panel's machine (Eq. 353): its count n of events, or of
// the cylinders of a two-stroke engine, each firing once a revolution, or n / 2 for a four-stroke engine.
const FREQ_READINGS = ["peak_freq", "freq"];
const MACHINES = {events: "Events per revolution", two: "Two-stroke engine", four: "Four-stroke engine"};
const RPM_DEFAULTS = {kind: "events", count: 1};
const UNIT_NAMES = {note: "Note", cents: "Cents"};  // the Note's units as its Unit list names them
// The number fields of a panel's settings and the values each takes: A4 any positive frequency (the user's choice),
// the gate any level, the count a whole number from 1.
const NUMBER_FIELDS = {ref: x => x > 0 && Number.isFinite(x), gate: x => Number.isFinite(x),
                       count: x => Number.isInteger(x) && x >= 1};

// The source of a panel's or a trace's values: a Note's is its Source's, any other its reading's.
const srcOf = x => (x.reading === "note" ? (x.source === "crossings" ? "waveform" : "spectrum") : READINGS[x.reading].src);

// A Note's source, reference and gate, and a frequency's machine, as valid values, the default for each that is
// missing or out of range (a layout from elsewhere, a preset or an older page, may lack them). Returns x.
function settleExtras(x) {
    if (x.reading === "note") {
        if (!Object.hasOwn(SOURCES, x.source)) x.source = NOTE_DEFAULTS.source;
        if (!(typeof x.ref === "number" && NUMBER_FIELDS.ref(x.ref))) x.ref = NOTE_DEFAULTS.ref;
        if (!(typeof x.gate === "number" && NUMBER_FIELDS.gate(x.gate))) x.gate = NOTE_DEFAULTS.gate;
    }
    if (FREQ_READINGS.includes(x.reading) && (x.unit === "RPM" || x.kind !== undefined || x.count !== undefined)) {
        if (!Object.hasOwn(MACHINES, x.kind)) x.kind = RPM_DEFAULTS.kind;
        if (!NUMBER_FIELDS.count(x.count)) x.count = RPM_DEFAULTS.count;
    }
    return x;
}

// A frequency f (Hz) on the chromatic scale against ref (Eqs. 346, 347 and 352): {f, n, N, c, m, fN}; null without a
// positive f and ref.
function chromatic(f, ref) {
    if (!(f > 0) || !(ref > 0)) return null;
    const n = 12 * Math.log2(f / ref), N = Math.floor(n + 0.5);
    return {f, n, N, c: 100 * (n - N), m: 69 + N, fN: ref * 2 ** (N / 12)};
}

// The MIDI number m as its note's name and octave, and both as a trend's tick writes them, the octave's minus sign
// the typographic one.
const noteOf = m => ({name: NOTE_NAMES[((m % 12) + 12) % 12], octave: Math.floor(m / 12) - 1});
const octaveText = o => String(o).replace("-", "\u2212");
const noteLabel = m => { const q = noteOf(Math.round(m)); return q.name + octaveText(q.octave); };

// The events per revolution k of a machine (Eq. 353), and the machine in words, for the CSV's unit column and a
// trace's title.
const eventsPerRev = x => (x.kind === "four" ? x.count / 2 : x.count);
function machineText(x) {
    const n = x.count, s = n === 1 ? "" : "s";
    if (x.kind === "two") return `two-stroke, ${n} cylinder${s}`;
    if (x.kind === "four") return `four-stroke, ${n} cylinder${s}`;
    return `${n} event${s} per revolution`;
}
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
const trendBox = $("mt-trend-box");
let trendPlot = null;
let trendZoom = null, trendUnits = null;  // the trend's zoom (Section 9.8) and the axis units it last drew
const nowS = () => Date.now() / 1000;
// A trace as kept and sent: its reading, channel, unit and a sound level's weightings, and a Note's source, reference
// and gate or the machine of a frequency in RPM (Section 93.9), with defaults for those missing.
const traceSpec = t => {
    const s = {reading: t.reading, ch: t.ch, unit: t.unit, weighting: t.weighting, time: t.time};
    if (t.reading === "note") for (const k of Object.keys(NOTE_DEFAULTS)) s[k] = t[k];
    if (t.unit === "RPM") for (const k of Object.keys(RPM_DEFAULTS)) s[k] = t[k];
    return settleExtras(s);
};
const sameTrace = (a, b) => logKey(a) === logKey(b);
// Whether a message from `source` ("meters" or "readout") carries a reading.
const feeds = (reading, source) => {
    const src = READINGS[reading].src;
    return source === "meters" ? (src === "meters" || src === "level" || src === "harmonics")
        : (src === "spectrum" || src === "waveform");
};

// ---- drawing on weak computers (interfaces.md, Section 9.7) ---------------------------------------------------------
// Every canvas of the page is drawn through one scheduler (display.js): the history lines that changed, the trend and
// the histogram are drawn together in one animation frame, at most as often as the display settings allow, and never in
// the handler of a message. On a computer without a GPU each canvas drawn again is copied to the compositor and
// composited on the processor (performance_review.md, The pages on weak computers), so a canvas is drawn only when what
// it shows changed, and the messages' handlers read no layout: they write only the texts that changed. plot.js calls
// requestDraw() after a change of the light or dark theme, which marks everything.
const requestDraw = ScmDisplay.scheduler(["history", "trend", "histogram"], set => {
    if (set.has("history")) drawHistories();
    if (set.has("trend")) drawTrend();
    if (set.has("histogram")) globalThis.ScmHistogram?.paint();
});

// The text of an element that holds one text node, written by changing that node and only when it differs; an element
// without one (empty, or the checks' stand-ins) takes the text as its textContent.
function putText(el, text) {
    const n = el.firstChild;
    if (n && n.nodeType === 3 && !n.nextSibling) { if (n.data !== text) n.data = text; }
    else if (el.textContent !== text) el.textContent = text;
}

// fnum's box (plot.js) as its parts: the text, the box's width in characters and its title, "" unless the value had to
// be fitted. writeBox puts them into a box element (span.fw), each only when it differs from `last`, what was written
// there before, so that a value written many times a second parses no markup and changes only what changed. A box with
// no title has none at all: an empty title would hide the title of the element around it (the reason for a dash).
// With `plus`, a value that shows as more than zero has its "+" (the Note's offsets), in the sign's place of the box.
function boxParts(v, int, dec, signed, plus = false) {
    const w = (signed ? 1 : 0) + int + (dec > 0 ? dec + 1 : 0);
    const sign = plus && Number.isFinite(v) && v > 0 && /[1-9]/.test(fixedText(v, dec)) ? "+" : "";
    const full = sign + fixedText(v, dec);
    const text = full.length <= w ? full : sign + fitText(v, dec, w - sign.length);
    return {text, width: Math.max(w, text.length), title: text !== full && Number.isFinite(v) ? String(+v.toPrecision(10)) : ""};
}

function writeBox(fw, last, parts) {
    if (last.text !== parts.text) { putText(fw, parts.text); last.text = parts.text; }
    if (last.width !== parts.width) { fw.style.width = `${parts.width}ch`; last.width = parts.width; }
    if (last.title !== parts.title) {
        if (parts.title) fw.title = parts.title; else fw.removeAttribute("title");
        last.title = parts.title;
    }
}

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
    if (src === "meters" || src === "level" || src === "harmonics") {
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
// once its 5 s are over. Nothing while the tab is hidden: the readings still arrive, and
// the tab coming back does this pass at once (showAgain).
function checkStale() {
    if (document.hidden) return;
    panels.forEach(p => render(p));
    const was = staleSince;
    const stale = sourceState("meters") === "stale";
    if (stale && !staleSince) staleSince = lastMetersAt || Date.now();
    if (!stale) staleSince = null;
    if (staleSince) infoText(staleText(), "small status-error");
    showBreak();
    if (staleSince !== was) {
        showHarmonics();
        scheduleTrend();
    }
}

// The toolbar's info line: how long Leq and Max (Fast) have run (showLeq, at every meters message), or the note that
// data stopped coming (infoText). The first is made once from markup and then written in place, its number's box only
// (writeBox), so that no markup is parsed per message; the note replaces it, after which the markup is made again.
let leqBox = null;  // {fw, last} while the info line holds the markup
function showLeq(m) {
    const el = $("mt-info"), secs = m.channels.length ? m.channels[0].leq_seconds : 0, parts = boxParts(secs, 5, 1, false);
    if (el.className !== "small value") el.className = "small value";
    if (!leqBox) {
        showIn(el, `Leq and Max (Fast) over ${fnum(secs, 5, 1, false)} s`);  // a selection stays (review 7)
        const fw = el.querySelector(".fw");
        leqBox = fw ? {fw, last: parts} : null;
    } else if (!selectionIn(el)) {
        writeBox(leqBox.fw, leqBox.last, parts);
    }
    const title = leqBox ? `Leq and Max (Fast) over ${leqBox.last.text} s` : el.title;
    if (el.title !== title) el.title = title;
}

function infoText(text, cls) {
    const el = $("mt-info");
    if (el.textContent !== text) { el.textContent = text; leqBox = null; }
    if (el.title !== text) el.title = text;
    if (el.className !== cls) el.className = cls;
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
    const el = $("mt-break"), title = on ? `a break in the data, the last at ${new Date(lastBreakAt).toTimeString().slice(0, 8)}` : "";
    if (el.textContent !== text) el.textContent = text;
    if (el.title !== title) el.title = title;
}

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        return true;
    }
    globalThis.ScmHeader?.notSent();  // not dropped in silence: the change did not reach the gateway (header.js)
    return false;
}

// The layout as the gateway keeps it (state.meters_layout; plan Section 86.14): the panels, the trend's span and
// traces, and the harmonic box as ticked; not the element, the history line, the SI prefix shown last, the value's
// width in characters or what was written in the panel (render), which belong to the view.
function layoutNow() {
    const keep = panels.map(({id, el, hist, lastPrefix, chars, view, ...p}) => p);  // eslint-disable-line no-unused-vars
    return {panels: keep, trend: {span: trend.span, traces: trend.traces.map(traceSpec)}, harmonics: harmStored()};
}
// JSON with the keys of every object sorted, so that a layout that came back from the gateway compares equal.
function canon(v) {
    if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
    if (v && typeof v === "object") return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + canon(v[k])).join(",") + "}";
    return JSON.stringify(v);
}

// The layout last sent to or followed from the gateway on this connection, as canon's text; null before the
// connection's first state, which decides whose layout counts: the gateway's, or, while it holds none, this page's.
let layoutKnown = null;
let applyingLayout = false;  // while applyLayout builds the panels and traces again, a save there sends nothing
// A layout sent here and not yet shown by a state, held against a state built before the gateway read it
// (ScmFollow, follow.js; race_audit.md, RACE-14)
const layoutFollow = ScmFollow.form();
function sendLayout() {
    if (layoutKnown === null || applyingLayout) return;
    const l = layoutNow(), text = canon(l);
    if (text === layoutKnown) return;
    if (send({type: "meters", layout: l})) {
        layoutKnown = text;
        layoutFollow.sent({layout: l});
    }
}

function saveLocal() {
    const l = layoutNow();
    localStorage.setItem(STORE, JSON.stringify({interval: $("mt-interval").value, panels: l.panels,
                                                harmonics: l.harmonics, trend: l.trend}));
}

function save() {
    saveLocal();
    sendLayout();
}

// A layout from the gateway (another page's, a preset's) shown here: the panels and the trend's traces made again
// when they differ (a trace made again starts its hour afresh), the harmonic box as ticked there, and the browser's
// copy updated, so that a gateway started again gets it back from this page.
function applyLayout(l) {
    const text = canon(l);
    layoutKnown = text;
    if (text === canon(layoutNow())) return;
    applyingLayout = true;
    try {
        rebuildLayout(l);
    } finally {
        applyingLayout = false;
    }
    layoutKnown = canon(layoutNow());  // as shown, which a panel's unknown fields may make differ from l
    saveLocal();
    scheduleTrend();
    viewsChanged();
    showHarmonics();
}

function rebuildLayout(l) {
    if (Array.isArray(l.panels)) {
        for (const p of panels) { forgetPanel(p); p.el.remove(); }
        panels = [];
        l.panels.forEach(p => addPanel(p, false));
    }
    if (l.trend && typeof l.trend === "object") {
        if (SPANS[l.trend.span]) {
            trend.span = l.trend.span;
            $("mt-tr-span").value = String(l.trend.span);
        }
        if (Array.isArray(l.trend.traces)) {
            trend.traces = [];
            l.trend.traces.forEach(t => addTrace(t, false));
            renderTraceList();
        }
    }
    const h = l.harmonics;
    if (h && typeof h === "object") {
        $("mt-harm-on").checked = h.on === true;
        if (["0", "1", "2", "3"].includes(String(h.tone))) $("mt-harm-tone").value = String(h.tone);
        if (["periods", "hann"].includes(h.window)) $("mt-harm-window").value = h.window;
    }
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
    const what = p.reading === "level" ? `L${WEIGHTINGS[p.weighting]}${TIME_SYMBOLS[p.time]}`
        : p.reading === "note" && p.source === "crossings" ? "Note (crossings)" : labelOf(p.reading);
    return `Ch ${p.ch + 1} · ${what}`;
}

function longTitle(p) {
    const extra = p.reading === "level" ? `, ${WEIGHTINGS[p.weighting]} weighting, ${TIME_WORDS[p.time]}`
        : p.reading === "note" ? ` of the ${SOURCES[p.source].toLowerCase()}, A4 = ${p.ref} Hz, gate ${p.gate} dBFS`
        : p.unit === "RPM" ? `, ${machineText(p)}` : "";
    return `Channel ${p.ch + 1}: ${labelOf(p.reading).toLowerCase()}${extra}`;
}

// The value of a panel's reading from the latest messages, in its unit in full-scale terms (dBFS, FS, a ratio, Hz,
// %), a frequency's samples, s or RPM, or a Note's MIDI number or cents, or null. toShown below gives it in the units
// shown.
function valueFs(p) {
    const r = READINGS[p.reading];
    let v = null;
    if (sourceState(srcOf(p)) === "stale") return null;
    if (p.reading === "note") {
        const q = noteReading(p);
        return q === null ? null : p.unit === "cents" ? q.c : q.m;
    }
    if (r.src === "meters" || r.src === "level") {
        const c = lastMeters && lastMeters.channels[p.ch];
        if (!c) return null;
        v = r.src === "level" ? c.levels[(p.weighting || "a") + (p.time || "f")] : c[r.key];
    } else if (r.src === "harmonics") {
        // the harmonic fit's reading of the interval; none while the tone is off or changing (h.reading false)
        const h = lastMeters && lastMeters.channels[p.ch] && lastMeters.channels[p.ch].harmonics;
        if (!h || !h.reading) return null;
        v = r.key === "thd" ? (p.unit === "dB" ? h.thd_db : h.thd_pct)
            : r.key.startsWith("hd_dbc.") ? (h.hd_dbc || [])[parseInt(r.key.slice(7), 10)] : h[r.key];
    } else {
        const m = lastReadout && lastReadout.measurements;
        const list = m ? (r.src === "spectrum" ? m.spectrum : m.waveform) : null;
        const c = list && list[p.ch];
        v = c ? c[r.key] : null;
    }
    if (v === null || v === undefined || !Number.isFinite(v)) return null;
    if (FREQ_READINGS.includes(p.reading)) return inUnit(p, v);
    if (p.unit === "dBFS" && r.src === "meters") {
        // rms values: 20 log10(x sqrt(2)), a full-scale sine at 0 dBFS (AES17); peaks: 20 log10(x)
        const k = (r.key === "peak" || r.key === "peak_hold") ? 1 : Math.SQRT2;
        return v > 0 ? 20 * Math.log10(v * k) : null;
    }
    if (p.unit === "dB" && r.key === "crest") return v > 0 ? 20 * Math.log10(v) : null;
    return v;
}

// A Note's reading from the latest readout (a panel or a trace): chromatic() of its source's frequency on its
// channel, or null without one, or with the spectrum's fundamental below the gate or without a level.
function noteReading(x) {
    const m = lastReadout && lastReadout.measurements;
    const spec = m && Array.isArray(m.spectrum) ? m.spectrum[x.ch] : null;
    const level = spec ? spec.level_dbfs : null;
    if (!(Number.isFinite(level) && level >= x.gate)) return null;
    const c = x.source === "crossings" ? (Array.isArray(m.waveform) ? m.waveform[x.ch] : null) : spec;
    return c ? chromatic(x.source === "crossings" ? c.freq_hz : c.f1_hz, x.ref) : null;
}

// A frequency f (Hz) of a panel or trace in its unit: Hz; samples, the periodicity fs / f (Eq. 350) at the input's
// sample rate that the readout gives (rate); s, the period 1 / f; RPM, 60 f / k (Eq. 351). Null where none follows.
function inUnit(x, f) {
    if (x.unit === "Hz") return f;
    if (!(f > 0)) return null;
    if (x.unit === "samples") {
        const fs = lastReadout ? lastReadout.rate : null;
        return fs > 0 ? fs / f : null;
    }
    if (x.unit === "s") return 1 / f;
    if (x.unit === "RPM") {
        const k = eventsPerRev(x);
        return k > 0 ? 60 * f / k : null;
    }
    return f;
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
// pascals, or a period in seconds, is written with its SI prefix (panelPrefix), its number in [1, 1000), so three
// integer digits hold it whatever the prefix and the box keeps its width when the prefix changes; `unit` is the unit
// without the prefix.
const UNIT_WIDTH = {dBFS: [3, true], dB: [3, true], FS: [1, true], ratio: [3, false], Hz: [5, false], "%": [3, false],
                    dBV: [3, true], dBu: [3, true], "dB SPL": [3, true], V: [3, true], Pa: [3, true],
                    dBc: [3, true], "°": [3, true], samples: [5, false], s: [3, false], RPM: [7, false]};
function valueBox(v, unit, digits) {
    const [int, signed] = UNIT_WIDTH[unit] || [4, true];
    return boxParts(v, int, digits, signed);  // fnum's box as its parts, written in place by render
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
    return shown.length + (shown === "V" || shown === "Pa" || shown === "s" ? 1 : 0);
}

// The SI prefix of a value in `unit`: CalUnits.prefix for volts and pascals, Engineering.prefixFor for a period in
// seconds (units.js), none for any other unit.
function siPrefix(mag, unit, last) {
    if (unit !== "s") return CalUnits.prefix(mag, unit, last);
    const [scale, pre] = Engineering.prefixFor(mag, last);
    return {scale, unit: pre + "s"};
}

// The SI prefix a panel's value is written with (units.js, CalUnits.prefix): {scale, unit}, the unit prefixed for V
// and Pa and as it is for every other unit. The panel keeps the prefix it showed last while the value's magnitude stays
// within 0.9 to 1100 of it, so that a value near 1 mV does not switch between mV and µV at every update. A missing
// value or a zero keeps the last prefix as well, so that the unit holds while the data stop; another unit shown (other
// units chosen, a channel that stays in full scale) or new settings choose afresh.
function panelPrefix(p, v, shown) {
    const last = p.lastPrefix && p.lastPrefix.unit === shown ? p.lastPrefix.scale : undefined;
    const mag = v === null ? 0 : Math.abs(v);
    const pre = siPrefix(mag > 0 ? mag : last, shown, last);  // the last scale itself keeps the last prefix
    p.lastPrefix = {unit: shown, scale: pre.scale};
    return pre;
}

// A Note panel's value (renderNote): the note and its octave, then its three lines, each a number in a box and its
// unit, in the two columns of a grid (meters.html), so that the numbers end and the units start at one place; the two
// offsets read "Δ=" before their box, and "+" when above the note.
const NOTE_VALUE = '<div class="meter-value meter-note"><span class="num"><span class="note-name">-</span>' +
    '<sub class="note-oct"></sub></span><span class="note-side"><span class="fw">-</span><span>Hz</span>' +
    '<span class="note-d">Δ=<span class="fw">-</span></span><span>¢</span>' +
    '<span class="note-d note-hz">Δ=<span class="fw note-hz">-</span></span><span class="note-hz">Hz</span></span></div>';

function addPanel(p, store = true) {
    const r = READINGS[p.reading];
    if (!r) return;
    // a Note's source, reference and gate, and a frequency's machine for RPM, with their defaults (Section 93.9)
    const extra = p.reading === "note" ? NOTE_DEFAULTS : FREQ_READINGS.includes(p.reading) ? RPM_DEFAULTS : {};
    const panel = {id: nextId++, ch: 0, unit: r.units[0], digits: 3, history: false, weighting: "a", time: "f", ...extra,
                   ...p};
    if (!r.units.includes(panel.unit)) panel.unit = r.units[0];
    settleExtras(panel);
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
        ${panel.reading === "note" ? NOTE_VALUE : '<div class="meter-value"><span class="num"><span class="fw">-</span></span><span class="unit small"></span></div>'}
        <canvas hidden></canvas>
        <div class="meter-settings small" hidden>
            <label>Channel</label><select data-f="ch"></select>
            <label>Unit</label><select data-f="unit"></select>
            <label data-level>Weighting</label><select data-f="weighting" data-level></select>
            <label data-level>Time</label><select data-f="time" data-level></select>
            <label data-note>Source</label><select data-f="source" data-note></select>
            <label data-note title="The reference pitch A4 in hertz">A4 (Hz)</label><input type="number" data-si-prefix data-f="ref" data-note min="0" step="any">
            <label data-note title="Below this level of the fundamental the panel shows a dash and keeps nothing">Gate (dBFS)</label><input type="number" data-f="gate" data-note step="any">
            <label data-rpm>Machine</label><select data-f="kind" data-rpm></select>
            <label data-rpm data-count>Events</label><input type="number" data-f="count" data-rpm min="1" step="1">
            <label>Digits</label><select data-f="digits"></select>
            <label>History</label><input type="checkbox" data-f="history">
            <label>Trend</label><button type="button" data-act="trend">Add to trend</button>
        </div>`;
    panel.el = el;
    panel.hist = new Ring(HISTORY);
    // the panel's parts and what render wrote in them last, as the markup above has them, so that render compares
    // with these instead of reading the page
    const cv = el.querySelector("canvas");
    panel.view = {value: el.querySelector(".meter-value"), num: el.querySelector(".meter-value .num"),
                  fw: el.querySelector(".meter-value .num .fw"), unit: el.querySelector(".meter-value .unit"),
                  mark: el.querySelector(".meter-held"), cv,
                  box: {text: "-", width: undefined, title: ""}, unitText: "", unitTitle: "", why: "", held: false,
                  markTitle: "", clipped: false, over: false};
    if (panel.reading === "note") {  // its note, octave and three boxes, each with what was written there last
        const fws = el.querySelectorAll(".note-side .fw"), box = () => ({text: "-", width: undefined, title: ""});
        Object.assign(panel.view, {name: el.querySelector(".note-name"), oct: el.querySelector(".note-oct"),
                                   fn: fws[0], c: fws[1], dhz: fws[2], fnBox: box(), cBox: box(), dhzBox: box(),
                                   nameText: "-", octText: ""});
    }
    panels.push(panel);
    $("mt-grid").appendChild(el);
    historyCanvas.set(cv, panel);
    historySizes.observe(cv);
    fillSettings(panel);
    el.querySelector(".meter-close").addEventListener("click", () => {
        panels = panels.filter(q => q !== panel);
        forgetPanel(panel);
        el.remove();
        save();
        viewsChanged();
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
        if (Object.hasOwn(NUMBER_FIELDS, f)) {  // a Note's A4 and gate, a machine's count: kept only when valid
            const text = String(c.value ?? "").trim(), x = text === "" ? NaN : Number(text);
            if (!NUMBER_FIELDS[f](x)) { fillSettings(panel); return; }  // the field shows the value kept again
            panel[f] = x;
        } else {
            panel[f] = c.type === "checkbox" ? c.checked : (f === "ch" || f === "digits" ? parseInt(c.value, 10) : c.value);
        }
        panel.hist.clear();
        markHistory(panel);  // drawn empty now, as the new settings' line starts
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
    viewsChanged();  // a reading of the readout may be new on the page
}

function fillSettings(p) {
    const el = p.el, r = READINGS[p.reading];
    const fill = (f, items, value) => {
        const s = el.querySelector(`[data-f="${f}"]`);
        s.innerHTML = "";
        items.forEach(([v, t]) => s.add(new Option(t, String(v))));
        s.value = String(value);
    };
    // the active channels, the panel's own kept and marked when it is not one (framework_plan.md, Section 145.13)
    const act = activeChannels(), chs = act.includes(p.ch) ? act : [...act, p.ch].sort((a, b) => a - b);
    fill("ch", chs.map(c => [c, `${c + 1}${act.includes(c) ? "" : " (not active)"}`]), p.ch);
    fill("unit", unitsFor(p.reading, p.ch, p.unit).map(u => [u, UNIT_NAMES[u] || shownUnit(u, p.ch, p.reading)]), p.unit);  // kept in full-scale terms, named as shown
    fill("weighting", Object.entries(WEIGHTINGS), p.weighting);
    fill("time", Object.entries(TIMES), p.time);
    fill("digits", [0, 1, 2, 3, 4, 5, 6].map(d => [d, `${d}`]), p.digits);
    el.querySelector('[data-f="history"]').checked = !!p.history;
    if (p.reading === "note") {  // its Source, A4 and Gate (Section 93.9)
        fill("source", Object.entries(SOURCES), p.source);
        el.querySelector('[data-f="ref"]').value = String(p.ref);
        el.querySelector('[data-f="gate"]').value = String(p.gate);
    }
    if (FREQ_READINGS.includes(p.reading)) {  // the machine of RPM, its count named as events or cylinders
        fill("kind", Object.entries(MACHINES), p.kind);
        el.querySelector('[data-f="count"]').value = String(p.count);
        const label = el.querySelector("[data-count]"), text = p.kind === "events" ? "Events" : "Cylinders";
        if (label.textContent !== text) label.textContent = text;
    }
    el.querySelectorAll("[data-level]").forEach(e => { e.hidden = p.reading !== "level"; });
    el.querySelectorAll("[data-note]").forEach(e => { e.hidden = p.reading !== "note"; });
    el.querySelectorAll("[data-rpm]").forEach(e => { e.hidden = p.unit !== "RPM"; });
    el.querySelector(".meter-title").textContent = title(p);
    el.querySelector(".meter-title").title = longTitle(p);
    const rm = el.querySelector(".meter-close");  // "Remove" and what it removes (SHR-18)
    rm.title = `Remove ${title(p)}`;
    rm.setAttribute("aria-label", rm.title);
    setUnitText(p, p.unit === "ratio" ? "" : shownUnit(p.unit, p.ch, p.reading));
    p.view.cv.hidden = !p.history;
}

function setUnitText(p, text) {
    if (!p.view.unit) return;  // a Note panel has no unit beside its value
    if (p.view.unitText !== text) { putText(p.view.unit, text); p.view.unitText = text; }
}

// ---- the panels' history lines ----------------------------------------------------------------------------------------
// A panel's history line: its newest HISTORY values in a ring of doubles, NaN for a missing value, oldest first by at(i),
// with the smallest and largest value kept as values arrive. A value leaving the ring that was the smallest or the
// largest makes range() find them again the next time the line is drawn, a walk over at most HISTORY values.
class Ring {
    constructor(size) { this.buf = new Float64Array(size); this.clear(); }
    clear() { this.n = 0; this.head = 0; this.finite = 0; this.lo = Infinity; this.hi = -Infinity; this.stale = false; }
    get length() { return this.n; }
    at(i) {
        if (i < 0) i += this.n;
        return i >= 0 && i < this.n ? this.buf[(this.head + i) % this.buf.length] : undefined;
    }
    push(x) {
        const size = this.buf.length;
        if (x === null || x === undefined) x = NaN;
        if (this.n === size) {
            const old = this.buf[this.head];
            if (old === old) {
                this.finite--;
                if (old <= this.lo || old >= this.hi) this.stale = true;
            }
            this.buf[this.head] = x;
            this.head = (this.head + 1) % size;
        } else {
            this.buf[(this.head + this.n++) % size] = x;
        }
        if (x === x) {
            this.finite++;
            if (x < this.lo) this.lo = x;
            if (x > this.hi) this.hi = x;
        }
    }
    range() {
        if (this.stale) {
            let lo = Infinity, hi = -Infinity;
            for (let i = 0; i < this.n; i++) {
                const x = this.buf[i];
                if (x < lo) lo = x;
                if (x > hi) hi = x;
            }
            this.lo = lo; this.hi = hi; this.stale = false;
        }
        return this;
    }
}

// The size of each history line's canvas, from a ResizeObserver: the observer is told the size after the browser's
// layout, so that no message reads a size and forces a layout of its own (the panels' grid reflows with the window and
// with the panels added or closed). A canvas hidden (History off) reports no size and keeps its last.
const historyCanvas = new Map();  // canvas -> panel
const historyDirty = new Set();   // panels whose line is drawn in the next frame
const historySizes = new ResizeObserver(entries => {
    for (const e of entries) {
        const p = historyCanvas.get(e.target);
        if (p && sizeHistory(p, e.contentRect.width, e.contentRect.height)) drawHistory(p);  // before the frame's paint
    }
});

function markHistory(p) {
    historyDirty.add(p);
    requestDraw("history");
}

function forgetPanel(p) {
    historySizes.unobserve(p.view.cv);
    historyCanvas.delete(p.view.cv);
    historyDirty.delete(p);
}

// Sets the canvas of panel p to w x h CSS pixels at the pixel ratio of the display settings (display.js) and fills it
// with the colour behind it; true when the canvas changed and has to be drawn again. The canvas is opaque, as plot.js's
// plots: its colour behind (backdropOf in display.js) is found once per size, and again after a change of the light or
// dark theme, instead of at every drawing.
function sizeHistory(p, w, h, again = false) {
    const v = p.view, dpr = ScmDisplay.pixelRatio();
    if (!(w > 0 && h > 0)) return false;
    const W = Math.round(w * dpr), H = Math.round(h * dpr);
    if (!again && v.g && v.W === W && v.H === H) return false;
    if (!v.g) v.g = v.cv.getContext("2d", {alpha: false});
    v.cv.width = W;
    v.cv.height = H;
    Object.assign(v, {w, h, W, H, dpr});
    v.g.setTransform(dpr, 0, 0, dpr, 0, 0);
    v.backdrop = ScmDisplay.backdropOf(v.cv);
    v.g.fillStyle = v.backdrop;  // a new size empties the canvas, black when opaque: never shown so
    v.g.fillRect(0, 0, w, h);
    return true;
}

function drawHistories() {
    for (const p of historyDirty) drawHistory(p);
    historyDirty.clear();
}

function drawHistory(p) {
    historyDirty.delete(p);
    const v = p.view;
    if (!p.history || !historyCanvas.has(v.cv)) return;
    // a canvas the observer has not yet sized (just shown): measured once here
    if (!v.g && !sizeHistory(p, v.cv.clientWidth, v.cv.clientHeight)) return;
    const g = v.g, w = v.w, h = v.h, r = p.hist.range();
    if (!v.backdrop) v.backdrop = ScmDisplay.backdropOf(v.cv);
    g.fillStyle = v.backdrop;
    g.fillRect(0, 0, w, h);
    if (r.finite < 2) return;
    let lo = r.lo, hi = r.hi;
    if (hi - lo < 1e-12) { lo -= 0.5; hi += 0.5; }
    g.strokeStyle = cssVar(TRACES[p.ch % TRACES.length]) || "currentColor";
    g.lineWidth = 1.5;
    g.beginPath();
    let started = false;
    const n = r.n, size = r.buf.length;
    for (let i = 0; i < n; i++) {
        const x = r.buf[(r.head + i) % size];
        if (x !== x) { started = false; continue; }
        // the newest value at the right edge, older ones to its left, as on a strip chart
        const X = ((HISTORY - n + i) / (HISTORY - 1)) * w, Y = h - 2 - ((x - lo) / (hi - lo)) * (h - 4);
        if (started) g.lineTo(X, Y); else { g.moveTo(X, Y); started = true; }
    }
    g.stroke();
}

// The light or dark theme changed: the colour behind each line is found again (plot.js redraws the plots).
if (typeof matchMedia === "function")
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
        for (const p of panels) { p.view.backdrop = null; historyDirty.add(p); }
        requestDraw("history");
    });
// New display settings (display.js): the lines at the new pixel ratio.
ScmDisplay.onChange(() => {
    for (const p of panels) if (p.view.g && p.view.dpr !== ScmDisplay.pixelRatio() &&
                                  sizeHistory(p, p.view.w, p.view.h, true)) historyDirty.add(p);
    requestDraw("history");
});

// Why a reading taken from the main page's measurements (Section 18 of interfaces.md: peak frequency, frequency, THD,
// THD+N, SNR) shows "-", for its number's title (ui_audit.md, MTR-28); "" while it has a value, and for the engine's
// readings, whose loss the status strip states.
function missingWhy(p) {
    const r = READINGS[p.reading];
    if (r.src === "harmonics") {  // why the harmonic fit gives this panel nothing (Section 26.6)
        const c = lastMeters && lastMeters.channels[p.ch];
        if (!c || sourceState("harmonics") === "stale") return "";
        if (c.harmonics === null || c.harmonics === undefined) return "This engine gives no harmonic readings";
        if (lastState && lastState.meters_harmonics && lastState.meters_harmonics.on === false)
            return "The harmonic fit is off in the engine";
        const tone = parseInt($("mt-harm-tone").value, 10) + 1;
        if (!c.harmonics.reading) return `No reading of the harmonic fit: tone ${tone} off or changing`;
        return `The harmonic fit gives no ${r.label.replace(/ \(fit\)$/, "").toLowerCase()} for channel ${p.ch + 1}` +
            " (a harmonic at or above 0.49 fs, or no signal)";
    }
    const src = srcOf(p);
    if (src !== "spectrum" && src !== "waveform") return "";
    if (!ws || ws.readyState === 0) return "Connecting to the gateway";  // 0: the socket is still connecting
    if (ws.readyState !== WebSocket.OPEN) return "The gateway is not reachable";
    if (!lastReadout) return "No measurement has come from the gateway yet";
    if (sourceState(src) === "stale")
        return `No measurement from the gateway since ${new Date(lastReadoutAt).toTimeString().slice(0, 8)}`;
    const m = lastReadout.measurements;
    const list = m ? (src === "spectrum" ? m.spectrum : m.waveform) : null;
    if (!list || !list.length)
        return `The main page's measurements hold no ${src === "spectrum" ? "spectrum" : "trace of the input"}`;
    if (p.ch >= list.length) return `The main page's measurements hold no channel ${p.ch + 1}`;
    if (p.reading === "note") {  // the gate, on the spectrum's fundamental level (Section 93.9)
        const s = Array.isArray(m.spectrum) ? m.spectrum[p.ch] : null;
        if (!s || !Number.isFinite(s.level_dbfs))
            return `Channel ${p.ch + 1}: the main page's spectrum gives no fundamental level, which the gate needs`;
        if (s.level_dbfs < p.gate)
            return `Channel ${p.ch + 1}: the fundamental, ${fixedText(s.level_dbfs, 1)} dBFS, is below the gate, ` +
                `${p.gate} dBFS`;
    }
    if (!list[p.ch]) return `Channel ${p.ch + 1}: the main page's measurement band holds too few bins, or no signal`;
    if (p.unit === "samples" && !(lastReadout.rate > 0)) return "The gateway gives no sample rate for the periodicity";
    const label = p.reading === "note" ? SOURCES[p.source] : r.label;
    const what = label.replace(/^[A-Z][a-z]/, s => s.toLowerCase());  // "peak frequency", "THD"
    return `The main page's measurements give no ${what} for channel ${p.ch + 1}`;
}

// A panel's value, its unit and its "held" (ui_audit.md, MTR-9): "held" in room of its own in the panel's head, shown by
// its visibility, never added to the unit; the number's size fitted to the panel by the stylesheet's container query
// (meters.html) from the widths of its box and its unit in characters, set here when they change. Each part is written
// only when it differs from what was written last (p.view), the number into its box's text node (writeBox), and nothing
// is read from the page but the selection: the number and the unit are left as they are while the user has text
// selected in them (review 7). `vfs` is the value in full-scale terms when the caller has it already.
function render(p, vfs = valueFs(p)) {
    if (p.reading === "note") return renderNote(p);
    const view = p.view;
    const live = sourceState("meters") === "live", c = lastMeters?.channels[p.ch];
    const clipped = p.reading === "peak" && live && !!c?.clipped;
    if (view.clipped !== clipped) { p.el.classList.toggle("meter-clipped", clipped); view.clipped = clipped; }
    // OVER: the interval's true peak above full scale while no sample reached it (plan Section 155.11), marked as CLIP
    const over = p.reading === "peak" && live && !!c?.over;
    if (view.over !== over) { p.el.classList.toggle("meter-over", over); view.over = over; }
    const v = toShown(vfs, p.unit, p.ch, p.reading), shown = shownUnit(p.unit, p.ch, p.reading), pre = panelPrefix(p, v, shown);
    const box = valueBox(v === null ? null : v / pre.scale, shown, p.digits);
    const unitText = p.unit === "ratio" ? "" : pre.unit, last = view.box;
    if ((box.text !== last.text || box.width !== last.width || box.title !== last.title || unitText !== view.unitText) &&
        !selectionIn(view.value)) {
        writeBox(view.fw, last, box);
        setUnitText(p, unitText);
    }
    const why = v === null ? missingWhy(p) : "";
    if (view.why !== why) { view.num.title = why; view.why = why; }
    const held = v !== null && sourceState(srcOf(p)) === "held";
    const unitTitle = unitNote(p, false), markTitle = held ? unitNote(p, true) : "";
    if (view.unitTitle !== unitTitle) { view.unit.title = unitTitle; view.unitTitle = unitTitle; }
    if (view.held !== held) { view.mark.classList.toggle("slot-hidden", !held); view.held = held; }
    if (view.markTitle !== markTitle) { view.mark.title = markTitle; view.markTitle = markTitle; }
    const numCh = valueChars(shown, p.digits), unitCh = unitChars(p, shown), chars = `${numCh} ${unitCh}`;
    if (p.chars !== chars) {
        p.chars = chars;
        view.value.style.setProperty("--num-ch", String(numCh));
        view.value.style.setProperty("--unit-ch", String(unitCh));
    }
}

// A Note panel (framework_plan.md, Section 93.9): the note large, its sharp the music sign and its octave a subscript,
// and on its right three lines, the note's own frequency (Eq. 352), the offset in cents with the panel's Digits and,
// smaller, the offset in hertz, each number in a box of fixed width, so that nothing moves as the note changes. The
// same with either unit, which chooses only what the history line, the trend and the log keep.
function renderNote(p) {
    const view = p.view, src = srcOf(p), q = sourceState(src) === "stale" ? null : noteReading(p);
    const nm = q ? noteOf(q.m) : null, name = nm ? nm.name : "-", oct = nm ? octaveText(nm.octave) : "";
    if (!selectionIn(view.value)) {
        if (view.nameText !== name) { putText(view.name, name); view.nameText = name; }
        if (view.octText !== oct) { putText(view.oct, oct); view.octText = oct; }
        writeBox(view.fn, view.fnBox, boxParts(q ? q.fN : null, 5, 2, false));
        writeBox(view.c, view.cBox, boxParts(q ? q.c : null, 2, p.digits, true, true));
        writeBox(view.dhz, view.dhzBox, boxParts(q ? q.f - q.fN : null, 3, 2, true, true));
    }
    const why = q === null ? missingWhy(p) : "";
    if (view.why !== why) { view.num.title = why; view.why = why; }
    const held = q !== null && sourceState(src) === "held", markTitle = held ? unitNote(p, true) : "";
    if (view.held !== held) { view.mark.classList.toggle("slot-hidden", !held); view.held = held; }
    if (view.markTitle !== markTitle) { view.mark.title = markTitle; view.markTitle = markTitle; }
}

// A message from `source` ("meters" or "readout"): the history lines take its values and are drawn in the next frame,
// the panels show them, and the trend takes them. While the tab is hidden the panels are not written: the tab coming
// back writes them from the newest values (showAgain).
function onUpdate(source) {
    const hidden = document.hidden;
    for (const p of panels) {
        if (!feeds(p.reading, source)) continue;
        // The history line keeps full-scale values: its range follows its values, so that a factor or an offset
        // would draw the same line, and a new choice of units leaves it as it is.
        const v = valueFs(p);
        if (p.history) {
            p.hist.push(v);
            markHistory(p);
        }
        if (!hidden) render(p, v);
    }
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

// The connection's first state: the gateway's layout shown if it holds one; else this page's layout and interval sent,
// so that the gateway holds them from now on. Either way the fit this page's panels need and its trend traces follow.
function firstState(m) {
    if (m.meters_layout && typeof m.meters_layout === "object") {
        applyLayout(m.meters_layout);
    } else {
        layoutKnown = "";  // nothing known yet: the layout goes out
        sendLayout();
        send({type: "meters", interval_s: parseFloat($("mt-interval").value)});
    }
    harmSent = JSON.stringify(harmSetting());  // on while the box is ticked or a panel or trace needs the fit
    send({type: "meters", harmonics: harmSetting()});  // (Section 26.6)
    logSent = null;  // a new connection knows none of this page's trend traces (plan Section 55)
    sendLogTraces();
}

function showState(m) {
    lastState = m;
    if (layoutKnown === null) firstState(m);
    else if (m.meters_layout && typeof m.meters_layout === "object" &&
             !layoutFollow.follow({layout: m.meters_layout}).length && canon(m.meters_layout) !== layoutKnown) {
        applyLayout(m.meters_layout);  // another page's or a preset's, unless a layout sent here is not shown yet
        harmonicsChanged();
        sendLogTraces();
    }
    globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only (header.js)
    // the engine's reply to this page's own interval or reset (replies.js), a refusal only, in the error colour
    // (usability review 2.4): "Leq and holds started again" is a plain confirmation and not shown, and a refusal for
    // want of meters ("interval refused: no meters") goes once meters arrive again (ui_audit.md, MTR-2)
    // and, in the same cell, its refusal of this page's way of reading the peaks (code 100), which takes any of the
    // gear's three
    const peaksMsg = shownRefusal("mt-peaks-msg", m, "meters_peaks_message", m.meters_peaks_message);
    const msg = shownRefusal("mt-msg", m, "meters_message", m.meters_message) || peaksMsg, msgEl = $("mt-msg");
    const cls = "small" + (msg ? " status-error" : "");
    if (msgEl.textContent !== msg) msgEl.textContent = msg;
    if (msgEl.title !== msg) msgEl.title = msg;
    if (msgEl.className !== cls) msgEl.className = cls;
    // the interval in force, also after a refusal or a change from another Meters page
    const sel = $("mt-interval"), v = m.meters_interval != null ? String(m.meters_interval) : null;
    if (v && document.activeElement !== sel && sel.value !== v && [...sel.options].some(o => o.value === v))
        sel.value = v;
    showPeaks(m);  // the way of reading the peaks in force
    // the harmonic readings' refusal by the engine, if any, of this page's own request (Section 26.6)
    const hm = shownRefusal("mt-harm-msg", m, "meters_harmonics.message", m.meters_harmonics && m.meters_harmonics.message);
    if ($("mt-harm-msg").textContent !== hm) { $("mt-harm-msg").textContent = hm; $("mt-harm-msg").title = hm; }
    showHarmonics();
    globalThis.ScmHistogram?.state(m.histogram);
    if (channels && `${channels}|${activeChannels().join(",")}` !== activeKey) refillChannels();  // the active list
    showLog(m.meters_log);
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
    if (m.channels.length !== channels) {
        channels = m.channels.length;
        refillChannels();
        fillTrendUnits();  // the new trace's channel may have changed, and with it the units it is named in
    }
    if (m.channels.some(x => x.break)) lastBreakAt = Date.now();
    onUpdate("meters");
    if (document.hidden) return;  // the toolbar and the table are written when the tab shows again (showAgain)
    // what the toolbar's lists do not say: how long Leq and Max (Fast) have run since the reset (ui_audit.md, MTR-19);
    // the channels and the interval are in the lists, a break has its own cell (showBreak), and the input's clipping
    // is the header's badge (MTR-1)
    showLeq(m);
    showBreak();
    showHarmonics();
}

// ---- the harmonic readings (interfaces.md, Section 26.6) ------------------------------------------------------------
// The setting goes to the gateway, which has the engine compute them only while a Meters page is open with it on, or
// while the trend's log is being saved (plan Section 56.4).
// The table: per channel the tone's frequency, the fundamental's level in the units chosen (its offset, Eq. 76 or
// 79; dBFS where the channel cannot be converted), its phase against the tone, THD in dB and % and harmonics 2 to
// 5 in dBc, or "no reading" for an interval in which the tone was off or changing.
// The fit's readings can also be meters and trend traces (READINGS, src "harmonics"): the engine computes the fit while
// the Harmonics box is ticked or a panel or trace takes one of them, with the tone and window of the Harmonics setting;
// the box itself shows the table, and this browser keeps the box as the user left it (save, harmStored).
const fitInUse = () => panels.some(p => isFit(p.reading)) || trend.traces.some(t => isFit(t.reading));
function harmSetting() {  // as the gateway gets it: on while the table or a panel or trace needs the fit
    return {on: $("mt-harm-on").checked || fitInUse(), tone: parseInt($("mt-harm-tone").value, 10),
            window: $("mt-harm-window").value};
}
function harmStored() {  // as this browser keeps it: the box as ticked
    return {on: $("mt-harm-on").checked, tone: parseInt($("mt-harm-tone").value, 10), window: $("mt-harm-window").value};
}

let harmSent = null;  // the setting last sent on this connection, so that a change of the panels sends only a change
function sendHarmonics() {
    harmSent = JSON.stringify(harmSetting());
    send({type: "meters", harmonics: harmSetting()});
    save();
    showHarmonics();
}
// The panels or the traces changed: the setting again if whether the fit is needed changed.
function harmonicsChanged() {
    if (!ws || ws.readyState !== WebSocket.OPEN || JSON.stringify(harmSetting()) === harmSent) return;
    sendHarmonics();
}

// The table keeps its header and a row per channel whatever it has to say (ui_audit.md, MTR-16): a message for every
// channel (before the first meters message, or from an engine without the readings) or for one channel (no reading
// in the interval) goes in that channel's row, so that the table's height changes only with the number of channels.
// Each harmonic's column names its unit.
function showHarmonics() {
    const on = $("mt-harm-on").checked;
    // the tone and the window set the fit for the table and for the panels and traces that take its readings
    const used = on || fitInUse();
    for (const el of [$("mt-harm-tone"), $("mt-harm-window")]) if (el.disabled !== !used) el.disabled = !used;
    if ($("mt-harm").hidden !== !on) $("mt-harm").hidden = !on;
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

// The active inputs of the meters' channels, from 0 (framework_plan.md, Section 145.12), and what the lists were last
// built for.
const activeChannels = () => (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(channels)
                 : Array.from({length: channels}, (_, c) => c + 1)).map(c => c - 1);
let activeKey = "";
function refillChannels() {
    const act = activeChannels();
    activeKey = `${channels}|${act.join(",")}`;
    const s = $("mt-add-ch"), keep = s.value;
    s.innerHTML = "";
    for (const c of act) s.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (keep && act.includes(parseInt(keep, 10))) s.value = keep;
    const tc = $("mt-tr-ch"), tkeep = tc.value;
    tc.innerHTML = "";
    for (const c of act) tc.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (tkeep && act.includes(parseInt(tkeep, 10))) tc.value = tkeep;
    panels.forEach(fillSettings);
    globalThis.ScmHistogram?.channels(channels);
}

// ---- the views this page asks for (interfaces.md, Section 8, "views") -------------------------------------------------
// The meters; the readout only while a panel or a trend trace shows a reading taken from it (READINGS: the sources
// "spectrum" and "waveform"), since building it costs the gateway a copy of the scope's span and a power per spectrum
// bin five times a second; the histogram while its panel is open (histogram.js; Section 29). A views message names every
// field: one left out would take the gateway's default, the readout on.
// Keep receiving the sources used by the panels and trend when this tab is in the
// background. Their history and CSV must not gain a gap when the user switches pages.
const READOUT_SOURCES = ["spectrum", "waveform"];
const needsReadout = x => READOUT_SOURCES.includes(READINGS[x.reading].src);
let viewsSent = null;
function wantedViews() {
    return {type: "views", scope: false, spectrum: false, spectrogram: false, meters: true,
            readout: panels.some(needsReadout) || trend.traces.some(needsReadout),
            histogram: !!globalThis.ScmHistogram?.wanted()};
}

function sendViews() {
    viewsSent = wantedViews();
    if (!viewsSent.readout) lastReadout = null;
    send(viewsSent);
}

// The panels or the traces changed: the views again where they now differ. Not before the connection is open, which
// sends them anyway.
function viewsChanged() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const v = wantedViews();
    if (!viewsSent || Object.keys(v).some(k => v[k] !== viewsSent[k])) sendViews();
    sendLogTraces();
    harmonicsChanged();  // a panel or trace that takes the harmonic fit's readings needs the fit in the engine
}

// ---- the gateway's log of the trend's traces (plan Section 55; interfaces.md, Section 19.5) ------------------------
// The gateway logs the traces of every Meters page open, to disk, for Save CSV; this page names its own on connecting
// and whenever they change. The trend plot keeps its own hour in this page: the two are separate buffers.
const logKey = t => `${t.reading}|${t.ch}|${t.unit}` + (t.reading === "level" ? `|${t.weighting}|${t.time}` : "") +
    (t.reading === "note" ? `|${t.source}|${t.ref}|${t.gate}` : "") + (t.unit === "RPM" ? `|${t.kind}|${t.count}` : "");
let logSent = null;  // the list last sent on this connection
function sendLogTraces() {
    const list = trend.traces.map(t => {
        const item = {key: logKey(t), reading: t.reading, ch: t.ch, unit: t.unit, weighting: t.weighting || "a",
                      time: t.time || "f", title: longTitle(t)};
        // a Note's source, reference and gate, a frequency's machine for RPM, and the unit as the CSV names them
        if (t.reading === "note") Object.assign(item, {source: t.source, ref: t.ref, gate: t.gate, csv_unit: csvUnit(t)});
        if (t.unit === "RPM") Object.assign(item, {kind: t.kind, count: t.count, csv_unit: csvUnit(t)});
        return item;
    });
    const text = JSON.stringify(list);
    if (text === logSent || !ws || ws.readyState !== WebSocket.OPEN) return;
    logSent = text;
    send({type: "meters", log_traces: list});
}

// The CSV log's length and status in the trend's tools, right of Clear CSV (plan Section 55.5): the length, what is
// kept, and why the gateway cannot write, from the state's meters_log; a gateway without it leaves Save CSV to this
// page's hour. Written only when it changes (LCK-34).
let logShown = null, logRecShown = null;
function showLog(lg) {
    const h = lg ? lg.seconds : undefined;
    const input = $("mt-log-h");
    if (h === undefined || h === null) {
        if (!input.disabled) input.disabled = true;
        if (!$("mt-log-rec").disabled) $("mt-log-rec").disabled = true;
        showLogInfo("Save CSV writes this page's last hour (the gateway keeps no log)");
        setText($("mt-log-err"), "");
        $("mt-log-err").title = "";
        return;
    }
    if (input.disabled) input.disabled = false;
    // saving to disk is the page's choice, off when the gateway starts (plan Section 56)
    const rec = !!lg.recording, btn = $("mt-log-rec");
    if (btn.disabled) btn.disabled = false;
    if (logRecShown !== rec) {
        logRecShown = rec;
        btn.textContent = rec ? "Stop saving" : "Start saving";
        btn.setAttribute("aria-pressed", rec ? "true" : "false");
    }
    if (document.activeElement !== input) {
        const v = String(+(h / 3600).toPrecision(6));
        if (input.value !== v) input.value = v;
    }
    // the numbers in boxes of fixed width (fnum's markup), so that the line holds still as they grow; the hover the
    // same words in plain text
    const kept = lg.kept || 0, traces = `${lg.traces || 0} trace${lg.traces === 1 ? "" : "s"} logged now`;
    if (!rec && !kept) {
        showLogInfo("not saving: Save CSV writes the last hour this page holds");
    } else {
        const mb = (lg.bytes || 0) / 1e6;
        showLogInfo(`${kept} values kept, ${traces}` + (lg.bytes ? `, ${fixedText(mb, 1)} MB on disk` : ""),
                    `${fnum(kept, 10, 0, false)} values kept, ${traces}` +
                    (lg.bytes ? `, ${fnum(mb, 6, 1, false)} MB on disk` : ""));
    }
    const err = lg.error ? lg.error.replace(/^./, ch => ch.toUpperCase()) +
        ". Save CSV writes the last hour this page holds." : "";
    setText($("mt-log-err"), err);
    $("mt-log-err").title = err;
}
function showLogInfo(text, html) {  // the log's status line: plain text, or markup with the same words as its hover
    const el = $("mt-log-info"), key = html === undefined ? "t:" + text : "h:" + html;
    if (key === logShown) return;
    logShown = key;
    if (html === undefined) el.textContent = text; else el.innerHTML = html;
    el.title = text;
}
function setText(el, text) { if (el.textContent !== text) el.textContent = text; }

// Update all visible values together when the page returns to the foreground.
document.addEventListener("visibilitychange", () => {
    if (!document.hidden) showAgain();
});

function showAgain() {
    if (lastMeters) showLeq(lastMeters);
    checkStale();  // the panels, the stale note and the break's note
    showHarmonics();
    for (const p of panels) if (p.history) historyDirty.add(p);
    requestDraw();
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";  // the histogram's messages (kind 8)
    ws.onopen = () => {
        // the stale clock starts at the first connection, so that a page to which no meters message ever comes says
        // so after a few intervals instead of nothing (ui_audit.md, MTR-21)
        if (!lastMetersAt) lastMetersAt = Date.now();
        viewsSent = null;  // a new connection knows none of this page's views
        sendViews();
        // The layout, the interval, the harmonic fit and the trend traces wait for the connection's first state
        // (firstState): the gateway's count when it holds them; while it holds none, this page's (plan Section 86.14).
        layoutKnown = null;
        layoutFollow.reset();
        peaksFollow.reset();
        globalThis.ScmHistogram?.connected();  // likewise at the first state (histogram.js)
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
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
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
    t.data = new Series();
    // the times and the values kept, oldest first: views of the series, as arrays are read
    Object.defineProperties(t, {
        ts: {get() { return this.data.t.subarray(this.data.a, this.data.b); }},
        vs: {get() { return this.data.v.subarray(this.data.a, this.data.b); }},
    });
    trend.traces.push(t);
    trendSay("");
    renderTraceList();
    if (store) save();
    scheduleTrend();
    viewsChanged();  // its reading may come from the readout
    return true;
}

function removeTrace(id) {
    trend.traces = trend.traces.filter(t => t.id !== id);
    trendSay("");
    renderTraceList();
    save();
    scheduleTrend();
    viewsChanged();
}

// A trace's values: up to an hour of them (73,200 at 50 ms), each stamped with the time it arrived, in two typed arrays
// used from `a` to `b`, oldest first, NaN for a missing value, so that a value added allocates nothing and a drawing
// walks plain numbers. Old values leave from the front (trendSample); when the arrays
// are full the values kept move to their front, or into arrays twice the size when they fill more than half.
class Series {
    constructor() { this.t = new Float64Array(1024); this.v = new Float64Array(1024); this.a = 0; this.b = 0; }
    get length() { return this.b - this.a; }
    push(t, v) {
        if (this.b === this.t.length) {
            const n = this.b - this.a;
            if (2 * n > this.t.length) {
                const t2 = new Float64Array(2 * this.t.length), v2 = new Float64Array(2 * this.t.length);
                t2.set(this.t.subarray(this.a, this.b));
                v2.set(this.v.subarray(this.a, this.b));
                this.t = t2;
                this.v = v2;
            } else {
                this.t.copyWithin(0, this.a, this.b);
                this.v.copyWithin(0, this.a, this.b);
            }
            this.a = 0;
            this.b = n;
        }
        this.t[this.b] = t;
        this.v[this.b++] = v;
    }
    dropBefore(t) { this.a = firstAt(this.t, t, this.a, this.b); }
    clear() { this.a = this.b = 0; }
}

function trendSay(text) {
    $("mt-tr-info").textContent = text;
    $("mt-tr-info").title = text;
}

// The unit of channel `ch`'s reading kept as `u`, as the trend names it on an axis, in a list and in a file.
function unitLabel(u, ch, reading) {
    return u === "ratio" ? "ratio" : shownUnit(u, ch, reading);
}

// The unit of a trace as a CSV names it: a Note's MIDI number or cents with the reference, RPM with its machine
// (framework_plan.md, Section 93.9), so that each row reads on its own; any other as unitLabel. keptUnit: the unit of
// the full-scale value, such a self-describing unit, or the unit kept.
function csvUnit(t) {
    if (t.reading === "note") return `${t.unit === "cents" ? "cents" : "MIDI"} (A4=${t.ref} Hz)`;
    if (t.unit === "RPM") return `RPM (${machineText(t)})`;
    return unitLabel(t.unit, t.ch, t.reading);
}
const keptUnit = t => (t.reading === "note" || t.unit === "RPM" ? csvUnit(t) : t.unit);
// A CSV field: quoted, its quotes doubled, when it holds a comma, a quote or a line break, as RPM's machine does.
const csvField = s => (/[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);

// A Note trace's axis (Section 93.9): whole MIDI numbers, a step of at least 1, so that each tick names a note.
function noteSteps(lo, hi, step) {
    const s = Math.max(1, Math.round(step));
    const a = Math.floor(lo / s) * s, b = Math.max(Math.ceil(hi / s) * s, a + s);
    return [a, b, s];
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
        if (sourceState(srcOf(tr)) !== "live") continue;  // no frozen value stamped as a new sample
        const v = valueFs(tr), d = tr.data;  // in full-scale terms: converted when drawn or saved
        d.push(now, v === null ? NaN : v);
        if (d.t[d.a] < now - TREND_KEEP_S) d.dropBefore(now - TREND_KEEP_S);
        if (v !== null) trendValue(tr, v);
    }
    trendTick();
}

// ---- when the trend is drawn ----------------------------------------------------------------------------------------
// The plot changes only when the time has moved on by a pixel column, span / pw seconds (a value's column is counted
// from the right edge, now), when an axis changes, or when the traces, the span, the units or the plot's size change
// (those call scheduleTrend). trendTick, at every value and once a second, asks for a drawing when a column is due; a
// value asks at once only when its axis would change (trendValue), and otherwise shows at the next column, at most
// span / pw seconds later: 75 ms for a minute on 800 pixels, 4.5 s for an hour. Nothing is asked for while the tab is
// hidden or the trend's box is closed; showing either draws it (showAgain, the box's toggle).
let trendDrawn = null;  // the last drawing: its column of now, its span, each trace's axis and conversion

function scheduleTrend() {
    requestDraw("trend");
}

function trendTick() {
    if (document.hidden || !trendBox.open) return;
    const d = trendDrawn;
    if (!d || d.span !== trend.span || Math.floor(nowS() / trend.span * trendPlot.pw) !== d.col) scheduleTrend();
}

// A trace's new value v (full scale) against the range its axis was drawn with: the axis changes when niceRange, given
// the data's range with v, no longer keeps the range drawn (a value beyond it, or a flat trace that starts to vary).
// The data's range grows with the values since the drawing and is not narrowed by those that have left the span
// since, less than a column of time.
function trendValue(tr, v) {
    const d = trendDrawn, a = d && d.axisOf.get(tr);
    if (!a || document.hidden || !trendBox.open) return;
    if (trendZoom && trendZoom.group.x) return;  // a zoomed time stops following: a new value lies outside it
    const w = d.convOf.get(tr)(v);
    if (w >= a.lo && w <= a.hi) return;  // within the data drawn: the axis stays
    a.lo = Math.min(a.lo, w);
    a.hi = Math.max(a.hi, w);
    const prev = trendAuto.get(a.unit), r = niceRange(a.lo, a.hi, 5, prev);
    if (!prev || r.ymin !== prev.ymin || r.ymax !== prev.ymax) scheduleTrend();
}

// The first index from lo to hi whose time is at or after t (times ascending).
function firstAt(ts, t, lo = 0, hi = ts.length) {
    while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (ts[mid] < t) lo = mid + 1; else hi = mid;
    }
    return lo;
}

// One trace's path at a plot width of pw pixels, in a single pass over its values in the span and the one before it:
// where several values fall in one pixel column, the column's lowest and highest value, a stroke; a missing value
// leaves a gap, the next stroke starting afresh. The strokes go into tr.sk, four numbers each (the column, the lowest
// and the highest value in full scale, 1 where the path starts afresh), tr.nsk of them, reused from drawing to drawing;
// the pass returns the lowest and highest value in the span, for the axes. A span that ends before the newest value (a
// zoomed view, interfaces.md, Section 9.8) gives its end t1: the values after it are neither ranged nor drawn, but the
// first of them, so that the path reaches the edge.
function traceStrokes(tr, t0, span, pw, t1 = Infinity) {
    const d = tr.data, T = d.t, V = d.v, first = firstAt(T, t0, d.a, d.b);
    const stop = t1 === Infinity ? d.b : Math.min(d.b, firstAt(T, t1, first, d.b) + 1);
    let n = 0, col = NaN, lo = 0, hi = 0, pen = 1, rlo = Infinity, rhi = -Infinity;
    const emit = () => {
        if (!tr.sk || tr.sk.length < 4 * (n + 1)) {
            const s = new Float64Array(Math.max(1024, 8 * (n + 1)));
            if (tr.sk) s.set(tr.sk);
            tr.sk = s;
        }
        const s = tr.sk, k = 4 * n++;
        s[k] = col; s[k + 1] = lo; s[k + 2] = hi; s[k + 3] = pen;
        pen = 0;
    };
    for (let i = Math.max(d.a, first - 1); i < stop; i++) {
        const v = V[i];
        if (v !== v) {
            if (col === col) emit();
            col = NaN;
            pen = 1;
            continue;
        }
        if (i >= first && T[i] <= t1) {
            if (v < rlo) rlo = v;
            if (v > rhi) rhi = v;
        }
        const xc = Math.floor((T[i] - t0) / span * pw);
        if (xc !== col) {
            if (col === col) emit();
            col = xc;
            lo = hi = v;
        } else {
            if (v < lo) lo = v;
            if (v > hi) hi = v;
        }
    }
    if (col === col) emit();
    tr.nsk = n;
    return [rlo, rhi];
}

const trendAuto = new Map();  // unit shown -> the automatic range last drawn; emptied when the units change

function drawTrend() {
    const P = trendPlot;
    if (!P || !trendBox.open) { trendDrawn = null; return; }  // the box closed: its toggle draws it again
    // The time drawn (Section 9.8): the trend's time streams, so its view is kept in absolute time; while x is zoomed
    // the view stays and the plot stops following, at Home it follows again. Another pair of axis units drops the y
    // views (the span list drops the x view).
    const now = nowS(), xView = trendZoom.group.x;
    const t0 = xView ? xView[0] : now - trend.span, span = xView ? xView[1] - xView[0] : trend.span;
    const t1 = xView ? xView[1] : Infinity;
    const axes = trendAxes().map(unit => ({unit, lo: Infinity, hi: -Infinity}));
    const unitsKey = axes.map(a => a.unit).join("|");
    if (trendUnits !== null && trendUnits !== unitsKey) trendZoom.reset("y");
    trendUnits = unitsKey;
    // each trace's axis, none for one in a third unit, and its conversion to the units shown (Section 22.6)
    const axisOf = new Map(trend.traces.map(t => [t, axes.find(a => a.unit === unitLabel(t.unit, t.ch, t.reading))]));
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));
    // one pass over each trace's values in the span, at the width the margins drawn last leave: its strokes and its
    // range. The conversion is monotonic (an offset, a factor, 10^(L/20) times a factor), so the converted range is
    // that of the converted ends.
    let pw = P.pw;
    for (const tr of trend.traces) {
        const a = axisOf.get(tr), conv = convOf.get(tr);
        if (!a) continue;
        const [lo, hi] = traceStrokes(tr, t0, span, pw, t1);
        if (lo <= hi) {
            const x = conv(lo), y = conv(hi);
            a.lo = Math.min(a.lo, x, y);
            a.hi = Math.max(a.hi, x, y);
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
        let lo = r.ymin, hi = r.ymax, step = (hi - lo) / 5;
        if (a.unit === "note") [lo, hi, step] = noteSteps(lo, hi, step);
        const pre = siPrefix(Math.max(Math.abs(lo), Math.abs(hi)), a.unit);
        return {lo, hi, step, scale: pre.scale, unit: pre.unit, note: a.unit === "note",
                Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    });
    // the view: the time above, and each axis's range unless zoomed (a zoomed axis takes a 1-2-5 step and the prefix
    // of its own range)
    const view = trendZoom.view({x: [now - trend.span, now], y: scales[0] ? [scales[0].lo, scales[0].hi] : [0, 1],
                                 y2: scales[1] ? [scales[1].lo, scales[1].hi] : undefined});
    const zoomedScale = (unit, [lo, hi]) => {
        const pre = siPrefix(Math.max(Math.abs(lo), Math.abs(hi)), unit), step = niceStep(hi - lo, 5);
        return {lo, hi, step: unit === "note" ? Math.max(1, Math.round(step)) : step, scale: pre.scale, unit: pre.unit,
                note: unit === "note", Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    };
    if (view.yZoomed && scales[0]) scales[0] = zoomedScale(axes[0].unit, view.y);
    if (view.y2Zoomed && scales[1]) scales[1] = zoomedScale(axes[1].unit, view.y2);
    const ticks = s => {
        const out = [];
        for (let k = Math.ceil(s.lo / s.step - 1e-6); k * s.step <= s.hi + s.step * 1e-6; k++) out.push(k * s.step);
        return out;
    };
    // decimals by the step, both in the prefix; a Note's ticks named as notes
    const tickText = (s, v) => (s.note ? noteLabel(v) : fmt(v / s.scale, s.step / s.scale));
    // The margins from the tick labels as written (ui_audit.md, MTR-13): at least the 60 px on the left and 64 px on
    // the right of the second axis, more for a label such as "1000.005" of a peak frequency; each kept while its axis
    // shows the same unit (Section 9.9), so that the plot area and its time axis stay put as the ranges follow the data.
    const labelsOf = s => (s ? ticks(s).map(v => tickText(s, v)) : []);
    P.m.l = labelMargin(P, labelsOf(scales[0]), 60,
        `l|${axes.length ? axes[0].unit : ""}|${view.yZoomed ? "zoom" : "home"}`);
    P.m.r = axes.length > 1 ?
        labelMargin(P, labelsOf(scales[1]), 64, `r|${axes[1].unit}|${view.y2Zoomed ? "zoom" : "home"}`) : 16;
    if (P.pw !== pw) {  // new margins: the strokes again at the new width (the ranges do not depend on it)
        pw = P.pw;
        for (const tr of trend.traces) if (axisOf.get(tr)) traceStrokes(tr, t0, span, pw, t1);
    }
    P.begin();
    const c = P.ctx;
    // time before now, in seconds, or in minutes for spans of five minutes and more
    const timeAxis = Engineering.time(span);
    const k = span >= 300 ? 60 : timeAxis.scale, xs = niceStep(span / k, 6);
    const X = t => (t - t0) / span * P.pw;
    // the labels are the time before now, on the multiples of the step that fall in the time drawn
    for (let u = Math.ceil((t0 - now) / k / xs - 1e-9) * xs; u <= (t0 + span - now) / k + xs * 1e-9; u += xs)
        P.gridX(X(now + u * k), fmt(u, xs));
    if (scales[0]) for (const v of ticks(scales[0])) P.gridY(scales[0].Y(v), tickText(scales[0], v));
    // the second axis's labels and unit in the right margin, painted with the margins (plot.js, marginText)
    if (scales[1]) {
        for (const v of ticks(scales[1]))
            P.marginText(tickText(scales[1], v), P.m.l + P.pw + 6, P.m.t + scales[1].Y(v), "left", "middle");
        P.marginText(scales[1].unit, P.m.l + P.pw, P.m.t - 5, "right", "bottom");
    }
    P.frame(k === 60 ? "min" : timeAxis.unit, scales[0] ? scales[0].unit : axes.length ? axes[0].unit : "");
    P.clip();
    for (const tr of trend.traces) {
        const s = scales[axes.indexOf(axisOf.get(tr))], conv = convOf.get(tr);
        if (!s) continue;
        c.strokeStyle = cssVar(tr.color);
        c.lineWidth = 1.5;
        // each stroke from the column's highest to its lowest kept value, converted: an offset or a positive factor
        // keeps their order
        const sk = tr.sk, x0 = P.m.l + 0.5, y0 = P.m.t;
        c.beginPath();
        for (let k = 0; k < 4 * tr.nsk; k += 4) {
            const x = x0 + sk[k], lo = sk[k + 1], hi = sk[k + 2];
            if (sk[k + 3]) c.moveTo(x, y0 + s.Y(conv(hi))); else c.lineTo(x, y0 + s.Y(conv(hi)));
            if (lo !== hi) c.lineTo(x, y0 + s.Y(conv(lo)));
        }
        c.stroke();
    }
    P.unclip();
    if (!trend.traces.length) P.message("No traces: choose a channel and a reading above, then Add trace");
    else if (scales.every(s => !s)) P.message("Waiting for values");
    // no data: said once, on the toolbar's line (mt-info), not again over the plot (ui_audit.md, REN-18)
    trendDrawn = {col: Math.floor(now / trend.span * P.pw), span: trend.span, axisOf, convOf};
}

// Every trace's values, one row per value in time order: the time in UTC, the seconds from the first value, the
// trace in words, the value and its unit as shown, in V or Pa without an SI prefix whatever the panels and the axis
// write, so that every row of a file is in one unit and a program reads it alike. Under physical units each row also
// carries the value in full-scale terms, its unit, and the units and calibration in force (interfaces.md, Section
// 22.6: exports carry both units and the calibration's name); in full scale the file keeps its five columns.
function trendCsv() {
    const all = [];
    for (const tr of trend.traces) {
        const ts = tr.ts, vs = tr.vs;
        for (let i = 0; i < ts.length; i++) all.push([ts[i], tr, vs[i] === vs[i] ? vs[i] : null]);  // NaN: no value
    }
    all.sort((a, b) => a[0] - b[0]);
    const first = all.length ? all[0][0] : 0;
    const physical = CalUnits.system() !== "fs";
    const cal = physical ? `,"${CalUnits.describe().replace(/"/g, '""')}"` : "";
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));
    // after a write error of the gateway's log this file is the page's own hour: a header line says so
    // (framework_plan.md, Section 138)
    const lg = lastState && lastState.meters_log;
    const logError = lg && lg.error ? [`# log_error: ${lg.error}` +
        (Number.isFinite(lg.error_time) ? `, at ${CsvTime.iso(lg.error_time)}` : "") +
        "; this file holds the Meters page's last hour"] : [];
    // the time lines before the header as the gateway's log writes them (meters_log.cpp, mlog_write_csv;
    // interfaces.md, Section 37): written, and the first value's time as the seconds column's zero
    const rows = [...CsvTime.header(CsvTime.now(), all.length ? first : NaN), ...logError,
                  "time_utc,seconds,trace,value,unit" + (physical ? ",value_fs,unit_fs,calibration" : "")];
    for (const [t, tr, v] of all) {
        rows.push(`${new Date(t * 1000).toISOString()},${(t - first).toFixed(3)},"${longTitle(tr)}",` +
                  `${v === null ? "" : convOf.get(tr)(v)},${csvField(csvUnit(tr))}` +
                  (physical ? `,${v === null ? "" : v},${csvField(keptUnit(tr))}${cal}` : ""));
    }
    return rows.join("\r\n") + "\r\n";
}

function saveCsv() {
    const lg = lastState && lastState.meters_log;
    if (lg && !lg.error && lg.kept) {  // the gateway's log from disk, converted as this page shows the values
        // the system of units chosen; the gateway converts each value with the calibration of its time
        // (framework_plan.md, Section 138)
        const q = CalUnits.system() !== "fs" ? `?system=${CalUnits.system()}` : "";
        const a = document.createElement("a");
        a.href = "/api/trace/meters_log.csv" + q;
        a.setAttribute("download", "");
        a.click();
        trendSay("");
        return;
    }
    if (!trend.traces.some(t => t.ts.length)) return trendSay("Nothing to save yet.");
    // the gateway's log could not be written: the file is this page's hour, and the line says so (Section 138)
    const stopped = lg && lg.error ? (Number.isFinite(lg.error_time) ? CsvTime.iso(lg.error_time).slice(11, 19)
                                                                     : "an unknown time") : "";
    const d = new Date(), p2 = n => String(n).padStart(2, "0");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([trendCsv()], {type: "text/csv"}));
    a.download = `meters-trend-${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-` +
                 `${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    // the download is the answer: "Saved …" would be a plain confirmation (ui_audit.md, MTR-10), unless the gateway's
    // log stopped at a write error, which the saved file does not cover
    trendSay(stopped ? `Saved this page's last hour only: the log on disk stopped at ${stopped} with a write error.`
                     : "");
}

// The unit list of a new trace: its values are the units in full-scale terms, its names the units shown for the
// channel chosen, so that it follows the channel and the units.
function fillTrendUnits() {
    const reading = $("mt-tr-reading").value, r = READINGS[reading], s = $("mt-tr-unit"), keep = s.value;
    const ch = parseInt($("mt-tr-ch").value || "0", 10);
    s.innerHTML = "";
    unitsFor(reading, ch, keep).forEach(u => s.add(new Option(UNIT_NAMES[u] || unitLabel(u, ch, reading), u)));
    if (r.units.includes(keep)) s.value = keep;
    // a sound level's weightings, labelled as in a panel's settings, "Weighting" and "Time" (ui_audit.md, MTR-27)
    $("mt-tr-level").hidden = reading !== "level";
}

// ---- controls -------------------------------------------------------------------------------------------------------

Object.entries(READINGS).forEach(([k, r]) => $("mt-add-reading").add(new Option(r.label, k)));
refillChannels();
// A new panel's decimals: 2 for frequencies, the fit's levels and phase, 4 for its THD in % (a few thousandths of a
// per cent are common), 1 for its harmonics in dBc as the Harmonics table writes them, 3 otherwise.
const NEW_DIGITS = {peak_freq: 2, freq: 2, note: 1, thd_fit: 4, h2_fit: 1, h3_fit: 1, h4_fit: 1, h5_fit: 1, fund_fit: 2,
                    phase_fit: 2};
$("mt-add").addEventListener("click", () => {
    const reading = $("mt-add-reading").value;
    addPanel({reading, ch: parseInt($("mt-add-ch").value || "0", 10), digits: NEW_DIGITS[reading] ?? 3});
});
$("mt-interval").addEventListener("change", () => {
    send({type: "meters", interval_s: parseFloat($("mt-interval").value)});
    save();
});
// How the peaks are read, the gear Peaks from (interfaces.md, Section 19.4; plan Section 155.11): its popup is not
// modal, as the other pages' gears' popups (refine_ui.js), below the gear and inside the window, shut by Close and
// Escape. A choice goes to the gateway at once, which keeps it in its state and presets and sends it to the engine
// (code 100). The gateway's choice, from any page or a preset, shows here, while one sent from here and not yet shown
// by a state is held (ScmFollow, follow.js; race_audit.md, RACE-14).
const PEAK_METHODS = ["samples", "parabola", "oversample"];
const peaksFollow = ScmFollow.form();
const peaksDialog = $("mt-peaks-dialog"), peaksBoxes = peaksDialog.querySelectorAll("input");
function setPeaks(method) {
    for (const b of peaksBoxes) if (b.checked !== (b.value === method)) b.checked = b.value === method;
    const on = method !== "samples";
    if (on === truePeaks) return;
    truePeaks = on;  // the names: the panels', the lists', the trend's and its log's (labelOf)
    panels.forEach(p => { if (TRUE_LABELS[p.reading]) fillSettings(p); });
    for (const id of ["mt-add-reading", "mt-tr-reading"])
        for (const o of $(id).options) if (TRUE_LABELS[o.value]) o.textContent = labelOf(o.value);
    renderTraceList();
    sendLogTraces();
}
function showPeaks(m) {
    if (PEAK_METHODS.includes(m.meters_peaks)) peaksFollow.follow({peaks: m.meters_peaks}, (k, v) => setPeaks(v));
}
function openPeaks() {
    const r = $("mt-peaks-gear").getBoundingClientRect();
    peaksDialog.show();
    const w = peaksDialog.offsetWidth || 300;
    peaksDialog.style.left = `${Math.max(8, Math.min(r.left, (globalThis.innerWidth || 1280) - w - 8))}px`;
    peaksDialog.style.top = `${r.bottom + 4}px`;
}
$("mt-peaks-gear").addEventListener("click", () => { if (peaksDialog.open) peaksDialog.close(); else openPeaks(); });
$("mt-peaks-close").addEventListener("click", () => peaksDialog.close());
document.addEventListener("keydown", e => {
    if (e.key === "Escape" && !e.defaultPrevented && peaksDialog.open) peaksDialog.close();
});
for (const b of peaksBoxes) b.addEventListener("change", () => {
    if (!b.checked || !send({type: "meters", peaks: b.value})) return;
    peaksFollow.sent({peaks: b.value});
    setPeaks(b.value);
});
// The three buttons that throw something away ask first and name what is lost (usability review 5.1).
$("mt-reset").addEventListener("click", () => {
    if (!confirm("Reset Leq, Max (Fast) and the peak hold in the engine, and clear every panel's history line " +
                 "(of all readings, also those the engine does not reset)?")) return;
    if (send({type: "meters", action: "reset"})) panels.forEach(p => p.hist.clear());  // drawn with the next value
});
function replacePanels(preset, description) {
    if (!confirm(`Replace the ${panels.length} panels on this page, with their settings and history lines, by the ` +
                 description + "?")) return;
    panels.forEach(p => { forgetPanel(p); p.el.remove(); });
    panels = [];
    preset.forEach(p => addPanel(p, false));
    save();
    viewsChanged();
}
$("mt-default").addEventListener("click", () => replacePanels(DEFAULTS, "default panels"));
$("mt-monitor").addEventListener("click", () => replacePanels([0, 1].flatMap(ch => [
    {reading: "rms", ch, unit: "dBFS", digits: 2, history: true},
    {reading: "peak", ch, unit: "dBFS", digits: 2, history: true},
    {reading: "mean", ch, unit: "FS", digits: 4, history: false},
]), "RMS, peak and DC panels for inputs 1 and 2"));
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
    trendZoom.reset("x");  // the span is the time axis's scale control: its view goes (Section 9.8)
    renderTraceList();
    save();
    scheduleTrend();
});
$("mt-tr-clear").addEventListener("click", () => {
    const n = trend.traces.reduce((s, t) => s + t.ts.length, 0);
    if (n && !confirm(`Clear the ${n} values of the trend plot? The traces stay and collect again.\n\n` +
                      "The gateway's log behind the trend's Save CSV is a separate buffer and keeps its values.")) return;
    trend.traces.forEach(t => t.data.clear());
    trendSay("");
    scheduleTrend();
});
$("mt-tr-csv").addEventListener("click", saveCsv);
$("mt-log-rec").addEventListener("click", () => {  // Start saving / Stop saving (plan Section 56)
    const lg = lastState && lastState.meters_log;
    if (!lg) return;
    send({type: "meters", log_record: !lg.recording});
});
$("mt-log-clear").addEventListener("click", () => {
    const lg = lastState && lastState.meters_log;
    if (!lg) return trendSay("This gateway keeps no log; the trend's Clear clears this page's values.");
    if (!confirm(`Delete the gateway's log behind the trend's Save CSV (${lg.kept || 0} values)? This cannot be undone.\n\n` +
                 "The trend plot on this page is a separate buffer and keeps its values.")) return;
    send({type: "meters", log_clear: true});
});
$("mt-log-h").addEventListener("change", () => {  // hours on the page, 0.01 to 1000; seconds to the gateway
    let hours = parseFloat($("mt-log-h").value);
    if (!Number.isFinite(hours)) return;
    hours = Math.min(Math.max(hours, 0.01), 1000);
    $("mt-log-h").value = String(hours);
    send({type: "meters", log_s: hours * 3600});
});
["mt-harm-on", "mt-harm-tone", "mt-harm-window"].forEach(id => $(id).addEventListener("change", sendHarmonics));
trendBox.addEventListener("toggle", scheduleTrend);
trendPlot = new Plot($("mt-tr-plot"), 16, () => requestDraw.now("trend"),  // at once after a resize
                     {keepAxes: true});  // it streams: only its plot area painted while its axes stay (Section 9.9)
trendZoom = zoomButtons("mt-tr-plot", new Zoom(trendPlot, {onChange: scheduleTrend}));  // Section 9.8
setInterval(trendTick, 1000);  // the time axis moves on while no values arrive
setInterval(checkStale, 1000);
// The units of the readings (interfaces.md, Section 22.6): full scale until the user picks others here; the choice
// takes effect once a state message brings a calibration that allows it, and unitsChanged redraws the page then.
CalUnits.attach($("mt-units"), {kinds: ["input"], warn: $("mt-units-warn")});
CalUnits.onChange(unitsChanged);
load();
showHarmonics();
connect();
