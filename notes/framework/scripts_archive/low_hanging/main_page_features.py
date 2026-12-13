"""The main page's part of the low-hanging additions (framework_plan.md, Section 51), in index.html, app.js and style.css.

- The cross box offers the engine's correlation forms (plain and with the phase transform): the spectrum leaves the
  cross row out while one is chosen, the box draws the correlation against lag, and a line gives the delay and the
  peak's height from the readout's "correlation".
- Averaging gets "Leave out clipped FFT frames" (reject_overload) and a line with the count left out ("rejected").
- A Band power box: the band's power from the spectrum's bins, a line per channel, and the band shaded on the plot.
- The spectrogram's "Slices at the cursor": under the spectrogram, the row under the pointer (level against frequency)
  and the bin under it (level against time); a click holds the point.
- The measurement table's pulse rows (low and high level, rise and fall time, overshoot, pulse width, duty cycle).

Each edit replaces text that must occur exactly once; a second run finds its own text in place and changes nothing.
The files keep their line ends.

Usage: python main_page_features.py <frontend/web>
"""
import sys
from pathlib import Path

# ---- MathML for the information bubbles, in the style of the page's other bubbles ---------------------------------


def mi(s): return f"<mi>{s}</mi>"
def mn(s): return f"<mn>{s}</mn>"
def mo(s, plain=False): return f'<mo stretchy="false">{s}</mo>' if plain else f"<mo>{s}</mo>"
def row(*xs): return "<mrow>" + "".join(xs) + "</mrow>"
def sub(a, b): return f"<msub>{a}{b}</msub>"
def sup(a, b): return f"<msup>{a}{b}</msup>"
def subsup(a, b, c): return f"<msubsup>{a}{b}{c}</msubsup>"
def frac(a, b): return f"<mfrac>{row(a)}{row(b)}</mfrac>"
def sqrt(a): return f"<msqrt>{a}</msqrt>"
def space(w="1em"): return f'<mspace width="{w}" />'
def paren(*xs): return mo("(", True) + "".join(xs) + mo(")", True)
def absv(*xs): return mo("|", True) + "".join(xs) + mo("|", True)
def angle(*xs): return mo("&#x27E8;", True) + "".join(xs) + mo("&#x27E9;", True)
def summ(lo, hi=None): return f"<munderover><mo>&#x2211;</mo>{lo}{hi}</munderover>" if hi else f"<munder><mo>&#x2211;</mo>{lo}</munder>"
def inline(*xs): return '<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow>' + "".join(xs) + "</mrow></math>"
def block(*xs): return '<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow>' + "".join(xs) + "</mrow></math>"


TAU, RHO, PI, DELTA = mi("&#x3C4;"), mi("&#x3C1;"), mi("&#x3C0;"), mi("&#x3B4;")
MINUS = mo("&#x2212;")
Gbar = "<mover><mrow><mi>G</mi></mrow><mo stretchy=\"true\">&#x000AF;</mo></mover>"
Gk = sub(Gbar, row(mi("k")))
Pbar = lambda ch: sub("<mover><mrow><mi>P</mi></mrow><mo stretchy=\"true\">&#x000AF;</mo></mover>", mi(ch))
N = mi("N")
expo = sup(mi("e"), row(mi("i"), mn("2"), PI, mi("k"), TAU, mo("/"), N))
cw = sub(mi("c"), mi("w"))

corr_plain = block(RHO, paren(TAU), mo("="),
                   frac(row(frac(mn("1"), N), summ(row(mi("k"))), angle(subsup(mi("X"), row(mi("a"), mo(","), mi("k")), mo("*")),
                                                                       sub(mi("X"), row(mi("b"), mo(","), mi("k")))), expo),
                        row(cw, paren(TAU), sqrt(row(Pbar("a"), Pbar("b"))))), mo(","))
corr_parts = block(Pbar("a"), mo("="), frac(mn("1"), N), summ(row(mi("k"))),
                   angle(sup(absv(sub(mi("X"), row(mi("a"), mo(","), mi("k")))), mn("2"))), mo(","), space(),
                   cw, paren(TAU), mo("="), frac(row(summ(row(mi("n"))), sub(mi("w"), mi("n")),
                                                     sub(mi("w"), row(mi("n"), mo("+"), TAU))),
                                                 row(summ(row(mi("n"))), subsup(mi("w"), mi("n"), mn("2")))), mo(","))
corr_phat = block(sub(RHO, row(mi("PHAT"))), paren(TAU), mo("="),
                  frac(row(frac(mn("1"), N), summ(row(mi("k"))), frac(sub(mi("G"), mi("k")), absv(sub(mi("G"), mi("k")))), expo),
                       row(cw, paren(TAU))), mo(","), space(),
                  sub(mi("G"), mi("k")), mo("="), angle(subsup(mi("X"), row(mi("a"), mo(","), mi("k")), mo("*")),
                                                         sub(mi("X"), row(mi("b"), mo(","), mi("k")))), mo(","))
