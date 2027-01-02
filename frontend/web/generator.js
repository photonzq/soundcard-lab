// The generator page (notes/framework/interfaces.md, Section 8): a block diagram of the engine's generator in a
// full-width upper panel above a preview of what the engine gives the output device, in time and in frequency, side by
// side (framework_plan.md, Section 100.11); a movable separator between them (splitter.js) sets the panel's height.
//
// The diagram has the rows the gateway lists (Section 25.5) in a column: the inputs' rows, each fed from its input's
// bus at the left, the tone generator, the rows the user added and every slot that plays or has a filter, and the FRA
// excitation. Each row's filter box, then its modulation box (Section 42.3; the FRA excitation has none), sits
// between its block and one bus per output channel to their right, with a check box at each crossing (ticked: the block plays on that
// output), then the sum of each channel held within the engine's level limit, and the output device. A block's On box
// starts and stops it; its Settings button opens its settings in a dialog; a filter box opens the filter editor
// (genfilter.js), a modulation box the modulation's dialog (genmod.js); Add puts a row below the others and an added row's remove button takes it away. Settings are shared with every page of the gateway, and the diagram is drawn from its state
// messages, so that pages open side by side agree. The preview arrives as binary messages of kinds 5 and 6. The plot
// area, the axis helpers and the colour variables come from plot.js; the choice of units and their conversions from
// units.js (Section 22.6): levels and values are shown, and may be typed, in volts at the outputs' connectors, while
// every message to the gateway stays in dBFS and FS.
"use strict";

const $ = id => document.getElementById(id);
const KIND_OUT_SCOPE = 5, KIND_OUT_SPECTRUM = 6;
const SOURCES = 8;
// The rows' slots by number i: 0 the tone generator (the engine's tone 0), 1 to 8 sources 1 to 8, 9 to 11 tones 2 to 4
// (the engine's tones 1 to 3, which the lock-in can reference and act on) and 12 the frequency-response measurement's
// excitation, wired to the outputs like the others (Section 8.5). Which of them are shown, and in which order, is the
// gateway's (state.generator.rows, Section 25.5), so that pages side by side agree.
const XTONES = 3, FRA_ROW = SOURCES + XTONES + 1;
// The inputs' rows (Section 25.5): the source slots the gateway keeps for the pass-through of inputs 1 and 2
// (state.generator.inputs), drawn first, each fed from its input's bus at the diagram's left. A gateway that names no
// such slots shows no input buses, and its source slots stay ordinary rows.
let inputSlots = [];  // the slot numbers i of the inputs' rows, input c at index c
const inputOf = i => inputSlots.indexOf(i);  // the input a row plays, or -1 for every other row
// Geometry of the diagram in CSS pixels: at the top the outputs' symbols, with the output device's name and format to
// their left, and below them a narrow strip with the sum's and the limiter's symbols; then the rows of blocks, each
// with its filter box and its modulation box to its right and fed,
// for an input's row, by a line from the input's symbol at the left edge; a bus per output channel to their right
// running up from the rows through the sum block to its output; and the Add button's row above the excitation's.
// The geometry is fixed for each build from what does not change with the state (ui_audit.md, GEN-4 and GEN-5): a
// block holds its head (On box, name, buttons) and two reserved summary lines, 70 px in all, and the rows stand 78 px
// apart; the blocks' width bw is measured from the widest head at each build (headWidth), between bwMin and bwMax.
const G = {row: 78, bw: 230, bwMin: 230, bwMax: 300, bh: 70, fgap: 20, fw: 200, mw: 200, gap: 40, bus: 52, addH: 40, symH: 22,
           sumTop: 28, sumH: 26, sumGrow: 64, rowGap: 12, right: 12, inLine: 30, inLeft: 42};
G.head = G.sumTop + G.sumH + G.rowGap;  // the first row's top
const SPEAKER = "\uE767", MICROPHONE = "\uE720";  // glyphs of the Windows icon font, as in the header
const SVG_NS = "http://www.w3.org/2000/svg";

let ws = null, state = null, synced = false;
let timeFrame = null, specFrame = null;
let built = -1;  // output channels the diagram was built for
let builtRows = "";  // and the rows it shows
let rows = [];  // per slot number i, the elements of its row while it is shown
let shown = [];  // the slot numbers shown, in their order
let pendingOpen = null;  // the slot whose settings open once its row is shown (after Add or a change of kind)
// The Add button's box, from the page's markup: each build of the diagram clears it out of the document and puts it
// back, so it is held here rather than looked up.
const ROW_ADD = $("row-add-box");
let svg = null, sumBox = null, limSign = null, limTitle = null, outLines = null, geo = null;
// The output's clipping state for the limiter's symbol, by the header badges' rule (header.js, HOLD_MS): clipping
// while the output stream's count of clipped samples has risen within the last 5 s, so that a short overload is seen;
// a falling count (the output's counters reset, or the stream reopened) ends the hold at once.
const CLIP_HOLD_MS = 5000;
const outClip = {last: null, at: -Infinity};  // at: the last rise
function outputClipping(n, now) {
    if (outClip.last !== null && n > outClip.last) outClip.at = now;
    else if (outClip.last !== null && n < outClip.last) outClip.at = -Infinity;  // a falling count ends the hold
    outClip.last = n;
    return now - outClip.at <= CLIP_HOLD_MS;
}
let editing = null;  // the source number (0 to 7) whose dialog is open
let toneIndex = 0;  // the tone the tone dialog edits: 0 for tone 1, 1 to 3 for tones 2 to 4
let note = "";  // what the last refused action on this page was, shown on the refusals line under the diagram
// The three lines under the diagram (ui_audit.md, GEN-1), each always one line tall: what plays; the refusals (the
// page's note, a request of this page's that the gateway could not understand, then the engine's refusals by row);
// the warnings by row (the engine's replies taken with a reservation, outputs whose factors differ, and the outputs a
// measurement shares while it plays).
let diagPlaying = "", diagRequest = "", diagRefusals = [], diagWarnings = [];

// The two plots are drawn by the page's draw scheduler (display.js; interfaces.md, Section 9.7), each only when what it
// shows changed: a trace marks the time plot, a spectrum the spectrum plot, a change of a setting or of the units both,
// a new size the plot that has it, and a state message only a plot whose key changed (plotKey). The plots marked are
// drawn together in the next animation frame, at most as often as the Display setting allows; on a computer without a
// GPU every canvas drawn again is copied and composited on the processor (performance_review.md, The pages on weak
// computers).
const requestPlots = ScmDisplay.scheduler(["time", "freq", "editor"], due => {
    if (due.has("time")) drawTime();
    if (due.has("freq")) drawFreq();
    if (due.has("editor")) GenFilter.paint();
});

const timePlot = new Plot($("ptime"), 14, () => requestPlots.now("time"));  // at once: the resize emptied it
const freqPlot = new Plot($("pfreq"), 14, () => requestPlots.now("freq"));

// ---- helpers ------------------------------------------------------------------------------------------------------

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        return;
    }
    globalThis.ScmHeader?.notSent();  // not dropped in silence: the change did not reach the gateway (header.js)
}

// A property of an element (its text, class, title, hidden, disabled or checked) written only when it differs: the
// page writes the same values again at every state message, and each write, even of the same text or class, makes the
// browser work out the element's style again.
function put(e, prop, v) {
    if (e[prop] !== v) e[prop] = v;
}

// A readout's line written through showIn (plot.js) only when its HTML changed, as showIn parses the HTML at each
// call. A line the user has selected text in is left as it is, as showIn leaves it, and written once the selection
// goes. Every write of these lines goes through here, so that the HTML kept is what the line shows.
const linesShown = new Map();  // element -> the HTML last written into it
function showLine(e, html) {
    if (linesShown.get(e) === html || selectionIn(e)) return;
    showIn(e, html);
    linesShown.set(e, html);
}

// ---- data that stopped coming (usability review 3.1) ------------------------------------------------------------
// The preview comes several times a second while the output plays; when the gateway connection is lost, the output
// stream is gone, or no preview came for 3 s, the plots say since when, the table keeps its rows with "-" in every
// cell, and the headings drop what described the last data (ui_audit.md, GEN-15, GEN-16).
// The preview is not asked for while the tab is hidden (sendViews): when the tab shows again it has 3 s from then to
// come back before the plots call it stale.
let lastPreviewAt = 0, staleSince = null, staleWhy = "", shownAgainAt = 0;

function staleReason() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "the gateway is not reachable";
    if (state && !state.output) return "no output stream";
    if (lastPreviewAt && Date.now() - Math.max(lastPreviewAt, shownAgainAt) > 3000) return "nothing from the gateway";
    return "";
}

const staleText = () => `no data since ${new Date(staleSince).toTimeString().slice(0, 8)}: ${staleWhy}`;

function checkStale() {
    if (document.hidden) return;  // nothing is shown in a hidden tab, and no preview asked for
    const why = staleReason();
    if (why && (!staleSince || why !== staleWhy)) {
        staleSince = staleSince || lastPreviewAt || Date.now();
        staleWhy = why;
        outTable(lastReadout && lastReadout.channels ? lastReadout.channels : [], true);
        staleHeadings();
        showLine($("pv-meas-note"), esc(staleText()));
        put($("pv-meas-about-i"), "hidden", true);
        requestDraw();
    } else if (!why && staleSince) {
        staleSince = null;
        staleWhy = "";
        requestDraw();
    }
}
setInterval(checkStale, 1000);

function num(id, d) {
    const v = parseFloat($(id).value);
    return isFinite(v) ? v : d;
}

// Show only the fields that the current choice uses (interfaces.md, Section 9.1, item 2).
function showFields(attr, value) {
    document.querySelectorAll(`[data-${attr}]`).forEach(el => { el.hidden = !el.dataset[attr].split(" ").includes(value); });
}

function esc(t) {
    return String(t).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
}

// What an engine or gateway reply about a block is: "error" (refused), "warning" (taken with a reservation, or a
// source that ended), or null (a plain confirmation, not shown).

function replyKind(text) {
    const t = text || "";
    if (!t) return null;
    // "not made": the gateway's "in use by the sweep on the Sweeps page; the change was not made" (generator.cpp)
    if (/refused|out of range|no engine|not a number|not made|using the output|using output|failed|no output|full|no such/i.test(t))
        return "error";
    if (/level limit|bursts kept|continuously|ended|not play/i.test(t)) return "warning";
    return null;
}

// A reply stored in the state, when it answers this page's own request or the gateway made it on its own (replies.js;
// interfaces.md, Section 8.3), or "": a reply to another page's request, or to one made before this page connected, is
// not shown here.
const own = (m, path, text) => (text && m && ScmReplies.mine(m, path) ? text : "");
// The path of a row's reply in the state: the tone generator's, a source's or tone 2 to 4's.
const replyPath = i => i === 0 ? "tone.message" : i <= SOURCES ? `sources.${i - 1}.message` : `tones.${xk(i) - 1}.message`;
// The reply to Reset counters (generator.cpp, counters_message): the engine's refusal ("output counters: …") only; the
// plain "output counters reset at hh:mm:ss" is not shown (ui_audit.md, MAIN-8).
const countersRefusal = t => (/^(input|output|input and output) counters: /.test(t || "") ? t : "");

function cell(v, digits) {
    return v === null || v === undefined ? "-" : fixedText(Number(v), digits);
}

function hz(f) {
    return Engineering.frequency(Number(f));
}

function db(v) {
    return fixedText(Number(v), 1);
}

// ---- physical units (interfaces.md, Section 22.6) ------------------------------------------------------------------
// The gateway takes and gives levels in dBFS and values in FS, and every message this page sends stays so. With volts
// chosen in Units (units.js), what the page shows of an output converts with that output's factor K_out in V/FS
// (framework_plan.md, Eqs. 75 and 76). A level L in dBFS is a sine's peak, or for the noises an rms referred to a
// full-scale sine; either way L + 20 log10(K/sqrt 2) is its rms in dBV at the connector, 2.2185 dB more in dBu
// (CalUnits.offset), and 10^(dBV/20) its V rms. A value in FS, a DC value or a sample, is K times it in V
// (CalUnits.factor). A level typed in dBV or dBu goes back as CalUnits.dbfsFromLevel computes it, level minus offset,
// one typed in V with a = sqrt 2 V/K_out (Eq. 77). A block plays on the outputs of its mask and converts with the first
// of them; an output without K stays in dBFS and FS, and the bubble beside Units says so.
// What the page writes in V, as text or on the time plot, takes an SI prefix that puts the number in [1, 1000)
// (units.js, CalUnits.prefix): 3.5 mV, not 0.0035 V. The fields where a level or a value is typed in V stay in plain
// V, so that what is typed means what it says, and levels in dB and values in FS take no prefix.

const outputsOf = mask => { const o = []; for (let j = 0; j < 32; j++) if (mask >> j & 1) o.push(j); return o; };

// The kinds whose level is the peak of a wave that is not a sine: the square, triangle and sawtooth, the sequence, the
// arbitrary waveform, and the multitone, whose level is the peak of its tones' sum (Section 123). In volts their level
// field gives the dBV or dBu of a sine of that peak, and the field beside it their peak, K a, with their rms (peakRms)
// shown beside it; for the others (a tone, the sweep, the noises) it gives their rms, K a / sqrt 2. A square or
// pulse (isPulse) shows its peak to peak, 2 K a, instead (the user's decision): the engine's pulse of duty d runs
// from -2ad to 2a(1 - d), so K a is half its peak to peak and its true peak depends on the duty.
const PEAK_KINDS = ["wave", "mls", "table", "multitone"];
const isPulse = (kind, shape) => kind === "wave" && Number(shape) === 0;

// How a block's levels show: in the units of the first output it plays on (u.ch), with u.off the dB added to a level in
// dBFS and u.k the factor for a value in FS; an output without a factor leaves them in dBFS and FS, which the bubble
// beside Units explains. u.note is the one thing said where the levels are: a warning naming the other outputs of the
// block whose factor differs from the first output's by more than 0.01 dB, or that have none, as the level shown does
// not hold for them.
function blockUnits(mask) {
    const outs = outputsOf(mask), ch = outs.length ? outs[0] : 0, sys = CalUnits.system();
    const off = CalUnits.offset(ch, "output", sys), k = CalUnits.factor(ch, "output", sys);
    const u = {ch, sys, volts: sys !== "fs" && off != null && k != null, off: off ?? 0, k: k ?? 1,
               unit: CalUnits.levelUnit(ch, "output", sys), others: [], note: ""};
    if (!u.volts) return u;
    for (const j of outs.slice(1)) {
        const o = CalUnits.offset(j, "output", sys);
        if (o == null) u.others.push(`output ${j + 1} has no factor`);
        else if (Math.abs(o - u.off) > 0.01)
            u.others.push(`output ${j + 1} plays ${fixedText(Math.abs(o - u.off), 2)} dB ` +
                          (o > u.off ? "higher" : "lower"));
    }
    u.note = u.others.join(", ");
    return u;
}

// A voltage with its SI prefix (units.js) and four significant figures, for the diagram, the status lines and the
// preview's summary: 3.5 mV, 141.4 mV, 2 V.
function voltText(v) {
    const p = CalUnits.withPrefix(v, "V");
    return `${Number(p.value.toPrecision(4))} ${p.unit}`;
}

// The rms of a wave whose level is a peak, as a fraction of that peak a = 10^(L/20) FS, for the waveform the engine
// defines (engine/src/generator.cpp, generator.h); null for a kind whose level is no such peak, or for settings the
// engine refuses (gen_add_wave takes a duty strictly between 0 and 1 and shapes 0 to 2). It is the rms of the ideal
// wave:
//   square or pulse of duty d (wave_value, WAVE_SQUARE): 2a (1 - d) for the fraction d of the cycle and -2a d for the
//     rest, so zero mean and a peak to peak of 2a. Its mean square is 4a^2 [d (1 - d)^2 + (1 - d) d^2]
//     = 4a^2 d (1 - d), so rms = 2a sqrt(d (1 - d)): a at a duty of 50 %, 0.6 a at 10 % or 90 %.
//   triangle of symmetry d (WAVE_TRIANGLE): a straight line from -a to a over the fraction d of the cycle and back over
//     the rest. A straight line between -a and a has the mean square a^2 / 3 whatever its duration, so rms = a / sqrt 3
//     for every symmetry d.
//   sawtooth (WAVE_SAWTOOTH): a (2 phi - 1) over the cycle's phase phi, the same straight line, rms = a / sqrt 3.
//   maximum-length sequence (gen_add_mls): every sample is +a or -a, so rms = a (its small mean, a / (2^m - 1), is
//     part of it).
// The engine band-limits the square, triangle and sawtooth with the kernel h of generator.cpp (flat to 0.40 fs, -6 dB
// at 0.45 fs, -140 dB from 0.50 fs): what it plays is the ideal wave filtered by h, and the rms loses the harmonics h
// takes out. Harmonic k of amplitude c_k comes out as c_k H(k f / fs), H the kernel's transfer function, and the
// mean square is the sum of c_k^2 H^2 / 2, against the ideal one above. With c_k = (4a / (pi k)) |sin(pi k d)| for the
// square, 2a |sin(pi k d)| / (pi^2 k^2 d (1 - d)) for the triangle and 2a / (pi k) for the sawtooth, at fs = 48 kHz
// the played rms is lower than the ideal by
//   square, duty 50 %: 0.95 % at 1 kHz, 10.0 % at 10 kHz;   duty 10 %: 2.8 % and 36 %;
//   sawtooth: 1.4 % at 1 kHz, 12.9 % at 10 kHz;
//   triangle, symmetry 50 %: below 0.01 % at 1 kHz, 0.73 % at 10 kHz;   symmetry 5 %: 0.02 % and 8.9 %.
// While many harmonics pass (N = 0.45 fs / f of them), the square loses about the fraction 1 / (pi^2 N d (1 - d)) of
// its power and the sawtooth 6 / (pi^2 N), half that in rms. The sequence is played sample by sample, not filtered,
// so its rms is a exactly. The bubble beside the dialog's rms says this in short.
function peakRms(kind, shape, duty, rec) {
    if (kind === "mls") return 1;
    if (kind === "multitone") return rec ? mtRmsPerPeak(rec.tones) : null;  // the sum's rms per unit of its peak
    // a table: the engine plays its prepared samples times a, so its rms per unit of a is the prepared table's rms,
    // its rms over its peak with Normalise peak ticked and its own rms as loaded without (plan Section 83.4)
    if (kind === "table") return rec && rec.table_rms > 0 ? rec.table_rms : null;
    const sh = Number(shape);
    if (kind !== "wave" || !(duty > 0 && duty < 1) || ![0, 1, 2].includes(sh)) return null;
    return sh === 0 ? 2 * Math.sqrt(duty * (1 - duty)) : 1 / Math.sqrt(3);
}

// A table's peak per unit of its level a: the prepared table's peak, 1 with Normalise peak ticked; 1 for other kinds.
function tablePeak(kind, rec) { return kind === "table" && rec && rec.table_peak > 0 ? rec.table_peak : 1; }

// A level in dBFS in the block's units: dBFS, or dBV or dBu with the volts beside it; for a wave or the sequence the
// peak and the rms (peakRms), from the record's shape and duty (rec.sub, rec.duty), as "200 mV peak, 115.5 mV rms",
// for a square or pulse the peak to peak, "400 mV p-p, 200 mV rms".
function levelText(dbfs, kind, u, rec) {
    if (!u.volts) return `${db(dbfs)} dBFS`;
    const peak = PEAK_KINDS.includes(kind), v = u.k * 10 ** (dbfs / 20) / (peak ? 1 : Math.SQRT2);
    if (!peak) return `${db(dbfs + u.off)} ${u.unit}, ${voltText(v)} rms`;
    const sub = rec ? rec.sub : 0, r = peakRms(kind, sub, rec ? rec.duty : 0.5, rec);
    const head = isPulse(kind, sub) ? `${voltText(2 * v)} p-p` : `${voltText(v * tablePeak(kind, rec))} peak`;
    return `${db(dbfs + u.off)} ${u.unit}, ${head}` + (r === null ? "" : `, ${voltText(v * r)} rms`);
}

// The fields in physical units. A conversion c maps a value in the gateway's units (dBFS or FS) to the field's with
// c.show and back with c.back, writes a shown value with c.text, and gives the field's limits in its own units: the
// full-scale limits converted and rounded outwards to the resolution of c.text, so that a value the page writes, full
// scale included, never falls outside them. c.key tells conversions apart. A value typed at such a rounded limit
// would lie up to half a step beyond full scale; c.back puts it back on full scale.
const dec2 = v => String(Number(v.toFixed(2)));  // dB in volts: to 0.01 dB
const sig4 = v => String(Number(v.toPrecision(4)));  // volts: four significant figures
function ceilSig4(v) {
    const s = 10 ** (3 - Math.floor(Math.log10(v)));
    return Math.ceil(v * s - 1e-6) / s;
}
const clampTo = (fs, within, lo, hi) => !within ? fs : Math.min(hi, Math.max(lo, fs));

// A level field: dBFS, or the dBV or dBu of Eq. (76) at the connector of the block's first output. A typed level goes
// back as CalUnits.dbfsFromLevel does, level minus offset, but with the offset the field was shown in (u.off), not the
// one in force when it is read: a value typed before a new calibration arrived keeps the level it was typed as.
function levelConv(u) {
    if (!u.volts) return {key: "dBFS", show: L => L, back: v => v, text: String, min: "", max: "0", step: "any"};
    const max = Math.ceil((0 + u.off) * 100 - 1e-6) / 100;
    return {key: `${u.unit}:${u.ch}:${u.off}`, show: L => L + u.off, text: dec2, min: "", max: String(max), step: "any",
            back: v => clampTo(v - u.off, v <= max, -Infinity, 0)};
}

