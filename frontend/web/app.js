// The page: draws the scope, spectrum and spectrogram that the gateway sends, and sends the settings back
// (notes/framework/interfaces.md, Section 8). Colours are read from the CSS variables of style.css and theme.css; the
// spectrogram's colour maps come from colormaps.js.
"use strict";

const $ = id => document.getElementById(id);
const cssVar = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const TRACES = ["--ch1", "--ch2", "--ch3", "--ch4"];
const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, FLAG_MINMAX = 1, FLAG_CROSS = 2;
const FONT = '12px "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif';  // small, 12/16 [U5]
const SGRAM_MAX_BYTES = 64 * 1024 * 1024;  // memory for the spectrogram's rows
const SGRAM_MAX_ROWS = 4096;

let ws = null;
let synced = false;  // controls set from the gateway's first state message
let state = null;
let scopeFrame = null, specFrame = null;
let drawPending = false;

// ---- plots ----------------------------------------------------------------------------------------------------------

class Plot {
    constructor(canvas, marginRight) {
        this.canvas = canvas;
        this.ctx = canvas.getContext("2d");
        this.m = {l: 60, r: marginRight, t: 10, b: 30};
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

    get pw() { return Math.max(1, this.w - this.m.l - this.m.r); }
    get ph() { return Math.max(1, this.h - this.m.t - this.m.b); }
    get visible() { return this.canvas.offsetParent !== null; }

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
        c.fillText(xUnit, this.m.l + this.pw, this.m.t + this.ph + 18);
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

// The spectrum and the spectrogram share the right margin (the spectrogram's colour bar), so that in the waterfall
// orientation their frequency axes line up.
const scopePlot = new Plot($("scope"), 14);
const specPlot = new Plot($("spectrum"), 70);
const sgramPlot = new Plot($("spectrogram"), 70);

function niceStep(range, n) {
    const raw = range / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
    return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
}

function fmt(v, step) {
    const d = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
    return (Math.abs(v) < step / 1e6 ? 0 : v).toFixed(d).replace("-", "−");
}

// The frequency axis shared by the spectrum and the spectrogram: range, position of a frequency as a fraction of the
// axis, the frequency at a fraction, and the grid lines with their labels.
function freqAxis(rate, df) {
    const log = $("xaxis").value === "log";
    const fmax = rate / 2, fmin = log ? Math.max(10, df) : 0;
    const lmin = Math.log10(fmin), lmax = Math.log10(fmax);
    const ax = {
        log, fmin, fmax,
        frac: f => log ? (Math.log10(f) - lmin) / (lmax - lmin) : (f - fmin) / (fmax - fmin),
        at: u => log ? Math.pow(10, lmin + u * (lmax - lmin)) : fmin + u * (fmax - fmin),
        ticks: [],
    };
    if (log) {
        for (let dec = Math.floor(lmin); dec <= Math.ceil(lmax); dec++) {
            for (let k = 1; k <= 9; k++) {
                const f = k * Math.pow(10, dec);
                if (f < fmin || f > fmax) continue;
                ax.ticks.push({f, label: k === 1 ? (f >= 1000 ? (f / 1000) + "k" : String(f)) : null});
            }
        }
    } else {
        const st = niceStep(fmax - fmin, 10);
        for (let f = 0; f <= fmax + 1e-9; f += st)
            ax.ticks.push({f, label: f >= 1000 ? fmt(f / 1000, st / 1000) + "k" : fmt(f, st)});
    }
    return ax;
}

function inputRate() {
    return state && state.input ? state.input.rate : 48000;
}

function drawScope() {
    const P = scopePlot, c = P.ctx;
    if (!P.visible) return;
    P.begin();
    const vr = parseFloat($("vrange").value);
    const span = parseFloat($("span").value);
    const x0 = scopeFrame ? scopeFrame.x0 : -parseFloat($("tpos").value) * span;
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
    if ($("tmode").value !== "free") {  // trigger time and level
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
    if (!P.visible) return;
    P.begin();
    const rate = inputRate();
    const ax = freqAxis(rate, specFrame ? specFrame.dx : rate / 8192);
    const top = 0, bottom = parseFloat($("ybottom").value);
    const X = f => ax.frac(f) * P.pw;
    const Y = db => (top - db) / (top - bottom) * P.ph;
    for (const t of ax.ticks) P.gridX(X(t.f), t.label);
    const dy = (top - bottom) > 100 ? 20 : 10;
    for (let db = top; db >= bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    P.clip();
    if (specFrame) {
        const f = specFrame;
        const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1;  // the cross-spectrum comes last
        for (let ch = 0; ch < f.channels; ch++) {
            const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
            c.strokeStyle = cssVar(ch === crossRow ? "--cross" : TRACES[ch % TRACES.length]);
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
                if (fr < ax.fmin || fr > ax.fmax) continue;
                if (ch === crossRow && d[i] <= -299) {  // not positive (real part): leave a gap, not a plunge
                    flush();
                    col = null;
                    started = false;
                    continue;
                }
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

// ---- spectrogram ------------------------------------------------------------------------------------------------------
//
// The rows are kept as they arrive (dBFS per bin) in a ring of `cap` rows, and painted into an image of F frequency
// pixels by `cap` rows, F being the plot's extent along the frequency axis in device pixels. A new row paints one image
// row; a change of size, axis, colour map or colour scale repaints the image from the kept rows. Drawing puts the image
// into the plot with a transform for the orientation: waterfall (frequency across, newest row at the top) or classic
// (time across with the newest row at the right, frequency up).

const sg = {
    bins: 0, dx: 0, rowInterval: 0, channel: 0, cap: 0,
    rows: null, flags: null, head: 0, count: 0,
    img: document.createElement("canvas"), ictx: null, line: null,
    F: 0, key: "", lo: null, hi: null, w: null, lut: null,
};
sg.ictx = sg.img.getContext("2d");

function sgReset(bins, dx, rowInterval, channel) {
    const want = Math.ceil(parseFloat($("sg-history").value) / rowInterval);
    sg.cap = Math.max(16, Math.min(SGRAM_MAX_ROWS, want, Math.floor(SGRAM_MAX_BYTES / (4 * bins))));
    sg.bins = bins; sg.dx = dx; sg.rowInterval = rowInterval; sg.channel = channel;
    sg.rows = new Float32Array(sg.cap * bins);
    sg.flags = new Uint8Array(sg.cap);
    sg.head = 0; sg.count = 0;
    sg.key = "";  // repaint
}

function sgLut() {
    const map = COLORMAPS[$("sg-cmap").value] || COLORMAPS.viridis;
    const lut = new Uint8ClampedArray(256 * 4);
    for (let i = 0; i < 256; i++) {
        lut[4 * i] = Math.round(255 * map[i][0]);
        lut[4 * i + 1] = Math.round(255 * map[i][1]);
        lut[4 * i + 2] = Math.round(255 * map[i][2]);
        lut[4 * i + 3] = 255;
    }
    return lut;
}

// For each pixel column of the frequency axis: the bins whose centres fall in it (their largest value is shown), or,
// where the bins are wider than a pixel, the two bins around the column's centre and the weight for interpolating.
function sgColumns(F) {
    const ax = freqAxis(inputRate(), sg.dx);
    sg.lo = new Int32Array(F); sg.hi = new Int32Array(F); sg.w = new Float32Array(F);
    for (let c = 0; c < F; c++) {
        const fa = ax.at(c / F), fb = ax.at((c + 1) / F);
        const ia = Math.ceil(fa / sg.dx), ib = Math.ceil(fb / sg.dx) - 1;
        if (ib >= ia) {
            sg.lo[c] = Math.max(0, ia); sg.hi[c] = Math.min(sg.bins - 1, ib);
        } else {
            const u = Math.min(sg.bins - 1.000001, Math.max(0, ax.at((c + 0.5) / F) / sg.dx));
            sg.lo[c] = Math.floor(u); sg.hi[c] = -1; sg.w[c] = u - Math.floor(u);
        }
    }
}

function sgPaintRow(slot) {
    const F = sg.F, d = sg.line.data, lut = sg.lut, b0 = slot * sg.bins, r = sg.rows;
    const top = parseFloat($("sg-top").value), bottom = parseFloat($("sg-bottom").value), k = 255 / (top - bottom);
    for (let c = 0; c < F; c++) {
        let v;
        if (sg.hi[c] >= 0) {
            v = -Infinity;
            for (let i = sg.lo[c]; i <= sg.hi[c]; i++) if (r[b0 + i] > v) v = r[b0 + i];
        } else {
            const i = sg.lo[c], w = sg.w[c];
            v = (1 - w) * r[b0 + i] + w * r[b0 + i + 1];
        }
        const j = 4 * Math.max(0, Math.min(255, Math.round((v - bottom) * k)));
        d[4 * c] = lut[j]; d[4 * c + 1] = lut[j + 1]; d[4 * c + 2] = lut[j + 2]; d[4 * c + 3] = 255;
    }
    sg.ictx.putImageData(sg.line, 0, slot);
}

function sgPrepare() {
    const P = sgramPlot, waterfall = $("sg-orient").value === "waterfall";
    const F = Math.max(1, Math.round((waterfall ? P.pw : P.ph) * P.dpr));
    const key = [F, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("sg-cmap").value, $("sg-top").value,
                 $("sg-bottom").value, inputRate()].join(",");
    if (key === sg.key) return;
    sg.key = key;
    sg.F = F;
    sg.img.width = F;
    sg.img.height = sg.cap;  // also clears the image
    sg.line = sg.ictx.createImageData(F, 1);
    sg.lut = sgLut();
    sgColumns(F);
    for (let j = 0; j < sg.count; j++) sgPaintRow((sg.head - sg.count + j + sg.cap) % sg.cap);
}

function sgAddRows(buf) {
    const dv = new DataView(buf);
    const bins = dv.getUint32(8, true), dx = dv.getFloat64(24, true);
    const nrows = dv.getUint32(32, true), channel = dv.getUint32(36, true), rowInterval = dv.getFloat64(40, true);
    const flags = new Uint8Array(buf, 56, nrows);
    const data = new Float32Array(buf, 56 + nrows + ((4 - nrows % 4) % 4), nrows * bins);
    if (bins !== sg.bins || dx !== sg.dx || rowInterval !== sg.rowInterval || channel !== sg.channel)
        sgReset(bins, dx, rowInterval, channel);
    const painted = sg.key !== "" && sgramPlot.visible;
    for (let j = 0; j < nrows; j++) {
        sg.rows.set(data.subarray(j * bins, (j + 1) * bins), sg.head * bins);
        sg.flags[sg.head] = flags[j];
        if (painted) sgPaintRow(sg.head);
        sg.head = (sg.head + 1) % sg.cap;
        sg.count = Math.min(sg.count + 1, sg.cap);
    }
    if (!painted) sg.key = "";
}

function drawColourBar(P) {
    const c = P.ctx, x = P.m.l + P.pw + 10, w = 12, y0 = P.m.t, h = P.ph;
    const lut = sgLut();  // the colour map chosen now, even before any row has been painted with it
    for (let i = 0; i < 256; i++) {  // i = 255 at the top
        c.fillStyle = `rgb(${lut[4 * i]}, ${lut[4 * i + 1]}, ${lut[4 * i + 2]})`;
        const ya = y0 + h * (255 - i) / 256;
        c.fillRect(x, Math.floor(ya), w, Math.ceil(h / 256) + 1);
    }
    c.strokeStyle = cssVar("--frame");
    c.lineWidth = 1;
    c.strokeRect(x + 0.5, y0 + 0.5, w - 1, h - 1);
    const top = parseFloat($("sg-top").value), bottom = parseFloat($("sg-bottom").value);
    const st = (top - bottom) > 100 ? 40 : 20;
    c.fillStyle = cssVar("--text2");
    c.textAlign = "left"; c.textBaseline = "middle";
    for (let db = top; db >= bottom - 1e-9; db -= st) c.fillText(fmt(db, st), x + w + 4, y0 + (top - db) / (top - bottom) * h);
    c.textBaseline = "top";
    c.fillText("dBFS", x, y0 + h + 6);
}

function drawSpectrogram() {
    const P = sgramPlot, c = P.ctx;
    if (!P.visible) return;
    P.begin();
    const waterfall = $("sg-orient").value === "waterfall";
    const ax = freqAxis(inputRate(), sg.dx || inputRate() / 2048);
    const span = sg.cap ? sg.cap * sg.rowInterval : parseFloat($("sg-history").value);
    if (sg.count > 0) {
        sgPrepare();
        c.save();
        c.beginPath(); c.rect(P.m.l, P.m.t, P.pw, P.ph); c.clip();
        c.imageSmoothingEnabled = false;
        // Image coordinates (x: frequency pixel, y': row position, oldest 0 to newest cap - 1) to the screen.
        if (waterfall) c.transform(P.pw / sg.F, 0, 0, -P.ph / sg.cap, P.m.l, P.m.t + P.ph);
        else c.transform(0, -P.ph / sg.F, P.pw / sg.cap, 0, P.m.l, P.m.t + P.ph);
        const blit = (s0, n, y0) => { if (n > 0) c.drawImage(sg.img, 0, s0, sg.F, n, 0, y0, sg.F, n); };
        if (sg.count < sg.cap) blit(0, sg.count, sg.cap - sg.count);
        else { blit(sg.head, sg.cap - sg.head, 0); blit(0, sg.head, sg.cap - sg.head); }
        c.restore();
    }
    // Grid of the frequency axis and the time axis (seconds before the newest row).
    const tst = niceStep(span, 5);
    if (waterfall) {
        for (const t of ax.ticks) P.gridX(ax.frac(t.f) * P.pw, t.label);
        for (let t = 0; t <= span + 1e-9; t += tst) P.gridY(t / span * P.ph, fmt(-t, tst));
    } else {
        for (const t of ax.ticks) P.gridY((1 - ax.frac(t.f)) * P.ph, t.label);
        for (let t = 0; t <= span + 1e-9; t += tst) P.gridX((1 - t / span) * P.pw, fmt(-t, tst));
    }
    // Breaks in the data: a short tick on the time axis before each row that does not follow on.
    c.strokeStyle = cssVar("--marker");
    c.lineWidth = 1;
    for (let j = 0; j < sg.count; j++) {
        const slot = (sg.head - sg.count + j + sg.cap) % sg.cap;
        if (!sg.flags[slot] || j === 0) continue;
        const age = (sg.count - j) / sg.cap;  // fraction of the span before the newest row
        c.beginPath();
        if (waterfall) { const y = Math.round(P.m.t + age * P.ph) + 0.5; c.moveTo(P.m.l, y); c.lineTo(P.m.l + 8, y); }
        else { const x = Math.round(P.m.l + (1 - age) * P.pw) + 0.5; c.moveTo(x, P.m.t + P.ph); c.lineTo(x, P.m.t + P.ph - 8); }
        c.stroke();
    }
    if (sg.count === 0) P.message("no data");
    if (waterfall) P.frame("Hz", "s");
    else P.frame("s", "Hz");
    drawColourBar(P);
    if (sg.cap) {
        $("sgram-info").textContent = `channel ${sg.channel + 1}, a row every ${(sg.rowInterval * 1e3).toFixed(1)} ms, ` +
            `bin width ${sg.dx.toFixed(2)} Hz, ${span.toFixed(1)} s shown`;
    }
}

function requestDraw() {
    if (drawPending) return;
    drawPending = true;
    requestAnimationFrame(() => { drawPending = false; drawScope(); drawSpectrum(); drawSpectrogram(); });
}

function onResize() {
    requestDraw();
    sendScope();
}

// ---- messages ---------------------------------------------------------------------------------------------------------

function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj));
}

function sendScope(action) {
    const m = {type: "scope", span: parseFloat($("span").value), mode: $("tmode").value,
               level: parseFloat($("tlevel").value) || 0, channel: parseInt($("tchan").value || "0", 10),
               slope: $("tslope").value, position: parseFloat($("tpos").value),
               holdoff: (parseFloat($("tholdoff").value) || 0) / 1000,
               pixels: Math.max(100, Math.round(scopePlot.pw * scopePlot.dpr))};
    if (action) m.action = action;
    send(m);
}

function sendSpectrum(extra) {
    const [average, lengthBy] = $("avg").value.split(":");
    send(Object.assign({type: "spectrum", nfft: parseInt($("nfft").value, 10), window: $("window").value,
                        average, length_by: lengthBy, count: parseInt($("avg-count").value, 10) || 1,
                        seconds: parseFloat($("avg-seconds").value) || 1, cross: $("cross").value,
                        pair: [parseInt($("cross-a").value || "0", 10), parseInt($("cross-b").value || "1", 10)]},
                       extra || {}));
}

// Only the length the chosen averaging uses can be edited.
function averagingInputs() {
    const lengthBy = $("avg").value.split(":")[1];
    $("avg-count").disabled = lengthBy !== "count";
    $("avg-seconds").disabled = lengthBy !== "seconds";
}

function sendSpectrogram() {
    send({type: "spectrogram", nfft: parseInt($("sg-nfft").value, 10), window: $("sg-window").value,
          overlap: parseFloat($("sg-overlap").value), channel: parseInt($("sg-chan").value || "0", 10)});
}

function sendViews() {
    send({type: "views", scope: $("show-scope").checked, spectrum: $("show-spectrum").checked,
          spectrogram: $("show-spectrogram").checked});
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
    if (f.kind === KIND_SCOPE || f.kind === KIND_SPECTRUM) f.data = new Float32Array(buf, 32, f.channels * f.points);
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

// Windows' processing of a shared-mode input (interfaces.md Section 17). The panel is shown only while an input is
// open; the warning and its ways out only while Windows still applies an effect to the stream (Section 9.1).
let procProblem = null;  // whether the panel last showed a problem; it opens or folds itself when this changes

function showProcessing(m) {
    const s = m.input, p = s ? s.processing : null;
    $("proc-panel").hidden = !s;
    if (!s) return;
    const exclusive = s.share_mode === "exclusive";
    let line;
    if (exclusive) line = "Exclusive mode: Windows does not process this input.";
    else if (!p) line = "Shared mode; the gateway does not report Windows' processing.";
    else if (p.raw_active) line = "Shared mode, raw: Windows' processing is bypassed.";
    else line = "Shared mode with Windows' processing" + (p.raw_supported ? " (the device also offers a raw input)."
                                                                      : " (the device offers no raw input).");
    if (p && !exclusive && p.effects_known && !p.effects_on.length) line += " No effect is on.";
    if (p && !exclusive && !p.effects_known) line += " Windows does not list this stream's effects.";
    $("proc-line").textContent = line;
    const on = p && !exclusive ? p.effects_on : [];
    $("proc-warning").hidden = !on.length;
    if (on.length) {
        const fixed = on.filter(e => p.effects_fixed.includes(e));
        $("proc-effects").textContent = `Windows applies ${on.join(", ")} to this input, which alters what is measured.` +
            (fixed.length ? ` The stream cannot switch off ${fixed.join(", ")} itself.` : "");
        $("proc-raw").hidden = !(p.raw_supported && !p.raw_active);
        // The system-wide switch is offered only where the stream has no raw input (Section 17.3).
        $("proc-sysfx").hidden = p.sysfx_changed || p.raw_supported;
    }
    $("proc-changed").hidden = !(p && p.sysfx_changed);
    if (p && p.sysfx_changed)
        $("proc-changed-text").textContent = `Windows' audio enhancements for ${s.device} are switched off for every ` +
            "program until you restore them or the engine closes.";
    $("proc-shared").hidden = !exclusive;
    $("proc-default").hidden = !(p && !exclusive && p.raw_active);
    $("proc-reply").textContent = m.input_message || "";
    // Folded to one line while nothing needs the user; open by itself when an effect appears or the setting is
    // changed. Between those changes the user's own opening or folding stands.
    const problem = on.length > 0 || !!(p && p.sysfx_changed);
    if (problem !== procProblem) $("proc-fold").open = problem;
    procProblem = problem;
    const sum = $("proc-summary");
    if (problem) {
        sum.textContent = on.length ? on.join(", ") + " on" : "Windows setting changed";
        sum.className = "small status-warning";
    } else {
        sum.textContent = exclusive ? "exclusive, no processing" : (p && p.raw_active ? "raw, no processing"
                          : (p && p.effects_known ? "no effect on" : "shared"));
        sum.className = "small";
    }
}

function sendInput(action) {
    if (action === "sysfx_off") {
        const dev = state && state.input ? state.input.device : "this device";
        if (!confirm(`Switch off Windows' audio enhancements for ${dev}?\n\nThis changes a Windows setting that " +
                     "applies to every program using this device, until you restore it here or the engine closes. " +
                     "The engine notes the old value first, puts it back if the switch does not help, and puts it " +
                     "back at its next start if it stopped unexpectedly.`)) return;
        send({type: "input", action, consent: true});
        return;
    }
    send({type: "input", action});
}

function esc(t) {
    return String(t).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
}

const RUN_STATES = {running: "running", armed: "single: waiting for a trigger", stopped: "stopped"};

function showState(m) {
    state = m;
    const st = $("status");
    st.textContent = m.status;
    st.className = "status-" + m.level;
    if (!synced) {
        $("span").value = String(m.scope.span);
        $("tmode").value = m.scope.mode;
        $("tlevel").value = m.scope.level;
        $("tslope").value = m.scope.slope;
        $("tpos").value = String(m.scope.position);
        $("tholdoff").value = m.scope.holdoff * 1000;
        $("nfft").value = String(m.spectrum.nfft);
        $("window").value = m.spectrum.window;
        const avg = m.spectrum.average, by = (avg === "peak" || avg === "none") ? "unbounded" : m.spectrum.length_by;
        $("avg").value = avg + ":" + (avg === "exponential" && by === "unbounded" ? "count" : by);
        $("avg-count").value = m.spectrum.count;
        $("avg-seconds").value = m.spectrum.seconds;
        $("cross").value = m.spectrum.cross;
        averagingInputs();
        $("sg-nfft").value = String(m.spectrogram.nfft);
        $("sg-window").value = m.spectrogram.window;
        $("sg-overlap").value = String(m.spectrogram.overlap);
        $("freq").value = m.tone.freq_hz;
        $("level").value = m.tone.dbfs;
        $("run").textContent = m.running ? "Hold" : "Run";
        synced = true;
        sendScope();
        sendViews();
    }
    const nin = m.input ? m.input.channels : 0;
    setOptions($("tchan"), nin, i => "Channel " + (i + 1));
    setOptions($("sg-chan"), nin, i => "Channel " + (i + 1));
    if ($("cross-a").options.length !== nin) {
        setOptions($("cross-a"), nin, i => String(i + 1));
        setOptions($("cross-b"), nin, i => String(i + 1));
        if (nin >= 2) { $("cross-a").value = String(m.spectrum.pair[0]); $("cross-b").value = String(m.spectrum.pair[1]); }
    }
    for (const id of ["cross", "cross-a", "cross-b"]) $(id).disabled = nin < 2;
    if (m.input && String(m.scope.channel) !== $("tchan").value) $("tchan").value = String(m.scope.channel);
    if (m.input && String(m.spectrogram.channel) !== $("sg-chan").value) $("sg-chan").value = String(m.spectrogram.channel);
    $("scope-state").textContent = m.scope.run_state ? "Scope " + RUN_STATES[m.scope.run_state] : "";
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
    showProcessing(m);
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
    let si;
    if (m.run_state === "stopped") si = "stopped";
    else if (m.run_state === "armed") si = "single: waiting for a trigger";
    else si = $("tmode").value === "free" ? "free running" : (m.triggered ? "triggered" : "waiting for a trigger");
    if (m.missed_frames) si += `, ${m.missed_frames} frames missed by the gateway`;
    $("scope-info").textContent = si;
    // Averaging and, with the cross-spectrum on, how far noise the two channels do not share has gone down.
    const sp = state ? state.spectrum : null;
    if (!sp) return;
    const n = m.segments, N = m.target, secs = m.data_seconds !== undefined ? m.data_seconds.toFixed(1) : "?";
    let as;
    if (sp.average === "none") as = "Latest FFT frame only";
    else if (sp.average === "peak") as = `Peak hold over ${n} FFT frames`;
    else if (sp.average === "exponential") as = `Exponential, time constant ${N} FFT frames; ${n} so far`;
    else if (N > 0) as = `Linear: ${n} of ${N} FFT frames (${secs} s of data)`;
    else as = `Linear: ${n} FFT frames (${secs} s of data), until stopped`;
    if (m.complete) as += ", complete";
    else if (m.hold) as += ", stopped";
    $("avg-state").textContent = as;
    let ci = "";
    if (sp.cross !== "off" && n > 0) {
        // Equivalent number of averages: the linear mean of n segments; an exponential average of time constant N
        // settles at 2N - 1. The uncorrelated part falls as 1 / sqrt(m), 5 dB per tenfold more segments.
        const mEq = sp.average === "none" ? 1 : (sp.average === "exponential" && n > N ? 2 * N - 1 : n);
        ci = `Cross-spectrum of channels ${sp.pair[0] + 1} and ${sp.pair[1] + 1} (${sp.cross === "real" ? "real part" : "magnitude"}): ` +
             `noise the two channels do not share is about ${(5 * Math.log10(mEq)).toFixed(1)} dB below one channel's ` +
             `own floor after ${mEq} FFT frames (5 dB for every tenfold more; a little less with the 50 % overlap). ` +
             `Noise they share stays.`;
    }
    $("cross-info").textContent = ci;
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
            else if (f.kind === KIND_SPECTROGRAM) sgAddRows(ev.data);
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

["span", "tmode", "tlevel", "tchan", "tslope", "tpos", "tholdoff"].forEach(id => $(id).addEventListener("change", () => {
    if (!state || state.scope.run_state === "running") scopeFrame = null;
    sendScope(); requestDraw();
}));
$("scope-run").addEventListener("click", () => sendScope("run"));
$("scope-stop").addEventListener("click", () => sendScope("stop"));
$("scope-single").addEventListener("click", () => sendScope("single"));
$("vrange").addEventListener("change", requestDraw);
$("xaxis").addEventListener("change", requestDraw);
$("ybottom").addEventListener("change", requestDraw);
["nfft", "window", "avg-count", "avg-seconds", "cross", "cross-a", "cross-b"].forEach(id =>
    $(id).addEventListener("change", () => sendSpectrum()));
$("avg").addEventListener("change", () => { averagingInputs(); sendSpectrum(); });
$("avg-restart").addEventListener("click", () => sendSpectrum({action: "restart"}));
$("avg-stop").addEventListener("click", () => sendSpectrum({action: "stop"}));
$("avg-continue").addEventListener("click", () => sendSpectrum({action: "continue"}));
["sg-nfft", "sg-window", "sg-overlap", "sg-chan"].forEach(id => $(id).addEventListener("change", sendSpectrogram));
$("sg-history").addEventListener("change", () => {
    if (sg.bins) sgReset(sg.bins, sg.dx, sg.rowInterval, sg.channel);  // a new length starts empty
    requestDraw();
});
["sg-orient", "sg-cmap", "sg-top", "sg-bottom"].forEach(id => $(id).addEventListener("change", requestDraw));
// ---- window controls of the plot panels ------------------------------------------------------------------------------
//
// Minimize keeps a panel subscribed, so its data keep arriving (the spectrogram stores its rows and paints them on
// restore); Maximize gives one panel the whole plot area while the others keep running unseen; Close unsubscribes, so
// the gateway stops sending that plot. Only the spectrogram keeps data in the page that a close would lose, so closing
// it asks first. The Show boxes of the Display panel open and close the panels too.
const PANELS = ["scope", "spectrum", "spectrogram"];
const GLYPH = {min: "\uE921", max: "\uE922", restore: "\uE923"};  // Segoe Fluent Icons [U9]
let maxed = null;
const panelEl = v => $(v + "-panel");
const capButton = (v, act) => document.querySelector(`.caption[data-panel="${v}"] button[data-act="${act}"]`);

function label(b, glyph, text) {
    if (!b) return;
    b.textContent = glyph;
    b.title = text;
    b.setAttribute("aria-label", text);
}

function setMinimized(v, on) {
    panelEl(v).classList.toggle("minimized", on);
    label(capButton(v, "min"), on ? GLYPH.restore : GLYPH.min, on ? "Restore" : "Minimize (keeps receiving data)");
    requestDraw();
}

function setMaximized(v) {
    maxed = maxed === v ? null : v;
    document.querySelector(".plots").classList.toggle("maximized", maxed !== null);
    for (const p of PANELS) {
        panelEl(p).classList.toggle("maxed", p === maxed);
        label(capButton(p, "max"), p === maxed ? GLYPH.restore : GLYPH.max, p === maxed ? "Restore" : "Maximize");
    }
    if (maxed !== null) setMinimized(maxed, false);
    requestDraw();
}

function setOpen(v, open) {
    if (!open && v === "spectrogram" && sg.count > 0 &&
        !confirm("Closing the spectrogram drops its history. Minimize keeps it running. Close the spectrogram?")) {
        $("show-" + v).checked = true;
        return;
    }
    $("show-" + v).checked = open;
    panelEl(v).style.display = open ? "" : "none";
    if (!open && maxed === v) setMaximized(v);
    sendViews();
    requestDraw();
}

PANELS.forEach(v => $("show-" + v).addEventListener("change", () => setOpen(v, $("show-" + v).checked)));
document.querySelectorAll(".caption button").forEach(b => b.addEventListener("click", () => {
    const v = b.closest(".caption").dataset.panel, act = b.dataset.act;
    if (act === "min") setMinimized(v, !panelEl(v).classList.contains("minimized"));
    else if (act === "max") setMaximized(v);
    else if (act === "close") setOpen(v, false);
}));
$("run").addEventListener("click", () => {
    const running = $("run").textContent !== "Hold";
    $("run").textContent = running ? "Hold" : "Run";
    send({type: "run", running: running});
});
$("tone-on").addEventListener("click", () => sendTone(true));
$("tone-off").addEventListener("click", () => sendTone(false));
for (const [id, action] of [["proc-raw", "raw"], ["proc-exclusive", "exclusive"], ["proc-settings", "open_settings"],
                            ["proc-sysfx", "sysfx_off"], ["proc-restore", "sysfx_restore"], ["proc-shared", "raw"],
                            ["proc-default", "default"]])
    $(id).addEventListener("click", () => sendInput(action));
["freq", "level"].forEach(id => $(id).addEventListener("change", () => { if (state && state.tone.on) sendTone(true); }));

averagingInputs();
connect();
requestDraw();
