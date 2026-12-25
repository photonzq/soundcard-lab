// The correlation page (framework_plan.md, Section 145; notes/framework/interfaces.md, Section 41.9): the engine's
// correlation averager's rows against lag, a curve for each entry ticked, each with its automatic peak (the gateway's,
// in the message of kind 12) and its peak within a region dragged on the plot or typed, found here by the gateway's
// rule (gateway/src/measure.h, meas_correlation_peak_range). The entries offered: an autocorrelation for each active
// input, a cross-correlation for each pair of them, and one for each active output with each active input
// (state.active, the Settings dialog's active channels; Sections 145.10 to 145.12); an entry ticked whose channel is
// made inactive keeps its tick and waits. The settings are kept by the gateway (state.correlation_settings) and in the
// browser by the rule of the kept forms (follow.js; Section 86.14): while the gateway holds none, the page sends the
// copy its browser kept, or the defaults (Section 145.15: the main page's, nothing ticked).
"use strict";

const $ = id => document.getElementById(id);
const KIND_CORRELATION = 12;
const SETTINGS_KEY = "scm-ui:/correlation:settings";
// The fraction of a row's lags within which the automatic peak is sought (engine/src/correlation.h,
// kCorrSearchFraction, the user's choice, Sections 91 and 145.17): the page shades the lags beyond.
const SEARCH_FRACTION = 0.7;
const OUTPUT_ID = 1024;  // an engine signal id from here names an output (correlation.h, kCorrOutput)
const DEFAULTS = {nfft: 8192, estimator: "circular", overlap: 0.5, average: "none", length_by: "unbounded", count: 100,
                  seconds: 1, reject_overload: false, remove_mean: false, offset: "none", entries: []};

let ws = null, state = null, frame = null, lastFrameAt = 0;
let synced = false;  // the settings sent or followed once since the connection opened
const follow = ScmFollow.form();
const ticks = new Map();  // the entries ticked, shown or not: key "a|b" -> {a, b, invert, phat}
let region = null;  // [lo, hi], seconds of lag
let armed = false, drag = null, hoverX = null;
let localMsg = "", localMsgAt = 0;

const plot = new Plot($("co"), 16, () => requestDraw("co"));
const zoom = zoomButtons("co", new Zoom(plot, {onChange: () => requestDraw("co")}));
const requestDraw = ScmDisplay.scheduler(["co"], () => draw());

function send(m) {
    if (ws && ws.readyState === 1) {
        ws.send(JSON.stringify(m));
        return true;
    }
    globalThis.ScmHeader?.notSent();
    return false;
}
function say(text) {
    localMsg = text;
    localMsgAt = performance.now();
    showStatus();
}

// ---- names ----------------------------------------------------------------------------------------------------------

const sigName = s => (s.startsWith("out") ? `Out ${s.slice(3)}` : `Ch ${s.slice(2)}`);
const entryKey = (a, b) => `${a}|${b}`;
const entryName = (a, b) => (a === b ? `${sigName(a)} auto` : `${sigName(a)} \u2013 ${sigName(b)} cross`);
const idName = id => (id >= OUTPUT_ID ? `out${id - OUTPUT_ID + 1}` : `in${id + 1}`);
// a row's entry from its descriptor (correlation.h, corr_entry_bits)
function entryOf(bits) {
    const a = idName(bits & 0x7ff), b = idName((bits >>> 11) & 0x7ff);
    return {a, b, invert: ((bits >>> 22) & 1) === 1, phat: ((bits >>> 23) & 1) === 1};
}
function rowName(e) {
    let s = entryName(e.a, e.b);
    if (e.a !== e.b && e.phat) s += ", PHAT";
    if (e.a !== e.b && e.invert) s += ", inv.";
    return s;
}

// ---- the form -------------------------------------------------------------------------------------------------------

