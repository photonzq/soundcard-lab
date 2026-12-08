// The meters page (notes/framework/interfaces.md, Section 19): one small panel per reading, added, closed, set and
// moved by the user, the layout kept in the browser's local storage. The engine computes the meters on every sample
// (message "meters"); the peak frequency, the frequency from crossings and the distortion figures come from the
// gateway's measurements in the readout (Section 18).
"use strict";

const $ = id => document.getElementById(id);
const STORE = "scm.meters.v1";
const HISTORY = 300;  // values kept for a panel's history line

// Readings: label, where the value comes from, and the units it can be shown in.
const READINGS = {
    rms: {label: "RMS", src: "meters", key: "rms", units: ["dBFS", "FS"]},
    ac_rms: {label: "AC RMS", src: "meters", key: "ac_rms", units: ["dBFS", "FS"]},
    mean: {label: "DC (mean)", src: "meters", key: "mean", units: ["FS"]},
    peak: {label: "Peak", src: "meters", key: "peak", units: ["FS", "dBFS"]},
    pkpk: {label: "Peak to peak", src: "meters", key: "pkpk", units: ["FS"]},
    max: {label: "Maximum", src: "meters", key: "max", units: ["FS"]},
    min: {label: "Minimum", src: "meters", key: "min", units: ["FS"]},
    crest: {label: "Crest factor", src: "meters", key: "crest", units: ["ratio", "dB"]},
    level: {label: "Sound level", src: "level", units: ["dBFS"]},
    peak_hold: {label: "Peak hold", src: "meters", key: "peak_hold", units: ["FS", "dBFS"]},
    peak_freq: {label: "Peak frequency", src: "spectrum", key: "f1_hz", units: ["Hz"]},
    freq: {label: "Frequency (crossings)", src: "waveform", key: "freq_hz", units: ["Hz"]},
    thd: {label: "THD", src: "spectrum", key: "thd_pct", units: ["%"]},
    thdn: {label: "THD+N", src: "spectrum", key: "thdn_pct", units: ["%"]},
    snr: {label: "SNR", src: "spectrum", key: "snr_db", units: ["dB"]},
};
const WEIGHTINGS = {z: "Z", a: "A", c: "C"};
const TIMES = {f: "Fast", s: "Slow", eq: "Leq", fmax: "Max (Fast)"};
// The symbols of IEC 61672-1 that sound level meters show: L, the frequency weighting, then the time weighting.
const TIME_SYMBOLS = {f: "F", s: "S", eq: "eq", fmax: "Fmax"};
const TIME_WORDS = {f: "Fast time weighting", s: "Slow time weighting", eq: "equivalent level since the reset",
                    fmax: "largest Fast level since the reset"};
const DEFAULTS = [
    {reading: "rms", ch: 0, unit: "dBFS", digits: 2, history: true},
    {reading: "level", ch: 0, weighting: "a", time: "f", unit: "dBFS", digits: 1, history: true},
    {reading: "pkpk", ch: 0, unit: "FS", digits: 4, history: false},
    {reading: "peak_freq", ch: 0, unit: "Hz", digits: 2, history: false},
];

let ws = null;
let channels = 1;
let panels = [];
let nextId = 1;
let lastMeters = null, lastReadout = null;

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj));
}

function save() {
    const keep = panels.map(({id, el, hist, ...p}) => p);  // eslint-disable-line no-unused-vars
    localStorage.setItem(STORE, JSON.stringify({interval: $("mt-interval").value, panels: keep}));
}

function load() {
    let s = null;
    try { s = JSON.parse(localStorage.getItem(STORE) || "null"); } catch { s = null; }
    if (s && s.interval) $("mt-interval").value = s.interval;
    (s && Array.isArray(s.panels) ? s.panels : DEFAULTS).forEach(p => addPanel(p, false));
}

// A panel's title, short enough for a narrow panel, and its tooltip in words.
function title(p) {
    const r = READINGS[p.reading];
    const what = p.reading === "level" ? `L${WEIGHTINGS[p.weighting]}${TIME_SYMBOLS[p.time]}` : r.label;
    return `Ch ${p.ch + 1} · ${what}`;
}

function longTitle(p) {
    const r = READINGS[p.reading];
    const extra = p.reading === "level" ? `, ${WEIGHTINGS[p.weighting]} weighting, ${TIME_WORDS[p.time]}` : "";
    return `Channel ${p.ch + 1}: ${r.label.toLowerCase()}${extra}`;
}

