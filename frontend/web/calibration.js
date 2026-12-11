"use strict";
// The Calibration page (notes/framework/interfaces.md, Section 22.5): the calibration file, the streams' volume
// settings, the factors of the outputs and inputs, the sound-pressure offsets, the response curves and the
// compensation. Every action is a message {type: "calibration", action, ...} to the gateway; the state's `calibration`
// field, with each panel's reply in `calibration.messages`, and the message `calibration_view` come back.

const $ = id => document.getElementById("cal-" + id);
let socket, state = null, view = null;
let builtIn = -1, builtOut = -1;
const plot = new Plot($("plot"), 18, () => drawPlot(), {boxedAxes: true});

// The panels that send requests, each with its own reply line under it (interfaces.md, Sections 8.3 and 22.4;
// ui_audit.md, CAL-7), and the panel of each action, as the gateway files its reply (calibration.cpp, panel_of). The
// sound pressure's controls share the Inputs panel's table, and its reply has the second line under that panel.
const PANELS = ["file", "outputs", "inputs", "spl", "curves", "compensation"];
const PANEL_OF = {
    tone: "outputs", set_output: "outputs", read: "inputs", set_input: "inputs", set_spl: "spl",
    set_sensitivity: "spl", curve_from_fra: "curves", curve_csv: "curves", curve_settings: "curves",
    compensation: "compensation", file: "file", import_csv: "file",
};
// One reserved line under a panel of the wide column, two under one of the side column (style.css, .msg-line and
// .msg-line-2): cut with an ellipsis, the full text as title.
const LINE_CLASS = {file: "msg-line-2", compensation: "msg-line-2"};
// Per panel, a refusal the page gives itself (a field it does not send, a request it could not send), shown in place
// of the gateway's reply until that panel sends its next request.
const pageNotes = {};

// True when the request went to the gateway.
function send(m) {
    const panel = PANEL_OF[m.action];
    if (socket?.readyState !== WebSocket.OPEN) {
        refuseHere(panel, "the gateway is not reachable; the last change was not sent");
        return false;
    }
    delete pageNotes[panel];
    socket.send(JSON.stringify({type: "calibration", ...m}));
    return true;
}

function refuseHere(panel, text) {
    pageNotes[panel] = "refused here: " + text;
    showMessages();
}

// Each panel's reply line: the page's own refusal there, or the gateway's reply to this page's own request, or one the
// gateway made on its own (replies.js; CAL-20), when the gateway's level makes it a refusal ("error", in the error
// colour) or a reply taken with a reservation ("warning", in the caution colour: a tone held at the level limit, an
// input that clipped, a curve file's sensitivity line; CAL-8). A plain confirmation ("ok") is not shown. The page reads
// the level, not the words. A line with nothing to say stays empty and keeps its room.
function showMessages() {
    const msgs = state?.calibration?.messages;
    for (const p of PANELS) {
        const r = msgs?.[p];
        const theirs = r?.text && (r.level === "error" || r.level === "warning") &&
            ScmReplies.mine(state, `calibration.messages.${p}.text`) ? r : null;
        const note = pageNotes[p];
        const text = note || theirs?.text || "";
        const level = note ? "error" : theirs?.level;
        const el = $(p + "-msg");
        put(el, text);
        el.className = "small " + (LINE_CLASS[p] || "msg-line") + (level ? " status-" + level : "");
    }
}

// The fields that the gateway also stores (the file's name, note, instruments and frequency, each curve's rule and
// boost limit, the tolerance) follow its state at every message, except one the user is in or has changed and not yet
// sent ("edited"; interfaces.md, Section 8.3): it keeps the user's value until the value is sent and a state message
// carries it, or until the user puts the gateway's value back. A sent value that the state does not carry within
// SENT_WAIT state messages (the gateway refused or changed it) gives way to the gateway's.
const SENT_WAIT = 3;

