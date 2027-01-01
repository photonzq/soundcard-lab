"use strict";
// The Calibration page (notes/framework/interfaces.md, Section 22.5): the calibration file, the streams' volume
// settings, the factors of the outputs and inputs, the sound-pressure offsets, the response curves and the
// compensation. Every action is a message {type: "calibration", action, ...} to the gateway; the state's `calibration`
// field, with each panel's reply in `calibration.messages`, and the message `calibration_view` come back.

const $ = id => document.getElementById("cal-" + id);
let socket, state = null, view = null;
let builtIn = -1, builtOut = -1;
// A curve shown before it applies (interfaces.md, Section 22.5): `pending` is the request sent, `preview` the gateway's
// calibration_preview with the source to apply ({from: "fra"} or {from: "file", source, file, text}).
let pending = null, preview = null;
const requestDraw = ScmDisplay.scheduler(["calibration"], drawPlot);
const plot = new Plot($("plot"), 18, () => requestDraw(), {boxedAxes: true});
const phasePlot = new Plot($("phase"), 18, () => requestDraw(), {boxedAxes: true});
// Zooming (interfaces.md, Section 9.8): the gain and the phase share one x view and one list of steps, and one set of
// buttons in their one heading.
const calZoom = new ZoomGroup();
zoomButtons("cal-plot", [plot, phasePlot].map(p => new Zoom(p, {group: calZoom, onChange: () => requestDraw()})));
// The plot's traces (Section 22.5): Show's choice, kept in the browser.
const SHOW_KEY = "scm-ui:calibration:show";
try {
    const kept = localStorage.getItem(SHOW_KEY);
    if (kept && [...$("show").options].some(o => o.value === kept)) $("show").value = kept;
} catch (e) { /* no storage: the default */ }
// A relative standard error in ppm as the gateway's reply gives it (calibration.cpp, ppm_text; plan Section
// 95.11): two significant digits, whole ppm from 99.5 up, and "less than 0.001" below 0.001 ppm.
function ppmText(u) {
    const p = u * 1e6;
    if (p < 0.001) return "less than 0.001";
    if (p >= 99.5) return p.toFixed(0);
    return String(Number(p.toPrecision(2)));
}
// The averages of a reading (plan Section 95), kept in the browser: they describe how a reading is taken, and the
// calibration file does not hold them.
const AVG_KEY = "scm-ui:calibration:averages";
const AVG_MAX = 10;  // calibration.cpp, kReadAveragesMax: the newest 10 s are always in the engine's ring
try {
    const kept = Number(localStorage.getItem(AVG_KEY));
    if (Number.isInteger(kept) && kept >= 1 && kept <= AVG_MAX) $("avg").value = String(kept);
} catch (e) { /* no storage: the default */ }

// The panels that send requests, each with its own reply line under it (interfaces.md, Sections 8.3 and 22.4;
// ui_audit.md, CAL-7), and the panel of each action, as the gateway files its reply (calibration.cpp, panel_of). The
// sound pressure's controls share the Inputs panel's table, and its reply has the second line under that panel.
const PANELS = ["file", "outputs", "inputs", "spl", "curves", "compensation"];
const PANEL_OF = {
    tone: "outputs", set_output: "outputs", read: "inputs", set_input: "inputs", set_spl: "spl",
    set_sensitivity: "spl", curve_from_fra: "curves", curve_csv: "curves", curve_settings: "curves", curve_preview: "curves",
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
    socket.send(JSON.stringify({type: "calibration", ...m}));
    if (panel in pageNotes) {  // the panel's own refusal goes with its next request
        delete pageNotes[panel];
        showMessages();
    }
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

// The page checks a field before it sends it (interfaces.md, Section 8.3; ui_audit.md, CAL-19): an empty field, one
// that is not a number or one outside its range is named on the line of the panel whose control was used, in the
// labels' words, and nothing is sent. Each returns the value, or null after refusing.
function checked(panel, el, ok, says) {
    const text = String(el.value).trim(), v = text === "" ? NaN : Number(text);
    if (Number.isFinite(v) && ok(v)) return v;
    refuseHere(panel, says);
    return null;
}
const above0 = v => v > 0;
const within = (lo, hi) => v => v >= lo && v <= hi;
// The calibration frequency, which the tone, the reading and the file's actions take: 20 to 20000 Hz.
function fcalChecked(panel) {
    return checked(panel, $("fcal"), within(20, 20000), "enter the calibration frequency, 20 to 20000 Hz");
}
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


// The DMM's value in V rms or in V pp, as a signal generator or an oscilloscope gives it (plan Section 95.6): typing
// in either writes the other at once, V pp = 2√2 V rms for a sine (Eq. 359), rounded to 6 significant digits, and
// Set K takes the field typed last, converted exactly, so that the rounding of the field written does not reach K.
// kind is "out" or "in"; the request still sends V rms.
const PP_PER_RMS = 2 * Math.SQRT2;
function dmmFields(kind, c) {
    const v = input("number", {min: 0, step: "any", id: `cal-${kind}-v-${c}`});
    const pp = input("number", {min: 0, step: "any", id: `cal-${kind}-vpp-${c}`});
    v.dataset.siPrefix = pp.dataset.siPrefix = "";  // SI prefixes, as 250m (units.js; interfaces.md, Section 9.17)
    const fill = (from, to, factor, typed) => from.addEventListener("input", () => {
        const x = String(from.value).trim() === "" ? NaN : Number(from.value);
        to.value = Number.isFinite(x) ? String(+(x * factor).toPrecision(6)) : "";
        v.dataset.typed = typed;
    });
    fill(v, pp, PP_PER_RMS, "rms");
    fill(pp, v, 1 / PP_PER_RMS, "pp");
    return {v, pp};
}

// The DMM's value in V rms from the field typed last, or null after refusing.
function dmmChecked(panel, f, says) {
    if (f.v.dataset.typed === "pp") {
        const pp = checked(panel, f.pp, above0, says);
        return pp === null ? null : pp / PP_PER_RMS;
    }
    return checked(panel, f.v, above0, says);
}

// The rows are built once per channel count, so that typed values survive the state messages.
// A table without a stream says so in a row of its own rather than showing its headers alone (ui_audit.md, CAL-25).
function noStream(body, text, columns) {
    const tr = document.createElement("tr");
    const td = cell(tr, text);
    td.colSpan = columns;
    td.className = "small";
    body.append(tr);
}

// Whether tone 1 plays on output c: it is on and the output is among its channels (a mask of 0 is no output).
function tonePlaysOn(tone, c) {
    return Boolean(tone?.on) && Math.floor((tone.channels || 0) / 2 ** c) % 2 === 1;
}
// The outputs other than c that tone 1 plays on, for the question before it moves: "output 2", "outputs 2 and 3", or
// "another output" where its channels name none of the stream's.
function tonePlaysWhere(tone, c) {
    const n = state?.output?.channels ?? 0, outs = [];
    for (let j = 0; j < n; j++) if (j !== c && tonePlaysOn(tone, j)) outs.push(String(j + 1));
    return !outs.length ? "another output" : `output${outs.length > 1 ? "s" : ""} ${andList(outs)}`;
}

function buildOutputs(n) {
    const body = $("outputs");
    body.replaceChildren();
    if (!n) noStream(body, "No output stream.", 8);
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        const lvl = input("number", {min: -60, max: 0, step: "any", value: -10, id: `cal-out-lvl-${c}`});
        lvl.dataset.negativeLevel = "";  // a positive entry is taken as its negative (units.js; interfaces.md, Section 9.11)
        cell(tr, lvl);
        // One button per row, "Start tone" or "Stop tone" from the state (ui_audit.md, CAL-11), as on the main page.
        // Stop stops tone 1 wherever it plays and leaves its outputs as they were (the gateway gets no channels with
        // it); Start moves tone 1 to this output, asking first while it plays on another.
        const td = cell(tr);
        const toggle = button("Start tone", () => {
            const tone = state?.tone;
            if (tonePlaysOn(tone, c)) {
                send({action: "tone", output: c, on: false});
                return;
            }
            const dbfs = fieldValue(lvl);
            if (dbfs === null) {
                refuseHere("outputs", `enter output ${c + 1}'s tone level, -60 to 0 dBFS peak`);
                return;
            }
            const freq = fcalChecked("outputs");
            if (freq === null) return;
            if (tone?.on) {
                const where = tonePlaysWhere(tone, c);
                if (!confirm(`Tone 1 plays on ${where}. Move it to output ${c + 1}?`)) return;
            }
            send({action: "tone", output: c, on: true, freq_hz: freq, dbfs});
        });
        toggle.id = `cal-out-btn-${c}`;
        toggle.className = "cal-tone-btn";
        td.append(toggle, " ", span(`cal-out-tone-${c}`, "cal-cell-tone"));
        const dmm = dmmFields("out", c);
        cell(tr, dmm.v);
        cell(tr, dmm.pp);
        // No level is sent: the gateway takes the peak the tone plays at on this output as the engine applied it (a
        // tone held at the level limit plays below the level typed), and refuses while the tone does not play there.
        cell(tr, button("Set K", () => {
            const vdmm = dmmChecked("outputs", dmm, `enter output ${c + 1}'s DMM reading, above 0 V rms or V pp`);
            if (vdmm !== null) send({action: "set_output", output: c, v_dmm: vdmm});
        }));
        cell(tr, span(`cal-out-k-${c}`, "cal-cell-k"));
        cell(tr, span(`cal-out-fs-${c}`, "cal-cell-fs"));
        body.append(tr);
    }
}

