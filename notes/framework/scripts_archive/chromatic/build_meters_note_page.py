"""The Meters page's Note reading and the samples, s and RPM units of its two frequency readings, as plan Section 93.9
settles them (frontend/web/meters.js, frontend/web/meters.html): the reading Note with its Source, A4 and Gate in the
panel's settings, its units Note (the MIDI number) and Cents, its panel drawn with the note, a subscript octave and
three side lines, note-name ticks on the trend's axis, and the self-describing units of the CSV; the units samples, s
and RPM of the Peak frequency and the Frequency (crossings), RPM with a machine and a count; the styles of the Note
panel and the page's information text on all of it. Each edit replaces text that must occur exactly once; nothing is
written unless every edit applies. Run from the repository's root.
"""
import re
from pathlib import Path

from latex2mathml.converter import convert

JS = Path("frontend/web/meters.js")
HTML = Path("frontend/web/meters.html")

JS_EDITS = [
# 1. the file's opening comment
("""// With Harmonics ticked, a table under the toolbar shows the engine's coherent harmonic readings of each channel
// (Section 26.6).
""",
"""// With Harmonics ticked, a table under the toolbar shows the engine's coherent harmonic readings of each channel
// (Section 26.6). A Note panel names the fundamental's note on the chromatic scale, and the two frequencies also read
// as a periodicity, a period and RPM (framework_plan.md, Section 93.9).
"""),
# 2. the readings
("""    peak_freq: {label: "Peak frequency", src: "spectrum", key: "f1_hz", units: ["Hz"]},
    freq: {label: "Frequency (crossings)", src: "waveform", key: "freq_hz", units: ["Hz"]},
""",
"""    peak_freq: {label: "Peak frequency", src: "spectrum", key: "f1_hz", units: ["Hz", "samples", "s", "RPM"]},
    freq: {label: "Frequency (crossings)", src: "waveform", key: "freq_hz", units: ["Hz", "samples", "s", "RPM"]},
    // The note of the Peak frequency or of the Frequency (crossings), as the panel's Source says, on the chromatic
    // scale (framework_plan.md, Section 93.9): unit "note" keeps the MIDI number, "cents" the offset from that note.
    // Its src names the readout's spectrum, which feeds it and gives its gate's level; srcOf gives a panel's own.
    note: {label: "Note", src: "spectrum", key: "f1_hz", units: ["note", "cents"]},
"""),
# 3. the Note's and the units' constants and rules
("""const TIME_WORDS = {f: "Fast time weighting", s: "Slow time weighting", eq: "equivalent level since the reset",
                    fmax: "largest Fast level since the reset"};
""",
"""const TIME_WORDS = {f: "Fast time weighting", s: "Slow time weighting", eq: "equivalent level since the reset",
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
const octaveText = o => String(o).replace("-", "\\u2212");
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
"""),
# 4. a trace's spec and identity
("""const traceSpec = t => ({reading: t.reading, ch: t.ch, unit: t.unit, weighting: t.weighting, time: t.time});
const sameTrace = (a, b) => a.reading === b.reading && a.ch === b.ch && a.unit === b.unit &&
    (a.reading !== "level" || (a.weighting === b.weighting && a.time === b.time));
""",
"""// A trace as kept and sent: its reading, channel, unit and a sound level's weightings, and a Note's source, reference
// and gate or the machine of a frequency in RPM (Section 93.9), with defaults for those missing.
const traceSpec = t => {
    const s = {reading: t.reading, ch: t.ch, unit: t.unit, weighting: t.weighting, time: t.time};
    if (t.reading === "note") for (const k of Object.keys(NOTE_DEFAULTS)) s[k] = t[k];
    if (t.unit === "RPM") for (const k of Object.keys(RPM_DEFAULTS)) s[k] = t[k];
    return settleExtras(s);
};
const sameTrace = (a, b) => logKey(a) === logKey(b);
"""),
# 5. the panels' titles
("""function title(p) {
    const r = READINGS[p.reading];
    const what = p.reading === "level" ? `L${WEIGHTINGS[p.weighting]}${TIME_SYMBOLS[p.time]}` : r.label;
    return `Ch ${p.ch + 1} · ${what}`;
}

function longTitle(p) {
    const r = READINGS[p.reading];
    const extra = p.reading === "level" ? `, ${WEIGHTINGS[p.weighting]} weighting, ${TIME_WORDS[p.time]}` : "";
    return `Channel ${p.ch + 1}: ${r.label.toLowerCase()}${extra}`;
}
""",
"""function title(p) {
    const r = READINGS[p.reading];
    const what = p.reading === "level" ? `L${WEIGHTINGS[p.weighting]}${TIME_SYMBOLS[p.time]}`
        : p.reading === "note" && p.source === "crossings" ? "Note (crossings)" : r.label;
    return `Ch ${p.ch + 1} · ${what}`;
}

function longTitle(p) {
    const r = READINGS[p.reading];
    const extra = p.reading === "level" ? `, ${WEIGHTINGS[p.weighting]} weighting, ${TIME_WORDS[p.time]}`
        : p.reading === "note" ? ` of the ${SOURCES[p.source].toLowerCase()}, A4 = ${p.ref} Hz, gate ${p.gate} dBFS`
        : p.unit === "RPM" ? `, ${machineText(p)}` : "";
    return `Channel ${p.ch + 1}: ${r.label.toLowerCase()}${extra}`;
}
"""),
# 6. a reading's value
("""// The value of a panel's reading from the latest messages, in its unit in full-scale terms (dBFS, FS, a ratio, Hz,
// %), or null. toShown below gives it in the units shown.
function valueFs(p) {
    const r = READINGS[p.reading];
    let v = null;
    if (sourceState(r.src) === "stale") return null;
    if (r.src === "meters" || r.src === "level") {
""",
"""// The value of a panel's reading from the latest messages, in its unit in full-scale terms (dBFS, FS, a ratio, Hz,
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
"""),
("""    if (v === null || v === undefined || !Number.isFinite(v)) return null;
    if (p.unit === "dBFS" && r.src === "meters") {
""",
"""    if (v === null || v === undefined || !Number.isFinite(v)) return null;
    if (FREQ_READINGS.includes(p.reading)) return inUnit(p, v);
    if (p.unit === "dBFS" && r.src === "meters") {
"""),
("""    if (p.unit === "dB" && r.key === "crest") return v > 0 ? 20 * Math.log10(v) : null;
    return v;
}
""",
"""    if (p.unit === "dB" && r.key === "crest") return v > 0 ? 20 * Math.log10(v) : null;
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
"""),
# 7. the boxes' widths and the SI prefix of a period
("""// pascals is written with its SI prefix (panelPrefix), its number in [1, 1000), so three integer digits hold it
// whatever the prefix and the box keeps its width when the prefix changes; `unit` is the unit without the prefix.
const UNIT_WIDTH = {dBFS: [3, true], dB: [3, true], FS: [1, true], ratio: [3, false], Hz: [5, false], "%": [3, false],
                    dBV: [3, true], dBu: [3, true], "dB SPL": [3, true], V: [3, true], Pa: [3, true],
                    dBc: [3, true], "°": [3, true]};
""",
"""// pascals, or a period in seconds, is written with its SI prefix (panelPrefix), its number in [1, 1000), so three
// integer digits hold it whatever the prefix and the box keeps its width when the prefix changes; `unit` is the unit
// without the prefix.
const UNIT_WIDTH = {dBFS: [3, true], dB: [3, true], FS: [1, true], ratio: [3, false], Hz: [5, false], "%": [3, false],
                    dBV: [3, true], dBu: [3, true], "dB SPL": [3, true], V: [3, true], Pa: [3, true],
                    dBc: [3, true], "°": [3, true], samples: [5, false], s: [3, false], RPM: [7, false]};
"""),
("""    if (p.unit === "ratio") return 0;
    return shown.length + (shown === "V" || shown === "Pa" ? 1 : 0);
}
""",
"""    if (p.unit === "ratio") return 0;
    return shown.length + (shown === "V" || shown === "Pa" || shown === "s" ? 1 : 0);
}

// The SI prefix of a value in `unit`: CalUnits.prefix for volts and pascals, Engineering.prefixFor for a period in
// seconds (units.js), none for any other unit.
function siPrefix(mag, unit, last) {
    if (unit !== "s") return CalUnits.prefix(mag, unit, last);
    const [scale, pre] = Engineering.prefixFor(mag, last);
    return {scale, unit: pre + "s"};
}
"""),
("""    const pre = CalUnits.prefix(mag > 0 ? mag : last, shown, last);  // the last scale itself keeps the last prefix
""",
"""    const pre = siPrefix(mag > 0 ? mag : last, shown, last);  // the last scale itself keeps the last prefix
"""),
# 8. a new panel: its defaults, the Note's value and the settings of the Note and of RPM
("""function addPanel(p, store = true) {
    const r = READINGS[p.reading];
    if (!r) return;
    const panel = {id: nextId++, ch: 0, unit: r.units[0], digits: 3, history: false, weighting: "a", time: "f", ...p};
    if (!r.units.includes(panel.unit)) panel.unit = r.units[0];
""",
"""// A Note panel's value (renderNote): the note and its octave, then its three lines, each number in a box.
const NOTE_VALUE = '<div class="meter-value meter-note"><span class="num"><span class="note-name">-</span>' +
    '<sub class="note-oct"></sub></span><span class="note-side"><span><span class="fw">-</span> Hz</span>' +
    '<span><span class="fw">-</span> ¢</span><span class="note-hz"><span class="fw">-</span> Hz</span></span></div>';

function addPanel(p, store = true) {
    const r = READINGS[p.reading];
    if (!r) return;
    // a Note's source, reference and gate, and a frequency's machine for RPM, with their defaults (Section 93.9)
    const extra = p.reading === "note" ? NOTE_DEFAULTS : FREQ_READINGS.includes(p.reading) ? RPM_DEFAULTS : {};
    const panel = {id: nextId++, ch: 0, unit: r.units[0], digits: 3, history: false, weighting: "a", time: "f", ...extra,
                   ...p};
    if (!r.units.includes(panel.unit)) panel.unit = r.units[0];
    settleExtras(panel);
"""),
("""        <div class="meter-value"><span class="num"><span class="fw">-</span></span><span class="unit small"></span></div>
        <canvas hidden></canvas>
        <div class="meter-settings small" hidden>
            <label>Channel</label><select data-f="ch"></select>
            <label>Unit</label><select data-f="unit"></select>
            <label data-level>Weighting</label><select data-f="weighting" data-level></select>
            <label data-level>Time</label><select data-f="time" data-level></select>
""",
"""        ${panel.reading === "note" ? NOTE_VALUE : '<div class="meter-value"><span class="num"><span class="fw">-</span></span><span class="unit small"></span></div>'}
        <canvas hidden></canvas>
        <div class="meter-settings small" hidden>
            <label>Channel</label><select data-f="ch"></select>
            <label>Unit</label><select data-f="unit"></select>
            <label data-level>Weighting</label><select data-f="weighting" data-level></select>
            <label data-level>Time</label><select data-f="time" data-level></select>
            <label data-note>Source</label><select data-f="source" data-note></select>
            <label data-note title="The reference pitch A4 in hertz">A4 (Hz)</label><input type="number" data-f="ref" data-note min="0" step="any">
            <label data-note title="Below this level of the fundamental the panel shows a dash and keeps nothing">Gate (dBFS)</label><input type="number" data-f="gate" data-note step="any">
            <label data-rpm>Machine</label><select data-f="kind" data-rpm></select>
            <label data-rpm data-count>Events</label><input type="number" data-f="count" data-rpm min="1" step="1">
"""),
("""                  box: {text: "-", width: undefined, title: ""}, unitText: "", unitTitle: "", why: "", held: false,
                  markTitle: "", clipped: false};
""",
"""                  box: {text: "-", width: undefined, title: ""}, unitText: "", unitTitle: "", why: "", held: false,
                  markTitle: "", clipped: false};
    if (panel.reading === "note") {  // its note, octave and three boxes, each with what was written there last
        const fws = el.querySelectorAll(".note-side .fw"), box = () => ({text: "-", width: undefined, title: ""});
        Object.assign(panel.view, {name: el.querySelector(".note-name"), oct: el.querySelector(".note-oct"),
                                   fn: fws[0], c: fws[1], dhz: fws[2], fnBox: box(), cBox: box(), dhzBox: box(),
                                   nameText: "-", octText: ""});
    }
"""),
("""    el.querySelectorAll(".meter-settings [data-f]").forEach(c => c.addEventListener("change", () => {
        const f = c.dataset.f;
        panel[f] = c.type === "checkbox" ? c.checked : (f === "ch" || f === "digits" ? parseInt(c.value, 10) : c.value);
""",
"""    el.querySelectorAll(".meter-settings [data-f]").forEach(c => c.addEventListener("change", () => {
        const f = c.dataset.f;
        if (Object.hasOwn(NUMBER_FIELDS, f)) {  // a Note's A4 and gate, a machine's count: kept only when valid
            const text = String(c.value ?? "").trim(), x = text === "" ? NaN : Number(text);
            if (!NUMBER_FIELDS[f](x)) { fillSettings(panel); return; }  // the field shows the value kept again
            panel[f] = x;
        } else {
            panel[f] = c.type === "checkbox" ? c.checked : (f === "ch" || f === "digits" ? parseInt(c.value, 10) : c.value);
        }
"""),
# 9. the settings shown
("""    fill("unit", unitsFor(p.reading, p.ch, p.unit).map(u => [u, shownUnit(u, p.ch, p.reading)]), p.unit);  // kept in full-scale terms, named as shown
""",
"""    fill("unit", unitsFor(p.reading, p.ch, p.unit).map(u => [u, UNIT_NAMES[u] || shownUnit(u, p.ch, p.reading)]), p.unit);  // kept in full-scale terms, named as shown
"""),
("""    el.querySelector('[data-f="history"]').checked = !!p.history;
    el.querySelectorAll("[data-level]").forEach(e => { e.hidden = p.reading !== "level"; });
""",
"""    el.querySelector('[data-f="history"]').checked = !!p.history;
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
"""),
("""function setUnitText(p, text) {
    if (p.view.unitText !== text) { putText(p.view.unit, text); p.view.unitText = text; }
""",
"""function setUnitText(p, text) {
    if (!p.view.unit) return;  // a Note panel has no unit beside its value
    if (p.view.unitText !== text) { putText(p.view.unit, text); p.view.unitText = text; }
"""),
# 10. why a value is missing
("""    if (r.src !== "spectrum" && r.src !== "waveform") return "";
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
""",
"""    const src = srcOf(p);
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
"""),
# 11. a panel drawn: a Note's own way
("""function render(p, vfs = valueFs(p)) {
    const view = p.view;
""",
"""function render(p, vfs = valueFs(p)) {
    if (p.reading === "note") return renderNote(p);
    const view = p.view;
"""),
("""    const held = v !== null && sourceState(READINGS[p.reading].src) === "held";
""",
"""    const held = v !== null && sourceState(srcOf(p)) === "held";
"""),
("""        view.value.style.setProperty("--unit-ch", String(unitCh));
    }
}
""",
"""        view.value.style.setProperty("--unit-ch", String(unitCh));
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
        writeBox(view.c, view.cBox, boxParts(q ? q.c : null, 2, p.digits, true));
        writeBox(view.dhz, view.dhzBox, boxParts(q ? q.f - q.fN : null, 3, 2, true));
    }
    const why = q === null ? missingWhy(p) : "";
    if (view.why !== why) { view.num.title = why; view.why = why; }
    const held = q !== null && sourceState(src) === "held", markTitle = held ? unitNote(p, true) : "";
    if (view.held !== held) { view.mark.classList.toggle("slot-hidden", !held); view.held = held; }
    if (view.markTitle !== markTitle) { view.mark.title = markTitle; view.markTitle = markTitle; }
}
"""),
# 12. the gateway's log: the traces' identity, settings and units
("""const logKey = t => `${t.reading}|${t.ch}|${t.unit}` + (t.reading === "level" ? `|${t.weighting}|${t.time}` : "");
let logSent = null;  // the list last sent on this connection
function sendLogTraces() {
    const list = trend.traces.map(t => ({key: logKey(t), reading: t.reading, ch: t.ch, unit: t.unit,
                                         weighting: t.weighting || "a", time: t.time || "f", title: longTitle(t)}));
""",
"""const logKey = t => `${t.reading}|${t.ch}|${t.unit}` + (t.reading === "level" ? `|${t.weighting}|${t.time}` : "") +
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
"""),
("""        const c = {key: logKey(t), unit: unitLabel(t.unit, t.ch, t.reading), a: 1, b: 0, exp: false};
""",
"""        const c = {key: logKey(t), unit: csvUnit(t), a: 1, b: 0, exp: false};
"""),
# 13. a trace's unit in a CSV
("""function unitLabel(u, ch, reading) {
    return u === "ratio" ? "ratio" : shownUnit(u, ch, reading);
}
""",
"""function unitLabel(u, ch, reading) {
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
const csvField = s => (/[",\\r\\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);

// A Note trace's axis (Section 93.9): whole MIDI numbers, a step of at least 1, so that each tick names a note.
function noteSteps(lo, hi, step) {
    const s = Math.max(1, Math.round(step));
    const a = Math.floor(lo / s) * s, b = Math.max(Math.ceil(hi / s) * s, a + s);
    return [a, b, s];
}
"""),
# 14. the trend's axes: note names and the period's prefix
("""        const r = niceRange(a.lo, a.hi, 5, trendAuto.get(a.unit));
        trendAuto.set(a.unit, r);
        const lo = r.ymin, hi = r.ymax, step = (hi - lo) / 5;
        const pre = CalUnits.prefix(Math.max(Math.abs(lo), Math.abs(hi)), a.unit);
        return {lo, hi, step, scale: pre.scale, unit: pre.unit, Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
""",
"""        const r = niceRange(a.lo, a.hi, 5, trendAuto.get(a.unit));
        trendAuto.set(a.unit, r);
        let lo = r.ymin, hi = r.ymax, step = (hi - lo) / 5;
        if (a.unit === "note") [lo, hi, step] = noteSteps(lo, hi, step);
        const pre = siPrefix(Math.max(Math.abs(lo), Math.abs(hi)), a.unit);
        return {lo, hi, step, scale: pre.scale, unit: pre.unit, note: a.unit === "note",
                Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
"""),
("""    const zoomedScale = (unit, [lo, hi]) => {
        const pre = CalUnits.prefix(Math.max(Math.abs(lo), Math.abs(hi)), unit);
        return {lo, hi, step: niceStep(hi - lo, 5), scale: pre.scale, unit: pre.unit,
                Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    };
""",
"""    const zoomedScale = (unit, [lo, hi]) => {
        const pre = siPrefix(Math.max(Math.abs(lo), Math.abs(hi)), unit), step = niceStep(hi - lo, 5);
        return {lo, hi, step: unit === "note" ? Math.max(1, Math.round(step)) : step, scale: pre.scale, unit: pre.unit,
                note: unit === "note", Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    };
"""),
("""    const tickText = (s, v) => fmt(v / s.scale, s.step / s.scale);  // decimals by the step, both in the prefix
""",
"""    // decimals by the step, both in the prefix; a Note's ticks named as notes
    const tickText = (s, v) => (s.note ? noteLabel(v) : fmt(v / s.scale, s.step / s.scale));
"""),
# 15. the page's own CSV
("""                  `${v === null ? "" : convOf.get(tr)(v)},${unitLabel(tr.unit, tr.ch, tr.reading)}` +
                  (physical ? `,${v === null ? "" : v},${tr.unit}${cal}` : ""));
""",
"""                  `${v === null ? "" : convOf.get(tr)(v)},${csvField(csvUnit(tr))}` +
                  (physical ? `,${v === null ? "" : v},${csvField(keptUnit(tr))}${cal}` : ""));
"""),
# 16. a new Note panel's decimals, those of its cents
("""const NEW_DIGITS = {peak_freq: 2, freq: 2, thd_fit: 4, h2_fit: 1, h3_fit: 1, h4_fit: 1, h5_fit: 1, fund_fit: 2,
                    phase_fit: 2};
""",
"""const NEW_DIGITS = {peak_freq: 2, freq: 2, note: 1, thd_fit: 4, h2_fit: 1, h3_fit: 1, h4_fit: 1, h5_fit: 1, fund_fit: 2,
                    phase_fit: 2};
"""),
# 17. the trend's reading and unit lists name the Note's units as a panel's Unit list does
("""    unitsFor(reading, ch, keep).forEach(u => s.add(new Option(unitLabel(u, ch, reading), u)));
""",
"""    unitsFor(reading, ch, keep).forEach(u => s.add(new Option(UNIT_NAMES[u] || unitLabel(u, ch, reading), u)));
"""),
# 18. the trend's sampling: a Note trace's source state
("""        if (sourceState(READINGS[tr.reading].src) !== "live") continue;  // no frozen value stamped as a new sample
""",
"""        if (sourceState(srcOf(tr)) !== "live") continue;  // no frozen value stamped as a new sample
"""),
]