function entriesNow() {
    return [...ticks.values()].map(e => ({a: e.a, b: e.b, invert: e.a !== e.b && !!e.invert,
                                          phat: e.a !== e.b && !!e.phat}));
}
function formNow() {
    const [average, length_by] = $("co-avg").value.split(":");
    const count = Math.round(parseFloat($("co-count").value)), seconds = parseFloat($("co-seconds").value);
    return {nfft: parseInt($("co-nfft").value, 10), estimator: $("co-estimator").value,
            overlap: parseFloat($("co-overlap").value), average, length_by,
            count: count >= 1 ? count : 100, seconds: seconds > 0 ? seconds : 1,
            reject_overload: $("co-reject").checked, remove_mean: $("co-mean").checked, offset: $("co-offset").value,
            entries: entriesNow()};
}
function saveLocal() {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(formNow())); } catch (_) { /* not kept */ }
}
function setSel(id, v) {
    const el = $(id), s = String(v);
    if (document.activeElement === el) return;
    if (el.type === "checkbox") { el.checked = !!v; return; }
    if (el.tagName === "SELECT" && !Array.from(el.options).some(o => o.value === s)) return;
    if (el.value !== s) el.value = s;
}
function setTicks(list) {
    ticks.clear();
    for (const e of Array.isArray(list) ? list : [])
        if (e && typeof e.a === "string" && typeof e.b === "string")
            ticks.set(entryKey(e.a, e.b), {a: e.a, b: e.b, invert: !!e.invert, phat: !!e.phat});
    builtKey = "";
}
// the settings put into the form: the average's two fields as the one list
function applySettings(s, keys) {
    for (const k of keys) {
        const v = s[k];
        if (k === "nfft") setSel("co-nfft", v);
        else if (k === "estimator") setSel("co-estimator", v);
        else if (k === "overlap") setSel("co-overlap", v);
        else if (k === "count") setSel("co-count", v);
        else if (k === "seconds") setSel("co-seconds", v);
        else if (k === "reject_overload") setSel("co-reject", v);
        else if (k === "remove_mean") setSel("co-mean", v);
        else if (k === "offset") setSel("co-offset", v);
        else if (k === "entries") setTicks(v);
    }
    if (keys.includes("average") || keys.includes("length_by"))
        setSel("co-avg", `${s.average || "none"}:${s.average === "none" ? "unbounded" : s.length_by || "unbounded"}`);
    showLengthFields();
}
// A change made on the page: kept in the browser and sent, the fields that differ from what the gateway holds.
function changed() {
    showLengthFields();
    saveLocal();
    showReach();
    if (!synced) return;
    const c = follow.changes(formNow());
    if (!Object.keys(c).length) return;
    if (send({type: "correlation", action: "settings", settings: c})) follow.sent(c);
}
function showLengthFields() {
    const by = $("co-avg").value.split(":")[1];
    for (const el of document.querySelectorAll("[data-colen]")) el.hidden = el.dataset.colen !== by;
}

