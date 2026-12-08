// The page: draws the scope and spectrum traces the gateway sends, and sends the settings back
// (notes/framework/interfaces.md, Section 8). Colours are read from the CSS variables of style.css and theme.css.
"use strict";

const $ = id => document.getElementById(id);
const cssVar = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const TRACES = ["--ch1", "--ch2", "--ch3", "--ch4"];
const KIND_SCOPE = 1, KIND_SPECTRUM = 2, FLAG_MINMAX = 1;
const FONT = '12px "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif';  // small, 12/16 [U5]

let ws = null;
let synced = false;  // controls set from the gateway's first state message
let state = null;
let scopeFrame = null, specFrame = null;
let drawPending = false;

// ---- plots ----------------------------------------------------------------------------------------------------------

class Plot {
    constructor(canvas) {
        this.canvas = canvas;
        this.ctx = canvas.getContext("2d");
        this.m = {l: 60, r: 14, t: 10, b: 30};
        new ResizeObserver(() => { this.resize(); onResize(); }).observe(canvas);
        this.resize();
    }

    resize() {
        const r = this.canvas.getBoundingClientRect();
        this.dpr = window.devicePixelRatio || 1;
        this.w = Math.max(1, r.width);
        this.h = Math.max(1, r.height);
        this.canvas.width = Math.round(this.w * this.dpr);
        this.canvas.height = Math.round(this.h * this.dpr);
        this.ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    }

    get pw() { return this.w - this.m.l - this.m.r; }
    get ph() { return this.h - this.m.t - this.m.b; }

    begin() {
        const c = this.ctx;
        c.clearRect(0, 0, this.w, this.h);
        c.fillStyle = cssVar("--plot");
        c.fillRect(this.m.l, this.m.t, this.pw, this.ph);
        c.font = FONT;
    }

    gridX(x, label) {
        const c = this.ctx, X = Math.round(this.m.l + x) + 0.5;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(X, this.m.t); c.lineTo(X, this.m.t + this.ph); c.stroke();
        if (label !== null) {
            c.fillStyle = cssVar("--text2");
            c.textAlign = "center"; c.textBaseline = "top";
            c.fillText(label, X, this.m.t + this.ph + 6);
        }
    }

    gridY(y, label) {
        const c = this.ctx, Y = Math.round(this.m.t + y) + 0.5;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(this.m.l, Y); c.lineTo(this.m.l + this.pw, Y); c.stroke();
        if (label !== null) {
            c.fillStyle = cssVar("--text2");
            c.textAlign = "right"; c.textBaseline = "middle";
            c.fillText(label, this.m.l - 6, Y);
        }
    }

    frame(xUnit, yUnit) {
        const c = this.ctx;
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1;
        c.strokeRect(this.m.l + 0.5, this.m.t + 0.5, this.pw - 1, this.ph - 1);
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(yUnit, 4, this.m.t);
        c.textAlign = "right";
        c.fillText(xUnit, this.w - this.m.r, this.m.t + this.ph + 6);
    }

    clip() {
        this.ctx.save();
        this.ctx.beginPath();
        this.ctx.rect(this.m.l, this.m.t, this.pw, this.ph);
        this.ctx.clip();
    }

    unclip() { this.ctx.restore(); }

    message(text) {
        const c = this.ctx;
        c.fillStyle = cssVar("--text-disabled");
        c.textAlign = "center"; c.textBaseline = "middle";
        c.fillText(text, this.m.l + this.pw / 2, this.m.t + this.ph / 2);
    }
}

const scopePlot = new Plot($("scope"));
const specPlot = new Plot($("spectrum"));

function niceStep(range, n) {
    const raw = range / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
    return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
}

function fmt(v, step) {
    const d = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
    return (Math.abs(v) < step / 1e6 ? 0 : v).toFixed(d).replace("-", "−");
}

