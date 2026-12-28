// The impedance page (notes/framework/impedance_plan.md, Sections 7 and 8; interfaces.md, Section 13.1): the fixture,
// the calibration steps with the correction's equation (pre-rendered MathML from impedance_equations.js, the skipped
// steps' terms greyed), the device's sweep with its representations and flags, the spot mode and the calibration sets.
// The gateway does every computation (scm_client/impedance.py and impedanceweb.py); the page shows and asks.
"use strict";

const $ = name => document.getElementById("imp-" + name);
const STEPS = ["thru", "open", "short", "load"];
const STEP_NAMES = {thru: "Thru", open: "Open", short: "Short", load: "Load", device: "device"};
let socket, deviceState, imp = null, result = null, cursor = null, spot = null, ts = null;
let pinned = false;  // a click on a plot pinned the cursor (ui_audit.md, IMP-32)
let status = {run: 0, phase: "idle", done: 0, total: 0, role: null};
const SUPPRESSION = 8;     // the flag bit of a representation's value made unreliable by a large Q or D
// The flag bits of interfaces.md, Section 13.1 (the gateway's kImpFlagNames), used by spot readings even before a
// device sweep has sent result.flag_names.
const FLAG_NAMES = {1: "ratio", 2: "no signal", 4: "coherence", 8: "suppression", 16: "strong compensation",
    32: "near a standard", 64: "input loading", 128: "band edge", 256: "outside the calibration",
    512: "negative resistance"};
const strip = [];          // the spot mode's readings of the last hour: [time (s), the spot message]
const KEEP_S = 3600;       // the readings kept for the strip chart and its CSV
const stripSpan = () => Number($("strip-span").value) || 120;  // the strip chart's span (s)

// ---- numbers -------------------------------------------------------------------------------------------------------

const {prefixFor} = Engineering;
// A value with an SI prefix and `digits` significant digits; "-" when there is none. Beyond the prefixes (1000 T and
// more, under 1 f) the exponent takes the prefix's place, in the format of interfaces.md, Section 9 ("1.0000e+15 Ω"),
// rather than a mantissa that toPrecision would write with an exponent of its own ("1.0000e+6 GΩ"; ui_audit.md, IMP-33).
function si(v, unit, digits = 5) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "-";
    const a = Math.abs(v);
    if (a >= 1e15 * 0.9995 || (a > 0 && a < 1e-15 * 0.9995)) {
        // one significant figure fewer in scientific notation, so that a negative value with its unit, "-1.234e+16 Ω",
        // keeps to the 12 characters a table column holds (interfaces.md, Section 9.4; ui_audit.md, LAY-4)
        const [m, e] = v.toExponential(Math.max(0, digits - 2)).split("e");
        return `${m}e${e[0]}${e.slice(1).padStart(2, "0")} ${unit}`;
    }
    const [s, p] = prefixFor(a);
    return (v / s).toPrecision(digits) + " " + p + unit;
}
// Times of day in 24 hours, hh:mm:ss, and dates as yyyy-mm-dd, whatever the browser's language (IMP-33).
const two = n => String(n).padStart(2, "0");
function clock(t) {
    const d = new Date(t * 1000);
    return `${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`;
}
function dateTime(t) {
    const d = new Date(t * 1000);
    return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${clock(t)}`;
}
const UNITS = {abs: "Ω", phase_deg: "°", rs: "Ω", xs: "Ω", cs: "F", ls: "H", gp: "S", bp: "S", cp: "F", lp: "H",
               rp: "Ω", q: "", d: ""};
const NAMES = {abs: "|Z|", phase_deg: "Phase", rs: "Rs", xs: "Xs", cs: "Cs", ls: "Ls", gp: "Gp", bp: "Bp", cp: "Cp",
               lp: "Lp", rp: "Rp", q: "Q", d: "D"};
function quantity(key, v) {
    if (key === "phase_deg") return Number.isFinite(v) ? v.toFixed(3) + " °" : "-";
    if (key === "q" || key === "d") return Number.isFinite(v) ? v.toPrecision(5) : "-";
    return si(v, UNITS[key]);
}
// The age of a time stamp (s since 1970); "" without one. A set imported from a file can carry anything in its place.
function ago(t) {
    if (!Number.isFinite(t) || !t) return "";
    const s = Date.now() / 1000 - t;
    return s < 90 ? Math.max(0, Math.round(s)) + " s ago" : s < 5400 ? Math.round(s / 60) + " min ago" :
        s < 129600 ? (s / 3600).toFixed(1) + " h ago" : dateTime(t);
}
// A frequency, "-" for a missing one (null in the gateway's messages: a step of an imported set whose frequencies are
// all missing has f_lo and f_hi null, a spot reading without a tone may have no frequency).
function cursorFrequency(values, i) {
    return Engineering.cursorFrequency(values[i], Engineering.spacingAt(values, i));
}

function hz(f) {
    return Engineering.frequency(f, 4, true);
}

// A line or a heading written only where its text, title or class changed (ui_audit.md, IMP-38), so that a selection
// in it survives the state messages and a screen reader is not given the same text again (setText is plot.js's).
function put(el, text, title = text) {
    setText(el, text);
    if (el.title !== title) el.title = title;
}
function setClass(el, cls) {
    if (el.className !== cls) el.className = cls;
}

// ---- the fixture's controls ---------------------------------------------------------------------------------------

function send(m) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: "impedance", ...m}));
}
function settings(m) { send({action: "settings", ...m}); }
// The automatic level's gear beside the level field (auto_level_ui.js; framework_plan.md, Section 143.7): each
// sweep's stimulus set point by point, the current through the device held by default (U1 - U2, the voltage across
// R), so that the impedance is measured at a constant current; its settings go to the gateway as the page's others.
const autoUi = ScmAutoLevel.mount({prefix: "imp", gear: $("auto-gear"), levels: [$("level")],
    holds: [["difference", "Current"], ["response", "U2"], ["reference", "U1"]], hold: "difference",
    holdHelp: "What is held at the target: the current through the device, as U1 − U2, the voltage across the " +
        "reference resistor R, which is the current times R, so that the impedance is measured at a constant " +
        "current; U2, the voltage across the device; or U1, the stimulus at the resistor's top. The inputs not held " +
        "never go above their ceiling."});
autoUi.onChange(() => { if (autoUi.valid()) settings({auto_level: autoUi.value()}); });
const num = el => Number(el.value);
// A number field left empty, or holding text it cannot read (which it gives as empty), sends nothing: it would be
// read as 0 and clamped. The field gets the gateway's value back and says why in the browser's validation bubble
// at the field, which moves nothing on the page (ui_audit.md, IMP-28).
function numberOk(el, current) {
    if (el.value !== "" && Number.isFinite(Number(el.value))) return true;
    if (current !== undefined && current !== null) el.value = String(current);
    el.setCustomValidity?.("A number is needed: the field keeps its value.");
    el.reportValidity?.();
    const clear = () => el.setCustomValidity?.("");
    el.addEventListener("input", clear, {once: true});
    el.addEventListener("blur", clear, {once: true});
    return false;
}
const SPEC_KEYS = {ohm: "ohm", c: "c_pf", l: "l_nh"};  // a resistor field's key in the gateway's settings
const focused = el => document.activeElement === el;
function setVal(el, v) { if (!focused(el) && v !== undefined && v !== null && String(el.value) !== String(v)) el.value = v; }

function specOf(prefix) {
    return {ohm: num($(prefix + "-ohm")), extra: $(prefix + "-extra").value, c_pf: num($(prefix + "-c")),
            l_nh: num($(prefix + "-l"))};
}
function showSpec(prefix, s) {
    setVal($(prefix + "-ohm"), s.ohm);
    setVal($(prefix + "-extra"), s.extra);
    setVal($(prefix + "-c"), s.c_pf);
    setVal($(prefix + "-l"), s.l_nh);
    const extra = $(prefix + "-extra").value;
    for (const [id, on] of [[prefix + "-c", extra === "c"], [prefix + "-l", extra === "l"]]) {
        $(id).hidden = !on;
        document.querySelector(`.imp-unit[data-for="imp-${id}"]`).hidden = !on;
    }
}
// A member of the group goes alone, which the gateway merges into the group it keeps (spec_update), so that a member
// a state built before the gateway read an earlier change put back is not sent with it (race_audit.md, RACE-14).
for (const prefix of ["r", "std"]) {
    for (const part of ["ohm", "extra", "c", "l"]) {
        $(prefix + "-" + part).addEventListener("change", () => {
            if (part !== "extra" && !numberOk($(prefix + "-" + part), imp?.cfg?.[prefix]?.[SPEC_KEYS[part]])) return;
            if (part === "extra") showSpec(prefix, specOf(prefix));
            const key = part === "extra" ? "extra" : SPEC_KEYS[part];
            settings({[prefix]: {[key]: specOf(prefix)[key]}});
        });
    }
}
$("mode").addEventListener("change", () => { drawSchematic($("mode").value); settings({mode: $("mode").value}); });
// The phantom-power warning for a microphone input keeps its one line of room for the other types (visibility),
// so that the R table below it never moves.
function showPhantom(type) {
    $("phantom").style.visibility = type === "mic" ? "" : "hidden";
}
// U2's type Custom: its resistance beside the list, shown while Custom is chosen (impedance_plan.md, Section 8.3)
function showCustom(type) {
    setClass($("type-row"), type === "custom" ? "imp-type-row custom" : "imp-type-row");
}
$("u1").addEventListener("change", () => settings({u1: num($("u1"))}));
$("u2").addEventListener("change", () => settings({u2: num($("u2"))}));
$("input-type").addEventListener("change", () => {
    showPhantom($("input-type").value);
    showCustom($("input-type").value);
    settings({input_type: $("input-type").value});
});
// Custom's resistance: a number above 0 ohms is sent; anything else keeps the gateway's value (Section 8.3)
$("input-ohm").addEventListener("change", () => {
    const el = $("input-ohm");
    if (!numberOk(el, imp?.cfg?.input_ohm)) return;
    const ohm = Number(el.value);
    if (!(ohm > 0)) {
        if (imp?.cfg?.input_ohm) el.value = String(imp.cfg.input_ohm);
        el.setCustomValidity?.("A resistance above 0 Ω is needed: the field keeps its value.");
        el.reportValidity?.();
        el.addEventListener("input", () => el.setCustomValidity?.(""), {once: true});
        return;
    }
    settings({input_ohm: ohm});
});
$("level").addEventListener("change", () => {
    if (numberOk($("level"), imp?.cfg?.dbfs)) settings({dbfs: num($("level"))});
});
for (const [id, key] of [["low", "low_hz"], ["high", "high_hz"], ["points", "points"], ["settle", "settle_ms"],
                         ["dwell", "dwell_ms"], ["spot-f", "spot_hz"], ["spot-tau", "spot_tau"]])
    $(id).addEventListener("change", () => {
        if (numberOk($(id), imp?.cfg?.[key])) settings({[key]: num($(id))});
    });
$("interp").addEventListener("change", () => settings({interp: $("interp").value}));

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
function channelOptions(select, count, inUse) {
    const {act, extra} = activeOf(count, inUse);
    const key = `${count}|${act.join(",")}|${extra}`;
    if (select.dataset && select.dataset.chans === key) return;
    if (select.dataset) select.dataset.chans = key;
    const keep = select.value;
    const all = extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act;
    select.replaceChildren(...all.map(i => new Option(String(i + 1) + (i === extra ? " (not active)" : ""), String(i))));
    if (keep !== "" && all.includes(Number(keep))) select.value = keep;
}

function outputBoxes(count, mask) {
    const box = $("outputs");
    if (box.childElementCount !== count) {
        box.replaceChildren();
        for (let j = 0; j < count; j++) {
            const lab = document.createElement("label");
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.value = String(j);
            cb.addEventListener("change", () => {
                let m = 0;
                for (const c of box.querySelectorAll("input")) if (c.checked) m |= 1 << Number(c.value);
                if ((m >>> 0) === 0) { cb.checked = true; return; }  // at least one output
                settings({outputs: m >>> 0});
            });
            lab.append(cb, " " + (j + 1) + " ");
            box.append(lab);
        }
    }
    for (const cb of box.querySelectorAll("input")) if (!focused(cb)) cb.checked = (mask >> Number(cb.value) & 1) === 1;
}

// The connection of the mode chosen, as Figure 6 of the plan draws it without the parasitic elements: the output, the
// first part, the node that U2 reads, the second part to ground; U1 reads the driven end.
function drawSchematic(mode) {
    const [first, second] = mode === "series" ? ["R", "device"] : ["device", "R"];
    const box = (x, label) => `<rect class="wire" x="${x}" y="31" width="62" height="18"/>` +
        `<text x="${x + 31}" y="44" text-anchor="middle">${label}</text>`;
    $("schematic").innerHTML = `<svg viewBox="0 0 300 72" role="img" aria-label="Output, ${first}, the node U2 reads, ` +
        `${second}, ground">` +
        `<text x="0" y="44">Out</text><path class="wire" d="M24 40 H70 M132 40 H190 M252 40 H272 V52"/>` +
        `<path class="wire" d="M262 52 H282 M265.5 56 H278.5 M269 60 H275"/>` +
        `<circle cx="50" cy="40" r="2.5"/><circle cx="161" cy="40" r="2.5"/>` +
        `<path class="probe" d="M50 40 V14 M161 40 V14"/><text x="54" y="16">U1</text><text x="165" y="16">U2</text>` +
        box(70, first) + box(190, second) + `</svg>`;
}