// The level in volts beside it: the V rms of a sine or noise, K a / sqrt 2, the peak K a of a wave or sequence (Eq.
// 75), or the peak to peak 2 K a of a square or pulse; a typed value goes back as a = sqrt 2 V/K (Eq. 77), a = V/K for
// a peak, a = V/(2 K) for a peak to peak.
// peak: a table's peak per unit of its level (tablePeak), 1 for the other kinds.
function voltsConv(u, kind, shape, peak = 1) {
    const scale = (isPulse(kind, shape) ? 2 * u.k : PEAK_KINDS.includes(kind) ? u.k : u.k / Math.SQRT2) * peak;  // V at 0 dBFS
    const max = ceilSig4(scale);
    return {key: `V:${scale}`, show: L => scale * 10 ** (L / 20), text: sig4, min: "0", max: String(max), step: "any",
            back: v => v > 0 ? clampTo(20 * Math.log10(v / scale), v <= max, -Infinity, 0) : NaN};
}

// A value in FS, the DC source's value or the trigger level: FS, or K times it in V.
function valueConv(u) {
    if (!u.volts) return {key: "FS", show: x => x, back: v => v, text: String, min: "-1", max: "1", step: "0.01"};
    const max = ceilSig4(u.k);
    return {key: `V:${u.k}`, show: x => x * u.k, text: sig4, min: String(-max), max: String(max), step: "any",
            back: v => clampTo(v / u.k, Math.abs(v) <= max, -1, 1)};
}

// What each such field was last written with, so that a field whose text is still what the page wrote gives back the
// exact value it was written from (an unchanged level is sent unchanged, not rounded through its units), and a value
// the user typed converts back with the conversion in force when it was shown.
const unitFields = new Map();  // id -> {text, value, conv}

function setLimits(id, c) {
    const el = $(id);
    if (el.min !== c.min) el.min = c.min;
    if (el.max !== c.max) el.max = c.max;
    if (el.step !== c.step) el.step = c.step;
}

function writeField(id, value, c) {
    const el = $(id), text = c.text(c.show(value));
    setLimits(id, c);
    if (el.value !== text) el.value = text;
    unitFields.set(id, {text, value, conv: c});
}

// The field's value in the gateway's units, or d when it holds no usable number.
function readField(id, d) {
    const el = $(id), w = unitFields.get(id);
    if (w && el.value === w.text) return w.value;
    const v = parseFloat(el.value);
    if (!isFinite(v)) return d;
    const r = w ? w.conv.back(v) : v;
    return isFinite(r) ? r : d;
}

// As follow() below for a field in physical units: written from the gateway's value unless the user has it in hand. A
// value the user has typed and not yet sent keeps its quantity when the units, the calibration or the block's outputs
// change, and is shown again in the new units at once.
function followField(id, value, c) {
    const el = $(id), w = unitFields.get(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) {
        if (w && w.conv.key !== c.key) {
            const v = readField(id, NaN);
            if (isFinite(v)) writeField(id, v, c); else setLimits(id, c);
        }
        return;
    }
    writeField(id, value, c);
}

// A level typed in volts: written into its level field as well, so that the two agree and the message, which reads
// the level field, sends it. False, with the field named in the dialog's message line, when it is no level.
function levelFromVolts(vId, lId, msgId) {
    const fs = readField(vId, NaN);
    if (!isFinite(fs)) return fieldNote(msgId, [$(vId + "-lab").textContent]);
    writeField(lId, fs, unitFields.get(lId).conv);
    writeField(vId, fs, unitFields.get(vId).conv);
    return fieldNote(msgId, []);
}

// A level typed in dBFS, dBV or dBu: shown in volts as well while that field is shown.
function voltsFromLevel(lId, vId) {
    const fs = readField(lId, NaN), w = unitFields.get(vId);
    if (isFinite(fs) && w && !$(vId).hidden) writeField(vId, fs, w.conv);
}

// A dialog's units: the explanation in the bubble of the icon beside its title (`${p}-units`), shown while volts are
// chosen, and under the fields, visible, only the warning of outputs whose factors differ (`${p}-units-warn`). what is
// "source" or "tone"; extra adds what holds for the dialog's fields.
function unitInfo(p, u, what, extra) {
    let t = "";
    if (u.volts) {
        t = `Levels at the connector of output ${u.ch + 1}, the first this ${what} plays on (the lowest ticked at ` +
            `its crossings), with its factor K = ${Number(u.k.toPrecision(5))} V/FS from the calibration in force, ` +
            `the volts there for a sample of 1 FS. ${extra} What is sent to the gateway stays in dBFS and FS.`;
    } else if (u.sys !== "fs") {
        t = `Output ${u.ch + 1}, the first this ${what} plays on, has no calibration factor, no K in V/FS in the ` +
            "calibration in force: its levels stay in dBFS and its values in FS.";
    }
    setText($(`${p}-units`), t);
    put($(`${p}-units-i`), "hidden", !t);
    const w = $(`${p}-units-warn`);
    const warn = u.others.length ? u.others.map(s => s[0].toUpperCase() + s.slice(1)).join("; ") + "." : "";
    setText(w, warn);
    put(w, "hidden", !warn);
}

// ---- the block diagram ---------------------------------------------------------------------------------------------

let X0 = 0;  // the blocks' left edge: right of the input buses, 0 without them
let FX = G.bw + G.fgap;  // the filter boxes' left edge
let MX = FX + G.fw + G.fgap;  // the modulation boxes' left edge
const rowY = i => geo.y.get(i);  // top of the block of slot i
const midY = i => rowY(i) + G.bh / 2;
const busX = j => MX + G.mw + G.gap + j * G.bus + 12;

// The rows' places from the list shown: one below the other, the Add button's row above the excitation's; the blocks
// move right to leave room for the inputs' labelled lines when inputs' rows are shown.
function geometry(C, list) {
    const y = new Map();
    const nIn = list.filter(i => inputOf(i) >= 0).length;
    X0 = nIn ? G.inLeft : 0;
    FX = X0 + G.bw + G.fgap;
    MX = FX + G.fw + G.fgap;
    let top = G.head;
    for (const i of list) {
        if (i === FRA_ROW) top += G.addH;
        y.set(i, top);
        top += G.row;
    }
    const firstBus = C > 0 ? busX(0) : MX + G.mw + G.gap + 12;
    const lastBus = C > 0 ? busX(C - 1) : firstBus;
    const sumRight = lastBus + 16;  // the sum strip's right edge; it spans the buses and widens to the left if its
    const sumMinW = lastBus - firstBus + 32;  // count needs room
    const W = sumRight + G.right;
    const yLast = y.get(FRA_ROW) + G.bh / 2;  // the buses end at the lowest row's wire
    return {y, addY: y.get(FRA_ROW) - G.addH, sumRight, sumMinW, ySum: G.sumTop, yLast, W,
            H: y.get(FRA_ROW) + G.bh + 4, lastBus};
}

function el(tag, cls, parent) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (parent) parent.append(e);
    return e;
}

function svgEl(tag, attrs, parent) {
    const e = document.createElementNS(SVG_NS, tag);
    for (const k of Object.keys(attrs)) e.setAttribute(k, String(attrs[k]));
    if (parent) parent.append(e);
    return e;
}

function place(e, x, y, w, h) {
    e.style.left = x + "px"; e.style.top = y + "px"; e.style.width = w + "px"; e.style.height = h + "px";
}

// One name for the tone on every page (usability review 6.2): the tone generator, the engine's tone 0, shown as tone 1
// where a number is asked for; tones 2 to 4 are the engine's tones 1 to 3 (Section 8.5).
const xk = i => i - SOURCES;  // the engine's tone number (1 to 3) of a row of tones 2 to 4
const isXtone = i => i > SOURCES && i < FRA_ROW;
const xtone = k => (state && state.tones && state.tones[k - 1]) ||
    {on: false, freq_hz: 1000 * (k + 1), dbfs: -20, channels: 3, applied_dbfs: null, message: ""};
// The excitation as a row: its outputs are the measurement's (state.fra_out), and it plays while the measurement runs.
const fraRecord = () => ({channels: state && state.fra_out ? state.fra_out.outputs : 1,
                          on: !!(state && state.fra_out && state.fra_out.playing)});
// The row a sweep of the Sweeps page holds while it runs (interfaces.md, Sections 8.1 and 26.3): the tone generator
// for one tone, for two tones the first of Source 1 to 6 that was free; null when no sweep runs. That row is shown as
// "Sweep stimulus" with the sweep's outputs until the sweep ends and the slot's own settings come back.
const sweepRow = () => state && state.sweep && state.sweep.running && state.sweep.slot ? rowOf(state.sweep.slot) : null;
const heldBySweep = i => i !== null && i === sweepRow();
const sweepRecord = () => ({channels: state.sweep.outputs || 0, on: true});
const rowsKey = list => list.join(",") + "|" + sweepRow();  // a row the sweep takes or gives back is built again
const rowName = i => heldBySweep(i) ? "Sweep stimulus" : inputOf(i) >= 0 ? `Input ${inputOf(i) + 1}` :
    i === 0 ? "Tone generator" : i <= SOURCES ? `Source ${i}` : i === FRA_ROW ? "FRA stimulus" : `Tone ${xk(i) + 1}`;
const record = i => heldBySweep(i) ? sweepRecord() : i === 0 ? state.tone : i <= SOURCES ? state.sources[i - 1] :
    i === FRA_ROW ? fraRecord() : xtone(xk(i));
const plays = i => heldBySweep(i) || (i === 0 ? !!state.tone.on :
    i <= SOURCES ? !!(state.sources[i - 1].on || state.sources[i - 1].playing) : !!record(i).on);
// The names the gateway uses for the signals that share the excitation's outputs ("tone 1", "source 3"), per row.
const sharedName = i => i === 0 ? "tone 1" : i <= SOURCES ? `source ${i}` : isXtone(i) ? `tone ${xk(i) + 1}` : null;
// The gateway's names of the slots (Section 25.1): tone0 to tone3, source0 to source7, fra.
const slotOf = i => i === 0 ? "tone0" : i <= SOURCES ? `source${i - 1}` : i === FRA_ROW ? "fra" : `tone${xk(i)}`;
function rowOf(slot) {
    const m = /^(tone|source)(\d)$/.exec(slot || "");
    if (slot === "fra") return FRA_ROW;
    if (!m) return null;
    const k = Number(m[2]);
    return m[1] === "source" ? (k < SOURCES ? k + 1 : null) : k === 0 ? 0 : k <= XTONES ? SOURCES + k : null;
}

// The rows to show, from the gateway: first the inputs' rows of the channels the input stream has (and any input's
// row that plays, so that nothing plays unseen), then the tone generator, the others in the gateway's order and the
// excitation. A gateway without rows in its state shows the tone generator, whatever plays and the excitation.
function shownRows(m) {
    const g = m && m.generator;
    inputSlots = g && Array.isArray(g.inputs) ? g.inputs.map(rowOf) : [];
    if (g && Array.isArray(g.rows)) {
        const list = g.rows.map(rowOf).filter(i => i !== null);
        const nIn = m.input ? m.input.channels : 0;
        const ins = inputSlots.filter((i, c) => i !== null && list.includes(i) && (c < nIn || plays(i)));
        const rest = list.filter(i => i !== 0 && i !== FRA_ROW && inputOf(i) < 0);
        const held = sweepRow();  // the sweep's row is shown while the sweep runs, also when it was not added
        if (held !== null && held !== 0 && inputOf(held) < 0 && !rest.includes(held)) rest.push(held);
        return [...ins, 0, ...rest, FRA_ROW];
    }
    const out = [0];
    for (let i = 1; i < FRA_ROW; i++) if (plays(i)) out.push(i);
    return out.concat([FRA_ROW]);
}
const allMask = () => built > 0 ? (1 << built) - 1 : 0;
// The outputs a block plays on, within the outputs there are: a mask of 0 is no output, a row that only modulates
// another (interfaces.md, Section 5; framework_plan.md, Section 119), and a mask with bits above the outputs, as
// 0xFFFFFFFF, every output.
const maskOf = r => (r.channels || 0) & allMask();
const unitsOf = r => blockUnits(maskOf(r));

// The blocks' width from their heads (ui_audit.md, GEN-5), as the page's fonts draw them: the widest name with its On
// box (its scrollWidth, which a name cut with an ellipsis still reports in full; the name does not grow, style.css, so
// that this is its own width and not the head's free space), the gap and the buttons beside it,
// within the block's border and padding (bw less the head's clientWidth), one pixel more for rounding, and held
// between G.bwMin and G.bwMax. A name wider than that is cut with an ellipsis before its buttons (style.css), so that
// no button is ever cut. Null where nothing can be measured (no layout yet).
function headWidth() {
    let need = 0;
    for (const i of shown) {
        const r = rows[i];
        if (!r) continue;
        const name = r.lab.scrollWidth, buttons = r.btns.offsetWidth, inner = r.head.clientWidth;
        if (!(name > 0) || !(buttons > 0) || !(inner > 0)) return null;
        const gap = parseFloat(typeof getComputedStyle === "function" ? getComputedStyle(r.head).columnGap : NaN);
        need = Math.max(need, G.bw - inner + name + (isFinite(gap) ? gap : 8) + buttons);
    }
    return need > 0 ? Math.min(G.bwMax, Math.max(G.bwMin, Math.ceil(need) + 1)) : null;
}

// A font that arrives after the diagram was built (a fallback or a web font loading late) can change the heads'
// widths: the blocks are measured again and the diagram rebuilt only if their width changed.
function refitBlocks() {
    const w = headWidth();
    if (w === null || w === G.bw) return;
    G.bw = w;
    if (state) {
        builtRows = "";  // showDiagram rebuilds and fills the rows again
        showDiagram(state);
    } else buildDiagram(built, shown, false);
}
if (typeof document.fonts === "object" && document.fonts) {
    if (document.fonts.ready && typeof document.fonts.ready.then === "function") document.fonts.ready.then(refitBlocks);
    if (typeof document.fonts.addEventListener === "function") document.fonts.addEventListener("loadingdone", refitBlocks);
}

// The diagram for C outputs and the rows of list. Each build measures the rows' heads once (headWidth) and, if the
// blocks' width differs from the one it was built with, builds once more with the new width (refit false).
function buildDiagram(C, list, refit = true) {
    built = C;
    shown = list;
    builtRows = rowsKey(list);
    geo = geometry(C, list);
    wireSig = "";  // a new svg below: its wires are drawn afresh (drawWires)
    const d = $("diagram");
    d.textContent = "";
    d.style.width = geo.W + "px";
    d.style.height = geo.H + "px";
    // The diagram's panel takes the page's width (framework_plan.md, Section 100.11): the diagram keeps its own size
    // and the panel scrolls it when the panel is narrower or lower; the lines under the diagram are cut with an
    // ellipsis at the panel's width (GEN-1).
    svg = svgEl("svg", {width: geo.W, height: geo.H, "aria-hidden": "true"}, d);
    rows = [];
    for (const i of list) {
        const b = el("div", "block", d);
        place(b, X0, rowY(i), G.bw, G.bh);
        const head = el("div", "block-head", b);
        const lab = el("label", "block-name", head);
        const on = el("input", null, lab);
        on.type = "checkbox";
        const held = heldBySweep(i);
        on.title = i === FRA_ROW ? "Plays while a frequency-response measurement runs (FRA page)" :
            held ? "Plays while the sweep on the Sweeps page runs" : `${rowName(i)}: on or off`;
        on.disabled = i === FRA_ROW || held;
        lab.append(" " + rowName(i));
        lab.title = rowName(i);  // the name in full where the ellipsis cuts it
        const btns = el("span", "block-buttons", head);
        const edit = el("button", null, btns);
        edit.textContent = i === FRA_ROW ? "FRA page…" : held ? "Sweeps page…" : "Settings…";
        edit.setAttribute("aria-label", rowName(i) + " settings");
        if (held) {  // the sweep's row: a dashed border, and the slot it plays on in the block's tooltip
            b.classList.add("held");
            b.title = "The sweep on the Sweeps page plays on " + (i === 0 ? "the tone generator" : `Source ${i}`) +
                "'s slot until it ends; that row's own settings come back afterwards";
        }
        if (i !== 0 && i !== FRA_ROW && inputOf(i) < 0 && !held) {  // the tone generator, the excitation, the inputs
            // and the sweep's row stay
            const rm = el("button", "row-remove", btns);
            rm.textContent = "×";  // a removed item's "×", named in its title (ui_audit.md, SHR-18)
            rm.title = `Remove ${rowName(i)}`;
            rm.setAttribute("aria-label", rm.title);
            rm.addEventListener("click", () => removeRow(i));
        }
        // two reserved summary lines: what the row plays, and how much (sourceSummary)
        const text = [el("div", "small block-text", b), el("div", "small block-text", b)];
        on.addEventListener("change", () => toggleRow(i, on));
        edit.addEventListener("click", () => openDialog(i));
        // the slot's filter (Section 25.5), on the row's wire; a click opens the filter editor beside it
        const box = el("button", "block filter-box", d);
        box.type = "button";
        place(box, FX, rowY(i), G.fw, G.bh);
        box.setAttribute("aria-label", `${rowName(i)}: filter`);
        const fl = [el("div", "small filter-text", box), el("div", "small filter-text", box)];
        // the applied filter's magnitude, small (curvePoints), at the box's right end
        const curve = svgEl("svg", {class: "filter-curve", width: CURVE.w, height: CURVE.h,
                                    viewBox: `0 0 ${CURVE.w} ${CURVE.h}`, "aria-hidden": "true"}, box);
        const cline = svgEl("polyline", {points: ""}, curve);
        box.addEventListener("click", () => GenFilter.open(slotOf(i), rowName(i), box));
        // the row's modulation (interfaces.md, Section 42.3) after its filter, on the row's wire; a click opens the
        // modulation's dialog beside it. The FRA excitation is never modulated.
        let mbox = null, ml = null;
        if (i !== FRA_ROW) {
            mbox = el("button", "block mod-box", d);
            mbox.type = "button";
            place(mbox, MX, rowY(i), G.mw, G.bh);
            mbox.setAttribute("aria-label", `${rowName(i)}: modulation`);
            ml = [el("div", "small mod-text", mbox), el("div", "small mod-text", mbox)];
            mbox.addEventListener("click", () => GenMod.open(slotOf(i), rowName(i), mbox));
        }
        const junctions = [];
        for (let j = 0; j < C; j++) {
            const cb = el("input", "junction", d);
            cb.type = "checkbox";
            cb.style.left = busX(j) + "px";
            cb.style.top = midY(i) + "px";
            cb.title = `${rowName(i)} to output ${j + 1}`;
            cb.disabled = held;  // the sweep's outputs are set on the Sweeps page
            cb.setAttribute("aria-label", cb.title);
            cb.addEventListener("change", () => route(i, j, cb));
            junctions.push(cb);
        }
        rows[i] = {block: b, head, on, lab, btns, text, junctions, box, fl, curve, cline, curveF: null, mbox, ml};
    }
    for (let j = 0; j < C; j++) {  // each output's symbol at the top of its bus
        const s = el("span", "small bus-label io-symbol", d);
        el("span", "io-glyph", s).textContent = SPEAKER;
        s.append(String(j + 1));
        s.title = `Output ${j + 1}`;
        s.setAttribute("aria-label", s.title);
        s.style.left = busX(j) + "px";
        s.style.top = "0px";
    }
    for (const i of list) {  // each input's symbol at the left end of its line, level with its row
        const c = inputOf(i);
        if (c < 0) continue;
        const s = el("span", "small in-label io-symbol", d);
        el("span", "io-glyph", s).textContent = MICROPHONE;
        s.append(String(c + 1));
        s.title = `Input ${c + 1}`;
        s.setAttribute("aria-label", s.title);
        s.style.left = "2px";
        s.style.top = (midY(i) - 9) + "px";
    }
    // the Add button and the icon that gives the reason when it is disabled, kept in the page's markup so that
    // header.js gives the icon its behaviour, placed in the row above the excitation's
    d.append(ROW_ADD);
    ROW_ADD.style.left = X0 + "px";
    ROW_ADD.style.top = geo.addY + "px";
    // the sum strip across the buses: a sigma for the sum and the limiter's clipped transfer characteristic, drawn in
    // the error colour while the output clips (outputClipping) and greyed without an output stream; no count is shown
    const sum = el("div", "block sum-block", d);
    sum.style.top = geo.ySum + "px";
    sum.style.height = G.sumH + "px";
    sum.style.right = (geo.W - geo.sumRight) + "px";
    sum.style.minWidth = geo.sumMinW + "px";
    sum.setAttribute("aria-label", "Sum and level limit");
    const sigma = el("span", "sum-sign", sum);
    sigma.textContent = "\u03A3";
    sigma.title = "Sum of the rows routed to each output";
    const lim = svgEl("svg", {class: "lim-sign", width: 16, height: 12, viewBox: "0 0 16 12"}, sum);
    limTitle = svgEl("title", {}, lim);
    limTitle.textContent = "Level limit on each output";
    svgEl("polyline", {points: "1,10 5,10 11,2 15,2"}, lim);  // flat, linear, flat: the clipped characteristic
    sumBox = sum;
    limSign = lim;
    // the output device's name, its format and its volume, left of the sum strip with room for it to widen by
    // G.sumGrow: three lines of 16 px in the strip's G.sumTop + G.sumH = 54 px (plan Section 105.1)
    const out = el("div", "out-device", d);
    place(out, 0, 0, Math.max(geo.sumRight - geo.sumMinW - G.sumGrow - 12, 0), G.sumTop + G.sumH);
    outLines = [0, 1, 2].map(() => el("div", "small block-text", out));
    if (refit) {
        const w = headWidth();
        if (w !== null && w !== G.bw) {
            G.bw = w;
            buildDiagram(C, list, false);
        }
    }
}