function drawScope() {
    const P = scopePlot, c = P.ctx;
    P.begin();
    const vr = parseFloat($("vrange").value);
    const span = parseFloat($("span").value);
    const x0 = scopeFrame ? scopeFrame.x0 : -0.1 * span;
    const xs = span >= 0.5 ? 1 : 1e3, xUnit = span >= 0.5 ? "s" : "ms";
    const X = t => (t - x0) / span * P.pw;
    const Y = v => (1 - (v + vr) / (2 * vr)) * P.ph;
    for (let i = 0; i <= 10; i++) {
        const t = x0 + i * span / 10;
        P.gridX(X(t), i % 2 === 0 ? fmt(t * xs, span * xs / 10) : null);
    }
    for (let i = 0; i <= 8; i++) {
        const v = -vr + i * vr / 4;
        P.gridY(Y(v), i % 2 === 0 ? fmt(v, vr / 4) : null);
    }
    P.clip();
    // trigger time and level
    if ($("tmode").value !== "free") {
        c.strokeStyle = cssVar("--marker");
        c.lineWidth = 1;
        const tx = Math.round(P.m.l + X(0)) + 0.5, ty = Math.round(P.m.t + Y(parseFloat($("tlevel").value) || 0)) + 0.5;
        c.beginPath(); c.moveTo(tx, P.m.t); c.lineTo(tx, P.m.t + P.ph); c.stroke();
        c.beginPath(); c.moveTo(P.m.l, ty); c.lineTo(P.m.l + P.pw, ty); c.stroke();
    }
    if (scopeFrame) {
        const f = scopeFrame, mm = (f.flags & FLAG_MINMAX) !== 0;
        for (let ch = 0; ch < f.channels; ch++) {
            const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            c.beginPath();
            if (mm) {
                const n = f.points / 2;
                for (let i = 0; i < n; i++) {
                    const x = P.m.l + X(f.x0 + (i + 0.5) * f.dx);
                    if (i === 0) c.moveTo(x, P.m.t + Y(d[0]));
                    else c.lineTo(x, P.m.t + Y(d[2 * i]));
                    c.lineTo(x, P.m.t + Y(d[2 * i + 1]));
                }
            } else {
                for (let i = 0; i < f.points; i++) {
                    const x = P.m.l + X(f.x0 + i * f.dx), y = P.m.t + Y(d[i]);
                    if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
                }
            }
            c.stroke();
        }
    }
    P.unclip();
    if (!scopeFrame) P.message("no data");
    P.frame(xUnit, "FS");
}

function drawSpectrum() {
    const P = specPlot, c = P.ctx;
    P.begin();
    const rate = state && state.input ? state.input.rate : 48000;
    const fmax = rate / 2, log = $("xaxis").value === "log";
    const df = specFrame ? specFrame.dx : rate / 8192;
    const fmin = log ? Math.max(10, df) : 0;
    const top = 0, bottom = parseFloat($("ybottom").value);
    const lfmin = Math.log10(fmin), lfmax = Math.log10(fmax);
    const X = f => log ? (Math.log10(f) - lfmin) / (lfmax - lfmin) * P.pw : (f - fmin) / (fmax - fmin) * P.pw;
    const Y = db => (top - db) / (top - bottom) * P.ph;
    if (log) {
        for (let dec = Math.floor(lfmin); dec <= Math.ceil(lfmax); dec++) {
            for (let k = 1; k <= 9; k++) {
                const f = k * Math.pow(10, dec);
                if (f < fmin || f > fmax) continue;
                const lab = k === 1 ? (f >= 1000 ? (f / 1000) + "k" : String(f)) : null;
                P.gridX(X(f), lab);
            }
        }
    } else {
        const st = niceStep(fmax - fmin, 10);
        for (let f = 0; f <= fmax + 1e-9; f += st) P.gridX(X(f), f >= 1000 ? fmt(f / 1000, st / 1000) + "k" : fmt(f, st));
    }
    const dy = (top - bottom) > 100 ? 20 : 10;
    for (let db = top; db >= bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    P.clip();
    if (specFrame) {
        const f = specFrame;
        for (let ch = 0; ch < f.channels; ch++) {
            const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            c.beginPath();
            // Several bins in one pixel column: draw the column's lowest and highest value; otherwise join the bins.
            let col = null, lo = 0, hi = 0, started = false;
            const flush = () => {
                if (col === null) return;
                const x = P.m.l + col + 0.5;
                if (!started) { c.moveTo(x, P.m.t + Y(hi)); started = true; } else c.lineTo(x, P.m.t + Y(hi));
                if (lo !== hi) c.lineTo(x, P.m.t + Y(lo));
            };
            for (let i = 0; i < f.points; i++) {
                const fr = f.x0 + i * f.dx;
                if (fr < fmin || fr > fmax) continue;
                const xc = Math.floor(X(fr));
                if (xc !== col) { flush(); col = xc; lo = hi = d[i]; }
                else { lo = Math.min(lo, d[i]); hi = Math.max(hi, d[i]); }
            }
            flush();
            c.stroke();
        }
    }
    P.unclip();
    if (!specFrame) P.message("no data");
    P.frame("Hz", "dBFS");
}

function requestDraw() {
    if (drawPending) return;
    drawPending = true;
    requestAnimationFrame(() => { drawPending = false; drawScope(); drawSpectrum(); });
}

function onResize() {
    requestDraw();
    sendScope();
}

// ---- messages ---------------------------------------------------------------------------------------------------------

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj));
}