function markEdited(el) {
    el.dataset.edited = "1";
    delete el.dataset.sent;
    delete el.dataset.wait;
}

function markSent(el, value = el.value) {
    delete el.dataset.edited;
    el.dataset.sent = value === null || value === undefined ? "" : String(value);
    el.dataset.wait = String(SENT_WAIT);
}

// The user's edits dropped: the field follows the gateway again (a new or loaded file replaces them).
function forget(el) {
    delete el.dataset.edited;
    delete el.dataset.sent;
    delete el.dataset.wait;
}

function follow(el, value) {
    const v = value === null || value === undefined ? "" : String(value);
    if (el.dataset.sent !== undefined) {
        el.dataset.wait = String(Number(el.dataset.wait) - 1);
        if (v !== el.dataset.sent && Number(el.dataset.wait) > 0) return;  // not carried yet
        delete el.dataset.sent;
        delete el.dataset.wait;
    }
    if (el.dataset.edited) {
        if (document.activeElement === el || String(el.value) !== v) return;
        delete el.dataset.edited;  // the user put the gateway's value back
    }
    if (document.activeElement !== el && String(el.value) !== v) el.value = v;
}

// The last reading as a field of a factor's or an offset's request, only when it is this input's: the gateway refuses
// a request without it while its last reading is of another input ("read input n first").
function readingOf(c, key) {
    const r = state?.calibration?.reading;
    return r && r.input === c && Number.isFinite(r[key]) ? {[key]: r[key]} : {};
}

// A number field's value, or null when it is empty, not a number or outside the field's min and max.
function fieldValue(el) {
    const v = String(el.value).trim() === "" ? NaN : Number(el.value);
    if (!Number.isFinite(v)) return null;
    if (el.min !== undefined && el.min !== "" && v < Number(el.min)) return null;
    if (el.max !== undefined && el.max !== "" && v > Number(el.max)) return null;
    return v;
}

const num = v => (v === "" || v === null || v === undefined ? null : Number(v));
// A missing value is "-" (interfaces.md, Section 9; ui_audit.md, CAL-13).
const fk = k => (k == null ? "-" : k.toPrecision(6) + " V/FS");
const fdb = (v, d = 2) => (v == null ? "-" : (v >= 0 ? "+" : "") + v.toFixed(d) + " dB");
// A frequency as the pages write a range, "20 Hz to 20 kHz".
const fhz = f => (f >= 1000 ? +(f / 1000).toPrecision(3) + " kHz" : +f.toPrecision(3) + " Hz");
// The kinds of curve by name, not by the gateway's keys (ui_audit.md, CAL-13).
const CURVE_KINDS = {mic: "Microphone file", csv: "CSV file", loopback: "FRA loopback"};
const curveKind = s => CURVE_KINDS[s] || s;

// Values written only where their text changed, so that one selected to be copied (a factor, a reading) stays
// selected through the state messages (usability review 7; ui_audit.md, CAL-22). setText is plot.js's.
function put(el, text, title = text) {
    setText(el, text);
    if (el.title !== title) el.title = title;
}

// A microphone's correction file, as the gateway reads one (calibration_calc.cpp, cal_read_curve): a line that is not
// a row of numbers and gives "Sens Factor" or "Sensitivity" in dB. The kind only labels the curve; the gateway reads
// such a line in any file.
function micFile(name, text) {
    if (/\.cal$/i.test(name)) return true;
    return String(text).split(/\r?\n/).some(line => !/^\s*[-+]?(\d|\.\d)/.test(line) &&
        /(sens\s*factor|sensitivity)\s*[:=]?\s*[-+]?\d+([.,]\d+)?\s*db/i.test(line));
}

function cell(tr, child) {
    const td = document.createElement("td");
    if (child !== undefined) td.append(child);
    tr.append(td);
    return td;
}

function input(type, attrs) {
    const el = document.createElement("input");
    el.type = type;
    Object.assign(el, attrs);
    return el;
}

