"use strict";

const el = name => document.getElementById("fra-" + name);
const form = el("form");
const mode = el("mode");
const method = el("method");
const start = el("start");
// The automatic refinement's tick box and gear (refine_ui.js; framework_plan.md, Section 108.10): its settings travel
// in the start message, from which the gateway sends a stepped run's code 89, and in the kept form.
const refineUi = ScmRefine.mount({prefix: "fra", box: el("refine"), gear: el("refine-gear"), sweeps: false});
// The automatic level's gear beside the level field (auto_level_ui.js; framework_plan.md, Section 143.7): a stepped
// run's drive set point by point, the level field showing Auto; its settings travel in the start message, from
// which the gateway sends code 22, and in the kept form.
const autoUi = ScmAutoLevel.mount({prefix: "fra", gear: el("auto-gear"), levels: [el("level")],
                                   holds: [["response", "Response"], ["reference", "Reference"]],
                                   hold: "response", units: hold => heldUnits(hold)});
// The automatic level's levels in the page's units (framework_plan.md, Sections 173.2 and 173.4, design A): the
// target by the offset from dBFS and the unit of the input held, its factor K for dBV and dBu (Eq. 76) or its L_FS for
// dB SPL (Eq. 79), dBFS for an input without them; the start level by the first output ticked, as the level field
// (case A1); the two ceilings stay in dBFS. The popup keeps them in dBFS and sends them so (Eq. 570).
function heldUnits(hold) {
    const ch = Number(el(hold === "reference" ? "reference" : "response").value);
    const db = Number.isInteger(ch) && ch >= 0 ? CalUnits.offset(ch, "input") : null;
    const mask = outputMask() || (deviceState?.fra_out?.outputs >>> 0) || 0;
    return {target: db === null || db === undefined ? {db: 0, unit: "dBFS"} :
                {db, unit: CalUnits.levelUnit(ch, "input")},
            start: levelAxisOffsets(CalUnits.system(), mask ? lowestOutput(mask) : null, null, CalUnits.offset).output};
}
for (const id of ["response", "reference"]) el(id).addEventListener("change", () => autoUi.syncUnits());
// The decay views, a pop-up of the Room acoustics panel (fra_decay.js; interfaces.md, Section 13.10).
const decayUi = FraDecay.mount({
    send: m => {
        if (socket?.readyState !== WebSocket.OPEN) return false;
        socket.send(JSON.stringify(m));
        return true;
    },
    impulse: () => (impulse && impulseMode() ? impulse : null),
    band: () => roomBandSelected(roomShown()),
    fileStem: run => fileStem("impulse", run),
    panel: el("room-panel"),
    button: el("room-decay-open"),
});
// The curve fit of poles and zeros (fra_fit.js; framework_plan.md, Section 111.15; interfaces.md, Section 13.8): a
// non-modal dialog that Fit… under the measurements' list opens; its settings travel in the kept form.
const fitUi = FraFit.mount({
    send: m => {
        if (socket?.readyState !== WebSocket.OPEN) return false;
        socket.send(JSON.stringify(m));
        return true;
    },
    measurement: () => fitMeasurement(),
    entryOf: id => FraHistory.get(id),
    changed: () => { renderHistory(); redraw(); },
    // the list's new entry made from a measurement (Add to the list) takes the measurement's 1k Norm switch as it is
    // shown, where the normalization applies to the new entry (normView); whether the new entry is shown normalized
    shareNorm: (from, to) => {
        const on = FraHistory.normShown(from.id, !!from.result.normalized), measured = !!to.result.normalized;
        if (on !== FraHistory.normShown(to.id, measured) && !normView(to.result, on, to.no).problem)
            FraHistory.setNorm(to.id, on, measured);
        return FraHistory.normShown(to.id, measured);
    },
    // a table's response as a model of the measurement as measured (null once its reference is gone)
    measuredModel: (t, r) => asMeasuredModel(t, r),
    // the table shown and the measurement it describes as a MATLAB or a Python script (Section 116)
    saveScript: (kind, entry, table, name, stem) => saveScript(kind, entry, table, name, stem),
    // the band from the frequency plots' zoom and back (framework_plan.md, Section 146.5, case 5b): their shared x
    // view, null while they are not zoomed; and a zoom there as one more step that their Undo takes back
    zoomView: () => (responseZoom.x ? responseZoom.x.slice() : null),
    zoomTo: (lo, hi) => zoomFrequencies(lo, hi),
    // a measurement fitted again while one of its fits of the list was picked: picked again (case 4a)
    pickEntry: id => FraHistory.pick(id),
});
const cancel = el("cancel");
const alignRun = el("align-run");
const alignForget = el("align-forget");
const progress = el("progress");
const message = el("message");
let socket, deviceState, result, cursor = null;
const timeCache = new Map();
const timePending = new Set();
const minPhaseCache = new Map();
const minPhasePending = new Set();
let timeCursorMs = null;
let timeDrawnSeries = [];
let timeViewRange = null;
let lastEnginePid = null;  // kept across disconnects so an engine restart while offline still clears old results
let steppedResult, gatedResult, impulse, impulseSamples, gateRevision = 0;
let sweepHarmonics = null;  // the newest fra_harmonics (interfaces.md, Section 13.3); shown with the impulse of its run
let roomResult = null;      // the newest fra_room (interfaces.md, Section 13.4); shown with the impulse of its run
let stiResult = null;       // the newest fra_sti (interfaces.md, Section 13.6); shown with the impulse of its run
let stiState = null;        // the state's "sti": the levels' settings and the measurement's status
let roomCursor = null;      // sample index into the selected band's energy decay (Schroeder) curve
// The impulse plot shows the full record or the gate (the Zoom button); the choice is kept across reloads.
const fullKey = "scm-ui:/fra:full-impulse";
const recallFull = () => { try { return localStorage.getItem(fullKey) === "1"; } catch (_) { return false; } };
let fullImpulse = recallFull();
let impulseView = null;  // the frames shown and the gate drawn, as drawImpulse last drew them
let gateDrag = null;     // "start" or "end" while an edge of the gate is dragged
let lastGate = null;     // the gate last applied, its edges in ms from the impulse's peak, for the next run
let status = {run: 0, phase: "idle", done: 0, total: 0};
let pending = false;
// The gateway's fra_align: the delay the engine keeps for stepped runs with one input (framework_plan.md, Section 89;
// interfaces.md, Section 13.5), or null before the gateway has said
let alignment = null;
const measuring = () => ["aligning", "measuring", "analyzing"].includes(status.phase);
const impulseMode = () => method.value === "impulse";
const externalMode = () => impulseMode() && el("excitation").value === "6";
// No output ticked (framework_plan.md, Sections 176.8 to 176.10): the shared outputs (state.fra_out.outputs) are
// none, and nothing of the program's own plays. The Stepped sine then runs free, averaging the two inputs per FFT bin
// (freeMode); the External trigger plays nothing anyway; the other stimuli would have nothing to play on.
const noOutput = () => (deviceState?.fra_out?.outputs ?? 1) === 0;
const freeMode = () => !impulseMode() && noOutput();
// The impulse method's periodic stimuli (noise, MLS) and their level set as the rms (interfaces.md, Section 13); a
// sweep is a sine, whose rms level (re a full-scale sine's) and peak level are the same number, so it has no choice
const periodicMode = () => impulseMode() && !externalMode() && Number(el("excitation").value) >= 2;
const levelAsRms = () => periodicMode() && el("level-kind").value === "rms";

// The magnitude, the phase and the group delay draw H1, and with a reference input H2 and, where the result has it, H_r
// (rows 13 and 14 since results layout version 17; framework_plan.md, Section 175.7): a third curve, every other use
// keeping H1 (the user's choice).
const plots = [
    {id: "magnitude", unit: "dB", rows: [1, 3, 13]},
    {id: "phase", unit: "°", rows: [2, 4, 14]},
    // from the phase rows; its unit (ms or µs) is set by its values
    {id: "delay", unit: "ms", rows: [2, 4, 14]},
    {id: "coherence", unit: "γ²", rows: [5], limits: [0, 1]},
    // the signal-to-noise ratio of the measured response (framework_plan.md, Section 45): row 10 of a stepped result,
    // snr_db of a gated one (snrValues)
    {id: "snr", unit: "dB", rows: [10]},
    // the drive each point of a stepped run was measured at, set by the automatic level (framework_plan.md,
    // Section 143.7): row 11, with the marks of row 12 drawn over it
    {id: "drive", unit: "dBFS", rows: [11]},
    // the harmonics by number, not "H2": H1 and H2 name the estimators of the response on this page
    {id: "distortion", unit: "dBc", rows: [6, 7, 8, 9], labels: ["THD ", "2nd ", "3rd ", "4th "]},
].map(config => ({
    ...config,
    plot: new Plot(el(config.id), 18, () => requestDraw.now(config.id), {boxedAxes: true}),  // at once
    readout: el(config.id + "-cursor"),
}));
const roomPlot = new Plot(el("room-decay"), 18, () => requestDraw.now("room"), {boxedAxes: true});
const stiPlot = new Plot(el("sti-mtf"), 18, () => requestDraw.now("sti"), {boxedAxes: true});
const timePlot = new Plot(el("time"), 18, () => requestDraw.now("time"), {boxedAxes: true});
const impulsePlot = new Plot(el("impulse"), 20, () => requestDraw.now("impulse"), {boxedAxes: true});
const polarPlot = new Plot(el("polar"), 18, () => requestDraw.now("polar"), {boxedAxes: true});  // Nyquist or Nichols

// Coalesce changes to the response and the gate. A gate drag only needs the impulse canvas.
const RESPONSE_PLOTS = plots.map(item => item.id);
// The Nyquist pop-up (nyquistUi) is drawn with the loop plot, whenever the result, the history or the cursor changes.
const requestDraw = ScmDisplay.scheduler([...RESPONSE_PLOTS, "impulse", "room", "sti", "time", "polar", "nyquist"], due => {
    if (due.has("room")) drawRoomDecay();
    if (due.has("sti")) drawSti();
    if (due.has("time")) drawTimeResponse();
    if (due.has("polar")) drawPolar();
    if (due.has("polar") || due.has("nyquist")) nyquistUi.draw();
    if (due.has("impulse")) drawImpulse();
    if (due.has("frequencyCursor") || RESPONSE_PLOTS.some(id => due.has(id))) drawResponse(due);
});
// The time response has its own cursor. Only a result or settings change needs both.
const FREQUENCY_PLOTS = [...RESPONSE_PLOTS, "polar", "nyquist"];
function redraw() { requestDraw([...FREQUENCY_PLOTS, "time"]); }
function moveCursor(index) {
    cursor = index;
    requestDraw(["frequencyCursor", "polar", "nyquist"]);
}

// Zooming (interfaces.md, Section 9.8): the plots over frequency share one x view and one list of steps, each with its
// y of its own; the impulse, the room decay and the loop plot zoom on their own, a Nyquist plot on equal scales. The
// buttons are made in each plot's heading, with ids from the canvas's (fra-zoom is the impulse's Full record).
const responseZoom = new ZoomGroup();
for (const item of plots)
    zoomButtons("fra-" + item.id, new Zoom(item.plot, {group: responseZoom, onChange: () => requestDraw(item.id)}));
// The frequency plots zoomed to [lo, hi] Hz (the curve fit's Zoom to band; framework_plan.md, Section 146.5): one more
// step that their Undo takes back, as a rectangle drawn over them is; their y views stay as they are.
function zoomFrequencies(lo, hi) {
    if (!(lo > 0) || !(hi > lo)) return;
    responseZoom.steps.push(responseZoom.snapshot());
    responseZoom.x = [lo, hi];
    responseZoom.changed();
}
const impulseZoom = zoomButtons("fra-impulse", new Zoom(impulsePlot, {onChange: () => requestDraw("impulse")}));
const roomZoom = zoomButtons("fra-room-decay", new Zoom(roomPlot, {onChange: () => requestDraw("room")}));
const timeZoom = zoomButtons("fra-time", new Zoom(timePlot, {onChange: () => requestDraw("time")}));
const polarZoom = zoomButtons("fra-polar", new Zoom(polarPlot, {onChange: () => requestDraw("polar")}));

// The Nyquist pop-up (nyquist_popup.js; framework_plan.md, Section 144.7; interfaces.md, Section 9.12), opened by
// Nyquist… in the phase plot's heading: every measurement shown in the history as the magnitude plot draws it, as its
// imaginary against its real part, with the curve fit's response of the one picked last (nyquistCurves). The pointer
// on it moves the page's cursor, as on the Loop plot panel.
const nyquistUi = NyquistPopup.mount({
    id: "fra-nyq",
    title: "Nyquist plot",
    info: "The measurements shown in the history, as the magnitude plot draws them, with the imaginary part against " +
        "the real part on equal scales: from each point's gain and phase, |H| cos φ and |H| sin φ, in the gain's " +
        "units, or over the reference when one is marked Ref. H2 is dashed beside H1 for a run with a reference " +
        "input; the curve fit's response of the measurement picked last is dashed in the text's colour. A dot marks " +
        "each decade of frequency, labelled on the measurement picked last. Range: Fitted to the curves; Holding the " +
        "unit circle, as the Loop plot panel's All points; or ±2, ±5 and ±20 on the shorter side. The unit circle and " +
        "the critical point follow Loop margins: −1, or +1 when it is Unstable at 0°. Colour by frequency draws every " +
        "curve in the colours of its frequencies on a logarithmic scale, through the map chosen, with the scale beside " +
        "the plot. The pointer moves the frequency cursor of the page to the nearest point of the measurement picked " +
        "last; the line under the plot reads it. Nothing is saved from here.",
    button: el("nyquist-open"),
    ranges: ["curves", "circle", "2", "5", "20"],
    curves: () => nyquistCurves(),
    unit: () => ({base: nyquistUnit(), si: false}),
    labels: unit => ["Re, " + unit, "Im, " + unit],
    critical: () => (el("margins").value === "0" ? {x: 1, label: "+1"} : {x: -1, label: "−1"}),
    cursor: () => cursor,
    hover: n => {
        if (!result || n === cursor) return;
        moveCursor(n);
    },
    leave: () => moveCursor(null),
    readout: (n, q) => nyquistReadout(n, q),
    empty: () => (result ? "No point with both gain and phase" :
        FraHistory.list().length ? "No measurement shown: pick one in the list" : "No measurement yet"),
});
let nyquistReach = 1;  // the largest real or imaginary part of the main curve as last drawn, for the readout's digits
let impulseUnit = null;  // the unit of the impulse's y axis as last drawn: a new one drops its y view
let polarAxes = null;    // the loop plot's kind and ratio as last drawn: a new one drops its view

// What the page writes, written only when it changes: every write of a text, a class, a title or a state makes the
// browser work out the page's style and layout again, which on a slow processor is much of what a status message costs
// (notes/framework/performance_review.md, The pages on weak computers). put sets a property; putHtml and putText set
// the content of an element that holds markup at times (the message line, the readouts), keeping the markup last
// written (htmlShown), since the browser's own serialisation of it need not be the same string.
function put(e, key, value) {
    if (e[key] !== value) e[key] = value;
}
const htmlShown = new WeakMap();
function putHtml(e, html) {
    if (htmlShown.get(e) === html) return false;
    e.innerHTML = html;
    htmlShown.set(e, html);
    return true;
}
function putText(e, text) {
    if (!htmlShown.has(e) && e.textContent === text) return false;
    e.textContent = text;
    htmlShown.delete(e);
    return true;
}

// Physical units (interfaces.md, Section 22.6; units.js). The page shows full-scale units until the user picks volts or
// sound pressure in its Units list. The gateway has already divided an FRA result by the inputs' equalisers (Section
// 22.2), so the page applies only the calibration's factors: the gain of the plan's Eq. (82) on the magnitude and the
// impulse response, and the offsets of Eqs. (76) and (79) on the stimulus level field. The phase, the group delay,
// the coherence and the distortion in dBc are ratios of like quantities and stay as measured. Every plot here
// ranges its axes from the values it shows, so no axis range kept in full scale needs converting; the level field's
// limits are converted with its value (levelFields below). Distortion against level is on the Sweeps page.
const lowestOutput = mask => 31 - Math.clz32(mask & -mask);

// The outputs a result's stimulus played on. A result that carries its mask gives it; an FRA result carries only the
// mask's lowest output, its reference channel (interfaces.md, Section 8.5), so the shared setting stands in for the
// mask while its lowest output is that one, which holds unless the tick boxes were changed after the run.
function runOutputs(data, output) {
    if (data.outputs !== undefined) return data.outputs >>> 0;
    if (output === null) return 0;
    const shared = deviceState?.fra_out?.outputs;
    return shared && lowestOutput(shared) === output ? shared >>> 0 : (1 << output) >>> 0;
}

// The gain's scale for an FRA result, a gated result or an impulse (fra_math.js, fraGainScale), with
// the output it used. An external trigger on one input records the response's waveform itself, with no stimulus
// behind it (interfaces.md, Section 13), so that converts by the input's factor alone.
function gainScale(data) {
    if (!data) return {...fraGainScale("fs", {}, CalUnits.factor), output: null};
    const reference = data.reference ?? -1;
    const waveform = data.excitation === 6 && reference < 0;
    const output = waveform ? null : data.outputs !== undefined ? lowestOutput(data.outputs) : data.output;
    const scale = fraGainScale(CalUnits.system(), {response: data.response, reference, output,
        outputs: runOutputs(data, output), normalized: data.normalized === true}, CalUnits.factor);
    return {...scale, output};
}

// What the result bar shows of the gain's unit: its name only, nothing under full scale, where the page reads as
// before, nor for a gain normalized at 1 kHz, which stays relative. The breakdown goes behind its icon (unitsNote;
// interfaces.md, Section 9.3). The waveform an external trigger caught on one input is in V or Pa, not a ratio.
function gainNote(scale) {
    if (CalUnits.system() === "fs" || (!scale.physical && !scale.missing.length)) return "";
    return (scale.unit.includes("/") ? " · gain in " : " · waveform in ") + scale.unit;
}

// The breakdown of the gain's unit for the result bar's bubble, plain text, "" where there is none (the icon then
// hides): which factor over which, the dB added and the calibration; or what the calibration lacks.
function unitsNote(scale, data) {
    if (CalUnits.system() === "fs" || !data) return "";
    if (!scale.physical && !scale.missing.length)
        return "Normalized at 1 kHz: the factors cancel and the gain stays relative.";
    if (scale.missing.length) return "In full scale: " + scale.missing.join(", ") + ". K is a channel's " +
        "calibration factor in V/FS" + (CalUnits.system() === "spl" ? ", L_FS an input's level in dB SPL for a " +
        "full-scale sine" : "") + ", set on the Calibration page.";
    const per = scale.unit.split("/")[0] + "/FS";
    const reference = data.reference ?? -1;
    const parts = scale.output === null && reference < 0 ? "" : " over " + (reference >= 0 ?
        "input " + (reference + 1) : "output " + (scale.output + 1)) + ", " + scale.den.toPrecision(4) +
        " V/FS (its K)";
    let note = "Input " + (data.response + 1) + ", " + scale.num.toPrecision(4) + " " + per +
        (per.startsWith("Pa") ? " (from its L_FS)" : " (its K)") + parts + ": " + (scale.db >= 0 ? "+" : "") +
        scale.db.toFixed(2) + " dB on the " + (parts ? "gain in FS/FS" : "waveform in FS") + ". Calibration " +
        (CalUnits.calibration()?.name || "(unsaved)") + ".";
    if (scale.differing.length) {
        const names = scale.differing.map(c => c + 1);
        note += " The stimulus also played on output" + (names.length > 1 ? "s " + names.slice(0, -1).join(", ") +
            " and " + names.at(-1) : " " + names[0]) + ", whose K differs; the gain uses output " + (scale.output + 1) +
            "'s.";
    }
    return note;
}

function showUnitsNote(text) {
    const pop = el("units-note");
    if (!text && typeof pop.matches === "function" && pop.matches(":popover-open")) pop.hidePopover();
    put(pop, "textContent", text);
    put(el("units-note-i"), "hidden", !text);
}

// A level in dBFS at an output, as the units chosen give it at the connector, for the result bar: "" where it stays in
// dBFS. A tone's peak in dBFS converts to the rms level of that sine (Eq. 76), so noise stimuli are not converted.
function outputLevelText(levelDbfs, output) {
    if (!Number.isFinite(levelDbfs) || output === null || output === undefined) return "";
    const o = levelAxisOffsets(CalUnits.system(), output, null, CalUnits.offset).output;
    return o.unit === "dBFS" ? "" : " (" + (levelDbfs + o.db).toFixed(2) + " " + o.unit + ")";
}

// The stimulus level fields: the tone's peak in dBFS, which is what the page sends, or under volts the sine's rms
// level in dBV or dBu at the connector of the first output ticked, L = L_dBFS + offset (Eq. 76; CalUnits.dbfsFromLevel
// is the inverse). Each field keeps its level in dBFS; a new unit or a new first output re-expresses that level, so a
// change of units never changes what is played. The fields' limits, kept in dBFS in the page, move with the values,
// rounded outwards to the 0.01 dB shown, and what is sent is held inside the dBFS limits. The stimulus of the impulse
// method stays in dBFS for the noise and MLS stimuli set by their peak, which is not that of a sine; set by their rms
// (re a full-scale sine's, AES17) they convert as a sine does, since a sine's rms level is its peak level. The
// external trigger's level stays in FS: it is a threshold on the trigger input's samples.
// A field's bound in dBFS: a limit the field has no attribute for is no limit, not 0 (Number("") is 0, which held
// every level at 0 dBFS once the field lost its minimum; plan Section 86.15).
const bound = (text, none) => (text === "" || text === null || text === undefined || !Number.isFinite(Number(text)) ?
    none : Number(text));
const levelFields = [
    {name: "level", fsText: "Stimulus peak", text: "Stimulus level"},
].map(field => {
    const input = el(field.name);
    const f = {...field, input, label: document.querySelector(`label[for="fra-${field.name}"]`), offset: 0,
               unit: "dBFS", fsShown: field.fsText, dbfs: Number(input.value), min: bound(input.min, -Infinity),
               max: bound(input.max, Infinity),
               step: input.getAttribute("step")};
    input.addEventListener("input", () => {
        const v = Number(input.value);
        if (input.value !== "" && Number.isFinite(v)) f.dbfs = v - f.offset;
    });
    return f;
});

function syncLevelFields() {
    const mask = outputMask() || (deviceState?.fra_out?.outputs >>> 0) || 0;
    const output = mask ? lowestOutput(mask) : null;
    const sine = !impulseMode() || ["0", "1"].includes(el("excitation").value);
    const rms = levelAsRms();
    const converted = levelAxisOffsets(CalUnits.system(), output, null, CalUnits.offset).output;
    for (const f of levelFields) {
        const o = f.name !== "level" || sine || rms ? converted : {db: 0, unit: "dBFS"};
        const fsText = rms ? "Stimulus RMS" : f.fsText;
        if (o.db === f.offset && o.unit === f.unit && f.fsShown === fsText) continue;
        f.fsShown = fsText;  // the label's words in dBFS: the peak, or the rms
        f.offset = o.db;
        f.unit = o.unit;
        const fs = o.unit === "dBFS";
        const shown = Number.isFinite(f.dbfs) ? Math.round(100 * (f.dbfs + o.db)) / 100 : null;
        // back in dBFS the field's own step returns, unless a level set in volts lies between its steps
        // (the steps count from the minimum, or from 0 without one, as the browser counts them)
        const onGrid = f.step === "any" || shown === null ||
            Number.isInteger(Math.round(1e6 * (shown - (Number.isFinite(f.min) ? f.min : 0)) / Number(f.step)) / 1e6);
        if (f.label) f.label.textContent = (fs ? fsText : f.text) + " (" + o.unit + ")";  // the Units bubble says what
        f.input.min = !Number.isFinite(f.min) ? "" : fs ? f.min : Math.floor(100 * (f.min + o.db)) / 100;
        f.input.max = !Number.isFinite(f.max) ? "" : fs ? f.max : Math.ceil(100 * (f.max + o.db)) / 100;
        f.input.step = fs && onGrid ? f.step : "any";
        if (shown !== null) f.input.value = String(shown);
    }
    autoUi.syncUnits();  // the automatic level's target in the units of the input held (Section 173.2)
}

// A level field's value in dBFS, as sent (interfaces.md, Section 13): the level kept in dBFS while the field
// still shows it, rounded to 0.01 dB, so that a level re-expressed in other units and not edited is sent exactly as it
// was set; else the value shown less the offset.
function levelDbfs(name) {
    const f = levelFields.find(field => field.name === name);
    const v = Number(f.input.value);
    const dbfs = Number.isFinite(f.dbfs) && Math.abs(v - (f.dbfs + f.offset)) < 0.006 ? f.dbfs : v - f.offset;
    return Math.min(f.max, Math.max(f.min, dbfs));
}

// The active inputs of a stream of count channels, from 0 (framework_plan.md, Section 145.12), and a channel in use
// that they leave out, -1 for none (Section 145.13).
function activeOf(count, inUse) {
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(count)
                                                      : Array.from({length: count}, (_, i) => i + 1)).map(c => c - 1);
    const u = Number(inUse);
    return {act, extra: inUse !== null && inUse !== "" && Number.isInteger(u) && u >= 0 && u < count &&
        !act.includes(u) ? u : -1};
}
// A list of the active inputs, values from 0, the channel in use kept and marked "(not active)"; built again only when
// what it offers changes.
function channelOptions(input, count, defaultValue, inUse) {
    const {act, extra} = activeOf(count, inUse);
    const key = `${count}|${act.join(",")}|${extra}`;
    if (input.dataset && input.dataset.chans === key) return;
    if (input.dataset) input.dataset.chans = key;
    const selected = input.value !== "" ? Number(input.value) : defaultValue;
    const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
    input.replaceChildren(...all.map(i => new Option(String(i + 1) + (i === extra ? " (not active)" : ""), String(i))));
    if (all.length) input.value = String(all.includes(selected) ? selected : all[0]);
}

// The stimulus outputs: a tick box per output channel, set from the gateway's shared setting (state.fra_out.outputs),
// which the generator page's wiring of the FRA stimulus also sets (interfaces.md, Section 8.5).
function outputBoxes(count) {
    const box = el("output");
    if (box.childElementCount !== count) {
        box.replaceChildren();
        for (let j = 0; j < count; j++) {
            const lab = document.createElement("label");
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.value = String(j);
            cb.addEventListener("change", () => {
                // every box may be unticked: no output, the external mode (framework_plan.md, Section 176.8)
                const mask = outputMask();
                if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: "fra_outputs", mask}));
            });
            lab.append(cb, " " + (j + 1) + " ");
            box.append(lab);
        }
    }
    const shared = deviceState?.fra_out?.outputs ?? 1;
    for (const cb of box.querySelectorAll("input")) {
        if (document.activeElement !== cb) put(cb, "checked", (shared >> Number(cb.value) & 1) === 1);
        put(cb, "disabled", measuring() || pending);
    }
}

function outputMask() {
    let mask = 0;
    for (const cb of el("output").querySelectorAll("input")) if (cb.checked) mask |= 1 << Number(cb.value);
    return mask >>> 0;
}

// Other signals on a driven output: allowed, and said, since the response then contains them. The gateway lists them
// whatever the FRA's phase (fra_out.shared), so the note is worded by whether the measurement plays (fra_out.playing):
// "Output 1 also plays the tone generator: the response contains it." while it plays, "...: a run's response would
// contain it." before; outputs that carry the same signals share one clause ("Outputs 1 and 2 also play Source 5").
// The signals go by the Generator page's names for its rows (ui_audit.md, GEN-23): the gateway's "tone 1" is "the tone
// generator", "tone 2" to "tone 4" are "Tone 2" to "Tone 4", "source n" is "Source n", and a pass-through row "input n".
function showShared() {
    const fo = deviceState?.fra_out;
    const entries = Object.entries(fo?.shared ?? {});
    const note = el("shared"), text = el("shared-text");
    // the line takes no room while there is nothing to say (the user's exception to reserved lines: a rare message)
    const none = externalMode() || noOutput() || entries.length === 0;
    put(note, "hidden", none);
    if (none) {
        setText(text, "");
        put(note, "title", "");
        return;
    }
    // the rows by the generator's names for them, the pass-through rows as their inputs, not the gateway's slot names
    const inputs = deviceState?.generator?.inputs ?? [];
    const named = n => {
        const m = /^(source|tone) (\d+)$/.exec(n);
        if (!m) return n;
        const k = Number(m[2]);
        if (m[1] === "tone") return k === 1 ? "the tone generator" : `Tone ${k}`;
        const c = inputs.indexOf(`source${k - 1}`);
        return c >= 0 ? `input ${c + 1}` : `Source ${k}`;
    };
    const groups = [];
    for (const [out, names] of entries) {
        const nn = names.map(named);
        const g = groups.find(x => x.names.join("\n") === nn.join("\n"));
        if (g) g.outs.push(out);
        else groups.push({names: nn, outs: [out]});
    }
    const list = xs => xs.length === 1 ? xs[0] : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1];
    const clauses = groups.map((g, i) => (i ? "o" : "O") + "utput" + (g.outs.length > 1 ? "s " : " ") + list(g.outs) +
        (g.outs.length > 1 ? " also play " : " also plays ") + list(g.names));
    const it = new Set(entries.flatMap(([, names]) => names)).size > 1 ? "them" : "it";
    setText(text, clauses.join("; ") +
        (fo.playing ? `: the response contains ${it}.` : `: a run's response would contain ${it}.`));
    put(note, "title", text.textContent + " Generator page");
}

// The setup, its buttons and lines from the state, the run's status and the fields chosen; every value written only
// when it changes. Nothing is written while the tab is hidden (hiddenNow).
let rowsShown = null;  // the inputs the setup's rows were last shown for (their key)
function hiddenNow() { return document.hidden === true; }
document.addEventListener("visibilitychange", () => {
    if (!hiddenNow()) { showState(); displayResult(); }
});

// The time of `periods` periods of the periodic excitation as set, plus `lead` lead-in periods (a run plays one), at
// the input's rate: 2^order frames a period, 2^order - 1 for the MLS (code 4; interfaces.md, Section 13). Null while
// the rate or the order is not known.
function periodicRunSeconds(periods = Number(el("repeats").value), lead = 1) {
    const rate = deviceState?.input?.rate, order = Number(el("order").value);
    if (!(rate > 0) || !(order >= 4 && order <= 20) || !(periods >= 0)) return null;  // the field's range
    const n = 2 ** order - (Number(el("excitation").value) === 4 ? 1 : 0);
    return (periods + lead) * n / rate;
}

// The dwell on the result line: one value where every step dwelt the same, the range where the steps dwelt by their
// own frequencies, dwell_ms the shortest and dwell_max_ms the longest (framework_plan.md, Section 90). A result without
// dwell_max_ms (stored before) gives its one value.
function dwellText(data) {
    const lo = Math.round(data.dwell_ms), hi = Math.round(data.dwell_max_ms ?? data.dwell_ms);
    return hi > lo ? `${lo}–${hi} ms/point` : `${lo} ms/point`;
}

function durationText(s) {
    if (s >= 3600) return (s / 3600).toFixed(1) + " h";
    if (s >= 59.95) { const r = Math.round(s); return Math.floor(r / 60) + " min " + (r % 60) + " s"; }
    return s.toFixed(1) + " s";
}

