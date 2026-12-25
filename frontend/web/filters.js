// The Filters page (notes/framework/interfaces.md, Section 20.5; framework_plan.md, Section 27): the input filter's
// high-pass and low-pass, set here, designed by the gateway (SciPy) and run by the engine ahead of the scope, the
// spectrum and the meters. The page sends the settings being edited as a preview at most ten times a second and draws
// what the gateway answers (message "filter_view"): the applied filter solid, the edited one dashed, as magnitude and
// phase against log frequency, and on request the group delay, the impulse response and the step response. Apply
// loads the edited filter into the engine; a corner can be dragged on the magnitude plot. The panel "Imported
// coefficients" adds coefficients designed by another tool (coeffparse.js; interfaces.md, Section 32), whose sections
// follow the sides' and whose taps run with the Gaussian low-pass's.
"use strict";

const $ = id => document.getElementById(id);
const SIDES = ["highpass", "lowpass"];
// The types' descriptions, per side (ui_audit.md, FLT-19): a high-pass step undershoots where a low-pass step
// overshoots (the numbers in scripts_archive/ui_fixes/filter_side_texts.py).
const DESCRIPTIONS = {highpass: {
    butterworth: "The flattest passband for its Order, with a monotonic response, 3 dB down at the Corner, -3 dB (Hz). " +
        "After a step, such as an offset that appears, the output falls through zero and undershoots by 35 % of the " +
        "step at order 4 (21 % at order 2), and stays within 1 % of zero after about 1.9 periods of the corner " +
        "frequency at order 4 (0.8 at order 2), 93 ms for a 20 Hz corner. The usual band limit of an audio analyser.",
    bessel: "The analog Bessel imitated by the bilinear transform, 3 dB down at the Corner, -3 dB (Hz): its response " +
        "falls more gradually around the corner than the Butterworth's, so the passband just above the corner is " +
        "lower. After a step the output still falls through zero and undershoots by 29 % at order 4 (16 % at order " +
        "2), and stays within 1 % of zero after about 2.1 periods of the corner frequency at order 4 (1.2 at order " +
        "2), 106 ms for a 20 Hz corner.",
}, lowpass: {
    butterworth: "The flattest passband for its Order, with a monotonic response, 3 dB down at the Corner, -3 dB (Hz); " +
        "a step overshoots by 16 % at order 8 with the corner well below half the sample rate, more near it (20 % " +
        "for a 20 kHz corner at 96 kHz). The usual band limit of an audio analyser.",
    bessel: "The analog Bessel imitated by the bilinear transform, 3 dB down at the Corner, -3 dB (Hz): a nearly " +
        "constant delay well below the sample rate, but with its corner near a quarter of the sample rate a step " +
        "overshoots far more than the analog Bessel's (12 % at order 8 for a 20 kHz corner at a 96 kHz sample rate, " +
        "against 0.3 %). Its stopband is deep.",
    bessel_step: "Low-pass only: the analog Bessel made step-invariant, so that its step response equals the analog " +
        "Bessel's at every sample (0.34 % overshoot at order 8) at any corner, the sampled filter being 3 dB down at " +
        "the Corner, -3 dB (Hz). Its stopband is as gentle as the analog filter's, about 14 dB down at twice the " +
        "corner for order 8.",
    gaussian: "Low-pass only: a linear-phase FIR of Gaussian shape, taps exp(−k²/(2σ²)) for |k| up to 4σ, with " +
        "σ = √(ln 2)·fs/(2π·fc) samples for 3 dB down at the Corner, -3 dB (Hz), fc, fs being the sample rate; it " +
        "has no Order. No overshoot, and a constant delay of about 4σ samples, 0.53/fc seconds. Its stopband is " +
        "gentle; at most 255 taps, so its corner must be at least about the sample rate over 240.",
}};
// Why each preset is there, behind the information icon on the Preset list (ui_audit.md, FLT-13): the gateway names
// the presets and gives their settings (filter.presets, filter.preset_settings), the page says why, as it describes
// the types above. No commercial instrument is named.
const PRESET_WHY = {
    ac_1hz: "The corner of classic analysers' AC coupling.",
    ac_4hz: "Like the AC coupling of a current audio analyser.",
    audio: "The audio band.",
};
let ws = null, state = null, view = null, ready = false, timer = 0, drag = null, hoverF = null, lastSent = 0;
let hoverPlot = null;  // the plot the pointer is on ("mag", "phase" or "gd"), whose heading shows the cursor's readout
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