function sendScope() {
    send({type: "scope", span: parseFloat($("span").value), mode: $("tmode").value,
          level: parseFloat($("tlevel").value) || 0, channel: parseInt($("tchan").value || "0", 10),
          pixels: Math.max(100, Math.round(scopePlot.pw * scopePlot.dpr))});
}

function sendSpectrum(extra) {
    send(Object.assign({type: "spectrum", nfft: parseInt($("nfft").value, 10), window: $("window").value,
                        averages: parseInt($("averages").value, 10) || 1}, extra || {}));
}

function outputMask() {
    let mask = 0;
    document.querySelectorAll("#outs input").forEach((el, i) => { if (el.checked) mask |= 1 << i; });
    return mask;
}

function sendTone(on) {
    const mask = outputMask();
    // The engine reads a mask of 0 as every channel, so a tone with no output ticked is switched off instead.
    if (mask === 0) on = false;
    send({type: "tone", on: on, freq_hz: parseFloat($("freq").value), dbfs: parseFloat($("level").value),
          channels: mask});
}

function parseFrame(buf) {
    const dv = new DataView(buf);
    const f = {kind: dv.getUint32(0, true), channels: dv.getUint32(4, true), points: dv.getUint32(8, true),
               flags: dv.getUint32(12, true), x0: dv.getFloat64(16, true), dx: dv.getFloat64(24, true)};
    f.data = new Float32Array(buf, 32, f.channels * f.points);
    return f;
}

function setOptions(select, n, label) {
    const keep = select.value;
    if (select.options.length === n) return;
    select.innerHTML = "";
    for (let i = 0; i < n; i++) select.add(new Option(label(i), String(i)));
    if (keep && parseInt(keep, 10) < n) select.value = keep;
}

function setOutputs(n) {
    const box = $("outs");
    if (n === 0) { box.textContent = "no output stream"; return; }
    if (box.querySelectorAll("input").length === n) return;
    box.textContent = "";
    for (let i = 0; i < n; i++) {
        const lab = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox"; cb.checked = true;
        cb.addEventListener("change", () => { if (state && state.tone.on) sendTone(true); });
        lab.append(cb, " " + (i + 1) + " ");
        box.append(lab);
    }
}

function streamText(s, title) {
    if (!s) return `<div>${title}: none</div>`;
    return `<div>${title}: ${esc(s.device)}<br>${s.rate} Hz, ${s.channels} channels, ${s.format}, ${s.share_mode}, ` +
           `${s.wait_mode}-driven, buffer ${s.buffer_frames} frames, measured ${s.measured_rate_hz.toFixed(2)} Hz, ` +
           `${s.state}</div>`;
}

function esc(t) {
    return String(t).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
}