function showRunLength() {
    const s = periodicMode() ? periodicRunSeconds() : null;
    put(el("repeats"), "title", s === null ? "" : `The run as set lasts about ${durationText(s)} (one lead-in period ` +
        `and the periods averaged)`);
}

function showState() {
    if (hiddenNow()) return;
    const ins = deviceState?.input;
    const outs = deviceState?.output;
    const external = externalMode();
    const free = freeMode();  // no output ticked: the Stepped sine runs free (Section 176.9)
    // a run that plays nothing needs no output stream
    const available = Boolean(deviceState?.fra_available && ins?.state === "running" &&
                              (external || free || outs?.state === "running"));
    const paired = mode.value === "pair";
    const active = measuring();
    const swept = impulseMode();
    const periodic = !external && Number(el("excitation").value) >= 2;
    // the MLS from order 5: its order 4 has 15 samples, fewer than the gate's 16 (fra_impulse_review.md, finding 5)
    el("order").min = Number(el("excitation").value) === 4 ? "5" : "4";
    const fs = deviceState?.fra_settings || {};
    channelOptions(el("response"), ins?.channels ?? 0, 0, fs.response);
    channelOptions(el("reference"), ins?.channels ?? 0, 0, fs.reference);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));
    showShared();
    showRunLength();  // the rate or the method may have changed
    // the setup's rows follow the inputs, the method and the stimulus: set again only when one of these changes, not at
    // every state and status of the gateway
    const rows = `${paired}|${swept}|${periodic}|${external}|${free}`;
    if (rows !== rowsShown) {
        rowsShown = rows;
        for (const item of document.querySelectorAll("[data-fra-pair]")) put(item, "hidden", !paired);
        for (const item of document.querySelectorAll(
            "[data-fra-step], [data-fra-impulse], [data-fra-generated], [data-fra-free], [data-fra-played]")) {
            const hidden = (item.hasAttribute("data-fra-step") && swept) ||
                (item.hasAttribute("data-fra-impulse") && !swept) ||
                (item.hasAttribute("data-fra-sweep") && (periodic || external)) ||
                (item.hasAttribute("data-fra-periodic") && !periodic) ||
                (item.hasAttribute("data-fra-aperiodic") && periodic) ||
                (item.hasAttribute("data-fra-external") && !external) ||
                (item.hasAttribute("data-fra-generated") && external) ||
                (item.hasAttribute("data-fra-single") && paired) ||
                // with no output ticked, the fields that act on a stimulus of the program's own go, the free
                // run's Delay and line come (Section 176.8)
                (item.hasAttribute("data-fra-played") && free) ||
                (item.hasAttribute("data-fra-free") && !free);
            put(item, "hidden", hidden);
            if (item.matches("input, select")) put(item, "disabled", hidden);
        }
    }
    const incompatible = available && !external && !free && ins.rate !== outs.rate;
    const insufficient = paired && (ins?.channels ?? 0) < 2;
    // with no output ticked: the free run needs a reference input, and only the External trigger among the impulse
    // response's stimuli plays nothing (the engine's and the gateway's refusals in their words)
    const unpaired = free && !paired;
    const silent = noOutput() && swept && !external;
    put(el("settings"), "disabled", !available || active || pending);
    refineUi.disable(!available || active || pending);
    autoUi.disable(!available || active || pending);
    autoUi.applies(!swept);  // the stepped sine's alone: the other methods' level field shows its value
    autoUi.allowHolds(paired ? ["response", "reference"] : ["response"]);
    put(start, "disabled", !available || active || pending || incompatible || insufficient || unpaired || silent);
    put(cancel, "disabled", !available || !active || pending);
    // Align delay plays its burst as Run would play the stimulus (Section 89); x forgets a delay kept
    put(alignRun, "disabled", !available || active || pending || incompatible || external || free);
    put(alignForget, "disabled", !alignment?.have || active || pending);
    // a free run has no end: its bar runs without a value while it averages (an indeterminate progress bar)
    if (status.kind === "external" && !status.total && active) progress.removeAttribute("value");
    else {
        put(progress, "max", status.total || 1);
        // after a bar without a value the browser reads 0, which put() would not write again
        if (!progress.hasAttribute("value")) progress.value = status.done;
        else put(progress, "value", status.done);
    }
    // The header's status line gives the gateway's warnings and errors as on every page (breaks in the input among
    // them), after "measuring" while this page's run aligns, measures or analyzes (header.js); the setup panel says
    // what the FRA has, or what it lacks (usability review 2.7). Before the first state it says it is connecting.
    globalThis.ScmHeader?.connection(socket, deviceState, active ? "measuring" : "");
    const devices = el("devices");
    let devicesText;
    if (available) {
        const inputMode = ins.processing.mode === "exclusive" ? "exclusive" :
            ins.processing.raw_active ? "shared raw" : "shared processed";
        // the devices, with their rate while they share one; the mismatch is on the warning line above Run (FRA-8)
        devicesText = (external || free ? "" : outs.device + " → ") + ins.device + " (" + inputMode + ")" +
            (incompatible ? "" : `, ${ins.rate} Hz`);
        put(devices, "className", "small");
    } else {
        const inRun = ins?.state === "running", outRun = external || free || outs?.state === "running";
        const missing = deviceState?.engine && !deviceState.fra_available ? "This engine offers no FRA." :
            !inRun && !outRun ? "No input and no output stream running: open both from Scope and spectrum." :
            !inRun ? "No input stream running: open it from Scope and spectrum." :
            "No output stream running: open it from Scope and spectrum.";
        // a lost connection is said once, by the header's status line (interfaces.md, Section 8.3; FRA-18)
        devicesText = socket?.readyState !== WebSocket.OPEN ? "" : missing;
        put(devices, "className", "small status-error");
    }
    put(devices, "textContent", devicesText);
    put(devices, "title", devicesText);
    // The reasons Run is disabled, on one reserved line above it (ui_audit.md, FRA-10, FRA-8): too few capture channels
    // for two inputs, in the error colour, and the rates' mismatch, in the caution colour, which the device line no
    // longer carries. Written only when it changes.
    const warn = el("reference-warn");
    const reasons = [insufficient ? "Two capture channels are required." : "",
                     incompatible ? `Rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz.` : "",
                     unpaired ? "No output ticked: choose a reference input." : "",
                     silent ? "No output is ticked: use the Stepped sine or External trigger." : ""];
    const warnText = reasons.filter(Boolean).join(" ");
    put(warn, "textContent", warnText);
    put(warn, "title", warnText);
    put(warn, "hidden", !warnText);  // no room while Run has no reason to be disabled (a rare message)
    put(warn, "className", "small " + (insufficient || unpaired || silent ? "status-error" : "status-warning"));
    // what the reference is: in the setup title's information bubble, written only when its text changes, so that a
    // pinned bubble keeps a selection in it (FRA-19); a missing channel stays in view
    put(el("reference-help-i"), "hidden", insufficient);
    const helpText = insufficient ? "" :
        external ? "The run waits up to the Trigger timeout (s) for the " +
            (paired ? "Reference input" : "Response input") + " to reach the Trigger level (FS): a positive level " +
            "triggers on a rising crossing, a negative level on a falling one. It records from 0.1 s before that " +
            "sample, time zero, to the Decay tail (s) after it." :
        free ? "The Reference input is the signal that excites the device, such as a shaker's drive or a force; gain " +
            "and phase are the Response input's relative to it, averaged per FFT bin over segments of the Minimum " +
            "dwell." :
        paired ? "Route the stimulus to the Reference input and the device's output to the Response input: gain and " +
            "phase are the Response input's relative to the Reference input's." :
            swept ? "The stimulus's samples as rendered for the output are the reference, placed on the input's time " +
                "line by the streams' time stamps, which sets time zero." :
            el("normalize").checked ? "Normalize at 1 kHz divides the gain at every point by the gain measured at " +
                "1 kHz, which so reads 0 dB; the phase stays as measured." :
                "Gain is the response over the stimulus as played, in the ratio Units sets (FS/FS under Full scale: " +
                "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's " +
                "delay removed: the delay kept (Align delay), or else one found from a 0.35 s noise burst before " +
                "the steps.";
    if (el("reference-help").textContent !== helpText) el("reference-help").textContent = helpText;
    syncLevelFields();  // after the outputs and the method: the fields' unit depends on both
    fieldCheck();  // a new list of inputs can settle a field problem said before
}

// The fields Run checks itself before it sends (the browser checks each field's bounds), with the problem's kind, or
// null. A problem said on the message line goes once the fields no longer give it (ui_audit.md, FRA-19).
function fieldProblem() {
    const get = name => Number(el(name).value);
    const ref = mode.value === "pair" ? get("reference") : -1;
    if (ref === get("response")) return {key: "inputs", text: "Choose different reference and response inputs."};
    // the engine's bounds that a field's min cannot say, checked only for the fields the method uses and said in the
    // engine's own words (engine/src/fra_run.cpp: fra_start, prepare_steps, prepare_sweep, fra_start_external): a Start,
    // a Minimum dwell, a Sweep, a Trigger timeout and a Decay tail above 0, and a trigger level from 1e-5 FS to under 1
    // in size (ui_audit.md, FRA-23)
    if (!(get("low") > 0)) return {key: "low", text: "Start: above 0 Hz."};
    if (get("low") >= get("high")) return {key: "range", text: "Stop frequency must be above start frequency."};
    if (method.value === "stepped" && !(get("dwell") > 0)) return {key: "dwell", text: "Minimum dwell: above 0 ms."};
    // the free run's delay and the External trigger's hits and window (framework_plan.md, Section 176.9), in the
    // engine's words (fra_start_free, start_hits)
    if (freeMode() && !(get("x-delay") >= 0))
        return {key: "x-delay", text: "Delay: from 0 to below a segment's length."};
    if (externalMode()) {
        const hits = get("hits");
        if (!(Number.isInteger(hits) && hits >= 1 && hits <= 65535))
            return {key: "hits", text: "Hits averaged: a whole number from 1 to 65535."};
        if (hits >= 2 && mode.value !== "pair")
            return {key: "hits-reference", text: "Averaging hits needs a reference input."};
        if (hits >= 2 && !(get("tau-w") >= 0)) return {key: "tau-w", text: "Window time constant: 0 s or more."};
    }
    if (impulseMode() && !periodicMode()) {
        if (externalMode()) {
            if (!(get("timeout") > 0)) return {key: "timeout", text: "Trigger timeout: above 0 s."};
            const size = Math.abs(get("trigger"));
            if (!(size >= 1e-5 && size < 1)) return {key: "trigger", text: "Trigger level: 1e-5 to 1 FS."};
        } else if (!(get("sweep") > 0)) return {key: "sweep", text: "Sweep: above 0 s."};
        if (!(get("tail") > 0)) return {key: "tail", text: "Decay tail: above 0 s."};
    }
    return null;
}

let fieldError = null;  // the field problem on the message line, as fieldProblem gave it
function fieldCheck() {
    if (!fieldError) return;
    const p = fieldProblem();
    if (message.textContent !== fieldError.text) fieldError = null;  // the line says something else now
    else if (!p || p.key !== fieldError.key) {
        putText(message, "");
        put(message, "title", "");
        put(message, "className", "small");
        fieldError = null;
    }
}

function showStatus(next) {
    if (next.run < status.run) return;
    const phaseChanged = next.run !== status.run || next.phase !== status.phase;
    status = next;
    // a run the Impedance page started: its steps and its result are that page's; this page says only that the engine
    // is busy with it, and its Run stays disabled meanwhile (showState; ui_audit.md, ACT-1)
    if (next.origin === "impedance") {
        const busy = ["aligning", "measuring", "analyzing"].includes(next.phase);
        message.textContent = busy ? `The Impedance page is measuring (run ${next.run}); its result is on that page.` : "";
        message.className = "small";
        message.title = message.textContent;
        showState();
        return;
    }
    const missing = result?.run === next.run ? result.rows[1].reduce((n, value) => n + (value === null ? 1 : 0), 0) : 0;
    // the step counts of a stepped run in fixed-width boxes (interfaces.md, Section 9), keyed on the phase and the
    // method, not on the engine's words; the impulse methods count phases, not steps, and their messages stay text.
    // The method cannot change during a run: the settings are disabled while it measures.
    // At the end of a run the engine's "Measurement complete." repeats the result bar and is not shown (interfaces.md,
    // Section 8.3; ui_audit.md, FRA-3); the points with too little signal stay, in the caution colour.
    // The message line is written whether or not the tab shows: it holds the run's last words, which nothing else keeps,
    // and costs one write when they change.
    // an alignment's end, "Delay aligned.", says what was done: no result bar repeats it (Section 89)
    const said = next.phase === "complete" && next.kind !== "align" ? "" : next.message || "";
    let tip = "";  // the line's title where it says more than the line (else the line's own text)
    // an external run (interfaces.md, Section 13.14): running free, the segments averaged so far, Cancel ending it
    // with the average; per hit, the hits averaged of those asked for, and the hit waited for
    if (next.kind === "external" && (next.phase === "measuring" || next.phase === "aligning") &&
        (next.total > 0 || next.phase === "measuring")) {
        putHtml(message, next.total > 0
            ? (next.phase === "aligning" ? "Waiting for hit " + fnum(next.done + 1, 5, 0, false) + " of " +
               fnum(next.total, 5, 0, false) + "." : "Recording hit " + fnum(next.done + 1, 5, 0, false) + " of " +
               fnum(next.total, 5, 0, false) + ".")
            : "Averaged " + fnum(next.done, 7, 0, false) + " segments; Cancel ends the run with the average.");
    } else if (next.phase === "measuring" && !impulseMode()) {
        putHtml(message, "Measured " + fnum(next.done, 4, 0, false) + " of " + fnum(next.total, 4, 0, false) + " steps.");
        // the 1 kHz reference of a normalized run is a step more than the points asked for: said on hover, in the
        // line's title (ui_audit.md, ACT-3; the user's choice), so that the line stays short
        if (el("normalize").checked && next.total === Number(el("points").value) + 1)
            tip = `Measured ${next.done} of ${next.total} steps: the points asked for and the 1 kHz reference.`;
    } else if (next.phase === "measuring" && periodicMode() && next.total > 1) {  // the periods averaged, then the analysis
        const left = periodicRunSeconds(next.total - 1 - next.done, 0);  // the periods still to play
        putHtml(message, "Averaged " + fnum(next.done, 5, 0, false) + " of " + fnum(next.total - 1, 5, 0, false) +
            " periods" + (left > 0 ? ", about " + durationText(left) + " left." : "."));
    }
    else {
        // a run cut short keeps what it measured (the user's choice; interfaces.md, Section 13.2)
        // an external run says itself what it keeps
        const kept = result?.partial && !result.external && result.run === next.run &&
            (next.phase === "cancelled" || next.phase === "failed")
            ? (result.method === "impulse" ? (result.periods === 1 ? "The period measured is kept." :
                   "The average of the " + result.periods + " periods measured is kept.") :
               result.rows[0].length === 1 ? "The point measured is kept." :
               "The " + result.rows[0].length + " points measured are kept.") : "";
        putText(message, [said, kept, missing ? missing + " points had insufficient signal." : ""]
            .filter(Boolean).join(" "));
    }
    put(message, "className", "small" + (next.phase === "failed" ? " status-error" :
        missing && !said ? " status-warning" : ""));
    put(message, "title", tip || message.textContent);
    showState();
    // the result bar says "measuring" or "incomplete" for a partial result of this run
    if (phaseChanged && result?.partial && result.run === next.run) displayResult();
}

// The delay kept (fra_align; framework_plan.md, Section 89) on its line: in ms and frames, its quality and when it was
// taken; the line's title adds where and how.
function showAlign() {
    const a = alignment;
    let text = "No delay kept: the next stepped run aligns first.", tip = text;
    if (a?.have) {
        const at = new Date(a.at * 1000).toLocaleTimeString();
        text = "Delay kept: " + (Number.isFinite(a.ms) ? a.ms.toFixed(3) + " ms (" + a.frames.toFixed(2) + " frames)" :
            a.frames.toFixed(2) + " frames") + ", quality " + a.quality.toFixed(3) + ", " + at;
        tip = text + ": from " + (a.by === "run" ? "a run's own " + a.seconds + " s burst" :
            "Align delay, " + a.seconds + " s") + ", output " + (a.output + 1) + " to input " + (a.response + 1) +
            (a.filtered ? " (filtered)" : "") + "; kept until either stream reopens.";
    }
    put(el("align-text"), "textContent", text);
    put(el("align-text"), "title", tip);
}

function showResult(data) {
    // a run the Impedance page started is that page's: the FRA page keeps its own result (ui_audit.md, ACT-1)
    if (data.origin === "impedance") return;
    if (data.method === "impulse") gatedResult = data;
    else steppedResult = data;
    // into the measurement history (Section 30.6), whose change shows it; a deleted one, or one that came before the
    // stored history was read, is drawn as the history stands
    if (!FraHistory.add(data, lastEnginePid)) displayResult();
    if (status.run === data.run && status.phase === "complete") showStatus(status);
}

// The sweep's harmonics for the impulse shown (interfaces.md, Section 13.3), as rows laid out as the stepped result's:
// the frequencies in row 0, the THD in row 6 and the 2nd to the 5th harmonic in rows 7 to 10, then the noise floors of
// the 2nd to the 5th in rows 11 to 14 and the THD's in row 15 (plan, Eq. 172), NaN where not read; null when the
// impulse shown has none.
function harmonicsShown() {
    const h = sweepHarmonics;
    if (!h || !impulse || h.run !== impulse.run) return null;
    if (!result || result.method !== "impulse" || result.run !== h.run) return null;  // the measurement picked last's
    const rows = [h.freq_hz.map(Number)];
    const nan = () => rows[0].map(() => NaN);
    const num = v => (v === null || v === undefined ? NaN : v);
    for (let r = 1; r <= 15; ++r) rows[r] = nan();
    rows[6] = h.thd_dbc.map(num);
    if (h.thd_noise_dbc) rows[15] = h.thd_noise_dbc.map(num);
    for (const hk of h.harmonics) {
        if (hk.k < 2 || hk.k > 5) continue;
        rows[5 + hk.k] = hk.dbc.map(num);
        if (hk.noise_dbc) rows[9 + hk.k] = hk.noise_dbc.map(num);
    }
    return {rows, message: h.message || "", run: h.run};
}

// A new partial result brings a new grid. Check its order once, without retaining
// discarded measurements. On a positive increasing grid only the two neighbours
// can win. Keep each caller's original logarithm and the earlier point on a tie.
const orderedGrids = new WeakMap();
function nearestFrequency(grid, target, logTarget = false) {
    let ordered = orderedGrids.get(grid);
    if (ordered === undefined) {
        ordered = grid.every((v, i) => Number.isFinite(v) && v > 0 && (!i || v > grid[i - 1]));
        orderedGrids.set(grid, ordered);
    }
    const distance = i => Math.abs(logTarget ? Math.log10(grid[i]) - target : Math.log(grid[i] / target));
    if (!ordered || !Number.isFinite(target) || (!logTarget && target <= 0)) {
        let best = 0;
        for (let i = 1; i < grid.length; i++) if (distance(i) < distance(best)) best = i;
        return best;
    }
    let lo = 0, hi = grid.length;
    while (lo < hi) {
        const i = (lo + hi) >>> 1;
        if ((logTarget ? Math.log10(grid[i]) : grid[i]) < target) lo = i + 1;
        else hi = i;
    }
    if (!lo) return 0;
    return lo < grid.length && distance(lo) < distance(lo - 1) ? lo : lo - 1;
}

// The secondary plots fold to their heading (Coherence, SNR, Stimulus level, Distortion, Room acoustics), each
// remembered in this browser, as the main page's plots are (app.js): the minimize button's glyph and title say what a
// click does.
const FOLDABLE = ["coherence", "snr", "drive", "distortion", "room", "sti", "time"];
const foldKey = v => "scm-ui:/fra:minimized-" + v;
function setFolded(v, on, draw = true) {  // draw: false while the page loads, before the plots exist
    el(v + "-panel").classList.toggle("minimized", on);
    try { localStorage.setItem(foldKey(v), on ? "1" : "0"); } catch (_) {}
    const b = el(v + "-min");
    if (b) {
        b.textContent = on ? "\uE923" : "\uE921";  // Restore, Minimize (Segoe Fluent Icons)
        b.title = on ? "Restore" : "Minimize";
        b.setAttribute("aria-label", b.title);
    }
    if (draw) {
        if (v === "room" || v === "sti" || v === "time") requestDraw(v);
        else redraw();
    }
}
for (const v of FOLDABLE) {
    const b = el(v + "-min");
    if (b) b.addEventListener("click", () => setFolded(v, !el(v + "-panel").classList.contains("minimized")));
    let saved = null;
    try { saved = localStorage.getItem(foldKey(v)); } catch (_) {}
    if (saved === "1") setFolded(v, true, false);
}

// The plots' frequency span: an impulse result's band; a stepped result's first and last points, and while it is
// partial (the run measuring), the band the run was started with (the settings, disabled during the run), so that the
// axes do not rescale with every step (ui_audit.md, ACT-2).
function freqSpan(r, swept) {
    if (swept) return [r.low_hz, r.high_hz];
    const f = r.rows[0], a = f[0], b = f.at(-1);
    if (r.partial && status.run === r.run) {
        const lo = parseFloat(el("low").value), hi = parseFloat(el("high").value);
        if (lo > 0 && hi > lo) return [Math.min(lo, a), Math.max(hi, b)];
    }
    return [a, b];
}

// The SNR of a result in dB, one value per frequency, or null where it has none: row 10 of a stepped result, snr_db of a
// gated impulse response that had a noise impulse (framework_plan.md, Section 45).
const snrValues = data => (data ? (data.method === "impulse" ? data.snr_db : data.rows[10]) ?? null : null);
// H_r's rows, 13 and 14 (results layout version 17; framework_plan.md, Section 175.7): a stepped result with a
// reference input measured since has them; one kept from before, or one without a reference input, has not, and shows
// no H_r. The tags and H_r's dots (a line beside H1's solid one, as H2's is dashed; a design choice of the build).
const hasHr = data => !!data && data.method !== "impulse" && data.reference >= 0 && Array.isArray(data.rows) &&
    data.rows.length > 14 && Array.isArray(data.rows[13]) && data.rows[13].some(Number.isFinite);
const ESTIMATOR_TAGS = ["H1 ", "H2 ", "Hr "];
const HR_DASH = [1.5, 3];
// The automatic level's marks of a stepped result, one per point (row 12; auto_level.h's AutoLevelMark: 0 in the
// band, 1 at a ceiling, 2 turned back, 3 at the count of measurements, 4 left out), or null for a run without it
// (framework_plan.md, Section 143.7).
const autoMarks = data => (data && data.method !== "impulse" && Array.isArray(data.rows?.[12]) &&
                           data.rows[12].some(Number.isFinite) ? data.rows[12] : null);

// The measurement picked last becomes the one shown; the history's list, the panels, the result bar and the plots
// follow, written only where they change, and not while the tab is hidden (hiddenNow): the result is still taken then.
function displayResult() {
    // The result shown is the measurement picked last in the history (Section 30.6), whatever the method chosen for
    // the next run; the impulse and its gate stay with the method and the newest impulse.
    const picked = FraHistory.last();
    const data = shownResult(picked);  // as the 1k Norm switch shows it
    const swept = data ? data.method === "impulse" : impulseMode();
    if (result !== data) cursor = null;
    result = data;
    if (hiddenNow()) return;
    renderHistory();
    // the note takes no room when it does not apply (the user's exception to reserved lines: a rare message)
    put(el("filtered-note"), "hidden", !(data && (data.filtered || data.filter_corrected)));
    const dual = !!data && data.reference >= 0 && !swept;
    const harmonics = swept ? harmonicsShown() : null;
    const hasDistortion = !!data && (swept ? !!harmonics : data.rows.length >= 10 && data.rows[6].some(Number.isFinite));
    put(el("legend"), "hidden", !dual);
    put(el("coherence-panel"), "hidden", !dual);
    put(el("snr-panel"), "hidden", !(snrValues(data) ?? []).some(Number.isFinite));
    put(el("drive-panel"), "hidden", !autoMarks(data));
    put(el("distortion-panel"), "hidden", !hasDistortion);
    for (const id of ["dist-noise-key", "dist-note"]) put(el(id), "hidden", !swept);
    put(el("dist-note"), "textContent", harmonics?.message || "");
    put(el("dist-note"), "title", el("dist-note").textContent);
    put(el("gate-panel"), "hidden", !impulseMode() || !impulseSamples);
    put(el("impulse-panel"), "hidden", !impulseMode() || !impulseSamples);
    put(el("delay-panel"), "hidden", !el("show-delay").checked || !data);
    put(el("polar-panel"), "hidden", el("loop").value === "off" || !data);
    put(el("time-panel"), "hidden", !data);
    showLimits();  // the verdict of the result shown
    put(el("margins-info"), "hidden", el("margins").value === "off" || !data);
    const info = measurementText(picked, data);
    put(el("result-info"), "textContent", info);
    put(el("result-info"), "title", info);
    showUnitsNote(unitsNote(gainScale(data), data));
    requestDraw([...RESPONSE_PLOTS, "impulse", "polar", "time"]);
    showRoom();
    showSti();
}

// The measurement picked last in words (Section 30.6): the result bar's line, and with full the "Settings:" line of
// the pictures its plots export (capture.js; framework_plan.md, Section 170.10), which adds the method with its band,
// a stepped run's number of points and settle, a sweep's tail, an impulse's gate and the sample rate. A file's or a
// curve fit's own line is the same in both; with full and no measurement, "".
const rateText = rate => (rate > 0 ? +(rate / 1000).toPrecision(4) + " kHz" : "");
// a list's option as shown: the one chosen, or the one of the value given
const optionText = (id, value) => {
    const s = el(id), o = value === undefined ? s?.selectedOptions?.[0] : s?.querySelector(`option[value="${value}"]`);
    return (o?.textContent || "").trim();
};
function measurementText(picked, data, full = false) {
    if (!picked || !data) return full ? "" : "Run a measurement to display its response.";
    if (data.imported) {  // a file (Section 169): its name and format, and whether its phase is computed
        const im = data.imported;
        return `Measurement ${picked.no} · imported from ${im.name} (${im.format}): ${im.points} points, gain and ` +
            (im.min_phase ? "the minimum phase of its gain" : "phase") +
            (Array.isArray(data.snr_db) ? ", with its SNR" : "");
    }
    if (data.synthesized) {
        // a curve fit's model added to the list (fra_fit.js, addToList): its name as the list gives it, its orders (a
        // pair counted as two) and the measurement at whose frequencies it is drawn. Its result also carries
        // stored_only, so this branch comes first (ui_audit.md, FRA-22).
        const s = data.synthesized, roots = list => (list || []).reduce((n, r) => n + (r[1] === 0 ? 1 : 2), 0);
        const p = roots(s.table?.poles), z = roots(s.table?.zeros);
        return `Measurement ${picked.no} · ${FraFit.synthesizedName(data)}: a model of ${p} ` +
            `pole${p === 1 ? "" : "s"} and ${z} zero${z === 1 ? "" : "s"}, at the frequencies of #${s.from}`;
    }
    if (data.stored_only)
        return "Measurement " + picked.no + " · kept by Store before the history: gain and phase of H1 only";
    if (data.external) return externalText(data, picked.no, full);
    const swept = data.method === "impulse";
    // a result so far (interfaces.md, Section 13.2): while its run measures, or after it ended early
    const ended = data.partial && !(status.run === data.run && measuring());
    const partialNote = !data.partial ? "" :
        ended ? " · incomplete: what was measured before the run ended" : " · measuring: the result so far";
    // a stepped single-channel curve is normalized only once its 1 kHz point is measured (the user's choice)
    const pendingNorm = !swept && data.partial && !data.normalized && data.reference < 0 && el("normalize").checked;
    const normNote = data.normalized ? (phaseDivided(data) ? " · normalized at 1 kHz" :
        " · gain normalized at 1 kHz") + (data.norm_view?.kind === "interpolated" ? " (interpolated)" : "") : "";
    const input = data.reference >= 0 ?
        "Input " + (data.response + 1) + " / Input " + (data.reference + 1) + normNote :
        "Input " + (data.response + 1) + (data.normalized ? normNote : " / stimulus" +
            (!pendingNorm ? "" : ended ? ", not normalized: its 1 kHz point was not measured" :
                ", gain normalized at 1 kHz once that point is measured"));
    const external = swept && data.excitation === 6;
    const reference = data.reference >= 0 ? "recorded phase reference" :
        external ? "trigger phase reference" : "stimulus phase reference";
    const excitation = swept ? optionText("excitation", data.excitation ?? 0) : "";
    const phaseRef = data.at_peak ? "peak phase reference" : reference;
    const duration = swept ? excitation + (external ? "" : " · " + data.sweep_s.toFixed(2) + " s") + " · " +
        phaseRef : dwellText(data);
    const sine = !swept || data.excitation === 0 || data.excitation === 1;  // a level of a sine converts (Eq. 76)
    const levelStr = Number.isFinite(data.level_dbfs) ? data.level_dbfs.toFixed(2) : data.level_dbfs;
    // a periodic stimulus: its rms (re a full-scale sine's, which converts as a sine's level does) and its peak,
    // as played, and the periods averaged
    const periodic = swept && data.excitation >= 2 && data.excitation <= 5;
    const drives = autoMarks(data) ? data.rows[11].filter(Number.isFinite) : [];
    const level = drives.length ? "the automatic level, " + Math.min(...drives).toFixed(2) + " to " +
        Math.max(...drives).toFixed(2) + " dBFS" : periodic && Number.isFinite(data.rms_dbfs)
        ? data.rms_dbfs.toFixed(2) + " dBFS rms" + outputLevelText(data.rms_dbfs, data.output) + ", peak " +
          levelStr + " dBFS"
        : levelStr + " dBFS" + (sine ? outputLevelText(data.level_dbfs, data.output) : "");
    const averaged = periodic && data.periods > 0 ? " · " + data.periods + (data.periods === 1 ? " period" :
        " periods") + " averaged" : "";
    const inputs = external && data.reference < 0 ? "Input " + (data.response + 1) : input;
    const output = external ? "" : " · Output " + (data.output + 1) + " at " + level;
    const tail = partialNote + gainNote(gainScale(data));
    if (!full) return "Measurement " + picked.no + " · " + inputs + output + " · " + duration + averaged + tail;
    // the picture's line: the method with its band (a stepped run's measured frequencies, an impulse's analysis band),
    // then the inputs and the output as the result bar gives them, the timing, an impulse's gate and the rate
    const pos = (data.rows?.[0] || []).filter(f => f > 0);
    const lo = swept ? data.low_hz : Math.min(...pos), hi = swept ? data.high_hz : Math.max(...pos);
    const band = lo > 0 && hi > 0 ? shortHz(lo) + " to " + shortHz(hi) : "";
    const ms = v => (Number.isFinite(v) ? v.toFixed(2) + " ms" : "");
    const sweep = data.excitation === 0 || data.excitation === 1;
    const method = swept ? [excitation.toLowerCase(), band, external ? "" : data.sweep_s.toFixed(2) + " s",
                            sweep && data.tail_s > 0 ? "tail " + data.tail_s.toFixed(2) + " s" : ""] :
        ["stepped sine", band, pos.length + (pos.length === 1 ? " point" : " points")];
    const timing = swept ? phaseRef + averaged : [Number.isFinite(data.settle_ms) ? "settle " +
        Math.round(data.settle_ms) + " ms" : "", dwellText(data)].filter(Boolean).join(", ");
    const gate = swept && Number.isFinite(data.start_ms) && Number.isFinite(data.end_ms) ? "gate " +
        data.start_ms.toFixed(2) + " to " + ms(data.end_ms) +
        (data.taper_ms > 0 ? ", taper " + ms(data.taper_ms) : "") : "";
    return ["Measurement " + picked.no, method.filter(Boolean).join(", "), inputs + output, timing, gate,
            rateText(data.sample_rate)].filter(Boolean).join(" · ") + tail;
}