function button(text, onclick, title) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    if (title) b.title = title;
    b.addEventListener("click", onclick);
    return b;
}

function span(id, cls = "") {
    const s = document.createElement("span");
    s.id = id;
    s.className = "small value" + (cls ? " " + cls : "");
    return s;
}

function fcal() {
    return Number($("fcal").value) || 1000;
}

// The rows are built once per channel count, so that typed values survive the state messages.
function buildOutputs(n) {
    const body = $("outputs");
    body.replaceChildren();
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        const lvl = input("number", {min: -60, max: 0, step: "any", value: -10, id: `cal-out-lvl-${c}`});
        cell(tr, lvl);
        const td = cell(tr);
        td.append(button("Tone on", () => {
            const dbfs = fieldValue(lvl);
            if (dbfs === null) {
                refuseHere("outputs", `enter output ${c + 1}'s tone level, -60 to 0 dBFS peak`);
                return;
            }
            send({action: "tone", output: c, on: true, freq_hz: fcal(), dbfs});
        }), " ", button("Off", () => send({action: "tone", output: c, on: false})));
        const v = input("number", {min: 0, step: "any", id: `cal-out-v-${c}`});
        cell(tr, v);
        // No level is sent: the gateway takes the peak the tone plays at on this output as the engine applied it (a
        // tone held at the level limit plays below the level typed), and refuses while the tone does not play there.
        cell(tr, button("Set K", () => send({action: "set_output", output: c, v_dmm: num(v.value)})));
        cell(tr, span(`cal-out-k-${c}`, "cal-cell-k"));
        body.append(tr);
    }
}

function buildInputs(n) {
    const body = $("inputs");
    body.replaceChildren();
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        cell(tr, button("Read", () => send({action: "read", input: c, freq_hz: fcal(), seconds: 1}),
                        "Measures the tone at the calibration frequency on this input"));
        cell(tr, span(`cal-in-read-${c}`, "cal-cell-read"));
        const v = input("number", {min: 0, step: "any", id: `cal-in-v-${c}`});
        cell(tr, v);
        cell(tr, button("Set K", () => send({action: "set_input", input: c, v_dmm: num(v.value),
                                             ...readingOf(c, "x_rms_fs")})));
        cell(tr, span(`cal-in-k-${c}`, "cal-cell-k"));
        const lc = input("number", {min: 40, max: 140, step: "any", value: 94, id: `cal-in-lcal-${c}`});
        cell(tr, lc);
        cell(tr, button("Set", () => send({action: "set_spl", input: c, l_cal_db: num(lc.value),
                                           ...readingOf(c, "level_dbfs")}),
                        "Uses this input's last reading, taken with the microphone in the calibrator"));
        const s = input("number", {min: 0, step: "any", id: `cal-in-s-${c}`});
        cell(tr, s);
        // an empty field is sent as null, so that the gateway asks for the sensitivity rather than refusing a 0
        cell(tr, button("Set", () => {
            const mv = num(s.value);
            send({action: "set_sensitivity", input: c, s_v_per_pa: mv === null ? null : mv / 1000});
        }, "Needs the input's factor K"));
        cell(tr, span(`cal-in-spl-${c}`, "cal-cell-spl"));
        body.append(tr);
    }
    const curves = $("curves");
    curves.replaceChildren();
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        cell(tr, span(`cal-curve-${c}`, "cal-cell-curve"));
        cell(tr, button("From FRA", () => send({action: "curve_from_fra", input: c}),
                        "The latest single-channel FRA result, measured through a loopback cable"));
        const file = input("file", {accept: ".csv,.txt,.cal,.frd"});
        file.addEventListener("change", async () => {
            const f = file.files[0];
            if (!f) return;
            const text = await f.text();
            send({action: "curve_csv", input: c, source: micFile(f.name, text) ? "mic" : "csv", file: f.name, text});
            file.value = "";
        });
        cell(tr, file);
        const rule = document.createElement("select");
        rule.id = `cal-rule-${c}`;
        rule.append(new Option("Taper to 0 dB", "taper"), new Option("Hold the edge value", "hold"));
        rule.addEventListener("change", () => markEdited(rule));
        cell(tr, rule);
        const lim = input("number", {min: 0, max: 30, step: "any", id: `cal-limit-${c}`, placeholder: "none"});
        lim.addEventListener("input", () => markEdited(lim));
        cell(tr, lim);
        cell(tr, button("Apply", () => {
            const limit = lim.value === "" ? null : Number(lim.value);
            if (!send({action: "curve_settings", input: c, range_rule: rule.value, boost_limit_db: limit})) return;
            markSent(rule);
            markSent(lim, limit);
        }));
        cell(tr, button("Remove", () => {
            if (!send({action: "curve_settings", input: c, clear: true})) return;
            forget(rule);
            forget(lim);
        }));
        curves.append(tr);
    }
}