// ---- the calibration panel -----------------------------------------------------------------------------------------

function buildSteps() {
    const table = $("steps");
    for (const s of STEPS) {
        const tr = document.createElement("tr");
        tr.innerHTML = `<td class="imp-step-name"><label><input type="checkbox" id="imp-use-${s}"> ${STEP_NAMES[s]}</label></td>` +
            `<td class="imp-step-body"><div class="small">${IMPEDANCE_MATH.how[s]}</div>` +
            `<div class="imp-step-status" id="imp-status-${s}"></div></td>` +
            `<td><button type="button" id="imp-measure-${s}">Measure</button></td>`;
        table.append(tr);
        $("use-" + s).addEventListener("change", e => settings({skip: {[s]: !e.target.checked}}));
        $("measure-" + s).addEventListener("click", () => send({action: "measure", role: s}));
    }
}

const esc = t => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

// A step's status in three lines of fixed room (ui_audit.md, IMP-14): its state (measuring, when it was measured with
// its points and range, skipped or not measured), the parameter it found, and its first warning, each one line cut
// with an ellipsis; every line and every warning in full in the status's title. So a step never takes more or fewer
// lines, and the age, which changes every 5 s, never rewraps it. The gateway's reply to this page's request for the
// step (its Measure refused, its sweep failed or refused, a warning at its start: impedance.messages.<step>, IMP-2)
// takes the third line while it is shown, in its level's colour, and leads the warnings in the title.
function stepStatus(s, st) {
    const pending = imp.pending === s;
    let measured = "";
    if (st.measured) {
        // an imported set may lack the time or the frequencies: what is missing is left out, not written as null
        const when = ago(st.measured_at), range = Number.isFinite(st.f_lo) && Number.isFinite(st.f_hi) ?
            `, ${hz(st.f_lo)} to ${hz(st.f_hi)}` : "";
        measured = `measured${when ? " " + when : ""}, ${Number(st.points) || 0} points${range}`;
    }
    // the stand-in rule of a step not measured is in the Fixture calibration bubble
    const state = pending ? "measuring…" : measured || (st.skipped ? "skipped" : "not measured");
    const found = st.measured && st.found && !st.skipped ? st.found : "";
    const warnings = [];
    if (st.measured) {
        if (st.check && !st.skipped) warnings.push(st.check);
        if (st.differs.length) warnings.push(`measured with other settings: ${st.differs.join("; ")}`);
        if (st.skipped) warnings.push("skipped: the reading is kept but not used");
    }
    const reply = panelReply(s);
    const line = (text, kind) => `<div class="imp-step-line${kind ? " status-" + kind : ""}">${esc(text)}</div>`;
    return {html: line(state, !pending && !st.measured ? "warning" : null) + line(found, null) +
                  (reply ? line(reply.text, reply.kind) : line(warnings[0] || "", "warning")),
            title: [pending && measured ? `measuring…; ${measured}` : state, found, reply?.text, ...warnings]
                .filter(Boolean).join("\n")};
}

function showCalibration() {
    if (!imp) return;
    const mode = imp.cfg.mode;
    const used = imp.used;
    let mask = 0;
    STEPS.forEach((s, i) => { if (!used.includes(s)) mask |= 1 << i; });
    const eq = $("equation");
    if (eq.dataset.key !== mode + mask) {
        eq.innerHTML = IMPEDANCE_MATH.equations[mode][mask];
        eq.dataset.key = mode + mask;
    }
    const busy = !engineReady() || imp.pending !== null || imp.spot.on || fraBusy();  // or another run holds the engine
    for (const s of STEPS) {
        const st = imp.steps[s];
        const box = $("use-" + s);
        if (!focused(box)) box.checked = !st.skipped;
        const {html, title} = stepStatus(s, st);
        const el = $("status-" + s);
        if (el.innerHTML !== html) el.innerHTML = html;
        if (el.title !== title) el.title = title;
        $("measure-" + s).disabled = busy;
    }
    showDefinitions(mode, used);
    // One warning line names the steps not used; what each leaves in the result is in its bubble (interfaces.md,
    // Section 9.3), the list keeping its id.
    const notUsed = STEPS.filter(s => !used.includes(s));
    const html = notUsed.map(s => `<li>${imp.steps[s].skipped ? "" : "Not measured yet. "}` +
        `${IMPEDANCE_MATH.warn[mode][s]}</li>`).join("");
    if ($("warnings").innerHTML !== html) $("warnings").innerHTML = html;
    const line = notUsed.length ? `Not used: ${notUsed.join(", ")}; their errors stay in the result.` : "";
    if ($("warn-text").textContent !== line) $("warn-text").textContent = line;
    // the line keeps its room while every step is used (ui_audit.md, IMP-15): hidden by its visibility only
    $("warn-line").style.visibility = notUsed.length ? "" : "hidden";
    if ($("warn-line").title !== line) $("warn-line").title = line;
    // the Fixture calibration panel's own reply line: a setting whose correction could not be computed
    const said = panelReply("calibration");
    showLine($("cal-message"), said?.text || "", said?.kind, "small msg-line");
}

// The value of a parameter at the cursor (Section 8.1): H_thru as gain and phase, R' as magnitude and phase, Y as a
// resistance in parallel with a capacitance, Z_L as a resistance with an inductance.
function paramText(key, i) {
    if (!result || i === null || !result.f?.length) return "";
    const p = result.params, f = result.f[i], w = 2 * Math.PI * f;
    const re = p[key + "_re"]?.[i], im = p[key + "_im"]?.[i];
    if (key === "z") return si(result.rep.abs[i], "Ω") + ", " + quantity("phase_deg", result.rep.phase_deg[i]);
    if (key === "h_m") {
        if (!Number.isFinite(result.h_re[i]) || !Number.isFinite(result.h_im[i])) return "-";  // an imported file's
        const a = Math.hypot(result.h_re[i], result.h_im[i]);
        return a.toPrecision(5) + ", " + (Math.atan2(result.h_im[i], result.h_re[i]) * 180 / Math.PI).toFixed(3) + " °";
    }
    if (!Number.isFinite(re) || !Number.isFinite(im)) return "-";
    if (key === "h_thru") return (20 * Math.log10(Math.hypot(re, im))).toFixed(4) + " dB, " +
        (Math.atan2(im, re) * 180 / Math.PI).toFixed(3) + " °";
    if (key === "r_eff") return si(Math.hypot(re, im), "Ω", 6) + ", " + (Math.atan2(im, re) * 180 / Math.PI).toFixed(3) + " °";
    if (key === "y") return (re > 0 ? si(1 / re, "Ω", 4) : "∞ Ω") + " ∥ " + si(im / w, "F", 4);
    if (key === "z_l") return si(re, "Ω", 4) + " + " + si(im / w, "H", 4);
    return "";
}

// A definition's name: its text before the first ": " outside the markup (the whole one is in the symbols' bubble).
function shortWhat(html) {
    let depth = 0;
    for (let i = 0; i + 1 < html.length; i++) {
        const c = html[i];
        if (c === "<") depth++;
        else if (c === ">") depth--;
        else if (depth === 0 && c === ":" && html[i + 1] === " ") return html.slice(0, i);
    }
    return html;
}

function showDefinitions(mode, used) {
    // the symbols' full definitions, each with the stand-in of its step's term (interfaces.md, Section 9.3)
    const full = "<div>The symbols of the equation above, at each test frequency; the table gives their values at " +
        "the cursor's frequency.</div>" + IMPEDANCE_MATH.defs[mode].map(d => `<div>${d.sym} ${d.what}` +
        (d.standin ? `; ${d.standin}, when the ${STEP_NAMES[d.step]} is not used` : "") + ".</div>").join("");
    if ($("defs-help").innerHTML !== full) $("defs-help").innerHTML = full;
    $("defs-help-i").hidden = false;
    const rows = IMPEDANCE_MATH.defs[mode].map(d => {
        const skipped = d.step && !used.includes(d.step);
        // a step not used is either skipped (measured or not) or not measured yet (ui_audit.md, IMP-29)
        const why = skipped && imp?.steps?.[d.step]?.skipped ? "skipped" : "not measured";
        const tail = d.step ? (skipped ? `<span class="status-warning">${why}${d.standin ? ": " + d.standin : ""}</span>` :
            `<span class="imp-from">from the ${d.step}</span>`) : "";
        const value = cursor !== null ? paramText(d.value, cursor) : "";
        return `<tr${skipped ? ' class="imp-skipped"' : ""}><td class="imp-sym">${d.sym}</td><td>${shortWhat(d.what)}</td>` +
            `<td>${tail}</td><td class="imp-val">${value}</td></tr>`;
    });
    // "where", its information icon, then the values' frequency, which changes with the pointer: the icon stays put
    // (ui_audit.md, IMP-13)
    put($("defs-at"), cursor !== null && result?.f?.length ?
        `(values at ${cursorFrequency(result.f, cursor)}${pinned ? ", pinned" : ""})` : "(values at the cursor)");
    const html = rows.join("");
    if ($("defs").innerHTML !== html) $("defs").innerHTML = html;
}