// The entries offered by the active channels: a row each, its tick, and for a pair Inv. and PHAT. Built again when
// the active lists or the ticks change, not while one of its boxes has the focus.
let builtKey = "";
function buildEntries() {
    const act = state && state.active ? state.active : {inputs: [], outputs: []};
    const ins = act.inputs || [], outs = act.outputs || [];
    const key = ins.join(",") + "/" + outs.join(",") + "/" +
        [...ticks.values()].map(e => `${e.a}|${e.b}:${+!!e.invert}${+!!e.phat}`).join(";");
    const box = $("co-entries");
    if (key === builtKey || box.contains(document.activeElement)) return;
    builtKey = key;
    const offered = [];
    for (const k of ins) offered.push([`in${k}`, `in${k}`]);
    for (let i = 0; i < ins.length; i++)
        for (let j = i + 1; j < ins.length; j++) offered.push([`in${ins[i]}`, `in${ins[j]}`]);
    for (const o of outs) for (const k of ins) offered.push([`out${o}`, `in${k}`]);
    const head = t => {
        const s = document.createElement("span");
        s.className = "co-head small";
        s.textContent = t;
        return s;
    };
    const items = [head("Entry"), head("Inv."), head("PHAT")];
    for (const [a, b] of offered) {
        const k = entryKey(a, b), e = ticks.get(k);
        const lab = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.id = `co-e-${a}-${b}`;
        cb.checked = !!e;
        cb.addEventListener("change", () => {
            if (cb.checked) ticks.set(k, {a, b, invert: false, phat: false}); else ticks.delete(k);
            for (const f of ["invert", "phat"]) {
                const o = $(`co-e-${a}-${b}-${f}`);
                if (o) { o.disabled = !cb.checked; o.checked = false; }
            }
            changed();
        });
        lab.append(cb, " " + entryName(a, b));
        items.push(lab);
        for (const f of ["invert", "phat"]) {
            if (a === b) { items.push(document.createElement("span")); continue; }
            const c = document.createElement("input");
            c.type = "checkbox";
            c.id = `co-e-${a}-${b}-${f}`;
            c.checked = !!(e && e[f]);
            c.disabled = !e;
            c.title = f === "invert" ? "The second signal taken with the opposite sign" : "The phase transform";
            const what = f === "invert" ? "second inverted" : "phase transform";
            c.setAttribute("aria-label", `${entryName(a, b)}: ${what}`);
            c.addEventListener("change", () => {
                const x = ticks.get(k);
                if (x) { x[f] = c.checked; changed(); }
            });
            items.push(c);
        }
    }
    if (!offered.length) items.push(head("No active input"));
    box.replaceChildren(...items);
}

// ---- the state ------------------------------------------------------------------------------------------------------

function showState(m) {
    state = m;
    globalThis.ScmHeader?.connection(ws, m);
    CalUnits.update(m);
    const s = m.correlation_settings;
    if (!synced) {
        follow.reset();
        if (s && typeof s === "object") {
            applySettings(s, Object.keys(s));
            follow.follow(s, null);
        } else {
            // the gateway holds none (it started since): the browser's copy, or the defaults
            let kept = null;
            try { kept = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "null"); } catch (_) { kept = null; }
            const all = {...DEFAULTS, ...(kept && typeof kept === "object" ? kept : {})};
            applySettings(all, Object.keys(all));
            const now = formNow();
            if (send({type: "correlation", action: "settings", settings: now})) follow.sent(now);
        }
        synced = true;
    } else if (s && typeof s === "object") {
        const keys = [];
        follow.follow(s, k => keys.push(k));
        if (keys.length) applySettings(s, keys);
        saveLocal();
    }
    buildEntries();
    const c = m.correlation || {};
    $("co-hold").textContent = c.held ? "Continue averaging" : "Stop averaging";
    $("co-restart").disabled = $("co-hold").disabled = c.state !== "running" && c.state !== "no_offset" &&
        c.state !== "no_output" && c.state !== "output_behind";
    showStatus();
    showReach();
    requestDraw("co");
}