// The result bar's text for a run of the external mode (framework_plan.md, Sections 176.9 and 176.10; interfaces.md,
// Section 13.14): the inputs; running free, the segments averaged and their worth in independent ones (Eq. 578),
// their length and the delay taken out; per hit, the hits averaged of those asked and the window's time constant;
// the bins' spacing, the segments or records left out, the breaks in the input, and with `full` the band and rate.
function externalText(data, no, full) {
    const x = data.external, free = x.mode === 1;
    const ended = data.partial && !(status.run === data.run && measuring());
    const partialNote = !data.partial ? "" :
        ended ? " · incomplete: what was averaged before the run ended" : " · measuring: the result so far";
    const inputs = "Input " + (data.response + 1) + " / Input " + (data.reference + 1);
    const ms = 1000 * x.nfft / data.sample_rate;
    const count = free
        ? x.segments + (x.segments === 1 ? " segment" : " segments") + " of " + ms.toFixed(1) + " ms, worth " +
          x.equivalent.toFixed(1)
        : x.segments + " of " + x.hits + " hits, records of " + ms.toFixed(1) + " ms";
    const parts = [free ? "no output, running free" : "external trigger, hits averaged", inputs, count,
                   "bins " + x.bin_hz.toPrecision(4) + " Hz apart",
                   free && x.delay_s > 0 ? "delay " + (1000 * x.delay_s).toFixed(3) + " ms" : "",
                   !free && x.tau_w_s > 0 ? "response window " + x.tau_w_s + " s" : "",
                   x.rejected > 0 ? x.rejected + " left out" : "",
                   x.breaks > 0 ? x.breaks + (x.breaks === 1 ? " break" : " breaks") : ""];
    if (full) parts.push(shortHz(x.low_hz) + " to " + shortHz(x.high_hz), rateText(data.sample_rate));
    return ["Measurement " + no, ...parts.filter(Boolean)].join(" · ") + partialNote + gainNote(gainScale(data));
}

// ---- room acoustics (interfaces.md, Section 13.4) -------------------------------------------------------------------
function roomShown() {
    if (!roomResult || !impulse || roomResult.run !== impulse.run) return null;
    if (!result || result.method !== "impulse" || result.run !== roomResult.run) return null;  // the one picked last's
    return roomResult;
}

function roomBandLabel(b) {
    if (b.label === "broadband") return "Broadband";
    return b.label.endsWith("k") ? b.label.slice(0, -1) + " kHz" : b.label + " Hz";
}

function roomBandSelected(r) {
    if (!r || !r.bands || !r.bands.length) return null;
    const val = el("room-band").value;
    return r.bands.find(b => b.label === val) || r.bands[0];
}

function showRoom() {
    const r = impulseMode() ? roomShown() : null;
    el("room-panel").hidden = !r;
    if (!r) {
        decayUi.close();  // a pop-up of the panel goes with it
        roomCursor = null;
        el("room-cursor").textContent = "";
        el("room-cursor").title = "";
        return;
    }
    const bands = r.bands || [];
    const note = el("room-note");
    if (r.message) {
        note.textContent = r.message;
        note.className = "small msg-line status-warning";
    } else {
        note.textContent = "Analysis " + r.start_ms.toFixed(1) + " to " + r.end_ms.toFixed(1) + " ms (" +
            Math.max(0, r.end_ms - r.start_ms).toFixed(0) + " ms); decay step " + r.decay_step_ms + " ms";
        note.className = "small msg-line";
    }
    note.title = note.textContent;
    const sel = el("room-band");
    const sig = bands.map(b => b.label).join(",");
    if (sel.dataset.sig !== sig) {
        const keep = sel.value;
        sel.dataset.sig = sig;
        sel.replaceChildren(...bands.map(b => new Option(roomBandLabel(b), b.label)));
        if (bands.some(b => b.label === keep)) sel.value = keep;
        else if (bands.some(b => b.label === "1k")) sel.value = "1k";
        else if (bands.length) sel.value = bands[0].label;
        roomCursor = null;
    }
    const chosen = roomBandSelected(r);
    const fmtVal = (v, d) => (typeof v === "number" && Number.isFinite(v) ? v.toFixed(d) : "-");
    const rTip = v => (typeof v === "number" && Number.isFinite(v) ? "r = " + v.toFixed(4) : "");
    const rows = bands.map(b => {
        const tr = document.createElement("tr");
        if (chosen && b.label === chosen.label) tr.className = "selected";
        tr.addEventListener("click", () => {
            el("room-band").value = b.label;
            roomCursor = null;
            showRoom();
            decayUi.onBand();
        });
        const add = (text, cls = "", tip = "") => {
            const td = document.createElement("td");
            td.textContent = text;
            if (cls) td.className = cls;
            if (tip) td.title = tip;
            tr.append(td);
        };
        const rangeTip = b.low_hz > 0 && b.high_hz > 0 ?
            b.low_hz.toFixed(1) + " to " + b.high_hz.toFixed(1) + " Hz" : "";
        add(roomBandLabel(b), "", rangeTip);
        add(fmtVal(b.edt_s, 3), "num", rTip(b.r_edt));
        add(fmtVal(b.t20_s, 3), "num", rTip(b.r_t20));
        add(fmtVal(b.t30_s, 3), "num", rTip(b.r_t30));
        add(fmtVal(b.curvature_pct, 1), "num");
        add(fmtVal(b.c50_db, 2), "num");
        add(fmtVal(b.c80_db, 2), "num");
        add(typeof b.d50 === "number" && Number.isFinite(b.d50) ? (100 * b.d50).toFixed(1) : "-", "num");
        add(fmtVal(b.ts_ms, 1), "num");
        add(fmtVal(b.inr_db, 1), "num", typeof b.crossing_ms === "number" && Number.isFinite(b.crossing_ms) ?
            "Lundeby crossing at " + b.crossing_ms.toFixed(0) + " ms" : "");
        add(b.note || "", b.note ? "status-warning" : "", b.note || "");
        return tr;
    });
    el("room-rows").replaceChildren(...rows);
    requestDraw("room");
}

function drawRoomDecay() {
    if (!roomPlot.visible) return;
    const p = roomPlot;
    p.begin();
    const r = impulseMode() ? roomShown() : null;
    const b = roomBandSelected(r);
    const curve = b && Array.isArray(b.decay_db) ? b.decay_db : [];
    const stepMs = r && r.decay_step_ms > 0 ? r.decay_step_ms : 5;
    if (!curve.length) {
        p.frame("ms", "dB");
        p.message(r?.message || "No energy decay curve");
        el("room-cursor").textContent = "";
        el("room-cursor").title = "";
        return;
    }
    const tMax = Math.max(stepMs, (curve.length - 1) * stepMs);
    const minVal = curve.reduce((a, v) => (Number.isFinite(v) ? Math.min(a, v) : a), 0);
    const yMin = Math.min(-60, 10 * Math.floor(Math.max(-90, minVal) / 10));
    // the view (Section 9.8): the home range 0 to tMax ms and yMin to 0 dB unless zoomed
    const view = roomZoom.view({x: [0, tMax], y: [yMin, 0]});
    const [t0, t1] = view.x, [v0, v1] = view.y;
    const xpos = t => p.pw * (t - t0) / (t1 - t0);
    const ypos = v => p.ph * (v1 - v) / (v1 - v0);
    const dt = niceStep(t1 - t0, p.pw < 360 ? 5 : 9);
    for (let t = Math.ceil(t0 / dt - 1e-9) * dt; t <= t1 + dt * 1e-6; t += dt) p.gridX(xpos(t), fmt(t, dt));
    if (view.yZoomed) {
        const ticks = linearTicks(v0, v1, 5);
        for (const v of ticks.values) p.gridY(ypos(v), fmt(v, ticks.step));
    } else {
        const dy = -yMin > 80 ? 20 : 10;
        for (let v = yMin; v <= 1e-6; v += dy) p.gridY(ypos(v), fmt(v, dy));
    }
    p.clip();
    const c = p.ctx;
    if (typeof b.crossing_ms === "number" && Number.isFinite(b.crossing_ms) && b.crossing_ms > 0 && b.crossing_ms <= tMax) {
        const cx = lineAt(p.m.l + xpos(b.crossing_ms), p.dpr);
        c.save();
        c.strokeStyle = cssVar("--marker");
        c.fillStyle = cssVar("--marker");
        c.lineWidth = 1;
        c.setLineDash([4, 4]);
        c.beginPath(); c.moveTo(cx, p.m.t); c.lineTo(cx, p.m.t + p.ph); c.stroke();
        c.setLineDash([]);
        c.font = FONT;
        c.textBaseline = "top";
        const lab = "crossing";
        const w = c.measureText(lab).width;
        const right = cx + 4 + w > p.m.l + p.pw;
        c.textAlign = right ? "right" : "left";
        c.fillText(lab, right ? cx - 4 : cx + 4, p.m.t + 4);
        c.restore();
    }
    c.strokeStyle = cssVar(TRACES[0]);
    c.lineWidth = 1.5;
    c.beginPath();
    let pen = false;
    for (let i = 0; i < curve.length; ++i) {
        const v = curve[i];
        if (!Number.isFinite(v)) { pen = false; continue; }
        const x = p.m.l + xpos(i * stepMs), y = p.m.t + ypos(Math.max(yMin, Math.min(0, v)));
        if (pen) c.lineTo(x, y); else c.moveTo(x, y);
        pen = true;
    }
    c.stroke();
    if (roomCursor !== null && roomCursor >= 0 && roomCursor < curve.length) {
        const t = roomCursor * stepMs, v = curve[roomCursor];
        const x = lineAt(p.m.l + xpos(t), p.dpr);
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(x, p.m.t); c.lineTo(x, p.m.t + p.ph); c.stroke();
        el("room-cursor").innerHTML = roomBandLabel(b) + ": " + fnum(t, 5, 1, false) + " ms, " +
            fnum(Number.isFinite(v) ? v : null, 4, 2, true) + " dB";
        el("room-cursor").title = el("room-cursor").textContent;
    } else {
        el("room-cursor").textContent = "";
        el("room-cursor").title = "";
    }
    p.unclip();
    p.frame("ms", "dB");
}

// Returns whether the gate went to the gateway.
function requestGate() {
    if (!impulseSamples || socket?.readyState !== WebSocket.OPEN) return false;
    const gate = el("gate-form");
    if (!gate.reportValidity()) return false;
    const startMs = Number(el("gate-start").value), endMs = Number(el("gate-end").value);
    const peakMs = impulse.peak_frame * 1000 / impulse.sample_rate;
    // Keep offsets from the peak for the next measurement, but send signed times from frame zero
    // for this one. The phase-origin switch changes only the reported phase, never the gate edges.
    lastGate = {start: startMs - peakMs, end: endMs - peakMs, taper: Number(el("gate-taper").value),
                atPeak: el("at-peak").checked};
    socket.send(JSON.stringify({type: "fra", action: "gate", run: impulse.run, revision: ++gateRevision,
        start_ms: startMs, end_ms: endMs, taper_ms: Number(el("gate-taper").value), at_peak: el("at-peak").checked}));
    sendSettings();  // the gate, relative to the peak, kept with the form (Section 86.14)
    el("apply-gate").disabled = true;
    return true;
}

// A new impulse response is fetched while the one shown stays, with its gate panel and its gated result, until the new
// samples are here (ui_audit.md, FRA-12): the plots' column then changes once, not twice (gone, then back). The newer
// impulse being fetched is `loadingImpulse`; a gate reply for the old one is no longer taken (the revision).
let loadingImpulse = null;
async function loadImpulse(data) {
    const controller = socket;
    loadingImpulse = data;
    ++gateRevision;
    const url = "/fra/impulse/" + data.run;
    let samples;
    try {
        const response = await fetch(url);
        if (!response.ok) throw new Error("The impulse recording is unavailable.");
        samples = new Float32Array(await response.arrayBuffer());
        if (samples.length !== data.end_frame - data.first_frame) throw new Error("Incomplete impulse recording.");
    } catch (error) {
        if (controller !== socket || loadingImpulse !== data) return;
        // the new run has no impulse to show: the old one goes, with its gated result
        loadingImpulse = null;
        impulse = data;
        impulseSamples = null;
        gatedResult = undefined;
        displayResult();
        if (impulseMode()) {
            putText(message, error.message);
            message.title = error.message;
            message.className = "small status-error";
        }
        return;
    }
    if (controller !== socket || loadingImpulse !== data) return;
    loadingImpulse = null;
    impulse = data;
    impulseSamples = samples;
    decayUi.onImpulse();  // the pop-up, when open, asks for the new impulse's slices
    // the old gated result stays on show until the new gate's reply replaces it (requestGate below); on the stepped
    // method's view nothing of it shows, and the method's change asks for the new impulse's gate
    if (!impulseMode()) gatedResult = undefined;
    const msPerFrame = 1000 / data.sample_rate;
    const first = data.first_frame * msPerFrame, end = data.end_frame * msPerFrame;
    const peak = data.peak_frame * msPerFrame;
    const left = el("gate-start"), right = el("gate-end");
    left.min = right.min = first.toFixed(3);
    left.max = right.max = end.toFixed(3);
    // The gate last applied is kept across runs (usability review 5.4), relative to the impulse's peak, which moves
    // with the delay of the path; the first run of the page gets 5 ms before the peak to 50 ms after it.
    // the first gate's phase relative to the peak: with the path's delay in it (16 ms through the air at 1 kHz is
    // 5760°) the phase runs to tens of thousands of degrees and shows nothing of the device (ui_audit.md, ACT-4)
    const g = lastGate || {start: -5, end: 50, taper: null, atPeak: true};
    left.value = Math.min(Math.max(first, peak + g.start), end).toFixed(3);
    right.value = Math.max(Math.min(end, peak + g.end), Number(left.value)).toFixed(3);
    const room = (Number(right.value) - Number(left.value)) / 2;
    el("gate-taper").value = g.taper === null ? Math.min(1, room) : Math.min(g.taper, room);
    el("gate-message").textContent = "";
    el("gate-message").title = "";
    el("at-peak").checked = g.atPeak;
    fullImpulse = recallFull();
    displayResult();
    // an older run's gated result goes at once when no gate for this impulse could be asked for
    if (impulseMode() && !requestGate() && gatedResult && gatedResult.run !== data.run) {
        gatedResult = undefined;
        displayResult();
    }
}

function drawImpulse() {
    if (!impulseSamples || !impulsePlot.visible) return;
    const p = impulsePlot;
    const scale = 1000 / impulse.sample_rate;
    const min = impulse.first_frame;
    const max = impulse.end_frame;
    const applied = !gateDrag && gatedResult?.run === impulse.run ? gatedResult : null;
    const gateStart = applied?.start_ms ?? Number(el("gate-start").value);
    const gateEnd = applied?.end_ms ?? Number(el("gate-end").value);
    // the home range: the full record or the gate with 10 ms either side, held as drawn while an edge is dragged
    const held = gateDrag && impulseView;
    const homeFrom = held ? impulseView.homeFrom : fullImpulse ? min : Math.max(min, Math.floor((gateStart - 10) / scale));
    const homeTo = held ? impulseView.homeTo : fullImpulse ? max : Math.min(max, Math.ceil((gateEnd + 10) / scale));
    // The impulse response is the inverse transform of H, so its amplitude takes the gain's factor (Section 22.6;
    // Eq. 82); the triggered waveform of an external trigger on one input takes the input's factor alone. The factor
    // is positive, so the sample range scales with it and the axis is ranged in the units shown.
    const gain = gainScale(impulse), k = gain.ratio;
    let low = 0, high = 0;
    for (let i = homeFrom - min; i < homeTo - min; ++i) {
        low = Math.min(low, impulseSamples[i]);
        high = Math.max(high, impulseSamples[i]);
    }
    low *= k;
    high *= k;
    let step = niceStep(Math.max(1e-10 * k, high - low), 4);
    low = Math.floor((low - step * 0.1) / step) * step;
    high = Math.ceil((high + step * 0.1) / step) * step;
    // the view (Section 9.8): x in seconds, y in the units shown, whose change drops the y view; the frames shown may
    // then fall between samples
    if (impulseUnit !== null && impulseUnit !== gain.unit) impulseZoom.reset("y");
    impulseUnit = gain.unit;
    const rate = impulse.sample_rate;
    const view = impulseZoom.view({x: [homeFrom / rate, homeTo / rate], y: [low, high]});
    const from = view.xZoomed ? view.x[0] * rate : homeFrom, to = view.xZoomed ? view.x[1] * rate : homeTo;
    impulseView = {from, to, homeFrom, homeTo, scale, gateStart, gateEnd};
    const x = frame => p.pw * (frame - from) / (to - from);
    // the y labels, and the left margin from the widest as the canvas measures it, so that none is cut at the canvas's
    // edge (ui_audit.md, FRA-15); first, since the plot area's width follows from it
    const yLabels = [];
    if (view.yZoomed) {
        [low, high] = view.y;
        const ticks = linearTicks(low, high, 4);
        step = ticks.step;
        for (const v of ticks.values) yLabels.push([v, fmt(v, step)]);
    } else {
        for (let v = low; v <= high + step / 100; v += step) yLabels.push([v, fmt(v, step)]);
    }
    p.m.l = fraLabelMargin(p.ctx, yLabels.map(([, text]) => text));
    const y = value => p.ph * (high - value) / (high - low);  // a value in the units shown
    const ys = sample => y(k * sample);                         // a stored sample, in full scale
    // Gate coordinates stay in ms even when the visible labels switch to µs or s.
    const timeAxis = Engineering.time(Math.max(Math.abs(from), Math.abs(to)) / impulse.sample_rate);
    const displayMs = timeAxis.scale * 1000;
    const dt = niceStep((to - from) * scale, p.pw < 360 ? 5 : 9);
    p.begin();
    for (let t = Math.ceil(from * scale / dt) * dt; t <= to * scale; t += dt)
        p.gridX(x(t / scale), fmt(t / displayMs, dt / displayMs));
    for (const [v, text] of yLabels) p.gridY(y(v), text);
    p.clip();
    const c = p.ctx;
    c.fillStyle = cssVar("--accent-fill");
    c.globalAlpha = 0.10;
    c.fillRect(p.m.l + x(gateStart / scale), p.m.t, x(gateEnd / scale) - x(gateStart / scale), p.ph);
    c.globalAlpha = 1;
    c.strokeStyle = cssVar("--accent-fill");
    for (const [edge, ms] of [["start", gateStart], ["end", gateEnd]]) {
        const gx = lineAt(p.m.l + x(ms / scale), p.dpr);
        c.lineWidth = gateDrag === edge ? 2 : 1;
        c.beginPath(); c.moveTo(gx, p.m.t); c.lineTo(gx, p.m.t + p.ph); c.stroke();
    }
    c.lineWidth = 1;
    c.strokeStyle = cssVar("--marker");
    // each harmonic's place of a logarithmic sweep, L ln k ahead of the linear response (interfaces.md, Section 13.3);
    // with them the peak's line is the linear response, labelled H1 as they are H2 to H5, so it starts below the labels
    const harmonics = sweepHarmonics && sweepHarmonics.run === impulse.run ? sweepHarmonics.harmonics : [];
    const labelled = harmonics.length > 0;
    c.beginPath();
    c.moveTo(p.m.l + x(impulse.peak_frame), p.m.t + (labelled ? 16 : 0));
    c.lineTo(p.m.l + x(impulse.peak_frame), p.m.t + p.ph);
    c.stroke();
    c.strokeStyle = cssVar(TRACES[0]);
    c.beginPath();
    // the samples from the one at or left of the view to the one right of it, so that the trace reaches both edges
    const first = Math.max(min, Math.floor(from)), last = Math.min(max, Math.ceil(to) + 1);
    const per = Math.max(1, Math.ceil((to - from) / p.pw));
    // each column of `per` samples drawn from one extreme to the other in the order they come, joined to the column
    // before, so that a steep stretch with a few samples per column draws as a line and not as dashes
    for (let frame = first; frame < last; frame += per) {
        const xpos = p.m.l + x(frame), stop = Math.min(frame + per, last);
        let a = impulseSamples[frame - min], b = a, ia = frame, ib = frame;
        for (let i = frame + 1; i < stop; ++i) {
            const v = impulseSamples[i - min];
            if (v < a) { a = v; ia = i; }
            if (v > b) { b = v; ib = i; }
        }
        const [early, late] = ia <= ib ? [a, b] : [b, a];
        if (frame === first) c.moveTo(xpos, p.m.t + ys(early));
        else c.lineTo(xpos, p.m.t + ys(early));
        if (late !== early) c.lineTo(xpos, p.m.t + ys(late));
    }
    c.stroke();
    // each harmonic's place where it is in the view, a dashed line labelled Hk at the top, and H1 over the peak's line
    c.save();
    c.strokeStyle = c.fillStyle = cssVar("--marker");
    c.setLineDash([4, 3]);
    c.font = FONT;
    c.textAlign = "center";
    c.textBaseline = "top";
    // a label over the plot area's colour, so that a grid or gate line under it does not run through its letters
    const label = (text, gx) => {
        const w = c.measureText(text).width || 7 * text.length;
        c.fillStyle = cssVar("--plot");
        c.fillRect(gx - w / 2 - 2, p.m.t + 1, w + 4, 14);
        c.fillStyle = cssVar("--marker");
        c.fillText(text, gx, p.m.t + 2);
    };
    for (const hk of harmonics) {
        const frame = impulse.peak_frame + hk.offset_ms * impulse.sample_rate / 1000;
        if (frame < from || frame >= to) continue;
        const gx = lineAt(p.m.l + x(frame), p.dpr);
        c.beginPath();
        c.moveTo(gx, p.m.t + 16);
        c.lineTo(gx, p.m.t + p.ph);
        c.stroke();
        label("H" + hk.k, gx);
    }
    if (labelled && impulse.peak_frame >= from && impulse.peak_frame < to) label("H1", p.m.l + x(impulse.peak_frame));
    c.restore();
    p.unclip();
    // the time axis's ends say which way time runs, earlier at the left and later at the right, so that the harmonics
    // left of H1 read as earlier than the linear response; its title in the middle where it clears both, else beside
    // "later" at the right
    p.frame("", gain.unit);
    const below = p.m.t + p.ph + 18, title = `Time (${timeAxis.unit})`;
    c.font = FONT;
    const wide = text => c.measureText(text).width || 7.2 * text.length;
    const ends = ["\u2190 earlier", "later \u2192"], room = p.pw / 2 - Math.max(...ends.map(wide)) - 12;
    p.marginText(ends[0], p.m.l, below, "left", "top");
    if (wide(title) / 2 <= room) {
        p.marginText(title, p.m.l + p.pw / 2, below, "center", "top");
        p.marginText(ends[1], p.m.l + p.pw, below, "right", "top");
    } else {
        p.marginText(`${title}, ${ends[1]}`, p.m.l + p.pw, below, "right", "top");
    }
    // the peak's time in a fixed-width box (interfaces.md, Section 9; ui_audit.md, FRA-16)
    el("impulse-info").innerHTML = "Peak " + fnum(impulse.peak_frame * scale, 5, 2, true) + " ms";
    el("impulse-info").title = el("impulse-info").textContent;
    el("zoom").textContent = fullImpulse ? "Fit gate" : "Full record";
    el("zoom").title = fullImpulse ? "Shows the gate with 10 ms either side" : "Shows the whole impulse recording";
}

// The left margin a plot needs for its y labels (ui_audit.md, FRA-15): the widest label as the canvas measures it in the
// plots' font, the 6 px between a label and the axis and 4 px to the canvas's edge; at least `least`, the 60 px of the
// plots of plot.js, so that a plot whose labels fit lines up with the others.
function fraLabelMargin(ctx, labels, least = 60) {
    ctx.font = FONT;
    let widest = 0;
    for (const text of labels) widest = Math.max(widest, ctx.measureText(text).width || 0);
    return Math.max(least, Math.ceil(widest) + 10);
}

// Whether a result's phase was divided by its value at 1 kHz: a run normalized when measured before the program kept
// that value. The 1k Norm switch and the gateway's normalization divide the gain only (framework_plan.md, Section 115),
// and a run kept from before with its value is shown with its phase as measured (normView).
const phaseDivided = r => !!r.normalized && !r.norm_view && !Number.isFinite(r.norm_deg);
// Where a result's phase unwraps from (unwrapPhase's anchor): the 1 kHz point of a run whose phase was divided by its
// 1 kHz value, which so reads 0 there; otherwise none (-1), the phase unwrapping from its first point whether the gain
// is shown normalized or not. f: the result's frequencies, its rows[0].
function phaseAnchor(r, f = r.rows[0]) {
    return phaseDivided(r) ? f.indexOf(1000) : -1;
}
function unwrapPhase(values, anchor) {
    let previous = null;
    let offset = 0;
    const phase = values.map(value => {
        if (!Number.isFinite(value)) {
            previous = null;
            offset = 0;
            return null;
        }
        if (previous !== null) {
            const jump = value - previous;
            if (jump > 180) offset -= 360;
            if (jump < -180) offset += 360;
        }
        previous = value;
        return value + offset;
    });
    if (anchor >= 0 && Number.isFinite(phase[anchor])) {
        const branch = phase[anchor] - values[anchor];
        let first = anchor, end = anchor + 1;
        while (first > 0 && phase[first - 1] !== null) --first;
        while (end < phase.length && phase[end] !== null) ++end;
        for (let i = first; i < end; ++i) phase[i] -= branch;
    }
    return phase;
}

function smoothFractionalOctave(freqs, values, bandsPerOctave) {
    const b = Number(bandsPerOctave);
    if (!(b > 0) || freqs.length < 2) return values;
    const idx = [];
    for (let i = 0; i < freqs.length; ++i) {
        if (freqs[i] > 0 && Number.isFinite(values[i])) idx.push(i);
    }
    if (idx.length < 2) return values;
    const n = idx.length;
    const u = new Float64Array(n), p = new Float64Array(n), du = new Float64Array(n);
    for (let i = 0; i < n; ++i) {
        u[i] = Math.log2(freqs[idx[i]]);
        p[i] = Math.pow(10, values[idx[i]] / 10);
    }
    du[0] = Math.max(u[1] - u[0], 1e-12);
    du[n - 1] = Math.max(u[n - 1] - u[n - 2], 1e-12);
    for (let i = 1; i < n - 1; ++i) du[i] = Math.max(0.5 * (u[i + 1] - u[i - 1]), 1e-12);
    const out = values.slice();
    const half = 0.5 / b;
    let lo = 0, hi = 0;
    for (let i = 0; i < n; ++i) {
        const ui = u[i];
        while (lo < n && u[lo] < ui - half) ++lo;
        while (hi < n && u[hi] <= ui + half) ++hi;
        let num = 0, den = 0;
        for (let j = lo; j < hi; ++j) {
            const w = 0.5 * (1 + Math.cos(Math.PI * (u[j] - ui) / half)) * du[j];
            num += w * p[j];
            den += w;
        }
        out[idx[i]] = 10 * Math.log10(Math.max(den > 0 ? num / den : p[i], 1e-30));
    }
    return out;
}

// The loop margins of the response shown (fra_math.js), or null when they are off or there is no response. They are
// found on the gain as shown: in full scale, the FS/FS ratio as before; with the calibration, the gain in V/V of
// Eq. (82). A loop gain is a ratio of voltages, so where the two channels' factors differ the FS/FS ratio is off by
// 20 log10(K_response / K_other) and so would be its margins; the V/V gain gives the loop's own. A gain in Pa/V is not
// a loop gain, so under sound pressure the margins stay on the FS/FS ratio (marginsUnity).
const marginsShift = () => {
    const s = gainScale(result);
    return s.unit === "V/V" ? s.db : 0;
};
const marginsUnity = () => gainScale(result).db - marginsShift();
function marginsNow() {
    const setting = el("margins").value;
    if (!result || setting === "off") return null;
    const rows = result.rows, db = marginsShift();
    // a continuous phase where the result has one, so that a crossing between two points is not missed (finding 2)
    const cont = continuousPhase(result);
    return loopMargins(rows[0], rows[1].map(v => (v === null ? v : v + db)), cont || rows[2], Number(setting), !!cont);
}

function showMarginsInfo(margins) {
    const info = el("margins-info");
    info.hidden = !margins;
    if (!margins) return;
    const hz = f => f >= 1000 ? (f / 1000).toFixed(3) + " kHz" : f.toFixed(1) + " Hz";
    const pm = margins.phase, gm = margins.gain;
    let text = (pm ? "Phase margin " + pm.margin.toFixed(1) + "° at " + hz(pm.freq) : "No 0 dB crossing") + ", " +
        (gm ? "gain margin " + gm.margin.toFixed(2) + " dB at " + hz(gm.freq) : "no crossing of the unstable phase");
    const n = margins.gainCrossings.length, k = margins.phaseCrossings.length;
    if (n > 1 || k > 1) text += " (the least of " + n + " gain and " + k + " phase crossings)";
    info.textContent = text;
    info.title = text;
}

// The margins drawn on the magnitude and phase plots: dashed lines at 0 dB and at the unstable phase (every 360°
// within the plot), dotted lines at the crossings, the phase margin written on the phase plot at each 0 dB crossing
// and the gain margin on the magnitude plot at each crossing of the unstable phase. unityDb is where the loop's 0 dB
// lies on the magnitude plot: 0 for a gain in V/V or FS/FS, on which the margins are found (marginsNow); the FS/FS
// ratio's 0 dB for a gain in Pa/V (marginsUnity).
function drawMargins(p, item, margins, xpos, ypos, domain, unityDb) {
    const c = p.ctx;
    const critical = Number(el("margins").value);
    c.save();
    c.strokeStyle = c.fillStyle = cssVar("--marker");
    c.lineWidth = 1;
    c.font = FONT;
    c.setLineDash([6, 4]);
    const hline = v => {
        if (v < domain[0] || v > domain[1]) return;
        const y = lineAt(p.m.t + ypos(v), p.dpr);
        c.beginPath(); c.moveTo(p.m.l, y); c.lineTo(p.m.l + p.pw, y); c.stroke();
    };
    if (item.id === "magnitude") hline(unityDb);
    else for (let v = critical + 360 * Math.ceil((domain[0] - critical) / 360); v <= domain[1]; v += 360) hline(v);
    const placed = [];  // labels written so far, [left, right, row]: a label that would overlap one goes a row lower
    const vline = (f, label, withLabel) => {
        const x = lineAt(p.m.l + xpos(f), p.dpr);
        if (x < p.m.l || x > p.m.l + p.pw) return;
        c.setLineDash([2, 3]);
        c.beginPath(); c.moveTo(x, p.m.t); c.lineTo(x, p.m.t + p.ph); c.stroke();
        if (!withLabel) return;
        const width = c.measureText(label).width;
        const right = x + 4 + width > p.m.l + p.pw;
        const left = right ? x - 4 - width : x + 4;
        let row = 0;
        while (placed.some(([a, b, r]) => r === row && left < b + 6 && left + width > a - 6)) ++row;
        placed.push([left, left + width, row]);
        c.textAlign = "left";
        c.textBaseline = "top";
        c.fillText(label, left, p.m.t + 4 + 15 * row);
    };
    for (const g of margins.gainCrossings) vline(g.freq, "PM " + g.margin.toFixed(1) + "°", item.id === "phase");
    for (const g of margins.phaseCrossings) vline(g.freq, "GM " + g.margin.toFixed(1) + " dB", item.id === "magnitude");
    c.restore();
}