// ---- calibration sets ----------------------------------------------------------------------------------------------

function showSets() {
    const list = $("set-list");
    const names = imp.sets.map(s => s.name);
    const have = Array.from(list.options).map(o => o.value);
    if (names.join("\n") !== have.join("\n")) {
        const keep = list.value;
        list.replaceChildren(...imp.sets.map(s => new Option(s.name, s.name)));
        if (names.includes(keep)) list.value = keep;
        else if (names.includes(imp.cfg.set_name)) list.value = imp.cfg.set_name;
    }
    const chosen = imp.sets.find(s => s.name === list.value);
    // a set's file may lack its mode or its time (the gateway passes them on as null): left out, not written as null
    const saved = chosen ? ago(chosen.saved_at) : "";
    put($("set-info"), chosen ? `${chosen.mode ? chosen.mode + " mode, " : ""}` +
        `${(chosen.steps || []).join(", ") || "no step"}${saved ? ", saved " + saved : ""}` +
        `${chosen.comment ? ": " + chosen.comment : ""}` :
        imp.sets.length ? "" : "No set saved yet.");
    for (const id of ["set-load", "set-export", "set-delete"]) $(id).disabled = !chosen;
    if (!focused($("set-name")) && !$("set-name").value) $("set-name").value = imp.cfg.set_name || "";
    showSetsMessage();
}
// The sets panel's reply line, under its buttons: the page's own refusal of a file to import, which stays until the
// next action on the panel (ui_audit.md, IMP-6), else the gateway's reply to this page's save, load, delete or import
// when it is a refusal or a warning.
let setsLocal = "";
function showSetsMessage() {
    const said = setsLocal ? {text: setsLocal, kind: "error"} : panelReply("sets");
    showLine($("sets-message"), said?.text || "", said?.kind, "small msg-line-2");
}
for (const id of ["set-save", "set-export-current", "set-load", "set-export", "set-delete", "set-import"])
    $(id).addEventListener("click", () => { setsLocal = ""; showSetsMessage(); });
$("set-list").addEventListener("change", showSets);
$("set-save").addEventListener("click", () => send({action: "set_save", name: $("set-name").value.trim(),
                                                    comment: $("set-comment").value}));
$("set-load").addEventListener("click", () => send({action: "set_load", name: $("set-list").value,
                                                    keep_thru: $("keep-thru").checked}));
$("set-delete").addEventListener("click", () => {
    const name = $("set-list").value;
    if (name && confirm(`Delete the fixture calibration set ${name}? Its file in the data folder is removed.`))
        send({action: "set_delete", name});
});
$("set-export").addEventListener("click", () =>
    download("/impedance/sets/" + encodeURIComponent($("set-list").value) + ".json"));
$("set-export-current").addEventListener("click", () => download("/impedance/set/current.json"));
$("set-import").addEventListener("click", () => $("set-file").click());
$("set-file").addEventListener("change", async () => {
    const file = $("set-file").files[0];
    $("set-file").value = "";
    if (!file) return;
    try {
        const data = JSON.parse(await file.text());
        const name = file.name.replace(/\.json$/i, "").replace(/^impedance-set-/, "").replace(/[^A-Za-z0-9._ -]/g, "_")
            .slice(0, 60);
        send({action: "set_import", data, name});
    } catch (e) {
        // the reason in the page's words, not the browser's parser message (ui_audit.md, IMP-28)
        setsLocal = "The file could not be read as a fixture calibration set: it is not JSON.";
        showSetsMessage();
    }
});

function download(url) {
    const a = document.createElement("a");
    a.href = url;
    a.download = "";
    a.click();
}

// ---- the sweep -----------------------------------------------------------------------------------------------------

function engineReady() {
    const ins = deviceState?.input, outs = deviceState?.output;
    return Boolean(socket?.readyState === WebSocket.OPEN && deviceState?.fra_available && ins?.state === "running" &&
                   outs?.state === "running" && ins.rate === outs.rate && (ins.channels ?? 0) >= 2);
}

// A frequency-response run holds the engine, by the FRA's phase as the gateway last read it (interfaces.md, Section
// 8.3): this page's own sweep or one of the FRA page's, the impulse response's analysis included. The engine runs one
// at a time, so no Measure starts another; Cancel acts only on this page's own sweep (imp.pending).
function fraBusy() {
    const ph = deviceState?.fra_phase;
    return ph === "aligning" || ph === "measuring" || ph === "analyzing";
}

$("measure").addEventListener("click", () => send({action: "measure", role: "device"}));
$("cancel").addEventListener("click", () => send({action: "cancel"}));
$("csv").addEventListener("click", () => download("/impedance/result.csv"));
$("zma").addEventListener("click", () => download("/impedance/result.zma"));
// Import ZMA (framework_plan.md, Section 169; interfaces.md, Section 13.1): the file's text goes to the gateway, which
// reads it and shows it as the device's result until the device's next sweep or Clear, its reply in the Sweep panel's
// line. A page message holds 1 MiB at most (server.cpp, ws_data), so a larger file is refused here, on the same line,
// until the next action of the panel.
const PAGE_MESSAGE_MAX = 1 << 20;
let deviceLocal = "";
for (const id of ["measure", "cancel", "clear", "zma-import"])
    $(id).addEventListener("click", () => { if (deviceLocal) { deviceLocal = ""; showState(); } });
$("zma-import").addEventListener("click", () => $("zma-file").click());
$("zma-file").addEventListener("change", async () => {
    const file = $("zma-file").files[0];
    $("zma-file").value = "";
    if (!file) return;
    let text;
    try {
        text = await file.text();
    } catch (e) {
        deviceLocal = `Not imported: ${file.name} could not be read.`;
        showState();
        return;
    }
    const m = {action: "device_import", name: file.name, text};
    const bytes = new TextEncoder().encode(JSON.stringify({type: "impedance", ...m})).length;
    if (bytes > PAGE_MESSAGE_MAX) {
        deviceLocal = `Not imported: ${file.name} is too large to send, ${(bytes / 1048576).toFixed(1)} MiB as a ` +
            "message, 1 MiB at most.";
        showState();
        return;
    }
    send(m);
});
// Snapshot goes through save.js, as on every other page: its reply on the line marked data-snapshot-msg, which no
// other reply writes (ui_audit.md, IMP-5).

function showStatus(m) {
    status = m;
    // the bar shows this page's own active sweeps only (the gateway names their step in role); the FRA page's runs,
    // with role null, and a terminal status (complete, cancelled, failed) leave it empty
    const p = $("progress"), active = m.phase === "aligning" || m.phase === "measuring" || m.phase === "analyzing";
    const own = Boolean(m.role) && active;
    p.max = own && m.total > 0 ? m.total : 1;
    p.value = own ? m.done || 0 : 0;
    if (result?.partial) showResultInfo();  // measuring or incomplete follows the run (Section 9.6)
    showState();
}

// The progress of this page's own sweep, on a line of its own under the bar (ui_audit.md, IMP-3): never on a reply's
// line, so that a warning there (other signals on the driven outputs) stays for the whole run. The counts are in
// fixed-width boxes (fnum, plot.js), so that the text does not shift as they change; the plain text is the title.
function showProgress() {
    const s = status, active = s.phase === "aligning" || s.phase === "measuring" || s.phase === "analyzing";
    const role = deviceState && s.role && active ? esc(s.role) : null;
    const html = !role ? "" : s.phase === "measuring" ?
        `Measuring the ${role}: ${fnum(s.done, 3, 0, false)} of ${fnum(s.total, 3, 0, false)} steps.` :
        role === "device" ? "Starting the device's sweep…" : `Starting the ${role}…`;
    const el = $("progress-text");
    if (el.dataset.html !== html) {
        el.innerHTML = html;
        el.dataset.html = html;
        el.title = el.textContent;
    }
}

// The gateway's reply of one panel (interfaces.md, Section 13.1; ui_audit.md, IMP-2): its text and level at
// impedance.messages.<key> and impedance.levels.<key> (the Sweep panel's device, a step's row thru, open, short or
// load, the Calibration panel's calibration, the sets' sets), the spot's at impedance.spot.message and
// impedance.spot.level. It is shown only when it answers this page's own request or is the gateway's own (replies.js;
// Section 8.3; IMP-4), and only a refusal (level error) or a warning (level warning: other signals on the driven
// outputs, points of too little signal); a plain confirmation at the level ok ("The thru is in (run 12).", "Spot
// measurement started.", "Saved the fixture calibration set X.") is not (IMP-17). Returns {text, kind} or null.
function panelReply(key) {
    if (!imp || !deviceState) return null;
    const spot = key === "spot";
    const text = spot ? imp.spot?.message : imp.messages?.[key];
    const level = spot ? imp.spot?.level : imp.levels?.[key];
    const path = spot ? "impedance.spot.message" : "impedance.messages." + key;
    if (!text || !ScmReplies.mine(deviceState, path)) return null;
    return level === "error" || level === "warning" ? {text, kind: level} : null;
}

// A reserved line (interfaces.md, Section 8.3): its text, cut by its class, with the full text as its title, in the
// colour of kind ("error" or "warning"; none for plain text); written only where it changed.
function showLine(el, text, kind, base) {
    if (el.textContent !== text) el.textContent = text;
    if (el.title !== text) el.title = text;
    const cls = base + (kind ? " status-" + kind : "");
    if (el.className !== cls) el.className = cls;
}

// The lock-in's recording, driven from here too (plan Section 57): the button follows the state's
// lockin.history_recording, and stays disabled with a gateway that keeps no history on disk.
let spotRecShown = null;
function showSpotRecording() {
    const rec = deviceState?.lockin?.history_recording;
    const b = $("spot-rec");
    if (b.disabled !== (rec === undefined)) b.disabled = rec === undefined;
    if (spotRecShown !== rec) {
        spotRecShown = rec;
        b.textContent = rec ? "Stop saving" : "Start saving";
        b.setAttribute("aria-pressed", rec ? "true" : "false");
    }
}

