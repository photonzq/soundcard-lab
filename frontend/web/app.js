// The page: draws the scope, spectrum and spectrogram that the gateway sends, and sends the settings back
// (notes/framework/interfaces.md, Section 8). The plot area, the axis helpers and the colour variables come from
// plot.js; the spectrogram's colour maps from colormaps.js; the units, physical once a calibration allows them, from
// units.js (Section 22.6).
"use strict";

const $ = id => document.getElementById(id);
const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;
// A scope trace whose values hold m frames before and after its span, m in bits 24 to 31 (interfaces.md, Section 8;
// framework_plan.md, Section 155.11): parseFrame keeps the span as the frame, as every reader takes it, and the whole
// as f.wide for the band-limited curve near the span's ends.
const FLAG_MARGIN = 1 << 20;
const FLAG_CROSS_LINEAR = 4;  // a spectrum's cross row is the signed real part in linear values (Section 96)
const KIND_XY_PERSIST = 9;  // the X-Y window's picture, the layout of kind 7 (interfaces.md, Section 33.5)
const FLAG_MINMAX = 1;  // a scope frame of (minimum, maximum) pairs (gateway/src/main_page.cpp)
const FLAG_ZERO_RUNS = 1 << 16;  // a persistence picture's bytes are zero-run coded (interfaces.md, Sections 8, 24.5)
const FLAG_FADE_ROWS = 1 << 17;  // a persistence picture carries its fade and its rows touched (Section 24.5)
const FLAG_DEFLATE = 1 << 18;    // a persistence picture's bytes are deflated (zlib format) after any zero-run coding
const FLAG_FRAMES_HELD = 1 << 19;  // a picture carries what it holds: frames (X-Y), traces (scope); Sections 24.5, 33.5
const SGRAM_MAX_BYTES = 64 * 1024 * 1024;  // memory for the spectrogram's rows
const SGRAM_MAX_ROWS = 4096;
// The spectrogram's levels as 16-bit integers of SG_DB dB, the header's flag bit 21 (interfaces.md, Section 8;
// framework_plan.md, Section 162, the user's choice): the gateway sends them so and the page keeps them so.
const SG_CDB_FLAG = 1 << 21, SG_DB = 0.01;
// A level in dB coded as the gateway codes it (gateway/src/gw_core.cpp, bin_append_centi_db): to the nearest code,
// half away from zero; NaN and anything below -327.68 dB to -32768, anything above 327.67 dB to 32767.
function sgCode(v) {
    const c = v * 100;
    if (!(c > -32768.5)) return -32768;
    if (c >= 32767) return 32767;
    return c < 0 ? -Math.round(-c) : Math.round(c);
}

let ws = null;
let synced = false;  // controls set from the gateway's first state message
let sourcesFollowed = false;  // the source fields filled from the state at least once (followSource)
let state = null;
let scopeFrame = null, specFrame = null;
// specRaw: the newest spectrum as received; specFrame: as drawn, with the background subtracted while that is on
// (framework_plan.md, Section 172)
let specRaw = null;
// The background of each plot (bgsub.js; framework_plan.md, Section 172): on, the switch pressed; bg, the background
// held (BgSub.finish); measure, the measurement under way: its type and length, the measurement itself once
// the first frame has come (BgSub.start) and the time of the last frame taken; pendingOn, the switch pressed before a background was held; prevBottom, Bottom's entry before the
// background's own was chosen, bottomSet the value of that entry; note, why the subtraction was suspended.
const bgState = {
    spectrum: {on: false, bg: null, measure: null, pendingOn: false, prevBottom: null, bottomSet: null, note: ""},
    spectrogram: {on: false, bg: null, measure: null, pendingOn: false, prevBottom: null, bottomSet: null, note: ""},
};
let bandEnbw;  // bandwidth used by the last band readout
let persistFrame = null;  // the newest persistence picture (interfaces.md, Section 24.4)
let scopeMap = null, specMap = null, sgMap = null;  // the axes as last drawn (cursor readouts)

// ---- plots ----------------------------------------------------------------------------------------------------------

// The spectrum and the spectrogram share the right margin (the spectrogram's colour bar), so that in the waterfall
// orientation their frequency axes line up.
// the two plots that stream paint only their plot areas while their axes stay (keepAxes; interfaces.md, Section 9.9)
const scopePlot = new Plot($("scope"), 14, () => onResize("scope"), {keepAxes: true});
const specPlot = new Plot($("spectrum"), 70, () => onResize("spectrum"), {keepAxes: true});
const sgramPlot = new Plot($("spectrogram"), 70, () => onResize("spectrogram"));
// the spectrogram's slices (Section 51), drawn with their own data
const sliceRowPlot = new Plot($("sg-slice-row"), 10, () => drawMarked.now("spectrogram"));
const sliceBinPlot = new Plot($("sg-slice-bin"), 10, () => drawMarked.now("spectrogram"));
sliceRowPlot.m.l = sliceBinPlot.m.l = 48;
// The scope's and the spectrum's zooms (interfaces.md, Section 9.8, "The scope and the spectrum"): views of what the
// plots receive; a zoom of the scope's time asks for more points (scopePixels).
const scopeZoom = zoomButtons("scope", new Zoom(scopePlot, {onChange: scopeZoomed}));
const specZoom = zoomButtons("spectrum", new Zoom(specPlot, {onChange: () => requestDraw("spectrum")}));
let scopeYKey = null, specXLog = null, specYKey = null;  // what their axes showed when last drawn
function scopeZoomed() {
    requestDraw("scope");
    if (synced && scopePixels() !== sentScopePixels) sendScope();  // more points, or the plot's width again at Home
}
// Zooming (interfaces.md, Section 9.8): the two slices zoom each on its own, with the buttons in the small heading above
// each. The bin slice's time streams: its view is kept in absolute time (drawSlices).
const rowZoom = zoomButtons("sg-slice-row", new Zoom(sliceRowPlot, {onChange: () => requestDraw("spectrogram")}));
const binZoom = zoomButtons("sg-slice-bin", new Zoom(sliceBinPlot, {onChange: () => requestDraw("spectrogram")}));
let rowLog = null, sliceUnit = null;  // what the zoomed axes showed when last drawn

// The frequency axis shared by the spectrum and the spectrogram (plot.js), linear or logarithmic and from the lowest
// to the highest frequency as the Display panel says.
function freqAxis(rate, df) {
    const [lo, hi] = freqLimits($("f-lo"), $("f-hi"));
    return freqAxisOf($("xaxis").value === "log", rate, df, lo, hi);
}

function inputRate() {
    return state && state.input ? state.input.rate : 48000;
}

const inputChannels = () => state && state.input ? state.input.channels : 1;

// ---- physical units (interfaces.md, Section 22.6) ---------------------------------------------------------------------
//
// units.js keeps the page's choice of units and the calibration in force; these wrappers give, per input channel, the
// number that turns the page's full-scale values into the units chosen and the name of that unit, and keep the two
// together: a channel the calibration cannot convert keeps the factor 1 or the offset 0 and the unit FS or dBFS, so
// that a full-scale number never carries a physical unit. Values (the scope's samples, the waveform measurements) take
// v = K x (framework_plan.md, Eq. 75), or the pascals of a microphone channel; levels in dBFS, where a full-scale sine
// reads 0 dBFS (the spectrum, the spectrogram, the peaks, the spectral measurements), add the offset of Eq. (76) or
// (79). Ratios (dBc, THD, THD+N, SINAD, SNR, the crest factor, the cross-spectrum's noise line) stay as they are.
function chanFactor(ch) {  // V/FS or Pa/FS, or null where the channel stays in full scale
    const k = CalUnits.factor(ch, "input");
    return k > 0 && Number.isFinite(k) ? k : null;
}
const linFactor = ch => chanFactor(ch) ?? 1;
const linUnit = ch => chanFactor(ch) === null ? "FS" : CalUnits.SYSTEMS[CalUnits.system()].linear;

function chanOffset(ch) {  // dB added to a level in dBFS, or null where the channel stays in dBFS
    const o = CalUnits.offset(ch, "input");
    return Number.isFinite(o) ? o : null;
}
const lvlOffset = ch => chanOffset(ch) ?? 0;
const lvlUnit = ch => chanOffset(ch) === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level;

// The noise density of the measurements is in dBFS/sqrt(Hz), a full-scale sine's power (0.5 FS^2) in 1 Hz as 0 dB
// (framework_plan.md, Section 60), the reference of the spectrum's levels: it takes the level's offset of Eq. (76) or
// (79) as a level does, giving dB relative to 1 V/sqrt(Hz) (0.7746 V/sqrt(Hz) for dBu, 20 uPa/sqrt(Hz) for dB SPL). In
// V/sqrt(Hz) or Pa/sqrt(Hz) it is K 10^(L/20) / sqrt 2, the rms of a full-scale sine being 1/sqrt 2 FS.
const densConverts = ch => CalUnits.system() !== "fs" && chanOffset(ch) !== null;
const densOffset = ch => densConverts(ch) ? chanOffset(ch) : 0;
const densUnit = ch => densConverts(ch) ? lvlUnit(ch) + "/√Hz" : "dBFS/√Hz";

// The spectrum's density view (framework_plan.md, Section 60): dBFS/sqrt(Hz), a full-scale sine's power in 1 Hz as
// 0 dB. A value in dBFS per bin less 10 log10 of the window's noise bandwidth in Hz (ENBW in bins times the bin width)
// is the density of broadband noise, the same whatever the FFT length and window; a tone reads lower by that amount.
// The page converts what it draws and shows; the engine and the gateway keep dBFS per bin, so the measurements, the
// band power and the peak finding are untouched. The cross-spectrum takes the same shift, as it scales as a power.
const densityView = () => $("spec-units").value === "density";
const densityShift = (enbwBins, binHz) =>
    densityView() && enbwBins > 0 && binHz > 0 ? -10 * Math.log10(enbwBins * binHz) : 0;
const perHz = unit => densityView() ? unit + "/√Hz" : unit;
// The scale's top in the density view: a full-scale sine's density rounded up to 10 dB, so the grid keeps round labels.
const densityTop = shift => shift ? 10 * Math.ceil(shift / 10 - 1e-9) + 0 : 0;  // + 0: no -0

// ---- the linear level axis (framework_plan.md, Section 96) ----------------------------------------------------------
// On a linear axis a level L in the units shown is drawn as its rms amplitude A = A_ref 10^(L/20) (plan Eq. 364):
// A_ref is 1/sqrt 2 FS for dBFS (a full-scale sine, 0 dBFS, has an rms of 1/sqrt 2 FS), 1 V for dBV, sqrt 0.6 V for
// dBu and 20 uPa for dB SPL; a density keeps its "/√Hz", a level per bin reads "rms". The spectrum and the spectrogram
// each have a Level axis; the readouts, the largest tones, the measurements and Save CSV follow the spectrum's.
const LIN_REF = {"dBFS": ["FS", Math.SQRT1_2], "dBV": ["V", 1], "dBu": ["V", Math.sqrt(0.6)], "dB SPL": ["Pa", 20e-6]};
function linearOf(unit) {
    const i = unit.indexOf("/"), base = i < 0 ? unit : unit.slice(0, i), rest = i < 0 ? " rms" : unit.slice(i);
    const e = LIN_REF[base] || LIN_REF.dBFS;
    return {unit: e[0] + rest, ref: e[1]};
}
const ampOf = (level, ref) => ref * Math.pow(10, level / 20);
const specLinear = () => $("spec-laxis").value === "lin";
const sgLinear = () => $("sg-laxis").value === "lin";
const SUPERSCRIPTS = {"-": "\u207b", "0": "\u2070", "1": "\u00b9", "2": "\u00b2", "3": "\u00b3", "4": "\u2074",
                      "5": "\u2075", "6": "\u2076", "7": "\u2077", "8": "\u2078", "9": "\u2079"};
// The scale and unit for magnitudes about `mag` in a linear unit: the SI prefix for volts and pascals (CalUnits.prefix,
// mV, µV/√Hz), and for full scale below 0.01 a power of ten in steps of three ("×10⁻⁶ FS rms").
function linPrefix(mag, unit, last) {
    if (/^(V|Pa)(\/| |$)/.test(unit)) return CalUnits.prefix(mag, unit, last);
    if (!/^FS/.test(unit) || !(mag > 0) || !Number.isFinite(mag) || mag >= 0.01) return {scale: 1, unit};
    const e = 3 * Math.floor(Math.log10(mag) / 3 + 1e-9);
    return {scale: Math.pow(10, e), unit: "\u00d710" + String(e).replace(/./g, ch => SUPERSCRIPTS[ch]) + " " + unit};
}
// A linear value with its unit, three significant digits in its prefix's scale.
function linText(v, unit) {
    const p = linPrefix(Math.abs(v), unit);
    return `${+(v / p.scale).toPrecision(3)} ${p.unit}`;
}
// A linear value in a box of fixed width with its prefixed unit, for the cursor readouts and the largest tones.
function linCell(v, unit) {
    const p = linPrefix(Math.abs(v), unit), x = v / p.scale;
    return `${fnum(x, 3, x === 0 ? 2 : sigDecimals(x), true)} ${p.unit}`;
}
// The 1-2-5 steps of a linear Top, ascending: from the first step at or above the full-scale amplitude afs down to
// 10^-9 of it, 28 values (plan Section 96.5, C3).
function linSteps(afs) {
    const hi = niceCeil(afs > 0 ? afs * (1 - 1e-9) : Math.SQRT1_2);
    return steps125(hi * 1e-9 * (1 - 1e-9), hi * (1 + 1e-9));
}
// A linear Top list: Auto and the steps in the unit shown, from the largest; the step chosen stays while it is still
// a step, else Auto. The choice is kept in the browser as header.js keeps a list's.
function fillLinTop(id, afs, unit) {
    const sel = $(id);
    if (!sel || typeof Option !== "function" || !sel.replaceChildren) return;
    const steps = linSteps(afs).reverse(), key = steps.join() + "|" + unit;
    if (sel.dataset && sel.dataset.key === key) return;
    if (sel.dataset) sel.dataset.key = key;
    let want = sel.value;
    if (!want || want === "auto") try { want = localStorage.getItem("scm-ui:/:" + id) || "auto"; } catch (_) { /* none */ }
    sel.replaceChildren(new Option("Auto", "auto"), ...steps.map(v => new Option(linText(v, unit), String(v))));
    sel.value = steps.some(v => String(v) === want) ? want : "auto";
}
// Auto's top: the 1-2-5 step at or above the largest value, kept while the values still fit under it and fill at
// least a third of it, so that the axis does not change with every frame (as niceRange keeps a range).
function linAutoTop(max, prev) {
    if (!(max > 0) || !Number.isFinite(max)) return prev || null;
    if (prev && max <= prev * (1 + 1e-9) && max >= prev / 3) return prev;
    return niceCeil(max * (1 + 1e-6));
}

// The unit of an axis or a table row that several channels share: their common unit, or, where the calibration
// converts some channels and not others, each channel's own, so that the channel left in full scale says so.
// Only the channels a plot shows (shows(c), the tickboxes beside Scope and Spectrum) name their units: a channel
// unticked is not drawn, so its unit ("Ch 3 FS") would say nothing; with none ticked, every channel's.
const chanRows = (n, unitOf, shows = () => true) => {
    const all = Array.from({length: Math.max(1, n)}, (_, c) => c), on = all.filter(c => shows(c));
    return (on.length ? on : all).map(c => [`Ch ${c + 1}`, unitOf(c)]);
};
const commonUnit = rows => new Set(rows.map(r => r[1])).size === 1 ? rows[0][1] : null;
const sharedUnit = rows => commonUnit(rows) ?? rows.map(([name, unit]) => `${name} ${unit}`).join(", ");
const unitChoices = rows => [...new Set(rows.map(r => r[1]))].join(" or ");  // a scale list's short form

// Decimals for a value of a channel whose full scale is k units: as many below full scale as the full-scale readouts
// show (dec, for k = 1), so that with dec = 4 a channel of 2 V/FS shows 0.1 mV and one of 10 mV/FS 1 uV.
const unitDecimals = (k, dec = 4) => Math.max(0, dec - Math.floor(Math.log10(k) + 1e-9));

// SI prefixes on values in volts or pascals (units.js, CalUnits.prefix): 2 mV, not 0.002 V. A value shown with a
// prefix of scale s keeps the resolution its decimals gave in the plain unit, so it takes log10(s) decimals fewer
// (three fewer in mV, six in µV), and none below zero. FS, the dB units and ratios take no prefix (scale 1), so that
// full scale reads exactly as before.
const prefixDecimals = (dec, scale) => Math.max(0, dec + Math.round(Math.log10(scale)));

// The SI prefixes of a measurements row: for each unit among its channels, that of the largest magnitude among the
// channels in that unit, so that the channels of one row read in one prefix ("RMS (mV)"). The scale shown last for
// the row is kept from 0.9 of it up to the next prefix (CalUnits.prefix), and while no channel has a value, so that
// a value falling just below a decade does not switch the row between mV and µV at every readout. key names the row;
// values are in the units of `units` (V, Pa, FS, ...), null where a channel has none.
const rowScales = new Map();
function rowPrefixes(key, units, values) {
    const byUnit = {};
    for (const u of new Set(units)) {
        const mags = values.filter((v, c) => units[c] === u && Number.isFinite(v)).map(v => Math.abs(v));
        const m = mags.length ? Math.max(...mags) : 0, k = key + "|" + u, last = rowScales.get(k);
        byUnit[u] = m > 0 ? CalUnits.prefix(m, u, last) : CalUnits.prefix(last || 0, u);
        rowScales.set(k, byUnit[u].scale);
    }
    return units.map(u => byUnit[u]);
}

// Four significant figures for a value with a prefix (the noise density in V/√Hz), as the full-scale density's
// scientific notation gives them (sciText with three decimals); at most six decimals for a channel far below the
// row's largest.
const sigDecimals = v => Math.min(6, Math.max(0, 3 - Math.floor(Math.log10(Math.abs(v)) + 1e-9)));

// The scope's vertical range in the units chosen. The side panel's list keeps its values, +-1 FS down to +-0.001 FS
// in steps of 1, 2 and 5, which header.js keeps across reloads. In volts or pascals each place in the list stands for
// the value as many 1-2-5 steps below the top, the nice value at or above the largest factor of the converted
// channels (a full-scale peak, K V): the list's top still shows a full-scale trace whole, every range is a round
// number of the unit for the axis's labels, and the list keeps its ten steps. With no channel converted the list
// keeps its full-scale meaning. Channels the calibration cannot convert are drawn in FS on the same axis and named so.
const scopeChannels = () => scopeFrame ? scopeFrame.channels : inputChannels();

// The channels a plot shows (README, Display): a tickbox per input channel beside the plot's name in the Display panel
// (channelTicks, plot.js; channels 1 and 2 until a box is ticked, framework_plan.md, Section 68), kept in the browser
// per page under `<name>-hidden` (the channels unticked, from 0), as the plots' layout is.
const PLOT_STORE = {get: k => recalled(k), set: (k, v) => remember(k, v)};

// The scope's: a channel unticked is not drawn, not counted in Auto's range and left out of the persistence picture.
// Its trigger stays; its column in the Measurements tables goes when the spectrum does not show it either.
const scopeTicks = channelTicks("scope", "scope", () => {
    persistCache = null;  // the picture painted again without the channel
    requestDraw("scope");
    redrawReadout();
}, PLOT_STORE);
const scopeShows = scopeTicks.shows;
const scopeChannelBoxes = scopeTicks.build;

// The spectrum's: a channel unticked is not drawn, in the octave bands too, nor listed in the largest-tones line. The
// cross-spectrum row keeps its own box (Cross, in the Spectrum panel), and the cursor's readout keeps every channel.
// The Measurements tables show the channels the scope or the spectrum shows (Section 68).
const specTicks = channelTicks("spec", "spectrum", () => {
    requestDraw("spectrum");
    redrawReadout();
}, PLOT_STORE);
const specShows = specTicks.shows;

// The picture of a plot (capture.js; framework_plan.md, Section 170.7, the user's request): each plot's settings and
// what it shows, as two lines of the bar above the picture, from the page's own fields and channel boxes (not from the
// Display panel's summaries, which wait for the gateway's state). The FFT's ENBW as the summaries give it: the
// window's in bins times the input's rate over the length, left out while the rate is not known.
function shownChannels(shows, n) {
    const on = [];
    for (let ch = 0; ch < n; ch++) if (shows(ch)) on.push(`Ch ${ch + 1}`);
    const of = `of ${n} input${n === 1 ? "" : "s"}`;
    return on.length ? `${on.join(", ")} (${of})` : `no channel (${of})`;
}
const inputCount = () => (state && state.input && state.input.channels) || 0;
function fftText(t) {
    const n = parseInt(t.length.value, 10), rate = t.rate();
    const enbw = rate > 0 && n > 0 ? ` · ENBW ${FftDialog.fmtHz(FftDialog.enbwBins(t.window.value) * rate / n)}` : "";
    return `${t.length.value} points · ${optText(t.window.id)}${enbw}`;
}
scopePlot.captureInfo = () => {
    const n = scopeFrame ? scopeFrame.channels : inputCount();
    const type = $("ttype").value, kind = `${optText("ttype")} trigger`, on = ` on Ch ${trigChannel() + 1}`;
    const trigger = $("tmode").value === "free" ? "free running, no trigger" :
        type === "edge" ? `${kind}, ${optText("tslope").toLowerCase()} at ${$("tlevel").value} FS${on}` :
        type === "window" ? `${kind}, ${$("twlow").value} to ${$("twhigh").value} FS${on}` :
        type === "generator" ? kind : kind + on;
    const settings = [`span ${optText("span")}`, `${optText("tmode")} mode`, trigger];
    if (state && state.scope && state.scope.run_state && state.scope.run_state !== "running")
        settings.push(state.scope.run_state);
    const shown = [shownChannels(scopeShows, n)];
    const [savg, savgBy] = $("savg").value.split(":");
    if (savg !== "off")
        shown.push(`triggered average, ${optText("savg").toLowerCase()}` +
                   (savgBy === "count" ? ` (${$("savg-count").value})` : ""));
    if ($("persist").value !== "off") shown.push(`persistence of ${optText("persist")}`);
    return {settings: settings.join(" · "), shown: shown.join("; ")};
};
specPlot.captureInfo = () => {
    const f = specFrame, n = f ? f.channels - ((f.flags & FLAG_CROSS) ? 1 : 0) : inputCount();
    const [average, lengthBy] = $("avg").value.split(":");
    const label = AVG_TEXT[$("avg").value] || optText("avg").toLowerCase();
    const kind = label.replace(", a number of FFT frames", "").replace(", a duration", "");
    const avg = average === "none" ? "no averaging" :
        lengthBy === "count" ? `averaging ${kind}, ${$("avg-count").value} FFT frames` :
        lengthBy === "seconds" ? `averaging ${kind}, ${$("avg-seconds").value} s` : `averaging ${label}`;
    const parts = [fftText(FFT_TARGETS.spectrum), `overlap ${optText("overlap").toLowerCase()}`, avg];
    if ($("rta-on").checked) parts.push(`${optText("rta-bands")} bands`);
    if ($("spec-triggered").checked) parts.push("triggered");
    const shown = [shownChannels(specShows, n)];
    if ($("cross").value !== "off")
        shown.push($("cross-sum").textContent.replace(/^Cross-spectrum: /, "cross-spectrum, "));
    if (bgState.spectrum.on && bgState.spectrum.bg) shown.push(bgCaptureText("spectrum"));  // Section 172
    return {settings: parts.join(" · "), shown: shown.join("; ")};
};
sgramPlot.captureInfo = () => {
    const ch = (parseInt($("sg-chan").value || "0", 10) || 0) + 1, n = inputCount();
    const st = bgState.spectrogram, bgText = st.on && st.bg ? "; " + bgCaptureText("spectrogram") : "";  // Section 172
    return {settings: fftText(FFT_TARGETS.spectrogram),  // the time shown is in its heading
            shown: `Ch ${ch}${n ? ` (of ${n} input${n === 1 ? "" : "s"})` : ""}${bgText}`};
};

// The mini legend at a plot's top left, as the Lock-in's strip chart has it: [text, colour variable] per trace drawn.
function plotLegend(P, entries) {
    const c = P.ctx;
    c.font = FONT;
    c.textAlign = "left";
    c.textBaseline = "top";
    let widest = 0;
    entries.forEach(([text, colour], k) => {
        c.fillStyle = cssVar(colour);
        c.fillText(text, P.m.l + 8, P.m.t + 6 + 16 * k);
        const tm = c.measureText(text);
        widest = Math.max(widest, tm && tm.width ? tm.width : 7 * text.length);
    });
    if (entries.length) P.legendRight = P.m.l + 8 + widest;  // "zoomed" goes right of it (plot.js, zoomedMark)
}


function scopeScale() {
    const fs = listValues($("vrange"));  // ascending
    const ks = Array.from({length: scopeChannels()}, (_, c) => chanFactor(c)).filter(k => k !== null);
    const top = ks.length ? niceCeil(Math.max(...ks)) : 1;
    return {fs, phys: steps125(top / 1e4, top).slice(-fs.length), top};
}

// A value of the list as the half range it draws, in the units of the scope's axis.
function scopeRangeOf(v) {
    const {fs, phys, top} = scopeScale();
    const i = fs.findIndex(x => Math.abs(x - v) <= 1e-9 * x);
    return i >= 0 && i < phys.length ? phys[i] : v * top;
}

// The reverse, for the scale control's steps from the range Auto drew: a half range in the axis's units as a place in
// the list, between the two values around it.
function scopeListOf(h) {
    const {fs, phys} = scopeScale();
    if (!(h > 0) || phys.length !== fs.length) return h > 0 ? h : null;
    const i = phys.findIndex(x => x >= h * (1 - 1e-9));  // the first value at or above h
    if (i < 0) return fs[fs.length - 1] * h / phys[phys.length - 1];  // above the list
    if (phys[i] <= h * (1 + 1e-9)) return fs[i];  // on a value
    if (i === 0) return fs[0] * h / phys[0];  // below the list
    const u = Math.log(h / phys[i - 1]) / Math.log(phys[i] / phys[i - 1]);
    return fs[i - 1] * Math.pow(fs[i] / fs[i - 1], u);
}

const scopeUnitRows = () => chanRows(scopeChannels(), linUnit, scopeShows);
const trigChannel = () => parseInt($("tchan").value || "0", 10) || 0;

// The SI prefix of the scope's vertical axis, {scale, unit}: that of the largest magnitude of the range drawn (ymin to
// ymax), so that +-2 mV reads 2 mV and not 0.002 V, and the axis's labels, the cursor's readout and the vertical
// range's text all read in it. Only an axis whose channels share one unit takes a prefix. Where the calibration
// converts some channels and not others, one number on the axis is volts or pascals for one channel and full scale
// for another; a prefix would scale the full-scale reading as well, so such an axis keeps its numbers in the plain
// unit (unit null), and the readouts that name each channel's unit give each its own prefix.
function scopeAxisPrefix(ymin, ymax) {
    const u = commonUnit(scopeUnitRows());
    return u ? CalUnits.prefix(Math.max(Math.abs(ymin), Math.abs(ymax)), u) : {scale: 1, unit: null};
}

// The spectrum's scale in the units chosen. The side panel's Bottom of the scale keeps its full-scale value, the range
// below the top; the top moves from 0 dBFS to the largest full-scale level among the converted channels (a full-scale
// sine), rounded up to a multiple of 10 dB, so that the grid keeps round labels and every converted channel's full
// scale stays in view.
function levelTop(offsets) {
    const known = offsets.filter(o => o !== null);
    return known.length ? 10 * Math.ceil(Math.max(...known) / 10 - 1e-9) + 0 : 0;  // + 0: no -0
}

// The cross-spectrum of channels a and b grows as K_a K_b, so its level takes the mean of their offsets; it stays in
// dBFS unless both convert.
function crossOffset() {
    const p = state && state.spectrum && state.spectrum.pair ? state.spectrum.pair : [0, 1];
    const a = chanOffset(p[0]), b = chanOffset(p[1]);
    return a === null || b === null ? null : (a + b) / 2;
}

function specScale() {
    const f = specFrame, cross = !!(f && (f.flags & FLAG_CROSS));
    const n = f ? f.channels - (cross ? 1 : 0) : inputChannels();
    const rows = chanRows(n, c => perHz(lvlUnit(c)), specShows);
    if (cross) rows.push(["Cross", perHz(crossOffset() === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level)]);
    const shift = specShift(f);
    return {top: levelTop(Array.from({length: n}, (_, c) => chanOffset(c))) + densityTop(shift), rows, shift};
}

// The spectrum's linear axis (Section 96): the rows' linear units, each row's reference, the full-scale amplitude of
// Top's list, Top (the list's step, or Auto's from the data shown) and the baseline, zero or -Top while the signed
// cross row is drawn. specLinTop fills the list; specLinMax gives the largest amplitude drawn.
let specAutoTop = null;
function specLinTop(sc, f) {
    const cross = !!(f && (f.flags & FLAG_CROSS)), crossRow = cross ? f.channels - 1 : -1;
    const n = f ? f.channels : inputChannels();
    const unitOf = ch => perHz(ch === crossRow ?
        (crossOffset() === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level) : lvlUnit(ch));
    const refs = Array.from({length: Math.max(1, n)}, (_, ch) => linearOf(unitOf(ch)).ref);
    const rows = sc.rows.map(([name, u]) => [name, linearOf(u).unit]);
    const unit = commonUnit(rows) ?? (rows.length ? rows[0][1] : "FS rms");
    const afs = ampOf(sc.top, linearOf(sc.rows.length ? sc.rows[0][1] : "dBFS").ref);
    fillLinTop("ytop-lin", afs, unit);
    return {rows, refs, unit, afs, crossRow};
}
// Auto and the bar painter need the same integrated levels. Keep them for this draw only,
// before calibration and clipping, so a zoom does not change the bands or Auto's range.
function spectrumBands(f, fmin) {
    const rows = [], enbw = spectrumEnbw(), density = densityView();
    const b = parseInt($("rta-bands").value, 10) || 3;
    return ch => {
        if (rows[ch]) return rows[ch];
        const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
        const bands = octaveBands(f, d, enbw, b, fmin);
        if (density) for (const q of bands) q.db -= 10 * Math.log10(q.fhi - q.flo);
        rows[ch] = bands;
        return bands;
    };
}
// Auto sees the home range, including peaks outside the zoom. Cache raw maxima
// only, so changes of visibility, units, reference or density still take effect.
function spectrumMaximum(f, ax, ch, signed) {
    let s = f.maxima;
    if (!s || s.lo !== ax.fmin || s.hi !== ax.fmax) {
        const [first, end] = spectrumWindow(f, ax);
        f.maxima = s = {lo: ax.fmin, hi: ax.fmax, first, end, tops: []};
    }
    if (s.tops[ch] !== undefined) return s.tops[ch];
    let top = -Infinity;
    for (let i = s.first; i < s.end; i++) {
        const v = signed ? 10 * Math.log10(Math.abs(f.crossLin[i]) || 1e-300) : f.data[ch * f.points + i];
        if (v > top) top = v;
    }
    s.tops[ch] = top;
    return top;
}
function specLinMax(f, ax, L, shift, bandsOf) {
    if (!f) return 0;
    let max = 0;
    for (let ch = 0; ch < f.channels; ch++) {
        const cross = ch === L.crossRow;
        if (cross ? bandsOf : !specShows(ch)) continue;
        const offset = cross ? (crossOffset() ?? 0) : lvlOffset(ch), ref = L.refs[ch] ?? Math.SQRT1_2;
        if (bandsOf) {
            for (const q of bandsOf(ch)) {
                if (q.fhi < ax.fmin || q.flo > ax.fmax) continue;
                max = Math.max(max, ampOf(q.db + offset, ref));
            }
            continue;
        }
        const o = offset + shift;
        const top = spectrumMaximum(f, ax, ch, cross && f.crossLin);
        if (top > -299) max = Math.max(max, ampOf(top + o, ref));
    }
    return max;
}
function specLinAxis(sc, f, ax, bandsOf) {
    const L = specLinTop(sc, f);
    L.signed = !!(f && f.crossLin) && !$("rta-on").checked;
    const chosen = Number($("ytop-lin").value);
    if (chosen > 0) L.top = chosen;
    else {
        specAutoTop = linAutoTop(specLinMax(f, ax, L, sc.shift, bandsOf), specAutoTop);
        L.top = specAutoTop || niceCeil(L.afs);
    }
    L.bottom = L.signed ? -L.top : 0;
    return L;
}

// The spectrum's density shift (densityShift): the window's ENBW in bins from the settings in force, the bin width
// from the frame shown or the settings.
const specShift = f => densityShift(spectrumEnbw(), f ? f.dx : (state && state.spectrum && state.spectrum.bin_hz) || 0);

let lastScopeY = {ymin: -1, ymax: 1};
let scopeAuto = null;  // the automatic range last drawn, kept while it still fits (niceRange)
let refreshScopeX = () => {}, refreshScopeY = () => {};  // the scale controls in the heading, set at the end of the file
let dragTrig = null;  // null, "tlevel", "twlow", or "twhigh"
let dragTrigLastSend = 0;

function scopeYBounds(frame) {
    const mode = $("vrange").value;
    if (mode !== "auto") {
        scopeAuto = null;
        const vr = scopeRangeOf(parseFloat(mode) || 1);  // in the axis's units (scopeScale)
        return {ymin: -vr, ymax: vr};
    }
    scopeAuto = scopeAutoRange(frame);
    return scopeAuto;
}

// Auto's range holds the traces as drawn: each channel's samples times its factor (interfaces.md, Section 22.6).
function scopeAutoRange(frame) {
    const none = () => { const vr = scopeRangeOf(1); return scopeAuto || {ymin: -vr, ymax: vr}; };
    if (!frame || !frame.data || frame.data.length === 0) return none();
    let lo = Infinity, hi = -Infinity;
    const d = frame.data, n = frame.points || d.length, nch = frame.channels || 1;
    for (let ch = 0; ch < nch; ch++) {
        if (!scopeShows(ch)) continue;  // Auto holds the channels shown
        const k = linFactor(ch), end = Math.min(d.length, (ch + 1) * n);
        for (let i = ch * n; i < end; i++) {
            const v = d[i] * k;
            if (v < lo) lo = v;
            if (v > hi) hi = v;
        }
    }
    if (!isFinite(lo) || !isFinite(hi)) return none();
    return niceRange(lo, hi, 8, scopeAuto);  // 8 grid steps, as drawScope draws them
}

// The trigger level's decimals (the owner's decision, usability review 9): they follow the vertical range in force,
// so that half the range holds at least a thousand steps: 3 decimals on +-1 FS, 4 on +-0.5 to +-0.1, 5 on +-0.05
// and +-0.01, 6 on +-0.001, at most 7. A value set more finely keeps its own decimals, so that showing it never
// rounds a setting. The range is the Vertical range chosen, or with Auto the range last drawn. The trigger's fields
// stay in full scale, as the engine takes them, so a range drawn in volts or pascals counts in the full scale of the
// trigger channel (its factor; interfaces.md, Section 22.6).
function levelRange() {
    const v = parseFloat($("vrange").value);
    return (v > 0 ? scopeRangeOf(v) : (lastScopeY.ymax - lastScopeY.ymin) / 2) / linFactor(trigChannel());
}

function rangeDecimals() {
    return Math.min(7, Math.max(3, Math.ceil(3 - Math.log10(levelRange()) - 1e-9)));
}

// the fewest decimals (up to 7) that give v back, allowing for a value that went through single precision
function valueDecimals(v) {
    for (let k = 0; k < 7; k++) if (Math.abs(v - Math.round(v * 10 ** k) / 10 ** k) < 5e-9 + 1e-7 * Math.abs(v)) return k;
    return 7;
}

const levelDecimals = v => Math.max(rangeDecimals(), Number.isFinite(v) ? valueDecimals(v) : 0);
const levelText = v => fixedText(v, levelDecimals(v));

// The fields' step, so that their arrows move by one shown digit and the browser takes the value shown as valid.
function levelSteps() {
    for (const id of ["tlevel", "twlow", "twhigh", "thyst"]) {
        const step = String(10 ** -levelDecimals(num(id, 0)));
        if ($(id).step !== step) $(id).step = step;
    }
}

// The empty plots' text: "input silent" while the gateway says the input gives only zeros, "no data" otherwise
// (ui_audit.md, REN-3).
let inputSilent = false;
const noDataText = () => (inputSilent ? "input silent" : "no data");

// Restrict ordinary sample paths only. Allow for dots, stroke joins and a
// neighbouring segment outside either clip edge. Pair times are bin centres.
// The fractional trigger offset belongs to the trace, not the displayed axis.
function scopeSampleRange(f, t0, span, pw) {
    if (!(f.dx > 0 && pw > 0)) return null;
    const stride = f.flags & 1 ? 2 : 1, offset = stride === 2 ? 0.5 : 0;
    const pad = 6 * span / pw;  // CSS pixels at the one-pixel line width
    const lo = Math.floor((t0 - pad - f.x0) / f.dx - offset) - 1;
    const hi = Math.ceil((t0 + span + pad - f.x0) / f.dx - offset) + 2;
    return [Math.max(0, lo * stride), Math.min(f.points, hi * stride)];
}