function buildInputs(n) {
    const body = $("inputs");
    body.replaceChildren();
    if (!n) noStream(body, "No input stream.", 8);
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        cell(tr, button("Read", () => {
            const freq = fcalChecked("inputs");
            if (freq === null) return;
            const averages = checked("inputs", $("avg"), v => Number.isInteger(v) && v >= 1 && v <= AVG_MAX,
                `enter the Averages (s) under Input reading, a whole number from 1 to ${AVG_MAX}`);
            if (averages !== null) send({action: "read", input: c, freq_hz: freq, seconds: 1, averages});
        }, "Measures the tone at the calibration frequency on this input, over the newest Averages (s) seconds"));
        cell(tr, span(`cal-in-read-${c}`, "cal-cell-read"));
        const dmm = dmmFields("in", c);
        cell(tr, dmm.v);
        cell(tr, dmm.pp);
        cell(tr, button("Set K", () => {
            const vdmm = dmmChecked("inputs", dmm, `enter input ${c + 1}'s DMM reading, above 0 V rms or V pp`);
            if (vdmm !== null) send({action: "set_input", input: c, v_dmm: vdmm, ...readingOf(c, "x_rms_fs")});
        }));
        cell(tr, span(`cal-in-k-${c}`, "cal-cell-k"));
        cell(tr, span(`cal-in-fs-${c}`, "cal-cell-fs"));
        body.append(tr);
    }
    // The sound pressure, a panel of its own (interfaces.md, Section 22.5; ui_audit.md, CAL-1): the calibrator's level
    // with the input's last reading (taken in the Inputs panel), or the microphone's sensitivity, giving L_FS.
    const spl = $("spl");
    spl.replaceChildren();
    if (!n) noStream(spl, "No input stream.", 6);
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        const lc = input("number", {min: 40, max: 140, step: "any", value: 94, id: `cal-in-lcal-${c}`});
        cell(tr, lc);
        cell(tr, button("Set", () => {
            const lcal = checked("spl", lc, within(40, 140), `enter input ${c + 1}'s calibrator level, 40 to 140 dB SPL`);
            if (lcal !== null) send({action: "set_spl", input: c, l_cal_db: lcal, ...readingOf(c, "level_dbfs")});
        }, "Uses this input's last reading (Read in the Inputs panel), taken with the microphone in the calibrator"));
        const s = input("number", {min: 0, step: "any", id: `cal-in-s-${c}`});
        cell(tr, s);
        cell(tr, button("Set", () => {
            const mv = checked("spl", s, above0, `enter input ${c + 1}'s microphone sensitivity, above 0 mV/Pa`);
            if (mv !== null) send({action: "set_sensitivity", input: c, s_v_per_pa: mv / 1000});
        }, "Needs the input's factor K"));
        cell(tr, span(`cal-in-spl-${c}`, "cal-cell-spl"));
        spl.append(tr);
    }
    const curves = $("curves");
    curves.replaceChildren();
    if (!n) noStream(curves, "No input stream.", 10);
    if (preview && preview.input >= n) closePreview();  // the previewed input is gone
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        cell(tr, span(`cal-curve-${c}`, "cal-cell-curve"));
        const thumb = document.createElementNS(SVG_NS, "svg");
        thumb.id = `cal-thumb-${c}`;
        thumb.setAttribute("class", "cal-thumb");
        thumb.setAttribute("width", "64");
        thumb.setAttribute("height", "20");
        thumb.setAttribute("viewBox", "0 0 64 20");
        cell(tr, thumb);
        // From FRA and a file show the curve first (Section 22.5); Apply on the preview line makes it the input's curve.
        // From FRA takes the FRA page's measurement #N, N in the box beside it (1 at first), as this browser keeps it.
        const fraNo = input("number", {min: 1, step: 1, value: "1", id: `cal-fra-no-${c}`, className: "cal-fra-no"});
        fraNo.setAttribute("aria-label", `Input ${c + 1}: the number of the FRA measurement to take`);
        fraNo.title = "The FRA measurement to take, by its number in the FRA page's list (#1, #2 and so on), " +
            "as this browser keeps the list";
        const hash = document.createElement("span");
        hash.textContent = " #";
        const fra = document.createElement("span");
        fra.append(button("From FRA", () => previewFromFra(c),
                          "Preview the FRA measurement whose number is in the box beside, a complete single-channel " +
                          "response measured through a loopback cable"), hash, fraNo);
        cell(tr, fra);
        const file = input("file", {accept: ".csv,.txt,.cal,.frd"});
        file.addEventListener("change", async () => {
            const f = file.files[0];
            if (!f) return;
            const text = await f.text();
            previewFrom(c, {from: "file", source: micFile(f.name, text) ? "mic" : "csv", file: f.name, text});
            file.value = "";
        });
        // the browser's file box hidden behind a button of the page's width, so that the row fits a narrow window (ui_audit.md,
        // REN-12); the button opens the same file chooser
        file.hidden = true;
        file.setAttribute("aria-hidden", "true");
        const pick = button("Load file\u2026", () => file.click(),
                            "A curve from a file: CSV or TXT (frequency, dB), a microphone's CAL or FRD file");
        const box = document.createElement("span");
        box.append(pick, file);
        cell(tr, box);
        const rule = document.createElement("select");
        rule.id = `cal-rule-${c}`;
        rule.append(new Option("Taper to 0 dB", "taper"), new Option("Hold the edge value", "hold"));
        rule.addEventListener("change", () => {
            markEdited(rule);
            if (preview?.input === c) previewFrom(c, preview.src);  // the open preview, with the new rule
        });
        cell(tr, rule);
        const lim = input("number", {min: 0, max: 30, step: "any", id: `cal-limit-${c}`, placeholder: "none"});
        lim.addEventListener("input", () => {
            markEdited(lim);
            // the open preview again once the limit typed is valid (empty is none), a moment after the last key
            clearTimeout(lim.previewTimer);
            const t = String(lim.value).trim();
            if (preview?.input === c && (t === "" || within(0, 30)(Number(t))))
                lim.previewTimer = setTimeout(() => { if (preview?.input === c) previewFrom(c, preview.src); }, 400);
        });
        cell(tr, lim);
        cell(tr, button("Apply", () => {
            // an empty limit is none; a limit typed is 0 to 30 dB
            const limit = String(lim.value).trim() === "" ? null :
                checked("curves", lim, within(0, 30), `input ${c + 1}'s boost limit: empty for none, or 0 to 30 dB`);
            if (limit === null && String(lim.value).trim() !== "") return;
            if (!send({action: "curve_settings", input: c, range_rule: rule.value, boost_limit_db: limit})) return;
            markSent(rule);
            markSent(lim, limit);
        }));
        // Removing an item is "×" with a title that names it (ui_audit.md, SHR-18).
        cell(tr, button("\u00D7", () => {
            // only work that no file holds is asked about (ui_audit.md, CAL-24)
            if (unsaved() && !confirm(`Remove input ${c + 1}'s curve? The calibration has changes that no file holds, ` +
                                      "so the curve could not be loaded back.")) return;
            if (!send({action: "curve_settings", input: c, clear: true})) return;
            forget(rule);
            forget(lim);
        }, `Remove input ${c + 1}'s curve`));
        // the curve as the gateway serves it (GET /calibration/curve-<input>.csv; ui_audit.md, CAL-14), its room kept
        // while the input has no curve
        const csv = document.createElement("a");
        csv.href = `/calibration/curve-${c}.csv`;
        csv.textContent = "Save CSV";
        csv.id = `cal-curve-csv-${c}`;
        csv.className = "small cal-csv-off";
        csv.setAttribute("download", "");
        cell(tr, csv);
        curves.append(tr);
    }
}

