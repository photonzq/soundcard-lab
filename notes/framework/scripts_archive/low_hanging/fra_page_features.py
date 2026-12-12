"""The FRA page's part of the low-hanging additions (framework_plan.md, Section 51), in fra.html, fra.js and style.css.

- A loop plot beside the phase plot's controls: Nyquist (Re H against Im H on equal scales, the unit circle and the
  critical point) or Nichols (gain in dB against the unwrapped phase, the critical points at 0 dB), with the nearest
  approach to the critical point and the sensitivity's peak it gives; the frequency cursor is shared with the other
  plots.
- Store and Compare: the response shown is kept (in the browser, for this page), and the next results are drawn over
  it (Overlay), or as the difference in dB and degrees from it (Difference), or as the ratio of magnitudes (Ratio).
- Limit lines: upper and lower limits of the magnitude read from a CSV file, drawn on the magnitude plot with the
  points outside marked, and a pass or fail line for the run.

Each edit replaces text that must occur exactly once; a second run finds its own text in place and changes nothing.
The files keep their line ends.

Usage: python fra_page_features.py <frontend/web>
"""
import sys
from pathlib import Path


def mi(s): return f"<mi>{s}</mi>"
def mn(s): return f"<mn>{s}</mn>"
def mo(s, plain=False): return f'<mo stretchy="false">{s}</mo>' if plain else f"<mo>{s}</mo>"
def row(*xs): return "<mrow>" + "".join(xs) + "</mrow>"
def sub(a, b): return f"<msub>{a}{b}</msub>"
def sup(a, b): return f"<msup>{a}{b}</msup>"
def frac(a, b): return f"<mfrac>{row(a)}{row(b)}</mfrac>"
def paren(*xs): return mo("(", True) + "".join(xs) + mo(")", True)
def absv(*xs): return mo("|", True) + "".join(xs) + mo("|", True)
def space(w="1em"): return f'<mspace width="{w}" />'
def inline(*xs): return '<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow>' + "".join(xs) + "</mrow></math>"
def block(*xs): return '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow>' + "".join(xs) + "</mrow></math>"


H, PHI, MINUS = mi("H"), mi("&#x3C6;"), mo("&#x2212;")
POLAR_HELP = (
    "The loop's response in one plot, from the gain and phase rows of the result shown (H1 solid, H2 dashed with a "
    "reference input), in the ratio the loop margins use: V/V where the calibration converts both channels, FS/FS "
    "otherwise. Nyquist draws " + block(H, mo("="), absv(H), sup(mi("e"), row(mi("i"), PHI)), mo(","), space(),
                                        mi("Re"), space("0.17em"), H, mo("="), absv(H), mi("cos"), space("0.17em"), PHI,
                                        mo(","), space(), mi("Im"), space("0.17em"), H, mo("="), absv(H), mi("sin"),
                                        space("0.17em"), PHI) +
    "on equal scales, with the unit circle dashed (where the curve meets it the gain is 0 dB) and the critical point "
    + inline(MINUS, mn("1")) + ", or " + inline(mo("+"), mn("1")) + " when Loop margins says the loop is unstable at "
    "0° (the response is then the ratio across an injection point, minus the loop gain). Only the measured positive "
    "frequencies are drawn; the negative ones would be the curve's mirror image in the real axis. For a loop gain "
    "measured with the loop opened, and an open loop that is stable itself, the closed loop is stable when the curve "
    "with its mirror image does not encircle the critical point. The line above the plot gives the curve's nearest "
    "approach to the critical point, " + block(sub(mi("d"), mi("min")), mo("="), sub(mi("min"), mi("f")), absv(mn("1"), mo("+"),
                                                  mi("L"), paren(mi("f"))), mo(","), space(),
                                         sub(absv(mi("S")), mi("max")), mo("="), frac(mn("1"), sub(mi("d"), mi("min")))) +
    "with " + inline(mi("L")) + " the loop gain and " + inline(mi("S"), mo("="), mn("1"), mo("/"), paren(mn("1"), mo("+"), mi("L")))
    + " the sensitivity, whose peak it gives in dB: a common single figure of robustness (6 dB is a usual limit). "
    "Nichols draws the gain in dB against the unwrapped phase in degrees, with the critical points at 0 dB and at the "
    "unstable phase plus any multiple of 360°: the phase margin is the curve's horizontal distance from the nearest "
    "one where it crosses 0 dB, the gain margin its vertical distance where it crosses that phase. Range limits the "
    "Nyquist plot to a square of that half width around 0, for a loop whose gain at low frequencies is large; All "
    "points fits the whole curve. The pointer on either plot moves the frequency cursor of the other plots.")