peak_fit = block(DELTA, mo("="), frac(row(sub(RHO, row(MINUS, mn("1"))), MINUS, sub(RHO, row(mo("+"), mn("1")))),
                                      row(mn("2"), paren(sub(RHO, row(MINUS, mn("1"))), MINUS, mn("2"), sub(RHO, mn("0")),
                                                         mo("+"), sub(RHO, row(mo("+"), mn("1")))))), mo(","))

CROSS_ADD = (
    " The two correlation forms put, in place of the cross-spectrum, the correlation of channel "
    + inline(mi("b")) + " against channel " + inline(mi("a")) + " at the lag " + inline(TAU) + " frames, from the same "
    "averaged products:" + corr_plain + "with the mean powers and the window's circular autocorrelation" + corr_parts
    + "for lags from " + inline(MINUS, N, mo("/"), mn("4")) + " to " + inline(N, mo("/"), mn("4")) + "; a positive lag "
    "means that channel " + inline(mi("b")) + " is later. Dividing by " + inline(cw, paren(TAU)) + " removes the "
    "window's pull of the peak towards lag 0. The plain form is a correlation coefficient: 1 for one signal delayed, "
    "the share of the power the two channels have in common otherwise (about 0.71 with equal noise of their own on "
    "each). The phase transform keeps only the phase of every bin:" + corr_phat + "so that every frequency counts "
    "alike and a broadband signal gives a sharp peak whatever its colour; bins below a millionth of a millionth of the "
    "largest are left out. Its height depends on the band the channels share. The delay is the largest value's lag, "
    "refined by a parabola through it and its two neighbours" + peak_fit + "added to that lag. The averaging is that "
    "of the spectrum, so the correlation's noise falls as its frames add up. A delay must stay well inside a quarter of "
    "the FFT length: at a lag " + inline(TAU) + " only " + inline(N, MINUS, absv(TAU)) + " samples of a frame overlap, "
    "and the division restores the height but not the noise of the overlap lost.")

LV, HV, AV = mi("L"), mi("H"), mi("A")
PULSE_ADD = (
    " The pulse rows follow IEEE 181. The low and high levels " + inline(LV) + " and " + inline(HV) + " are the most "
    "common values in the lower and the upper half of a histogram of the trace with 100 bins from its minimum to its "
    "maximum, each the centre of its bin; " + inline(AV, mo("="), HV, MINUS, LV) + ". The rise time runs from the "
    "first upward crossing of " + inline(LV, mo("+"), mn("0.1"), AV) + " to the next upward crossing of "
    + inline(LV, mo("+"), mn("0.9"), AV) + ", the fall time from the first downward crossing of "
    + inline(LV, mo("+"), mn("0.9"), AV) + " to the next downward crossing of " + inline(LV, mo("+"), mn("0.1"), AV)
    + ", each crossing interpolated between samples; the overshoot is "
    + inline(paren(sub(mi("x"), mi("max")), MINUS, HV), mo("/"), AV) + ". The pulse width runs from the first upward "
    "crossing of " + inline(LV, mo("+"), mn("0.5"), AV) + " to the next downward one, and the duty cycle is the width "
    "times the frequency above, shown only up to 100 % (above, the two do not belong to one pulse train). The trace "
    "counts as a pulse train only when at least half of its samples lie within " + inline(mn("0.1"), AV) + " of "
    "one of the two levels (a square wave or a train of pulses, not a sine or noise); otherwise every pulse row "
    "shows \"-\". The edges are those of the trace "
    "shown: at least a few samples per edge are needed, so a rise time near one sample period is the trace's "
    "resolution, not the signal's.")

BAND_HELP = (
    "Each bin's level " + inline(sub(mi("L"), mi("k"))) + " is the power of a sine at that bin, a full-scale sine "
    "reading 0 dBFS. The window spreads a sine's power, and that of noise, over the bins so that their sum is the power "
    "times the window's equivalent noise bandwidth " + inline(mi("ENBW")) + " in bins (the spectrum's bubble). The "
    "band's power is so" + block(sub(mi("L"), mi("band")), mo("="), mn("10"), sub(mi("log"), mn("10")),
                                 paren(frac(mn("1"), mi("ENBW")), summ(row(sub(mi("f"), mn("1")), mo("&#x2264;"),
                                       mi("k"), mi("&#x394;"), mi("f"), mo("&#x2264;"), sub(mi("f"), mn("2")))),
                                       sup(mn("10"), row(sub(mi("L"), mi("k")), mo("/"), mn("10"))))) +
    "over the bins whose centres lie in the band, in dBFS plus the channel's offset of the Units list; the rms beside "
    "it is " + inline(sup(mn("10"), row(sub(mi("L"), mi("band")), mo("/"), mn("20"))), mo("/"), sqrt(mn("2"))) + " full "
    "scale, or that times the channel's volts or pascals per full scale. A tone within a few bins of an edge is counted "
    "only in part; the spectrum removes each frame's mean, so the bin at 0 Hz holds little. The cross row is not "
    "counted. The band follows the spectrum's averaging and FFT length.")

