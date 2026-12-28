"use strict";
// The Sweeps page (notes/framework/interfaces.md, Section 26.4): the setup of a sweep of level, of frequency or of both
// as a grid, run by the gateway's sweeper (scm_client/sweeper.py, Section 26.3); the chosen quantities plotted
// against the chosen axis, one curve per inner sweep; the gateway's readings beside the plots; the CSV.
//
// Units (Section 22.6; units.js, fra_math.js): the page shows full scale until the user picks volts or sound
// pressure in its Units list. The generator's levels then read at the first output ticked (levelAxisOffsets, its K),
// the received and the reference levels at their inputs, the gain in V/V (fraGainScale); THD+N, THD, the harmonics,
// the SNR and the intermodulation are ratios and stay as measured. The level fields stay in dBFS, as the engine is
// sent them.

const $ = id => document.getElementById(id);
// The automatic refinement's tick box and gear (refine_ui.js; framework_plan.md, Section 108.10): its settings travel in
// the start message and the kept form; the steps it adds come with indexes after the list's.
const refineUi = ScmRefine.mount({prefix: "sw", box: $("sw-refine"), gear: $("sw-refine-gear"), sweeps: true});
// The automatic level's gear beside Start level (auto_level_ui.js; framework_plan.md, Section 143.7): a sweep of
// frequency at one level, each point's drive set from what it measured; both level fields show Auto, the step is
// greyed; its settings travel in the start message and the kept form.
const autoUi = ScmAutoLevel.mount({prefix: "sw", gear: $("sw-auto-gear"), levels: [$("sw-lstart"), $("sw-lstop")],
                                   others: [$("sw-lstep")],
                                   holds: [["response", "Response"], ["reference", "Reference"]],
                                   hold: "response", units: hold => heldUnits(hold)});
// The automatic level's target in the page's units, through the calibration of the input held (framework_plan.md,
// Sections 173.2 and 173.4, case A2): its factor K for dBV and dBu (Eq. 76), its L_FS for dB SPL (Eq. 79), dBFS for an
// input without them or no reference input; the start level and the ceilings stay in dBFS, as the page's own level
// fields are. The popup keeps the target in dBFS and sends it so (Eq. 570).
function heldUnits(hold) {
    const v = $(hold === "reference" ? "sw-reference" : "sw-response").value, ch = Number(v);
    const db = v !== "" && Number.isInteger(ch) && ch >= 0 ? CalUnits.offset(ch, "input") : null;
    return {target: db === null || db === undefined ? {db: 0, unit: "dBFS"} :
        {db, unit: CalUnits.levelUnit(ch, "input")}};
}
// A property of an element written only when it changes: every write of a text, a class, a title or a state makes the
// browser work out the page's style and layout again, which on a slow processor is much of what a status message costs
// (notes/framework/performance_review.md, The pages on weak computers).
function put(e, key, value) {
    if (e[key] !== value) e[key] = value;
}
// style.css, Section 9: one colour per inner sweep
const COLORS = ["--ch1", "--ch2", "--ch3", "--ch4", "--cross", "--marker"];
const DASHES = [[], [6, 4], [2, 3], [8, 3, 2, 3]];  // a quantity's series: solid, dashed, dotted, dash-dot
const MAX_STEPS = 10000000;  // the gateway's memory guard (kSweepMaxSteps; plan Section 57)
const TWIN_DEFAULT_HZ = {smpte: 7000, din: 8000, aes17: 7993, ccif: 19000};  // the methods' own pairs (Section 26.3)
const STOP_WORDS = {clip: "clipping", thdn: "THD+N limit", compression: "compression limit"};
const OUT_KEY = "scm-ui:/sweeps:outputs";  // the outputs ticked, kept across reloads

let socket = null, deviceState = null, pending = false;
let status = {run: 0, phase: "idle", done: 0, total: 0, message: ""};
let result = null;  // the newest sweep_result of a sweep that ended
let live = null;    // the running sweep as the page knows it: {run, settings, points, sample_rate}
let lastStart = null;  // the settings last sent, for a sweep this page started
let cursor = null;  // {quantity, curve, index} of the point under the pointer
// The warning line's two kinds (ui_audit.md, SWP-4): the gateway's warning about the sweep running (its reply's
// `warning`), and the rates' mismatch that keeps Run disabled, which takes the line while it lasts.
let sweepWarning = "", rateWarning = "";
// The field error on the message line, by its kind (startMessage's key), "" for none: it goes once the fields no longer
// give it (ui_audit.md, SWP-17).
let fieldError = "";

const measuring = () => status.phase === "measuring";
// The delay kept, shared with the FRA page (fra_align; framework_plan.md, Section 89.7; interfaces.md, Section 13.5),
// or null before the gateway has said; and the run of an alignment this page started, whose status it shows.
let alignment = null, alignRun = 0;
const fraBusy = () => ["aligning", "measuring", "analyzing"].includes(deviceState?.fra_phase);
const lowestOutput = mask => 31 - Math.clz32(mask & -mask);

// ---- the quantities -------------------------------------------------------------------------------------------------
// Each gives, for a point, its values in the plot's units (one per series) and the units' label.
const dbOfPct = v => (v === null || v === undefined || !(v > 0) ? null : 20 * Math.log10(v / 100));
const QUANTITIES = {
    level: {series: (p, u) => [p.input_dbfs === null ? null : p.input_dbfs + u.input.db], unit: u => u.input.unit,
            names: [""]},
    gain: {series: (p, u) => [p.gain_db === null ? null : p.gain_db + u.gain.db], unit: u => u.gain.dbUnit,
           names: [""]},
    thdn: {series: p => [p.thdn_db], unit: () => "dB", names: [""]},
    thd: {series: p => [p.thd_db], unit: () => "dB", names: [""]},
    harmonics: {series: p => [0, 1, 2, 3].map(k => (p.hd_dbc && p.hd_dbc[k] !== undefined ? p.hd_dbc[k] : null)),
                unit: () => "dBc", names: ["2nd ", "3rd ", "4th ", "5th "]},
    phase: {series: p => [p.phase_deg], unit: () => "°", names: [""]},
    snr: {series: p => [p.snr_db], unit: () => "dB", names: [""]},
    imd: {series: p => [dbOfPct(p.imd_pct), dbOfPct(p.d2_pct), dbOfPct(p.d3_pct)], unit: () => "dB",
          names: ["IMD ", "d2 ", "d3 "]},
    // the drive each point was measured at, under the automatic level only (its points carry a mark; Section 143.7)
    drive: {series: (p, u) => [Number.isInteger(p.auto_level_mark) ? p.level_dbfs + u.output.db : null],
            unit: u => u.output.unit, names: [""]},
};
// Each plot with what it was last drawn from (draw): its geometry, computed again only when the data or its size change,
// and the picture on its canvas, so that a plot whose picture would not change is not drawn again.
const plots = Object.keys(QUANTITIES).map(q => ({
    q, panel: $("sw-p-" + q), readout: $("sw-p-" + q + "-cursor"),
    plot: new Plot($("sw-c-" + q), 18, () => requestDraw(q, true), {boxedAxes: true}),  // at once after a resize
    geom: null, picture: null, pictureAt: "", stale: true,
}));

// The plots are drawn in animation frames through one scheduler (display.js; interfaces.md, Section 9.7): a request
// marks plots, and draw() then draws those marked together, at most as often as the display setting allows, so that a
// resize, a pointer move and a sweep's status that come in one frame cost one drawing of the plots they concern, not
// one of every plot each. markPlots(which) asks for the plots named (all without a name) where their picture would
// change: other data, units or axis, another size, the cursor moved on them. requestDraw(which) draws them whatever:
// after a resize, which empties a canvas, and after a change of the theme's colours (plot.js calls requestDraw()).
const markPlots = ScmDisplay.scheduler(plots.map(item => item.q), draw);
function requestDraw(which, now = false) {
    const names = typeof which === "string" ? [which] : Array.isArray(which) ? which : null;
    for (const item of plots) if (!names || names.includes(item.q)) item.stale = true;
    if (now) markPlots.now(which); else markPlots(which);  // now: after a resize, which emptied the canvas
}
// Zooming (interfaces.md, Section 9.8): the plots share one x view over the swept quantity and one list of steps.
const sweepZoom = new ZoomGroup();
for (const item of plots)
    zoomButtons("sw-c-" + item.q, new Zoom(item.plot, {group: sweepZoom, onChange: () => requestDraw(item.q)}));
// The zoom's state, as part of what a plot's geometry is kept for (plotGeometry).
const zoomState = p => JSON.stringify([p.zoom.group.x, p.zoom.yView]);

// ---- the setup ------------------------------------------------------------------------------------------------------
const num = id => Number($(id).value);

// The active inputs of a stream of count channels, from 0 (framework_plan.md, Section 145.12), and a channel in use
// that they leave out, -1 for none (Section 145.13).
function activeOf(count, inUse) {
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(count)
                                                      : Array.from({length: count}, (_, i) => i + 1)).map(c => c - 1);
    const u = Number(inUse);
    return {act, extra: inUse !== null && inUse !== "" && Number.isInteger(u) && u >= 0 && u < count &&
        !act.includes(u) ? u : -1};
}
// A list of the active inputs, values from 0 (with None first, ""), the channel in use kept and marked "(not
// active)"; built again only when what it offers changes.
function channelOptions(sel, count, withNone, inUse) {
    const {act, extra} = activeOf(count, inUse);
    const key = `${count}|${withNone}|${act.join(",")}|${extra}`;
    if (sel.dataset && sel.dataset.chans === key) return;
    if (sel.dataset) sel.dataset.chans = key;
    const keep = sel.value;
    const opts = [];
    if (withNone) opts.push(new Option("None", ""));
    for (const c of extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act)
        opts.push(new Option(String(c + 1) + (c === extra ? " (not active)" : ""), String(c)));
    sel.replaceChildren(...opts);
    if ([...sel.options].some(o => o.value === keep)) sel.value = keep;
    else sel.value = withNone ? "" : "0";
}