STORE_HELP = (
    "Store keeps the gain and phase of the response shown (its H1 with a reference input), in this browser for this "
    "page, until Clear or another Store. The results after it are drawn with it: Overlay draws it dotted under the "
    "response, in the units the response is shown in; Difference draws "
    + inline(mn("20"), sub(mi("log"), mn("10")), absv(H, mo("/"), sub(H, mi("s")))) + " in dB on the magnitude plot and "
    + inline(PHI, MINUS, sub(PHI, mi("s"))) + " in degrees, within ±180°, on the phase plot; Ratio draws "
    + inline(absv(H), mo("/"), absv(sub(H, mi("s")))) + " on the magnitude plot and the same phase difference. The "
    "stored response is read at the new result's frequencies by linear interpolation of its dB and degrees against "
    "the logarithm of the frequency, and is left out beyond its first and last frequency. Smoothing applies to the "
    "difference and the ratio as to the magnitude.")

LIMITS_HELP = (
    "Limits reads a CSV file of upper and lower limits of the magnitude: a line per frequency with the frequency in "
    "Hz, the upper limit and the lower limit, in dB of the magnitude's unit as shown (dB, or dB re 1 V/V with the "
    "calibration); an empty field or a dash is no limit at that frequency, a first line of names is skipped, and "
    "commas, semicolons or tabs separate the fields. Between two lines a limit runs straight against the logarithm of "
    "the frequency; before the first line and after the last there is none. The magnitude checked is the result's own "
    "(its H1, unsmoothed) at each frequency measured: a point fails above the upper or below the lower limit, the "
    "points that fail are circled, and the run passes when none fails. The line after the file's name gives the "
    "points checked, those that fail and the worst. The limits stay in this browser for this page until Clear.")

POLAR_SELECT = '''<label class="fra-phase-mode small">Loop plot
                        <select id="fra-loop" data-persist>
                            <option value="off" selected>Off</option>
                            <option value="nyquist">Nyquist</option>
                            <option value="nichols">Nichols</option>
                        </select>
                    </label>
                    '''

POLAR_PANEL = '''        <div id="fra-polar-panel" class="panel plot" hidden>
            <div class="plot-head">
                <h2 id="fra-polar-title">Nyquist plot</h2><button type="button" class="info" id="fra-polar-help-i" data-info="fra-polar-help" aria-label="Information">&#xE946;</button><div id="fra-polar-help" class="info-pop info-math" popover="manual">''' + POLAR_HELP + '''</div><span id="fra-polar-info" class="small value"></span><span id="fra-polar-cursor" class="cursor-readout small value"></span>
                <label class="fra-phase-mode small" id="fra-polar-range-label">Range
                    <select id="fra-polar-range" data-persist>
                        <option value="0" selected>All points</option>
                        <option value="2">&#xB1;2</option>
                        <option value="5">&#xB1;5</option>
                        <option value="20">&#xB1;20</option>
                    </select>
                </label>
            </div>
            <canvas id="fra-polar" aria-label="Nyquist or Nichols plot of the response"></canvas>
        </div>
'''

TOOLS_BAR = '''
        <div class="fra-result-bar fra-tools-bar">
            <span class="fra-tools"><button type="button" id="fra-store" title="Keeps the response shown, to compare the next results with" disabled>Store</button><button type="button" id="fra-store-clear" title="Forgets the stored response" disabled>Clear</button><label class="small" for="fra-compare">Compare</label><select id="fra-compare" data-persist>
                    <option value="overlay" selected>Overlay</option>
                    <option value="difference">Difference</option>
                    <option value="ratio">Ratio</option>
                </select><button type="button" class="info" id="fra-store-help-i" data-info="fra-store-help" aria-label="Information">&#xE946;</button><span id="fra-store-help" class="info-pop info-math" popover="manual">''' + STORE_HELP + '''</span><span id="fra-stored-info" class="small value">Nothing stored</span></span>
            <span class="fra-tools"><button type="button" id="fra-limits-load" title="Reads upper and lower limits of the magnitude from a CSV file">Limits&#x2026;</button><input id="fra-limits-file" type="file" accept=".csv,.txt" hidden><button type="button" id="fra-limits-clear" title="Forgets the limits" disabled>Clear</button><button type="button" class="info" id="fra-limits-help-i" data-info="fra-limits-help" aria-label="Information">&#xE946;</button><span id="fra-limits-help" class="info-pop" popover="manual">''' + LIMITS_HELP + '''</span><span id="fra-limits-info" class="small value"></span></span>
        </div>'''