function line(x1, y1, x2, y2, live) {
    svgEl("line", {x1, y1, x2, y2, class: live ? "wire live" : "wire"}, svg);
}

// Idle wires in the frame colour; the path of every block that plays in the accent colour, drawn over them. The wires
// follow from the outputs, the rows and their places, the inputs' rows, and which rows play on which outputs (wireSig):
// they are drawn again only when that changed, not at every state message, and afresh after each build of the diagram,
// which makes a new svg.
let wireSig = "";
function drawWires() {
    const sig = `${built} ${X0} ${G.bw} ${inputSlots.join(",")} ` +
        shown.map(i => `${i}:${plays(i) ? "p" + (built > 0 ? maskOf(record(i)) : "") : "-"}`).join(" ");
    if (sig === wireSig) return;
    wireSig = sig;
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    const C = built, live = [];
    const busLow = Array(C).fill(null);  // the lowest playing row on each bus
    for (const i of shown) {  // each row's wire runs through its filter box to the last bus
        const y = midY(i) + 0.5, c = inputOf(i);
        if (c >= 0) {  // an input's line runs from its label straight into its row's block
            line(G.inLine, y, X0, y, false);
            if (plays(i)) live.push([G.inLine, midY(i), X0, midY(i)]);
        }
        line(X0 + G.bw, y, C > 0 ? geo.lastBus : FX, y, false);
        if (!plays(i) || C === 0) continue;
        const mask = maskOf(record(i));
        let last = -1;
        for (let j = 0; j < C; j++) if (mask >> j & 1) { last = j; busLow[j] = i; }
        // a row on with no output plays up to its modulation box's right edge, where another row can take it
        live.push([X0 + G.bw, midY(i), last >= 0 ? busX(last) : MX + G.mw, midY(i)]);
    }
    for (let j = 0; j < C; j++) {
        const x = busX(j) + 0.5;
        line(x, G.symH, x, geo.ySum, false);
        line(x, geo.ySum + G.sumH, x, geo.yLast, false);
        if (busLow[j] !== null) {
            live.push([busX(j), midY(busLow[j]), busX(j), geo.ySum + G.sumH]);
            live.push([busX(j), geo.ySum, busX(j), G.symH]);
        }
    }
    for (const [x1, y1, x2, y2] of live) line(x1, y1, x2, y2, true);
}

const WAVES = ["Square", "Triangle", "Sawtooth"];
// The windows by the names of the lists (ui_audit.md, MAIN-19).
const WINDOW_NAMES = {rect: "rectangular", hann: "Hann", blackmanharris: "Blackman-Harris, 4 terms",
                      flattop: "flat top", blackmanharris7: "Blackman-Harris, 7 terms"};

// A block's two lines in the diagram (ui_audit.md, GEN-4), [what, how much]: what it plays (the kind, shape,
// frequency or range), and how much (its level in the units of its first output, Section 22.6, with the volts, the
// phase and the bursts). The warning of outputs whose factors differ (u.note) goes to the warnings line under the
// diagram. An input's row (inRow) says only whether its input is filtered or raw: the diagram shows which input feeds
// it.
function sourceSummary(s, u = unitsOf(s), inRow = false) {
    // the level the engine applied, else the one asked for; a multitone's, the peak of its tones' sum (Section 123),
    // from its tones where the engine gave none
    const dbfs = s.applied_db !== null && s.applied_db !== undefined ? s.applied_db :
        s.kind === "multitone" ? mtPeakDb(s.tones) : s.level_db;
    const lvl = levelText(dbfs, s.kind, u, s);
    let what, much = lvl;
    switch (s.kind) {
    case "wave": what = `${WAVES[s.sub] || WAVES[0]}, ${hz(s.freq)}`; much = lvl + phaseText(s.phase_deg); break;
    case "white": what = "White noise"; break;
    case "pink": what = "Pink noise"; break;
    case "periodic": {
        const colour = s.sub === 2 ? "speech-spectrum (IEC 60268-16)" : s.sub === 1 ? "pink" : "white";
        what = `Periodic ${colour} noise, ${hz(s.freq)} to ${hz(s.freq2)}`;
        break;
    }
    case "sweep": what = `Sweep, ${hz(s.freq)} to ${hz(s.freq2)} in ${s.length} s`; break;
    case "multitone":
        what = MT_SIGNALS[s.signal] ? `Multitone, ${MT_SIGNALS[s.signal].name}` :
            `Multitone, ${s.tones.length} tone${s.tones.length === 1 ? "" : "s"}`;
        break;
    case "mls": what = `Maximum-length sequence, order ${s.order}`; break;
    case "table": {
        const nm = s.table_name || "none loaded";
        if (!s.table_len) {
            what = "Arbitrary waveform (none loaded)";
            break;
        }
        if (Number(s.sub) === 0) {
            what = `Arb (${nm}), ${hz(s.freq)}`;
            much = lvl + phaseText(s.phase_deg);
        } else {
            what = `Arb (${nm}), ${Number(s.sub) === 2 ? "once" : "loop"}`;
        }
        break;
    }
    case "stream": {
        const ch = s.stream_channel === "mix" ? "mix" : `ch ${s.stream_channel || 1}`;
        what = s.stream_file ? `File ${s.stream_label || s.stream_file}, ${ch}` : "File playback (no file chosen)";
        much = `Gain ${Number(s.gain_db || 0).toFixed(1)} dB`;
        if (streamPlays(s))
            much += `, ${s.stream_paused ? "paused" : s.stream_state} ${clockText(s.stream_position_s)} / ` +
                    clockText(s.stream_duration_s);
        if (Number(s.stream_with) >= 0) much += `, with Source ${Number(s.stream_with) + 1}`;
        break;
    }
    case "dc": what = "DC"; much = u.volts ? voltText(s.value * u.k) : `${s.value} FS`; break;
    case "pass":
        what = inRow ? (s.sub === 1 ? "Raw" : "Filtered") :
            `Pass-through of input ${Number(s.input) + 1}, ${s.sub === 1 ? "raw" : "filtered"}`;
        much = `Gain ${Number(s.gain_db).toFixed(1)} dB`;
        break;
    case "control":
        what = s.sub === 4 ? "Controller output" : `${CQ_NAMES[s.sub] || "X"} of fast demodulator ${Number(s.demod) + 1}`;
        much = `× ${s.scale} + ${s.offset} FS`;
        break;
    default: what = s.kind; much = "";
    }
    if (s.burst_period > 0) much += `${much ? ", b" : "B"}ursts of ${s.burst_on} s every ${s.burst_period} s`;
    return [what, much];
}

// The tone's frequency: while it is locked to an FFT bin, to 0.001 Hz with the bin, since the snap moves it by at most
// half a bin (2.93 Hz at 8192 points and 48 kHz), which the four significant figures of hz() would often hide.
function toneFreq(t) {
    return (t.lock_fft_bin && t.fft_bin != null) ? `${Number(t.freq_hz).toFixed(3)} Hz (bin ${t.fft_bin})` : hz(t.freq_hz);
}

// A phase that is not 0, at output frame 0 (Section 8.6), so that two rows' relative phase can be read off.
const phaseText = deg => deg ? `, ${Number(deg).toFixed(Number.isInteger(Number(deg)) ? 0 : 1)}°` : "";

// A tone's two lines, as a source's: the sine and its frequency, then its level and phase.
function xtoneSummary(t, u = unitsOf(t)) {
    return [`Sine, ${hz(t.freq_hz)}`,
            levelText(t.applied_dbfs !== null && t.applied_dbfs !== undefined ? t.applied_dbfs : t.dbfs, "sine", u) +
            phaseText(t.phase_deg)];
}

// The excitation's lines: whether the measurement plays it (aligning or measuring); its outputs are its crossings'
// ticks, and its settings the FRA page's.
// The sweep's row (sweepRow): the stimulus at the step being measured, and how far the sweep has come.
const SWEEP_STIMULI = {tone: "Tone", smpte: "SMPTE two tones", din: "DIN two tones", aes17: "AES17 two tones",
                       ccif: "CCIF two tones"};
function sweepSummary(m) {
    const s = m.sweep, name = SWEEP_STIMULI[s.stimulus] || "Sweep";
    const at = typeof s.freq_hz === "number" && typeof s.level_dbfs === "number" ?
        `, ${hz(s.freq_hz)}, ${s.level_dbfs.toFixed(1)} dBFS` : "";
    return [name + at, s.total > 0 ? `Step ${Math.min(s.done + 1, s.total)} of ${s.total}` : "Starting"];
}

function fraSummary(m) {
    const f = m.fra_out;
    if (!f) return ["Set on the FRA page", ""];
    return [f.playing ? "Measuring" : "Idle", ""];
}

function toneSummary(t, u = unitsOf(t)) {
    return [`Sine, ${toneFreq(t)}`,
            levelText(t.applied_dbfs !== null && t.applied_dbfs !== undefined ? t.applied_dbfs : t.dbfs, "sine", u) +
            phaseText(t.phase_deg)];
}

// The rows (Section 25.5): Add takes a free tone slot, else a free source slot, and its settings open once the
// gateway shows it; a row's remove button stops it, switches its filter off and hides it; a change of kind between
// Sine and the other kinds moves the row to a free slot of the other sort, and its settings open there.
function addRow() {
    note = "";
    send({type: "generator_rows", action: "add"});
}

function removeRow(i) {
    note = "";
    send({type: "generator_rows", action: "remove", slot: slotOf(i)});
}

function convertRow(i, kind) {
    send({type: "generator_rows", action: "convert", slot: slotOf(i), kind});
}

function rowsReply(m) {
    if (m.ok && (m.action === "add" || (m.action === "convert" && m.slot !== m.from))) {
        if (m.action === "convert") for (const id of ["src-dialog", "tone-dialog"]) if ($(id).open) $(id).close();
        pendingOpen = rowOf(m.slot);
    } else if (!m.ok) {
        // a refused change of kind or removal is the row's message in the state (under the diagram and in its
        // dialog); a refused Add belongs to no row, so it goes under the diagram here
        if (m.action === "add") note = m.message ? m.message[0].toUpperCase() + m.message.slice(1) + "." : "";
        if (m.action === "convert") {  // the row stays what it was: its Kind list says so again
            const i = rowOf(m.from);
            if (i !== null && i > 0 && i <= SOURCES && state) {
                $("d-kind").value = state.sources[i - 1].kind;
                delete $("d-kind").dataset.edited;
                kindFields();
            }
            $("t-kind").value = "sine";
        }
    }
    if (state) {
        showDiagram(state);
        openPending();
    }
}

// The settings of a row just added or moved, once the gateway shows the row.
function openPending() {
    if (pendingOpen !== null && rows[pendingOpen]) {
        const i = pendingOpen;
        pendingOpen = null;
        openDialog(i);
    }
}

// The magnitude of an applied filter in its box (interfaces.md, Section 25.5), three times the limiter's symbol
// (16 x 12 px): the frequency on a log axis across the preview's span (10 Hz to 0.45 fs), the level from +12 dB at the
// top to -60 dB at the bottom, clipped. A pixel column holds the lowest and highest level of the points it covers, so
// that a notch narrower than a pixel still shows; a level the gateway sends as null (no output at all) is at the bottom.
// Every point lies within the curve's box, 1 px inside its edges, whatever the answer holds: the span is that of the
// positive finite frequencies, a frequency that is not one is left out, the columns and levels are clamped, and a level
// that is not a number counts as the bottom. The svg also clips (generator.css), so the box never grows or scrolls.
const CURVE = {w: 48, h: 36, top: 12, bottom: -60};
function curvePoints(f, mag) {
    if (!Array.isArray(f) || !Array.isArray(mag)) return "";
    const n = Math.min(f.length, mag.length), W = CURVE.w - 2, H = CURVE.h - 2;
    const ok = v => typeof v === "number" && Number.isFinite(v) && v > 0;
    const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
    let l0 = Infinity, l1 = -Infinity;
    for (let k = 0; k < n; k++) {
        if (!ok(f[k])) continue;
        const l = Math.log10(f[k]);
        l0 = Math.min(l0, l);
        l1 = Math.max(l1, l);
    }
    if (!(l1 > l0)) return "";
    const y = db => (1 + H * (CURVE.top - clamp(db, CURVE.bottom, CURVE.top)) / (CURVE.top - CURVE.bottom)).toFixed(1);
    const cols = new Map();
    for (let k = 0; k < n; k++) {
        if (!ok(f[k])) continue;
        const db = typeof mag[k] === "number" && !Number.isNaN(mag[k]) ? mag[k] : CURVE.bottom;  // +-Infinity clamped
        const c = clamp(Math.round(W * (Math.log10(f[k]) - l0) / (l1 - l0)), 0, W);
        const e = cols.get(c);
        if (e) { e.lo = Math.min(e.lo, db); e.hi = Math.max(e.hi, db); e.last = db; }
        else cols.set(c, {first: db, lo: db, hi: db, last: db});
    }
    const pts = [];
    for (const c of [...cols.keys()].sort((a, b) => a - b)) {
        const e = cols.get(c), x = 1 + c;
        for (const v of [e.first, e.hi, e.lo, e.last]) {
            const p = `${x},${y(v)}`;
            if (pts[pts.length - 1] !== p) pts.push(p);
        }
    }
    return pts.join(" ");
}

// A row's filter box: the filter's short summary and its sections, taps and delay, or "No filter" (genfilter.js), and
// at its right end the applied filter's curve; a box with an active filter keeps that room while the curve is asked
// for, and its curve is dimmed while the engine does not have the filter.
function showFilterBox(i) {
    const r = rows[i], s = slotOf(i), b = GenFilter.box(s);
    r.fl.forEach((e, k) => {
        setText(e, b.lines[k].text);
        put(e, "className", "small filter-text" + (b.lines[k].cls ? " " + b.lines[k].cls : ""));
    });
    put(r.box, "title", b.title);
    r.box.classList.toggle("has-curve", !!b.curve);
    r.curve.classList.toggle("none", !!b.dim);
    const t = b.curve ? GenFilter.thumb(s) : null;
    if ((t ? t.f : null) !== r.curveF) {
        r.curveF = t ? t.f : null;
        r.cline.setAttribute("points", t ? curvePoints(t.f, t.mag) : "");
    }
}

// A row's modulation box (genmod.js, box): its parts in a few words, or "No modulation" dimmed; both lines in the
// caution colour with a warning (the band rule's or the modulated peak's), while the setting is not in the engine,
// or while the Sweeps page's sweep borrows the row. The modulating rows are named as the page names them.
const slotName = s => { const i = rowOf(s); return i === null ? s : rowName(i); };
function showModBox(i) {
    const r = rows[i];
    if (!r.mbox) return;
    const b = GenMod.box(slotOf(i), slotName);
    r.ml.forEach((e, k) => {
        setText(e, b.lines[k].text);
        put(e, "className", "small mod-text" + (b.lines[k].cls ? " " + b.lines[k].cls : ""));
    });
    put(r.mbox, "title", b.title);
}

// What the modulation needs of the rows (genmod.js, init): the rows that can modulate (every row shown but the FRA
// excitation), the carrier of a row (a tone's frequency, a wave's or a table's played as one cycle; 0 for the others)
// and a row's peak in FS as its level gives it, before its filter (null where it has none: the noises, a control
// output): a tone's or a sequence's or a sweep's peak a = 10^(L/20); a square or pulse of duty d, 2a max(d, 1 - d); a
// triangle or sawtooth a; a table a times its peak; a multitone its crest factor times the rms of its tones' sum
// (Eq. 488). An input's row and a file play what comes in, whose level the page does not know: null.
function rowCarrier(slot) {
    const i = rowOf(slot);
    if (i === null || i === FRA_ROW || !state) return 0;
    if (i === 0 || isXtone(i)) return Number(record(i).freq_hz) || 0;
    const s = state.sources[i - 1];
    return s && (s.kind === "wave" || (s.kind === "table" && Number(s.sub) === 0)) ? Number(s.freq) || 0 : 0;
}
function rowPeak(slot) {
    const i = rowOf(slot);
    if (i === null || i === FRA_ROW || !state || heldBySweep(i)) return null;
    if (i === 0 || isXtone(i)) return 10 ** ((Number(record(i).dbfs) || 0) / 20);
    const s = state.sources[i - 1];
    if (!s) return null;
    const a = 10 ** ((Number(s.level_db) || 0) / 20);
    switch (s.kind) {
    case "wave": {
        const d = Number.isFinite(Number(s.duty)) ? Number(s.duty) : 0.5;
        return isPulse(s.kind, s.sub) ? 2 * a * Math.max(d, 1 - d) : a;
    }
    case "sine": case "sweep": case "mls": return a;
    case "table": return a * tablePeak(s.kind, s);
    case "multitone": {
        const r = mtRmsPerPeak(s.tones);
        return s.info > 0 && r !== null ? s.info * r * 10 ** (mtPeakDb(s.tones) / 20) : null;
    }
    default: return null;
    }
}

// Dialogs of rows that are no longer shown (removed or moved, here or on another page) shut.
function closeGoneDialogs() {
    if ($("src-dialog").open && editing !== null && !rows[editing + 1]) $("src-dialog").close();
    if ($("tone-dialog").open && !rows[toneIndex === 0 ? 0 : SOURCES + toneIndex]) $("tone-dialog").close();
    const gfs = typeof GenFilter === "object" && GenFilter.openSlot ? GenFilter.openSlot() : null;
    if (gfs !== null && !rows.some((r, i) => r && slotOf(i) === gfs)) GenFilter.close();
    const gms = typeof GenMod === "object" && GenMod.openSlot ? GenMod.openSlot() : null;
    if (gms !== null && !rows.some((r, i) => r && r.mbox && slotOf(i) === gms)) GenMod.close();
}

function toggleRow(i, cb) {
    if (i === FRA_ROW || heldBySweep(i)) return;  // the excitation follows the measurement, the sweep's row the sweep
    if (i === 0) send({type: "tone", on: cb.checked});
    else if (isXtone(i)) send({type: "tone", index: xk(i), on: cb.checked});
    else send({type: "source", slot: i - 1, on: cb.checked});
    note = "";
}

// A crossing's box routes a block to an output or takes it off. A tone or a source may be left with no output and stay
// on, to modulate another row (framework_plan.md, Section 119); the FRA stimulus may be left with none as well, which
// is the FRA's external mode, its Stepped sine then playing nothing and averaging the two inputs (framework_plan.md,
// Sections 176.8 to 176.10).
function route(i, j, cb) {
    if (!state || heldBySweep(i)) return;
    const next = maskOf(record(i)) ^ (1 << j);
    note = "";
    if (i === 0) send({type: "tone", channels: next});
    else if (isXtone(i)) send({type: "tone", index: xk(i), channels: next});
    else if (i === FRA_ROW) send({type: "fra_outputs", mask: next});
    else send({type: "source", slot: i - 1, channels: next});
}

// A line of the diagram that is cut with an ellipsis where it does not fit: its text, and the same text in full as its
// title.
function lineText(e, t) {
    setText(e, t);
    if (e.title !== t) e.title = t;
}

// The three lines under the diagram, from what showDiagram found and the page's own note (ui_audit.md, GEN-1). Each
// keeps its one line's height when empty (style.css), so that no message moves anything below it.
function showDiagLines() {
    lineText($("diag-playing"), diagPlaying);
    lineText($("diag-refusals"), [note, diagRequest, ...diagRefusals].filter(x => x).join(" "));
    lineText($("diag-warnings"), diagWarnings.join(" "));
}

// Messages of the rows, [row name, text] in the rows' order, as "Name: text.", the rows with the same text named
// together ("Tone generator, Source 2: output 2 has no factor."), so that the line says each thing once.
function grouped(pairs) {
    const by = new Map();
    for (const [who, text] of pairs) by.set(text, (by.get(text) || []).concat(who));
    return [...by].map(([text, who]) => `${who.join(", ")}: ${text}.`);
}

// The page's own refusal note goes at the user's next action on the page (ui_audit.md, GEN-3): a press of the pointer
// or of a key anywhere, caught before that action's own handler, so that a new refusal shows in its place.
function clearNote() {
    if (!note) return;
    note = "";
    showDiagLines();
}
document.addEventListener("pointerdown", clearNote, true);
document.addEventListener("keydown", clearNote, true);