function savedOutputs() {
    try { return Number(localStorage.getItem(OUT_KEY)) >>> 0 || 1; } catch (e) { return 1; }
}

// The stimulus outputs: a tick box per output channel, at least one ticked; the choice is kept for this page.
function outputBoxes(count) {
    const box = $("sw-outputs");
    if (box.children.length !== count) {
        box.replaceChildren();
        const mask = savedOutputs();
        for (let j = 0; j < count; j++) {
            const lab = document.createElement("label");
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.value = String(j);
            cb.checked = (mask >>> j & 1) === 1 || (j === 0 && !(mask & ((1 << count) - 1)));
            cb.addEventListener("change", () => {
                if (outputMask() === 0) { cb.checked = true; return; }  // at least one output
                try { localStorage.setItem(OUT_KEY, String(outputMask())); } catch (e) { /* not kept */ }
                sendSetup();
                showState();
            });
            lab.append(cb, " " + (j + 1) + " ");
            box.append(lab);
        }
    }
    for (const cb of box.querySelectorAll("input")) put(cb, "disabled", measuring() || pending);
}

function outputMask() {
    let mask = 0;
    for (const cb of $("sw-outputs").querySelectorAll("input")) if (cb.checked) mask |= 1 << Number(cb.value);
    return mask >>> 0;
}

// The lists of levels and frequencies as the gateway makes them (scm_client/sweeper.py, level_list and freq_list).
function levelCount() {
    if (autoUi.value().on) return 1;  // one level, the automatic level's (Section 143.7)
    const a = num("sw-lstart"), b = num("sw-lstop"), s = num("sw-lstep");
    if (!(Number.isFinite(a) && Number.isFinite(b)) || a > b) return null;
    if (a === b) return 1;
    return s > 0 ? Math.floor((b - a) / s + 1e-9) + 1 : null;
}

function freqCount() {
    if ($("sw-fmode").value === "one") return 1;
    const a = num("sw-fstart"), b = num("sw-fstop"), ppd = num("sw-fppd");
    if (!(a > 0 && b > a && ppd >= 1)) return null;
    return Math.max(2, Math.ceil(ppd * Math.log10(b / a) - 1e-9) + 1);
}

function stopValue(id) {
    return $(id + "-on").checked && Number.isFinite(num(id)) ? num(id) : null;
}

// The start message (Section 26.3), or a reason the page does not send it, with its kind (key).
function startMessage() {
    const nl = levelCount(), nf = freqCount();
    if (nl === null)
        return {key: "levels", error: "The stop level must not lie below the start level, and the step must be above 0."};
    if (nf === null) return {key: "freqs", error: "The stop frequency must lie above the start frequency."};
    if (nl * nf > MAX_STEPS)
        return {key: "steps", error: `${nl} levels by ${nf} frequenc${nf > 1 ? "ies" : "y"} make ${nl * nf} steps; ` +
            `at most ${MAX_STEPS}.`};
    const ref = $("sw-reference").value;
    if (ref !== "" && ref === $("sw-response").value)
        return {key: "inputs", error: "Choose different response and reference inputs."};
    const freqs = $("sw-fmode").value === "one" ? {start_hz: num("sw-fstart")} :
        {start_hz: num("sw-fstart"), stop_hz: num("sw-fstop"), per_decade: num("sw-fppd")};
    const vrms = stopValue("sw-stop-vrms"), w = stopValue("sw-stop-w");
    return {
        type: "sweep", action: "start", stimulus: $("sw-stimulus").value, outputs: outputMask(),
        response: num("sw-response"), reference: ref === "" ? null : Number(ref), input: $("sw-input").value,
        levels: {start_dbfs: num("sw-lstart"), stop_dbfs: num("sw-lstop"), step_db: num("sw-lstep")}, freqs,
        order: $("sw-order").value, settle_ms: num("sw-settle"), dwell_ms: num("sw-dwell"),
        window: $("sw-window").value, harmonics: num("sw-harmonics"), thdn_target_pct: num("sw-target"),
        stops: {thdn_db: stopValue("sw-stop-thdn"), compression_db: stopValue("sw-stop-comp"), max_vrms: vrms,
                max_w: w, load_ohm: w !== null ? num("sw-stop-load") : null},
        refine: refineUi.value(),
        auto_level: autoUi.value(),
    };
}

// The lowest tone a step at frequency f plays: f, or of a twin tone's pair the lower, 60, 250 and 41 Hz for SMPTE, DIN
// and AES17 and f for CCIF, as the gateway's sweep_twin_tones (Section 26.3).
const TWIN_LOW_HZ = {smpte: 60, din: 250, aes17: 41};
const lowestTone = f => Math.min(TWIN_LOW_HZ[$("sw-stimulus").value] ?? f, f);  // the lower of the pair, as the gateway

// The steps' frequencies, as the gateway spaces them: one, or nf evenly on a logarithmic axis with both ends.
function stepFrequencies(nf) {
    const a = num("sw-fstart");
    if (nf === 1) return [a];
    const b = num("sw-fstop");
    return Array.from({length: nf}, (_, k) => a * Math.pow(b / a, k / (nf - 1)));
}

// The steps' count and the time they take (plan, Eq. 339): settle, each step's dwell, the longer of Dwell and 16
// periods of its lowest tone (Eq. 338), and about 40 ms of command per step; every level plays every frequency.
function stepsLine() {
    const nl = levelCount(), nf = freqCount();
    const line = $("sw-steps");
    if (nl === null || nf === null) { put(line, "textContent", ""); put(line, "title", ""); return; }
    const n = nl * nf;
    const settle = num("sw-settle"), dwell = num("sw-dwell");
    const perLevel = stepFrequencies(nf).reduce((t, f) => t + settle + Math.max(dwell, 16000 / lowestTone(f)) + 40, 0);
    const s = nl * perLevel / 1000;
    const t = s < 90 ? `${Math.round(s)} s` : `${(s / 60).toFixed(1)} min`;
    const text = `${nl} level${nl > 1 ? "s" : ""} × ${nf} frequenc${nf > 1 ? "ies" : "y"}: ${n} steps, about ${t}`;
    put(line, "textContent", text);
    put(line, "title", text);
    put(line, "className", "small value" + (n > MAX_STEPS ? " status-error" : ""));
}

function stopsSummary() {
    const parts = [];
    if ($("sw-stop-thdn-on").checked) parts.push(`THD+N > ${$("sw-stop-thdn").value} dB`);
    if ($("sw-stop-comp-on").checked) parts.push(`gain -${$("sw-stop-comp").value} dB`);  // the hyphen-minus (SWP-10)
    if ($("sw-stop-vrms-on").checked) parts.push(`${$("sw-stop-vrms").value} V rms`);
    if ($("sw-stop-w-on").checked) parts.push(`${$("sw-stop-w").value} W into ${$("sw-stop-load").value} Ω`);
    const text = "Stop rules: clipping" + (parts.length ? ", " + parts.join(", ") : "");
    put($("sw-stops-sum"), "textContent", text);
    put($("sw-stops-sum"), "title", text);
}

// The rows the setup shows follow the frequencies' mode, a grid of both lists, the stimulus and the axis; they are set
// again only when one of these changes (fieldsShown, their key), not at every state and status of the gateway, which
// call this through showState.
let fieldsShown = null;
function showFields() {
    const range = $("sw-fmode").value === "range";
    const grid = range && (levelCount() || 0) > 1;
    const st = $("sw-stimulus").value;
    const power = $("sw-axis").value === "power";
    const key = `${range}|${grid}|${st}|${power}`;
    if (key !== fieldsShown) {
        fieldsShown = key;
        for (const e of document.querySelectorAll("[data-range]")) {
            put(e, "hidden", !range);
            if (e.tagName === "INPUT") put(e, "disabled", !range);
        }
        for (const e of document.querySelectorAll("[data-grid]")) {
            put(e, "hidden", !grid);
            if (e.tagName === "SELECT") put(e, "disabled", !grid);
        }
        // a twin tone's labels short enough for the label column (ui_audit.md, SWP-15)
        put($("sw-fstart-lab"), "textContent", st === "tone" ? (range ? "Start (Hz)" : "Frequency (Hz)") :
            (st === "ccif" ? "Lower tone" : "Upper tone") + (range ? ", start (Hz)" : " (Hz)"));
        for (const e of document.querySelectorAll("[data-power]")) put(e, "hidden", !power);
    }
    stepsLine();
    stopsSummary();
    fieldCheck();
}

// A field error on the message line goes once the fields no longer give it, and follows them while they still do (the
// count of steps over the limit); it is checked again at every change of a field (ui_audit.md, SWP-17).
function fieldCheck() {
    if (!fieldError) return;
    const m = startMessage();
    if (m.key !== fieldError) say("", "");
    else if ($("sw-message").textContent !== m.error) {
        say(m.error, "status-error");
        fieldError = m.key;
    }
}

