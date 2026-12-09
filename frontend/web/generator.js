// The generator page (notes/framework/interfaces.md, Section 8): a block diagram of the engine's generator beside a
// preview of what the engine gives the output device, in time and in frequency.
//
// The diagram has the gateway's tone and the eight sources in a column, one bus per output channel to their right with
// a check box at each crossing (ticked: the block plays on that output), the sum of each channel held within the
// engine's level limit, and the output device. A block's On box starts and stops it; its Settings button opens its
// settings in a dialog. Settings are shared with every page of the gateway, and the diagram is drawn from its state
// messages, so that pages open side by side agree. The preview arrives as binary messages of kinds 5 and 6. The plot
// area, the axis helpers and the colour variables come from plot.js.
"use strict";

const $ = id => document.getElementById(id);
const KIND_OUT_SCOPE = 5, KIND_OUT_SPECTRUM = 6;
const SOURCES = 8;
// Below the tone and the sources: tones 2 to 4 (the engine's tones 1 to 3, which the lock-in can reference and act
// on) and the frequency-response measurement's excitation, wired to the outputs like the others (Section 8.5).
const XTONES = 3, FRA_ROW = SOURCES + XTONES + 1, LAST_ROW = FRA_ROW;
// Geometry of the diagram in CSS pixels: rows of blocks at the left, a bus per output channel to their right running
// down through the sum block to the output device.
const G = {head: 26, row: 62, bw: 250, bh: 54, gap: 44, bus: 52, sumGap: 22, sumH: 62, outGap: 24, outH: 64, right: 12};
const SVG_NS = "http://www.w3.org/2000/svg";

let ws = null, state = null, synced = false;
let timeFrame = null, specFrame = null;
let drawPending = false;
let built = -1;  // output channels the diagram was built for
let rows = [];  // row 0: the tone, rows 1 to 8: sources 1 to 8
let svg = null, sumLines = null, outLines = null, geo = null;
let editing = null;  // the source number (0 to 7) whose dialog is open
let toneIndex = 0;  // the tone the tone dialog edits: 0 for tone 1, 1 to 3 for tones 2 to 4
let note = "";  // what the last refused action was, shown under the diagram

const timePlot = new Plot($("ptime"), 14, requestDraw);
const freqPlot = new Plot($("pfreq"), 14, requestDraw);

// ---- helpers ------------------------------------------------------------------------------------------------------

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        return;
    }
    const st = $("status");  // not dropped in silence: the change did not reach the gateway
    st.textContent = "the gateway is not reachable; the last change was not sent";
    st.className = "status-error";
}

// ---- data that stopped coming (usability review 3.1) ------------------------------------------------------------
// The preview comes several times a second while the output plays; when the gateway connection is lost, the output
// stream is gone, or no preview came for 3 s, the plots say since when and the table empties.
let lastPreviewAt = 0, staleSince = null, staleWhy = "";

function staleReason() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "the gateway is not reachable";
    if (state && !state.output) return "no output stream";
    if (lastPreviewAt && Date.now() - lastPreviewAt > 3000) return "nothing from the gateway";
    return "";
}

const staleText = () => `no data since ${new Date(staleSince).toTimeString().slice(0, 8)}: ${staleWhy}`;