function showState() {
    showSpotRecording();
    const ins = deviceState?.input, outs = deviceState?.output;
    // the header's status line: the gateway's warnings and errors only (header.js), with "measuring" in front while
    // this page's own sweep runs (a step or the device, imp.pending, while the engine aligns, measures or analyzes;
    // not the FRA page's runs, not the spot reading); before the first state it says it is connecting
    globalThis.ScmHeader?.connection(socket, deviceState, imp && imp.pending != null && fraBusy() ? "measuring" : "");
    const dev = $("devices");
    if (engineReady()) {
        put(dev, outs.device + " → " + ins.device + ", " + ins.rate + " Hz");
        setClass(dev, "small");
    } else {
        setClass(dev, "small status-error");
        put(dev, socket?.readyState !== WebSocket.OPEN ? "The gateway is not reachable." :
            deviceState?.engine && !deviceState.fra_available ? "This engine offers no frequency response." :
            ins?.state !== "running" || outs?.state !== "running" ? "Open the input and the output from Scope and spectrum." :
            ins.rate !== outs.rate ? `The rates differ: output ${outs.rate} Hz, input ${ins.rate} Hz.` :
            "Two input channels are required.");
    }
    channelOptions($("u1"), ins?.channels ?? 0, imp?.cfg?.u1);
    channelOptions($("u2"), ins?.channels ?? 0, imp?.cfg?.u2);
    if (!imp) return;
    const c = imp.cfg;
    setVal($("mode"), c.mode);
    if ($("schematic").dataset.mode !== c.mode) { drawSchematic(c.mode); $("schematic").dataset.mode = c.mode; }
    setVal($("u1"), String(c.u1));
    setVal($("u2"), String(c.u2));
    setVal($("input-type"), c.input_type);
    showPhantom(c.input_type);
    showCustom(c.input_type);
    setVal($("input-ohm"), c.input_ohm);
    // The stated resistance of U2's input type enters the result only as a stand-in: for the open in the series mode,
    // for the load in the shunt mode (Table 3). With that step used, the step measures U2's input itself, and the
    // stated value is only compared with what it found (Section 5.7). U1 and U2 name the roles, "input n" a channel
    // (ui_audit.md, IMP-25).
    const measuredBy = c.mode === "series" ? "open" : "load";
    const typeUsed = !imp.used.includes(measuredBy);
    const how = c.input_type === "custom" ? "entered" : "stated";  // Custom's is the user's (Section 8.3)
    put($("input-type-label"), typeUsed ? "Input U2's type" : "U2's type (unused)",
        typeUsed ? `Its ${how} resistance stands in for the ${measuredBy} step, which is not used.` :
        `The ${measuredBy} step measures U2's input itself; the ${how} resistance is only compared with what it found.`);
    outputBoxes(Math.min(outs?.channels ?? 0, 32), c.outputs);
    setVal($("level"), c.dbfs);
    autoUi.set(c.auto_level);  // the automatic level's settings (Section 143.7)
    showSpec("r", c.r);
    showSpec("std", c.std);
    for (const [id, key] of [["low", "low_hz"], ["high", "high_hz"], ["points", "points"], ["settle", "settle_ms"],
                             ["dwell", "dwell_ms"], ["spot-f", "spot_hz"], ["spot-tau", "spot_tau"]])
        setVal($(id), c[key]);
    setVal($("interp"), c.interp);
    const running = fraBusy(), otherRun = running && imp.pending === null;
    const ready = engineReady();
    $("measure").disabled = !ready || imp.pending !== null || imp.spot.on || running;
    $("cancel").disabled = !ready || imp.pending === null;  // this page's own sweep only, never the FRA page's
    $("spot-start").disabled = !ready || imp.spot.on || imp.pending !== null || running;
    $("spot-stop").disabled = !imp.spot.on;
    // The Sweep panel's reply line (Measure device, Cancel, the device's sweep): while another page's run holds the
    // engine and this page has no refusal to show, why Measure device is greyed (IMP-4).
    const said = deviceLocal ? {text: deviceLocal, kind: "error"} : panelReply("device"),
        fraHolds = otherRun && said?.kind !== "error";
    // no room kept under the progress line: hidden while empty, the whole text when shown (impedance_plan.md, 9.3)
    showLine($("message"), fraHolds ? "The FRA page's measurement holds the engine." : said?.text || "",
             fraHolds ? null : said?.kind, "small imp-msg-grow");
    $("message").hidden = !$("message").textContent;
    showProgress();
    // The settings the device's sweep was measured with that differ from the present ones: with the result, in the
    // Sweep panel (IMP-15), on a line that takes room only while it shows (impedance_plan.md, Section 9.3).
    const differs = imp.device?.differs?.length ?
        `The device's sweep was measured with other settings: ${imp.device.differs.join("; ")}.` : "";
    showLine($("device-differs"), differs, "warning", "small imp-msg-grow");
    $("device-differs").hidden = !differs;
    // the spot's line: its own reply (start, stop) when it is a refusal or a warning
    const spotSaid = panelReply("spot");
    showLine($("spot-message"), spotSaid?.text || "", spotSaid?.kind, "small msg-line");
    $("spot-panel").hidden = !imp.spot.on && !spot;
    showSpotState();
    // a sweep still measuring, or left incomplete, is shown but not saved or cleared: those keep the last complete
    // sweep (Section 9.6)
    const has = Boolean(result?.f?.length) && !result.partial;
    // Snapshot takes every result the gateway has, as on every other page: the gateway refuses it only when it has none
    // at all (files.cpp, take_snapshot), so it does not wait for a device sweep (ui_audit.md, IMP-36)
    $("csv").disabled = $("zma").disabled = !has;
    // the gateway refuses a file while the device is swept, whose result would replace it (Section 169)
    $("zma-import").disabled = socket?.readyState !== WebSocket.OPEN || imp.pending === "device";
    $("clear").disabled = !has || imp.pending !== null;  // not while a sweep runs (Section 9.4)
    showCalibration();
    showSets();
    showTs();
}

// ---- the plots -----------------------------------------------------------------------------------------------------

const plots = {
    abs: new Plot($("abs"), 18, () => redraw(), {boxedAxes: true}),
    phase: new Plot($("phase"), 18, () => redraw(), {boxedAxes: true}),
    primary: new Plot($("primary"), 18, () => redraw(), {boxedAxes: true}),
    secondary: new Plot($("secondary"), 18, () => redraw(), {boxedAxes: true}),
    nyquist: new Plot($("nyquist"), 18, () => redraw(), {boxedAxes: true}),
};
const requestDraw = ScmDisplay.scheduler(["response", "strip"], due => {
    if (due.has("response")) {
        drawResponse();
        nyquistUi.draw();  // the Nyquist pop-up with the plots, while it is open
    }
    if (due.has("strip")) drawStrip();
});
const stripPlot = new Plot($("strip"), 18, () => requestDraw("strip"), {boxedAxes: true});
// The strip chart's zoom (interfaces.md, Section 9.8): its time streams, so its x view is kept in absolute time.
const stripZoom = zoomButtons("imp-strip", new Zoom(stripPlot, {onChange: () => requestDraw("strip")}));
let stripKey = null;  // the quantity the strip chart last drew
// Zooming (interfaces.md, Section 9.8): the four plots over frequency share one x view and one list of steps; the
// complex plane zooms on its own, as the linear plot it is drawn as.
const impZoom = new ZoomGroup();
for (const name of ["abs", "phase", "primary", "secondary"])
    zoomButtons("imp-" + name, new Zoom(plots[name], {group: impZoom, onChange: () => redraw()}));
zoomButtons("imp-nyquist", new Zoom(plots.nyquist, {onChange: () => redraw()}));

// The Nyquist pop-up (nyquist_popup.js; framework_plan.md, Section 144.7; interfaces.md, Section 9.12), opened by
// Nyquist… in the Complex plane panel's heading: the device's impedance on equal scales, Im Z upward as the panel draws
// it, with the uncorrected impedance and the T/S fit's while their boxes are ticked (nyquistCurves). The pointer on it
// moves the page's cursor and a click pins it, as on the plots (IMP-32).
const nyquistUi = NyquistPopup.mount({
    id: "imp-nyq",
    title: "Nyquist plot",
    info: "The device's impedance with its imaginary part against its real part on equal scales, so that a circle, " +
        "such as a loudspeaker's motional impedance, is drawn as one; Im Z upward, as the Complex plane panel draws " +
        "it. The uncorrected impedance is dashed while Uncorrected is ticked, and the T/S fit's, from its |Z| and " +
        "phase, while its overlay is ticked. A dot marks each decade of frequency, labelled on the corrected " +
        "impedance; a flagged point is a ring. Colour by frequency draws every curve in the colours of its " +
        "frequencies on a logarithmic scale, through the map chosen, with the scale beside the plot. The pointer " +
        "moves the page's cursor to the nearest point and a click pins it, as on the plots; the line under the plot " +
        "reads it. Nothing is saved from here.",
    button: $("nyquist-open"),
    ranges: ["curves"],
    curves: () => nyquistCurves(),
    unit: () => ({base: "Ω", si: true}),
    labels: unit => ["Re Z (" + unit + ")", "Im Z (" + unit + ")"],
    critical: () => null,
    cursor: () => cursor,
    hover: i => {
        if (!result?.f?.length || pinned) return;
        cursor = i;
        redraw();
    },
    leave: () => {
        if (pinned) return;
        cursor = null;
        redraw();
    },
    click: i => {
        if (!result?.f?.length) return;
        cursor = i;
        pinned = !pinned && cursor !== null;
        redraw();
    },
    readout: (i, q) => cursorFrequency(result.f, i) + ": " + si(q.re, "Ω") + ", " + si(q.im, "Ω") + " j" +
        stimulusText(i),
    empty: () => "No measurement yet",
});

// The pop-up's curves, in the order the |Z| and phase plots draw them: the uncorrected impedance (raw_re, raw_im),
// dashed, while Uncorrected is ticked; the T/S fit's, dashed, while its overlay is ticked, as Z = |Z| e^(jφ) from the
// fit's fit_abs and fit_phase_deg as tsOverlayCurve takes them; and the corrected impedance on top, a dot at each point
// and a ring at a flagged one as the panel draws them, the page's cursor counting its points.
function nyquistCurves() {
    if (!result?.f?.length) return [];
    const out = [];
    if ($("show-raw").checked && result.raw_re && result.raw_im && !result.imported)
        out.push({f: result.f, re: result.raw_re, im: result.raw_im, colour: cssVar(TRACES[1]), dash: true});
    const fit = ts?.result, n = fit?.fit_f?.length;
    if ($("ts-overlay")?.checked && fit?.ok && n && fit.fit_abs?.length === n && fit.fit_phase_deg?.length === n) {
        const part = trig => fit.fit_abs.map((m, k) => {
            const p = fit.fit_phase_deg[k];
            return Number.isFinite(m) && Number.isFinite(p) ? m * trig(p * Math.PI / 180) : null;
        });
        out.push({f: fit.fit_f, re: part(Math.cos), im: part(Math.sin), colour: cssVar(TRACES[2]), dash: true});
    }
    out.push({f: result.f, re: result.z_re, im: result.z_im, colour: cssVar(TRACES[0]), dash: false, dots: true,
              flags: result.flags.map(b => b & ~SUPPRESSION), main: true, labelled: true});
    return out;
}