// The value of a panel's reading from the latest messages, in its unit, or null.
function valueOf(p) {
    const r = READINGS[p.reading];
    let v = null;
    if (r.src === "meters" || r.src === "level") {
        const c = lastMeters && lastMeters.channels[p.ch];
        if (!c) return null;
        v = r.src === "level" ? c.levels[(p.weighting || "a") + (p.time || "f")] : c[r.key];
    } else {
        const m = lastReadout && lastReadout.measurements;
        const list = m ? (r.src === "spectrum" ? m.spectrum : m.waveform) : null;
        const c = list && list[p.ch];
        v = c ? c[r.key] : null;
    }
    if (v === null || v === undefined || !Number.isFinite(v)) return null;
    if (p.unit === "dBFS" && r.src === "meters") {
        // rms values: 20 log10(x sqrt(2)), a full-scale sine at 0 dBFS (AES17); peaks: 20 log10(x)
        const k = (r.key === "peak" || r.key === "peak_hold") ? 1 : Math.SQRT2;
        return v > 0 ? 20 * Math.log10(v * k) : null;
    }
    if (p.unit === "dB" && r.key === "crest") return v > 0 ? 20 * Math.log10(v) : null;
    return v;
}

function format(v, digits) {
    return v === null ? "–" : v.toFixed(digits).replace("-", "−");
}

function addPanel(p, store = true) {
    const r = READINGS[p.reading];
    if (!r) return;
    const panel = {id: nextId++, ch: 0, unit: r.units[0], digits: 3, history: false, weighting: "a", time: "f", ...p};
    if (!r.units.includes(panel.unit)) panel.unit = r.units[0];
    const el = document.createElement("div");
    el.className = "panel meter";
    el.draggable = true;
    el.dataset.id = panel.id;
    el.innerHTML = `
        <div class="meter-head">
            <span class="meter-title small"></span>
            <button type="button" class="meter-set" title="Settings" aria-label="Settings">⚙</button>
            <button type="button" class="meter-close" title="Close" aria-label="Close">✕</button>
        </div>
        <div class="meter-value"><span class="num">–</span><span class="unit small"></span></div>
        <canvas hidden></canvas>
        <div class="meter-settings small" hidden>
            <label>Channel</label><select data-f="ch"></select>
            <label>Unit</label><select data-f="unit"></select>
            <label data-level>Weighting</label><select data-f="weighting" data-level></select>
            <label data-level>Time</label><select data-f="time" data-level></select>
            <label>Digits</label><select data-f="digits"></select>
            <label>History</label><input type="checkbox" data-f="history">
        </div>`;
    panel.el = el;
    panel.hist = [];
    panels.push(panel);
    $("mt-grid").appendChild(el);
    fillSettings(panel);
    el.querySelector(".meter-close").addEventListener("click", () => {
        panels = panels.filter(q => q !== panel);
        el.remove();
        save();
    });
    el.querySelector(".meter-set").addEventListener("click", () => {
        const s = el.querySelector(".meter-settings");
        s.hidden = !s.hidden;
    });
    el.querySelectorAll(".meter-settings [data-f]").forEach(c => c.addEventListener("change", () => {
        const f = c.dataset.f;
        panel[f] = c.type === "checkbox" ? c.checked : (f === "ch" || f === "digits" ? parseInt(c.value, 10) : c.value);
        panel.hist = [];
        fillSettings(panel);
        render(panel);
        save();
    }));
    el.addEventListener("dragstart", ev => { el.classList.add("dragging"); ev.dataTransfer.setData("text/plain", String(panel.id)); });
    el.addEventListener("dragend", () => el.classList.remove("dragging"));
    el.addEventListener("dragover", ev => ev.preventDefault());
    el.addEventListener("drop", ev => {
        ev.preventDefault();
        const from = panels.find(q => String(q.id) === ev.dataTransfer.getData("text/plain"));
        if (!from || from === panel) return;
        panels = panels.filter(q => q !== from);
        panels.splice(panels.indexOf(panel), 0, from);
        $("mt-grid").insertBefore(from.el, el);
        save();
    });
    render(panel);
    if (store) save();
}

function fillSettings(p) {
    const el = p.el, r = READINGS[p.reading];
    const fill = (f, items, value) => {
        const s = el.querySelector(`[data-f="${f}"]`);
        s.innerHTML = "";
        items.forEach(([v, t]) => s.add(new Option(t, String(v))));
        s.value = String(value);
    };
    fill("ch", Array.from({length: Math.max(channels, p.ch + 1)}, (_, c) => [c, `${c + 1}`]), p.ch);
    fill("unit", r.units.map(u => [u, u]), p.unit);
    fill("weighting", Object.entries(WEIGHTINGS), p.weighting);
    fill("time", Object.entries(TIMES), p.time);
    fill("digits", [0, 1, 2, 3, 4, 5, 6].map(d => [d, `${d}`]), p.digits);
    el.querySelector('[data-f="history"]').checked = !!p.history;
    el.querySelectorAll("[data-level]").forEach(e => { e.hidden = p.reading !== "level"; });
    el.querySelector(".meter-title").textContent = title(p);
    el.querySelector(".meter-title").title = longTitle(p);
    el.querySelector(".meter-value .unit").textContent = p.unit === "ratio" ? "" : p.unit;
    el.querySelector("canvas").hidden = !p.history;
}

