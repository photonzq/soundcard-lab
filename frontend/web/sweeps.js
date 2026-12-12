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
// style.css, Section 9: one colour per inner sweep
const COLORS = ["--ch1", "--ch2", "--ch3", "--ch4", "--cross", "--marker"];
const DASHES = [[], [6, 4], [2, 3], [8, 3, 2, 3]];  // a quantity's series: solid, dashed, dotted, dash-dot
const MAX_STEPS = 2000;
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
};
const plots = Object.keys(QUANTITIES).map(q => ({
    q, panel: $("sw-p-" + q), readout: $("sw-p-" + q + "-cursor"),
    plot: new Plot($("sw-c-" + q), 18, () => draw(), {boxedAxes: true}), drawn: [],
}));

// ---- the setup ------------------------------------------------------------------------------------------------------
const num = id => Number($(id).value);

function channelOptions(sel, count, withNone) {
    const want = count + (withNone ? 1 : 0);
    if (sel.options.length === want) return;
    const keep = sel.value;
    const opts = [];
    if (withNone) opts.push(new Option("None", ""));
    for (let c = 0; c < count; c++) opts.push(new Option(String(c + 1), String(c)));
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
                showState();
            });
            lab.append(cb, " " + (j + 1) + " ");
            box.append(lab);
        }
    }
    for (const cb of box.querySelectorAll("input")) cb.disabled = measuring() || pending;
}

function outputMask() {
    let mask = 0;
    for (const cb of $("sw-outputs").querySelectorAll("input")) if (cb.checked) mask |= 1 << Number(cb.value);
    return mask >>> 0;
}

// The lists of levels and frequencies as the gateway makes them (scm_client/sweeper.py, level_list and freq_list).
function levelCount() {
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
    };
}

// The steps' count and the time they take: settle, dwell and about 40 ms of command per step (plan, Eq. 106).
function stepsLine() {
    const nl = levelCount(), nf = freqCount();
    const line = $("sw-steps");
    if (nl === null || nf === null) { line.textContent = ""; line.title = ""; return; }
    const n = nl * nf;
    const s = n * (num("sw-settle") + num("sw-dwell") + 40) / 1000;
    const t = s < 90 ? `${Math.round(s)} s` : `${(s / 60).toFixed(1)} min`;
    line.textContent = `${nl} level${nl > 1 ? "s" : ""} × ${nf} frequenc${nf > 1 ? "ies" : "y"}: ${n} steps, ` +
        `about ${t}`;
    line.title = line.textContent;
    line.className = "small value" + (n > MAX_STEPS ? " status-error" : "");
}

function stopsSummary() {
    const parts = [];
    if ($("sw-stop-thdn-on").checked) parts.push(`THD+N > ${$("sw-stop-thdn").value} dB`);
    if ($("sw-stop-comp-on").checked) parts.push(`gain -${$("sw-stop-comp").value} dB`);  // the hyphen-minus (SWP-10)
    if ($("sw-stop-vrms-on").checked) parts.push(`${$("sw-stop-vrms").value} V rms`);
    if ($("sw-stop-w-on").checked) parts.push(`${$("sw-stop-w").value} W into ${$("sw-stop-load").value} Ω`);
    $("sw-stops-sum").textContent = "Stop rules: clipping" + (parts.length ? ", " + parts.join(", ") : "");
    $("sw-stops-sum").title = $("sw-stops-sum").textContent;
}