function repKeys() { return $("rep").value.split("_"); }
$("rep").addEventListener("change", () => {
    plots.primary.zoom.reset("y");  // other quantities on the two plots' y axes: their views go
    plots.secondary.zoom.reset("y");
    redraw();
});

// The frequency axis's home range: the result's frequencies, a decade from the first where there is one.
function freqHome(f) { return [f[0], f.at(-1) > f[0] ? f.at(-1) : f[0] * 10]; }
// The frequencies a sweep spans on the plots: its first and last points, and while it is partial also the band set
// for the sweep (Start to Stop), so that the axes do not rescale with every point, as on the FRA page
// (impedance_plan.md, Section 9.6).
function sweepHome(r) {
    const home = freqHome(r.f), lo = imp?.cfg?.low_hz, hi = imp?.cfg?.high_hz;
    return r.partial && lo > 0 && hi > lo ? [Math.min(lo, home[0]), Math.max(hi, home[1])] : home;
}

// The frequency axis over `range` (Hz), logarithmic: with 1, 2 and 5 per decade, or under a zoom the lines of
// zoomFrequencyTicks.
function freqAxis(p, range, zoomed) {
    const lo = Math.log10(range[0]), hi = Math.log10(range[1]);
    const x = v => p.pw * (Math.log10(v) - lo) / (hi - lo);
    if (zoomed) {
        for (const [v, label] of zoomFrequencyTicks(range[0], range[1], p.pw / (hi - lo))) p.gridX(x(v), label);
        return x;
    }
    for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
        for (const k of [1, 2, 5]) {
            const v = k * 10 ** d;
            if (v >= 10 ** lo * 0.999 && v <= 10 ** hi * 1.001)
                p.gridX(x(v), logFrequencyLabel(v, p.pw / (hi - lo)));
        }
    return x;
}

// A range at least 0.1 % of the values' size wide (1 % either side), so that a constant quantity, such as the Rs of a
// resistor, draws as a flat line instead of its rounding noise.
function widen(lo, hi) {
    const mag = Math.max(Math.abs(lo), Math.abs(hi));
    if (hi - lo > mag * 1e-3) return [lo, hi];
    const d = mag * 0.01 || 1, mid = (lo + hi) / 2;
    return [mid - d, mid + d];
}

// A linear axis's home range for `values` with an SI prefix: {lo, hi} in base units, rounded out to the grid's step,
// with the prefix's scale s and name and the step in prefixed units.
function linearHome(values, unit, fixed) {
    let lo = fixed ? fixed[0] : Math.min(...values), hi = fixed ? fixed[1] : Math.max(...values);
    if (!values.length && !fixed) { lo = 0; hi = 1; }
    [lo, hi] = widen(lo, hi);
    const [s, pre] = unit && unit !== "°" ? prefixFor(Math.max(Math.abs(lo), Math.abs(hi))) : [1, ""];
    const step = niceStep((hi - lo) / s, 5);
    const a = fixed ? lo / s : Math.floor(lo / s / step) * step, b = fixed ? hi / s : Math.ceil(hi / s / step) * step;
    return {lo: a * s, hi: b * s, s, pre, step};
}

// A linear axis over `range` (base units) on y, or on x with axis "x": the grid of the home range's step and prefix,
// or under a zoom a step and prefix of the view's own. Returns the position function and the unit label.
function linearGrid(p, home, range, zoomed, unit, axis = "y") {
    let s = home.s, pre = home.pre, step = home.step;
    if (zoomed) {
        [s, pre] = unit && unit !== "°" ? prefixFor(Math.max(Math.abs(range[0]), Math.abs(range[1]))) : [1, ""];
        step = niceStep((range[1] - range[0]) / s, 5);
    }
    const a = range[0] / s, b = range[1] / s, size = axis === "x" ? p.pw : p.ph;
    const pos = axis === "x" ? v => size * (v / s - a) / (b - a) : v => size * (b - v / s) / (b - a);
    for (let v = Math.ceil(a / step - 1e-9) * step; v <= b + step / 100; v += step) {
        if (axis === "x") p.gridX(size * (v - a) / (b - a), fmt(v, step));
        else p.gridY(size * (b - v) / (b - a), fmt(v, step));
    }
    return [pos, pre + unit];
}

// A linear y axis for `values` at its home range (the strip chart's).
function linearAxis(p, values, unit, fixed) {
    const home = linearHome(values, unit, fixed);
    return linearGrid(p, home, [home.lo, home.hi], false, unit);
}

// A logarithmic axis's home range for positive values (|Z|): whole decades, {lo, hi} in base units and the decades'
// exponents dlo and dhi.
function logHome(values) {
    const pos = values.filter(v => v > 0);
    const dlo = pos.length ? Math.floor(Math.log10(Math.min(...pos)) + 1e-9) : 0;
    let dhi = pos.length ? Math.ceil(Math.log10(Math.max(...pos)) - 1e-9) : 1;
    if (dhi <= dlo) dhi = dlo + 1;
    return {lo: 10 ** dlo, hi: 10 ** dhi, dlo, dhi};
}

// A logarithmic y axis over `range` (base units): at home the decades, with 2 and 5 between when the span is two
// decades or less; under a zoom the lines of logTicks, labelled with an SI prefix (over a decade or more the 2 and 5
// only where a decade is at least 54 px tall, as Plot.roomY keeps labels 16 px apart; below a third of a decade to the
// linear grid's step).
function logGrid(p, home, range, zoomed, unit) {
    if (!zoomed) {
        const {dlo: lo, dhi: hi} = home;
        const y = v => p.ph * (hi - Math.log10(v)) / (hi - lo);
        for (let d = lo; d <= hi; d++)
            for (const k of hi - lo <= 2 ? [1, 2, 5] : [1]) {
                const v = k * 10 ** d;
                if (Math.log10(v) <= hi + 1e-9) {
                    const [s, pre] = prefixFor(v);
                    p.gridY(y(v), String(Number((v / s).toPrecision(3))) + pre);
                }
            }
        return [y, unit];
    }
    const la = Math.log10(range[0]), lb = Math.log10(range[1]), decades = lb - la;
    const y = v => p.ph * (lb - Math.log10(v)) / (lb - la);
    const step = decades < 0.3 ? linearTicks(range[0], range[1], 5).step : null, roomy = p.ph / decades >= 54;
    for (const v of logTicks(range[0], range[1])) {
        const [s, pre] = prefixFor(v), lead = Math.round(v / 10 ** Math.floor(Math.log10(v) + 1e-10));
        const label = decades >= 1 && !roomy && lead !== 1 ? null :
            step !== null ? fmt(v / s, step / s) + pre : String(Number((v / s).toPrecision(3))) + pre;
        p.gridY(y(v), label);
    }
    return [y, unit];
}

function drawTrace(p, xs, ys, flags, color, dashed, xpos, ypos) {
    const c = p.ctx;
    c.strokeStyle = color;
    c.lineWidth = 1.5;
    c.setLineDash(dashed ? [5, 4] : []);
    c.beginPath();
    let open = false;
    for (let i = 0; i < xs.length; i++) {
        const xv = xs[i], yv = ys[i];
        if (!Number.isFinite(xv) || !Number.isFinite(yv)) { open = false; continue; }
        const X = p.m.l + xpos(xv), Y = p.m.t + ypos(yv);
        if (open) c.lineTo(X, Y); else c.moveTo(X, Y);
        open = true;
    }
    c.stroke();
    c.setLineDash([]);
    if (dashed) return;
    for (let i = 0; i < xs.length; i++) {
        if (!Number.isFinite(xs[i]) || !Number.isFinite(ys[i])) continue;
        const X = p.m.l + xpos(xs[i]), Y = p.m.t + ypos(ys[i]);
        c.beginPath();
        c.arc(X, Y, flags && flags[i] ? 3.5 : 2.6, 0, 2 * Math.PI);
        if (flags && flags[i]) { c.strokeStyle = cssVar("--warning"); c.stroke(); c.strokeStyle = color; }
        else { c.fillStyle = color; c.fill(); }
    }
}

function cursorLine(p, X) {
    const c = p.ctx;
    c.strokeStyle = cssVar("--frame");
    c.lineWidth = 1;
    c.beginPath(); c.moveTo(X + 0.5, p.m.t); c.lineTo(X + 0.5, p.m.t + p.ph); c.stroke();
}

function redraw() { requestDraw("response"); }
$("show-raw").addEventListener("change", redraw);
// Clear: the device's sweep removed from the page and the gateway, after a question (Section 9.4)
$("clear").addEventListener("click", () => {
    if (confirm(result?.imported ? `Clear the imported file ${result.imported.name}? The file itself stays.` :
        "Clear the device's sweep? It is gone unless it was saved or snapshotted."))
        send({action: "clear", role: "device"});
});
function drawResponse() {
    const has = Boolean(result?.f?.length);
    const [k1, k2] = repKeys();
    setText($("primary-title"), NAMES[k1]);
    setText($("secondary-title"), NAMES[k2]);
    // the uncorrected trace, dashed, only while Uncorrected is ticked (off by default; impedance_plan.md, Section 9.4)
    const showRaw = has && $("show-raw").checked && !result.imported;  // a ZMA file has no uncorrected impedance
    const series = {
        abs: [result?.rep.abs, showRaw ? result.raw_re.map((r, i) => Math.hypot(r, result.raw_im[i])) : null],
        phase: [result?.rep.phase_deg, showRaw ? result.raw_re.map((r, i) => Math.atan2(result.raw_im[i], r) * 180 / Math.PI) : null],
        primary: [result?.rep[k1], null],
        secondary: [result?.rep[k2], null],
    };
    const units = {abs: "Ω", phase: "°", primary: UNITS[k1], secondary: UNITS[k2]};
    for (const [name, p] of Object.entries(plots)) {
        if (!p.visible) continue;
        p.begin();
        if (!has) {
            p.frame(name === "nyquist" ? "Re Z (Ω)" : "Hz", name === "nyquist" ? "Im Z (Ω)" : units[name]);
            p.message("No measurement yet");
            put($(name + "-cursor"), "");
            continue;
        }
        const f = result.f;
        // the suppression flag marks a representation's value, not |Z| and its phase (Section 7)
        const flags = name === "primary" || name === "secondary" ? result.flags :
            result.flags.map(b => b & ~SUPPRESSION);
        if (name === "nyquist") { drawNyquist(p); continue; }
        const [main, raw] = series[name];
        const tsOverlay = tsOverlayCurve(name);
        const values = main.concat(raw || [], tsOverlay ? tsOverlay.y : []).filter(Number.isFinite);
        // the view (Section 9.8): the frequencies shared by the four plots, y of this plot alone (|Z| on a log axis)
        const log = name === "abs", yHome = log ? logHome(values) : linearHome(values, units[name]);
        const view = p.zoom.view({x: sweepHome(result), xlog: true, y: [yHome.lo, yHome.hi], ylog: log});
        const xpos = freqAxis(p, view.x, view.xZoomed);
        const [ypos, unit] = log ? logGrid(p, yHome, view.y, view.yZoomed, "Ω") :
            linearGrid(p, yHome, view.y, view.yZoomed, units[name]);
        p.frame("Hz", unit);
        p.clip();
        if (raw) drawTrace(p, f, raw, null, cssVar(TRACES[1]), true, xpos, ypos);
        if (tsOverlay) drawTrace(p, tsOverlay.f, tsOverlay.y, null, cssVar(TRACES[2]), true, xpos, ypos);
        drawTrace(p, f, main, flags, cssVar(TRACES[0]), false, xpos, ypos);
        if (cursor !== null) cursorLine(p, Math.round(p.m.l + xpos(f[cursor])));
        p.unclip();
        const key = name === "abs" ? "abs" : name === "phase" ? "phase_deg" : name === "primary" ? k1 : k2;
        const defaultHint = raw ? (tsOverlay ? "dashed: uncorrected / T/S fit" : "dashed: uncorrected") :
            tsOverlay ? "dashed: T/S fit" : "";  // the fit's overlay named also with Uncorrected off
        put($(name + "-cursor"), cursor !== null ? cursorFrequency(f, cursor) + ": " + quantity(key, result.rep[key][cursor]) +
            (raw ? "  (uncorrected " + quantity(key, raw[cursor]) + ")" : "") + stimulusText(cursor) : defaultHint);
    }
    showCursorTable();
    if (imp) showDefinitions(imp.cfg.mode, imp.used);
}