// ---- the preview of a curve and the small curves (interfaces.md, Section 22.5) --------------------------------------

const SVG_NS = "http://www.w3.org/2000/svg";

// Ask for a preview of input c's curve from src, with the row's rule and limit as they stand. A typed limit that is not
// valid is named on the curves panel's line, and nothing is sent.
function previewFrom(c, src) {
    const rule = document.getElementById(`cal-rule-${c}`)?.value || "taper";
    const lim = document.getElementById(`cal-limit-${c}`);
    let limit = null;
    if (lim && String(lim.value).trim() !== "") {
        limit = checked("curves", lim, within(0, 30), `input ${c + 1}'s boost limit: empty for none, or 0 to 30 dB`);
        if (limit === null) return;
    }
    // A curve's Apply does not change Compensation. Preview with those same applied settings,
    // not edits still pending in the separate Compensation panel.
    if (!send({action: "curve_preview", input: c, ...src, range_rule: rule, boost_limit_db: limit})) return;
    pending = {input: c, src};
}

// The FRA page's measurement history in this browser (fra_history.js; interfaces.md, Section 30.6), read without
// changing it: where the database does not exist yet, opening it would make it without its store, which would keep the
// FRA page from making it, so that opening is undone. Resolves to the entry numbered no, or null.
function fraHistoryEntry(no) {
    return new Promise(resolve => {
        let req;
        try { req = indexedDB.open("scm-fra-history"); } catch (_) { resolve(null); return; }
        req.onupgradeneeded = () => req.transaction.abort();
        req.onerror = () => resolve(null);
        req.onblocked = () => resolve(null);
        req.onsuccess = () => {
            const db = req.result;
            if (!db.objectStoreNames.contains("entries")) {
                db.close();
                resolve(null);
                return;
            }
            const all = db.transaction("entries", "readonly").objectStore("entries").getAll();
            all.onsuccess = () => {
                db.close();
                resolve((all.result || []).find(e => e.no === no) ?? null);
            };
            all.onerror = () => {
                db.close();
                resolve(null);
            };
        };
    });
}