function showDiagram(m) {
    const C = m.output ? m.output.channels : 0, list = shownRows(m);
    if (C !== built || rowsKey(list) !== builtRows) {
        buildDiagram(C, list);
        closeGoneDialogs();
    }
    // The outputs the excitation shares with signals that play (the gateway's fra_out.shared), marked only while the
    // measurement plays: the gateway lists them whatever the FRA's phase. The rows that share and the excitation's own
    // row take the caution colour; no text of the FRA's is written on this page (the user's decision: the FRA page says
    // what the response contains).
    const shared = (m.fra_out && m.fra_out.playing && m.fra_out.shared) || {};
    const sharing = new Set();
    for (const names of Object.values(shared)) for (const n of names) sharing.add(n);
    const refusals = [], warnings = [];
    for (const i of shown) {
        const r = rows[i], rc = record(i), on = plays(i);
        showFilterBox(i);
        showModBox(i);
        put(r.on, "checked", on);
        r.block.classList.toggle("playing", on);  // a toggle with its force changes nothing when the class is so
        r.lab.classList.toggle("accent-text", on);
        const lines = heldBySweep(i) ? sweepSummary(m) : i === 0 ? toneSummary(rc) :
            i <= SOURCES ? sourceSummary(rc, unitsOf(rc), inputOf(i) >= 0) : i === FRA_ROW ? fraSummary(m) :
            xtoneSummary(rc);
        // The row's messages: the engine's refusal on the refusals line; on the warnings line its reply taken with a
        // reservation (held at the level limit, ...) and, for a block on outputs whose factors differ, those outputs,
        // as its levels hold for its first output only (Section 22.6). Plain confirmations are left out, and so are
        // the replies to another page's requests (replies.js; ui_audit.md, MAIN-10).
        const warn = [];
        if (i !== FRA_ROW && !heldBySweep(i)) {  // the sweep's row has no replies of its own
            const said = own(m, replyPath(i), rc.message), kind = replyKind(said);
            if (kind === "error") refusals.push([rowName(i), said]);
            else if (kind === "warning") warn.push(said);
            const unitNote = unitsOf(rc).note;
            if (unitNote) warn.push(unitNote);
        }
        // the row's modulation's warnings (genmod.js): the band rule's and the modulated peak's
        if (r.mbox) for (const w of GenMod.warnings(slotOf(i))) warn.push(`modulation: ${w}`);
        for (const w of warn) warnings.push([rowName(i), w]);
        const caution = warn.length > 0 || sharing.has(sharedName(i)) ||
            (i === FRA_ROW && Object.keys(shared).length > 0);
        r.text.forEach((e, k) => {
            lineText(e, lines[k]);
            put(e, "className", "small block-text" + (caution ? " status-warning" : ""));
        });
        const mask = maskOf(rc);
        r.junctions.forEach((cb, j) => {
            put(cb, "checked", (mask >> j & 1) === 1);
            cb.classList.toggle("playing", on && cb.checked);
        });
    }
    if (m.output) {
        const o = m.output, on = outputClipping(o.counters.clipped_samples, Date.now());
        limSign.classList.toggle("status-error", on);
        limSign.classList.toggle("no-output", false);
        put(limTitle, "textContent", `Level limit on each output: ${on ? "clipping" : "not clipping"}`);
        put(sumBox, "title", `Sum and level limit: ${on ? "the output clips" : "the output does not clip"}; the ` +
            "level limit is set when the engine starts");
        sumBox.setAttribute("aria-label", `Sum and level limit, ${on ? "clipping" : "not clipping"}`);
        // the device's name, then its state first and its format (ui_audit.md, GEN-8), then its volume and mute where
        // the system gives them (plan Section 105.1), each with its full text as title
        const st = String(o.state || "");
        lineText(outLines[0], o.device);
        lineText(outLines[1], `${st ? st[0].toUpperCase() + st.slice(1) + " · " : ""}${o.rate} Hz, ${o.channels} ` +
                              `channels, ${o.format}, ${outModeName(o)}, buffer ${o.buffer_frames} frames`);
        lineText(outLines[2], outVolumeText(o.volume));
    } else {
        outClip.last = null;
        limSign.classList.toggle("status-error", false);
        limSign.classList.toggle("no-output", true);
        put(limTitle, "textContent", "Level limit on each output: no output stream");
        put(sumBox, "title", "No output stream");
        sumBox.setAttribute("aria-label", "Sum and level limit, no output stream");
        lineText(outLines[0], "The engine has no output stream");
        lineText(outLines[1], "");
        lineText(outLines[2], "");
    }
    drawWires();
    // Add: a free tone or source slot is left, or the reason it is not behind the icon beside the button; the inputs'
    // slots are never free, whether or not their rows are shown
    const full = shown.filter(i => i !== 0 && i !== FRA_ROW && inputOf(i) < 0).length >=
        SOURCES + XTONES - inputSlots.length;
    put($("row-add"), "disabled", full);
    put($("row-add-full-i"), "hidden", !full);
    // under the diagram: what plays; the refusals in the error colour; the warnings in the caution colour, each on a
    // line of its own (usability review 2.6: plain confirmations such as "tone set" are left out)
    // a row on with no output, as one that only modulates another, is named so
    const playing = shown.filter(plays).map(i => (maskOf(record(i)) ? rowName(i) : `${rowName(i)} (no output)`));
    diagPlaying = playing.length ? `Playing: ${playing.join(", ")}.` : "Nothing plays.";
    diagRefusals = grouped(refusals);
    diagWarnings = grouped(warnings);
    // a request of this page's that the gateway could not understand, on the refusals line (ui_audit.md, SHR-6)
    diagRequest = own(m, "request_message", m.request_message);
    showDiagLines();
    if (m.output) {
        // The folded box's summary names what the box holds, the stream's counters, and the counts above zero other than
        // the packets; the device, its format and its state are the diagram's device lines (ui_audit.md, GEN-22).
        const oc = m.output.counters || {};
        const counted = Object.keys(oc).filter(k => k !== "packets" && oc[k] > 0)
            .map(k => `${k.replace(/_/g, " ")} ${oc[k]}`);  // as the table names them
        const sum = "Output stream counters" + (counted.length ? `: ${counted.join(", ")}` : "");
        put($("out-sum"), "textContent", sum);
        put($("out-sum"), "title", sum);
        const said = countersRefusal(own(m, "counters_message", m.counters_message));
        put($("out-counters-msg"), "textContent", said);
        put($("out-counters-msg"), "title", said);
        put($("out-counters-msg"), "className", "small status-error");
    } else {
        put($("out-sum"), "textContent", "Output stream: none");
        put($("out-sum"), "title", "Output stream: none");
    }
    showCounters(m);
}

// The output stream's counters in the Output stream box, a table in a fixed layout (interfaces.md, Section 9.4;
// ui_audit.md, LAY-7): the names take the room left, each count a column of 12 characters and a character of space, a
// longer one fitted in it (fitText). The table is filled only while the box is open, and at once when it is opened
// (the box's toggle below); it is built when the counters' names change, and otherwise only the counts that changed are
// written. A table the user has selected text in is left as it is until the selection goes (usability review 7).
let outCells = null;  // {key: the counters' names, cells: the count cells, the measured rate's last}

function showCounters(m) {
    const tbl = $("out-table");
    if (!m || !m.output) {
        if (outCells) {
            tbl.textContent = "";
            outCells = null;
        }
        return;
    }
    if (!$("out-box").open || selectionIn(tbl)) return;
    const c = m.output.counters || {}, names = Object.keys(c), key = names.join(",");
    if (!outCells || outCells.key !== key) {
        tbl.textContent = "";
        const cg = el("colgroup", null, tbl);
        el("col", null, cg);
        el("col", null, cg).style.width = "13ch";
        outCells = {key, cells: []};
        for (const name of [...names.map(k => k.replace(/_/g, " ")), "measured rate (Hz)"]) {
            const tr = el("tr", null, tbl);
            el("td", null, tr).textContent = name;
            outCells.cells.push(el("td", "num", tr));
        }
    }
    names.forEach((k, r) => put(outCells.cells[r], "textContent", fitText(Number(c[k]), 0, 12)));
    put(outCells.cells[names.length], "textContent", fitText(m.output.measured_rate_hz, 2, 12));
}

// ---- the dialogs ---------------------------------------------------------------------------------------------------

const SUB_FIELD = {wave: "d-shape", sweep: "d-sweep", white: "d-dist", periodic: "d-colour", multitone: "d-phases",
                   pass: "d-ring", control: "d-cq", table: "d-tbl-play"};
const CQ_NAMES = ["X", "Y", "R", "Phase", "Controller output"];
const arbPreviewCache = new Map();  // slot -> {sig, samples}
let arbFilesLoaded = false;

function drawArbWave(samples) {
    const cv = $("d-tbl-wave");
    if (!cv || typeof cv.getContext !== "function") return;
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    const W = cv.width || 320, H = cv.height || 54;
    ctx.clearRect(0, 0, W, H);
    // the midline in the plots' frame colour, which follows the theme (framework_plan.md, Section 165.4)
    ctx.strokeStyle = (typeof getComputedStyle === "function" &&
        getComputedStyle(document.documentElement).getPropertyValue("--frame").trim()) || "#cccccc";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, H / 2);
    ctx.lineTo(W, H / 2);
    ctx.stroke();
    if (!Array.isArray(samples) || samples.length < 2) return;
    let peak = 0;
    for (const v of samples) if (Math.abs(v) > peak) peak = Math.abs(v);
    const scale = peak > 0 ? (H / 2 - 4) / Math.max(peak, 1e-12) : 0;
    ctx.strokeStyle = (typeof getComputedStyle === "function" &&
        getComputedStyle(document.documentElement).getPropertyValue("--accent-fill").trim()) || "#005a9e";
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    for (let i = 0; i < samples.length; i++) {
        const x = (i / (samples.length - 1)) * (W - 2) + 1;
        const y = H / 2 - samples[i] * scale;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
}

function showTableInfo(s) {
    const el = $("d-tbl-info");
    if (!el) return;
    if (!s || !s.table_len) {
        lineText(el, "No waveform loaded yet.");
        drawArbWave([]);
        return;
    }
    const parts = [s.table_name || "waveform", `${s.table_len} samples`];
    if (s.table_play_rate > 0) {
        const dur = s.table_len / s.table_play_rate;
        parts[1] += dur < 1 ? ` (${(dur * 1000).toFixed(2)} ms)` : ` (${dur.toFixed(3)} s)`;
    }
    if (s.table_format) parts.push(s.table_format);
    if (s.table_crest > 0) parts.push(`crest ${Number(s.table_crest).toFixed(2)}`);
    parts.push(s.table_normalize ? "normalised" : `raw peak ${Number(s.table_peak || 0).toFixed(3)} FS`);
    if (s.table_note) parts.push(s.table_note);
    lineText(el, parts.join(" · "));
    const sig = `${s.table_name}|${s.table_len}|${s.table_peak}|${s.table_note}`;
    const cached = editing !== null ? arbPreviewCache.get(editing) : null;
    if (cached && cached.sig === sig) {
        drawArbWave(cached.samples);
    } else if (editing !== null && typeof fetch === "function") {
        const slot = editing;
        fetch(`/api/generator/table/preview?slot=${slot}`).then(r => r.json()).then(d => {
            if (d && d.ok && Array.isArray(d.samples)) {
                arbPreviewCache.set(slot, {sig, samples: d.samples});
                if (editing === slot) drawArbWave(d.samples);
            }
        }).catch(() => {});
    }
}

function tableSourceFields() {
    if (!$("d-tbl-src")) return;
    showFields("tblsrc", $("d-tbl-src").value);
    if ($("d-tbl-src").value === "folder" && !arbFilesLoaded) refreshArbFiles();
    keepInside($("src-dialog"));
}

function tablePlayFields() {
    if ($("d-kind").value !== "table") return;
    const cycle = $("d-tbl-play").value === "0";
    for (const id of ["d-freq", "d-phase"]) {
        if ($(id)) $(id).hidden = !cycle;
        const lab = document.querySelector ? document.querySelector(`label[for="${id}"]`) : null;
        if (lab) lab.hidden = !cycle;
    }
}

function setArbMsg(text, cls = "") {
    if (!$("d-tbl-msg")) return;
    $("d-tbl-msg").textContent = text || "";
    $("d-tbl-msg").title = text || "";
    $("d-tbl-msg").className = "small" + (cls ? " " + cls : "");
}

function refreshArbFiles() {
    if (typeof fetch !== "function" || !$("d-tbl-folder-file")) return;
    fetch("/api/generator/files").then(r => r.json()).then(d => {
        arbFilesLoaded = true;
        const sel = $("d-tbl-folder-file"), keep = sel.value;
        sel.innerHTML = "";
        const files = (d && d.ok && Array.isArray(d.files)) ? d.files : [];
        if (!files.length) {
            const o = new Option("No WAV, recording or CSV files in data folder", "");
            o.disabled = true;
            sel.add(o);
            return;
        }
        for (const f of files) sel.add(new Option(f.label || f.name, f.name));
        if (files.some(f => f.name === keep)) sel.value = keep;
    }).catch(() => setArbMsg("Could not list data folder files.", "status-error"));
}

function applyArbReply(res) {
    if (!res || !res.ok) {
        setArbMsg((res && res.error) || "Could not load waveform.", "status-error");
        return;
    }
    if (editing !== null && Array.isArray(res.preview)) {
        const sig = `${res.name}|${res.len}|${res.peak}|${res.note || ""}`;
        arbPreviewCache.set(editing, {sig, samples: res.preview});
        drawArbWave(res.preview);
    }
    if (res.sub !== undefined && $("d-tbl-play")) {
        $("d-tbl-play").value = String(res.sub);
        delete $("d-tbl-play").dataset.edited;
        tablePlayFields();
    }
    if (res.freq !== undefined && $("d-freq")) {
        $("d-freq").value = String(res.freq);
        delete $("d-freq").dataset.edited;
    }
    if (res.level_db !== undefined) {  // a preset that plays at gain 1 (the J-tests, Section 48.3), unnormalised
        writeField("d-level", res.level_db, levelConv(dlgUnits));
        delete $("d-level").dataset.edited;
        if ($("d-tbl-norm")) $("d-tbl-norm").checked = !!res.normalize;
    }
    if (res.warning) setArbMsg(res.warning, "status-warning");
    else setArbMsg(res.note || `Loaded ${res.name} (${res.len} samples).`, "");
    keepInside($("src-dialog"));
}

async function postArbJson(payload) {
    if (typeof fetch !== "function" || editing === null) return;
    setArbMsg("Loading...", "");
    try {
        const r = await fetch("/api/generator/table", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(Object.assign({slot: editing}, payload)),
        });
        applyArbReply(await r.json());
    } catch (e) {
        setArbMsg("Request failed.", "status-error");
    }
}

async function uploadArbFile() {
    if (typeof fetch !== "function" || editing === null) return;
    const inp = $("d-tbl-file");
    const file = inp && inp.files && inp.files[0];
    if (!file) {
        setArbMsg("Choose a WAV, CSV or TXT file first.", "status-error");
        return;
    }
    setArbMsg("Uploading...", "");
    try {
        const qs = new URLSearchParams({
            slot: String(editing),
            name: file.name,
            channel: $("d-tbl-ch").value,
            rate_mode: $("d-tbl-rate").value,
            normalize: $("d-tbl-norm").checked ? "1" : "0",
        });
        const r = await fetch(`/api/generator/table?${qs}`, {
            method: "POST",
            headers: {"Content-Type": "application/octet-stream"},
            body: await file.arrayBuffer(),
        });
        applyArbReply(await r.json());
    } catch (e) {
        setArbMsg("Upload failed.", "status-error");
    }
}

// The open dialogs follow the gateway at every state message (usability review 3.4): a field keeps the user's value
// while it has focus, and after typing until its change is sent ("edited"), so that an edit here never sends back
// values another page has changed since. Opening a dialog drops the edits of the one before.
// ---- file playback (kind "stream"; plan Section 48.2, interfaces.md Section 12.1) ---------------------------------------
// The data folder's WAV files and recordings and the files sent from this computer, by the name the gateway knows them
// by, with their channels, rate and length; the position last reported and when, so that the shown position moves on
// between the gateway's states (once a second); whether the slider is being dragged.
const streamFiles = new Map();
let streamFilesLoaded = false, streamClock = null, seekHeld = false;

function clockText(s) {
    if (!Number.isFinite(s) || s < 0) return "–";
    const m = Math.floor(s / 60), r = s - 60 * m;
    return `${m}:${r < 9.95 ? "0" : ""}${r.toFixed(1)}`;
}

function streamFileLabel(name, f) {
    const parts = [];
    if (f.channels) parts.push(`${f.channels} ch`);
    if (f.rate) parts.push(`${+(f.rate / 1000).toFixed(3)} kHz`);
    if (f.duration_s) parts.push(clockText(f.duration_s));
    return `${f.label || name}${parts.length ? ` (${parts.join(", ")})` : ""}`;
}

function setStreamMsg(text, cls = "") {
    const e = $("d-str-msg");
    e.textContent = text || "";
    e.title = text || "";
    e.className = "small msg-line" + (cls ? " " + cls : "");
}

function refreshStreamFiles() {
    if (typeof fetch !== "function") return;
    fetch("/api/generator/files").then(r => r.json()).then(d => {
        streamFilesLoaded = true;
        const files = d && d.ok && Array.isArray(d.files) ? d.files : [];
        for (const f of files)
            if (f.kind === "wav" || f.kind === "recording")
                streamFiles.set(f.name, {label: f.name, channels: f.channels, rate: f.rate, duration_s: f.duration_s});
        fillStreamFiles();
        streamKindFields();
    }).catch(() => setStreamMsg("Could not list the data folder's files.", "status-error"));
}

function fillStreamFiles() {
    const sel = $("d-str-file");
    const want = sel.dataset.edited ? sel.value : (state && editing !== null ? state.sources[editing].stream_file : sel.value);
    sel.innerHTML = "";
    sel.add(new Option(streamFiles.size ? "Choose a file" : "No WAV file or recording in the data folder", ""));
    for (const [name, f] of streamFiles) sel.add(new Option(streamFileLabel(name, f), name));
    if (want && !streamFiles.has(want)) sel.add(new Option(want, want));  // one the gateway names and the list lacks
    sel.value = want || "";
}

// The chosen file's channels (1 while unknown).
function streamChannels() {
    const f = streamFiles.get($("d-str-file").value);
    return f && f.channels ? f.channels : 1;
}

// The channel list for the chosen file, "Plays with" listing the other file playback rows that lead, the second row's
// tick box for a file of two or more channels played from its first, and the rate and Loop, which a leading row sets.
function streamKindFields() {
    if (!streamFilesLoaded) refreshStreamFiles();
    const n = streamChannels(), ch = $("d-str-ch"), keep = ch.value;
    const want = [...Array(n).keys()].map(c => String(c + 1)).concat(n > 1 ? ["mix"] : []);
    if ([...ch.options].map(o => o.value).join() !== want.join()) {
        ch.innerHTML = "";
        for (const v of want) ch.add(new Option(v === "mix" ? "Mix to mono" : `Channel ${v}`, v));
        ch.value = want.includes(keep) ? keep : "1";
    }
    const w = $("d-str-with"), keepW = w.value, opts = [["-1", "Its own transport"]];
    if (state) state.sources.forEach((s, k) => {
        if (k !== editing && s.kind === "stream" && Number(s.stream_with) < 0 && inputOf(k + 1) < 0)
            opts.push([String(k), rowName(k + 1)]);
    });
    if ([...w.options].map(o => o.value + o.text).join() !== opts.map(o => o[0] + o[1]).join()) {
        w.innerHTML = "";
        for (const [v, t] of opts) w.add(new Option(t, v));
        w.value = opts.some(o => o[0] === keepW) ? keepW : "-1";
    }
    const leads = w.value === "-1";
    for (const id of ["d-str-pair", "d-str-pair-lab"]) put($(id), "hidden", !(leads && n > 1 && ch.value === "1"));
    for (const id of ["d-str-rate", "d-str-rate-lab", "d-str-loop", "d-str-loop-lab"]) put($(id), "hidden", !leads);
}

function streamMessage() {
    return {stream_file: $("d-str-file").value, stream_channel: $("d-str-ch").value,
            stream_with: parseInt($("d-str-with").value, 10), stream_rate_mode: $("d-str-rate").value,
            stream_loop: $("d-str-loop").checked, gain_db: num("d-str-gain", 0),
            stream_pair: !$("d-str-pair").hidden && $("d-str-pair").checked};
}

const streamPlays = s => !!s.stream_state && !["stopped", "ended", "replaced"].includes(s.stream_state);

function updateStreamClock() {
    const c = streamClock;
    const pos = c ? Math.min(c.dur || Infinity, c.pos + (c.moving ? (Date.now() - c.at) / 1000 : 0)) : 0;
    const dur = c ? c.dur : 0;
    put($("d-str-pos"), "textContent", `${clockText(pos)} / ${clockText(dur)}`);
    if (!seekHeld) $("d-str-seek").value = dur > 0 ? String(Math.round(1000 * pos / dur)) : "0";
}

// The row's file, transport and status in the dialog, following the gateway (fields being edited are kept).
function showStream(s, fresh) {
    if (fresh) setStreamMsg("");
    if (s.stream_file && s.stream_file.startsWith("upload:") && !streamFiles.has(s.stream_file))
        streamFiles.set(s.stream_file, {label: `${s.stream_label || s.stream_file} (sent)`,
                                        channels: s.stream_file_channels, rate: s.stream_file_rate,
                                        duration_s: s.stream_file_s});
    if ([...$("d-str-file").options].every(o => o.value !== (s.stream_file || ""))) fillStreamFiles();
    follow("d-str-file", s.stream_file || "");
    streamKindFields();
    follow("d-str-ch", s.stream_channel || "1");
    follow("d-str-with", String(s.stream_with ?? -1));
    follow("d-str-gain", s.gain_db);
    follow("d-str-rate", s.stream_rate_mode || "resample");
    follow("d-str-loop", !!s.stream_loop, "checked");
    streamKindFields();
    const plays = streamPlays(s);
    put($("d-str-play"), "textContent", plays && !s.stream_paused ? "Pause" : "Play");
    streamClock = plays ? {pos: s.stream_position_s || 0, at: Date.now(), dur: s.stream_duration_s || 0,
                           moving: s.stream_state === "playing" && !s.stream_paused} : null;
    updateStreamClock();
    const info = [];
    if (s.stream_format)
        info.push(`${s.stream_format}, ${s.stream_file_channels} ch, ${+(s.stream_file_rate / 1000).toFixed(3)} kHz`);
    if (s.stream_note) info.push(s.stream_note);
    if (plays) info.push(`${s.stream_paused ? "paused" : s.stream_state}, ${(s.stream_fill_s || 0).toFixed(1)} s read ahead, ` +
                         `underruns ${s.stream_underruns || 0}`);
    put($("d-str-info"), "textContent", info.join(" · "));
    $("d-str-info").title = $("d-str-info").textContent;
    if (s.stream_error) setStreamMsg(s.stream_error, "status-error");
}

