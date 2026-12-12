"""The main page's measurements tables in a fixed layout (interfaces.md, Section 9.4):
replaces the table code of frontend/web/app.js (from `function cell(` to the end of `showMeasurements`), wraps the two
tables of index.html in one scrolling box, and adds their rules to style.css. Line endings are kept.
Run from the repository's root:  python edit_measure_table.py
"""
from pathlib import Path

NEW_JS = r'''function cell(v, digits) {
    return v === null || v === undefined ? "-" : fixedText(Number(v), digits);
}

// ---- The measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------
// The two tables share one set of column widths that never depend on the values: a column of row labels, MT_LABEL
// characters of the monospaced font wide, its long labels wrapped, and one column per channel holding the value in
// MT_NUM characters, right-aligned, then a unit slot as wide as the longest unit the settings can give (mtUnitSlot).
// The widths change only with the channel count, the unit system and the calibration. A value is shown with its
// row's decimals, fewer while it needs more than MT_NUM characters, then in scientific notation (mtFit); its full
// value is the cell's tooltip. More channels than the panel holds scroll sideways, the labels staying in place.
const MT_LABEL = 24, MT_NUM = 10;
function mtFit(v, dec) {
    if (v === null || v === undefined || Number.isNaN(v)) return "-";
    let d = dec, t = fixedText(v, d);
    while (t.length > MT_NUM && d > 0) t = fixedText(v, --d);
    if (t.length <= MT_NUM) return t;
    return sciText(v, Math.max(0, MT_NUM - 6 - (v < 0 ? 1 : 0)));
}

// The longest unit the tables can show with the settings in force, counting a prefix (mV, µV/√Hz) on the units that
// take one, so that a value moving between prefixes does not widen the slot.
function mtUnitSlot(n) {
    let w = "bits".length;
    for (let c = 0; c < Math.max(1, n); c++) {
        const lin = linUnit(c), pre = chanFactor(c) === null ? 0 : 1;
        w = Math.max(w, lvlUnit(c).length, densUnit(c).length, lin.length + pre);
        if (CalUnits.system() !== "fs") w = Math.max(w, (lin + "/√Hz").length + pre);
    }
    return w;
}

// One cell: {v, dec, unit} for a value, or {text, title, unit} for a short code; v null for none.
function mtCell(c) {
    const t = c.text !== undefined ? c.text : mtFit(c.v, c.dec);
    const unit = c.unit || "";
    const full = c.title !== undefined ? c.title :
        Number.isFinite(c.v) ? `${+c.v.toPrecision(10)}${unit ? " " + unit : ""}` : "";
    return `<td class="num"${full ? ` title="${full}"` : ""}><span class="mt-n">${t}</span>` +
        `<span class="mt-u">${unit}</span></td>`;
}

// Intermodulation rows of the spectrum table, shown when a channel holds two tones (notes/framework/interfaces.md,
// Section 18): the method as a short code (its name in the tooltip), the two tones, and the figures of that method.
const IM_METHOD = {modulation: "Modulation (SMPTE, DIN)", difference: "Difference frequency (CCIF)",
                   power: "Power method"};
const IM_CODE = {modulation: "SMPTE/DIN", difference: "CCIF", power: "Power"};
function intermodRows(row, num, sp) {
    const im = get => x => x && x.intermod ? get(x.intermod) : null;
    return row("Intermodulation", sp, x => {
        const m = x && x.intermod ? x.intermod.method : null;
        return m ? {text: IM_CODE[m] || m, title: IM_METHOD[m] || m, unit: ""} : {text: "-", title: "", unit: ""};
    }) +
        row("Tone 1", sp, num("Hz", 1, im(i => i.f_low_hz))) + row("Tone 2", sp, num("Hz", 1, im(i => i.f_high_hz))) +
        row("IMD", sp, num("%", 4, im(i => i.imd_pct))) + row("IMD", sp, num("dB", 1, im(i => i.imd_db))) +
        row("Second order, d2", sp, num("%", 4, im(i => i.d2_pct))) +
        row("Third order, d3", sp, num("%", 4, im(i => i.d3_pct)));
}

// The measurements of the readout as two tables, one column per input channel. The tables keep their rows as the
// signal changes (ui_audit.md, MAIN-6): a row per harmonic from 2 to the Harmonics setting plus one, "-" where none is
// reported; a group of rows (dynamic range, intermodulation, multitone, crosstalk) kept once it has been shown; with
// `stale` (no data, checkStale) every row and column stays with "-" in its cells.
const keptGroups = new Set();
function showMeasurements(m, stale) {
    const ms0 = m.measurements || {waveform: [], spectrum: []};
    const ms = stale ? {waveform: ms0.waveform.map(() => null), spectrum: ms0.spectrum.map(() => null)} : ms0;
    const n = Math.max(ms.waveform.length, ms.spectrum.length);
    const slot = mtUnitSlot(n), colCh = MT_NUM + 1 + slot;
    const cols = `<colgroup><col style="width: ${MT_LABEL}ch">` +
        Array.from({length: n}, () => `<col style="width: ${colCh}ch">`).join("") + "</colgroup>";
    const head = cols + `<tr><th class="mt-label"></th>` + Array.from({length: n}, (_, c) =>
        `<th class="num" style="color: var(${TRACES[c % TRACES.length]})">Channel ${c + 1}</th>`).join("") + "</tr>";
    // A row: cellOf(x, c) gives channel c's cell from its measurement x (null where it has none).
    const row = (name, list, cellOf) => `<tr><td class="mt-label">${name}</td>` + Array.from({length: n}, (_, c) =>
        mtCell(cellOf(list[c] || null, c))).join("") + "</tr>";
    // A number: its unit (a string, or one per channel), decimals, and get(x, c), null or undefined for none.
    const num = (unit, dec, get) => (x, c) => {
        const v = x ? get(x, c) : null;
        return {v: v === undefined || v === null ? null : Number(v), dec,
                unit: typeof unit === "function" ? unit(c) : unit};
    };
    const key = k => x => x[k];
    // Values in volts or pascals (interfaces.md, Section 22.6): v = K x with the decimals full scale has, fewer by the
    // row's prefix (prefixDecimals), the channels of one unit in one prefix (rowPrefixes); a channel left in full scale
    // reads FS. Levels: dBFS plus the channel's offset.
    const vrow = (name, list, k, dec) => {
        const base = Array.from({length: n}, (_, c) => linUnit(c));
        const vals = base.map((_, c) => list[c] && list[c][k] != null ? list[c][k] * linFactor(c) : null);
        const pre = rowPrefixes(name + "|" + k, base, vals);
        return row(name, list, (x, c) => ({v: vals[c] === null ? null : vals[c] / pre[c].scale,
            dec: prefixDecimals(unitDecimals(linFactor(c), dec), pre[c].scale), unit: pre[c].unit}));
    };
    const lrow = (name, list, k, dec) =>
        row(name, list, num(lvlUnit, dec, (x, c) => x[k] == null ? null : x[k] + lvlOffset(c)));
    const w = ms.waveform;
    const sp = ms.spectrum;
    const tableWidth = `${MT_LABEL + n * colCh}ch`;
    for (const id of ["m-wave", "m-spec"]) if ($(id).style) $(id).style.width = tableWidth;
    showIn($("m-wave"), w.length ? head +
        vrow("DC", w, "mean", 5) + vrow("RMS", w, "rms", 5) + lrow("RMS level", w, "rms_dbfs", 2) +
        vrow("AC RMS", w, "ac_rms", 5) + vrow("Maximum", w, "max", 4) + vrow("Minimum", w, "min", 4) +
        vrow("Peak to peak", w, "pp", 4) + row("Crest factor", w, num("", 3, key("crest"))) +
        row("Frequency", w, num("Hz", 2, key("freq_hz"))) : "");
    const h = k => x => { const e = (x.harmonics || []).find(y => y.n === k); return e ? e.dbc : null; };
    // a row per harmonic up to the Harmonics setting H (the 2nd to the (H+1)-th, usability review 9), whatever the
    // measurement reports (MAIN-6)
    const nh = (state && state.measure && state.measure.harmonics > 0 ? state.measure.harmonics : 9) + 1;
    let harmonicRows = "";
    for (let k = 2; k <= nh; k++) harmonicRows += row(`Harmonic ${k}`, sp, num("dBc", 1, h(k)));
    // The noise density in dB (densOffset, densUnit) and, in physical units, also as K 10^(L/20) in V/sqrt(Hz) or
    // Pa/sqrt(Hz), the plan's Table 55, with the row's prefix (nV/√Hz) and four significant figures; a channel left
    // in full scale shows FS/sqrt(Hz) there, in scientific notation as before.
    for (const [group, has] of [["dynamic", x => x.dynamic_range_db != null], ["intermod", x => x.intermod],
                                ["multitone", x => x.multitone], ["crosstalk", x => x.crosstalk]])
        if (sp.some(x => x && has(x))) keptGroups.add(group);
    const densValue = (x, c) => x.noise_density_db == null ? null :
        linFactor(c) * Math.pow(10, x.noise_density_db / 20);
    const densLinRow = () => {
        const base = Array.from({length: n}, (_, c) => linUnit(c) + "/√Hz");
        const vals = base.map((_, c) => sp[c] ? densValue(sp[c], c) : null);
        const pre = rowPrefixes("Noise density|lin", base, vals);
        return row("Noise density", sp, (x, c) => {
            const v = vals[c];
            if (v === null || chanFactor(c) === null)
                return {text: v === null ? "-" : sciText(v, 3), unit: pre[c].unit,
                        title: v === null ? "" : `${+v.toPrecision(10)} ${pre[c].unit}`};
            return {v: v / pre[c].scale, dec: sigDecimals(v / pre[c].scale), unit: pre[c].unit};
        });
    };
    const mt = k => x => x.multitone ? x.multitone[k] : null;
    showIn($("m-spec"), sp.length ? head +
        row("Fundamental", sp, num("Hz", 3, key("f1_hz"))) + lrow("Level", sp, "level_dbfs", 2) +
        row("THD", sp, num("%", 4, key("thd_pct"))) + row("THD", sp, num("dB", 1, key("thd_db"))) +
        row("THD+N", sp, num("%", 4, key("thdn_pct"))) + row("THD+N", sp, num("dB", 1, key("thdn_db"))) +
        row("SINAD", sp, num("dB", 1, key("sinad_db"))) + row("SNR", sp, num("dB", 1, key("snr_db"))) +
        row("ENOB, full scale", sp, num("bits", 2, key("enob"))) +
        lrow("Noise in band", sp, "noise_dbfs", 1) +
        row("Noise density", sp, num(densUnit, 1, (x, c) => x.noise_density_db == null ? null :
            x.noise_density_db + densOffset(c))) +
        (CalUnits.system() !== "fs" ? densLinRow() : "") +
        lrow("Noise, A-weighted", sp, "noise_a_dbfs", 1) +
        row("SNR, A-weighted", sp, num("dB", 1, key("snr_a_db"))) +
        (keptGroups.has("dynamic") ?
            row("Dynamic range, tone at -60 dBFS", sp, num("dB", 1, key("dynamic_range_db"))) +
            row("Dynamic range, A-weighted", sp, num("dB", 1, key("dynamic_range_a_db"))) : "") +
        harmonicRows +
        (keptGroups.has("intermod") ? intermodRows(row, num, sp) : "") +
        (keptGroups.has("multitone") ?
            row("Multitone tones", sp, num("", 0, mt("tones"))) +
            row("Multitone TD+N", sp, num("%", 4, mt("tdn_pct"))) +
            row("Multitone TD+N", sp, num("dB", 1, mt("tdn_db"))) : "") +
        (keptGroups.has("crosstalk") ?
            row("Crosstalk", sp, num("dB", 1, x => x.crosstalk ? x.crosstalk.db : null)) : "") : "");
    if (stale) return;  // checkStale writes the source line: since when there have been no data
    const band = sp.find(x => x) ? sp.find(x => x).band_hz : null;
    // Kept short: who computed the tables, and their band only where it is not the one set (the band's summary gives
    // that; ui_audit.md, MAIN-14), with both in the title. The units are in the Display summary and the Units list,
    // whose tooltip names the calibration; the definitions are in the Measurements bubble.
    const who = m.source === "engine" ? "By the engine" : "By the gateway";
    const bandText = band ? `; band ${band[0].toFixed(1)} to ${band[1].toFixed(1)} Hz` : "";
    const set = state && state.measure ? state.measure : null;
    const asSet = band && set && Math.abs(band[0] - set.f_lo) < 0.05 && Math.abs(band[1] - set.f_hi) < 0.05;
    $("m-source").textContent = who + (asSet ? "" : bandText);
    $("m-source").title = who + bandText;
}'''