// An FRA measurement as a curve's text, as Load file sends one: lines of frequency (Hz), gain (dB) and, where there is
// one, phase (degrees), rising in frequency, from its rows as measured (fra_result, interfaces.md, Section 8); or the
// reason it cannot be a loopback curve, as the gateway refuses its own latest result (calibration.cpp,
// latest_fra_curve).
function fraEntryCurve(entry, no) {
    const r = entry?.result;
    if (!r) return {problem: `the FRA page's list in this browser has no measurement #${no}`};
    if (r.partial) return {problem: `FRA measurement #${no} is incomplete; measure the loopback to the end`};
    const rows = Array.isArray(r.rows) ? r.rows : [], f = rows[0] || [], g = rows[1] || [], p = rows[2] || [];
    const offset = r.normalized && Number.isFinite(r.norm_deg) ? r.norm_deg : 0;
    const pts = [];
    for (let i = 0; i < f.length; i++)
        if (f[i] > 0 && Number.isFinite(g[i])) pts.push([f[i], g[i], Number.isFinite(p[i]) ? p[i] + offset : null]);
    pts.sort((a, b) => a[0] - b[0]);
    const lines = [];
    let last = -Infinity;
    for (const [fr, db, deg] of pts) {
        if (fr <= last) continue;  // a frequency measured twice: the first kept, as the curve's frequencies must rise
        last = fr;
        lines.push(deg === null ? `${fr} ${db}` : `${fr} ${db} ${deg}`);
    }
    if (lines.length < 2) return {problem: `FRA measurement #${no} has too few points`};
    const pair = Number.isInteger(r.reference) && r.reference >= 0
        ? {response: r.response, reference: r.reference} : {};
    return {text: lines.join("\n") + "\n", file: `FRA #${no}, run ${r.run}`, ...pair};
}

// From FRA (Section 22.5): the measurement whose number is in the row's box, previewed as a loopback curve through the
// file's path, so that Apply loads exactly the points shown.
async function previewFromFra(c) {
    const box = document.getElementById(`cal-fra-no-${c}`);
    const no = checked("curves", box, v => Number.isInteger(v) && v >= 1,
                       `input ${c + 1}'s FRA measurement: a whole number from 1, as the FRA page's list numbers them`);
    if (no === null) return;
    const got = fraEntryCurve(await fraHistoryEntry(no), no);
    if (got.problem) {
        refuseHere("curves", `input ${c + 1}: ${got.problem}`);
        return;
    }
    previewFrom(c, {from: "file", source: "loopback", ...got});
}

function closePreview() {
    pending = null;
    preview = null;
    showPreview();
    requestDraw();
}

// The preview line: what the preview holds, or nothing; Apply and Discard keep their room while it is empty.
function showPreview() {
    const row = $("preview"), text = $("preview-text");
    if (!preview) {
        row.className = "cal-preview cal-preview-off";
        text.textContent = "";
        text.title = "";
        text.className = "small msg-line";
        return;
    }
    const d = preview.data;
    const what = d.run != null ? `FRA run ${d.run}` : (d.file || curveKind(d.source));
    let t = `Preview of input ${d.input + 1}: ${what}, ${d.points} points, ${fhz(d.f_lo)} to ${fhz(d.f_hi)}`;
    if (d.design_error) {
        t += `; no equaliser: ${d.design_error}`;
    } else if (d.ap_sections > 0 || d.max_phase_deg != null) {
        t += `; ${d.mag_sections ?? d.biquads} mag + ${d.ap_sections ?? 0} AP (${d.biquads} / 16 biquads)` +
            `, max ${Number(d.max_error_db).toFixed(3)} dB`;
        if (d.max_phase_deg != null)
            t += `, ${Number(d.max_phase_deg).toFixed(2)} deg max / ${Number(d.rms_phase_deg ?? 0).toFixed(2)} deg RMS`;
        if (d.added_delay_samples > 0)
            t += `, delay target ${Number(d.added_delay_samples).toFixed(2)} samples`;
    } else {
        t += `; ${d.biquads} biquads within ${Number(d.max_error_db).toFixed(3)} dB`;
    }
    if (d.note) t += `; ${d.note}`;
    row.className = "cal-preview";
    text.textContent = t;
    text.title = t;
    text.className = "small msg-line" + (d.design_error ? " status-warning" : "");  // no equaliser: the caution colour
}

$("preview-apply").addEventListener("click", () => {
    if (!preview) return;
    const c = preview.input, s = preview.src, d = preview.data;
    // the curve shown, with the rule and limit it was shown with, so that the equaliser loaded is the one drawn
    const common = {input: c, range_rule: d.range_rule, boost_limit_db: d.boost_limit_db ?? null};
    const m = s.from === "fra" ? {action: "curve_from_fra", ...common, run: d.run}
                               : {action: "curve_csv", ...common, source: s.source, file: s.file, text: s.text,
                                  response: s.response, reference: s.reference};
    if (!send(m)) return;
    closePreview();
});
$("preview-discard").addEventListener("click", closePreview);

// The scale of a small curve: the smallest of ±3, ±6, ±12 and ±24 dB that holds it (larger values clipped).
function thumbSpan(values) {
    const big = values.reduce((a, v) => (Number.isFinite(v) ? Math.max(a, Math.abs(v)) : a), 0);
    return [3, 6, 12, 24].find(s => big <= s) ?? 24;
}