CORR_OPTIONS = (
    '\n                        <option value="correlation" title="The correlation coefficient of the two channels '
    'against lag, from the averaged cross-spectrum; its peak gives the delay of the second channel against the '
    'first">Correlation (delay)</option>'
    '\n                        <option value="correlation_phat" title="The correlation from the cross-spectrum\'s '
    'phase alone, every frequency weighted alike: a sharp peak for a broadband signal of any colour">Correlation, '
    'phase transform</option>')

CORR_BOX = '''
                <div data-crossform="corr" hidden>
                    <div class="form">
                        <label for="corr-span">Lag range</label>
                        <select id="corr-span" data-persist>
                            <option value="0" selected>Whole range</option>
                            <option value="0.01">&#xB1;10 ms</option>
                            <option value="0.001">&#xB1;1 ms</option>
                            <option value="0.0001">&#xB1;0.1 ms</option>
                        </select>
                    </div>
                    <canvas id="corr-plot" class="side-plot"></canvas>
                    <p id="corr-info" class="small value msg-line-2"></p>
                </div>'''

REJECT = '''
                    <label for="avg-reject">Skip clipped frames<button type="button" class="info" id="avg-reject-help-i" data-info="avg-reject-help" aria-label="Information">&#xE946;</button><span id="avg-reject-help" class="info-pop" popover="manual">An FFT frame in which any sample of the input's channels reaches 0.999 of full scale or more is not added to the average, and the count of the frames left out shows below. A frame that clipped carries the clipping's harmonics over the whole spectrum, so one such frame in a long average can raise the floor for good. The frames keep their places on the hop grid, so the frames that are added are the same as without it. The count starts again with the average.</span></label>
                    <input id="avg-reject" type="checkbox">'''

BAND_BOX = '''            <details id="band-box">
                <summary><span id="band-sum">Band power: off</span><button type="button" class="info" id="band-help-i" data-info="band-help" aria-label="Information">&#xE946;</button><span id="band-help" class="info-pop info-math" popover="manual">''' + BAND_HELP + '''</span></summary>
                <div class="form">
                    <label for="band-on">Measure the band</label>
                    <input id="band-on" type="checkbox" data-persist>
                    <label for="band-lo" data-band="on">From (Hz)</label>
                    <input id="band-lo" data-band="on" type="number" min="0" step="any" value="20" data-persist>
                    <label for="band-hi" data-band="on">To (Hz)</label>
                    <input id="band-hi" data-band="on" type="number" min="0" step="any" value="20000" data-persist>
                </div>
                <div id="band-info" class="small value" data-band="on"></div>
            </details>
'''

SLICES_BOX = '''
            <div id="sg-slices-box" hidden>
                <p id="sg-slice-info" class="small value"></p>
                <div class="slices"><canvas id="sg-slice-row"></canvas><canvas id="sg-slice-bin"></canvas></div>
            </div>'''

SLICES_FIELD = '''
                <label for="sg-slices">Slices at the cursor<button type="button" class="info" id="sg-slices-help-i" data-info="sg-slices-help" aria-label="Information">&#xE946;</button><span id="sg-slices-help" class="info-pop" popover="manual">Under the spectrogram, two plots: on the left the row under the pointer, its level against frequency on the spectrogram's frequency axis; on the right the bin under the pointer, its level against time, the newest row at the right. Both use the colour scale's top and bottom as their range. A click on the spectrogram holds the point, marked with a cross, so that the slices stay while the pointer moves; another click lets them follow the pointer again. A held point keeps its place on the plot, so with the rows moving on it shows the row that many seconds old; Hold plots stops them.</span></label>
                <input id="sg-slices" type="checkbox" data-persist>'''

CSS = '''
/* The cross box's correlation against lag and the spectrogram's slices (framework_plan.md, Section 51): plots of a
   fixed height, outside the panels' flexible canvas. */
canvas.side-plot { flex: none; height: 150px; }
/* the slices take as much of the panel's height as the spectrogram, so that neither is squeezed out */
#sg-slices-box { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; }
#sg-slices-box[hidden] { display: none; }
#sg-slices-box .slices { flex: 1 1 0; min-height: 0; display: flex; gap: 8px; }
#sg-slices-box .slices canvas { flex: 1; min-width: 0; height: 100%; }
'''

# ---- the script's new code ------------------------------------------------------------------------------------------

