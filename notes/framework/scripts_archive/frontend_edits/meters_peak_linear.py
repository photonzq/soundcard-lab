"""The Meters page: a peak kept in dB (Peak, Peak hold) is shown in V or Pa when physical units are chosen, by the
user's decision ("a meter shows rms, a meter shows pp"): a peak in dBV would need the convention of a sine with that
peak, so dB stays for the rms levels and peaks read as values. The value kept, 20 log10(peak) dBFS, becomes
10^(L/20) FS times the channel's factor; in full scale the peak in dBFS stays. The unit list of such a reading then
holds one entry (both would read V). The page's check follows. Every anchor is checked before any file is written.
Run from the repository root: python meters_peak_linear.py ."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "frontend"
EDITS = {
    "web/meters.js": [
        ('''//   "dBFS", a level referred to a full-scale sine: the rms values as 20 log10(sqrt 2 x_rms), the sound levels and
//     Leq (Section 19.1), and the peaks as 20 log10(peak), on which a full-scale sine also reads 0. They take the
//     channel's offset: + 20 log10(K / sqrt 2) for dBV, 2.2185 dB more for dBu (plan, Eq. 76), + L_FS for dB SPL
//     (Eq. 79). A peak level so becomes the level of the sine that has this peak, as a peak programme meter reads.''',
         '''//   "dBFS", a level referred to a full-scale sine: the rms values as 20 log10(sqrt 2 x_rms), the sound levels and
//     Leq (Section 19.1). They take the channel's offset: + 20 log10(K / sqrt 2) for dBV, 2.2185 dB more for dBu
//     (plan, Eq. 76), + L_FS for dB SPL (Eq. 79). A peak kept in dB, 20 log10(peak) dBFS, is shown as its value
//     instead, 10^(L/20) FS times the factor in V or Pa: a peak in dBV would need the convention of a sine with that
//     peak, so dB is kept for the rms levels and a peak reads as a value (the user's decision; plan Table 57).'''),
        ('''// The unit a reading of channel `ch`, kept as `unit`, is shown in.
function shownUnit(unit, ch) {
    if (unit === "dBFS") return CalUnits.levelUnit(ch, "input");''',
         '''// The peaks offered in dB (Peak, Peak hold), and whether one kept in dB is shown as a value in V or Pa: physical
// units are chosen and the channel has the factor they need.
const PEAKS = ["peak", "peak_hold"];
function peakAsValue(unit, ch, reading) {
    return unit === "dBFS" && PEAKS.includes(reading) && CalUnits.system() !== "fs" &&
        CalUnits.factor(ch, "input") !== null;
}

// The units a reading offers for channel `ch`: a peak shown as a value has one, the unit it is kept in (both would
// read V).
function unitsFor(reading, ch, kept) {
    const r = READINGS[reading];
    return peakAsValue("dBFS", ch, reading) ? [r.units.includes(kept) ? kept : r.units[0]] : r.units;
}

// The unit a reading of channel `ch`, kept as `unit`, is shown in.
function shownUnit(unit, ch, reading) {
    if (peakAsValue(unit, ch, reading)) return CalUnits.linearUnit(ch, "input");
    if (unit === "dBFS") return CalUnits.levelUnit(ch, "input");'''),
        ('''function converter(unit, ch) {
    if (unit === "dBFS") {''',
         '''function converter(unit, ch, reading) {
    if (peakAsValue(unit, ch, reading)) {
        const f = CalUnits.factor(ch, "input");
        return v => 10 ** (v / 20) * f;
    }
    if (unit === "dBFS") {'''),
        ('const toShown = (v, unit, ch) => (v === null ? null : converter(unit, ch)(v));',
         'const toShown = (v, unit, ch, reading) => (v === null ? null : converter(unit, ch, reading)(v));'),
        ('    return toShown(valueFs(p), p.unit, p.ch);', '    return toShown(valueFs(p), p.unit, p.ch, p.reading);'),
        ('''    if (staysFs(p.unit, p.ch)) return staysFsWhy(p.ch);
    const peak = p.unit === "dBFS" && (p.reading === "peak" || p.reading === "peak_hold");
    return CalUnits.describe() + (peak ? "; the level of the sine that has this peak" : "");''',
         '''    if (staysFs(p.unit, p.ch)) return staysFsWhy(p.ch);
    return CalUnits.describe();'''),
        ('    fill("unit", r.units.map(u => [u, shownUnit(u, p.ch)]), p.unit);  // kept in full-scale terms, named as shown',
         '    fill("unit", unitsFor(p.reading, p.ch, p.unit).map(u => [u, shownUnit(u, p.ch, p.reading)]), p.unit);  // kept in full-scale terms, named as shown'),
        ('    el.querySelector(".meter-value .unit").textContent = p.unit === "ratio" ? "" : shownUnit(p.unit, p.ch);',
         '    el.querySelector(".meter-value .unit").textContent = p.unit === "ratio" ? "" : shownUnit(p.unit, p.ch, p.reading);'),
        ('    const v = valueOf(p), shown = shownUnit(p.unit, p.ch);',
         '    const v = valueOf(p), shown = shownUnit(p.unit, p.ch, p.reading);'),
        ('''    const units = [...new Set(trend.traces.map(x => unitLabel(x.unit, x.ch)))];
    if (!units.includes(unitLabel(t.unit, t.ch)) && units.length >= 2)''',
         '''    const units = [...new Set(trend.traces.map(x => unitLabel(x.unit, x.ch, x.reading)))];
    if (!units.includes(unitLabel(t.unit, t.ch, t.reading)) && units.length >= 2)'''),
        ('''function unitLabel(u, ch) {
    return u === "ratio" ? "ratio" : shownUnit(u, ch);''',
         '''function unitLabel(u, ch, reading) {
    return u === "ratio" ? "ratio" : shownUnit(u, ch, reading);'''),
        ('    return [...new Set(trend.traces.map(t => unitLabel(t.unit, t.ch)))].slice(0, 2);',
         '    return [...new Set(trend.traces.map(t => unitLabel(t.unit, t.ch, t.reading)))].slice(0, 2);'),
        ('''        const u = unitLabel(t.unit, t.ch), drawn = axes.includes(u);
        const tip = longTitle(t) + (staysFs(t.unit, t.ch) ? `. ${staysFsWhy(t.ch)}` : "");''',
         '''        const u = unitLabel(t.unit, t.ch, t.reading), drawn = axes.includes(u);
        const tip = longTitle(t) + (staysFs(t.unit, t.ch) ? `. ${staysFsWhy(t.ch)}` : "");'''),
        ('''    const axisOf = new Map(trend.traces.map(t => [t, axes.findIndex(a => a.unit === unitLabel(t.unit, t.ch))]));
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch)]));''',
         '''    const axisOf = new Map(trend.traces.map(t => [t, axes.findIndex(a => a.unit === unitLabel(t.unit, t.ch, t.reading))]));
    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));'''),
        ('''    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch)]));
''',
         '''    const convOf = new Map(trend.traces.map(t => [t, converter(t.unit, t.ch, t.reading)]));
'''),
        ('`${v === null ? "" : convOf.get(tr)(v)},${unitLabel(tr.unit, tr.ch)}`',
         '`${v === null ? "" : convOf.get(tr)(v)},${unitLabel(tr.unit, tr.ch, tr.reading)}`'),
        ('    r.units.forEach(u => s.add(new Option(unitLabel(u, ch), u)));',
         '    unitsFor(reading, ch, keep).forEach(u => s.add(new Option(unitLabel(u, ch, reading), u)));'),
    ],
    "checks/meters_page_check.js": [
        ('''check("dBV: the peak level, 20 log10(peak) + 20 log10(K / sqrt 2), the level of the sine with that peak (dBV)",
      shown(cPeak), 20 * Math.log10(0.5) + 20 * Math.log10(K1 / Math.SQRT2), 0.0005);''',
         '''check("dBV: a peak kept in dB is shown as its value, K times 0.5 FS, not as a level (V)",
      unitOf(cPeak) === "V" ? shown(cPeak) : NaN, K1 * 0.5, 0.000005);
check("dBV: the peak's unit list holds one entry, V (1 = yes)",
      [...cPeak.querySelectorAll("select")].some(s => s.options.length === 1 && s.options[0].textContent === "V") ? 1 : 0,
      1, 0);'''),
    ],
}
out = {}
for rel, edits in EDITS.items():
    t = (ROOT / rel).read_text(encoding="utf-8")
    for old, new in edits:
        if t.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {t.count(old)} times: {old[:80]!r}; nothing written")
        t = t.replace(old, new)
    out[rel] = t
for rel, t in out.items():
    (ROOT / rel).write_text(t, encoding="utf-8", newline="\n")
    print(f"{rel}: {len(EDITS[rel])} edits")
