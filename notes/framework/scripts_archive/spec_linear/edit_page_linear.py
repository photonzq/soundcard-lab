"""Main page and 3D window: the linear level axis (plan Section 96, as built in 96.12).
index.html: the Spectrum panel's Level axis (dB | Linear) under Units with its information, Top of the scale as a
list of 1-2-5 steps with Auto while linear (ytop-lin; Top and Bottom in dB hidden), the heading's linear Top control
with Auto; the same for the spectrogram (sg-laxis, sg-top-lin, the heading's sg-ylin); the cross form "Real part,
signed".
app.js: linearOf, linPrefix, linSteps, fillLinTop, linAutoTop; the spectrum drawn on the linear axis (specLinAxis,
Yof, the grid, the signed cross row from frames flagged FLAG_CROSS_LINEAR, octave bands, Auto from the data); the
cursor readouts, the largest tones, the measurements (levels as rms amplitudes, ratios below 0 dB in per cent,
signal-to-noise ratios as plain ratios in scientific notation); the spectrogram's colours, colour bar, cursor and
slices; Save CSV's ?axis=linear; spectrum_view's level_axis and sg_level_axis; the 3D window's context laxis.
waterfall.js: the linear axis's reference 1/sqrt(2) FS for dBFS and "rms" per bin, as the main page; the Level axis
taken from the main page when the window opens.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
web = root / "frontend" / "web"


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{path.name}: expected once: {old[:90]!r} (found {s.count(old)})")
        s = s.replace(old, new)
    path.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", path.name)


INFO_SPEC = (
    'Linear draws each level <i>L</i> as its rms amplitude <i>A</i> = <i>A</i><sub>ref</sub>&#x2009;10<sup><i>L</i>/20</sup>: '
    '<i>A</i><sub>ref</sub> is 1/&#x221A;2 FS for dBFS (a full-scale sine reads 0.7071 FS rms), 1 V for dBV, 0.7746 V for '
    'dBu and 20 &#xB5;Pa for dB SPL, per &#x221A;Hz in the density view. A level 6 dB under Top stands at half the height, '
    'and levels more than about 50 dB under Top lie on the baseline. Top of the scale then lists steps of 1, 2 and 5 and '
    'Auto, which follows the largest value shown; the baseline is zero, or minus Top while the signed real part of the '
    'cross-spectrum is drawn. The cursor readouts, the largest tones, the measurements\' levels and Save CSV follow; '
    'ratios below 0 dB (harmonics, J-test lines, crosstalk) read in per cent, 100&#x2009;&#xB7;&#x2009;10<sup><i>R</i>/20</sup>, '
    'and SINAD, SNR and dynamic range as plain ratios 10<sup><i>R</i>/20</sup>.')
INFO_SG = (
    'Linear colours each level by its rms amplitude, as the spectrum\'s Level axis: the colour index is '
    '255&#x2009;<i>A</i>/<i>A</i><sub>top</sub>, so that levels more than 54 dB under Top take the bottom colour. Top of '
    'the colour scale then lists steps of 1, 2 and 5 and Auto, which follows the largest value of the rows kept. The '
    'slices under the spectrogram follow, and the 3D window takes this axis when it opens.')

edit(web / "index.html", [
    # the spectrum's heading: dB Top and Bottom, and the linear Top
    ("""                <span class="scale small"><span>Top</span>
                    <button type="button" id="spec-top-dn\"""",
     """                <span class="scale small" data-laxis="db"><span>Top</span>
                    <button type="button" id="spec-top-dn\""""),
    ("""                <span class="scale small"><span>Bottom</span>
                    <button type="button" id="spec-bottom-dn\"""",
     """                <span class="scale small" data-laxis="db"><span>Bottom</span>
                    <button type="button" id="spec-bottom-dn\""""),
    ("""                    <button type="button" id="spec-bottom-up" title="Increase spectrum lower level limit" aria-label="Increase spectrum lower level limit">+</button>
                </span>""",
     """                    <button type="button" id="spec-bottom-up" title="Increase spectrum lower level limit" aria-label="Increase spectrum lower level limit">+</button>
                </span>
                <span class="scale small" data-laxis="lin" hidden><span>Top</span>
                    <button type="button" id="spec-ylin-dn" title="Smaller top of the linear scale: the next of 1, 2, 5 times a power of ten" aria-label="Smaller top of the linear scale">&minus;</button>
                    <span id="spec-ylin-val" class="fw" style="width: 7ch"></span>
                    <button type="button" id="spec-ylin-up" title="Larger top of the linear scale: the next of 1, 2, 5 times a power of ten" aria-label="Larger top of the linear scale">+</button>
                    <button type="button" id="spec-ylin-auto" title="The top follows the largest value shown (Auto)">Auto</button>
                </span>"""),
    # the spectrogram's heading
    ("""                <span class="scale small"><span>Top</span>
                    <button type="button" id="sg-top-dn\"""",
     """                <span class="scale small" data-sglaxis="db"><span>Top</span>
                    <button type="button" id="sg-top-dn\""""),
    ("""                <span class="scale small"><span>Bottom</span>
                    <button type="button" id="sg-bottom-dn\"""",
     """                <span class="scale small" data-sglaxis="db"><span>Bottom</span>
                    <button type="button" id="sg-bottom-dn\""""),
    ("""                    <button type="button" id="sg-bottom-up" title="Increase spectrogram lower level limit" aria-label="Increase spectrogram lower level limit">+</button>
                </span>""",
     """                    <button type="button" id="sg-bottom-up" title="Increase spectrogram lower level limit" aria-label="Increase spectrogram lower level limit">+</button>
                </span>
                <span class="scale small" data-sglaxis="lin" hidden><span>Top</span>
                    <button type="button" id="sg-ylin-dn" title="Smaller top of the linear colour scale: the next of 1, 2, 5 times a power of ten" aria-label="Smaller top of the linear colour scale">&minus;</button>
                    <span id="sg-ylin-val" class="fw" style="width: 7ch"></span>
                    <button type="button" id="sg-ylin-up" title="Larger top of the linear colour scale: the next of 1, 2, 5 times a power of ten" aria-label="Larger top of the linear colour scale">+</button>
                    <button type="button" id="sg-ylin-auto" title="The top follows the largest value of the rows kept (Auto)">Auto</button>
                </span>"""),
    # the Spectrum panel's lists
    ("""                <label for="ytop">Top of the scale</label>
                <select id="ytop" data-persist>""",
     """                <label for="ytop" data-laxis="db">Top of the scale</label>
                <select id="ytop" data-laxis="db" data-persist>"""),
    ("""                <label for="ybottom">Bottom of the scale</label>
                <select id="ybottom" data-persist>""",
     """                <label for="ybottom" data-laxis="db">Bottom of the scale</label>
                <select id="ybottom" data-laxis="db" data-persist>"""),
    ("""                    <option value="-60">-60 dBFS</option>
                </select>
                <label for="spec-units">""",
     """                    <option value="-60">-60 dBFS</option>
                </select>
                <label for="ytop-lin" data-laxis="lin" hidden>Top of the scale</label>
                <select id="ytop-lin" data-laxis="lin" hidden>
                    <option value="auto" selected>Auto</option>
                </select>
                <label for="spec-units">"""),
    ("""                <select id="spec-units" data-persist>
                    <option value="power" selected>dBFS per bin</option>
                    <option value="density">dBFS/√Hz</option>
                </select>""",
     """                <select id="spec-units" data-persist>
                    <option value="power" selected>dBFS per bin</option>
                    <option value="density">dBFS/√Hz</option>
                </select>
                <label for="spec-laxis">Level axis<button type="button" class="info" id="spec-laxis-help-i" data-info="spec-laxis-help" aria-label="Information">&#xE946;</button><span id="spec-laxis-help" class="info-pop" popover="manual">""" + INFO_SPEC + """</span></label>
                <select id="spec-laxis" data-persist>
                    <option value="db" selected>dB</option>
                    <option value="lin">Linear</option>
                </select>"""),
    # the cross form
    ("""                        <option value="magnitude" title=\"""",
     """                        <option value="real_signed" title="The real part of the averaged cross-spectrum with its sign, as the real part but keeping the negative values, which show on the linear Level axis below zero; in dB its negative values leave gaps, as Real part's">Real part, signed</option>
                        <option value="magnitude" title=\""""),
    # the Spectrogram panel's lists
    ("""                <label for="sg-top">Top of the colour scale</label>
                <select id="sg-top" data-persist>""",
     """                <label for="sg-top" data-sglaxis="db">Top of the colour scale</label>
                <select id="sg-top" data-sglaxis="db" data-persist>"""),
    ("""                <label for="sg-bottom">Bottom of the colour scale</label>
                <select id="sg-bottom" data-persist>""",
     """                <label for="sg-bottom" data-sglaxis="db">Bottom of the colour scale</label>
                <select id="sg-bottom" data-sglaxis="db" data-persist>"""),
    ("""                    <option value="-80">-80 dBFS</option>
                </select>
                <label for="sg-slices">""",
     """                    <option value="-80">-80 dBFS</option>
                </select>
                <label for="sg-top-lin" data-sglaxis="lin" hidden>Top of the colour scale</label>
                <select id="sg-top-lin" data-sglaxis="lin" hidden>
                    <option value="auto" selected>Auto</option>
                </select>
                <label for="sg-laxis">Level axis<button type="button" class="info" id="sg-laxis-help-i" data-info="sg-laxis-help" aria-label="Information">&#xE946;</button><span id="sg-laxis-help" class="info-pop" popover="manual">""" + INFO_SG + """</span></label>
                <select id="sg-laxis" data-persist>
                    <option value="db" selected>dB</option>
                    <option value="lin">Linear</option>
                </select>
                <label for="sg-slices">"""),
])

