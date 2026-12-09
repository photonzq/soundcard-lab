"use strict";

const el = name => document.getElementById("fra-" + name);
const form = el("form");
const mode = el("mode");
const method = el("method");
const start = el("start");
const cancel = el("cancel");
const progress = el("progress");
const message = el("message");
const endpoint = document.getElementById("status");
let socket, deviceState, result, cursor = null;
let steppedResult, gatedResult, impulse, impulseSamples, gateRevision = 0;
// The impulse plot shows the full record or the gate (the Zoom button); the choice is kept across reloads.
const fullKey = "scm-ui:/fra:full-impulse";
const recallFull = () => { try { return localStorage.getItem(fullKey) === "1"; } catch (_) { return false; } };
let fullImpulse = recallFull();
let impulseView = null;  // the frames shown and the gate drawn, as drawImpulse last drew them
let gateDrag = null;     // "start" or "end" while an edge of the gate is dragged
let lastGate = null;     // the gate last applied, its edges in ms from the impulse's peak, for the next run
let status = {run: 0, phase: "idle", done: 0, total: 0};
// Distortion against level: the gateway's own sweep of the test tone (interfaces.md, Section 21), with its own runs.
let levelStatus = {run: 0, phase: "idle", done: 0, total: 0}, levelResult = null, levelCursor = null;
let pending = false;
const measuring = () => ["aligning", "measuring", "analyzing"].includes(status.phase) ||
    levelStatus.phase === "measuring";
const impulseMode = () => method.value === "impulse";
const levelMode = () => method.value === "level";
const externalMode = () => impulseMode() && el("excitation").value === "6";

const plots = [
    {id: "magnitude", unit: "dB", rows: [1, 3]},
    {id: "phase", unit: "°", rows: [2, 4]},
    // from the phase rows; its unit (ms or µs) is set by its values
    {id: "delay", unit: "ms", rows: [2, 4]},
    {id: "coherence", unit: "γ²", rows: [5], limits: [0, 1]},
    // the harmonics by number, not "H2": H1 and H2 name the estimators of the response on this page
    {id: "distortion", unit: "dBc", rows: [6, 7, 8, 9], labels: ["THD ", "2nd ", "3rd ", "4th "]},
].map(config => ({
    ...config,
    plot: new Plot(el(config.id), 18, () => redraw(), {boxedAxes: true}),
    readout: el(config.id + "-cursor"),
}));
const levelPlots = [
    {id: "leveldist", unit: "dB"},
    {id: "levelgain", unit: "dB"},
].map(config => ({
    ...config,
    plot: new Plot(el(config.id), 18, () => drawLevel(), {boxedAxes: true}),
    readout: el(config.id + "-cursor"),
}));
const impulsePlot = new Plot(el("impulse"), 20, () => drawImpulse(), {boxedAxes: true});

function channelOptions(input, count, defaultValue) {
    if (input.options.length === count) return;
    const selected = input.value !== "" ? Number(input.value) : defaultValue;
    input.replaceChildren(...Array.from({length: count}, (_, i) => new Option(String(i + 1), String(i))));
    if (count) input.value = String(Math.min(selected, count - 1));
}

// The stimulus outputs: a tick box per output channel, set from the gateway's shared setting (state.fra_out.outputs),
// which the generator page's wiring of the FRA excitation also sets (interfaces.md, Section 8.5).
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
                const mask = outputMask();
                if (mask === 0) { cb.checked = true; return; }  // at least one output
                if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: "fra_outputs", mask}));
            });
            lab.append(cb, " " + (j + 1) + " ");
            box.append(lab);
        }
    }
    const shared = deviceState?.fra_out?.outputs ?? 1;
    for (const cb of box.querySelectorAll("input")) {
        if (document.activeElement !== cb) cb.checked = (shared >> Number(cb.value) & 1) === 1;
        cb.disabled = measuring() || pending;
    }
}

function outputMask() {
    let mask = 0;
    for (const cb of el("output").querySelectorAll("input")) if (cb.checked) mask |= 1 << Number(cb.value);
    return mask >>> 0;
}

// Other sources on a driven output: allowed, and said, since the response then contains them.
function showShared() {
    const shared = deviceState?.fra_out?.shared ?? {};
    const note = el("shared");
    const entries = Object.entries(shared);
    note.hidden = externalMode() || entries.length === 0;
    if (note.hidden) return;
    note.replaceChildren("Other sources are active on the driven output " +
        entries.map(([o, n]) => `${o} (${n.join(", ")})`).join(", ") + ". The response contains them: check the ");
    const a = document.createElement("a");
    a.href = "/generator";
    a.target = "scm-generator";
    a.textContent = "Generator page";
    note.append(a, ".");
}