// The setup, its buttons and lines from the state, the sweep's status and what is shown; every value written only when
// it changes. Nothing is written while the tab is hidden (hiddenNow).
function showState() {
    if (hiddenNow()) return;
    const ins = deviceState?.input, outs = deviceState?.output;
    const ss = deviceState?.sweep_settings || {};
    channelOptions($("sw-response"), ins?.channels ?? 0, false, ss.response);
    channelOptions($("sw-reference"), ins?.channels ?? 0, true, ss.reference);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));
    const available = Boolean(deviceState?.engine && ins?.state === "running" && outs?.state === "running");
    const rates = available && ins.rate !== outs.rate;
    const active = measuring();
    put($("sw-settings"), "disabled", active || pending);
    refineUi.disable(active || pending);
    autoUi.disable(active || pending);
    autoUi.allowHolds($("sw-reference").value === "" ? ["response"] : ["response", "reference"]);
    autoUi.syncUnits();  // the target in the units of the input held, after its channel lists (Section 173.4)
    // the stop rules and the Units list lie outside the settings' fieldset, and are held with it while a sweep runs
    // (ui_audit.md, SWP-19): the rules went with the start and a change would not reach the sweep; Units, which changes
    // only what is shown, is held as well, as the audit asks
    for (const e of $("sw-stops-box").querySelectorAll("input")) put(e, "disabled", active || pending);
    put($("sw-units"), "disabled", active || pending);
    put($("sw-start"), "disabled", !available || rates || active || pending);
    // Align delay plays its burst as a sweep would play its tones; x forgets the delay kept (Section 89.7)
    put($("sw-align-run"), "disabled", !available || rates || active || pending || fraBusy() || levelCount() === null);
    put($("sw-align-forget"), "disabled", !alignment?.have || active || pending || fraBusy());
    put($("sw-cancel"), "disabled", !active || pending);
    const r = shown();
    put($("sw-export"), "disabled", !r?.points?.length);
    // Save CSV of a sweep that has not ended writes the points measured so far, and says so (ui_audit.md, SWP-23)
    const partial = r && r === live ?
        "Saves the points measured so far: the sweep is still running, and its readings come when it ends." : "";
    put($("sw-export"), "title", partial);
    put($("sw-progress"), "max", status.total || 1);
    put($("sw-progress"), "value", status.done || 0);
    // the header's status line: the gateway's warnings and errors, after "sweeping" while the gateway's sweeper runs
    // (header.js); before the first state it says it is connecting
    globalThis.ScmHeader?.connection(socket, deviceState, deviceState?.sweep?.running ? "sweeping" : "");
    // The device line names the devices, with their rate while they share one; the rates' mismatch, which keeps Run
    // disabled, is on the warning line (ui_audit.md, SWP-4). While the gateway is not reachable, and before its first
    // state, the line is empty: the header's status line says so (interfaces.md, Section 8.3).
    const dev = $("sw-devices");
    let devText;
    if (available) {
        devText = outs.device + " → " + ins.device + (rates ? "" : `, ${ins.rate} Hz`);
        put(dev, "className", "small");
    } else {
        devText = !deviceState || !socket || socket.readyState !== WebSocket.OPEN ? "" :
            !deviceState.engine ? "No engine." : ins?.state !== "running" ? "No input stream running: open it from Scope and spectrum." :
                "No output stream running.";
        put(dev, "className", "small status-error");
    }
    put(dev, "textContent", devText);
    put(dev, "title", devText);
    rateWarning = rates ? `Rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz.` : "";
    showWarning();
    const filt = [...$("sw-input").options].find(o => o.value === "filtered");
    if (filt) {
        put(filt, "disabled", !(deviceState?.filter && deviceState.filter.active));
        if (filt.disabled && $("sw-input").value === "filtered") $("sw-input").value = "raw";
    }
    showFields();
}

// ---- what is shown --------------------------------------------------------------------------------------------------
// A result marked `earlier` is of a gateway that has since restarted (followSweep): any sweep of the new one is newer.
const shown = () => (live && (!result || result.earlier || live.run > result.run) ? live : result);

// The units of a sweep's levels and gain (Section 22.6): the generator's level at its first output, the received level
// at the response input, the reference level at the reference input, each in dBFS where the calibration lacks K.
function unitsOf(r) {
    const s = r?.settings || {};
    const out = s.outputs ? lowestOutput(s.outputs) : null;
    const sys = CalUnits.system();
    const ax = levelAxisOffsets(sys, out, s.response ?? null, CalUnits.offset);
    const refAx = levelAxisOffsets(sys, null, s.reference ?? null, CalUnits.offset).input;
    const gain = fraGainScale(sys, {response: s.response ?? 0, reference: -1, output: out, outputs: s.outputs,
                                     normalized: false}, CalUnits.factor);
    return {output: ax.output, input: ax.input, ref: refAx, gain};
}

// The curves: the points of each inner sweep in the order of its variable, which rises: the order measured, but for the
// steps the automatic refinement inserted between two measured ones (framework_plan.md, Section 108.10).
function curvesOf(r) {
    const by = new Map();
    for (const p of r?.points ?? []) {
        if (!by.has(p.outer)) by.set(p.outer, []);
        by.get(p.outer).push(p);
    }
    const key = r?.settings?.order === "freqs_inner" ? "freq_hz" : "level_dbfs";
    for (const pts of by.values()) pts.sort((a, b) => a[key] - b[key]);  // stable: equal values keep their order
    return [...by.entries()].sort((a, b) => a[0] - b[0]).map(([outer, pts]) => ({outer, pts}));
}
// A point of the list's steps, not one the refinement added (indexed after the list's total).
const listStep = (r, p) => !(Number.isFinite(r?.total) && p.index >= r.total);

// The name of an inner sweep: its frequency in a family of level sweeps, its level in a family of frequency sweeps.
function curveName(r, outer, u) {
    const s = r?.settings || {};
    if (s.order === "freqs_inner") {
        if (s.auto_level?.on) return "Automatic level";  // each point at its own drive (Section 143.7)
        const lv = (s.levels_dbfs || [])[outer];
        return lv === undefined ? `sweep ${outer + 1}` : `${(lv + u.output.db).toFixed(1)} ${u.output.unit}`;
    }
    const f = (s.freqs_hz || [])[outer];
    return f === undefined ? `sweep ${outer + 1}` : fmtHz(f);
}

function fmtHz(f) {
    return Engineering.frequency(f);
}

// The axis chosen, for a point: its value and the axis's unit and scale; null where the point has no value there.
function axisOf(r, u) {
    const kind = $("sw-axis").value;
    const s = r?.settings || {};
    if (kind === "freq") return {kind, log: true, unit: "Hz", x: p => p.freq_hz, measured: false};
    if (kind === "gen")
        return {kind, log: false, unit: u.output.unit, x: p => p.level_dbfs + u.output.db, measured: false};
    if (kind === "recv")
        return {kind, log: false, unit: u.input.unit, measured: true,
                x: p => (p.input_dbfs === null ? null : p.input_dbfs + u.input.db)};
    if (kind === "ref") {
        // what is missing, in a short fixed text for the plots (ui_audit.md, SWP-12)
        if (s.reference === null || s.reference === undefined) return {kind, missing: "No reference input"};
        return {kind, log: false, unit: u.ref.unit, x: p => (p.ref_dbfs === null ? null : p.ref_dbfs + u.ref.db),
                measured: true};
    }
    // the power into R from the received level and the response input's K (plan, Eq. 105), in W on a log axis
    const k = CalUnits.factor(s.response ?? 0, "input", "dbv");
    const load = num("sw-load");
    if (!k) return {kind, missing: `No K for input ${(s.response ?? 0) + 1} (Calibration page)`};
    if (!(load > 0)) return {kind, missing: "No load resistance"};
    // sig: what the axis takes from outside the sweep and its units (the K and the load), so that a change of either
    // draws the plots again (plotData)
    return {kind, log: true, unit: "W", measured: true, sig: `${k}|${load}`,
            x: p => (p.input_dbfs === null ? null : (k * 10 ** (p.input_dbfs / 20)) ** 2 / (2 * load))};
}

// A curve's drawn points, and their values on the axis: in the order measured, on a measured axis only while the axis
// value rises (the frequency axis is never measured).
function drawnPoints(pts, ax) {
    const out = [], xs = [];
    let last = -Infinity, folded = 0;
    for (const p of pts) {
        const x = ax.x(p);
        if (x === null || !Number.isFinite(x) || (ax.log && !(x > 0))) continue;
        if (ax.measured && ax.kind !== "freq" && !(x > last)) { folded++; continue; }
        last = x;
        out.push(p);
        xs.push(x);
    }
    return {pts: out, xs, folded};
}

// The 1, 2 and 5 of each decade from x0 to x1: the grid of a logarithmic axis at home. (Not logTicks: plot.js has a
// logTicks of its own, which the zoomed grids use, and a top-level function of this script would replace it.)
function decadeTicks(x0, x1) {
    const ticks = [];
    for (let d = Math.floor(Math.log10(x0)); d <= Math.ceil(Math.log10(x1)); d++)
        for (const m of [1, 2, 5]) {
            const v = m * 10 ** d;
            if (v >= x0 * (1 - 1e-9) && v <= x1 * (1 + 1e-9)) ticks.push(v);
        }
    return ticks;
}

function tickText(v, unit, density) {
    if (unit === "Hz") return logFrequencyLabel(v, density);
    return String(Number(v.toPrecision(3)));
}

// What the plots are drawn from: the sweep shown, its units and axis, and each inner sweep's drawn points with their
// values on the axis, and the most steps a folded axis leaves out of one. Computed again only when one of these changes
// (another result, a new point, the units, the axis or its load), not at every drawing: a pointer move draws.
let plotSource = null;
function plotData() {
    const r = shown();
    const u = unitsOf(r);
    const ax = axisOf(r, u);
    const n = r?.points?.length ?? 0;  // a running sweep's points are added to the same object
    const sig = `${JSON.stringify(u)}|${ax.kind}|${ax.missing || ""}|${ax.sig || ""}`;
    const old = plotSource;
    if (old && old.r === r && old.n === n && old.sig === sig) return old;
    let folded = 0;
    const curves = curvesOf(r).map(c => {
        if (ax.missing) return {outer: c.outer, pts: [], xs: []};  // nothing is drawn against a missing axis
        const d = drawnPoints(c.pts, ax);
        folded = Math.max(folded, d.folded);
        return {outer: c.outer, pts: d.pts, xs: d.xs};
    });
    return (plotSource = {r, n, sig, u, ax, curves, folded});
}