function sendStreamFile() {
    const f = $("d-str-upload").files && $("d-str-upload").files[0];
    if (!f) {
        setStreamMsg("Choose a WAV or RF64 file first.", "status-error");
        return;
    }
    setStreamMsg(`Sending ${f.name} …`);
    fetch("/api/generator/stream_upload?name=" + encodeURIComponent(f.name), {method: "POST", body: f})
        .then(r => r.json()).then(res => {
            if (!res || !res.ok) {
                setStreamMsg((res && res.error) || "The file was not taken.", "status-error");
                return;
            }
            streamFiles.set(res.file, {label: `${res.label} (sent)`, channels: res.channels, rate: res.rate,
                                       duration_s: res.duration_s});
            fillStreamFiles();
            $("d-str-file").value = res.file;
            streamKindFields();
            setStreamMsg(`${res.label}: ${res.format}, ${res.channels} ch, ${clockText(res.duration_s)}`);
            if (dialogOk()) { send(dialogMessage()); sentDialog(); }
        }).catch(() => setStreamMsg("The file could not be sent.", "status-error"));
}

function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}

const DIALOG_FIELDS = ["d-kind", "d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-tbl-play", "d-freq", "d-freq2", "d-level",
                       "d-volts", "d-value", "d-duty", "d-phase", "d-length", "d-fade", "d-repeat", "d-period",
                       "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal",
                       "d-pwidth", "d-punit", "t-freq", "t-level", "t-volts",
                       "t-phase", "d-input", "d-ring", "d-gain", "d-cq", "d-demod", "d-scale", "d-offset",
                       "d-pmargin", "d-platency", "d-plimit", "d-str-file", "d-str-ch", "d-str-with", "d-str-gain",
                       "d-str-rate"];

// What is typed in the dialog's fields is kept, not refilled from the state, until it is sent. The pass-through box's
// fields go to the gateway only with Set the pass-through, which clears their marks itself, so a source sent from the
// dialog leaves them marked: a gain limit typed and not yet set is not put back to the gateway's (framework_plan.md,
// Section 30.8). all: the dialog opened afresh, every mark cleared.
const PASS_BOX = ["d-pmargin", "d-platency", "d-plimit"];
function sentDialog(all) {
    for (const id of DIALOG_FIELDS) if ($(id) && (all || !PASS_BOX.includes(id))) delete $(id).dataset.edited;
}

// The units of the source in the dialog, from the first output it plays on (Section 22.6).
let dlgUnits = blockUnits(0);

function loadSource(k, fresh) {
    const s = state.sources[k];
    if (fresh) sentDialog(true);
    const kindBefore = $("d-kind").value;
    follow("d-kind", s.kind);
    if (SUB_FIELD[s.kind]) follow(SUB_FIELD[s.kind], String(s.sub));
    dlgUnits = unitsOf(s);
    const level = s.kind === "multitone" ? mtLevelDb(s) : s.level_db;  // a multitone's: the peak of the sum
    follow("d-freq", s.freq); follow("d-freq2", s.freq2); followField("d-level", level, levelConv(dlgUnits));
    if (dlgUnits.volts)
        followField("d-volts", level, voltsConv(dlgUnits, $("d-kind").value, String(s.sub), tablePeak(s.kind, s)));
    followField("d-value", s.value, valueConv(dlgUnits));
    follow("d-duty", +(s.duty * 100).toFixed(6)); follow("d-phase", s.phase_deg);
    follow("d-length", s.length); follow("d-fade", s.fade_ms); follow("d-repeat", s.repeat);
    follow("d-period", String(s.period)); follow("d-order", s.order); follow("d-seed", s.seed);
    follow("d-ramp", s.ramp_ms); follow("d-bperiod", s.burst_period); follow("d-bon", s.burst_on);
    follow("d-tones", s.tones.map(t => t[0]).join(" "));
    follow("d-tone-db", mtRelText(mtRel(s.tones)));
    follow("d-signal", MT_SIGNALS[s.signal] ? s.signal : "");
    follow("d-pwidth", s.pulse_width > 0 ? s.pulse_width : "");
    follow("d-punit", s.pulse_unit === "us" ? "us" : "samples");
    pulseFields();
    inputOptions(s.input);
    follow("d-input", String(s.input)); follow("d-gain", s.gain_db); follow("d-demod", String(s.demod));
    follow("d-scale", s.scale); follow("d-offset", s.offset);
    if (s.table_rate_mode && $("d-tbl-rate")) follow("d-tbl-rate", s.table_rate_mode);
    if (s.table_channel !== undefined && $("d-tbl-ch")) follow("d-tbl-ch", String(s.table_channel));
    if (s.table_normalize !== undefined && $("d-tbl-norm")) follow("d-tbl-norm", !!s.table_normalize, "checked");
    if (fresh) setArbMsg("", "");
    if (s.kind === "table" || $("d-kind").value === "table") showTableInfo(s);
    if (s.kind === "stream" || $("d-kind").value === "stream") showStream(s, fresh);
    if (fresh || $("d-kind").value !== kindBefore) kindFields();
    else { tablePlayFields(); sourceUnitLabels(); }
}

// The source's fields for its kind, and its level labelled peak or rms as the kind takes it (usability review 6.3).
// An input's row is the pass-through of its input and nothing else: its Kind and Input fields are hidden. Other rows do
// not offer the pass-through, which the inputs' rows give, unless a slot already plays one (one set before the
// inputs' rows, or by another program), so that its dialog still shows what it is.
function kindFields() {
    const kind = $("d-kind").value, inRow = editing !== null && inputOf(editing + 1) >= 0;
    showFields("kind", kind);
    for (const id of ["d-kind", "d-kind-lab"]) $(id).hidden = inRow;
    if (inRow) for (const id of ["d-input", "d-input-lab"]) $(id).hidden = true;
    for (const o of $("d-kind").options) if (o.value === "pass") o.hidden = !inRow && kind !== "pass";
    if (kind === "table") {
        tablePlayFields();
        tableSourceFields();
        if (state && editing !== null) showTableInfo(state.sources[editing]);
    }
    if (kind === "stream") streamKindFields();
    sourceUnitLabels();
    pulseFields();
    keepInside($("src-dialog"));  // a kind with more fields can take the dialog past the window's bottom
}

// A square set by its pulse width (Section 126.7): the width and its unit apply to the square alone, and while a
// width is set the duty field shows the duty it gives, as the gateway will set it, and takes no typing.
function pulseFields() {
    const square = $("d-kind").value === "wave" && Number($("d-shape").value) === 0;
    for (const id of ["d-pwidth", "d-punit"]) put($(id), "disabled", !square);
    const w = num("d-pwidth", 0), byWidth = square && w > 0;
    put($("d-duty"), "disabled", byWidth);
    if (!byWidth) return;
    const d = pulseDuty(w, $("d-punit").value, num("d-freq", 0), outputRateKnown());
    if (d !== null && d > 0 && d < 1) put($("d-duty"), "value", String(+(d * 100).toPrecision(6)));
}

// The level's labels in dBV or dBu and in volts (Section 22.6), kept short; what they mean for each kind is in the
// dialog's bubble (SOURCE_UNITS).
function levelLabel(kind, unit) {
    if (RMS_KINDS.includes(kind)) return `RMS level (${unit})`;
    return `Level (${unit})`;
}

function voltsLabel(kind, shape) {
    if (RMS_KINDS.includes(kind)) return "RMS level (V)";
    if (isPulse(kind, shape)) return "Peak to peak (V)";
    return PEAK_KINDS.includes(kind) ? "Peak (V)" : "Level (V rms)";
}

const SOURCE_UNITS = "A level L in dBFS shows as L + 20 log10(K/√2) in dBV, 2.2185 dB more in dBu " +
    "(0 dBu = √0.6 V). For the sweep and the noises (RMS level) it is their rms at the connector, given in V by " +
    "Level (V rms) and RMS level (V). For the square, triangle, sawtooth, maximum-length sequence, arbitrary " +
    "waveform and multitone (the peak of its tones' sum), whose level is a peak a = 10^(L/20) FS, it is the rms " +
    "of a sine of that peak; Peak (V) gives K·a (for an arbitrary waveform times its " +
    "table's peak, 1 with Normalise peak ticked) and, for a square or pulse, Peak " +
    "to peak (V) gives 2K·a, since a pulse of duty d (Duty or symmetry over 100) runs from −2ad to 2a(1 − d); RMS " +
    "gives their own rms in V. Value (V) of DC is K times the value in FS, which an output coupled through a " +
    "capacitor does not hold.";

// The source dialog's labels and the field in volts in the dialog's units; the bubble by the title names the output.
function sourceUnitLabels() {
    const kind = $("d-kind").value, u = dlgUnits;
    const levelKind = ($("d-level").dataset.kind || "").split(" ").includes(kind);
    put($("d-level-lab"), "textContent", u.volts ? levelLabel(kind, u.unit) : sourceLevelLabel(kind));
    put($("d-volts-lab"), "textContent", voltsLabel(kind, $("d-shape").value));
    for (const id of ["d-volts", "d-volts-lab"]) put($(id), "hidden", !(u.volts && levelKind));
    if (u.volts && levelKind) {  // a new kind or shape can turn the field into a peak or a peak to peak: shown again
        const rec = state && editing !== null ? state.sources[editing] : null;
        const c = voltsConv(u, kind, $("d-shape").value, tablePeak(kind, rec)), w = unitFields.get("d-volts");
        const fs = readField("d-level", NaN);
        if ((!w || w.conv.key !== c.key) && isFinite(fs)) writeField("d-volts", fs, c);
    }
    put($("d-value-lab"), "textContent", u.volts ? "Value (V)" : "Value (FS)");
    unitInfo("d", u, "source", SOURCE_UNITS);
    sourceRmsText();
}

// The rms below the peak in V, for a wave or the sequence while volts are chosen (peakRms): from the dialog's own
// level, shape and duty, so that it follows what is typed there before the gateway's state comes back.
function sourceRmsText() {
    const u = dlgUnits, kind = $("d-kind").value;
    const rec = state && editing !== null ? state.sources[editing] : null;
    const r = u.volts && !$("d-volts").hidden ? peakRms(kind, $("d-shape").value, num("d-duty", NaN) / 100, rec) : null;
    const fs = readField("d-level", NaN), show = r !== null && isFinite(fs);
    for (const id of ["d-vrms", "d-vrms-lab"]) put($(id), "hidden", !show);
    setText($("d-vrms"), show ? voltText(u.k * 10 ** (fs / 20) * r) : "");
}

// The settings of the dialog's fields; the outputs are left out, as the diagram's crossings set them.
// Number fields left empty or outside their min and max: their labels, so that the page names what to correct instead
// of sending nothing or a default (usability review 2.8). Hidden and disabled fields do not count.
function badFields(ids) {
    const label = id => {
        const l = document.querySelector ? document.querySelector(`label[for="${id}"]`) : null;
        return (l && l.textContent && l.textContent.trim()) || id;
    };
    return ids.filter(id => {
        const el = $(id);
        if (!el || el.hidden || el.disabled) return false;
        if (String(el.value).trim() === "" || !Number.isFinite(parseFloat(el.value))) return true;
        return typeof el.checkValidity === "function" && !el.checkValidity();
    }).map(label);
}

function fieldNote(id, bad) {
    $(id).textContent = bad.length ? `Enter a valid value for: ${bad.join(", ")}.` : "";
    $(id).className = "small" + (bad.length ? " status-error" : "");
    return bad.length === 0;
}

// The source dialog's number fields, checked before anything is sent; and a note when the multitone list holds more
// than the four tones the engine plays.
const DIALOG_NUM = ["d-freq", "d-freq2", "d-level", "d-volts", "d-value", "d-duty", "d-phase", "d-length", "d-fade",
                    "d-repeat", "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-gain", "d-scale",
                    "d-offset"];
function dialogOk() {
    if (!fieldNote("d-msg", badFields(DIALOG_NUM))) return false;
    const why = dutyProblem($("d-kind").value, $("d-shape").value, num("d-duty", NaN), num("d-pwidth", 0),
                            $("d-punit").value, num("d-freq", 0), outputRateKnown());
    if (why) {  // the duty's ends and a width not shorter than the period (Section 126.7)
        $("d-msg").textContent = why;
        $("d-msg").className = "small status-error";
        return false;
    }
    const n = $("d-tones").value.split(/[\s,;]+/).filter(x => x).length;
    if ($("d-kind").value === "multitone" && n > 4) {
        $("d-msg").textContent = `Only the first four of the ${n} tones are played.`;
        $("d-msg").className = "small status-warning";
    }
    return true;
}

// The level and the DC value go to the gateway in dBFS and FS whatever the units shown (Section 22.6).
function dialogMessage() {
    const kind = $("d-kind").value, sub = SUB_FIELD[kind];
    const level = readField("d-level", -20);
    // a multitone: each tone's level from Tone levels and the level, the peak of the tones' sum (Section 123); the
    // signal the list shows, if the fields still hold it
    const shown = $("d-signal").value;
    const signal = kind === "multitone" && shown && mtSignalOf($("d-tones").value, $("d-tone-db").value) === shown ?
        shown : "";
    const tones = mtTones($("d-tones").value, $("d-tone-db").value, level, signal);
    const m = {type: "source", slot: editing, kind, sub: sub ? parseInt($(sub).value, 10) : 0,
            freq: num("d-freq", 1000), freq2: num("d-freq2", 10000), level_db: level, value: readField("d-value", 0),
            duty: num("d-duty", 50) / 100, phase_deg: num("d-phase", 0), length: num("d-length", 1),
            fade_ms: num("d-fade", 10), repeat: num("d-repeat", 0), period: parseInt($("d-period").value, 10),
            order: parseInt($("d-order").value, 10) || 16, seed: parseInt($("d-seed").value, 10) || 1,
            ramp_ms: num("d-ramp", 10), tones, signal, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0),
            pulse_width: num("d-pwidth", 0) > 0 ? num("d-pwidth", 0) : 0, pulse_unit: $("d-punit").value,
            input: parseInt($("d-input").value, 10) || 0, gain_db: num("d-gain", 0),
            demod: parseInt($("d-demod").value, 10) || 0, scale: num("d-scale", 1), offset: num("d-offset", 0)};
    if (kind === "stream") Object.assign(m, streamMessage());
    return m;
}

// The pass-through's inputs: one option per channel of the input stream.
// The pass-through's input list: the active inputs (framework_plan.md, Section 145.12), the one in use kept and marked
// "(not active)" when it is not one (Section 145.13); built again only when what it offers changes.
function inputOptions(inUse) {
    const n = Math.max(1, state && state.input ? state.input.channels : 1), sel = $("d-input");
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                      : Array.from({length: n}, (_, c) => c + 1)).map(c => c - 1);
    const u = Number(inUse);
    const extra = Number.isInteger(u) && u >= 0 && u < n && !act.includes(u) ? u : -1;
    const key = `${n}|${act.join(",")}|${extra}`;
    if (sel.dataset && sel.dataset.chans === key) return;
    if (sel.dataset) sel.dataset.chans = key;
    const keep = sel.value;
    sel.innerHTML = "";
    for (const c of extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act)
        sel.add(new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`, String(c)));
    if ([...sel.options].some(o => o.value === keep)) sel.value = keep;
}

// The pass-through's settings and status (interfaces.md, Section 23.5), and the warning of an acoustic loop.
function passBox() {
    const p = state.passthrough;
    if (!p) return;
    follow("d-pmargin", String(p.margin_ms)); follow("d-platency", p.latency_ms); follow("d-plimit", p.gain_limit_db);
    const ms = v => `${Number(v).toFixed(1)} ms`;
    let sum = `Pass-through: ${p.state}`;
    if (p.state === "playing" && p.latency_now_ms !== null) sum += `, ${ms(p.latency_now_ms)}`;
    put($("d-pass-sum"), "textContent", sum);
    // The live numbers in boxes of fixed width (interfaces.md, Section 9; ui_audit.md, GEN-10), so that the line keeps
    // its length while the pass-through plays: milliseconds with 1 decimal, frames as integers; the plain text is the
    // line's title.
    const msBox = v => `${fnum(v === null || v === undefined ? null : Number(v), 3, 1, false)} ms`;
    let t = "", html = "";
    if (p.state === "playing") {
        const parts = [["Latency ", msBox(p.latency_now_ms), ms(p.latency_now_ms)],
                       [p.delta_measured ? "" : " (offset not measured)", "", ""],
                       [", L ", `${fnum(p.L, 6, 0, false)} frames`, `${p.L} frames`],
                       [", headroom ", msBox(p.headroom_ms), ms(p.headroom_ms)],
                       [" (least ", msBox(p.headroom_min_ms), ms(p.headroom_min_ms)],
                       ["), drift ", `${fnum(p.drift, 6, 0, true)} frames`, `${p.drift} frames`],
                       [", missing ", `${fnum(p.missing, 8, 0, false)} frames`, `${p.missing} frames`]];
        html = parts.map(([w, box]) => esc(w) + box).join("");
        t = parts.map(([w, , plain]) => w + plain).join("");
    } else if (p.state === "refused") {
        t = `Refused: the latency set is below the least the interface allows plus the margin (least offset ` +
            `${p.least} frames)`;
        html = esc(t);
    }
    showLine($("d-pstate"), html);
    put($("d-pstate"), "title", t);
    put($("d-pstate"), "className",
        "value" + (p.state === "refused" || p.state === "rates differ" ? " status-error" : ""));
    // the reply to this page's own pass-through settings, a refusal only ("pass-through set" is not shown)
    const pk = replyKind(own(state, "passthrough.message", p.message)), said = pk ? p.message : "";
    put($("d-pmsg"), "textContent", said);
    put($("d-pmsg"), "title", said);
    put($("d-pmsg"), "className", "small" + (pk ? " status-" + pk : ""));
    put($("d-pass-warn"), "hidden", !(p.acoustic && $("d-kind").value === "pass"));
}

// The dialogs are not modal: the diagram and the preview stay in use while one is open, so that a change can be watched
// as it is made. One dialog is open at a time; it floats beside the diagram, level with the block it belongs to, and
// Close or Escape shuts it. Settings of another source while the source dialog is open load that source into it.
function openDialog(i) {
    if (!state) return;
    if (i === FRA_ROW) {  // the excitation's settings are the measurement's
        window.open("/fra", "scm-fra");
        return;
    }
    if (heldBySweep(i)) {  // the sweep's settings are on its own page
        window.open("/sweeps", "scm-sweeps");
        return;
    }
    const toneRow = i === 0 || isXtone(i);
    const dlg = toneRow ? $("tone-dialog") : $("src-dialog"), other = toneRow ? $("src-dialog") : $("tone-dialog");
    if (other.open) other.close();
    if (toneRow) {
        if (toneIndex !== (i === 0 ? 0 : xk(i))) {
            for (const id of ["t-freq", "t-level", "t-volts", "t-phase"]) delete $(id).dataset.edited;
        }
        toneIndex = i === 0 ? 0 : xk(i);
        $("t-title").textContent = rowName(i);
        // only tone 1 locks to an FFT bin of the main page's spectrum; tones 2 to 4 can become another kind of signal
        for (const id of ["t-lock-bin", "t-lock-lab"]) $(id).hidden = toneIndex !== 0;
        for (const id of ["t-kind", "t-kind-lab"]) $(id).hidden = toneIndex === 0;
        $("t-kind").value = "sine";
        $("t-msg").textContent = "";
        sentDialog(true);
        followTone();
    } else {
        editing = i - 1;
        $("d-msg").textContent = "";
        loadSource(editing, true);
        $("d-title").textContent = rowName(i);
    }
    if (!dlg.open) dlg.show();
    // right of the diagram where it fits (the panel takes the page's width: its diagram, not the panel), else at the
    // window's right edge
    const diag = $("diagram").getBoundingClientRect(), block = rows[i].block.getBoundingClientRect();
    const h = dlg.getBoundingClientRect().height, w = dlg.getBoundingClientRect().width;
    const W = window.innerWidth || 1280;
    dlg.style.left = Math.round(Math.max(8, Math.min(diag.right + 12, W - w - 8))) + "px";
    dlg.style.top = Math.round(Math.max(8, Math.min(block.top, window.innerHeight - h - 8))) + "px";
    showDialogs();
    keepInside(dlg);  // at once on opening, before the filter editor moves clear of it
    // an open filter editor or modulation dialog moves clear of this dialog, which it would otherwise cover
    // (ui_audit.md, GEN-20)
    if (typeof GenFilter === "object" && GenFilter.avoidDialogs) GenFilter.avoidDialogs();
    if (typeof GenMod === "object" && GenMod.avoidDialogs) GenMod.avoidDialogs();
}

// The dialogs' buttons and state lines follow the gateway; their fields are left as the user typed them.
const curTone = () => toneIndex === 0 ? state.tone : xtone(toneIndex);

// The units of the tone in the dialog, from the first output it plays on (Section 22.6), and the level label's title
// in full-scale units as the page has it.
let toneUnits = blockUnits(0);
const T_LEVEL_TITLE = $("t-level-lab").title;

function followTone() {
    const t = curTone();
    toneUnits = unitsOf(t);
    follow("t-freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);
    Knob.refresh();
    followField("t-level", t.dbfs, levelConv(toneUnits));
    if (toneUnits.volts) followField("t-volts", t.dbfs, voltsConv(toneUnits, "sine"));
    if (toneIndex === 0) follow("t-lock-bin", !!t.lock_fft_bin, "checked");
    follow("t-phase", t.phase_deg || 0);
    toneUnitLabels();
}

// The tone dialog's level in dBV or dBu, the sine's rms at the connector, with its V rms beside it; the level label's
// title, which speaks of full scale, is the bubble's to say in volts.
function toneUnitLabels() {
    const u = toneUnits;
    put($("t-level-lab"), "textContent", u.volts ? `Level (${u.unit})` : "Peak level (dBFS)");
    put($("t-level-lab"), "title", u.volts ? "" : T_LEVEL_TITLE);
    put($("t-volts-lab"), "textContent", "Level (V rms)");
    for (const id of ["t-volts", "t-volts-lab"]) put($(id), "hidden", !u.volts);
    unitInfo("t", u, "tone", `Level (${u.unit}) is the sine's rms at the connector: its peak level L in dBFS plus ` +
        `20 log10(K/√2)${u.sys === "dbu" ? ", plus 2.2185 dB in dBu (0 dBu = √0.6 V)" : " in dBV"}; Level (V rms) ` +
        "is K·10^(L/20)/√2.");
}