function drawNyquist(p) {
    const re = result.z_re, im = result.z_im;
    const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);
    // the view (Section 9.8): the real and imaginary parts ranged apart, as at home
    const xHome = linearHome(xs, "Ω"), yHome = linearHome(ys, "Ω");
    const view = p.zoom.view({x: [xHome.lo, xHome.hi], y: [yHome.lo, yHome.hi]});
    const [xpos0, xunit] = linearGrid(p, xHome, view.x, view.xZoomed, "Ω", "x");
    const [ypos, yunit] = linearGrid(p, yHome, view.y, view.yZoomed, "Ω");
    p.frame("Re Z (" + xunit + ")", "Im Z (" + yunit + ")");
    p.clip();
    drawTrace(p, re, im, result.flags.map(b => b & ~SUPPRESSION), cssVar(TRACES[0]), false, xpos0, ypos);
    if (cursor !== null && Number.isFinite(re[cursor]) && Number.isFinite(im[cursor])) {
        const c = p.ctx;
        c.strokeStyle = cssVar("--text");
        c.beginPath();
        c.arc(p.m.l + xpos0(re[cursor]), p.m.t + ypos(im[cursor]), 6, 0, 2 * Math.PI);
        c.stroke();
    }
    p.unclip();
    put($("nyquist-cursor"), cursor !== null ? cursorFrequency(result.f, cursor) + ": " + si(re[cursor], "Ω") + ", " +
        si(im[cursor], "Ω") + " j" + stimulusText(cursor) : "");
}

// The stimulus level the point at index i was measured at, for a sweep made with the automatic level
// (framework_plan.md, Section 143.8; the result's drive_dbfs): ", Stim. -12.5 dBFS", the plots' readouts' last
// part; nothing for a sweep without it.
function stimulusText(i) {
    const v = result?.drive_dbfs?.[i];
    return Number.isFinite(v) ? `, Stim. ${v.toFixed(1)} dBFS` : "";
}

function showCursorTable() {
    const t = $("cursor-table");
    const active = Boolean(result?.f?.length && cursor !== null);
    const i = active ? cursor : 0, r = active ? result.rep : null;
    const names = active ? Object.entries(result.flag_names).filter(([bit]) => result.flags[i] & Number(bit)).map(([, n]) => n) : [];
    const cells = [
        ["Frequency", active ? cursorFrequency(result.f, i) : "-"], ["|Z|", active ? quantity("abs", r.abs[i]) : "-"],
        ["Phase", active ? quantity("phase_deg", r.phase_deg[i]) : "-"],
        ["Rs", active ? quantity("rs", r.rs[i]) : "-"], ["Xs", active ? quantity("xs", r.xs[i]) : "-"],
        ["Cs", active ? quantity("cs", r.cs[i]) : "-"],
        ["Ls", active ? quantity("ls", r.ls[i]) : "-"], ["Rp", active ? quantity("rp", r.rp[i]) : "-"],
        ["Cp", active ? quantity("cp", r.cp[i]) : "-"],
        ["Lp", active ? quantity("lp", r.lp[i]) : "-"], ["Gp", active ? quantity("gp", r.gp[i]) : "-"],
        ["Bp", active ? quantity("bp", r.bp[i]) : "-"],
        ["Q", active ? quantity("q", r.q[i]) : "-"], ["D", active ? quantity("d", r.d[i]) : "-"],
        ["γ²", active && Number.isFinite(result.coherence[i]) ? result.coherence[i].toFixed(4) : "-"],
    ];
    const rows = [];
    for (let k = 0; k < cells.length; k += 3)
        rows.push("<tr>" + cells.slice(k, k + 3).map(([n, v]) => `<td>${n}</td><td class="num">${v}</td>`).join("") + "</tr>");
    const flagsText = !active ? "Move the pointer over a plot." : (names.length ? names.join(", ") : "none");
    const flagsCls = !active ? "small imp-flags-cell" : (names.length ? "status-warning imp-flags-cell" : "imp-flags-cell");
    rows.push(`<tr><td>Flags</td><td colspan="5" class="${flagsCls}" title="${flagsText.replace(/"/g, "&quot;")}">${flagsText}</td></tr>`);
    showIn(t, rows.join(""));
}

function nearestFrequency(p, event) {
    const f = result.f, [f0, f1] = p.zoom.last ? p.zoom.last.x : sweepHome(result);  // the frequencies as drawn
    const lo = Math.log10(f0), hi = Math.log10(f1);
    const target = lo + (event.offsetX - p.m.l) / p.pw * (hi - lo);
    let best = 0;
    for (let i = 1; i < f.length; i++) if (Math.abs(Math.log10(f[i]) - target) < Math.abs(Math.log10(f[best]) - target)) best = i;
    return best;
}
// The step at the pointer: on the complex plane the point nearest it on the screen, on the other plots the nearest
// frequency.
function cursorAt(name, p, event) {
    if (name !== "nyquist") return nearestFrequency(p, event);
    let best = null, bd = Infinity;
    const re = result.z_re, im = result.z_im;
    const xs = re.filter(Number.isFinite), ys = im.filter(Number.isFinite);
    // the axes as drawn (zoomed or not), else the values' extremes
    const last = p.zoom.last;
    const rx = last ? last.x : [Math.min(...xs), Math.max(...xs)], ry = last ? last.y : [Math.min(...ys), Math.max(...ys)];
    for (let i = 0; i < re.length; i++) {
        if (!Number.isFinite(re[i]) || !Number.isFinite(im[i])) continue;
        const dx = (re[i] - rx[0]) / ((rx[1] - rx[0]) || 1) * p.pw + p.m.l - event.offsetX;
        const dy = (ry[1] - im[i]) / ((ry[1] - ry[0]) || 1) * p.ph + p.m.t - event.offsetY;
        const d = dx * dx + dy * dy;
        if (d < bd) { bd = d; best = i; }
    }
    return best;
}
// The cursor follows the pointer until a click pins it; then it stays, through moves and the pointer leaving, so that
// its values can be selected and copied, until another click releases it at the pointer (ui_audit.md, IMP-32).
for (const [name, p] of Object.entries(plots)) {
    p.canvas.addEventListener("pointermove", event => {
        if (!result?.f?.length || pinned) return;
        cursor = cursorAt(name, p, event);
        redraw();
    });
    p.canvas.addEventListener("click", event => {
        if (!result?.f?.length) return;
        cursor = cursorAt(name, p, event);
        pinned = !pinned && cursor !== null;
        redraw();
    });
    p.canvas.addEventListener("pointerleave", () => {
        if (pinned) return;
        cursor = null;
        redraw();
    });
}

function showResult(m) {
    result = m.f?.length ? m : null;
    if (result && cursor !== null && cursor >= result.f.length) cursor = null;
    if (!result || cursor === null) pinned = false;
    showResultInfo();
    redraw();
    showState();
}

// The dwell after the run on the result bar (impedance_plan.md, Section 9.8), as the FRA page's result line gives it:
// one value where every point dwelt the same, the range where the points dwelt by their own frequencies, dwell_ms the
// shortest and dwell_max_ms the longest (framework_plan.md, Section 90); nothing for a sweep whose dwell is not known.
function dwellText(m) {
    if (typeof m.dwell_ms !== "number") return "";
    const lo = Math.round(m.dwell_ms), hi = Math.round(m.dwell_max_ms ?? m.dwell_ms);
    return hi > lo ? ` · ${lo}–${hi} ms/point` : ` · ${lo} ms/point`;
}

// The result bar: the sweep shown, its run, dwell, mode and correction; a partial sweep says how far it has come while
// it measures, and that Save, ZMA and T/S keep the last complete sweep once it stopped (Section 9.6).
function showResultInfo() {
    const info = $("result-info");
    if (result?.partial) {
        const measuring = status.run === result.run &&
            (status.phase === "aligning" || status.phase === "measuring" || status.phase === "analyzing");
        put(info, `Run ${result.run}${dwellText(result)} · ` + (measuring ?
            `measuring: ${result.f.length} of ${status.total || "?"} points` :
            `incomplete: ${result.f.length} points; Save, ZMA and T/S keep the last complete sweep`) +
            ` · ${result.mode} mode · corrected with ` + (result.used.length ? result.used.join(", ") : "no step"));
        return;
    }
    if (result?.imported) {  // a ZMA file (framework_plan.md, Section 169): as written, no correction applied
        put(info, `Imported from ${result.imported.name} at ${clock(result.measured_at)} · ${result.f.length} ` +
            "points · |Z| and phase as the file gives them, no calibration applied");
        return;
    }
    if (result) {
        const t = clock(result.measured_at);
        put(info, `Run ${result.run} at ${t}${dwellText(result)} · ${result.mode} mode · ` +
            `R ${si(result.r.ohm, "Ω", 4)} · corrected with ` +
            (result.used.length ? result.used.join(", ") : "no step") +
            (result.skipped.length ? ` · not used: ${result.skipped.join(", ")}` : "") +
            (result.set_name ? ` · set ${result.set_name}` : ""));
    } else put(info, "Measure the device to see its impedance.");
}