// A plot's geometry for the data `d` at the plot's present size: the axes' ranges, the values of each series by curve
// (NaN where a point has none) with their places in the canvas, and the places of all values in the order the cursor
// searches them (curve, series, point). Computed again only when the data or the plot's size change, so that a pointer
// move draws from it; ranges are found in loops, without the arrays a spread into Math.min would build.
function plotGeometry(item, d) {
    const p = item.plot, m = p.m, old = item.geom;
    if (old && old.d === d && old.w === p.w && old.h === p.h && old.ml === m.l && old.mr === m.r && old.mt === m.t &&
        old.mb === m.b && old.zoom === zoomState(p)) return old;
    const g = item.geom = {d, w: p.w, h: p.h, ml: m.l, mr: m.r, mt: m.t, mb: m.b, empty: "", lines: [], hits: 0,
                           zoom: zoomState(p)};
    const Q = QUANTITIES[item.q], ax = d.ax;
    // short fixed texts on the plots, cut to the plot's width; the gateway's own words go to the message line under the
    // progress bar only (ui_audit.md, SWP-12)
    if (!d.curves.length || ax.missing) {
        g.empty = ax.missing || "No points";
        g.xUnit = ax.unit || "";
        return g;
    }
    const nSeries = Q.names.length;
    let x0 = Infinity, x1 = -Infinity, bottom = Infinity, top = -Infinity, hits = 0;
    const values = d.curves.map(c => {
        const vals = Array.from({length: nSeries}, () => new Float64Array(c.pts.length));
        for (let i = 0; i < c.pts.length; i++) {
            x0 = Math.min(x0, c.xs[i]);
            x1 = Math.max(x1, c.xs[i]);
            const v = Q.series(c.pts[i], d.u);
            for (let s = 0; s < nSeries; s++) {
                const y = v[s];
                if (y === null || !Number.isFinite(y)) { vals[s][i] = NaN; continue; }
                vals[s][i] = y;
                bottom = Math.min(bottom, y);
                top = Math.max(top, y);
                hits++;
            }
        }
        return vals;
    });
    if (!hits) {
        g.empty = "No values for this quantity";
        g.xUnit = ax.unit;
        return g;
    }
    if (ax.log) {
        if (x1 / x0 < 1.5) { x0 /= 1.25; x1 *= 1.25; }
    } else if (x1 - x0 < 1) { x0 -= 0.5; x1 += 0.5; }
    const pw = p.pw, ph = p.ph;
    let dy = niceStep(Math.max(item.q === "gain" || item.q === "phase" ? 1 : 10, top - bottom + 0.2), 5);
    let lo = Math.floor((bottom - 0.1) / dy) * dy, hi = Math.ceil((top + 0.1) / dy) * dy;
    // the view (Section 9.8): another axis kind or unit on x drops the shared x view, another unit on y this plot's y
    // view; then the swept quantity's range shared by the plots and y of this plot alone
    const xAxis = ax.kind + "|" + ax.unit, yAxis = Q.unit(d.u);
    if (sweepZoom.xAxis !== undefined && sweepZoom.xAxis !== xAxis) p.zoom.reset("x");
    sweepZoom.xAxis = xAxis;
    if (item.yAxis !== undefined && item.yAxis !== yAxis) p.zoom.reset("y");
    item.yAxis = yAxis;
    const view = p.zoom.view({x: [x0, x1], xlog: ax.log, y: [lo, hi]});
    [x0, x1] = view.x;
    if (view.yZoomed) {
        [lo, hi] = view.y;
        dy = niceStep(hi - lo, 5);
    }
    g.zoom = zoomState(p);
    const xpos = ax.log ? v => pw * Math.log10(v / x0) / Math.log10(x1 / x0) : v => pw * (v - x0) / (x1 - x0);
    const ypos = v => ph * (hi - v) / (hi - lo);
    Object.assign(g, {x0, x1, dy, lo, hi, xZoomed: view.xZoomed, xpos, ypos, hits, hitX: new Float64Array(hits),
                      hitY: new Float64Array(hits), hitLine: new Int32Array(hits), hitPoint: new Int32Array(hits),
                      hitS: new Int32Array(hits)});
    let k = 0;
    g.lines = d.curves.map((c, li) => {
        const n = c.pts.length, X = new Float64Array(n);
        for (let i = 0; i < n; i++) X[i] = m.l + xpos(c.xs[i]);
        const Y = values[li].map(vals => {
            const out = new Float64Array(n);
            for (let i = 0; i < n; i++) out[i] = m.t + ypos(vals[i]);
            return out;
        });
        for (let s = 0; s < nSeries; s++)
            for (let i = 0; i < n; i++) {
                if (Number.isNaN(values[li][s][i])) continue;
                g.hitX[k] = X[i];
                g.hitY[k] = Y[s][i];
                g.hitLine[k] = li;
                g.hitPoint[k] = i;
                g.hitS[k++] = s;
            }
        return {outer: c.outer, pts: c.pts, X, Y, values: values[li]};
    });
    return g;
}

// Draws a plot from its geometry: the grid, a line per series of each curve with a dot per point and a ring where the
// point clipped or a stop rule acted, and the cursor with its readout.
function paintPlot(item, g) {
    const p = item.plot, d = g.d, u = d.u, ax = d.ax, Q = QUANTITIES[item.q];
    p.begin();
    if (g.empty) {
        p.frame(g.xUnit, Q.unit(u));
        p.message(fitSweepText(p.ctx, g.empty, p.pw - 8));
        showReadout(item, "");
        return;
    }
    const {x0, x1, dy, lo, hi, xpos, ypos} = g;
    const density = p.pw / Math.log10(x1 / x0);
    if (ax.log && g.xZoomed) {  // a zoomed logarithmic axis: the lines of plot.js's grids (Section 9.8)
        const step = Math.log10(x1 / x0) < 0.3 ? linearTicks(x0, x1, 5).step : null;
        const ticks = ax.unit === "Hz" ? zoomFrequencyTicks(x0, x1, density) :
            logTicks(x0, x1).map(v => [v, step !== null ? fmt(v, step) : tickText(v, ax.unit, density)]);
        for (const [v, label] of ticks) p.gridX(xpos(v), label);
    } else if (ax.log) {
        for (const v of decadeTicks(x0, x1)) p.gridX(xpos(v), tickText(v, ax.unit, density));
    } else {
        const dx = niceStep(x1 - x0, p.pw < 360 ? 5 : 9);
        for (let v = Math.ceil(x0 / dx) * dx; v <= x1 + dx / 100; v += dx) p.gridX(xpos(v), fmt(v, dx));
    }
    for (let v = Math.ceil(lo / dy - 1e-9) * dy; v <= hi + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));
    p.clip();
    const c = p.ctx, nSeries = Q.names.length;
    for (const line of g.lines) {
        const color = cssVar(COLORS[line.outer % COLORS.length]);
        c.strokeStyle = c.fillStyle = color;
        c.lineWidth = 1.5;
        const n = line.X.length;
        for (let s = 0; s < nSeries; s++) {
            const Y = line.Y[s], vals = line.values[s];
            c.setLineDash(DASHES[s % DASHES.length]);
            c.beginPath();
            let on = false;
            for (let i = 0; i < n; i++) {
                if (Number.isNaN(vals[i])) { on = false; continue; }
                if (on) c.lineTo(line.X[i], Y[i]); else c.moveTo(line.X[i], Y[i]);
                on = true;
            }
            c.stroke();
        }
        c.setLineDash([]);
        // a dot per point, the curve's dots in one path filled once, series by series; a ring where the point clipped
        // or a stop rule acted, or, on the Stimulus level plot, where the automatic level kept it outside the band,
        // over the dots before it, as when each dot was filled on its own
        c.beginPath();
        for (let s = 0; s < nSeries; s++) {
            const Y = line.Y[s], vals = line.values[s];
            for (let i = 0; i < n; i++) {
                if (Number.isNaN(vals[i])) continue;
                const X = line.X[i];
                c.moveTo(X + 2.2, Y[i]);
                c.arc(X, Y[i], 2.2, 0, 2 * Math.PI);
                const pt = line.pts[i];
                if (!pt.clipped && !pt.stopped_by && !(item.q === "drive" && pt.auto_level_mark >= 1)) continue;
                c.fill();
                c.save();
                c.strokeStyle = cssVar("--marker");
                c.beginPath();
                c.arc(X, Y[i], 6, 0, 2 * Math.PI);
                c.stroke();
                c.restore();
                c.beginPath();
            }
        }
        c.fill();
    }
    let here = -1;
    if (cursor && cursor.q === item.q)
        for (let k = 0; k < g.hits; k++) {
            const line = g.lines[g.hitLine[k]];
            if (line.outer === cursor.outer && line.pts[g.hitPoint[k]].index === cursor.index && g.hitS[k] === cursor.s) {
                here = k;
                break;
            }
        }
    if (here >= 0) {
        const X = g.hitX[here], line = g.lines[g.hitLine[here]], i = g.hitPoint[here], s = g.hitS[here];
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(X, p.m.t); c.lineTo(X, p.m.t + p.ph); c.stroke();
        const q = line.pts[i], v = line.values[s][i];
        // A level sweep can repeat one frequency. Only distinct points constrain the precision.
        let spacing = Infinity;
        for (let k = 0; k < g.hits; k++) {
            const delta = Math.abs(g.lines[g.hitLine[k]].pts[g.hitPoint[k]].freq_hz - q.freq_hz);
            if (delta > 0) spacing = Math.min(spacing, delta);
        }
        const extra = item.q === "thdn" && q.thdn_pct !== null ? `, ${fixedText(q.thdn_pct, 4)} %` :
            item.q === "thd" && q.thd_pct !== null ? `, ${fixedText(q.thd_pct, 4)} %` : "";
        // the step's level and frequency, which name its curve too, so the curve's name is not repeated (SWP-16)
        showReadout(item, `${(q.level_dbfs + u.output.db).toFixed(1)} ` +
            `${u.output.unit}, ${Engineering.cursorFrequency(q.freq_hz, spacing)}: ${Q.names[s]}${fixedText(v, 2)} ` +
            `${Q.unit(u)}${extra}` +
            (q.clipped ? ", clipping" : "") + (q.break ? ", a break in the input" : "") +
            (q.stopped_by ? `, stopped (${STOP_WORDS[q.stopped_by]})` : "") +
            (item.q !== "drive" || !(q.auto_level_mark >= 1) ? "" :
                q.auto_level_mark === 4 ? ", left out" : ", " + ScmAutoLevel.MARKS[q.auto_level_mark]));
    } else showReadout(item, "");
    p.unclip();
    p.frame(ax.unit, Q.unit(u));
}