function drawHistory(p) {
    const cv = p.el.querySelector("canvas");
    if (cv.hidden) return;
    const w = cv.clientWidth, h = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
        cv.width = Math.round(w * dpr);
        cv.height = Math.round(h * dpr);
    }
    const g = cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    const v = p.hist.filter(x => x !== null);
    if (v.length < 2) return;
    let lo = Math.min(...v), hi = Math.max(...v);
    if (hi - lo < 1e-12) { lo -= 0.5; hi += 0.5; }
    g.strokeStyle = cssVar(TRACES[p.ch % TRACES.length]) || "currentColor";
    g.lineWidth = 1.5;
    g.beginPath();
    let started = false;
    p.hist.forEach((x, i) => {
        if (x === null) { started = false; return; }
        // the newest value at the right edge, older ones to its left, as on a strip chart
        const X = ((HISTORY - p.hist.length + i) / (HISTORY - 1)) * w, Y = h - 2 - ((x - lo) / (hi - lo)) * (h - 4);
        if (started) g.lineTo(X, Y); else { g.moveTo(X, Y); started = true; }
    });
    g.stroke();
}

function render(p) {
    const v = valueOf(p);
    p.el.querySelector(".meter-value .num").textContent = format(v, p.digits);
    drawHistory(p);
}

function onUpdate(source) {
    panels.forEach(p => {
        const src = READINGS[p.reading].src;
        const mine = source === "meters" ? (src === "meters" || src === "level") : (src === "spectrum" || src === "waveform");
        if (!mine) return;
        const v = valueOf(p);
        if (p.history) {
            p.hist.push(v);
            if (p.hist.length > HISTORY) p.hist.shift();
        }
        render(p);
    });
}

function showState(m) {
    const st = $("status");
    st.textContent = m.status;
    st.className = "status-" + m.level;
}

function showMeters(m) {
    lastMeters = m;
    if (m.channels.length !== channels) {
        channels = m.channels.length;
        refillChannels();
    }
    const c = m.channels.find(x => x.clipped);
    $("mt-info").textContent = `${channels} input channel${channels === 1 ? "" : "s"}; interval ` +
        `${(m.interval_s * 1000).toFixed(0)} ms; Leq over ${m.channels.length ? m.channels[0].leq_seconds.toFixed(1) : 0} s` +
        (c ? "; a channel reached full scale" : "") + (m.channels.some(x => x.break) ? "; a break in the data" : "");
    onUpdate("meters");
}

function refillChannels() {
    const s = $("mt-add-ch"), keep = s.value;
    s.innerHTML = "";
    for (let c = 0; c < channels; c++) s.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (keep && parseInt(keep, 10) < channels) s.value = keep;
    panels.forEach(fillSettings);
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    ws.onopen = () => {
        send({type: "views", scope: false, spectrum: false, spectrogram: false, meters: true});
        send({type: "meters", interval_s: parseFloat($("mt-interval").value)});
    };
    ws.onmessage = ev => {
        if (typeof ev.data !== "string") return;
        const m = JSON.parse(ev.data);
        if (m.type === "state") showState(m);
        else if (m.type === "meters") showMeters(m);
        else if (m.type === "readout") { lastReadout = m; onUpdate("readout"); }
    };
    ws.onclose = () => {
        const st = $("status");
        st.textContent = "the gateway is not reachable; retrying";
        st.className = "status-error";
        setTimeout(connect, 1000);
    };
}

// ---- controls -------------------------------------------------------------------------------------------------------

Object.entries(READINGS).forEach(([k, r]) => $("mt-add-reading").add(new Option(r.label, k)));
refillChannels();
$("mt-add").addEventListener("click", () => {
    const reading = $("mt-add-reading").value;
    addPanel({reading, ch: parseInt($("mt-add-ch").value || "0", 10),
              digits: reading === "peak_freq" || reading === "freq" ? 2 : 3});
});
$("mt-interval").addEventListener("change", () => {
    send({type: "meters", interval_s: parseFloat($("mt-interval").value)});
    save();
});
$("mt-reset").addEventListener("click", () => {
    send({type: "meters", action: "reset"});
    panels.forEach(p => { p.hist = []; });
});
$("mt-default").addEventListener("click", () => {
    panels.forEach(p => p.el.remove());
    panels = [];
    DEFAULTS.forEach(p => addPanel(p, false));
    save();
});
window.addEventListener("resize", () => panels.forEach(drawHistory));
load();
connect();