// ---- loop plots, the measurement history and limit lines (framework_plan.md, Section 51) ----------------------------

// The page's own memory in this browser: the limits, as JSON; nothing where storage is denied.
const memory = {
    get(key) { try { return JSON.parse(localStorage.getItem(key) || "null"); } catch (_) { return null; } },
    set(key, v) {
        try { if (v === null) localStorage.removeItem(key); else localStorage.setItem(key, JSON.stringify(v)); } catch (_) {}
    },
};
// STORED_KEY: the response Store kept before the measurement history, moved into the history once (migrateStored)
const STORED_KEY = "scm-ui:/fra:stored", LIMITS_KEY = "scm-ui:/fra:limits";
let limits = memory.get(LIMITS_KEY);  // {name, f, upper, lower}: dB of the magnitude as shown, null for none
let limitsProblem = "";               // why the last file was refused
let polarMap = null;                  // the loop plot's points as last drawn (plot-area pixels), for the pointer

const wrapOrNull = v => (Number.isFinite(v) ? wrap180(v) : null);  // fra_math.js's wrap180, a gap kept a gap
const hzText = f => (f >= 1000 ? (f / 1000).toFixed(3) + " kHz" : f.toFixed(1) + " Hz");
function niceUp(v) {  // the smallest of 1, 2 and 5 times a power of ten at or above v
    const p = Math.pow(10, Math.floor(Math.log10(v))), m = v / p;
    return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
}

// The value at f of points (fs rising, vs with nulls), linear against log10 f; null outside fs and next to a null.
function interpLog(fs, vs, f) {
    const n = fs.length;
    if (!(f > 0) || n === 0 || f < fs[0] || f > fs[n - 1]) return null;
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (fs[mid] <= f) lo = mid; else hi = mid; }
    if (f === fs[lo]) return Number.isFinite(vs[lo]) ? vs[lo] : null;
    if (f === fs[hi]) return Number.isFinite(vs[hi]) ? vs[hi] : null;
    if (!Number.isFinite(vs[lo]) || !Number.isFinite(vs[hi])) return null;
    const t = (Math.log10(f) - Math.log10(fs[lo])) / (Math.log10(fs[hi]) - Math.log10(fs[lo]));
    return vs[lo] + t * (vs[hi] - vs[lo]);
}

// ---- the measurement history (fra_history.js; interfaces.md, Section 30.6) ----

// The colours of the measurements shown, the legend of their traces in the list's squares (fra_history.js COLOURS).
const HISTORY_COLOURS = ["--ch1", "--ch2", "--ch3", "--ch4", "--cross", "--marker"];
const historyColourVar = id => HISTORY_COLOURS[FraHistory.colour(id) % HISTORY_COLOURS.length];

// ---- the 1k Norm switch (framework_plan.md, Sections 88 and 115; interfaces.md, Section 30.6) ----
// A measurement as the history shows it: as measured, or switched. Switched on, the gain of H1 (and of H2 with a
// reference input) is divided by its own gain at 1 kHz: the 1 kHz point where the run measured one, else the value
// interpolated against log f between the points on either side (fra_math.js, responseAt); the phase stays as measured
// (Section 115). Switched off, a run normalized when measured shows its corrected H1 as measured: the gateway's norm_db
// and norm_deg, the value it divided by, added back (norm_deg is 0 since the gateway divides the gain only). A run kept
// from before that, its phase divided by its phase at 1 kHz too, is shown switched on with norm_deg added back to its
// phase, so that it reads as the others do. The view is kept per result object, so a partial result that arrives makes
// a new one. normView gives {result} or {problem: {text, title}}, the reason the switch cannot change, which the
// history's note line shows.
const NORM_HZ = 1000;
const normViews = new WeakMap();
function normView(result, on, no) {
    const restore = on && !!result.normalized && Number.isFinite(result.norm_db) && Number.isFinite(result.norm_deg) &&
        result.norm_deg !== 0;
    if (!!result.normalized === on && !restore) return {result};
    const kept = normViews.get(result);
    if (kept && kept.on === on) return kept.view;
    let view;
    if (restore) {
        // the phase as measured: the 1 kHz phase it was divided by added back; the gain stays normalized
        const d = denormalizeRows(result.rows, 0, result.norm_deg, result.unwrapped_phase_deg);
        view = {result: {...result, rows: d.rows, unwrapped_phase_deg: d.unwrapped}};
    } else if (on) {
        const swept = result.method === "impulse";
        const pairs = result.reference >= 0 && !swept && result.rows.length >= 5 ? [[1, 2], [3, 4]] : [[1, 2]];
        // H_r's gain divided by its own value at 1 kHz, as H1's and H2's are (framework_plan.md, Section 175.5)
        if (hasHr(result)) pairs.push([13, 14]);
        const n = normalizeRows(result.rows, pairs, NORM_HZ, result.unwrapped_phase_deg);
        if (n.problem === undefined) {
            // the phase and its unwrapped form as they were: the gain alone is divided
            view = {result: {...result, rows: n.rows, unwrapped_phase_deg: n.unwrapped, normalized: true,
                             norm_view: {on: true, kind: n.at.kind, f1: n.at.f1, f2: n.at.f2}}};
        } else if (n.problem) {
            const p = n.problem;
            view = {problem: {text: `#${no} covers ${shortHz(p.lo)} to ${shortHz(p.hi)}, not 1 kHz: not normalized`,
                              title: `Measurement ${no} has points from ${shortHz(p.lo)} to ${shortHz(p.hi)} only, ` +
                                  "so it has no value at 1 kHz, measured or between two points, to be normalized by."}};
        } else {
            view = {problem: {text: `#${no} has no point with a gain and a phase: not normalized`,
                              title: `Measurement ${no} has no point with both a gain and a phase yet.`}};
        }
    } else if (Number.isFinite(result.norm_db) && Number.isFinite(result.norm_deg)) {
        const d = denormalizeRows(result.rows, result.norm_db, result.norm_deg, result.unwrapped_phase_deg);
        view = {result: {...result, rows: d.rows, unwrapped_phase_deg: d.unwrapped, normalized: false,
                         norm_view: {on: false}}};
    } else {
        view = {problem: {text: `#${no} was measured normalized, its 1 kHz value not kept`,
                          title: `Measurement ${no} was normalized at 1 kHz when it was measured, before the program ` +
                              "kept the value it was divided by, so it cannot be shown without the normalization."}};
    }
    normViews.set(result, {on, view});
    return view;
}
// An entry's result as the history shows it (the 1k Norm switch), or its result as measured where the switch cannot
// apply; null for no entry.
function shownResult(entry) {
    if (!entry) return null;
    const on = FraHistory.normShown(entry.id, !!entry.result.normalized);
    return normView(entry.result, on, entry.no).result || entry.result;
}
// The measurement picked last as the curve fit takes it (fra_fit.js; interfaces.md, Section 13.8): H1 as the plots
// show it, with each point's SNR (null where it has none), as frequencies, real and imaginary parts; null without a
// measurement. Its gain is as the 1k Norm switch shows it, which divides the gain only (Section 115), and with another
// measurement marked Ref it is relative to the reference as shown (Section 114): the reference interpolated against
// log f as the plots do it (relativeTo), null beyond the reference's frequencies, and each point's SNR from both, the
// noise powers relative to the signal adding (Eq. 470). It is made from both as measured (a run normalized when
// measured with its 1 kHz value added back), and shown_db, the dB by which the plots show that ratio's gain above its
// gain as measured (shownDb), then raises it: a constant, which the fit keeps, so that its overlay and its entry in the
// list follow the switches when they change later (asMeasuredModel). normalizedOnly and refNormalizedOnly: the
// measurement or the reference measured normalized before the program kept the value it was divided by, so taken as
// shown; relative: the reference's {id, no}, or null.
const asMeasured = e => normView(e.result, false, e.no).result || e.result;
// The dB by which the plots show an entry's gain above its gain as measured: the 1k Norm switch's divisor, the same at
// every point (normalizeRows, denormalizeRows), read at the first point both have; 0 when it is shown as measured.
function shownDb(e) {
    const s = shownResult(e), m = asMeasured(e);
    if (s === m) return 0;
    const k = s.rows[1].findIndex((v, i) => Number.isFinite(v) && Number.isFinite(m.rows[1][i]));
    return k >= 0 ? s.rows[1][k] - m.rows[1][k] : 0;
}
// H1 of a result as measured, r, over a reference's as measured, refR (or alone without one), at r's frequencies, as
// {f, re, im, snr}: the reference interpolated against log f as the plots do it (relativeTo), null beyond its span, and
// each point's SNR from both (Eq. 470); kept per pair of results.
const ratioKept = new WeakMap();
function ratioArrays(r, refR) {
    const kept = ratioKept.get(r);
    let a = kept && kept.refR === refR ? kept.a : null;
    if (!a) {
        const f = r.rows[0], db = r.rows[1], deg = r.rows[2], snr = snrValues(r), c = refR ? curveOf(refR) : null;
        a = {f: [], re: [], im: [], snr: Array.isArray(snr) ? [] : null};
        for (let i = 0; i < f.length; i++) {
            let gDb = Number.isFinite(db[i]) ? db[i] : NaN, gDeg = Number.isFinite(deg[i]) ? deg[i] : NaN;
            let s = a.snr && Number.isFinite(snr[i]) ? snr[i] : null;
            if (c) {
                const rDb = interpLog(c.f, c.db, f[i]), rDeg = interpLog(c.f, c.deg, f[i]);
                gDb = rDb === null ? NaN : gDb - rDb;
                gDeg = rDeg === null ? NaN : gDeg - rDeg;
                const rSnr = c.snr ? interpLog(c.f, c.snr, f[i]) : null;
                if (s !== null && rSnr !== null) s = -10 * Math.log10(10 ** (-s / 10) + 10 ** (-rSnr / 10));
            }
            const ok = Number.isFinite(f[i]) && Number.isFinite(gDb) && Number.isFinite(gDeg);
            const mag = ok ? 10 ** (gDb / 20) : 0, ph = ok ? gDeg * Math.PI / 180 : 0;
            a.f.push(Number.isFinite(f[i]) ? f[i] : null);
            a.re.push(ok ? mag * Math.cos(ph) : null);
            a.im.push(ok ? mag * Math.sin(ph) : null);
            if (a.snr) a.snr.push(s);
        }
        ratioKept.set(r, {refR, a});
    }
    return a;
}
function fitMeasurement() {
    const last = FraHistory.last();
    if (!last) return null;
    // A fit of the list picked last stands for the measurement it was fitted from, which the dialog then fits, the
    // fit's entry given as picked so that the dialog shows its table (framework_plan.md, Section 146.5, case 4a). An
    // entry added before that, which names its measurement by number only, or another synthesized entry whose
    // measurement is gone, leaves the dialog asking for a measurement.
    let entry = last, picked = null;
    const synthesized = last.result && last.result.synthesized;
    if (synthesized) {
        const from = Number.isInteger(synthesized.from_id) ? FraHistory.get(synthesized.from_id) : null;
        if (!from) return null;
        entry = from;
        picked = last;
    }
    const r = asMeasured(entry), ref = FraHistory.ref();
    const refR = ref && ref.id !== entry.id ? asMeasured(ref) : null;
    const a = ratioArrays(r, refR);
    const sDb = shownDb(entry) - (refR ? shownDb(ref) : 0), g = 10 ** (sDb / 20);
    const scaled = list => (sDb ? list.map(v => (v === null ? null : v * g)) : list);
    return {entry, f: a.f, re: scaled(a.re), im: scaled(a.im), snr: a.snr, shown_db: sDb, label: historyText(entry),
            normalizedOnly: !!r.normalized, refNormalizedOnly: !!(refR && refR.normalized),
            relative: refR ? {id: ref.id, no: ref.no} : null, picked};
}
// A table's synthesized response {rows: [f, dB, deg], unwrapped_phase_deg} as a model of the measurement as measured
// (Sections 114 and 115): its gain less the table's shown_db, the dB by which the data it was fitted to were shown above
// their gain as measured, and times the reference as measured for a table fitted relative to one (relative_to), at the
// response's own frequencies. The plots then show it as they show the measurement, so that the overlay is the table's
// own response while the 1k Norm switches and the reference marked are as when it was fitted, and follows them when
// they change. The response as it is for a table with neither; null once the reference is gone.
function asMeasuredModel(t, r) {
    const shift = t && Number.isFinite(t.shown_db) ? t.shown_db : 0, rel = t ? t.relative_to : null;
    if (!rel && !shift) return r;
    const f = r.rows[0];
    let db = f.map(() => 0), deg = f.map(() => 0);
    if (rel) {
        const e = FraHistory.get(rel.id);
        if (!e) return null;
        const c = curveOf(asMeasured(e));
        db = f.map(x => interpLog(c.f, c.db, x));
        deg = f.map(x => interpLog(c.f, c.deg, x));
    }
    const add = (v, b) => (Number.isFinite(v) && b !== null ? v + b : null);
    return {...r, rows: [f, r.rows[1].map((v, i) => add(v, db[i] === null ? null : db[i] - shift)),
                         r.rows[2].map((v, i) => { const x = add(v, deg[i]); return x === null ? null : wrap180(x); })],
            unwrapped_phase_deg: r.unwrapped_phase_deg.map((v, i) => add(v, deg[i]))};
}
// The curve fit's response over the measurement picked last (fra_fit.js), as that measurement is shown: the table's
// response as a model of the measurement as measured (asMeasuredModel), then normalized at 1 kHz by the same value as
// the measurement where it is shown so, the shown result's fields (its gain's units) kept; null for none. The plots
// show the measurement relative to the reference marked, and so the overlay: with the reference and the switches as
// when the table was fitted, the two interpolations of the reference cancel exactly and the overlay is the table's own
// response.
function fitOverlay(last) {
    const fit = fitUi.overlay();
    if (!fit || !last) return null;
    const based = asMeasuredModel(fit, fit.result);
    if (!based) return null;
    const o = {...fit, result: based};
    const shown = shownResult(last), measured = normView(last.result, false, last.no).result || last.result;
    let dDb = 0, dDeg = 0;
    if (shown !== measured) {
        const k = shown.rows[1].findIndex((v, i) => Number.isFinite(v) && Number.isFinite(measured.rows[1][i]) &&
            Number.isFinite(shown.rows[2][i]) && Number.isFinite(measured.rows[2][i]));
        if (k >= 0) {
            dDb = measured.rows[1][k] - shown.rows[1][k];
            dDeg = measured.rows[2][k] - shown.rows[2][k];
        }
    }
    const wrap = v => ((v + 180) % 360 + 360) % 360 - 180;
    const rows = [o.result.rows[0], o.result.rows[1].map(v => (v === null ? v : v - dDb)),
                  o.result.rows[2].map(v => (v === null ? v : wrap(v - dDeg)))];
    const unwrapped = o.result.unwrapped_phase_deg.map(v => (v === null ? v : v - dDeg));
    return {result: {...shown, rows, unwrapped_phase_deg: unwrapped, reference: -1, partial: false}, label: o.label,
            table: o.table || null, relative_to: o.relative_to || null,
            tableShiftDb: -(o.shown_db || 0) - dDb, band: o.band || null};
}
// ---- the measurement and a table as MATLAB and Python scripts (fra_export.js; plan Section 116; interfaces.md, Section
// 13.9) ----
// A fit's outcome and setup in words, for a script's comment lines.
function fitWords(fit) {
    const out = [];
    const why = {good: "Good fit", bounds: "No good fit within the bounds: the closest", points: "No good fit before " +
                 "the points ran out: the closest", fixed: "Fixed Order", refined: "Refined"}[fit.why] || fit.why;
    if (why) {
        const n = (v, w) => `${v} ${w}${v === 1 ? "" : "s"}`;
        out.push(`${why}: ${n(fit.free_poles, "pole")} and ${n(fit.free_zeros, "zero")} free` +
                 (Number.isFinite(fit.chi2_nu) ? `, chi-square per degree of freedom ${+fit.chi2_nu.toPrecision(4)}` : "") +
                 (Array.isArray(fit.steps) ? `, ${fit.steps.length} fits` : "") + ".");
    }
    if (Array.isArray(fit.region) && fit.region.length === 2)
        out.push(`Fitted over ${+Number(fit.region[0]).toPrecision(6)} to ${+Number(fit.region[1]).toPrecision(6)} Hz` +
                 (Number.isFinite(fit.points) ? `, ${fit.points} points` : "") + ".");
    const s = fit.settings;
    if (s && typeof s === "object") {
        out.push(`Setup: ${s.mode === "fixed" ? "Fixed Order" : "Max Order"} ${s.poles} poles and ${s.zeros} zeros, test ` +
                 `${s.test === "hp" ? `hp with S0 ${s.s0}` : `chi2 with k ${s.k}`}, weights ${s.weights} with floor ` +
                 `${s.floor}, delay ${s.delay_mode}` + (s.delay_mode === "entered" ? ` ${s.delay} s` : "") +
                 (s.stable === true ? ", poles held in the left half-plane" : s.stable === false ?
                     ", poles free in either half-plane" : "") + ".");
    }
    return out;
}
// The measurement and a table as the scripts take them: the measurement in the table's basis, as the fit took it
// (Sections 114 and 115), so that model and data agree: H1 as measured, over the table's reference as measured where it
// has one (relative_to), its gain raised by the table's shown_db; without a table, the measurement as the list shows
// it, its gain as the 1k Norm switch shows it. name: the table's words ("the fit of #5", "table 1"); stem: the file's.
// Returns {x} for fra_export.js, or {error} once the table's reference is gone.
function scriptData(entry, table, name, stem, extra = []) {
    const rel = table && table.relative_to ? table.relative_to : null;
    let refR = null;
    if (rel) {
        const e = FraHistory.get(rel.id);
        if (!e) return {error: `#${rel.no}, the reference ${name} was fitted against, is gone`};
        refR = asMeasured(e);
    }
    const r = asMeasured(entry), a = ratioArrays(r, refR);
    const sDb = table ? (Number.isFinite(table.shown_db) ? table.shown_db : 0) : shownDb(entry);
    const g = 10 ** (sDb / 20), scaled = list => (sDb ? list.map(v => (v === null ? null : v * g)) : list);
    const res = entry.result, swept = res.method === "impulse";
    const inputs = res.reference >= 0 ? `response input ${res.response + 1} over reference input ${res.reference + 1}` :
        `input ${res.response + 1} over the stimulus`;
    const head = [`Measurement #${entry.no} (${historyText(entry)}): run ${res.run}, ${swept ? "swept" : "stepped"}, ` +
                  `${inputs}, ` + (res.output >= 0 ? `output ${res.output + 1}` : "no output (external excitation)") +
                  (Number.isFinite(res.level_dbfs) ? ` at ${res.level_dbfs.toFixed(2)} dBFS` : "") + "."];
    const dB = v => `${+v.toPrecision(6)} dB`;
    if (r.normalized) {
        head.push("The data: H1 as normalized at 1 kHz when it was measured, in gain and in phase." +
                  (rel ? ` It is divided by #${rel.no}'s H1.` : ""));
        head.push("The program did not then keep the value it divided by.");
    } else if (rel) {
        head.push(`The data: H1 divided by #${rel.no}'s H1, as the table was fitted to them.`);
        head.push(`Both are as measured; #${rel.no}'s H1 is interpolated against log f at these frequencies and is ` +
                  "NaN beyond its span, and each point's SNR combines both.");
        if (sDb) head.push(`The ratio's gain is raised by ${dB(sDb)}, as the plots showed it when the table was fitted ` +
                           "(the 1k Norm switches); the phase is as measured.");
    } else {
        head.push(`The data: H1 ${table ? "as the table was fitted to it" : "as the list shows it"}` +
                  (sDb ? "." : ", as measured."));
        if (sDb) head.push(`The gain is divided by its value at 1 kHz (the 1k Norm switch), which raises it by ` +
                           `${dB(sDb)}; the phase is as measured.`);
    }
    let model = null;
    if (table) {
        model = {gain: table.gain, delay: table.delay || 0, poles: table.poles, zeros: table.zeros,
                 pole_fixed: table.pole_fixed, zero_fixed: table.zero_fixed, region: table.region};
        head.push(`The model: ${name}.`);
        if (table === entry.fit) head.push(...fitWords(table));
    }
    head.push(...extra);
    return {x: {name: stem, head, written: CsvTime.header(CsvTime.now(), null, ""), f: a.f, re: scaled(a.re),
                im: scaled(a.im), snr: a.snr, model}};
}
// Saves a script ("m" or "py") of the measurement and a table (scriptData); {name} or {error}.
function saveScript(kind, entry, table, name, stem, extra) {
    const d = scriptData(entry, table, name, stem, extra);
    if (d.error) return d;
    const text = kind === "m" ? FraExport.matlab(d.x) : FraExport.python(d.x);
    const file = stem + (kind === "m" ? ".m" : ".py");
    const url = URL.createObjectURL(new Blob([text], {type: "text/plain"}));
    downloadFile(url, file);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return {name: file};
}
// The list's Save .m and Save .py: the measurement picked last, with its own fit where it has one. A fit made over a
// reference that is gone cannot give its data's basis: the measurement is then written as the list shows it, without
// the model, and a comment line says why.
function saveListScript(kind) {
    const e = FraHistory.last();
    if (!e) return;
    const fit = e.fit && Number.isFinite(e.fit.gain) && Array.isArray(e.fit.poles) && Array.isArray(e.fit.zeros) ?
        e.fit : null;
    let r = saveScript(kind, e, fit, `the fit of #${e.no}`, `fra_${e.no}`);
    if (r.error && fit) {
        r = saveScript(kind, e, null, "", `fra_${e.no}`,
                       [`Its fit was made over #${fit.relative_to.no}, which is gone: the model is left out.`]);
    }
}

// How a shown result is normalized, for a title: "" when it is not.
function normWords(r) {
    if (!r || !r.normalized) return "";
    const v = r.norm_view;
    if (!v) return phaseDivided(r) ? "normalized at 1 kHz when measured, its phase too" :
        "gain normalized at 1 kHz when measured";
    return v.kind === "interpolated" ?
        `gain normalized at 1 kHz, interpolated between ${shortHz(v.f1)} and ${shortHz(v.f2)}` :
        "gain normalized at its 1 kHz point";
}
// The refusal the note line shows (the user's choice), for the entry it belongs to, until the next action in the list.
let normRefused = null;  // {id, text, title}
let deletedNote = null;  // what the list's Delete took with a measurement, its fits (Section 146.5), until the next action
// what Import… did or why it did not (framework_plan.md, Section 169), {text, error}, until the next action in the list
let importNote = null;

// The response Store kept before the history ({run, method, f, db, deg}), moved into it once as an entry marked Ref.
function migrateStored(history) {
    const old = memory.get(STORED_KEY);
    memory.set(STORED_KEY, null);
    if (!old || !Array.isArray(old.f) || !old.f.length) return;
    const swept = old.method === "impulse";
    history.addOwn("stored:" + old.method + ":" + old.run, Date.now(), {
        type: "fra_result", run: old.run, method: old.method, output: 0, response: 0, reference: -1, normalized: false,
        stored_only: true, rows: [old.f, old.db, old.deg], unwrapped_phase_deg: old.deg,
        ...(swept ? {low_hz: old.f[0], high_hz: old.f.at(-1)} : {}),
    }, true);
}

// A result's H1 sorted by frequency: the gain in dB, the unwrapped phase and each point's SNR in dB (null where it has
// none), as the plots and the curve fit take a reference.
function curveOf(r) {
    const f = r.rows[0], anchor = phaseAnchor(r);
    const deg = r.unwrapped_phase_deg ?? unwrapPhase(r.rows[2], anchor), snr = snrValues(r);
    const order = f.map((_, n) => n).filter(n => f[n] > 0).sort((a, b) => f[a] - f[b]);
    const num = v => (Number.isFinite(v) ? v : null);
    return {f: order.map(n => f[n]), db: order.map(n => num(r.rows[1][n])), deg: order.map(n => num(deg[n])),
            snr: Array.isArray(snr) ? order.map(n => num(snr[n])) : null, continuous: !!continuousPhase(r)};
}

// A result's phase unwrapped on the gateway's dense grid (an impulse result's unwrapped row, or what the page derived
// from one), or null: a stepped result's phase is known only at its points, and an entry kept from the old Store may
// hold a wrapped phase in that field. The group delay and the margins take a continuous phase as it is
// (fra_impulse_review.md, finding 2).
function continuousPhase(r) {
    return r && !r.stored_only && Array.isArray(r.unwrapped_phase_deg) ? r.unwrapped_phase_deg : null;
}
// The reference's H1 as shown, sorted by frequency (curveOf), kept while it is the same.
let refCurveKept = {result: null, curve: null};
function refCurve() {
    const r = shownResult(FraHistory.ref());
    if (!r) return null;
    if (refCurveKept.result === r) return refCurveKept.curve;
    const curve = curveOf(r);
    refCurveKept = {result: r, curve};
    return curve;
}

// Whether the measurements are drawn relative to the reference: whenever one is marked Ref. The magnitude's Scale
// chooses dB re Ref or x Ref; the Relative to Ref list that chose Difference or Ratio is gone (plan Section 51.7).
const relativeOn = () => !!FraHistory.ref();

// A measurement's H1 against the reference at the measurement's own frequencies: the gain difference in dB and the
// phase difference in degrees within +-180, null where either has no value or beyond the reference's frequencies.
function relativeTo(r, curve) {
    const f = r.rows[0], anchor = phaseAnchor(r);
    const deg = r.unwrapped_phase_deg ?? unwrapPhase(r.rows[2], anchor);
    const db = f.map((fr, n) => {
        const s = interpLog(curve.f, curve.db, fr);
        return Number.isFinite(r.rows[1][n]) && s !== null ? r.rows[1][n] - s : null;
    });
    const dDeg = f.map((fr, n) => {
        const s = interpLog(curve.f, curve.deg, fr);
        return Number.isFinite(deg[n]) && s !== null ? wrap180(deg[n] - s) : null;
    });
    // for the group delay of the difference: the difference itself, not wrapped, when both phases are continuous
    // (finding 2); null otherwise, and the delay then takes the wrapped difference as before
    const degCont = continuousPhase(r) && curve.continuous ? f.map((fr, n) => {
        const s = interpLog(curve.f, curve.deg, fr);
        return Number.isFinite(deg[n]) && s !== null ? deg[n] - s : null;
    }) : null;
    return {db, deg: dDeg, degCont};
}

// A frequency in few digits for a message line: 10 Hz, 5.86 Hz, 20 kHz.
const shortHz = f => (f >= 1000 ? +(f / 1000).toPrecision(3) + " kHz" : +f.toPrecision(3) + " Hz");

// With a reference marked, the measurements shown that reach beyond the frequencies where the reference has a gain:
// their points there have no value relative to it (relativeTo), which the note line says (the user's choice). Returns
// {ref, lo, hi, below, above}, the reference's first and last frequency with a gain and the numbers of the measurements
// reaching below and above them, or null while every measurement shown lies within.
function refShortfall() {
    const ref = FraHistory.ref(), curve = ref ? refCurve() : null;
    if (!curve) return null;
    const known = curve.f.filter((_, n) => curve.db[n] !== null);
    if (!known.length) return null;
    const lo = known[0], hi = known.at(-1), below = [], above = [];
    for (const e of FraHistory.shown()) {
        if (e.id === ref.id) continue;
        let a = Infinity, b = -Infinity;
        for (const f of e.result.rows[0]) if (f > 0) { a = Math.min(a, f); b = Math.max(b, f); }
        // strict, as interpLog leaves out exactly the frequencies outside [lo, hi]
        if (a < lo) below.push(e.no);
        if (b > hi) above.push(e.no);
    }
    return below.length || above.length ? {ref, lo, hi, below, above} : null;
}

// A list row's text: the run, the method, the inputs, when it arrived (with the date when not today), and whether it
// is still measuring or ended early.
const two = n => String(n).padStart(2, "0");
function historyText(entry) {
    const r = entry.result, d = new Date(entry.saved_at), now = new Date();
    const today = d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate();
    const time = (today ? "" : `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} `) +
        `${two(d.getHours())}:${two(d.getMinutes())}`;
    const synthesized = FraFit.synthesizedName(r);  // a curve fit's response added to the list (fra_fit.js)
    if (synthesized) return `#${entry.no} ${synthesized} · ${time}`;
    if (r.imported) return `#${entry.no} imported · ${r.imported.name} · ${time}`;  // a file (Section 169)
    const how = r.stored_only ? "stored" : r.method === "impulse" ? "impulse" : "stepped";
    const inputs = r.reference >= 0 ? `In ${r.response + 1}/${r.reference + 1}` : `In ${r.response + 1}`;
    const partial = !r.partial ? "" : status.run === r.run && measuring() ? " · measuring" : " · incomplete";
    return `#${entry.no} ${how} · ${inputs} · ${time}${partial}`;
}

// The stem of a run's files: "fra-" and its measurement's number in the history (Section 30.6; the user's choice), or
// "fra-run-" and the engine's run where the history holds no entry for it.
function fileStem(method, run) {
    const e = FraHistory.byRun(lastEnginePid, method, run);
    return e ? "fra-" + e.no : "fra-run-" + run;
}

// ---- the pictures the plots export (capture.js; framework_plan.md, Section 170.10) ----------------------------------
// Each plot's bar gives "Settings:", the measurement picked last as measurementText gives it in full, the same on every
// plot, and "Shown:", what that plot draws and how its view is set, in the page's words, its parts parted by "; ".
const lastText = () => (FraHistory.last() ? historyText(FraHistory.last()) : "");
// the measurements the magnitude, phase, group delay and time plots draw, as the list names them: those shown, then
// the one picked last, which they draw on top; then the reference they are drawn relative to and the curve fit's
// overlay, when there are
function drawnParts() {
    const last = FraHistory.last();
    if (!last) return [];
    const ref = FraHistory.ref(), fit = fitOverlay(last);
    return [FraHistory.shown().filter(e => e !== last).concat([last]).map(historyText).join("; "),
            ref ? "relative to #" + ref.no + " (Ref)" : "", fit ? fit.label + " dashed" : ""];
}
// the estimators the magnitude, phase and group delay plots draw for a stepped measurement with a reference input, as
// their lines show them: H1 solid, H2 dashed and, where a measurement drawn has it, H_r dotted (framework_plan.md,
// Section 175.7); nothing in a view relative to a Ref, which draws H1 alone, or without such a measurement
function estimatorsText() {
    const last = FraHistory.last();
    if (!last || relativeOn()) return "";
    const drawn = FraHistory.shown().filter(e => e !== last).concat([last]).map(e => e.result);
    if (!drawn.some(r => r.reference >= 0 && r.method !== "impulse")) return "";
    return "H1 solid, H2 dashed" + (drawn.some(hasHr) ? ", Hr dotted" : "");
}
const smoothText = () => (el("smooth").value === "0" ? "no smoothing" : optionText("smooth") + " smoothing");
const PHASE_VIEWS = {measured: "measured phase", both: "measured and minimum phase", min: "minimum phase",
                     excess: "excess phase"};
