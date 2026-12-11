// The Filters page (notes/framework/interfaces.md, Section 20.5; framework_plan.md, Section 27): the input filter's
// high-pass and low-pass, set here, designed by the gateway (SciPy) and run by the engine ahead of the scope, the
// spectrum and the meters. The page sends the settings being edited as a preview at most ten times a second and draws
// what the gateway answers (message "filter_view"): the applied filter solid, the edited one dashed, as magnitude and
// phase against log frequency, and on request the group delay, the impulse response and the step response. Apply
// loads the edited filter into the engine; a corner can be dragged on the magnitude plot.
"use strict";

const $ = id => document.getElementById(id);
const SIDES = ["highpass", "lowpass"];
const DESCRIPTIONS = {
    butterworth: "The flattest passband for its order, with a monotonic response; a step overshoots (16 % at order 8, " +
        "more near half the sample rate). The usual band limit of an audio analyser.",
    bessel: "The analog Bessel imitated by the bilinear transform: a nearly constant delay well below the sample rate, " +
        "but with its corner near a quarter of the sample rate a step overshoots far more than the analog Bessel's " +
        "(12 % at 20 kHz and 96 kHz, against 0.3 %). Its stopband is deep.",
    bessel_step: "Low-pass only: the analog Bessel made step-invariant, so that its step response equals the analog " +
        "Bessel's at every sample (0.34 % overshoot at order 8) at any corner. Its stopband is as gentle as the analog " +
        "filter's, about 14 dB down at twice the corner for order 8.",
    gaussian: "Low-pass only: a linear-phase FIR of Gaussian shape, with no overshoot and a constant delay. Its " +
        "stopband is gentle; at most 255 taps, so its corner must be at least about the sample rate over 240.",
};
let ws = null, state = null, view = null, ready = false, timer = 0, drag = null, hoverF = null, lastSent = 0;
let viewsReceived = 0;  // plot messages so far (for the checks)

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        return true;
    }
    ownMsg = "the gateway is not reachable; the last change was not sent";
    showMsg();
    return false;
}

// ---- the settings in the form -----------------------------------------------------------------------------------------
function sideSettings(side) {
    return {on: $(`f-${side}-on`).checked, type: $(`f-${side}-type`).value,
            order: parseInt($(`f-${side}-order`).value, 10) || 1, corner_hz: parseFloat($(`f-${side}-corner`).value)};
}

function channels() {
    return $("f-same").checked ? null : [parseInt($("f-channel").value, 10) || 0];
}

function settings() {
    const s = {highpass: sideSettings("highpass"), lowpass: sideSettings("lowpass")};
    const ch = channels();
    if (ch) s.channels = ch;
    return s;
}

function setForm(cfg) {
    for (const side of SIDES) {
        const c = (cfg && cfg[side]) || {};
        if ("on" in c) $(`f-${side}-on`).checked = !!c.on;
        if (c.type && [...$(`f-${side}-type`).options].some(o => o.value === c.type)) $(`f-${side}-type`).value = c.type;
        if (c.order) $(`f-${side}-order`).value = String(c.order);
        if (c.corner_hz) $(`f-${side}-corner`).value = String(+c.corner_hz.toPrecision(6));
        sideControls(side);
    }
}

function sideControls(side) {
    const on = $(`f-${side}-on`).checked, type = $(`f-${side}-type`).value;
    $(`f-${side}-type`).disabled = !on;
    $(`f-${side}-order`).disabled = !on || type === "gaussian";
    $(`f-${side}-corner`).disabled = !on;
    $(`f-${side}-desc`).textContent = DESCRIPTIONS[type] || "";
}

function timeWanted() {
    return $("f-show-impulse").checked || $("f-show-step").checked;
}