function render() {
    const m = state;
    globalThis.ScmHeader?.connection(socket, m);  // the header's status line: the gateway's warnings and errors only
    if (!m) return;
    const cal = m.calibration;
    const nOut = m.output?.channels ?? 0, nIn = m.input?.channels ?? 0;
    if (nOut !== builtOut) { buildOutputs(nOut); builtOut = nOut; }
    if (nIn !== builtIn) { buildInputs(nIn); builtIn = nIn; }
    if (!cal) return;
    for (const id of ["name", "note", "instruments"]) follow($(id), cal[id] || "");
    follow($("fcal"), cal.f_cal_hz);
    // The list is made again only when it changes, so that a list the user has open is not closed under them.
    const files = $("files"), keep = files.value;
    if (files.dataset.names !== cal.files.join("\n")) {
        files.dataset.names = cal.files.join("\n");
        files.replaceChildren(...cal.files.map(n => new Option(n, n)));
        if (cal.files.includes(keep)) files.value = keep;
        else if (cal.files.includes(cal.name)) files.value = cal.name;
    }
    for (let c = 0; c < nOut; c++) {
        const e = cal.outputs.find(x => x.channel === c);
        const k = e?.k_v_per_fs;
        put(document.getElementById(`cal-out-k-${c}`),
            k == null ? "-" : fk(k) + ", full scale " + fdb(20 * Math.log10(k / Math.SQRT2)) + "V");
    }
    for (let c = 0; c < nIn; c++) {
        const e = cal.inputs.find(x => x.channel === c);
        const k = e?.k_v_per_fs;
        put(document.getElementById(`cal-in-k-${c}`),
            k == null ? "-" : fk(k) + ", full scale " + fdb(20 * Math.log10(k / Math.SQRT2)) + "V");
        const r = cal.reading?.input === c ? cal.reading : null;
        const readEl = document.getElementById(`cal-in-read-${c}`);
        put(readEl, r ?
            `${r.level_dbfs.toFixed(3)} dBFS, ${r.x_rms_fs.toPrecision(6)} FS rms` + (r.clipped ? ", clipped" : "") : "-");
        // a reading of an input that clipped in the caution colour, as its reply (ui_audit.md, CAL-8)
        readEl.className = "small value cal-cell-read" + (r?.clipped ? " status-warning" : "");
        put(document.getElementById(`cal-in-spl-${c}`), e?.fs_spl_db == null ? "-" : e.fs_spl_db.toFixed(2) + " dB SPL");
        const cv = e?.curve;
        // Short in the table; the whole description in the cell's tooltip.
        put(document.getElementById(`cal-curve-${c}`), !cv ? "none" :
            `${curveKind(cv.source)}, ${fhz(cv.f_lo)} to ${fhz(cv.f_hi)}` +
            (cv.biquads ? `, ${cv.biquads} biquads, ±${cv.max_error_db.toFixed(3)} dB` : ""),
            !cv ? "" : `${curveKind(cv.source)}${cv.file ? " (" + cv.file + ")" : ""}: ${cv.points} points from ` +
            `${Math.round(cv.f_lo)} Hz to ${Math.round(cv.f_hi)} Hz` + (cv.biquads ? `; its equaliser has ${cv.biquads} ` +
            `biquads, within ${cv.max_error_db.toFixed(3)} dB of the target over the curve's range` : ""));
        if (cv) {
            follow(document.getElementById(`cal-rule-${c}`), cv.range_rule || "taper");
            follow(document.getElementById(`cal-limit-${c}`), cv.boost_limit_db);
        }
    }
    const comp = cal.compensation;
    if (document.activeElement !== $("comp-on")) $("comp-on").checked = !!comp.on;
    follow($("comp-tol"), comp.tolerance_db);
    put($("comp-info"), comp.on ? (comp.loaded.length ? "Loaded on input " +
        comp.loaded.map(c => c + 1).join(", ") + "." : "On, but no input has a curve.") : "Off.");
    // Each open stream's volume (interfaces.md, Sections 22.1 and 27.4): "not readable" where the system gives no level
    // in dB (a card's mixer element without dB), "slider at 0" where the level is below -120 dB (PipeWire's control at
    // zero reads -360 dB); "No streams." only without a stream (ui_audit.md, CAL-23).
    const vol = [];
    for (const [kind, s] of [["Input", m.input], ["Output", m.output]]) {
        if (!s) continue;
        const v = s.volume;
        if (!v?.known || !Number.isFinite(v.db)) vol.push(`${kind}: not readable`);
        else vol.push(`${kind}: ${v.db < -120 ? "slider at 0" : (v.db >= 0 ? "+" : "") + v.db.toFixed(2) + " dB"}` +
                      (v.mute ? ", muted" : ""));
    }
    put($("volume"), (vol.length ? vol.join("; ") + "." : "No streams.") +
        (cal.volume_ok ? "" : " " + cal.volume_message + "."));
    $("volume").className = "small" + (cal.volume_ok ? "" : " status-warning");
    showMessages();
}