// the loop margins drawn on the magnitude and phase plots, with the result bar's line of them
function marginsText() {
    if (el("margins").value === "off" || !result) return "";
    const info = el("margins-info"), line = !info.hidden && info.textContent ? ": " + info.textContent : "";
    return "loop margins, unstable at " + (el("margins").value === "0" ? "0°" : "−180°") + line;
}
// the newest impulse's measurement in the list (the impulse, room and STI plots show that run's), or its run
const runText = run => {
    const e = FraHistory.byRun(lastEnginePid, "impulse", run);
    return e ? historyText(e) : "run " + run;
};
const shownParts = {
    magnitude: () => {
        const relative = relativeOn(), linear = el("mag-scale").value === "lin", scale = gainScale(result);
        const waveform = !!result && result.excitation === 6 && (result.reference ?? -1) < 0;
        return [...drawnParts(), estimatorsText(), (linear ? "linear" : "dB") + ", " + smoothText(),
                relative || !result ? "" : (waveform ? "waveform in " : "gain in ") +
                    (scale.unit || (waveform ? "FS" : "FS/FS")),
                marginsText(), limits && !relative ? el("limits-info").textContent : ""];
    },
    phase: () => [...drawnParts(), estimatorsText(), PHASE_VIEWS[el("phase-kind").value] || "",
                  el("wrap-phase").checked ? "wrapped at ±180°" : "unwrapped", marginsText()],
    delay: () => [...drawnParts(), estimatorsText(), "from the " +
                  (PHASE_VIEWS[el("phase-kind").value] || "measured phase"),
                  smoothText()],
    coherence: () => [lastText()],
    snr: () => [lastText()],
    drive: () => [lastText()],
    distortion: () => [lastText(), !result ? "" : "THD and the 2nd to 4th harmonics of the " +
        (result.method === "impulse" ? "sweep, with their noise floors" : "stepped sine")],
    polar: () => {
        const nyquist = el("loop").value === "nyquist", unstable0 = el("margins").value === "0";
        return [lastText(), !nyquist ? "" : el("polar-range").value === "0" ? "all points" :
                    "range " + optionText("polar-range"),
                "critical point " + (nyquist ? (unstable0 ? "+1" : "−1") :
                    "0 dB at " + (unstable0 ? "0°" : "−180°"))];
    },
    time: () => [...drawnParts(), optionText("time-kind").toLowerCase(), "DC " + optionText("time-dc").toLowerCase(),
                 "span " + optionText("time-span")],
    impulse: () => {
        if (!impulse) return [];
        // the gate drawn: the one applied to this impulse, or the fields' while none is (drawImpulse)
        const applied = gatedResult?.run === impulse.run ? gatedResult : null;
        const start = applied?.start_ms ?? Number(el("gate-start").value);
        const end = applied?.end_ms ?? Number(el("gate-end").value);
        const taper = applied?.taper_ms ?? Number(el("gate-taper").value);
        const atPeak = applied ? !!applied.at_peak : el("at-peak").checked;
        return [runText(impulse.run), "gate " + start.toFixed(2) + " to " + end.toFixed(2) + " ms, taper " +
                    taper.toFixed(2) + " ms, phase relative to " + (atPeak ? "the peak" : "time zero") +
                    (applied ? "" : ", not applied"),
                fullImpulse ? "full record" : "the gate and 10 ms either side"];
    },
    room: () => {
        const r = roomShown(), b = roomBandSelected(r);
        if (!r) return [];
        return [runText(r.run), !b ? "" : b.label === "broadband" ? "broadband energy decay" :
                    "energy decay of the " + roomBandLabel(b) + " band",
                r.message ? "" : "analysis " + r.start_ms.toFixed(1) + " to " + r.end_ms.toFixed(1) + " ms"];
    },
    sti: () => {  // the levels' sources as the panel's note words them
        const r = stiShown();
        return r ? [runText(r.run), stiSourceText(r)] : [];
    },
};
const captureOf = id => () => ({settings: measurementText(FraHistory.last(), result, true),
                                shown: (shownParts[id]?.() || []).filter(Boolean).join("; ")});
for (const item of plots) item.plot.captureInfo = captureOf(item.id);
for (const [id, P] of [["room", roomPlot], ["sti", stiPlot], ["time", timePlot], ["impulse", impulsePlot],
                       ["polar", polarPlot]])
    P.captureInfo = captureOf(id);

const escapeHtml = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
let historyDrawn = "";  // the list as last built, so that it is built again only when it changes

// The list, newest first: per measurement a toggle button with its colour square (kept in its room while hidden),
// a tick while shown, its text and its marks (1k Norm, Ref); the one picked last outlined. Then the buttons and the
// note line.
function renderHistory() {
    const list = FraHistory.list(), last = FraHistory.last(), ref = FraHistory.ref();
    const rows = list.map(e => {
        const shown = FraHistory.isShown(e.id);
        const view = shownResult(e);
        return {id: e.id, shown, picked: !!last && last.id === e.id, colour: shown ? historyColourVar(e.id) : "",
                text: historyText(e), norm: !!view.normalized, normWords: normWords(view), ref: !!ref && ref.id === e.id};
    });
    const drawn = JSON.stringify(rows);
    if (drawn !== historyDrawn) {
        historyDrawn = drawn;
        const box = el("history-list");
        const buttons = rows.map(row => {
            const b = document.createElement("button");
            b.type = "button";
            b.className = "fra-hist-row" + (row.picked ? " picked" : "");
            b.setAttribute("aria-pressed", row.shown ? "true" : "false");
            b.dataset.id = String(row.id);
            const tags = [row.norm ? "1k Norm" : "", row.ref ? '<span class="fra-hist-ref">Ref</span>' : ""].filter(Boolean);
            b.innerHTML = `<span class="fra-hist-swatch" style="background: ${row.colour ? `var(${row.colour})` : "none"}"></span>` +
                `<span class="fra-hist-tick">${row.shown ? "✓" : ""}</span>` +
                `<span class="fra-hist-text">${escapeHtml(row.text)}</span>` +
                `<span class="fra-hist-tags">${tags.join(" ")}</span>`;
            b.title = row.text + (row.norm ? ", " + row.normWords : "") + (row.ref ? ", the reference" : "");
            b.addEventListener("click", () => FraHistory.toggle(row.id));
            return b;
        });
        if (buttons.length) box.replaceChildren(...buttons);
        else {
            const empty = document.createElement("div");
            empty.className = "fra-hist-empty small";
            empty.textContent = "No measurement yet";
            box.replaceChildren(empty);
        }
    }
    put(el("hist-del"), "disabled", !last);
    put(el("hist-ref"), "disabled", !last);
    put(el("hist-save"), "disabled", !last);
    // the 1k Norm switch: pressed while the measurement picked last is shown normalized
    const lastShown = shownResult(last);
    put(el("hist-norm"), "disabled", !last);
    const normPressed = lastShown && lastShown.normalized ? "true" : "false";
    if (el("hist-norm").getAttribute("aria-pressed") !== normPressed) el("hist-norm").setAttribute("aria-pressed", normPressed);
    put(el("hist-norm"), "title", !last ? "Normalizes the gain of the measurement picked last at 1 kHz, or shows it as " +
        "measured" :
        lastShown.normalized ? `Shown ${normWords(lastShown)}: a click shows it without the normalization` :
            "Shown as measured: a click normalizes its gain at 1 kHz, by its 1 kHz point or between the points either " +
            "side; the phase stays as measured");
    put(el("hist-save-rel"), "disabled", !last || !ref || last.id === ref.id);
    put(el("hist-save-m"), "disabled", !last);
    put(el("hist-save-py"), "disabled", !last);
    put(el("hist-fit"), "disabled", !last);
    // a swept run's harmonics (1/24 octave apart) and room parameters (per band), whose frequencies are not the
    // response's, in files of their own, beside Save and shown only while the measurement picked last has them (the
    // user's choice); last in the row, so that their coming and going moves no other button
    put(el("dist-csv"), "hidden", !harmonicsShown());
    const roomNow = roomShown();
    put(el("room-csv"), "hidden", !(roomNow && roomNow.bands && roomNow.bands.length));
    const stiNow = stiShown();
    put(el("sti-csv"), "hidden", !(stiNow && stiNow.bands && stiNow.bands.length));
    const shown = rows.filter(r => r.shown).length;
    const kept = FraHistory.problem() || (FraHistory.persistent() ? "" : "kept for this page only");
    const count = list.length ? `${list.length} measurement${list.length === 1 ? "" : "s"}, ${shown} shown` +
        (kept ? " · " + kept : "") : kept;
    // With a reference marked and a measurement shown reaching beyond it, the line says the reference's
    // range instead, in the caution colour, and its title which measurements lose points where (the user's choice)
    const short = refShortfall();
    const nums = a => a.map(n => "#" + n).join(", ");
    const note = short ? `Ref #${short.ref.no} covers only ${shortHz(short.lo)} to ${shortHz(short.hi)}` : count;
    const tip = !short ? count : `The reference #${short.ref.no} has values from ${shortHz(short.lo)} to ` +
        `${shortHz(short.hi)} only, and the curves relative to it have no value where it has none: ` +
        [short.below.length ? `below ${shortHz(short.lo)} for ${nums(short.below)}` : "",
         short.above.length ? `above ${shortHz(short.hi)} for ${nums(short.above)}` : ""].filter(Boolean).join(", and ") +
        ". " + count;
    // a refusal of the 1k Norm switch comes first, in the caution colour, while its measurement is the one picked last
    const refused = normRefused && last && normRefused.id === last.id ? normRefused : null;
    // then what Delete took with the measurement, its fits of the list (Section 146.5), until the next action there
    // then what Import… did or why it did not (Section 169), its refusal in the error colour
    const said = deletedNote || importNote?.text;
    put(el("history-note"), "textContent", refused ? refused.text : said ? said : note);
    put(el("history-note"), "title", refused ? refused.title : said ? said : tip);
    put(el("history-note"), "className", "small msg-line" + (refused || (short && !said) ? " status-warning" :
        !refused && !deletedNote && importNote?.error ? " status-error" : ""));
}

// The history changed: the list, the result shown and the plots follow.
function onHistoryChange() {
    displayResult();
    fitUi.refresh();
}