function checkStale() {
    const why = staleReason();
    if (why && (!staleSince || why !== staleWhy)) {
        staleSince = staleSince || lastPreviewAt || Date.now();
        staleWhy = why;
        $("pv-table").innerHTML = "";
        $("pv-meas-note").textContent = staleText();
        $("pv-meas-about-i").hidden = true;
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
    if (/refused|out of range|no engine|not a number|using the output|using output|failed|no output|full|no such/i.test(t)) return "error";
    if (/level limit|bursts kept|continuously|ended|not play/i.test(t)) return "warning";
    return null;
}

function cell(v, digits) {
    return v === null || v === undefined ? "-" : fixedText(Number(v), digits);
}

function hz(f) {
    return f >= 1000 ? `${Number((f / 1000).toPrecision(4))} kHz` : `${Number(Number(f).toPrecision(4))} Hz`;
}

function db(v) {
    return fixedText(Number(v), 1);
}

// ---- the block diagram ---------------------------------------------------------------------------------------------

const rowY = i => G.head + i * G.row;  // top of the block of row i
const midY = i => rowY(i) + G.bh / 2;
const busX = j => G.bw + G.gap + j * G.bus + 12;

function geometry(C) {
    const sumX = G.bw + G.gap - 16;
    const lastBus = C > 0 ? busX(C - 1) : sumX;
    const sumW = Math.max(lastBus + 16 - sumX, 220);
    const ySum = rowY(LAST_ROW) + G.bh + G.sumGap;
    const yOut = ySum + G.sumH + G.outGap;
    const W = sumX + sumW + G.right;
    return {sumX, sumW, ySum, yOut, W, H: yOut + G.outH + 4, lastBus};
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
    {on: false, freq_hz: 1000 * (k + 1), dbfs: -20, channels: 0, applied_dbfs: null, message: ""};
// The excitation as a row: its outputs are the measurement's (state.fra_out), and it plays while the measurement runs.
const fraRecord = () => ({channels: state && state.fra_out ? state.fra_out.outputs : 1,
                          on: !!(state && state.fra_out && state.fra_out.playing)});
const rowName = i => i === 0 ? "Tone generator" : i <= SOURCES ? `Source ${i}` : i === FRA_ROW ? "FRA excitation" :
    `Tone ${xk(i) + 1}`;
const record = i => i === 0 ? state.tone : i <= SOURCES ? state.sources[i - 1] : i === FRA_ROW ? fraRecord() :
    xtone(xk(i));
const plays = i => i === 0 ? !!state.tone.on : i <= SOURCES ? !!(state.sources[i - 1].on || state.sources[i - 1].playing) :
    !!record(i).on;
// The names the gateway uses for the signals that share the excitation's outputs ("tone 1", "source 3"), per row.
const sharedName = i => i === 0 ? "tone 1" : i <= SOURCES ? `source ${i}` : isXtone(i) ? `tone ${xk(i) + 1}` : null;
const allMask = () => built > 0 ? (1 << built) - 1 : 0;
// The outputs a block plays on: a mask of 0 means every output to the engine (Section 5).
const maskOf = r => (r.channels ? r.channels & allMask() : allMask()) || allMask();

function buildDiagram(C) {
    built = C;
    geo = geometry(C);
    const d = $("diagram");
    d.textContent = "";
    d.style.width = geo.W + "px";
    d.style.height = geo.H + "px";
    svg = svgEl("svg", {width: geo.W, height: geo.H, "aria-hidden": "true"}, d);
    rows = [];
    for (let i = 0; i <= LAST_ROW; i++) {
        const b = el("div", "block", d);
        place(b, 0, rowY(i), G.bw, G.bh);
        const head = el("div", "block-head", b);
        const lab = el("label", "block-name", head);
        const on = el("input", null, lab);
        on.type = "checkbox";
        on.title = i === FRA_ROW ? "Plays while a frequency-response measurement runs (FRA page)" :
            `${rowName(i)}: on or off`;
        on.disabled = i === FRA_ROW;
        lab.append(" " + rowName(i));
        const edit = el("button", null, head);
        edit.textContent = i === FRA_ROW ? "FRA page…" : "Settings…";
        edit.setAttribute("aria-label", rowName(i) + " settings");
        const text = el("div", "small block-text", b);
        on.addEventListener("change", () => toggleRow(i, on));
        edit.addEventListener("click", () => openDialog(i));
        const junctions = [];
        for (let j = 0; j < C; j++) {
            const cb = el("input", "junction", d);
            cb.type = "checkbox";
            cb.style.left = busX(j) + "px";
            cb.style.top = midY(i) + "px";
            cb.title = `${rowName(i)} to output ${j + 1}`;
            cb.setAttribute("aria-label", cb.title);
            cb.addEventListener("change", () => route(i, j, cb));
            junctions.push(cb);
        }
        rows.push({block: b, on, lab, text, junctions});
    }
    for (let j = 0; j < C; j++) {
        const s = el("span", "small bus-label", d);
        s.textContent = `Out ${j + 1}`;
        s.style.left = busX(j) + "px";
        s.style.top = "2px";
    }
    const sum = el("div", "block", d);
    place(sum, geo.sumX, geo.ySum, geo.sumW, G.sumH);
    el("div", "block-title", sum).textContent = "Sum and level limit";
    sumLines = [el("div", "small block-text", sum), el("div", "small block-text", sum)];
    const out = el("div", "block", d);
    place(out, 0, geo.yOut, geo.W - G.right, G.outH);
    el("div", "block-title", out).textContent = "Output device";
    outLines = [el("div", "small block-text", out), el("div", "small block-text", out)];
}

function line(x1, y1, x2, y2, live) {
    svgEl("line", {x1, y1, x2, y2, class: live ? "wire live" : "wire"}, svg);
}

// Idle wires in the frame colour; the path of every block that plays in the accent colour, drawn over them.
function drawWires() {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    const C = built, live = [];
    const busTop = Array(C).fill(null);  // the topmost playing row on each bus
    for (let i = 0; i <= LAST_ROW; i++) {
        const y = midY(i) + 0.5;
        if (C > 0) line(G.bw, y, geo.lastBus, y, false);
        if (!plays(i) || C === 0) continue;
        const mask = maskOf(record(i));
        let last = -1;
        for (let j = 0; j < C; j++) if (mask >> j & 1) { last = j; if (busTop[j] === null) busTop[j] = i; }
        if (last >= 0) live.push([G.bw, midY(i), busX(last), midY(i)]);
    }
    for (let j = 0; j < C; j++) {
        const x = busX(j) + 0.5;
        line(x, G.head - 6, x, geo.ySum, false);
        line(x, geo.ySum + G.sumH, x, geo.yOut, false);
        if (busTop[j] !== null) {
            live.push([busX(j), midY(busTop[j]), busX(j), geo.ySum]);
            live.push([busX(j), geo.ySum + G.sumH, busX(j), geo.yOut]);
        }
    }
    for (const [x1, y1, x2, y2] of live) line(x1, y1, x2, y2, true);
}

const WAVES = ["Square", "Triangle", "Sawtooth"];
const WINDOW_NAMES = {rect: "rectangular", hann: "Hann", blackmanharris: "Blackman-Harris 4", flattop: "flat top",
                      blackmanharris7: "Blackman-Harris 7"};

function sourceSummary(s) {
    const lvl = db(s.applied_db !== null && s.applied_db !== undefined ? s.applied_db : s.level_db) + " dBFS";
    let t;
    switch (s.kind) {
    case "wave": t = `${WAVES[s.sub] || WAVES[0]}, ${hz(s.freq)}, ${lvl}` + phaseText(s.phase_deg); break;
    case "white": t = `White noise, ${lvl}`; break;
    case "pink": t = `Pink noise, ${lvl}`; break;
    case "periodic": t = `Periodic ${s.sub === 1 ? "pink" : "white"} noise, ${hz(s.freq)} to ${hz(s.freq2)}, ${lvl}`; break;
    case "sweep": t = `Sweep, ${hz(s.freq)} to ${hz(s.freq2)} in ${s.length} s, ${lvl}`; break;
    case "multitone": t = `Multitone, ${s.tones.length} tone${s.tones.length === 1 ? "" : "s"} at ${lvl}`; break;
    case "mls": t = `Maximum-length sequence, order ${s.order}, ${lvl}`; break;
    case "dc": t = `DC, ${s.value} FS`; break;
    default: t = s.kind;
    }
    if (s.burst_period > 0) t += `, bursts of ${s.burst_on} s every ${s.burst_period} s`;
    return t;
}

// The tone's frequency: while it is locked to an FFT bin, to 0.001 Hz with the bin, since the snap moves it by at most
// half a bin (2.93 Hz at 8192 points and 48 kHz), which the four significant figures of hz() would often hide.
function toneFreq(t) {
    return (t.lock_fft_bin && t.fft_bin != null) ? `${Number(t.freq_hz).toFixed(3)} Hz (bin ${t.fft_bin})` : hz(t.freq_hz);
}

// A phase that is not 0, at output frame 0 (Section 8.6), so that two rows' relative phase can be read off.
const phaseText = deg => deg ? `, ${Number(deg).toFixed(Number.isInteger(Number(deg)) ? 0 : 1)}°` : "";

function xtoneSummary(t) {
    return `Sine, ${hz(t.freq_hz)}, ${db(t.applied_dbfs !== null && t.applied_dbfs !== undefined ? t.applied_dbfs : t.dbfs)} dBFS` +
        phaseText(t.phase_deg);
}

function fraSummary(m) {
    const f = m.fra_out;
    if (!f) return "Set on the FRA page";
    const outs = [];
    for (let j = 0; j < 32; j++) if (f.outputs >> j & 1) outs.push(j + 1);
    return (f.playing ? "Playing the measurement's excitation" : "Plays while a measurement runs") +
        ` on output${outs.length === 1 ? "" : "s"} ${outs.join(", ")}`;
}

function toneSummary(t) {
    return `Sine, ${toneFreq(t)}, ${db(t.applied_dbfs !== null && t.applied_dbfs !== undefined ? t.applied_dbfs : t.dbfs)} dBFS` +
        phaseText(t.phase_deg);
}

function toggleRow(i, cb) {
    if (i === FRA_ROW) return;  // the excitation follows the measurement
    if (i === 0) send({type: "tone", on: cb.checked});
    else if (isXtone(i)) send({type: "tone", index: xk(i), on: cb.checked});
    else send({type: "source", slot: i - 1, on: cb.checked});
    note = "";
}

// A crossing's box routes a block to an output or takes it off. A block keeps at least one output: to silence it, its
// On box switches it off.
function route(i, j, cb) {
    if (!state) return;
    const next = maskOf(record(i)) ^ (1 << j);
    if (next === 0) {
        cb.checked = true;
        note = `${rowName(i)} keeps at least one output; its On box switches it off.`;
        $("diag-state").textContent = note;
        return;
    }
    note = "";
    if (i === 0) send({type: "tone", channels: next});
    else if (isXtone(i)) send({type: "tone", index: xk(i), channels: next});
    else if (i === FRA_ROW) send({type: "fra_outputs", mask: next});
    else send({type: "source", slot: i - 1, channels: next});
}

function showDiagram(m) {
    const C = m.output ? m.output.channels : 0;
    if (C !== built) buildDiagram(C);
    // The outputs the excitation shares with signals that play, and who plays there (the gateway's fra_out.shared).
    const shared = (m.fra_out && m.fra_out.shared) || {};
    const sharing = new Map();  // signal name -> the shared outputs
    for (const [out, names] of Object.entries(shared))
        for (const n of names) sharing.set(n, (sharing.get(n) || []).concat(out));
    for (let i = 0; i <= LAST_ROW; i++) {
        const r = rows[i], rc = record(i), on = plays(i);
        r.on.checked = on;
        r.lab.classList.toggle("accent-text", on);
        let t = i === 0 ? toneSummary(rc) : i <= SOURCES ? sourceSummary(rc) : i === FRA_ROW ? fraSummary(m) :
            xtoneSummary(rc);
        let warn = false;
        if (i === FRA_ROW && Object.keys(shared).length) {
            t += ` · shared with ${Object.entries(shared).map(([o, n]) => `${n.join(", ")} on output ${o}`).join("; ")}`;
            warn = true;
        } else if (sharing.has(sharedName(i))) {
            t += ` · shares output ${sharing.get(sharedName(i)).join(", ")} with the FRA excitation`;
            warn = true;
        }
        r.text.textContent = t;
        r.text.title = t;
        r.text.className = "small block-text" + (warn ? " status-warning" : "");
        const mask = maskOf(rc);
        r.junctions.forEach((cb, j) => { cb.checked = (mask >> j & 1) === 1; });
    }
    if (m.output) {
        const o = m.output, clipped = o.counters.clipped_samples;
        sumLines[0].innerHTML = `Clipped samples: ${fnum(clipped, 9, 0, false)}`;
        sumLines[0].className = "small block-text" + (clipped > 0 ? " status-warning" : "");
        sumLines[1].textContent = "Limit: set when the engine starts";
        outLines[0].textContent = o.device;
        outLines[0].title = o.device;
        outLines[1].textContent = `${o.rate} Hz, ${o.channels} channels, ${o.format}, ${o.share_mode}, ` +
                                  `buffer ${o.buffer_frames} frames, ${o.state}`;
    } else {
        sumLines[0].textContent = "No output stream";
        sumLines[0].className = "small block-text";
        sumLines[1].textContent = "";
        outLines[0].textContent = "The engine has no output stream";
        outLines[1].textContent = "";
    }
    drawWires();
    const playing = [];
    for (let i = 0; i <= LAST_ROW; i++) if (plays(i)) playing.push(rowName(i));
    // the engine's replies that say something: a refusal in the error colour, a warning in the caution colour; plain
    // confirmations ("tone set", "source off", ...) are left out (usability review 2.6)
    const replies = [["Tone generator", m.tone.message], ...m.sources.map((s, k) => [`Source ${k + 1}`, s.message]),
                     ...(m.tones || []).map((t, k) => [`Tone ${k + 2}`, t.message])]
        .map(([who, text]) => [who, text, replyKind(text)]).filter(([, , kind]) => kind);
    const line = $("diag-state");
    line.textContent = (note ? note + " " : "") + (playing.length ? `Playing: ${playing.join(", ")}.` : "Nothing plays.");
    if (Object.keys(shared).length) {  // the measurement's outputs carry other signals: its response contains them
        const sp = document.createElement("span");
        sp.className = "status-warning";
        sp.textContent = " Other sources are active on the FRA's driven output " +
            Object.entries(shared).map(([o, n]) => `${o} (${n.join(", ")})`).join(", ") +
            ": the response contains them.";
        line.append(sp);
    }
    for (const [who, text, kind] of replies) {
        const sp = document.createElement("span");
        sp.className = kind === "error" ? "status-error" : "status-warning";
        sp.textContent = ` ${who}: ${text}.`;
        line.append(sp);
    }
    if (m.output) {
        $("out-sum").textContent = `Output stream: ${m.output.device}, ${m.output.state}`;
        $("out-counters-msg").textContent = m.counters_message || "";
        const c = m.output.counters;
        // the readouts through showIn (plot.js): a selection in them stays while values arrive (usability review 7)
        showIn($("out-table"), Object.keys(c).map(k =>
            `<tr><td>${k.replace(/_/g, " ")}</td><td class="num">${c[k]}</td></tr>`).join("") +
            `<tr><td>measured rate (Hz)</td><td class="num">${m.output.measured_rate_hz.toFixed(2)}</td></tr>`);
    } else {
        $("out-sum").textContent = "Output stream: none";
        $("out-table").innerHTML = "";
    }
}

// ---- the dialogs ---------------------------------------------------------------------------------------------------

const SUB_FIELD = {wave: "d-shape", sweep: "d-sweep", white: "d-dist", periodic: "d-colour", multitone: "d-phases"};

// The open dialogs follow the gateway at every state message (usability review 3.4): a field keeps the user's value
// while it has focus, and after typing until its change is sent ("edited"), so that an edit here never sends back
// values another page has changed since. Opening a dialog drops the edits of the one before.
function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}

const DIALOG_FIELDS = ["d-kind", "d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-level",
                       "d-value", "d-duty", "d-phase", "d-length", "d-fade", "d-repeat", "d-period", "d-order", "d-seed",
                       "d-ramp", "d-bperiod", "d-bon", "d-tones", "t-freq", "t-level", "t-phase"];

function sentDialog() {
    for (const id of DIALOG_FIELDS) if ($(id)) delete $(id).dataset.edited;
}

function loadSource(k, fresh) {
    const s = state.sources[k];
    if (fresh) sentDialog();
    const kindBefore = $("d-kind").value;
    follow("d-kind", s.kind);
    if (SUB_FIELD[s.kind]) follow(SUB_FIELD[s.kind], String(s.sub));
    follow("d-freq", s.freq); follow("d-freq2", s.freq2); follow("d-level", s.level_db);
    follow("d-value", s.value); follow("d-duty", +(s.duty * 100).toFixed(6)); follow("d-phase", s.phase_deg);
    follow("d-length", s.length); follow("d-fade", s.fade_ms); follow("d-repeat", s.repeat);
    follow("d-period", String(s.period)); follow("d-order", s.order); follow("d-seed", s.seed);
    follow("d-ramp", s.ramp_ms); follow("d-bperiod", s.burst_period); follow("d-bon", s.burst_on);
    follow("d-tones", s.tones.map(t => t[0]).join(" "));
    if (fresh || $("d-kind").value !== kindBefore) kindFields();
}

// The source's fields for its kind, and its level labelled peak or rms as the kind takes it (usability review 6.3).
function kindFields() {
    showFields("kind", $("d-kind").value);
    const lab = document.querySelector ? document.querySelector('label[for="d-level"]') : null;
    if (lab) lab.textContent = sourceLevelLabel($("d-kind").value);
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
const DIALOG_NUM = ["d-freq", "d-freq2", "d-level", "d-value", "d-duty", "d-phase", "d-length", "d-fade", "d-repeat",
                    "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon"];
function dialogOk() {
    if (!fieldNote("d-msg", badFields(DIALOG_NUM))) return false;
    const n = $("d-tones").value.split(/[\s,;]+/).filter(x => x).length;
    if ($("d-kind").value === "multitone" && n > 4) {
        $("d-msg").textContent = `Only the first four of the ${n} tones are played.`;
        $("d-msg").className = "small status-warning";
    }
    return true;
}

function dialogMessage() {
    const kind = $("d-kind").value, sub = SUB_FIELD[kind];
    const level = num("d-level", -20);
    const tones = $("d-tones").value.split(/[\s,;]+/).map(parseFloat).filter(isFinite).slice(0, 4).map(f => [f, level]);
    return {type: "source", slot: editing, kind, sub: sub ? parseInt($(sub).value, 10) : 0,
            freq: num("d-freq", 1000), freq2: num("d-freq2", 10000), level_db: level, value: num("d-value", 0),
            duty: num("d-duty", 50) / 100, phase_deg: num("d-phase", 0), length: num("d-length", 1),
            fade_ms: num("d-fade", 10), repeat: num("d-repeat", 0), period: parseInt($("d-period").value, 10),
            order: parseInt($("d-order").value, 10) || 16, seed: parseInt($("d-seed").value, 10) || 1,
            ramp_ms: num("d-ramp", 10), tones, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0)};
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
    const toneRow = i === 0 || isXtone(i);
    const dlg = toneRow ? $("tone-dialog") : $("src-dialog"), other = toneRow ? $("src-dialog") : $("tone-dialog");
    if (other.open) other.close();
    if (toneRow) {
        if (toneIndex !== (i === 0 ? 0 : xk(i))) {
            for (const id of ["t-freq", "t-level", "t-phase"]) delete $(id).dataset.edited;
        }
        toneIndex = i === 0 ? 0 : xk(i);
        $("t-title").textContent = rowName(i);
        // only tone 1 locks to an FFT bin of the main page's spectrum
        for (const id of ["t-lock-bin", "t-lock-lab"]) $(id).hidden = toneIndex !== 0;
        sentDialog();
        followTone();
    } else {
        editing = i - 1;
        loadSource(editing, true);
        $("d-title").textContent = rowName(i);
    }
    if (!dlg.open) dlg.show();
    const panel = $("diagram-panel").getBoundingClientRect(), block = rows[i].block.getBoundingClientRect();
    const h = dlg.getBoundingClientRect().height;
    dlg.style.left = Math.round(panel.right + 12) + "px";
    dlg.style.top = Math.round(Math.max(8, Math.min(block.top, window.innerHeight - h - 8))) + "px";
    showDialogs();
}

// The dialogs' buttons and state lines follow the gateway; their fields are left as the user typed them.
const curTone = () => toneIndex === 0 ? state.tone : xtone(toneIndex);

function followTone() {
    const t = curTone();
    follow("t-freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);
    follow("t-level", t.dbfs);
    if (toneIndex === 0) follow("t-lock-bin", !!t.lock_fft_bin, "checked");
    follow("t-phase", t.phase_deg || 0);
}

// The tone dialog's message: tone 1 with its lock to an FFT bin, tones 2 to 4 by their number.
function toneMessage(extra) {
    const m = {type: "tone", freq_hz: num("t-freq", 1000), dbfs: num("t-level", -20), phase_deg: num("t-phase", 0)};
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
        $("d-start").textContent = on ? "Stop" : "Start";
        let t = on ? `Playing: ${sourceSummary(s)}` : "Off";
        if (s.kind === "multitone" && s.info) t += `, crest factor ${s.info.toFixed(2)}`;
        if (s.kind === "sweep" && s.info) t += `, ${s.info.toFixed(3)} s`;
        if (s.message) t += ` (${s.message})`;
        $("d-state").textContent = t;
        $("d-bursts-sum").textContent = s.burst_period > 0 ? `Bursts: ${s.burst_on} s on every ${s.burst_period} s` :
            "Bursts: off";
    }
    const t = curTone();
    if (toneIndex === 0) $("t-lock-bin").checked = !!t.lock_fft_bin;
    $("t-start").textContent = t.on ? "Stop" : "Start";
    $("t-state").textContent = (t.on ? `Playing: ${toneIndex === 0 ? toneSummary(t) : xtoneSummary(t)}` :
        (t.lock_fft_bin && t.fft_bin != null ? `Off (bin ${t.fft_bin}: ${Number(t.freq_hz).toFixed(3)} Hz)` : "Off")) +
        (t.message ? ` (${t.message})` : "");
}

// ---- the preview ---------------------------------------------------------------------------------------------------

function setTriggerOptions(C) {
    const sel = $("pv-trig");
    if (sel.options.length === C + 1) return;
    const keep = sel.value;
    sel.innerHTML = "";
    sel.add(new Option("Free running", "free"));
    for (let j = 0; j < C; j++) sel.add(new Option(`Output ${j + 1}, rising edge`, `auto:${j}`));
    sel.value = keep;
    if (sel.value !== keep) sel.value = C > 0 ? "auto:0" : "free";
}

function previewFields() {
    const trig = $("pv-trig").value, span = parseFloat($("pv-span").value);
    showFields("pvtrig", trig === "free" ? "" : "auto");
    const avg = parseInt($("pv-avg").value, 10);
    $("pv-sum").textContent = `Preview: ${span >= 1 ? span + " s" : span * 1000 + " ms"}, ` +
        (trig === "free" ? "free running" : `trigger on output ${parseInt(trig.split(":")[1], 10) + 1} at ` +
         `${cell(num("pv-level", 0), 2)} FS`) + `; FFT ${$("pv-nfft").value}, ${WINDOW_NAMES[$("pv-window").value]}, ` +
        (avg > 0 ? `exponential average of ${avg}` : "no average");
}

function sendPreview() {
    const trig = $("pv-trig").value;
    send({type: "preview", span: parseFloat($("pv-span").value), trigger: trig === "free" ? "free" : "auto",
          channel: trig === "free" ? 0 : parseInt(trig.split(":")[1], 10), level: num("pv-level", 0),
          nfft: parseInt($("pv-nfft").value, 10), window: $("pv-window").value, average: parseInt($("pv-avg").value, 10),
          pixels: Math.max(100, Math.round(timePlot.pw * timePlot.dpr))});
}

function outputRate() {
    return state && state.output ? state.output.rate : 48000;
}

// The automatic range in nice steps, kept while the trace still fits it (niceRange in plot.js).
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

function previewAutoRange(frame) {
    if (!frame || !frame.data || frame.data.length === 0) return previewAuto || {ymin: -1, ymax: 1};
    let lo = Infinity, hi = -Infinity;
    const d = frame.data;
    for (let i = 0; i < d.length; i++) {
        const v = d[i];
        if (v < lo) lo = v;
        if (v > hi) hi = v;
    }
    if (!isFinite(lo) || !isFinite(hi)) return previewAuto || {ymin: -1, ymax: 1};
    if (hi - lo < 1e-6 && Math.abs(lo) < 1e-6) return {ymin: -1, ymax: 1};  // silence: full scale
    return niceRange(lo, hi, 8, previewAuto);  // 8 grid steps, as drawTime draws them
}

function drawTime() {
    const P = timePlot, c = P.ctx;
    refreshTimeX(); refreshTimeY();  // the heading stays in step with Preview settings
    if (!P.visible) return;
    P.begin();
    const {ymin, ymax} = previewYBounds(timeFrame);
    const span = parseFloat($("pv-span").value);
    const x0 = timeFrame ? timeFrame.x0 : -0.1 * span;
    const xs = span >= 0.5 ? 1 : 1e3, xUnit = span >= 0.5 ? "s" : "ms";
    const X = t => (t - x0) / span * P.pw;
    const Y = v => (ymax - v) / (ymax - ymin) * P.ph;
    for (let i = 0; i <= 10; i++) {
        const t = x0 + i * span / 10;
        P.gridX(X(t), i % 2 === 0 ? fmt(t * xs, span * xs / 10) : null);
    }
    const ystep = (ymax - ymin) / 8;
    for (let i = 0; i <= 8; i++) {
        const v = ymin + i * ystep;
        P.gridY(Y(v), i % 2 === 0 ? fmt(v, ystep) : null);
    }
    P.clip();
    if ($("pv-trig").value !== "free") {  // the trigger's time and level
        c.strokeStyle = cssVar("--marker");
        c.lineWidth = 1;
        const tx = Math.round(P.m.l + X(0)) + 0.5, ty = Math.round(P.m.t + Y(num("pv-level", 0))) + 0.5;
        c.beginPath(); c.moveTo(tx, P.m.t); c.lineTo(tx, P.m.t + P.ph); c.stroke();
        c.beginPath(); c.moveTo(P.m.l, ty); c.lineTo(P.m.l + P.pw, ty); c.stroke();
    }
    if (timeFrame) {
        const f = timeFrame;
        for (let ch = 0; ch < f.channels; ch++) {
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            scopePath(P, X, Y, f, f.data.subarray(ch * f.points, (ch + 1) * f.points));
            c.stroke();
        }
    }
    P.unclip();
    if (!timeFrame) P.message(state && !state.output ? "no output stream" : "no data");
    if (staleSince && timeFrame) P.stale(staleText());
    P.frame(xUnit, "FS");
}

function drawFreq() {
    const P = freqPlot, c = P.ctx;
    if (!P.visible) return;
    P.begin();
    const rate = specFrame ? 2 * specFrame.dx * (specFrame.points - 1) : outputRate();
    const ax = freqAxisOf($("pv-xaxis").value === "log", rate, specFrame ? specFrame.dx : rate / 8192);
    const top = 0, bottom = parseFloat($("pv-bottom").value);
    const X = f => ax.frac(f) * P.pw;
    const Y = v => (top - v) / (top - bottom) * P.ph;
    for (const t of ax.ticks) P.gridX(X(t.f), t.label);
    const dy = (top - bottom) > 100 ? 20 : 10;
    for (let v = top; v >= bottom; v -= dy) P.gridY(Y(v), fmt(v, dy));
    P.clip();
    if (specFrame) {
        const f = specFrame;
        for (let ch = 0; ch < f.channels; ch++) {
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            spectrumPath(P, ax, X, Y, f, f.data.subarray(ch * f.points, (ch + 1) * f.points), false);
            c.stroke();
        }
    }
    P.unclip();
    if (!specFrame) P.message(state && !state.output ? "no output stream" : "no data");
    if (staleSince && specFrame) P.stale(staleText());
    P.frame("Hz", "dBFS");
}

function requestDraw() {
    if (drawPending) return;
    drawPending = true;
    requestAnimationFrame(() => { drawPending = false; drawTime(); drawFreq(); });
}

// The measurements of the preview, one column per output.
function showOutReadout(m) {
    const ch = m.channels || [];
    const head = "<tr><th></th>" + ch.map((_, c) =>
        `<th class="num" style="color: var(${TRACES[c % TRACES.length]})">Out ${c + 1}</th>`).join("") + "</tr>";
    const row = (name, f) => `<tr><td>${name}</td>` + ch.map(x => `<td class="num">${f(x)}</td>`).join("") + "</tr>";
    showIn($("pv-table"), ch.length ? head +
        row("RMS (dBFS)", x => cell(x.rms_dbfs, 2)) + row("Peak (FS)", x => cell(x.peak, 4)) +
        row("Crest factor", x => cell(x.crest, 3)) + row("DC (FS)", x => cell(x.mean, 5)) +
        row("Frequency (Hz)", x => cell(x.freq_hz, 2)) + row("Largest tone (Hz)", x => cell(x.tone_hz, 2)) +
        row("Largest tone (dBFS)", x => cell(x.tone_dbfs, 2)) : "");
    showIn($("pv-meas-note"), ch.length ? `Measured over the newest ${fnum(m.seconds, 2, 2, false)} s of output.` : "");
    $("pv-meas-about-i").hidden = !ch.length;  // what the largest tone is: in the information bubble
    let ti = $("pv-trig").value === "free" ? "free running" : (m.triggered ? "triggered" : "waiting for a trigger");
    if (m.missed_frames) ti += `, ${fnum(m.missed_frames, 6, 0, false)} frames missed by the gateway`;
    showIn($("pt-info"), ti);
    if (m.bin_hz) showIn($("pf-info"), `bin width ${m.bin_hz.toFixed(3)} Hz, ${fnum(m.segments, 6, 0, false)} FFT ` +
        "frames averaged");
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

function showState(m) {
    state = m;
    const st = $("status");
    st.textContent = m.status;
    st.className = "status-" + m.level;
    showDiagram(m);
    setTriggerOptions(m.output ? m.output.channels : 0);
    if (!synced) {
        const p = m.preview;
        $("pv-span").value = String(p.span);
        $("pv-trig").value = p.trigger === "free" ? "free" : `auto:${p.channel}`;
        if ($("pv-trig").value === "") $("pv-trig").value = "free";
        $("pv-level").value = p.level;
        $("pv-nfft").value = String(p.nfft);
        $("pv-window").value = p.window;
        $("pv-avg").value = String(p.average);
        previewFields();
        synced = true;
        sendPreview();  // this page's plot width
    }
    showDialogs();
    requestDraw();
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    ws.binaryType = "arraybuffer";
    ws.onopen = () => {
        synced = false;
        send({type: "views", scope: false, spectrum: false, spectrogram: false, out_scope: true, out_spectrum: true});
    };
    ws.onmessage = ev => {
        if (typeof ev.data === "string") {
            const m = JSON.parse(ev.data);
            if (m.type === "state") showState(m);
            else if (m.type === "out_readout") showOutReadout(m);
        } else {
            const f = parseFrame(ev.data);
            if (f.kind === KIND_OUT_SCOPE) {
                timeFrame = f;
                lastPreviewAt = Date.now();
                if (staleSince) checkStale();
            }
            else if (f.kind === KIND_OUT_SPECTRUM) specFrame = f;
            else return;
            requestDraw();
        }
    };
    ws.onclose = () => {
        const st = $("status");
        st.textContent = "the gateway is not reachable; retrying";
        st.className = "status-error";
        setTimeout(connect, 1000);
    };
}

// ---- controls ------------------------------------------------------------------------------------------------------

$("out-counters-reset").addEventListener("click", () => send({type: "counters", action: "reset", streams: "output"}));
$("d-kind").addEventListener("change", () => { kindFields(); send(dialogMessage()); });
// A changed setting goes to the gateway at once: a source that plays changes (with a cross-fade); one that does not
// keeps it for its next start, and the diagram shows it.
["d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-tones", "d-level", "d-value", "d-duty",
 "d-phase", "d-length", "d-fade", "d-repeat", "d-period", "d-order", "d-seed", "d-ramp"].forEach(id =>
    $(id).addEventListener("change", () => { if (dialogOk()) { send(dialogMessage()); sentDialog(); } }));
for (const id of DIALOG_FIELDS) if ($(id)) $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; });
$("d-start").addEventListener("click", () => {
    const s = state.sources[editing];
    if (s.on || s.playing) send({type: "source", slot: editing, on: false});
    else if (dialogOk()) send(Object.assign(dialogMessage(), {on: true}));
});
$("d-burst").addEventListener("click", () => { if (dialogOk()) send(Object.assign(dialogMessage(), {burst: true})); });
$("d-close").addEventListener("click", () => $("src-dialog").close());
// A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts the open one, also when the
// focus has gone back to the diagram or the preview (usability review 9). An Escape that closes a dropdown list or
// that a field used first does not.
document.addEventListener("keydown", e => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    for (const id of ["src-dialog", "tone-dialog"]) if ($(id).open) $(id).close();
});
$("src-dialog").addEventListener("close", () => { editing = null; });
["t-freq", "t-level", "t-lock-bin", "t-phase"].forEach(id => $(id).addEventListener("change", () => send(toneMessage())));
$("t-start").addEventListener("click", () => send(toneMessage({on: !curTone().on})));
$("t-close").addEventListener("click", () => $("tone-dialog").close());
["pv-span", "pv-trig", "pv-level", "pv-nfft", "pv-window", "pv-avg"].forEach(id => $(id).addEventListener("change", () => {
    previewFields();
    timeFrame = null;
    sendPreview();
    requestDraw();
}));
["pv-nfft", "pv-window", "pv-avg"].forEach(id => $(id).addEventListener("change", () => { specFrame = null; }));
$("pv-vrange").addEventListener("change", requestDraw);
// The time preview's scale controls in its heading (interfaces.md, Section 9.2): they step Preview settings' Time span
// and Vertical range lists through their 1-2-5 values, and those lists' own handlers send the span and redraw.
const PV_SPAN_VALUES = listValues($("pv-span")), PV_VRANGE_VALUES = listValues($("pv-vrange"));
refreshTimeX = scaleControl("pv-x", {values: () => PV_SPAN_VALUES, get: () => parseFloat($("pv-span").value),
    set: v => setField($("pv-span"), v), text: v => listText($("pv-span"), v)});
refreshTimeY = scaleControl("pv-y", {values: () => PV_VRANGE_VALUES,
    get: () => $("pv-vrange").value === "auto" ? "auto" : parseFloat($("pv-vrange").value),
    set: v => setField($("pv-vrange"), v), text: v => v === "auto" ? "Auto" : listText($("pv-vrange"), v),
    auto: () => previewAuto ? Math.max(Math.abs(previewAuto.ymin), Math.abs(previewAuto.ymax)) : null});
["pv-xaxis", "pv-bottom"].forEach(id => $(id).addEventListener("change", requestDraw));
// Folded boxes keep their open state for the page's session (Section 9.1, item 4).
if (typeof sessionStorage !== "undefined") {
    document.querySelectorAll("details[id]").forEach(d => {
        const k = "gen-open:" + d.id;
        if (sessionStorage.getItem(k) !== null) d.open = sessionStorage.getItem(k) === "1";
        d.addEventListener("toggle", () => sessionStorage.setItem(k, d.open ? "1" : "0"));
    });
}

kindFields();
previewFields();
buildDiagram(0);
connect();