// The tone dialog's message: tone 1 with its lock to an FFT bin, tones 2 to 4 by their number; its level in dBFS.
function toneMessage(extra) {
    const m = {type: "tone", freq_hz: num("t-freq", 1000), dbfs: readField("t-level", -20),
               phase_deg: num("t-phase", 0)};
    if (toneIndex === 0) m.lock_fft_bin = $("t-lock-bin").checked;
    else m.index = toneIndex;
    return Object.assign(m, extra || {});
}

function showDialogs() {
    if (!state) return;
    if (editing !== null && $("src-dialog").open) loadSource(editing, false);
    if ($("tone-dialog").open) followTone();
    if (editing !== null) {
        const s = state.sources[editing], on = s.on || s.playing;
        put($("d-start"), "textContent", on ? "Stop" : "Start");
        let t = on ? "Playing" : "Off";
        if (s.kind === "multitone" && s.info) t += `, crest factor ${s.info.toFixed(2)}`;
        if (s.kind === "sweep" && s.info) t += `, ${s.info.toFixed(3)} s`;
        passBox();
        dialogState("d-state", t, own(state, `sources.${editing}.message`, s.message));
        put($("d-bursts-sum"), "textContent", s.burst_period > 0 ?
            `Bursts: ${s.burst_on} s on every ${s.burst_period} s` : "Bursts: off");
    }
    const t = curTone();
    if (toneIndex === 0) put($("t-lock-bin"), "checked", !!t.lock_fft_bin);
    put($("t-start"), "textContent", t.on ? "Stop" : "Start");
    dialogState("t-state", (t.on ? "Playing" : "Off") +
        (t.lock_fft_bin && t.fft_bin != null ? `, bin ${t.fft_bin}: ${Number(t.freq_hz).toFixed(3)} Hz` : ""),
        own(state, toneIndex === 0 ? "tone.message" : `tones.${toneIndex - 1}.message`, t.message));
    keepDialogsInside();
}

// A dialog's state line (ui_audit.md, GEN-10 and GEN-12): "Playing" or "Off" with what the row's summary does not
// say (a multitone's crest factor, a sweep's length, the bin a locked tone plays), and the engine's reply only when it
// is a refusal (error colour) or taken with a reservation (caution colour), not a plain confirmation such as "source
// set". Two lines are reserved for it (style.css), and its full text is its title.
function dialogState(id, text, reply) {
    const kind = replyKind(reply), t = text + (kind ? ` (${reply})` : "");
    lineText($(id), t);
    put($(id), "className",
        "small value" + (kind === "error" ? " status-error" : kind === "warning" ? " status-warning" : ""));
}

// A dialog that has grown past the bottom of the window (a kind with more fields, Bursts or the pass-through box
// unfolded, a longer state line) moves up, as far as 8 px below the window's top; one taller than the window scrolls
// (style.css, ui_audit.md GEN-11).
function keepInside(dlg) {
    if (!dlg.open || typeof dlg.getBoundingClientRect !== "function") return;
    const r = dlg.getBoundingClientRect(), H = window.innerHeight || 800;
    if (r.bottom > H - 8) dlg.style.top = Math.round(Math.max(8, H - r.height - 8)) + "px";
}

// The open dialogs kept inside the window after a state message has written them: in the next animation frame, where
// the browser lays the page out for the frame anyway, rather than at once, where measuring a dialog just written would
// make it lay the page out once more for the measurement (performance_review.md, The pages on weak computers).
let keepPending = false;
function keepDialogsInside() {
    if (keepPending) return;
    keepPending = true;
    requestAnimationFrame(() => {
        keepPending = false;
        for (const id of ["src-dialog", "tone-dialog"]) keepInside($(id));
    });
}

// ---- the preview ---------------------------------------------------------------------------------------------------

// The preview's units (Section 22.6): the output samples, the spectrum and the readouts convert with each output's own
// factor, but only when every output has one, so that each plot and each row of the table has one unit; otherwise the
// preview stays in full scale and the bubble beside Units says which output has no factor. k(j) multiplies a value in
// FS of output j, off(j) is added to its level in dBFS.
function previewUnits() {
    const C = state && state.output ? state.output.channels : 0, sys = CalUnits.system();
    let volts = sys !== "fs" && C > 0;
    for (let j = 0; j < C && volts; j++) if (CalUnits.offset(j, "output", sys) == null) volts = false;
    return {volts, C, lin: volts ? "V" : "FS", unit: volts ? CalUnits.SYSTEMS[sys].level : "dBFS",
            k: j => volts ? CalUnits.factor(j, "output", sys) ?? 1 : 1,
            off: j => volts ? CalUnits.offset(j, "output", sys) ?? 0 : 0};
}

// The spectrum's top in the preview's units: 0 dBFS, or in dBV or dBu the 10 dB step at or above the highest output's
// full-scale sine, so that a full-scale tone stays on the plot. Spectrum bottom's list keeps its values in dB below
// that top (its dBFS values), so that a choice made in one unit spans the same range in the other.
function spectrumTop(pu) {
    if (!pu.volts) return 0;
    let m = -Infinity;
    for (let j = 0; j < pu.C; j++) m = Math.max(m, pu.off(j));
    return 10 * Math.ceil(m / 10 - 1e-9) || 0;
}

// The Trigger list's values (Section 8.10): "free"; "auto:N", the rising edge of output N; "gen:tone:k" and
// "gen:source:k", the phase of tone k (0 to 3) or of source slot k (0 to 7). A phase choice falls back to the level
// trigger on the output of the last "auto:" choice (output 1 if none), at the trigger level (lastAuto).
const trigKind = v => v === "free" ? "free" : /^gen:/.test(v) ? "gen" : "auto";
let lastAuto = 0;
const trigChannel = () => {
    const v = $("pv-trig").value, k = trigKind(v);
    return k === "free" ? 0 : k === "gen" ? lastAuto : parseInt(v.split(":")[1], 10) || 0;
};

// The trigger level's field: sent in FS, shown in FS or in V of the output it triggers on.
function trigConv() {
    const pu = previewUnits();
    return valueConv({volts: pu.volts, k: pu.k(trigChannel())});
}

// When the units, the calibration or the trigger's output change, the trigger level keeps its value in FS and is shown
// again in the new units; a field whose units did not change is left as the user typed it.
function triggerField() {
    const c = trigConv(), w = unitFields.get("pv-level");
    if (w && w.conv.key === c.key) {
        setLimits("pv-level", c);
        return false;
    }
    writeField("pv-level", readField("pv-level", 0), c);
    return true;
}

// The texts of the preview's lists and labels in its units: Vertical range in FS or V (the values 2 to 20 only in V,
// as they exceed full scale; a range below 1 V with its prefix, ±5 mV), Spectrum bottom in dB below the spectrum's
// top, the trigger level's label (its field takes plain V) and what the largest tone is. Rewritten only when the units
// change; then the trigger level and the summary follow.
let previewTexts = "";
function previewUnitTexts() {
    const pu = previewUnits(), top = spectrumTop(pu), sig = `${pu.lin} ${pu.unit} ${top}`;
    // a range beyond full scale, kept from volts or restored for this page, is full scale again in FS
    if (!pu.volts && parseFloat($("pv-vrange").value) > 1) setField($("pv-vrange"), "1");
    if (sig === previewTexts) return;
    previewTexts = sig;
    previewAuto = null;  // a range kept from the other units would mean nothing in these
    for (const o of $("pv-vrange").options) {
        const v = parseFloat(o.value);
        if (!(v > 0)) continue;  // Auto
        const p = CalUnits.withPrefix(v, pu.lin);  // FS keeps scale 1
        o.text = `±${Number(p.value.toPrecision(4))} ${p.unit}`;
        o.hidden = !pu.volts && v > 1;
    }
    for (const o of $("pv-bottom").options) o.text = `${parseFloat(o.value) + top} ${pu.unit}`;
    $("pv-level-lab").textContent = `Trigger level (${pu.lin})`;
    $("pv-meas-about").textContent = "Each column is one output, over the newest frames x of that output, as many " +
        "seconds as the line gives. " +
        (pu.volts ? `RMS (${pu.unit}) is the rms at the connector, 20 log10(K·x_rms) in dBV and 2.2185 dB more in ` +
                    "dBu, K being the output's factor in V/FS; Peak and DC read in V, K times the largest |x| " +
                    "and the mean; "
                  : "RMS (dBFS) is 20 log10(√2·x_rms), so that a full-scale sine reads 0 dBFS; Peak (FS) is the " +
                    "largest |x|; DC (FS) is the mean; ") +
        "Crest factor is the largest |x| over the rms; Frequency (Hz) comes from the crossings, after a mean over " +
        "one period of the strongest line has taken out what is slower. The largest tone comes from the Output " +
        "spectrum instead, with the FFT length, Window and Averaging of Preview settings: the strongest bin above " +
        "10 Hz, Largest tone (Hz) the power-weighted centre of the window's main lobe around it, and " +
        `Largest tone (${pu.unit}) from the lobe's power divided by the window's ENBW in bins, read as a sine's ` +
        (pu.volts ? "peak and shown as the rms at the connector of a sine of that peak."
                  : "peak in dBFS, so that a sine of peak A FS reads 20 log10 A.");
    previewFields();
}

// The vertical ranges offered in the units in force, for the heading's scale control.
const vrangeValues = () => Array.from($("pv-vrange").options).filter(o => !o.hidden).map(o => parseFloat(o.value))
    .filter(v => v > 0).sort((a, b) => a - b);

// The source kinds that keep a phase (Section 8.10): a sine and a waveform (square, triangle, sawtooth). The others,
// the noises, the sweep, the multitone, the sequence, DC, a pass-through and a control output, offer no phase choice.
const PHASE_KINDS = ["sine", "wave"];

// The Trigger list's entries for a state: free running, the rising edge of each output, then the phase of tones 1 to 4
// and of each source row of the diagram (not an input's row) whose kind keeps a phase, by the page's names of the
// rows, then each row's own modulating oscillator (interfaces.md, Section 42.2), by its row and part: "gen:mod:r:p",
// r the engine's row (tones 0 to 3, then sources 4 to 11), p 0 for the AM part and 1 for the angle part. Without an
// output stream there is no preview, and only free running is offered.
function triggerEntries(m) {
    const C = m && m.output ? m.output.channels : 0, out = [{value: "free", text: "Free running", name: ""}];
    for (let j = 0; j < C; j++) out.push({value: `auto:${j}`, text: `Output ${j + 1}, rising edge`, name: `Output ${j + 1}`});
    if (!C) return out;
    for (let k = 0; k <= XTONES; k++) out.push({value: `gen:tone:${k}`, text: `Tone ${k + 1}, phase`, name: `Tone ${k + 1}`});
    const srcRows = shownRows(m).filter(i => i >= 1 && i <= SOURCES && inputOf(i) < 0).sort((a, b) => a - b);
    for (const i of srcRows) {
        const s = m.sources && m.sources[i - 1];
        if (s && (PHASE_KINDS.includes(s.kind) || (s.kind === "table" && Number(s.sub) === 0)))
            out.push({value: `gen:source:${i - 1}`, text: `${rowName(i)}, phase`, name: rowName(i)});
    }
    const mods = (m.generator && m.generator.modulation) || {};
    for (const i of shownRows(m)) {
        if (i === FRA_ROW) continue;
        const slot = slotOf(i), set = mods[slot], row = engineRow(slot);
        if (!set || row < 0) continue;
        [set.am, set.angle].forEach((p, k) => {
            if (!p || !p.type || p.type === "off" || p.source !== "own") return;
            const what = k === 0 ? "AM" : p.type === "pm" ? "PM" : "FM";
            out.push({value: `gen:mod:${row}:${k}`, text: `${rowName(i)}, ${what} modulator's phase`,
                      name: `${rowName(i)}'s ${what} modulator`});
        });
    }
    return out;
}
// The engine's row of a slot (gen_mod.h): tone0 to tone3 are rows 0 to 3, source0 to source7 rows 4 to 11; -1 for
// another.
function engineRow(slot) {
    const t = /^(tone|source)(\d)$/.exec(slot || "");
    return !t ? -1 : t[1] === "tone" ? Number(t[2]) : 4 + Number(t[2]);
}
let trigEntries = triggerEntries(null), trigSig = "free=Free running";
// The trigger phase in degrees, 0 to 360, as sent (gen_phase_deg).
const gphase = () => Math.min(360, Math.max(0, num("pv-gphase", 0)));
const trigEntry = v => trigEntries.find(e => e.value === v);

// The list is rebuilt only when its entries change, and never while it has the focus (an open list would close under
// the user). The choice is kept while it is offered; a choice no longer offered becomes the rising edge of the last
// output chosen (or output 1, or free running without outputs), and a phase choice that went is sent again so that the
// gateway follows the list.
function setTriggerOptions(m) {
    const sel = $("pv-trig"), entries = triggerEntries(m);
    const sig = entries.map(e => `${e.value}=${e.text}`).join("|");
    if (sig === trigSig || (typeof document !== "undefined" && document.activeElement === sel)) return;
    const C = m && m.output ? m.output.channels : 0;
    if (lastAuto >= C) lastAuto = 0;
    trigEntries = entries;
    trigSig = sig;
    const keep = sel.value;
    sel.innerHTML = "";
    for (const e of entries) sel.add(new Option(e.text, e.value));
    if (entries.some(e => e.value === keep)) sel.value = keep;
    else {
        sel.value = C > 0 ? `auto:${lastAuto}` : "free";
        if (synced && trigKind(keep) === "gen") {
            previewFields();
            sendPreview();
        }
    }
}

function previewFields() {
    const trig = $("pv-trig").value, span = parseFloat($("pv-span").value), kind = trigKind(trig);
    if (kind === "auto") lastAuto = parseInt(trig.split(":")[1], 10) || 0;
    showFields("pvtrig", kind === "free" ? "" : kind);
    triggerField();
    const avg = parseInt($("pv-avg").value, 10), tc = trigConv(), level = readField("pv-level", 0);
    const at = tc.key === "FS" ? `${cell(level, 2)} FS` : voltText(tc.show(level));
    const ge = kind === "gen" ? trigEntry(trig) : null;
    $("pv-sum").textContent = `Preview: ${span >= 1 ? span + " s" : span * 1000 + " ms"}, ` +
        (kind === "free" ? "free running" : kind === "gen" ?
         `trigger on ${ge ? ge.name : "the generator"}'s phase at ${Number(gphase().toPrecision(6))}°, else on output ` +
         `${lastAuto + 1} at ${at}` : `trigger on output ${lastAuto + 1} at ${at}`) +
        `; FFT ${$("pv-nfft").value} points, ${WINDOW_NAMES[$("pv-window").value]}` + pvEnbwText() + "; " +
        (avg > 0 ? `exponential average of ${avg}` : "no average");
    $("pv-sum").title = $("pv-sum").textContent;
    showPvFft();
}

// The preview's FFT length and window, chosen in the dialog of fftdialog.js (interfaces.md, Section 8.7): the output's
// rate; the preview's frames overlap by half, a fixed setting of the gateway (preview.cpp). The lists stay in the page,
// hidden, as the settings' store.
const outputRateKnown = () => (state && state.output && state.output.rate > 0 ? state.output.rate : 0);
const PV_FFT = {title: "Output spectrum: FFT length and window", length: $("pv-nfft"), window: $("pv-window"),
                changed: () => {
                    previewFields();
                    timeFrame = null;
                    specFrame = null;
                    sendPreview();
                    requestDraw();
                },
                rate: outputRateKnown, overlap: () => 0.5, overlapFixed: true, source: "output", frameWord: "frame",
                place: "above"};

function pvEnbwText() {
    const rate = PV_FFT.rate(), n = parseInt($("pv-nfft").value, 10);
    return rate > 0 && n > 0 ? `, ENBW ${FftDialog.fmtHz(FftDialog.enbwBins($("pv-window").value) * rate / n)}` : "";
}

// The buttons' text and the line under them (bin spacing and noise bandwidth); an open dialog follows.
function showPvFft() {
    $("pv-nfft-pick").textContent = `${$("pv-nfft").value} points`;
    const w = $("pv-window"), o = Array.from(w.options || []).find(x => x.value === w.value);
    $("pv-window-pick").textContent = o ? (o.text || o.textContent || w.value) : w.value;
    $("pv-window-pick").title = $("pv-window-pick").textContent;
    $("pv-res").textContent = FftDialog.resolutionText(parseInt($("pv-nfft").value, 10), w.value, PV_FFT.rate());
    FftDialog.refresh();
}

// The trigger level goes to the gateway in FS whatever the units shown (Section 22.6).
// A phase choice (Section 8.10) sends trigger "generator" with gen_ref, gen_number and gen_phase_deg, and channel and
// level for its fallback: the output of the last "auto:" choice, at the trigger level; a modulator's (Section 42.2)
// gen_ref "mod", its row as gen_number and its part as gen_part.
function sendPreview() {
    const trig = $("pv-trig").value, kind = trigKind(trig);
    const m = {type: "preview", span: parseFloat($("pv-span").value),
               trigger: kind === "gen" ? "generator" : kind, channel: trigChannel(), level: readField("pv-level", 0)};
    if (kind === "gen") {
        const [, ref, n, part] = trig.split(":");
        Object.assign(m, {gen_ref: ref, gen_number: parseInt(n, 10)});
        if (ref === "mod") m.gen_part = parseInt(part, 10) || 0;
        m.gen_phase_deg = gphase();
    }
    send(Object.assign(m, {nfft: parseInt($("pv-nfft").value, 10), window: $("pv-window").value,
                           average: parseInt($("pv-avg").value, 10),
                           pixels: Math.max(100, Math.round(timePlot.pw * timePlot.dpr))}));
}

function outputRate() {
    return state && state.output ? state.output.rate : 48000;
}

// The automatic range in nice steps, kept while the trace still fits it (niceRange in plot.js). Ranges are in the
// preview's units, FS or V: a range from the list is a number of those units.
let previewAuto = null;
let refreshTimeX = () => {}, refreshTimeY = () => {};  // the scale controls in the heading, set at the end of the file

function previewYBounds(frame) {
    const mode = $("pv-vrange").value;
    if (mode !== "auto") {
        previewAuto = null;
        const vr = parseFloat(mode) || 1;
        return {ymin: -vr, ymax: vr};
    }
    previewAuto = previewAutoRange(frame);
    return previewAuto;
}

// Full scale in the preview's units: 1 FS, or in V the largest output's K rounded up to 1, 2 or 5 times a power of 10.
function fullScale(pu) {
    if (!pu.volts) return 1;
    let k = 0;
    for (let j = 0; j < pu.C; j++) k = Math.max(k, pu.k(j));
    return k > 0 ? niceCeil(k) : 1;
}

function previewAutoRange(frame) {
    const pu = previewUnits(), fsr = fullScale(pu);
    if (!frame || !frame.data || frame.data.length === 0) return previewAuto || {ymin: -fsr, ymax: fsr};
    let lo = Infinity, hi = -Infinity;
    const d = frame.data, chans = frame.channels || 1, n = frame.points || d.length;
    for (let ch = 0; ch < chans; ch++) {  // each output's samples in its own units (K > 0 keeps the order)
        if (!pvTimeTicks.shows(ch)) continue;  // Auto holds the outputs shown
        const k = pu.k(ch);
        for (let i = ch * n; i < Math.min((ch + 1) * n, d.length); i++) {
            const v = d[i] * k;
            if (v < lo) lo = v;
            if (v > hi) hi = v;
        }
    }
    if (!isFinite(lo) || !isFinite(hi)) return previewAuto || {ymin: -fsr, ymax: fsr};
    if (hi - lo < 1e-6 && Math.abs(lo) < 1e-6) return {ymin: -fsr, ymax: fsr};  // silence: full scale
    return niceRange(lo, hi, 8, previewAuto);  // 8 grid steps, as drawTime draws them
}

// What each plot draws from the state and from the preview's fields besides its data, as text: whether there is an
// output stream, the preview's units and each output's factor (the time plot) or offset (the spectrum), the trigger
// and its fallback in use, the span and the vertical range, or the output's rate (the spectrum's axis while no spectrum
// came), the frequency axis and Spectrum bottom. Each plot keeps the key it was last drawn with (drawnKey), and a state
// message marks a plot only when its key now differs (showState).
const drawnKey = {time: null, freq: null};
function plotKey(which) {
    const pu = previewUnits(), o = state && state.output, outs = [];
    for (let j = 0; j < pu.C; j++) outs.push(which === "time" ? pu.k(j) : pu.off(j));
    if (which === "time")
        return [!!o, pu.lin, outs, state && state.preview ? state.preview.trigger_used : "", $("pv-span").value,
                $("pv-trig").value, lastAuto, $("pv-level").value, $("pv-vrange").value].join("|");
    return [!!o, o ? o.rate : 0, pu.unit, outs, $("pv-xaxis").value, $("pv-fmin").value, $("pv-fmax").value,
            $("pv-bottom").value].join("|");
}