// The measurement picked last relative to the reference, as CSV (Save norm.): H1's gain difference in dB and as a
// ratio, and the phase difference within +-180 degrees, at the measurement's frequencies.
function saveRelativeCsv() {
    const e = FraHistory.last(), ref = FraHistory.ref();
    if (!e || !ref || e.id === ref.id) return;
    const r = shownResult(e), rel = relativeTo(r, refCurve());
    const lines = r.rows[0].map((f, n) => [f, rel.db[n], Number.isFinite(rel.db[n]) ? 10 ** (rel.db[n] / 20) : null,
        rel.deg[n]].join(","));
    const text = [...CsvTime.header(CsvTime.now()), "frequency_hz,gain_db_re_ref,gain_ratio_re_ref,phase_deg_re_ref",
                  ...lines, ""].join("\r\n");
    const url = URL.createObjectURL(new Blob([text], {type: "text/csv"}));
    downloadFile(url, "fra-" + e.no + "-re-" + ref.no + ".csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---- limit lines ----

// {f, upper, lower} from the text of a CSV file, or {error}.
function parseLimits(text) {
    const f = [], upper = [], lower = [];
    const val = t => {
        const s = (t || "").trim();
        if (s === "" || s === "-") return null;
        const v = Number(s);
        return Number.isFinite(v) ? v : NaN;
    };
    for (const [i, line] of String(text).split(/\r?\n/).entries()) {
        const s = line.trim();
        if (!s || s.startsWith("#")) continue;
        const cells = s.split(/[,;\t]/);
        const fr = Number(cells[0].trim());
        if (cells[0].trim() === "" || !Number.isFinite(fr)) {
            if (f.length === 0) continue;  // a line of names before the first limit
            return {error: `line ${i + 1}: "${cells[0].trim()}" is not a frequency`};
        }
        const u = val(cells[1]), l = val(cells[2]);
        if (Number.isNaN(u) || Number.isNaN(l)) return {error: `line ${i + 1}: a limit that is not a number`};
        if (!(fr > 0)) return {error: `line ${i + 1}: the frequency must lie above 0 Hz`};
        if (u !== null && l !== null && u < l) return {error: `line ${i + 1}: the upper limit lies below the lower one`};
        f.push(fr); upper.push(u); lower.push(l);
    }
    if (f.length === 0) return {error: "no limits in the file"};
    for (let k = 1; k < f.length; k++) if (!(f[k] > f[k - 1])) return {error: "the frequencies must rise from line to line"};
    return {f, upper, lower};
}

function applyLimits(parsed, name) {
    if (parsed.error) limitsProblem = `Limits not read from ${name}: ${parsed.error}`;
    else {
        limits = {name, f: parsed.f, upper: parsed.upper, lower: parsed.lower};
        memory.set(LIMITS_KEY, limits);
        limitsProblem = "";
    }
    showLimits();
    redraw();
}

// The run's verdict: the points with a limit (n), those outside (out) and the worst; null without limits or result.
function limitVerdict() {
    if (!limits || !result) return null;
    const f = result.rows[0], g = result.rows[1], db = gainScale(result).db;
    let n = 0, out = 0, worst = null;
    const outside = [];
    f.forEach((fr, i) => {
        if (!Number.isFinite(g[i])) return;
        const v = g[i] + db, u = interpLog(limits.f, limits.upper, fr), l = interpLog(limits.f, limits.lower, fr);
        if (u === null && l === null) return;
        n++;
        const by = u !== null && v > u ? v - u : l !== null && v < l ? l - v : 0;
        if (by > 0) {
            out++;
            outside.push(i);
            if (!worst || by > worst.by) worst = {by, f: fr, above: u !== null && v > u};
        }
    });
    return {n, out, worst, outside};
}

function showLimits() {
    put(el("limits-clear"), "disabled", !limits);
    const info = el("limits-info");
    let text = "", cls = "small";
    if (limitsProblem) { text = limitsProblem; cls += " status-error"; }
    else if (limits) {
        const v = limitVerdict();
        if (!v) text = `Limits ${limits.name}: no measurement yet`;
        else if (v.n === 0) text = `Limits ${limits.name}: no measured frequency within them`;
        else if (v.out === 0) { text = `Limits ${limits.name}: pass, ${v.n} points`; cls += " status-ok"; }
        else {
            text = `Limits ${limits.name}: fail at ${v.out} of ${v.n} points, worst ${v.worst.by.toFixed(2)} dB ` +
                   `${v.worst.above ? "above" : "below"} at ${hzText(v.worst.f)}`;
            cls += " status-error";
        }
    }
    put(info, "textContent", text);
    put(info, "title", text);
    put(info, "className", cls);
    put(info, "hidden", !text);  // its whole text under the buttons, no room while there is nothing to say
}

// The limits on the magnitude plot, at their own frequencies (a straight line against log f between them), and the
// points outside circled. The limits are in dB, a straight line in dB against log f between two of them, as
// limitVerdict reads them; shown maps a value in dB to the plot's scale. On the linear scale that line is a curve, so
// each segment is drawn in LIMIT_STEPS pieces of equal log f, each point interpolated in dB and then mapped; in dB the
// pieces lie on one straight line. Which points lie outside is decided in dB.
const LIMIT_STEPS = 16;
function drawLimits(p, xpos, ypos, fMin, fMax, shown = v => v) {
    if (!limits) return;
    const c = p.ctx;
    c.save();
    c.strokeStyle = cssVar("--error");
    c.lineWidth = 1;
    const point = (f, db) => [p.m.l + xpos(f), p.m.t + ypos(shown(db))];
    for (const key of ["upper", "lower"]) {
        const vs = limits[key], fs = limits.f;
        c.beginPath();
        for (let k = 0; k < fs.length; k++) {
            if (vs[k] === null) continue;
            if (k === 0 || vs[k - 1] === null) {
                c.moveTo(...point(fs[k], vs[k]));
                continue;
            }
            const a = Math.log10(fs[k - 1]), b = Math.log10(fs[k]);
            for (let j = 1; j <= LIMIT_STEPS; j++) {
                const t = j / LIMIT_STEPS;
                c.lineTo(...point(10 ** (a + t * (b - a)), vs[k - 1] + t * (vs[k] - vs[k - 1])));
            }
        }
        c.stroke();
    }
    const v = limitVerdict(), f = result.rows[0], db = gainScale(result).db;
    for (const i of v ? v.outside : []) {
        if (f[i] < fMin || f[i] > fMax) continue;
        c.beginPath();
        c.arc(p.m.l + xpos(f[i]), p.m.t + ypos(shown(result.rows[1][i] + db)), 5, 0, 2 * Math.PI);
        c.stroke();
    }
    c.restore();
}

// ---- Nyquist and Nichols ----

// The loop's points: per series (H1, and H2 with a reference) {f, db, deg} or null, in the ratio of the loop margins
// (marginsShift), the unstable phase, and the nearest approach to the critical point (+1 or -1) on H1.
function loopPoints(r) {
    const rows = r.rows, f = rows[0], shift = marginsShift();
    const dual = r.reference >= 0 && r.method !== "impulse";
    const anchor = phaseAnchor(r);
    const critical = el("margins").value === "0" ? 0 : -180;
    const series = (dual ? [[1, 2], [3, 4]] : [[1, 2]]).map(([g, ph], i) => {
        const deg = i === 0 && r.unwrapped_phase_deg ? r.unwrapped_phase_deg : unwrapPhase(rows[ph], anchor);
        return f.map((fr, n) => (Number.isFinite(rows[g][n]) && Number.isFinite(deg[n]) ?
            {f: fr, db: rows[g][n] + shift, deg: deg[n]} : null));
    });
    const cx = critical === 0 ? 1 : -1;
    let nearest = null;
    for (const q of series[0]) {
        if (!q) continue;
        const m = 10 ** (q.db / 20), a = q.deg * Math.PI / 180;
        const d = Math.hypot(m * Math.cos(a) - cx, m * Math.sin(a));
        if (!nearest || d < nearest.d) nearest = {d, f: q.f};
    }
    return {series, critical, nearest, unit: gainScale(r).unit === "V/V" ? "V/V" : "FS/FS"};
}

function criticalMark(c, x, y, label) {
    c.save();
    c.strokeStyle = c.fillStyle = cssVar("--error");
    c.lineWidth = 2;
    c.beginPath();
    c.moveTo(x - 6, y); c.lineTo(x + 6, y); c.moveTo(x, y - 6); c.lineTo(x, y + 6);
    c.stroke();
    c.font = FONT;
    c.textAlign = "left"; c.textBaseline = "bottom";
    c.fillText(label, x + 5, y - 4);
    c.restore();
}

function drawPolar() {
    const p = polarPlot, kind = el("loop").value;
    if (kind === "off" || !p.visible) return;
    p.begin();
    polarMap = null;
    put(el("polar-title"), "textContent", kind === "nyquist" ? "Nyquist plot" : "Nichols plot");
    put(el("polar-range-label"), "hidden", kind !== "nyquist");
    const data = result ? loopPoints(result) : null;
    const all = data ? data.series.flat().filter(Boolean) : [];
    if (!all.length) {
        p.frame("", "");
        p.message(result ? "No point with both gain and phase" : "No measurement yet");
        putText(el("polar-cursor"), "");
        putText(el("polar-info"), "");
        return;
    }
    const {series, critical, nearest, unit} = data, c = p.ctx;
    // the view (Section 9.8): equal scales on a Nyquist plot; another kind of plot or another ratio drops it
    if (polarAxes !== null && polarAxes !== kind + " " + unit) polarZoom.reset();
    polarAxes = kind + " " + unit;
    polarZoom.equal = kind === "nyquist";
    let at;
    if (kind === "nyquist") {
        const re = q => 10 ** (q.db / 20) * Math.cos(q.deg * Math.PI / 180);
        const im = q => 10 ** (q.db / 20) * Math.sin(q.deg * Math.PI / 180);
        let r = Number(el("polar-range").value) || 0;
        if (!(r > 0)) r = niceUp(1.1 * Math.max(1.2, ...all.map(q => Math.max(Math.abs(re(q)), Math.abs(im(q))))));
        const side = Math.min(p.pw, p.ph), xr = r * p.pw / side, yr = r * p.ph / side;  // equal scales
        const view = polarZoom.view({x: [-xr, xr], y: [-yr, yr]});
        const [x0, x1] = view.x, [y0, y1] = view.y, wx = x1 - x0, wy = y1 - y0;
        const X = x => (x - x0) / wx * p.pw, Y = y => (y1 - y) / wy * p.ph;
        // a grid step of its own along each axis, the wider one with more lines
        const sx = niceStep(wx, Math.max(4, Math.round(8 * wx / Math.max(wx, wy)))), sy = niceStep(wy, 4);
        for (let x = Math.ceil(x0 / sx - 1e-9) * sx; x <= x1 + sx * 1e-9; x += sx) p.gridX(X(x), fmt(x, sx));
        for (let y = Math.ceil(y0 / sy - 1e-9) * sy; y <= y1 + sy * 1e-9; y += sy) p.gridY(Y(y), fmt(y, sy));
        at = q => [X(re(q)), Y(im(q))];
        p.clip();
        c.strokeStyle = cssVar("--text2");
        c.lineWidth = 1;
        c.setLineDash([4, 4]);
        c.beginPath();
        c.ellipse(p.m.l + X(0), p.m.t + Y(0), X(1) - X(0), Y(0) - Y(1), 0, 0, 2 * Math.PI);
        c.stroke();
        c.setLineDash([]);
        criticalMark(c, p.m.l + X(critical === 0 ? 1 : -1), p.m.t + Y(0), critical === 0 ? "+1" : "−1");
    } else {
        const degs = all.map(q => q.deg), dbs = all.map(q => q.db);
        const mid = (Math.min(...degs) + Math.max(...degs)) / 2;
        const near = critical + 360 * Math.round((mid - critical) / 360);  // the critical point nearest the curve
        let x0 = Math.min(...degs, near) - 10, x1 = Math.max(...degs, near) + 10;
        let xs = x1 - x0 > 720 ? 180 : x1 - x0 > 270 ? 90 : 45;
        x0 = Math.floor(x0 / xs) * xs;
        x1 = Math.ceil(x1 / xs) * xs;
        let y0 = Math.min(0, ...dbs), y1 = Math.max(0, ...dbs);
        let ys = niceStep(Math.max(10, y1 - y0), 6);
        y0 = Math.floor(y0 / ys) * ys;
        y1 = Math.max(Math.ceil(y1 / ys) * ys, ys);  // a step above 0 dB, so that the critical points stand clear
        if (y0 >= 0) y0 = -ys;
        const view = polarZoom.view({x: [x0, x1], y: [y0, y1]});
        if (view.xZoomed) {  // the phase in steps of 180, 90 or 45 degrees while they give enough lines, then finer
            [x0, x1] = view.x;
            const w = x1 - x0;
            xs = w > 720 ? 180 : w > 270 ? 90 : w > 135 ? 45 : niceStep(w, 6);
        }
        if (view.yZoomed) {
            [y0, y1] = view.y;
            ys = niceStep(y1 - y0, 6);
        }
        const X = d => (d - x0) / (x1 - x0) * p.pw, Y = v => (y1 - v) / (y1 - y0) * p.ph;
        for (let d = Math.ceil(x0 / xs - 1e-9) * xs; d <= x1 + xs * 1e-9; d += xs) p.gridX(X(d), fmt(d, xs));
        for (let v = Math.ceil(y0 / ys - 1e-9) * ys; v <= y1 + ys * 1e-9; v += ys) p.gridY(Y(v), fmt(v, ys));
        at = q => [X(q.deg), Y(q.db)];
        p.clip();
        for (let d = critical + 360 * Math.ceil((x0 - critical) / 360); d <= x1; d += 360)
            criticalMark(c, p.m.l + X(d), p.m.t + Y(0), fmt(d, 1) + "°");
    }
    const swept = result.method === "impulse";
    series.forEach((pts, i) => {
        c.strokeStyle = c.fillStyle = cssVar(TRACES[i]);
        c.lineWidth = 1.5;
        c.setLineDash(i === 1 ? [5, 4] : []);
        c.beginPath();
        let open = false;
        for (const q of pts) {
            if (!q) { open = false; continue; }
            const [x, y] = at(q);
            if (open) c.lineTo(p.m.l + x, p.m.t + y); else c.moveTo(p.m.l + x, p.m.t + y);
            open = true;
        }
        c.stroke();
        c.setLineDash([]);
        if (!swept && i === 0)
            for (const q of pts) {
                if (!q) continue;
                const [x, y] = at(q);
                c.beginPath(); c.arc(p.m.l + x, p.m.t + y, 2.2, 0, 2 * Math.PI); c.fill();
            }
    });
    // the first and the last frequency of H1, so that the direction of the curve reads
    const ends = series[0].filter(Boolean);
    c.fillStyle = cssVar("--text2");
    c.font = FONT;
    c.textAlign = "left"; c.textBaseline = "top";
    for (const q of [ends[0], ends[ends.length - 1]]) {
        const [x, y] = at(q);
        c.fillText(hzText(q.f), p.m.l + x + 4, p.m.t + y + 3);
    }
    polarMap = {pts: series[0].map(q => (q ? at(q) : null))};
    const q = cursor !== null ? series[0][cursor] : null;
    if (q) {
        const [x, y] = at(q);
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1.5;
        c.beginPath(); c.arc(p.m.l + x, p.m.t + y, 5, 0, 2 * Math.PI); c.stroke();
        const m = 10 ** (q.db / 20), a = q.deg * Math.PI / 180;
        const values = kind === "nyquist" ?
            `Re ${fnum(m * Math.cos(a), 3, 4, true)}, Im ${fnum(m * Math.sin(a), 3, 4, true)} ${unit}` :
            `${fnum(q.db, 4, 2, true)} dB, ${fnum(q.deg, 4, 1, true)}°`;
        putHtml(el("polar-cursor"), cursorHz(q.f, Engineering.spacingAt(result.rows[0], cursor)) + ", " + values);
    } else putText(el("polar-cursor"), "");
    put(el("polar-cursor"), "title", el("polar-cursor").textContent);
    p.unclip();
    if (kind === "nyquist") p.frame("Re, " + unit, "Im, " + unit);
    else p.frame("°", "dB");
    const info = nearest ? `Nearest to ${critical === 0 ? "+1" : "−1"}: ${nearest.d.toFixed(3)} at ` +
        `${hzText(nearest.f)}, sensitivity peak ${(-20 * Math.log10(nearest.d)).toFixed(2)} dB` : "";
    putText(el("polar-info"), info);
    put(el("polar-info"), "title", info);
}

// The Nyquist pop-up's curves (nyquistUi; framework_plan.md, Section 144.7): each measurement shown in the history, the
// one picked last on top, as the magnitude plot draws it: its gain as the 1k Norm switch shows it (shownResult) in the
// gain's units (gainScale), or over the reference marked (relativeTo); H2 dashed beside H1 for a stepped run with a
// reference input; then the curve fit's response of the one picked last (fitOverlay), dashed in the text's colour. Each
// point is Re = 10^(G/20) cos φ, Im = 10^(G/20) sin φ from its gain G in dB and phase φ in degrees (the phase as
// measured: its wrapping changes neither). The page's cursor counts the points of H1 of the one picked last, whose
// marks of the decades carry their frequencies; a stepped run's H1 has a dot at each point, as on the panel.
function nyquistCurves() {
    const last = FraHistory.last();
    if (!result || !last) return [];
    const relative = relativeOn(), curve = relative ? refCurve() : null;
    const entries = FraHistory.shown().filter(e => e !== last).concat([last]);
    const parts = (db, deg) => {
        const re = [], im = [];
        db.forEach((g, n) => {
            const ok = Number.isFinite(g) && Number.isFinite(deg[n]);
            const m = ok ? 10 ** (g / 20) : 0, a = ok ? deg[n] * Math.PI / 180 : 0;
            re.push(ok ? m * Math.cos(a) : null);
            im.push(ok ? m * Math.sin(a) : null);
        });
        return {re, im};
    };
    const curvesOf = (r, colour, picked, fitted) => {
        const f = r.rows[0], stepped = !fitted && r.method !== "impulse";
        // a dot at each point of a stepped sine, none at an external result's FFT bins, often thousands, which the
        // plots draw as lines (framework_plan.md, Section 176.12)
        const dotted = stepped && !r.external;
        if (relative) {
            const rel = relativeTo(r, curve);
            return [{f, ...parts(rel.db, rel.deg), colour, dash: fitted, dots: dotted, main: picked, labelled: picked}];
        }
        const dual = stepped && r.reference >= 0, sc = gainScale(r);
        return (dual ? [[1, 2], [3, 4]] : [[1, 2]]).map(([g, ph], i) => ({
            f, ...parts(r.rows[g].map(v => (Number.isFinite(v) ? v + sc.db : null)), r.rows[ph]), colour,
            dash: fitted || i === 1, dots: dotted && i === 0, main: picked && i === 0, labelled: picked && i === 0,
        }));
    };
    // a fit of the list solid inside its band and dashed or not drawn outside it, as on the plots (splitFit); its
    // solid part is the one the cursor counts and that carries the decades' labels
    const bandSplit = (r, list) => {
        const band = FraFit.math.entryBand(r);
        if (!band) return list;
        return list.flatMap(c => {
            const re = FraFit.math.splitAtBand(c.f, c.re, band), im = FraFit.math.splitAtBand(c.f, c.im, band);
            const solid = {...c, re: re.inside, im: im.inside};
            return fitUi.beyond() ? [{...c, re: re.outside, im: im.outside, dash: true, dots: false, main: false,
                                      labelled: false}, solid] : [solid];
        });
    };
    const out = entries.flatMap(e => {
        const r = shownResult(e);
        return bandSplit(r, curvesOf(r, cssVar(historyColourVar(e.id)), e === last, false));
    });
    const fitted = fitOverlay(last);
    if (fitted) out.push(...curvesOf(fitted.result, cssVar("--text"), false, true));
    const main = out.find(c => c.main);
    nyquistReach = main ? main.re.concat(main.im).reduce((a, v) => (Number.isFinite(v) ? Math.max(a, Math.abs(v)) : a), 0) : 1;
    return out;
}

// The unit of the pop-up's axes, as the magnitude plot's on its Linear scale: × Ref with a measurement marked Ref, else
// the gain's unit, FS/FS under full scale (FS for the waveform an external trigger caught on one input).
function nyquistUnit() {
    if (relativeOn()) return "× Ref";
    const waveform = !!result && result.excitation === 6 && (result.reference ?? -1) < 0;
    return gainScale(result).unit || (waveform ? "FS" : "FS/FS");
}

// The pop-up's readout at the page's cursor: the measurement's number when several are shown, H1 for a run with a
// reference input, the frequency, the real and imaginary parts in the axes' unit, then the point's gain and phase. The
// parts take four significant digits at the main curve's reach, the same at every point, so that the line holds still.
function nyquistReadout(n, q) {
    const last = FraHistory.last(), relative = relativeOn();
    const several = !!last && FraHistory.shown().some(e => e !== last);
    const dual = !relative && result.reference >= 0 && result.method !== "impulse";
    const lead = nyquistReach > 0 ? Math.floor(Math.log10(nyquistReach)) : 0;
    const dec = Math.max(0, Math.min(9, 3 - lead)), int = Math.max(1, lead + 1);
    const db = 20 * Math.log10(Math.hypot(q.re, q.im)), deg = Math.atan2(q.im, q.re) * 180 / Math.PI;
    return (several ? "#" + last.no + " " : "") + (dual ? "H1 " : "") +
        cursorHz(q.f, Engineering.spacingAt(result.rows[0], n)) + ", Re " + fnum(q.re, int, dec, true) +
        ", Im " + fnum(q.im, int, dec, true) + " " + nyquistUnit() + ", " + fnum(db, 4, 2, true) + " " +
        (relative ? "dB re Ref" : gainScale(result).dbUnit) + ", " + fnum(deg, 3, 1, true) + "°";
}

// A fit of the list (Add to the list keeps its band; framework_plan.md, Section 146.5, cases 1a and 3c): each of its
// series drawn solid inside its band, with its markers, and outside it dashed without markers while the curve fit's
// dialog says so (fitUi.beyond()), else not at all. The dashed parts set no range and leave the readout to the solid
// part, which reads the whole curve while the dashed parts are drawn. Other entries are left as they are.
function splitFit(r, list) {
    const band = FraFit.math.entryBand(r);
    if (!band) return list;
    const beyond = fitUi.beyond();
    return list.flatMap(s => {
        const {inside, outside} = FraFit.math.splitAtBand(s.f, s.v, band);
        const solid = {...s, v: inside, readoutV: beyond ? s.v : inside};
        return beyond ? [{...s, v: outside, dash: true, hollow: false, swept: true, readout: false, domain: false},
                         solid] : [solid];
    });
}

// The band shaded on the magnitude, phase and group-delay plots (Section 146.5, case 2a): that of the fit of the list
// picked last, in its colour; else that of the curve fit dialog's table while it is drawn on the plots (fitted, from
// fitOverlay), in the text's colour; null without one, or where the band holds every frequency of its measurement.
function shadedBand(last, fitted) {
    if (!last) return null;
    const own = FraFit.math.entryBand(last.result);
    const band = own || (fitted && fitted.band ? fitted.band : null);
    if (!band) return null;
    const f = (last.result.rows[0] || []).filter(x => x > 0);
    if (f.length && band[0] <= Math.min(...f) && band[1] >= Math.max(...f)) return null;
    return {lo: band[0], hi: band[1], colour: own ? cssVar(historyColourVar(last.id)) : cssVar("--text")};
}

// The frequencies the gate distorts on an impulse method's gated curve (fra_impulse_review.md, finding 1, option D):
// where the gate alone moves a path that only delays the signal by more than 0.1 dB or 1 degree (the user's choice),
// as spans [lo, hi] in Hz (gateErrorSpans, fra_math.js); none for a result without the gate's error.
const GATE_ERROR_DB = 0.1, GATE_ERROR_DEG = 1;
function gateErrorSpansOf(r) {
    if (!r || r.method !== "impulse" || !Array.isArray(r.gate_error_db) || !Array.isArray(r.gate_error_deg)) return [];
    return gateErrorSpans(r.rows[0], r.gate_error_db, r.gate_error_deg, GATE_ERROR_DB, GATE_ERROR_DEG);
}

function drawResponse(due) {
    const margins = marginsNow();
    // The gain in the units chosen (Section 22.6; Eq. 82): 20 log10(ratio) added to the gain rows, H1 and H2 alike,
    // the phase unchanged. Its unit names what it is in, "dB re FS/FS" where a factor is missing.
    const scale = gainScale(result);
    // The magnitude's scale (the Scale list; interfaces.md, Section 13): in dB, or linear as the ratio |H| = 10^(dB/20)
    // in the gain's own unit, FS/FS under full scale (FS for the waveform an external trigger caught on one input)
    const linear = el("mag-scale")?.value === "lin";
    const waveform = !!result && result.excitation === 6 && (result.reference ?? -1) < 0;
    const linearUnit = scale.unit || (waveform ? "FS" : "FS/FS");
    const shownMag = linear ? v => (Number.isFinite(v) ? 10 ** (v / 20) : v) : v => v;
    plots.find(item => item.id === "magnitude").unit = linear ? linearUnit : scale.dbUnit;
    showMarginsInfo(margins);

    // Only the cursor request may replay a prepared plot. Every ordinary request
    // for this plot wins when requests coalesce, including new partial results,
    // history, fit, calibration, theme, phase and minimum-phase reply changes.
    // Keep the home domain and the already scaled delay values together.
    function prepare(item, p) {
        if (!result) {
            p.frame("Hz", item.unit);
            p.message(FraHistory.list().length ? "No measurement shown: pick one in the list" : "No measurement yet");
            putText(item.readout, "");
            put(item.readout, "title", "");
            return null;
        }
        const swept = result.method === "impulse";
        const distortion = item.id === "distortion";
        // a synchronised sweep's harmonics on their own frequencies (Section 13.3); the cursor at the nearest of them
        const src = distortion && swept ? harmonicsShown() : result;
        if (!src) {
            p.frame("Hz", item.unit);
            putText(item.readout, "");
            put(item.readout, "title", "");
            return null;
        }
        const rows = src.rows;
        const frequencies = rows[0];
        const dual = result.reference >= 0 && !swept;
        const phase = item.id === "phase";
        const phaseKind = (phase || item.id === "delay") ? (el("phase-kind")?.value || "measured") : "measured";
        const wrapped = phase && el("wrap-phase").checked;
        const delay = item.id === "delay";
        const mpSmooth = Number(el("smooth")?.value || 0);
        const smooth = item.id === "magnitude" || delay ? mpSmooth : 0;
        if (delay && el("delay-title")) {
            const titles = {measured: "Group delay", both: "Group delay (with min)",
                            min: "Minimum group delay", excess: "Excess group delay"};
            putText(el("delay-title"), titles[phaseKind] || "Group delay");
        }
        const maybeWrap = arr => (wrapped ? arr.map(x => (Number.isFinite(x) ? wrap180(x) : null)) : arr);
        const maybeSmoothGd = (f, arr) => (smooth > 0 ? smoothFractionalOctaveLinear(f, arr, smooth) : arr);
        // The series to draw, each {f, v, colour, dash, hollow, label, swept}. The magnitude, the phase and the group
        // delay draw every measurement shown in the history (Section 30.6), in its colour, H2 dashed beside H1, the one
        // picked last on top; with a measurement marked Ref, each measurement's H1 relative to it instead, the
        // magnitude in dB re Ref or, with Scale on Linear, as x Ref (the group delay of the phase difference). The
        // other plots draw the measurement picked last, in their own colours.
        const multi = item.id === "magnitude" || phase || delay;
        const relative = multi && relativeOn();
        const curve = relative ? refCurve() : null;
        const last = FraHistory.last();
        const entries = multi ? FraHistory.shown().filter(e => e !== last).concat(last ? [last] : []) : [];
        const several = entries.length > 1;
        let series, band = null;
        if (multi) {
            // one measurement's series; fitted: the curve fit's response over the measurement picked last
            // (fra_fit.js), dashed in the text's colour without markers, on top of the measurements
            const seriesOf = (r, colour, tag, fitted) => {
                // an external result has a value at every FFT bin, often thousands: drawn as lines, no markers
                const f = r.rows[0], rSwept = fitted || r.method === "impulse" || !!r.external;
                if (relative) {
                    const rel = relativeTo(r, curve);
                    if ((phase || delay) && phaseKind !== "measured") {
                        const magForMp = mpSmooth > 0 ? smoothFractionalOctave(f, rel.db, mpSmooth) : rel.db;
                        const measCont = rel.degCont || unwrapPhase(rel.deg, -1);
                        const mp = minPhaseFor(r, tag + (fitted ? "fit" : "rel"), 0, magForMp, measCont, mpSmooth,
                                               "r" + (FraHistory.ref()?.id ?? ""));
                        const out = [];
                        if (phase) {
                            if (phaseKind === "both")
                                out.push({f, v: rel.deg, colour, dash: fitted, hollow: false, label: tag, swept: rSwept});
                            if (mp?.ok && (phaseKind === "both" || phaseKind === "min") && Array.isArray(mp.min_phase_deg))
                                out.push({f, v: maybeWrap(mp.min_phase_deg), colour, dash: phaseKind === "both" || fitted,
                                          hollow: false, label: tag + "min ", swept: phaseKind === "both" || rSwept});
                            if (mp?.ok && phaseKind === "excess" && Array.isArray(mp.excess_phase_deg))
                                out.push({f, v: maybeWrap(mp.excess_phase_deg), colour, dash: fitted, hollow: false,
                                          label: tag + "exc ", swept: rSwept});
                        } else {
                            if (phaseKind === "both") {
                                const v = maybeSmoothGd(f, rel.degCont ? groupDelay(f, rel.degCont, true) : groupDelay(f, rel.deg));
                                out.push({f, v, colour, dash: fitted, hollow: false, label: tag, swept: rSwept});
                            }
                            if (mp?.ok && (phaseKind === "both" || phaseKind === "min") && Array.isArray(mp.min_gd_s))
                                out.push({f, v: maybeSmoothGd(f, mp.min_gd_s), colour, dash: phaseKind === "both" || fitted,
                                          hollow: false, label: tag + "min ", swept: phaseKind === "both" || rSwept});
                            if (mp?.ok && phaseKind === "excess" && Array.isArray(mp.excess_gd_s))
                                out.push({f, v: maybeSmoothGd(f, mp.excess_gd_s), colour, dash: fitted, hollow: false,
                                          label: tag + "exc ", swept: rSwept});
                        }
                        return out;
                    }
                    let v;
                    if (phase) v = rel.deg;
                    else if (delay) {
                        v = rel.degCont ? groupDelay(f, rel.degCont, true) : groupDelay(f, rel.deg);
                        if (smooth > 0) v = smoothFractionalOctaveLinear(f, v, smooth);
                    } else {
                        v = smooth > 0 ? smoothFractionalOctave(f, rel.db, smooth) : rel.db;
                        // Scale on Linear: the ratio |H| / |H_ref| = 10^(dB / 20), after the smoothing in dB
                        if (linear) v = v.map(x => (Number.isFinite(x) ? 10 ** (x / 20) : null));
                    }
                    return [{f, v, colour, dash: fitted, hollow: false, label: tag, swept: rSwept}];
                }
                // H2 (and H_r) beside H1 decided from the method alone: an external result, drawn as lines (rSwept),
                // has both (framework_plan.md, Section 176.12); a fit and an impulse method draw one curve
                const rDual = r.reference >= 0 && !fitted && r.method !== "impulse", sc = gainScale(r);
                const anchorR = phaseAnchor(r, f);
                return item.rows.slice(0, rDual ? (hasHr(r) ? 3 : 2) : 1).flatMap((row, i) => {
                    const chTag = tag + (rDual ? ESTIMATOR_TAGS[i] : "");
                    // the line beside H1's solid one: H2 dashed, H_r dotted (HR_DASH); `dashed` dashes every curve (a
                    // fit, the minimum phase drawn with the measured)
                    const dashOf = dashed => (dashed || i === 1 ? true : i === 2 ? HR_DASH : false);
                    if ((phase || delay) && phaseKind !== "measured") {
                        const rawMag = r.rows[[1, 3, 13][i]];
                        const magForMp = mpSmooth > 0 ? smoothFractionalOctave(f, rawMag, mpSmooth) : rawMag;
                        const cont = i === 0 ? continuousPhase(r) : null;
                        const measCont = cont || unwrapPhase(r.rows[row], anchorR);
                        const mp = (i === 0 || phaseKind !== "both")
                            ? minPhaseFor(r, tag + (fitted ? "fit" : "m"), i, magForMp, measCont, mpSmooth, "a")
                            : null;
                        const out = [];
                        if (phase) {
                            if (phaseKind === "both") {
                                const mv = wrapped ? r.rows[row] : (i === 0 && r.unwrapped_phase_deg ? r.unwrapped_phase_deg : measCont);
                                out.push({f, v: mv, colour, dash: dashOf(fitted), hollow: !fitted && i > 0,
                                          square: i === 2, label: chTag, swept: rSwept});
                            }
                            if (mp?.ok && (phaseKind === "both" || phaseKind === "min") && Array.isArray(mp.min_phase_deg))
                                out.push({f, v: maybeWrap(mp.min_phase_deg), colour, dash: dashOf(phaseKind === "both" || fitted),
                                          hollow: !fitted && phaseKind !== "both" && i > 0, square: i === 2,
                                          label: chTag + "min ", swept: phaseKind === "both" || rSwept});
                            if (mp?.ok && phaseKind === "excess" && Array.isArray(mp.excess_phase_deg))
                                out.push({f, v: maybeWrap(mp.excess_phase_deg), colour, dash: dashOf(fitted),
                                          hollow: !fitted && i > 0, square: i === 2, label: chTag + "exc ", swept: rSwept});
                        } else {
                            if (phaseKind === "both") {
                                const mv = maybeSmoothGd(f, cont ? groupDelay(f, cont, true) : groupDelay(f, r.rows[row]));
                                out.push({f, v: mv, colour, dash: dashOf(fitted), hollow: !fitted && i > 0,
                                          square: i === 2, label: chTag, swept: rSwept});
                            }
                            if (mp?.ok && (phaseKind === "both" || phaseKind === "min") && Array.isArray(mp.min_gd_s))
                                out.push({f, v: maybeSmoothGd(f, mp.min_gd_s), colour, dash: dashOf(phaseKind === "both" || fitted),
                                          hollow: !fitted && phaseKind !== "both" && i > 0, square: i === 2,
                                          label: chTag + "min ", swept: phaseKind === "both" || rSwept});
                            if (mp?.ok && phaseKind === "excess" && Array.isArray(mp.excess_gd_s))
                                out.push({f, v: maybeSmoothGd(f, mp.excess_gd_s), colour, dash: dashOf(fitted),
                                          hollow: !fitted && i > 0, square: i === 2, label: chTag + "exc ", swept: rSwept});
                        }
                        return out;
                    }
                    let v;
                    if (delay) {  // seconds, from the phase (fra_math.js); smoothed as the magnitude is
                        // H1 from the phase the gateway unwrapped on its dense grid, taken as it is, so that a step
                        // of more than half a turn between displayed points keeps its turns (finding 2)
                        const cont = i === 0 ? continuousPhase(r) : null;
                        v = cont ? groupDelay(f, cont, true) : groupDelay(f, r.rows[row]);
                        if (smooth > 0) v = smoothFractionalOctaveLinear(f, v, smooth);
                    } else if (phase && !wrapped) {
                        v = i === 0 && r.unwrapped_phase_deg ? r.unwrapped_phase_deg : unwrapPhase(r.rows[row], anchorR);
                    } else if (phase) {
                        v = r.rows[row];
                    } else {
                        // a constant in dB commutes with the smoothing, a weighted mean of powers, so it may come first;
                        // the linear scale converts after the smoothing, which works in dB
                        const values = sc.db !== 0 ? r.rows[row].map(x => (Number.isFinite(x) ? x + sc.db : x)) : r.rows[row];
                        v = smooth > 0 ? smoothFractionalOctave(f, values, smooth) : values;
                        if (linear) v = v.map(shownMag);
                    }
                    return [{f, v, colour, dash: dashOf(fitted), hollow: !fitted && i > 0, square: i === 2,
                             label: chTag, swept: rSwept}];
                });
            };
            // a fit of the list drawn solid inside the band it was fitted over and dashed or not at all outside it
            // (splitAtBand; framework_plan.md, Section 146.5)
            series = entries.flatMap(entry => {
                const r = shownResult(entry);
                return splitFit(r, seriesOf(r, cssVar(historyColourVar(entry.id)), several ? "#" + entry.no + " " : "",
                                            false));
            });
            const fitted = fitOverlay(last);
            if (fitted) series.push(...seriesOf(fitted.result, cssVar("--text"), fitted.label + " ", true));
            band = shadedBand(last, fitted);
        } else {
            const rowIndices = distortion ? item.rows.filter(r => r < rows.length) : item.rows.slice(0, dual ? 2 : 1);
            // a plot of one trace (the SNR, the coherence) in the colour of the measurement picked last, its square in
            // the list (the user's choice); the distortion plot's traces keep their own colours, one per harmonic
            const own = (item.id === "snr" || item.id === "coherence" || item.id === "drive") && last ?
                cssVar(historyColourVar(last.id)) : null;
            // an external result's FFT bins, often thousands, as a line without markers, as the magnitude draws
            // them (framework_plan.md, Section 176.12)
            const lines = swept || !!result.external;
            series = rowIndices.map((row, i) => ({
                f: frequencies, v: (item.id === "snr" ? snrValues(result) : rows[row]) ?? [],  // a row it lacks: none
                colour: own ?? cssVar(TRACES[i]), dash: !distortion && i === 1, hollow: i === 1, swept: lines,
                label: item.labels ? item.labels[i] : (dual && rowIndices.length > 1 ? "H" + (i + 1) + " " : ""),
            }));
            if (item.id === "drive") {
                // the automatic level's marks (Section 143.7): a ring in the warning colour where a point was kept
                // outside the band, a dot in the error colour where it was left out, its input still clipped; each
                // a series of its one point, drawn as its marker with no line to the next
                const marks = autoMarks(result) ?? [], drive = rows[11] ?? [];
                for (const [n, m] of marks.entries())
                    if (m >= 1 && m <= 4 && Number.isFinite(drive[n]))
                        series.push({f: [frequencies[n]], v: [drive[n]],
                                     colour: cssVar(m === 4 ? "--error" : "--warning"), dash: false,
                                     hollow: m !== 4, swept, label: ""});
            }
        }
        if (phase) item.unit = relative ? "° re Ref" : "°";
        else if (item.id === "magnitude" && relative) item.unit = linear ? "× Ref" : "dB re Ref";
        const linearMag = linear && item.id === "magnitude" && !relative;
        const limited = item.id === "magnitude" && !relative && !!limits;  // limit lines on the magnitude
        let yScale = 1;  // the y axis's unit in its base unit: the group delay's ms or µs in seconds
        if (delay) {
            const largest = series.reduce((a, s) => s.v.reduce((b, v) => (Number.isFinite(v) ? Math.max(b, Math.abs(v)) : b), a), 0);
            const timeAxis = Engineering.time(largest || 1e-6);
            item.unit = timeAxis.unit;
            yScale = timeAxis.scale;
            for (const s of series) s.v = s.v.map(v => (Number.isFinite(v) ? v / timeAxis.scale : null));
        }
        // a sweep's 2nd harmonic's noise floor (Eq. 172), drawn dashed with the harmonics and inside the plot's range
        const noise = distortion && swept ? src.rows[11] : null;
        // the frequencies of every measurement shown, so that the stacked plots share them (Section 9.8)
        const spans = FraHistory.shown().map(e => e.result).concat([result]).map(r => freqSpan(r, r.method === "impulse"));
        const spanLo = Math.min(...spans.map(s => s[0])), spanHi = Math.max(...spans.map(s => s[1]));
        const limitValues = limited ? limits.f.flatMap((fr, k) => (fr >= spanLo && fr <= spanHi ?
            [limits.upper[k], limits.lower[k]] : [])).map(v => (v === null ? v : shownMag(v))) : [];
        // a fit's dashed parts outside its band set no range: an extrapolated model can stray far from the data
        const values = series.filter(s => s.domain !== false).flatMap(s => s.v).concat(noise || [])
            .concat(limitValues).filter(Number.isFinite);
        if (distortion && swept && !series.some(s => s.v.some(Number.isFinite))) {
            p.frame("Hz", item.unit);
            p.message(src.message || "No harmonics read in this band");
            putText(item.readout, "");
            put(item.readout, "title", "");
            return null;
        }
        if ((phase || delay) && phaseKind !== "measured" && !series.some(s => s.v.some(Number.isFinite))) {
            p.frame("Hz", item.unit);
            p.message(minPhasePending.size ? "Computing minimum phase…" : "Minimum phase unavailable");
            putText(item.readout, "");
            put(item.readout, "title", "");
            return null;
        }
        const [homeMin, homeMax] = [spanLo, spanHi];
        let domain = wrapped ? [-180, 180] : item.limits;
        let dy = wrapped ? 90 : 0.25;
        if (item.id === "snr") {
            // The SNR's own scale (the user's choice), so that runs compare: 0 dB at the bottom, where the response
            // equals its noise, lower only for points below it (down to the -30 dB of "no response above the noise",
            // which then sits a step above the bottom); the top the next multiple of 10 dB above the highest point, at
            // least 40 dB; a grid every 10 dB, every 20 dB past a span of 100 dB.
            const low = values.length ? Math.min(...values) : 0, high = values.length ? Math.max(...values) : 0;
            const bottom = low >= 0 ? 0 : 10 * Math.floor((low - 1e-3) / 10);
            const top = Math.max(40, 10 * Math.floor(high / 10) + 10);
            domain = [bottom, top];
            dy = top - bottom > 100 ? 20 : 10;
        }
        if (linearMag) {
            // The linear magnitude from 0, so that heights compare as ratios, to the grid step above the highest point
            // with 2 % to spare; a zoom on y shows the detail
            const top = values.length ? Math.max(...values) : 1;
            dy = niceStep(top > 0 ? 1.02 * top : 1, 5);
            domain = [0, Math.max(dy, Math.ceil(1.02 * top / dy - 1e-9) * dy)];
        }
        if (!domain) {
            const bottom = values.length ? Math.min(...values) : -10;
            const top = values.length ? Math.max(...values) : 0;
            // The magnitude's span may shrink to 0.2 dB, so that a flat interface's response shows its ripple (the
            // user's choice); a curve flatter than that sits in the middle of +-0.1 dB. The other plots keep 10.
            const mag = item.id === "magnitude", minSpan = mag ? 0.2 : 10;
            const padding = phase ? Math.max(2.5, (90 - top + bottom) / 2) :
                mag ? Math.min(0.1, Math.max(0.01, 0.05 * (top - bottom))) : 0.1;
            dy = niceStep(Math.max(minSpan, top - bottom + 2 * padding), 5);
            domain = [Math.floor((bottom - padding) / dy) * dy, Math.ceil((top + padding) / dy) * dy];
            if (domain[1] - domain[0] < minSpan - dy / 100) {  // centred on the grid step nearest the curve's middle
                const mid = Math.round((top + bottom) / 2 / dy) * dy;
                domain = [mid - minSpan / 2, mid + minSpan / 2];
                if (domain[0] > bottom - padding) domain[0] -= dy;  // a step more where the curve would touch an edge
                if (domain[1] < top + padding) domain[1] += dy;
            }
        }
        return {result, frequencies, series, phase, delay, wrapped, phaseKind, relative, last, band,
                limited, linearMag, noise, homeMin, homeMax, yScale, domain, dy, unit: item.unit};
    }

    for (const item of plots) {
        const refresh = due.has(item.id);
        if (!refresh && !due.has("frequencyCursor")) continue;
        const p = item.plot;
        if (!p.visible) { item.prepared = null; continue; }
        p.begin();
        if (refresh || !item.prepared || item.prepared.result !== result) item.prepared = prepare(item, p);
        if (!item.prepared) continue;
        const {frequencies, series, phase, delay, wrapped, phaseKind, relative, last, band, limited,
               linearMag, noise, homeMin, homeMax, yScale, dy, unit} = item.prepared;
        item.unit = unit;
        let domain = item.prepared.domain;
        const at = cursor === null || frequencies === result.rows[0] ? cursor :
            nearestFrequency(frequencies, result.rows[0][cursor]);
        // The view (Section 9.8): the frequencies shared by the plots of the group, y of this plot alone, in its base
        // unit (the group delay's in seconds, so that a view outlives a change between ms and µs). Another unit on y,
        // or the phase wrapped or not, drops the y view.
        const yAxis = delay ? "s:" + phaseKind : item.unit + (wrapped ? " wrapped" : "") + (phase ? ":" + phaseKind : "");
        if (item.yAxis !== undefined && item.yAxis !== yAxis) p.zoom.reset("y");
        item.yAxis = yAxis;
        const view = p.zoom.view({x: [homeMin, homeMax], xlog: true, y: domain.map(v => v * yScale)});
        const [fMin, fMax] = view.x;
        if (view.yZoomed) domain = view.y.map(v => v / yScale);
        const lo = Math.log10(fMin), hi = Math.log10(fMax);
        const xpos = f => p.pw * (Math.log10(f) - lo) / (hi - lo);
        const ypos = value => p.ph * (domain[1] - value) / (domain[1] - domain[0]);
        if (view.xZoomed) {
            for (const [f, label] of zoomFrequencyTicks(fMin, fMax, p.pw / (hi - lo))) p.gridX(xpos(f), label);
        } else {
            for (let decade = Math.floor(lo); decade <= Math.ceil(hi); decade += 1) {
                for (const multiple of [1, 2, 5]) {
                    const f = multiple * 10 ** decade;
                    if (f >= fMin && f <= fMax) {
                        const label = logFrequencyLabel(f, p.pw / (hi - lo));
                        p.gridX(xpos(f), label);
                    }
                }
            }
        }
        if (view.yZoomed) {
            const ticks = linearTicks(domain[0], domain[1], 5);
            for (const value of ticks.values) p.gridY(ypos(value), fmt(value, ticks.step));
        } else {
            for (let value = domain[0]; value <= domain[1] + dy / 100; value += dy)
                p.gridY(ypos(value), item.unit === "γ²" ? String(Math.round(100 * value) / 100) : fmt(value, dy));
        }
        p.clip();
        const c = p.ctx;
        // the band of the fit picked (shadedBand), behind the curves: a light fill in its colour with its edges
        if (band && band.hi > fMin && band.lo < fMax) {
            const x0 = p.m.l + xpos(Math.max(band.lo, fMin)), x1 = p.m.l + xpos(Math.min(band.hi, fMax));
            c.save();
            c.fillStyle = c.strokeStyle = band.colour;
            c.globalAlpha = 0.13;
            c.fillRect(x0, p.m.t, x1 - x0, p.ph);
            c.globalAlpha = 0.55;
            c.lineWidth = 1;
            c.beginPath();
            for (const [f, x] of [[band.lo, x0], [band.hi, x1]])
                if (f >= fMin && f <= fMax) { c.moveTo(x + 0.5, p.m.t); c.lineTo(x + 0.5, p.m.t + p.ph); }
            c.stroke();
            c.restore();
        }
        // the frequencies the gate distorts on the measurement picked last (gateErrorSpansOf), behind the curves in grey
        if ((item.id === "magnitude" || phase) && last) {
            const spans = gateErrorSpansOf(shownResult(last)).filter(([lo, hi]) => hi > fMin && lo < fMax);
            if (spans.length) {
                c.save();
                c.fillStyle = cssVar("--text");
                c.globalAlpha = 0.1;
                for (const [lo, hi] of spans) {
                    const x0 = p.m.l + xpos(Math.max(lo, fMin)), x1 = p.m.l + xpos(Math.min(hi, fMax));
                    c.fillRect(x0, p.m.t, x1 - x0, p.ph);
                }
                c.restore();
            }
        }
        if (limited) drawLimits(p, xpos, ypos, fMin, fMax, shownMag);
        for (const s of series) {
            c.strokeStyle = c.fillStyle = s.colour;
            c.lineWidth = 1.5;
            // a pattern of its own (H_r's dots, HR_DASH), the common dashes, or a solid line
            c.setLineDash(Array.isArray(s.dash) ? s.dash : s.dash ? [5, 4] : []);
            c.beginPath();
            let previous = null;
            let previousX = 0;
            for (const [n, value] of s.v.entries()) {
                if (!Number.isFinite(value)) {
                    previous = null;
                    continue;
                }
                const x = p.m.l + xpos(s.f[n]), y = p.m.t + ypos(value);
                const jump = value - previous;
                if (previous === null) {
                    c.moveTo(x, y);
                } else {
                    if (wrapped && Math.abs(jump) > 180) {
                        const edge = jump > 0 ? -180 : 180;
                        const step = jump + 2 * edge;
                        const fraction = step === 0 ? 0.5 : (edge - previous) / step;
                        const crossing = previousX + fraction * (x - previousX);
                        c.lineTo(crossing, p.m.t + ypos(edge));
                        c.moveTo(crossing, p.m.t + ypos(-edge));
                    }
                    c.lineTo(x, y);
                }
                previous = value;
                previousX = x;
            }
            c.stroke();
            c.setLineDash([]);
            if (s.swept) continue;
            for (const [n, value] of s.v.entries()) {
                if (!Number.isFinite(value)) continue;
                c.beginPath();
                const mx = p.m.l + xpos(s.f[n]), my = p.m.t + ypos(value);
                // H_r's squares, 6 px a side, about the hollow circle's 7 px across (a design choice of the build)
                if (s.square) c.rect(mx - 3, my - 3, 6, 6);
                else c.arc(mx, my, s.hollow ? 3.5 : 2.7, 0, 2 * Math.PI);
                if (s.hollow) c.stroke();
                else c.fill();
            }
        }
        if (noise) {
            c.strokeStyle = cssVar("--text2");
            c.lineWidth = 1.5;
            c.setLineDash([5, 4]);
            c.beginPath();
            let open = false;
            for (const [n, value] of noise.entries()) {
                if (!Number.isFinite(value)) { open = false; continue; }
                const x = p.m.l + xpos(frequencies[n]), y = p.m.t + ypos(value);
                if (open) c.lineTo(x, y); else c.moveTo(x, y);
                open = true;
            }
            c.stroke();
            c.setLineDash([]);
        }
        if (margins && !relative && (item.id === "magnitude" || phase))
            drawMargins(p, item, margins, xpos, ypos, domain, linearMag ? shownMag(marginsUnity()) : marginsUnity());
        if (at !== null && at < frequencies.length) {
            const x = p.m.l + xpos(frequencies[at]);
            c.strokeStyle = cssVar("--frame");
            c.lineWidth = 1;
            c.beginPath();
            c.moveTo(x, p.m.t);
            c.lineTo(x, p.m.t + p.ph);
            c.stroke();
            // a linear magnitude with three significant digits at the axis's top, at least two decimals
            const dec = linearMag ? Math.min(8, Math.max(2, 2 - Math.floor(Math.log10(domain[1])))) : 2;
            // each series at the frequency nearest the cursor's, on its own frequencies; a fit of the list once, its
            // values as drawn (readoutV: the whole curve while its outside is drawn, else its band's)
            const val = series.filter(s => s.readout !== false).map(s => {
                const k = s.f === frequencies ? at : nearestFrequency(s.f, frequencies[at]);
                const value = (s.readoutV || s.v)[k];
                return s.label + fnum(Number.isFinite(value) ? value : null, 4, dec, true);
            });
            if (noise) val.push("noise " + fnum(Number.isFinite(noise[at]) ? noise[at] : null, 4, 2, true));
            // the drive with its unit, then how the automatic level ended the point (the marks' series repeat it)
            if (item.id === "drive") {
                val.length = 1;
                val[0] += " " + item.unit;
                const mark = autoMarks(result)?.[at];
                if (Number.isFinite(mark)) val.push(ScmAutoLevel.MARKS[mark] ?? "");
            }
            // fixed-width fields (interfaces.md, Section 9): hertz with at least one decimal, values with two, "-" where a
            // point has no value; the unit once, after the last value, which all share (ui_audit.md, FRA-18)
            putHtml(item.readout, cursorHz(frequencies[at], Engineering.spacingAt(frequencies, at)) +
                    ", " + val.join(", ") + (item.id === "drive" ? "" : " " + item.unit));
            put(item.readout, "title", item.readout.textContent);
        } else { putText(item.readout, ""); put(item.readout, "title", ""); }
        p.unclip();
        p.frame("Hz", item.unit);
    }
}

for (const {plot} of plots) {
    plot.canvas.addEventListener("pointermove", event => {
        if (!result || plot.zoom.drag) return;
        const fraction = (event.offsetX - plot.m.l) / plot.pw;
        const frequencies = result.rows[0];
        const [fLo, fHi] = plot.zoom.last ? plot.zoom.last.x : freqSpan(result, result.method === "impulse");
        const lo = Math.log10(fLo), hi = Math.log10(fHi);
        const target = lo + fraction * (hi - lo);
        const next = nearestFrequency(frequencies, target, true);
        if (next === cursor) return;
        moveCursor(next);
    });
    plot.canvas.addEventListener("pointerleave", () => moveCursor(null));
}

function connect() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(protocol + "//" + location.host + "/ws");
    (globalThis.scmSockets ||= []).push(socket);  // the header listens for the state on this connection (header.js)
    socket.addEventListener("open", () => {
        settingsFollow.reset();  // a new connection: the first state says what the gateway holds
        timePending.clear();
        minPhasePending.clear();
        socket.send(JSON.stringify({type: "views", fra: true, scope: false, spectrum: false, spectrogram: false,
                                    readout: false}));
    });
    socket.addEventListener("message", event => {
        if (typeof event.data !== "string") return;
        const m = JSON.parse(event.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        else if (m.type === "state") {
            const fb = el("filtered");  // the filtered input is offered while a filter is set (Section 20.4)
            fb.disabled = !(m.filter && m.filter.active);
            if (fb.disabled) fb.checked = false;
            const pid = m.engine?.pid ?? null;
            if (pid !== null && lastEnginePid !== null && pid !== lastEnginePid) {
                status = {run: 0, phase: "idle", done: 0, total: 0};
                impulse = impulseSamples = gatedResult = steppedResult = loadingImpulse = sweepHarmonics = roomResult = null;
                stiResult = null;
                alignment = null;  // the delay was the old engine's; the gateway says the new one's
                showAlign();
                displayResult();
            } else if (pid === null && deviceState?.engine?.pid != null) {
                status = {run: 0, phase: "idle", done: 0, total: 0};
            }
            if (pid !== null) lastEnginePid = pid;
            deviceState = m;
            // the calibration in force (Section 22.4); when it or the units it allows change, the page redraws at once
            CalUnits.update(m);
            followSettings(m.fra_settings);  // before the rows are laid out, which read the method and the mode
            stiState = m.sti || null;
            showStiDialog();
            showState();
        } else if (m.type === "fra_status") showStatus(m);
        else if (m.type === "fra_align") {
            alignment = m;
            showAlign();
            showState();
        }
        else if (m.type === "fra_result") showResult(m);
        else if (m.type === "fra_fit") fitUi.onReply(m);
        else if (m.type === "fra_fit_progress") fitUi.onProgress(m);
        else if (m.type === "fra_time") onTimeReply(m);
        else if (m.type === "fra_min_phase") onMinPhaseReply(m);
        else if (m.type === "fra_impulse") loadImpulse(m);
        else if (m.type === "fra_harmonics") {
            sweepHarmonics = m;
            displayResult();
        }
        else if (m.type === "fra_room") {
            roomResult = m;
            displayResult();
            decayUi.onBand();  // a new run's bands
        }
        else if (m.type === "fra_decay") decayUi.onMessage(m);
        else if (m.type === "fra_sti") {
            stiResult = m;
            displayResult();
        }
        else if (m.type === "fra_gate" && m.revision === gateRevision) {
            el("apply-gate").disabled = false;
            el("gate-message").className = m.error ? "small status-error" : "small";
            if (m.error) el("gate-message").textContent = m.error;
            else  // the gate's length and resolution in fixed-width boxes (interfaces.md, Section 9; FRA-16)
                el("gate-message").innerHTML = "Gate " + fnum(m.end_ms - m.start_ms, 4, 2, false) +
                    " ms, resolution 1/T about " + fnum(m.gate_resolution_hz, 4, 1, false) + " Hz";
            el("gate-message").title = el("gate-message").textContent;  // the line is cut with an ellipsis
            if (!m.error && impulse?.run === m.run) showResult(m);
        }
        else if (m.type === "fra_reply") {
            pending = false;
            // the reply's warning of other signals on the driven outputs is the note under the message (showShared)
            if (m.ok && (m.action === "start" || m.action === "align") && m.run > status.run)
                showStatus({run: m.run, phase: "aligning", done: 0, total: m.total, message: m.message,
                            ...(m.action === "align" ? {kind: "align"} : {})});
            else if (m.ok && m.action === "cancel") {
                // "Cancellation requested." is a plain confirmation (FRA-3): the line is left for the run's end
                putText(message, "");
                message.className = "small";
            } else if (!m.ok) {
                putText(message, m.message);
                message.className = "small status-error";
            }
            showState();
        }
    });
    socket.addEventListener("close", () => {
        deviceState = null;
        pending = false;
        alignment = null;  // said again when the page connects (fra_views_added)
        showAlign();
        // the header's status line says that the gateway is not reachable; the message line does not repeat it (FRA-18)
        showStatus({run: status.run, phase: "idle", done: 0, total: 0, message: ""});
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        setTimeout(connect, 1000);
    });
}

mode.addEventListener("change", () => {
    if (mode.value === "pair" && el("response").value === el("reference").value &&
        el("response").options.length > 1)
        el("response").selectedIndex = (el("reference").selectedIndex + 1) % el("response").options.length;
    showState();
});
method.addEventListener("change", () => {
    cursor = null;
    showState();
    displayResult();
    // the impulse shown needs its gate applied when no gated result of its run is here yet (FRA-12)
    if (impulseMode() && impulseSamples && (!gatedResult || gatedResult.run !== impulse.run)) requestGate();
});
el("gate-form").addEventListener("submit", event => { event.preventDefault(); requestGate(); });
el("zoom").addEventListener("click", () => {
    fullImpulse = !fullImpulse;
    try { localStorage.setItem(fullKey, fullImpulse ? "1" : "0"); } catch (_) {}
    impulseZoom.reset();  // another home range: the view goes (Section 9.8)
    requestDraw("impulse");
});

// Dragging an edge of the gate on the impulse plot sets the Start or End field; releasing it applies the gate.
const gateEdgeAt = x => {
    if (!impulseView || !impulseSamples) return null;
    const p = impulsePlot, v = impulseView;
    const px = ms => p.m.l + p.pw * (ms / v.scale - v.from) / (v.to - v.from);
    const ds = Math.abs(x - px(v.gateStart)), de = Math.abs(x - px(v.gateEnd));
    return Math.min(ds, de) > 6 ? null : ds <= de ? "start" : "end";
};
const msAt = x => {
    const p = impulsePlot, v = impulseView;
    return (v.from + (x - p.m.l) / p.pw * (v.to - v.from)) * v.scale;
};
const canvasX = e => e.clientX - impulsePlot.canvas.getBoundingClientRect().left;
impulsePlot.canvas.style.touchAction = "none";
impulsePlot.canvas.addEventListener("pointerdown", e => {
    if (e.button !== 0 || measuring() || impulseZoom.active) return;  // Zoom on: the rectangle, not the gate
    gateDrag = gateEdgeAt(canvasX(e));
    if (!gateDrag) return;
    impulsePlot.canvas.setPointerCapture(e.pointerId);
    requestDraw("impulse");
});
impulsePlot.canvas.addEventListener("pointermove", e => {
    const x = canvasX(e);
    if (!gateDrag) {
        if (!impulseZoom.active) impulsePlot.canvas.style.cursor = gateEdgeAt(x) ? "ew-resize" : "";
        return;
    }
    const left = el("gate-start"), right = el("gate-end");
    const lo = Number(left.min), hi = Number(left.max), gap = 0.01;  // ms between the edges at least
    let ms = Math.max(lo, Math.min(hi, msAt(x)));
    if (gateDrag === "start") left.value = Math.min(ms, Number(right.value) - gap).toFixed(3);
    else right.value = Math.max(ms, Number(left.value) + gap).toFixed(3);
    requestDraw("impulse");
});
const endGateDrag = e => {
    if (!gateDrag) return;
    gateDrag = null;
    try { impulsePlot.canvas.releasePointerCapture(e.pointerId); } catch (_) {}
    requestGate();
    requestDraw("impulse");
};
impulsePlot.canvas.addEventListener("pointerup", endGateDrag);
impulsePlot.canvas.addEventListener("pointercancel", endGateDrag);
el("normalize").addEventListener("change", showState);
el("wrap-phase").addEventListener("change", redraw);
el("phase-kind")?.addEventListener("change", () => requestDraw(["phase", "delay"]));
el("margins").addEventListener("change", redraw);
el("show-delay").addEventListener("change", displayResult);
el("smooth")?.addEventListener("change", redraw);
el("mag-scale")?.addEventListener("change", redraw);
el("loop").addEventListener("change", displayResult);
el("polar-range").addEventListener("change", () => { polarZoom.reset(); requestDraw("polar"); });
// the measurement history's buttons (Section 30.6): each acts on the measurement picked last
// Delete takes the measurement's fits of the list with it (the user's rule, framework_plan.md, Section 146.5), and the
// note line names them until the next action in the list; a fit of the list deleted alone takes nothing else
el("hist-del").addEventListener("click", () => {
    const e = FraHistory.last();
    if (!e) return;
    const fits = FraHistory.remove(e.id);
    deletedNote = fits.length ? `Deleted #${e.no} and its ${fits.length === 1 ? "fit" : fits.length + " fits"}, ` +
        fits.map(n => "#" + n).join(", ") : null;
    renderHistory();
});
el("hist-ref").addEventListener("click", () => { const e = FraHistory.last(); if (e) FraHistory.toggleRef(e.id); });
el("hist-save").addEventListener("click", () => { const e = FraHistory.last(); if (e) saveResultCsv(shownResult(e), e.no); });
el("hist-save-rel").addEventListener("click", saveRelativeCsv);
el("hist-save-m").addEventListener("click", () => saveListScript("m"));
el("hist-save-py").addEventListener("click", () => saveListScript("py"));
el("hist-fit").addEventListener("click", () => fitUi.open());
// the 1k Norm switch of the measurement picked last; a change it cannot make leaves it as it is, and the note line says
// why (the user's choice) until the next action in the list
el("hist-norm").addEventListener("click", () => {
    const e = FraHistory.last();
    if (!e) return;
    const measured = !!e.result.normalized, on = !FraHistory.normShown(e.id, measured);
    const v = normView(e.result, on, e.no);
    if (v.problem) {
        normRefused = {id: e.id, ...v.problem};
        renderHistory();
        return;
    }
    normRefused = null;
    FraHistory.setNorm(e.id, on, measured);
});
// any other action in the list ends a refusal's note, and what a Delete took with it
for (const id of ["hist-del", "hist-ref", "hist-save", "hist-save-rel", "hist-save-m", "hist-save-py", "hist-fit",
                  "history-list", "hist-import"])
    el(id).addEventListener("click", () => {
        if (!normRefused && !deletedNote && !importNote) return;
        normRefused = deletedNote = importNote = null;
        renderHistory();
    }, true);
// Import… (framework_plan.md, Section 169; interfaces.md, Section 30.6): a response read from a file (fra_import.js)
// becomes an entry of the list, shown and picked last; a file without a phase waits for the gateway's minimum phase of
// its gain (action min_phase, its id "import:" and a number), which onMinPhaseReply hands to finishImport.
const importPending = new Map();  // id -> {p, name}
let importSeq = 0;
function addImported(p, name, deg, minPhase) {
    const r = FraImport.result(p, name, deg, minPhase);
    const entry = FraHistory.addOwn(`import:${Date.now()}:${++importSeq}`, Date.now(), r, false, true);
    const left = p.skipped ? `, ${p.skipped} point${p.skipped === 1 ? "" : "s"} left out` : "";
    importNote = {text: entry ? `Imported ${name} as #${entry.no}: ${p.f.length} points, ${shortHz(p.f[0])} to ` +
        `${shortHz(p.f[p.f.length - 1])}${minPhase ? ", the phase its minimum phase" : ""}${left}` :
        `Not imported: ${name}: the list did not take it`, error: !entry};
    renderHistory();
}
function finishImport(m) {
    const job = importPending.get(m.id);
    importPending.delete(m.id);
    if (!job) return;
    const deg = Array.isArray(m.min_phase_deg) ? m.min_phase_deg.map(v => (Number.isFinite(v) ? v : NaN)) : [];
    if (!m.ok || deg.length !== job.p.f.length || !deg.every(Number.isFinite)) {
        importNote = {text: `Not imported: ${job.name}: its minimum phase could not be computed` +
            (m.error ? ` (${m.error})` : ""), error: true};
        renderHistory();
        return;
    }
    addImported(job.p, job.name, deg, true);
}
el("hist-import").addEventListener("click", () => el("hist-import-file").click());
el("hist-import-file").addEventListener("change", async () => {
    const file = el("hist-import-file").files && el("hist-import-file").files[0];
    el("hist-import-file").value = "";  // the same file again is a change
    if (!file) return;
    let text;
    try {
        text = await file.text();
    } catch (e) {
        importNote = {text: `Not imported: ${file.name} could not be read`, error: true};
        renderHistory();
        return;
    }
    const p = FraImport.parse(text, file.name);
    if (!p.ok) {
        importNote = {text: `Not imported: ${file.name}: ${p.error}`, error: true};
    } else if (p.deg) {
        addImported(p, file.name, p.deg, false);
        return;
    } else if (socket?.readyState !== WebSocket.OPEN) {
        importNote = {text: `Not imported: ${file.name} has no phase, and the gateway that computes its minimum ` +
            "phase is not connected", error: true};
    } else {
        const id = `import:${++importSeq}`;
        importPending.set(id, {p, name: file.name});
        socket.send(JSON.stringify({type: "fra", action: "min_phase", id, f: p.f, mag_db: p.db}));
        importNote = {text: `Importing ${file.name}: computing the minimum phase of its gain…`, error: false};
    }
    renderHistory();
});
el("limits-load").addEventListener("click", () => el("limits-file").click());
el("limits-file").addEventListener("change", async () => {
    const file = el("limits-file").files && el("limits-file").files[0];
    if (!file) return;
    applyLimits(parseLimits(await file.text()), file.name);
    el("limits-file").value = "";  // the same file again is a change
});
el("limits-clear").addEventListener("click", () => {
    limits = null;
    limitsProblem = "";
    memory.set(LIMITS_KEY, null);
    showLimits();
    redraw();
});
// the pointer on the loop plot moves the frequency cursor to the nearest point of H1, for every plot
polarPlot.canvas.addEventListener("pointermove", event => {
    if (!polarMap) return;
    const x = event.offsetX - polarPlot.m.l, y = event.offsetY - polarPlot.m.t;
    let best = null, distance = Infinity;
    polarMap.pts.forEach((q, n) => {
        if (!q) return;
        const d = Math.hypot(q[0] - x, q[1] - y);
        if (d < distance) { distance = d; best = n; }
    });
    if (best === null || best === cursor) return;
    moveCursor(best);
});
polarPlot.canvas.addEventListener("pointerleave", () => moveCursor(null));
showLimits();
// the stored history read (IndexedDB), the old Store's response moved into it, then the list and the plots
FraHistory.init(onHistoryChange, migrateStored);
el("excitation").addEventListener("change", showState);
// The length of a periodic run as set, in the tooltip of Periods averaged (up to 65535 periods: a run can take hours)
for (const name of ["repeats", "order", "excitation"]) el(name).addEventListener("input", showRunLength);
el("level-kind").addEventListener("change", showState);  // the level field's label and unit follow (syncLevelFields)
// Run is a plain button: Enter in a field must not start a measurement, which plays the stimulus. The form only
// checks the fields' ranges, and a submission of it (Enter, where the browser allows one) does nothing.
form.addEventListener("submit", event => event.preventDefault());
for (const name of ["mode", "response", "reference", "low", "high", "dwell", "sweep", "timeout", "tail", "trigger"])
    // FRA-19, FRA-23
    for (const type of ["input", "change"]) el(name).addEventListener(type, fieldCheck);
start.addEventListener("click", () => {
    if (!form.reportValidity()) return;
    if (method.value === "stepped" && el("refine").checked && !refineUi.valid()) return;
    if (method.value === "stepped" && autoUi.value().on && !autoUi.valid()) return;
    if (start.disabled || socket.readyState !== WebSocket.OPEN) return;
    const get = name => Number(el(name).value);
    const ref = mode.value === "pair" ? get("reference") : -1;
    const problem = fieldProblem();
    if (problem) {
        putText(message, problem.text);
        message.title = problem.text;
        message.className = "small status-error";
        fieldError = problem;  // until the fields no longer give it (fieldCheck)
        return;
    }
    pending = true;
    showState();
    socket.send(JSON.stringify({
        type: "fra", action: "start", method: method.value, output: Math.max(0, Math.clz32(0) - 1 - Math.clz32(outputMask() & -outputMask())),
        outputs: outputMask(), response: get("response"), reference: ref,
        normalize: el("normalize").checked, low_hz: get("low"), high_hz: get("high"), points: get("points"),
        dbfs: levelDbfs("level"), settle_ms: get("settle"), dwell_ms: get("dwell"),
        sweep_s: externalMode() ? get("timeout") : get("sweep"), tail_s: get("tail"),
        excitation: get("excitation"), order: get("order"), repeats: get("repeats"), trigger_level: get("trigger"),
        // the excitation beyond Start and Stop, in octaves (fra_impulse_review.md, finding 1, option B)
        excite_below_oct: get("excite-below"), excite_above_oct: get("excite-above"),
        level: levelAsRms() ? "rms" : "peak",
        filtered: el("filtered").checked,  // interfaces.md, Section 20.4
        // the external mode (interfaces.md, Section 13.14): the free run's delay of the response behind the reference
        // (s), the External trigger's hits to average and the time constant of the window on the response (s)
        delay_s: get("x-delay") / 1000, hits: get("hits"), tau_w_s: get("tau-w"),
        refine: refineUi.value(),  // a stepped run's automatic refinement (interfaces.md, Section 13.7)
        auto_level: autoUi.value(),  // a stepped run's automatic level (interfaces.md, Section 13.11)
    }));
});
cancel.addEventListener("click", () => {
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: "cancel"}));
});
// Align delay (framework_plan.md, Section 89; interfaces.md, Section 13.5): a noise burst for the Align time at the
// stimulus peak on the outputs Run drives, found on the Response input; the engine keeps the delay for the stepped runs
// with one input that follow, until either stream reopens.
alignRun.addEventListener("click", () => {
    if (!el("align").reportValidity() || !levelFields[0].input.reportValidity()) return;
    if (alignRun.disabled || socket.readyState !== WebSocket.OPEN) return;
    pending = true;
    showState();
    socket.send(JSON.stringify({
        type: "fra", action: "align", seconds: Number(el("align").value), dbfs: levelDbfs("level"),
        output: Math.max(0, Math.clz32(0) - 1 - Math.clz32(outputMask() & -outputMask())), outputs: outputMask(),
        response: Number(el("response").value), filtered: el("filtered").checked,
    }));
});
alignForget.addEventListener("click", () => {
    if (alignForget.disabled || socket.readyState !== WebSocket.OPEN) return;
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: "forget"}));
});