function showState() {
    const ins = deviceState?.input;
    const outs = deviceState?.output;
    const external = externalMode();
    const available = Boolean(deviceState?.fra_available && ins?.state === "running" && (external || outs?.state === "running"));
    const level = levelMode();
    const paired = mode.value === "pair" && !level;
    const active = measuring();
    const swept = impulseMode();
    const periodic = !external && Number(el("excitation").value) >= 2;
    channelOptions(el("response"), ins?.channels ?? 0, 0);
    channelOptions(el("reference"), ins?.channels ?? 0, 0);
    outputBoxes(Math.min(outs?.channels ?? 0, 32));
    showShared();
    for (const item of document.querySelectorAll("[data-fra-pair]")) item.hidden = !paired;
    for (const item of document.querySelectorAll(
        "[data-fra-step], [data-fra-impulse], [data-fra-generated], [data-fra-level], [data-fra-not-level]")) {
        item.hidden = (item.hasAttribute("data-fra-step") && (swept || level)) ||
            (item.hasAttribute("data-fra-level") && !level) ||
            (item.hasAttribute("data-fra-not-level") && level) ||
            (item.hasAttribute("data-fra-impulse") && !swept) ||
            (item.hasAttribute("data-fra-sweep") && (periodic || external)) ||
            (item.hasAttribute("data-fra-periodic") && !periodic) ||
            (item.hasAttribute("data-fra-external") && !external) ||
            (item.hasAttribute("data-fra-generated") && external) ||
            (item.hasAttribute("data-fra-single") && paired);
        if (item.matches("input, select")) item.disabled = item.hidden;
    }
    const incompatible = available && !external && ins.rate !== outs.rate;
    const insufficient = paired && (ins?.channels ?? 0) < 2;
    el("settings").disabled = !available || active || pending;
    start.disabled = !available || active || pending || incompatible || insufficient;
    cancel.disabled = !available || !active || pending;
    const shown = level ? levelStatus : status;
    progress.max = shown.total || 1;
    progress.value = shown.done;
    // The header gives the gateway's status as on every page (warnings such as breaks in the input included); the
    // setup panel says what the FRA has, or what it lacks (usability review 2.7).
    if (socket?.readyState !== WebSocket.OPEN || !deviceState) {
        endpoint.className = "status-error";
        endpoint.textContent = "the gateway is not reachable; retrying";
    } else {
        endpoint.className = "status-" + (deviceState.level || "ok");
        endpoint.textContent = deviceState.status || "";
    }
    const devices = el("devices");
    if (available) {
        const inputMode = ins.processing.mode === "exclusive" ? "exclusive" :
            ins.processing.raw_active ? "shared raw" : "shared processed";
        devices.textContent = (external ? "" : outs.device + " → ") + ins.device + " (" + inputMode + "), " +
            (incompatible ? `rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz` : `${ins.rate} Hz`);
        devices.className = "small" + (incompatible ? " status-warning" : "");
    } else {
        const inRun = ins?.state === "running", outRun = external || outs?.state === "running";
        const missing = deviceState?.engine && !deviceState.fra_available ? "This engine offers no FRA." :
            !inRun && !outRun ? "No input and no output stream running: open both from Scope and spectrum." :
            !inRun ? "No input stream running: open it from Scope and spectrum." :
            "No output stream running: open it from Scope and spectrum.";
        devices.textContent = socket?.readyState !== WebSocket.OPEN ? "The gateway is not reachable." : missing;
        devices.className = "small status-error";
    }
    // what the reference is: in the setup title's information bubble; a missing channel stays in view
    el("reference-warn").textContent = insufficient ? "Two capture channels are required." : "";
    el("reference-warn").hidden = !insufficient;
    el("reference-help-i").hidden = insufficient;
    el("reference-help").textContent = insufficient ? "" :
        level ? "The test tone plays each level in turn on the outputs chosen; after the settling time a block of " +
            "the dwell's length is taken from the response input and measured as the main page measures a " +
            "spectrum, in the main page's measurement band. The sweep stops at the first level where the input clips." :
        external ? "Trigger on the " + (paired ? "recorded reference" : "response input") +
            ". Positive levels trigger on a rising crossing, negative levels on a falling crossing." :
        paired ? "Route the stimulus to the reference input and the DUT output to the response input." :
            swept ? "The generated waveform provides the reference. Time zero follows the stream clocks." :
            el("normalize").checked ? "The measured 1 kHz point is set to 0 dB and 0°." :
                "Gain is relative to the generator. Phase is relative to the measured alignment delay.";
}

function showLevelStatus(next) {
    if (next.run < levelStatus.run) return;
    levelStatus = next;
    if (levelMode()) {
        message.textContent = next.message || "";
        message.className = "small" + (next.phase === "failed" ? " status-error" : "");
    }
    showState();
}

function showStatus(next) {
    if (next.run < status.run) return;
    status = next;
    if (levelMode()) {  // the level sweep's messages own the line while its method is chosen
        showState();
        return;
    }
    const missing = result?.run === next.run ? result.rows[1].filter(value => value === null).length : 0;
    // the step counts in fixed-width boxes (interfaces.md, Section 9); the gateway's own messages stay text
    if (next.phase === "measuring" && next.message === "Measuring stepped sine.")
        message.innerHTML = "Measured " + fnum(next.done, 4, 0, false) + " of " + fnum(next.total, 4, 0, false) + " steps.";
    else message.textContent = (next.message || "") + (missing ? " " + missing + " points had insufficient signal." : "");
    message.className = "small" + (next.phase === "failed" ? " status-error" : "");
    showState();
}

function showResult(data) {
    el("filtered-note").hidden = !data.filtered;
    if (data.method === "impulse") gatedResult = data;
    else steppedResult = data;
    displayResult();
    if (status.run === data.run && status.phase === "complete") showStatus(status);
}