HELPERS = r'''

// ---- the linear level axis (framework_plan.md, Section 96) ----------------------------------------------------------
// On a linear axis a level L in the units shown is drawn as its rms amplitude A = A_ref 10^(L/20) (plan Eq. 364):
// A_ref is 1/sqrt 2 FS for dBFS (a full-scale sine, 0 dBFS, has an rms of 1/sqrt 2 FS), 1 V for dBV, sqrt 0.6 V for
// dBu and 20 uPa for dB SPL; a density keeps its "/√Hz", a level per bin reads "rms". The spectrum and the spectrogram
// each have a Level axis; the readouts, the largest tones, the measurements and Save CSV follow the spectrum's.
const LIN_REF = {"dBFS": ["FS", Math.SQRT1_2], "dBV": ["V", 1], "dBu": ["V", Math.sqrt(0.6)], "dB SPL": ["Pa", 20e-6]};
function linearOf(unit) {
    const i = unit.indexOf("/"), base = i < 0 ? unit : unit.slice(0, i), rest = i < 0 ? " rms" : unit.slice(i);
    const e = LIN_REF[base] || LIN_REF.dBFS;
    return {unit: e[0] + rest, ref: e[1]};
}
const ampOf = (level, ref) => ref * Math.pow(10, level / 20);
const specLinear = () => $("spec-laxis").value === "lin";
const sgLinear = () => $("sg-laxis").value === "lin";
const SUPERSCRIPTS = {"-": "\u207b", "0": "\u2070", "1": "\u00b9", "2": "\u00b2", "3": "\u00b3", "4": "\u2074",
                      "5": "\u2075", "6": "\u2076", "7": "\u2077", "8": "\u2078", "9": "\u2079"};
// The scale and unit for magnitudes about `mag` in a linear unit: the SI prefix for volts and pascals (CalUnits.prefix,
// mV, µV/√Hz), and for full scale below 0.01 a power of ten in steps of three ("×10⁻⁶ FS rms").
function linPrefix(mag, unit, last) {
    if (/^(V|Pa)(\/| |$)/.test(unit)) return CalUnits.prefix(mag, unit, last);
    if (!/^FS/.test(unit) || !(mag > 0) || !Number.isFinite(mag) || mag >= 0.01) return {scale: 1, unit};
    const e = 3 * Math.floor(Math.log10(mag) / 3 + 1e-9);
    return {scale: Math.pow(10, e), unit: "\u00d710" + String(e).replace(/./g, ch => SUPERSCRIPTS[ch]) + " " + unit};
}
// A linear value with its unit, three significant digits in its prefix's scale.
function linText(v, unit) {
    const p = linPrefix(Math.abs(v), unit);
    return `${+(v / p.scale).toPrecision(3)} ${p.unit}`;
}
// A linear value in a box of fixed width with its prefixed unit, for the cursor readouts and the largest tones.
function linCell(v, unit) {
    const p = linPrefix(Math.abs(v), unit), x = v / p.scale;
    return `${fnum(x, 3, x === 0 ? 2 : sigDecimals(x), true)} ${p.unit}`;
}
// The 1-2-5 steps of a linear Top, ascending: from the first step at or above the full-scale amplitude afs down to
// 10^-9 of it, 28 values (plan Section 96.5, C3).
function linSteps(afs) {
    const hi = niceCeil(afs > 0 ? afs * (1 - 1e-9) : Math.SQRT1_2);
    return steps125(hi * 1e-9 * (1 - 1e-9), hi * (1 + 1e-9));
}
// A linear Top list: Auto and the steps in the unit shown, from the largest; the step chosen stays while it is still
// a step, else Auto. The choice is kept in the browser as header.js keeps a list's.
function fillLinTop(id, afs, unit) {
    const sel = $(id);
    if (!sel || typeof Option !== "function" || !sel.replaceChildren) return;
    const steps = linSteps(afs).reverse(), key = steps.join() + "|" + unit;
    if (sel.dataset && sel.dataset.key === key) return;
    if (sel.dataset) sel.dataset.key = key;
    let want = sel.value;
    if (!want || want === "auto") try { want = localStorage.getItem("scm-ui:/:" + id) || "auto"; } catch (_) { /* none */ }
    sel.replaceChildren(new Option("Auto", "auto"), ...steps.map(v => new Option(linText(v, unit), String(v))));
    sel.value = steps.some(v => String(v) === want) ? want : "auto";
}
// Auto's top: the 1-2-5 step at or above the largest value, kept while the values still fit under it and fill at
// least a third of it, so that the axis does not change with every frame (as niceRange keeps a range).
function linAutoTop(max, prev) {
    if (!(max > 0) || !Number.isFinite(max)) return prev || null;
    if (prev && max <= prev * (1 + 1e-9) && max >= prev / 3) return prev;
    return niceCeil(max * (1 + 1e-6));
}
'''