function drawPlot() {
    const p = plot;
    if (!p.visible) return;
    p.begin();
    const inputs = view?.inputs ?? [];
    if (!inputs.length) {
        p.frame("Hz", "dB");
        p.message("No curve yet");
        plotKeys([]);
        return;
    }
    const f = inputs[0].f;
    const lo = Math.log10(f[0]), hi = Math.log10(f.at(-1));
    const xpos = x => p.pw * (Math.log10(x) - lo) / (hi - lo);
    const vals = inputs.flatMap(i => [...i.target_db, ...(i.realised_db ?? [])]).filter(Number.isFinite);
    const bottom = Math.min(...vals, -1), top = Math.max(...vals, 1);
    const dy = niceStep(Math.max(2, top - bottom), 5);
    const domain = [Math.floor(bottom / dy) * dy, Math.ceil(top / dy) * dy];
    const ypos = v => p.ph * (domain[1] - v) / (domain[1] - domain[0]);
    for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
        for (const m of [1, 2, 5]) {
            const x = m * 10 ** d;
            if (x >= f[0] && x <= f.at(-1)) p.gridX(xpos(x), m === 1 ? (x >= 1000 ? x / 1000 + "k" : String(x)) : null);
        }
    for (let v = domain[0]; v <= domain[1] + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));
    p.clip();
    const c = p.ctx;
    for (const inp of inputs) {
        const color = cssVar(TRACES[inp.channel % TRACES.length]);
        for (const [trace, dash] of [[inp.target_db, [5, 4]], [inp.realised_db, []]]) {
            if (!trace) continue;
            c.strokeStyle = color;
            c.lineWidth = 1.5;
            c.setLineDash(dash);
            c.beginPath();
            trace.forEach((v, n) => (n ? c.lineTo : c.moveTo).call(c, p.m.l + xpos(f[n]), p.m.t + ypos(v)));
            c.stroke();
        }
    }
    c.setLineDash([]);
    p.unclip();
    p.frame("Hz", "dB");
    plotKeys(inputs.map(i => i.channel));
}