// A plot's cursor readout, its full text as its title, written only when it changes.
function showReadout(item, text) {
    put(item.readout, "textContent", text);
    put(item.readout, "title", text);
}

// Draws the plots in `set` (a Set of their names, from the scheduler), each only where its picture would change or it
// was asked for whatever (requestDraw; `stale`); without a set, every plot shown (the checks call draw()). The key and
// the result line follow.
function draw(set) {
    const d = plotData();
    // whether each plot shows, all read before anything is written: a read of offsetParent (plot.js, visible) after a
    // readout was written would make the browser lay the page out again, once for each plot
    const shows = plots.map(item => !item.panel.hidden && item.plot.visible);
    plots.forEach((item, i) => {
        if (!shows[i] || (set && !set.has(item.q))) return;
        const g = plotGeometry(item, d);
        const at = cursor && cursor.q === item.q ? `${cursor.outer}|${cursor.index}|${cursor.s}` : "";
        if (set && !item.stale && item.picture === g && item.pictureAt === at) return;  // its canvas shows this already
        item.stale = false;
        item.picture = g;
        item.pictureAt = at;
        paintPlot(item, g);
    });
    showKeys(d.r, d.u, shows.some(Boolean) && d.curves.length && !d.ax.missing ? d.folded : 0);
}

// A text cut with an ellipsis to fit `width` pixels in the canvas's present font, as measured there (SWP-12).
function fitSweepText(ctx, text, width) {
    const fits = t => ctx.measureText(t).width <= width;
    if (fits(text)) return text;
    let lo = 0, hi = text.length;  // the longest start of the text that fits with the ellipsis
    while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;
        if (fits(text.slice(0, mid).trimEnd() + "…")) lo = mid; else hi = mid - 1;
    }
    return lo ? text.slice(0, lo).trimEnd() + "…" : "";
}

// The inner sweeps of a sweep, [outer, name] each: every one its settings list (the outer list of levels or
// frequencies), so that the key holds all of them from the start; the curves measured where the settings lack it.
function keyEntries(r, u) {
    if (!r) return [];
    const s = r.settings || {};
    const outer = s.order === "freqs_inner" ? s.levels_dbfs : s.freqs_hz;
    const outers = Array.isArray(outer) && outer.length ? outer.map((_, i) => i) : curvesOf(r).map(c => c.outer);
    return outers.map(o => [o, curveName(r, o, u)]);
}

// The steps a stop rule skipped (SWP-18): those passed but not measured, so that the result line and the progress bar
// (steps passed of the total) count alike. A complete sweep has passed every step; the status of the run on show says
// how many it has passed so far; a result without one (an earlier gateway's) counts the rest of each inner sweep a stop
// rule ended, the steps being in the order of the inner sweeps.
function skippedSteps(r) {
    const measured = (r.points ?? []).filter(p => listStep(r, p)).length;
    if (r.phase === "complete") return Math.max(0, (r.total ?? measured) - measured);
    if (status.run === r.run && !r.earlier) return Math.max(0, (status.done || 0) - measured);
    const s = r.settings || {};
    const inner = (s.order === "freqs_inner" ? s.freqs_hz : s.levels_dbfs)?.length || 0;
    let n = 0;
    for (const c of curvesOf(r))
        if (c.pts.some(p => p.stopped_by)) n += Math.max(0, inner - c.pts.filter(p => listStep(r, p)).length);
    return n;
}

// The key (SWP-9): a chip per inner sweep of the settings, rebuilt only when the sweep or the units change, not at
// every draw (a pointer move draws); the note of the steps a folded axis leaves out in its own slot beside the chips.
let keyShown = null, infoShown = null;
function showKeys(r, u, folded) {
    const entries = keyEntries(r, u), sig = JSON.stringify(entries);
    if (sig !== keyShown) {
        keyShown = sig;
        $("sw-key-chips").replaceChildren(...entries.map(([outer, name]) => {
            const chip = document.createElement("span");
            chip.className = "trace-chip";
            const sw = document.createElement("span");
            sw.className = "swatch";
            sw.style.background = `var(${COLORS[outer % COLORS.length]})`;
            chip.append(sw, name);
            return chip;
        }));
    }
    const note = folded ? `${folded} step${folded > 1 ? "s" : ""} not drawn: the axis did not rise` : "";
    if ($("sw-key-note").textContent !== note) {
        $("sw-key-note").textContent = note;
        $("sw-key-note").title = note;
    }
    // the result line: one count with the progress bar's, steps measured and steps skipped by stop rules of the total,
    // in boxes as wide as the total's digits, so that the line holds still while the sweep runs
    let html = "Run a sweep to display its curves.";
    if (r) {
        const s = r.settings || {};
        // the words of the setup's lists, capitalised as labels (ui_audit.md, SWP-21)
        const stim = {tone: "Tone", smpte: "SMPTE", din: "DIN", aes17: "AES17", ccif: "CCIF"}[s.stimulus] || s.stimulus;
        const input = {raw: "Raw", filtered: "Filtered"}[s.input || "raw"] || s.input;
        const measured = r.points.filter(p => listStep(r, p)).length, total = r.total ?? measured;
        const skipped = skippedSteps(r), added = r.points.length - measured;
        const d = String(total).length;
        // the steps the refinement added, in room for its cap's digits from the start (Section 108.10)
        const da = Math.max(d, String(s.refine?.cap || 9999).length);
        html = `Sweep ${r.run} · ${stim} · Input ${(s.response ?? 0) + 1}` +
            (s.reference !== null && s.reference !== undefined ? `, reference ${s.reference + 1}` : "") +
            ` (${input}) · ${fnum(measured, d, 0, false)} of ${fnum(total, d, 0, false)} steps measured` +
            (s.refine?.on ? `, ${fnum(added, da, 0, false)} added` : "") +
            (skipped ? `, ${fnum(skipped, d, 0, false)} skipped by stop rules` : "") +
            (r.phase && r.phase !== "measuring" ? ` · ${r.phase}` : "");
    }
    if (html !== infoShown) {
        infoShown = html;
        const info = $("sw-result-info");
        info.innerHTML = html;
        info.title = info.textContent;
    }
}

// The readings of each inner sweep (Section 26.3), in the units chosen. Their markup is put in the panel only when it
// changed (readingsShown), not at every status of a running sweep; a selection in the panel keeps it as it is.
let readingsShown = null;
function showReadings() {
    if (hiddenNow()) return;
    const html = readingsHtml();
    const box = $("sw-readings");
    if (html === readingsShown || selectionIn(box)) return;
    showIn(box, html);
    readingsShown = html;
}

function readingsHtml() {
    const r = result && (!live || (!result.earlier && result.run >= live.run)) ? result : null;
    if (!r || !r.readings || !r.readings.length) return `<p>${live ? "When the sweep ends." : "None yet."}</p>`;
    const u = unitsOf(r);
    const lv = (v, a) => (v === null || v === undefined ? "-" : `${(v + a.db).toFixed(2)} ${a.unit}`);
    const db = (v, unit = "dB") => (v === null || v === undefined ? "-" : `${v.toFixed(2)} ${unit}`);
    let html = "";
    // one short value per row, so that a block fits the panel: a reading with a second value (the received level at
    // the compression point, the percentage and the place of the least THD+N) continues on an indented row
    for (const rd of r.readings) {
        const name = curveName(r, rd.outer, u);
        const rows = [];
        rows.push(["Gain", db(rd.small_signal_gain_db === null ? null : rd.small_signal_gain_db + u.gain.db,
                                u.gain.dbUnit)]);
        if (rd.kind === "level") {
            rows.push(["1 dB compression", lv(rd.compression_dbfs, u.output)]);
            if (rd.compression_dbfs !== null) rows.push([" received", lv(rd.compression_input_dbfs, u.input)]);
            rows.push([`At ${rd.thdn_target_pct} % THD+N`, lv(rd.thdn_target_dbfs, u.output)]);
        }
        rows.push(["Least THD+N", db(rd.least_thdn_db)]);
        if (rd.least_thdn_db !== null) {
            rows.push(["", `${fixedText(rd.least_thdn_pct, 4)} %`]);
            rows.push([" at", rd.kind === "level" ? lv(rd.least_thdn_dbfs, u.output) : fmtHz(rd.least_thdn_hz)]);
        }
        if (rd.kind === "level") {
            rows.push(["Dynamic range", db(rd.dynamic_range_db)]);
            rows.push(["Largest without clipping", lv(rd.largest_unclipped_dbfs, u.output)]);
            if (rd.clipped_dbfs !== null) rows.push(["Clipping at", lv(rd.clipped_dbfs, u.output)]);
        }
        if (rd.stopped_by) rows.push(["Stopped by", STOP_WORDS[rd.stopped_by] || rd.stopped_by]);
        html += `<div class="reading-block"><h3><span class="trace-chip"><span class="swatch" style="background: var(${
            COLORS[rd.outer % COLORS.length]})"></span>${name}</span></h3><table class="counters">` +
            rows.map(([k, v]) => `<tr><td>${k}</td><td class="num">${v}</td></tr>`).join("") + "</table></div>";
    }
    return html;
}