// Each row's small curve: the input's response_db from the view, within its range, over a faint 0 dB line, in the
// input's trace colour; empty while the input has no curve. The box keeps its size either way.
function drawThumbs() {
    for (let c = 0; c < builtIn; c++) {
        const svg = document.getElementById(`cal-thumb-${c}`);
        if (!svg) continue;
        svg.replaceChildren();
        const inp = (view?.inputs ?? []).find(i => i.channel === c);
        const f = inp?.f, v = inp?.response_db;
        if (!f || !v || !v.some(Number.isFinite)) continue;
        const span = thumbSpan(v), W = 64, H = 20;
        const lo = Math.log10(f[0]), hi = Math.log10(f.at(-1));
        const x = fr => ((Math.log10(fr) - lo) / (hi - lo)) * W;
        const y = d => Math.min(H, Math.max(0, ((span - d) / (2 * span)) * H));
        const zero = document.createElementNS(SVG_NS, "line");
        zero.setAttribute("x1", "0");
        zero.setAttribute("x2", String(W));
        zero.setAttribute("y1", String(H / 2));
        zero.setAttribute("y2", String(H / 2));
        zero.setAttribute("stroke", cssVar("--grid"));
        let path = "", open = false;
        v.forEach((d, i) => {
            if (!Number.isFinite(d)) { open = false; return; }
            path += `${open ? "L" : "M"}${x(f[i]).toFixed(2)} ${y(d).toFixed(2)}`;
            open = true;
        });
        const line = document.createElementNS(SVG_NS, "path");
        line.setAttribute("d", path);
        line.setAttribute("fill", "none");
        line.setAttribute("stroke", cssVar(TRACES[c % TRACES.length]));
        line.setAttribute("stroke-width", "1.25");
        const title = document.createElementNS(SVG_NS, "title");
        title.textContent = `input ${c + 1}'s curve, ±${span} dB`;
        svg.append(title, zero, line);
    }
}

// The reference input's list: the active inputs (framework_plan.md, Section 145.12), the one in use kept and marked
// "(not active)" when it is not one (Section 145.13); built again only when what it offers changes.
function buildCompRefChannels(nIn, inUse) {
    const sel = $("comp-rchan");
    if (!sel) return;
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(nIn)
                                                      : Array.from({length: nIn}, (_, c) => c + 1)).map(c => c - 1);
    const u = Number(inUse);
    const extra = Number.isInteger(u) && u >= 0 && u < nIn && !act.includes(u) ? u : -1;
    const key = `${nIn}|${act.join(",")}|${extra}`;
    if (sel.dataset && sel.dataset.chans === key) return;
    if (sel.dataset) sel.dataset.chans = key;
    const keep = sel.value;
    const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
    sel.replaceChildren(...all.map(c => new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`, String(c))));
    if (keep !== "" && all.includes(Number(keep))) sel.value = keep;
}

function syncCompControls() {
    const mode = $("comp-mode").value || "gain";
    const pref = $("comp-pref").value || "linear";
    $("comp-tol-wrap").hidden = (mode === "phase");
    $("comp-ptol-wrap").hidden = (mode === "gain");
    $("comp-phase-row").hidden = (mode === "gain");
    $("comp-rchan-wrap").hidden = (mode === "gain" || pref !== "match");
}

function render() {
    const m = state;
    globalThis.ScmHeader?.connection(socket, m);  // the header's status line: the gateway's warnings and errors only
    if (!m) return;
    const cal = m.calibration;
    const nOut = m.output?.channels ?? 0, nIn = m.input?.channels ?? 0;
    if (nOut !== builtOut) { buildOutputs(nOut); builtOut = nOut; }
    if (nIn !== builtIn) { buildInputs(nIn); builtIn = nIn; drawThumbs(); }
    buildCompRefChannels(nIn, m.calibration?.compensation?.phase_ref_channel);  // again when the active list changes
    if (!cal) return;
    for (const id of ["name", "note", "instruments"]) follow($(id), cal[id] || "");
    follow($("fcal"), cal.f_cal_hz);
    // The list is made again only when it changes, so that a list the user has open is not closed under them. Its title
    // is the file chosen, which a narrow list may cut (ui_audit.md, CAL-6); Load and Delete wait for a file (CAL-24).
    const files = $("files"), keep = files.value;
    if (files.dataset.names !== cal.files.join("\n")) {
        files.dataset.names = cal.files.join("\n");
        files.replaceChildren(...cal.files.map(n => new Option(n, n)));
        if (cal.files.includes(keep)) files.value = keep;
        else if (cal.files.includes(cal.name)) files.value = cal.name;
    }
    filesTitle();
    $("load").disabled = $("delete").disabled = !cal.files.length;
    // The tone's state on each output row (ui_audit.md, CAL-11): tone 1 plays there when it is on and the output is
    // among its channels (none: every output), at the level the engine applied, which the title gives.
    const tone = m.tone;
    for (let c = 0; c < nOut; c++) {
        const e = cal.outputs.find(x => x.channel === c);
        const k = e?.k_v_per_fs;
        put(document.getElementById(`cal-out-k-${c}`), fk(k));
        put(document.getElementById(`cal-out-fs-${c}`), k == null ? "-" : fdb(20 * Math.log10(k / Math.SQRT2)) + "V");
        const plays = tonePlaysOn(tone, c);
        const said = plays ? `Tone 1 plays on output ${c + 1}` + (Number.isFinite(tone.applied_dbfs) ?
            `, at ${tone.applied_dbfs.toFixed(2)} dBFS peak as the engine applied it` : "") :
            `Tone 1 does not play on output ${c + 1}`;
        put(document.getElementById(`cal-out-tone-${c}`), plays ? "playing" : "off", said);
        // the row's one button from the state (CAL-11), the level played in its title
        put(document.getElementById(`cal-out-btn-${c}`), plays ? "Stop tone" : "Start tone",
            plays ? `${said}. Stops tone 1 wherever it plays; its outputs stay as they are.` :
                `Plays tone 1 on output ${c + 1} at the calibration frequency and the level typed` +
                (tone?.on ? ", moving it from where it plays after a question" : ""));
    }
    for (let c = 0; c < nIn; c++) {
        const e = cal.inputs.find(x => x.channel === c);
        const k = e?.k_v_per_fs;
        put(document.getElementById(`cal-in-k-${c}`), fk(k));
        put(document.getElementById(`cal-in-fs-${c}`), k == null ? "-" : fdb(20 * Math.log10(k / Math.SQRT2)) + "V");
        const r = cal.reading?.input === c ? cal.reading : null;
        const readEl = document.getElementById(`cal-in-read-${c}`);
        // the level in its cell, the rms in FS and the frequency in the title (CAL-1)
        put(readEl, r ? `${r.level_dbfs.toFixed(3)} dBFS` + (r.clipped ? ", clipped" : "") : "-",
            r ? `${r.level_dbfs.toFixed(3)} dBFS, ${r.x_rms_fs.toPrecision(6)} FS rms` +
                (Number.isFinite(r.freq_hz) ? ` at ${r.freq_hz.toFixed(2)} Hz` : "") + (r.clipped ? ", clipped" : "") +
                (r.averages > 1 ? `, the mean of ${r.averages} readings of 1 s` : "") +
                (Number.isFinite(r.std_error) ? `, standard error ${ppmText(r.std_error)} ppm` : "") : "-");
        // a reading of an input that clipped in the caution colour, as its reply (ui_audit.md, CAL-8)
        readEl.className = "small value cal-cell-read" + (r?.clipped ? " status-warning" : "");
        put(document.getElementById(`cal-in-spl-${c}`), e?.fs_spl_db == null ? "-" : e.fs_spl_db.toFixed(2) + " dB SPL");
        const cv = e?.curve;
        // The curve's kind and range in its cell of fixed width, the whole description in its tooltip (CAL-2).
        let eqTitle = "; no equaliser";
        if (cv?.biquads || cv?.max_phase_deg != null) {
            if (cv.ap_sections > 0 || cv.max_phase_deg != null) {
                eqTitle = `; ${cv.mag_sections ?? cv.biquads} mag + ${cv.ap_sections ?? 0} all-pass ` +
                    `(${cv.biquads} / 16 biquads), max ${cv.max_error_db.toFixed(3)} dB`;
                if (cv.max_phase_deg != null)
                    eqTitle += `, ${cv.max_phase_deg.toFixed(2)} deg max / ${(cv.rms_phase_deg ?? 0).toFixed(2)} deg RMS`;
                if (cv.added_delay_samples > 0)
                    eqTitle += `, delay target ${cv.added_delay_samples.toFixed(2)} samples`;
            } else {
                eqTitle = `; its equaliser has ${cv.biquads} biquads, within ${cv.max_error_db.toFixed(3)} dB of the target over the curve's range`;
            }
        }
        put(document.getElementById(`cal-curve-${c}`), !cv ? "none" : `${curveKind(cv.source)}, ${fhz(cv.f_lo)} to ${fhz(cv.f_hi)}`,
            !cv ? "" : `${curveKind(cv.source)}${cv.file ? " (" + cv.file + ")" : ""}: ${cv.points} points from ` +
            `${Math.round(cv.f_lo)} Hz to ${Math.round(cv.f_hi)} Hz` + eqTitle);
        const csv = document.getElementById(`cal-curve-csv-${c}`);
        if (csv) csv.className = "small" + (cv ? "" : " cal-csv-off");
        if (cv) {
            follow(document.getElementById(`cal-rule-${c}`), cv.range_rule || "taper");
            follow(document.getElementById(`cal-limit-${c}`), cv.boost_limit_db);
        }
    }
    const comp = cal.compensation;
    if (document.activeElement !== $("comp-on")) $("comp-on").checked = !!comp.on;
    follow($("comp-mode"), comp.mode || "gain");
    follow($("comp-tol"), comp.tolerance_db);
    follow($("comp-ptol"), comp.phase_tolerance_deg ?? 1.0);
    follow($("comp-pref"), comp.phase_ref || "linear");
    follow($("comp-rchan"), comp.phase_ref_channel ?? 0);
    syncCompControls();
    showCompensation(cal);
    showFile(cal);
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
    put($("volume"), vol.length ? vol.join("; ") + "." : "No streams.");
    // What the calibration was made at, always shown, in the caution colour while the present settings differ, and the
    // gateway's warning on a reserved line of its own (ui_audit.md, CAL-3).
    const at = [];
    for (const [kind, v] of [["input", cal.volume?.input], ["output", cal.volume?.output]]) {
        if (v && Number.isFinite(v.db)) at.push(`${kind} ${(v.db >= 0 ? "+" : "") + v.db.toFixed(2)} dB${v.mute ? ", muted" : ""}`);
    }
    put($("volume-cal"), "Calibrated at: " + (at.length ? at.join("; ") : "-"));
    $("volume-cal").className = "small msg-line" + (cal.volume_ok === false ? " status-warning" : "");
    const warning = cal.volume_ok === false && cal.volume_message ? cal.volume_message + "." : "";
    put($("volume-warn"), warning);
    $("volume-warn").className = "small msg-line" + (warning ? " status-warning" : "");
    showMessages();
}