JS_BLOCK = r'''
// ---- correlation, band power and spectrogram slices (framework_plan.md, Section 51) ---------------------------------
//
// The cross box's correlation forms: the engine puts the pair's correlation against lag in the cross row, from lag
// -N/4 to N/4 frames (the row's points, N/2 + 1), which the spectrum leaves out and the box draws; the readout's
// "correlation" gives the peak's lag, refined to a fraction of a frame by the gateway (interfaces.md, Section 9.1).
const CORR_FORMS = ["correlation", "correlation_phat"];
const CROSS_TEXT = {real: "real part", magnitude: "magnitude", correlation: "correlation",
                    correlation_phat: "correlation, phase transform"};
const corrShown = () => CORR_FORMS.includes(state && state.spectrum ? state.spectrum.cross : $("cross").value);

// The smallest of 1, 2 and 5 times a power of ten at or above v.
function niceAbove(v) {
    const p = Math.pow(10, Math.floor(Math.log10(v))), f = v / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
}

// The path of n values: value i at xOf(i) (pixels from the plot area's left) and vOf(i), mapped by Y. Where several
// values fall in one pixel column, the column's lowest and highest value as a vertical stroke; otherwise joined.
function valuePath(P, n, xOf, vOf, Y) {
    const c = P.ctx;
    c.beginPath();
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
        if (k !== col) { if (col !== null) put(); col = k; lo = hi = v; }
        else { if (v < lo) lo = v; if (v > hi) hi = v; }
    }
    if (col !== null) put();
}

function drawCorrelation() {
    const P = corrPlot, c = P.ctx;
    if (!P.visible) return;  // the box folded, or a form that is not a correlation
    P.begin();
    const f = specFrame, rate = inputRate();
    const row = f && (f.flags & FLAG_CROSS) && corrShown() ? f.channels - 1 : -1;
    const n = row >= 0 ? f.points : 0, half = (n - 1) / 2;
    const whole = n > 1 && rate > 0 ? half / rate : 0.01;
    const want = parseFloat($("corr-span").value) || 0;
    const span = want > 0 ? Math.min(want, whole) : whole;
    const tAx = Engineering.time(span);
    const d = row >= 0 ? f.data.subarray(row * n, (row + 1) * n) : null;
    const i0 = d ? Math.max(0, Math.floor(half - span * rate)) : 0;
    const i1 = d ? Math.min(n - 1, Math.ceil(half + span * rate)) : -1;
    // The plain form is a coefficient within -1 and 1; the phase transform's height depends on the band the channels
    // share, so its scale follows the largest magnitude shown.
    let ymax = 1;
    if (d && state && state.spectrum && state.spectrum.cross === "correlation_phat") {
        let big = 0;
        for (let i = i0; i <= i1; i++) big = Math.max(big, Math.abs(d[i]));
        ymax = big > 0 ? niceAbove(big) : 1;
    }
    const X = t => (t + span) / (2 * span) * P.pw, Y = v => (ymax - v) / (2 * ymax) * P.ph;
    const xs = niceStep(2 * span, 4);
    for (let t = Math.ceil(-span / xs - 1e-9) * xs; t <= span * (1 + 1e-9); t += xs)
        P.gridX(X(t), fmt(t / tAx.scale, xs / tAx.scale));
    for (let k = -2; k <= 2; k++) P.gridY(Y(k * ymax / 2), fmt(k * ymax / 2, ymax / 2));
    P.clip();
    if (d) {
        c.strokeStyle = cssVar("--cross");
        c.lineWidth = 1;
        valuePath(P, i1 - i0 + 1, i => X((i0 + i - half) / rate), i => d[i0 + i], Y);
        c.stroke();
        const k = lastReadout && lastReadout.correlation;
        if (k && Number.isFinite(k.delay_s) && Math.abs(k.delay_s) <= span) {  // the peak the readout gives
            const x = Math.round(P.m.l + X(k.delay_s)) + 0.5;
            c.strokeStyle = cssVar("--marker");
            c.setLineDash([3, 3]);
            c.beginPath(); c.moveTo(x, P.m.t); c.lineTo(x, P.m.t + P.ph); c.stroke();
            c.setLineDash([]);
        }
    }
    P.unclip();
    if (!d) P.message(f ? "no correlation yet" : noDataText());
    if (staleSince) P.stale(staleText());
    P.frame(tAx.unit, "");
}

// The readout's delay line: channel b's delay against channel a, positive when b is later, in ms and in frames, and
// the peak's height; numbers in boxes of fixed width (interfaces.md, Section 9).
function showCorrelation(m) {
    let t = "";
    if (corrShown()) {
        const k = m.correlation;
        if (!k) t = "Waiting for the first correlation";
        else if (!Number.isFinite(k.delay_s)) t = "No peak: the correlation has no positive value";
        else t = `Ch ${k.b + 1} against Ch ${k.a + 1}: ${fnum(k.delay_s * 1e3, 3, 4, true)} ms, ` +
                 `${fnum(k.lag_frames, 5, 2, true)} frames; peak ${fnum(k.peak, 1, 3, true)}`;
    }
    showIn($("corr-info"), t);
    requestDraw("corr");
}

// Band power: the power of the bins whose centres lie in the band, over the window's ENBW in bins (the box's bubble),
// for every channel's row of the newest spectrum (not the cross row). Levels in dBFS, null for a band without power.
function bandPowers(f, lo, hi) {
    const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1, enbw = spectrumEnbw();
    const k0 = Math.max(0, Math.ceil((lo - f.x0) / f.dx - 1e-9));
    const k1 = Math.min(f.points - 1, Math.floor((hi - f.x0) / f.dx + 1e-9));
    const out = [];
    for (let ch = 0; ch < f.channels; ch++) {
        if (ch === crossRow) continue;
        let s = 0;
        for (let k = k0; k <= k1; k++) {
            const v = f.data[ch * f.points + k];
            if (v > -299) s += Math.pow(10, v / 10);
        }
        out.push({ch, db: s > 0 && enbw > 0 ? 10 * Math.log10(s / enbw) : null});
    }
    return out;
}

const bandEdges = () => [num("band-lo", 20), num("band-hi", 20000)];

function bandFields() {
    const on = $("band-on").checked, [lo, hi] = bandEdges();
    showFields("band", on ? "on" : "");
    $("band-sum").textContent = on ? `Band power: ${Engineering.frequency(lo)} to ${Engineering.frequency(hi)}` :
        "Band power: off";
    $("band-sum").title = $("band-sum").textContent;  // one line, cut with an ellipsis (MAIN-5)
    showBandPower();
    requestDraw("spectrum");
}

// A line per channel: the level in the units chosen and the rms, in boxes of fixed width.
function showBandPower() {
    const box = $("band-info");
    if (!$("band-on").checked) { showIn(box, ""); return; }
    const [lo, hi] = bandEdges(), f = specFrame;
    if (!(hi > lo)) { showIn(box, "<div>The upper edge must lie above the lower one.</div>"); return; }
    if (!f) { showIn(box, "<div>No spectrum yet</div>"); return; }
    showIn(box, bandPowers(f, lo, hi).map(r => {
        if (r.db === null) return `<div>Ch ${r.ch + 1} -</div>`;
        const rms = CalUnits.withPrefix(Math.pow(10, r.db / 20) / Math.SQRT2 * linFactor(r.ch), linUnit(r.ch));
        return `<div>Ch ${r.ch + 1} ${fnum(r.db + lvlOffset(r.ch), 4, 2, true)} ${lvlUnit(r.ch)}, ` +
               `${fnum(rms.value, 3, sigDecimals(rms.value), false)} ${rms.unit} rms</div>`;
    }).join(""));
}

// The band on the spectrum: shaded, with its edges dashed.
function drawBand(P, ax, X) {
    if (!$("band-on").checked) return;
    const [lo, hi] = bandEdges();
    if (!(hi > lo) || hi < ax.fmin || lo > ax.fmax) return;
    const c = P.ctx, x0 = P.m.l + X(Math.max(lo, ax.fmin)), x1 = P.m.l + X(Math.min(hi, ax.fmax));
    c.save();
    c.globalAlpha = 0.12;
    c.fillStyle = cssVar("--marker");
    c.fillRect(x0, P.m.t, x1 - x0, P.ph);
    c.globalAlpha = 1;
    c.strokeStyle = cssVar("--marker");
    c.setLineDash([3, 3]);
    c.beginPath();
    for (const x of [x0, x1]) { const xr = Math.round(x) + 0.5; c.moveTo(xr, P.m.t); c.lineTo(xr, P.m.t + P.ph); }
    c.stroke();
    c.restore();
}

// Spectrogram slices at the cursor: the point under the pointer, or the one a click holds (sgPin), as a frequency and
// an age (seconds before the newest row), so that a held point keeps its place on the plot.
let sgPin = null;
function sgPointAt(x, y) {
    if (!sgMap) return null;
    const P = sgramPlot, {waterfall, ax, span} = sgMap;
    const u = waterfall ? (x - P.m.l) / P.pw : 1 - (y - P.m.t) / P.ph;
    const age = (waterfall ? (y - P.m.t) / P.ph : 1 - (x - P.m.l) / P.pw) * span;
    return {fr: ax.at(Math.max(0, Math.min(1, u))), age: Math.max(0, Math.min(span, age))};
}
function sgPoint() {
    if (sgPin) return sgPin;
    return hover && hover.plot === "spectrogram" ? sgPointAt(hover.x, hover.y) : null;
}

function sliceFields() {
    const on = $("sg-slices").checked;
    $("sg-slices-box").hidden = !on;
    if (!on) sgPin = null;
    requestDraw("spectrogram");
}

// The held point's cross on the spectrogram.
function sgPinMark(P) {
    if (!sgPin || !sgMap) return;
    const {waterfall, ax, span} = sgMap, c = P.ctx;
    const x = P.m.l + (waterfall ? ax.frac(sgPin.fr) * P.pw : (1 - sgPin.age / span) * P.pw);
    const y = P.m.t + (waterfall ? sgPin.age / span * P.ph : (1 - ax.frac(sgPin.fr)) * P.ph);
    c.strokeStyle = cssVar("--marker");
    c.lineWidth = 2;
    c.beginPath();
    c.moveTo(x - 6, y); c.lineTo(x + 6, y); c.moveTo(x, y - 6); c.lineTo(x, y + 6);
    c.stroke();
    c.lineWidth = 1;
}

function drawSlices() {
    if (!$("sg-slices").checked || !sgMap) return;
    const pt = sgPoint(), s = sgScale(), {ax, span} = sgMap;
    const k = pt && sg.count > 0 ? Math.floor(pt.age / sg.rowInterval) : -1;
    const haveRow = k >= 0 && k < sg.count;
    const bin = pt && sg.bins > 0 ? Math.max(0, Math.min(sg.bins - 1, Math.round(pt.fr / sg.dx))) : -1;
    const yGrid = (P, Y) => {
        const dy = (s.top - s.bottom) > 100 ? 40 : 20;
        for (let db = s.top; db >= s.bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    };
    const colour = cssVar(TRACES[sg.channel % TRACES.length]);
    const hint = sg.count === 0 ? noDataText() : "point at the spectrogram";
    {  // the row: level against frequency
        const P = sliceRowPlot, c = P.ctx;
        if (P.visible) {
            P.begin();
            const Y = db => (s.top - db) / (s.top - s.bottom) * P.ph, X = fr => ax.frac(fr) * P.pw;
            frequencyGrid(P, ax);
            yGrid(P, Y);
            P.clip();
            if (haveRow) {
                const slot = (sg.head - 1 - k + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                spectrumPath(P, ax, X, db => Y(db + s.off), {x0: 0, dx: sg.dx, points: sg.bins},
                             sg.rows.subarray(slot * sg.bins, (slot + 1) * sg.bins), true);
                c.stroke();
            }
            P.unclip();
            if (!haveRow) P.message(hint);
            P.frame(ax.unit, s.unit);
        }
    }
    {  // the bin: level against time, the newest row at the right
        const P = sliceBinPlot, c = P.ctx;
        if (P.visible) {
            P.begin();
            const tAx = Engineering.time(span), tst = niceStep(span, 4);
            const Y = db => (s.top - db) / (s.top - s.bottom) * P.ph, X = t => (t + span) / span * P.pw;
            for (let t = 0; t <= span + 1e-9; t += tst) P.gridX(X(-t), fmt(-t / tAx.scale, tst / tAx.scale));
            yGrid(P, Y);
            P.clip();
            if (bin >= 0 && sg.count > 0) {
                const first = (sg.head - sg.count + sg.cap) % sg.cap;
                c.strokeStyle = colour;
                c.lineWidth = 1;
                valuePath(P, sg.count, j => X(-(sg.count - 1 - j) * sg.rowInterval),
                          j => sg.rows[((first + j) % sg.cap) * sg.bins + bin] + s.off, Y);
                c.stroke();
            }
            P.unclip();
            if (!(bin >= 0 && sg.count > 0)) P.message(hint);
            P.frame(tAx.unit, s.unit);
        }
    }
    const info = pt && sg.count > 0 ?
        `Row ${fnum(-pt.age, 3, 2, true)} s, bin ${cursorHz(bin * sg.dx, sg.dx)}` +
        (sgPin ? "; held (a click releases it)" : "; a click holds it") : "";
    showIn($("sg-slice-info"), info);
}

'''