// The imported part as sent: its coefficients while it is on, {on: false} otherwise.
function importedSettings() {
    if (!$("f-co-on").checked) return {on: false};
    const out = {on: true};
    for (const k of ["form", "fs_hz", "gain", "label", "sos", "zeros", "poles", "fir"]) if (k in imported) out[k] = imported[k];
    return out;
}

function settings() {
    const s = {highpass: sideSettings("highpass"), lowpass: sideSettings("lowpass"), imported: importedSettings()};
    const ch = channels();
    if (ch) s.channels = ch;
    return s;
}

// The settings into the form; with withImported, the imported part too (on as cfg has it, and its coefficients when
// it has them), so that a preset leaves the imported part as it is.
function setForm(cfg, withImported) {
    if (withImported) {
        const im = cfg && cfg.imported;
        $("f-co-on").checked = !!(im && im.on);
        if (im && im.on) coEditor.load(im);
        importedControls();
    }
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
    // the Gaussian FIR has no order: its row is hidden, and the corner's row moves up (FLT-19)
    $(`f-${side}-order`).disabled = !on;
    $(`f-${side}-order`).hidden = type === "gaussian";
    $(`f-${side}-order-label`).hidden = type === "gaussian";
    $(`f-${side}-corner`).disabled = !on;
    $(`f-${side}-desc`).textContent = DESCRIPTIONS[side][type] || "";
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

// The reply line: the page's own refusal; or else a request of this page's that the gateway could not understand
// (ui_audit.md, SHR-6), and the gateway's reply to this page's own Apply or Switch off (FLT-6) when its level
// (filter.level) makes it a refusal ("error": a channel's filter that could not be designed or loaded) or a warning,
// each only when the state's replies name this page (replies.js). The colour is the level's, never read from the words
// (interfaces.md, Section 8.3; ui_audit.md, FLT-5); the plain confirmations "applied: …" and "no filter", at the level
// "ok", are not shown (FLT-4).
function showMsg() {
    const own = (t, path) => (t && ScmReplies.mine(state, path) ? t : "");
    const request = own(state && state.request_message, "request_message");
    const f = state && state.filter, level = f && f.level;
    const reply = level === "error" || level === "warning" ? own(f.message, "filter.message") : "";
    const text = ownMsg || [request, reply].filter(Boolean).join(" ");
    const kind = !text ? "" : ownMsg || request || level === "error" ? "error" : "warning";
    setText($("f-msg"), text);
    $("f-msg").title = text;
    $("f-msg").className = "small" + (kind ? " status-" + kind : "");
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
    presetBubble(f);
    if (sampleRate() > 0) coEditor.load({fs_hz: sampleRate()});  // a new import is designed at the input's rate
    setForm(appliedCfg(), true);
    ready = true;
    schedulePreview();
}

// The Preset list's bubble: what each preset sets, from the gateway's settings, and why it is there (FLT-13).
function presetBubble(f) {
    const hz = v => Engineering.frequency(Number(v));
    const side = (name, c) => (c && c.on ?
        `${name} ${f.types[c.type] || c.type}, order ${c.order}, corner (-3 dB) at ${hz(c.corner_hz)}` : `${name} off`);
    const parts = ["A preset fills in the High-pass and Low-pass panels, leaving the Imported coefficients and the " +
                   "channels as they are; Apply loads them."];
    for (const [k, label] of Object.entries(f.presets || {})) {
        const ps = (f.preset_settings || {})[k] || {};
        parts.push(`${label}: ${side("high-pass", ps.highpass)}; ${side("low-pass", ps.lowpass)}.` +
                   (PRESET_WHY[k] ? " " + PRESET_WHY[k] : ""));
    }
    $("f-preset-about").textContent = parts.join(" ");
    $("f-preset-about-i").hidden = parts.length < 2;
}

// "Switch off" acts at once, unlike Apply (ui_audit.md, FLT-17): with one channel chosen it switches off that channel
// alone and says so ("Switch off input 2"). It is the last button of its row, so its longer label moves nothing.
function offLabel() {
    const ch = channels(), text = ch ? `Switch off input ${ch[0] + 1}` : "Switch off";
    if ($("f-off").textContent !== text) $("f-off").textContent = text;
}

function showState(m) {
    state = m;
    globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only (header.js)
    if (!m.filter) return;
    if (!ready) setup(m);
    const nch = m.input ? m.input.channels : 0;
    // the active inputs (framework_plan.md, Section 145.12), the one chosen kept and marked when it is not one (Section
    // 145.13); built again only when what it offers changes
    const sel = $("f-channel");
    const act = (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(nch)
                                                      : Array.from({length: nch}, (_, c) => c + 1)).map(c => c - 1);
    const cur = sel.value !== "" ? +sel.value : -1;
    const extra = cur >= 0 && cur < nch && !act.includes(cur) ? cur : -1;
    const ckey = `${nch}|${act.join(",")}|${extra}`;
    if (sel.dataset.chans !== ckey) {
        sel.dataset.chans = ckey;
        const keep = sel.value;
        sel.innerHTML = "";
        for (const c of extra >= 0 ? [...act, extra].sort((a, b) => a - b) : act)
            sel.add(new Option(`Input ${c + 1}${c === extra ? " (not active)" : ""}`, String(c)));
        if (keep && (act.includes(+keep) || +keep === extra)) sel.value = keep;
    }
    const f = m.filter;
    showApplied();
    followApplied();
    offLabel();
    // The engine's line, one line of room (ui_audit.md, FLT-2): empty while the filter runs as applied (the line above
    // says which; that the lock-in reads the unfiltered input is in the panel's bubble), "Settling after the last
    // change." while it settles, and a filter set for another sample rate in the caution colour.
    const eng = Object.values(f.engine || {});
    let e = "", warn = false;
    if (eng.some(c => c.other_rate)) {
        e = "Set for another sample rate: off until the gateway designs it again.";
        warn = true;
    } else if (f.active && eng.some(c => c.set && !c.settled)) e = "Settling after the last change.";
    setText($("f-engine"), e);
    $("f-engine").title = e;
    $("f-engine").className = "small msg-line" + (warn ? " status-warning" : "");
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

// A filter's settings as compared: each side's kind, order and corner while on, and the imported coefficients while on.
function normCfg(c) {
    const coeffs = im => im && im.on ? Object.keys(im).filter(k => k !== "on").sort().map(k => [k, im[k]]) : null;
    return JSON.stringify(SIDES.map(s => c && c[s] && c[s].on ? [c[s].type, c[s].order, +c[s].corner_hz] : null)
                          .concat([coeffs(c && c.imported)]));
}

function showDiff() {
    const a = view && view.applied ? view.applied.cfg : appliedCfg();
    const p = view && view.preview ? view.preview.cfg : null;
    // the line keeps its room while the settings match (visibility, not hidden), so that nothing below it moves
    $("f-diff").style.visibility = !p || normCfg(a) === normCfg(p) ? "hidden" : "";
}

// A filter applied elsewhere (another page, a preset; plan Section 86.14) comes into the form while the form shows the
// filter applied before, so that an edit of the user's is never lost; an edit pending keeps the form as it is, and the
// difference line says so.
let appliedShown = null;
function followApplied() {
    const now = normCfg(appliedCfg());
    if (appliedShown !== null && now !== appliedShown) {
        const edited = view && view.preview ? normCfg(view.preview.cfg) : appliedShown;
        if (edited === appliedShown) {
            $("f-preset").value = "";
            setForm(appliedCfg(), true);
            schedulePreview();
        }
    }
    appliedShown = now;
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.onopen = () => {
        send({type: "views", scope: false, spectrum: false, spectrogram: false, filter: true, readout: false});
        if (ready) schedulePreview();
    };
    ws.onmessage = ev => {
        if (typeof ev.data !== "string") return;
        const m = JSON.parse(ev.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        else if (m.type === "state") showState(m);
        else if (m.type === "filter_view") { view = m; viewsReceived++; showDiff(); requestDraw(); }
    };
    ws.onclose = () => {
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}

// ---- plots ------------------------------------------------------------------------------------------------------------
const P = {mag: new Plot($("f-mag"), 16, () => requestDraw()), phase: new Plot($("f-phase"), 16, () => requestDraw()),
           gd: new Plot($("f-gd"), 16, () => requestDraw()), imp: new Plot($("f-imp"), 16, () => requestDraw()),
           step: new Plot($("f-step"), 16, () => requestDraw())};
// Zooming (interfaces.md, Section 9.8): the three plots over frequency share one x view and one list of steps; the
// impulse (linear time) and the step (logarithmic time) zoom each on its own. Any zoom draws the page's plots again.
const freqZoom = new ZoomGroup();
for (const key of ["mag", "phase", "gd"])
    zoomButtons(`f-${key}`, new Zoom(P[key], {group: freqZoom, onChange: () => requestDraw()}));
for (const key of ["imp", "step"]) zoomButtons(`f-${key}`, new Zoom(P[key], {onChange: () => requestDraw()}));
// The fraction of the plot's width at a frequency, on the axis as drawn last (zoomed or not).
const xFraction = (Pl, f) => (Pl.zoom.last ? axisFraction(Pl.zoom.last.x, true, f) : freqAxis().frac(f));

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
    const tr = traces();
    const vals = tr.flatMap(t => t.p[key].map(transform)).filter(v => v !== null && isFinite(v));
    const home = range(vals);
    // the view (Section 9.8): the frequencies shared by the three plots, y of this plot alone; the grid from the range
    // drawn, the page's own grid on an axis that is not zoomed
    const view = Pl.zoom.view({x: [ax.fmin, ax.fmax], xlog: true, y: [home.lo, home.hi]});
    const l0 = Math.log10(view.x[0]), l1 = Math.log10(view.x[1]);
    const r = {lo: view.y[0], hi: view.y[1]};
    const X = f => (Math.log10(f) - l0) / (l1 - l0) * Pl.pw;
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    if (view.xZoomed) {
        for (const [f, label] of zoomFrequencyTicks(view.x[0], view.x[1], Pl.pw / (l1 - l0))) Pl.gridX(X(f), label);
    } else frequencyGrid(Pl, ax);
    for (const t of yTicks(r, view.yZoomed, Pl.ph)) Pl.gridY(Y(t.v), t.label);
    Pl.clip();
    for (const t of tr) line(Pl, t.p.f, t.p[key].map(transform), X, Y, t.color, t.dash);
    const c = Pl.ctx;
    c.strokeStyle = cssVar("--marker");
    c.lineWidth = 1;
    for (const k of corners()) {
        const x = lineAt(Pl.m.l + X(k.f), Pl.dpr);
        c.beginPath(); c.moveTo(x, Pl.m.t); c.lineTo(x, Pl.m.t + Pl.ph); c.stroke();
    }
    if (hoverF !== null) {
        const x = lineAt(Pl.m.l + X(hoverF), Pl.dpr);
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

// Degrees at multiples of 45°, 90° or 180°, whichever gives no more than about eight lines, so that 0 is always one of
// them (ui_audit.md, REN-2).
function degreeTicks(r) {
    const span = r.hi - r.lo, st = span > 720 ? 180 : span > 360 ? 90 : 45;
    const out = [];
    for (let v = Math.ceil(r.lo / st) * st; v <= r.hi + 1e-9; v += st) out.push({v, label: fmt(v, st)});
    return out;
}

// The phase's grid: degreeTicks, or under a y zoom narrower than 135° a linear grid.
function phaseTicks(r, zoomed) {
    return zoomed && r.hi - r.lo < 135 ? linTicks(r, 6) : degreeTicks(r);
}

// The group delay's grid on its log10-of-seconds axis: the decades, labelled in s, ms and µs; under a y zoom the lines
// of logTicks in seconds, each labelled in the unit of its own size to the grid's digit (Section 9.8). Over a decade or
// more the 2 and 5 of a decade are labelled only where a decade is at least 54 px tall (Plot.roomY keeps labels 16 px
// apart; 1 to 2 and 5 to 10 are 0.301 of a decade), so that the thinning, which works from the bottom, never drops a
// decade's label for theirs.
function delayTicks(r, zoomed, height = 0) {
    const out = [];
    if (!zoomed) {
        for (let d = Math.ceil(r.lo); d <= Math.floor(r.hi); d++)
            out.push({v: d, label: d >= 0 ? `${Math.pow(10, d)} s` : d >= -3 ? `${Math.pow(10, d + 3)} ms` : `${+Math.pow(10, d + 6).toPrecision(2)} µs`});
        return out;
    }
    const a = Math.pow(10, r.lo), b = Math.pow(10, r.hi), decades = r.hi - r.lo;
    const step = decades < 0.3 ? linearTicks(a, b, 5).step : null, roomy = height / decades >= 54;
    for (const sec of logTicks(a, b)) {
        const decade = Math.pow(10, Math.floor(Math.log10(sec) + 1e-10));
        const t = Engineering.time(sec), st = step ?? decade;
        const labelled = decades < 1 || roomy || Math.round(sec / decade) === 1;
        out.push({v: Math.log10(sec), label: labelled ? `${fmt(sec / t.scale, st / t.scale)} ${t.unit}` : null});
    }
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
    // A linear plot whose first sample stands more than ten times above all that follows (a high-pass's direct term) is
    // scaled to what follows, and that sample drawn clipped at the edge with its value beside it (ui_audit.md, ACT-10).
    let spike = null;
    for (const t of tr) {
        t0 = Math.min(t0, t.p[tKey][0] || 1e-9); t1 = Math.max(t1, t.p[tKey][t.p[tKey].length - 1]);
        const ys = t.p[yKey], rest = ys.slice(1).filter(v => v !== null);
        const restMax = rest.reduce((a, v) => Math.max(a, Math.abs(v)), 0);
        const skip = !log && ys.length > 2 && ys[0] !== null && restMax > 0 && Math.abs(ys[0]) > 10 * restMax;
        if (skip) spike = spike === null || Math.abs(ys[0]) > Math.abs(spike) ? ys[0] : spike;
        for (const v of skip ? rest : ys) if (v !== null) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    }
    const pad = 0.08 * (hi - lo || 1);
    // the view (Section 9.8): time from 0 (linear) or from the first sample's time (logarithmic) to the last, and the
    // values with their padding, unless zoomed
    const view = Pl.zoom.view({x: [log ? t0 : 0, t1], xlog: log, y: [lo - pad, hi + pad]});
    const [x0, x1] = view.x, r = {lo: view.y[0], hi: view.y[1]};
    const timeAxis = Engineering.time(Math.max(Math.abs(x0), Math.abs(x1)));
    const X = log ? (s => (Math.log10(Math.max(s, t0)) - Math.log10(x0)) / (Math.log10(x1) - Math.log10(x0)) * Pl.pw)
                  : (s => (s - x0) / (x1 - x0) * Pl.pw);
    const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
    if (log && view.xZoomed) {
        const step = Math.log10(x1 / x0) < 0.3 ? linearTicks(x0, x1, 5).step : null;
        for (const sec of logTicks(x0, x1)) {
            const t = Engineering.time(sec), st = step ?? Math.pow(10, Math.floor(Math.log10(sec) + 1e-10));
            Pl.gridX(X(sec), `${fmt(sec / t.scale, st / t.scale)} ${t.unit}`);
        }
    } else if (log) {
        for (let d = Math.ceil(Math.log10(t0)); d <= Math.floor(Math.log10(t1)); d++) {
            const s = Math.pow(10, d);
            Pl.gridX(X(s), s >= 1 ? `${s} s` : s >= 1e-3 ? `${s * 1e3} ms` : `${+(s * 1e6).toPrecision(3)} µs`);
        }
    } else {
        const st = niceStep(x1 - x0, 6);
        for (let t = Math.ceil(x0 / st - 1e-9) * st; t <= x1 + st / 100; t += st)
            Pl.gridX(X(t), fmt(t / timeAxis.scale, st / timeAxis.scale));
    }
    for (const t of linTicks(r, 5)) Pl.gridY(Y(t.v), t.label);
    Pl.clip();
    for (const t of tr) line(Pl, t.p[tKey], t.p[yKey], X, Y, t.color, t.dash);
    Pl.unclip();
    if (spike !== null) {  // the clipped first sample's value, four significant figures, in the plot's lower right
        const c = Pl.ctx;  // corner, which the tail of a filter's impulse leaves free
        c.fillStyle = cssVar("--text2"); c.textAlign = "right"; c.textBaseline = "bottom";
        c.fillText(`t = 0: ${Number(spike.toPrecision(4))} ${yUnit}, off scale`, Pl.m.l + Pl.pw - 6, Pl.m.t + Pl.ph - 4);
    }
    Pl.frame(log ? "" : timeAxis.unit, "");
    samplesAxis(Pl, X, x0, x1, log, yUnit);
}

// The samples along the top, over the time drawn from t0 to t1: on a logarithmic axis the decades, or under a zoom
// the whole numbers among logTicks; on a linear one whole numbers of a 1-2-5 step.
function samplesAxis(Pl, X, t0, t1, log, yUnit) {
    const fs = view ? view.fs : 0;
    if (!(fs > 0)) return;
    const c = Pl.mctx;  // above the plot area, in the margins (with tiles, at the screen's density; plan Section 153)
    c.fillStyle = cssVar("--text2");
    c.strokeStyle = cssVar("--frame");
    c.textBaseline = "bottom";
    const tick = (n, label) => {
        const x = lineAt(Pl.m.l + X(n / fs), Pl.dpr);
        c.beginPath(); c.moveTo(x, Pl.m.t); c.lineTo(x, Pl.m.t - 4); c.stroke();
        c.textAlign = "center";
        c.fillText(label, x, Pl.m.t - 5);
    };
    const label = n => (n >= 1e6 ? `${n / 1e6}M` : n >= 1e3 ? `${n / 1e3}k` : String(n));
    if (log && Pl.zoom.zoomed) {
        for (const n of logTicks(t0 * fs, t1 * fs))
            if (n >= 1 && Math.abs(n - Math.round(n)) < 1e-6) tick(Math.round(n), label(Math.round(n)));
    } else if (log) {
        for (let d = Math.ceil(Math.log10(t0 * fs)); d <= Math.floor(Math.log10(t1 * fs)); d++) tick(Math.pow(10, d), label(Math.pow(10, d)));
    } else {
        const st = Math.max(1, niceStep((t1 - t0) * fs, 6));
        for (let n = Math.ceil(t0 * fs / st - 1e-9) * st; n <= t1 * fs + 1e-9; n += st) tick(n, String(Math.round(n)));
    }
    c.textAlign = "right";
    c.fillText("samples", Pl.m.l + Pl.pw, Pl.m.t - 18);
    c.textAlign = "left";
    c.fillText(yUnit, Pl.m.l, Pl.m.t - 18);
}

const requestDraw = ScmDisplay.scheduler(["filters"], draw);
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
    }, wrap, phaseTicks);
    // the delay on a logarithmic axis, its ticks labelled in s, ms and µs (ui_audit.md, FLT-20)
    drawFreqPlot(P.gd, "group_delay_s", "s, log scale", vals => {
        const pos = vals.filter(v => v > -20);
        if (!pos.length) return {lo: -6, hi: 0};
        return {lo: Math.floor(Math.min(...pos)) - 0.2, hi: Math.ceil(Math.max(...pos)) + 0.2};
    }, v => v !== null && v > 0 ? Math.log10(v) : null, delayTicks);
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

// Numbers in fixed formats (interfaces.md, Section 9; ui_audit.md, FLT-8, FLT-9): a frequency in Hz with one decimal,
// a gain in dB with two (a minus only where negative, as fnum writes it), a phase in degrees with one, a time in ms with three, so that the readouts keep their
// widths as the values change; "-" for a value that does not exist (fixedText of plot.js).
// The unit is in each row's name, the two columns sharing it, and each value is fitted to the 10 characters a column
// holds in the side bar (fitText: fewer decimals, then scientific notation; interfaces.md, Section 9.4; ui_audit.md,
// LAY-8).
const RO_CHARS = 10;
const fitRo = (v, dec) => (v === null || v === undefined || !isFinite(v) ? "-" : fitText(v, dec, RO_CHARS));
const fHz = f => fitRo(f, 1);
const fDb = v => fitRo(v, 2);
const fMs = s => (s === null || s === undefined || !isFinite(s) ? "-" : fitRo(s * 1e3, 3));
const fPct = v => fitRo(v, 2);

// The readouts' table (filters.html): six rows that are always there, a column for the applied filter and one for the
// filter being edited, "-" where a value does not exist (no such side, no filter, a design with a problem); the edited
// settings' problem on the reserved two lines under the table (ui_audit.md, FLT-8). Each column's heading carries that
// filter's summary as its title.
const READOUT_ROWS = [
    ["enbw", p => (p.enbw_hz === null || p.enbw_hz === undefined ? "-" : fHz(p.enbw_hz))],
    ["settle", p => fMs(p.settle_s)],
    ["hp", p => fDb((p.gain_at_corner_db || {}).highpass)],
    ["lp", p => fDb((p.gain_at_corner_db || {}).lowpass)],
    ["over", p => fPct(p.lowpass_overshoot_pct)],
    ["rise", p => fMs(p.lowpass_rise_s)],
];

function readouts() {
    for (const [col, part, head] of [["a", view && view.applied, "f-ro-applied"], ["e", view && view.preview, "f-ro-edited"]]) {
        const p = part && !(part.problems && part.problems.length) ? part.plots : null;
        for (const [row, value] of READOUT_ROWS) {
            const el = $(`f-ro-${row}-${col}`), text = p ? value(p) : "-";
            setText(el, text);
            if (el.title !== text) el.title = text;
        }
        const title = part ? part.summary || "no filter" : "";
        if ($(head).title !== title) $(head).title = title;
    }
    const prob = view && view.preview && view.preview.problems && view.preview.problems.length ?
        "Being edited: " + view.preview.problems.join("; ") : "";
    setText($("f-problem"), prob);
    if ($("f-problem").title !== prob) $("f-problem").title = prob;
    cursorReadout();
}

// The cursor's readout, in the heading of the plot the pointer is on (Magnitude, Phase or Group delay; ui_audit.md,
// FLT-9): the frequency, then for the applied filter and the one being edited (the legend's words) the gain, the phase
// and the group delay there, each number in a fixed-width box; cut with an ellipsis, its plain text as the title.
const CURSOR_IDS = {mag: "f-cursor", phase: "f-cursor-phase", gd: "f-cursor-gd"};
function cursorReadout() {
    let html = "";
    if (hoverF !== null) {
        const curves = traces();
        const delays = curves.map(t => interpAt(t.p, "group_delay_s", hoverF));
        const time = Engineering.time(Math.max(...delays.map(v => Math.abs(v || 0)), 0) || 1e-3);
        const parts = curves.map((t, k) => {
            const m = interpAt(t.p, "mag_db", hoverF), ph = interpAt(t.p, "phase_deg", hoverF);
            const gd = delays[k];
            if (m === null) return "";
            return `${k ? "being edited" : "applied"} ${fnum(m, 3, 2, true)} dB, ` +
                   `${fnum(ph === null ? null : wrap(ph), 3, 1, true)}°, ${fnum(gd === null ? null : gd / time.scale, 4, 3, false)} ${time.unit}`;
        }).filter(Boolean);
        html = parts.length ? `${cursorHz(hoverF)}: ${parts.join("; ")}` : "";
    }
    for (const [key, id] of Object.entries(CURSOR_IDS)) {
        const el = $(id), mine = key === hoverPlot ? html : "", text = mine.replace(/<[^>]*>/g, "");
        if (el.dataset.html !== mine) {
            showIn(el, mine);
            el.dataset.html = mine;
        }
        if (el.title !== text) el.title = text;
    }
}

// ---- the cursors: hover readout, and dragging a corner -------------------------------------------------------------------
function freqAtEvent(Pl, ev) {
    const r = Pl.canvas.getBoundingClientRect();
    const u = (ev.clientX - r.left - Pl.m.l) / Pl.pw;
    if (!(u >= 0 && u <= 1)) return null;
    return Pl.zoom.last ? axisValue(Pl.zoom.last.x, true, u) : freqAxis().at(u);  // as drawn, zoomed or not
}

for (const key of ["mag", "phase", "gd"]) {
    const Pl = P[key];
    Pl.canvas.addEventListener("mousemove", ev => {
        hoverF = freqAtEvent(Pl, ev);
        hoverPlot = hoverF === null ? null : key;
        if (drag && key === "mag" && hoverF !== null) {
            const lim = state && state.filter ? state.filter.limits : {min_corner_hz: 0.1, max_corner_fs: 0.45};
            const fs = view ? view.fs : 48000;
            const f = Math.min(Math.max(hoverF, lim.min_corner_hz), lim.max_corner_fs * fs);
            $(`f-${drag}-corner`).value = String(+f.toPrecision(4));
            $("f-preset").value = "";
            schedulePreview();
        }
        requestDraw();
    });
    Pl.canvas.addEventListener("mouseleave", () => { hoverF = null; hoverPlot = null; requestDraw(); });
}
P.mag.canvas.addEventListener("mousedown", ev => {
    if (P.mag.zoom.active) return;  // Zoom on: the rectangle, not a corner (Section 9.8)
    const r = P.mag.canvas.getBoundingClientRect();
    const x = ev.clientX - r.left - P.mag.m.l;
    let best = null;
    for (const k of corners()) {
        const d = Math.abs(xFraction(P.mag, k.f) * P.mag.pw - x);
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
// The imported part (interfaces.md, Section 32): its fields from CoeffParse.editor, disabled while it is off.
const imported = {form: "fir", fs_hz: 48000, gain: 1, label: "", fir: [1]};
const coEditor = CoeffParse.editor($("f-co-fields"), imported, {
    prefix: "f-co",
    changed: () => { $("f-preset").value = ""; schedulePreview(); },
    limits: "The input filter holds at most 16 sections with the high\u2011pass, the low\u2011pass and the " +
        "calibration's equaliser, and 255 taps with the Gaussian low\u2011pass's.",
});
function importedControls() { coEditor.setDisabled(!$("f-co-on").checked); }
importedControls();
$("f-co-on").addEventListener("change", () => { importedControls(); $("f-preset").value = ""; schedulePreview(); });
$("f-same").addEventListener("change", () => {
    $("f-channel").disabled = $("f-same").checked;
    $("f-preset").value = "";
    setForm(appliedCfg(), true);
    showApplied();
    offLabel();
    schedulePreview();
});
$("f-channel").addEventListener("change", () => {
    $("f-preset").value = "";
    setForm(appliedCfg(), true);
    showApplied();
    offLabel();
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
    $(id).addEventListener("change", () => { requestDraw(); if (id !== "f-show-gd") schedulePreview(); });
$("f-wrap").addEventListener("change", () => { P.phase.zoom.reset("y"); draw(); });  // another quantity on y
$("f-apply").addEventListener("click", () => {
    if (cornersOk()) send({type: "filter", action: "apply", time: timeWanted(), ...settings()});
});
$("f-revert").addEventListener("click", () => { $("f-preset").value = ""; setForm(appliedCfg(), true); schedulePreview(); });
$("f-off").addEventListener("click", () => {
    const ch = channels();
    send({type: "filter", action: "off", time: timeWanted(), ...(ch ? {channels: ch} : {}),
          highpass: {on: false}, lowpass: {on: false}});
});

connect();