function drawScope() {
    const P = scopePlot, c = P.ctx;
    refreshScopeX(); refreshScopeY();  // the heading stays in step with the side panel, the plot minimized or not
    // the vertical range's box is cut with an ellipsis where its text is longer ("±0.002 V or FS"), the text its title
    // (ui_audit.md, MAIN-20)
    if ($("scope-y-val").title !== $("scope-y-val").textContent) $("scope-y-val").title = $("scope-y-val").textContent;
    if (!P.visible) return;
    const home = scopeYBounds(scopeFrame);
    const spanHome = parseFloat($("span").value), x0Home = -parseFloat($("tpos").value) * spanHome;
    // The view (Section 9.8): the time from the trigger over the span and the vertical range unless zoomed; another
    // unit on the axis drops the y view (the scale controls drop their axis's view). The cursor, the trigger's lines
    // and the persistence picture's level range follow the axes as drawn (scopeMap, lastScopeY).
    const yKey = sharedUnit(scopeUnitRows());
    if (scopeYKey !== null && scopeYKey !== yKey) scopeZoom.reset("y");
    scopeYKey = yKey;
    const view = scopeZoom.view({x: [x0Home, x0Home + spanHome], y: [home.ymin, home.ymax]});
    const [ymin, ymax] = view.y;
    const yp = scopeAxisPrefix(ymin, ymax);  // the axis's labels in mV for a range of +-2 mV
    let yValues, yLabels;
    if (view.yZoomed) {  // a 1-2-5 step over the view, every line labelled
        const t = linearTicks(ymin, ymax, 8);
        yValues = t.values;
        yLabels = t.values.map(v => fmt(v / yp.scale, t.step / yp.scale));
    } else {
        const ystep = (ymax - ymin) / 8;
        const tick = yTickText(ymin, ystep, yp.scale);
        yValues = Array.from({length: 9}, (_, i) => ymin + i * ystep);
        yLabels = Array.from({length: 9}, (_, i) => i % 2 === 0 ? tick(i) : null);
    }
    // the left margin holds the widest label, at least the usual 60 px ("-0.00010" is wider; MAIN-17 (d)), and is
    // kept while the axis shows the same unit and range setting (Section 9.9), so that Auto's range following the
    // traces does not move the plot area
    P.m.l = labelMargin(P, yLabels, 60, `${yKey}|${$("vrange").value}|${view.yZoomed ? "zoom" : "home"}`);
    P.begin();
    lastScopeY = {ymin, ymax};
    levelSteps();
    const span = view.x[1] - view.x[0];
    // The axis starts at the trigger position set, not at the trace's first frame: the engine interpolates the
    // crossing between two frames and gives the trace's own x0 to the fraction of a frame (trigger.h), so the trace,
    // drawn at its x0, moves by that fraction and its crossing stays on t = 0, while the axis, the t = 0 line and the
    // grid stand still. Taken from the trace, the axis would cancel the fraction and the t = 0 line would wander by up
    // to one frame instead.
    const x0 = view.x[0];
    const timeAxis = Engineering.time(span), xs = 1 / timeAxis.scale, xUnit = timeAxis.unit;
    scopeMap = {x0, span, ymin, ymax, xs, xUnit, yp, frame: scopeFrame};
    const X = t => (t - x0) / span * P.pw;
    const Y = v => (ymax - v) / (ymax - ymin) * P.ph;
    // grid lines at the multiples of a tenth of the span counted from the trigger (t = 0), labels on the even ones,
    // so that 0 is labelled whatever the trigger position (ui_audit.md, REN-1)
    const tenth = view.xZoomed ? niceStep(span, 10) : span / 10;  // zoomed: a 1-2-5 step, labelled every other line
    for (let k = Math.ceil(x0 / tenth - 1e-9); k <= Math.floor((x0 + span) / tenth + 1e-9); k++)
        P.gridX(X(k * tenth), k % 2 === 0 ? fmt(k * tenth * xs, tenth * xs) : null);
    for (let i = 0; i < yValues.length; i++) P.gridY(Y(yValues[i]), yLabels[i]);
    P.clip();
    // The zero lines, a grey a little darker than the grid, so that they guide the eye without drawing it: y = 0
    // whenever the vertical range holds it, and t = 0, the trigger time, when the scope triggers.
    c.strokeStyle = cssVar("--zero");
    c.lineWidth = 1;
    const zy = ymin < 0 && ymax > 0 ? lineAt(P.m.t + Y(0), P.dpr) : null;
    if (zy !== null) {
        c.beginPath(); c.moveTo(P.m.l, zy); c.lineTo(P.m.l + P.pw, zy); c.stroke();
    }
    if ($("tmode").value !== "free") {  // trigger time, and the trigger's level or window
        const tx = lineAt(P.m.l + X(0), P.dpr);
        c.beginPath(); c.moveTo(tx, P.m.t); c.lineTo(tx, P.m.t + P.ph); c.stroke();
        // The trigger's level lines in the same grey (the default level 0 lies on y = 0), in the marker colour only
        // while dragged; their drag handles keep the marker colour, so that the level shows as something to grab.
        c.fillStyle = cssVar("--marker");
        for (const mk of scopeLevelMarks()) {
            if (mk.off) continue;  // drawn at the plot's edge below, outside the clip
            const id = mk.id, ty = lineAt(mk.y, P.dpr);
            c.strokeStyle = cssVar(dragTrig === id ? "--marker" : "--zero");
            c.lineWidth = dragTrig === id ? 2 : 1;
            if (dragTrig === id || ty !== zy) {  // on the zero line's row it would only darken that line
                c.beginPath(); c.moveTo(P.m.l, ty); c.lineTo(P.m.l + P.pw, ty); c.stroke();
            }
            // Small drag handle on the left edge of the trigger level line.
            c.beginPath();
            c.moveTo(P.m.l, ty - 4);
            c.lineTo(P.m.l + 7, ty);
            c.lineTo(P.m.l, ty + 4);
            c.closePath();
            c.fill();
        }
    }
    const picture = persistShown();
    if (picture) drawPersist(P, X, picture);
    if (scopeFrame && !picture) {  // the newest trace, which the persistence picture replaces
        const f = scopeFrame;
        // the Draw list (interfaces.md, Section 9.13): Auto draws the band-limited curve wherever the frame came with
        // the frames beyond the span's ends, which the engine sends with samples (up to two a pixel), and lines where it
        // did not; Auto and dots marks the samples on it; Lines and Dots draw the samples alone
        const mode = $("sdraw").value, curve = (mode === "auto" || mode === "autodots") && !!f.wide && !(f.flags & 1);
        const range = view.xZoomed ? scopeSampleRange(f, x0, span, P.pw) : null;
        for (let ch = 0; ch < f.channels; ch++) {
            if (!scopeShows(ch)) continue;  // a channel unticked beside Scope
            const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
            const k = linFactor(ch);  // v = K x (interfaces.md, Section 22.6)
            const Yk = k === 1 ? Y : v => Y(v * k);
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            if (curve && scopeCurvePath(P, X, Yk, f, ch, x0, x0 + span)) {
                c.stroke();
                if (mode === "autodots") scopePath(P, X, Yk, f, d, true, range);
            } else {
                scopePath(P, X, Yk, f, d, mode === "dots", range);
                c.stroke();
            }
        }
    }
    P.unclip();
    // The mini legend at the plot's top left, as the Lock-in's strip chart has it: each channel drawn, in its colour.
    if (scopeFrame && scopeFrame.channels > 1)
        plotLegend(P, Array.from({length: scopeFrame.channels}, (_, ch) => ch).filter(scopeShows)
            .map(ch => [`Ch ${ch + 1}`, TRACES[ch % TRACES.length]]));
    if ($("tmode").value !== "free") drawOffscreenLevels(P);
    if (!scopeFrame) P.message(noDataText());
    else if (!Array.from({length: scopeFrame.channels}, (_, ch) => ch).some(scopeShows))
        P.message("No channel ticked beside Scope in the Display panel");
    if (state && state.running === false) P.held();
    if (staleSince) P.stale(staleText());
    P.frame(xUnit, yp.unit || sharedUnit(scopeUnitRows()));
    sendPersist();  // the picture follows the plot's size and range
    scopeCursor();  // frame() has now measured the current y unit
}

// ---- the scope's persistence (interfaces.md, Section 24.4) ----------------------------------------------------------
//
// The engine counts every trace into a picture of the plot's size, one per channel over the level range the plot
// shows for it (its axis range over the channel's factor), and sends it as bytes, 255 sqrt(share) (persistence.h). The
// page sends its settings whenever they change, the plot's size and range included, numbered by persistSeq; a picture
// is drawn only while it carries the number of the settings in force.
let persistSeq = 0, persistKey = "";
let persistCache = null;  // {frame, colour, map, scale}: the picture as drawn on persistImage, until another arrives

// With a length in seconds the whole picture fades while no trace comes, by one factor for every pixel. The engine
// publishes a picture only when traces were counted, its bytes b without that fade and the fade F beside them, with
// its rate lambda (Sections 24.4 and 24.5); the page fades it from the moment it came, F(t) = F exp(-lambda t), and
// shows each byte through the colour of index round(b sqrt(F(t))), remapping the 256 entries of the colour tables
// rather than the pixels. The engine's own faded byte would be round(255 sqrt(F s)) for the share s, which lies within
// one step of it (sqrt(F) / 2 before rounding). While the plots are held (Hold plots) the fade stops where it was.
const persistClock = () => (globalThis.performance ? performance.now() : Date.now());  // ms
let persistHeldAt = null;  // the time at which the plots were found held
function persistNow() {
    const now = persistClock();
    if (state && state.running === false) return persistHeldAt === null ? (persistHeldAt = now) : persistHeldAt;
    persistHeldAt = null;
    return now;
}
function persistFade(f, now) {
    return f.rate > 0 ? f.fade * Math.exp(-f.rate * Math.max(0, now - f.arrived) / 1000) : f.fade;
}

function persistChoice() {
    const [by, len] = $("persist").value.split(":");
    return by === "off" ? null : {length_by: by, length: parseFloat(len) || 0};
}

function sendPersist(force) {
    if (!synced || !ws || ws.readyState !== 1) return;
    const P = scopePlot, choice = persistChoice();
    const m = {type: "persist", on: !!choice, count: $("persist-count").value};
    if (choice) {
        Object.assign(m, choice);
        m.width = Math.max(16, Math.floor(P.pw / 4) * 4);
        m.height = Math.max(16, Math.round(P.ph));
        const {ymin, ymax} = lastScopeY;
        m.ranges = Array.from({length: Math.min(8, scopeChannels())}, (_, c) => {
            const k = linFactor(c);
            return [+(ymin / k).toPrecision(9), +(ymax / k).toPrecision(9)];
        });
    }
    const key = JSON.stringify(m);
    if (!force && key === persistKey) return;
    persistKey = key;
    m.seq = ++persistSeq;
    persistFrame = null;
    persistCache = null;
    send(m);
}

// The picture to draw: the newest of the settings in force, while the persistence is on.
function persistShown() {
    const f = persistFrame;
    return f && persistChoice() && f.seq === persistSeq ? f : null;
}