LISTENERS = r'''$("avg-reject").addEventListener("change", () => { averagingInputs(); sendSpectrum(); });
$("corr-span").addEventListener("change", () => requestDraw("corr"));
["band-on", "band-lo", "band-hi"].forEach(id => $(id).addEventListener("change", bandFields));
$("sg-slices").addEventListener("change", sliceFields);
sgramPlot.canvas.addEventListener("click", e => {  // a click holds the slices' point, another releases it
    if (!$("sg-slices").checked) return;
    const r = sgramPlot.canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const P = sgramPlot, inPlot = x >= P.m.l && x <= P.m.l + P.pw && y >= P.m.t && y <= P.m.t + P.ph;
    sgPin = sgPin || !inPlot ? null : sgPointAt(x, y);
    requestDraw("spectrogram");
});

'''

# ---- the edits --------------------------------------------------------------------------------------------------------

HTML_EDITS = [
    ('<option value="magnitude" title="The magnitude of the averaged cross-spectrum, never negative, but with the '
     'residue of the uncorrelated noise as a bias">Magnitude</option>',
     '<option value="magnitude" title="The magnitude of the averaged cross-spectrum, never negative, but with the '
     'residue of the uncorrelated noise as a bias">Magnitude</option>' + CORR_OPTIONS),
    ('<p id="cross-info" class="small value msg-line-2" data-crosson="on"></p>',
     '<p id="cross-info" class="small value msg-line-2" data-crosson="on" data-crossform="spec"></p>' + CORR_BOX),
    ('<input id="avg-seconds" data-avglen="seconds" type="number" min="0.001" step="any" value="1">',
     '<input id="avg-seconds" data-avglen="seconds" type="number" min="0.001" step="any" value="1">' + REJECT),
    ('<p id="avg-state" class="small value" hidden></p>',
     '<p id="avg-state" class="small value" hidden></p>\n'
     '                <p id="avg-rejected" class="small value" data-reject="on" hidden></p>'),
    ('            <div id="peaks" class="value"></div>\n', BAND_BOX + '            <div id="peaks" class="value"></div>\n'),
    ('            <canvas id="spectrogram"></canvas>', '            <canvas id="spectrogram"></canvas>' + SLICES_BOX),
    ('                    <option value="-80">-80 dBFS</option>\n                </select>\n            </div>\n            </details>',
     '                    <option value="-80">-80 dBFS</option>\n                </select>' + SLICES_FIELD +
     '\n            </div>\n            </details>'),
    ("crossings; with fewer than two it is the spectrum's fundamental.</span>",
     "crossings; with fewer than two it is the spectrum's fundamental." + PULSE_ADD + "</span>"),
    ("Noise the channels share, from a common source or ground, stays.</span>",
     "Noise the channels share, from a common source or ground, stays." + CROSS_ADD + "</span>"),
]