function showState(m) {
    state = m;
    const st = $("status");
    st.textContent = m.status;
    st.className = "status-" + m.level;
    if (!synced) {
        $("span").value = String(m.scope.span);
        $("tmode").value = m.scope.mode;
        $("tlevel").value = m.scope.level;
        $("nfft").value = String(m.spectrum.nfft);
        $("window").value = m.spectrum.window;
        $("averages").value = m.spectrum.averages;
        $("freq").value = m.tone.freq_hz;
        $("level").value = m.tone.dbfs;
        $("run").textContent = m.running ? "Hold" : "Run";
        synced = true;
        sendScope();
    }
    setOptions($("tchan"), m.input ? m.input.channels : 0, i => "Channel " + (i + 1));
    if (m.input && String(m.scope.channel) !== $("tchan").value) $("tchan").value = String(m.scope.channel);
    setOutputs(m.output ? m.output.channels : 0);
    const t = m.tone;
    let ts = t.on ? `Playing ${t.freq_hz} Hz at ${t.applied_dbfs !== null ? t.applied_dbfs.toFixed(1) : t.dbfs} dBFS`
                  : "Off";
    if (t.message) ts += ` (${esc(t.message)})`;
    $("tone-state").innerHTML = ts;
    $("tone-state").className = t.on ? "small accent-text" : "small";
    let e = "";
    if (m.engine) e += `<div>Engine process ${m.engine.pid}</div>`;
    e += streamText(m.input, "Input") + streamText(m.output, "Output");
    if (m.input) {
        const rows = Object.entries(m.input.counters).filter(([k, v]) => v !== 0 && k !== "packets")
            .map(([k, v]) => `<tr><td>${k.replace(/_/g, " ")}</td><td class="num">${v}</td></tr>`).join("");
        e += `<div>Input packets: ${m.input.counters.packets}</div>`;
        if (rows) e += `<table class="counters">${rows}</table>`;
    }
    if (m.last_error) e += `<div class="status-error">${esc(m.last_error)}</div>`;
    e += `<div>Accent colour from ${m.accent_source === "UISettings" ? "Windows settings" : "the fallback value"}</div>`;
    $("engine").innerHTML = e;
    $("events").innerHTML = m.events.length ? m.events.slice().reverse().map(ev =>
        `<div>${ev.number}: ${esc(ev.name)}, stream ${ev.stream}, index ${ev.index}` +
        (ev.arg0 ? `, ${ev.arg0}` : "") + `</div>`).join("") : "none";
    if (m.spectrum.bin_hz) $("spec-info").textContent = `bin width ${m.spectrum.bin_hz.toFixed(3)} Hz`;
    requestDraw();
}

function showReadout(m) {
    const bin = state && state.spectrum.bin_hz ? state.spectrum.bin_hz : 1;
    const dec = Math.max(0, Math.min(4, 2 - Math.floor(Math.log10(bin))));
    $("peaks").innerHTML = m.peaks.map(p =>
        `<p><span style="color: var(${TRACES[p.channel % TRACES.length]})">Channel ${p.channel + 1}</span>: largest ` +
        `tone ${p.freq_hz.toFixed(dec)} Hz, ${p.level_dbfs.toFixed(2).replace("-", "−")} dBFS</p>`).join("");
    let si = $("tmode").value === "free" ? "free running" : (m.triggered ? "triggered" : "waiting for a trigger");
    if (m.missed_frames) si += `, ${m.missed_frames} frames missed by the gateway`;
    $("scope-info").textContent = si;
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    ws.binaryType = "arraybuffer";
    ws.onopen = () => { synced = false; };
    ws.onmessage = ev => {
        if (typeof ev.data === "string") {
            const m = JSON.parse(ev.data);
            if (m.type === "state") showState(m);
            else if (m.type === "readout") showReadout(m);
        } else {
            const f = parseFrame(ev.data);
            if (f.kind === KIND_SCOPE) scopeFrame = f;
            else if (f.kind === KIND_SPECTRUM) specFrame = f;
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

// ---- controls -----------------------------------------------------------------------------------------------------------

["span", "tmode", "tlevel", "tchan"].forEach(id => $(id).addEventListener("change", () => {
    scopeFrame = null; sendScope(); requestDraw();
}));
$("vrange").addEventListener("change", requestDraw);
$("xaxis").addEventListener("change", requestDraw);
$("ybottom").addEventListener("change", requestDraw);
["nfft", "window", "averages"].forEach(id => $(id).addEventListener("change", () => sendSpectrum()));
$("clear").addEventListener("click", () => sendSpectrum({clear: true}));
$("run").addEventListener("click", () => {
    const running = $("run").textContent !== "Hold";
    $("run").textContent = running ? "Hold" : "Run";
    send({type: "run", running: running});
});
$("tone-on").addEventListener("click", () => sendTone(true));
$("tone-off").addEventListener("click", () => sendTone(false));
["freq", "level"].forEach(id => $(id).addEventListener("change", () => { if (state && state.tone.on) sendTone(true); }));

connect();
requestDraw();