// Everything the page shows from the gateway's messages: the setup and its lines, the plots where their picture changed
// (in the next animation frame), and the readings.
function redraw() {
    if (hiddenNow()) return;
    showState();
    showDrivePanel();
    markPlots();
    showReadings();
}

// While the tab is hidden the page writes nothing and draws nothing: the messages still update what it knows (the
// sweep's status, its points, the result, the state), and it shows all of it once when the tab shows again, as the main
// page does with its views (app.js, sendViews). The plots' animation frames do not run in a hidden tab either, so what
// was marked meanwhile is drawn once then (display.js). The views this page asks for stay as they are: the sweep's
// status and result come once per step and per sweep, and a view asked for again would send the whole result again
// (interfaces.md, Section 8).
let viewOwed = false;
function hiddenNow() {
    if (!document.hidden) return false;
    viewOwed = true;
    return true;
}
document.addEventListener("visibilitychange", () => {
    if (document.hidden || !viewOwed) return;
    viewOwed = false;
    redraw();
});

// ---- the CSV --------------------------------------------------------------------------------------------------------
// One row per point, then a blank line and one row per inner sweep's readings (Section 26.3). The levels in dBFS and
// the ratios as measured; while physical units are chosen and convert, the converted levels and gain after them and the
// calibration's name on every row (Section 22.6: exports carry both units and the calibration's name).
function csvText(r) {
    const u = unitsOf(r);
    const s = r.settings || {};
    const k = Math.max(1, ...(r.points.map(p => (p.hd_dbc || []).length)));
    const v = x => (x === null || x === undefined ? "" : typeof x === "boolean" ? (x ? "1" : "0") : String(x));
    const name = unit => unit.toLowerCase().replace(/ /g, "_").replace("/", "_per_");
    const cal = '"' + (CalUnits.calibration()?.name || "(unsaved)").replace(/"/g, '""') + '"';
    const extra = [];
    if (u.output.unit !== "dBFS") extra.push(["level_" + name(u.output.unit), p => p.level_dbfs + u.output.db]);
    if (u.input.unit !== "dBFS") extra.push(["input_" + name(u.input.unit), p => (p.input_dbfs === null ? null :
        p.input_dbfs + u.input.db)]);
    if (s.reference !== null && s.reference !== undefined && u.ref.unit !== "dBFS")
        extra.push(["ref_" + name(u.ref.unit), p => (p.ref_dbfs === null ? null : p.ref_dbfs + u.ref.db)]);
    if (u.gain.physical) extra.push(["gain_db_re_1_" + name(u.gain.unit), p => (p.gain_db === null ? null :
        p.gain_db + u.gain.db)]);
    const marked = r.points.some(p => Number.isInteger(p.auto_level_mark));  // the automatic level (Section 143.7)
    const head = ["index", "outer", "level_dbfs", "freq_hz", "tone_low_hz", "tone_high_hz", "input_dbfs", "gain_db",
                  "phase_deg", "thdn_db", "thdn_pct", "thd_db", "thd_pct", "snr_db", "noise_dbfs",
                  ...Array.from({length: k}, (_, i) => `hd${i + 2}_dbc`), "imd_pct", "d2_pct", "d3_pct", "ref_dbfs",
                  "clipped", "break", "stopped_by", ...(marked ? ["auto_level_mark"] : []), ...extra.map(([h]) => h),
                  ...(extra.length ? ["calibration"] : [])];
    const lines = [...CsvTime.header(CsvTime.now()), head.join(",")];  // written, interfaces.md, Section 37
    // inner sweep by inner sweep in the order of its variable, the steps the refinement added among the list's
    for (const p of curvesOf(r).flatMap(c => c.pts)) {
        const hd = Array.from({length: k}, (_, i) => (p.hd_dbc || [])[i]);
        lines.push([p.index, p.outer, p.level_dbfs, p.freq_hz, p.tones_hz ? p.tones_hz[0] : null,
                    p.tones_hz ? p.tones_hz[1] : null, p.input_dbfs, p.gain_db, p.phase_deg, p.thdn_db, p.thdn_pct,
                    p.thd_db, p.thd_pct, p.snr_db, p.noise_dbfs, ...hd, p.imd_pct, p.d2_pct, p.d3_pct, p.ref_dbfs,
                    p.clipped, p.break === true, p.stopped_by, ...(marked ? [p.auto_level_mark] : []),
                    ...extra.map(([, f]) => f(p))].map(v).join(",") +
                   (extra.length ? "," + cal : ""));
    }
    lines.push("");
    const rk = ["outer", "kind", "freq_hz", "level_dbfs", "steps", "small_signal_gain_db", "compression_dbfs",
                "compression_input_dbfs", "thdn_target_pct", "thdn_target_dbfs", "least_thdn_db", "least_thdn_pct",
                "least_thdn_dbfs", "least_thdn_hz", "dynamic_range_db", "largest_unclipped_dbfs", "clipped_dbfs",
                "stopped_by"];
    lines.push(rk.join(","));
    for (const rd of r.readings || []) lines.push(rk.map(key => v(rd[key])).join(","));
    return [...lines, ""].join("\r\n");
}

function exportCsv() {
    const r = shown();
    if (!r?.points?.length) return;
    const url = URL.createObjectURL(new Blob([csvText(r)], {type: "text/csv"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = `sweep-run-${r.run}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---- the gateway's messages -----------------------------------------------------------------------------------------
// The warning line under the message (#sw-warning): two lines reserved whether or not it has text, cut there, its
// full text as its title, so that a warning coming or going moves nothing. It holds the rates' mismatch while the rates
// differ, otherwise the gateway's warning about the sweep running (SWP-4).
function showWarning() {
    if (hiddenNow()) return;
    const e = $("sw-warning");
    const t = rateWarning || sweepWarning;
    put(e, "textContent", t);
    put(e, "title", t);
}

function setSweepWarning(t) {
    sweepWarning = t;
    showWarning();
}

function say(text, kind) {
    fieldError = "";  // the line says something else now; the Run handler marks its own field errors
    const m = $("sw-message");
    put(m, "textContent", text || "");
    put(m, "title", text || "");
    put(m, "className", "small" + (kind ? " " + kind : ""));
}

// A sweep's status or reply on the message line (sweeper.cpp; interfaces.md, Section 8.3; ui_audit.md, SWP-7): a
// refusal or a failure in the error colour, and so a stimulus whose settings could not be put back; a sweep that a stop
// rule or Stop output ended ("Sweep complete: stopped by …", "Stopped by Stop output.") in the caution colour; the end
// of a cancelled sweep ("Sweep cancelled.") without a colour, as the FRA page says "Measurement cancelled.". The plain
// confirmations and the progress that the bar already shows ("Sweep of 31 steps started.", "Cancelling the sweep.",
// "Sweep started.", "Measured 12 steps.", "Sweep complete.") leave the line empty.
const SWEEP_PLAIN = /^(Sweep of \d+ steps? started\.|Cancelling the sweep\.|Sweep started\.|Measured \d+ steps?\.|Sweep complete\.)$/;
function sweepSay(text, failed) {
    const t = text || "";
    if (failed || /could not be put back/.test(t)) say(t, "status-error");
    else if (!t || SWEEP_PLAIN.test(t)) say("", "");
    else if (/^Sweep complete: |^Stopped by Stop output/.test(t)) say(t, "status-warning");
    else say(t, "");
}

function onStatus(m) {
    if (m.run < status.run) return;
    status = {run: m.run, phase: m.phase, done: m.done, total: m.total, message: m.message};
    if (m.phase !== "measuring") {
        pending = false;  // a sweep that ended needs no reply to a cancel any more
        setSweepWarning("");
    }
    if (m.point) {
        if (!live || live.run !== m.run) live = {run: m.run, settings: lastStart?.run === m.run ? lastStart.settings :
            live?.settings || {}, points: [], total: m.total, phase: "measuring", message: ""};
        if (!live.points.some(p => p.index === m.point.index)) live.points.push(m.point);
        live.total = m.total;
    }
    sweepSay(m.message, m.phase === "failed");
    redraw();
}

// The state's sweep is the authority on whether a sweep runs (ui_audit.md, SWP-2). The page may miss a sweep's last
// status (while it reconnects), and a gateway that restarted counts its runs from 0 again (sweeper.cpp, sweep_init),
// so that every status of its sweeps would look older than the run the page knows. Returns true when what is shown
// changed.
function followSweep(sw) {
    if (!sw || typeof sw.run !== "number") return false;
    // A result marked `earlier` belongs to a previous gateway and must not keep re-triggering the restart branch.
    const known = Math.max(status.run, result && !result.earlier ? result.run : 0, live ? live.run : 0);
    if (sw.run < known) {  // the gateway restarted: its runs start again, the page's run is gone
        status = {run: sw.run, phase: sw.running ? "measuring" : sw.phase, done: sw.done, total: sw.total, message: ""};
        if (!sw.running) {
            pending = false;
            setSweepWarning("");
        }
        if (live && live.run > sw.run) live = null;
        if (result && result.run > sw.run) result.earlier = true;  // on show until a sweep of this gateway ends
        lastStart = null;
        return true;
    }
    if (sw.run < status.run) return false;
    if (sw.running && status.phase !== "measuring")  // a sweep that runs while this page opened
        status = {run: sw.run, phase: "measuring", done: sw.done, total: sw.total, message: ""};
    else if (!sw.running && status.phase === "measuring") {  // it ended, and its last status did not reach the page
        pending = false;
        setSweepWarning("");
        status = {run: sw.run, phase: sw.phase === "measuring" ? "idle" : sw.phase, done: sw.done, total: sw.total,
                  message: status.message};
    }
    return false;
}

function onResult(m) {
    if (m.phase === "measuring") {  // a sweep that runs while this page opened
        if (!live || live.run <= m.run) live = {...m, settings: m.settings};
    } else if (!result || result.earlier || m.run >= result.run) {
        result = m;
        if (live && live.run <= m.run) live = null;
    }
    redraw();
}

// The delay kept on its line (fra_align): in ms and frames, its quality and when it was taken; the title adds where and
// how (framework_plan.md, Section 89.7).
function showAlign() {
    const a = alignment;
    let text = "No delay kept: a sweep without a reference input aligns first.", tip = text;
    if (a?.have) {
        const at = new Date(a.at * 1000).toLocaleTimeString();
        text = "Delay kept: " + (Number.isFinite(a.ms) ? a.ms.toFixed(3) + " ms (" + a.frames.toFixed(2) + " frames)" :
            a.frames.toFixed(2) + " frames") + ", quality " + a.quality.toFixed(3) + ", " + at;
        tip = text + ": from " + (a.by === "run" ? "a run's own " + a.seconds + " s burst" :
            "Align delay, " + a.seconds + " s") + ", output " + (a.output + 1) + " to input " + (a.response + 1) +
            (a.filtered ? " (filtered)" : "") + "; kept until either stream reopens, shared with the FRA page.";
    }
    put($("sw-align-text"), "textContent", text);
    put($("sw-align-text"), "title", tip);
}

// The status of an alignment this page started (fra_status with kind "align") on the message line.
function onAlignStatus(m) {
    if (m.kind !== "align" || m.run !== alignRun) return;
    if (m.phase === "aligning") say(m.message || "", "");
    else say(m.message || "", m.phase === "failed" ? "status-error" : "");
}

// The FRA's reply to this page's Align delay or x.
function onFraReply(m) {
    if (m.action !== "align" && m.action !== "forget") return;
    pending = false;
    if (m.ok && m.action === "align") {
        alignRun = m.run;
        say(m.message || "", "");
    } else if (!m.ok) say(m.message || "", "status-error");
    showState();
}

function onReply(m) {
    pending = false;
    if (m.ok && m.action === "start") {
        status = {run: m.run, phase: "measuring", done: 0, total: m.total, message: m.message};
        if (lastStart) lastStart.run = m.run;
        live = {run: m.run, settings: lastStart ? lastStart.settings : {}, points: [], total: m.total,
                phase: "measuring", message: ""};
        sweepSay(m.message, false);
    } else sweepSay(m.message, !m.ok);
    setSweepWarning(m.warning || "");
    redraw();
}

function connect() {
    socket = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(socket);  // the header listens for the state on this connection (header.js)
    socket.onopen = () => {
        setupFollow.reset();  // a new connection: the first state says what the gateway holds
        socket.send(JSON.stringify({type: "views", sweep: true, scope: false, spectrum: false, spectrogram: false,
                                    readout: false}));
        showState();
    };
    socket.onmessage = ev => {
        if (typeof ev.data !== "string") return;
        const m = JSON.parse(ev.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        else if (m.type === "state") {
            deviceState = m;
            const align = m.fra_settings?.align_s;  // the Align time, the FRA's setting, shared (Section 89.7)
            if (Number.isFinite(align) && document.activeElement !== $("sw-align") &&
                Number($("sw-align").value) !== align) put($("sw-align"), "value", String(align));
            CalUnits.update(m);  // the calibration in force; a change of what it allows redraws at once
            if (followSweep(m.sweep)) redraw();
            else showState();
            syncSetup(m.sweep_settings);  // after showState, which builds the input lists and the output boxes
        } else if (m.type === "sweep_status") onStatus(m);
        else if (m.type === "sweep_result") onResult(m);
        else if (m.type === "sweep_reply") onReply(m);
        else if (m.type === "fra_align") {
            alignment = m;
            showAlign();
            showState();
        } else if (m.type === "fra_status") onAlignStatus(m);
        else if (m.type === "fra_reply") onFraReply(m);
    };
    socket.onclose = () => {
        deviceState = null;
        pending = false;
        alignment = null;  // said again when the page connects (fra_views_added)
        showAlign();
        showState();
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        setTimeout(connect, 1000);
    };
}

// ---- the controls ---------------------------------------------------------------------------------------------------
$("sw-form").addEventListener("submit", ev => ev.preventDefault());  // Enter in a field does not start a sweep
$("sw-start").addEventListener("click", () => {
    if ($("sw-start").disabled || !socket || socket.readyState !== WebSocket.OPEN) return;
    if (typeof $("sw-form").reportValidity === "function" && !$("sw-form").reportValidity()) return;
    if ($("sw-refine").checked && !refineUi.valid()) return;
    if (autoUi.value().on && !autoUi.valid()) return;
    const m = startMessage();
    if (m.error) {
        say(m.error, "status-error");
        fieldError = m.key;  // until the fields no longer give it (fieldCheck; SWP-17)
        return;
    }
    // the settings as the result will carry them, for the curves drawn while the sweep runs
    const fs = deviceState?.input?.rate;
    const nl = levelCount(), nf = freqCount();
    const levels = m.auto_level?.on ? [m.auto_level.start_dbfs] :
        Array.from({length: nl}, (_, i) => m.levels.start_dbfs + i * m.levels.step_db);
    const freqs = nf === 1 ? [m.freqs.start_hz] : Array.from({length: nf}, (_, i) =>
        m.freqs.start_hz * (m.freqs.stop_hz / m.freqs.start_hz) ** (i / (nf - 1)));
    const order = nf === 1 ? "levels_inner" : nl === 1 ? "freqs_inner" : m.order;
    lastStart = {run: null, settings: {...m, levels_dbfs: levels, freqs_hz: freqs, order, sample_rate: fs}};
    pending = true;
    say("", "");  // an earlier refusal goes; "Starting the sweep…" would only repeat the progress (SWP-7)
    showState();
    socket.send(JSON.stringify(m));
});
$("sw-cancel").addEventListener("click", () => {
    if (!socket || socket.readyState !== WebSocket.OPEN) return;
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "sweep", action: "cancel"}));
});
$("sw-export").addEventListener("click", exportCsv);
$("sw-stimulus").addEventListener("change", () => {
    // a twin tone's own pair as the frequency, as the standard sets it; a tone keeps what was typed
    const st = $("sw-stimulus").value;
    if (TWIN_DEFAULT_HZ[st] && $("sw-fmode").value === "one") $("sw-fstart").value = String(TWIN_DEFAULT_HZ[st]);
    showFields();
});
for (const id of ["sw-lstart", "sw-lstop", "sw-lstep", "sw-fmode", "sw-fstart", "sw-fstop", "sw-fppd", "sw-settle",
                  "sw-dwell", "sw-stop-thdn-on", "sw-stop-thdn", "sw-stop-comp-on", "sw-stop-comp", "sw-stop-vrms-on",
                  "sw-stop-vrms", "sw-stop-w-on", "sw-stop-w", "sw-stop-load"]) {
    $(id).addEventListener("change", showFields);
    $(id).addEventListener("input", showFields);
}
// ---- the setup kept by the gateway (framework_plan.md, Section 86.14; interfaces.md, Section 26.3) -----------------
// The form goes to the gateway at every change as {type: "sweep", action: "settings", settings}, so that every page, a
// reload and a preset find it, Response and Reference included: the fields that differ from what the gateway was last
// seen to hold (ScmFollow, follow.js), each of which replaces the kept one. While the gateway holds none
// (state.sweep_settings null, after it starts), the page sends the whole form it kept in the browser; once it holds
// one, the fields follow it, except the one with the focus and a field this page sent that the state does not show yet
// (race_audit.md, RACE-13 and RACE-14), and the browser's copy follows too, so that a gateway started again gets it
// back.
const SETUP_FIELDS = ["sw-stimulus", "sw-response", "sw-reference", "sw-input", "sw-lstart", "sw-lstop", "sw-lstep",
    "sw-fmode", "sw-fstart", "sw-fstop", "sw-fppd", "sw-order", "sw-settle", "sw-dwell", "sw-window", "sw-harmonics",
    "sw-target", "sw-stop-thdn-on", "sw-stop-thdn", "sw-stop-comp-on", "sw-stop-comp", "sw-stop-vrms-on",
    "sw-stop-vrms", "sw-stop-w-on", "sw-stop-w", "sw-stop-load"];
const STOP_RULES = {thdn_db: "sw-stop-thdn", compression_db: "sw-stop-comp", max_vrms: "sw-stop-vrms",
                    max_w: "sw-stop-w"};

function formSetup() {
    const n = id => { const v = Number($(id).value); return $(id).value !== "" && Number.isFinite(v) ? v : null; };
    const ref = $("sw-reference").value;
    const stops = {load_ohm: n("sw-stop-load")};
    for (const [key, id] of Object.entries(STOP_RULES)) stops[key] = {on: $(id + "-on").checked, value: n(id)};
    return {stimulus: $("sw-stimulus").value, outputs: outputMask(), response: n("sw-response"),
            reference: ref === "" ? null : Number(ref), input: $("sw-input").value,
            levels: {start_dbfs: n("sw-lstart"), stop_dbfs: n("sw-lstop"), step_db: n("sw-lstep")},
            freqs: {mode: $("sw-fmode").value, start_hz: n("sw-fstart"), stop_hz: n("sw-fstop"), per_decade: n("sw-fppd")},
            order: $("sw-order").value, settle_ms: n("sw-settle"), dwell_ms: n("sw-dwell"), window: $("sw-window").value,
            harmonics: n("sw-harmonics"), thdn_target_pct: n("sw-target"), stops, refine: refineUi.value(),
            auto_level: autoUi.value()};
}

const setupFollow = ScmFollow.form();  // what the gateway holds, and the fields sent that it has not shown yet
function sendSetup() {
    if (!deviceState) return;  // before the first state the input lists and the output boxes are not built
    const changed = setupFollow.changes(formSetup());
    if (!Object.keys(changed).length || !socket || socket.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "sweep", action: "settings", settings: changed}));
    setupFollow.sent(changed);
}

// A field's value as header.js keeps it for this page (data-persist), so that the browser's copy follows the gateway.
function remember(id) {
    const f = $(id);
    if (!f.hasAttribute || !f.hasAttribute("data-persist")) return;
    try { localStorage.setItem("scm-ui:/sweeps:" + id, f.type === "checkbox" ? String(f.checked) : f.value); }
    catch (e) { /* not kept */ }
}

function followSetup(s) {
    const field = (id, v) => {
        const f = $(id);
        if (v === undefined || document.activeElement === f) return;
        if (f.type === "checkbox") put(f, "checked", v === true);
        else {
            const text = v === null ? "" : String(v);
            if (f.tagName === "SELECT" && f.options && ![...f.options].some(o => o.value === text)) return;
            put(f, "value", text);
        }
        remember(id);
    };
    const plain = {stimulus: "sw-stimulus", response: "sw-response", reference: "sw-reference", input: "sw-input",
                   order: "sw-order", settle_ms: "sw-settle", dwell_ms: "sw-dwell", window: "sw-window",
                   harmonics: "sw-harmonics", thdn_target_pct: "sw-target"};
    // field by field, a field this page sent and the state does not show yet held back (setupFollow)
    setupFollow.follow(s, (key, v) => {
        if (key in plain) field(plain[key], v);
        else if (key === "levels" && v) {
            field("sw-lstart", v.start_dbfs); field("sw-lstop", v.stop_dbfs); field("sw-lstep", v.step_db);
        } else if (key === "freqs" && v) {
            field("sw-fmode", v.mode);
            field("sw-fstart", v.start_hz);
            field("sw-fstop", v.stop_hz);
            field("sw-fppd", v.per_decade);
        } else if (key === "stops" && v) {
            for (const [rule, id] of Object.entries(STOP_RULES)) {
                const r = v[rule];
                if (r && typeof r === "object") { field(id + "-on", r.on); field(id, r.value); }
            }
            field("sw-stop-load", v.load_ohm);
        } else if (key === "refine" && v) {
            refineUi.set(v);
        } else if (key === "auto_level" && v) {
            autoUi.set(v);
        } else if (key === "outputs" && Number.isFinite(v) && v > 0) {
            for (const cb of $("sw-outputs").querySelectorAll("input"))
                if (document.activeElement !== cb) put(cb, "checked", (v >>> Number(cb.value) & 1) === 1);
            try { localStorage.setItem(OUT_KEY, String(v >>> 0)); } catch (e) { /* not kept */ }
        }
    });
    showFields();
}

function syncSetup(s) {
    if (s === null || s === undefined) sendSetup();  // the gateway holds none yet: this page's own
    else if (typeof s === "object") followSetup(s);
}
for (const id of SETUP_FIELDS) $(id).addEventListener("change", sendSetup);
refineUi.onChange(sendSetup);  // its tick box and the popup's fields
autoUi.onChange(() => { sendSetup(); showFields(); });  // the popup's fields; the count of steps follows
// Align time (s) is the FRA's setting align_s, shared by both pages (Section 89.7)
$("sw-align").addEventListener("change", () => {
    const v = Number($("sw-align").value);
    if ($("sw-align").value === "" || !Number.isFinite(v) || !socket || socket.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "fra", action: "settings", settings: {align_s: v}}));
});
// Align delay (framework_plan.md, Section 89.7): a noise burst for the Align time at the sweep's highest level on its
// outputs, found on its Response input; the engine keeps the delay for the FRA's stepped runs and the sweeps.
$("sw-align-run").addEventListener("click", () => {
    if ($("sw-align-run").disabled || !socket || socket.readyState !== WebSocket.OPEN) return;
    if (typeof $("sw-align").reportValidity === "function" && !$("sw-align").reportValidity()) return;
    const nl = levelCount();
    if (nl === null) return;
    const mask = outputMask();
    pending = true;
    showState();
    socket.send(JSON.stringify({
        type: "fra", action: "align", seconds: num("sw-align"), dbfs: num("sw-lstart") + (nl - 1) * num("sw-lstep"),
        output: Math.max(0, 31 - Math.clz32(mask & -mask)), outputs: mask, response: num("sw-response"),
        filtered: $("sw-input").value === "filtered",
    }));
});
$("sw-align-forget").addEventListener("click", () => {
    if ($("sw-align-forget").disabled || !socket || socket.readyState !== WebSocket.OPEN) return;
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: "forget"}));
});
$("sw-axis").addEventListener("change", () => { cursor = null; showFields(); markPlots(); });
$("sw-load").addEventListener("change", () => markPlots());
for (const id of ["sw-response", "sw-reference"]) $(id).addEventListener("change", fieldCheck);  // SWP-17
for (const id of ["sw-response", "sw-reference"]) $(id).addEventListener("change", () => autoUi.syncUnits());

// The Plots dialog: not modal, beside the page; Close or Escape shuts it. Each box shows or hides its plot.
function showPlots() {
    for (const box of document.querySelectorAll("[data-q]")) put($("sw-p-" + box.dataset.q), "hidden", !box.checked);
    showDrivePanel();
    markPlots();
}
// The Stimulus level plot, ticked in Plots, only for a sweep made with the automatic level, whose points carry
// their marks (framework_plan.md, Section 143.7).
function showDrivePanel() {
    const r = shown();
    put($("sw-p-drive"), "hidden",
        !$("sw-q-drive").checked || !r?.points?.some(p => Number.isInteger(p.auto_level_mark)));
}
for (const box of document.querySelectorAll("[data-q]")) box.addEventListener("change", showPlots);
$("sw-plots-open").addEventListener("click", () => {
    const dlg = $("sw-plots-dialog");
    if (dlg.open) { dlg.close(); return; }
    const r = $("sw-plots-open").getBoundingClientRect();
    dlg.style.left = `${Math.max(8, r.right - 220)}px`;
    dlg.style.top = `${r.bottom + 4}px`;
    dlg.show();
});
$("sw-plots-close").addEventListener("click", () => $("sw-plots-dialog").close());
document.addEventListener("keydown", e => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    if ($("sw-plots-dialog").open) $("sw-plots-dialog").close();
});

// The cursor: the point nearest the pointer on a plot, its values in the plot's head. It is searched among the places
// of the plot's last drawing (plotGeometry); a move that finds the same point draws nothing, and one that finds another
// draws only this plot, and the plot the cursor was on before if it was another.
for (const item of plots) {
    item.plot.canvas.addEventListener("pointermove", ev => {
        const g = item.geom, P = item.plot;
        if (!g || !g.hits || P.zoom.drag) return;  // not while a zoom's rectangle is dragged
        // the points inside the plot area only: a zoom leaves some outside it
        const xMin = P.m.l - 0.5, xMax = P.m.l + P.pw + 0.5, yMin = P.m.t - 0.5, yMax = P.m.t + P.ph + 0.5;
        let best = -1, bd = Infinity;
        for (let k = 0; k < g.hits; k++) {
            if (g.hitX[k] < xMin || g.hitX[k] > xMax || g.hitY[k] < yMin || g.hitY[k] > yMax) continue;
            const dd = (g.hitX[k] - ev.offsetX) ** 2 + (g.hitY[k] - ev.offsetY) ** 2;
            if (dd < bd) { bd = dd; best = k; }
        }
        const line = best >= 0 ? g.lines[g.hitLine[best]] : null;
        const next = line ? {q: item.q, outer: line.outer, index: line.pts[g.hitPoint[best]].index, s: g.hitS[best]} :
            null;
        if (cursor === next || (cursor && next && cursor.q === next.q && cursor.outer === next.outer &&
            cursor.index === next.index && cursor.s === next.s)) return;
        const left = cursor && cursor.q !== item.q ? cursor.q : null;
        cursor = next;
        markPlots(left ? [item.q, left] : item.q);
    });
    item.plot.canvas.addEventListener("pointerleave", () => {
        if (!cursor) return;
        const was = cursor.q;
        cursor = null;
        markPlots(was);
    });
}

// The Units list: input and output channels both, since the gain is a ratio of the two.
CalUnits.attach($("sw-units"), {kinds: ["input", "output"], warn: $("sw-units-warn")});
CalUnits.onChange(() => { autoUi.syncUnits(); redraw(); });  // the target's units follow the list's (Section 173)

showPlots();
redraw();
connect();