// The corners of the sides that are on, checked before a preview or Apply is sent (interfaces.md, Section 8.3): an
// empty corner, or one outside 0.1 Hz to 0.45 times the sample rate, is named with its range on the reply line and
// nothing is sent, so that the gateway does not design its default corner (20 Hz or 20 kHz) in its place.
const CORNER_NAMES = {highpass: "High-pass corner", lowpass: "Low-pass corner"};
let ownMsg = "";  // the page's own refusal, on the reply line until the corners are right again

function sampleRate() {
    if (view && view.fs > 0) return view.fs;
    if (state && state.filter && state.filter.fs > 0) return state.filter.fs;
    return state && state.input && state.input.rate > 0 ? state.input.rate : 0;
}

function cornerProblems() {
    const lim = state && state.filter && state.filter.limits ? state.filter.limits
                                                             : {min_corner_hz: 0.1, max_corner_fs: 0.45};
    const fs = sampleRate(), top = fs > 0 ? lim.max_corner_fs * fs : Infinity;
    const range = fs > 0 ? `${lim.min_corner_hz} Hz to ${+top.toPrecision(6)} Hz` : `at least ${lim.min_corner_hz} Hz`;
    const out = [];
    for (const side of SIDES) {
        if (!$(`f-${side}-on`).checked) continue;
        const text = String($(`f-${side}-corner`).value).trim(), v = Number(text);
        if (text === "" || !isFinite(v) || v < lim.min_corner_hz || v > top) out.push(`${CORNER_NAMES[side]}: ${range}`);
    }
    return out.join("; ");
}

// Whether the gateway's reply to Apply or All off is a refusal (input_filter.cpp: filter_apply, load_channel and the
// design's problems: "no engine or no input", "refused: …", "switching off refused: …", "a section was refused: …",
// "the low-pass corner must lie above the high-pass corner", "the Gaussian FIR needs a corner of at least 201 Hz at
// this rate (255 taps)", "the high-pass cannot be designed", "no step-invariant Bessel low-pass …", "more sections than
// the engine holds", "the design is not stable", "input 1: the filter and the equaliser need more than 16 sections").
// Its plain confirmations, "applied: …" and "no filter", alone or one per input, are not shown (interfaces.md, Section
// 8.3; ui_audit.md, FLT-4, FLT-5).
const FILTER_REFUSED = /refused|must|cannot|no engine|more than|more sections|not stable|needs a corner|no step-invariant/;
const filterRefused = t => !!t && (!/^(applied: |no filter$)/.test(t) || FILTER_REFUSED.test(t));

// The reply line, in the error colour: the page's own refusal; or else a request of this page's that the gateway could
// not understand (ui_audit.md, SHR-6) and the gateway's refusal of this page's own Apply or All off (FLT-6), each only
// when the state's replies name this page (replies.js).
function showMsg() {
    const own = (t, path) => (t && ScmReplies.mine(state, path) ? t : "");
    const request = own(state && state.request_message, "request_message");
    const reply = own(state && state.filter && state.filter.message, "filter.message");
    const text = ownMsg || [request, filterRefused(reply) ? reply : ""].filter(Boolean).join(" ");
    setText($("f-msg"), text);
    $("f-msg").title = text;
    $("f-msg").className = "small" + (text ? " status-error" : "");
}

// Whether the corners may be sent; if not, the reply line names them.
function cornersOk() {
    ownMsg = cornerProblems();
    showMsg();
    return !ownMsg;
}

// A preview at once, then at most every 100 ms while settings change or a corner is dragged, and once more after the
// last change, so that the plots follow a drag as it happens.
function schedulePreview() {
    clearTimeout(timer);
    const go = () => {
        lastSent = performance.now();
        if (!cornersOk()) return;
        send({type: "filter", action: "preview", time: timeWanted(), ...settings()});
    };
    const wait = 100 - (performance.now() - lastSent);
    if (wait <= 0) go();
    else timer = setTimeout(go, wait);
}