function drawTime() {
    const P = timePlot, c = P.ctx;
    drawnKey.time = plotKey("time");
    refreshTimeX(); refreshTimeY();  // the heading stays in step with Preview settings
    if (!P.visible) return;
    P.begin();
    const {ymin, ymax} = previewYBounds(timeFrame);
    const span = parseFloat($("pv-span").value);
    // The axis starts at the preview's trigger position (a tenth of the span before the trigger, preview.cpp), not at
    // the trace's first frame, so that the trace, drawn at its own fractional x0, keeps its crossing on t = 0 and the
    // axis stands still (as on the main page's scope).
    const x0 = -0.1 * span;
    const timeAxis = Engineering.time(span), xs = 1 / timeAxis.scale, xUnit = timeAxis.unit;
    const X = t => (t - x0) / span * P.pw;
    const Y = v => (ymax - v) / (ymax - ymin) * P.ph;
    // grid lines at the multiples of a tenth of the span counted from the trigger (t = 0), labels on the even ones,
    // so that 0 is labelled whatever the trigger position (ui_audit.md, REN-1)
    const tenth = span / 10;
    for (let k = Math.ceil(x0 / tenth - 1e-9); k <= Math.floor((x0 + span) / tenth + 1e-9); k++)
        P.gridX(X(k * tenth), k % 2 === 0 ? fmt(k * tenth * xs, tenth * xs) : null);
    const ystep = (ymax - ymin) / 8, pu = previewUnits();
    // in V the tick values and the unit take the prefix of the range (units.js), whose own hysteresis (niceRange) keeps
    // it from changing at every frame; the range and the traces stay in V
    const pre = CalUnits.prefix(Math.max(Math.abs(ymin), Math.abs(ymax)), pu.lin);
    const tick = yTickText(ymin, ystep, pre.scale);
    for (let i = 0; i <= 8; i++) P.gridY(Y(ymin + i * ystep), i % 2 === 0 ? tick(i) : null);
    P.clip();
    const tk = trigKind($("pv-trig").value);
    if (tk !== "free") {  // the trigger's time and level, the level in the plot's units
        c.strokeStyle = cssVar("--marker");
        c.lineWidth = 1;
        const tx = lineAt(P.m.l + X(0), P.dpr);
        const ty = lineAt(P.m.t + Y(readField("pv-level", 0) * pu.k(trigChannel())), P.dpr);
        c.beginPath(); c.moveTo(tx, P.m.t); c.lineTo(tx, P.m.t + P.ph); c.stroke();
        // a phase trigger has no level; its fallback's level is drawn while the fallback is in use
        const used = state && state.preview ? state.preview.trigger_used : "";
        if (tk === "auto" || used === "level") {
            c.beginPath(); c.moveTo(P.m.l, ty); c.lineTo(P.m.l + P.pw, ty); c.stroke();
        }
    }
    if (timeFrame) {
        const f = timeFrame;
        for (let ch = 0; ch < f.channels; ch++) {
            if (!pvTimeTicks.shows(ch)) continue;  // unticked in Preview settings
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            const k = pu.k(ch);  // the output's samples in V with its own factor (Eq. 75), or in FS
            scopePath(P, X, v => Y(v * k), f, f.data.subarray(ch * f.points, (ch + 1) * f.points));
            c.stroke();
        }
    }
    P.unclip();
    if (!timeFrame) P.message(state && !state.output ? "no output stream" : "no data");
    else if (!Array.from({length: timeFrame.channels}, (_, ch) => ch).some(pvTimeTicks.shows))
        P.message("No output ticked in Preview settings");
    if (staleSince && timeFrame) P.stale(staleText());
    P.frame(xUnit, pre.unit);
}

// The spectrum's path per output as spectrumPath (plot.js) works it out, kept until a new spectrum, another width of
// the plot or another frequency axis: a spectrum of up to 32,769 bins per output is then walked once, not again at a
// redraw for a change of units or of Spectrum bottom, the stale note or the display settings. spectrumPath records it
// here with the plot area's corner at 0 and the levels as they come, in dBFS: one or two points per pixel column (the
// column's highest level, and its lowest where that differs) and the point where the path starts. drawFreq draws it
// with the plot's corner, the output's offset and the level axis in force, which gives the very coordinates that
// spectrumPath gives when it draws.
let specPaths = null;  // {frame, log, fmin, fmax, pw, rows: per output {line, xs, vs}}

function spectrumPaths(P, ax, X, f) {
    const s = specPaths;
    if (s && s.frame === f && s.log === ax.log && s.fmin === ax.fmin && s.fmax === ax.fmax && s.pw === P.pw)
        return s.rows;
    const rows = [];
    for (let ch = 0; ch < f.channels; ch++) {
        const r = {line: [], xs: [], vs: []};  // line: 1 for a line to the point, 0 for a move to it
        const ctx = {beginPath() {},
                     moveTo(x, v) { r.line.push(0); r.xs.push(x); r.vs.push(v); },
                     lineTo(x, v) { r.line.push(1); r.xs.push(x); r.vs.push(v); }};
        spectrumPath({ctx, m: {l: 0, t: 0}}, ax, X, v => v, f, f.data.subarray(ch * f.points, (ch + 1) * f.points),
                     false);
        rows.push(r);
    }
    specPaths = {frame: f, log: ax.log, fmin: ax.fmin, fmax: ax.fmax, pw: P.pw, rows};
    return rows;
}

function drawFreq() {
    const P = freqPlot, c = P.ctx;
    drawnKey.freq = plotKey("freq");
    if (!P.visible) return;
    P.begin();
    const rate = specFrame ? 2 * specFrame.dx * (specFrame.points - 1) : outputRate();
    // from the lowest frequency chosen (100 Hz by default; Auto: 20 Hz logarithmic, 0 Hz linear) to the highest
    // (half the rate by default), on either axis; no highest frequency above half the rate offered
    fitFreqLists($("pv-fmax"), rate);
    const [lo, hi] = freqLimits($("pv-fmin"), $("pv-fmax"));
    // before the first frame, the bin of the length chosen
    const ax = freqAxisOf($("pv-xaxis").value === "log", rate,
                          specFrame ? specFrame.dx : rate / (parseInt($("pv-nfft").value, 10) || 32768), lo, hi);
    const pu = previewUnits(), top = spectrumTop(pu), bottom = top + parseFloat($("pv-bottom").value);
    const X = f => ax.frac(f) * P.pw;
    const Y = v => (top - v) / (top - bottom) * P.ph;
    frequencyGrid(P, ax);
    const dy = (top - bottom) > 100 ? 20 : 10;
    for (let v = top; v >= bottom; v -= dy) P.gridY(Y(v), fmt(v, dy));
    P.clip();
    if (specFrame) {
        const f = specFrame, paths = spectrumPaths(P, ax, X, f);
        for (let ch = 0; ch < f.channels; ch++) {
            if (!pvFreqTicks.shows(ch)) continue;  // unticked in Preview settings
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            // a bin's level, a sine's peak in dBFS, plus the output's offset is that sine's rms in dBV or dBu (Eq. 76)
            const off = pu.off(ch), {line, xs, vs} = paths[ch];
            c.beginPath();
            for (let k = 0; k < line.length; k++) {
                const x = P.m.l + xs[k], y = P.m.t + Y(vs[k] + off);
                if (line[k]) c.lineTo(x, y); else c.moveTo(x, y);
            }
            c.stroke();
        }
    }
    P.unclip();
    if (!specFrame) P.message(state && !state.output ? "no output stream" : "no data");
    else if (!Array.from({length: specFrame.channels}, (_, ch) => ch).some(pvFreqTicks.shows))
        P.message("No output ticked in Preview settings");
    if (staleSince && specFrame) P.stale(staleText());
    P.frame(ax.unit, pu.unit);
}

// Marks plots to be drawn (requestPlots): "time", "freq", a list of them, or both for anything else, as plot.js asks
// when the system's colours change.
function requestDraw(which) {
    requestPlots(which);
}

// The measurements of the preview, one column per output, in the preview's units: the rms (referred to a full-scale
// sine) and the largest tone (a sine's peak) in dBV or dBu with each output's offset, the peak and DC in V with its
// factor (Section 22.6). The last readout is kept to be shown again when the units change.
let lastReadout = null;
const plus = (v, o) => v === null || v === undefined ? null : v + o;
const times = (v, k) => v === null || v === undefined ? null : v * k;

// The Peak and DC rows' SI prefix in V (units.js): one for both rows and every output, that of the largest peak, so
// that a column reads in one unit and the DC, which is never larger than the peak, reads against the signal (a DC of
// float rounding, 1e-8 V, shows as 0.00 mV beside a peak of 200 mV, not as a jumping 10 nV). The scale shown last is
// kept while the peak stays near it (CalUnits.prefix), and also while no peak comes, so that the rows hold their
// unit. Decimals: four significant figures of the largest peak, one more for the DC, as the full-scale rows have.
let readoutScale = null;

function readoutPrefix(ch, pu) {
    if (!pu.volts) {
        readoutScale = null;
        return {scale: 1, unit: pu.lin, dec: 4};
    }
    let mag = 0;
    ch.forEach((x, c) => {
        const v = times(x.peak, pu.k(c));
        if (v !== null && isFinite(v)) mag = Math.max(mag, Math.abs(v));
    });
    const last = readoutScale || undefined, pre = CalUnits.prefix(mag > 0 ? mag : last, "V", last);
    readoutScale = pre.scale;
    const top = Number((mag / pre.scale).toPrecision(4));  // in [0.9, 1000) of the prefix, 0 without a peak
    const dec = top > 0 ? Math.min(4, Math.max(0, 3 - Math.floor(Math.log10(top)))) : 3;
    return {scale: pre.scale, unit: pre.unit, dec};
}

// The readout table's elements (outTable): built for a number of outputs, a heading row and the rows' names and
// values below it, and then written cell by cell, only where the text changed, five times a second.
const PV_ROWS = 7;
let pvCells = null;  // {key: the outputs shown, names: a name cell per row, cells: per row a value cell per column}

// The outputs the preview shows (framework_plan.md, Section 68): a tickbox per output beside "Output in time shows" and
// "Output spectrum shows" in Preview settings (channelTicks, plot.js), outputs 1 and 2 until a box is ticked, kept in
// the browser for this page. The readout table shows the outputs either plot shows. With one output there is nothing
// to choose, and the two rows are hidden.
const PV_STORE = {
    get: k => { try { return globalThis.localStorage ? localStorage.getItem("scm-ui:/generator:plot-" + k) : null; }
                catch (_) { return null; } },
    set: (k, v) => { try { if (globalThis.localStorage) localStorage.setItem("scm-ui:/generator:plot-" + k, v); }
                     catch (_) { /* not kept */ } },
};
const pvTimeTicks = channelTicks("pvt", "output in time", () => { requestDraw("time"); redrawOutTable(); },
                                 PV_STORE, "output");
const pvFreqTicks = channelTicks("pvf", "output spectrum", () => { requestDraw("freq"); redrawOutTable(); },
                                 PV_STORE, "output");
function showPreviewChannels(m) {
    const C = m && m.output ? m.output.channels : 0;
    pvTimeTicks.build(C);
    pvFreqTicks.build(C);
    for (const id of ["pvt-lab", "pvt-chs", "pvf-lab", "pvf-chs"]) put($(id), "hidden", C <= 1);
}
function redrawOutTable() {
    if (lastReadout) outTable(lastReadout.channels || [], !!staleSince);
}

// A fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-6): the names 16 characters wide, wrapped; a column of
// 10 characters and a character of space per output, each value fitted to it (fitText, its full value on hover), each
// column headed with its output in that output's trace colour.
function pvTable(cs) {  // cs: the outputs shown, from 0
    const key = cs.join(","), n = cs.length;
    if (pvCells && pvCells.key === key) return pvCells;
    const t = $("pv-table");
    t.textContent = "";
    t.style.width = `${16 + 11 * n}ch`;
    const cg = el("colgroup", null, t);
    el("col", null, cg).style.width = "16ch";
    for (let k = 0; k < n; k++) el("col", null, cg).style.width = "11ch";
    const head = el("tr", null, t);
    el("th", null, head);
    for (const c of cs) {
        const th = el("th", "num", head);
        th.style.color = `var(${TRACES[c % TRACES.length]})`;
        th.textContent = `Output ${c + 1}`;
    }
    pvCells = {key, names: [], cells: []};
    for (let r = 0; r < PV_ROWS; r++) {
        const tr = el("tr", null, t);
        pvCells.names.push(el("td", null, tr));
        pvCells.cells.push(Array.from({length: n}, () => el("td", "num", tr)));
    }
    return pvCells;
}

// The readout table: a column per output and the same rows always. With `stale` (no data, checkStale) every cell
// reads "-" and the rows and columns stay as they were, so that the table keeps its height and the plots above do not
// move (ui_audit.md, GEN-15); its unit and prefix stay those shown last. A table the user has selected text in is left
// as it is until the selection goes (usability review 7).
function outTable(ch, stale) {
    const pu = previewUnits(), n = ch.length || Math.max(1, pu.C);
    // the columns: the outputs the time plot or the spectrum shows (Section 68); the prefix follows them
    const cs = Array.from({length: n}, (_, c) => c).filter(c => pvTimeTicks.shows(c) || pvFreqTicks.shows(c));
    const pre = readoutPrefix(stale ? [] : ch.map((x, c) => (cs.includes(c) ? x : {})), pu);  // none: the last
    const cols = cs.map(c => (stale ? {} : ch[c] || {}));
    const lin = (v, c) => times(v, pu.k(c) / pre.scale);  // a value in FS in the rows' unit, V with its prefix or FS
    const cell = (v, dec) => v === null || v === undefined || !Number.isFinite(Number(v)) ? "-" :
        fitText(Number(v), dec, 10);
    const rowsShown = [
        [`RMS (${pu.unit})`, (x, c) => x.peak === 0 ? "−∞" : cell(plus(x.rms_dbfs, pu.off(c)), 2)],
        [`Peak (${pre.unit})`, (x, c) => cell(lin(x.peak, c), pre.dec)],
        ["Crest factor", x => cell(x.crest, 3)],
        [`DC (${pre.unit})`, (x, c) => cell(lin(x.mean, c), pre.dec + 1)],
        ["Frequency (Hz)", x => cell(x.freq_hz, 2)],
        ["Largest tone (Hz)", x => cell(x.tone_hz, 2)],
        [`Largest tone (${pu.unit})`, (x, c) => cell(plus(x.tone_dbfs, pu.off(c)), 2)]];
    if (selectionIn($("pv-table"))) return;
    const t = pvTable(cs);
    rowsShown.forEach(([name, f], r) => {
        put(t.names[r], "textContent", name);
        cols.forEach((x, k) => put(t.cells[r][k], "textContent", f(x, cs[k])));
    });
}

// The headings while the data are old (ui_audit.md, GEN-16): no "triggered" or "waiting for a trigger", no bin width
// or frames averaged, which described the last data; the time plot's heading keeps "free running", the setting.
function staleHeadings() {
    const ti = $("pv-trig").value === "free" ? "free running" : "";
    showLine($("pt-info"), ti);
    put($("pt-info"), "title", ti);
    showLine($("pf-info"), "");
    put($("pf-info"), "title", "");
}

// The time plot's status line (#pt-info, one line in the heading that takes the room left and cuts its text with an
// ellipsis, style.css: text that comes or goes moves nothing): free running, triggered (on a tone's or source's phase
// while the phase trigger is in use) or waiting for a trigger, the frames the gateway missed, and the gateway's
// trigger_note when it falls back (Section 8.10), "Tone 2 does not play: level trigger on output 1.", after the wait
// for the next phase crossing (next_trace_s) when there is one.
function trigStatus(m) {
    const trig = $("pv-trig").value, p = state && state.preview ? state.preview : {};
    let ti = "free running";
    if (trig !== "free") {
        const ge = trigKind(trig) === "gen" ? trigEntry(trig) : null;
        ti = !m.triggered ? "waiting for a trigger" :
            ge && p.trigger_used === "generator" ? `triggered on ${ge.name}'s phase` : "triggered";
    }
    if (m.missed_frames) ti += `, ${fnum(m.missed_frames, 6, 0, false)} frames missed by the gateway`;
    // the wait for the next phase crossing while the last phase-triggered trace is held (next_trace_s, a slow tone):
    // one decimal, whole seconds above 10 s; before the note
    const w = p.next_trace_s;
    if (typeof w === "number" && isFinite(w))
        ti += ` · next phase crossing in ${w > 10 ? Math.round(w) : fixedText(w, 1)} s`;
    if (p.trigger_note) ti += ` · ${p.trigger_note}`;
    showLine($("pt-info"), ti);
    put($("pt-info"), "title", ti);
}

function showOutReadout(m) {
    lastReadout = m;
    const ch = m.channels || [];
    outTable(ch, false);
    showLine($("pv-meas-note"),
        ch.length ? `Measured over the newest ${fnum(m.seconds, 2, 2, false)} s of output.` : "");
    put($("pv-meas-about-i"), "hidden", !ch.length);  // what the largest tone is: in the information bubble
    trigStatus(m);
    if (m.bin_hz) {
        const n = Math.round(outputRate() / m.bin_hz);
        const fi = `${n} points \u00b7 bin ${FftDialog.fmtHz(m.bin_hz)} \u00b7 ` +
            `ENBW ${FftDialog.fmtHz(FftDialog.enbwBins($("pv-window").value) * m.bin_hz)} \u00b7 ` +
            // the count last, in its fixed box, so that "frames" needs no singular (ui_audit.md, REN-5, ACT-5)
            `FFT frames averaged ${fnum(m.segments, 4, 0, false).replace('class="fw"', 'class="fw fw-left"')}`;
        showLine($("pf-info"), fi);
        put($("pf-info"), "title", fi);
    }
}

// ---- messages ------------------------------------------------------------------------------------------------------

function parseFrame(buf) {
    const dv = new DataView(buf);
    const f = {kind: dv.getUint32(0, true), channels: dv.getUint32(4, true), points: dv.getUint32(8, true),
               flags: dv.getUint32(12, true), x0: dv.getFloat64(16, true), dx: dv.getFloat64(24, true)};
    if (f.kind === KIND_OUT_SCOPE || f.kind === KIND_OUT_SPECTRUM)
        f.data = new Float32Array(buf, 32, f.channels * f.points);
    return f;
}

// ---- the output stream's mode and volume -----------------------------------------------------------------------------
// The diagram's top left shows the output stream (showDiagram); its device, mode and rate are chosen in the header's
// Settings dialog (settings.js; framework_plan.md, Section 78).
// the output's mode by the Mode list's name; "ASIO" on an ASIO driver (framework_plan.md, Section 110.19)
const outModeName = s => (!s ? "" : s.asio ? "ASIO" : s.share_mode === "exclusive" ? "Exclusive" : "Shared");
// The output's volume as the system applies it, in the words of the main page's Output panel (app.js, volumeText;
// interfaces.md, Sections 22.1 and 27.4): the level in dB, the slider's position, "slider at 0" below -120 dB, and
// muted; empty where the system gives no volume, so that the line says nothing it does not know (plan Section 105.1).
function outVolumeText(v) {
    if (!v || !v.known) return "";
    const parts = [];
    const dbKnown = Number.isFinite(v.db);
    if (dbKnown && v.db < -120) parts.push("slider at 0");
    else {
        if (dbKnown) parts.push((v.db >= 0 ? "+" : "") + v.db.toFixed(2) + " dB");
        if (Number.isFinite(v.scalar)) parts.push(`slider at ${Math.round(v.scalar * 100)} %`);
    }
    if (v.mute) parts.push("muted");
    return parts.length ? "Volume: " + parts.join(", ") : "";
}

// The Margin bubble's two sentences on ASIO, shown only while the device lists hold an ASIO driver or the output
// runs on one, the rule by which the Settings dialog shows the ASIO Compatible logo (settings.js): Linux, Android
// and a computer without a driver have none (framework_plan.md, Section 110.22).
function showAsioTexts(m) {
    const listed = ["inputs", "outputs"].some(k => ((m.devices || {})[k] || []).some(d => d && d.backend === "asio"));
    put($("d-pmargin-asio"), "hidden", !(listed || !!(m.output && m.output.asio)));
}