const STATE_TEXT = {
    off: "Off: no entry runs",
    running: "Running",
    no_offset: "Waiting: the offset chosen for the outputs is not known",
    no_output: "Waiting: the output is not open at the input's rate, or lacks the channel",
    output_behind: "Waiting: the output's frames are not written yet (choose an offset)",
};
function showStatus() {
    const c = state && state.correlation ? state.correlation : {};
    let t = STATE_TEXT[c.state] || "Off: no entry runs";
    if (c.entries_running > 0) t += `, ${c.entries_running} ${c.entries_running === 1 ? "entry" : "entries"}`;
    if (c.entries_dropped > 0) t += `; ${c.entries_dropped} ticked ${c.entries_dropped === 1 ? "waits" : "wait"} for ` +
                                    "active channels";
    setText($("co-state"), t);
    let r = "";
    if (frame && frame.rows > 0) {
        r = `${frame.records} ${frame.records === 1 ? "record" : "records"}, worth ` +
            `${frame.equivalent.toFixed(1)} independent` +
            (frame.rejected > 0 ? `; ${frame.rejected} left out for a clipped sample` : "") +
            (frame.flags & 64 ? "; averaging stopped" : frame.flags & 8 ? "; complete" : "");
    }
    setText($("co-records"), r);
    let o = "";
    if (frame && frame.rows > 0 && frame.offsetSource > 0)
        o = Number.isFinite(frame.offset)
            ? `Outputs paired by ${frame.offsetSource === 1 ? "the offset record" : "the FRA's delay kept"}: ` +
              `\u0394 = ${frame.offset.toFixed(2)} frames`
            : "Outputs: the offset chosen is not known";
    setText($("co-offset-line"), o);
    const gw = c.message && ScmReplies.mine(state, "correlation.message") ? c.message : "";
    const msg = performance.now() - localMsgAt < 5000 && localMsg ? localMsg : gw;
    setText($("co-msg"), msg);
    $("co-msg").classList.toggle("status-error", msg === gw && c.level === "error");
}
// What the record length and the estimator reach at the input's rate (Section 145.4).
function showReach() {
    const fs = state && state.input && state.input.rate > 0 ? state.input.rate : 0;
    const n = parseInt($("co-nfft").value, 10), linear = $("co-estimator").value === "linear";
    if (!(fs > 0) || !(n > 0)) { setText($("co-reach"), ""); return; }
    const reach = linear ? (n - 1) / fs : n / 4 / fs;
    const t = `Lags to \u00b1${timeText(reach)}, the peak sought within \u00b1${timeText(SEARCH_FRACTION * reach)}; ` +
        `a record lasts ${timeText(n / fs)}`;
    setText($("co-reach"), t);
    $("co-reach").title = t;  // the whole line where its room cuts it
}
function timeText(s) {
    const t = Engineering.time(Math.abs(s) || 1e-9);
    return `${(s / t.scale).toPrecision(4)} ${t.unit}`;
}

// ---- the rows -------------------------------------------------------------------------------------------------------

// Kind 12 (interfaces.md, Section 41.4).
function takeRows(buf) {
    const v = new DataView(buf);
    const rows = v.getUint32(4, true), lags = v.getUint32(8, true);
    const f = {
        rows, lags, flags: v.getUint32(12, true), x0: v.getFloat64(16, true), dx: v.getFloat64(24, true),
        rate: v.getFloat64(32, true), equivalent: v.getFloat64(40, true), offset: v.getFloat64(48, true),
        center: v.getUint32(80, true), nfft: v.getUint32(84, true), estimator: v.getUint32(92, true),
        records: v.getUint32(96, true), state: v.getUint32(108, true), offsetSource: v.getUint32(112, true),
        rejected: v.getUint32(120, true), entries: [], data: null,
    };
    const at = 128 + 24 * rows;
    if (rows > 0 && buf.byteLength >= at + 4 * rows * lags) {
        for (let r = 0; r < rows; r++) {
            const o = 128 + 24 * r;
            const e = entryOf(v.getUint32(o, true));
            const has = v.getUint32(o + 4, true) === 1;
            e.peak = has ? {lag: v.getFloat64(o + 8, true), height: v.getFloat64(o + 16, true)} : null;
            f.entries.push(e);
        }
        f.data = new Float32Array(buf.slice(at, at + 4 * rows * lags));
    }
    frame = f;
    lastFrameAt = performance.now();
    showStatus();
    showPeaks();
    requestDraw("co");
}

// The gateway's peak rule (measure.h, meas_correlation_peak_range) within the lags lo .. hi (frames): the value of
// largest magnitude (positiveOnly: the largest value), refined by a parabola through it and its neighbours where it is
// a local maximum; null when none.
function peakIn(d, center, lo, hi, positiveOnly) {
    const n = d.length;
    const i0 = Math.max(0, Math.ceil(center + lo - 1e-9)), i1 = Math.min(n - 1, Math.floor(center + hi + 1e-9));
    if (i0 > i1) return null;
    let i = i0;
    for (let k = i0 + 1; k <= i1; k++)
        if (positiveOnly ? d[k] > d[i] : Math.abs(d[k]) > Math.abs(d[i])) i = k;
    if (positiveOnly ? !(d[i] > 0) : !(Math.abs(d[i]) > 0)) return null;
    const s = d[i] < 0 ? -1 : 1;
    let delta = 0, peak = s * d[i];
    if (i > 0 && i + 1 < n) {
        const a = s * d[i - 1], b = s * d[i], c = s * d[i + 1], den = a - 2 * b + c;
        if (den < 0 && b >= a && b >= c) {
            delta = 0.5 * (a - c) / den;
            peak = b - 0.25 * (a - c) * delta;
        }
    }
    return {lag: i - center + delta, height: s * peak};
}