CSS = '''
/* The FRA page's Store, Compare and Limits row (framework_plan.md, Section 51): its lines cut with an ellipsis, so
   that a longer verdict never moves the buttons. */
.fra-tools { display: flex; align-items: baseline; gap: 6px; min-width: 0; }
.fra-tools .value { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
/* the loop plot taller than the others: a Nyquist plot keeps equal scales on both axes */
#fra-polar-panel { min-height: 420px; }
'''

JS_BLOCK = r'''// ---- loop plots, a stored response and limit lines (framework_plan.md, Section 51) ----------------------------------

// The page's own memory in this browser: the stored response and the limits, as JSON; nothing where storage is denied.
const memory = {
    get(key) { try { return JSON.parse(localStorage.getItem(key) || "null"); } catch (_) { return null; } },
    set(key, v) {
        try { if (v === null) localStorage.removeItem(key); else localStorage.setItem(key, JSON.stringify(v)); } catch (_) {}
    },
};
const STORED_KEY = "scm-ui:/fra:stored", LIMITS_KEY = "scm-ui:/fra:limits";
let stored = memory.get(STORED_KEY);  // {run, method, f, db, deg}: H1's gain in dB of the raw ratio, unwrapped phase
let limits = memory.get(LIMITS_KEY);  // {name, f, upper, lower}: dB of the magnitude as shown, null for none
let limitsProblem = "";               // why the last file was refused
let polarMap = null;                  // the loop plot's points as last drawn (plot-area pixels), for the pointer

const wrapOrNull = v => (Number.isFinite(v) ? wrap180(v) : null);  // fra_math.js's wrap180, a gap kept a gap
const hzText = f => (f >= 1000 ? (f / 1000).toFixed(3) + " kHz" : f.toFixed(1) + " Hz");
function niceUp(v) {  // the smallest of 1, 2 and 5 times a power of ten at or above v
    const p = Math.pow(10, Math.floor(Math.log10(v))), m = v / p;
    return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
}

// The value at f of points (fs rising, vs with nulls), linear against log10 f; null outside fs and next to a null.
function interpLog(fs, vs, f) {
    const n = fs.length;
    if (!(f > 0) || n === 0 || f < fs[0] || f > fs[n - 1]) return null;
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (fs[mid] <= f) lo = mid; else hi = mid; }
    if (f === fs[lo]) return Number.isFinite(vs[lo]) ? vs[lo] : null;
    if (f === fs[hi]) return Number.isFinite(vs[hi]) ? vs[hi] : null;
    if (!Number.isFinite(vs[lo]) || !Number.isFinite(vs[hi])) return null;
    const t = (Math.log10(f) - Math.log10(fs[lo])) / (Math.log10(fs[hi]) - Math.log10(fs[lo]));
    return vs[lo] + t * (vs[hi] - vs[lo]);
}

// ---- Store and Compare ----

function storeResult() {
    if (!result) return;
    const rows = result.rows, anchor = result.normalized ? rows[0].indexOf(1000) : -1;
    const deg = result.unwrapped_phase_deg ?? unwrapPhase(rows[2], anchor);
    const order = rows[0].map((_, n) => n).filter(n => rows[0][n] > 0).sort((a, b) => rows[0][a] - rows[0][b]);
    stored = {run: result.run, method: result.method, f: order.map(n => rows[0][n]),
              db: order.map(n => (Number.isFinite(rows[1][n]) ? rows[1][n] : null)),
              deg: order.map(n => (Number.isFinite(deg[n]) ? deg[n] : null))};
    memory.set(STORED_KEY, stored);
    showStored();
    redraw();
}

function showStored() {
    put(el("store-clear"), "disabled", !stored);
    const text = stored ? `Stored: run ${stored.run}, ${stored.method === "impulse" ? "swept" : "stepped"}, ` +
        `${stored.f.length} points` : "Nothing stored";
    put(el("stored-info"), "textContent", text);
    put(el("stored-info"), "title", text);
}

// The magnitude or phase plot's comparison with the stored response: {ref} to draw under the response (Overlay), or
// {trace} to draw in place of it (Difference, Ratio); null without a stored response or on another plot.
function compared(item, frequencies, rows, anchor, scaleDb, wrapped, smooth) {
    const phase = item.id === "phase";
    if (!stored || !(phase || item.id === "magnitude")) return null;
    const mode = el("compare").value;
    const s = frequencies.map(f => interpLog(stored.f, phase ? stored.deg : stored.db, f));
    const cur = phase ? (result.unwrapped_phase_deg ?? unwrapPhase(rows[2], anchor)) : rows[1];
    if (mode === "overlay") {
        if (!phase) return {mode, ref: s.map(v => (v === null ? null : v + scaleDb))};
        if (wrapped) return {mode, ref: s.map(wrapOrNull)};
        // the stored phase on the branch of the response's, so that the two unwrapped curves lie together
        const gaps = cur.map((v, n) => (Number.isFinite(v) && s[n] !== null ? v - s[n] : null)).filter(v => v !== null);
        const turn = gaps.length ? 360 * Math.round(gaps.reduce((a, v) => a + v, 0) / gaps.length / 360) : 0;
        return {mode, ref: s.map(v => (v === null ? null : v + turn))};
    }
    let d = cur.map((v, n) => (Number.isFinite(v) && s[n] !== null ? v - s[n] : null));
    if (phase) return {mode, trace: d.map(wrapOrNull)};
    if (smooth > 0) d = smoothFractionalOctave(frequencies, d, smooth);
    return {mode, trace: mode === "ratio" ? d.map(v => (Number.isFinite(v) ? 10 ** (v / 20) : null)) : d};
}

// ---- limit lines ----

// {f, upper, lower} from the text of a CSV file, or {error}.
function parseLimits(text) {
    const f = [], upper = [], lower = [];
    const val = t => {
        const s = (t || "").trim();
        if (s === "" || s === "-") return null;
        const v = Number(s);
        return Number.isFinite(v) ? v : NaN;
    };
    for (const [i, line] of String(text).split(/\r?\n/).entries()) {
        const s = line.trim();
        if (!s || s.startsWith("#")) continue;
        const cells = s.split(/[,;\t]/);
        const fr = Number(cells[0].trim());
        if (cells[0].trim() === "" || !Number.isFinite(fr)) {
            if (f.length === 0) continue;  // a line of names before the first limit
            return {error: `line ${i + 1}: "${cells[0].trim()}" is not a frequency`};
        }
        const u = val(cells[1]), l = val(cells[2]);
        if (Number.isNaN(u) || Number.isNaN(l)) return {error: `line ${i + 1}: a limit that is not a number`};
        if (!(fr > 0)) return {error: `line ${i + 1}: the frequency must lie above 0 Hz`};
        if (u !== null && l !== null && u < l) return {error: `line ${i + 1}: the upper limit lies below the lower one`};
        f.push(fr); upper.push(u); lower.push(l);
    }
    if (f.length === 0) return {error: "no limits in the file"};
    for (let k = 1; k < f.length; k++) if (!(f[k] > f[k - 1])) return {error: "the frequencies must rise from line to line"};
    return {f, upper, lower};
}

function applyLimits(parsed, name) {
    if (parsed.error) limitsProblem = `Limits not read from ${name}: ${parsed.error}`;
    else {
        limits = {name, f: parsed.f, upper: parsed.upper, lower: parsed.lower};
        memory.set(LIMITS_KEY, limits);
        limitsProblem = "";
    }
    showLimits();
    redraw();
}

// The run's verdict: the points with a limit (n), those outside (out) and the worst; null without limits or result.
function limitVerdict() {
    if (!limits || !result) return null;
    const f = result.rows[0], g = result.rows[1], db = gainScale(result).db;
    let n = 0, out = 0, worst = null;
    const outside = [];
    f.forEach((fr, i) => {
        if (!Number.isFinite(g[i])) return;
        const v = g[i] + db, u = interpLog(limits.f, limits.upper, fr), l = interpLog(limits.f, limits.lower, fr);
        if (u === null && l === null) return;
        n++;
        const by = u !== null && v > u ? v - u : l !== null && v < l ? l - v : 0;
        if (by > 0) {
            out++;
            outside.push(i);
            if (!worst || by > worst.by) worst = {by, f: fr, above: u !== null && v > u};
        }
    });
    return {n, out, worst, outside};
}

function showLimits() {
    put(el("limits-clear"), "disabled", !limits);
    const info = el("limits-info");
    let text = "", cls = "small value";
    if (limitsProblem) { text = limitsProblem; cls += " status-error"; }
    else if (limits) {
        const v = limitVerdict();
        if (!v) text = `Limits ${limits.name}: no measurement yet`;
        else if (v.n === 0) text = `Limits ${limits.name}: no measured frequency within them`;
        else if (v.out === 0) { text = `Limits ${limits.name}: pass, ${v.n} points`; cls += " status-ok"; }
        else {
            text = `Limits ${limits.name}: fail at ${v.out} of ${v.n} points, worst ${v.worst.by.toFixed(2)} dB ` +
                   `${v.worst.above ? "above" : "below"} at ${hzText(v.worst.f)}`;
            cls += " status-error";
        }
    }
    put(info, "textContent", text);
    put(info, "title", text);
    put(info, "className", cls);
}

// The limits on the magnitude plot, at their own frequencies (a straight line against log f between them), and the
// points outside circled.
function drawLimits(p, xpos, ypos, fMin, fMax) {
    if (!limits) return;
    const c = p.ctx;
    c.save();
    c.strokeStyle = cssVar("--error");
    c.lineWidth = 1;
    for (const key of ["upper", "lower"]) {
        const vs = limits[key];
        c.beginPath();
        let open = false;
        for (let k = 0; k < limits.f.length; k++) {
            if (vs[k] === null) { open = false; continue; }
            const x = p.m.l + xpos(limits.f[k]), y = p.m.t + ypos(vs[k]);
            if (open) c.lineTo(x, y); else c.moveTo(x, y);
            open = true;
        }
        c.stroke();
    }
    const v = limitVerdict(), f = result.rows[0], db = gainScale(result).db;
    for (const i of v ? v.outside : []) {
        if (f[i] < fMin || f[i] > fMax) continue;
        c.beginPath();
        c.arc(p.m.l + xpos(f[i]), p.m.t + ypos(result.rows[1][i] + db), 5, 0, 2 * Math.PI);
        c.stroke();
    }
    c.restore();
}

// ---- Nyquist and Nichols ----

// The loop's points: per series (H1, and H2 with a reference) {f, db, deg} or null, in the ratio of the loop margins
// (marginsShift), the unstable phase, and the nearest approach to the critical point (+1 or -1) on H1.
function loopPoints(r) {
    const rows = r.rows, f = rows[0], shift = marginsShift();
    const dual = r.reference >= 0 && r.method !== "impulse";
    const anchor = r.normalized ? f.indexOf(1000) : -1;
    const critical = el("margins").value === "0" ? 0 : -180;
    const series = (dual ? [[1, 2], [3, 4]] : [[1, 2]]).map(([g, ph], i) => {
        const deg = i === 0 && r.unwrapped_phase_deg ? r.unwrapped_phase_deg : unwrapPhase(rows[ph], anchor);
        return f.map((fr, n) => (Number.isFinite(rows[g][n]) && Number.isFinite(deg[n]) ?
            {f: fr, db: rows[g][n] + shift, deg: deg[n]} : null));
    });
    const cx = critical === 0 ? 1 : -1;
    let nearest = null;
    for (const q of series[0]) {
        if (!q) continue;
        const m = 10 ** (q.db / 20), a = q.deg * Math.PI / 180;
        const d = Math.hypot(m * Math.cos(a) - cx, m * Math.sin(a));
        if (!nearest || d < nearest.d) nearest = {d, f: q.f};
    }
    return {series, critical, nearest, unit: gainScale(r).unit === "V/V" ? "V/V" : "FS/FS"};
}

function criticalMark(c, x, y, label) {
    c.save();
    c.strokeStyle = c.fillStyle = cssVar("--error");
    c.lineWidth = 2;
    c.beginPath();
    c.moveTo(x - 6, y); c.lineTo(x + 6, y); c.moveTo(x, y - 6); c.lineTo(x, y + 6);
    c.stroke();
    c.font = FONT;
    c.textAlign = "left"; c.textBaseline = "bottom";
    c.fillText(label, x + 5, y - 4);
    c.restore();
}

function drawPolar() {
    const p = polarPlot, kind = el("loop").value;
    if (kind === "off" || !p.visible) return;
    p.begin();
    polarMap = null;
    put(el("polar-title"), "textContent", kind === "nyquist" ? "Nyquist plot" : "Nichols plot");
    put(el("polar-range-label"), "hidden", kind !== "nyquist");
    const data = result ? loopPoints(result) : null;
    const all = data ? data.series.flat().filter(Boolean) : [];
    if (!all.length) {
        p.frame("", "");
        p.message(result ? "No point with both gain and phase" : "No measurement yet");
        putText(el("polar-cursor"), "");
        putText(el("polar-info"), "");
        return;
    }
    const {series, critical, nearest, unit} = data, c = p.ctx;
    let at;
    if (kind === "nyquist") {
        const re = q => 10 ** (q.db / 20) * Math.cos(q.deg * Math.PI / 180);
        const im = q => 10 ** (q.db / 20) * Math.sin(q.deg * Math.PI / 180);
        let r = Number(el("polar-range").value) || 0;
        if (!(r > 0)) r = niceUp(1.1 * Math.max(1.2, ...all.map(q => Math.max(Math.abs(re(q)), Math.abs(im(q))))));
        const side = Math.min(p.pw, p.ph), xr = r * p.pw / side, yr = r * p.ph / side;  // equal scales
        const X = x => (x + xr) / (2 * xr) * p.pw, Y = y => (yr - y) / (2 * yr) * p.ph;
        // a grid step of its own along each axis, the wider one with more lines
        const sx = niceStep(2 * xr, Math.max(4, Math.round(8 * xr / Math.max(xr, yr)))), sy = niceStep(2 * yr, 4);
        for (let x = Math.ceil(-xr / sx - 1e-9) * sx; x <= xr * (1 + 1e-9); x += sx) p.gridX(X(x), fmt(x, sx));
        for (let y = Math.ceil(-yr / sy - 1e-9) * sy; y <= yr * (1 + 1e-9); y += sy) p.gridY(Y(y), fmt(y, sy));
        at = q => [X(re(q)), Y(im(q))];
        p.clip();
        c.strokeStyle = cssVar("--text2");
        c.lineWidth = 1;
        c.setLineDash([4, 4]);
        c.beginPath();
        c.ellipse(p.m.l + X(0), p.m.t + Y(0), X(1) - X(0), Y(0) - Y(1), 0, 0, 2 * Math.PI);
        c.stroke();
        c.setLineDash([]);
        criticalMark(c, p.m.l + X(critical === 0 ? 1 : -1), p.m.t + Y(0), critical === 0 ? "+1" : "−1");
    } else {
        const degs = all.map(q => q.deg), dbs = all.map(q => q.db);
        const mid = (Math.min(...degs) + Math.max(...degs)) / 2;
        const near = critical + 360 * Math.round((mid - critical) / 360);  // the critical point nearest the curve
        let x0 = Math.min(...degs, near) - 10, x1 = Math.max(...degs, near) + 10;
        const xs = x1 - x0 > 720 ? 180 : x1 - x0 > 270 ? 90 : 45;
        x0 = Math.floor(x0 / xs) * xs;
        x1 = Math.ceil(x1 / xs) * xs;
        let y0 = Math.min(0, ...dbs), y1 = Math.max(0, ...dbs);
        const ys = niceStep(Math.max(10, y1 - y0), 6);
        y0 = Math.floor(y0 / ys) * ys;
        y1 = Math.max(Math.ceil(y1 / ys) * ys, ys);  // a step above 0 dB, so that the critical points stand clear
        if (y0 >= 0) y0 = -ys;
        const X = d => (d - x0) / (x1 - x0) * p.pw, Y = v => (y1 - v) / (y1 - y0) * p.ph;
        for (let d = x0; d <= x1 + 1e-9; d += xs) p.gridX(X(d), fmt(d, xs));
        for (let v = y0; v <= y1 + 1e-9; v += ys) p.gridY(Y(v), fmt(v, ys));
        at = q => [X(q.deg), Y(q.db)];
        p.clip();
        for (let d = critical + 360 * Math.ceil((x0 - critical) / 360); d <= x1; d += 360)
            criticalMark(c, p.m.l + X(d), p.m.t + Y(0), fmt(d, 1) + "°");
    }
    const swept = result.method === "impulse";
    series.forEach((pts, i) => {
        c.strokeStyle = c.fillStyle = cssVar(TRACES[i]);
        c.lineWidth = 1.5;
        c.setLineDash(i === 1 ? [5, 4] : []);
        c.beginPath();
        let open = false;
        for (const q of pts) {
            if (!q) { open = false; continue; }
            const [x, y] = at(q);
            if (open) c.lineTo(p.m.l + x, p.m.t + y); else c.moveTo(p.m.l + x, p.m.t + y);
            open = true;
        }
        c.stroke();
        c.setLineDash([]);
        if (!swept && i === 0)
            for (const q of pts) {
                if (!q) continue;
                const [x, y] = at(q);
                c.beginPath(); c.arc(p.m.l + x, p.m.t + y, 2.2, 0, 2 * Math.PI); c.fill();
            }
    });
    // the first and the last frequency of H1, so that the direction of the curve reads
    const ends = series[0].filter(Boolean);
    c.fillStyle = cssVar("--text2");
    c.font = FONT;
    c.textAlign = "left"; c.textBaseline = "top";
    for (const q of [ends[0], ends[ends.length - 1]]) {
        const [x, y] = at(q);
        c.fillText(hzText(q.f), p.m.l + x + 4, p.m.t + y + 3);
    }
    polarMap = {pts: series[0].map(q => (q ? at(q) : null))};
    const q = cursor !== null ? series[0][cursor] : null;
    if (q) {
        const [x, y] = at(q);
        c.strokeStyle = cssVar("--frame");
        c.lineWidth = 1.5;
        c.beginPath(); c.arc(p.m.l + x, p.m.t + y, 5, 0, 2 * Math.PI); c.stroke();
        const m = 10 ** (q.db / 20), a = q.deg * Math.PI / 180;
        const values = kind === "nyquist" ?
            `Re ${fnum(m * Math.cos(a), 3, 4, true)}, Im ${fnum(m * Math.sin(a), 3, 4, true)} ${unit}` :
            `${fnum(q.db, 4, 2, true)} dB, ${fnum(q.deg, 4, 1, true)}°`;
        putHtml(el("polar-cursor"), cursorHz(q.f, Engineering.spacingAt(result.rows[0], cursor)) + ", " + values);
    } else putText(el("polar-cursor"), "");
    put(el("polar-cursor"), "title", el("polar-cursor").textContent);
    p.unclip();
    if (kind === "nyquist") p.frame("Re, " + unit, "Im, " + unit);
    else p.frame("°", "dB");
    const info = nearest ? `Nearest to ${critical === 0 ? "+1" : "−1"}: ${nearest.d.toFixed(3)} at ` +
        `${hzText(nearest.f)}, sensitivity peak ${(-20 * Math.log10(nearest.d)).toFixed(2)} dB` : "";
    putText(el("polar-info"), info);
    put(el("polar-info"), "title", info);
}

'''