// ---- the setup kept by the gateway (framework_plan.md, Section 86.14; interfaces.md, Section 13) -------------------
// A change of the setup's fields goes to the gateway as {type: "fra", action: "settings", settings}, with the fields
// that differ from what the gateway was last seen to hold (ScmFollow, follow.js), which it merges into the form it
// keeps for every page, a reload and a preset; the fields follow the gateway's fra_settings at each state, except the
// one that has the focus and a field this page sent that the state does not show yet (race_audit.md, RACE-13 and
// RACE-14). The gate applied last goes with them, relative to the impulse's peak. The outputs are the shared setting
// fra_outputs, as before; the level travels in dBFS whatever units the field shows.
const SETTING_FIELDS = {method: "method", excitation: "excitation", mode: "mode", response: "response",
    reference: "reference", normalize: "normalize", low_hz: "low", high_hz: "high", points: "points", level: "level-kind",
    settle_ms: "settle", dwell_ms: "dwell", sweep_s: "sweep", order: "order", repeats: "repeats",
    timeout_s: "timeout", trigger_level: "trigger", tail_s: "tail", align_s: "align", filtered: "filtered",
    excite_below_oct: "excite-below", excite_above_oct: "excite-above", delay_ms: "x-delay", hits: "hits",
    tau_w_s: "tau-w"};
const NUMERIC_SETTINGS = new Set(["excitation", "response", "reference", "low_hz", "high_hz", "points", "settle_ms",
    "dwell_ms", "sweep_s", "order", "repeats", "timeout_s", "trigger_level", "tail_s", "align_s",
    "excite_below_oct", "excite_above_oct", "delay_ms", "hits", "tau_w_s"]);

function formSettings() {
    const s = {};
    for (const [key, id] of Object.entries(SETTING_FIELDS)) {
        const f = el(id);
        if (f.type === "checkbox") s[key] = f.checked;
        else if (NUMERIC_SETTINGS.has(key)) {
            const v = Number(f.value);
            if (f.value !== "" && Number.isFinite(v)) s[key] = v;  // an empty or unreadable field keeps the gateway's
        } else s[key] = f.value;
    }
    const dbfs = levelDbfs("level");
    if (Number.isFinite(dbfs)) s.level_dbfs = dbfs;
    if (lastGate) s.gate = {start_ms: lastGate.start, end_ms: lastGate.end, taper_ms: lastGate.taper,
                            at_peak: lastGate.atPeak};
    s.refine = refineUi.value();
    s.auto_level = autoUi.value();
    s.fit = fitUi.value();
    return s;
}

const settingsFollow = ScmFollow.form();  // what the gateway holds, and the fields sent that it has not shown yet
function sendSettings() {
    const changed = settingsFollow.changes(formSettings());
    if (!Object.keys(changed).length || socket?.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "fra", action: "settings", settings: changed}));
    settingsFollow.sent(changed);
}
// the output boxes send the shared fra_outputs themselves (outputBoxes); the settings hold no outputs, so a box's
// change finds them unchanged and sends nothing more
form.addEventListener("change", () => sendSettings());
refineUi.onChange(() => sendSettings());  // the popup lies outside the form
autoUi.onChange(() => sendSettings());    // so does the automatic level's
fitUi.onChange(() => sendSettings());     // so does the curve fit's dialog

// The gateway's settings into the form, field by field through settingsFollow: each field that differs and has not
// the focus, unless this page sent it and the state does not show it yet; the level re-expressed in the field's
// units; the gate kept for the next impulse response.
function followSettings(s) {
    if (!s || typeof s !== "object") return;
    const ins = deviceState?.input;
    for (const key of ["response", "reference"])  // the channel lists, whatever the state holds back
        channelOptions(el(SETTING_FIELDS[key]), ins?.channels ?? 0, Number(s[key]) || 0, s[key]);
    settingsFollow.follow(s, (key, v) => {
        if (key === "level_dbfs") {
            const lf = levelFields[0];
            if (Number.isFinite(v) && document.activeElement !== lf.input && v !== lf.dbfs) {
                lf.dbfs = v;
                lf.input.value = String(Math.round(100 * (lf.dbfs + lf.offset)) / 100);
            }
            return;
        }
        if (key === "gate") {
            if (v && typeof v === "object" && Number.isFinite(v.start_ms) && Number.isFinite(v.end_ms))
                lastGate = {start: v.start_ms, end: v.end_ms, taper: Number.isFinite(v.taper_ms) ? v.taper_ms : null,
                            atPeak: v.at_peak !== false};
            return;
        }
        if (key === "refine") {
            refineUi.set(v);
            return;
        }
        if (key === "auto_level") {
            autoUi.set(v);
            return;
        }
        if (key === "fit") {
            fitUi.set(v);
            return;
        }
        const id = SETTING_FIELDS[key];
        if (id === undefined) return;
        const f = el(id);
        if (document.activeElement === f) return;
        if (f.type === "checkbox") {
            // the filtered box stays off without a filter; a box hidden by the method still takes its setting
            if (key !== "filtered" || !f.disabled) put(f, "checked", v === true);
        } else if (String(v) !== f.value &&
                   (f.tagName !== "SELECT" || [...f.options].some(o => o.value === String(v)))) {
            f.value = String(v);
        }
    });
}

function downloadFile(url, name) {
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
}