function showPeaks() {
    const body = $("co-peaks-body");
    const rows = [];
    const f = frame;
    if (f && f.data) {
        const fs = f.rate > 0 ? f.rate : 1;
        for (let r = 0; r < f.rows; r++) {
            const e = f.entries[r];
            const d = f.data.subarray(r * f.lags, (r + 1) * f.lags);
            let rp = null;
            if (region) rp = peakIn(d, f.center, region[0] * fs, region[1] * fs, e.a === e.b && region[0] > 0);
            const cell = p => (p ? [fnum(p.lag / fs * 1e3, 4, 3, true), fnum(p.lag, 6, 2, true),
                                    fnum(p.height, 1, 3, true)] : ["\u2013", "\u2013", "\u2013"]);
            rows.push([rowName(e), ...cell(e.peak), ...(region ? cell(rp) : ["", "", ""])]);
        }
    }
    const html = rows.map(r => "<tr>" + r.map(c => `<td>${c}</td>`).join("") + "</tr>").join("");
    showIn(body, html);
}

// ---- drawing --------------------------------------------------------------------------------------------------------

const COLOURS = ["--ch1", "--ch2", "--ch3", "--ch4", "--cross", "--marker"];
function draw() {
    const P = plot, c = P.ctx;
    P.begin();
    const f = frame;
    const n = f && f.data ? f.lags : 0;
    const fs = f && f.rate > 0 ? f.rate : 48000;
    const lagMax = n > 1 ? (n - 1 - f.center) / fs : 0.01, lagMin = n > 1 ? -f.center / fs : -0.01;
    // the plain forms are coefficients within -1 and 1; a phase transform's height follows the largest magnitude
    let ymax = 1;
    if (f && f.data) {
        for (let r = 0; r < f.rows; r++) {
            if (!f.entries[r].phat) continue;
            const d = f.data.subarray(r * n, (r + 1) * n);
            let big = 0;
            for (let i = 0; i < n; i++) big = Math.max(big, Math.abs(d[i]));
            if (big > ymax) ymax = niceCeil(big);
        }
    }
    const view = zoom.view({x: [lagMin, lagMax], y: [-ymax, ymax]});
    const [x0, x1] = view.x, [y0, y1] = view.y;
    const tAx = Engineering.time(Math.max(Math.abs(x0), Math.abs(x1)) || 1e-3);
    const X = t => (t - x0) / (x1 - x0) * P.pw, Y = v => (y1 - v) / (y1 - y0) * P.ph;
    const xs = niceStep(x1 - x0, 6);
    for (let t = Math.ceil(x0 / xs - 1e-9) * xs; t <= x1 + xs * 1e-9; t += xs)
        P.gridX(X(t), fmt(t / tAx.scale, xs / tAx.scale));
    const ys = niceStep(y1 - y0, 4);
    for (let v = Math.ceil(y0 / ys - 1e-9) * ys; v <= y1 + ys * 1e-9; v += ys) P.gridY(Y(v), fmt(v, ys));
    P.clip();
    if (f && f.data) {
        // the lags beyond the search limit, shaded
        const lim = SEARCH_FRACTION * (f.estimator === 1 ? f.nfft - 1 : f.nfft / 4) / fs;
        c.fillStyle = cssVar("--grid");
        c.globalAlpha = 0.35;
        if (X(-lim) > 0) c.fillRect(P.m.l, P.m.t, Math.min(P.pw, X(-lim)), P.ph);
        if (X(lim) < P.pw) c.fillRect(P.m.l + Math.max(0, X(lim)), P.m.t, P.pw - Math.max(0, X(lim)), P.ph);
        c.globalAlpha = 1;
        // the region, and the one being dragged
        const reg = drag ? [Math.min(drag.a, drag.b), Math.max(drag.a, drag.b)] : region;
        if (reg) {
            c.fillStyle = cssVar("--marker");
            c.globalAlpha = 0.15;
            c.fillRect(P.m.l + X(reg[0]), P.m.t, X(reg[1]) - X(reg[0]), P.ph);
            c.globalAlpha = 1;
        }
        for (let r = 0; r < f.rows; r++) {
            const d = f.data.subarray(r * n, (r + 1) * n);
            const j0 = Math.max(0, Math.floor(f.center + x0 * fs)), j1 = Math.min(n - 1, Math.ceil(f.center + x1 * fs));
            c.strokeStyle = cssVar(COLOURS[r % COLOURS.length]);
            c.lineWidth = 1;
            c.setLineDash(r >= COLOURS.length ? [4, 3] : []);
            c.beginPath();
            pathOf(P, j1 - j0 + 1, i => X((j0 + i - f.center) / fs), i => d[j0 + i], Y);
            c.stroke();
            c.setLineDash([]);
            const p = f.entries[r].peak;
            if (p) {  // the automatic peak, a small circle
                const px = P.m.l + X(p.lag / fs), py = P.m.t + Y(p.height);
                c.beginPath();
                c.arc(px, py, 3.5, 0, 2 * Math.PI);
                c.stroke();
            }
        }
        if (hoverX !== null) {
            const x = lineAt(hoverX, P.dpr);
            c.strokeStyle = cssVar("--frame");
            c.beginPath(); c.moveTo(x, P.m.t); c.lineTo(x, P.m.t + P.ph); c.stroke();
        }
    }
    P.unclip();
    if (!f || !f.data) P.message(f ? "no entry runs" : "waiting for the correlation");
    else if (performance.now() - lastFrameAt > 3000 && frame.state === 1 && !(frame.flags & 64)) P.stale("no new rows");
    if (f && f.flags & 64) P.held("averaging stopped");
    P.frame(tAx.unit, "");
}
// The path of n values: where several fall in one pixel column, the column's lowest and highest value.
function pathOf(P, n, xOf, vOf, Y) {
    const c = P.ctx;
    if (n <= 2 * P.pw) {
        for (let i = 0; i < n; i++) {
            const x = P.m.l + xOf(i), y = P.m.t + Y(vOf(i));
            if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
        }
        return;
    }
    let col = null, lo = 0, hi = 0, started = false;
    const put = () => {
        const x = P.m.l + col + 0.5;
        if (!started) { c.moveTo(x, P.m.t + Y(hi)); started = true; } else c.lineTo(x, P.m.t + Y(hi));
        if (lo !== hi) c.lineTo(x, P.m.t + Y(lo));
    };
    for (let i = 0; i < n; i++) {
        const k = Math.floor(xOf(i)), v = vOf(i);
        if (k !== col) {
            if (col !== null) put();
            col = k;
            lo = hi = v;
        } else {
            if (v < lo) lo = v;
            if (v > hi) hi = v;
        }
    }
    if (col !== null) put();
}