// ---- the spot mode -------------------------------------------------------------------------------------------------

$("spot-start").addEventListener("click", () => {
    if (!numberOk($("spot-f"), imp?.cfg?.spot_hz) || !numberOk($("spot-tau"), imp?.cfg?.spot_tau)) return;
    strip.length = 0;
    send({action: "spot_start", spot_hz: num($("spot-f")), spot_tau: num($("spot-tau"))});
    if (spot) {  // the last run's values are not the new run's: blank until its first reading (IMP-31)
        spotAt = Date.now();
        spotTable(spot, true);
        setClass($("spot-table"), "imp-readout");
        put($("spot-info"), "starting");
        $("spot-info").classList.toggle("status-error", false);
        $("spot-info").classList.toggle("status-warning", false);
    }
});
$("spot-stop").addEventListener("click", () => send({action: "spot_stop"}));
$("strip-q").addEventListener("change", () => requestDraw("strip"));
$("strip-span").addEventListener("change", () => { stripZoom.reset("x"); requestDraw("strip"); });  // its scale control
$("spot-rec").addEventListener("click", () => {  // Start saving / Stop saving: the lock-in's recording (plan Section 57)
    const rec = deviceState?.lockin?.history_recording;
    if (rec === undefined) return;
    send({type: "lockin", history_record: !rec});
});
// Save spot CSV: from the lock-in's recording when it holds spot readings (the gateway reads, corrects and writes it as
// it goes, plan Section 57); otherwise the readings this page kept, as below.
// The Spot reading folds down to its heading and opens again, kept across reloads; x clears the readings shown (the
// chart and this page's CSV of them) and starts the lock-in's mean and spread of the spot again; the recording on
// disk stays (impedance_plan.md, Section 9.5).
const SPOT_FOLD_KEY = "scm:imp-spot-folded";
let spotFolded = false;
try { spotFolded = localStorage.getItem(SPOT_FOLD_KEY) === "1"; } catch (_) {}
function showSpotFold() {
    setClass($("spot-panel"), spotFolded ? "panel imp-spot folded" : "panel imp-spot");
    const b = $("spot-fold");
    b.textContent = spotFolded ? "\u25B8" : "\u25BE";
    b.setAttribute("aria-expanded", spotFolded ? "false" : "true");
    b.title = spotFolded ? "Opens the spot reading: its table and chart" : "Folds the spot reading down to its heading";
    if (!spotFolded) requestDraw("strip");
}
showSpotFold();
$("spot-fold").addEventListener("click", () => {
    spotFolded = !spotFolded;
    try { localStorage.setItem(SPOT_FOLD_KEY, spotFolded ? "1" : "0"); } catch (_) {}
    showSpotFold();
});
$("spot-clear").addEventListener("click", () => {
    strip.length = 0;
    requestDraw("strip");
    send({action: "spot_clear"});
});
$("spot-csv").addEventListener("click", async () => {
    if (deviceState?.lockin?.history_kept) {
        let ok = false;
        try {
            ok = (await fetch("/impedance/spot.csv", {method: "HEAD"})).ok;
        } catch (e) {
            ok = false;
        }
        if (ok) {
            const a = document.createElement("a");
            a.href = "/impedance/spot.csv";
            a.download = "";
            a.click();
            return;
        }
    }
    saveStripCsv();
});
// The spot readings this page kept, as CSV: the time, the frequency, the state, every quantity of Eq. (27) from the
// latest ratio and from its mean over the statistics window, the spread of |Z| and the flags.
function saveStripCsv() {
    if (!strip.length) return;
    const keys = ["abs", "phase_deg", "rs", "xs", "cs", "ls", "gp", "bp", "cp", "lp", "rp", "q", "d"];
    const head = ["time_utc", "time_s", "frequency_hz", "settled", "overload"].concat(
        keys.map(k => k + "_now"), keys.map(k => k + "_mean"), ["abs_spread_ohm", "window_s", "flags"]);
    const v = x => (x === null || x === undefined || !Number.isFinite(x)) ? "" : String(x);
    const lines = strip.map(([t, m]) => [new Date(t * 1000).toISOString(), t.toFixed(3), v(m.freq_hz), m.settled ? 1 : 0,
        m.overload ? 1 : 0].concat(keys.map(k => v(m.now[k])), keys.map(k => v(m.mean[k])),
        [v(m.spread_ohm), v(m.window_s), m.flags]).join(","));
    const settings = imp ? `# impedance spot readings; mode ${imp.cfg.mode}; R ${imp.cfg.r.ohm} ohm; steps used: ` +
        `${imp.used.join(" ") || "none"}; calibration set: ${imp.cfg.set_name || "(not saved)"}` : "# impedance spot readings";
    // the time the file is written, and time zero at 1970-01-01 UTC: time_s holds Unix seconds (interfaces.md,
    // Section 37)
    const url = URL.createObjectURL(new Blob([[settings, ...CsvTime.header(CsvTime.now(), 0), head.join(","), ...lines, ""]
        .join(String.fromCharCode(13, 10))], {type: "text/csv"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = "impedance-spot-" + new Date(strip[0][0] * 1000).toISOString().replace(/[:.]/g, "-").slice(0, 19) + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// The spot readings' table: the latest reading's values, or "-" for each while no data come (blank: true).
function spotTable(m, blank) {
    const rows = [`<colgroup><col class="imp-sc-name"><col class="imp-sc-val"><col class="imp-sc-val"><col class="imp-sc-extra"></colgroup>` +
                  `<tr><td></td><td class="num">now</td><td class="num">mean</td><td></td></tr>`];
    for (const k of ["abs", "phase_deg", "rs", "xs", "cs", "ls", "rp", "cp", "lp", "q", "d"]) {
        const extra = k === "abs" && m.spread_ohm !== null && !blank ? "± " + si(m.spread_ohm, "Ω", 3) : "";
        rows.push(`<tr><td>${NAMES[k]}</td><td class="num">${blank ? "-" : quantity(k, m.now[k])}</td>` +
                  `<td class="num">${blank ? "-" : quantity(k, m.mean[k])}</td><td class="num">${extra}</td></tr>`);
    }
    showIn($("spot-table"), rows.join(""));
}
// The heading of the latest reading: its frequency, its state, the window and the flags.
function spotText(m) {
    const names = Object.entries(result?.flag_names || FLAG_NAMES).filter(([bit]) => m.flags & Number(bit)).map(([, n]) => n);
    const state = m.ref_missing ? "no tone" : m.overload ? "input overload" : m.settled ? "settled" : "settling";
    return `${hz(m.freq_hz)}, ${state}, mean over ${m.window_s} s` + (names.length ? `, flags: ${names.join(", ")}` : "");
}

let spotAt = 0;  // when the latest spot reading came (ms since 1970), for the stale marks
function showSpot(m) {
    spot = m;
    spotAt = Date.now();
    // a reading before the lock-in settled (99 % of a step, 10 time constants of its 4 poles) is discarded: not in
    // the strip chart nor the CSV, and the table shows "-" while it settles (impedance_plan.md, Section 9.4)
    if (m.settled) strip.push([m.time, m]);
    while (strip.length && strip[0][0] < m.time - KEEP_S) strip.shift();
    spotTable(m, !m.settled);
    setClass($("spot-table"), "imp-readout");
    // the heading keeps the classes impedance.html gives it (shrink cuts it with an ellipsis instead of pushing Span and
    // Save CSV aside); the full text is its title
    const info = $("spot-info"), bad = m.overload || m.ref_missing;
    put(info, spotText(m));
    info.classList.toggle("status-error", Boolean(bad));
    info.classList.toggle("status-warning", !bad && !m.settled);
    $("spot-panel").hidden = false;
    requestDraw("strip");
}

// The spot panel's values are never shown as live when they are not (interfaces.md, Section 8.3; ui_audit.md,
// IMP-31): after Stop the last reading stays, in the disabled text colour, its heading saying that it stopped and when
// the reading came; while the gateway is not reachable, or the spot mode runs and no reading has come for 3 s, every
// value reads "-" and the heading says since when and why, in the error colour.
const SPOT_STALE_MS = 3000;
function showSpotState() {
    if (!spot) return;
    const info = $("spot-info"), at = clock(spotAt / 1000);
    const lost = socket?.readyState !== WebSocket.OPEN || !deviceState;
    const stopped = !lost && imp && !imp.spot.on;
    const late = !lost && !stopped && Date.now() - spotAt > SPOT_STALE_MS;
    if (!lost && !stopped && !late) return;  // live: showSpot wrote it
    spotTable(spot, !stopped || !spot.settled);  // a reading that never settled is not shown (Section 9.4)
    setClass($("spot-table"), "imp-readout" + (stopped ? " imp-stale" : ""));
    put(info, stopped ? `stopped; the last reading came at ${at}: ${spotText(spot)}` :
        `no data since ${at}` + (lost ? ": the gateway is not reachable" : ""));
    info.classList.toggle("status-error", !stopped);
    info.classList.toggle("status-warning", false);
}

function drawStrip() {
    const p = stripPlot;
    if (!p.visible) return;
    const key = $("strip-q").value;
    p.begin();
    // The time drawn (Section 9.8): it streams, so it is kept in absolute time, ending at the newest reading of the
    // quantity; while x is zoomed the view stays and the chart stops following. Another quantity drops the y view (the
    // span list the x view).
    if (stripKey !== null && stripKey !== key) stripZoom.reset("y");
    stripKey = key;
    const span = stripSpan();
    let newest = null;
    for (let i = strip.length - 1; i >= 0 && newest === null; i--) if (Number.isFinite(strip[i][1].now[key])) newest = strip[i][0];
    if (newest === null) { p.frame("s", UNITS[key]); p.message("No reading yet"); return; }
    const [t0, t1] = stripZoom.group.x || [newest - span, newest];
    const pts = strip.filter(([t, m]) => Number.isFinite(m.now[key]) && t >= t0 && t <= t1).map(([t, m]) => [t, m.now]);
    if (!pts.length) { p.frame("s", UNITS[key]); p.message("No reading in the time shown"); return; }
    // the view: that time, and the range of the readings in it unless zoomed
    const yHome = linearHome(pts.map(([, q]) => q[key]), UNITS[key]);
    const view = stripZoom.view({x: [newest - span, newest], y: [yHome.lo, yHome.hi]});
    const [x0, x1] = view.x, w = x1 - x0;
    const x = t => p.pw * (t - x0) / w;
    const dt = niceStep(w, 6);
    // the labels are the seconds before the newest reading, on the multiples of the step in the time drawn
    for (let s = Math.ceil((x0 - newest) / dt - 1e-9) * dt; s <= x1 - newest + dt * 1e-9; s += dt)
        p.gridX(x(newest + s), fmt(s, dt));
    const [ypos, unit] = linearGrid(p, yHome, view.y, view.yZoomed, UNITS[key]);
    p.frame("s", unit);
    p.clip();
    const c = p.ctx;
    c.strokeStyle = cssVar(TRACES[0]);
    c.lineWidth = 1.5;
    c.beginPath();
    pts.forEach(([t, q], i) => (i ? c.lineTo : c.moveTo).call(c, p.m.l + x(t), p.m.t + ypos(q[key])));
    c.stroke();
    p.unclip();
}

// ---- Loudspeaker Thiele-Small parameters (Section 49; interfaces.md, Section 13.2) ----------------------------------

function sendTs(m) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: "impedance_ts", ...m}));
}
function optNum(el) {
    const s = String(el.value ?? "").trim();
    if (!s) return null;
    const v = Number(s);
    return Number.isFinite(v) && v > 0 ? v : null;
}
function setOptVal(el, v) {
    if (focused(el)) return;
    const next = v === null || v === undefined || !Number.isFinite(Number(v)) ? "" : String(v);
    if (String(el.value) !== next) el.value = next;
}
function tsOverlayCurve(plotName) {
    if ((plotName !== "abs" && plotName !== "phase") || !$("ts-overlay")?.checked) return null;
    const r = ts?.result;
    if (!r?.ok || !r.fit_f?.length) return null;
    const y = plotName === "abs" ? r.fit_abs : r.fit_phase_deg;
    return y?.length === r.fit_f.length ? {f: r.fit_f, y} : null;
}
function tsSweepText(sw) {
    if (!sw) return "not captured";
    const when = ago(sw.measured_at);
    const range = Number.isFinite(sw.f_lo) && Number.isFinite(sw.f_hi) ? `, ${hz(sw.f_lo)}–${hz(sw.f_hi)}` : "";
    const what = sw.imported ? `imported ${sw.imported}` : `run ${sw.run}`;  // a ZMA file by its name (Section 169)
    return `${what}${when ? " (" + when + ")" : ""}, ${sw.points} pts${range}`;
}
function tsFmt(v, unit, digits = 4) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "-";
    if (unit === "dB" || unit === "%" || unit === "") return v.toPrecision(digits) + (unit ? " " + unit : "");
    return v.toPrecision(digits) + " " + unit;
}
function showTs() {
    const method = ts?.cfg?.method || $("ts-method")?.value || "free";
    const fitMode = ts?.cfg?.fit_mode || $("ts-fit")?.value || "model";
    if (ts?.cfg) {
        setVal($("ts-method"), method);
        setVal($("ts-fit"), fitMode);
        setOptVal($("ts-re"), ts.cfg.re_ohm);
        setOptVal($("ts-dd"), ts.cfg.diameter_mm);
        setOptVal($("ts-sd"), ts.cfg.sd_cm2);
        setOptVal($("ts-mass"), ts.cfg.added_mass_g);
        setOptVal($("ts-vb"), ts.cfg.box_volume_l);
    }
    const isMass = method === "mass", isBox = method === "box";
    $("ts-mass").hidden = $("ts-mass-label").hidden = !isMass;
    $("ts-vb").hidden = $("ts-vb-label").hidden = !isBox;
    $("ts-loaded-row").hidden = !(isMass || isBox);
    put($("ts-loaded-name"), isBox ? "Closed box" : "Added mass");

    const hasSweep = Boolean(result?.f?.length) && !result.partial;  // T/S captures a complete sweep (Section 9.6)
    $("ts-cap-free").disabled = !hasSweep;
    $("ts-cap-loaded").disabled = !hasSweep;
    $("ts-clr-free").disabled = !ts?.free;
    $("ts-clr-loaded").disabled = !ts?.loaded;
    put($("ts-free-status"), tsSweepText(ts?.free));
    put($("ts-loaded-status"), tsSweepText(ts?.loaded));

    const r = ts?.result;
    $("ts-csv").disabled = !Boolean(r?.ok);
    const kind = ts?.level === "error" || ts?.level === "warning" ? ts.level : null;
    const msgText = ts?.message || "";
    const msgTitle = r?.warnings?.length ? r.warnings.join("\n") : msgText;
    showLine($("ts-message"), msgText, kind, "small msg-line-2");
    if ($("ts-message").title !== msgTitle) $("ts-message").title = msgTitle;

    const ok = Boolean(r?.ok);
    const cells = [
        ["Re", ok ? tsFmt(r.re_ohm, "Ω", 4) : "-"], ["fs", ok ? tsFmt(r.fs_hz, "Hz", 4) : "-"],
        ["Zmax", ok ? tsFmt(r.zmax_ohm, "Ω", 4) : "-"], ["Qms", ok ? tsFmt(r.qms, "", 4) : "-"],
        ["Qes", ok ? tsFmt(r.qes, "", 4) : "-"], ["Qts", ok ? tsFmt(r.qts, "", 4) : "-"],
        ["Le", ok ? tsFmt(r.le_mh, "mH", 4) : "-"], ["Le (1 kHz)", ok ? tsFmt(r.le_1k_mh, "mH", 4) : "-"],
        ["EBP", ok ? tsFmt(r.ebp_hz, "Hz", 4) : "-"], ["Fit RMS", ok ? tsFmt(r.rms_error_pct, "%", 3) : "-"],
    ];
    if (ok && r.used_lr2) cells.push(["L2", tsFmt(r.l2_mh, "mH", 3)], ["R2", tsFmt(r.r2_ohm, "Ω", 3)]);
    if (isMass || isBox || (ok && r.tier >= 2)) {
        cells.push(
            [isBox ? "fc" : "fs'", ok ? tsFmt(r.fs_loaded_hz, "Hz", 4) : "-"],
            ["Sd", ok ? tsFmt(r.sd_cm2, "cm²", 4) : "-"],
            ["Mms", ok ? tsFmt(r.mms_g, "g", 4) : "-"],
            ["Cms", ok ? tsFmt(r.cms_mm_per_n, "mm/N", 4) : "-"],
            ["Rms", ok ? tsFmt(r.rms_kg_per_s, "kg/s", 4) : "-"],
            ["Vas", ok ? tsFmt(r.vas_l, "L", 4) : "-"],
            ["Bl", ok ? tsFmt(r.bl_tm, "T·m", 4) : "-"],
            ["η0", ok ? tsFmt(r.eta0_pct, "%", 3) : "-"],
            ["SPL 1 W", ok ? tsFmt(r.spl_1w_db, "dB", 4) : "-"],
            ["SPL 2.83 V", ok ? tsFmt(r.spl_283v_db, "dB", 4) : "-"],
        );
        if (ok && Number.isFinite(r.compliance_shift_pct)) {
            cells.push(["ΔCms", (r.compliance_shift_pct >= 0 ? "+" : "") + r.compliance_shift_pct.toFixed(1) + " %"], ["", ""]);
        }
    }
    const rows = [];
    for (let k = 0; k < cells.length; k += 2) {
        const [n1, v1] = cells[k], [n2, v2] = cells[k + 1] || ["", ""];
        rows.push(`<tr><td>${n1}</td><td class="num" title="${esc(v1)}">${esc(v1)}</td>` +
                  `<td>${n2}</td><td class="num" title="${esc(v2)}">${esc(v2)}</td></tr>`);
    }
    showIn($("ts-table"), rows.join(""));
}
$("ts-method").addEventListener("change", () => { showTs(); sendTs({action: "settings", method: $("ts-method").value}); });
$("ts-fit").addEventListener("change", () => sendTs({action: "settings", fit_mode: $("ts-fit").value}));
$("ts-re").addEventListener("change", () => sendTs({action: "settings", re_ohm: optNum($("ts-re"))}));
$("ts-dd").addEventListener("change", () => {
    const v = optNum($("ts-dd"));
    if (v !== null) $("ts-sd").value = "";
    sendTs({action: "settings", diameter_mm: v, sd_cm2: v !== null ? null : optNum($("ts-sd"))});
});
$("ts-sd").addEventListener("change", () => {
    const v = optNum($("ts-sd"));
    if (v !== null) $("ts-dd").value = "";
    sendTs({action: "settings", sd_cm2: v, diameter_mm: v !== null ? null : optNum($("ts-dd"))});
});
$("ts-mass").addEventListener("change", () => sendTs({action: "settings", added_mass_g: optNum($("ts-mass"))}));
$("ts-vb").addEventListener("change", () => sendTs({action: "settings", box_volume_l: optNum($("ts-vb"))}));
$("ts-overlay").addEventListener("change", () => redraw());
$("ts-cap-free").addEventListener("click", () => sendTs({action: "capture_free"}));
$("ts-cap-loaded").addEventListener("click", () => sendTs({action: "capture_loaded"}));
$("ts-clr-free").addEventListener("click", () => sendTs({action: "clear_free"}));
$("ts-clr-loaded").addEventListener("click", () => sendTs({action: "clear_loaded"}));
$("ts-csv").addEventListener("click", () => download("/impedance/ts.csv"));
try {
    const det = $("ts-details");
    if (localStorage.getItem("scm:imp-ts-open") === "1") det.open = true;
    det.addEventListener("toggle", () => { try { localStorage.setItem("scm:imp-ts-open", det.open ? "1" : "0"); } catch (_) {} });
} catch (_) {}