function displayResult() {
    const level = levelMode();
    for (const id of ["leveldist-panel", "levelgain-panel"]) el(id).hidden = !level;
    for (const id of ["magnitude-panel", "phase-panel"]) el(id).hidden = level;
    if (level) {
        result = null;
        for (const id of ["legend", "coherence-panel", "distortion-panel", "gate-panel", "impulse-panel", "delay-panel",
                          "margins-info"]) el(id).hidden = true;
        el("export").disabled = !levelResult?.points?.length;
        const r = levelResult;
        el("result-info").textContent = r ? "Level sweep " + r.run + " · Input " + (r.response + 1) + " · " +
            r.freq_hz + " Hz · band " + r.band_hz[0] + " to " + r.band_hz[1] + " Hz · " + r.settle_ms.toFixed(0) +
            " ms settle, " + r.dwell_ms.toFixed(0) + " ms dwell" : "Run a level sweep to display distortion against level.";
        drawLevel();
        return;
    }
    const swept = impulseMode();
    const data = result = swept ? gatedResult : steppedResult;
    const dual = !!data && data.reference >= 0 && !swept;
    const hasDistortion = !!data && !swept && data.rows.length >= 10 &&
        data.rows[6].some(Number.isFinite);
    el("legend").hidden = el("coherence-panel").hidden = !dual;
    el("distortion-panel").hidden = !hasDistortion;
    el("gate-panel").hidden = el("impulse-panel").hidden = !swept || !impulseSamples;
    el("delay-panel").hidden = !el("show-delay").checked || !data;
    el("margins-info").hidden = el("margins").value === "off" || !data;
    el("export").disabled = !data;
    if (data) {
        const input = data.reference >= 0 ? "Input " + (data.response + 1) + " / Input " + (data.reference + 1) :
            "Input " + (data.response + 1) + (data.normalized ? " · normalized at 1 kHz" : " / generator");
        const external = swept && data.excitation === 6;
        const reference = data.reference >= 0 ? "recorded phase reference" :
            external ? "trigger phase reference" : "stimulus phase reference";
        const excitation = swept ? el("excitation").querySelector('option[value="' + (data.excitation ?? 0) + '"]').textContent : "";
        const duration = swept ? excitation + (external ? "" : " · " + data.sweep_s.toFixed(2) + " s") + " · " +
            (data.at_peak ? "peak phase reference" : reference) : data.dwell_ms.toFixed(0) + " ms/point";
        el("result-info").textContent = "Run " + data.run + " · " + (external && data.reference < 0 ?
            "Input " + (data.response + 1) : input) + (external ? " · " : " · Output " + (data.output + 1) +
            " at " + data.level_dbfs + " dBFS · ") + duration;
    } else el("result-info").textContent = "Run a measurement to display its response.";
    redraw();
    drawImpulse();
}

function requestGate() {
    if (!impulseSamples || socket?.readyState !== WebSocket.OPEN) return;
    const gate = el("gate-form");
    if (!gate.reportValidity()) return;
    const startMs = Number(el("gate-start").value), endMs = Number(el("gate-end").value);
    const peakMs = impulse.peak_frame * 1000 / impulse.sample_rate;
    lastGate = {start: startMs - peakMs, end: endMs - peakMs, taper: Number(el("gate-taper").value),
                atPeak: el("at-peak").checked};
    socket.send(JSON.stringify({type: "fra", action: "gate", run: impulse.run, revision: ++gateRevision,
        start_ms: startMs, end_ms: endMs, taper_ms: Number(el("gate-taper").value), at_peak: el("at-peak").checked}));
    el("apply-gate").disabled = true;
}