// The compensation's line, one line (ui_audit.md, CAL-9): empty while it is off; the inputs whose equaliser is loaded,
// "Loaded on inputs 1 and 2"; and in the caution colour each input with a curve but no equaliser loaded, the reason as
// its title (the compensation's last reply, which names what went wrong); "On, but no input has a curve." otherwise.
const andList = xs => (xs.length < 2 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs.at(-1));
function showCompensation(cal) {
    const el = $("comp-info"), comp = cal.compensation;
    const loaded = comp.loaded || [];
    const missing = comp.on ? cal.inputs.filter(e => e.curve && !e.curve.identity && !loaded.includes(e.channel))
        .map(e => e.channel) : [];
    const reply = cal.messages?.compensation?.text || "";
    const parts = [];
    if (comp.on && loaded.length)
        parts.push({text: `Loaded on input${loaded.length > 1 ? "s" : ""} ${andList(loaded.map(c => String(c + 1)))}`});
    if (comp.on) for (const e of cal.inputs) {
        if (!e.curve?.identity) continue;
        const missed = e.curve.max_phase_deg > comp.phase_tolerance_deg;
        parts.push({text: `Input ${e.channel + 1}: ${missed ? "phase tolerance missed" : "no filter needed"}`,
                    warn: missed, title: "The fitted correction is unity"});
    }
    for (const c of missing) parts.push({text: `Input ${c + 1}: curve, no equaliser loaded`, warn: true,
                                         title: reply || `Input ${c + 1} has a curve, but its equaliser is not loaded; ` +
                                                         "Apply designs and loads it again"});
    if (comp.on && !parts.length) parts.push({text: "On, but no input has a curve."});
    const sig = JSON.stringify(parts);
    if (el.dataset.parts !== sig) {
        el.dataset.parts = sig;
        el.replaceChildren(...parts.flatMap((p, i) => {
            const node = p.warn ? document.createElement("span") : null;
            if (node) {
                node.className = "status-warning";
                node.textContent = p.text;
                node.title = p.title;
            }
            return [...(i ? ["; "] : []), node || p.text];
        }));
    }
    const title = parts.map(p => p.text + (p.title ? ` (${p.title})` : "")).join("; ");
    if (el.title !== title) el.title = title;
}