LISTENERS = r'''el("loop").addEventListener("change", displayResult);
el("polar-range").addEventListener("change", () => requestDraw("polar"));
el("compare").addEventListener("change", redraw);
el("store").addEventListener("click", storeResult);
el("store-clear").addEventListener("click", () => {
    stored = null;
    memory.set(STORED_KEY, null);
    showStored();
    redraw();
});
el("limits-load").addEventListener("click", () => el("limits-file").click());
el("limits-file").addEventListener("change", async () => {
    const file = el("limits-file").files && el("limits-file").files[0];
    if (!file) return;
    applyLimits(parseLimits(await file.text()), file.name);
    el("limits-file").value = "";  // the same file again is a change
});
el("limits-clear").addEventListener("click", () => {
    limits = null;
    limitsProblem = "";
    memory.set(LIMITS_KEY, null);
    showLimits();
    redraw();
});
// the pointer on the loop plot moves the frequency cursor to the nearest point of H1, for every plot
polarPlot.canvas.addEventListener("pointermove", event => {
    if (!polarMap) return;
    const x = event.offsetX - polarPlot.m.l, y = event.offsetY - polarPlot.m.t;
    let best = null, distance = Infinity;
    polarMap.pts.forEach((q, n) => {
        if (!q) return;
        const d = Math.hypot(q[0] - x, q[1] - y);
        if (d < distance) { distance = d; best = n; }
    });
    if (best === null || best === cursor) return;
    cursor = best;
    redraw();
});
polarPlot.canvas.addEventListener("pointerleave", () => { cursor = null; redraw(); });
showStored();
showLimits();
'''

