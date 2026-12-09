"""The Generator page: a square or pulse (the wave of shape 0) shows and takes its volts as peak to peak, 2 K a, by the
user's decision ("show p-p"). The engine's pulse of duty d runs from -2ad to 2a(1-d) (engine/src/generator.cpp,
wave_value), so K a, which the page called its peak, is half its peak to peak; the triangle, the sawtooth and the
sequence keep their peak K a, which is their true peak. The block line reads "400 mV p-p, 200 mV rms"; the dialog's
field reads "Peak to peak (V)" and a value typed there goes back as a = V/(2 K). The bubbles and the page's check
follow. Every anchor is checked before any file is written. Run from the repository root:
python generator_pulse_pp.py ."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "frontend"
EDITS = {
    "web/generator.js": [
        ('''// The kinds whose level is the peak of a wave that is not a sine: the square, triangle and sawtooth, and the sequence.
// In volts their level field gives the dBV or dBu of a sine of that peak, and the field beside it their peak, K a
// (for a pulse, whose duty is not 50 %, half its peak to peak), with their rms (peakRms) shown beside it; for the
// others (a tone, the sweep, each tone of a multitone, the noises) it gives their rms, K a / sqrt 2.
const PEAK_KINDS = ["wave", "mls"];''',
         '''// The kinds whose level is the peak of a wave that is not a sine: the square, triangle and sawtooth, and the sequence.
// In volts their level field gives the dBV or dBu of a sine of that peak, and the field beside it their peak, K a,
// with their rms (peakRms) shown beside it; for the others (a tone, the sweep, each tone of a multitone, the noises) it
// gives their rms, K a / sqrt 2. A square or pulse (isPulse) shows its peak to peak, 2 K a, instead (the user's
// decision): the engine's pulse of duty d runs from -2ad to 2a(1 - d), so K a is half its peak to peak and its true
// peak depends on the duty.
const PEAK_KINDS = ["wave", "mls"];
const isPulse = (kind, shape) => kind === "wave" && Number(shape) === 0;'''),
        ('''// A level in dBFS in the block's units: dBFS, or dBV or dBu with the volts beside it; for a wave or the sequence the
// peak and the rms (peakRms), from the record's shape and duty (rec.sub, rec.duty), as "200 mV peak, 115.5 mV rms".''',
         '''// A level in dBFS in the block's units: dBFS, or dBV or dBu with the volts beside it; for a wave or the sequence the
// peak and the rms (peakRms), from the record's shape and duty (rec.sub, rec.duty), as "200 mV peak, 115.5 mV rms",
// for a square or pulse the peak to peak, "400 mV p-p, 200 mV rms".'''),
        ('''    const r = peakRms(kind, rec ? rec.sub : 0, rec ? rec.duty : 0.5);
    return `${db(dbfs + u.off)} ${u.unit}, ${voltText(v)} peak` + (r === null ? "" : `, ${voltText(v * r)} rms`);''',
         '''    const sub = rec ? rec.sub : 0, r = peakRms(kind, sub, rec ? rec.duty : 0.5);
    const head = isPulse(kind, sub) ? `${voltText(2 * v)} p-p` : `${voltText(v)} peak`;
    return `${db(dbfs + u.off)} ${u.unit}, ${head}` + (r === null ? "" : `, ${voltText(v * r)} rms`);'''),
        ('''// The level in volts beside it: the V rms of a sine or noise, K a / sqrt 2, or the peak K a of a wave or sequence
// (Eq. 75); a typed value goes back as a = sqrt 2 V/K (Eq. 77), or a = V/K for a peak.
function voltsConv(u, kind) {
    const scale = PEAK_KINDS.includes(kind) ? u.k : u.k / Math.SQRT2;  // V at 0 dBFS''',
         '''// The level in volts beside it: the V rms of a sine or noise, K a / sqrt 2, the peak K a of a wave or sequence (Eq.
// 75), or the peak to peak 2 K a of a square or pulse; a typed value goes back as a = sqrt 2 V/K (Eq. 77), a = V/K for
// a peak, a = V/(2 K) for a peak to peak.
function voltsConv(u, kind, shape) {
    const scale = isPulse(kind, shape) ? 2 * u.k : PEAK_KINDS.includes(kind) ? u.k : u.k / Math.SQRT2;  // V at 0 dBFS'''),
        ('    if (dlgUnits.volts) followField("d-volts", s.level_db, voltsConv(dlgUnits, $("d-kind").value));',
         '    if (dlgUnits.volts) followField("d-volts", s.level_db, voltsConv(dlgUnits, $("d-kind").value, String(s.sub)));'),
        ('''function voltsLabel(kind) {
    if (RMS_KINDS.includes(kind)) return "RMS level (V)";
    if (kind === "multitone") return "Each tone (V rms)";
    return PEAK_KINDS.includes(kind) ? "Peak (V)" : "Level (V rms)";
}''',
         '''function voltsLabel(kind, shape) {
    if (RMS_KINDS.includes(kind)) return "RMS level (V)";
    if (kind === "multitone") return "Each tone (V rms)";
    if (isPulse(kind, shape)) return "Peak to peak (V)";
    return PEAK_KINDS.includes(kind) ? "Peak (V)" : "Level (V rms)";
}'''),
        ('''    "noises; for the square, triangle, sawtooth and sequence, whose level is a peak, that of a sine of the same " +
    "peak, and their field in V gives the peak itself. A DC value''',
         '''    "noises; for the square, triangle, sawtooth and sequence, whose level is a peak, that of a sine of the same " +
    "peak, and their field in V gives the peak itself, for a square or pulse its peak to peak, since a pulse of " +
    "duty d runs from -2ad to 2a(1 - d). A DC value'''),
        ('''    $("d-volts-lab").textContent = voltsLabel(kind);
    for (const id of ["d-volts", "d-volts-lab"]) $(id).hidden = !(u.volts && levelKind);
    if (u.volts && levelKind) {  // a new kind can turn the field from an rms into a peak: shown again from the level
        const c = voltsConv(u, kind), w = unitFields.get("d-volts"), fs = readField("d-level", NaN);''',
         '''    $("d-volts-lab").textContent = voltsLabel(kind, $("d-shape").value);
    for (const id of ["d-volts", "d-volts-lab"]) $(id).hidden = !(u.volts && levelKind);
    if (u.volts && levelKind) {  // a new kind or shape can turn the field into a peak or a peak to peak: shown again
        const c = voltsConv(u, kind, $("d-shape").value), w = unitFields.get("d-volts"), fs = readField("d-level", NaN);'''),
        ('''["d-level", "d-volts", "d-shape", "d-duty"].forEach(id => $(id).addEventListener("change", sourceRmsText));''',
         '''["d-level", "d-volts", "d-shape", "d-duty"].forEach(id => $(id).addEventListener("change", sourceRmsText));
$("d-shape").addEventListener("change", sourceUnitLabels);  // a square or pulse takes its volts as a peak to peak'''),
    ],
    "web/generator.html": [
        ('The rms of the wave as the engine defines it, from its peak a, the field above: for a square or pulse of duty '
         'd, which runs from −2ad to 2a(1 − d), it is 2a√(d(1 − d));',
         'The rms of the wave as the engine defines it, from its level a: for a square or pulse of duty d, which runs '
         'from −2ad to 2a(1 − d), so that the field above gives its peak to peak 2a, it is 2a√(d(1 − d));'),
    ],
    "checks/generator_page_check.js": [
        ('''check("source 1, a square of duty 50 % at -20 dBFS on output 1: '-17.0 dBV, 200 mV peak, 200 mV rms' (1 = yes)",
      bt[1].textContent === "Square, 1 kHz, -17.0 dBV, 200 mV peak, 200 mV rms" ? 1 : 0, 1, 0);''',
         '''check("source 1, a square of duty 50 % at -20 dBFS on output 1: '-17.0 dBV, 400 mV p-p, 200 mV rms' (1 = yes)",
      bt[1].textContent === "Square, 1 kHz, -17.0 dBV, 400 mV p-p, 200 mV rms" ? 1 : 0, 1, 0);'''),
        ('''    const m = /, ([\\d.]+) (µV|mV|V) peak, ([\\d.]+) (µV|mV|V) rms$/.exec(t);''',
         '''    const m = /, ([\\d.]+) (µV|mV|V) (?:peak|p-p), ([\\d.]+) (µV|mV|V) rms$/.exec(t);'''),
        ('''check("source 6, pulse of duty 10 %: its line's rms (V), 2 x 0.1 x 2 sqrt(0.1 x 0.9) = 0.12", pr.rms, 0.12, 5e-5);''',
         '''check("source 6, pulse of duty 10 %: its line's rms (V), 2 x 0.1 x 2 sqrt(0.1 x 0.9) = 0.12", pr.rms, 0.12, 5e-5);
check("and its line gives the peak to peak, 2 K a = 0.4 V, not K a (V)", / p-p, /.test(pr.text) ? pr.peak : NaN, 0.4, 0);'''),
        ('''check("the square's peak beside it, 2 x 0.1 FS (V)", parseFloat(elements["d-volts"].value), 0.2, 1e-12);
check("that field shown, labelled 'Peak (V)', maximum K = 2 V (1 = yes)",
      !elements["d-volts"].hidden && elements["d-volts-lab"].textContent === "Peak (V)" &&
      elements["d-volts"].max === "2" ? 1 : 0, 1, 0);''',
         '''check("the square's peak to peak beside it, 2 x 2 x 0.1 FS (V)", parseFloat(elements["d-volts"].value), 0.4, 1e-12);
check("that field shown, labelled 'Peak to peak (V)', maximum 2 K = 4 V (1 = yes)",
      !elements["d-volts"].hidden && elements["d-volts-lab"].textContent === "Peak to peak (V)" &&
      elements["d-volts"].max === "4" ? 1 : 0, 1, 0);'''),
        ('''check("shape changed to a triangle: the rms (V), 2 x 0.1 / sqrt 3, the symmetry of 10 % not counting", vrms(),
      0.2 / Math.sqrt(3), 5e-5);''',
         '''check("shape changed to a triangle: the rms (V), 2 x 0.1 / sqrt 3, the symmetry of 10 % not counting", vrms(),
      0.2 / Math.sqrt(3), 5e-5);
check("and the field turns into its peak, 'Peak (V)', 0.2 V (V)", elements["d-volts-lab"].textContent === "Peak (V)" ?
      parseFloat(elements["d-volts"].value) : NaN, 0.2, 1e-12);'''),
        ('''check("back to a square of duty 50 %: the rms (V), the peak 0.2", vrms(), 0.2, 0);''',
         '''check("back to a square of duty 50 %: the rms (V), half the peak to peak, 0.2", vrms(), 0.2, 0);
check("and the field gives the peak to peak again, 0.4 V (V)", elements["d-volts-lab"].textContent === "Peak to peak (V)" ?
      parseFloat(elements["d-volts"].value) : NaN, 0.4, 1e-12);'''),
        ('''check("and the peak beside it follows: 2 x 10^(-5.2288/20) V", parseFloat(elements["d-volts"].value),
      2 * 10 ** (-(DBV1 + DBU) / 20), 5e-4);
elements["d-volts"].value = "1";
fire(elements["d-volts"], "change");
check("a peak of 1 V typed sends 20 log10(1/2) dBFS", last("source").level_db, 20 * Math.log10(0.5), 1e-9);
check("and the level field shows it in dBu", parseFloat(elements["d-level"].value), 20 * Math.log10(0.5) + DBV1 + DBU, 0.005);
elements["d-volts"].value = "0.0035";
fire(elements["d-volts"], "change");
check("a peak of 0.0035 V typed sends 20 log10(0.0035/2) dBFS", last("source").level_db, 20 * Math.log10(0.0035 / 2), 1e-9);
check("the field keeps plain V, '0.0035', while the rms below reads '3.5 mV' (1 = yes)",
      elements["d-volts"].value === "0.0035" && elements["d-vrms"].textContent === "3.5 mV" ? 1 : 0, 1, 0);''',
         '''check("and the peak to peak beside it follows: 2 x 2 x 10^(-5.2288/20) V", parseFloat(elements["d-volts"].value),
      4 * 10 ** (-(DBV1 + DBU) / 20), 5e-4);
elements["d-volts"].value = "1";
fire(elements["d-volts"], "change");
check("a peak to peak of 1 V typed sends 20 log10(1/(2 K)) = 20 log10(1/4) dBFS", last("source").level_db,
      20 * Math.log10(0.25), 1e-9);
check("and the level field shows it in dBu", parseFloat(elements["d-level"].value), 20 * Math.log10(0.25) + DBV1 + DBU, 0.005);
elements["d-volts"].value = "0.0035";
fire(elements["d-volts"], "change");
check("a peak to peak of 0.0035 V typed sends 20 log10(0.0035/4) dBFS", last("source").level_db,
      20 * Math.log10(0.0035 / 4), 1e-9);
check("the field keeps plain V, '0.0035', while the rms below reads '1.75 mV', half of it for a square (1 = yes)",
      elements["d-volts"].value === "0.0035" && elements["d-vrms"].textContent === "1.75 mV" ? 1 : 0, 1, 0);'''),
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