// The plot's key: each input's name in the colour of its traces, on one line beside the title, cut with an ellipsis
// where the heading is too narrow, the names in its title (usability review 6.4; ui_audit.md, CAL-10). Made again
// only when the inputs drawn change.
function plotKeys(channels) {
    const info = $("plot-info"), sig = channels.join(",");
    if (info.dataset.keys === sig) return;
    info.dataset.keys = sig;
    info.replaceChildren(...channels.flatMap((ch, n) => {
        const key = document.createElement("span");
        key.className = "trace-key-" + (ch % TRACES.length + 1);  // the colours TRACES of plot.js, as drawn
        key.textContent = "input " + (ch + 1);
        return n ? [" ", key] : [key];
    }));
    info.title = channels.map(ch => "input " + (ch + 1)).join(", ");
}

function connect() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(protocol + "//" + location.host + "/ws");
    socket.addEventListener("open", () => socket.send(JSON.stringify({
        type: "views", calibration: true, scope: false, spectrum: false, spectrogram: false,
    })));
    socket.addEventListener("message", event => {
        if (typeof event.data !== "string") return;
        const m = JSON.parse(event.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        else if (m.type === "state") {
            state = m;
            render();
        } else if (m.type === "calibration_view") {
            view = m;
            drawPlot();
        }
    });
    socket.addEventListener("close", () => {
        render();
        setTimeout(connect, 1000);
    });
}

const FILE_FIELDS = ["name", "note", "instruments"];
for (const id of [...FILE_FIELDS, "fcal", "comp-tol"]) $(id).addEventListener("input", () => markEdited($(id)));
$("new").addEventListener("click", () => {
    if (!send({action: "file", op: "new", f_cal_hz: fcal()})) return;
    FILE_FIELDS.forEach(id => forget($(id)));  // a new calibration's empty name, note and instruments replace them
    markSent($("fcal"), fcal());
});
$("save").addEventListener("click", () => {
    const m = {action: "file", op: "save", name: $("name").value.trim(), note: $("note").value,
               instruments: $("instruments").value, f_cal_hz: fcal()};
    if (!send(m)) return;
    for (const id of FILE_FIELDS) markSent($(id), m[id]);
    markSent($("fcal"), m.f_cal_hz);
});
$("load").addEventListener("click", () => {
    if (!$("files").value) return;
    if (!send({action: "file", op: "load", name: $("files").value})) return;
    [...FILE_FIELDS, "fcal"].forEach(id => forget($(id)));  // the loaded file's values replace them
});
$("delete").addEventListener("click", () => {
    const n = $("files").value;
    if (n && confirm(`Delete the calibration ${n}?`)) send({action: "file", op: "delete", name: n});
});
$("fcal").addEventListener("change", () => {
    if (!send({action: "file", op: "settings", f_cal_hz: fcal()})) return;
    markSent($("fcal"), fcal());
});
$("import-file").addEventListener("change", async () => {
    const f = $("import-file").files[0];
    if (!f) return;
    send({action: "import_csv", part: $("import-part").value, text: await f.text()});
    $("import-file").value = "";
});
$("comp-apply").addEventListener("click", () => {
    const tolerance = Number($("comp-tol").value);
    if (!send({action: "compensation", on: $("comp-on").checked, tolerance_db: tolerance})) return;
    markSent($("comp-tol"), tolerance);
});
$("comp-on").addEventListener("change", () => send({action: "compensation", on: $("comp-on").checked}));

drawPlot();
connect();