const rgbCache = new Map();
function cssRgb(color) {  // [r, g, b] of a CSS colour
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

// One canvas for all channels, kept from picture to picture while the size stays. Channel colour: the channel's colour
// with opacity v / 255 = sqrt(share). Colour map: the share s = (v / 255)^2 picks the colour of the spectrogram's map,
// with opacity min(1, s / 0.2), so that pixels below a fifth of the brightest fade into the background. Each byte is
// coloured through a table of its 256 colours (persistTable); a pixel that an earlier channel lit too gets the later
// channel's colour over it (persistOver), as drawing one channel's layer over the other's would.
const persistTables = new Map();
function persistTable(colour, mapName, ch) {
    const rgb = colour === "map" ? null : cssRgb(cssVar(TRACES[ch % TRACES.length]));
    const key = colour === "map" ? `map:${mapName}` : `rgb:${rgb.join(",")}`;
    let t = persistTables.get(key);
    if (t) return t;
    const map = COLORMAPS[mapName] || COLORMAPS.viridis, px = new Uint8ClampedArray(4 * 256);
    for (let v = 1; v < 256; v++) {  // byte 0 stays transparent
        const o = 4 * v;
        if (colour === "map") {
            const s = (v / 255) * (v / 255), e = map[Math.min(255, Math.round(s * 255))];
            px[o] = 255 * e[0]; px[o + 1] = 255 * e[1]; px[o + 2] = 255 * e[2];
            px[o + 3] = 255 * Math.min(1, s / 0.2);
        } else {
            px[o] = rgb[0]; px[o + 1] = rgb[1]; px[o + 2] = rgb[2]; px[o + 3] = v;
        }
    }
    t = new Uint32Array(px.buffer);  // the pixels' bytes r, g, b, a in memory order, as ImageData holds them
    persistTables.set(key, t);
    return t;
}

// Colour `top` over colour `below` (both r, g, b, a bytes in memory order, not premultiplied), source-over:
// alpha = a_t + a_b (1 - a_t), each colour component (c_t a_t + c_b a_b (1 - a_t)) / alpha, rounded.
function persistOver(top, below) {
    const at = (top >>> 24) / 255, ab = (below >>> 24) / 255, wb = ab * (1 - at), a = at + wb;
    if (a <= 0) return 0;
    const r = Math.round(((top & 255) * at + (below & 255) * wb) / a);
    const g = Math.round((((top >>> 8) & 255) * at + ((below >>> 8) & 255) * wb) / a);
    const b = Math.round((((top >>> 16) & 255) * at + ((below >>> 16) & 255) * wb) / a);
    return (r | (g << 8) | (b << 16) | (Math.round(255 * a) << 24)) >>> 0;
}

// The canvas and its image, kept between pictures of one size. Only rows first .. end - 1 of the image may be lit: a new
// colouring (a picture, a step of its fade, another colouring) clears those, paints the new picture's lit bytes, which
// all lie in its rows touched (f.rowFirst .. f.rowEnd - 1), and uploads only the union of the two bands, with
// putImageData's dirty rectangle (Section 24.5). The faded tables (one per channel) and the index map are kept too.
let persistImage = null;  // {cv, cx, img, px, first, end, faded}
const persistScale = new Uint8Array(256);  // index i of the colour tables becomes persistScale[i] = round(i sqrt(F))
function persistCanvas(f, now) {
    const colour = $("persist-colour").value, mapName = $("sg-cmap").value;
    const g = Math.sqrt(persistFade(f, now)), m = persistScale;
    for (let i = 0; i < 256; i++) m[i] = Math.round(i * g);
    const c = persistCache;
    if (c && c.frame === f && c.colour === colour && c.map === mapName && c.scale.every((v, i) => v === m[i]))
        return persistImage.cv;
    const n = f.w * f.h, W = f.w;
    if (!persistImage || persistImage.cv.width !== f.w || persistImage.cv.height !== f.h) {
        const cv = document.createElement("canvas");
        cv.width = f.w;
        cv.height = f.h;
        const cx = cv.getContext("2d"), img = cx.createImageData(f.w, f.h);
        persistImage = {cv, cx, img, px: new Uint32Array(img.data.buffer), first: 0, end: 0, faded: []};
    }
    const px = persistImage.px, faded = persistImage.faded;
    // m[255] = 255 only when every index maps to itself (sqrt(F) >= 254.5 / 255): the tables as they are.
    const tables = Array.from({length: f.channels}, (_, ch) => {
        const t = persistTable(colour, mapName, ch);
        if (m[255] === 255) return t;
        const out = faded[ch] || (faded[ch] = new Uint32Array(256));
        for (let i = 0; i < 256; i++) out[i] = t[m[i]];
        return out;
    });
    const oldFirst = persistImage.first, oldEnd = persistImage.end;
    if (oldEnd > oldFirst) px.fill(0, oldFirst * W, oldEnd * W);
    let first = f.rowFirst, end = f.rowEnd;
    // the lit bytes of channel ch from offset `at` of its picture, `count` of them from src[from]
    const paint = (ch, at, src, from, count) => {
        if (!scopeShows(ch)) return;  // a channel unticked beside Scope
        const t = tables[ch];
        for (let j = 0; j < count; j++) {
            const v = src[from + j];
            if (v === 0) continue;
            const k = at + j, below = px[k];
            px[k] = below === 0 ? t[v] : persistOver(t[v], below);
        }
    };
    if (m[255] === 0) {  // faded below half a step: nothing lit
        first = end = 0;
    } else if (f.coded) {  // straight from the zero-run coding: the runs of zeros are skipped, never visited
        const src = f.coded, len = src.length;
        let i = 0, o = 0;
        while (i < len) {
            let z = 0, l = 0, shift = 0, v;
            do { v = src[i++]; z |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
            shift = 0;
            do { v = src[i++]; l |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
            if (i > len || o + z + l > f.channels * n || l > len - i)
                throw new Error("persistence picture: damaged coding");
            o += z;
            for (let k = 0; k < l;) {  // a literal may run on into the next channel's picture
                const ch = Math.floor(o / n), at = o - ch * n, count = Math.min(l - k, n - at);
                paint(ch, at, src, i + k, count);
                // a literal outside the rows touched (none from the engine) widens them, so that it is cleared later
                const r0 = Math.floor(at / W), r1 = Math.floor((at + count - 1) / W) + 1;
                if (r0 < first) first = r0;
                if (r1 > end) end = r1;
                k += count;
                o += count;
            }
            i += l;
        }
    } else {  // the rows touched of each channel: every byte outside them is 0
        for (let ch = 0; ch < f.channels; ch++) paint(ch, first * W, f.bytes, ch * n + first * W, (end - first) * W);
    }
    if (end <= first) first = end = 0;
    const top = oldEnd > oldFirst ? (end > first ? Math.min(first, oldFirst) : oldFirst) : first;
    const bottom = Math.max(end, oldEnd);
    if (bottom > top) persistImage.cx.putImageData(persistImage.img, 0, 0, 0, top, W, bottom - top);
    persistImage.first = first;
    persistImage.end = end;
    persistCache = {frame: f, colour, map: mapName, scale: Uint8Array.from(m)};
    return persistImage.cv;
}

// The picture spans the traces' time from f.x0 over f.w columns of f.dx seconds, and the plot's height. A picture that
// fades with time is drawn again at the next frame the display allows, until its brightest pixel (255 in every
// picture with traces) lies below half a step, round(255 sqrt(F)) = 0, which was the engine's own stop when it sent
// the faded pictures; not while the plots are held.
// While a picture fades with no new one coming (a length in seconds, the input quiet), the page redraws the scope
// only to dim it: at most FADE_REDRAW_MS apart, the ten pictures a second the gateway used to send for it, not at
// every display frame, which would cost a slow computer six times as many scope draws for the same fade.
const FADE_REDRAW_MS = 100;
let persistFadeTimer = 0;
function drawPersist(P, X, f) {
    const c = P.ctx, left = P.m.l + X(f.x0), width = X(f.x0 + f.w * f.dx) - X(f.x0);
    c.save();
    c.imageSmoothingEnabled = true;
    c.drawImage(persistCanvas(f, persistNow()), left, P.m.t, width, P.ph);
    c.restore();
    if (f.rate > 0 && persistScale[255] > 0 && !(state && state.running === false) && !persistFadeTimer)
        persistFadeTimer = setTimeout(() => { persistFadeTimer = 0; requestDraw("scope"); }, FADE_REDRAW_MS);
}

function persistFields() {
    showFields("pers", persistChoice() ? "on" : "");
    persistCount();
}

// The persistence's count of traces in a box of its own in the scope's heading (interfaces.md, Section 24.5;
// ui_audit.md, MAIN-3), while the persistence is on: "-" until its first picture comes, the number in a fixed-width box.
// The count is the traces the picture holds (bit 19; plan Section 81), which rises as traces come and stays level once
// new traces replace old ones; from a gateway without it, the traces counted since the last clear.
function persistCount() {
    const on = !!persistChoice(), el = $("scope-persist");
    if (el.hidden !== !on) el.hidden = !on;
    if (!on) return;
    const pic = persistShown();
    const n = pic && !staleSince ? (pic.framesHeld !== null && pic.framesHeld !== undefined ? pic.framesHeld : pic.records)
                                 : null;
    showIn(el, `persistence of ${fnum(n, 7, 0, false)} traces`);
    el.title = `persistence of ${n === null ? "-" : n} traces`;
}

function spectrumEnbw() {
    if (state && state.spectrum && state.spectrum.enbw_bins > 0) return state.spectrum.enbw_bins;
    return FftDialog.enbwBins($("window").value);
}

// The FFT length and window of the spectrum and the spectrogram, chosen in the dialog of fftdialog.js
// (interfaces.md, Section 8.7). Their lists stay in the page, hidden, as the settings' store; changed() sends them as
// the lists' change events did.
const inputRateKnown = () => (state && state.input && state.input.rate > 0 ? state.input.rate : 0);
const FFT_TARGETS = {
    spectrum: {title: "Spectrum: FFT length and window", length: $("nfft"), window: $("window"),
               changed: () => { sendSpectrum(); showFftPicks(); }, rate: inputRateKnown,
               overlap: () => parseFloat($("overlap").value) || 0, source: "input", frameWord: "frame", place: "left",
               ids: ["nfft-pick", "window-pick", "spec-res"]},
    spectrogram: {title: "Spectrogram: FFT length and window", length: $("sg-nfft"), window: $("sg-window"),
                  changed: () => { sendSpectrogram(); showFftPicks(); }, rate: inputRateKnown,
                  overlap: () => parseFloat($("sg-overlap").value) || 0, source: "input", frameWord: "row", place: "left",
                  ids: ["sg-nfft-pick", "sg-window-pick", "sg-res"],
                  maxRows: $("sg-maxrows"), combine: $("sg-combine")},  // framework_plan.md, Section 156.7
};

// The buttons' text (the length, the window) and the line under them (bin spacing and noise bandwidth).
function putText(el, text, title) {
    if (!el) return;
    const s = String(text ?? "");
    if (el.textContent !== s) el.textContent = s;
    if (title !== undefined) {
        const t = String(title ?? "");
        if (el.title !== t) el.title = t;
    }
}
function setCls(el, cls) {
    if (el && el.className !== cls) el.className = cls;
}

function showFftPicks() {
    for (const t of Object.values(FFT_TARGETS)) {
        const [lengthId, windowId, resId] = t.ids;
        putText($(lengthId), `${t.length.value} points`);
        const winText = optText(t.window.id);
        putText($(windowId), winText, winText);
        putText($(resId), FftDialog.resolutionText(parseInt(t.length.value, 10), t.window.value, t.rate()));
    }
    FftDialog.refresh();
    // in the density view the scale lists' texts carry a top that moves with the window and the FFT length
    if (densityView()) unitLabels(); else refreshSpectralScales();
    if ($("band-on").checked && specFrame && bandEnbw !== spectrumEnbw()) requestDraw("band");
}

// The spectrum's FFT in the plot's right margin under Save CSV (interfaces.md, Section 9.2), each word over its value,
// the pairs a little apart (index.css): points and the length, ENBW and the noise bandwidth; with the octave bands,
// bands and their width, then points; and "triggered" last, alone. The line the heading carried before, with the bin
// width, is the column's title.
function updateSpecInfo() {
    const bin = state && state.spectrum && state.spectrum.bin_hz;
    const trig = $("spec-triggered").checked;
    const n = state && state.spectrum ? state.spectrum.nfft : 0;
    let groups = [], title = "";
    if ($("rta-on").checked) {
        const b = parseInt($("rta-bands").value, 10) || 3;
        groups = [["bands", `1/${b} octave`]].concat(bin ? [["points", String(n)]] : []);
        title = bin ? `1/${b} octave bands \u00b7 ${n} points, bin ${FftDialog.fmtHz(bin)}` : `1/${b} octave bands`;
    } else if (bin) {
        const enbw = FftDialog.fmtHz(spectrumEnbw() * bin);
        groups = [["points", String(n)], ["ENBW", enbw]];
        title = `${n} points \u00b7 bin ${FftDialog.fmtHz(bin)} \u00b7 ENBW ${enbw}`;
    }
    if (trig) {
        groups.push(["triggered"]);
        title = title ? title + ", triggered" : "triggered";
    }
    const box = $("spec-info");
    const html = groups.map(g => "<div>" + g.map(t => `<div>${esc(t)}</div>`).join("") + "</div>").join("");
    if (box.innerHTML !== html) box.innerHTML = html;  // the state comes twice a second: the same lines stay
    box.title = title;
}

// The spectrum's right margin is as wide as the spectrogram's colour bar (the 70 px of specPlot), so that the two
// frequency axes line up in the waterfall orientation. Its column (index.html, spec-side) is placed over the canvas
// from the canvas's top, SPEC_SIDE_GAP clear of the plot area, at each resize of the canvas (onResize).
const SPEC_SIDE_GAP = 6;  // px between the plot area's right edge and the column: 64 px for "1/24 octave" (62 px)
function placeSpecSide() {
    const box = $("spec-side"), c = specPlot.canvas;
    box.style.left = ((c.offsetLeft || 0) + specPlot.w - specPlot.m.r + SPEC_SIDE_GAP) + "px";
    box.style.top = (c.offsetTop || 0) + "px";
    box.style.width = Math.max(0, specPlot.m.r - SPEC_SIDE_GAP) + "px";
}
placeSpecSide();

function rtaFields() {
    showFields("rta", $("rta-on").checked ? "on" : "");
    updateSpecInfo();
}

// Reuse the coordinate map across frames and the path storage across reductions.
// Each accepted frame is a fresh object, even for a spectrum of the same size.
let specColumns, reducedFrame;
const reducedRows = [];
function drawSpectrum() {
    const P = specPlot, c = P.ctx;
    if (!P.visible) return;
    P.begin();
    const rate = inputRate();
    const axHome = freqAxis(rate, specFrame ? specFrame.dx : rate / 8192);
    const bandsOf = specFrame && $("rta-on").checked ? spectrumBands(specFrame, axHome.fmin) : null;
    const sc = specScale(), lin = specLinear() ? specLinAxis(sc, specFrame, axHome, bandsOf) : null;
    const topHome = lin ? lin.top : sc.top + Number($("ytop").value);
    const bottomHome = lin ? lin.bottom : sc.top + Number($("ybottom").value);
    // The view (Section 9.8): the frequency axis and Top to Bottom unless zoomed; another kind of axis drops the x
    // view, another unit the y view (the lists From and To, Top and Bottom drop their axis's view). The cursor, the
    // traces, the octave bands and the band power's shading follow the axis as drawn (specMap).
    const yKey = (lin ? "linear " + (lin.signed ? "signed " : "") : "") + sharedUnit(lin ? lin.rows : sc.rows);
    if (specXLog !== null && specXLog !== axHome.log) specZoom.reset("x");
    if (specYKey !== null && specYKey !== yKey) specZoom.reset("y");
    specXLog = axHome.log;
    specYKey = yKey;
    const view = specZoom.view({x: [axHome.fmin, axHome.fmax], xlog: axHome.log, y: [bottomHome, topHome]});
    const ax = view.xZoomed ? {...axHome, fmin: view.x[0], fmax: view.x[1],
                                frac: f => axisFraction(view.x, axHome.log, f), at: u => axisValue(view.x, axHome.log, u)}
        : axHome;
    const [bottom, top] = view.y;
    specMap = {ax, top, bottom, rows: lin ? lin.rows : sc.rows, lin, frame: specFrame};
    const X = f => ax.frac(f) * P.pw;
    const Y = db => (top - db) / (top - bottom) * P.ph;
    if (view.xZoomed) zoomFrequencyGrid(P, view.x, axHome.log); else frequencyGrid(P, ax);
    let yUnit = sharedUnit(sc.rows);
    if (lin) {  // the amplitudes' grid, a 1-2-5 step, labelled in the axis's prefix (Section 96)
        const t = linearTicks(bottom, top, 5), shared = commonUnit(lin.rows);
        const p = shared ? linPrefix(Math.max(Math.abs(top), Math.abs(bottom)), shared) : {scale: 1, unit: ""};
        for (const v of t.values) P.gridY(Y(v), fmt(v / p.scale, t.step / p.scale));
        yUnit = shared ? p.unit : sharedUnit(lin.rows);
    } else if (view.yZoomed) {
        const t = linearTicks(bottom, top, 6);
        for (const v of t.values) P.gridY(Y(v), fmt(v, t.step));
    } else {
        const dy = (top - bottom) > 100 ? 20 : 10;
        for (let db = top; db >= bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    }
    P.clip();
    drawBand(P, ax, X);
    // the traces drawn, for the legend: [text, colour variable]; null without a frame
    let legend = null, inputRows = 0;
    if (specFrame) {
        const f = specFrame;
        const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1;  // the cross-spectrum comes last
        inputRows = crossRow >= 0 ? f.channels - 1 : f.channels;
        legend = [];
        for (let ch = 0; ch < inputRows; ch++) if (specShows(ch)) legend.push([`Ch ${ch + 1}`, TRACES[ch % TRACES.length]]);
        if (crossRow >= 0 && !$("rta-on").checked) legend.push(["Cross", "--cross"]);
        if (inputRows < 2 && crossRow < 0) legend = [];  // one trace: nothing to tell apart
        // Each row's levels in the units chosen: dBFS plus the channel's offset (interfaces.md, Section 22.6), and in the
        // density view the spectrum's shift (framework_plan.md, Section 60).
        const Yof = (ch, shift = sc.shift) => {
            const o = (ch === crossRow ? (crossOffset() ?? 0) : lvlOffset(ch)) + shift;
            if (lin) {  // the rms amplitude of the level (Eq. 364)
                const k = (lin.refs[ch] ?? Math.SQRT1_2) * Math.pow(10, o / 20);
                return db => Y(k * Math.pow(10, db / 20));
            }
            return o === 0 ? Y : db => Y(db + o);
        };
        if (bandsOf) {
            for (let ch = 0; ch < inputRows; ch++) {
                if (!specShows(ch)) continue;
                drawOctaveBands(P, ax, X, Yof(ch, 0), bandsOf(ch), cssVar(TRACES[ch % TRACES.length]), ch === 0 ? 0.22 : 0.12);
            }
        } else {
            const map = spectrumColumns(specColumns, f, ax, X, P.pw, view.xZoomed);
            if (map !== specColumns || reducedFrame !== f) {
                for (const row of reducedRows) if (row) row.valid = false;
                reducedRows.length = f.channels;
                specColumns = map;
                reducedFrame = f;
            }
            for (let ch = 0; ch < f.channels; ch++) {
                if (ch !== crossRow && !specShows(ch)) continue;  // unticked beside Spectrum
                c.strokeStyle = cssVar(ch === crossRow ? "--cross" : TRACES[ch % TRACES.length]);
                c.lineWidth = 1;
                const signed = lin && ch === crossRow && f.crossLin;
                const gaps = ch === crossRow && !signed;
                const gain = signed ? (lin.refs[ch] ?? Math.SQRT1_2) *
                    Math.pow(10, ((crossOffset() ?? 0) + sc.shift) / 20) : null;
                let row = reducedRows[ch];
                if (!row || !row.valid || row.gain !== gain || row.gaps !== gaps) {
                    const d = signed || f.data.subarray(ch * f.points, (ch + 1) * f.points);
                    row = reducedRows[ch] = spectrumEnvelope(map, d, gaps, gain, row);
                    row.valid = true;
                }
                drawSpectrumEnvelope(P, signed ? Y : Yof(ch), row);
                c.stroke();
            }
            drawJtestMarks(P, ax, X, Yof);
        }
    }
    P.unclip();
    if (legend && legend.length) plotLegend(P, legend);
    if (!specFrame) P.message(noDataText());
    else if (inputRows > 0 && legend && !legend.length && Array.from({length: inputRows}, (_, ch) => ch).every(ch => !specShows(ch)))
        P.message("No channel ticked beside Spectrum in the Display panel");
    if (state && state.running === false) P.held();
    if (staleSince) P.stale(staleText());
    P.frame(ax.unit, yUnit);
    specCursor();
    if (lin) refreshSpectralScales();  // the heading's linear Top: Auto's top as just drawn (Section 96)
}

// ---- spectrogram ------------------------------------------------------------------------------------------------------
//
// Keep the original dBFS bins for the cursor, slices and changes of frequency axis. The display ring has the same
// slots, each reduced to F frequency pixels. Canvas 2D stores colours there and WebGL stores levels, so only Canvas
// needs to repaint the rows for a new colour scale. Both use head for the next write and count for the valid rows.
// Age zero (head - 1, wrapped) is at the top in waterfall and at the right in classic, where frequency runs up.

const sg = {
    bins: 0, dx: 0, rowInterval: 0, channel: 0, cap: 0,
    rows: null, flags: null, head: 0, count: 0, total: 0,  // total: the rows since the last reset (the bin slice's time)
    // each slot's gap before its row in s (NaN: none, or of no known length), and the newest row's time in s of the
    // input stream, NaN while not known (framework_plan.md, Section 186.6, the way G3)
    gaps: null, lastT: NaN,
    F: 0, key: "", colKey: "", lo: null, hi: null, w: null, scale: null,
    // Canvas 2D keeps the current scale's boundaries separately from the palette and the packed colours.
    img: document.createElement("canvas"), ictx: null, line: null, line32: null,
    edgeKey: "", edges: null, lut: null, colours: null,
    // WebGL (sgramgl.js) keeps the palette and the reduced levels in separate textures.
    glLutKey: "", glStale: true,
};
sg.ictx = sg.img.getContext("2d");

// The spectrogram drawn by WebGL2 (sgramgl.js; framework_plan.md, Section 156.9), as the display settings choose
// (display.js, gl). Automatic asks the browser to reject a major performance caveat. WebGL accepts either kind of
// context and 2D skips the probe. Each probe result is cached. Context loss selects 2D until a display change.
const sgGl = {mode: null, maxAuto: null, maxAny: null, failed: false};
function sgGlApply() {
    const choice = (typeof ScmDisplay !== "undefined" && ScmDisplay.settings.gl) || "auto";
    let mode = "2d";
    if (choice !== "2d" && typeof SgramGl !== "undefined" && !sgGl.failed) {
        const caveat = choice === "auto";
        const max = caveat ? (sgGl.maxAuto ??= SgramGl.available(true)) : (sgGl.maxAny ??= SgramGl.available(false));
        if (max > 0) mode = caveat ? "gl-gpu" : "gl-any";
    }
    if (mode === sgGl.mode) return;
    sgGl.mode = mode;
    const caveat = mode === "gl-gpu";
    sgramPlot.useGl(mode === "2d" ? null : cv => SgramGl.area(cv, {caveat, lost: sgGlLost}));
    sg.key = ""; sg.glLutKey = ""; sg.glStale = true;
    requestDraw("spectrogram");
}
function sgGlLost() {
    sgGl.failed = true;
    sgGl.mode = null;
    setTimeout(sgGlApply, 0);  // not inside the context's own event
}
if (typeof ScmDisplay !== "undefined") ScmDisplay.onChange(() => { sgGl.failed = false; sgGlApply(); });

// The colour scale in the units chosen, as the spectrum's (specScale): the side panel's top and bottom keep their
// full-scale values and move with the channel's full-scale level rounded up to 10 dB (shift); the kept rows stay in
// dBFS and take the channel's offset (off) as they are painted (interfaces.md, Section 22.6).
function sgScale() {
    const ch = sg.cap ? sg.channel : parseInt($("sg-chan").value || "0", 10) || 0;
    // the density view (framework_plan.md, Section 60): the spectrogram's own window and bin width
    const sgWin = state && state.spectrogram ? state.spectrogram.window : $("sg-window").value;
    const binHz = sg.dx || (inputRate() / (parseInt($("sg-nfft").value, 10) || 8192));
    const dens = densityShift(FftDialog.enbwBins(sgWin), binHz);
    const shift = levelTop([chanOffset(ch)]) + densityTop(dens);
    const s = {ch, off: lvlOffset(ch) + dens, shift, unit: perHz(lvlUnit(ch)),
               top: parseFloat($("sg-top").value) + shift, bottom: parseFloat($("sg-bottom").value) + shift};
    if (sgLinear()) {  // the linear colour scale (Section 96): zero to Top's amplitude, the list's step or Auto's
        const L = linearOf(s.unit);
        s.lin = true;
        s.ref = L.ref;
        s.linUnit = L.unit;
        fillLinTop("sg-top-lin", ampOf(shift, L.ref), L.unit);
        const chosen = Number($("sg-top-lin").value);
        s.auto = !(chosen > 0);
        s.aTop = s.auto ? sg.autoTop || niceCeil(ampOf(shift, L.ref)) : chosen;
    }
    return s;
}

// A spectrum whose cross row is the signed real part (flag FLAG_CROSS_LINEAR, cross form 5): the linear values are
// kept as f.crossLin for the linear axis, and the row becomes 10 log10 of its positive part, -300 elsewhere, as the
// real part's (form 2), for the dB axis, the readouts and everything else that reads the levels.
function splitSignedCross(f) {
    const r = f.channels - 1, d = f.data.subarray(r * f.points, (r + 1) * f.points);
    f.crossLin = Float32Array.from(d);
    for (let i = 0; i < d.length; i++) d[i] = d[i] > 1e-30 ? 10 * Math.log10(d[i]) : -300;
}

function sgReset(bins, dx, rowInterval, channel) {
    const want = Math.ceil(parseFloat($("sg-history").value) / rowInterval);
    sg.cap = Math.max(16, Math.min(SGRAM_MAX_ROWS, want, Math.floor(SGRAM_MAX_BYTES / (2 * bins))));
    sg.bins = bins; sg.dx = dx; sg.rowInterval = rowInterval; sg.channel = channel;
    // the levels kept as 16-bit integers of 0.01 dB (SG_DB), as the gateway sends them: twice the rows of 32-bit
    // floats in the same memory where SGRAM_MAX_BYTES binds (framework_plan.md, Section 162)
    sg.rows = new Int16Array(sg.cap * bins);
    sg.flags = new Uint8Array(sg.cap);
    sg.gaps = new Float32Array(sg.cap).fill(NaN);
    sg.lastT = NaN;
    sg.rowMax = new Float32Array(sg.cap);  // each slot's largest level, kept as its row arrives (linear Auto's top)
    sg.head = 0; sg.count = 0; sg.total = 0;
    sg.autoTop = null;
    binZoom.reset("x");  // the bin slice's absolute time starts again: its x view goes
    sg.key = "";  // repaint
    sg.glStale = true;  // with WebGL, every row uploaded again
}

// The 2D table, WebGL texture and colour bar all read the same immutable RGBA bytes for each map.
const sgPalettes = new Map();
function sgLut(name = $("sg-cmap").value) {
    const map = COLORMAPS[name] || COLORMAPS.viridis;
    if (sgPalettes.has(map)) return sgPalettes.get(map);
    const lut = new Uint8ClampedArray(256 * 4);
    for (let i = 0; i < 256; i++) {
        lut[4 * i] = Math.round(255 * map[i][0]);
        lut[4 * i + 1] = Math.round(255 * map[i][1]);
        lut[4 * i + 2] = Math.round(255 * map[i][2]);
        lut[4 * i + 3] = 255;
    }
    sgPalettes.set(map, lut);
    return lut;
}

// For each pixel column of the frequency axis: the bins whose centres fall in it (their largest value is shown), or,
// where the bins are wider than a pixel, the two bins around the column's centre and the weight for interpolating.
// The columns lie inside the frame (Section 156.10): column c covers the axis's fraction f0 + fw c / F to
// f0 + fw (c + 1) / F (sgPrepare sets sg.f0 and sg.fw), so that each shows the frequency the axis gives at its place.
function sgColumns(F) {
    const ax = freqAxis(inputRate(), sg.dx), at = c => ax.at(sg.f0 + sg.fw * c / F);
    sg.lo = new Int32Array(F); sg.hi = new Int32Array(F); sg.w = new Float32Array(F);
    // fa <= i * dx < fb puts a bin on a shared edge in just the next column. hi = -1 selects interpolation
    // at the pixel centre, whose frequency on a log axis is the geometric mean of the edge frequencies.
    for (let c = 0; c < F; c++) {
        const fa = at(c), fb = at(c + 1);
        const ia = Math.ceil(fa / sg.dx), ib = Math.ceil(fb / sg.dx) - 1;
        if (ib >= ia) {
            sg.lo[c] = Math.max(0, ia); sg.hi[c] = Math.min(sg.bins - 1, ib);
        } else {
            const u = Math.min(sg.bins - 1.000001, Math.max(0, at(c + 0.5) / sg.dx));
            sg.lo[c] = Math.floor(u); sg.hi[c] = -1; sg.w[c] = u - Math.floor(u);
        }
    }
}

// A kept row's codes as drawn: [array, offset] of the row in the ring, or, while the background is subtracted
// (framework_plan.md, Section 172), of the row less the background's power in a scratch row (Eq. 568), the code
// -32768 where nothing positive is left. sgCodeAt does the same for one bin.
function sgRowCodes(slot) {
    const st = bgState.spectrogram;
    if (!st.on || !st.bg) return [sg.rows, slot * sg.bins];
    if (!sg.subRow || sg.subRow.length !== sg.bins) sg.subRow = new Int16Array(sg.bins);
    BgSub.subtractCodes(st.bg, 0, sg.rows, slot * sg.bins, sg.subRow, 0, sg.bins);
    return [sg.subRow, 0];
}
function sgCodeAt(slot, bin) {
    const st = bgState.spectrogram, q = sg.rows[slot * sg.bins + bin];
    return st.on && st.bg ? BgSub.subtractCode(st.bg, 0, bin, q) : q;
}

// A kept row reduced to the F columns (sgColumns), into out: the same reduction as sgPaintRow's, for WebGL's texture,
// in the rows' own 16-bit codes of 0.01 dB (the largest code is the largest level; an interpolation is rounded to the
// nearest code), which the shader turns into dB (sgramgl.js).
function sgReduce(slot, out) {
    const F = sg.F, [r, b0] = sgRowCodes(slot);
    for (let c = 0; c < F; c++) {
        let v;
        if (sg.hi[c] >= 0) {
            v = -32768;
            for (let i = sg.lo[c]; i <= sg.hi[c]; i++) if (r[b0 + i] > v) v = r[b0 + i];
        } else {
            const i = sg.lo[c], w = sg.w[c];
            v = Math.round((1 - w) * r[b0 + i] + w * r[b0 + i + 1]);
        }
        out[c] = v;
    }
}

function sgPaintRow(slot) {
    const gl = sgramPlot.glArea;
    if (gl) {  // the row reduced straight into its slot of the texture's store; the colour is the shader's (sgramgl.js)
        const out = gl.rowTarget(slot);
        if (out) sgReduce(slot, out);
        return;
    }
    // each column's largest code (or two codes interpolated, rounded to the nearest code, as sgReduce for WebGL) and its
    // colour from the table of every code's colour (sgColourTable), one 32-bit word a pixel
    const F = sg.F, d = sg.line32, t = sg.colours, [r, b0] = sgRowCodes(slot);
    for (let c = 0; c < F; c++) {
        let q;
        if (sg.hi[c] >= 0) {
            q = -32768;
            for (let i = sg.lo[c]; i <= sg.hi[c]; i++) if (r[b0 + i] > q) q = r[b0 + i];
        } else {
            const i = sg.lo[c], w = sg.w[c];
            q = Math.round((1 - w) * r[b0 + i] + w * r[b0 + i + 1]);
        }
        d[c] = t[q + 32768];
    }
    sg.ictx.putImageData(sg.line, 0, slot);
}

// The first table offset whose rounded palette index reaches i is where the unrounded index reaches i - 0.5.
// Invert the scale at those 255 transitions (notes/framework/spectrogram_colour_lut.md). In linear mode
// changing Top or the offset translates the same set of boundaries in dB, before rounding to a whole code.
let sgLinearEdges = null;
function sgColourEdges(edges, bottom, k, kl) {
    if (kl && !sgLinearEdges)
        sgLinearEdges = Float64Array.from({length: 255}, (_, j) => (20 / SG_DB) * Math.log10(j + 0.5));
    const shift = kl ? (20 / SG_DB) * Math.log10(kl) : 0;
    // At a half step the inverse can round to the other side of an integer. Check the neighbouring codes
    // with the original forward arithmetic, down to the order of the multiply and divide.
    function index(q) {
        const v = q * SG_DB;
        return Math.round(kl ? kl * Math.pow(10, v / 20) : (v - bottom) * k);
    }
    edges[0] = 0;
    edges[256] = 65536;  // exclusive end, hence 32-bit offsets
    for (let i = 1; i < 256; i++) {
        const estimate = kl ? sgLinearEdges[i - 1] - shift : (bottom + (i - 0.5) / k) / SG_DB;
        let q = Math.max(-32768, Math.min(32768, Math.ceil(estimate)));
        while (q > -32768 && index(q - 1) >= i) q--;
        while (q < 32768 && index(q) < i) q++;
        edges[i] = q + 32768;
    }
}

// One 256 KiB table for Canvas 2D (Section 162.7). Return whether the colours changed. Key linear mode
// by the inputs to kl, so even its power is skipped on a palette change or a resize.
function sgColourTable(s, lut) {
    const top = s.top - s.off, bottom = s.bottom - s.off, k = 255 / (top - bottom);
    const key = s.lin ? `lin|${s.ref}|${s.off}|${s.aTop}` : `db|${bottom}|${k}`;
    if (key !== sg.edgeKey) {
        const kl = s.lin ? 255 * s.ref * Math.pow(10, s.off / 20) / s.aTop : 0;
        sg.edges ??= new Uint32Array(257);
        sgColourEdges(sg.edges, bottom, k, kl);
        sg.edgeKey = key;
    } else if (lut === sg.lut) return false;
    // Native word views here and on sg.line keep R, G, B, 255 in memory order on either byte order.
    const palette = new Uint32Array(lut.buffer, lut.byteOffset, 256);
    sg.colours ??= new Uint32Array(65536);
    for (let i = 0; i < 256; i++) sg.colours.fill(palette[i], sg.edges[i], sg.edges[i + 1]);
    sg.lut = lut;
    return true;
}

function sgPrepare() {
    const P = sgramPlot, waterfall = $("sg-orient").value === "waterfall";
    // the picture inside the frame (Section 156.10): F device pixels along the frequency axis, which they cover from
    // the axis's fraction f0 by fw (the classic orientation's frequencies rise from the bottom)
    const R = P.inner();
    const F = Math.max(1, Math.round((waterfall ? R.w : R.h) * P.dpr));
    sg.f0 = waterfall ? (R.l - P.m.l) / P.pw : (P.m.t + P.ph - R.t - R.h) / P.ph;
    sg.fw = waterfall ? R.w / P.pw : R.h / P.ph;
    // Both renderers use the same bin mapping. A new palette, history length or time-axis extent keeps it.
    const colKey = [F, sg.f0, sg.fw, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value,
                    inputRate()].join(",");
    const s = sgScale();  // new units or a new calibration repaint too
    // Auto follows all bins in the retained history, including those outside the displayed frequency band: the largest
    // of the rows' maxima, each kept with its slot as the row arrives (sgAddRows), so that a peak overwritten with its
    // row leaves the scale and tied peaks stay. Checked at every draw before the scale is reused below.
    if (s.lin && s.auto && sg.count > 0) {  // Auto's top from the rows kept (Section 96)
        let max = -Infinity;
        for (let j = 0; j < sg.count; j++) {
            const m = sg.rowMax[(sg.head - sg.count + j + sg.cap) % sg.cap];
            if (m > max) max = m;
        }
        if (max > -299) sg.autoTop = s.aTop = linAutoTop(ampOf(max + s.off, s.ref), sg.autoTop) || s.aTop;
    }
    const cmap = $("sg-cmap").value;
    const key = [colKey, sg.cap, cmap, s.top, s.bottom, s.off, s.shift, s.unit, s.lin, s.ref, s.aTop].join(",");
    if (key === sg.key) return;
    const gl = P.glArea;
    if (gl && !gl.fits(F, sg.cap)) {  // larger than WebGL's textures here: the 2D drawing (Section 156.9)
        sgGl.failed = true;
        sgGl.mode = null;
        sgGlApply();
        return sgPrepare();
    }
    const stale = !sg.key, columnsChanged = colKey !== sg.colKey;
    sg.key = key;
    sg.scale = s;
    sg.F = F;
    if (columnsChanged) {
        sgColumns(F);
        sg.colKey = colKey;
    }
    if (gl) {
        if (columnsChanged || sg.glStale) {
            gl.alloc(F, sg.cap);
            // each kept row reduced straight into its slot of the texture's store and uploaded at this frame's flush,
            // in a run or two of slots, with no array of the whole ring beside the store (webgl_drawing_review.md, 2);
            // the slots past count are not read (the shader stops at count)
            for (let j = 0; j < sg.count; j++) {
                const slot = (sg.head - sg.count + j + sg.cap) % sg.cap, out = gl.rowTarget(slot);
                if (out) sgReduce(slot, out);
            }
            sg.glStale = false;
        }
        if (sg.glLutKey !== cmap) {
            gl.colourMap(sgLut(cmap));
            sg.glLutKey = cmap;
        }
        return;
    }
    // Skipped writes and a reset invalidate the image even when the table and the columns are still valid.
    const coloursChanged = sgColourTable(s, sgLut(cmap));
    if (!stale && !columnsChanged && !coloursChanged) return;
    if (sg.img.width !== F) sg.img.width = F;
    if (sg.img.height !== sg.cap) sg.img.height = sg.cap;
    if (!sg.line || sg.line.width !== F) {
        sg.line = sg.ictx.createImageData(F, 1);
        sg.line32 = new Uint32Array(sg.line.data.buffer);
    }
    for (let j = 0; j < sg.count; j++) sgPaintRow((sg.head - sg.count + j + sg.cap) % sg.cap);
}

function sgAddRows(buf) {
    const dv = new DataView(buf);
    const bins = dv.getUint32(8, true), dx = dv.getFloat64(24, true);
    const nrows = dv.getUint32(32, true), channel = dv.getUint32(36, true), rowInterval = dv.getFloat64(40, true);
    const flags = new Uint8Array(buf, 56, nrows), at = 56 + nrows + ((4 - nrows % 4) % 4);
    // the levels as the gateway sends them, 16-bit integers of 0.01 dB (the header's flag SG_CDB_FLAG), or 32-bit
    // floats in dB, coded here as the gateway codes them (framework_plan.md, Section 162)
    const coded = (dv.getUint32(12, true) & SG_CDB_FLAG) !== 0;
    const data = coded ? new Int16Array(buf, at, nrows * bins) : new Float32Array(buf, at, nrows * bins);
    if (bins !== sg.bins || dx !== sg.dx || rowInterval !== sg.rowInterval || channel !== sg.channel)
        sgReset(bins, dx, rowInterval, channel);
    // A gap between messages, from the rows' times (framework_plan.md, Section 186.6, the way G3, Eq. 589): the first
    // row's time against the time that follows on from the newest row kept. More than half a row later is a gap, of
    // that length: the first row is flagged in the message itself, so that the 3D window takes the flag too
    // (forwardWaterfall), and the length is kept for the cursor's readout. A time that goes back (a new stream, whose
    // first row the gateway's spectrogram flags itself) and a break inside the last message, after which the rows' times
    // are not known, only set the time that the next message follows on from.
    const t0 = dv.getFloat64(48, true);
    let gap = NaN;
    if (nrows > 0) {
        const g = t0 - (sg.lastT + rowInterval);
        if (g > rowInterval / 2) { flags[0] |= 1; gap = g; }
    }
    bgCheckSpectrogram();  // rows of other FFT settings or another channel than the background's (Section 172)
    // With the tab hidden nothing is drawn, so the rows are kept with their maxima alone and the first draw after the
    // tab shows again reduces every kept row (framework_plan.md, Section 156.18, the user's choice). Rows come to a
    // hidden tab only while the 3D window is open (sendViews; Section 186.5).
    const painted = sg.key !== "" && sgramPlot.visible && !document.hidden;
    for (let j = 0; j < nrows; j++) {
        const o = sg.head * bins, d0 = j * bins;
        let max = -32768;  // the row's largest code, kept in dB with its slot for linear Auto's top (sgPrepare)
        if (coded) {
            const row = data.subarray(d0, d0 + bins);
            sg.rows.set(row, o);
            for (let i = 0; i < bins; i++) if (row[i] > max) max = row[i];
        } else {
            for (let i = 0; i < bins; i++) {
                const q = sgCode(data[d0 + i]);
                sg.rows[o + i] = q;
                if (q > max) max = q;
            }
        }
        sg.rowMax[sg.head] = max * SG_DB;
        sg.flags[sg.head] = flags[j];
        sg.gaps[sg.head] = j === 0 ? gap : NaN;
        if (bgState.spectrogram.measure) bgFeedRow(sg.head);  // a background being measured takes the raw row
        if (painted) sgPaintRow(sg.head);
        sg.head = (sg.head + 1) % sg.cap;
        sg.count = Math.min(sg.count + 1, sg.cap);
        sg.total++;
    }
    if (nrows > 0) {
        let inner = false;  // a break after the message's first row: the times of the rows after it are not known
        for (let j = 1; j < nrows; j++) if (flags[j] & 1) inner = true;
        sg.lastT = inner ? NaN : t0 + (nrows - 1) * rowInterval;
    }
    // A skipped write invalidates the reduced levels. A new high changes linear Auto's top alone, which sgPrepare takes
    // from the rows' maxima at the next draw (with WebGL a uniform, in 2D a repaint of the image), so the rows go on
    // being written meanwhile (webgl_drawing_review.md, 1).
    if (!painted) { sg.key = ""; sg.glStale = true; }
}

// The colour bar's 256 colours are drawn once into a small canvas of their own, kept until the colour map, the height
// or the pixel ratio changes, and copied at every draw: 256 rectangles with a colour each, at every spectrogram row,
// were the second costliest script of the main page on a slow computer.
const colourBar = {key: "", canvas: null};
function drawColourBar(P) {
    // in the right margin: with tiles, the margins' canvases at the screen's density (plot.js; plan Section 153)
    const c = P.mctx, x = P.m.l + P.pw + 10, w = 12, y0 = P.m.t, h = P.ph;
    const key = `${$("sg-cmap").value}|${w}|${h}|${P.mdpr}`;
    if (colourBar.key !== key && typeof document.createElement === "function") {
        const bar = document.createElement("canvas");
        bar.width = Math.max(1, Math.round(w * P.mdpr));
        bar.height = Math.max(1, Math.round(h * P.mdpr));
        const b = bar.getContext ? bar.getContext("2d") : null;
        if (b) {
            b.setTransform(P.mdpr, 0, 0, P.mdpr, 0, 0);
            const lut = sgLut();  // the colour map chosen now, even before any row has been painted with it
            for (let i = 0; i < 256; i++) {  // i = 255 at the top
                b.fillStyle = `rgb(${lut[4 * i]}, ${lut[4 * i + 1]}, ${lut[4 * i + 2]})`;
                const ya = h * (255 - i) / 256;
                b.fillRect(0, Math.floor(ya), w, Math.ceil(h / 256) + 1);
            }
            colourBar.canvas = bar;
            colourBar.key = key;
        }
    }
    if (colourBar.key === key && colourBar.canvas) c.drawImage(colourBar.canvas, x, y0, w, h);
    else {  // no canvas of its own to be had (the checks' stand-ins): drawn as it is
        const lut = sgLut();
        for (let i = 0; i < 256; i++) {
            c.fillStyle = `rgb(${lut[4 * i]}, ${lut[4 * i + 1]}, ${lut[4 * i + 2]})`;
            c.fillRect(x, Math.floor(y0 + h * (255 - i) / 256), w, Math.ceil(h / 256) + 1);
        }
    }
    c.strokeStyle = cssVar("--frame");
    c.lineWidth = 1;
    c.strokeRect(x + 0.5, y0 + 0.5, w - 1, h - 1);
    const s = sg.scale && sg.key ? sg.scale : sgScale(), top = s.top, bottom = s.bottom;  // in the units chosen
    const st = (top - bottom) > 100 ? 40 : 20;
    c.fillStyle = cssVar("--text2");
    c.textAlign = "left"; c.textBaseline = "middle";
    if (s.lin) {  // zero to Top's amplitude (Section 96)
        const t = linearTicks(0, s.aTop, 4), p = linPrefix(s.aTop, s.linUnit);
        for (const v of t.values) c.fillText(fmt(v / p.scale, t.step / p.scale), x + w + 4, y0 + (s.aTop - v) / s.aTop * h);
        c.textBaseline = "top";
        c.fillText(p.unit, x, y0 + h + 6);
        return;
    }
    for (let db = top; db >= bottom - 1e-9; db -= st) c.fillText(fmt(db, st), x + w + 4, y0 + (top - db) / (top - bottom) * h);
    c.textBaseline = "top";
    c.fillText(s.unit, x, y0 + h + 6);
}

function drawSpectrogram() {
    if (sgGl.mode === null) sgGlApply();  // the drawing the display settings choose (Section 156.9)
    const P = sgramPlot, c = P.ctx;
    if (!P.visible) return;
    P.begin();
    const waterfall = $("sg-orient").value === "waterfall";
    const ax = freqAxis(inputRate(), sg.dx || inputRate() / 2048);
    const span = sg.cap ? sg.cap * sg.rowInterval : parseFloat($("sg-history").value);
    const R = P.inner();  // the picture inside the frame; its time axis fitted into it (Section 156.10)
    sgMap = {waterfall, ax, span, R};
    if (sg.count > 0) sgPrepare();
    // Where the picture is larger than WebGL's textures, sgPrepare goes over to 2D at once (Section 156.9), which makes
    // the plot area's tiles and their context again (Plot.useGl): the frame begun above went to the retired recorder,
    // whose drawing is lost, so the draw starts again with the new context (webgl_drawing_review.md, correctness
    // case 3).
    if (P.ctx !== c) return drawSpectrogram();
    if (sg.count > 0 && P.glArea) {  // the picture drawn by WebGL here, before the grid (sgramgl.js)
        const s = sg.scale, top = s.top - s.off, bottom = s.bottom - s.off;
        P.glArea.picture({area: [R.l, R.t, R.w, R.h], head: sg.head, count: sg.count, classic: !waterfall,
                          lin: !!s.lin, bottom, k: 255 / (top - bottom),
                          kl: s.lin ? 255 * s.ref * Math.pow(10, s.off / 20) / s.aTop : 0, plot: cssVar("--plot")});
    } else if (sg.count > 0) {
        c.save();
        c.beginPath(); c.rect(R.l, R.t, R.w, R.h); c.clip();
        c.imageSmoothingEnabled = false;
        // Image coordinates (x: frequency pixel, y': row position, oldest 0 to newest cap - 1) to the screen, inside
        // the frame (Section 156.10)
        if (waterfall) c.transform(R.w / sg.F, 0, 0, -R.h / sg.cap, R.l, R.t + R.h);
        else c.transform(0, -R.h / sg.F, R.w / sg.cap, 0, R.l, R.t + R.h);
        const blit = (s0, n, y0) => { if (n > 0) c.drawImage(sg.img, 0, s0, sg.F, n, 0, y0, sg.F, n); };
        if (sg.count < sg.cap) blit(0, sg.count, sg.cap - sg.count);
        else { blit(sg.head, sg.cap - sg.head, 0); blit(0, sg.head, sg.cap - sg.head); }
        c.restore();
    }
    // Grid of the frequency axis and the time axis (seconds before the newest row).
    const tst = niceStep(span, 5), timeAxis = Engineering.time(span);
    if (waterfall) {
        frequencyGrid(P, ax);
        // the time axis as the picture's, inside the frame (Section 156.10)
        for (let t = 0; t <= span + 1e-9; t += tst)
            P.gridY(R.t - P.m.t + t / span * R.h, fmt(-t / timeAxis.scale, tst / timeAxis.scale));
    } else {
        frequencyGrid(P, ax, true);
        for (let t = 0; t <= span + 1e-9; t += tst)
            P.gridX(R.l - P.m.l + (1 - t / span) * R.w, fmt(-t / timeAxis.scale, tst / timeAxis.scale));
    }
    // Breaks in the data: a short tick on the time axis before each row that does not follow on.
    c.strokeStyle = cssVar("--marker");
    c.lineWidth = 1;
    for (let j = 0; j < sg.count; j++) {
        const slot = (sg.head - sg.count + j + sg.cap) % sg.cap;
        if (!sg.flags[slot] || j === 0) continue;
        const age = (sg.count - j) / sg.cap;  // fraction of the span before the newest row
        c.beginPath();
        if (waterfall) { const y = lineAt(R.t + age * R.h, P.dpr); c.moveTo(P.m.l, y); c.lineTo(P.m.l + 8, y); }
        else {
            const x = lineAt(R.l + (1 - age) * R.w, P.dpr);
            c.moveTo(x, P.m.t + P.ph); c.lineTo(x, P.m.t + P.ph - 8);
        }
        c.stroke();
    }
    sgCursor();
    if (sg.count === 0) P.message(noDataText());
    if (state && state.running === false) P.held();
    if (staleSince) P.stale(staleText());
    if (waterfall) P.frame(ax.unit, timeAxis.unit);
    else P.frame(timeAxis.unit, ax.unit);
    sgPinMark(P);
    drawColourBar(P);
    if (sg.scale && sg.scale.lin) refreshSpectralScales();  // the heading's linear Top, as the spectrum's
    drawSlices();
    if (sg.cap) {
        const sgN = Math.round(inputRate() / sg.dx);
        const sgWin = state && state.spectrogram ? state.spectrogram.window : $("sg-window").value;
        $("sgram-info").textContent = `Ch ${sg.channel + 1} \u00b7 bin ${FftDialog.fmtHz(sg.dx)} ` +
            `\u00b7 ENBW ${FftDialog.fmtHz(FftDialog.enbwBins(sgWin) * sg.dx)}, row ` +
            `${(sg.rowInterval * 1e3).toFixed(1)} ms, ${span.toFixed(1)} s shown`;
        $("sgram-info").title = sgN + " points, " + $("sgram-info").textContent;
    }
    if (P.glArea) P.glArea.flush([P.m.l, P.m.t, P.pw, P.ph]);  // the frame recorded since begin(), drawn by WebGL
}

// The plots to draw in the next animation frame. A new trace, spectrum or spectrogram row marks only its own plot, a
// pointer move only the plot under it (and the one it left); settings, state and resizing mark all three. A call
// without a plot name, or with something else such as an event, marks all.
// The plots marked are drawn together, at most as often as the display setting allows (display.js): on a slow computer
// one frame with all three costs less than three frames with one each.
const ALL_PLOTS = ["scope", "spectrum", "spectrogram"];
const drawMarked = ScmDisplay.scheduler(ALL_PLOTS, d => {
    // A full paint already updates its cursor. Otherwise move just the overlay
    // and read the frame saved with the visible axes, even during persistence.
    if (d.has("scope")) drawScope();
    else if (d.has("scope-cursor")) scopeCursor();
    // Band power follows the latest accepted frame even when the spectrum panel is hidden.
    if (d.has("band")) showBandPower();
    if (d.has("spectrum")) drawSpectrum();
    else if (d.has("spectrum-cursor")) specCursor();
    if (d.has("spectrogram")) drawSpectrogram();
});

function requestDraw(which) {
    drawMarked(which);
}

// A browser-only display change must not resend trigger settings or change the scope
// envelope requested from the gateway. Use the native width for that request.
// A resize redraws; it sends the scope's settings only when the scope's width in device pixels changed, which sets
// how the engine reduces a trace (usability review 4.2), not at every change of another panel's size.
// The points asked for: the plot's width in device pixels, and while the time is zoomed that times the span over the
// view's width, at most the trace's own samples and 32768, so that the part shown keeps a point (or a minimum-maximum
// pair) per pixel (interfaces.md, Section 9.8; the user's choice). While the X–Y window is open, at least every frame
// of the trace (xyPixels), which it needs, when the gateway allows that many.
const scopePixels = () => {
    const base = Math.max(100, Math.round(scopePlot.pw * (window.devicePixelRatio || 1))), x = scopeZoom.group.x;
    const xy = xyOpen() ? xyPixels() : 0;
    if (!x) return Math.max(base, xy);
    const span = parseFloat($("span").value), samples = Math.ceil(span * inputRate());
    return Math.max(base, xy, Math.min(32768, samples, Math.round(base * span / (x[1] - x[0]))));
};
let sentScopePixels = 0;
function onResize(which) {
    if (which === "spectrum") placeSpecSide();  // the margin's column follows the canvas
    drawMarked.now(which);  // at once: the resize emptied the canvas (display.js, now)
    const px = scopePixels();
    if (synced && px !== sentScopePixels) sendScope();
}

// ---- the X–Y window (framework_plan.md, Section 76; interfaces.md, Section 33) ------------------------------------------
//
// The X–Y display runs in a window of its own (xy.html), opened from the scope's heading. This page hands it every
// scope trace with postMessage, with each channel's factor and unit as this page shows them (linFactor, linUnit), and
// while it is open asks the engine for every frame of a trace (scopePixels): a trace of minima and maxima cannot be
// drawn one input against another. The window says hello once a second; it counts as open while it is not closed and
// its last hello is less than 3 s old, so that a window left open across a reload of this page is found again.
// A hidden window (minimized, or behind another tab) says so in its hellos, sent at once when it hides and when it shows
// again (`hidden`): its timer may then run once a minute (the browser's throttling of hidden pages), so it counts as
// open, its grading kept on in the engine, until it closes or says goodbye. It draws only the newest trace and picture,
// so that while hidden it is handed neither and the traces are not asked for on its account (xyShown; framework_plan.md,
// Section 156.18).
const XY_MAX_PIXELS = 65536;  // the most points a page may ask for (gateway/src/main_page.cpp: kScopePoints / 2)
let xyWin = null, xyHelloAt = -Infinity, xyWasOpen = false, xyHidden = false, xyWasShown = false;
const xyOpen = () => !!(xyWin && !xyWin.closed && (xyHidden || performance.now() - xyHelloAt < 3000));
const xyShown = () => xyOpen() && !xyHidden;
// The points the X–Y window needs: every frame of the span, two per pixel asked for. A span of more frames than
// 2 * XY_MAX_PIXELS comes as minima and maxima whatever is asked for, which the window cannot draw: then nothing more
// is asked for, so that no page's scope gets larger traces for nothing.
const xyPixels = () => {
    // the span's frames, rounded (2.7 s at 48 kHz is 129 600.00000000001 in doubles); the + 1 covers a frame either way
    const px = Math.ceil(Math.round(parseFloat($("span").value) * inputRate()) / 2) + 1;
    return px <= XY_MAX_PIXELS ? px : 0;
};
// The window opened or went: the points asked for and the views change with it; hidden or shown again: the views alone
// (the points stay those it needs, so that the first trace on its return can be drawn).
function xyCheck() {
    const open = xyOpen(), shown = xyShown();
    if (open === xyWasOpen && shown === xyWasShown) return;
    const opened = open !== xyWasOpen;
    xyWasOpen = open;
    xyWasShown = shown;
    if (!open) xyGradeTake(null);  // its grading goes with it
    if (synced) {
        if (opened) sendScope();
        sendViews();
    }
}
// The window's colour grading, computed in the engine (interfaces.md, Section 33.5): its settings come with each hello
// ({grade}, null while off); a change goes to the gateway as the message xy_persist, off when the window goes or
// stops it, and while they are on the page asks for the view xy_persist and posts each picture on to the window.
let xyGrade = null;        // the settings the gateway was sent last, as JSON text; null: none on
let xyPictureTicket = 0;   // the number of the newest X-Y picture that arrived
function xyGradeTake(grade) {
    const g = grade && typeof grade === "object" && grade.on ? grade : null;
    const text = g ? JSON.stringify(g) : null;
    if (text === xyGrade) return;
    const wasOn = xyGrade !== null;
    xyGrade = text;
    if (g) send(Object.assign({}, g, {type: "xy_persist", on: true}));
    else if (wasOn) send({type: "xy_persist", on: false});
    if ((g !== null) !== wasOn && synced) sendViews();
}
function postXYPicture(f) {
    if (!xyShown() || xyGrade === null) return;
    let bytes;
    try {
        bytes = f.bytes.slice();  // decoded here (zero-run coding), a copy the message hands over
    } catch (err) {
        console.warn("X-Y picture: damaged coding", err);
        return;
    }
    try {
        xyWin.postMessage({type: "scm-xy-picture", w: f.w, h: f.h, bytes, fade: f.fade, rate: f.rate,
                           rowFirst: f.rowFirst, rowEnd: f.rowEnd, generation: f.generation, records: f.records,
                           framesHeld: f.framesHeld, seq: f.seq, x0: f.x0, dx: f.dx}, location.origin, [bytes.buffer]);
    } catch (_) {
        xyHelloAt = -Infinity;  // the window is gone
        xyHidden = false;
    }
}
function forwardXY(f) {
    if (!xyShown() || !f) return;
    const n = f.channels;
    try {
        xyWin.postMessage({type: "scm-xy-trace", channels: n, points: f.points, minmax: (f.flags & FLAG_MINMAX) !== 0,
                           x0: f.x0, dx: f.dx, rate: inputRate(), data: f.data.slice(),
                           factors: Array.from({length: n}, (_, c) => linFactor(c)),
                           units: Array.from({length: n}, (_, c) => linUnit(c)),
                           stopped: !!(state && state.scope && state.scope.run_state === "stopped"),
                           held: !!(state && state.running === false),
                           gradeMessage: state && state.xy_persist && state.xy_persist.on ? state.xy_persist.message || "" : ""},
                       location.origin);
    } catch (_) {
        xyHelloAt = -Infinity;  // the window is gone
        xyHidden = false;
    }
}
if (typeof window.addEventListener === "function") {
    window.addEventListener("message", ev => {
        if (ev.origin !== location.origin || !ev.data || typeof ev.data !== "object") return;
        if (ev.data.type === "scm-xy-hello") {
            const back = !xyShown();  // found, or shown again after it was hidden
            xyWin = ev.source;
            xyHelloAt = performance.now();
            xyHidden = ev.data.hidden === true;
            xyCheck();
            xyGradeTake(ev.data.grade);
            if (back) forwardXY(scopeFrame);  // the newest trace at once, not only with the next one (shown only)
        } else if (ev.data.type === "scm-xy-bye" && ev.source === xyWin) {
            xyHelloAt = -Infinity;
            xyHidden = false;
            xyCheck();
        }
    });
}
setInterval(xyCheck, 1000);
$("scope-xy").addEventListener("click", () => {
    const w = typeof window.open === "function" ? window.open("/static/xy.html", "scm-xy", "popup,width=980,height=680") : null;
    if (w) {
        xyWin = w;
        xyHelloAt = performance.now();  // its first hello comes once it has loaded
        xyHidden = false;
        xyCheck();
        if (w.focus) w.focus();
    }
});

// ---- the 3D waterfall window (framework_plan.md, Section 80; interfaces.md, Section 35) ----------------------------------
//
// The 3D waterfall runs in a window of its own (waterfall.html), opened from the spectrogram's heading. This page hands
// it every spectrogram row it receives with postMessage, with the level offset, the unit and the frequency axis this
// page draws its spectrogram with (sgScale, freqAxis), and while the window is open asks for the spectrogram's rows even
// with the spectrogram unticked. At the window's asking (its hello's `slices`) it hands it the slices it wants from the
// rows kept here (sg): every `every`-th row back from the newest. The window says hello once a second and counts as
// open as the X–Y window does, a hidden one too (its hello's `hidden`). Its rows build its stack, so that a hidden
// window is still handed every row (framework_plan.md, Section 156.18). While the spectrogram's background is
// subtracted, the rows handed over, live or kept, are subtracted too (wfBg; Section 172.7); the slices already in
// the window's stack stay as they came (the user's R2).
let wfWin = null, wfHelloAt = -Infinity, wfWasOpen = false, wfHidden = false;
const wfOpen = () => !!(wfWin && !wfWin.closed && (wfHidden || performance.now() - wfHelloAt < 3000));
function wfCheck() {  // the window opened or went: the views asked for change with it
    const open = wfOpen();
    if (open === wfWasOpen) return;
    wfWasOpen = open;
    if (synced) sendViews();
}
// What the window needs to draw the rows in this page's units: the level offset from dBFS, the shift of the scale's
// ends and the unit (sgScale), the lowest and highest frequency of the Display panel (freqLimits; the window chooses
// its own logarithmic or linear axis), the spectrogram window's name and the hold; and while the spectrogram's
// background is subtracted from the rows (wfBg), the text that names it (bg, "" otherwise) and the value of
// this page's Bottom entry at its 5th percentile (bgBottom, in the window's list units, which are the spectrogram's;
// null otherwise), which the window's Bottom takes (framework_plan.md, Section 172.7, the user's WB2).
function wfContext() {
    const s = sgScale(), [lo, hi] = freqLimits($("f-lo"), $("f-hi")), win = $("sg-window");
    const opt = win.options ? Array.from(win.options).find(o => o.value === win.value) : null;
    const st = bgState.spectrogram, bg = sg.bins ? wfBg(sg.bins, sg.dx, sg.channel) : "";
    const bottom = bg && st.bottomSet !== null ? parseFloat(st.bottomSet) : NaN;
    return {rate: inputRate(), off: s.off, shift: s.shift, unit: s.unit,
            fLo: lo || 0, fHi: hi || 0, fftWindow: opt && opt.text ? opt.text : win.value,
            held: !!(state && state.running === false), laxis: sgLinear() ? "lin" : "db",
            bg, bgBottom: Number.isFinite(bottom) ? bottom : null};
}
// Whether the rows handed to the window are to be less the spectrogram's background: while it is subtracted and belongs
// to the rows' FFT settings and channel (the spectrogram's own test, bgSgKey); the text naming it, or "" for raw rows
// (framework_plan.md, Section 172.7, the user's S1: the window follows the spectrogram's switch). The rows are then
// subtracted on their 0.01 dB codes, as the spectrogram draws them (BgSub.subtractCodes, Eq. 568), so that the 3D stack
// holds what the 2D plot shows, code for code, the code -32768 (-327.68 dB, a kept row's floor) where nothing positive
// is left; dB levels of 32-bit floats against the background's powers would leave a residue some 30 to 60 dB below
// the background where a bin equals it (Section 172.8).
function wfBg(bins, dx, channel) {
    const st = bgState.spectrogram;
    return st.on && st.bg && st.bg.key === [bins, dx, channel, bgSgWindow()].join("|") ? bgCaptureText("spectrogram")
                                                                                        : "";
}
function postWaterfall(m, transfer) {
    try {
        wfWin.postMessage(m, location.origin, transfer);
    } catch (_) {
        wfHelloAt = -Infinity;  // the window is gone
        wfHidden = false;
    }
}
// The rows of one spectrogram frame, laid out as sgAddRows reads them, copied and handed over.
function forwardWaterfall(buf) {
    if (!wfOpen()) return;
    const dv = new DataView(buf);
    const bins = dv.getUint32(8, true), dx = dv.getFloat64(24, true), rows = dv.getUint32(32, true);
    const channel = dv.getUint32(36, true), rowInterval = dv.getFloat64(40, true);
    const flags = new Uint8Array(buf, 56, rows).slice(), at = 56 + rows + ((4 - rows % 4) % 4), n = rows * bins;
    // the window takes levels in dB as 32-bit floats (interfaces.md, Section 35.2): 16-bit codes are turned into them;
    // while the background is subtracted (wfBg), the rows' codes less it, levels sent as floats coded as sgAddRows
    // codes them (sgCode)
    const coded = (dv.getUint32(12, true) & SG_CDB_FLAG) !== 0, bg = wfBg(bins, dx, channel);
    let data;
    if (bg) {
        const q = coded ? new Int16Array(buf, at, n) : Int16Array.from(new Float32Array(buf, at, n), sgCode);
        const out = new Int16Array(n);
        for (let r = 0; r < rows; r++) BgSub.subtractCodes(bgState.spectrogram.bg, 0, q, r * bins, out, r * bins, bins);
        data = Float32Array.from(out, c => c * SG_DB);
    } else if (coded) {
        const q = new Int16Array(buf, at, n);
        data = new Float32Array(n);
        for (let i = 0; i < n; i++) data[i] = q[i] * SG_DB;
    } else data = new Float32Array(buf, at, n).slice();
    postWaterfall(Object.assign({type: "scm-wf-rows", history: false, seq: 0, bins, dx, rowInterval, channel, rows,
                                 flags, data}, wfContext(), {bg}), [flags.buffer, data.buffer]);
}
// The slices the window asks for from the rows kept here: every `every`-th row back from the newest, at most `want`,
// the oldest first, each flagged when one of its `every` rows follows a break (the oldest row kept counts none, as the
// spectrogram marks none on it).
function postWaterfallSlices(want, every, seq) {
    const k = Math.max(1, every | 0), bins = sg.bins, picks = [];
    for (let j = sg.count - 1; j >= 0 && picks.length < want; j -= k) picks.push(j);  // j: 0 the oldest row kept
    picks.reverse();
    const rows = picks.length, flags = new Uint8Array(rows), data = new Float32Array(rows * bins);
    const slot = j => (sg.head - sg.count + j + sg.cap) % sg.cap;
    const bg = wfBg(bins, sg.dx, sg.channel);  // as the live rows: the kept codes less the background (Section 172.7)
    picks.forEach((j, r) => {
        for (let i = Math.max(1, j - k + 1); i <= j; i++) if (sg.flags[slot(i)] & 1) flags[r] = 1;
        const [a, q] = bg ? sgRowCodes(slot(j)) : [sg.rows, slot(j) * bins], o = r * bins;
        for (let i = 0; i < bins; i++) data[o + i] = a[q + i] * SG_DB;  // the kept codes in dB
    });
    postWaterfall(Object.assign({type: "scm-wf-rows", history: true, seq, bins, dx: sg.dx, rowInterval: sg.rowInterval,
                                 channel: sg.channel, rows, flags, data}, wfContext(), {bg}),
                  [flags.buffer, data.buffer]);
}
if (typeof window.addEventListener === "function") {
    window.addEventListener("message", ev => {
        if (ev.origin !== location.origin || !ev.data || typeof ev.data !== "object") return;
        if (ev.data.type === "scm-wf-hello") {
            wfWin = ev.source;
            wfHelloAt = performance.now();
            wfHidden = ev.data.hidden === true;
            wfCheck();
            const want = Math.min(400, Math.max(0, ev.data.slices | 0));
            if (want > 0 && sg.count > 0) postWaterfallSlices(want, ev.data.every, ev.data.seq);
            else postWaterfall(Object.assign({type: "scm-wf-context"}, wfContext()));
        } else if (ev.data.type === "scm-wf-bye" && ev.source === wfWin) {
            wfHelloAt = -Infinity;
            wfHidden = false;
            wfCheck();
        }
    });
}
setInterval(wfCheck, 1000);
$("sg-3d").addEventListener("click", () => {
    const w = typeof window.open === "function" ?
        window.open("/static/waterfall.html", "scm-waterfall", "popup,width=1100,height=700") : null;
    if (w) {
        wfWin = w;
        wfHelloAt = performance.now();  // its first hello comes once it has loaded
        wfHidden = false;
        wfCheck();
        if (w.focus) w.focus();
    }
});

// ---- the zoom spectrum window (framework_plan.md, Section 99.11; interfaces.md, Section 40.5) --------------------------
// The spectrum's Zoom, a link to /zoom (plan Section 99.17), opens the window named scm-zoom; a plain left click opens it
// as a window of 1200 by 820 pixels, and the link's other uses (a middle click, Ctrl or Shift and a click, the address
// copied) stay (the Lock-in page's Zoom spectrum opens the same window with a demodulator chosen). That window has a
// connection of its own; the frequency under this spectrum's
// cursor goes to it on the browser channel scm-spectrum-cursor while the mouse hovers over the spectrum, at most every
// 50 ms and when it changes, and the window keeps the last one for its centre "Spectrum cursor".
$("spec-zoom").addEventListener("click", ev => openZoom(ev, "/zoom"));
// A plain left click on a link to the zoom window: the window of 1200 by 820 pixels, as the buttons opened it; where the
// browser refuses the pop-up, the link opens as a link.
function openZoom(ev, url) {
    ev = ev || {};
    if ((ev.button ?? 0) !== 0 || ev.ctrlKey || ev.shiftKey || ev.metaKey || ev.altKey) return;
    const w = typeof window.open === "function" ? window.open(url, "scm-zoom", "popup,width=1200,height=820") : null;
    if (!w) return;
    if (ev.preventDefault) ev.preventDefault();
    if (w.focus) w.focus();
}
const cursorChannel = typeof BroadcastChannel === "function" ? new BroadcastChannel("scm-spectrum-cursor") : null;
let cursorSentHz = NaN, cursorSentAt = -Infinity;
function sendCursor(hz) {
    if (!cursorChannel || !(hz > 0) || !Number.isFinite(hz) || hz === cursorSentHz) return;
    const now = performance.now();
    if (now - cursorSentAt < 50) return;
    cursorSentHz = hz;
    cursorSentAt = now;
    cursorChannel.postMessage({type: "cursor", hz});
}

// ---- messages ---------------------------------------------------------------------------------------------------------

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        return;
    }
    globalThis.ScmHeader?.notSent();  // not dropped in silence: the change did not reach the gateway (header.js)
    notSentShown = true;  // kept until the user's next action, not replaced by "retrying" (below)
}

// ---- messages kept until the user's next action (ui_audit.md, MAIN-11, MAIN-12) -------------------------------------------
// A refusal the page makes itself ("Tick at least one output.", "refused here: enter a valid value for …", "The tone
// keeps at least one output; Stop switches it off.") stays on its line, in the error colour, until the user's next
// click or key press on the page, instead of until the next state message rewrites the line; a field whose entry was
// refused keeps that entry until then. A refusal the gateway keeps in its state for good (the reply to Reset counters)
// is left out from the user's next action on, until the panel asks again. And "the gateway is not reachable; the last
// change was not sent" stays in the header until the next action, instead of giving way to "…; retrying" at the next
// attempt to connect.
const actionNotes = new Map();    // line id -> the class the line takes back when its note goes
const heldEntries = new Set();    // fields whose refused entry is kept (dataset.edited) until the next action
const shownReplies = new Map();   // line id -> the stored reply shown now
const passedReplies = new Map();  // line id -> the stored reply the user has moved on from
let notSentShown = false;

function actionNote(id, text, base) {
    const el = $(id);
    if (!actionNotes.has(id)) actionNotes.set(id, base);
    el.textContent = text;
    el.title = text;
    el.className = base + " status-error";
}

function nextAction() {
    for (const [id, base] of actionNotes) {
        const el = $(id);
        el.textContent = "";
        el.title = "";
        el.className = base;
    }
    actionNotes.clear();
    for (const id of heldEntries) delete $(id).dataset.edited;
    heldEntries.clear();
    for (const [id, text] of shownReplies) if (text) passedReplies.set(id, text);
    notSentShown = false;
}
document.addEventListener("pointerdown", nextAction, true);
document.addEventListener("keydown", nextAction, true);

// ---- data that stopped coming (usability review 3.1) ------------------------------------------------------------
// The readouts come five times a second while the engine runs; when the gateway connection is lost, the engine is
// gone, or no readout came for 3 s while the plots are not held, the plots and the readouts say since when there has
// been no data, instead of showing their last values as if live.
let lastReadoutAt = 0, staleSince = null, staleWhy = "";

function staleReason() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "the gateway is not reachable";
    if (!state) return "";
    if (!state.engine) return "no engine";
    if (state.running !== false && lastReadoutAt && Date.now() - lastReadoutAt > 3000) return "nothing from the engine";
    return "";
}

const clock = t => new Date(t).toTimeString().slice(0, 8);
const staleText = () => `no data since ${clock(staleSince)}: ${staleWhy}`;

function checkStale() {
    const why = staleReason();
    if (why && (!staleSince || why !== staleWhy)) {
        staleSince = staleSince || lastReadoutAt || Date.now();
        staleWhy = why;
        // the readouts keep their lines, rows and columns with "-" in every value (ui_audit.md, MAIN-6), and say since
        // when in their titles and on the Measurements panel's source line
        showPeaks(lastReadout, true);
        $("peaks").title = staleText();
        $("scope-info").textContent = staleText();
        $("scope-info").title = staleText();
        persistCount();
        if (lastReadout) showMeasurements(lastReadout, true);
        $("m-source").textContent = staleText();
        $("m-source").title = staleText();
        unknownPlays();
        requestDraw();
    } else if (!why && staleSince) {
        staleSince = null;
        staleWhy = "";
        persistCount();
        requestDraw();
    }
}
setInterval(checkStale, 1000);

// While the gateway is not reachable its state is gone too: the folded tone and sources' summaries say "unknown" in the
// plain colour instead of what played last (ui_audit.md, MAIN-12; interfaces.md, Section 8.3: the page stops claiming
// that the tone or a source plays), since when in their titles; the sources' line is emptied.
function unknownPlays() {
    if (!(staleSince && staleWhy === "the gateway is not reachable")) return;
    for (const id of ["sum-tone", "sum-sources"]) {
        $(id).textContent = "unknown";
        $(id).title = staleText();
        $(id).className = "small";
    }
    $("tone-state").textContent = "unknown";
    $("src-state").textContent = "";
    $("src-state").title = "";
    $("src-state").className = "small value msg-line-2";
}

// A number from a field, or a default when it holds none.
function num(id, d) {
    const v = parseFloat($(id).value);
    return isFinite(v) ? v : d;
}

// The output-to-input offset is the gateway's one offset, shared with the lock-in (interfaces.md, Section 8): the
// field shows it whenever it is not being edited, and an edit is sent on its own, so that the scope's other messages
// never put an old value back over one measured on the Lock-in page.
function showOffset(m) {
    const d = m.delta, f = $("tdelta");
    if (document.activeElement !== f) f.value = d ? d.frames : m.scope.delta;
    if (!d) return;
    const how = d.source === "measured" ? "measured" : d.source === "hand" ? "set by hand" : "not set";
    f.title = `The offset shared with the Lock-in page: ${how}` + (d.stale ? ", for streams since reopened (stale)" : "");
}

// An engine reply shown under its panel only when it says something: a refusal in the error colour, a warning (a
// setting taken with a reservation, after "; ") in the caution colour; plain confirmations such as "scope set" stay
// hidden (interfaces.md, Section 8).
function showReply(id, text) {
    const el = $(id), t = text || "";
    const refused = /out of range|refused|failed|no engine|unknown|not offered|no spectrum|no input/i.test(t);
    const warned = !refused && /;|not play|does not/i.test(t) && !/^[^;]*set; cross-spectrum (set|off)$/.test(t);
    // one reserved line whether or not it has text (msg-line), cut with an ellipsis, its full text as title
    el.textContent = refused || warned ? t : "";
    el.title = el.textContent;
    el.className = "small msg-line " + (refused ? "status-error" : "status-warning");
}

// A reply stored in the state, when it answers this page's own request or the gateway made it on its own (replies.js;
// interfaces.md, Section 8.3), or "": a reply to another page's request, or to one made before this page connected, is
// not shown here.
const own = (m, path, text) => (text && ScmReplies.mine(m, path) ? text : "");

// What a tone's or a source's reply is: "error" for a refusal, "warning" for one taken with a reservation (held at the
// level limit, bursts kept for the source's start, a sweep that ended), null for a plain confirmation such as "tone
// set" or "source off", which is not shown (ui_audit.md, MAIN-13). The texts are the gateway's (generator.cpp: "no
// engine", "frequency or level is not a number", "in use by the sweep on the Sweeps page; the change was not made",
// the bursts' replies, "ended") and the engine's ("tone set", "held at the level limit", "refused: …"); the words are
// the generator page's (replyKind in generator.js).
function genReplyKind(text) {
    const t = text || "";
    if (!t) return null;
    if (/refused|out of range|no engine|not a number|not made|using the output|using output|failed|no output|full|no such/i.test(t))
        return "error";
    if (/level limit|bursts kept|continuously|ended|not play/i.test(t)) return "warning";
    return null;
}

// The tone's or a source's reply as this page shows it: this page's own, a refusal or a warning, with its kind for the
// colour; {text: "", kind: null} otherwise.
function genReply(m, path, text) {
    const t = own(m, path, text), kind = genReplyKind(t);
    return kind ? {text: t, kind} : {text: "", kind: null};
}

// The reply to Reset counters (generator.cpp, counters_message): the engine's refusal ("input counters: …") in the
// error colour; the plain "input counters reset at hh:mm:ss" is not shown (ui_audit.md, MAIN-8).
const countersRefusal = t => (/^(input|output|input and output) counters: /.test(t || "") ? t : "");

// What the reply to an input request is: an error, a warning, "" (shown plain) or null (not shown); the Settings dialog
// keeps the one list of the engine's replies (settings.js, replyKind).
const streamReplyKind = text => (globalThis.ScmSettings ? ScmSettings.replyKind(text) : null);

// The Input panel's reply line: the reply to the panel's own request (its processing buttons below) when it is this
// page's own and says something; the replies to the Settings dialog's requests show in the dialog (settings.js).
function streamReply(id, m, path) {
    const t = globalThis.ScmSettings?.from("input") === "page" ? own(m, path, m[path]) : "";
    const kind = streamReplyKind(t);
    const el = $(id);
    el.textContent = kind !== null ? t : "";
    el.title = el.textContent;
    el.className = "small" + (kind ? " status-" + kind : "");
}

// The scope's, the spectrum's and the band's fields follow the gateway's values whenever they are not being edited,
// so that a value the gateway clamped or another window changed shows here; the trigger level waits while it is
// dragged.
function followScopeFields(m) {
    const sc = m.scope, sp = m.spectrum;
    follow("span", String(sc.span)); follow("tmode", sc.mode); follow("tslope", sc.slope);
    follow("tpos", String(sc.position)); follow("tholdoff", +(sc.holdoff * 1000).toFixed(6));
    const typeBefore = $("ttype").value;
    follow("ttype", sc.type); follow("thyst", levelText(sc.hysteresis)); follow("twwhen", sc.window_when);
    follow("tpneg", sc.pulse_negative ? "1" : "0"); follow("tpcond", sc.pulse_condition);
    follow("tpmin", +(sc.width_min * 1000).toFixed(6)); follow("tpmax", +(sc.width_max * 1000).toFixed(6));
    follow("tgtone", String(sc.gen_tone)); follow("tgphase", sc.gen_phase_deg);
    if (!dragTrig) {
        follow("tlevel", levelText(sc.level));
        follow("twlow", levelText(sc.low)); follow("twhigh", levelText(sc.high));
    }
    if ($("ttype").value !== typeBefore) triggerFields();
    follow("nfft", String(sp.nfft)); follow("window", sp.window); follow("overlap", String(sp.overlap));
    follow("m-flo", m.measure.f_lo); follow("m-fhi", m.measure.f_hi); follow("m-harm", m.measure.harmonics);
    follow("m-jtest", String(m.measure.jtest || 0)); follow("m-jmargin", m.measure.jtest_margin_db ?? 10);
    showFields("jtest", $("m-jtest").value !== "0" ? "on" : "");
    // the spectrum's averaging, cross form, triggering and overload rejection and the spectrogram's analysis at every
    // state, not only the first, so that this page does not send older values back after another page or a preset set
    // them (plan Section 86.14); the averaging list's value holds the mode and the length's kind, as at the first state
    const before = [$("avg").value, $("cross").value, $("spec-triggered").checked].join("|");
    const avg = sp.average, by = (avg === "peak" || avg === "none") ? "unbounded" : sp.length_by;
    follow("avg", (sp.vector && sp.triggered && avg !== "peak" && avg !== "none" ? "v" : "") + avg + ":" +
           (avg === "exponential" && by === "unbounded" ? "count" : by));
    follow("avg-count", sp.count);
    follow("avg-seconds", sp.seconds);
    follow("cross", sp.cross);
    follow("avg-reject", !!sp.reject_overload, "checked");
    follow("spec-triggered", !!sp.triggered, "checked");
    if (Array.isArray(sp.pair) && $("cross-a").options.length > Math.max(sp.pair[0], sp.pair[1])) {
        follow("cross-a", String(sp.pair[0]));
        follow("cross-b", String(sp.pair[1]));
    }
    if ([$("avg").value, $("cross").value, $("spec-triggered").checked].join("|") !== before) {
        vectorOptions();
        averagingInputs();
        crossFields();
    }
    const sg = m.spectrogram;
    if (sg) {
        follow("sg-nfft", String(sg.nfft)); follow("sg-window", sg.window); follow("sg-overlap", String(sg.overlap));
        if (sg.max_rows !== undefined) follow("sg-maxrows", String(sg.max_rows));
        if (sg.combine) follow("sg-combine", sg.combine);
    }
}

// ---- the spectrum's views kept by the gateway (framework_plan.md, Section 86.14; interfaces.md, Section 18) ---------
// The power or density view, the octave bands, the band power box and the level axes go to the gateway at each change
// as {type: "spectrum_view", ...}, with the views that differ from what the gateway was last seen to hold (ScmFollow,
// follow.js). While the gateway holds none (state.spectrum_view null, after it starts), the page sends the choice it
// kept in the browser; once it holds one, the controls follow it at each state, except one with the focus and a view
// this page sent that the state does not show yet (race_audit.md, RACE-13 and RACE-14), and the browser's copy follows
// too. The page computes them all as before.
const VIEW_IDS = ["spec-units", "rta-on", "rta-bands", "band-on", "band-lo", "band-hi", "spec-laxis", "sg-laxis"];
function viewNow() {
    const n = id => { const v = Number($(id).value); return $(id).value !== "" && Number.isFinite(v) ? v : null; };
    return {units: $("spec-units").value, octave_bands: {on: $("rta-on").checked, bands: n("rta-bands")},
            band_power: {on: $("band-on").checked, lo_hz: n("band-lo"), hi_hz: n("band-hi")},
            level_axis: specLinear() ? "linear" : "db", sg_level_axis: sgLinear() ? "linear" : "db"};
}
const viewFollow = ScmFollow.form();  // what the gateway holds, and the views sent that it has not shown yet
function sendView() {
    if (!synced) return;  // the first state decides whose views count
    const changed = viewFollow.changes(viewNow());
    if (!Object.keys(changed).length) return;
    if (ws && ws.readyState === 1 && send(Object.assign({type: "spectrum_view"}, changed)) !== false)
        viewFollow.sent(changed);
}
function followView(v) {
    if (!v || typeof v !== "object") return;
    const shown = JSON.stringify(viewNow());
    viewFollow.follow(v, (key, val) => {  // view by view, one this page sent and the state does not show held back
        if (key === "units") follow("spec-units", val);
        else if (key === "level_axis" && (val === "linear" || val === "db"))
            follow("spec-laxis", val === "linear" ? "lin" : "db");
        else if (key === "sg_level_axis" && (val === "linear" || val === "db"))
            follow("sg-laxis", val === "linear" ? "lin" : "db");
        else if (key === "octave_bands" && val) {
            follow("rta-on", val.on === true, "checked");
            follow("rta-bands", String(val.bands));
        } else if (key === "band_power" && val) {
            follow("band-on", val.on === true, "checked");
            if (Number.isFinite(val.lo_hz)) follow("band-lo", val.lo_hz);
            if (Number.isFinite(val.hi_hz)) follow("band-hi", val.hi_hz);
        }
    });
    if (JSON.stringify(viewNow()) === shown) return;
    for (const id of VIEW_IDS) {  // the browser's copy, as header.js keeps the page's remembered controls
        const el = $(id);
        try { localStorage.setItem("scm-ui:/:" + id, el.type === "checkbox" ? String(el.checked) : el.value); }
        catch (_) { /* not kept */ }
    }
    rtaFields();
    bandFields();
    laxisFields();
    specCsvLink();
    unitsChanged();
    updateSpecInfo();
    requestDraw();
}
VIEW_IDS.forEach(id => $(id).addEventListener("change", sendView));

// A channel list's choice, or, while the list is empty, the channel the gateway has (kept; dflt without one): a page
// sends the scope's settings at its first state before it fills its lists, and with no input open they stay empty, so
// an empty list must not send channel 1 over the gateway's choice (framework_plan.md, Section 86.3).
function listChannel(id, kept, dflt) {
    const v = $(id).value;
    if (v !== "" && v !== undefined && v !== null) return parseInt(v, 10);
    return Number.isInteger(kept) && kept >= 0 ? kept : dflt;
}

function sendScope(action) {
    // a field that holds no number (an entry refused here and kept until the next action, MAIN-11) sends the value the
    // gateway has, not a default
    const sc = state && state.scope ? state.scope : {};
    const had = (k, d, k2 = 1) => (Number.isFinite(sc[k]) ? sc[k] * k2 : d);
    const m = {type: "scope", span: parseFloat($("span").value), mode: $("tmode").value, trigger: $("ttype").value,
               level: num("tlevel", had("level", 0)), channel: listChannel("tchan", sc.channel, 0),
               slope: $("tslope").value, position: parseFloat($("tpos").value),
               holdoff: num("tholdoff", had("holdoff", 0, 1000)) / 1000, hysteresis: num("thyst", had("hysteresis", 0)),
               low: num("twlow", had("low", -0.5)), high: num("twhigh", had("high", 0.5)), window_when: $("twwhen").value,
               pulse_negative: $("tpneg").value === "1", pulse_condition: $("tpcond").value,
               width_min: num("tpmin", had("width_min", 1, 1000)) / 1000,
               width_max: num("tpmax", had("width_max", 2, 1000)) / 1000,
               gen_tone: parseInt($("tgtone").value, 10) || 0, gen_phase_deg: num("tgphase", had("gen_phase_deg", 0)),
               pixels: scopePixels()};
    sentScopePixels = m.pixels;
    if (action) m.action = action;
    send(m);
}

// Show only the fields that the chosen trigger type or source kind uses (data-trig, data-kind); interfaces.md,
// Section 9.1, item 2.
function showFields(attr, value) {
    document.querySelectorAll(`[data-${attr}]`).forEach(el => { el.hidden = !el.dataset[attr].split(" ").includes(value); });
}

// The trigger's fields: those of its type, and none at all in free-running mode.
function triggerFields() {
    const free = $("tmode").value === "free";
    showFields("trig", free ? "" : $("ttype").value);
    for (const id of ["ttype", "tpos", "tholdoff"]) {
        $(id).hidden = free;
        const lab = document.querySelector(`label[for="${id}"]`);
        if (lab) lab.hidden = free;
    }
}

// Folded boxes keep their open state for the page's session (Section 9.1, item 4).
function sendMeasure() {
    send({type: "measure", f_lo: num("m-flo", 20), f_hi: num("m-fhi", 20000),
          harmonics: parseInt($("m-harm").value, 10) || 9,
          jtest: parseInt($("m-jtest").value, 10) || 0, jtest_margin_db: num("m-jmargin", 10)});
}

// The J-test reading (interfaces.md, Section 18.1; framework_plan.md, Section 87). Set for the J-test: the spectrum
// at 65536 points or more, the 7-term Blackman-Harris window and a linear average until stopped, sent as the
// spectrum's own lists send them.
function setForJtest() {
    if (!(parseInt($("nfft").value, 10) >= 65536)) $("nfft").value = "65536";
    $("window").value = "blackmanharris7";
    $("avg").value = "linear:unbounded";
    averagingInputs();
    sendSpectrum();
    showFftPicks();
}

// The line under the source line while the J-test reading is on: it asks for the pattern, which the reading does not
// check or enforce, until a source plays the preset; then it names the source and what keeps the words from reaching
// the converter unchanged (Section 87.1). A room of its own of four lines, so that its text never moves the tables.
const JT_FORMAT_BITS = {int16: 16, int24: 24, "int24-in-32": 24, int32: 32, float32: 24};
function jtestMessage(m) {
    const el = $("m-jtest-msg");
    const bits = m && m.measure ? Number(m.measure.jtest) || 0 : 0;
    el.hidden = !bits;
    if (!bits) return;
    const plays = (m.sources || []).map((s, i) => ({s, i})).filter(({s}) => s && (s.on || s.playing) &&
        s.kind === "table" && s.table_source === "preset" && /^jtest(16|24)$/.test(s.table_name || ""));
    let text, warn = true;
    if (!plays.length) {
        text = `Load the J-test pattern to use this reading: Generator page, arbitrary waveform, preset J-test, ` +
            `${bits} bit; or play it from another source.`;
    } else {
        const {s, i} = plays[0], pb = s.table_name === "jtest16" ? 16 : 24, out = m.output, notes = [];
        if (pb !== bits) notes.push(`the reading is set for ${bits} bit`);
        if (out && out.share_mode && out.share_mode !== "exclusive") notes.push("a shared output: the mixer changes the words");
        const fb = out ? JT_FORMAT_BITS[out.format] : undefined;
        if (fb && fb < pb) notes.push(`the output takes ${fb}-bit words`);
        text = `Source ${i + 1} plays the ${pb}-bit J-test pattern` + (notes.length ? `; ${notes.join("; ")}.` : ".");
        warn = notes.length > 0;
    }
    putText(el, text, text);
    setCls(el, "small" + (warn ? " status-warning" : ""));
}

function sendSpectrum(extra) {
    if (!extra || extra.action !== "stop") { specSingleArmed = false; specSingleSkip = 0; specSingleFreeze = false; }
    const [kind, lengthBy] = $("avg").value.split(":");
    const vector = kind[0] === "v", average = vector ? kind.slice(1) : kind;  // the vector averages (Section 52)
    const kept = state && state.spectrum && Array.isArray(state.spectrum.pair) ? state.spectrum.pair : [];
    send(Object.assign({type: "spectrum", nfft: parseInt($("nfft").value, 10), window: $("window").value,
                        overlap: parseFloat($("overlap").value), average, length_by: lengthBy, count: parseInt($("avg-count").value, 10) || 1,
                        seconds: parseFloat($("avg-seconds").value) || 1, cross: $("cross").value,
                        pair: [listChannel("cross-a", kept[0], 0), listChannel("cross-b", kept[1], 1)],
                        invert: $("cross-inv").checked,  // the second channel with the opposite sign (Section 85.6)
                        triggered: $("spec-triggered").checked, reject_overload: $("avg-reject").checked, vector},
                       extra || {}));
}

// The averaging's box (interfaces.md, Section 9.1): only the length the mode uses, Restart only where an average can
// start again, and a summary line that names the mode until the first readout states the progress.
const AVG_TEXT = {"linear:unbounded": "linear, until stopped", "linear:count": "linear, a number of FFT frames",
                  "vlinear:count": "vector, a number of FFT frames", "vlinear:unbounded": "vector, until stopped",
                  "vexponential:count": "vector, exponential",
                  "linear:seconds": "linear, a duration", "exponential:count": "exponential",
                  "exponential:seconds": "exponential", "peak:unbounded": "peak hold",
                  "none:unbounded": "latest FFT frame only"};
let lastHold = false;  // from the newest state/readout: Stop and Continue share one button
let lastComplete = false;
let specSingleArmed = false, specSingleSkip = 0, specSingleFreeze = false;
let lastSegments = 0;  // FFT frames in the spectrum's average, which an input reopening restarts
let lastEqSegments = 1;  // their equivalent count (interfaces.md, Section 11.2), for the background's median (Section 172)

function averagingInputs() {
    const [average, lengthBy] = $("avg").value.split(":");
    showFields("avglen", lengthBy);
    showFields("reject", $("avg-reject").checked ? "on" : "");
    $("avg-restart").hidden = average === "none";
    $("avg-sum").textContent = "Averaging: " + (AVG_TEXT[$("avg").value] || "");
    $("avg-sum").title = $("avg-sum").textContent;  // one line, cut with an ellipsis (style.css; ui_audit.md, MAIN-5)
}

// The cross-spectrum's box: the channel pair and the noise line only while it is on, and the form and pair in its
// summary line; the whole box is hidden with fewer than two input channels (in showState).
function crossFields(extra) {
    const form = $("cross").value, on = form !== "off";
    showFields("crosson", on ? "on" : "");
    showFields("crossform", on ? "spec" : "");  // after crosson: the noise line
    // each list offers every channel but the one chosen in the other: a channel with itself is its own spectrum
    for (const [id, other] of [["cross-a", "cross-b"], ["cross-b", "cross-a"]])
        for (const o of $(id).options || []) {
            const dis = o.value === $(other).value;
            if (o.disabled !== dis) o.disabled = dis;
        }
    const a = parseInt($("cross-a").value || "0", 10) + 1, b = parseInt($("cross-b").value || "1", 10) + 1;
    $("cross-sum").textContent = on ?
        `Cross-spectrum: ${CROSS_TEXT[form] || form}, channels ${a} and ${b}` +
        `${$("cross-inv").checked ? ", second inverted" : ""}${extra || ""}` :
        "Cross-spectrum: off";
    $("cross-sum").title = $("cross-sum").textContent;  // one line, cut with an ellipsis (MAIN-5)
}

function sendSpectrogram() {
    send({type: "spectrogram", nfft: parseInt($("sg-nfft").value, 10), window: $("sg-window").value,
          overlap: parseFloat($("sg-overlap").value),
          max_rows: parseInt($("sg-maxrows").value, 10), combine: $("sg-combine").value,
          channel: listChannel("sg-chan", state && state.spectrogram ? state.spectrogram.channel : undefined, 0)});
}

// While the tab is hidden nothing is drawn, so the views of which a page shows only the newest frame are not asked
// for: the scope, its persistence and the spectrum. Nor are the spectrogram's rows, so that a hidden page spares its
// client their traffic and keeping (framework_plan.md, Section 186.5, the way H2, the user's choice): the picture keeps
// the rows it had, and the time hidden shows as a gap, which the break flag of the first rows after the pause marks and
// whose length the rows' times give (Section 186.6, the ways G2 and G3). The readout keeps coming. When the tab shows
// again the gateway sends each view's newest frame at once (Section 8) and the rows from then on; the engine counts
// every trace into the persistence meanwhile.
// While the X-Y window is open the scope's traces are asked for with the tab hidden too, since the window draws
// them, and its picture (xy_persist) while its grading is on (Section 33); not while the window itself is hidden, which
// draws neither, its grading staying on in the engine (framework_plan.md, Section 156.18). While the 3D waterfall
// window is open, hidden or not, the spectrogram's rows are asked for with the spectrogram unticked or the tab hidden
// too, since the window builds its stack from them (Section 35).
function sendViews() {
    const shown = !document.hidden;
    send({type: "views", scope: (shown && $("show-scope").checked) || xyShown(), spectrum: shown && $("show-spectrum").checked,
          spectrogram: (shown && $("show-spectrogram").checked) || wfOpen(), persist: shown && $("show-scope").checked,
          readout: true, xy_persist: xyGrade !== null && xyShown()});
}
document.addEventListener("visibilitychange", () => { if (synced) sendViews(); });

function outputMask() {
    let mask = 0;
    document.querySelectorAll("#outs input").forEach((el, i) => { if (el.checked) mask |= 1 << i; });
    return mask;
}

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
    $(id).title = $(id).textContent;
    $(id).className = "small" + (bad.length ? " status-error" : "");
    return bad.length === 0;
}