CSS_ANCHOR = """.meter-settings { display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; align-items: center; margin-top: 4px; }
"""
CSS_NEW = CSS_ANCHOR + """/* A Note panel (framework_plan.md, Section 93.9): the note at up to 32 px, its sharp the music sign and its octave a
   subscript, in room for the widest (C♯10), and on its right three lines, the note's frequency, the offset in cents
   and, smaller, the offset in hertz, in the 40 px of a value's line, so that the panel keeps the others' height. */
.meter-value.meter-note { display: flex; align-items: center; gap: 10px; height: 40px; line-height: normal;
    font-size: 12px; }
.meter-note .num { flex: none; min-width: 2.6em; font-size: min(32px, 14cqi); line-height: 40px; }
.meter-note .note-oct { font-size: 50%; }
.meter-note .note-side { display: flex; flex-direction: column; line-height: 13px; }
.meter-note .note-hz { font-size: 11px; line-height: 12px; }
"""

HELP_ANCHOR = "where the spectrum's THD counts the power in each harmonic's bins, with the main page's window and averaging."
HELP_TEXT = (
    r" A Note panel names the frequency $f$ of its Source, the Peak frequency or the Frequency (crossings), on the "
    r"chromatic scale against its A4 (Hz), $f_\mathrm{ref}$: $n = 12\log_2(f/f_\mathrm{ref})$ semitones from A4, the "
    r"nearest $N = \lfloor n + 1/2 \rfloor$, the MIDI number $m = 69 + N$ (A4 is 69, middle C 60, counted on past "
    r"127 and below 0), its note C, C♯, D, D♯, E, F, F♯, G, G♯, A, A♯ or B by $m \bmod 12$, and its octave "
    r"$\lfloor m/12 \rfloor - 1$. On its right stand the note's own frequency $f_N = f_\mathrm{ref}\,2^{N/12}$, the "
    r"offset $c = 100\,(n - N)$ cents, from −50 up to +50, with Digits decimals, and $f - f_N$ in Hz. Unit Note keeps "
    r"$m$ in the history line, the trend and the CSV log, Cents keeps $c$; the panel looks the same with either. While "
    r"the main page's spectrum gives the channel's fundamental below the Gate (dBFS), or no level, the panel shows a "
    r"dash and keeps nothing. From the Peak frequency, a tone with strong harmonics can read wrong below "
    r"$14 f_s/N_\mathrm{FFT}$, 82 Hz at 48 kHz and 8192 points, and a harmonic that is the largest line names its own "
    r"note. The Peak frequency and Frequency (crossings) also read in samples, the periodicity $f_s/f$; in s, the "
    r"period $1/f$; and in RPM, $60 f/k$, $k$ being the events per revolution: the Count of Events per revolution or of "
    r"a Two-stroke engine's cylinders, or half the cylinders of a Four-stroke engine (Machine). A trace added from the "
    r"trend's list takes the Peak frequency, A4 440 Hz, a gate of −60 dBFS and one event per revolution; Add to trend "
    r"in a panel's settings takes the panel's own."
)


def with_mathml(text):
    """$...$ as inline math by latex2mathml, as the page's other information texts."""
    return re.sub(r"\$([^$]+)\$", lambda m: convert(m.group(1)), text)


def edit(text, edits, name):
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{name}: an anchor occurs {n} times, nothing written: {old[:70]!r}")
        text = text.replace(old, new)
    return text


def main():
    js_raw = JS.read_bytes().decode("utf-8")
    html_raw = HTML.read_bytes().decode("utf-8")
    if "function renderNote" in js_raw or "meter-note" in html_raw:
        raise SystemExit("already applied: nothing written")
    js = edit(js_raw.replace("\r\n", "\n"), JS_EDITS, "meters.js")
    html = html_raw.replace("\r\n", "\n")
    html = edit(html, [(CSS_ANCHOR, CSS_NEW),
                       (HELP_ANCHOR, HELP_ANCHOR + with_mathml(HELP_TEXT))], "meters.html")
    JS.write_bytes(js.replace("\n", "\r\n").encode("utf-8"))
    HTML.write_bytes(html.replace("\n", "\r\n").encode("utf-8"))
    print("edited", JS, "and", HTML)


if __name__ == "__main__":
    main()