// ---- the connection ------------------------------------------------------------------------------------------------

function connect() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(protocol + "//" + location.host + "/ws");
    (globalThis.scmSockets ||= []).push(socket);  // the header listens for the state on this connection (header.js)
    socket.addEventListener("open", () => socket.send(JSON.stringify({
        type: "views", impedance: true, scope: false, spectrum: false, spectrogram: false, readout: false,
    })));
    socket.addEventListener("message", event => {
        if (typeof event.data !== "string") return;
        const m = JSON.parse(event.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        else if (m.type === "state") {
            deviceState = m;
            imp = m.impedance || null;
            showState();
        } else if (m.type === "impedance_result") showResult(m);
        else if (m.type === "impedance_status") showStatus(m);
        else if (m.type === "impedance_spot") showSpot(m);
        else if (m.type === "impedance_ts") { ts = m; showTs(); redraw(); }
    });
    socket.addEventListener("close", () => {
        deviceState = null;
        showState();
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        setTimeout(connect, 1000);
    });
}

buildSteps();
drawSchematic("series");
$("schematic").dataset.mode = "series";
for (const l of [["r-label", "r"], ["std-label", "std"], ["u1-label", "u1"], ["u2-label", "u2"]])
    $(l[0]).innerHTML = IMPEDANCE_MATH.labels[l[1]];
showTs();
redraw();
connect();
setInterval(() => { if (imp) showCalibration(); if (ts) showTs(); }, 5000);  // the steps' ages
setInterval(showSpotState, 1000);  // a spot reading that stops coming is marked (IMP-31)