function appliedCfg() {
    const ch = channels() ? channels()[0] : 0;
    const f = state && state.filter;
    const c = f && f.channels && f.channels[String(ch)];
    return c ? c.cfg : {highpass: {on: false}, lowpass: {on: false}};
}

// ---- messages ---------------------------------------------------------------------------------------------------------
function setup(m) {
    const f = m.filter;
    for (const side of SIDES) {
        const sel = $(`f-${side}-type`);
        sel.innerHTML = "";
        for (const t of f.side_types[side]) sel.add(new Option(f.types[t], t));
        const ord = $(`f-${side}-order`);
        ord.innerHTML = "";
        for (let n = 1; n <= f.limits.max_order; n++) ord.add(new Option(String(n), String(n)));
    }
    $("f-highpass-order").value = "4";
    $("f-lowpass-order").value = "8";
    const pre = $("f-preset");
    for (const [k, label] of Object.entries(f.presets)) pre.add(new Option(label, k));
    setForm(appliedCfg());
    ready = true;
    schedulePreview();
}

function showState(m) {
    state = m;
    globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only (header.js)
    if (!m.filter) return;
    if (!ready) setup(m);
    const nch = m.input ? m.input.channels : 0;
    const sel = $("f-channel");
    if (sel.options.length !== nch) {
        const keep = sel.value;
        sel.innerHTML = "";
        for (let c = 0; c < nch; c++) sel.add(new Option(`Input ${c + 1}`, String(c)));
        if (keep && +keep < nch) sel.value = keep;
    }
    const f = m.filter;
    showApplied();
    const eng = Object.values(f.engine || {});
    let e = "";
    if (eng.some(c => c.other_rate)) e = "Set for another sample rate: off until the gateway designs it again.";
    else if (f.active && eng.some(c => c.set && !c.settled)) e = "Settling after the last change.";
    else if (f.active && eng.some(c => c.set)) e = "Running in the engine; the lock-in reads the unfiltered input.";
    setText($("f-engine"), e);
    $("f-engine").title = e;
    showMsg();
    showDiff();
}

// The filter in force: while the same filter is edited for every channel, the gateway's summary of all of them
// ("Applied: …", or "different on each channel"); while one channel is chosen, that channel's, as the readouts and
// the plots show it ("Input 2: …"; ui_audit.md, FLT-18).
function showApplied() {
    const f = state && state.filter;
    if (!f) return;
    let text = "Applied: " + f.summary;
    if (!$("f-same").checked) {
        const ch = channels()[0], c = f.channels && f.channels[String(ch)];
        text = `Input ${ch + 1}: ` + (c ? c.summary || "-" : "no filter");
    }
    setText($("f-applied"), text);
    $("f-applied").title = text;
}