function sendTone(on, extra) {
    if (on && !fieldNote("tone-msg", badFields(["freq", "level"]))) return;
    if (!on) fieldNote("tone-msg", []);
    const mask = outputMask();
    // On this page a tone is started to be heard, so one with no output ticked is not started (the engine would play
    // it on none); the page says so, as it does for the sources.
    if (mask === 0 && on && document.querySelectorAll("#outs input").length > 0) {
        actionNote("tone-msg", "Tick at least one output.", "small");
        return;
    }
    if (mask === 0) on = false;
    const m = {type: "tone", on: on, freq_hz: parseFloat($("freq").value), dbfs: parseFloat($("level").value),
               channels: mask, lock_fft_bin: $("tone-lock-bin").checked};
    send(Object.assign(m, extra || {}));  // extra: a knob's step marked continuous (framework_plan.md, Section 154)
    sentEdits(TONE_FIELDS);
    delete $("outs").dataset.edited;
}

// ---- fields shared with other pages: the tone and the sources (interfaces.md, Section 8.1) ----------------------
// They follow the gateway's state at every state message, so that a click here never sends back values another page
// has changed since. A field keeps the user's value while it has focus, and after the user changed it until a message
// carries it ("edited").
const TONE_FIELDS = ["freq", "level"];
const SOURCE_FIELDS = ["src-kind", "src-shape", "src-sweep", "src-dist", "src-colour", "src-phases", "src-freq",
                       "src-freq2", "src-level", "src-value", "src-duty", "src-phase", "src-length", "src-fade",
                       "src-repeat", "src-period", "src-order", "src-seed", "src-ramp", "src-bperiod", "src-bon",
                       "src-tones", "src-tone-db", "src-signal", "src-pwidth", "src-punit"];
const SUB_FIELD = {wave: "src-shape", sweep: "src-sweep", white: "src-dist", periodic: "src-colour",
                   multitone: "src-phases"};

function sentEdits(ids) {
    for (const id of ids) delete $(id).dataset.edited;
}

function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}

// The tone generator's frequency knob (knob.js; interfaces.md, Section 8.8): a playing tone is retuned at each step
// with its phase running on, the message marked continuous (framework_plan.md, Section 154), at most every 50 ms and
// the last value always sent; a tone that is off keeps the value for Start tone. The largest frequency is the last
// millihertz below half the output's rate. The level knob's steps go as a change of the field does (toneKnobSend).
const toneKnobSend = Knob.throttle(() => sendTone(true), 50);
const toneFreqKnobSend = Knob.throttle(() => sendTone(true, {continuous: true}), 50);
const KNOB_TONE = {
    title: "Tone 1: frequency", input: $("freq"), unit: "Hz", decimals: 3, min: () => 1,
    max: () => {
        const fs = state && state.output && state.output.rate > 0 ? state.output.rate : 0;
        return fs > 0 ? (Math.ceil(fs / 2 * 1000) - 1) / 1000 : 1e6;
    },
    apply() {
        if (state && state.tone && state.tone.on) toneFreqKnobSend();
        else $("freq").dataset.edited = "1";
    },
    status: () => (state && state.tone && state.tone.on ? "Each step retunes the tone, its phase running on."
                                                         : "The tone is off: Start tone plays this frequency."),
};

// Output boxes from a channel mask: a mask of 0 is no output (a row the Generator page left on to modulate another,
// framework_plan.md, Section 119), and a mask with bits above the outputs, as 0xFFFFFFFF, every output.
function followMask(boxId, mask) {
    const box = $(boxId);
    if (box.dataset.edited || box.contains(document.activeElement)) return;
    box.querySelectorAll("input").forEach((cb, i) => { cb.checked = ((mask >> i) & 1) === 1; });
}