edit(web / "app.js", [
    # helpers after densityTop
    ("""const densityTop = shift => shift ? 10 * Math.ceil(shift / 10 - 1e-9) + 0 : 0;  // + 0: no -0
""",
     """const densityTop = shift => shift ? 10 * Math.ceil(shift / 10 - 1e-9) + 0 : 0;  // + 0: no -0""" + HELPERS),
    ("const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;",
     "const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;\n"
     "const FLAG_CROSS_LINEAR = 4;  // a spectrum's cross row is the signed real part in linear values (Section 96)"),
    # the spectrum's linear axis
    ("""// The spectrum's density shift (densityShift): the window's ENBW in bins from the settings in force, the bin width""",
     """// The spectrum's linear axis (Section 96): the rows' linear units, each row's reference, the full-scale amplitude of
// Top's list, Top (the list's step, or Auto's from the data shown) and the baseline, zero or -Top while the signed
// cross row is drawn. specLinTop fills the list; specLinMax gives the largest amplitude drawn.
let specAutoTop = null;
function specLinTop(sc, f) {
    const cross = !!(f && (f.flags & FLAG_CROSS)), crossRow = cross ? f.channels - 1 : -1;
    const n = f ? f.channels : inputChannels();
    const unitOf = ch => perHz(ch === crossRow ?
        (crossOffset() === null ? "dBFS" : CalUnits.SYSTEMS[CalUnits.system()].level) : lvlUnit(ch));
    const refs = Array.from({length: Math.max(1, n)}, (_, ch) => linearOf(unitOf(ch)).ref);
    const rows = sc.rows.map(([name, u]) => [name, linearOf(u).unit]);
    const unit = commonUnit(rows) ?? (rows.length ? rows[0][1] : "FS rms");
    const afs = ampOf(sc.top, linearOf(sc.rows.length ? sc.rows[0][1] : "dBFS").ref);
    fillLinTop("ytop-lin", afs, unit);
    return {rows, refs, unit, afs, crossRow};
}
function specLinMax(f, ax, L, shift) {
    if (!f) return 0;
    let max = 0;
    const rta = $("rta-on").checked, b = parseInt($("rta-bands").value, 10) || 3;
    for (let ch = 0; ch < f.channels; ch++) {
        const cross = ch === L.crossRow;
        if (cross ? corrShown() || rta : !specShows(ch)) continue;
        const o = (cross ? (crossOffset() ?? 0) : lvlOffset(ch)) + shift, ref = L.refs[ch] ?? Math.SQRT1_2;
        const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
        if (rta && !cross) {
            for (let q of octaveBands(f, d, spectrumEnbw(), b, ax.fmin)) {
                if (q.fhi < ax.fmin || q.flo > ax.fmax) continue;
                const db = densityView() ? q.db - 10 * Math.log10(q.fhi - q.flo) : q.db;
                max = Math.max(max, ampOf(db + lvlOffset(ch), ref));
            }
            continue;
        }
        const lin = cross && f.crossLin;
        let top = -Infinity;
        for (let i = 0; i < f.points; i++) {
            const fr = f.x0 + i * f.dx;
            if (fr < ax.fmin) continue;
            if (fr > ax.fmax) break;
            const v = lin ? 10 * Math.log10(Math.abs(f.crossLin[i]) || 1e-300) : d[i];
            if (v > top) top = v;
        }
        if (top > -299) max = Math.max(max, ampOf(top + o, ref));
    }
    return max;
}
function specLinAxis(sc, f, ax) {
    const L = specLinTop(sc, f);
    L.signed = !!(f && f.crossLin) && !corrShown() && !$("rta-on").checked;
    const chosen = Number($("ytop-lin").value);
    if (chosen > 0) L.top = chosen;
    else {
        specAutoTop = linAutoTop(specLinMax(f, ax, L, sc.shift), specAutoTop);
        L.top = specAutoTop || niceCeil(L.afs);
    }
    L.bottom = L.signed ? -L.top : 0;
    return L;
}

// The spectrum's density shift (densityShift): the window's ENBW in bins from the settings in force, the bin width"""),
    ("""    const sc = specScale(), topHome = sc.top + Number($("ytop").value), bottomHome = sc.top + Number($("ybottom").value);""",
     """    const sc = specScale(), lin = specLinear() ? specLinAxis(sc, specFrame, axHome) : null;
    const topHome = lin ? lin.top : sc.top + Number($("ytop").value);
    const bottomHome = lin ? lin.bottom : sc.top + Number($("ybottom").value);"""),
    ("""    const yKey = sharedUnit(sc.rows);
    if (specXLog !== null && specXLog !== axHome.log) specZoom.reset("x");""",
     """    const yKey = (lin ? "linear " + (lin.signed ? "signed " : "") : "") + sharedUnit(lin ? lin.rows : sc.rows);
    if (specXLog !== null && specXLog !== axHome.log) specZoom.reset("x");"""),
    ("""    specMap = {ax, top, bottom, rows: sc.rows};
    const X = f => ax.frac(f) * P.pw;
    const Y = db => (top - db) / (top - bottom) * P.ph;
    if (view.xZoomed) zoomFrequencyGrid(P, view.x, axHome.log); else frequencyGrid(P, ax);
    if (view.yZoomed) {""",
     """    specMap = {ax, top, bottom, rows: lin ? lin.rows : sc.rows, lin};
    const X = f => ax.frac(f) * P.pw;
    const Y = db => (top - db) / (top - bottom) * P.ph;
    if (view.xZoomed) zoomFrequencyGrid(P, view.x, axHome.log); else frequencyGrid(P, ax);
    let yUnit = sharedUnit(sc.rows);
    if (lin) {  // the amplitudes' grid, a 1-2-5 step, labelled in the axis's prefix (Section 96)
        const t = linearTicks(bottom, top, 5), shared = commonUnit(lin.rows);
        const p = shared ? linPrefix(Math.max(Math.abs(top), Math.abs(bottom)), shared) : {scale: 1, unit: ""};
        for (const v of t.values) P.gridY(Y(v), fmt(v / p.scale, t.step / p.scale));
        yUnit = shared ? p.unit : sharedUnit(lin.rows);
    } else if (view.yZoomed) {"""),
    ("""        const Yof = (ch, shift = sc.shift) => {
            const o = (ch === crossRow ? (crossOffset() ?? 0) : lvlOffset(ch)) + shift;
            return o === 0 ? Y : db => Y(db + o);
        };""",
     """        const Yof = (ch, shift = sc.shift) => {
            const o = (ch === crossRow ? (crossOffset() ?? 0) : lvlOffset(ch)) + shift;
            if (lin) {  // the rms amplitude of the level (Eq. 364)
                const k = (lin.refs[ch] ?? Math.SQRT1_2) * Math.pow(10, o / 20);
                return db => Y(k * Math.pow(10, db / 20));
            }
            return o === 0 ? Y : db => Y(db + o);
        };"""),
    ("""                // Several bins in one pixel column: the column's lowest and highest value; the cross row's values
                // that are not positive (real part) leave a gap.
                spectrumPath(P, ax, X, Yof(ch), f, d, ch === crossRow);
                c.stroke();""",
     """                // Several bins in one pixel column: the column's lowest and highest value; the cross row's values
                // that are not positive (real part) leave a gap. On the linear axis the signed real part is drawn
                // with its sign, sgn(x) A_ref sqrt(|x|) 10^(o/20) (Section 96).
                if (lin && ch === crossRow && f.crossLin) {
                    const o = (crossOffset() ?? 0) + sc.shift, k = (lin.refs[ch] ?? Math.SQRT1_2) * Math.pow(10, o / 20);
                    const a = f.crossLin.map(x => Math.sign(x) * k * Math.sqrt(Math.abs(x)));
                    spectrumPath(P, ax, X, Y, f, a, false);
                } else spectrumPath(P, ax, X, Yof(ch), f, d, ch === crossRow);
                c.stroke();"""),
    ("""    if (staleSince) P.stale(staleText());
    P.frame(ax.unit, sharedUnit(sc.rows));
}""",
     """    if (staleSince) P.stale(staleText());
    P.frame(ax.unit, yUnit);
}"""),
    # the frame: the signed cross row kept linear and given in dB to everything else
    ("""                specFrame = f; showBandPower(); requestDraw("spectrum");""",
     """                if (f.flags & FLAG_CROSS_LINEAR) splitSignedCross(f);
                specFrame = f; showBandPower(); requestDraw("spectrum");"""),
    ("""function sgReset(bins, dx, rowInterval, channel) {""",
     """// A spectrum whose cross row is the signed real part (flag FLAG_CROSS_LINEAR, cross form 5): the linear values are
// kept as f.crossLin for the linear axis, and the row becomes 10 log10 of its positive part, -300 elsewhere, as the
// real part's (form 2), for the dB axis, the readouts and everything else that reads the levels.
function splitSignedCross(f) {
    const r = f.channels - 1, d = f.data.subarray(r * f.points, (r + 1) * f.points);
    f.crossLin = Float32Array.from(d);
    for (let i = 0; i < d.length; i++) d[i] = d[i] > 1e-30 ? 10 * Math.log10(d[i]) : -300;
}

function sgReset(bins, dx, rowInterval, channel) {"""),
    # the spectrogram's scale
    ("""    const shift = levelTop([chanOffset(ch)]) + densityTop(dens);
    return {ch, off: lvlOffset(ch) + dens, shift, unit: perHz(lvlUnit(ch)),
            top: parseFloat($("sg-top").value) + shift, bottom: parseFloat($("sg-bottom").value) + shift};
}""",
     """    const shift = levelTop([chanOffset(ch)]) + densityTop(dens);
    const s = {ch, off: lvlOffset(ch) + dens, shift, unit: perHz(lvlUnit(ch)),
               top: parseFloat($("sg-top").value) + shift, bottom: parseFloat($("sg-bottom").value) + shift};
    if (sgLinear()) {  // the linear colour scale (Section 96): zero to Top's amplitude, the list's step or Auto's
        const L = linearOf(s.unit);
        s.lin = true;
        s.ref = L.ref;
        s.linUnit = L.unit;
        fillLinTop("sg-top-lin", ampOf(shift, L.ref), L.unit);
        const chosen = Number($("sg-top-lin").value);
        s.auto = !(chosen > 0);
        s.aTop = s.auto ? sg.autoTop || niceCeil(ampOf(shift, L.ref)) : chosen;
    }
    return s;
}"""),
    ("""    sg.head = 0; sg.count = 0; sg.total = 0;
    binZoom.reset("x");""",
     """    sg.head = 0; sg.count = 0; sg.total = 0;
    sg.autoTop = null;
    binZoom.reset("x");"""),
    ("""    // the scale's ends in the rows' dBFS: a level v converts to v + off (sgScale)
    const top = sg.scale.top - sg.scale.off, bottom = sg.scale.bottom - sg.scale.off, k = 255 / (top - bottom);""",
     """    // the scale's ends in the rows' dBFS: a level v converts to v + off (sgScale); on the linear scale the colour
    // index is 255 A / A_top (plan Eq. 365), A the rms amplitude of v + off
    const top = sg.scale.top - sg.scale.off, bottom = sg.scale.bottom - sg.scale.off, k = 255 / (top - bottom);
    const kl = sg.scale.lin ? 255 * sg.scale.ref * Math.pow(10, sg.scale.off / 20) / sg.scale.aTop : 0;"""),
    ("""        const j = 4 * Math.max(0, Math.min(255, Math.round((v - bottom) * k)));""",
     """        const j = 4 * Math.max(0, Math.min(255, Math.round(kl ? kl * Math.pow(10, v / 20) : (v - bottom) * k)));"""),
    ("""    const s = sgScale();  // new units or a new calibration repaint too
    const key = [F, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value, $("sg-cmap").value,
                 $("sg-top").value,
                 $("sg-bottom").value, inputRate(), s.off, s.shift].join(",");""",
     """    const s = sgScale();  // new units or a new calibration repaint too
    if (s.lin && s.auto && sg.count > 0) {  // Auto's top from the rows kept (Section 96)
        let max = -Infinity;
        for (let j = 0; j < sg.count; j++) {
            const b0 = ((sg.head - sg.count + j + sg.cap) % sg.cap) * sg.bins;
            for (let i = 0; i < sg.bins; i++) if (sg.rows[b0 + i] > max) max = sg.rows[b0 + i];
        }
        if (max > -299) sg.autoTop = s.aTop = linAutoTop(ampOf(max + s.off, s.ref), sg.autoTop) || s.aTop;
    }
    const key = [F, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value, $("sg-cmap").value,
                 $("sg-top").value,
                 $("sg-bottom").value, inputRate(), s.off, s.shift, s.lin ? "lin" : "db", s.aTop].join(",");"""),
    ("""        sg.total++;
    }
    if (!painted) sg.key = "";""",
     """        sg.total++;
    }
    if (!painted) sg.key = "";
    else if (sg.scale && sg.scale.lin && sg.scale.auto) {  // a row above Auto's top paints every row again
        let max = -Infinity;
        for (let i = 0; i < data.length; i++) if (data[i] > max) max = data[i];
        if (max > -299 && ampOf(max + sg.scale.off, sg.scale.ref) > sg.scale.aTop * (1 + 1e-9)) sg.key = "";
    }"""),
    # the colour bar's labels
    ("""    const s = sgScale(), top = s.top, bottom = s.bottom;  // in the units chosen
    const st = (top - bottom) > 100 ? 40 : 20;
    c.fillStyle = cssVar("--text2");
    c.textAlign = "left"; c.textBaseline = "middle";
    for (let db = top; db >= bottom - 1e-9; db -= st) c.fillText(fmt(db, st), x + w + 4, y0 + (top - db) / (top - bottom) * h);
    c.textBaseline = "top";
    c.fillText(s.unit, x, y0 + h + 6);""",
     """    const s = sg.scale && sg.key ? sg.scale : sgScale(), top = s.top, bottom = s.bottom;  // in the units chosen
    const st = (top - bottom) > 100 ? 40 : 20;
    c.fillStyle = cssVar("--text2");
    c.textAlign = "left"; c.textBaseline = "middle";
    if (s.lin) {  // zero to Top's amplitude (Section 96)
        const t = linearTicks(0, s.aTop, 4), p = linPrefix(s.aTop, s.linUnit);
        for (const v of t.values) c.fillText(fmt(v / p.scale, t.step / p.scale), x + w + 4, y0 + (s.aTop - v) / s.aTop * h);
        c.textBaseline = "top";
        c.fillText(p.unit, x, y0 + h + 6);
        return;
    }
    for (let db = top; db >= bottom - 1e-9; db -= st) c.fillText(fmt(db, st), x + w + 4, y0 + (top - db) / (top - bottom) * h);
    c.textBaseline = "top";
    c.fillText(s.unit, x, y0 + h + 6);"""),
    # the 3D window's context
    ("""    return {rate: inputRate(), off: s.off, shift: s.shift, unit: s.unit,
            fLo: lo || 0, fHi: hi || 0, fftWindow: opt && opt.text ? opt.text : win.value,
            held: !!(state && state.running === false)};""",
     """    return {rate: inputRate(), off: s.off, shift: s.shift, unit: s.unit,
            fLo: lo || 0, fHi: hi || 0, fftWindow: opt && opt.text ? opt.text : win.value,
            held: !!(state && state.running === false), laxis: sgLinear() ? "lin" : "db"};"""),
    # the measurements: J-test lines in per cent on the linear axis
    ("""            if (!ln) return {v: null, dec: 2, unit: "dBc"};
            return {v: ln.dbc, dec: 2, unit: "dBc",""",
     """            if (!ln) return {v: null, dec: 2, unit: specLinear() ? "%" : "dBc"};
            const tip = `${+ln.freq_hz.toPrecision(7)} Hz: measured ${db(ln.dbc)}, expected ${db(ln.expected_dbc)}, ` +
                `floor ${db(ln.floor_dbc)}; ${ln.above ? "above the floor" : "within the floor"}`;
            if (specLinear()) return Object.assign(pctCell(ln.dbc), {title: tip});  // Section 96.11
            return {v: ln.dbc, dec: 2, unit: "dBc","""),
    ("""// The measurements of the readout as two tables, one column per input channel. The tables keep their rows as the""",
     """// On the spectrum's linear Level axis (plan Section 96.11) a ratio R in dB below 0 dB reads in per cent,
// 100 10^(R/20) (Eq. 366), in scientific notation below 1e-4 %; a ratio of the signal to the noise reads as the plain
// ratio 10^(R/20) in scientific notation (Eq. 367).
function pctCell(r) {
    if (r === null || r === undefined || !Number.isFinite(r)) return {v: null, dec: 2, unit: "%"};
    const v = 100 * Math.pow(10, r / 20);
    if (v < 1e-4) return {text: sciText(v, 2), title: `${+v.toPrecision(6)} % (${+r.toFixed(2)} dB)`, unit: "%"};
    return {v, dec: Math.min(6, Math.max(0, 2 - Math.floor(Math.log10(v) + 1e-9))), unit: "%",
            title: `${+v.toPrecision(6)} % (${+r.toFixed(2)} dB)`};
}
function ratioCell(r) {
    if (r === null || r === undefined || !Number.isFinite(r)) return {v: null, dec: 1, unit: ""};
    const q = Math.pow(10, r / 20);
    return {text: sciText(q, 2), title: `${+q.toPrecision(6)} (${+r.toFixed(2)} dB)`, unit: ""};
}

// The measurements of the readout as two tables, one column per input channel. The tables keep their rows as the"""),
    ("""    const lrow = (name, list, k, dec) =>
        row(name, list, num(lvlUnit, dec, (x, c) => x[k] == null ? null : x[k] + lvlOffset(c)));""",
     """    const lrow = (name, list, k, dec) =>
        row(name, list, num(lvlUnit, dec, (x, c) => x[k] == null ? null : x[k] + lvlOffset(c)));
    // On the spectrum's linear Level axis (Section 96): a level as its rms amplitude A_ref 10^(L/20), the channels of
    // one unit in one prefix; a ratio below 0 dB in per cent, a signal-to-noise ratio as a plain ratio (Section 96.11).
    const lin = specLinear();
    const arow = (name, list, get, unitOf) => {
        const base = Array.from({length: n}, (_, c) => linearOf(unitOf(c)).unit);
        const vals = base.map((_, c) => {
            const L = shownCol(c) && list[c] ? get(list[c], c) : null;
            return L === null || L === undefined ? null : ampOf(L, linearOf(unitOf(c)).ref);
        });
        const pre = rowPrefixes(name + "|lin", base, vals);
        return row(name, list, (x, c) => {
            const v = vals[c] === null ? null : vals[c] / pre[c].scale;
            // a value in full scale, which takes no prefix, below 0.001 in scientific notation
            if (v !== null && v !== 0 && Math.abs(v) < 1e-3)
                return {text: sciText(v, 2), title: `${+v.toPrecision(6)} ${pre[c].unit}`, unit: pre[c].unit};
            return {v, dec: v === null || v === 0 ? 3 : sigDecimals(v), unit: pre[c].unit};
        });
    };
    const srow = (name, list, k, dec) => lin ?
        arow(name, list, (x, c) => x[k] == null ? null : x[k] + lvlOffset(c), lvlUnit) : lrow(name, list, k, dec);
    const dbRatio = (name, list, get) => row(name, list, lin ? (x, c) => ratioCell(x ? get(x, c) : null) :
        num("dB", 1, get));
    const pctRatio = (name, list, unit, get) => row(name, list, lin ? (x, c) => pctCell(x ? get(x, c) : null) :
        num(unit, 1, get));"""),
    ("""    for (let k = 2; k <= nh; k++) harmonicRows += row(`Harmonic ${k}`, sp, num("dBc", 1, h(k)));""",
     """    for (let k = 2; k <= nh; k++) harmonicRows += pctRatio(`Harmonic ${k}`, sp, "dBc", h(k));"""),
    ("""        row("Fundamental", sp, num("Hz", 3, key("f1_hz"))) + lrow("Level", sp, "level_dbfs", 2) +""",
     """        row("Fundamental", sp, num("Hz", 3, key("f1_hz"))) + srow("Level", sp, "level_dbfs", 2) +"""),
    ("""        row("SINAD", sp, num("dB", 1, key("sinad_db"))) + row("SNR", sp, num("dB", 1, key("snr_db"))) +""",
     """        dbRatio("SINAD", sp, key("sinad_db")) + dbRatio("SNR", sp, key("snr_db")) +"""),
    ("""        lrow("Noise in band", sp, "noise_dbfs", 1) +
        row("Noise density", sp, num(densUnit, 1, (x, c) => x.noise_density_db == null ? null :
            x.noise_density_db + densOffset(c))) +
        (CalUnits.system() !== "fs" ? densLinRow() : "") +
        lrow("Noise, A-weighted", sp, "noise_a_dbfs", 1) +
        row("SNR, A-weighted", sp, num("dB", 1, key("snr_a_db"))) +
        (keptGroups.has("dynamic") ?
            row("Dynamic range, tone at -60 dBFS", sp, num("dB", 1, key("dynamic_range_db"))) +
            row("Dynamic range, A-weighted", sp, num("dB", 1, key("dynamic_range_a_db"))) : "") +""",
     """        srow("Noise in band", sp, "noise_dbfs", 1) +
        (lin ? arow("Noise density", sp, (x, c) => x.noise_density_db == null ? null :
            x.noise_density_db + densOffset(c), densUnit) :
            row("Noise density", sp, num(densUnit, 1, (x, c) => x.noise_density_db == null ? null :
                x.noise_density_db + densOffset(c))) +
            (CalUnits.system() !== "fs" ? densLinRow() : "")) +
        srow("Noise, A-weighted", sp, "noise_a_dbfs", 1) +
        dbRatio("SNR, A-weighted", sp, key("snr_a_db")) +
        (keptGroups.has("dynamic") ?
            dbRatio("Dynamic range, tone at -60 dBFS", sp, key("dynamic_range_db")) +
            dbRatio("Dynamic range, A-weighted", sp, key("dynamic_range_a_db")) : "") +"""),
    ("""            row("Crosstalk", sp, num("dB", 1, x => x.crosstalk ? x.crosstalk.db : null)) : "") +""",
     """            pctRatio("Crosstalk", sp, "dB", x => x.crosstalk ? x.crosstalk.db : null) : "") +"""),
    # the largest tones
    ("""        `tone ${fnum(stale ? null : p.freq_hz, 5, dec, false)} Hz, ` +
        `${fnum(stale || p.level_dbfs == null ? null : p.level_dbfs + lvlOffset(p.channel) + specShift(specFrame), 3, 2,
                true)} ` +
        `${perHz(lvlUnit(p.channel))}</p>`).join(""));""",
     """        `tone ${fnum(stale ? null : p.freq_hz, 5, dec, false)} Hz, ` + peakLevel(p, stale) + "</p>").join(""));
}
// A tone's level in the units chosen, or on the linear Level axis its rms amplitude (Section 96).
function peakLevel(p, stale) {
    const L = stale || p.level_dbfs == null ? null : p.level_dbfs + lvlOffset(p.channel) + specShift(specFrame);
    const u = perHz(lvlUnit(p.channel));
    if (!specLinear()) return `${fnum(L, 3, 2, true)} ${u}`;
    const lu = linearOf(u);
    return L === null ? `${fnum(null, 3, 2, true)} ${lu.unit}` : linCell(ampOf(L, lu.ref), lu.unit);"""),
    # the cursor readouts
    ("""    const fr = ax.at((hover.x - P.m.l) / P.pw), db = top - (hover.y - P.m.t) / P.ph * (top - bottom);
    const axisUnit = commonUnit(rows);
    const parts = [cursorHz(fr, specFrame?.dx), fnum(db, 3, 1, true) + (axisUnit ? " " + axisUnit : "")];""",
     """    const fr = ax.at((hover.x - P.m.l) / P.pw), db = top - (hover.y - P.m.t) / P.ph * (top - bottom);
    const axisUnit = commonUnit(rows), lin = specMap.lin;
    const parts = [cursorHz(fr, specFrame?.dx), lin ? (axisUnit ? linCell(db, axisUnit) : fnum(db, 3, 3, true)) :
        fnum(db, 3, 1, true) + (axisUnit ? " " + axisUnit : "")];"""),
    ("""            parts.push(`${cross ? "Cross" : "Ch " + (ch + 1)} ${fnum(f.data[ch * f.points + i] + o, 3, 1, true)} ${u}`);""",
     """            if (lin) {  // the rms amplitude, the signed cross row with its sign (Section 96)
                const L = linearOf(u), k = L.ref * Math.pow(10, o / 20);
                const a = cross && f.crossLin ? Math.sign(f.crossLin[i]) * k * Math.sqrt(Math.abs(f.crossLin[i])) :
                    ampOf(f.data[ch * f.points + i] + o, L.ref);
                parts.push(`${cross ? "Cross" : "Ch " + (ch + 1)} ${linCell(a, L.unit)}`);
                continue;
            }
            parts.push(`${cross ? "Cross" : "Ch " + (ch + 1)} ${fnum(f.data[ch * f.points + i] + o, 3, 1, true)} ${u}`);"""),
    ("""        const s = sgScale();  // the channel's level in the units chosen
        parts.push(fnum(sg.rows[slot * sg.bins + bin] + s.off, 3, 1, true) + " " + s.unit);""",
     """        const s = sgScale();  // the channel's level in the units chosen, or its rms amplitude (Section 96)
        const v = sg.rows[slot * sg.bins + bin] + s.off;
        parts.push(s.lin ? linCell(ampOf(v, s.ref), s.linUnit) : fnum(v, 3, 1, true) + " " + s.unit);"""),
    # the slices
    ("""    const yGrid = (P, Y) => {
        const dy = (s.top - s.bottom) > 100 ? 40 : 20;
        for (let db = s.top; db >= s.bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    };""",
     """    // on the linear scale (Section 96) the slices show the rms amplitude from zero to Top's: lv converts a level
    const lv = s.lin ? db => ampOf(db, s.ref) : db => db;
    const [yLo, yHi] = s.lin ? [0, s.aTop] : [s.bottom, s.top];
    const sp = s.lin ? linPrefix(s.aTop, s.linUnit) : {scale: 1, unit: s.unit};
    const yGrid = (P, Y) => {
        if (s.lin) {
            const t = linearTicks(0, s.aTop, 4);
            for (const v of t.values) P.gridY(Y(v), fmt(v / sp.scale, t.step / sp.scale));
            return;
        }
        const dy = (s.top - s.bottom) > 100 ? 40 : 20;
        for (let db = s.top; db >= s.bottom; db -= dy) P.gridY(Y(db), fmt(db, dy));
    };"""),
    ("""    const zoomedLevels = (P, Y, lo, hi) => {
        const t = linearTicks(lo, hi, 5);
        for (const v of t.values) P.gridY(Y(v), fmt(v, t.step));
    };
    // another level unit drops both slices' y views, another kind of frequency axis the row slice's x view
    if (sliceUnit !== null && sliceUnit !== s.unit) { rowZoom.reset("y"); binZoom.reset("y"); }
    sliceUnit = s.unit;""",
     """    const zoomedLevels = (P, Y, lo, hi) => {
        const t = linearTicks(lo, hi, 5);
        for (const v of t.values) P.gridY(Y(v), fmt(v / sp.scale, t.step / sp.scale));
    };
    // another level unit drops both slices' y views, another kind of frequency axis the row slice's x view
    const sKey = s.lin ? "linear " + s.linUnit : s.unit;
    if (sliceUnit !== null && sliceUnit !== sKey) { rowZoom.reset("y"); binZoom.reset("y"); }
    sliceUnit = sKey;"""),
    ("""            const view = rowZoom.view({x: [ax.fmin, ax.fmax], xlog: ax.log, y: [s.bottom, s.top]});""",
     """            const view = rowZoom.view({x: [ax.fmin, ax.fmax], xlog: ax.log, y: [yLo, yHi]});"""),
    ("""                spectrumPath(P, vax, X, db => Y(db + s.off), {x0: 0, dx: sg.dx, points: sg.bins},""",
     """                spectrumPath(P, vax, X, db => Y(lv(db + s.off)), {x0: 0, dx: sg.dx, points: sg.bins},"""),
    ("""            if (!haveRow) P.message(hint);
            P.frame(ax.unit, s.unit);""",
     """            if (!haveRow) P.message(hint);
            P.frame(ax.unit, sp.unit);"""),
    ("""            const view = binZoom.view({x: [newest - span, newest], y: [s.bottom, s.top]});""",
     """            const view = binZoom.view({x: [newest - span, newest], y: [yLo, yHi]});"""),
    ("""                          j => sg.rows[((first + j) % sg.cap) * sg.bins + bin] + s.off, Y);""",
     """                          j => lv(sg.rows[((first + j) % sg.cap) * sg.bins + bin] + s.off), Y);"""),
    ("""            if (!(bin >= 0 && sg.count > 0)) P.message(hint);
            P.frame(tAx.unit, s.unit);""",
     """            if (!(bin >= 0 && sg.count > 0)) P.message(hint);
            P.frame(tAx.unit, sp.unit);"""),
    # Save CSV
    ("""    const dens = densityView(), a = $("spec-csv");
    const href = "/api/trace/spectrum.csv" + (dens ? "?units=density" : "");
    if (specCsvHref !== href) a.href = specCsvHref = href;
    a.title = `The spectrum shown, in ${dens ? "dBFS/√Hz" : "dBFS"}, with the settings`;""",
     """    const dens = densityView(), lin = specLinear(), a = $("spec-csv");
    const query = [dens ? "units=density" : "", lin ? "axis=linear" : ""].filter(Boolean).join("&");
    const href = "/api/trace/spectrum.csv" + (query ? "?" + query : "");
    if (specCsvHref !== href) a.href = specCsvHref = href;
    a.title = `The spectrum shown, in ${lin ? (dens ? "FS rms/√Hz" : "FS rms") : dens ? "dBFS/√Hz" : "dBFS"}, with the settings`;"""),
    ("""$("spec-units").addEventListener("change", () => { specCsvLink(); unitsChanged(); });""",
     """$("spec-units").addEventListener("change", () => { specCsvLink(); unitsChanged(); });
// The Level axes (Section 96): the fields of each, the views and readouts again, and the linear Top lists and controls.
function laxisFields() {
    showFields("laxis", specLinear() ? "lin" : "db");
    showFields("sglaxis", sgLinear() ? "lin" : "db");
}
$("spec-laxis").addEventListener("change", () => {
    laxisFields(); specAutoTop = null; specZoom.reset("y"); specCsvLink(); unitsChanged();
});
$("sg-laxis").addEventListener("change", () => {
    laxisFields(); sg.autoTop = null; sg.key = ""; rowZoom.reset("y"); binZoom.reset("y"); unitLabels(); requestDraw();
});
for (const id of ["ytop-lin", "sg-top-lin"]) $(id).addEventListener("change", () => {
    try { localStorage.setItem("scm-ui:/:" + id, $(id).value); } catch (_) { /* not kept */ }
    if (id === "ytop-lin") { specAutoTop = null; specZoom.reset("y"); } else { sg.autoTop = null; sg.key = ""; }
    refreshSpectralScales();
    requestDraw();
});
laxisFields();"""),
    # the heading's linear Top controls
    ("""spectralScale("sg-bottom", "sg-bottom");
""",
     """spectralScale("sg-bottom", "sg-bottom");
// The linear Top in the headings (Section 96): the list's steps, Auto, and while Auto holds the top it drew.
function linScale(id, field, auto) {
    spectralScales.push(scaleControl(id, {
        values: () => listValues($(field)),
        get: () => $(field).value === "auto" ? "auto" : Number($(field).value),
        set: v => setField($(field), v === "auto" ? "auto" : String(v)),
        text: v => String(v),
        auto,
    }));
}
linScale("spec-ylin", "ytop-lin", () => specAutoTop);
linScale("sg-ylin", "sg-top-lin", () => sg.autoTop);
"""),
    # the views kept by the gateway
    ("""const VIEW_IDS = ["spec-units", "rta-on", "rta-bands", "band-on", "band-lo", "band-hi"];""",
     """const VIEW_IDS = ["spec-units", "rta-on", "rta-bands", "band-on", "band-lo", "band-hi", "spec-laxis", "sg-laxis"];"""),
    ("""            band_power: {on: $("band-on").checked, lo_hz: n("band-lo"), hi_hz: n("band-hi")}};""",
     """            band_power: {on: $("band-on").checked, lo_hz: n("band-lo"), hi_hz: n("band-hi")},
            level_axis: specLinear() ? "linear" : "db", sg_level_axis: sgLinear() ? "linear" : "db"};"""),
    ("""    follow("spec-units", v.units);
    if (v.octave_bands)""",
     """    follow("spec-units", v.units);
    if (v.level_axis === "linear" || v.level_axis === "db") follow("spec-laxis", v.level_axis === "linear" ? "lin" : "db");
    if (v.sg_level_axis === "linear" || v.sg_level_axis === "db")
        follow("sg-laxis", v.sg_level_axis === "linear" ? "lin" : "db");
    if (v.octave_bands)"""),
    ("""    rtaFields();
    bandFields();
    specCsvLink();
    unitsChanged();""",
     """    rtaFields();
    bandFields();
    laxisFields();
    specCsvLink();
    unitsChanged();"""),
    # the lists' texts with the units
    ("""    for (const id of ["sg-top", "sg-bottom"]) relabel(id, v => `${v + sgs.shift} ${sgs.unit}`);
    refreshSpectralScales();""",
     """    for (const id of ["sg-top", "sg-bottom"]) relabel(id, v => `${v + sgs.shift} ${sgs.unit}`);
    specLinTop(sp, specFrame);  // the linear Top lists in the units shown (Section 96); sgScale filled its own
    refreshSpectralScales();"""),
])