function showDiff() {
    const a = view && view.applied ? view.applied.cfg : appliedCfg();
    const p = view && view.preview ? view.preview.cfg : null;
    const norm = c => JSON.stringify(SIDES.map(s => c && c[s] && c[s].on ? [c[s].type, c[s].order, +c[s].corner_hz] : null));
    // the line keeps its room while the settings match (visibility, not hidden), so that nothing below it moves
    $("f-diff").style.visibility = !p || norm(a) === norm(p) ? "hidden" : "";
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    ws.onopen = () => {
        send({type: "views", scope: false, spectrum: false, spectrogram: false, filter: true});
        if (ready) schedulePreview();
    };
    ws.onmessage = ev => {
        if (typeof ev.data !== "string") return;
        const m = JSON.parse(ev.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        else if (m.type === "state") showState(m);
        else if (m.type === "filter_view") { view = m; viewsReceived++; showDiff(); draw(); }
    };
    ws.onclose = () => {
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}

// ---- plots ------------------------------------------------------------------------------------------------------------
const P = {mag: new Plot($("f-mag"), 16, () => draw()), phase: new Plot($("f-phase"), 16, () => draw()),
           gd: new Plot($("f-gd"), 16, () => draw()), imp: new Plot($("f-imp"), 16, () => draw()),
           step: new Plot($("f-step"), 16, () => draw())};

function traces() {
    const out = [];
    if (view && view.applied && view.applied.plots) out.push({p: view.applied.plots, color: cssVar("--ch1"), dash: []});
    if (view && view.preview && view.preview.plots) out.push({p: view.preview.plots, color: cssVar("--ch2"), dash: [6, 4]});
    return out;
}

function freqAxis() {
    const tr = traces();
    const fmin = tr.length ? Math.min(...tr.map(t => t.p.f[0])) : 1;
    return freqAxisOf(true, view ? view.fs : 48000, 0, fmin);
}

function line(Pl, xs, ys, X, Y, color, dash) {
    const c = Pl.ctx;
    c.strokeStyle = color;
    c.lineWidth = 1.5;
    c.setLineDash(dash);
    c.beginPath();
    let pen = false;
    for (let i = 0; i < xs.length; i++) {
        if (ys[i] === null || !isFinite(ys[i])) { pen = false; continue; }
        const x = Pl.m.l + X(xs[i]), y = Pl.m.t + Y(ys[i]);
        if (pen) c.lineTo(x, y); else c.moveTo(x, y);
        pen = true;
    }
    c.stroke();
    c.setLineDash([]);
}

function corners() {  // the corners being edited, for the cursors
    const out = [];
    for (const side of SIDES)
        if ($(`f-${side}-on`).checked) out.push({side, f: parseFloat($(`f-${side}-corner`).value)});
    return out;
}

function drawFreqPlot(Pl, key, yUnit, range, transform, yTicks) {
    if (!Pl.visible) return;
    Pl.begin();
    const ax = freqAxis();
    const X = f => ax.frac(f) * Pl.pw;
    const tr = traces();
    const vals = tr.flatMap(t => t.p[key].map(transform)).filter(v => v !== null && isFinite(v));
    const r = range(vals);
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    for (const t of ax.ticks) Pl.gridX(X(t.f), t.label);
    for (const t of yTicks(r)) Pl.gridY(Y(t.v), t.label);
    Pl.clip();
    for (const t of tr) line(Pl, t.p.f, t.p[key].map(transform), X, Y, t.color, t.dash);
    const c = Pl.ctx;
    c.strokeStyle = cssVar("--marker");
    c.lineWidth = 1;
    for (const k of corners()) {
        const x = Math.round(Pl.m.l + X(k.f)) + 0.5;
        c.beginPath(); c.moveTo(x, Pl.m.t); c.lineTo(x, Pl.m.t + Pl.ph); c.stroke();
    }
    if (hoverF !== null) {
        const x = Math.round(Pl.m.l + X(hoverF)) + 0.5;
        c.setLineDash([2, 3]);
        c.beginPath(); c.moveTo(x, Pl.m.t); c.lineTo(x, Pl.m.t + Pl.ph); c.stroke();
        c.setLineDash([]);
    }
    Pl.unclip();
    Pl.frame("Hz", yUnit);
    if (!tr.length) Pl.message("no filter");
}

function linTicks(r, n) {
    const st = niceStep(r.hi - r.lo, n);
    const out = [];
    for (let v = Math.ceil(r.lo / st) * st; v <= r.hi + 1e-9 * st; v += st) out.push({v, label: fmt(v, st)});
    return out;
}

function wrap(d) {
    return $("f-wrap").checked && d !== null ? ((d + 180) % 360 + 360) % 360 - 180 : d;
}

// Time along the bottom, in seconds, milliseconds or microseconds; the same instants in samples along the top.
function drawTimePlot(Pl, tKey, yKey, log, yUnit) {
    if (!Pl.visible) return;
    Pl.m.t = 34;  // room for the samples axis above the plot area
    Pl.begin();
    const tr = traces().filter(t => t.p[tKey]);
    if (!tr.length) { Pl.frame("s", yUnit); Pl.message("no time response"); return; }
    let t0 = Infinity, t1 = 0, lo = Infinity, hi = -Infinity;
    for (const t of tr) {
        t0 = Math.min(t0, t.p[tKey][0] || 1e-9); t1 = Math.max(t1, t.p[tKey][t.p[tKey].length - 1]);
        for (const v of t.p[yKey]) if (v !== null) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    }
    const pad = 0.08 * (hi - lo || 1);
    const r = {lo: lo - pad, hi: hi + pad};
    const X = log ? (s => (Math.log10(Math.max(s, t0)) - Math.log10(t0)) / (Math.log10(t1) - Math.log10(t0)) * Pl.pw)
                  : (s => s / t1 * Pl.pw);
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    if (log) {
        for (let d = Math.ceil(Math.log10(t0)); d <= Math.floor(Math.log10(t1)); d++) {
            const s = Math.pow(10, d);
            Pl.gridX(X(s), s >= 1 ? `${s} s` : s >= 1e-3 ? `${s * 1e3} ms` : `${+(s * 1e6).toPrecision(3)} µs`);
        }
    } else {
        const st = niceStep(t1 * 1e3, 6);
        for (let ms = 0; ms <= t1 * 1e3 + 1e-9; ms += st) Pl.gridX(X(ms / 1e3), fmt(ms, st));
    }
    for (const t of linTicks(r, 5)) Pl.gridY(Y(t.v), t.label);
    Pl.clip();
    for (const t of tr) line(Pl, t.p[tKey], t.p[yKey], X, Y, t.color, t.dash);
    Pl.unclip();
    Pl.frame(log ? "" : "ms", "");
    samplesAxis(Pl, X, t0, t1, log, yUnit);
}

function samplesAxis(Pl, X, t0, t1, log, yUnit) {
    const fs = view ? view.fs : 0;
    if (!(fs > 0)) return;
    const c = Pl.ctx;
    c.fillStyle = cssVar("--text2");
    c.strokeStyle = cssVar("--frame");
    c.textBaseline = "bottom";
    const tick = (n, label) => {
        const x = Math.round(Pl.m.l + X(n / fs)) + 0.5;
        c.beginPath(); c.moveTo(x, Pl.m.t); c.lineTo(x, Pl.m.t - 4); c.stroke();
        c.textAlign = "center";
        c.fillText(label, x, Pl.m.t - 5);
    };
    if (log) {
        for (let d = Math.ceil(Math.log10(t0 * fs)); d <= Math.floor(Math.log10(t1 * fs)); d++) {
            const n = Math.pow(10, d);
            tick(n, n >= 1e6 ? `${n / 1e6}M` : n >= 1e3 ? `${n / 1e3}k` : String(n));
        }
    } else {
        const st = Math.max(1, niceStep(t1 * fs, 6));
        for (let n = 0; n <= t1 * fs + 1e-9; n += st) tick(n, String(Math.round(n)));
    }
    c.textAlign = "right";
    c.fillText("samples", Pl.m.l + Pl.pw, Pl.m.t - 18);
    c.textAlign = "left";
    c.fillText(yUnit, Pl.m.l, Pl.m.t - 18);
}

function draw() {
    $("f-gd-panel").hidden = !$("f-show-gd").checked;
    $("f-imp-panel").hidden = !$("f-show-impulse").checked;
    $("f-step-panel").hidden = !$("f-show-step").checked;
    drawFreqPlot(P.mag, "mag_db", "dB", vals => {
        const lo = vals.length ? Math.max(Math.min(...vals), -160) : -100;
        return {lo: Math.min(-40, Math.floor(lo / 20) * 20), hi: 10};
    }, v => v, r => linTicks(r, 6));
    drawFreqPlot(P.phase, "phase_deg", "degrees", vals => {
        if (!vals.length) return {lo: -180, hi: 180};
        return {lo: Math.floor(Math.min(...vals) / 90) * 90 - 10, hi: Math.ceil(Math.max(...vals) / 90) * 90 + 10};
    }, wrap, r => linTicks(r, 6));
    // the delay on a logarithmic axis, its ticks labelled in s, ms and µs (ui_audit.md, FLT-20)
    drawFreqPlot(P.gd, "group_delay_s", "s, log scale", vals => {
        const pos = vals.filter(v => v > -20);
        if (!pos.length) return {lo: -6, hi: 0};
        return {lo: Math.floor(Math.min(...pos)) - 0.2, hi: Math.ceil(Math.max(...pos)) + 0.2};
    }, v => v !== null && v > 0 ? Math.log10(v) : null, r => {
        const out = [];
        for (let d = Math.ceil(r.lo); d <= Math.floor(r.hi); d++)
            out.push({v: d, label: d >= 0 ? `${Math.pow(10, d)} s` : d >= -3 ? `${Math.pow(10, d + 3)} ms` : `${+Math.pow(10, d + 6).toPrecision(2)} µs`});
        return out;
    });
    drawTimePlot(P.imp, "impulse_t_s", "impulse_per_s", false, "1/s");
    drawTimePlot(P.step, "step_t_s", "step", true, "");
    readouts();
}

// ---- readouts ---------------------------------------------------------------------------------------------------------
function interpAt(p, key, f) {
    const xs = p.f;
    if (!xs || f < xs[0] || f > xs[xs.length - 1]) return null;
    let i = 1;
    while (i < xs.length - 1 && xs[i] < f) i++;
    const a = Math.log(xs[i - 1]), b = Math.log(xs[i]), u = (Math.log(f) - a) / (b - a);
    const y0 = p[key][i - 1], y1 = p[key][i];
    return y0 === null || y1 === null ? null : y0 + u * (y1 - y0);
}

function hz(f) {
    return f >= 1000 ? `${+(f / 1000).toPrecision(4)} kHz` : `${+f.toPrecision(4)} Hz`;
}

function sec(s) {
    return s === null || s === undefined ? "–" : s >= 1 ? `${s.toPrecision(3)} s` : s >= 1e-3 ? `${(s * 1e3).toPrecision(3)} ms`
        : `${(s * 1e6).toPrecision(3)} µs`;
}

function readouts() {
    const rows = [];
    const add = (k, v) => rows.push(`<span>${k}</span><span class="value">${v}</span>`);
    for (const [name, part] of [["Applied", view && view.applied], ["Being edited", view && view.preview]]) {
        if (!part) continue;
        if (part.problems && part.problems.length) { add(name, `<span class="status-error">${part.problems.join("; ")}</span>`); continue; }
        const p = part.plots;
        if (!p) { add(name, "no filter"); continue; }
        add(name, part.summary);
        add("Noise bandwidth", p.enbw_hz !== null ? hz(p.enbw_hz) : "–");
        add("Settles (80 dB)", sec(p.settle_s));
        const g = Object.entries(p.gain_at_corner_db || {}).map(([s, v]) => `${s === "highpass" ? "high" : "low"}-pass ${v.toFixed(2)} dB`);
        if (g.length) add("At the corners", g.join(", "));
        if (p.lowpass_overshoot_pct !== undefined)
            add("Low-pass step", `overshoot ${p.lowpass_overshoot_pct.toFixed(2)} %, rise (10 to 90 %) ${sec(p.lowpass_rise_s)}`);
    }
    showIn($("f-readouts"), rows.join(""));
    // the hover readout in the magnitude plot's head
    let cur = "";
    if (hoverF !== null) {
        const parts = traces().map((t, k) => {
            const m = interpAt(t.p, "mag_db", hoverF), ph = interpAt(t.p, "phase_deg", hoverF), gd = interpAt(t.p, "group_delay_s", hoverF);
            return m === null ? "" : `${k ? "edited" : "applied"} ${m.toFixed(2)} dB, ${wrap(ph).toFixed(1)}°, ${sec(gd)}`;
        }).filter(Boolean);
        cur = parts.length ? `${hz(hoverF)}: ${parts.join("; ")}` : "";
    }
    setText($("f-cursor"), cur);
    $("f-cursor").title = cur;
}

// ---- the cursors: hover readout, and dragging a corner -------------------------------------------------------------------
function freqAtEvent(Pl, ev) {
    const r = Pl.canvas.getBoundingClientRect();
    const u = (ev.clientX - r.left - Pl.m.l) / Pl.pw;
    return u >= 0 && u <= 1 ? freqAxis().at(u) : null;
}

for (const key of ["mag", "phase", "gd"]) {
    const Pl = P[key];
    Pl.canvas.addEventListener("mousemove", ev => {
        hoverF = freqAtEvent(Pl, ev);
        if (drag && key === "mag" && hoverF !== null) {
            const lim = state && state.filter ? state.filter.limits : {min_corner_hz: 0.1, max_corner_fs: 0.45};
            const fs = view ? view.fs : 48000;
            const f = Math.min(Math.max(hoverF, lim.min_corner_hz), lim.max_corner_fs * fs);
            $(`f-${drag}-corner`).value = String(+f.toPrecision(4));
            $("f-preset").value = "";
            schedulePreview();
        }
        draw();
    });
    Pl.canvas.addEventListener("mouseleave", () => { hoverF = null; draw(); });
}
P.mag.canvas.addEventListener("mousedown", ev => {
    const ax = freqAxis(), r = P.mag.canvas.getBoundingClientRect();
    const x = ev.clientX - r.left - P.mag.m.l;
    let best = null;
    for (const k of corners()) {
        const d = Math.abs(ax.frac(k.f) * P.mag.pw - x);
        if (d <= 6 && (!best || d < best.d)) best = {side: k.side, d};
    }
    if (best) { drag = best.side; ev.preventDefault(); }
});
window.addEventListener("mouseup", () => { drag = null; });

// ---- controls ---------------------------------------------------------------------------------------------------------
for (const side of SIDES) {
    for (const part of ["on", "type", "order", "corner"])
        $(`f-${side}-${part}`).addEventListener(part === "corner" ? "input" : "change", () => {
            sideControls(side);
            $("f-preset").value = "";
            schedulePreview();
        });
}
$("f-same").addEventListener("change", () => {
    $("f-channel").disabled = $("f-same").checked;
    $("f-preset").value = "";
    setForm(appliedCfg());
    showApplied();
    schedulePreview();
});
$("f-channel").addEventListener("change", () => {
    $("f-preset").value = "";
    setForm(appliedCfg());
    showApplied();
    schedulePreview();
});
$("f-preset").addEventListener("change", () => {
    const k = $("f-preset").value;
    $("f-preset").title = (state && state.filter && state.filter.presets && state.filter.presets[k]) || "";
    const ps = state && state.filter && state.filter.preset_settings[k];
    if (!ps) return;
    for (const side of SIDES) {
        const c = ps[side] || {};
        $(`f-${side}-on`).checked = !!c.on;
    }
    setForm(ps);
    schedulePreview();
});
for (const id of ["f-show-gd", "f-show-impulse", "f-show-step"])
    $(id).addEventListener("change", () => { draw(); if (id !== "f-show-gd") schedulePreview(); });
$("f-wrap").addEventListener("change", draw);
$("f-apply").addEventListener("click", () => {
    if (cornersOk()) send({type: "filter", action: "apply", time: timeWanted(), ...settings()});
});
$("f-revert").addEventListener("click", () => { $("f-preset").value = ""; setForm(appliedCfg()); schedulePreview(); });
$("f-off").addEventListener("click", () => {
    const ch = channels();
    send({type: "filter", action: "off", time: timeWanted(), ...(ch ? {channels: ch} : {}),
          highpass: {on: false}, lowpass: {on: false}});
});

connect();