function showState(m) {
    state = m;
    if (document.hidden) return;  // kept, and shown when the tab shows again (sendViews)
    // the calibration first, so that this message is shown in its units; a change of the units it allows redraws the
    // page through unitsChanged, which this function then repeats for the rest of the message
    CalUnits.update(m);
    globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only (header.js)
    GenFilter.update(m);  // the generator filters applied (Section 25.5), which the diagram's filter boxes show
    GenMod.update(m);  // the rows' modulation (Section 42.3), which the diagram's modulation boxes show
    showAsioTexts(m);
    showPreviewChannels(m);
    showDiagram(m);
    setTriggerOptions(m);
    previewUnitTexts();  // a new output stream can have outputs without a factor
    if (synced && triggerField()) previewFields();  // or put the trigger on an output of another factor
    if (!synced) {
        const p = m.preview;
        $("pv-span").value = String(p.span);
        // a phase trigger's channel is its fallback's, the output of the last level choice
        if (p.trigger !== "free" && trigEntry(`auto:${p.channel}`)) lastAuto = p.channel;
        const want = p.trigger === "free" ? "free" :
            p.trigger === "generator" ? (p.gen_ref === "mod" ? `gen:mod:${p.gen_number}:${p.gen_part || 0}` :
                                         `gen:${p.gen_ref}:${p.gen_number}`) : `auto:${p.channel}`;
        $("pv-trig").value = trigEntry(want) ? want : trigEntry(`auto:${lastAuto}`) ? `auto:${lastAuto}` : "free";
        $("pv-gphase").value = String(Number.isFinite(p.gen_phase_deg) ? p.gen_phase_deg : 0);
        writeField("pv-level", p.level, trigConv());
        $("pv-nfft").value = String(p.nfft);
        $("pv-window").value = p.window;
        $("pv-avg").value = String(p.average);
        previewFields();
        synced = true;
        sendPreview();  // this page's plot width
    }
    if (lastReadout && !staleSince) trigStatus(lastReadout);  // the gateway's trigger_note as soon as it changes
    showUnitsInfo();
    showDialogs();
    openPending();
    // a plot is drawn again only if this state changed what it shows besides its data (plotKey)
    const due = ["time", "freq"].filter(p => plotKey(p) !== drawnKey[p]);
    if (due.length) requestDraw(due);
}

// The bubble beside Units: how the page converts, and which outputs have no factor and so stay in full scale.
const UNITS_ABOUT = $("units-about").textContent;
function showUnitsInfo() {
    const C = state && state.output ? state.output.channels : 0, sys = CalUnits.system(), none = [];
    if (sys !== "fs") for (let j = 0; j < C; j++) if (CalUnits.offset(j, "output", sys) == null) none.push(j + 1);
    const one = none.length === 1;
    setText($("units-about"), UNITS_ABOUT + (none.length ? ` ${one ? "Output" : "Outputs"} ${none.join(", ")} ` +
        `${one ? "has" : "have"} no calibration factor: ${one ? "its" : "their"} levels stay in dBFS, and the ` +
        "preview in full scale." : ""));
}

// The units chosen, or the calibration in force, changed (units.js): every level, value, limit and plot is shown again
// in the new units at once; the levels themselves, kept in dBFS and FS, do not change, and nothing is sent.
function unitsChanged() {
    if (state) showDiagram(state);
    previewUnitTexts();
    previewFields();
    showUnitsInfo();
    showDialogs();
    // old data stay "-" in the new units (GEN-15); live ones are written again in them
    if (staleSince) outTable(lastReadout && lastReadout.channels ? lastReadout.channels : [], true);
    else if (lastReadout) showOutReadout(lastReadout);
    requestDraw();
}

// The views this page shows (interfaces.md, Section 8, `views`): the output's preview, its trace and its spectrum,
// which also bring the readout (out_readout). While the tab is hidden nothing is drawn or shown, so the preview is not
// asked for, which spares the gateway reading the output for it; the state messages, which still come, are kept and
// not shown (showState). When the tab shows again the newest state is shown, the preview asked for again, whose newest
// trace and spectrum the gateway sends at once, and the plots drawn.
function sendViews() {
    const shown = !document.hidden;
    send({type: "views", scope: false, spectrum: false, spectrogram: false, out_scope: shown, out_spectrum: shown,
          readout: false});
}
document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
        shownAgainAt = Date.now();
        if (state) showState(state);
        requestDraw();
    }
    if (ws && ws.readyState === WebSocket.OPEN) sendViews();
});

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";
    ws.onopen = () => {
        synced = false;
        sendViews();
    };
    ws.onmessage = ev => {
        if (typeof ev.data === "string") {
            const m = JSON.parse(ev.data);
            if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
            else if (m.type === "state") showState(m);
            else if (m.type === "out_readout") {
                if (document.hidden) lastReadout = m;  // one still on its way: kept, not shown
                else showOutReadout(m);
            }
            else if (m.type === "genfilter_view") GenFilter.view(m);
            else if (m.type === "generator_rows_reply") rowsReply(m);
        } else {
            // a trace marks the time plot and a spectrum the spectrum plot, each drawn once in the next animation frame
            // however many came before it (requestPlots); a hidden tab gets no frame, and draws once it shows again
            const f = parseFrame(ev.data);
            if (f.kind === KIND_OUT_SCOPE) {
                timeFrame = f;
                lastPreviewAt = Date.now();
                if (staleSince) checkStale();
                requestDraw("time");
            } else if (f.kind === KIND_OUT_SPECTRUM) {
                specFrame = f;
                requestDraw("freq");
            }
        }
    };
    ws.onclose = () => {
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}

// ---- controls ------------------------------------------------------------------------------------------------------

$("out-counters-reset").addEventListener("click", () => send({type: "counters", action: "reset", streams: "output"}));
// The counters' table is filled while its box is open (showCounters): at once when it is opened.
$("out-box").addEventListener("toggle", () => { if (state && !document.hidden) showCounters(state); });
// Sine moves a source's row to a free tone slot (Section 25.5); another kind stays in the source slot.
$("d-kind").addEventListener("change", () => {
    if ($("d-kind").value === "sine") {
        if (editing !== null) convertRow(editing + 1, "sine");
        return;
    }
    kindFields();
    send(dialogMessage());
});
$("t-kind").addEventListener("change", () => {
    if ($("t-kind").value !== "sine" && toneIndex > 0) convertRow(SOURCES + toneIndex, $("t-kind").value);
});
$("row-add").addEventListener("click", addRow);
// A changed setting goes to the gateway at once: a source that plays changes (with a cross-fade); one that does not
// keeps it for its next start, and the diagram shows it.
["d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-tones", "d-tone-db", "d-level",
 "d-value", "d-duty", "d-phase", "d-length", "d-fade", "d-repeat", "d-period", "d-order", "d-seed", "d-ramp",
 "d-ring", "d-input", "d-gain", "d-pwidth", "d-punit",
 "d-cq", "d-demod", "d-scale", "d-offset"].forEach(id =>
    $(id).addEventListener("change", () => { if (dialogOk()) { send(dialogMessage()); sentDialog(); } }));
// A standard signal fills the multitone's tones and their levels and goes to the gateway; tones or levels typed set
// the list to the signal they hold, or to Custom (Section 123).
// the duty a pulse width gives, shown as it is typed and when the frequency, the unit or the shape changes
for (const id of ["d-pwidth", "d-punit", "d-freq", "d-shape"]) $(id).addEventListener("input", pulseFields);
$("d-shape").addEventListener("change", pulseFields);
$("d-signal").addEventListener("change", () => {
    const key = $("d-signal").value;
    if (MT_SIGNALS[key]) {
        $("d-tones").value = MT_SIGNALS[key].tones.join(" ");
        $("d-tone-db").value = mtRelText(mtSignalRel(key));
    }
    if (dialogOk()) { send(dialogMessage()); sentDialog(); }
});
for (const id of ["d-tones", "d-tone-db"])
    $(id).addEventListener("input", () => {
        $("d-signal").value = mtSignalOf($("d-tones").value, $("d-tone-db").value);
    });
if ($("d-tbl-play")) $("d-tbl-play").addEventListener("change", () => {
    tablePlayFields();
    if (dialogOk()) { send(dialogMessage()); sentDialog(); }
});
if ($("d-tbl-src")) $("d-tbl-src").addEventListener("change", tableSourceFields);
if ($("d-tbl-refresh")) $("d-tbl-refresh").addEventListener("click", refreshArbFiles);
if ($("d-tbl-upload-btn")) $("d-tbl-upload-btn").addEventListener("click", uploadArbFile);
if ($("d-tbl-folder-btn")) $("d-tbl-folder-btn").addEventListener("click", () => {
    const f = $("d-tbl-folder-file").value;
    if (!f) { setArbMsg("Choose a file from the data folder first.", "status-error"); return; }
    postArbJson({mode: "folder", file: f, channel: parseInt($("d-tbl-ch").value, 10) || 0,
                 rate_mode: $("d-tbl-rate").value, normalize: $("d-tbl-norm").checked});
});
if ($("d-tbl-preset-btn")) $("d-tbl-preset-btn").addEventListener("click", () => {
    postArbJson({mode: "preset", preset: $("d-tbl-preset").value, normalize: $("d-tbl-norm").checked});
});
if ($("d-tbl-text-btn")) $("d-tbl-text-btn").addEventListener("click", () => {
    const t = $("d-tbl-text").value;
    if (!t.trim()) { setArbMsg("Enter at least two numeric samples.", "status-error"); return; }
    postArbJson({mode: "text", text: t, normalize: $("d-tbl-norm").checked});
});
["d-tbl-rate", "d-tbl-norm"].forEach(id => {
    if ($(id)) $(id).addEventListener("change", () => {
        if (state && editing !== null && state.sources[editing] && state.sources[editing].table_len > 0) {
            postArbJson({mode: "reprepare", rate_mode: $("d-tbl-rate").value, normalize: $("d-tbl-norm").checked});
        }
    });
});
// File playback (Section 12.1): a changed file, channel, partner, gain or rate goes to the gateway (a row that plays
// takes the gain and routing at once, and another file, channel or partner from where it is); Loop, Play/Pause and the
// slider are the group's transport. The position moves on between the gateway's states.
$("d-str-refresh").addEventListener("click", refreshStreamFiles);
$("d-str-send").addEventListener("click", sendStreamFile);
["d-str-file", "d-str-ch", "d-str-with", "d-str-gain", "d-str-rate"].forEach(id => $(id).addEventListener("change", () => {
    streamKindFields();
    if (dialogOk()) { send(dialogMessage()); sentDialog(); }
}));
$("d-str-loop").addEventListener("change", () => {
    if (editing !== null) send({type: "stream", slot: editing, action: "loop", loop: $("d-str-loop").checked});
});
$("d-str-play").addEventListener("click", () => {
    const s = state && editing !== null ? state.sources[editing] : null;
    if (!s) return;
    if (!streamPlays(s)) { if (dialogOk()) send(Object.assign(dialogMessage(), {on: true})); }
    else send({type: "stream", slot: editing, action: s.stream_paused ? "play" : "pause"});
});
$("d-str-seek").addEventListener("input", () => {
    seekHeld = true;
    const d = streamClock ? streamClock.dur : 0;
    put($("d-str-pos"), "textContent", `${clockText(d * $("d-str-seek").value / 1000)} / ${clockText(d)}`);
});
$("d-str-seek").addEventListener("change", () => {
    seekHeld = false;
    const d = streamClock ? streamClock.dur : 0;
    if (d > 0 && editing !== null)
        send({type: "stream", slot: editing, action: "seek", position_s: d * $("d-str-seek").value / 1000});
});
setInterval(() => { if ($("src-dialog").open && $("d-kind").value === "stream" && !seekHeld) updateStreamClock(); }, 250);
for (const id of DIALOG_FIELDS) if ($(id)) $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; });
// The level typed in volts or in dB (Section 22.6): each field shows what the other was set to, and the level goes to
// the gateway in dBFS.
$("d-level").addEventListener("change", () => voltsFromLevel("d-level", "d-volts"));
$("d-volts").addEventListener("change", () => {
    if (levelFromVolts("d-volts", "d-level", "d-msg") && dialogOk()) { send(dialogMessage()); sentDialog(); }
});
// The rms below the peak follows the level, the shape and the duty as they are changed (after the handlers above,
// which put a level typed in V into the level field).
["d-level", "d-volts", "d-shape", "d-duty"].forEach(id => $(id).addEventListener("change", sourceRmsText));
$("d-shape").addEventListener("change", sourceUnitLabels);  // a square or pulse takes its volts as a peak to peak
$("d-start").addEventListener("click", () => {
    const s = state.sources[editing];
    if (s.on || s.playing) send({type: "source", slot: editing, on: false});
    else if (dialogOk()) send(Object.assign(dialogMessage(), {on: true}));
});
$("d-burst").addEventListener("click", () => { if (dialogOk()) send(Object.assign(dialogMessage(), {burst: true})); });
// Bursts or the pass-through's box unfolded makes the source dialog taller: it stays inside the window.
["d-bursts", "d-pass"].forEach(id => $(id).addEventListener("toggle", () => keepInside($("src-dialog"))));
$("d-close").addEventListener("click", () => $("src-dialog").close());
$("d-pset").addEventListener("click", () => {
    if (!fieldNote("d-pmsg", badFields(["d-platency", "d-plimit"]))) return;
    send({type: "passthrough", margin_ms: parseFloat($("d-pmargin").value), latency_ms: num("d-platency", 0),
          gain_limit_db: num("d-plimit", 0)});
    for (const id of ["d-pmargin", "d-platency", "d-plimit"]) delete $(id).dataset.edited;
});
// A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts the open one, also when the
// focus has gone back to the diagram or the preview (usability review 9). An Escape that closes a dropdown list or
// that a field used first does not.
document.addEventListener("keydown", e => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    for (const id of ["src-dialog", "tone-dialog"]) if ($(id).open) $(id).close();
});
$("src-dialog").addEventListener("close", () => { editing = null; });
["t-freq", "t-level", "t-lock-bin", "t-phase"].forEach(id => $(id).addEventListener("change", () => send(toneMessage())));
// The tone dialog's frequency knob (knob.js; interfaces.md, Section 8.8): each step sends the tone's frequency and
// level marked continuous and without the phase, so that a playing tone's phase runs on through the step and its new
// phase from frame 0 comes back in the state (framework_plan.md, Section 154); at most every 50 ms and the last value
// always sent. The largest frequency is the last millihertz below half the output's rate.
function knobToneMessage() {
    const m = toneMessage({continuous: true});
    delete m.phase_deg;
    return m;
}
const toneKnobSend = Knob.throttle(() => send(knobToneMessage()), 50);
const KNOB_TONE = {
    title: () => `Tone ${toneIndex + 1}: frequency`, input: $("t-freq"), unit: "Hz", decimals: 3, min: () => 1,
    max: () => {
        const fs = outputRateKnown();
        return fs > 0 ? (Math.ceil(fs / 2 * 1000) - 1) / 1000 : 1e6;
    },
    apply() { toneKnobSend(); },
    status: () => (state && curTone() && curTone().on ? "Each step retunes the tone, its phase running on."
                                                      : "The tone is off: each step sets the frequency it starts at."),
};
$("t-freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("t-freq-knob")));

// The level knobs of the tone and source dialogs (knob.js; interfaces.md, Section 8.8): the number the field shows, in
// the unit its label gives (dBFS, dBV, dBu; V rms, V peak or peak to peak), to 0.01 dB or 1 uV; a dB field from 160 dB
// below its largest value, a field in volts from 1 uV. Each step goes the way a typed change goes, at most every 50 ms,
// and the other field of the pair is written from it. A step in volts writes the dB field only (levelFromVolts would
// write the volts field again with four significant figures and undo a step of 1 uV).
function dbFromKnobVolts(vId, lId) {
    const fs = readField(vId, NaN), w = unitFields.get(lId);
    if (isFinite(fs) && w) writeField(lId, fs, w.conv);
    return isFinite(fs);
}
const unitOfLabel = (labId, d) => { const m = /\(([^)]*)\)\s*$/.exec($(labId).textContent); return m ? m[1] : d; };
const nameOfLabel = labId => $(labId).textContent.replace(/\s*\([^)]*\)\s*$/, "");
function levelKnob(id, labId, owner, apply, status) {
    const volts = id.endsWith("volts");
    const top = () => { const v = parseFloat($(id).max); return Number.isFinite(v) ? v : (volts ? 10 : 0); };
    return {title: () => `${owner()}: ${nameOfLabel(labId).toLowerCase()}`, input: $(id),
            unit: () => unitOfLabel(labId, volts ? "V" : "dBFS"), decimals: volts ? 6 : 2,
            min: () => (volts ? 1e-6 : top() - 160), max: top, apply, status,
            // the other form in the dialog's Unit list: dBV for a field in volts; FS or V rms for one in dB
            alt: () => (volts ? Knob.voltsAlt() : Knob.dbAlt(unitOfLabel(labId, "dBFS")))};
}
const toneLevelSend = Knob.throttle(() => send(toneMessage()), 50);
const sourceLevelSend = Knob.throttle(() => { if (dialogOk()) { send(dialogMessage()); sentDialog(); } }, 50);
const toneLevelStatus = () => (state && curTone() && curTone().on ? "Each step changes the tone's level (a short cross-fade)."
                                                                 : "The tone is off: each step sets the level it starts at.");
function sourceLevelStatus() {
    const s = state && editing !== null ? state.sources[editing] : null;
    return s && (s.on || s.playing) ? "Each step changes the source's level (a short cross-fade)."
                                    : "The source is off: each step sets the level it starts at.";
}
const toneName = () => `Tone ${toneIndex + 1}`, sourceName = () => $("d-title").textContent;
const KNOB_LEVELS = {
    "t-level": levelKnob("t-level", "t-level-lab", toneName, () => {
        voltsFromLevel("t-level", "t-volts");
        toneLevelSend();
    }, toneLevelStatus),
    "t-volts": levelKnob("t-volts", "t-volts-lab", toneName, () => {
        if (dbFromKnobVolts("t-volts", "t-level")) toneLevelSend();
    }, toneLevelStatus),
    "d-level": levelKnob("d-level", "d-level-lab", sourceName, () => {
        voltsFromLevel("d-level", "d-volts");
        sourceLevelSend();
        sourceRmsText();
    }, sourceLevelStatus),
    "d-volts": levelKnob("d-volts", "d-volts-lab", sourceName, () => {
        if (dbFromKnobVolts("d-volts", "d-level")) sourceLevelSend();
        sourceRmsText();
    }, sourceLevelStatus),
};
for (const [id, t] of Object.entries(KNOB_LEVELS))
    $(id + "-knob").addEventListener("click", () => Knob.open(t, $(id + "-knob")));
$("t-level").addEventListener("change", () => voltsFromLevel("t-level", "t-volts"));
$("t-volts").addEventListener("change", () => {
    if (levelFromVolts("t-volts", "t-level", "t-msg")) send(toneMessage());
});
$("t-start").addEventListener("click", () => send(toneMessage({on: !curTone().on})));
$("t-close").addEventListener("click", () => $("tone-dialog").close());
// The filter editor (genfilter.js) sends through this page's connection; the filter boxes open it.
// A slot's curve came or went: its row's filter box is drawn again.
GenFilter.init({send, requestEditor: () => requestDraw("editor"),
    thumb: s => rows.forEach((r, i) => { if (r && slotOf(i) === s) showFilterBox(i); })});
// The modulation's dialog (genmod.js) sends through this page's connection; the modulation boxes open it.
GenMod.init({send, carrier: rowCarrier, peak: rowPeak, rate: outputRate,
    rows: () => shown.filter(i => i !== FRA_ROW).map(i => ({slot: slotOf(i), name: rowName(i)})),
    inputs: () => (state && state.input ? state.input.channels : 0)});
["pv-span", "pv-trig", "pv-gphase", "pv-level", "pv-nfft", "pv-window", "pv-avg"].forEach(id => $(id).addEventListener("change", () => {
    previewFields();
    timeFrame = null;
    sendPreview();
    requestDraw();
}));
["pv-nfft", "pv-window", "pv-avg"].forEach(id => $(id).addEventListener("change", () => { specFrame = null; }));
$("pv-vrange").addEventListener("change", () => requestDraw("time"));  // the time plot's range only
$("pv-nfft-pick").addEventListener("click", () => FftDialog.open(PV_FFT, $("pv-nfft-pick")));
$("pv-window-pick").addEventListener("click", () => FftDialog.open(PV_FFT, $("pv-window-pick")));
// The time preview's scale controls in its heading (interfaces.md, Section 9.2): they step Preview settings' Time span
// and Vertical range lists through their 1-2-5 values, and those lists' own handlers send the span and redraw. The
// vertical ranges are those the units in force offer (vrangeValues).
const PV_SPAN_VALUES = listValues($("pv-span"));
refreshTimeX = scaleControl("pv-x", {values: () => PV_SPAN_VALUES, get: () => parseFloat($("pv-span").value),
    set: v => setField($("pv-span"), v), text: v => listText($("pv-span"), v)});
refreshTimeY = scaleControl("pv-y", {values: vrangeValues,
    get: () => $("pv-vrange").value === "auto" ? "auto" : parseFloat($("pv-vrange").value),
    set: v => setField($("pv-vrange"), v), text: v => v === "auto" ? "Auto" : listText($("pv-vrange"), v),
    auto: () => previewAuto ? Math.max(Math.abs(previewAuto.ymin), Math.abs(previewAuto.ymax)) : null});
["pv-xaxis", "pv-fmin", "pv-fmax", "pv-bottom"].forEach(id => $(id).addEventListener("change", () => requestDraw("freq")));
// Folded boxes keep their open state for the page's session (Section 9.1, item 4).
if (typeof sessionStorage !== "undefined") {
    document.querySelectorAll("details[id]").forEach(d => {
        const k = "gen-open:" + d.id;
        if (sessionStorage.getItem(k) !== null) d.open = sessionStorage.getItem(k) === "1";
        d.addEventListener("toggle", () => sessionStorage.setItem(k, d.open ? "1" : "0"));
    });
}

// Units: offered from the outputs' factors only, as an output has no sound pressure (units.js, Section 22.6).
CalUnits.attach($("units"), {kinds: ["output"], warn: $("units-warn")});
CalUnits.onChange(unitsChanged);

kindFields();
toneUnitLabels();
previewUnitTexts();
previewFields();
showOutReadout({channels: []});
buildDiagram(0, [0, FRA_ROW]);
connect();