// The file panel: the unsaved flag (ui_audit.md, CAL-24) and the devices the calibration was made with (CAL-25).
// Unsaved work is the gateway's calibration.unsaved, a change no file holds yet, or a name, note or instrument list
// typed here and not saved.
function unsaved() {
    return Boolean(state?.calibration?.unsaved) || FILE_FIELDS.some(id => $(id).dataset.edited);
}
function showFile(cal) {
    const cls = "small status-warning" + (unsaved() ? "" : " slot-hidden");  // its room kept while hidden
    if ($("unsaved").className !== cls) $("unsaved").className = cls;
    const d = cal.devices || {}, rate = r => (Number.isFinite(r) && r > 0 ? `${+(r / 1000).toPrecision(4)} kHz` : "");
    const names = [d.input?.name, d.output?.name].filter(Boolean);
    const rates = [...new Set([d.input?.rate, d.output?.rate].filter(r => Number.isFinite(r) && r > 0))];
    const made = !names.length ? "Made with: -" : rates.length === 1 ? `Made with: ${names.join(", ")}, ${rate(rates[0])}` :
        `Made with: ` + [["input", d.input], ["output", d.output]].filter(([, x]) => x?.name)
            .map(([, x]) => x.name + (rate(x.rate) ? ` (${rate(x.rate)})` : "")).join(", ");
    put($("made"), made);
}
function filesTitle() {
    const files = $("files"), t = files.value || "No calibration saved yet";
    if (files.title !== t) files.title = t;
}

// The plot (interfaces.md, Section 22.5): the curves, the results, the targets and the equalisers, in gain above and in
// phase below on one frequency axis, as Show picks them; each input in its trace colour, an open preview in full and
// the curves in force faintly beside it.
const DASH = {response: [], compensated: [1.5, 3], target: [5, 4], realised: [8, 3, 2, 3]};
const SHOWN = {
    result: {gain: ["response", "compensated"], phase: ["response", "compensated"]},
    eq: {gain: ["target", "realised"], phase: ["realised"]},
    all: {gain: ["response", "compensated", "target", "realised"], phase: ["response", "compensated", "realised"]},
};

function drawPlot() {
    const shown = SHOWN[$("show").value] || SHOWN.result;
    const stored = view?.inputs ?? [];
    const prev = preview?.data ?? null;
    const sets = stored.map(inp => ({inp, alpha: prev ? 0.35 : 1}));
    if (prev) sets.push({inp: {...prev, channel: prev.input}, alpha: 1});
    drawPart(plot, sets, shown.gain, "_db", "dB", "No curve yet");
    drawPart(phasePlot, sets, shown.phase, "_deg", "°", sets.length ? "No phase in the curves" : "No curve yet");
    plotKeys(stored.map(i => i.channel), prev ? prev.input : null);
}

// One part: the traces named, with suffix "_db" (gain) or "_deg" (phase), of every set that has them.
function drawPart(p, sets, names, suffix, unit, empty) {
    if (!p.visible) return;
    p.begin();
    const traces = [];
    for (const {inp, alpha} of sets)
        for (const name of names) {
            const t = inp[name + suffix];
            if (inp.f && t && t.some(Number.isFinite))
                traces.push({f: inp.f, t, alpha, dash: DASH[name], color: cssVar(TRACES[inp.channel % TRACES.length])});
        }
    if (!traces.length) {
        p.frame("Hz", unit);
        p.message(empty);
        return;
    }
    const homeMin = Math.min(...traces.map(tr => tr.f[0])), homeMax = Math.max(...traces.map(tr => tr.f.at(-1)));
    const phase = suffix === "_deg";
    let domain, dy;
    if (phase) {
        domain = [-180, 180];  // a wrapped phase: the whole circle in steps of 90°
        dy = 90;
    } else {
        const vals = traces.flatMap(tr => tr.t).filter(Number.isFinite);
        const bottom = Math.min(...vals, -1), top = Math.max(...vals, 1);
        dy = niceStep(Math.max(2, top - bottom), 5);
        domain = [Math.floor(bottom / dy) * dy, Math.ceil(top / dy) * dy];
    }
    // the view (Section 9.8): the frequencies shared by the two plots, y of this plot alone
    const view = p.zoom.view({x: [homeMin, homeMax], xlog: true, y: domain});
    const [fmin, fmax] = view.x;
    const lo = Math.log10(fmin), hi = Math.log10(fmax);
    const xpos = x => p.pw * (Math.log10(x) - lo) / (hi - lo);
    if (view.yZoomed) domain = view.y;
    const ypos = v => p.ph * (domain[1] - v) / (domain[1] - domain[0]);
    if (view.xZoomed) {
        for (const [x, label] of zoomFrequencyTicks(fmin, fmax, p.pw / (hi - lo))) p.gridX(xpos(x), label);
    } else {
        for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
            for (const m of [1, 2, 5]) {
                const x = m * 10 ** d;
                if (x >= fmin && x <= fmax) p.gridX(xpos(x), logFrequencyLabel(x, p.pw / (hi - lo)));
            }
    }
    if (view.yZoomed) {
        const ticks = linearTicks(domain[0], domain[1], 5);
        for (const v of ticks.values) p.gridY(ypos(v), fmt(v, ticks.step));
    } else {
        for (let v = domain[0]; v <= domain[1] + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));
    }
    p.clip();
    const c = p.ctx;
    for (const tr of traces) {
        c.globalAlpha = tr.alpha;
        c.strokeStyle = tr.color;
        c.lineWidth = 1.5;
        c.setLineDash(tr.dash);
        c.beginPath();
        let open = false, last = NaN;
        tr.t.forEach((v, n) => {
            // a gap where a value is missing, and where a wrapped phase jumps round the circle
            if (!Number.isFinite(v) || (phase && open && Math.abs(v - last) > 180)) open = false;
            if (!Number.isFinite(v)) return;
            const X = p.m.l + xpos(tr.f[n]), Y = p.m.t + ypos(v);
            if (open) c.lineTo(X, Y);
            else c.moveTo(X, Y);
            open = true;
            last = v;
        });
        c.stroke();
    }
    c.globalAlpha = 1;
    c.setLineDash([]);
    p.unclip();
    p.frame("Hz", unit);
}