edit(web / "waterfall.js", [
    ("""// unit's reference as units.js (CalUnits) defines the levels: 1 FS for dBFS (0 dBFS is a full-scale sine, of peak
// 1 FS), 1 V for dBV and sqrt(0.6) V = 0.7746 V for dBu (both rms), 20 µPa for dB SPL (rms); a density keeps its
// "/√Hz" (app.js, perHz).
const LINEAR = {"dBFS": ["FS", 1], "dBV": ["V", 1], "dBu": ["V", Math.sqrt(0.6)], "dB SPL": ["Pa", 20e-6]};
function linearOf(unit) {
    const i = unit.indexOf("/"), base = i < 0 ? unit : unit.slice(0, i), rest = i < 0 ? "" : unit.slice(i);""",
     """// unit's reference, an rms value as on the main page (app.js, linearOf; framework_plan.md, Section 96): 1/sqrt 2 FS
// for dBFS (0 dBFS is a full-scale sine, of rms 1/sqrt 2 FS), 1 V for dBV and sqrt(0.6) V = 0.7746 V for dBu, 20 µPa
// for dB SPL; a density keeps its "/√Hz" (app.js, perHz), a level per bin reads "rms".
const LINEAR = {"dBFS": ["FS", Math.SQRT1_2], "dBV": ["V", 1], "dBu": ["V", Math.sqrt(0.6)], "dB SPL": ["Pa", 20e-6]};
function linearOf(unit) {
    const i = unit.indexOf("/"), base = i < 0 ? unit : unit.slice(0, i), rest = i < 0 ? " rms" : unit.slice(i);"""),
    ("""const CONTEXT_KEYS = ["rate", "off", "shift", "unit", "fLo", "fHi", "fftWindow", "held"];
function takeContext(m) {
    const next = {};
    for (const k of CONTEXT_KEYS) next[k] = m[k];
    if (!(next.rate > 0)) return;""",
     """const CONTEXT_KEYS = ["rate", "off", "shift", "unit", "fLo", "fHi", "fftWindow", "held"];
function takeContext(m) {
    const next = {};
    for (const k of CONTEXT_KEYS) next[k] = m[k];
    if (!(next.rate > 0)) return;
    // the window opens with the main page's spectrogram Level axis (framework_plan.md, Section 96.11, G2); changed
    // here it stays the window's until the window opens again
    if (!context && (m.laxis === "lin" || m.laxis === "db") && $("wf-laxis").value !== m.laxis) setField($("wf-laxis"), m.laxis);"""),
])