async function loadImpulse(data) {
    const controller = socket;
    impulse = data;
    impulseSamples = null;
    gatedResult = undefined;
    ++gateRevision;
    displayResult();
    const url = "/fra/impulse/" + data.run;
    try {
        const response = await fetch(url);
        if (!response.ok) throw new Error("The impulse recording is unavailable.");
        const samples = new Float32Array(await response.arrayBuffer());
        if (samples.length !== data.end_frame - data.first_frame) throw new Error("Incomplete impulse recording.");
        if (controller !== socket || impulse !== data) return;
        impulseSamples = samples;
    } catch (error) {
        if (controller === socket && impulse === data && impulseMode()) {
            message.textContent = error.message;
            message.className = "small status-error";
        }
        return;
    }
    const msPerFrame = 1000 / data.sample_rate;
    const first = data.first_frame * msPerFrame, end = data.end_frame * msPerFrame;
    const peak = data.peak_frame * msPerFrame;
    const left = el("gate-start"), right = el("gate-end");
    left.min = right.min = first.toFixed(3);
    left.max = right.max = end.toFixed(3);
    // The gate last applied is kept across runs (usability review 5.4), relative to the impulse's peak, which moves
    // with the delay of the path; the first run of the page gets 5 ms before the peak to 50 ms after it.
    const g = lastGate || {start: -5, end: 50, taper: null, atPeak: false};
    left.value = Math.min(Math.max(first, peak + g.start), end).toFixed(3);
    right.value = Math.max(Math.min(end, peak + g.end), Number(left.value)).toFixed(3);
    const room = (Number(right.value) - Number(left.value)) / 2;
    el("gate-taper").value = g.taper === null ? Math.min(1, room) : Math.min(g.taper, room);
    el("gate-message").textContent = "";
    el("at-peak").checked = g.atPeak;
    fullImpulse = recallFull();
    displayResult();
    if (impulseMode()) requestGate();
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
    const held = gateDrag && impulseView;
    const from = held ? impulseView.from : fullImpulse ? min : Math.max(min, Math.floor((gateStart - 10) / scale));
    const to = held ? impulseView.to : fullImpulse ? max : Math.min(max, Math.ceil((gateEnd + 10) / scale));
    impulseView = {from, to, scale, gateStart, gateEnd};
    const x = frame => p.pw * (frame - from) / (to - from);
    let low = 0, high = 0;
    for (let i = from - min; i < to - min; ++i) {
        low = Math.min(low, impulseSamples[i]);
        high = Math.max(high, impulseSamples[i]);
    }
    const step = niceStep(Math.max(1e-10, high - low), 4);
    low = Math.floor((low - step * 0.1) / step) * step;
    high = Math.ceil((high + step * 0.1) / step) * step;
    const y = sample => p.ph * (high - sample) / (high - low);
    const dt = niceStep((to - from) * scale, p.pw < 360 ? 5 : 9);
    p.begin();
    for (let t = Math.ceil(from * scale / dt) * dt; t <= to * scale; t += dt)
        p.gridX(x(t / scale), fmt(t, dt));
    for (let v = low; v <= high + step / 100; v += step) p.gridY(y(v), fmt(v, step));
    p.clip();
    const c = p.ctx;
    c.fillStyle = cssVar("--accent-dark1");
    c.globalAlpha = 0.10;
    c.fillRect(p.m.l + x(gateStart / scale), p.m.t, x(gateEnd / scale) - x(gateStart / scale), p.ph);
    c.globalAlpha = 1;
    c.strokeStyle = cssVar("--accent-dark1");
    for (const [edge, ms] of [["start", gateStart], ["end", gateEnd]]) {
        const gx = Math.round(p.m.l + x(ms / scale)) + 0.5;
        c.lineWidth = gateDrag === edge ? 2 : 1;
        c.beginPath(); c.moveTo(gx, p.m.t); c.lineTo(gx, p.m.t + p.ph); c.stroke();
    }
    c.lineWidth = 1;
    c.strokeStyle = cssVar("--marker");
    c.beginPath();
    c.moveTo(p.m.l + x(impulse.peak_frame), p.m.t);
    c.lineTo(p.m.l + x(impulse.peak_frame), p.m.t + p.ph);
    c.stroke();
    c.strokeStyle = cssVar(TRACES[0]);
    c.beginPath();
    const per = Math.max(1, Math.ceil((to - from) / p.pw));
    for (let frame = from; frame < to; frame += per) {
        const xpos = p.m.l + x(frame), stop = Math.min(frame + per, to);
        let a = impulseSamples[frame - min], b = a;
        for (let i = frame + 1; i < stop; ++i) {
            a = Math.min(a, impulseSamples[i - min]);
            b = Math.max(b, impulseSamples[i - min]);
        }
        if (frame === from || per > 1) c.moveTo(xpos, p.m.t + y(a));
        else c.lineTo(xpos, p.m.t + y(a));
        if (per > 1) c.lineTo(xpos, p.m.t + y(b));
    }
    c.stroke();
    p.unclip();
    p.frame("ms", "");
    el("impulse-info").textContent = "Peak " + (impulse.peak_frame * scale).toFixed(2) + " ms";
    el("zoom").textContent = fullImpulse ? "Fit gate" : "Full record";
    el("zoom").title = fullImpulse ? "Shows the gate with 10 ms either side" : "Shows the whole impulse recording";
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

// The loop margins of the response shown (fra_math.js), or null when they are off or there is no response.
function marginsNow() {
    const setting = el("margins").value;
    if (!result || setting === "off" || levelMode()) return null;
    const rows = result.rows;
    return loopMargins(rows[0], rows[1], rows[2], Number(setting));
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
}

// The margins drawn on the magnitude and phase plots: dashed lines at 0 dB and at the unstable phase (every 360°
// within the plot), dotted lines at the crossings, the phase margin written on the phase plot at each 0 dB crossing
// and the gain margin on the magnitude plot at each crossing of the unstable phase.
function drawMargins(p, item, margins, xpos, ypos, domain) {
    const c = p.ctx;
    const critical = Number(el("margins").value);
    c.save();
    c.strokeStyle = c.fillStyle = cssVar("--marker");
    c.lineWidth = 1;
    c.font = FONT;
    c.setLineDash([6, 4]);
    const hline = v => {
        if (v < domain[0] || v > domain[1]) return;
        const y = Math.round(p.m.t + ypos(v)) + 0.5;
        c.beginPath(); c.moveTo(p.m.l, y); c.lineTo(p.m.l + p.pw, y); c.stroke();
    };
    if (item.id === "magnitude") hline(0);
    else for (let v = critical + 360 * Math.ceil((domain[0] - critical) / 360); v <= domain[1]; v += 360) hline(v);
    const placed = [];  // labels written so far, [left, right, row]: a label that would overlap one goes a row lower
    const vline = (f, label, withLabel) => {
        const x = Math.round(p.m.l + xpos(f)) + 0.5;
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

function redraw() {
    const margins = marginsNow();
    showMarginsInfo(margins);
    for (const item of plots) {
        const p = item.plot;
        if (!p.visible) continue;
        p.begin();
        if (!result) {
            p.frame("Hz", item.unit);
            p.message("No measurement yet");
            continue;
        }
        const rows = result.rows;
        const frequencies = rows[0];
        const swept = result.method === "impulse";
        const dual = result.reference >= 0 && !swept;
        const phase = item.id === "phase";
        const distortion = item.id === "distortion";
        const wrapped = phase && el("wrap-phase").checked;
        const delay = item.id === "delay";
        const smooth = item.id === "magnitude" || delay ? Number(el("smooth")?.value || 0) : 0;
        const anchor = phase && result.normalized ? frequencies.indexOf(1000) : -1;
        const rowIndices = distortion ? item.rows.filter(r => r < rows.length) : item.rows.slice(0, dual ? 2 : 1);
        let traces = rowIndices.map(row => {
            if (delay) {  // seconds, from the phase (fra_math.js); smoothed as the magnitude is
                const tau = groupDelay(frequencies, rows[row]);
                return smooth > 0 ? smoothFractionalOctaveLinear(frequencies, tau, smooth) : tau;
            }
            if (phase && !wrapped) return result.unwrapped_phase_deg ?? unwrapPhase(rows[row], anchor);
            return smooth > 0 ? smoothFractionalOctave(frequencies, rows[row], smooth) : rows[row];
        });
        if (delay) {
            const largest = traces.flat().reduce((a, v) => (Number.isFinite(v) ? Math.max(a, Math.abs(v)) : a), 0);
            const micro = largest < 1e-3;
            item.unit = micro ? "µs" : "ms";
            traces = traces.map(t => t.map(v => (Number.isFinite(v) ? v * (micro ? 1e6 : 1e3) : null)));
        }
        const values = traces.flat().filter(Number.isFinite);
        const fMin = swept ? result.low_hz : frequencies[0], fMax = swept ? result.high_hz : frequencies.at(-1);
        const lo = Math.log10(fMin), hi = Math.log10(fMax);
        const xpos = f => p.pw * (Math.log10(f) - lo) / (hi - lo);
        let domain = wrapped ? [-180, 180] : item.limits;
        let dy = wrapped ? 90 : 0.25;
        if (!domain) {
            const bottom = values.length ? Math.min(...values) : -10;
            const top = values.length ? Math.max(...values) : 0;
            const padding = phase ? Math.max(2.5, (90 - top + bottom) / 2) : 0.1;
            dy = niceStep(Math.max(10, top - bottom + 2 * padding), 5);
            domain = [Math.floor((bottom - padding) / dy) * dy, Math.ceil((top + padding) / dy) * dy];
        }
        const ypos = value => p.ph * (domain[1] - value) / (domain[1] - domain[0]);
        for (let decade = Math.floor(lo); decade <= Math.ceil(hi); decade += 1) {
            for (const multiple of [1, 2, 5]) {
                const f = multiple * 10 ** decade;
                if (f >= fMin && f <= fMax) {
                    const label = multiple === 1 || hi - lo < 1.2 ? (f >= 1000 ? f / 1000 + "k" : String(f)) : null;
                    p.gridX(xpos(f), label);
                }
            }
        }
        for (let value = domain[0]; value <= domain[1] + dy / 100; value += dy)
            p.gridY(ypos(value), item.unit === "γ²" ? String(Math.round(100 * value) / 100) : fmt(value, dy));
        p.clip();
        const c = p.ctx;
        for (const [series, trace] of traces.entries()) {
            const color = cssVar(TRACES[series]);
            c.strokeStyle = c.fillStyle = color;
            c.lineWidth = 1.5;
            c.setLineDash(!distortion && series === 1 ? [5, 4] : []);
            c.beginPath();
            let previous = null;
            let previousX = 0;
            for (const [n, value] of trace.entries()) {
                if (!Number.isFinite(value)) {
                    previous = null;
                    continue;
                }
                const x = p.m.l + xpos(frequencies[n]), y = p.m.t + ypos(value);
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
            if (swept) continue;
            for (const [n, value] of trace.entries()) {
                if (!Number.isFinite(value)) continue;
                c.beginPath();
                c.arc(p.m.l + xpos(frequencies[n]), p.m.t + ypos(value), series === 0 ? 2.7 : 3.5, 0, 2 * Math.PI);
                if (series === 0) c.fill();
                else c.stroke();
            }
        }
        if (margins && (item.id === "magnitude" || phase)) drawMargins(p, item, margins, xpos, ypos, domain);
        if (cursor !== null && cursor < frequencies.length) {
            const x = p.m.l + xpos(frequencies[cursor]);
            c.strokeStyle = cssVar("--frame");
            c.lineWidth = 1;
            c.beginPath();
            c.moveTo(x, p.m.t);
            c.lineTo(x, p.m.t + p.ph);
            c.stroke();
            const val = traces.map((trace, i) => {
                const value = trace[cursor];
                const label = item.labels ? item.labels[i] : (dual && traces.length > 1 ? "H" + (i + 1) + " " : "");
                return label + fnum(Number.isFinite(value) ? value : null, 4, 2, true) + " " + item.unit;
            });
            // fixed-width fields (interfaces.md, Section 9): hertz with one decimal, values with two, "-" where a
            // point has no value
            item.readout.innerHTML = fnum(frequencies[cursor], 5, 1, false) + " Hz, " + val.join(", ");
        } else item.readout.innerHTML = "";
        p.unclip();
        p.frame("Hz", item.unit);
    }
}

for (const {plot} of plots) {
    plot.canvas.addEventListener("pointermove", event => {
        if (!result) return;
        const fraction = (event.offsetX - plot.m.l) / plot.pw;
        const frequencies = result.rows[0];
        const lo = Math.log10(result.low_hz ?? frequencies[0]), hi = Math.log10(result.high_hz ?? frequencies.at(-1));
        const target = lo + fraction * (hi - lo);
        cursor = frequencies.reduce((best, f, n) => Math.abs(Math.log10(f) - target) <
            Math.abs(Math.log10(frequencies[best]) - target) ? n : best, 0);
        redraw();
    });
    plot.canvas.addEventListener("pointerleave", () => { cursor = null; redraw(); });
}

// Distortion and gain against the generator's level: a linear axis in dBFS, one point per level, a ring round a point
// where the input clipped.
function levelSeries(item, pts) {
    if (item.id === "levelgain") return {traces: [pts.map(q => q.gain_db)], labels: ["gain "]};
    return {traces: [pts.map(q => q.thdn_db), pts.map(q => q.thd_db), pts.map(q => q.hd_dbc[0]),
                     pts.map(q => q.hd_dbc[1])],
            labels: ["THD+N ", "THD ", "2nd ", "3rd "]};
}

function drawLevel() {
    for (const item of levelPlots) {
        const p = item.plot;
        if (!p.visible) continue;
        p.begin();
        const pts = levelResult?.points ?? [];
        if (!pts.length) {
            p.frame("dBFS", item.unit);
            p.message(levelResult ? levelResult.message || "No points" : "No measurement yet");
            continue;
        }
        const xs = pts.map(q => q.generator_dbfs);
        const {traces, labels} = levelSeries(item, pts);
        let x0 = Math.min(...xs), x1 = Math.max(...xs);
        if (x1 - x0 < 1) { x0 -= 0.5; x1 += 0.5; }
        const xpos = v => p.pw * (v - x0) / (x1 - x0);
        const values = traces.flat().filter(Number.isFinite);
        const bottom = values.length ? Math.min(...values) : -100, top = values.length ? Math.max(...values) : 0;
        const dy = niceStep(Math.max(item.id === "levelgain" ? 1 : 10, top - bottom + 0.2), 5);
        const domain = [Math.floor((bottom - 0.1) / dy) * dy, Math.ceil((top + 0.1) / dy) * dy];
        const ypos = v => p.ph * (domain[1] - v) / (domain[1] - domain[0]);
        const dx = niceStep(x1 - x0, p.pw < 360 ? 5 : 9);
        for (let v = Math.ceil(x0 / dx) * dx; v <= x1 + dx / 100; v += dx) p.gridX(xpos(v), fmt(v, dx));
        for (let v = domain[0]; v <= domain[1] + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));
        p.clip();
        const c = p.ctx;
        for (const [series, trace] of traces.entries()) {
            c.strokeStyle = c.fillStyle = cssVar(TRACES[series]);
            c.lineWidth = 1.5;
            c.beginPath();
            let drawing = false;
            for (const [n, v] of trace.entries()) {
                if (!Number.isFinite(v)) { drawing = false; continue; }
                const x = p.m.l + xpos(xs[n]), y = p.m.t + ypos(v);
                if (drawing) c.lineTo(x, y); else c.moveTo(x, y);
                drawing = true;
            }
            c.stroke();
            for (const [n, v] of trace.entries()) {
                if (!Number.isFinite(v)) continue;
                const x = p.m.l + xpos(xs[n]), y = p.m.t + ypos(v);
                c.beginPath();
                c.arc(x, y, 2.7, 0, 2 * Math.PI);
                c.fill();
                if (pts[n].clipped) {
                    c.save();
                    c.strokeStyle = cssVar("--marker");
                    c.beginPath();
                    c.arc(x, y, 6, 0, 2 * Math.PI);
                    c.stroke();
                    c.restore();
                }
            }
        }
        if (levelCursor !== null && levelCursor < pts.length) {
            const x = p.m.l + xpos(xs[levelCursor]);
            c.strokeStyle = cssVar("--frame");
            c.lineWidth = 1;
            c.beginPath(); c.moveTo(x, p.m.t); c.lineTo(x, p.m.t + p.ph); c.stroke();
            const q = pts[levelCursor];
            const vals = traces.map((t, i) => labels[i] + fnum(Number.isFinite(t[levelCursor]) ? t[levelCursor] : null,
                4, 2, true) + (item.id === "leveldist" && i > 1 ? " dBc" : " dB"));
            const extra = item.id === "levelgain" ? ", input " + fnum(q.input_dbfs, 4, 2, true) + " dBFS" :
                ", THD+N " + fnum(q.thdn_pct, 2, 4, false) + " %";
            item.readout.innerHTML = fnum(q.generator_dbfs, 4, 1, true) + " dBFS, " + vals.join(", ") + extra +
                (q.clipped ? ", clipped" : "");
        } else item.readout.innerHTML = "";
        p.unclip();
        p.frame("dBFS", item.unit);
    }
}

for (const {plot} of levelPlots) {
    plot.canvas.addEventListener("pointermove", event => {
        const pts = levelResult?.points ?? [];
        if (!pts.length) return;
        const xs = pts.map(q => q.generator_dbfs);
        let x0 = Math.min(...xs), x1 = Math.max(...xs);
        if (x1 - x0 < 1) { x0 -= 0.5; x1 += 0.5; }
        const target = x0 + (event.offsetX - plot.m.l) / plot.pw * (x1 - x0);
        levelCursor = xs.reduce((best, v, n) => (Math.abs(v - target) < Math.abs(xs[best] - target) ? n : best), 0);
        drawLevel();
    });
    plot.canvas.addEventListener("pointerleave", () => { levelCursor = null; drawLevel(); });
}

function connect() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(protocol + "//" + location.host + "/ws");
    socket.addEventListener("open", () => socket.send(JSON.stringify({
        type: "views", fra: true, scope: false, spectrum: false, spectrogram: false,
    })));
    socket.addEventListener("message", event => {
        if (typeof event.data !== "string") return;
        const m = JSON.parse(event.data);
        if (m.type === "state") {
            const fb = el("filtered");  // the filtered input is offered while a filter is set (Section 20.4)
            fb.disabled = !(m.filter && m.filter.active);
            if (fb.disabled) fb.checked = false;
            if (deviceState?.engine?.pid !== m.engine?.pid) {
                status = {run: 0, phase: "idle", done: 0, total: 0};
                if (deviceState) {
                    impulse = impulseSamples = gatedResult = steppedResult = null;
                    displayResult();
                }
            }
            deviceState = m;
            showState();
        } else if (m.type === "fra_status") showStatus(m);
        else if (m.type === "fra_level_status") showLevelStatus(m);
        else if (m.type === "fra_level_result") {
            if (m.run >= (levelResult?.run ?? 0)) levelResult = m;
            if (levelMode()) displayResult();
        }
        else if (m.type === "fra_result") showResult(m);
        else if (m.type === "fra_impulse") loadImpulse(m);
        else if (m.type === "fra_gate" && m.revision === gateRevision) {
            el("apply-gate").disabled = false;
            el("gate-message").className = m.error ? "small status-error" : "small";
            el("gate-message").textContent = m.error || "Gate " + (m.end_ms - m.start_ms).toFixed(2) +
                " ms, resolution 1/T about " + m.gate_resolution_hz.toFixed(1) + " Hz";
            if (!m.error && impulse?.run === m.run) showResult(m);
        }
        else if (m.type === "fra_reply") {
            pending = false;
            if (m.ok && m.action === "start" && m.run > status.run)
                showStatus({run: m.run, phase: "aligning", done: 0, total: m.total,
                            message: m.message + (m.warning ? " " + m.warning : "")});
            else if (m.ok && m.action === "level_start" && m.run > levelStatus.run)
                showLevelStatus({run: m.run, phase: "measuring", done: 0, total: m.total, message: m.message});
            else if (m.ok && (m.action === "cancel" || m.action === "level_cancel")) {
                message.textContent = m.message;
                message.className = "small";
            } else if (!m.ok) {
                message.textContent = m.message;
                message.className = "small status-error";
            }
            showState();
        }
    });
    socket.addEventListener("close", () => {
        deviceState = null;
        pending = false;
        showStatus({run: status.run, phase: "idle", done: 0, total: 0, message: "The gateway is not reachable; retrying."});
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
    if (impulseMode() && !gatedResult && impulseSamples) requestGate();
});
el("gate-form").addEventListener("submit", event => { event.preventDefault(); requestGate(); });
el("zoom").addEventListener("click", () => {
    fullImpulse = !fullImpulse;
    try { localStorage.setItem(fullKey, fullImpulse ? "1" : "0"); } catch (_) {}
    drawImpulse();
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
    if (e.button !== 0 || measuring()) return;
    gateDrag = gateEdgeAt(canvasX(e));
    if (!gateDrag) return;
    impulsePlot.canvas.setPointerCapture(e.pointerId);
    drawImpulse();
});
impulsePlot.canvas.addEventListener("pointermove", e => {
    const x = canvasX(e);
    if (!gateDrag) {
        impulsePlot.canvas.style.cursor = gateEdgeAt(x) ? "ew-resize" : "";
        return;
    }
    const left = el("gate-start"), right = el("gate-end");
    const lo = Number(left.min), hi = Number(left.max), gap = 0.01;  // ms between the edges at least
    let ms = Math.max(lo, Math.min(hi, msAt(x)));
    if (gateDrag === "start") left.value = Math.min(ms, Number(right.value) - gap).toFixed(3);
    else right.value = Math.max(ms, Number(left.value) + gap).toFixed(3);
    drawImpulse();
});
const endGateDrag = e => {
    if (!gateDrag) return;
    gateDrag = null;
    try { impulsePlot.canvas.releasePointerCapture(e.pointerId); } catch (_) {}
    requestGate();
    drawImpulse();
};
impulsePlot.canvas.addEventListener("pointerup", endGateDrag);
impulsePlot.canvas.addEventListener("pointercancel", endGateDrag);
el("normalize").addEventListener("change", showState);
el("wrap-phase").addEventListener("change", redraw);
el("margins").addEventListener("change", redraw);
el("show-delay").addEventListener("change", displayResult);
el("smooth")?.addEventListener("change", redraw);
el("excitation").addEventListener("change", showState);
// Run is a plain button: Enter in a field must not start a measurement, which plays the stimulus. The form only
// checks the fields' ranges, and a submission of it (Enter, where the browser allows one) does nothing.
form.addEventListener("submit", event => event.preventDefault());
start.addEventListener("click", () => {
    if (!form.reportValidity()) return;
    if (start.disabled || socket.readyState !== WebSocket.OPEN) return;
    const get = name => Number(el(name).value);
    if (levelMode()) {  // distortion against level: the gateway's sweep of the test tone (interfaces.md, Section 21)
        const a = get("level-start"), b = get("level-stop"), s = get("level-step");
        const count = Math.floor((b - a) / s + 1e-9) + 1;
        if (!(a < b) || !(count <= 121)) {
            message.textContent = !(a < b) ? "The stop level must be above the start level." :
                "At most 121 levels: raise the step.";
            message.className = "small status-error";
            return;
        }
        pending = true;
        showState();
        socket.send(JSON.stringify({
            type: "fra", action: "level_start", outputs: outputMask(), response: get("response"),
            freq_hz: get("level-freq"), start_dbfs: a, stop_dbfs: b, step_db: s, settle_ms: get("level-settle"),
            dwell_ms: get("level-dwell"),
        }));
        return;
    }
    const ref = mode.value === "pair" ? get("reference") : -1;
    if (ref === get("response") || get("low") >= get("high")) {
        message.textContent = ref === get("response") ? "Choose different reference and response inputs." :
            "Stop frequency must be above start frequency.";
        message.className = "small status-error";
        return;
    }
    pending = true;
    showState();
    socket.send(JSON.stringify({
        type: "fra", action: "start", method: method.value, output: Math.max(0, Math.clz32(0) - 1 - Math.clz32(outputMask() & -outputMask())),
        outputs: outputMask(), response: get("response"), reference: ref,
        normalize: el("normalize").checked, low_hz: get("low"), high_hz: get("high"), points: get("points"),
        dbfs: get("level"), settle_ms: get("settle"), dwell_ms: get("dwell"),
        sweep_s: externalMode() ? get("timeout") : get("sweep"), tail_s: get("tail"),
        excitation: get("excitation"), order: get("order"), repeats: get("repeats"), trigger_level: get("trigger"),
        filtered: el("filtered").checked,  // interfaces.md, Section 20.4
    }));
});
cancel.addEventListener("click", () => {
    pending = true;
    showState();
    socket.send(JSON.stringify({type: "fra", action: levelStatus.phase === "measuring" ? "level_cancel" : "cancel"}));
});

function downloadFile(url, name) {
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
}

el("wav").addEventListener("click", () => {
    if (impulseSamples) downloadFile("/fra/impulse/" + impulse.run + "?wav=1", "fra-run-" + impulse.run + "-impulse.wav");
});
el("export").addEventListener("click", () => {
    if (levelMode()) {
        const r = levelResult;
        if (!r?.points?.length) return;
        const v = x => (x === null || x === undefined ? "" : String(x));
        const lines = ["generator_dbfs,input_dbfs,gain_db,thdn_db,thdn_pct,thd_db,thd_pct,snr_db," +
                       "hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc,clipped"];
        for (const q of r.points)
            lines.push([q.generator_dbfs, q.input_dbfs, q.gain_db, q.thdn_db, q.thdn_pct, q.thd_db, q.thd_pct, q.snr_db,
                        ...q.hd_dbc, q.clipped ? 1 : 0].map(v).join(","));
        const url = URL.createObjectURL(new Blob([[...lines, ""].join("\r\n")], {type: "text/csv"}));
        downloadFile(url, "fra-level-run-" + r.run + ".csv");
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        return;
    }
    const swept = result.method === "impulse";
    const dual = result.reference >= 0 && !swept;
    const hasDist = !swept && result.rows.length >= 10 && result.rows[6].some(Number.isFinite);
    let headers = dual ? "frequency_hz,h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence" :
        (result.normalized ? "frequency_hz,relative_gain_db,relative_phase_deg" : "frequency_hz,gain_db,phase_deg");
    const rows = result.rows.slice(0, dual ? 6 : 3);
    if (hasDist) {
        headers += ",thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc";  // hd: harmonics, as the gateway's CSV names them
        rows.push(...result.rows.slice(6, 10));
    }
    const columns = rows[0].map((_, i) => rows.map(row => row[i]).join(","));
    const url = URL.createObjectURL(new Blob([[headers, ...columns, ""].join("\r\n")], {type: "text/csv"}));
    downloadFile(url, "fra-run-" + result.run + (swept ? "-gated.csv" : ".csv"));
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});

redraw();
connect();