// ---- the cursor and the region --------------------------------------------------------------------------------------

function lagAt(e) {
    const P = plot, r = P.canvas.getBoundingClientRect();
    const v = zoom.last;
    if (!v) return null;
    const x = e.clientX - r.left - P.m.l;
    return v.x[0] + x / P.pw * (v.x[1] - v.x[0]);
}
function showCursor(lag) {
    const fs = frame && frame.rate > 0 ? frame.rate : 0;
    if (lag === null || !(fs > 0)) {
        showIn($("co-ro-lag"), "");
        showIn($("co-ro-frames"), "");
        return;
    }
    showIn($("co-ro-lag"), `${fnum(lag * 1e3, 4, 3, true)} ms`);  // numbers in boxes of fixed width (fnum)
    showIn($("co-ro-frames"), `${fnum(lag * fs, 6, 2, true)} frames`);
}
function setArmed(on) {
    armed = on;
    $("co-region-arm").setAttribute("aria-pressed", on ? "true" : "false");
    if (on) zoom.setActive(false);  // the drag is the region's, not the zoom's
}
function setRegion(r) {
    region = r;
    $("co-r-start").value = r ? String(+(r[0] * 1e3).toPrecision(6)) : "";
    $("co-r-stop").value = r ? String(+(r[1] * 1e3).toPrecision(6)) : "";
    showPeaks();
    requestDraw("co");
}
plot.canvas.addEventListener("pointermove", e => {
    const P = plot, r = P.canvas.getBoundingClientRect();
    hoverX = e.clientX - r.left;
    if (drag) drag.b = lagAt(e);
    showCursor(lagAt(e));
    requestDraw("co");
});
plot.canvas.addEventListener("pointerleave", () => {
    hoverX = null;
    showCursor(null);
    requestDraw("co");
});
plot.canvas.addEventListener("pointerdown", e => {
    if (!armed) return;
    const a = lagAt(e);
    if (a === null) return;
    drag = {a, b: a};
    plot.canvas.setPointerCapture?.(e.pointerId);
});
plot.canvas.addEventListener("pointerup", () => {
    if (!drag) return;
    const lo = Math.min(drag.a, drag.b), hi = Math.max(drag.a, drag.b);
    drag = null;
    setArmed(false);
    const fs = frame && frame.rate > 0 ? frame.rate : 48000;
    if (hi - lo >= 2 / fs) setRegion([lo, hi]); else requestDraw("co");
});
$("co-region-arm").addEventListener("click", () => setArmed(!armed));
$("co-zoom")?.addEventListener("click", () => { if (armed) setArmed(false); });
for (const id of ["co-r-start", "co-r-stop"])
    $(id).addEventListener("change", () => {
        const a = parseFloat($("co-r-start").value), b = parseFloat($("co-r-stop").value);
        if (Number.isFinite(a) && Number.isFinite(b) && b > a) {
            region = [a / 1e3, b / 1e3];
            showPeaks();
            requestDraw("co");
        } else if (!$("co-r-start").value && !$("co-r-stop").value) {
            setRegion(null);
        } else {
            say("The region: a start below its stop, in ms");
        }
    });