function followTone(t) {
    follow("freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);
    Knob.refresh();
    follow("level", t.dbfs);
    follow("tone-lock-bin", !!t.lock_fft_bin, "checked");
    followMask("outs", t.channels || 0);
}

// The source fields from the gateway's record of source number k; `fresh` (another source number chosen, or the first
// state) drops the user's unsent edits first.
function followSource(k, fresh) {
    if (!state || !state.sources) return;
    const s = state.sources[k];
    if (fresh) { sentEdits(SOURCE_FIELDS); delete $("src-outs").dataset.edited; }
    const kindBefore = $("src-kind").value;
    follow("src-kind", s.kind);
    const sub = SUB_FIELD[s.kind];
    if (sub) follow(sub, String(s.sub));
    follow("src-freq", s.freq); follow("src-freq2", s.freq2);
    follow("src-level", s.kind === "multitone" ? mtLevelDb(s) : s.level_db);  // a multitone's: the sum's peak
    follow("src-value", s.value); follow("src-duty", +(s.duty * 100).toFixed(6)); follow("src-phase", s.phase_deg);
    follow("src-length", s.length); follow("src-fade", s.fade_ms); follow("src-repeat", s.repeat);
    follow("src-period", String(s.period)); follow("src-order", s.order); follow("src-seed", s.seed);
    follow("src-ramp", s.ramp_ms); follow("src-bperiod", s.burst_period); follow("src-bon", s.burst_on);
    follow("src-tones", s.tones.map(t => t[0]).join(" "));
    follow("src-tone-db", mtRelText(mtRel(s.tones)));
    follow("src-signal", MT_SIGNALS[s.signal] ? s.signal : "");
    follow("src-pwidth", s.pulse_width > 0 ? s.pulse_width : "");
    follow("src-punit", s.pulse_unit === "us" ? "us" : "samples");
    followMask("src-outs", s.channels || 0);
    if (fresh || $("src-kind").value !== kindBefore) kindFields();
}

// The source's fields for its kind, and its level labelled peak or rms as the kind takes it (usability review 6.3).
function kindFields() {
    showFields("kind", $("src-kind").value);
    const lab = document.querySelector ? document.querySelector('label[for="src-level"]') : null;
    if (lab) lab.textContent = sourceLevelLabel($("src-kind").value);
    pulseFields();
}

// A square set by its pulse width (framework_plan.md, Section 126.7): the width and its unit apply to the square
// alone, and while a width is set the duty field shows the duty it gives, as the gateway will set it, and takes no
// typing.
const outputRateNow = () => (state && state.output && state.output.rate > 0 ? state.output.rate : 0);
function pulseFields() {
    const square = $("src-kind").value === "wave" && Number($("src-shape").value) === 0;
    for (const id of ["src-pwidth", "src-punit"]) $(id).disabled = !square;
    const w = num("src-pwidth", 0), byWidth = square && w > 0;
    $("src-duty").disabled = byWidth;
    if (!byWidth) return;
    const d = pulseDuty(w, $("src-punit").value, num("src-freq", 0), outputRateNow());
    if (d !== null && d > 0 && d < 1) $("src-duty").value = String(+(d * 100).toPrecision(6));
}

function maskOf(boxId) {
    let mask = 0;
    document.querySelectorAll(`#${boxId} input`).forEach((el, i) => { if (el.checked) mask |= 1 << i; });
    return mask;
}

function sourceMessage() {
    const kind = $("src-kind").value;
    const sub = {wave: "src-shape", sweep: "src-sweep", white: "src-dist", periodic: "src-colour", multitone: "src-phases"}[kind];
    const level = num("src-level", -20);
    // a multitone: each tone's level from Tone levels and the level, the peak of the tones' sum (Section 123); the
    // signal the list shows, if the fields still hold it
    const shown = $("src-signal").value;
    const signal = kind === "multitone" && shown && mtSignalOf($("src-tones").value, $("src-tone-db").value) === shown ?
        shown : "";
    const tones = mtTones($("src-tones").value, $("src-tone-db").value, level, signal);
    return {type: "source", slot: parseInt($("src-slot").value, 10), kind, sub: sub ? parseInt($(sub).value, 10) : 0,
            freq: num("src-freq", 1000), freq2: num("src-freq2", 10000), level_db: level, value: num("src-value", 0),
            duty: num("src-duty", 50) / 100, phase_deg: num("src-phase", 0), length: num("src-length", 1),
            fade_ms: num("src-fade", 10), repeat: num("src-repeat", 0), period: parseInt($("src-period").value, 10),
            order: parseInt($("src-order").value, 10) || 16, seed: parseInt($("src-seed").value, 10) || 1,
            ramp_ms: num("src-ramp", 10), tones, signal, channels: maskOf("src-outs"),
            pulse_width: num("src-pwidth", 0) > 0 ? num("src-pwidth", 0) : 0, pulse_unit: $("src-punit").value,
            burst_period: num("src-bperiod", 0), burst_on: num("src-bon", 0)};
}

function startSource() {
    if (!fieldNote("src-msg", badFields(["src-freq", "src-freq2", "src-level", "src-value", "src-duty", "src-phase", "src-length", "src-fade", "src-repeat", "src-order", "src-seed", "src-ramp"]))) return;
    const why = dutyProblem($("src-kind").value, $("src-shape").value, num("src-duty", NaN), num("src-pwidth", 0),
                            $("src-punit").value, num("src-freq", 0), outputRateNow());
    if (why) {  // the duty's ends and a width not shorter than the period (Section 126.7)
        actionNote("src-msg", why, "small");
        return;
    }
    const m = sourceMessage();
    // The engine reads a mask of 0 as every channel, so a source with no output ticked is not started.
    if (m.channels === 0 && document.querySelectorAll("#src-outs input").length > 0) {
        // under the Start button, kept until the next action; the sources' state line is rewritten by every state
        actionNote("src-msg", "Tick at least one output.", "small");
        return;
    }
    m.on = true;
    send(m);
    sentEdits(SOURCE_FIELDS);
    delete $("src-outs").dataset.edited;
}


const SOURCE_NAMES = {wave: ["square", "triangle", "sawtooth"], white: "white noise", pink: "pink noise", sweep: "sweep",
                      periodic: "periodic noise", multitone: "multitone", mls: "maximum-length sequence", dc: "DC"};

// A source's level says whether it is a peak or an rms (interfaces.md, Section 8.3; ui_audit.md, MAIN-19), as the
// source's level field does (sourceLevelLabel, plot.js): "-20.0 dBFS peak", "dBFS rms" for the noises, and the peak
// of the tones' sum for a multitone (Section 123).
const sourceLevelWords = kind => RMS_KINDS.includes(kind) ? "dBFS rms" : kind === "multitone" ? "dBFS peak of the sum" :
    "dBFS peak";

function sourceText(s, k) {
    let name = SOURCE_NAMES[s.kind];
    if (Array.isArray(name)) name = name[s.sub] || name[0];
    if (s.kind === "multitone" && MT_SIGNALS[s.signal]) name += `, ${MT_SIGNALS[s.signal].name}`;
    let t = `Source ${k + 1}: ${name}`;
    if (s.applied_db !== null) t += `, ${s.applied_db.toFixed(1)} ${sourceLevelWords(s.kind)}`;
    if (s.kind === "multitone" && s.info) t += `, crest factor ${s.info.toFixed(2)}`;
    if (s.kind === "sweep" && s.info) t += `, ${s.info.toFixed(3)} s`;
    if (s.burst_period > 0) t += `, bursts of ${s.burst_on} s every ${s.burst_period} s`;
    return t;
}

function parseFrame(buf) {
    const dv = new DataView(buf);
    const f = {kind: dv.getUint32(0, true), channels: dv.getUint32(4, true), points: dv.getUint32(8, true),
               flags: dv.getUint32(12, true), x0: dv.getFloat64(16, true), dx: dv.getFloat64(24, true)};
    if (f.kind === KIND_SCOPE || f.kind === KIND_SPECTRUM) f.data = new Float32Array(buf, 32, f.channels * f.points);
    if (f.kind === KIND_SCOPE && (f.flags & FLAG_MARGIN) && !(f.flags & 1)) {
        const m = (f.flags >>> 24) & 0xff, all = f.points, n = all - 2 * m;
        if (m > 0 && n >= 2) {
            f.wide = {data: f.data, points: all, x0: f.x0 - m * f.dx, margin: m};
            const span = new Float32Array(f.channels * n);
            for (let ch = 0; ch < f.channels; ch++) span.set(f.data.subarray(ch * all + m, ch * all + m + n), ch * n);
            f.data = span;
            f.points = n;
        }
    }
    // then width, height, generation, flags, traces (or frames) counted, the page's number
    if (f.kind === KIND_PERSIST || f.kind === KIND_XY_PERSIST) {
        f.w = dv.getUint32(32, true);
        f.h = dv.getUint32(36, true);
        f.generation = dv.getUint32(40, true);
        f.pflags = dv.getUint32(44, true);
        f.records = dv.getFloat64(48, true);
        f.seq = dv.getFloat64(56, true);
        // With bit 17, then the fade at publication, its rate of decay (per second) and the rows touched, first and
        // end (interfaces.md, Section 24.5): the bytes are those of fade 1, and the page fades them from the moment
        // the picture came. Without it every row may be lit and the bytes carry their fade.
        let at = 64;
        f.fade = 1; f.rate = 0; f.rowFirst = 0; f.rowEnd = f.h;
        if (f.flags & FLAG_FADE_ROWS) {
            f.fade = Math.min(1, Math.max(0, dv.getFloat64(64, true) || 0));
            f.rate = Math.max(0, dv.getFloat64(72, true) || 0);
            f.rowEnd = Math.min(dv.getUint32(84, true), f.h);
            f.rowFirst = Math.min(dv.getUint32(80, true), f.rowEnd);
            at = 88;
        }
        // With bit 19, then what the picture holds, a 64-bit float: the X-Y picture's frames (Section 33.5), the
        // scope's traces (Section 24.5).
        f.framesHeld = null;
        if (f.flags & FLAG_FRAMES_HELD) {
            f.framesHeld = dv.getFloat64(at, true);
            at += 8;
        }
        f.arrived = persistClock();
        // The bytes are decoded when the picture is first drawn or read: of several pictures that arrive between two
        // frames of the display only the newest is decoded. Deflated bytes (bit 18) are inflated first, by
        // inflatePersist, which then sets them.
        const body = new Uint8Array(buf, at);
        if (f.flags & FLAG_DEFLATE) f.deflated = body;
        else persistBody(f, body);
    }
    return f;
}

// A persistence picture's bytes from its body: the zero-run coding (bit 16), decoded on first use, or the bytes.
function persistBody(f, body) {
    const n = f.channels * f.w * f.h;
    f.coded = (f.flags & FLAG_ZERO_RUNS) ? body : null;
    let bytes = f.coded ? null : body.subarray(0, n);
    Object.defineProperty(f, "bytes", {get: () => bytes || (bytes = zeroRunsDecode(body, n)), configurable: true});
}

// A deflated picture (bit 18; interfaces.md, Section 24.5) is inflated with the browser's DecompressionStream, which
// works asynchronously. Of pictures that arrive while one is inflated the newest wins: a picture that finishes after a
// newer one has come is dropped. The returned promise settles when the picture is taken or dropped.
let persistTicket = 0;  // the number of the newest picture that arrived
// A picture of either kind: current() says whether it is still the newest when it is inflated, take(f) takes it then.
function inflatePicture(f, current, take) {
    const stream = new Blob([f.deflated]).stream().pipeThrough(new DecompressionStream("deflate"));
    return new Response(stream).arrayBuffer().then(buf => {
        if (!current()) return;
        delete f.deflated;
        persistBody(f, new Uint8Array(buf));
        take(f);
    }, err => console.warn("persistence picture: inflating failed", err));
}
function inflatePersist(f, ticket) {
    return inflatePicture(f, () => ticket === persistTicket, takePersist);
}

function takePersist(f) {
    // The same picture again (the gateway's newest, which it sends when the page asks for the view again, as when the
    // tab shows again) keeps the moment it first came, from which its fade runs (Section 24.5): the engine publishes
    // no two pictures of the same settings, generation and traces counted.
    const p = persistFrame;
    if (p && p.seq === f.seq && p.generation === f.generation && p.records === f.records && p.w === f.w &&
        p.h === f.h && p.fade === f.fade) f.arrived = p.arrived;
    persistFrame = f;
    requestDraw("scope");
}

// Zero-run coding (interfaces.md, Section 24.5; gateway/src/zero_runs.h): tokens of the number of zero bytes and the
// number of literal bytes, both unsigned LEB128, then the literal bytes, until the n bytes are filled.
function zeroRunsDecode(src, n) {
    const out = new Uint8Array(n), len = src.length;
    let i = 0, o = 0;
    while (i < len) {
        let z = 0, l = 0, shift = 0, v;
        do { v = src[i++]; z |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
        shift = 0;
        do { v = src[i++]; l |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
        if (i > len || z > n - o || l > n - o - z || l > len - i) throw new Error("persistence picture: damaged coding");
        o += z;  // the zeros are there already
        out.set(src.subarray(i, i + l), o);
        o += l;
        i += l;
    }
    if (o !== n) throw new Error("persistence picture: coding ends short");
    return out;
}

// A list of input channels (framework_plan.md, Section 145.11): the active ones of n (every one without a list), each
// value its index from 0; a channel in use that the list leaves out stays, marked "(not active)" (Section 145.13).
// Built again only when what it offers changes, its value kept; true when it was built again.
function setOptions(select, n, label, active, inUse) {
    const keep = select.value;
    const chans = [];
    for (let i = 0; i < n; i++) if (!Array.isArray(active) || active.includes(i + 1)) chans.push(i);
    const extra = Number.isInteger(inUse) && inUse >= 0 && inUse < n && !chans.includes(inUse) ? inUse : -1;
    const key = `${n}|${chans.join(",")}|${extra}`;
    if (select.dataset && select.dataset.chans === key) return false;
    if (select.dataset) select.dataset.chans = key;
    select.innerHTML = "";
    const all = extra >= 0 ? [...chans, extra].sort((a, b) => a - b) : chans;
    for (const i of all) select.add(new Option(label(i) + (i === extra ? " (not active)" : ""), String(i)));
    if (keep !== "" && all.includes(parseInt(keep, 10))) select.value = keep;
    return true;
}

function setSourceOutputs(n) {
    const box = $("src-outs");
    if (n === 0) { box.textContent = "no output stream"; return; }
    if (box.querySelectorAll("input").length === n) return;
    box.textContent = "";
    for (let i = 0; i < n; i++) {
        const lab = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox"; cb.checked = true;
        lab.append(cb, " " + (i + 1) + " ");
        box.append(lab);
    }
}

function setOutputs(n) {
    const box = $("outs");
    if (n === 0) { box.textContent = "no output stream"; return; }
    if (box.querySelectorAll("input").length === n) return;
    box.textContent = "";
    for (let i = 0; i < n; i++) {
        const lab = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox"; cb.checked = true;
        cb.addEventListener("change", () => {
            if (state && state.tone.on && outputMask() === 0) {  // a playing tone keeps at least one output
                cb.checked = true;
                actionNote("tone-msg", "The tone keeps at least one output; Stop switches it off.", "small");
                return;
            }
            if (state && state.tone.on) sendTone(true);
        });
        lab.append(cb, " " + (i + 1) + " ");
        box.append(lab);
    }
}

// A stream's mode by the names of the Mode lists (ui_audit.md, MAIN-19): "Exclusive", "Shared", and "Shared, raw" for
// an input whose Windows processing is bypassed (`raw` false for the output, whose list has no raw choice); "ASIO" for
// a stream on an ASIO driver (framework_plan.md, Section 110.19).
function modeName(s, raw = true) {
    if (!s) return "";
    if (s.asio) return "ASIO";
    if (s.share_mode === "exclusive") return "Exclusive";
    return raw && s.processing && s.processing.raw_active ? "Shared, raw" : "Shared";
}

function streamText(s, title) {
    if (!s) return `<div>${title}: none</div>`;
    return `<div>${title}: ${esc(s.device)}<br>${s.rate} Hz, ${s.channels} channels, ${s.format}; ` +
           `mode: ${modeName(s, title === "Input")}; ${s.wait_mode}-driven, buffer ${s.buffer_frames} frames, ` +
           `measured ${fnum(s.measured_rate_hz, 6, 2, false)} Hz, ` +
           `${s.state}</div>`;
}

// Windows' processing of a shared-mode input (interfaces.md Section 17). The panel is shown only while an input is
// open; the warning and its ways out only while Windows still applies an effect to the stream (Section 9.1).
// Whether the panel last showed a problem; it opens or folds itself when this changes. It starts as no problem, so
// that the first state leaves the panel as header.js restored it unless an effect is on (Section 17.3, item 6).
let procProblem = false;

// On Linux (interfaces.md, Section 27) the input has no raw or Windows-processed shared mode: shared mode is PipeWire's
// PCM "default", and a card opens only in exclusive mode (Section 27.3); the panel's mode line says which. On Android
// (Section 27.6) the panel speaks of Android's processing where it speaks of Windows' elsewhere: the unprocessed preset
// is raw, the processed one default, and Android lists no effects. The gateway names its platform in the state's
// `platform`.
const onLinux = m => !!(m && m.platform === "linux");
const onAndroid = m => !!(m && m.platform === "android");

function showProcessing(m) {
    const s = m.input, p = s ? s.processing : null;
    streamReply("proc-reply", m, "input_message");
    // The panel stays without an input stream, its lines saying there is none (ui_audit.md, MAIN-20); an input is
    // chosen in the Settings dialog (settings.js).
    if (!s) {
        putText($("in-line"), "No input stream.");
        putText($("proc-line"), "");
        $("proc-warning").hidden = true;
        $("proc-changed").hidden = true;
        if (procProblem) $("proc-fold").open = false;
        procProblem = false;
        putText($("proc-summary"), "none", "No input stream");
        setCls($("proc-summary"), "small");
        return;
    }
    const exclusive = s.share_mode === "exclusive", linux = onLinux(m), android = onAndroid(m);
    // the system that processes a shared input: Windows, or on Android Android itself (the exclusive line keeps its
    // length, the others grow by a character at most)
    const sys = android ? "Android" : "Windows", sysOf = android ? "Android's" : "Windows'";
    let line, why = "";
    // the mode by the name of the Mode list, then what it means here (ui_audit.md, MAIN-19). On Android a raw input is
    // AAudio's unprocessed preset asked for, which a device without support for it may still process, and exclusive
    // access bypasses Android's mixer while the device's own processing is unknown: the lines say what was asked, their
    // titles what is not known (android_aaudio_review.md, finding 6)
    if (linux) line = exclusive ? "Mode: Exclusive. The engine opens the card directly, without PipeWire."
                                : "Mode: Shared. The input goes through PipeWire.";
    else if (exclusive && android) {
        line = "Mode: Exclusive. The input bypasses Android's mixer.";
        why = "Exclusive access takes the input past Android's mixer and its effects; what the device itself does to " +
              "the signal is not known.";
    } else if (exclusive) line = `Mode: Exclusive. ${sys} does not process the input.`;  // 286 px of 289: one line
    else if (!p) line = `Mode: Shared. The gateway does not report ${sysOf} processing.`;
    else if (p.raw_active && android) {
        line = "Mode: Shared, raw. Unprocessed input asked of Android.";
        why = "Android's unprocessed input preset was asked for. A device that does not support it may still process " +
              "the input, and the app cannot tell.";
    } else if (p.raw_active) line = `Mode: Shared, raw. ${sysOf} processing is bypassed.`;
    else line = `Mode: Shared. ${sys} processes this input` +
        (p.raw_supported ? "; the device also offers Shared, raw." : "; the device does not offer Shared, raw.");
    // Windows lists a stream's effects; Android only through the app, from API 29 (interfaces.md, Section 27.7), so its
    // lines appear where the effects are known; Linux lists none
    const effectsShown = !linux && p && !exclusive && (!android || p.effects_known);
    if (effectsShown && p.effects_known && !p.effects_on.length) line += " No effect is on.";
    if (effectsShown && !p.effects_known) line += " Windows does not list this stream's effects.";
    putText($("proc-line"), line, why);
    const on = p && !exclusive ? p.effects_on : [];
    $("proc-warning").hidden = !on.length;
    if (on.length) {
        const fixed = on.filter(e => p.effects_fixed.includes(e));
        putText($("proc-effects"), `${sys} applies ${on.join(", ")} to this input, which alters what is measured.` +
            (fixed.length ? ` The stream cannot switch off ${fixed.join(", ")} itself.` : ""));
        $("proc-raw").hidden = !(p.raw_supported && !p.raw_active);
        // The system-wide switch is offered only where the stream has no raw input (Section 17.3).
        $("proc-sysfx").hidden = p.sysfx_changed || p.raw_supported;
    }
    $("proc-changed").hidden = !(p && p.sysfx_changed);
    if (p && p.sysfx_changed)
        putText($("proc-changed-text"), `Windows' audio enhancements for ${s.device} are switched off for every ` +
            "program until you restore them or the engine closes.");
    // Folded to one line while nothing needs the user; open by itself when an effect appears or the setting is
    // changed. Between those changes the user's own opening or folding stands.
    const problem = on.length > 0 || !!(p && p.sysfx_changed);
    if (problem !== procProblem) $("proc-fold").open = problem;
    procProblem = problem;
    const sum = $("proc-summary");
    if (problem) {
        putText(sum, on.length ? on.join(", ") + " on" : "Windows setting changed", s.device);
        setCls(sum, "small status-warning");
    } else {
        // the mode by the name of the Mode list, and "no effect on" after a separator (ui_audit.md, MAIN-19)
        putText(sum, shortName(s.device) + " — " + modeName(s) +
            (!exclusive && p && !p.raw_active && p.effects_known ? " \u00b7 no effect on" : ""), s.device);
        setCls(sum, "small");
    }
}

// A device's name without its bracketed endpoint part, for the panels' one-line summaries.
const shortName = name => String(name).replace(/\s*\(.*\)\s*$/, "");

// The input filter (interfaces.md, Section 20.5): its summary in the Input panel, and a mark on every plot that
// shows the filtered input while a filter is set.
function showFilter(m) {
    const f = m.filter;
    if (!f) return;
    putText($("filt-line"), "Input filter: " + f.summary);
    // each mark keeps its room in its heading, shown by its visibility, so that the heading does not shift (MAIN-20)
    for (const el of document.querySelectorAll(".filtered-mark")) el.classList.toggle("slot-hidden", !f.active);
}

// The output's volume as the system applies it (interfaces.md, Sections 22.1 and 27.7), for the Output panel's line of
// its own: the level in dB and the slider's position, as the user chose for the main page on every platform where the
// volume is known, with the calibration page's words for the slider at 0 (a level below -120 dB) and for a level that
// is not readable (calibration.js).
function volumeText(v) {
    if (!v || !v.known) return "Volume: not readable.";
    const parts = [];
    const dbKnown = Number.isFinite(v.db);
    if (dbKnown && v.db < -120) parts.push("slider at 0");
    else {
        if (dbKnown) parts.push((v.db >= 0 ? "+" : "") + v.db.toFixed(2) + " dB");
        if (Number.isFinite(v.scalar)) parts.push(`slider at ${Math.round(v.scalar * 100)} %`);
    }
    if (!parts.length) parts.push("not readable");
    if (v.mute) parts.push("muted");
    return `Volume: ${parts.join(", ")}.`;
}

// The streams' lines in the Input and Output panels and the Output panel's summary; the devices, modes and rates are
// chosen in the header's Settings dialog (settings.js; framework_plan.md, Section 78). The output's volume has a line
// of its own, whose room stays while it changes (ui_audit.md).
function showStreams(m) {
    showFilter(m);
    if (m.input) putText($("in-line"), `${m.input.rate} Hz, ${m.input.channels} channels, ${m.input.format}.`);
    const out = m.output;
    if (!out) {
        putText($("out-line"), "No output stream.");
        putText($("out-summary"), "none", "No output stream");
        putText($("out-volume"), "", "");
        return;
    }
    putText($("out-line"), `${out.rate} Hz, ${out.channels} channels, ${out.format}. Mode: ${modeName(out, false)}.`);
    putText($("out-summary"), shortName(out.device) + " \u2014 " + modeName(out, false), out.device);
    const volume = volumeText(out.volume);
    putText($("out-volume"), volume, volume);
}

// The Input panel's own buttons, the processing warning's ways out (interfaces.md, Section 17.3): a mode goes as the
// Settings dialog sends one, asking first as it does (settings.js); the others are sent as they are. Their replies
// show on the panel's line.
function sendInput(action) {
    const S = globalThis.ScmSettings;
    if (S && (action === "raw" || action === "exclusive")) { S.inputMode(action); return; }
    if (action === "sysfx_off") {
        const dev = state && state.input ? state.input.device : "this device";
        if (!confirm(`Switch off Windows' audio enhancements for ${dev}?\n\nThis changes a Windows setting that ` +
                     "applies to every program using this device, until you restore it here or the engine closes. " +
                     "The engine notes the old value first, puts it back if the switch does not help, and puts it " +
                     "back at its next start if it stopped unexpectedly.")) return;
        S?.sent("input");
        send({type: "input", action, consent: true});
        return;
    }
    S?.sent("input");
    send({type: "input", action});
}

function esc(t) {
    return String(t).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
}

const RUN_STATES = {running: "running", armed: "single: waiting for a trigger", stopped: "stopped"};

// The one-line summaries of the folding panels: what is in force, in the words the panels use.
function optText(id) {
    const e = $(id), o = e.options && e.selectedIndex >= 0 ? e.options[e.selectedIndex] : null;
    return o && o.text ? o.text : String(e.value);
}

function showSummaries(m) {
    const sys = CalUnits.system();
    fitFreqLists($("f-hi"), inputRate());  // no highest frequency above half the input's rate offered
    const range = $("f-lo").value === "auto" && $("f-hi").value === "half" ? "" :
        `, ${optText("f-lo")} to ${optText("f-hi").replace(/^Half/, "half")}`;
    const sDisp = `${optText("xaxis")} frequency axis${range}` +
        (sys !== "fs" ? ", " + CalUnits.SYSTEMS[sys].label.replace(/^./, ch => ch.toLowerCase()) : "") +
        (m.running === false ? ", held" : "");
    putText($("sum-display"), sDisp, sDisp);
    const sScope = `${optText("span")}, ${optText("tmode")}` +
        ($("scope-state").textContent ? " · " + $("scope-state").textContent.replace(/^Scope /, "") : "");
    putText($("sum-scope"), sScope, sScope);
    // a separator before the window, whose name holds a comma ("Blackman-Harris, 7 terms"; ui_audit.md, MAIN-19)
    const enbwOf = t => {
        const rate = t.rate(), n = parseInt(t.length.value, 10);
        return rate > 0 && n > 0 ? ` \u00b7 ENBW ${FftDialog.fmtHz(FftDialog.enbwBins(t.window.value) * rate / n)}` : "";
    };
    const sSpec = `${optText("nfft")} points \u00b7 ${optText("window")}` + enbwOf(FFT_TARGETS.spectrum);
    putText($("sum-spectrum"), sSpec, sSpec);
    const sSg = `${optText("sg-nfft")} points` + enbwOf(FFT_TARGETS.spectrogram) + `, ${optText("sg-history")}`;
    putText($("sum-spectrogram"), sSg, sSg);
    const sMeas = m.measure ? `${m.measure.f_lo} to ${m.measure.f_hi} Hz` : "";
    putText($("sum-measure"), sMeas, sMeas);
    const sTone = $("tone-state").textContent;
    putText($("sum-tone"), sTone, sTone);
    // A status line that only repeats its box's summary is hidden (the scope's run state and the averaging progress
    // are hidden in the page itself and feed their summaries); one that says more stays.
    if (!$("tone-state").hidden) $("tone-state").hidden = true;
    setCls($("sum-tone"), $("tone-state").className);  // the accent colour while it plays, or its reply's colour
    const playing = (m.sources || []).filter(x => x.on || x.playing).length;
    const sSrc = playing ? `${playing} playing` : "none playing";
    putText($("sum-sources"), sSrc, sSrc);
    setCls($("sum-sources"), "small" + (playing ? " accent-text" : ""));
    putText($("sum-engine"), m.status, m.status);
    inputSilent = /^input silent\b/.test(m.status || "");
    const sEv = m.events && m.events.length ? `latest: ${m.events[m.events.length - 1].name}` : "none";
    putText($("sum-events"), sEv, sEv);
    unknownPlays();  // while the gateway is not reachable, what played last is not claimed (MAIN-12)
}

// The input's clipped samples on a line of their own under the levels, which stays while the levels are rebuilt, with
// the × that clears them: the input's counters reset (code 66 bit 0, as Reset counters in the Engine panel), which
// zeroes every count of the input stream, the runs of exact zeros beside them among them. The × is off while there is
// no count to clear.
function showInputClips(input) {
    const t = $("input-clips-text"), x = $("input-clips-clear"), z = $("input-zero-runs");
    if (!t || !x) return;
    const n = input?.counters?.clipped_samples;
    const text = `Clipped samples ${n ?? "-"}`;
    if (t.textContent !== text) t.textContent = text;
    const cls = n ? "status-error" : "";
    if (t.className !== cls) t.className = cls;
    // the runs of exact zeros (framework_plan.md, Section 77): a suspicion, in the caution colour; the last run that
    // ended in the tooltip, its length also in USB packets of 125 µs
    const zr = input?.counters?.zero_runs;
    if (z) {
        const zt = `Zero runs ${zr ?? "-"}`;
        if (z.textContent !== zt) z.textContent = zt;
        const zc = zr ? "status-warning" : "";
        if (z.className !== zc) z.className = zc;
        const last = input?.zero_run_last, rate = input?.rate;
        const title = last ? `Last: input ${last.channel}, ${last.frames} frames` + (rate > 0 ?
            ` (${(last.frames / rate * 1e3).toFixed(3)} ms, ${+(last.frames / (rate * 125e-6)).toFixed(2)} USB packets of 125 µs)` : "")
            : "No run of exact zeros has ended since the input's counts were cleared";
        if (z.title !== title) z.title = title;
    }
    x.disabled = !n && !zr;
}

// These readings follow capture even while Scope holds an older trace. The table lists the active inputs alone, the
// channels the Settings dialog keeps for the device, as the plots' ticks offer them (interfaces.md, Sections 28.7 and
// 41.9), each under its own number; every channel while the gateway holds no list.
let levelTimeout;
function showInputLevels(input, active) {
    const box = $("input-levels");
    if (!box) return;
    clearTimeout(levelTimeout);
    showInputClips(input);
    if (input?.state !== "running" || !input.levels?.length) {
        showIn(box, "Input levels unavailable");
        return;
    }
    levelTimeout = setTimeout(() => showInputLevels(null), 3000);
    const db = value => value === 0 ? "−∞" : (20 * Math.log10(value)).toFixed(1);
    const all = input.levels.map(({peak, rms}, i) => ({ch: i + 1, peak, rms}));
    const act = Array.isArray(active?.inputs) ? active.inputs : null;
    const listed = act ? all.filter(r => act.includes(r.ch)) : all;
    // the dialog keeps one input active; a list naming none of the stream's channels leaves every channel shown
    const rows = (listed.length ? listed : all).map(({ch, peak, rms}) => {
        const room = peak === 0 ? "∞" : (-20 * Math.log10(peak)).toFixed(1);
        return `<tr><th>${ch}</th><td>${db(peak)}</td><td>${db(Math.SQRT2 * rms)}</td><td>${room}</td></tr>`;
    });
    showIn(box, `<table class="counters"><tr><th>Ch</th><th>Peak</th><th>RMS</th><th>Headroom</th></tr>${rows.join("")}</table>` +
        "Raw · 250 ms · dBFS · headroom in dB");
}

function showState(m) {
    showInputLevels(m.input, m.active);
    state = m;
    if (staleSince) checkStale();  // a state message: the gateway is reachable again (the summaries, MAIN-12)
    CalUnits.update(m);  // the calibration in force; a change redraws (unitsChanged)
    globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only (header.js)
    showOffset(m);
    // the ticks among the active inputs, the gateway's list for the device open (framework_plan.md, Section 145.11)
    const activeIns = m.active && Array.isArray(m.active.inputs) ? m.active.inputs : undefined;
    scopeChannelBoxes(inputChannels(), activeIns);
    specTicks.build(inputChannels(), activeIns);
    if (!synced) {
        $("span").value = String(m.scope.span);
        $("tmode").value = m.scope.mode;
        $("tlevel").value = levelText(m.scope.level);
        $("tslope").value = m.scope.slope;
        $("tpos").value = String(m.scope.position);
        $("tholdoff").value = m.scope.holdoff * 1000;
        $("ttype").value = m.scope.type;
        $("thyst").value = levelText(m.scope.hysteresis);
        $("twlow").value = levelText(m.scope.low); $("twhigh").value = levelText(m.scope.high); $("twwhen").value = m.scope.window_when;
        $("tpneg").value = m.scope.pulse_negative ? "1" : "0"; $("tpcond").value = m.scope.pulse_condition;
        $("tpmin").value = m.scope.width_min * 1000; $("tpmax").value = m.scope.width_max * 1000;
        $("tgtone").value = String(m.scope.gen_tone); $("tgphase").value = m.scope.gen_phase_deg;
        triggerFields();
        $("nfft").value = String(m.spectrum.nfft);
        $("window").value = m.spectrum.window;
        $("overlap").value = String(m.spectrum.overlap);
        $("m-flo").value = m.measure.f_lo; $("m-fhi").value = m.measure.f_hi; $("m-harm").value = m.measure.harmonics;
        $("m-jtest").value = String(m.measure.jtest || 0); $("m-jmargin").value = m.measure.jtest_margin_db ?? 10;
        showFields("jtest", $("m-jtest").value !== "0" ? "on" : "");
        const avg = m.spectrum.average, by = (avg === "peak" || avg === "none") ? "unbounded" : m.spectrum.length_by;
        $("avg").value = (m.spectrum.vector && m.spectrum.triggered && avg !== "peak" && avg !== "none" ? "v" : "") +
            avg + ":" + (avg === "exponential" && by === "unbounded" ? "count" : by);
        $("avg-count").value = m.spectrum.count;
        $("avg-seconds").value = m.spectrum.seconds;
        $("cross").value = m.spectrum.cross;
        $("cross-inv").checked = !!m.spectrum.invert;
        $("avg-reject").checked = !!m.spectrum.reject_overload;
        $("spec-triggered").checked = !!m.spectrum.triggered;
        vectorOptions();
        averagingInputs();
        crossFields();
        $("sg-nfft").value = String(m.spectrogram.nfft);
        $("sg-window").value = m.spectrogram.window;
        $("sg-overlap").value = String(m.spectrogram.overlap);
        if (m.spectrogram.max_rows !== undefined) $("sg-maxrows").value = String(m.spectrogram.max_rows);
        if (m.spectrogram.combine) $("sg-combine").value = m.spectrogram.combine;
        synced = true;
        sendScope();
        sendViews();
        viewFollow.reset();  // the connection's first state says what the gateway holds
        if (m.spectrum_view && typeof m.spectrum_view === "object") followView(m.spectrum_view);
        else sendView();  // the gateway holds no views yet: this page's own, kept in the browser (Section 86.14)
    }
    else {
        followScopeFields(m);
        if (m.spectrum_view && typeof m.spectrum_view === "object") followView(m.spectrum_view);
    }
    if ($("run").textContent !== HOLD_TEXT[m.running !== false]) {
        $("run").textContent = HOLD_TEXT[m.running !== false];
        requestDraw();  // the plots' "held" mark
    }
    if (!actionNotes.has("scope-msg")) showReply("scope-msg", own(m, "scope.message", m.scope.message));
    showReply("persist-msg", m.persist && m.persist.on ? own(m, "persist.message", m.persist.message) : "");
    followScopeAverage(m);
    showReply("spec-msg", own(m, "spectrum.message", m.spectrum.message));
    const nin = m.input ? m.input.channels : 0;
    // the active inputs alone, a channel in use kept and marked (framework_plan.md, Sections 145.12 and 145.13)
    const actIn = m.active && Array.isArray(m.active.inputs) ? m.active.inputs : undefined;
    const pair = m.spectrum.pair || [0, 1];
    setOptions($("tchan"), nin, i => "Channel " + (i + 1), actIn, m.scope.channel);
    setOptions($("sg-chan"), nin, i => "Channel " + (i + 1), actIn, m.spectrogram.channel);
    const builtA = setOptions($("cross-a"), nin, i => String(i + 1), actIn, pair[0]);
    const builtB = setOptions($("cross-b"), nin, i => String(i + 1), actIn, pair[1]);
    if (builtA || builtB) {
        if (nin >= 2) { $("cross-a").value = String(pair[0]); $("cross-b").value = String(pair[1]); }
        crossFields();
    }
    $("cross-box").hidden = nin < 2;
    if (m.input && document.activeElement !== $("tchan") && String(m.scope.channel) !== $("tchan").value)
        $("tchan").value = String(m.scope.channel);
    if (m.input && document.activeElement !== $("sg-chan") && String(m.spectrogram.channel) !== $("sg-chan").value)
        $("sg-chan").value = String(m.spectrogram.channel);
    syncSgChanBtn();
    putText($("scope-state"), m.scope.run_state ? "Scope " + RUN_STATES[m.scope.run_state] : "");
    setOutputs(m.output ? m.output.channels : 0);
    setSourceOutputs(m.output ? m.output.channels : 0);
    const k = parseInt($("src-slot").value, 10);
    followTone(m.tone);
    followSource(k, !sourcesFollowed);
    sourcesFollowed = true;
    const lines = m.sources.map((s, i) => (s.on || s.playing) ? sourceText(s, i) : null).filter(x => x);
    // what plays, empty when nothing does: the summary says "none playing"; the line keeps its room (MAIN-4)
    let ss = lines.join("; ");
    // the chosen source's reply: this page's own, a refusal or a warning only (ui_audit.md, MAIN-10, MAIN-13), after
    // what plays and a separator (MAIN-19)
    const sr = genReply(m, `sources.${k}.message`, m.sources[k].message);
    if (sr.kind) ss = (ss || "No source plays") + ` \u00b7 Source ${k + 1}: ${sr.text}.`;
    putText($("src-state"), ss, ss);
    setCls($("src-state"), "small value msg-line-2" + (sr.kind ? " status-" + sr.kind : ""));
    const cur = m.sources[k];
    putText($("src-start"), `${cur.on || cur.playing ? "Stop" : "Start"} source ${k + 1}`);
    putText($("src-bursts-sum"), cur.burst_period > 0 ?
        `Bursts: ${cur.burst_on} s on every ${cur.burst_period} s` : "Bursts: off");
    putText($("m-sum"), `Band: ${m.measure.f_lo} to ${m.measure.f_hi} Hz, ${m.measure.harmonics} harmonics` +
        (m.measure.jtest ? `, J-test ${m.measure.jtest} bit` : ""));
    jtestMessage(m);
    putText($("scope-run"), m.scope.run_state === "running" ? "Stop scope" : "Run scope");
    if (m.spectrum) {
        if (m.spectrum.hold) specSingleFreeze = false;
        if (!specSingleArmed) {
            lastHold = !!m.spectrum.hold;
            lastComplete = !!m.spectrum.complete;
            putText($("spec-run"), (lastHold || lastComplete) ? "Run spectrum" : "Stop spectrum");
            putText($("avg-hold"), lastHold ? "Continue averaging" : "Stop averaging");
            if ($("avg-hold").hidden !== lastComplete) $("avg-hold").hidden = lastComplete;
        }
    }
    const t = m.tone;
    const freqLabel = (t.lock_fft_bin && t.fft_bin != null) ? `${t.freq_hz.toFixed(3)} Hz (bin ${t.fft_bin})` : `${t.freq_hz} Hz`;
    let ts = t.on ? `Playing ${freqLabel} at ${t.applied_dbfs !== null ? t.applied_dbfs.toFixed(1) : t.dbfs} dBFS peak`
                  : (t.lock_fft_bin && t.fft_bin != null ? `Off (bin ${t.fft_bin}: ${t.freq_hz.toFixed(3)} Hz)` : "Off");
    // the tone's reply: this page's own, a refusal or a warning only, in its colour (ui_audit.md, MAIN-10, MAIN-13)
    const tr = genReply(m, "tone.message", t.message);
    if (tr.kind) ts += ` (${esc(tr.text)})`;
    showIn($("tone-state"), ts);
    setCls($("tone-state"), "small" + (tr.kind ? " status-" + tr.kind : t.on ? " accent-text" : ""));
    putText($("tone-toggle"), t.on ? "Stop tone" : "Start tone");
    let e = "";
    if (m.engine) e += `<div>Engine process ${m.engine.pid}; scope and spectrum computed by ` +
                       `${m.engine_live ? "the engine" : "the gateway's reference code (the engine publishes no results)"}</div>`;
    e += streamText(m.input, "Input") + streamText(m.output, "Output");
    if (m.input) {
        // every counter, also at zero, so that the table keeps its rows as counts come and go (ui_audit.md, MAIN-6)
        const rows = Object.entries(m.input.counters).filter(([k]) => k !== "packets")
            .map(([k, v]) => `<tr><td>${k.replace(/_/g, " ")}</td><td class="num">${fitText(Number(v), 0, 12)}</td></tr>`)
            .join("");
        e += `<div>Input packets: ${fnum(m.input.counters.packets, 10, 0, false)}</div>`;
        // a fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-7): each count a column of 12 characters
        if (rows) e += `<table class="counters fixed-values"><colgroup><col><col style="width: 13ch"></colgroup>` +
            `${rows}</table>`;
    }
    if (m.last_error) e += `<div class="status-error">${esc(m.last_error)}</div>`;
    showIn($("engine"), e);
    // where the pages' accent colour comes from, behind the information icon by the panel's title (MAIN-14)
    const accent = m.accent_source === "UISettings" ?
        "The pages' accent colour is the Windows accent colour of the gateway's computer, read when the gateway " +
        "started." :
        "The pages' accent colour is the fallback #0F6CBD, since the gateway could not read a Windows accent colour " +
        "when it started, or does not run on Windows.";
    if ($("engine-about").textContent !== accent) $("engine-about").textContent = accent;
    $("engine-about-i").hidden = false;
    // the reply to Reset counters, a refusal only; once the user has moved on it stays away until the next Reset
    // (MAIN-12): the gateway keeps it in its state for good
    const cr = countersRefusal(own(m, "counters_message", m.counters_message));
    const cshow = cr && passedReplies.get("counters-msg") !== cr ? cr : "";
    shownReplies.set("counters-msg", cshow);
    putText($("counters-msg"), cshow, cshow);
    setCls($("counters-msg"), "small status-error");
    showProcessing(m);
    showStreams(m);
    // the input's gains and microphone (inputcontrols.js, loaded after this file; Section 28.7)
    if (typeof showInputControls === "function") showInputControls(m);
    showFftPicks();  // the length and window buttons, their line and an open dialog follow the state (fftdialog.js)
    showSummaries(m);
    showIn($("events"), m.events.length ? m.events.slice().reverse().map(ev =>
        `<div>${ev.number}: ${esc(ev.name)}, stream ${ev.stream}, index ${ev.index}` +
        (ev.arg0 ? `, ${ev.arg0}` : "") + `</div>`).join("") : "none");
    $("spec-triggered").checked = !!m.spectrum.triggered;
    if ($("avg-reject").checked !== !!m.spectrum.reject_overload) {  // another page changed it
        $("avg-reject").checked = !!m.spectrum.reject_overload;
        averagingInputs();
    }
    if ($("cross-inv").checked !== !!m.spectrum.invert) {  // another page changed it
        $("cross-inv").checked = !!m.spectrum.invert;
        crossFields();
    }
    updateSpecInfo();
    unitLabels();  // the input's channels set which of them convert
    // The plots again only when a part of the state they draw changed: the state comes about twice a second, and the
    // plots are drawn anyway as their data come (a change of units or calibration redraws through unitsChanged).
    const drawnKey = JSON.stringify([m.scope, m.spectrum, m.spectrogram, m.running, m.input && m.input.rate,
                                     m.input && m.input.channels, m.output && m.output.channels]);
    if (drawnKey !== lastDrawnStateKey) {
        lastDrawnStateKey = drawnKey;
        requestDraw();
    }
}
let lastDrawnStateKey = "";

// ---- units on the page (interfaces.md, Section 22.6) -------------------------------------------------------------
// The side panel's scale lists keep their full-scale values (header.js keeps them across reloads); their texts say
// what each draws in the units in force: the scope's range from scopeScale, the spectrum's bottom and the
// spectrogram's top and bottom moved with the full-scale level (specScale, sgScale). In full scale they read as in
// index.html. Each vertical range reads with the prefix its axis takes (scopeAxisPrefix), +-2 mV and +-500 mV; a list
// whose channels do not share a unit reads in the plain units, "+-0.002 V or FS", as that axis does.
function unitLabels() {
    const relabel = (id, text) => {
        for (const o of $(id).options || []) {
            if (o.value === "auto") continue;
            // Bottom's entry at the background's bottom level says so (framework_plan.md, Section 172)
            const t = text(parseFloat(o.value)) + (o.dataset && o.dataset.bg ? " (background)" : "");
            if (o.text !== t) o.text = t;
        }
    };
    const su = unitChoices(scopeUnitRows());
    relabel("vrange", v => {
        const r = scopeRangeOf(v), p = scopeAxisPrefix(-r, r);
        return `±${Number((r / p.scale).toPrecision(3))} ${p.unit || su}`;
    });
    const sp = specScale(), spu = unitChoices(sp.rows);
    for (const id of ["ytop", "ybottom"]) relabel(id, v => `${v + sp.top} ${spu}`);
    const sgs = sgScale();
    for (const id of ["sg-top", "sg-bottom"]) relabel(id, v => `${v + sgs.shift} ${sgs.unit}`);
    specLinTop(sp, specFrame);  // the linear Top lists in the units shown (Section 96); sgScale filled its own
    refreshSpectralScales();
}

// A change of the units chosen or of the calibration redraws at once: the plots, the scale lists' texts and the
// readouts of the last readout message.
let lastReadout = null;
function unitsChanged() {
    scopeAuto = null;  // Auto's kept range was in the old units
    unitLabels();
    // the readouts again in the new units; old data stay "-" (MAIN-6)
    if (lastReadout) { showPeaks(lastReadout, !!staleSince); showMeasurements(lastReadout, !!staleSince); }
    if (state) showSummaries(state);
    if ($("band-on").checked) requestDraw("band");
    requestDraw();
}

// The largest tone of each channel, its level in the units chosen. With `stale` (no data, checkStale) every line stays
// with "-" for its values, so that the panel keeps its height (ui_audit.md, MAIN-6).
function showPeaks(m, stale) {
    const bin = state && state.spectrum.bin_hz ? state.spectrum.bin_hz : 1;
    const dec = Math.max(0, Math.min(4, 2 - Math.floor(Math.log10(bin))));
    if (!stale) $("peaks").title = "";
    showIn($("peaks"), ((m && m.peaks) || []).filter(p => specShows(p.channel)).map(p =>
        `<p><span style="color: var(${TRACES[p.channel % TRACES.length]})">Channel ${p.channel + 1}</span>: largest ` +
        `tone ${fnum(stale ? null : p.freq_hz, 5, dec, false)} Hz, ` + peakLevel(p, stale) + "</p>").join(""));
}
// A tone's level in the units chosen, or on the linear Level axis its rms amplitude (Section 96).
function peakLevel(p, stale) {
    const L = stale || p.level_dbfs == null ? null : p.level_dbfs + lvlOffset(p.channel) + specShift(specFrame);
    const u = perHz(lvlUnit(p.channel));
    if (!specLinear()) return `${fnum(L, 3, 2, true)} ${u}`;
    const lu = linearOf(u);
    return L === null ? `${fnum(null, 3, 2, true)} ${lu.unit}` : linCell(ampOf(L, lu.ref), lu.unit);
}

// The largest-tones line and the Measurements tables again from the last readout, after a channel was ticked or
// unticked beside Scope or Spectrum (Section 68).
function redrawReadout() {
    if (lastReadout) { showPeaks(lastReadout, !!staleSince); showMeasurements(lastReadout, !!staleSince); }
}

function showReadout(m) {
    lastReadoutAt = Date.now();
    lastReadout = m;
    if (staleSince) checkStale();
    showPeaks(m);
    let si;
    if (m.run_state === "stopped") si = "stopped";
    else if (m.run_state === "armed") si = "single: waiting for a trigger";
    else si = $("tmode").value === "free" ? "free running" : (m.triggered ? "triggered" : "waiting for a trigger");
    // The scope's heading: the run state in a slot of fixed width (style.css), the persistence's count in a box of its
    // own; the frames the gateway missed on their own line in the Scope panel, in the caution colour, until Reset
    // counters starts them again (ui_audit.md, MAIN-3).
    showIn($("scope-info"), si);
    $("scope-info").title = si;
    persistCount();
    showScopeAverage(m);
    // The engine's analysis's lost frames on the same line, first (framework_plan.md, Section 134.4): the frames its
    // readers lost when it fell more than its ring behind, after which its results start again.
    const missed = m.missed_frames || 0, eMissed = m.engine_missed_frames || 0;
    const parts = [], tips = [];
    if (eMissed > 0) {
        parts.push(`${fnum(eMissed, 6, 0, false)} frames missed by the engine's analysis`);
        tips.push(`${eMissed} frames of the input lost by the engine's analysis (scope, spectrum, meters, lock-in), ` +
            "which fell behind by more than its ring holds; its results start again after them");
    }
    if (missed > 0) {
        parts.push(`${fnum(missed, 6, 0, false)} ${eMissed > 0 ? "by" : "frames missed by"} the gateway`);
        tips.push(`${missed} frames of the input missed by the gateway's own reader since it started`);
    }
    showIn($("scope-missed"), parts.join(", "));
    $("scope-missed").title = tips.length ? `${tips.join("; ")}; Reset counters (Engine panel) starts ` +
        `${tips.length > 1 ? "both" : "it"} again` : "";
    // Averaging and, with the cross-spectrum on, how far noise the two channels do not share has gone down. The counts
    // and seconds sit in fixed-width boxes (interfaces.md, Section 9).
    const sp = state ? state.spectrum : null;
    if (!sp) return;
    lastSegments = sp.average === "none" ? 0 : (m.segments || 0);
    lastEqSegments = m.equivalent_segments > 0 ? m.equivalent_segments : Math.max(1, m.segments || 1);
    // The boxes are as wide as the target count (4 digits without one), so that the sentence has no wide gaps; the
    // folded box's summary line, in the system font, gets the same text without boxes.
    const cw = m.target > 0 ? String(Math.round(m.target)).length : 4;
    const avgText = box => {
        const n = box(m.segments, cw, 0), N = box(m.target, cw, 0), secs = box(m.data_seconds, 3, 1);
        let t;
        if (sp.vector && sp.triggered && sp.average !== "none") {  // the vector average (Section 52)
            const mEq = m.equivalent_segments > 0 ? m.equivalent_segments : m.segments;
            const down = mEq > 0 ? box(10 * Math.log10(mEq), 2, 1) : box(null, 2, 1);
            t = sp.average === "exponential" ? `Vector, exponential, time constant ${N} FFT frames; ${n} so far` :
                m.target > 0 ? `Vector: ${n} of ${N} FFT frames` : `Vector: ${n} FFT frames, until stopped`;
            t += `; noise not locked to the trigger about ${down} dB down`;
        } else if (sp.average === "none") t = "Latest FFT frame only";
        else if (sp.average === "peak") t = `Peak hold over ${n} FFT frames`;
        else if (sp.average === "exponential") t = `Exponential, time constant ${N} FFT frames; ${n} so far`;
        else if (m.target > 0) t = `Linear: ${n} of ${N} FFT frames (${secs} s of data)`;
        else t = `Linear: ${n} FFT frames (${secs} s of data), until stopped`;
        if (m.complete) t += ", complete";
        else if (m.hold) t += ", stopped";
        return t;
    };
    const as = avgText((v, int, dec) => fnum(v, int, dec, false)), plain = avgText((v, int, dec) => fixedText(v, dec));
    showIn($("avg-state"), as);
    showIn($("avg-rejected"), `Clipped FFT frames left out: ${fnum(m.rejected || 0, 6, 0, false)}`);
    $("avg-sum").textContent = "Averaging: " + plain.replace(/^Linear: /, "linear, ").replace(/^./, ch => ch.toLowerCase());
    $("avg-sum").title = $("avg-sum").textContent;
    if (!specSingleArmed) {
        lastHold = !!m.hold;
        lastComplete = !!m.complete;
        putText($("spec-run"), (lastHold || lastComplete) ? "Run spectrum" : "Stop spectrum");
        putText($("avg-hold"), lastHold ? "Continue averaging" : "Stop averaging");
        if ($("avg-hold").hidden !== lastComplete) $("avg-hold").hidden = lastComplete;  // a complete average takes no more segments: only Restart applies
    }
    let ci = "";
    const nSeg = m.segments;
    // The uncorrelated cross-spectrum falls as 1 / sqrt(mEq), 5 dB per tenfold more independent averages; the engine's
    // equivalent count counts overlapping frames by their overlap (framework_plan.md, Section 101).
    const mEq = m.equivalent_segments > 0 ? m.equivalent_segments : nSeg;
    // the figures only: the rule (5 dB for every tenfold more frames, overlapping frames, shared noise) is the bubble's
    // (ui_audit.md, MAIN-14)
    if (sp.cross !== "off" && nSeg > 0) {
        ci = `Noise the two channels do not share: about ${fnum(5 * Math.log10(mEq), 2, 1, false)} dB below one channel's ` +
             `own floor; worth ${fnum(mEq, 6, 1, false)} independent frames.`;
    }
    showIn($("cross-info"), ci);
    $("cross-info").title = ci ? `Noise the two channels do not share: about ${(5 * Math.log10(mEq)).toFixed(1)} dB ` +
        `below one channel's own floor; the average is worth ${mEq.toFixed(1)} independent FFT frames.` : "";
    if (ci) {
        crossFields(`; uncorrelated noise about ${(5 * Math.log10(mEq)).toFixed(1)} dB down`);
    }
    showMeasurements(m);
    followJtestMarks(m);
}

// The J-test's lines on the spectrum (interfaces.md, Section 18.1; framework_plan.md, Section 87.6): the readout's
// reading per channel while the J-test is on, null otherwise; the spectrum is drawn again when marks come or go.
let jtestMarks = null;
function followJtestMarks(m) {
    const sp = m && m.measurements ? m.measurements.spectrum || [] : [];
    const on = !!(state && state.measure && state.measure.jtest);
    const next = on ? sp.map(x => x && x.jtest ? x.jtest : null) : [];
    const had = jtestMarks !== null;
    jtestMarks = next.some(x => x) ? next : null;
    if (had || jtestMarks) requestDraw("spectrum");
}

// Each line of a channel shown, as a triangle 8 px wide and 7 px high in the channel's colour whose tip stands at
// the level the pattern gives the line (the tone's level plus the line's expected dBc, in the trace's own units and
// shift, Yof): filled when the line counts, open when it lies within the floor, where the 24-bit pattern's lines
// beside the tone usually are on a converter of 120 dB (Section 87.2). A level above or below the levels shown holds
// its triangle at that edge of the plot, as the scope's trigger levels are held, so that a line expected below Bottom
// (the 24-bit lines near -175 dBFS) still shows where it lies.
function drawJtestMarks(P, ax, X, Yof) {
    if (!jtestMarks) return;
    const c = P.ctx;
    jtestMarks.forEach((j, ch) => {
        if (!j || !specShows(ch) || !Number.isFinite(j.tone_dbfs)) return;
        const Y = Yof(ch), col = cssVar(TRACES[ch % TRACES.length]);
        c.strokeStyle = col;
        c.fillStyle = col;
        c.lineWidth = 1;
        for (const ln of j.lines || []) {
            if (!(ln.freq_hz >= ax.fmin && ln.freq_hz <= ax.fmax) || !Number.isFinite(ln.expected_dbc)) continue;
            const x = P.m.l + X(ln.freq_hz);
            const y = P.m.t + Math.max(7, Math.min(P.ph, Y(j.tone_dbfs + ln.expected_dbc)));
            c.beginPath();
            c.moveTo(x - 4, y - 7);
            c.lineTo(x + 4, y - 7);
            c.lineTo(x, y);
            c.closePath();
            if (ln.above) c.fill(); else c.stroke();
        }
    });
}

function cell(v, digits) {
    return v === null || v === undefined ? "-" : fixedText(Number(v), digits);
}

// ---- The measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------
// The two tables share one set of column widths that never depend on the values: a column of row labels, MT_LABEL
// characters of the monospaced font wide, its long labels wrapped, and one column per channel holding the value in
// MT_NUM characters, right-aligned, and a character of space. Where every channel shares each row's unit (mtMixed
// false: no calibration, or one that converts every channel alike) the unit is in the row's label; where the
// calibration gives the channels different units, each cell has a unit slot after its value, as wide as the longest
// unit the settings can give (mtUnitSlot), and the labels carry none. The widths change only with the channel count,
// the unit system and the calibration. A value is shown with its row's decimals, fewer while it needs more than MT_NUM
// characters, then in scientific notation (mtFit); its full value is the cell's tooltip. More channels than the panel
// holds scroll sideways, the labels staying in place. With the units in the labels two channels take 13 + 2 x 11 =
// 35 characters, which fit the main page's side column.
const MT_LABEL = 13, MT_NUM = 10;
function mtFit(v, dec) {
    if (v === null || v === undefined || Number.isNaN(v)) return "-";
    let d = dec, t = fixedText(v, d);
    while (t.length > MT_NUM && d > 0) t = fixedText(v, --d);
    if (t.length <= MT_NUM) return t;
    return sciText(v, Math.max(0, MT_NUM - 6 - (v < 0 ? 1 : 0)));
}

// Whether the channels' units differ, from the settings alone: a channel's linear, level and density units.
function mtMixed(cs) {  // cs: the channels in the tables
    const sig = c => [linUnit(c), lvlUnit(c), densUnit(c)].join("|");
    return cs.some(c => sig(c) !== sig(cs[0]));
}

// The longest unit the tables can show with the settings in force, counting a prefix (mV, µV/√Hz) on the units that
// take one, so that a value moving between prefixes does not widen the slot.
function mtUnitSlot(cs) {  // cs: the channels in the tables
    let w = "bits".length;
    for (const c of cs.length ? cs : [0]) {
        const lin = linUnit(c), pre = chanFactor(c) === null ? 0 : 1;
        w = Math.max(w, lvlUnit(c).length, densUnit(c).length, lin.length + pre);
        if (CalUnits.system() !== "fs") w = Math.max(w, (lin + "/√Hz").length + pre);
    }
    return w;
}

// One cell: {v, dec, unit} for a value, or {text, title, unit} for a short code; v null for none. With `slot` the
// unit follows in its slot; without, the row's label carries it.
function mtCell(c, slot) {
    const t = c.text !== undefined ? c.text : mtFit(c.v, c.dec);
    const unit = c.unit || "";
    const full = c.title !== undefined ? c.title :
        Number.isFinite(c.v) ? `${+c.v.toPrecision(10)}${unit ? " " + unit : ""}` : "";
    return `<td class="num"${full ? ` title="${full}"` : ""}><span class="mt-n">${t}</span>` +
        (slot ? `<span class="mt-u">${unit}</span>` : "") + "</td>";
}

// Intermodulation rows of the spectrum table, shown when a channel holds two tones (notes/framework/interfaces.md,
// Section 18): the method as a short code (its name in the tooltip), the two tones, and the figures of that method.
const IM_METHOD = {modulation: "Modulation (SMPTE, DIN)", difference: "Difference frequency (CCIF)",
                   power: "Power method"};
const IM_CODE = {modulation: "SMPTE/DIN", difference: "CCIF", power: "Power"};
function intermodRows(row, num, sp) {
    const im = get => x => x && x.intermod ? get(x.intermod) : null;
    return row("IMD method", sp, x => {
        const m = x && x.intermod ? x.intermod.method : null;
        return m ? {text: IM_CODE[m] || m, title: IM_METHOD[m] || m, unit: ""} : {text: "-", title: "", unit: ""};
    }) +
        row("Tone 1", sp, num("Hz", 1, im(i => i.f_low_hz))) + row("Tone 2", sp, num("Hz", 1, im(i => i.f_high_hz))) +
        row("IMD", sp, num("%", 4, im(i => i.imd_pct))) + row("IMD", sp, num("dB", 1, im(i => i.imd_db))) +
        row("Second order, d2", sp, num("%", 4, im(i => i.d2_pct))) +
        row("Third order, d3", sp, num("%", 4, im(i => i.d3_pct)));
}

// The J-test rows of the spectrum table while the reading is on (interfaces.md, Section 18.1): the tone, the jitter
// the lines prove (the largest lower bound; "<" and the most the lines allow when no line counts), how many lines
// stand above the floor, and each line's level in dBc, its expected level and floor in its tooltip.
const JT_LINES = [1, 3, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61];
function jtestRows(row, num, sp) {
    const jt = x => x && x.jtest ? x.jtest : null;
    const db = v => v === null || v === undefined ? "-" : `${v.toFixed(2)} dBc`;
    let rows = row("J-test tone", sp, num("Hz", 2, x => jt(x) ? jt(x).tone_hz : null)) +
        row("J-test jitter, at least", sp, x => {
            const j = jt(x);
            if (j && j.jitter_s !== null && j.jitter_s !== undefined)
                return {v: j.jitter_s * 1e12, dec: 2, unit: "ps",
                        title: `The least jitter, peak to peak, that the lines above the floor prove: ${+(j.jitter_s * 1e12).toPrecision(6)} ps`};
            if (j && j.bound_s !== null && j.bound_s !== undefined)
                return {text: "&lt; " + mtFit(j.bound_s * 1e12, 1), unit: "ps",  // the cell is HTML
                        title: `No line stands above the floor: the jitter at these lines is below ${+(j.bound_s * 1e12).toPrecision(6)} ps`};
            return {text: "-", title: "", unit: "ps"};
        }) +
        row("J-test lines above the floor", sp, num("", 0, x => jt(x) ? jt(x).lines.filter(l => l.above).length : null));
    for (const k of JT_LINES)
        rows += row(`J-test line k = ${k}`, sp, x => {
            const ln = jt(x) ? (jt(x).lines || []).find(l => l.k === k) : null;
            if (!ln) return {v: null, dec: 2, unit: specLinear() ? "%" : "dBc"};
            const tip = `${+ln.freq_hz.toPrecision(7)} Hz: measured ${db(ln.dbc)}, expected ${db(ln.expected_dbc)}, ` +
                `floor ${db(ln.floor_dbc)}; ${ln.above ? "above the floor" : "within the floor"}`;
            if (specLinear()) return Object.assign(pctCell(ln.dbc), {title: tip});  // Section 96.11
            return {v: ln.dbc, dec: 2, unit: "dBc",
                    title: `${+ln.freq_hz.toPrecision(7)} Hz: measured ${db(ln.dbc)}, expected ${db(ln.expected_dbc)}, ` +
                        `floor ${db(ln.floor_dbc)}; ${ln.above ? "above the floor" : "within the floor"}`};
        });
    return rows;
}

// On the spectrum's linear Level axis (plan Section 96.11) a ratio R in dB below 0 dB reads in per cent,
// 100 10^(R/20) (Eq. 366), in scientific notation below 1e-4 %; a ratio of the signal to the noise reads as the plain
// ratio 10^(R/20) in scientific notation (Eq. 367).
function pctCell(r) {
    if (r === null || r === undefined || !Number.isFinite(r)) return {v: null, dec: 2, unit: "%"};
    const v = 100 * Math.pow(10, r / 20);
    if (v < 1e-4) return {text: sciText(v, 2), title: `${+v.toPrecision(6)} % (${+r.toFixed(2)} dB)`, unit: "%"};
    return {v, dec: Math.min(6, Math.max(0, 2 - Math.floor(Math.log10(v) + 1e-9))), unit: "%",
            title: `${+v.toPrecision(6)} % (${+r.toFixed(2)} dB)`};
}
function ratioCell(r) {
    if (r === null || r === undefined || !Number.isFinite(r)) return {v: null, dec: 1, unit: ""};
    const q = Math.pow(10, r / 20);
    return {text: sciText(q, 2), title: `${+q.toPrecision(6)} (${+r.toFixed(2)} dB)`, unit: ""};
}

// The measurements of the readout as two tables, one column per input channel. The tables keep their rows as the
// signal changes (ui_audit.md, MAIN-6): a row per harmonic from 2 to the Harmonics setting plus one, "-" where none is
// reported; a group of rows (dynamic range, intermodulation, multitone, crosstalk) kept once it has been shown; with
// `stale` (no data, checkStale) every row and column stays with "-" in its cells.
const keptGroups = new Set();
function showMeasurements(m, stale) {
    const ms0 = m.measurements || {waveform: [], spectrum: []};
    const ms = stale ? {waveform: ms0.waveform.map(() => null), spectrum: ms0.spectrum.map(() => null)} : ms0;
    const n = Math.max(ms.waveform.length, ms.spectrum.length);
    // the columns: the channels the scope or the spectrum shows (Section 68); the units and the prefixes follow them
    const cs = Array.from({length: n}, (_, c) => c).filter(c => scopeShows(c) || specShows(c));
    const shownCol = c => cs.includes(c);
    const mixed = mtMixed(cs), slot = mixed ? mtUnitSlot(cs) : 0, colCh = MT_NUM + 1 + (mixed ? slot + 1 : 0);
    const cols = `<colgroup><col style="width: ${MT_LABEL}ch">` +
        cs.map(() => `<col style="width: ${colCh}ch">`).join("") + "</colgroup>";
    const head = cols + `<tr><th class="mt-label"></th>` + cs.map(c =>
        `<th class="num" style="color: var(${TRACES[c % TRACES.length]})">Channel ${c + 1}</th>`).join("") + "</tr>";
    // A row: cellOf(x, c) gives channel c's cell from its measurement x (null where it has none). Its label carries
    // the unit where the channels share them, the cells where they do not.
    const row = (name, list, cellOf) => {
        const cells = cs.map(c => cellOf(list[c] || null, c));
        const unit = cells.length ? cells[0].unit || "" : "";
        const label = !mixed && unit ? `${name} (${unit})` : name;
        return `<tr><td class="mt-label">${label}</td>` + cells.map(c => mtCell(c, mixed)).join("") + "</tr>";
    };
    // A number: its unit (a string, or one per channel), decimals, and get(x, c), null or undefined for none.
    const num = (unit, dec, get) => (x, c) => {
        const v = x ? get(x, c) : null;
        return {v: v === undefined || v === null ? null : Number(v), dec,
                unit: typeof unit === "function" ? unit(c) : unit};
    };
    const key = k => x => x[k];
    // Values in volts or pascals (interfaces.md, Section 22.6): v = K x with the decimals full scale has, fewer by the
    // row's prefix (prefixDecimals), the channels of one unit in one prefix (rowPrefixes); a channel left in full scale
    // reads FS. Levels: dBFS plus the channel's offset.
    const vrow = (name, list, k, dec) => {
        const base = Array.from({length: n}, (_, c) => linUnit(c));
        const vals = base.map((_, c) => shownCol(c) && list[c] && list[c][k] != null ? list[c][k] * linFactor(c) : null);
        const pre = rowPrefixes(name + "|" + k, base, vals);
        return row(name, list, (x, c) => ({v: vals[c] === null ? null : vals[c] / pre[c].scale,
            dec: prefixDecimals(unitDecimals(linFactor(c), dec), pre[c].scale), unit: pre[c].unit}));
    };
    const lrow = (name, list, k, dec) =>
        row(name, list, num(lvlUnit, dec, (x, c) => x[k] == null ? null : x[k] + lvlOffset(c)));
    // On the spectrum's linear Level axis (Section 96): a level as its rms amplitude A_ref 10^(L/20), the channels of
    // one unit in one prefix; a ratio below 0 dB in per cent, a signal-to-noise ratio as a plain ratio (Section 96.11).
    const lin = specLinear();
    const arow = (name, list, get, unitOf) => {
        const base = Array.from({length: n}, (_, c) => linearOf(unitOf(c)).unit);
        const vals = base.map((_, c) => {
            const L = shownCol(c) && list[c] ? get(list[c], c) : null;
            return L === null || L === undefined ? null : ampOf(L, linearOf(unitOf(c)).ref);
        });
        const pre = rowPrefixes(name + "|lin", base, vals);
        return row(name, list, (x, c) => {
            const v = vals[c] === null ? null : vals[c] / pre[c].scale;
            // a value in full scale, which takes no prefix, below 0.001 in scientific notation
            if (v !== null && v !== 0 && Math.abs(v) < 1e-3)
                return {text: sciText(v, 2), title: `${+v.toPrecision(6)} ${pre[c].unit}`, unit: pre[c].unit};
            return {v, dec: v === null || v === 0 ? 3 : sigDecimals(v), unit: pre[c].unit};
        });
    };
    const srow = (name, list, k, dec) => lin ?
        arow(name, list, (x, c) => x[k] == null ? null : x[k] + lvlOffset(c), lvlUnit) : lrow(name, list, k, dec);
    const dbRatio = (name, list, get) => row(name, list, lin ? (x, c) => ratioCell(x ? get(x, c) : null) :
        num("dB", 1, get));
    const pctRatio = (name, list, unit, get) => row(name, list, lin ? (x, c) => pctCell(x ? get(x, c) : null) :
        num(unit, 1, get));
    // Times with the SI prefix of the row's largest value (µs, ms), kept as rowPrefixes keeps a unit's prefix.
    const trow = (name, list, k) => {
        const vals = Array.from({length: n}, (_, c) => shownCol(c) && list[c] && list[c][k] != null ? list[c][k] : null);
        const mags = vals.filter(Number.isFinite).map(Math.abs), key = "time|" + name, last = rowScales.get(key);
        const [scale, pre] = Engineering.prefixFor(mags.length ? Math.max(...mags) : (last || 0), last);
        if (mags.length) rowScales.set(key, scale);
        return row(name, list, (x, c) => ({v: vals[c] === null ? null : vals[c] / scale, dec: 3, unit: pre + "s"}));
    };
    const w = ms.waveform;
    const sp = ms.spectrum;
    const tableWidth = `${MT_LABEL + cs.length * colCh}ch`;
    for (const id of ["m-wave", "m-spec"]) {
        if (!$(id).style) continue;
        $(id).style.width = tableWidth;
        if ($(id).style.setProperty) $(id).style.setProperty("--mt-unit", `${slot}ch`);
    }
    showIn($("m-wave"), w.length && cs.length ? head +
        // no DC and no RMS row: the user found them not useful; the AC RMS and the RMS level remain
        lrow("RMS level", w, "rms_dbfs", 2) +
        vrow("AC RMS", w, "ac_rms", 5) + vrow("Maximum", w, "max", 4) + vrow("Minimum", w, "min", 4) +
        vrow("Peak to peak", w, "pp", 4) + row("Crest factor", w, num("", 3, key("crest"))) +
        row("Frequency", w, num("Hz", 2, key("freq_hz"))) +
        vrow("Low level", w, "low", 4) + vrow("High level", w, "high", 4) + trow("Rise time", w, "rise_s") +
        trow("Fall time", w, "fall_s") + row("Overshoot", w, num("%", 2, key("overshoot_pct"))) +
        trow("Pulse width", w, "width_s") + row("Duty cycle", w, num("%", 2, key("duty_pct"))) : "");
    const h = k => x => { const e = (x.harmonics || []).find(y => y.n === k); return e ? e.dbc : null; };
    // a row per harmonic up to the Harmonics setting H (the 2nd to the (H+1)-th, usability review 9), whatever the
    // measurement reports (MAIN-6)
    const nh = (state && state.measure && state.measure.harmonics > 0 ? state.measure.harmonics : 9) + 1;
    let harmonicRows = "";
    for (let k = 2; k <= nh; k++) harmonicRows += pctRatio(`Harmonic ${k}`, sp, "dBc", h(k));
    // The noise density in dB (densOffset, densUnit) and, in physical units, also as K 10^(L/20) in V/sqrt(Hz) or
    // Pa/sqrt(Hz), the plan's Table 55, with the row's prefix (nV/√Hz) and four significant figures; a channel left
    // in full scale shows FS/sqrt(Hz) there, in scientific notation as before.
    for (const [group, has] of [["dynamic", x => x.dynamic_range_db != null], ["intermod", x => x.intermod],
                                ["dim", x => x.dim], ["multitone", x => x.multitone],
                                ["crosstalk", x => x.crosstalk]])
        if (sp.some(x => x && has(x))) keptGroups.add(group);
    const densValue = (x, c) => x.noise_density_db == null ? null :
        linFactor(c) * Math.pow(10, x.noise_density_db / 20) / Math.SQRT2;  // re a full-scale sine's rms, 1/sqrt 2
    const densLinRow = () => {
        const base = Array.from({length: n}, (_, c) => linUnit(c) + "/√Hz");
        const vals = base.map((_, c) => shownCol(c) && sp[c] ? densValue(sp[c], c) : null);
        const pre = rowPrefixes("Noise density|lin", base, vals);
        return row("Noise density", sp, (x, c) => {
            const v = vals[c];
            if (v === null || chanFactor(c) === null)
                return {text: v === null ? "-" : sciText(v, 3), unit: pre[c].unit,
                        title: v === null ? "" : `${+v.toPrecision(10)} ${pre[c].unit}`};
            return {v: v / pre[c].scale, dec: sigDecimals(v / pre[c].scale), unit: pre[c].unit};
        });
    };
    const mt = k => x => x.multitone ? x.multitone[k] : null;
    const dm = k => x => x.dim ? x.dim[k] : null;
    showIn($("m-spec"), sp.length && cs.length ? head +
        row("Fundamental", sp, num("Hz", 3, key("f1_hz"))) + srow("Level", sp, "level_dbfs", 2) +
        row("THD", sp, num("%", 4, key("thd_pct"))) + row("THD", sp, num("dB", 1, key("thd_db"))) +
        row("THD+N", sp, num("%", 4, key("thdn_pct"))) + row("THD+N", sp, num("dB", 1, key("thdn_db"))) +
        dbRatio("SINAD", sp, key("sinad_db")) + dbRatio("SNR", sp, key("snr_db")) +
        row("ENOB, full scale", sp, num("bits", 2, key("enob"))) +
        srow("Noise in band", sp, "noise_dbfs", 1) +
        (lin ? arow("Noise density", sp, (x, c) => x.noise_density_db == null ? null :
            x.noise_density_db + densOffset(c), densUnit) :
            row("Noise density", sp, num(densUnit, 1, (x, c) => x.noise_density_db == null ? null :
                x.noise_density_db + densOffset(c))) +
            (CalUnits.system() !== "fs" ? densLinRow() : "")) +
        srow("Noise, A-weighted", sp, "noise_a_dbfs", 1) +
        dbRatio("SNR, A-weighted", sp, key("snr_a_db")) +
        (keptGroups.has("dynamic") ?
            dbRatio("Dynamic range, tone at -60 dBFS", sp, key("dynamic_range_db")) +
            dbRatio("Dynamic range, A-weighted", sp, key("dynamic_range_a_db")) : "") +
        harmonicRows +
        (keptGroups.has("intermod") ? intermodRows(row, num, sp) : "") +
        (keptGroups.has("dim") ?
            row("DIM", sp, (x, c) => {
                const cell = num("%", 4, dm("dim_pct"))(x, c);
                cell.title = "Dynamic IM: RMS of 9 products (0.75-13.35 kHz) over 15 kHz sine" +
                    (Number.isFinite(cell.v) ? ` (${+cell.v.toPrecision(10)} %)` : "");
                return cell;
            }) +
            row("DIM", sp, (x, c) => {
                const cell = num("dB", 1, dm("dim_db"))(x, c);
                cell.title = "Dynamic IM in dB relative to the 15 kHz sine" +
                    (Number.isFinite(cell.v) ? ` (${+cell.v.toPrecision(10)} dB)` : "");
                return cell;
            }) +
            row("DIM d2", sp, (x, c) => {
                const cell = num("%", 4, dm("d2_pct"))(x, c);
                cell.title = "Even-order DIM (5 odd-square-harmonic beats with 15 kHz)" +
                    (Number.isFinite(cell.v) ? ` (${+cell.v.toPrecision(10)} %)` : "");
                return cell;
            }) +
            row("DIM d3", sp, (x, c) => {
                const cell = num("%", 4, dm("d3_pct"))(x, c);
                cell.title = "Odd-order DIM (4 even-difference square beats with 15 kHz)" +
                    (Number.isFinite(cell.v) ? ` (${+cell.v.toPrecision(10)} %)` : "");
                return cell;
            }) : "") +
        (keptGroups.has("multitone") ?
            row("Multitone tones", sp, num("", 0, mt("tones"))) +
            row("Multitone TD+N", sp, num("%", 4, mt("tdn_pct"))) +
            row("Multitone TD+N", sp, num("dB", 1, mt("tdn_db"))) : "") +
        (keptGroups.has("crosstalk") ?
            pctRatio("Crosstalk", sp, "dB", x => x.crosstalk ? x.crosstalk.db : null) : "") +
        (state && state.measure && state.measure.jtest ? jtestRows(row, num, sp) : "") : "");
    if (stale) return;  // checkStale writes the source line: since when there have been no data
    const band = sp.find(x => x) ? sp.find(x => x).band_hz : null;
    // Kept short: who computed the tables, and their band only where it is not the one set (the band's summary gives
    // that; ui_audit.md, MAIN-14), with both in the title. The units are in the Display summary and the Units list,
    // whose tooltip names the calibration; the definitions are in the Measurements bubble.
    const who = (m.source === "engine" ? "By the engine" : "By the gateway") +
        (m.scope_average && m.scope_average.showing ? ", the waveform's of the triggered average" : "");
    const bandText = band ? `; band ${band[0].toFixed(1)} to ${band[1].toFixed(1)} Hz` : "";
    const set = state && state.measure ? state.measure : null;
    const asSet = band && set && Math.abs(band[0] - set.f_lo) < 0.05 && Math.abs(band[1] - set.f_hi) < 0.05;
    $("m-source").textContent = who + (asSet ? "" : bandText);
    $("m-source").title = who + bandText;
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";
    ws.onopen = () => { synced = false; notSentShown = false; xyGrade = null; };  // the grading is sent again at a hello
    ws.onmessage = ev => {
        if (typeof ev.data === "string") {
            const m = JSON.parse(ev.data);
            if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
            else if (m.type === "state") showState(m);
            else if (m.type === "readout") showReadout(m);
        } else {
            const f = parseFrame(ev.data);
            // While a persistence picture is shown it replaces the trace, so a new trace alone does not redraw the
            // scope; the pictures do (at most 10 a second), and they bring the newest trace's axis and cursor along.
            if (f.kind === KIND_SCOPE) { scopeFrame = f; forwardXY(f); if (!persistShown()) requestDraw("scope"); }
            else if (f.kind === KIND_PERSIST) {
                const ticket = ++persistTicket;
                if (f.deflated) inflatePersist(f, ticket);
                else takePersist(f);
            }
            else if (f.kind === KIND_XY_PERSIST) {  // the X-Y window's picture, posted on (Section 33.5)
                const ticket = ++xyPictureTicket;
                if (f.deflated) inflatePicture(f, () => ticket === xyPictureTicket, postXYPicture);
                else postXYPicture(f);
            }
            else if (f.kind === KIND_SPECTRUM) {
                if (specSingleSkip > 0) { specSingleSkip--; return; }
                if (specSingleFreeze) { specSingleFreeze = false; return; }
                if (f.flags & FLAG_CROSS_LINEAR) splitSignedCross(f);
                specRaw = f;
                bgFeedSpectrum(f);  // a background being measured takes the raw frame (Section 172)
                specFrame = bgSpectrumFrame(f);
                requestDraw($("band-on").checked ? ["spectrum", "band"] : "spectrum");
                if (specSingleArmed) {
                    specSingleArmed = false;
                    specSingleFreeze = true;
                    sendSpectrum({action: "stop"});
                }
            }
            else if (f.kind === KIND_SPECTROGRAM) {
                sgAddRows(ev.data);
                forwardWaterfall(ev.data);  // the 3D waterfall window's rows (Section 35)
                requestDraw("spectrogram");
            }
            else requestDraw();
        }
    };
    ws.onclose = () => {
        showInputLevels(null);
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        if (!notSentShown) globalThis.ScmHeader?.retrying();  // "…; the last change was not sent" stays (MAIN-11)
        setTimeout(connect, 1000);
    };
}

// ---- controls -----------------------------------------------------------------------------------------------------------

$("counters-reset").addEventListener("click", () => {
    passedReplies.delete("counters-msg");  // the reply to this click shows, also when it repeats the last
    send({type: "counters", action: "reset", streams: "input"});
});
// the × beside the input's clipped samples: the same reset, its reply on the Engine panel's line
$("input-clips-clear").addEventListener("click", () => {
    passedReplies.delete("counters-msg");
    send({type: "counters", action: "reset", streams: "input"});
});
["persist", "persist-count"].forEach(id => $(id).addEventListener("change", () => {
    persistFields();
    sendPersist();
    requestDraw("scope");
}));
$("persist-colour").addEventListener("change", () => requestDraw("scope"));
$("sdraw").addEventListener("change", () => requestDraw("scope"));  // the Draw list (interfaces.md, Section 9.13)
$("persist-clear").addEventListener("click", () => sendPersist(true));
persistFields();
$("ttype").addEventListener("change", triggerFields);
$("tdelta").addEventListener("change", () => send({type: "scope", delta: num("tdelta", 0)}));  // the edit alone
$("tmode").addEventListener("change", triggerFields);
["span", "tmode", "tlevel", "tchan", "tslope", "tpos", "tholdoff", "ttype", "thyst", "twlow", "twhigh", "twwhen", "tpneg",
 "tpcond", "tpmin", "tpmax", "tgtone", "tgphase"].forEach(id => $(id).addEventListener("change", () => {
    const bad = badFields(["tlevel", "thyst", "tholdoff", "twlow", "twhigh", "tpmin", "tpmax", "tgphase"].filter(f => f === id));
    if (bad.length) {
        // the note and the entry stay until the user's next action, not until the next state (MAIN-11)
        actionNote("scope-msg", `refused here: enter a valid value for ${bad.join(", ")}`, "small msg-line");
        $(id).dataset.edited = "1";
        heldEntries.add(id);
        return;
    }
    delete $(id).dataset.edited;
    heldEntries.delete(id);
    if (!state || state.scope.run_state === "running") scopeFrame = null;
    sendScope(); requestDraw("scope");
}));
// One button for Run and Stop (Section 9.1, item 3): it reads what the scope does now.
$("scope-run").addEventListener("click", () => sendScope($("scope-run").textContent === "Stop scope" ? "stop" : "run"));
$("scope-single").addEventListener("click", () => sendScope("single"));
$("vrange").addEventListener("change", () => { scopeZoom.reset("y"); requestDraw("scope"); });  // its scale control (Section 9.8)
$("span").addEventListener("change", () => {  // the time span: the x view goes, and the points asked for with it
    scopeZoom.reset("x");
    if (synced && scopePixels() !== sentScopePixels) sendScope();
});
// The scope's scale controls in its heading (interfaces.md, Section 9.2): they step the side panel's Time span and
// Vertical range lists through their 1-2-5 values, and those lists' own handlers send the span and redraw.
const SPAN_VALUES = listValues($("span")), VRANGE_VALUES = listValues($("vrange"));
refreshScopeX = scaleControl("scope-x", {values: () => SPAN_VALUES, get: () => parseFloat($("span").value),
    set: v => setField($("span"), v), text: v => listText($("span"), v)});
refreshScopeY = scaleControl("scope-y", {values: () => VRANGE_VALUES,
    get: () => $("vrange").value === "auto" ? "auto" : parseFloat($("vrange").value),
    set: v => setField($("vrange"), v), text: v => v === "auto" ? "Auto" : listText($("vrange"), v),
    // Auto's range is drawn in the axis's units; the steps go through the list's values (scopeListOf)
    auto: () => scopeAuto ? scopeListOf(Math.max(Math.abs(scopeAuto.ymin), Math.abs(scopeAuto.ymax))) : null});
["xaxis", "f-lo", "f-hi"].forEach(id => $(id).addEventListener("change", () => { specZoom.reset("x"); requestDraw(); }));
["ytop", "ybottom"].forEach(id => $(id).addEventListener("change", () => specZoom.reset("y")));  // Top and Bottom
// Use the side-panel options as the only source of limits. scaleControl steps positive values,
// so step through one-based positions in ascending order, including for negative dB levels.
const spectralScales = [];
function refreshSpectralScales() {
    for (const refresh of spectralScales) refresh();
}
function spectralScale(id, field, fft) {
    const select = $(field), val = $(id + "-val");
    // the list as it is now: Bottom gains and loses the background's own entry (framework_plan.md, Section 172)
    const options = () => Array.from(select.options).sort((a, b) => Number(a.value) - Number(b.value));
    const refresh = scaleControl(id, {
        values: () => options().map((_, i) => i + 1),
        get: () => options().findIndex(o => o.value === select.value) + 1,
        set: pos => {
            if (fft) {
                select.value = options()[pos - 1].value;
                fft.changed();  // same command and dialog refresh as picking an FFT table row
            } else setField(select, options()[pos - 1].value);
        },
        text: pos => {
            const option = options()[pos - 1];
            if (!option) return "-";
            const label = fft ? option.value + " points" : option.text || option.value;
            if (val.title !== label) val.title = label;
            return label.split(" ")[0];
        }
    });
    spectralScales.push(refresh);
    if (!fft) select.addEventListener("change", () => { refresh(); requestDraw(); });
}
spectralScale("spec-fft", "nfft", FFT_TARGETS.spectrum);
spectralScale("sg-fft", "sg-nfft", FFT_TARGETS.spectrogram);
spectralScale("spec-top", "ytop");
spectralScale("spec-bottom", "ybottom");
spectralScale("sg-top", "sg-top");
spectralScale("sg-bottom", "sg-bottom");
// The linear Top in the headings (Section 96): the list's steps, Auto, and while Auto holds the top it drew.
function linScale(id, field, auto) {
    spectralScales.push(scaleControl(id, {
        values: () => listValues($(field)),
        get: () => $(field).value === "auto" ? "auto" : Number($(field).value),
        set: v => setField($(field), v === "auto" ? "auto" : String(v)),
        text: v => String(v),
        auto,
    }));
}
linScale("spec-ylin", "ytop-lin", () => specAutoTop);
linScale("sg-ylin", "sg-top-lin", () => sg.autoTop);

// ---- the background subtracted (bgsub.js; framework_plan.md, Sections 172.3 and 172.5) ------------------------------
// Each of the two plots has a switch in its heading that subtracts a background, and a gear that opens the dialog
// "Background": the average's type (mean or median) and length, Measure, Clear, and a line that says what is held. A
// background is measured from the frames or rows that arrive over the length (the user's case M1), held with the FFT
// settings it belongs to, and subtracted in power from what the plot draws (W1): the spectrum's frame as every reader
// of specFrame takes it, the spectrogram's rows as painted in 2D or reduced for WebGL's texture (sgRowCodes), read by
// the cursor and the slices (sgCodeAt), and the rows handed to the 3D waterfall window (wfBg; Section 172.7, the
// user's S1). Save CSV, the Measurements panel and the zoom window keep the raw levels. A picture of the plot names the
// subtraction on its Shown line (captureInfo). While the subtraction is on,
// Bottom chooses an entry of its own at the level below which 5 % of the background's bins over the frequencies shown
// lie (B2); the entry is not kept across reloads (header.js skips options marked data-transient), and turning the
// subtraction off chooses the entry chosen before, if the background's is still chosen.
const BG_TARGETS = {
    spectrum: {sw: "spec-bg", gear: "spec-bg-gear", type: "spec-bg-type", seconds: "spec-bg-seconds",
               bottom: "ybottom", title: "Background: spectrum", what: "frames"},
    spectrogram: {sw: "sg-bg", gear: "sg-bg-gear", type: "sg-bg-type", seconds: "sg-bg-seconds",
                  bottom: "sg-bottom", title: "Background: spectrogram", what: "rows"},
};
const BG_PERCENTILE = 0.05;     // the user's choice B2: Bottom at the background's 5th percentile (Section 172.5)
const BG_SECONDS = [0.1, 600];  // the length's range in the dialog, a design choice: from a few frames to ten minutes
let bgDialogTarget = null;      // the plot the dialog is open for

const bgSpecWindow = () => (state && state.spectrum && state.spectrum.window) || $("window").value;
const bgSgWindow = () => (state && state.spectrogram && state.spectrogram.window) || $("sg-window").value;
const bgSpecKey = f => [f.points, f.dx, f.channels, f.flags & FLAG_CROSS, bgSpecWindow()].join("|");
const bgSgKey = () => [sg.bins, sg.dx, sg.channel, bgSgWindow()].join("|");
const bgTime = d => d.toTimeString().slice(0, 8);

// The equivalent count of the frames a median is taken of, for its noise correction (Section 172.5): 1 for the latest
// segment and for a vector average, whose noise power scatters as one segment's; the readout's count for a linear or
// exponential average; null, uncorrected, for peak hold, whose frames are not means.
function bgSpecKf() {
    const kind = $("avg").value.split(":")[0];
    if (kind === "peak") return null;
    if (kind === "none" || kind === "vlinear" || kind === "vexponential") return 1;
    return lastEqSegments;
}
// A spectrogram row is one segment, or the power mean of several where the gateway combines them (Section 156.7):
// their count from the row interval and the hop, not reduced for their overlap, so that the correction is then a
// little short; peak-held rows stay uncorrected.
function bgSgKf() {
    if ($("sg-combine").value === "peak") return null;
    const hop = 2 * (sg.bins - 1) * (1 - (parseFloat($("sg-overlap").value) || 0));
    return hop > 0 ? Math.max(1, Math.round(sg.rowInterval * inputRate() / hop)) : 1;
}
function bgSeconds(target) {
    const v = parseFloat($(BG_TARGETS[target].seconds).value);
    return Number.isFinite(v) ? Math.min(BG_SECONDS[1], Math.max(BG_SECONDS[0], v)) : 1;
}

// A measurement starts with its settings and takes the shape of the first frame or row that comes.
function bgStartMeasure(target) {
    const st = bgState[target];
    st.note = "";
    st.measure = {type: $(BG_TARGETS[target].type).value, seconds: bgSeconds(target), m: null, last: 0};
    bgUi(target);
}
function bgStop(target, note) {
    const st = bgState[target];
    st.measure = null;
    st.pendingOn = false;
    st.note = note;
    bgUi(target);
}
function bgDone(target) {
    const st = bgState[target];
    st.bg = BgSub.finish(st.measure.m, new Date());
    st.measure = null;
    if (st.pendingOn) { st.pendingOn = false; st.on = true; }
    bgApply(target);
}
// The spectrum's frame as received, to a measurement under way; its time is the time since the last frame taken.
function bgFeedSpectrum(f) {
    const ms = bgState.spectrum.measure;
    if (!ms) return;
    const now = performance.now(), key = bgSpecKey(f);
    if (!ms.m) {
        const cross = !!(f.flags & FLAG_CROSS), kf = bgSpecKf();
        ms.m = BgSub.start({type: ms.type, seconds: ms.seconds, key, rows: f.channels, bins: f.points,
                            kf: Array.from({length: f.channels}, (_, r) => cross && r === f.channels - 1 ? null : kf),
                            meta: {dx: f.dx, inputs: f.channels - (cross ? 1 : 0)}});
        ms.last = now;
    } else if (ms.m.key !== key) {
        return bgStop("spectrum", "The FFT settings changed during the measurement: measure again.");
    }
    const done = BgSub.feed(ms.m, f.data, false, (now - ms.last) / 1000);
    ms.last = now;
    if (done) bgDone("spectrum"); else bgUi("spectrum");
}
// A spectrogram row as received (its codes in the ring), to a measurement under way; its time is the row interval.
function bgFeedRow(slot) {
    const ms = bgState.spectrogram.measure, key = bgSgKey();
    if (!ms.m) {
        ms.m = BgSub.start({type: ms.type, seconds: ms.seconds, key, rows: 1, bins: sg.bins, kf: bgSgKf(),
                            meta: {dx: sg.dx}});
    } else if (ms.m.key !== key) {
        return bgStop("spectrogram", "The FFT settings or the channel changed during the measurement: measure again.");
    }
    if (BgSub.feed(ms.m, sg.rows.subarray(slot * sg.bins, (slot + 1) * sg.bins), true, sg.rowInterval))
        bgDone("spectrogram");
    else if (ms.m.frames % 16 === 0) bgUi("spectrogram");  // the progress, not at every row
}

// The spectrum as drawn: the frame less the background while that is subtracted and belongs to the frame's settings.
function bgSpectrumFrame(f) {
    const st = bgState.spectrum;
    if (!st.on || !st.bg) return f;
    if (st.bg.key !== bgSpecKey(f)) { bgSuspend("spectrum"); return f; }
    return Object.assign({}, f, {data: BgSub.subtractLevels(st.bg, f.data)});
}
// Rows of other FFT settings or another channel than the background's suspend the spectrogram's subtraction.
function bgCheckSpectrogram() {
    const st = bgState.spectrogram;
    if (st.on && st.bg && st.bg.key !== bgSgKey()) bgSuspend("spectrogram");
}
function bgSuspend(target) {
    const st = bgState[target];
    st.on = false;
    st.note = target === "spectrum" ? "The FFT settings changed: the subtraction stopped; measure again." :
        "The FFT settings or the channel changed: the subtraction stopped; measure again.";
    if (target === "spectrogram") { sg.key = ""; sg.glStale = true; }
    bgBottom(target);
    bgUi(target);
}
// After the switch, a new background or Clear: the plot drawn again as it now is, Bottom and the controls.
function bgApply(target) {
    if (target === "spectrum") {
        if (specRaw) specFrame = bgSpectrumFrame(specRaw);
        requestDraw($("band-on").checked ? ["spectrum", "band"] : "spectrum");
    } else {
        sg.key = "";  // every kept row painted again, or reduced again into WebGL's texture
        sg.glStale = true;
        requestDraw("spectrogram");
    }
    bgBottom(target);
    bgUi(target);
}

// Bottom's entry at the background's bottom level (B2), in the list's terms: the spectrum's list is relative to its
// Top's unit shift (drawSpectrum: bottom = sc.top + value; a channel's level drawn at dBFS + its offset + the density
// shift); the spectrogram's maps value + shift - off to dBFS (sgScale, sgColourTable). 0 Hz is left out, the bins from
// the axis's lower to its upper frequency kept; the lowest of the channels shown.
function bgBottomValue(target) {
    const bg = bgState[target].bg, dx = bg.meta.dx, ax = freqAxis(inputRate(), dx);
    const lo = Math.max(1, Math.ceil(ax.fmin / dx)), hi = Math.floor(ax.fmax / dx);
    if (target === "spectrum") {
        const sc = specScale();
        let low = Infinity;
        for (let ch = 0; ch < bg.meta.inputs; ch++) {
            if (!specShows(ch)) continue;
            const p = BgSub.percentileDb(bg, ch, lo, hi, BG_PERCENTILE);
            if (p !== null) low = Math.min(low, p + lvlOffset(ch) + sc.shift);
        }
        return Number.isFinite(low) ? Math.floor(low - sc.top) : null;
    }
    const s = sgScale(), p = BgSub.percentileDb(bg, 0, lo, hi, BG_PERCENTILE);
    return p === null ? null : Math.floor(p + s.off - s.shift);
}
// The entry's value carries a decimal ("-127.0"), so that it never equals one of the list's own, and is placed in the
// list's rising order. st.bottomSet is the value chosen, st.prevBottom the entry before.
function bgBottom(target) {
    const st = bgState[target], sel = $(BG_TARGETS[target].bottom);
    if (!sel || !sel.options) return;
    let opt = Array.from(sel.options).find(o => o.dataset && o.dataset.bg);
    const v = st.on && st.bg ? bgBottomValue(target) : null;
    if (v === null) {
        const restore = st.prevBottom !== null && sel.value === st.bottomSet;
        if (opt) opt.remove();
        if (restore) setField(sel, st.prevBottom);
        st.prevBottom = null;
        st.bottomSet = null;
        unitLabels();
        return;
    }
    if (st.prevBottom === null) st.prevBottom = sel.value;
    if (!opt) {
        opt = document.createElement("option");
        opt.dataset.bg = "1";
        opt.dataset.transient = "1";  // header.js keeps no transient entry across reloads
    }
    opt.value = v.toFixed(1);
    const after = Array.from(sel.options).find(o => o !== opt && Number(o.value) > v);
    sel.insertBefore(opt, after || null);
    st.bottomSet = opt.value;
    unitLabels();
    setField(sel, opt.value);
}

// The switch and the dialog's line.
function bgHeldText(target) {
    const bg = bgState[target].bg, what = BG_TARGETS[target].what;
    const kind = bg.type === "median" ? "Median" : bg.fell ? "Mean (frames too large for a median)" : "Mean";
    const n = bg.kept < bg.frames ? `${bg.frames} ${what}, ${bg.kept} of them for the median` : `${bg.frames} ${what}`;
    const r = bg.ratios[0];
    const corr = bg.type !== "median" ? "" : r !== 1 ? `, noise correction +${(-10 * Math.log10(r)).toFixed(2)} dB` :
        ", not corrected (peak-held frames)";
    return `${kind} of ${bg.seconds} s, ${n}${corr}, measured at ${bgTime(bg.at)}`;
}
function bgCaptureText(target) {
    const bg = bgState[target].bg;
    return `background subtracted (${bg.type} of ${bg.seconds} s, measured at ${bgTime(bg.at)})`;
}
function bgStatusText(target) {
    const st = bgState[target], lines = [];
    if (st.measure) {
        const m = st.measure.m;
        lines.push(`Measuring: ${(m ? m.covered : 0).toFixed(1)} of ${st.measure.seconds} s, ` +
                   `${m ? m.frames : 0} ${BG_TARGETS[target].what}.`);
    }
    if (st.bg) lines.push(bgHeldText(target) + (st.on ? "; subtracted." : "; not subtracted."));
    else if (!st.measure) lines.push("No background held.");
    if (st.note) lines.push(st.note);
    return lines.join("\n");
}
function bgUi(target) {
    const t = BG_TARGETS[target], st = bgState[target], sw = $(t.sw);
    const pressed = st.on || st.pendingOn ? "true" : "false";
    if (sw.getAttribute("aria-pressed") !== pressed) sw.setAttribute("aria-pressed", pressed);
    const title = st.measure && st.pendingOn ? "Measuring the background, then subtracting it" :
        st.on ? "Subtracting the background: a click stops it" : "Subtract the background (the gear sets it)";
    if (sw.title !== title) sw.title = title;
    if (bgDialogTarget === target) {
        const text = bgStatusText(target);
        if ($("bg-status").textContent !== text) $("bg-status").textContent = text;
    }
}

// The switch: off, or on with the background held if it belongs to the plot's settings, else measured first.
function bgSwitch(target) {
    const st = bgState[target];
    st.note = "";
    if (st.on || st.pendingOn) {  // off; a measurement under way goes on and is kept
        st.on = false;
        st.pendingOn = false;
        return bgApply(target);
    }
    const key = target === "spectrum" ? (specRaw ? bgSpecKey(specRaw) : null) : (sg.bins ? bgSgKey() : null);
    if (st.bg && key !== null && st.bg.key === key) {
        st.on = true;
        return bgApply(target);
    }
    st.pendingOn = true;
    if (!st.measure) bgStartMeasure(target);
    bgUi(target);
}
function bgClear(target) {
    const st = bgState[target];
    st.bg = null;
    st.on = false;
    st.pendingOn = false;
    st.measure = null;
    st.note = "";
    bgApply(target);
}
// The dialog, not modal (as the FFT dialog, fftdialog.js): left of the plot's panel, level with the gear.
function bgOpen(target, anchor) {
    const t = BG_TARGETS[target], dlg = $("bg-dialog");
    bgDialogTarget = target;
    $("bg-title").textContent = t.title;
    $("bg-type").value = $(t.type).value;
    $("bg-seconds").value = $(t.seconds).value;
    bgUi(target);
    if (!dlg.open) dlg.show();
    if (anchor && anchor.getBoundingClientRect && dlg.getBoundingClientRect) {
        const panel = (anchor.closest && anchor.closest(".panel")) || anchor;
        const a = anchor.getBoundingClientRect(), p = panel.getBoundingClientRect(), r = dlg.getBoundingClientRect();
        const left = p.left - r.width - 12, top = a.top - 40;
        dlg.style.left = Math.round(Math.max(8, Math.min(left, window.innerWidth - r.width - 8))) + "px";
        dlg.style.top = Math.round(Math.max(8, Math.min(top, window.innerHeight - r.height - 8))) + "px";
    }
}
for (const target of Object.keys(BG_TARGETS)) {
    const t = BG_TARGETS[target];
    $(t.sw).addEventListener("click", () => bgSwitch(target));
    $(t.gear).addEventListener("click", () => bgOpen(target, $(t.gear)));
}
$("bg-type").addEventListener("change", () => {
    if (bgDialogTarget) setField($(BG_TARGETS[bgDialogTarget].type), $("bg-type").value);
});
$("bg-seconds").addEventListener("change", () => {
    if (!bgDialogTarget) return;
    const store = $(BG_TARGETS[bgDialogTarget].seconds), v = parseFloat($("bg-seconds").value);
    if (v >= BG_SECONDS[0] && v <= BG_SECONDS[1]) setField(store, String(v));
    else $("bg-seconds").value = store.value;  // out of range: the length held stays
});
$("bg-measure").addEventListener("click", () => { if (bgDialogTarget) bgStartMeasure(bgDialogTarget); });
$("bg-clear").addEventListener("click", () => { if (bgDialogTarget) bgClear(bgDialogTarget); });
$("bg-close").addEventListener("click", () => $("bg-dialog").close());
$("bg-dialog").addEventListener("close", () => { bgDialogTarget = null; });
// A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts it, unless a field or a
// dropdown list used it first (as the FFT dialog's).
document.addEventListener("keydown", e => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    if ($("bg-dialog").open) $("bg-dialog").close();
});
$("nfft-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrum, $("nfft-pick")));
$("window-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrum, $("window-pick")));
$("sg-nfft-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrogram, $("sg-nfft-pick")));
$("sg-window-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrogram, $("sg-window-pick")));
["overlap", "sg-overlap"].forEach(id => $(id).addEventListener("change", showFftPicks));
showFftPicks();  // the buttons' text before the first state
["nfft", "window", "overlap", "avg-count", "avg-seconds", "cross", "cross-a", "cross-b", "cross-inv"].forEach(id =>
    $(id).addEventListener("change", () => sendSpectrum()));
$("avg").addEventListener("change", () => { averagingInputs(); sendSpectrum(); });
$("avg-restart").addEventListener("click", () => {
    const wasHeld = lastHold;
    sendSpectrum({action: "restart"});
    if (wasHeld) sendSpectrum({action: "continue"});  // CMD_SPECTRUM_CLEAR keeps hold in the engine
    crossFields();
});
$("avg-hold").addEventListener("click", () => {
    specSingleArmed = false; specSingleSkip = 0; specSingleFreeze = false;
    sendSpectrum({action: lastHold ? "continue" : "stop"});
});
$("spec-run").addEventListener("click", () => {
    specSingleArmed = false; specSingleSkip = 0; specSingleFreeze = false;
    if (lastComplete) {
        sendSpectrum({action: "restart"});
        sendSpectrum({action: "continue"});
    } else {
        sendSpectrum({action: lastHold ? "continue" : "stop"});
    }
});
$("spec-single").addEventListener("click", () => {
    if (specSingleArmed) return;
    if (lastComplete) {
        sendSpectrum({action: "restart"});
        sendSpectrum({action: "continue"});
        specSingleArmed = true;
        specSingleSkip = 1;  // skip the stale held frame resent by restart's forget("spectrum")
    } else {
        // Unhold without clearing so g_res_spec_n does not rewind and resend the old held frame.
        sendSpectrum({action: "continue"});
        specSingleArmed = true;
        specSingleSkip = 0;
    }
    specSingleFreeze = false;
    if ($("spec-triggered").checked && state && state.scope && state.scope.run_state === "stopped") sendScope("single");
});
["cross", "cross-a", "cross-b", "cross-inv"].forEach(id => $(id).addEventListener("change", () => crossFields()));
$("rta-on").addEventListener("change", () => { rtaFields(); requestDraw(); });
$("rta-bands").addEventListener("change", () => { updateSpecInfo(); requestDraw(); });
// The spectrum's Units (framework_plan.md, Section 60): the plots, the scale lists' texts, the cursors and the peaks
// follow at once (unitsChanged), and the Save CSV link asks the gateway for the same units.
let specCsvHref = null;  // the link's path as last set (the element's href reads back as a full address)
function specCsvLink() {
    const dens = densityView(), lin = specLinear(), a = $("spec-csv");
    const query = [dens ? "units=density" : "", lin ? "axis=linear" : ""].filter(Boolean).join("&");
    const href = "/api/trace/spectrum.csv" + (query ? "?" + query : "");
    if (specCsvHref !== href) a.href = specCsvHref = href;
    a.title = `The spectrum shown, in ${lin ? (dens ? "FS rms/√Hz" : "FS rms") : dens ? "dBFS/√Hz" : "dBFS"}, with the settings`;
}
$("spec-units").addEventListener("change", () => { specCsvLink(); unitsChanged(); });
// The Level axes (Section 96): the fields of each, the views and readouts again, and the linear Top lists and controls.
function laxisFields() {
    showFields("laxis", specLinear() ? "lin" : "db");
    showFields("sglaxis", sgLinear() ? "lin" : "db");
}
$("spec-laxis").addEventListener("change", () => {
    laxisFields(); specAutoTop = null; specZoom.reset("y"); specCsvLink(); unitsChanged();
});
$("sg-laxis").addEventListener("change", () => {
    laxisFields(); sg.autoTop = null; sg.key = ""; rowZoom.reset("y"); binZoom.reset("y"); unitLabels(); requestDraw();
});
for (const id of ["ytop-lin", "sg-top-lin"]) $(id).addEventListener("change", () => {
    try { localStorage.setItem("scm-ui:/:" + id, $(id).value); } catch (_) { /* not kept */ }
    if (id === "ytop-lin") { specAutoTop = null; specZoom.reset("y"); } else { sg.autoTop = null; sg.key = ""; }
    refreshSpectralScales();
    requestDraw();
});
laxisFields();
$("spec-triggered").addEventListener("change", () => { vectorOptions(); updateSpecInfo(); sendSpectrum(); });
$("savg").addEventListener("change", () => { savgFields(); sendScopeAverage(); });
$("savg-count").addEventListener("change", () => sendScopeAverage());
$("savg-restart").addEventListener("click", () => sendScopeAverage({action: "restart"}));
$("savg-hold").addEventListener("click", () => sendScopeAverage({action: savgHeld ? "continue" : "stop"}));
function syncSgChanBtn() {
    const btn = $("sg-chan-btn"), sel = $("sg-chan");
    if (!btn || !sel) return;
    const n = sel.options ? sel.options.length : 0;
    const ch = parseInt(sel.value || "0", 10) || 0;
    putText(btn, "Ch " + (ch + 1));
    const dis = n < 2;
    if (btn.disabled !== dis) btn.disabled = dis;
}
syncSgChanBtn();
$("sg-chan-btn").addEventListener("click", () => {
    const sel = $("sg-chan");
    const n = sel.options ? sel.options.length : 0;
    if (n < 2) return;
    // the next channel the list offers (the active ones: their values need not follow on)
    const opts = Array.from(sel.options), at = opts.findIndex(o => o.value === sel.value);
    sel.value = opts[(at + 1) % n].value;
    syncSgChanBtn();
    sendSpectrogram();
});
["sg-nfft", "sg-window", "sg-overlap"].forEach(id => $(id).addEventListener("change", sendSpectrogram));
$("sg-chan").addEventListener("change", () => { syncSgChanBtn(); sendSpectrogram(); });
$("sg-history").addEventListener("change", () => {
    if (sg.bins) sgReset(sg.bins, sg.dx, sg.rowInterval, sg.channel);  // a new length starts empty
    requestDraw();
});
["sg-orient", "sg-cmap"].forEach(id => $(id).addEventListener("change", requestDraw));
// ---- window controls of the plot panels ------------------------------------------------------------------------------
//
// Minimize keeps a panel subscribed, so its data keep arriving (the spectrogram stores its rows and paints them on
// restore); Maximize gives one panel the whole plot area while the others keep running unseen; Close unsubscribes, so
// the gateway stops sending that plot. Only the spectrogram keeps data in the page that a close would lose, so closing
// it asks first. The Show boxes of the Display panel open and close the panels too.
const PANELS = ["scope", "spectrum", "spectrogram"];
const GLYPH = {min: "\uE921", max: "\uE922", restore: "\uE923"};  // Segoe Fluent Icons [U9]
let maxed = null;
// The plots' layout across reloads (localStorage, per page); the Show boxes are remembered by header.js.
const layoutStore = (() => { try { return window.localStorage || null; } catch (_) { return null; } })();
function remember(k, v) { if (layoutStore) layoutStore.setItem("scm-ui:/:plot-" + k, v); }
function recalled(k) { return layoutStore ? layoutStore.getItem("scm-ui:/:plot-" + k) : null; }
const panelEl = v => $(v + "-panel");
const capButton = (v, act) => document.querySelector(`.caption[data-panel="${v}"] button[data-act="${act}"]`);

function label(b, glyph, text) {
    if (!b) return;
    b.textContent = glyph;
    b.title = text;
    b.setAttribute("aria-label", text);
}

function setMinimized(v, on) {
    // the maximized plot minimized: the layout restored first, so that the other plots show again beside it, as Close
    // does (setOpen); Maximize hides every plot but the maximized one (.plots.maximized in index.css), and a minimize
    // alone left that in force, the page then showing this one plot folded (the user's report; ui_audit.md)
    if (on && maxed === v) setMaximized(v);
    panelEl(v).classList.toggle("minimized", on);
    remember("min:" + v, on ? "1" : "0");
    label(capButton(v, "min"), on ? GLYPH.restore : GLYPH.min, on ? "Restore" : "Minimize (keeps receiving data)");
    requestDraw();
}

function setMaximized(v) {
    maxed = maxed === v ? null : v;
    remember("max", maxed || "");
    document.querySelector(".plots").classList.toggle("maximized", maxed !== null);
    for (const p of PANELS) {
        panelEl(p).classList.toggle("maxed", p === maxed);
        label(capButton(p, "max"), p === maxed ? GLYPH.restore : GLYPH.max, p === maxed ? "Restore" : "Maximize");
    }
    if (maxed !== null) setMinimized(maxed, false);
    requestDraw();
}

function setOpen(v, open) {
    if (!open && v === "spectrogram" && sg.count > 0 &&
        !confirm("Closing the spectrogram drops its history. Minimize keeps it running. Close the spectrogram?")) {
        $("show-" + v).checked = true;
        return;
    }
    $("show-" + v).checked = open;
    panelEl(v).style.display = open ? "" : "none";
    if (!open && maxed === v) setMaximized(v);
    sendViews();
    requestDraw();
}

PANELS.forEach(v => $("show-" + v).addEventListener("change", () => setOpen(v, $("show-" + v).checked)));
document.querySelectorAll(".caption button").forEach(b => b.addEventListener("click", () => {
    const v = b.closest(".caption").dataset.panel, act = b.dataset.act;
    if (act === "min") setMinimized(v, !panelEl(v).classList.contains("minimized"));
    else if (act === "max") setMaximized(v);
    else if (act === "close") {
        const box = $("show-" + v);
        box.checked = false;
        if (typeof Event === "function" && box.dispatchEvent) box.dispatchEvent(new Event("change"));
        else setOpen(v, false);
    }
}));
// Hold freezes every window of this page; the label follows the gateway's state at every message, so that a hold set
// elsewhere shows here too, and the plots say "held" (usability review 6.8).
const HOLD_TEXT = {true: "Hold plots", false: "Resume plots"};
$("run").addEventListener("click", () => {
    const running = $("run").textContent === HOLD_TEXT[false];  // the button offers to resume
    $("run").textContent = HOLD_TEXT[running];
    send({type: "run", running: running});
});
["m-flo", "m-fhi", "m-harm", "m-jtest", "m-jmargin"].forEach(id => $(id).addEventListener("change", () => {
    showFields("jtest", $("m-jtest").value !== "0" ? "on" : "");
    if (fieldNote("m-msg", badFields(["m-flo", "m-fhi", "m-harm", "m-jmargin"]))) sendMeasure();
}));
$("m-jset").addEventListener("click", setForJtest);
$("src-kind").addEventListener("change", kindFields);
$("src-slot").addEventListener("change", () => followSource(parseInt($("src-slot").value, 10), true));
// a field the user changes keeps its value until a message carries it (followTone, followSource)
for (const id of [...TONE_FIELDS, ...SOURCE_FIELDS]) $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; });
for (const id of ["outs", "src-outs"]) $(id).addEventListener("change", () => { $(id).dataset.edited = "1"; });
// One button for Start and Stop of the source chosen; while it plays, a changed setting is sent at once.
function sourcePlays() {
    const k = parseInt($("src-slot").value, 10);
    return !!(state && state.sources && (state.sources[k].on || state.sources[k].playing));
}
$("src-start").addEventListener("click", () => {
    if (sourcePlays()) send({type: "source", slot: parseInt($("src-slot").value, 10), on: false});
    else startSource();
});
["src-shape", "src-sweep", "src-dist", "src-colour", "src-phases", "src-freq", "src-freq2", "src-tones",
 "src-tone-db", "src-level", "src-pwidth", "src-punit",
 "src-value", "src-duty", "src-phase", "src-length", "src-fade", "src-repeat", "src-period", "src-order", "src-seed",
 "src-ramp"].forEach(id => $(id).addEventListener("change", () => { if (sourcePlays()) startSource(); }));
// A standard signal fills the multitone's tones and their levels, and a playing source changes to it; tones or
// levels typed set the list to the signal they hold, or to Custom (Section 123).
$("src-signal").addEventListener("change", () => {
    const key = $("src-signal").value;
    if (MT_SIGNALS[key]) {
        $("src-tones").value = MT_SIGNALS[key].tones.join(" ");
        $("src-tone-db").value = mtRelText(mtSignalRel(key));
    }
    if (sourcePlays()) startSource();
});
for (const id of ["src-tones", "src-tone-db"])
    $(id).addEventListener("input", () => {
        $("src-signal").value = mtSignalOf($("src-tones").value, $("src-tone-db").value);
    });
// the duty a pulse width gives, shown as it is typed and when the frequency, the unit or the shape changes
for (const id of ["src-pwidth", "src-punit", "src-freq", "src-shape"]) $(id).addEventListener("input", pulseFields);
$("src-shape").addEventListener("change", pulseFields);
$("src-burst").addEventListener("click", () => {
    send(Object.assign(sourceMessage(), {burst: true}));
    sentEdits(["src-bperiod", "src-bon"]);
});
$("tone-toggle").addEventListener("click", () => sendTone(!(state && state.tone.on)));
for (const [id, action] of [["proc-raw", "raw"], ["proc-exclusive", "exclusive"], ["proc-settings", "open_settings"],
                            ["proc-sysfx", "sysfx_off"], ["proc-restore", "sysfx_restore"]])
    $(id).addEventListener("click", () => sendInput(action));
// What reopening the input restarts on this page, which the Settings dialog names in its question (settings.js;
// usability review 5.3): the spectrum's average and the spectrogram's history.
globalThis.ScmSettings?.inputLosses(() => {
    const lost = [];
    if (lastSegments > 1) lost.push(`the average of ${lastSegments} FFT frames`);
    if (sg.count > 0 && $("show-spectrogram").checked) lost.push("the spectrogram's history");
    return lost;
});
$("in-filters").addEventListener("click", () => window.open("/filters", "scm-filters"));  // Section 20.5
["freq", "level"].forEach(id => $(id).addEventListener("change", () => { if (state && state.tone.on) sendTone(true); }));
$("freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("freq-knob")));
// The tone generator's level knob: in dBFS to 0.01 dB, from 160 dB below full scale to 0 dBFS, sent as the frequency's.
const KNOB_TONE_LEVEL = {
    title: "Tone 1: peak level", input: $("level"), unit: "dBFS", decimals: 2, min: () => -160, max: () => 0,
    alt: () => Knob.dbAlt("dBFS"),  // its absolute form, 10^(L/20) FS
    apply() {
        if (state && state.tone && state.tone.on) toneKnobSend();
        else $("level").dataset.edited = "1";
    },
    status: () => (state && state.tone && state.tone.on ? "Each step changes the tone's level (a short cross-fade)."
                                                         : "The tone is off: Start tone plays at this level."),
};
$("level-knob").addEventListener("click", () => Knob.open(KNOB_TONE_LEVEL, $("level-knob")));
$("tone-lock-bin").addEventListener("change", () => sendTone(!!(state && state.tone.on)));

// ---- drag on scope canvas to adjust trigger level --------------------------------------------------------------------
function scopeEventY(e) {
    const r = scopePlot.canvas.getBoundingClientRect();
    return {x: e.clientX - (r.left || 0), y: e.clientY - (r.top || 0)};
}

// A pointer height as a trigger value, kept within the visible range (and full scale), so that a drag past the
// plot's edge cannot push the level out of sight; a value beyond the range is typed in the field. The axis may be in
// volts or pascals; the value is in full scale, as the fields and the engine take it: the height over the trigger
// channel's factor (interfaces.md, Section 22.6).
function scopeYToValue(y) {
    const P = scopePlot, {ymin, ymax} = lastScopeY, k = linFactor(trigChannel());
    const raw = (ymax - (y - P.m.t) / P.ph * (ymax - ymin)) / k;
    return Math.max(Math.max(-1, ymin / k), Math.min(Math.min(1, ymax / k), raw));
}

// A trigger value's text at the plot's edge: as the field gives it in full scale, or, with physical units chosen, in
// the trigger channel's unit, named, with the decimals the drawn range gives (as levelText's in full scale). In volts
// or pascals the value takes the prefix of its own magnitude ("5.000 mV above"), the decimals fewer by it
// (prefixDecimals); it names its unit, so it need not share the axis's prefix.
function trigText(v) {
    if (CalUnits.system() === "fs") return levelText(v);
    const ch = trigChannel(), half = (lastScopeY.ymax - lastScopeY.ymin) / 2;
    const dec = Math.min(7, Math.max(3, Math.ceil(3 - Math.log10(half) - 1e-9)));
    const p = CalUnits.withPrefix(v * linFactor(ch), linUnit(ch));
    return `${fixedText(p.value, prefixDecimals(dec, p.scale))} ${p.unit}`;
}

// The trigger's level lines: per field its value, its height in CSS pixels of the canvas, and for a level outside the
// visible range `off` ("above" or "below") with the height of that edge, the x of its marker there and the width of
// marker and label. The markers start 24 px into the plot, one after the other, and a marker whose label would cross
// the trigger-time line moves to the right of it.
function scopeLevelMarks() {
    const P = scopePlot, {ymin, ymax} = lastScopeY;
    const type = $("ttype").value;
    if (type === "generator") return [];
    const ids = type === "window" ? ["twlow", "twhigh"] : ["tlevel"];
    const tx = scopeMap && $("tmode").value !== "free" ? P.m.l + (0 - scopeMap.x0) / scopeMap.span * P.pw : null;
    P.ctx.font = FONT;
    const textWidth = t => { const m = P.ctx.measureText(t); return m && m.width > 0 ? m.width : 7.2 * t.length; };
    const marks = [];
    let nextX = P.m.l + 24;
    const k = linFactor(trigChannel());  // the level in full scale, drawn on the axis's units as its channel's trace
    for (const id of ids) {
        const v = num(id, id === "twlow" ? -0.5 : id === "twhigh" ? 0.5 : 0), vk = v * k;
        const off = vk > ymax ? "above" : vk < ymin ? "below" : null;
        const y = off === "above" ? P.m.t : off === "below" ? P.m.t + P.ph : P.m.t + (ymax - vk) / (ymax - ymin) * P.ph;
        if (!off) { marks.push({id, v, y, off, x: P.m.l, w: 0}); continue; }
        const w = 9 + textWidth(`${trigText(v)} ${off}`);
        let x = nextX;
        if (tx !== null && tx > x - 8 && tx < x + w + 6) x = tx + 14;  // clear of the trigger-time line
        marks.push({id, v, y, off, x, w});
        nextX = x + w + 16;
    }
    return marks;
}

// A level outside the visible range: a triangle at that edge pointing out of the plot, with the value and the side.
function drawOffscreenLevels(P) {
    const c = P.ctx;
    for (const mk of scopeLevelMarks()) {
        if (!mk.off) continue;
        const up = mk.off === "above", y0 = Math.round(mk.y) + (up ? 1 : -1), dir = up ? 1 : -1;
        c.fillStyle = cssVar("--marker");
        c.beginPath();
        c.moveTo(mk.x - 5, y0 + dir * 9);
        c.lineTo(mk.x, y0);
        c.lineTo(mk.x + 5, y0 + dir * 9);
        c.closePath();
        c.fill();
        c.font = FONT;
        c.textAlign = "left";
        c.textBaseline = up ? "top" : "bottom";
        c.fillText(`${trigText(mk.v)} ${mk.off}`, mk.x + 9, y0 + dir * 1);
    }
}

function setDraggedTrigger(id, v) {
    // a dragged level has the decimals of the range (interfaces.md, Section 9): the pointer is no finer than that
    const d = rangeDecimals(), k = 10 ** d;
    let val = Math.round(v * k) / k;
    if (id === "twlow") val = Math.min(val, num("twhigh", 0.5));
    else if (id === "twhigh") val = Math.max(val, num("twlow", -0.5));
    $(id).value = fixedText(val, d);
    levelSteps();
}

function scopeTriggerDraggable() {
    return $("tmode").value !== "free" && $("ttype").value !== "generator";
}

function scopePointerInPlot(pt) {
    const P = scopePlot;
    return pt.x >= P.m.l && pt.x <= P.m.l + P.pw && pt.y >= P.m.t && pt.y <= P.m.t + P.ph;
}

scopePlot.canvas.style.touchAction = "none";
scopePlot.canvas.addEventListener("pointerdown", e => {
    if (e.button !== undefined && e.button !== 0) return;
    if (!scopeTriggerDraggable() || scopeZoom.active) return;  // Zoom on: the rectangle, not the trigger (Section 9.8)
    const pt = scopeEventY(e);
    if (!scopePointerInPlot(pt)) return;
    // only a press within 8 px of a level line grabs it (the hover cursor's rule); a click elsewhere, to read a value or
    // to focus the window, leaves the trigger alone
    const near = scopeLevelNear(pt);
    if (!near) return;
    const v = scopeYToValue(pt.y);
    dragTrig = near;
    if (scopePlot.canvas.setPointerCapture && e.pointerId !== undefined)
        scopePlot.canvas.setPointerCapture(e.pointerId);
    setDraggedTrigger(dragTrig, v);
    dragTrigLastSend = Date.now();
    sendScope();
    requestDraw("scope");
});

scopePlot.canvas.addEventListener("pointermove", e => {
    const pt = scopeEventY(e);
    if (dragTrig) {
        setDraggedTrigger(dragTrig, scopeYToValue(pt.y));
        const now = Date.now();
        if (now - dragTrigLastSend >= 30) {
            dragTrigLastSend = now;
            sendScope();
        }
        requestDraw("scope");
        return;
    }
    if (scopeZoom.active) return;  // the crosshair pointer of Zoom stays
    if (!scopeTriggerDraggable() || !scopePointerInPlot(pt)) {
        scopePlot.canvas.style.cursor = "";
        return;
    }
    scopePlot.canvas.style.cursor = scopeLevelNear(pt) ? "ns-resize" : "";
});

// The trigger field whose level line lies within 8 px of the point (CSS pixels of the canvas), the nearest one if
// both window edges do, or null. A level outside the visible range is grabbed at its edge marker: within 8 px of
// that edge, and from the marker to the end of its value.
function scopeLevelNear(pt) {
    let best = null, dist = 8;
    for (const mk of scopeLevelMarks()) {
        if (mk.off && (pt.x < mk.x - 8 || pt.x > mk.x + mk.w + 4)) continue;
        const d = Math.abs(pt.y - mk.y);
        if (d <= dist) { best = mk.id; dist = d; }
    }
    return best;
}

function endTriggerDrag(e) {
    if (!dragTrig) return;
    if (scopePlot.canvas.releasePointerCapture && e && e.pointerId !== undefined) {
        try { scopePlot.canvas.releasePointerCapture(e.pointerId); } catch (_) {}
    }
    dragTrig = null;
    sendScope();
    requestDraw("scope");
}
scopePlot.canvas.addEventListener("pointerup", endTriggerDrag);
scopePlot.canvas.addEventListener("pointercancel", endTriggerDrag);

// ---- cursor readouts --------------------------------------------------------------------------------------------------
// The pointer over a plot draws a crosshair, and the line beside the plot's title gives its coordinates and each
// trace's value there. The draw functions record their axis mapping (scopeMap, specMap, sgMap), so that the readout
// reads the axes exactly as they were drawn.
let hover = null;  // {plot: "scope" | "spectrum" | "spectrogram", x, y}, in CSS pixels of the canvas
// Each number sits in a fixed-width box (fnum), frequencies in Hz with at least one decimal, levels in dBFS (or the
// level unit chosen, interfaces.md, Section 22.6) with one decimal, so the readout holds still while the pointer
// moves; fields are separated by commas. Where the channels of a plot do not share a unit, the axis's value goes
// without one and each channel's value names its own.

// The two ordinary trace plots have pointer-transparent dashed lines over
// the canvas (or its tiles). A cursor move leaves all trace pixels alone.
function traceCrosshair(P, hair, ox, oy) {
    const x = lineAt(hover.x, P.dpr) - P.m.l, y = lineAt(hover.y, P.dpr) - P.m.t;
    const left = ox + P.m.l, top = oy + P.m.t;
    const style = `left:${left}px;top:${top}px;width:${P.pw}px;height:${P.ph}px;--cx:${x}px;--cy:${y}px`;
    if (hair.lastPlacement !== style) {
        hair.style.cssText = style;
        hair.lastPlacement = style;
    }
    if (hair.hidden) hair.hidden = false;
}

function crosshair(P) {
    if (P.glArea) {  // over a WebGL plot area: two thin elements (sgramgl.js)
        P.glArea.cursor(hover.x, hover.y);
        return;
    }
    const c = P.ctx;
    c.save();
    c.beginPath(); c.rect(P.m.l, P.m.t, P.pw, P.ph); c.clip();
    c.strokeStyle = cssVar("--text2");
    c.lineWidth = 1;
    c.setLineDash([3, 3]);
    const x = lineAt(hover.x, P.dpr), y = lineAt(hover.y, P.dpr);
    c.beginPath();
    c.moveTo(x, P.m.t); c.lineTo(x, P.m.t + P.ph);
    c.moveTo(P.m.l, y); c.lineTo(P.m.l + P.pw, y);
    c.stroke();
    c.restore();
}

// The cursor readouts in the strip above each plot area (interfaces.md, Section 9.2), which holds only the y unit at
// its left (Plot.frame records where it ends): from READOUT_GAP right of the unit to the plot area's right edge, so
// that nothing runs into them; the marks over the plot ("zoomed", "held", no data) lie below the strip, and the right
// margin's colour bar and Save CSV beyond its end. The line is the strip's height less the 5 px above the plot area,
// so that its text stands level with the unit's.
const READOUT_GAP = 12;  // px between the y unit and the readout
// The readout's lines are READOUT_LINE px; the first sits where the one line always stood, its foot 5 px above the
// plot area as first laid out (P.readoutTop0, the plot's own top margin), and more lines go below it. A readout
// that does not fit one line wraps between its parts, each part kept whole, and the strip above the plot area grows
// by a line for each line more (P.m.t); the plot's panel grows by as much (growPanel), so that the plot area keeps
// its height and the other plots give up the room: the user gave the readouts priority over a steady layout and
// chose that the panel grow. The strip grows while the pointer stays on the plot and never shrinks then, so
// that the plot does not jump as the text's length changes; it goes back when the pointer leaves (clearReadout).
const READOUT_LINE = 13;  // px, a line of the readout's 11 px figures
function placeReadout(P, out, hair) {
    if (P.readoutTop0 === undefined) P.readoutTop0 = P.m.t;
    // Read layout once before writing either element. The canvas may have moved
    // inside its panel without changing size, e.g. when the heading wraps.
    const ox = P.canvas.offsetLeft || 0, oy = P.canvas.offsetTop || 0;
    if (hair) traceCrosshair(P, hair, ox, oy);
    const left = (P.yUnitRight ?? P.m.l) + READOUT_GAP, s = out.style;
    s.left = (ox + left) + "px";
    s.top = oy + "px";
    s.width = Math.max(0, P.m.l + P.pw - left) + "px";
    s.paddingTop = Math.max(0, P.readoutTop0 - 5 - READOUT_LINE) + "px";
    s.lineHeight = READOUT_LINE + "px";
    s.height = "auto";
}

// Write a readout's parts, each one whole (a span that does not break), and grow the strip above the plot area by
// the lines the text takes beyond one; `which` names the plot to draw again.
function writeReadout(P, out, parts, which) {
    // Avoid replacing the spans (and forcing layout) for a stationary reading.
    // A new axis, font load or width change can still reflow unchanged text.
    const html = parts.map(p => `<span class="ro-part">${p}</span>`).join(", ");
    const key = [out.style.left, out.style.width, out.style.paddingTop, P.dpr].join("|");
    if (out.readoutHtml === html && out.readoutKey === key) return;
    if (out.readoutHtml !== html) out.innerHTML = html;
    out.readoutHtml = html;
    out.readoutKey = key;
    if (P.readoutTop0 === undefined) P.readoutTop0 = P.m.t;
    const pad = Math.max(0, P.readoutTop0 - 5 - READOUT_LINE);
    const height = out.scrollHeight;
    const h = typeof height === "number" ? height - pad : 0;
    const lines = Math.max(1, Math.round(h / READOUT_LINE));
    const want = P.readoutTop0 + (lines - 1) * READOUT_LINE;
    if (want > P.m.t) { P.m.t = want; growPanel(P, lines); requestDraw(which); }
}

if (document.fonts?.addEventListener) document.fonts.addEventListener("loadingdone", () => {
    for (const id of ["scope-cursor", "spec-cursor", "sgram-cursor"]) $(id).readoutKey = null;
    if (hover) requestDraw(hover.plot);
});

// The panel of plot P taller by the readout's lines beyond one, from its height when the readout first wrapped:
// the canvas fills the panel, so it grows as much as the strip and the plot area keeps its height; the plots' column
// shares the rest, and scrolls once the other plots are at their least height. lines 1: the panel's own height.
function growPanel(P, lines) {
    const panel = P.canvas && typeof P.canvas.closest === "function" ? P.canvas.closest(".panel") : null;
    if (!panel || !panel.style) return;
    if (lines <= 1) {
        panel.style.minHeight = "";
        P.panelH0 = undefined;
        return;
    }
    if (P.panelH0 === undefined) {
        // min-height sizes the content box: the panel's height less its padding and border, where it is one
        const cs = typeof getComputedStyle === "function" ? getComputedStyle(panel) : null;
        const frame = cs && cs.boxSizing !== "border-box" ?
            ["paddingTop", "paddingBottom", "borderTopWidth", "borderBottomWidth"]
                .reduce((sum, k) => sum + (parseFloat(cs[k]) || 0), 0) : 0;
        P.panelH0 = panel.getBoundingClientRect().height - frame;
    }
    panel.style.minHeight = `${Math.round(P.panelH0 + (lines - 1) * READOUT_LINE)}px`;
}

// The pointer left the plot: the readout empties and the strip goes back to its own height.
function clearReadout(P, out, which) {
    if (out.readoutHtml || out.textContent) out.innerHTML = "";
    out.readoutHtml = "";
    if (P.readoutTop0 !== undefined && P.m.t !== P.readoutTop0) {
        P.m.t = P.readoutTop0;
        growPanel(P, 1);
        requestDraw(which);
    }
}

function scopeCursor() {
    const out = $("scope-cursor");
    const hair = $("scope-hair");
    if (!hover || hover.plot !== "scope" || !scopeMap) {
        if (!hair.hidden) hair.hidden = true;
        clearReadout(scopePlot, out, "scope");
        return;
    }
    const P = scopePlot, {x0, span, ymin, ymax, xs, xUnit, yp} = scopeMap;
    placeReadout(P, out, hair);
    const t = x0 + (hover.x - P.m.l) / P.pw * span, v = ymax - (hover.y - P.m.t) / P.ph * (ymax - ymin);
    // The time takes its decimals from the span (fixed for one span), the values four decimals of full scale, or as
    // many below each channel's full scale in volts or pascals (unitDecimals), fewer by the prefix (prefixDecimals).
    // The values read in the axis's prefix as drawn (scopeAxisPrefix), so that the readout holds still while the
    // pointer moves; on an axis whose channels do not share a unit, each channel's value takes the prefix of the
    // axis's range in its own unit and names it. The boxes hold the integer digits of the range in that prefix.
    const axisUnit = commonUnit(scopeUnitRows()), mag = Math.max(Math.abs(ymin), Math.abs(ymax));
    const ints = s => Math.max(1, Math.floor(Math.log10(mag / s) + 1e-9) + 1);
    const parts = [fnum(t * xs, 4, Math.max(0, 3 - Math.floor(Math.log10(span * xs))), true) + " " + xUnit,
                   fnum(v / yp.scale, ints(yp.scale), prefixDecimals(unitDecimals(scopeScale().top), yp.scale), true) +
                   (axisUnit ? " " + yp.unit : "")];
    const f = scopeMap.frame;
    if (f) {
        for (let ch = 0; ch < f.channels; ch++) {
            if (!scopeShows(ch)) continue;  // a channel unticked beside Scope, not drawn: not read
            const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
            const p = axisUnit ? yp : CalUnits.prefix(mag, linUnit(ch)), k = linFactor(ch) / p.scale;
            const dec = prefixDecimals(unitDecimals(linFactor(ch)), p.scale), w = ints(p.scale);
            const u = axisUnit ? "" : " " + p.unit;
            if (f.flags & 1) {  // minimum-maximum pairs
                const n = f.points / 2, i = Math.max(0, Math.min(n - 1, Math.floor((t - f.x0) / f.dx)));
                parts.push(`Ch ${ch + 1} ${fnum(d[2 * i] * k, w, dec, true)} to ${fnum(d[2 * i + 1] * k, w, dec, true)}${u}`);
            } else {
                const i = Math.max(0, Math.min(f.points - 1, Math.round((t - f.x0) / f.dx)));
                parts.push(`Ch ${ch + 1} ${fnum(d[i] * k, w, dec, true)}${u}`);
            }
        }
    }
    writeReadout(P, out, parts, "scope");
}

function specCursor() {
    const out = $("spec-cursor");
    const hair = $("spec-hair");
    if (!hover || hover.plot !== "spectrum" || !specMap) {
        if (!hair.hidden) hair.hidden = true;
        clearReadout(specPlot, out, "spectrum");
        return;
    }
    const P = specPlot, {ax, top, bottom, rows} = specMap;
    placeReadout(P, out, hair);
    const fr = ax.at((hover.x - P.m.l) / P.pw), db = top - (hover.y - P.m.t) / P.ph * (top - bottom);
    sendCursor(fr);  // the zoom spectrum window's centre "Spectrum cursor" (above)
    const axisUnit = commonUnit(rows), lin = specMap.lin;
    const f = specMap.frame;
    const parts = [cursorHz(fr, f?.dx), lin ? (axisUnit ? linCell(db, axisUnit) : fnum(db, 3, 3, true)) :
        fnum(db, 3, 1, true) + (axisUnit ? " " + axisUnit : "")];
    if (f) {
        const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1;
        const i = Math.max(0, Math.min(f.points - 1, Math.round((fr - f.x0) / f.dx)));
        for (let ch = 0; ch < f.channels; ch++) {
            if (ch !== crossRow && !specShows(ch)) continue;  // a channel unticked beside Spectrum, not drawn: not read
            const cross = ch === crossRow, co = cross ? crossOffset() : null;
            const o = (cross ? (co ?? 0) : lvlOffset(ch)) + specShift(f);
            const u = perHz(cross ? (co === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level) : lvlUnit(ch));
            if (lin) {  // the rms amplitude, the signed cross row with its sign (Section 96)
                const L = linearOf(u), k = L.ref * Math.pow(10, o / 20);
                const a = cross && f.crossLin ? Math.sign(f.crossLin[i]) * k * Math.sqrt(Math.abs(f.crossLin[i])) :
                    ampOf(f.data[ch * f.points + i] + o, L.ref);
                parts.push(`${cross ? "Cross" : "Ch " + (ch + 1)} ${linCell(a, L.unit)}`);
                continue;
            }
            parts.push(`${cross ? "Cross" : "Ch " + (ch + 1)} ${fnum(f.data[ch * f.points + i] + o, 3, 1, true)} ${u}`);
        }
    }
    writeReadout(P, out, parts, "spectrum");
}

function sgCursor() {
    const out = $("sgram-cursor");
    if (!hover || hover.plot !== "spectrogram" || !sgMap) {
        if (sgramPlot.glArea) sgramPlot.glArea.cursor(null);
        clearReadout(sgramPlot, out, "spectrogram");
        return;
    }
    const P = sgramPlot, {waterfall, ax, span, R} = sgMap;
    placeReadout(P, out);
    crosshair(P);
    const u = waterfall ? (hover.x - P.m.l) / P.pw : 1 - (hover.y - P.m.t) / P.ph;
    // the age as the picture places it, inside the frame (Section 156.10)
    const age = Math.max(0, (waterfall ? (hover.y - R.t) / R.h : 1 - (hover.x - R.l) / R.w)) * span;
    const timeAxis = Engineering.time(span);
    const fr = ax.at(u), parts = [cursorHz(fr, sg.dx), fnum(-age / timeAxis.scale, 3, 2, true) + " " + timeAxis.unit];
    const k = Math.floor(age / sg.rowInterval);
    if (sg.count > 0 && k >= 0 && k < sg.count) {
        const slot = (sg.head - 1 - k + sg.cap) % sg.cap;
        // Report the bin in the row under the pointer. A WebGL pixel can show a stronger neighbour because
        // it can cover several bins in frequency and several row centres in time.
        const bin = Math.max(0, Math.min(sg.bins - 1, Math.round(fr / sg.dx)));
        const s = sgScale();  // the channel's level in the units chosen, or its rms amplitude (Section 96)
        const v = sgCodeAt(slot, bin) * SG_DB + s.off;  // the code as drawn in dB, then the unit's offset
        parts.push(s.lin ? linCell(ampOf(v, s.ref), s.linUnit) : fnum(v, 3, 1, true) + " " + s.unit);
    }
    const gap = sgGapNear(age, span, waterfall ? R.h : R.w);
    if (gap) parts.push(gap);
    writeReadout(P, out, parts, "spectrogram");
}

// The break nearest to the age pointed at, within 4 pixels of the time axis of `px` pixels over `span` s: "gap" and its
// length where the rows' times gave one (framework_plan.md, Section 186.6, the way G3), "break" where they did not;
// "" with none near. The oldest row kept shows no break, as the picture marks none on it (drawSpectrogram).
function sgGapNear(age, span, px) {
    if (!(sg.count > 1) || !(px > 0) || !(span > 0) || !sg.gaps) return "";
    const reach = Math.max(1, Math.ceil(4 * span / sg.rowInterval / px)), k0 = Math.floor(age / sg.rowInterval);
    const slot = k => (sg.head - 1 - k + sg.cap) % sg.cap;  // k rows older than the newest
    for (let d = 0; d <= reach; d++) {
        for (const k of d ? [k0 - d, k0 + d] : [k0]) {
            if (k < 0 || k >= sg.count - 1 || !(sg.flags[slot(k)] & 1)) continue;
            const len = sg.gaps[slot(k)];
            if (!(len > 0)) return "break";
            const t = Engineering.time(len);
            return "gap " + fnum(len / t.scale, 3, 1) + " " + t.unit;
        }
    }
    return "";
}

// ---- the scope's triggered average (framework_plan.md, Section 52) ----------------------------------------------------
//
// The Scope panel's Averaging list follows the gateway's state (scope_average), not the page's own memory, so that every
// page shows the average that runs; its count sits in a box of fixed width in the Scope's heading.
let savgHeld = false;
function savgFields() {
    const [mode, by] = $("savg").value.split(":");
    showFields("savg", mode === "off" ? "" : by);
    showFields("savgon", mode === "off" ? "" : "on");
}
function sendScopeAverage(extra) {
    const [mode, by] = $("savg").value.split(":");
    send(Object.assign({type: "scope_average", mode, length_by: by,
                        count: Math.max(1, parseInt($("savg-count").value, 10) || 1)}, extra || {}));
}
function followScopeAverage(m) {
    const sa = m.scope_average;
    if (!sa) return;
    const v = sa.mode === "off" ? "off:count" : sa.mode + ":" + (sa.mode === "exponential" ? "count" : sa.length_by);
    if (document.activeElement !== $("savg") && $("savg").value !== v) $("savg").value = v;
    if (document.activeElement !== $("savg-count") && $("savg-count").value !== String(sa.count))
        $("savg-count").value = String(sa.count);
    savgHeld = !!sa.hold;
    putText($("savg-hold"), savgHeld ? "Continue averaging" : "Stop averaging");
    savgFields();
    showReply("savg-msg", sa.mode !== "off" ? own(m, "scope_average.message", sa.message) : "");
}
// The count in the Scope's heading, from the readout; numbers in boxes of fixed width (interfaces.md, Section 9).
function showScopeAverage(m) {
    const el = $("scope-avg");
    const on = !!(state && state.scope_average && state.scope_average.mode !== "off");
    if (el.hidden !== !on) el.hidden = !on;
    if (!on) return;
    const sa = m.scope_average;
    let text, plain;
    if ($("tmode").value === "free") text = plain = "averaging: no trigger in free running";
    else if (!sa || !sa.records) text = plain = "averaging: waiting for a trigger";
    else {
        const w = Math.max(3, String(sa.target || sa.records).length);
        const n = fnum(sa.records, w, 0, false), N = fnum(sa.target, w, 0, false);
        if (sa.mode === "exponential") {
            text = `averaged ${n} traces, time constant ${N}`;
            plain = `averaged ${sa.records} traces, time constant ${sa.target}`;
        } else if (sa.target > 0) {
            text = `averaged ${n} of ${N} traces`;
            plain = `averaged ${sa.records} of ${sa.target} traces`;
        } else {
            text = `averaged ${n} traces`;
            plain = `averaged ${sa.records} traces`;
        }
        const tail = sa.complete ? ", complete" : sa.held ? ", stopped" : "";
        text += tail;
        plain += tail;
    }
    showIn(el, text);
    el.title = plain + (sa && sa.skipped ? `; ${sa.skipped} triggered traces not added (a gap in the data)` : "");
}

// The spectrum's vector averages, listed only while the frames are triggered (Section 52); unticking Trigger with
// scope turns a vector mode into its power counterpart, which the gateway is then sent.
function vectorOptions() {
    const trig = $("spec-triggered").checked;
    for (const o of $("avg").options || []) if (o.value && o.value[0] === "v") o.hidden = !trig;
    if (!trig && $("avg").value[0] === "v") {
        $("avg").value = $("avg").value.slice(1);
        averagingInputs();
        return true;
    }
    return false;
}

// ---- band power and spectrogram slices (framework_plan.md, Section 51) ----------------------------------------------
//
// The cross box's forms as its summary line names them; the correlation forms moved to the correlation page
// (framework_plan.md, Section 145.9).
const CROSS_TEXT = {real: "real part", magnitude: "magnitude", real_signed: "real part with its sign"};

// The path of n values: value i at xOf(i) (pixels from the plot area's left) and vOf(i), mapped by Y. Where several
// values fall in one pixel column, the column's lowest and highest value as a vertical stroke; otherwise joined.
function valuePath(P, n, xOf, vOf, Y) {
    const c = P.ctx;
    c.beginPath();
    if (n <= 2 * P.pw) {
        for (let i = 0; i < n; i++) {
            const x = P.m.l + xOf(i), y = P.m.t + Y(vOf(i));
            if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
        }
        return;
    }
    let col = null, lo = 0, hi = 0, started = false;
    const put = () => {
        const x = P.m.l + col + 0.5;
        if (!started) { c.moveTo(x, P.m.t + Y(hi)); started = true; } else c.lineTo(x, P.m.t + Y(hi));
        if (lo !== hi) c.lineTo(x, P.m.t + Y(lo));
    };
    for (let i = 0; i < n; i++) {
        const k = Math.floor(xOf(i)), v = vOf(i);
        if (k !== col) { if (col !== null) put(); col = k; lo = hi = v; }
        else { if (v < lo) lo = v; if (v > hi) hi = v; }
    }
    if (col !== null) put();
}

// Band power: the power of the bins whose centres lie in the band, over the window's ENBW in bins (the box's bubble),
// for every channel's row of the newest spectrum (not the cross row). Levels in dBFS, null for a band without power.
function bandPowers(f, lo, hi) {
    const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1, enbw = spectrumEnbw();
    const k0 = Math.max(0, Math.ceil((lo - f.x0) / f.dx - 1e-9));
    const k1 = Math.min(f.points - 1, Math.floor((hi - f.x0) / f.dx + 1e-9));
    const out = [];
    for (let ch = 0; ch < f.channels; ch++) {
        if (ch === crossRow) continue;
        let s = 0;
        for (let k = k0; k <= k1; k++) {
            const v = f.data[ch * f.points + k];
            if (v > -299) s += Math.pow(10, v / 10);
        }
        out.push({ch, db: s > 0 && enbw > 0 ? 10 * Math.log10(s / enbw) : null});
    }
    return out;
}

const bandEdges = () => [num("band-lo", 20), num("band-hi", 20000)];

function bandFields() {
    const on = $("band-on").checked, [lo, hi] = bandEdges();
    showFields("band", on ? "on" : "");
    $("band-sum").textContent = on ? `Band power: ${Engineering.frequency(lo)} to ${Engineering.frequency(hi)}` :
        "Band power: off";
    $("band-sum").title = $("band-sum").textContent;  // one line, cut with an ellipsis (MAIN-5)
    requestDraw(["spectrum", "band"]);
}

// A line per channel: the level in the units chosen and the rms, in boxes of fixed width.
function showBandPower() {
    bandEnbw = spectrumEnbw();
    const box = $("band-info");
    if (!$("band-on").checked) { showIn(box, ""); return; }
    const [lo, hi] = bandEdges(), f = specFrame;
    if (!(hi > lo)) { showIn(box, "<div>The upper edge must lie above the lower one.</div>"); return; }
    if (!f) { showIn(box, "<div>No spectrum yet</div>"); return; }
    showIn(box, bandPowers(f, lo, hi).map(r => {
        if (r.db === null) return `<div>Ch ${r.ch + 1} -</div>`;
        const rms = CalUnits.withPrefix(Math.pow(10, r.db / 20) / Math.SQRT2 * linFactor(r.ch), linUnit(r.ch));
        return `<div>Ch ${r.ch + 1} ${fnum(r.db + lvlOffset(r.ch), 4, 2, true)} ${lvlUnit(r.ch)}, ` +
               `${fnum(rms.value, 3, sigDecimals(rms.value), false)} ${rms.unit} rms</div>`;
    }).join(""));
}

// The band on the spectrum: shaded, with its edges dashed.
function drawBand(P, ax, X) {
    if (!$("band-on").checked) return;
    const [lo, hi] = bandEdges();
    if (!(hi > lo) || hi < ax.fmin || lo > ax.fmax) return;
    const c = P.ctx, x0 = P.m.l + X(Math.max(lo, ax.fmin)), x1 = P.m.l + X(Math.min(hi, ax.fmax));
    c.save();
    c.globalAlpha = 0.12;
    c.fillStyle = cssVar("--marker");
    c.fillRect(x0, P.m.t, x1 - x0, P.ph);
    c.globalAlpha = 1;
    c.strokeStyle = cssVar("--marker");
    c.setLineDash([3, 3]);
    c.beginPath();
    for (const x of [x0, x1]) { const xr = lineAt(x, P.dpr); c.moveTo(xr, P.m.t); c.lineTo(xr, P.m.t + P.ph); }
    c.stroke();
    c.restore();
}

// Spectrogram slices at the cursor: the point under the pointer, or the one a click holds (sgPin), as a frequency and
// an age (seconds before the newest row), so that a held point keeps its place on the plot.
let sgPin = null;
function sgPointAt(x, y) {
    if (!sgMap) return null;
    const P = sgramPlot, {waterfall, ax, span, R} = sgMap;
    const u = waterfall ? (x - P.m.l) / P.pw : 1 - (y - P.m.t) / P.ph;
    const age = (waterfall ? (y - R.t) / R.h : 1 - (x - R.l) / R.w) * span;  // inside the frame (Section 156.10)
    return {fr: ax.at(Math.max(0, Math.min(1, u))), age: Math.max(0, Math.min(span, age))};
}
function sgPoint() {
    if (sgPin) return sgPin;
    return hover && hover.plot === "spectrogram" ? sgPointAt(hover.x, hover.y) : null;
}

function sliceFields() {
    const on = $("sg-slices").checked;
    $("sg-slices-box").hidden = !on;
    if (!on) sgPin = null;
    requestDraw("spectrogram");
}

// The held point's cross on the spectrogram.
function sgPinMark(P) {
    if (!sgPin || !sgMap) return;
    const {waterfall, ax, span, R} = sgMap, c = P.ctx;
    const x = waterfall ? P.m.l + ax.frac(sgPin.fr) * P.pw : R.l + (1 - sgPin.age / span) * R.w;
    const y = waterfall ? R.t + sgPin.age / span * R.h : P.m.t + (1 - ax.frac(sgPin.fr)) * P.ph;
    c.strokeStyle = cssVar("--marker");
    c.lineWidth = 2;
    c.beginPath();
    c.moveTo(x - 6, y); c.lineTo(x + 6, y); c.moveTo(x, y - 6); c.lineTo(x, y + 6);
    c.stroke();
    c.lineWidth = 1;
}

function drawSlices() {
    if (!$("sg-slices").checked || !sgMap) return;
    const pt = sgPoint(), s = sgScale(), {ax, span} = sgMap;
    const k = pt && sg.count > 0 ? Math.floor(pt.age / sg.rowInterval) : -1;
    const haveRow = k >= 0 && k < sg.count;
    const bin = pt && sg.bins > 0 ? Math.max(0, Math.min(sg.bins - 1, Math.round(pt.fr / sg.dx))) : -1;
    // on the linear scale (Section 96) the slices show the rms amplitude from zero to Top's: lv converts a level
    const lv = s.lin ? db => ampOf(db, s.ref) : db => db;
    const [yLo, yHi] = s.lin ? [0, s.aTop] : [s.bottom, s.top];
    const sp = s.lin ? linPrefix(s.aTop, s.linUnit) : {scale: 1, unit: s.unit};
    const yGrid = (P, Y) => {
        if (s.lin) {
            const t = linearTicks(0, s.aTop, 4);
            for (const v of t.values) P.gridY(Y(v), fmt(v / sp.scale, t.step / sp.scale));
            return;
        }
        const dy = (s.top - s.bottom) > 100 ? 40 : 20;
        for (let db = s.top; db >= s.bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    };
    const colour = cssVar(TRACES[sg.channel % TRACES.length]);
    const hint = sg.count === 0 ? noDataText() : "point at the spectrogram";
    // the level grid of a zoomed y axis, a 1-2-5 step over the view (Section 9.8)
    const zoomedLevels = (P, Y, lo, hi) => {
        const t = linearTicks(lo, hi, 5);
        for (const v of t.values) P.gridY(Y(v), fmt(v / sp.scale, t.step / sp.scale));
    };
    // another level unit drops both slices' y views, another kind of frequency axis the row slice's x view
    const sKey = s.lin ? "linear " + s.linUnit : s.unit;
    if (sliceUnit !== null && sliceUnit !== sKey) { rowZoom.reset("y"); binZoom.reset("y"); }
    sliceUnit = sKey;
    if (rowLog !== null && rowLog !== ax.log) rowZoom.reset("x");
    rowLog = ax.log;
    {  // the row: level against frequency
        const P = sliceRowPlot, c = P.ctx;
        if (P.visible) {
            P.begin();
            // the view (Section 9.8): the spectrogram's frequency axis and level range unless zoomed
            const view = rowZoom.view({x: [ax.fmin, ax.fmax], xlog: ax.log, y: [yLo, yHi]});
            const [lo, hi] = view.y, vax = view.xZoomed ? {...ax, fmin: view.x[0], fmax: view.x[1]} : ax;
            const Y = db => (hi - db) / (hi - lo) * P.ph;
            const X = view.xZoomed ? fr => axisFraction(view.x, ax.log, fr) * P.pw : fr => ax.frac(fr) * P.pw;
            if (view.xZoomed) zoomFrequencyGrid(P, view.x, ax.log); else frequencyGrid(P, ax);
            if (view.yZoomed) zoomedLevels(P, Y, lo, hi); else yGrid(P, Y);
            P.clip();
            if (haveRow) {
                const slot = (sg.head - 1 - k + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                // the row's codes in dB, in a scratch row kept for the next draw
                if (!sg.sliceRow || sg.sliceRow.length !== sg.bins) sg.sliceRow = new Float32Array(sg.bins);
                const [rr, q] = sgRowCodes(slot);  // as drawn: less the background while that is subtracted
                for (let i = 0; i < sg.bins; i++) sg.sliceRow[i] = rr[q + i] * SG_DB;
                spectrumPath(P, vax, X, db => Y(lv(db + s.off)), {x0: 0, dx: sg.dx, points: sg.bins}, sg.sliceRow,
                             true);
                c.stroke();
            }
            P.unclip();
            if (!haveRow) P.message(hint);
            P.frame(ax.unit, sp.unit);
        }
    }
    {  // the bin: level against time, the newest row at the right
        const P = sliceBinPlot, c = P.ctx;
        if (P.visible) {
            P.begin();
            // the view (Section 9.8): time streams, so the axis is in absolute time (the rows since the ring's last
            // reset times the row interval), ending at the newest row; while x is zoomed the view stays and the plot
            // stops following. The labels are the ages from the newest row.
            const newest = Math.max(0, sg.total - 1) * sg.rowInterval;
            const view = binZoom.view({x: [newest - span, newest], y: [yLo, yHi]});
            const [x0, x1] = view.x, [lo, hi] = view.y, w = x1 - x0;
            const tAx = Engineering.time(w), tst = niceStep(w, 4);
            const Y = db => (hi - db) / (hi - lo) * P.ph, X = t => (t - x0) / w * P.pw;
            for (let a = Math.ceil((x0 - newest) / tst - 1e-9) * tst; a <= x1 - newest + tst * 1e-9; a += tst)
                P.gridX(X(newest + a), fmt(a / tAx.scale, tst / tAx.scale));
            if (view.yZoomed) zoomedLevels(P, Y, lo, hi); else yGrid(P, Y);
            P.clip();
            if (bin >= 0 && sg.count > 0) {
                const first = (sg.head - sg.count + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                valuePath(P, sg.count, j => X((sg.total - sg.count + j) * sg.rowInterval),
                          j => lv(sgCodeAt((first + j) % sg.cap, bin) * SG_DB + s.off), Y);
                c.stroke();
            }
            P.unclip();
            if (!(bin >= 0 && sg.count > 0)) P.message(hint);
            P.frame(tAx.unit, sp.unit);
        }
    }
    const info = pt && sg.count > 0 ?
        `Row ${fnum(-pt.age, 3, 2, true)} s, bin ${cursorHz(bin * sg.dx, sg.dx)}` +
        (sgPin ? "; held (a click releases it)" : "; a click holds it") : "";
    showIn($("sg-slice-info"), info);
}

$("avg-reject").addEventListener("change", () => { averagingInputs(); sendSpectrum(); });
["band-on", "band-lo", "band-hi"].forEach(id => $(id).addEventListener("change", bandFields));
$("sg-slices").addEventListener("change", sliceFields);
sgramPlot.canvas.addEventListener("click", e => {  // a click holds the slices' point, another releases it
    if (!$("sg-slices").checked) return;
    const r = sgramPlot.canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const P = sgramPlot, inPlot = x >= P.m.l && x <= P.m.l + P.pw && y >= P.m.t && y <= P.m.t + P.ph;
    sgPin = sgPin || !inPlot ? null : sgPointAt(x, y);
    requestDraw("spectrogram");
});

// Spectrogram slices and its canvas crosshair still move with the plot.
const cursorRequest = name => name === "spectrogram" ? name : name + "-cursor";
for (const [name, P] of [["scope", scopePlot], ["spectrum", specPlot], ["spectrogram", sgramPlot]]) {
    P.canvas.addEventListener("pointermove", e => {
        if (P.zoom && P.zoom.drag) return;  // a zoom's rectangle being dragged: the crosshair waits
        const r = P.canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
        const inPlot = x >= P.m.l && x <= P.m.l + P.pw && y >= P.m.t && y <= P.m.t + P.ph;
        const left = hover ? hover.plot : null;
        if (!inPlot && left !== name) return;
        if (inPlot && left === name && hover.x === x && hover.y === y) return;
        hover = inPlot ? {plot: name, x, y} : (hover && hover.plot === name ? null : hover);
        requestDraw(left && left !== name ? [cursorRequest(name), cursorRequest(left)] : cursorRequest(name));
    });
    P.canvas.addEventListener("pointerleave", () => {
        if (hover && hover.plot === name) { hover = null; requestDraw(cursorRequest(name)); }
    });
}

// The plots' layout as it was left: minimized plots, and the maximized one.
for (const v of PANELS) if (recalled("min:" + v) === "1") setMinimized(v, true);
if (PANELS.includes(recalled("max"))) setMaximized(recalled("max"));

// The units: full scale until the user picks physical ones here (units.js keeps the choice for this page), the input's
// channels only, since the plots and readouts of this page are the input's (interfaces.md, Section 22.6).
CalUnits.attach($("units"), {kinds: ["input"], warn: $("units-warn")});
CalUnits.onChange(unitsChanged);

averagingInputs();
vectorOptions();
savgFields();
crossFields();
rtaFields();
bandFields();
sliceFields();
triggerFields();
kindFields();
unitLabels();
specCsvLink();
connect();
requestDraw();