JS_EDITS = [
    ('const sgramPlot = new Plot($("spectrogram"), 70, onResize);\n',
     'const sgramPlot = new Plot($("spectrogram"), 70, onResize);\n'
     '// the cross box\'s correlation and the spectrogram\'s slices (Section 51), drawn with their own data\n'
     'const corrPlot = new Plot($("corr-plot"), 10, () => requestDraw("corr"));\n'
     'const sliceRowPlot = new Plot($("sg-slice-row"), 10, () => requestDraw("spectrogram"));\n'
     'const sliceBinPlot = new Plot($("sg-slice-bin"), 10, () => requestDraw("spectrogram"));\n'
     'corrPlot.m.l = sliceRowPlot.m.l = sliceBinPlot.m.l = 48;\n'),
    ('    P.clip();\n    if (specFrame) {\n        const f = specFrame;\n        const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1;  // the cross-spectrum comes last\n',
     '    P.clip();\n    drawBand(P, ax, X);\n    if (specFrame) {\n        const f = specFrame;\n        const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1;  // the cross-spectrum comes last\n'
     '        const corrRow = crossRow >= 0 && corrShown() ? crossRow : -1;  // a correlation: the cross box draws it\n'),
    ('                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);\n                c.strokeStyle = cssVar(ch === crossRow ? "--cross"',
     '                if (ch === corrRow) continue;\n                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);\n                c.strokeStyle = cssVar(ch === crossRow ? "--cross"'),
    ('        for (let ch = 0; ch < f.channels; ch++) {\n            const cross = ch === crossRow, co = cross ? crossOffset() : null;',
     '        for (let ch = 0; ch < f.channels; ch++) {\n            if (ch === crossRow && corrShown()) continue;  // a correlation, not levels\n'
     '            const cross = ch === crossRow, co = cross ? crossOffset() : null;'),
    ('const ALL_PLOTS = ["scope", "spectrum", "spectrogram"];\nconst drawMarked = ScmDisplay.scheduler(ALL_PLOTS, d => {\n'
     '    if (d.has("scope")) drawScope();\n    if (d.has("spectrum")) drawSpectrum();\n    if (d.has("spectrogram")) drawSpectrogram();\n});',
     'const ALL_PLOTS = ["scope", "spectrum", "spectrogram", "corr"];\nconst drawMarked = ScmDisplay.scheduler(ALL_PLOTS, d => {\n'
     '    if (d.has("scope")) drawScope();\n    if (d.has("spectrum")) drawSpectrum();\n    if (d.has("spectrogram")) drawSpectrogram();\n'
     '    if (d.has("spectrum") || d.has("corr")) drawCorrelation();  // the cross box\'s correlation, from the spectrum\n});'),
    ('triggered: $("spec-triggered").checked},',
     'triggered: $("spec-triggered").checked, reject_overload: $("avg-reject").checked},'),
    ('    showFields("avglen", lengthBy);\n',
     '    showFields("avglen", lengthBy);\n    showFields("reject", $("avg-reject").checked ? "on" : "");\n'),
    ('    const form = $("cross").value, on = form !== "off";\n    showFields("crosson", on ? "on" : "");\n',
     '    const form = $("cross").value, on = form !== "off", corr = CORR_FORMS.includes(form);\n'
     '    showFields("crosson", on ? "on" : "");\n'
     '    showFields("crossform", corr ? "corr" : on ? "spec" : "");  // after crosson: the noise line for a spectrum only\n'),
    ('`Cross-spectrum: ${form === "real" ? "real part" : "magnitude"}, channels ${a} and ${b}${extra || ""}` :',
     '`Cross-spectrum: ${CROSS_TEXT[form] || form}, channels ${a} and ${b}${extra || ""}` :'),
    ('    $("cross-sum").title = $("cross-sum").textContent;  // one line, cut with an ellipsis (MAIN-5)\n}',
     '    $("cross-sum").title = $("cross-sum").textContent;  // one line, cut with an ellipsis (MAIN-5)\n'
     '    requestDraw("corr");\n}'),
    ('        $("cross").value = m.spectrum.cross;\n',
     '        $("cross").value = m.spectrum.cross;\n        $("avg-reject").checked = !!m.spectrum.reject_overload;\n'),
    ('    $("spec-triggered").checked = !!m.spectrum.triggered;\n    updateSpecInfo();\n',
     '    $("spec-triggered").checked = !!m.spectrum.triggered;\n'
     '    if ($("avg-reject").checked !== !!m.spectrum.reject_overload) {  // another page changed it\n'
     '        $("avg-reject").checked = !!m.spectrum.reject_overload;\n        averagingInputs();\n    }\n'
     '    updateSpecInfo();\n'),
    ('    showIn($("avg-state"), as);\n',
     '    showIn($("avg-state"), as);\n'
     '    showIn($("avg-rejected"), `Clipped FFT frames left out: ${fnum(m.rejected || 0, 6, 0, false)}`);\n'),
    ('    if (sp.cross !== "off" && nSeg > 0) {',
     '    if (sp.cross !== "off" && !CORR_FORMS.includes(sp.cross) && nSeg > 0) {'),
    ('    showMeasurements(m);\n}\n\nfunction cell(v, digits) {',
     '    showCorrelation(m);\n    showMeasurements(m);\n}\n\nfunction cell(v, digits) {'),
    ('else if (f.kind === KIND_SPECTRUM) { specFrame = f; requestDraw("spectrum"); }',
     'else if (f.kind === KIND_SPECTRUM) { specFrame = f; showBandPower(); requestDraw("spectrum"); }'),
    ('    const w = ms.waveform;\n    const sp = ms.spectrum;\n',
     '    // Times with the SI prefix of the row\'s largest value (µs, ms), kept as rowPrefixes keeps a unit\'s prefix.\n'
     '    const trow = (name, list, k) => {\n'
     '        const vals = Array.from({length: n}, (_, c) => list[c] && list[c][k] != null ? list[c][k] : null);\n'
     '        const mags = vals.filter(Number.isFinite).map(Math.abs), key = "time|" + name, last = rowScales.get(key);\n'
     '        const [scale, pre] = Engineering.prefixFor(mags.length ? Math.max(...mags) : (last || 0), last);\n'
     '        if (mags.length) rowScales.set(key, scale);\n'
     '        return row(name, list, (x, c) => ({v: vals[c] === null ? null : vals[c] / scale, dec: 3, unit: pre + "s"}));\n'
     '    };\n'
     '    const w = ms.waveform;\n    const sp = ms.spectrum;\n'),
    ('row("Frequency", w, num("Hz", 2, key("freq_hz"))) : "");',
     'row("Frequency", w, num("Hz", 2, key("freq_hz"))) +\n'
     '        vrow("Low level", w, "low", 4) + vrow("High level", w, "high", 4) + trow("Rise time", w, "rise_s") +\n'
     '        trow("Fall time", w, "fall_s") + row("Overshoot", w, num("%", 2, key("overshoot_pct"))) +\n'
     '        trow("Pulse width", w, "width_s") + row("Duty cycle", w, num("%", 2, key("duty_pct"))) : "");'),
    ('    drawColourBar(P);\n    if (sg.cap) {',
     '    sgPinMark(P);\n    drawColourBar(P);\n    drawSlices();\n    if (sg.cap) {'),
    ('for (const [name, P] of [["scope", scopePlot], ["spectrum", specPlot], ["spectrogram", sgramPlot]]) {',
     JS_BLOCK.lstrip("\n") + LISTENERS +
     'for (const [name, P] of [["scope", scopePlot], ["spectrum", specPlot], ["spectrogram", sgramPlot]]) {'),
    ('averagingInputs();\ncrossFields();\nrtaFields();\n',
     'averagingInputs();\ncrossFields();\nrtaFields();\nbandFields();\nsliceFields();\n'),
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
    apply(web / "index.html", HTML_EDITS, 'id="corr-plot"')
    apply(web / "app.js", JS_EDITS, "function drawCorrelation()")
    css = web / "style.css"
    raw = css.read_text(encoding="utf-8")
    if "canvas.side-plot" in raw:
        print("style.css: already edited")
    else:
        crlf = "\r\n" in raw
        add = CSS.replace("\n", "\r\n") if crlf else CSS
        css.write_text(raw + add, encoding="utf-8", newline="")
        print("style.css: rules added")


if __name__ == "__main__":
    main()