// The CSV in physical units (interfaces.md, Section 22.6: exports carry both units and the calibration's name): the
// full-scale columns as before, then, while physical units are chosen and convert, the converted columns and the
// calibration's name on every row. Under full scale the file is as it was. The WAV stays in full scale, as recorded.
const csvName = unit => unit.toLowerCase().replace(/ /g, "_").replace("/", "_per_");  // "Pa/V": pa_per_v
const csvCalibration = () => '"' + (CalUnits.calibration()?.name || "(unsaved)").replace(/"/g, '""') + '"';

// Save harm., in the Measurements panel: a synchronised sweep's harmonics (Section 13.3), on their frequencies,
// which are not the gated response's: the THD and the 2nd to the 5th harmonic in dBc, then their noise floors (plan,
// Eq. 172), empty where not read.
el("dist-csv").addEventListener("click", () => {
    const h = harmonicsShown();
    if (!h) return;
    const columns = [0, 6, 7, 8, 9, 10, 15, 11, 12, 13, 14].map(r => h.rows[r]);
    const lines = h.rows[0].map((_, n) => columns.map(c => (Number.isFinite(c[n]) ? c[n] : "")).join(","));
    const text = [...CsvTime.header(CsvTime.now()),
                  "frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc,thd_noise_dbc,hd2_noise_dbc,hd3_noise_dbc," +
                  "hd4_noise_dbc,hd5_noise_dbc", ...lines, ""].join("\r\n");
    const url = URL.createObjectURL(new Blob([text], {type: "text/csv"}));
    downloadFile(url, fileStem("impulse", h.run) + "-harmonics.csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});


// ---- speech transmission index (interfaces.md, Section 13.6; framework_plan.md, Section 106) ---------------------
const STI_BANDS = ["125", "250", "500", "1k", "2k", "4k", "8k"];
function stiShown() {
    if (!stiResult || !impulse || stiResult.run !== impulse.run) return null;
    if (!result || result.method !== "impulse" || result.run !== stiResult.run) return null;  // the one picked last's
    return stiResult;
}

function stiNum(v, d) { return typeof v === "number" && Number.isFinite(v) ? v.toFixed(d) : "-"; }

function stiSourceText(r) {
    const s = stiState?.speech || {};
    const speech = r.speech_source === "curve" ? "speech spectrum at " + stiNum(s.dba, 1) + " dB(A)" :
        r.speech_source === "measured" ? "speech measured" : "speech typed";
    const noise = r.noise_source === "none" ? "no noise" : r.noise_source === "measured" ? "noise measured" :
        r.noise_source === "file" ? "noise from a recording" : "noise typed";
    return speech + ", " + noise;
}

function showSti() {
    const r = impulseMode() ? stiShown() : null;
    el("sti-panel").hidden = !r;
    if (!r) return;
    const value = el("sti-value");
    const alone = "response alone " + stiNum(r.sti_response, 3);
    if (typeof r.sti === "number" && Number.isFinite(r.sti))
        value.textContent = "STI " + r.sti.toFixed(3) + " · " + alone + " · " + stiSourceText(r);
    else value.textContent = "STI not given · " + alone;
    value.title = value.textContent;
    const note = el("sti-note");
    const parts = [r.message, r.levels_note].filter(Boolean);
    if (r.sti !== null && !r.auditory_applied && r.speech_source)
        parts.push("masking and the threshold left out");
    note.textContent = [...new Set(parts)].join("; ");
    note.className = "small msg-line" + (r.message || r.sti === null ? " status-warning" : "");
    note.title = note.textContent;
    const rows = (r.bands || []).map(b => {
        const tr = document.createElement("tr");
        const add = (text, cls = "", tip = "") => {
            const td = document.createElement("td");
            td.textContent = text;
            if (cls) td.className = cls;
            if (tip) td.title = tip;
            tr.append(td);
        };
        add(b.label.endsWith("k") ? b.label.slice(0, -1) + " kHz" : b.label + " Hz", "",
            stiNum(b.low_hz, 1) + " to " + stiNum(b.high_hz, 1) + " Hz");
        add(stiNum(b.mti, 3), "num");
        add(stiNum(b.mti_response, 3), "num");
        add(stiNum(b.speech_db, 1), "num");
        add(stiNum(b.noise_db, 1), "num");
        add(stiNum(b.c_noise, 3), "num");
        add(stiNum(b.c_aud, 3), "num");
        add(stiNum(b.inr_db, 1), "num");
        add(b.note || "", b.note ? "status-warning" : "", b.note || "");
        return tr;
    });
    el("sti-rows").replaceChildren(...rows);
    requestDraw("sti");
}

function drawSti() {
    if (!stiPlot.visible) return;
    const p = stiPlot;
    p.begin();
    const r = impulseMode() ? stiShown() : null;
    if (!r || !r.bands || !r.bands.length) {
        p.frame("Hz", "m");
        p.message(r?.message || "No transfer");
        return;
    }
    const lx0 = Math.log10(0.5), lx1 = Math.log10(16);
    const xpos = f => p.pw * (Math.log10(f) - lx0) / (lx1 - lx0);
    const ypos = v => p.ph * (1 - v);
    for (const f of [0.63, 1, 2, 4, 8, 12.5]) p.gridX(xpos(f), String(f));
    for (let v = 0; v <= 1.0001; v += 0.2) p.gridY(ypos(v), v.toFixed(1));
    p.clip();
    const c = p.ctx;
    const withLevels = typeof r.sti === "number" && Number.isFinite(r.sti);
    r.bands.forEach((b, k) => {
        const m = withLevels ? b.m_eff : b.m;
        if (!Array.isArray(m)) return;
        c.strokeStyle = cssVar(TRACES[k % TRACES.length]);
        c.lineWidth = 1.5;
        c.beginPath();
        m.forEach((v, n) => {
            const x = p.m.l + xpos(r.mod_hz[n]), y = p.m.t + ypos(Math.max(0, Math.min(1, v)));
            if (n) c.lineTo(x, y); else c.moveTo(x, y);
        });
        c.stroke();
        c.fillStyle = c.strokeStyle;
        c.font = FONT;
        c.textAlign = "left";
        c.textBaseline = "middle";
        const last = m[m.length - 1];
        c.fillText(b.label, p.m.l + xpos(r.mod_hz[m.length - 1]) + 4, p.m.t + ypos(Math.max(0, Math.min(1, last))));
    });
    p.unclip();
    p.frame("modulation frequency (Hz)", "m");
}

// The Levels dialog: opened with show(), never modal; its fields follow the state's "sti" unless one has the focus.
const STI_ROWS = [["speech", "typed_db", "Speech typed (dB SPL)", true],
                  ["speech", "measured_dbfs", "Speech measured (dBFS)"],
                  ["noise", "typed_db", "Noise typed (dB SPL)", true],
                  ["noise", "measured_dbfs", "Noise measured (dBFS)"],
                  ["noise", "file_dbfs", "Noise of the recording (dBFS)"]];
function stiBuildLevelRows() {
    el("sti-level-rows").replaceChildren(...STI_ROWS.map(([part, key, label, editable]) => {
        const tr = document.createElement("tr");
        const th = document.createElement("th");
        th.textContent = label;
        tr.append(th);
        for (let k = 0; k < STI_BANDS.length; ++k) {
            const td = document.createElement("td");
            td.className = "num";
            if (editable) {
                const inp = document.createElement("input");
                inp.type = "number";
                inp.step = "0.1";
                inp.id = `fra-sti-${part}-${key}-${k}`;
                inp.setAttribute("aria-label", `${label}, ${STI_BANDS[k]}`);
                inp.addEventListener("change", () => stiSendTyped(part));
                td.append(inp);
            } else {
                td.id = `fra-sti-${part}-${key}-${k}`;
            }
            tr.append(td);
        }
        return tr;
    }));
}

function stiSendTyped(part) {
    const vals = STI_BANDS.map((_, k) => {
        const v = parseFloat(el(`sti-${part}-typed_db-${k}`).value);
        return Number.isFinite(v) ? v : null;
    });
    stiSend({action: "settings", [part]: {typed_db: vals}});
}

function stiSend(fields) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(Object.assign({type: "sti"}, fields)));
}

function showStiDialog() {
    const s = stiState;
    if (!s) return;
    const focused = document.activeElement;
    const setField = (id, v) => {
        const f = el(id);
        if (f && f !== focused && v !== undefined && v !== null && String(v) !== f.value) f.value = String(v);
    };
    setField("sti-speech-src", s.speech?.source);
    setField("sti-dba", s.speech?.dba);
    setField("sti-noise-src", s.noise?.source);
    setField("sti-file", s.noise?.file);
    setField("sti-file-ch", s.noise?.file_channel);
    setField("sti-time", s.measure_s);
    for (const [part, key, , editable] of STI_ROWS) {
        const arr = s[part]?.[key];
        for (let k = 0; k < STI_BANDS.length; ++k) {
            const v = Array.isArray(arr) ? arr[k] : null;
            const id = `sti-${part}-${key}-${k}`;
            if (editable) setField(id, typeof v === "number" ? v : "");
            else put(el(id), "textContent", typeof v === "number" ? v.toFixed(1) : "-");
        }
    }
    const st = s.status || {};
    const busy = Boolean(st.measuring);
    const prog = el("sti-progress");
    const text = busy ? `Measuring ${st.measuring === "file" ? "the recording" : st.measuring}: ` +
        `${stiNum(st.done_s, 1)} of ${stiNum(st.total_s, 1)} s` : (st.message || "");
    put(prog, "textContent", text);
    put(prog, "title", text);
    const warn = !busy && st.message && !/measured\.$/.test(st.message);
    put(prog, "className", "small msg-line" + (warn ? " status-warning" : ""));
    for (const b of ["sti-measure-noise", "sti-measure-speech", "sti-analyse"]) put(el(b), "disabled", busy);
    put(el("sti-cancel"), "disabled", !busy);
    const curve = s.speech?.source === "curve", file = s.noise?.source === "file";
    put(el("sti-dba"), "disabled", !curve);
    put(el("sti-file"), "disabled", !file);
    put(el("sti-file-ch"), "disabled", !file);
}

function stiOpen() {
    const dlg = el("sti-dialog");
    showStiDialog();
    if (!dlg.open) dlg.show();
    const panel = el("sti-panel").getBoundingClientRect(), r = dlg.getBoundingClientRect();
    dlg.style.left = Math.round(Math.max(8, Math.min(panel.left, window.innerWidth - r.width - 8))) + "px";
    const top = Math.min(panel.top - r.height - 8, window.innerHeight - r.height - 8);
    dlg.style.top = Math.round(Math.max(8, top)) + "px";
}

stiBuildLevelRows();
el("sti-levels").addEventListener("click", stiOpen);
el("sti-close").addEventListener("click", () => el("sti-dialog").close());
el("sti-speech-src").addEventListener("change", e => stiSend({action: "settings", speech: {source: e.target.value}}));
el("sti-noise-src").addEventListener("change", e => stiSend({action: "settings", noise: {source: e.target.value}}));
el("sti-dba").addEventListener("change", e => {
    const v = parseFloat(e.target.value);
    if (Number.isFinite(v)) stiSend({action: "settings", speech: {dba: v}});
});
el("sti-file").addEventListener("change", e => stiSend({action: "settings", noise: {file: e.target.value.trim()}}));
el("sti-file-ch").addEventListener("change",
    e => stiSend({action: "settings", noise: {file_channel: e.target.value.trim()}}));
el("sti-time").addEventListener("change", e => {
    const v = parseFloat(e.target.value);
    if (Number.isFinite(v)) stiSend({action: "settings", measure_s: v});
});
el("sti-measure-noise").addEventListener("click", () => stiSend({action: "measure", what: "noise"}));
el("sti-measure-speech").addEventListener("click", () => stiSend({action: "measure", what: "speech"}));
el("sti-analyse").addEventListener("click", () => stiSend({action: "measure", what: "file"}));
el("sti-cancel").addEventListener("click", () => stiSend({action: "cancel"}));
// A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts it (an Escape that a field or
// a dropdown used first does not).
document.addEventListener("keydown", e => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    if (el("sti-dialog").open) el("sti-dialog").close();
});
el("sti-csv").addEventListener("click", () => {
    const r = stiShown();
    if (!r || !r.bands || !r.bands.length) return;
    const num = v => (typeof v === "number" && Number.isFinite(v) ? String(v) : "");
    const textCell = s => (!s ? "" : /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s);
    const mods = (r.mod_hz || []).map(f => f.toFixed(2));
    const cols = ["band", "centre_hz", "low_hz", "high_hz", "mti", "mti_response", "speech_db", "noise_db", "c_noise",
                  "c_aud", "inr_db", ...mods.map(f => "m_" + f + "_hz"), ...mods.map(f => "m_eff_" + f + "_hz"),
                  "note"];
    const lines = r.bands.map(b => [b.label, num(b.centre_hz), num(b.low_hz), num(b.high_hz), num(b.mti),
        num(b.mti_response), num(b.speech_db), num(b.noise_db), num(b.c_noise), num(b.c_aud), num(b.inr_db),
        ...(b.m || []).map(num), ...(b.m_eff || []).map(num), textCell(b.note || "")].join(","));
    const head = [...CsvTime.header(CsvTime.now()), "# sti," + num(r.sti) + ",sti_response," + num(r.sti_response) +
        ",speech," + r.speech_source + ",noise," + r.noise_source + ",auditory_applied," + r.auditory_applied];
    const text = [...head, cols.join(","), ...lines, ""].join("\r\n");
    const url = URL.createObjectURL(new Blob([text], {type: "text/csv"}));
    downloadFile(url, fileStem("impulse", r.run) + "-sti.csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});

el("room-band").addEventListener("change", () => { roomCursor = null; showRoom(); decayUi.onBand(); });
roomPlot.canvas.addEventListener("pointermove", event => {
    const r = impulseMode() ? roomShown() : null;
    const b = roomBandSelected(r);
    if (!b || !b.decay_db || !b.decay_db.length) return;
    if (roomZoom.drag) return;  // a rectangle being dragged
    // the time under the pointer in the view drawn, to the nearest step of the curve
    const stepMs = r && r.decay_step_ms > 0 ? r.decay_step_ms : 5;
    const t = roomZoom.last ? roomZoom.xAt(event.offsetX) :
        (event.offsetX - roomPlot.m.l) / roomPlot.pw * (b.decay_db.length - 1) * stepMs;
    roomCursor = Math.max(0, Math.min(b.decay_db.length - 1, Math.round(t / stepMs)));
    requestDraw("room");
});
roomPlot.canvas.addEventListener("pointerleave", () => { roomCursor = null; requestDraw("room"); });

// ---- Minimum phase & excess phase (gateway Bode log-frequency Hilbert integral) ------------------------------------
function onMinPhaseReply(m) {
    if (!m || typeof m.id !== "string") return;
    if (m.id.startsWith("import:")) { finishImport(m); return; }  // an imported file's phase (Section 169)
    minPhasePending.delete(m.id);
    if (minPhaseCache.size > 80) minPhaseCache.clear();
    minPhaseCache.set(m.id, m);
    requestDraw(["phase", "delay"]);
}

function minPhaseFingerprint(arr) {
    if (!Array.isArray(arr) || !arr.length) return "0";
    const n = arr.length;
    const pick = [0, n >> 2, n >> 1, (3 * n) >> 2, n - 1];
    return pick.map(i => (Number.isFinite(arr[i]) ? arr[i].toFixed(3) : "n")).join(",");
}

function minPhaseFor(r, tag, chIdx, magDb, phaseUnwrapped, smoothVal, relId) {
    const f = r.rows?.[0];
    if (!Array.isArray(f) || f.length < 2) return null;
    const sig = `mp:${tag}:${r.run ?? 0}:${chIdx}:${f.length}:${r.partial ? 1 : 0}:${r.normalized ? 1 : 0}:` +
        `${r.at_peak ? 1 : 0}:${smoothVal}:${relId}:${minPhaseFingerprint(magDb)}:${minPhaseFingerprint(phaseUnwrapped)}`;
    if (minPhaseCache.has(sig)) return minPhaseCache.get(sig);
    if (!minPhasePending.has(sig) && socket?.readyState === WebSocket.OPEN) {
        minPhasePending.add(sig);
        socket.send(JSON.stringify({
            type: "fra", action: "min_phase", id: sig,
            f, mag_db: magDb, phase_deg: phaseUnwrapped, phase_unwrapped: true,
        }));
    }
    return null;
}

// ---- Time response panel (step & impulse from stepped-sine IFFT, measured impulse, and pole-zero fits) --------------
function onTimeReply(m) {
    if (!m || typeof m.id !== "string") return;
    timePending.delete(m.id);
    if (timeCache.size > 80) timeCache.clear();
    timeCache.set(m.id, m);
    requestDraw("time");
}

function timeDirectFromImpulse(imp, samples, atPeak, preMs, postMs, ratio) {
    const fs = imp.sample_rate;
    const origin = atPeak ? imp.peak_frame : 0;
    const nPre = Math.max(0, Math.round(preMs * fs / 1000));
    const nPost = Math.max(1, Math.round(postMs * fs / 1000));
    const first = origin - nPre, last = origin + nPost;
    const total = last - first + 1;
    const stride = total > 4096 ? Math.ceil(total / 4096) : 1;
    const impulseOut = [], stepOut = [], tMs = [];
    let acc = 0;
    for (let i = 0; i < total; ++i) {
        const idx = first + i - imp.first_frame;
        const h = (idx >= 0 && idx < samples.length) ? samples[idx] * ratio : 0;
        acc += h;
        if (i % stride === 0) {
            tMs.push((first + i - origin) * 1000 / fs);
            impulseOut.push(h * fs);
            stepOut.push(acc);
        }
    }
    return {ok: true, mode: "measured", t_ms: tMs, impulse: impulseOut, step: stepOut,
            steady_state: stepOut.length ? stepOut[stepOut.length - 1] : 0};
}

function requestTimeCalc(sig, payload) {
    if (timeCache.has(sig)) return timeCache.get(sig);
    if (!timePending.has(sig) && socket?.readyState === WebSocket.OPEN) {
        timePending.add(sig);
        socket.send(JSON.stringify({type: "fra", action: "time_response", id: sig, ...payload}));
    }
    return null;
}

function timeDataForEntry(entry, rel, curve, dcHold, preMs, postMs, fsDefault) {
    const r = shownResult(entry);
    if (!r) return null;
    const sc = rel ? {db: 0, ratio: 1} : gainScale(r);
    // Synthesized pole-zero fit entry in the list: use exact analytical model when its reference matches.
    const synth = r.synthesized;
    if (synth && synth.table && (!synth.relative_to || rel)) {
        const shiftDb = -(synth.shown_db || 0) + shownDb(entry) + sc.db;
        const gScale = 10 ** (shiftDb / 20);
        const t = synth.table;
        const gain = t.gain * gScale;
        const sig = `pz:${entry.id}:${gain.toPrecision(8)}:${t.delay}:${JSON.stringify(t.zeros)}:${JSON.stringify(t.poles)}:${preMs}:${postMs}`;
        return requestTimeCalc(sig, {
            mode: "pz", gain, delay: t.delay || 0, zeros: t.zeros || [], poles: t.poles || [],
            t_start_ms: -preMs, t_end_ms: postMs, n_points: 1000,
        });
    }
    // Live measured impulse response: integrate directly without a round-trip.
    if (!rel && r.method === "impulse" && impulse && impulseSamples && r.run === impulse.run) {
        return timeDirectFromImpulse(impulse, impulseSamples, !!r.at_peak, preMs, postMs, sc.ratio);
    }
    // Stepped-sine (or stored impulse / relative-to-Ref): direct IFFT on the gateway.
    const f = r.rows?.[0] || [];
    let magDb, phaseDeg;
    if (rel && curve) {
        const d = relativeTo(r, curve);
        magDb = d.db;
        phaseDeg = d.deg;
    } else {
        magDb = sc.db !== 0 ? r.rows[1].map(v => (Number.isFinite(v) ? v + sc.db : null)) : r.rows[1];
        phaseDeg = r.unwrapped_phase_deg || r.rows[2];
    }
    const rate = r.sample_rate || fsDefault;
    const sig = `ifft:${entry.id}:${r.run}:${r.partial ? f.length : "c"}:${r.normalized ? 1 : 0}:${rel ? "r" + FraHistory.ref()?.id : "a"}:${sc.db.toFixed(4)}:${dcHold ? 1 : 0}:${preMs}:${postMs}:${rate}`;
    return requestTimeCalc(sig, {
        mode: "ifft", f, mag_db: magDb, phase_deg: phaseDeg, sample_rate: rate,
        dc_hold: dcHold, pre_ms: preMs, post_ms: postMs,
    });
}

function timeDataForOverlay(fitted, rel, preMs, postMs) {
    if (!fitted || !fitted.table) return null;
    if (fitted.relative_to && !rel) return null;
    const sc = rel ? {db: 0, ratio: 1} : gainScale(fitted.result);
    const gScale = 10 ** (((fitted.tableShiftDb || 0) + sc.db) / 20);
    const t = fitted.table;
    const gain = t.gain * gScale;
    const sig = `pz:ov:${gain.toPrecision(8)}:${t.delay}:${JSON.stringify(t.zeros)}:${JSON.stringify(t.poles)}:${preMs}:${postMs}`;
    return requestTimeCalc(sig, {
        mode: "pz", gain, delay: t.delay || 0, zeros: t.zeros || [], poles: t.poles || [],
        t_start_ms: -preMs, t_end_ms: postMs, n_points: 1000,
    });
}

function drawTimeResponse() {
    if (!timePlot.visible) return;
    const p = timePlot;
    p.begin();
    const last = FraHistory.last();
    if (!result || !last) {
        p.frame("ms", "");
        p.message("No measurement yet");
        putText(el("time-info"), "");
        putText(el("time-cursor"), "");
        timeDrawnSeries = [];
        return;
    }
    const kind = el("time-kind")?.value || "step";
    const isStep = kind === "step";
    const dcHold = (el("time-dc")?.value || "hold") === "hold";
    const postMs = Math.max(0.5, Number(el("time-span")?.value || 50));
    const preMs = Math.min(5, postMs * 0.1);
    const fsDefault = deviceState?.input?.rate || 48000;
    const rel = relativeOn();
    const curve = rel ? refCurve() : null;
    const entries = FraHistory.shown().filter(e => e !== last).concat([last]);
    const several = entries.length > 1;

    const series = [];
    let waiting = false;
    let mainData = null;
    let overlayData = null;
    for (const entry of entries) {
        const d = timeDataForEntry(entry, rel, curve, dcHold, preMs, postMs, fsDefault);
        if (!d) { waiting = true; continue; }
        if (entry === last) mainData = d;
        if (!d.ok) continue;
        const yArr = isStep ? d.step : d.impulse;
        const tArr = d.t_ms || yArr.map((_, i) => d.t0_ms + i * d.dt_ms);
        series.push({t: tArr, y: yArr, colour: cssVar(historyColourVar(entry.id)), dash: false,
                     label: (several ? "#" + entry.no + " " : "") + (d.mode === "pz" ? "fit" : d.mode === "measured" ? "measured" : "IFFT"),
                     data: d});
    }
    const fitted = fitOverlay(last);
    if (fitted) {
        const d = timeDataForOverlay(fitted, rel, preMs, postMs);
        if (!d) waiting = true;
        else {
            overlayData = d;
            if (d.ok) {
                const yArr = isStep ? d.step : d.impulse;
                const tArr = d.t_ms || yArr.map((_, i) => d.t0_ms + i * d.dt_ms);
                series.push({t: tArr, y: yArr, colour: cssVar("--text"), dash: true, label: fitted.label, data: d});
            }
        }
    }
    timeDrawnSeries = series;

    // Status / metrics summary line for the last-picked entry and optional fit overlay.
    const parts = [];
    const fmtMetrics = (prefix, d) => {
        if (!d) return;
        if (!d.ok) { parts.push((prefix ? prefix + ": " : "") + (d.error || "unavailable")); return; }
        const bits = [];
        if (isStep) {
            if (Number.isFinite(d.steady_state)) bits.push("steady " + fnum(d.steady_state, 4, 3, true));
            if (Number.isFinite(d.step_rise_ms)) bits.push("rise 10–90% " + fnum(d.step_rise_ms, 4, 3, false) + " ms");
            if (Number.isFinite(d.step_overshoot_pct)) bits.push("overshoot " + fnum(d.step_overshoot_pct, 4, 1, false) + "%");
        } else {
            if (Number.isFinite(d.peak_impulse)) bits.push("peak " + fnum(d.peak_impulse, 5, 1, true) + " 1/s at " + fnum(d.peak_time_ms, 4, 3, true) + " ms");
            if (d.has_delta) bits.push("feedthrough " + fnum(d.delta_weight, 4, 3, true) + "·δ(t)");
        }
        if (d.warning) bits.push(d.warning);
        if (d.note && !d.has_delta) bits.push(d.note);
        if (bits.length) parts.push((prefix ? prefix + ": " : "") + bits.join(" · "));
    };
    fmtMetrics(overlayData ? "Measured" : "", mainData);
    if (overlayData) fmtMetrics(fitted?.label || "Fit", overlayData);
    if (waiting && !series.length) parts.push("Computing time response…");
    putHtml(el("time-info"), parts.join(" &nbsp;|&nbsp; "));
    put(el("time-info"), "title", el("time-info").textContent);

    const unit = isStep ? (rel ? "× Ref" : (gainScale(result).unit || "ratio")) : "1/s";
    if (!series.length) {
        p.frame("ms", unit);
        p.message(waiting ? "Computing time response…" : (mainData?.error || "No time response available"));
        putText(el("time-cursor"), "");
        return;
    }

    let yMin = Infinity, yMax = -Infinity;
    for (const s of series) {
        for (const v of s.y) {
            if (!Number.isFinite(v)) continue;
            if (v < yMin) yMin = v;
            if (v > yMax) yMax = v;
        }
    }
    if (!Number.isFinite(yMin) || !Number.isFinite(yMax)) { yMin = -1; yMax = 1; }
    if (yMax === yMin) { yMin -= 0.5; yMax += 0.5; }
    const pad = (yMax - yMin) * 0.08;
    const yStep = niceStep(Math.max(1e-12, (yMax - yMin) + 2 * pad), 4);
    const homeY = [Math.floor((yMin - pad) / yStep) * yStep, Math.ceil((yMax + pad) / yStep) * yStep];
    const homeX = [-preMs, postMs];
    const view = timeZoom.view({x: homeX, y: homeY});
    const [t0, t1] = view.x, [v0, v1] = view.y;
    timeViewRange = {t0, t1};

    const yTicks = linearTicks(v0, v1, 5);
    const yLabels = yTicks.values.map(v => [v, fmt(v, yTicks.step)]);
    p.m.l = fraLabelMargin(p.ctx, yLabels.map(([, txt]) => txt));
    const xpos = t => p.pw * (t - t0) / (t1 - t0);
    const ypos = v => p.ph * (v1 - v) / (v1 - v0);

    const timeAxis = Engineering.time(Math.max(Math.abs(t0), Math.abs(t1)) * 1e-3);
    const displayMs = timeAxis.scale * 1000;
    const dt = niceStep(t1 - t0, p.pw < 360 ? 5 : 9);
    p.begin();
    for (let t = Math.ceil(t0 / dt - 1e-9) * dt; t <= t1 + dt * 1e-6; t += dt)
        p.gridX(xpos(t), fmt(t / displayMs, dt / displayMs));
    for (const [v, txt] of yLabels) p.gridY(ypos(v), txt);
    p.clip();
    const c = p.ctx;
    if (t0 <= 0 && t1 >= 0) {
        const x0 = lineAt(p.m.l + xpos(0), p.dpr);
        c.save();
        c.strokeStyle = cssVar("--marker");
        c.lineWidth = 1;
        c.setLineDash([3, 3]);
        c.beginPath(); c.moveTo(x0, p.m.t); c.lineTo(x0, p.m.t + p.ph); c.stroke();
        c.restore();
    }
    for (const s of series) {
        c.save();
        c.strokeStyle = s.colour;
        c.lineWidth = 1.5;
        if (s.dash) c.setLineDash([5, 4]);
        c.beginPath();
        let pen = false;
        for (let i = 0; i < s.t.length; ++i) {
            const ti = s.t[i], vi = s.y[i];
            if (!Number.isFinite(ti) || !Number.isFinite(vi)) { pen = false; continue; }
            const x = p.m.l + xpos(ti), y = p.m.t + ypos(vi);
            if (pen) c.lineTo(x, y); else c.moveTo(x, y);
            pen = true;
        }
        c.stroke();
        c.restore();
    }
    if (timeCursorMs !== null && timeCursorMs >= t0 && timeCursorMs <= t1) {
        const cx = lineAt(p.m.l + xpos(timeCursorMs), p.dpr);
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(cx, p.m.t); c.lineTo(cx, p.m.t + p.ph); c.stroke();
        const vals = series.map(s => {
            let best = 0, bestD = Infinity;
            for (let i = 0; i < s.t.length; ++i) {
                const d = Math.abs(s.t[i] - timeCursorMs);
                if (d < bestD) { bestD = d; best = i; }
            }
            const vy = s.y[best];
            if (Number.isFinite(vy)) {
                c.fillStyle = s.colour;
                c.beginPath();
                c.arc(p.m.l + xpos(s.t[best]), p.m.t + ypos(vy), 3, 0, 2 * Math.PI);
                c.fill();
            }
            return (series.length > 1 ? s.label + " " : "") + fnum(vy, 5, 3, true);
        });
        putHtml(el("time-cursor"), fnum(timeCursorMs / displayMs, 5, 3, true) + " " + timeAxis.unit + ": " + vals.join(" · ") + " " + unit);
        put(el("time-cursor"), "title", el("time-cursor").textContent);
    } else {
        putHtml(el("time-cursor"), "");
        put(el("time-cursor"), "title", "");
    }
    p.unclip();
    p.frame(timeAxis.unit, unit);
}

function saveTimeCsv() {
    if (!timeDrawnSeries.length) return;
    const kind = el("time-kind")?.value || "step";
    const s0 = timeDrawnSeries[0];
    const header = ["time_ms", ...timeDrawnSeries.map(s => s.label.replace(/[\s,]+/g, "_") + "_" + kind)].join(",");
    const lines = [header];
    for (let i = 0; i < s0.t.length; ++i) {
        const ti = s0.t[i];
        const row = [ti.toPrecision(8)];
        for (const s of timeDrawnSeries) {
            // Interpolate secondary series onto s0's time grid for clean rectangular CSV.
            let v = NaN;
            if (s === s0) v = s.y[i];
            else if (s.t.length >= 2 && ti >= s.t[0] && ti <= s.t[s.t.length - 1]) {
                let lo = 0, hi = s.t.length - 1;
                while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (s.t[mid] <= ti) lo = mid; else hi = mid; }
                const u = s.t[hi] > s.t[lo] ? (ti - s.t[lo]) / (s.t[hi] - s.t[lo]) : 0;
                v = s.y[lo] + u * (s.y[hi] - s.y[lo]);
            }
            row.push(Number.isFinite(v) ? v.toPrecision(8) : "");
        }
        lines.push(row.join(","));
    }
    const blob = new Blob([lines.join("\n") + "\n"], {type: "text/csv;charset=utf-8"});
    const url = URL.createObjectURL(blob);
    downloadFile(url, "fra-time-" + kind + ".csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

if (timePlot.canvas) {
    timePlot.canvas.addEventListener("pointermove", event => {
        if (!timeViewRange || timeZoom.drag) return;
        const rect = timePlot.canvas.getBoundingClientRect();
        const x = event.clientX - rect.left - timePlot.m.l;
        if (x < 0 || x > timePlot.pw) { timeCursorMs = null; requestDraw("time"); return; }
        timeCursorMs = timeViewRange.t0 + (x / timePlot.pw) * (timeViewRange.t1 - timeViewRange.t0);
        requestDraw("time");
    });
    timePlot.canvas.addEventListener("pointerleave", () => { timeCursorMs = null; requestDraw("time"); });
}
for (const id of ["time-kind", "time-dc", "time-span"]) {
    const c = el(id);
    if (c) c.addEventListener("change", () => {
        if (id === "time-kind" || id === "time-span") timeZoom.reset();
        requestDraw("time");
    });
}
if (el("time-csv")) el("time-csv").addEventListener("click", saveTimeCsv);
el("room-csv").addEventListener("click", () => {
    const r = roomShown();
    if (!r || !r.bands || !r.bands.length) return;
    const num = v => (typeof v === "number" && Number.isFinite(v) ? String(v) : "");
    const textCell = s => (!s ? "" : /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s);
    const cols = ["band", "centre_hz", "low_hz", "high_hz", "edt_s", "t20_s", "t30_s", "r_edt", "r_t20", "r_t30",
                  "curvature_pct", "c50_db", "c80_db", "d50", "ts_ms", "inr_db", "crossing_ms", "note"];
    const lines = r.bands.map(b => [
        b.label, num(b.centre_hz), num(b.low_hz), num(b.high_hz), num(b.edt_s), num(b.t20_s), num(b.t30_s),
        num(b.r_edt), num(b.r_t20), num(b.r_t30), num(b.curvature_pct), num(b.c50_db), num(b.c80_db),
        num(b.d50), num(b.ts_ms), num(b.inr_db), num(b.crossing_ms), textCell(b.note || ""),
    ].join(","));
    const url = URL.createObjectURL(new Blob([[...CsvTime.header(CsvTime.now()), cols.join(","), ...lines, ""]
        .join("\r\n")], {type: "text/csv"}));
    downloadFile(url, fileStem("impulse", r.run) + "-room.csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});

el("wav").addEventListener("click", () => {
    if (impulseSamples) downloadFile("/fra/impulse/" + impulse.run + "?wav=1", fileStem("impulse", impulse.run) + "-impulse.wav");
});
// A measurement as CSV: the history's Save, for the measurement picked last (Section 30.6), named by its number.
function saveResultCsv(result, no) {
    const swept = result.method === "impulse";
    const dual = result.reference >= 0 && !swept;
    const hasDist = !swept && result.rows.length >= 10 && result.rows[6].some(Number.isFinite);
    let headers = dual ? "frequency_hz,h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence" :
        (!result.normalized ? "frequency_hz,gain_db,phase_deg" : phaseDivided(result) ?
            "frequency_hz,relative_gain_db,relative_phase_deg" : "frequency_hz,relative_gain_db,phase_deg");
    const rows = result.rows.slice(0, dual ? 6 : 3);
    // H_r after the coherence where the result has it (rows 13 and 14; framework_plan.md, Section 175.7), the names the
    // user chose
    const withHr = dual && hasHr(result);
    if (withHr) {
        headers += ",hr_db,hr_phase_deg";
        rows.push(result.rows[13], result.rows[14]);
    }
    if (hasDist) {
        headers += ",thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc";  // hd: harmonics, as the gateway's CSV names them
        rows.push(...result.rows.slice(6, 10));
    }
    const snr = snrValues(result);  // the SNR in dB where the result has one (framework_plan.md, Section 45)
    if (snr && snr.some(Number.isFinite)) {
        headers += ",snr_db";
        rows.push(snr);
    }
    const marks = autoMarks(result);  // the automatic level's drive and marks (framework_plan.md, Section 143.7)
    if (marks) {
        headers += ",drive_dbfs,auto_level_mark";
        rows.push(result.rows[11], marks);
    }
    // the gain in physical units after the full-scale columns, H1, H2 and H_r alike; a normalized gain has none
    const scale = gainScale(result);
    if (scale.physical) {
        const re = "_db_re_1_" + csvName(scale.unit);
        for (const [name, row] of dual ? [["h1", 1], ["h2", 3], ...(withHr ? [["hr", 13]] : [])] : [["gain", 1]]) {
            headers += "," + name + re;
            rows.push(result.rows[row].map(v => (Number.isFinite(v) ? v + scale.db : null)));
        }
        headers += ",calibration";
        rows.push(result.rows[0].map(() => csvCalibration()));
    }
    const columns = rows[0].map((_, i) => rows.map(row => row[i]).join(","));
    // the time the file is written before the header (interfaces.md, Section 37)
    // a measurement the 1k Norm switch shows otherwise than measured says so in a comment line
    const normLine = !result.norm_view ? [] : ["# " + (result.normalized ? normWords(result) + " by the 1k Norm switch" :
        "as measured: the run's normalization at 1 kHz undone by the 1k Norm switch")];
    // a curve fit's response added to the list (fra_fit.js) says which table made it: K, T and the roots in Hz, each
    // pair by its upper member
    const s = result.synthesized, roots = list => (list || []).map(([a, b]) => (b ? `${a}+-${b}j` : `${a}`)).join(" ");
    const synthLine = !s || !s.table ? [] : [`# the response of the ${s.name}: K = ${s.table.gain}, T = ` +
        `${s.table.delay} s, poles ${roots(s.table.poles) || "none"}, zeros ${roots(s.table.zeros) || "none"}`];
    const lines = [...CsvTime.header(CsvTime.now()), ...normLine, ...synthLine, headers, ...columns, ""];
    const url = URL.createObjectURL(new Blob([lines.join("\r\n")],
        {type: "text/csv"}));
    downloadFile(url, "fra-" + no + (result.partial ? "-partial" : "") +
        (swept && !result.imported ? "-gated.csv" : ".csv"));
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// The Units list (interfaces.md, Section 22.6): input and output channels both, since the gain is a ratio of the two.
// A new choice, or a new calibration from the gateway, re-expresses the level fields and redraws every plot and the
// result bar at once.
CalUnits.attach(el("units"), {kinds: ["input", "output"], warn: el("units-warn")});
CalUnits.onChange(() => {
    showState();
    displayResult();
});

redraw();
connect();