NEW_CSS = r'''
/* The main page's measurements tables in a fixed layout (interfaces.md, Section 9.4): widths set by app.js in characters
   of the monospaced font, so that no value moves a column; the label column keeps the Windows font, wraps a long
   label and stays in place while the channel columns scroll sideways in their box (.mt-scroll). Its background is
   the panel's over the page's, as the panel draws it, so that scrolled numbers pass under it unseen. */
.mt-scroll {
    overflow-x: auto;
}

table.mtable {
    table-layout: fixed;
    font-family: var(--mono);
}

table.mtable td, table.mtable th {
    padding: 0;
}

table.mtable .mt-label {
    font-family: var(--sans);
    font-weight: normal;
    position: sticky;
    left: 0;
    z-index: 1;
    background: linear-gradient(var(--panel), var(--panel)), var(--page);
    padding-right: 1ch;
    overflow-wrap: anywhere;
}

table.mtable td.num, table.mtable th.num {
    white-space: nowrap;
    overflow: hidden;
}

table.mtable th.num {
    font-family: var(--sans);
}

table.mtable .mt-n {
    display: inline-block;
    width: 10ch;
    text-align: right;
}

table.mtable .mt-u {
    display: inline-block;
    padding-left: 1ch;
    text-align: left;
}
'''


def patch(path, fn):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    s = fn(s)
    p.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print("patched", path)


def js(s):
    a = s.index("function cell(v, digits) {")
    end_marker = '    $("m-source").title = who + bandText;\n}'
    b = s.index(end_marker, a) + len(end_marker)
    return s[:a] + NEW_JS + s[b:]


def html(s):
    old = ('            <table class="counters" id="m-wave"></table>\n            <p></p>\n'
           '            <table class="counters" id="m-spec"></table>\n')
    new = ('            <div class="mt-scroll">\n            <table class="counters mtable" id="m-wave"></table>\n'
           '            <p></p>\n            <table class="counters mtable" id="m-spec"></table>\n            </div>\n')
    assert s.count(old) == 1, "the tables of index.html"
    return s.replace(old, new)


def css(s):
    anchor = "table.counters th.num {\n    text-align: right;\n}\n"
    assert s.count(anchor) == 1, "the counters rules of style.css"
    return s.replace(anchor, anchor + NEW_CSS)


patch("frontend/web/app.js", js)
patch("frontend/web/index.html", html)
patch("frontend/web/style.css", css)