// The plot's key: each input's name in the colour of its traces, on one line beside the title, then the preview's,
// cut with an ellipsis where the heading is too narrow, the names in its title (usability review 6.4; ui_audit.md,
// CAL-10). Made again only when what is drawn changes.
function plotKeys(channels, previewInput) {
    const info = $("plot-info"), sig = channels.join(",") + "|" + (previewInput ?? "");
    if (info.dataset.keys === sig) return;
    info.dataset.keys = sig;
    const key = (ch, text) => {
        const k = document.createElement("span");
        k.className = "trace-key-" + (ch % TRACES.length + 1);  // the colours TRACES of plot.js, as drawn
        k.textContent = text;
        return k;
    };
    const keys = channels.map(ch => key(ch, "input " + (ch + 1)));
    if (previewInput != null) keys.push(key(previewInput, "preview of input " + (previewInput + 1)));
    info.replaceChildren(...keys.flatMap((k, n) => (n ? [" ", k] : [k])));
    info.title = keys.map(k => k.textContent).join(", ");
}

function connect() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(protocol + "//" + location.host + "/ws");
    (globalThis.scmSockets ||= []).push(socket);  // the header listens for the state on this connection (header.js)
    socket.addEventListener("open", () => socket.send(JSON.stringify({
        type: "views", calibration: true, scope: false, spectrum: false, spectrogram: false, readout: false,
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
            drawThumbs();
            requestDraw();
        } else if (m.type === "calibration_preview") {
            // the answer to this page's last preview request; a later request's answer replaces it
            if (pending && pending.input === m.input) {
                preview = {input: m.input, src: pending.src, data: m};
                showPreview();
                requestDraw();
            }
        }
    });
    socket.addEventListener("close", () => {
        render();
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        setTimeout(connect, 1000);
    });
}

const FILE_FIELDS = ["name", "note", "instruments"];
for (const id of [...FILE_FIELDS, "fcal", "comp-tol", "comp-ptol"]) $(id).addEventListener("input", () => {
    markEdited($(id));
    if (state?.calibration) showFile(state.calibration);  // typed and not saved: the unsaved flag (CAL-24)
});
for (const id of ["comp-mode", "comp-pref", "comp-rchan"]) $(id).addEventListener("change", () => {
    markEdited($(id));
    syncCompControls();
});
// What a New or a Load throws away, for its question: asked only while there is unsaved work (CAL-24).
const unsavedName = () => (state?.calibration?.name ? `the calibration ${state.calibration.name}` : "this calibration");
$("new").addEventListener("click", () => {
    const freq = fcalChecked("file");
    if (freq === null) return;
    if (unsaved() && !confirm(`Start a new calibration? The changes in ${unsavedName()} that no file holds are lost.`))
        return;
    if (!send({action: "file", op: "new", f_cal_hz: freq})) return;
    FILE_FIELDS.forEach(id => forget($(id)));  // a new calibration's empty name, note and instruments replace them
    markSent($("fcal"), freq);
});
$("save").addEventListener("click", () => {
    const freq = fcalChecked("file");
    if (freq === null) return;
    const m = {action: "file", op: "save", name: $("name").value.trim(), note: $("note").value,
               instruments: $("instruments").value, f_cal_hz: freq};
    if (!send(m)) return;
    for (const id of FILE_FIELDS) markSent($(id), m[id]);
    markSent($("fcal"), m.f_cal_hz);
});
$("load").addEventListener("click", () => {
    const n = $("files").value;
    if (!n) return;
    if (unsaved() && !confirm(`Load the calibration ${n}? The changes in ${unsavedName()} that no file holds are lost.`))
        return;
    if (!send({action: "file", op: "load", name: n})) return;
    [...FILE_FIELDS, "fcal"].forEach(id => forget($(id)));  // the loaded file's values replace them
});
$("delete").addEventListener("click", () => {
    const n = $("files").value;
    if (n && confirm(`Delete the calibration ${n}? Its file in the data folder is removed.`))
        send({action: "file", op: "delete", name: n});
});
// No calibration (plan Section 29.10): the empty calibration in force, also after a restart; the files stay.
$("clear").addEventListener("click", () => {
    if (unsaved() &&
        !confirm(`Put no calibration in force? The changes in ${unsavedName()} that no file holds are lost.`)) return;
    if (!send({action: "file", op: "clear"})) return;
    FILE_FIELDS.forEach(id => forget($(id)));  // the empty calibration's name, note and instruments replace them
});
$("files").addEventListener("change", filesTitle);
$("fcal").addEventListener("change", () => {
    const freq = fcalChecked("file");
    if (freq === null || !send({action: "file", op: "settings", f_cal_hz: freq})) return;
    markSent($("fcal"), freq);
});
$("import-file").addEventListener("change", async () => {
    const f = $("import-file").files[0];
    if (!f) return;
    send({action: "import_csv", part: $("import-part").value, text: await f.text()});
    $("import-file").value = "";
});
$("comp-apply").addEventListener("click", () => {
    const mode = $("comp-mode").value || "gain";
    const pref = $("comp-pref").value || "linear";
    const rch = Number($("comp-rchan").value || 0);
    let tolerance;
    if (mode !== "phase") {
        tolerance = checked("compensation", $("comp-tol"), within(0.005, 3), "enter the tolerance, 0.005 to 3 dB");
        if (tolerance === null) return;
    }
    let ptol;
    if (mode !== "gain") {
        ptol = checked("compensation", $("comp-ptol"), within(0.05, 45), "enter the phase tolerance, 0.05 to 45 deg");
        if (ptol === null) return;
    }
    const msg = {action: "compensation", on: $("comp-on").checked, mode, phase_ref: pref, phase_ref_channel: rch};
    if (mode !== "phase") msg.tolerance_db = tolerance;
    if (mode !== "gain") msg.phase_tolerance_deg = ptol;
    if (!send(msg)) return;
    if (mode !== "phase") markSent($("comp-tol"), tolerance);
    if (mode !== "gain") markSent($("comp-ptol"), ptol);
    markSent($("comp-mode"), mode);
    markSent($("comp-pref"), pref);
    markSent($("comp-rchan"), rch);
});
$("comp-on").addEventListener("change", () => send({action: "compensation", on: $("comp-on").checked}));

$("avg").addEventListener("change", () => {
    try { localStorage.setItem(AVG_KEY, $("avg").value); } catch (e) { /* not kept */ }
});

$("show").addEventListener("change", () => {
    try { localStorage.setItem(SHOW_KEY, $("show").value); } catch (e) { /* not kept */ }
    requestDraw();
});

requestDraw();
connect();