$("co-r-clear").addEventListener("click", () => setRegion(null));

// ---- the controls ---------------------------------------------------------------------------------------------------

for (const id of ["co-nfft", "co-estimator", "co-overlap", "co-offset", "co-avg", "co-count", "co-seconds",
                  "co-reject", "co-mean"])
    $(id).addEventListener("change", changed);
$("co-restart").addEventListener("click", () => send({type: "correlation", action: "clear"}));
$("co-hold").addEventListener("click", () => {
    const held = !!(state && state.correlation && state.correlation.held);
    send({type: "correlation", action: held ? "continue" : "stop"});
});
document.addEventListener("keydown", e => { if (e.key === "Escape" && armed) setArmed(false); });

// ---- the connection -------------------------------------------------------------------------------------------------

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";
    ws.onopen = () => {
        synced = false;
        send({type: "views", scope: false, spectrum: false, spectrogram: false, readout: false, correlation: true});
    };
    ws.onmessage = ev => {
        if (typeof ev.data === "string") {
            const m = JSON.parse(ev.data);
            if (m.type === "page") ScmReplies.hello(m);
            else if (m.type === "state") showState(m);
            return;
        }
        if (new DataView(ev.data).getUint32(0, true) === KIND_CORRELATION) takeRows(ev.data);
    };
    ws.onclose = () => {
        if (globalThis.ScmHeader?.isShutDown) return;
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}
connect();
setInterval(() => { if (frame) requestDraw("co"); }, 1000);  // the stale mark after 3 s without rows
showLengthFields();
requestDraw("co");