function showFields() {
    const range = $("sw-fmode").value === "range";
    const grid = range && (levelCount() || 0) > 1;
    for (const e of document.querySelectorAll("[data-range]")) {
        e.hidden = !range;
        if (e.tagName === "INPUT") e.disabled = !range;
    }
    for (const e of document.querySelectorAll("[data-grid]")) {
        e.hidden = !grid;
        if (e.tagName === "SELECT") e.disabled = !grid;
    }
    const st = $("sw-stimulus").value;
    // a twin tone's labels short enough for the label column (ui_audit.md, SWP-15)
    $("sw-fstart-lab").textContent = st === "tone" ? (range ? "Start (Hz)" : "Frequency (Hz)") :
        (st === "ccif" ? "Lower tone" : "Upper tone") + (range ? ", start (Hz)" : " (Hz)");
    const power = $("sw-axis").value === "power";
    for (const e of document.querySelectorAll("[data-power]")) e.hidden = !power;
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

function showState() {
    const ins = deviceState?.input, outs = deviceState?.output;
    channelOptions($("sw-response"), ins?.channels ?? 0, false);
    channelOptions($("sw-reference"), ins?.channels ?? 0, true);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));
    const available = Boolean(deviceState?.engine && ins?.state === "running" && outs?.state === "running");
    const rates = available && ins.rate !== outs.rate;
    const active = measuring();
    $("sw-settings").disabled = active || pending;
    // the stop rules and the Units list lie outside the settings' fieldset, and are held with it while a sweep runs
    // (ui_audit.md, SWP-19): the rules went with the start and a change would not reach the sweep; Units, which changes
    // only what is shown, is held as well, as the audit asks
    for (const e of $("sw-stops-box").querySelectorAll("input")) e.disabled = active || pending;
    $("sw-units").disabled = active || pending;
    $("sw-start").disabled = !available || rates || active || pending;
    $("sw-cancel").disabled = !active || pending;
    const r = shown();
    $("sw-export").disabled = !r?.points?.length;
    // Save CSV of a sweep that has not ended writes the points measured so far, and says so (ui_audit.md, SWP-23)
    const partial = r && r === live ?
        "Saves the points measured so far: the sweep is still running, and its readings come when it ends." : "";
    if ($("sw-export").title !== partial) $("sw-export").title = partial;
    $("sw-progress").max = status.total || 1;
    $("sw-progress").value = status.done || 0;
    // the header's status line: the gateway's warnings and errors, after "sweeping" while the gateway's sweeper runs
    // (header.js); before the first state it says it is connecting
    globalThis.ScmHeader?.connection(socket, deviceState, deviceState?.sweep?.running ? "sweeping" : "");
    // The device line names the devices, with their rate while they share one; the rates' mismatch, which keeps Run
    // disabled, is on the warning line (ui_audit.md, SWP-4). While the gateway is not reachable, and before its first
    // state, the line is empty: the header's status line says so (interfaces.md, Section 8.3).
    const dev = $("sw-devices");
    if (available) {
        dev.textContent = outs.device + " → " + ins.device + (rates ? "" : `, ${ins.rate} Hz`);
        dev.className = "small";
    } else {
        dev.textContent = !deviceState || !socket || socket.readyState !== WebSocket.OPEN ? "" :
            !deviceState.engine ? "No engine." : ins?.state !== "running" ? "No input stream running: open it from Scope and spectrum." :
                "No output stream running.";
        dev.className = "small status-error";
    }
    dev.title = dev.textContent;
    rateWarning = rates ? `Rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz.` : "";
    showWarning();
    const filt = [...$("sw-input").options].find(o => o.value === "filtered");
    if (filt) {
        filt.disabled = !(deviceState?.filter && deviceState.filter.active);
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

// The curves: the points of each inner sweep, in the order measured.
function curvesOf(r) {
    const by = new Map();
    for (const p of r?.points ?? []) {
        if (!by.has(p.outer)) by.set(p.outer, []);
        by.get(p.outer).push(p);
    }
    return [...by.entries()].sort((a, b) => a[0] - b[0]).map(([outer, pts]) => ({outer, pts}));
}

// The name of an inner sweep: its frequency in a family of level sweeps, its level in a family of frequency sweeps.
function curveName(r, outer, u) {
    const s = r?.settings || {};
    if (s.order === "freqs_inner") {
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
    return {kind, log: true, unit: "W", measured: true,
            x: p => (p.input_dbfs === null ? null : (k * 10 ** (p.input_dbfs / 20)) ** 2 / (2 * load))};
}

// A curve's drawn points: in the order measured, on a measured axis only while the axis value rises.
function drawnPoints(pts, ax) {
    const out = [];
    let last = -Infinity, folded = 0;
    for (const p of pts) {
        const x = ax.x(p);
        if (x === null || !Number.isFinite(x) || (ax.log && !(x > 0))) continue;
        if (ax.measured && $("sw-axis").value !== "freq" && !(x > last)) { folded++; continue; }
        last = x;
        out.push({p, x});
    }
    return {out, folded};
}

function logTicks(x0, x1) {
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

function draw() {
    const r = shown();
    const u = unitsOf(r);
    const ax = axisOf(r, u);
    const curves = curvesOf(r);
    let folded = 0;
    for (const item of plots) {
        item.drawn = [];
        const p = item.plot;
        if (item.panel.hidden || !p.visible) continue;
        const Q = QUANTITIES[item.q];
        p.begin();
        // short fixed texts on the plots, cut to the plot's width; the gateway's own words go to the message line
        // under the progress bar only (ui_audit.md, SWP-12)
        if (!curves.length || ax.missing) {
            p.frame(ax.unit || "", Q.unit(u));
            p.message(fitText(p.ctx, ax.missing || "No points", p.pw - 8));
            item.readout.textContent = "";
            continue;
        }
        const lines = curves.map(c => {
            const d = drawnPoints(c.pts, ax);
            folded = Math.max(folded, d.folded);
            return {outer: c.outer, pts: d.out, values: d.out.map(e => Q.series(e.p, u))};
        });
        const xs = lines.flatMap(l => l.pts.map(e => e.x));
        const ys = lines.flatMap(l => l.values.flat()).filter(v => v !== null && Number.isFinite(v));
        if (!xs.length || !ys.length) {
            p.frame(ax.unit, Q.unit(u));
            p.message(fitText(p.ctx, "No values for this quantity", p.pw - 8));
            item.readout.textContent = "";
            continue;
        }
        let x0 = Math.min(...xs), x1 = Math.max(...xs);
        if (ax.log) {
            if (x1 / x0 < 1.5) { x0 /= 1.25; x1 *= 1.25; }
        } else if (x1 - x0 < 1) { x0 -= 0.5; x1 += 0.5; }
        const xpos = ax.log ? v => p.pw * Math.log10(v / x0) / Math.log10(x1 / x0) : v => p.pw * (v - x0) / (x1 - x0);
        const bottom = Math.min(...ys), top = Math.max(...ys);
        const dy = niceStep(Math.max(item.q === "gain" || item.q === "phase" ? 1 : 10, top - bottom + 0.2), 5);
        const lo = Math.floor((bottom - 0.1) / dy) * dy, hi = Math.ceil((top + 0.1) / dy) * dy;
        const ypos = v => p.ph * (hi - v) / (hi - lo);
        if (ax.log) for (const v of logTicks(x0, x1)) p.gridX(xpos(v), tickText(v, ax.unit, p.pw / Math.log10(x1 / x0)));
        else {
            const dx = niceStep(x1 - x0, p.pw < 360 ? 5 : 9);
            for (let v = Math.ceil(x0 / dx) * dx; v <= x1 + dx / 100; v += dx) p.gridX(xpos(v), fmt(v, dx));
        }
        for (let v = lo; v <= hi + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));
        p.clip();
        const c = p.ctx;
        for (const line of lines) {
            const color = cssVar(COLORS[line.outer % COLORS.length]);
            c.strokeStyle = c.fillStyle = color;
            c.lineWidth = 1.5;
            const nSeries = Q.names.length;
            for (let s = 0; s < nSeries; s++) {
                c.setLineDash(DASHES[s % DASHES.length]);
                c.beginPath();
                let on = false;
                line.pts.forEach((e, i) => {
                    const v = line.values[i][s];
                    if (v === null || !Number.isFinite(v)) { on = false; return; }
                    const X = p.m.l + xpos(e.x), Y = p.m.t + ypos(v);
                    if (on) c.lineTo(X, Y); else c.moveTo(X, Y);
                    on = true;
                    item.drawn.push({X, Y, outer: line.outer, p: e.p, x: e.x, s, v});
                });
                c.stroke();
            }
            c.setLineDash([]);
            // a dot per point, a ring where it clipped or a stop rule acted
            for (const d of item.drawn.filter(e => e.outer === line.outer)) {
                c.beginPath();
                c.arc(d.X, d.Y, 2.2, 0, 2 * Math.PI);
                c.fill();
                if (d.p.clipped || d.p.stopped_by) {
                    c.save();
                    c.strokeStyle = cssVar("--marker");
                    c.beginPath();
                    c.arc(d.X, d.Y, 6, 0, 2 * Math.PI);
                    c.stroke();
                    c.restore();
                }
            }
        }
        const here = cursor && cursor.q === item.q ? item.drawn.find(d => d.outer === cursor.outer &&
            d.p.index === cursor.index && d.s === cursor.s) : null;
        if (here) {
            c.strokeStyle = cssVar("--frame");
            c.lineWidth = 1;
            c.beginPath(); c.moveTo(here.X, p.m.t); c.lineTo(here.X, p.m.t + p.ph); c.stroke();
            const q = here.p;
            // A level sweep can repeat one frequency. Only distinct points constrain the precision.
            const spacing = item.drawn.reduce((step, d) => {
                const delta = Math.abs(d.p.freq_hz - q.freq_hz);
                return delta > 0 ? Math.min(step, delta) : step;
            }, Infinity);
            const extra = item.q === "thdn" && q.thdn_pct !== null ? `, ${fixedText(q.thdn_pct, 4)} %` :
                item.q === "thd" && q.thd_pct !== null ? `, ${fixedText(q.thd_pct, 4)} %` : "";
            // the step's level and frequency, which name its curve too, so the curve's name is not repeated (SWP-16)
            item.readout.textContent = `${(q.level_dbfs + u.output.db).toFixed(1)} ` +
                `${u.output.unit}, ${Engineering.cursorFrequency(q.freq_hz, spacing)}: ${Q.names[here.s]}${fixedText(here.v, 2)} ` +
                `${Q.unit(u)}${extra}` +
                (q.clipped ? ", clipping" : "") + (q.break ? ", a break in the input" : "") +
                (q.stopped_by ? `, stopped (${STOP_WORDS[q.stopped_by]})` : "");
            item.readout.title = item.readout.textContent;
        } else { item.readout.textContent = ""; item.readout.title = ""; }
        p.unclip();
        p.frame(ax.unit, Q.unit(u));
    }
    showKeys(r, u, folded);
}

// A text cut with an ellipsis to fit `width` pixels in the canvas's present font, as measured there (SWP-12).
function fitText(ctx, text, width) {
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
    const measured = r.points?.length ?? 0;
    if (r.phase === "complete") return Math.max(0, (r.total ?? measured) - measured);
    if (status.run === r.run && !r.earlier) return Math.max(0, (status.done || 0) - measured);
    const s = r.settings || {};
    const inner = (s.order === "freqs_inner" ? s.freqs_hz : s.levels_dbfs)?.length || 0;
    let n = 0;
    for (const c of curvesOf(r)) if (c.pts.some(p => p.stopped_by)) n += Math.max(0, inner - c.pts.length);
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
        const measured = r.points.length, total = r.total ?? measured, skipped = skippedSteps(r);
        const d = String(total).length;
        html = `Sweep ${r.run} · ${stim} · Input ${(s.response ?? 0) + 1}` +
            (s.reference !== null && s.reference !== undefined ? `, reference ${s.reference + 1}` : "") +
            ` (${input}) · ${fnum(measured, d, 0, false)} of ${fnum(total, d, 0, false)} steps measured` +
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

// The readings of each inner sweep (Section 26.3), in the units chosen.
function showReadings() {
    const r = result && (!live || (!result.earlier && result.run >= live.run)) ? result : null;
    const box = $("sw-readings");
    if (!r || !r.readings || !r.readings.length) {
        showIn(box, `<p>${live ? "When the sweep ends." : "None yet."}</p>`);
        return;
    }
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
    showIn(box, html);
}

function redraw() {
    showState();
    draw();
    showReadings();
}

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
    const head = ["index", "outer", "level_dbfs", "freq_hz", "tone_low_hz", "tone_high_hz", "input_dbfs", "gain_db",
                  "phase_deg", "thdn_db", "thdn_pct", "thd_db", "thd_pct", "snr_db", "noise_dbfs",
                  ...Array.from({length: k}, (_, i) => `hd${i + 2}_dbc`), "imd_pct", "d2_pct", "d3_pct", "ref_dbfs",
                  "clipped", "break", "stopped_by", ...extra.map(([h]) => h),
                  ...(extra.length ? ["calibration"] : [])];
    const lines = [head.join(",")];
    for (const p of r.points) {
        const hd = Array.from({length: k}, (_, i) => (p.hd_dbc || [])[i]);
        lines.push([p.index, p.outer, p.level_dbfs, p.freq_hz, p.tones_hz ? p.tones_hz[0] : null,
                    p.tones_hz ? p.tones_hz[1] : null, p.input_dbfs, p.gain_db, p.phase_deg, p.thdn_db, p.thdn_pct,
                    p.thd_db, p.thd_pct, p.snr_db, p.noise_dbfs, ...hd, p.imd_pct, p.d2_pct, p.d3_pct, p.ref_dbfs,
                    p.clipped, p.break === true, p.stopped_by, ...extra.map(([, f]) => f(p))].map(v).join(",") +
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
    const e = $("sw-warning");
    const t = rateWarning || sweepWarning;
    if (e.textContent !== t) e.textContent = t;
    e.title = t;
}

function setSweepWarning(t) {
    sweepWarning = t;
    showWarning();
}

function say(text, kind) {
    fieldError = "";  // the line says something else now; the Run handler marks its own field errors
    const m = $("sw-message");
    m.textContent = text || "";
    m.title = m.textContent;
    m.className = "small" + (kind ? " " + kind : "");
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
            CalUnits.update(m);  // the calibration in force; a change of what it allows redraws at once
            if (followSweep(m.sweep)) redraw();
            else showState();
        } else if (m.type === "sweep_status") onStatus(m);
        else if (m.type === "sweep_result") onResult(m);
        else if (m.type === "sweep_reply") onReply(m);
    };
    socket.onclose = () => {
        deviceState = null;
        pending = false;
        showState();
        setTimeout(connect, 1000);
    };
}

// ---- the controls ---------------------------------------------------------------------------------------------------
$("sw-form").addEventListener("submit", ev => ev.preventDefault());  // Enter in a field does not start a sweep
$("sw-start").addEventListener("click", () => {
    if ($("sw-start").disabled || !socket || socket.readyState !== WebSocket.OPEN) return;
    if (typeof $("sw-form").reportValidity === "function" && !$("sw-form").reportValidity()) return;
    const m = startMessage();
    if (m.error) {
        say(m.error, "status-error");
        fieldError = m.key;  // until the fields no longer give it (fieldCheck; SWP-17)
        return;
    }
    // the settings as the result will carry them, for the curves drawn while the sweep runs
    const fs = deviceState?.input?.rate;
    const nl = levelCount(), nf = freqCount();
    const levels = Array.from({length: nl}, (_, i) => m.levels.start_dbfs + i * m.levels.step_db);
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
$("sw-axis").addEventListener("change", () => { cursor = null; showFields(); draw(); });
$("sw-load").addEventListener("change", draw);
for (const id of ["sw-response", "sw-reference"]) $(id).addEventListener("change", fieldCheck);  // SWP-17

// The Plots dialog: not modal, beside the page; Close or Escape shuts it. Each box shows or hides its plot.
function showPlots() {
    for (const box of document.querySelectorAll("[data-q]")) $("sw-p-" + box.dataset.q).hidden = !box.checked;
    draw();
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

// The cursor: the point nearest the pointer on a plot, its values in the plot's head.
for (const item of plots) {
    item.plot.canvas.addEventListener("pointermove", ev => {
        if (!item.drawn.length) return;
        let best = null, bd = Infinity;
        for (const d of item.drawn) {
            const dd = (d.X - ev.offsetX) ** 2 + (d.Y - ev.offsetY) ** 2;
            if (dd < bd) { bd = dd; best = d; }
        }
        cursor = best ? {q: item.q, outer: best.outer, index: best.p.index, s: best.s} : null;
        draw();
    });
    item.plot.canvas.addEventListener("pointerleave", () => { cursor = null; draw(); });
}

// The Units list: input and output channels both, since the gain is a ratio of the two.
CalUnits.attach($("sw-units"), {kinds: ["input", "output"], warn: $("sw-units-warn")});
CalUnits.onChange(redraw);

showPlots();
redraw();
connect();