HTML_EDITS = [
    ('<label class="fra-phase-mode small"><input id="fra-show-delay" type="checkbox" data-persist> Group delay</label>',
     POLAR_SELECT + '<label class="fra-phase-mode small"><input id="fra-show-delay" type="checkbox" data-persist> Group delay</label>'),
    ('        <div id="fra-coherence-panel" class="panel plot fra-coherence-panel" hidden>',
     POLAR_PANEL + '        <div id="fra-coherence-panel" class="panel plot fra-coherence-panel" hidden>'),
    ('H2 estimator</span></span>\n        </div>', 'H2 estimator</span></span>\n        </div>' + TOOLS_BAR),
]

JS_EDITS = [
    ('const impulsePlot = new Plot(el("impulse"), 20, () => requestDraw("impulse"), {boxedAxes: true});\n',
     'const impulsePlot = new Plot(el("impulse"), 20, () => requestDraw("impulse"), {boxedAxes: true});\n'
     'const polarPlot = new Plot(el("polar"), 18, () => requestDraw("polar"), {boxedAxes: true});  // Nyquist or Nichols\n'),
    ('const requestDraw = ScmDisplay.scheduler([...RESPONSE_PLOTS, "impulse", "room"], due => {\n    if (due.has("room")) drawRoomDecay();\n',
     'const requestDraw = ScmDisplay.scheduler([...RESPONSE_PLOTS, "impulse", "room", "polar"], due => {\n'
     '    if (due.has("room")) drawRoomDecay();\n    if (due.has("polar")) drawPolar();\n'),
    ('function redraw() { requestDraw(RESPONSE_PLOTS); }', 'function redraw() { requestDraw([...RESPONSE_PLOTS, "polar"]); }'),
    ('    put(el("delay-panel"), "hidden", !el("show-delay").checked || !data);\n',
     '    put(el("delay-panel"), "hidden", !el("show-delay").checked || !data);\n'
     '    put(el("polar-panel"), "hidden", el("loop").value === "off" || !data);\n'
     '    put(el("store"), "disabled", !data);\n'
     '    showLimits();  // the verdict of the result shown\n'),
    ('    requestDraw([...RESPONSE_PLOTS, "impulse"]);\n    showRoom();', '    requestDraw([...RESPONSE_PLOTS, "impulse", "polar"]);\n    showRoom();'),
    ('            return smooth > 0 ? smoothFractionalOctave(frequencies, values, smooth) : values;\n        });\n        if (delay) {',
     '            return smooth > 0 ? smoothFractionalOctave(frequencies, values, smooth) : values;\n        });\n'
     '        // the stored response (Section 51): drawn under the response, or the response relative to it in its place\n'
     '        const cmp = compared(item, frequencies, rows, anchor, scale.db, wrapped, smooth);\n'
     '        const relative = !!cmp && cmp.mode !== "overlay", ref = cmp && cmp.ref ? cmp.ref : null;\n'
     '        if (relative) traces = [cmp.trace];\n'
     '        if (phase) item.unit = relative ? "° re stored" : "°";\n'
     '        else if (item.id === "magnitude" && relative) item.unit = cmp.mode === "ratio" ? "× stored" : "dB re stored";\n'
     '        const limited = item.id === "magnitude" && !relative && !!limits;  // limit lines on the magnitude\n'
     '        if (delay) {'),
    ('        const values = traces.flat().concat(noise || []).filter(Number.isFinite);',
     '        const [spanLo, spanHi] = freqSpan(result, swept);\n'
     '        const limitValues = limited ? limits.f.flatMap((fr, k) => (fr >= spanLo && fr <= spanHi ?\n'
     '            [limits.upper[k], limits.lower[k]] : [])) : [];\n'
     '        const values = traces.flat().concat(noise || []).concat(ref || []).concat(limitValues).filter(Number.isFinite);'),
    ('        p.clip();\n        const c = p.ctx;\n        for (const [series, trace] of traces.entries()) {',
     '        p.clip();\n        const c = p.ctx;\n'
     '        if (ref) {  // the stored response, dotted under the response\n'
     '            c.strokeStyle = cssVar("--text2");\n            c.lineWidth = 1.5;\n            c.setLineDash([2, 3]);\n'
     '            c.beginPath();\n            let open = false, last = null;\n'
     '            for (const [n, value] of ref.entries()) {\n'
     '                if (!Number.isFinite(value)) { open = false; continue; }\n'
     '                const x = p.m.l + xpos(frequencies[n]), y = p.m.t + ypos(value);\n'
     '                if (open && !(wrapped && Math.abs(value - last) > 180)) c.lineTo(x, y); else c.moveTo(x, y);\n'
     '                open = true;\n                last = value;\n            }\n'
     '            c.stroke();\n            c.setLineDash([]);\n        }\n'
     '        if (limited) drawLimits(p, xpos, ypos, fMin, fMax);\n'
     '        for (const [series, trace] of traces.entries()) {'),
    ('        if (margins && (item.id === "magnitude" || phase))',
     '        if (margins && !relative && (item.id === "magnitude" || phase))'),
    ('            if (noise) val.push("noise " + fnum(Number.isFinite(noise[at]) ? noise[at] : null, 4, 2, true));',
     '            if (noise) val.push("noise " + fnum(Number.isFinite(noise[at]) ? noise[at] : null, 4, 2, true));\n'
     '            if (ref) val.push("stored " + fnum(Number.isFinite(ref[at]) ? ref[at] : null, 4, 2, true));'),
    ('function drawResponse(due) {', JS_BLOCK + 'function drawResponse(due) {'),
    ('el("smooth")?.addEventListener("change", redraw);\n', 'el("smooth")?.addEventListener("change", redraw);\n' + LISTENERS),
]


def apply(path, edits, marker):
    raw = path.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if marker in s:
        print(f"{path.name}: already edited")
        return
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: {n} places for {old[:70]!r}; nothing written")
        s = s.replace(old, new)
    path.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
    print(f"{path.name}: {len(edits)} edits")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    web = Path(sys.argv[1])
    apply(web / "fra.html", HTML_EDITS, 'id="fra-polar"')
    apply(web / "fra.js", JS_EDITS, "function drawPolar()")
    css = web / "style.css"
    raw = css.read_text(encoding="utf-8")
    if ".fra-tools {" in raw:
        print("style.css: already edited")
    else:
        add = CSS.replace("\n", "\r\n") if "\r\n" in raw else CSS
        css.write_text(raw + add, encoding="utf-8", newline="")
        print("style.css: rules added")


if __name__ == "__main__":
    main()
