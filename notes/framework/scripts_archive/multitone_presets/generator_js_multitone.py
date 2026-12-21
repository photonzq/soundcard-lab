"""The Generator page's source dialog for the multitone's standard signals and its level, the peak of the tones' sum
(plan Section 123): the multitone joins the peak kinds (its volts field is the sum's peak, its rms beside it), its row
reads the signal's name and the sum's peak, its peak for the modulation is its crest factor times the sum's rms, the
dialog follows and sends each tone's level and the signal, and the Signal list fills the tones and their levels. Each
replacement must find its text exactly once. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
p = ROOT / "frontend" / "web" / "generator.js"
s = p.read_text(encoding="utf-8")

PAIRS = [
    ("// The kinds whose level is the peak of a wave that is not a sine: the square, triangle and sawtooth, and the sequence.\n"
     "// In volts their level field gives the dBV or dBu of a sine of that peak, and the field beside it their peak, K a,\n"
     "// with their rms (peakRms) shown beside it; for the others (a tone, the sweep, each tone of a multitone, the noises) it\n"
     "// gives their rms, K a / sqrt 2.",
     "// The kinds whose level is the peak of a wave that is not a sine: the square, triangle and sawtooth, the sequence, the\n"
     "// arbitrary waveform, and the multitone, whose level is the peak of its tones' sum (Section 123). In volts their level\n"
     "// field gives the dBV or dBu of a sine of that peak, and the field beside it their peak, K a, with their rms (peakRms)\n"
     "// shown beside it; for the others (a tone, the sweep, the noises) it gives their rms, K a / sqrt 2."),
    ('const PEAK_KINDS = ["wave", "mls", "table"];', 'const PEAK_KINDS = ["wave", "mls", "table", "multitone"];'),
    ('    if (kind === "mls") return 1;\n',
     '    if (kind === "mls") return 1;\n'
     '    if (kind === "multitone") return rec ? mtRmsPerPeak(rec.tones) : null;  // the sum\'s rms per unit of its peak\n'),
    ("    const dbfs = s.applied_db !== null && s.applied_db !== undefined ? s.applied_db : s.level_db;\n",
     "    // a multitone's level is the peak of its tones' sum, from the tones themselves (Section 123)\n"
     '    const dbfs = s.kind === "multitone" ? mtPeakDb(s.tones) :\n'
     "        s.applied_db !== null && s.applied_db !== undefined ? s.applied_db : s.level_db;\n"),
    ('    case "multitone":\n'
     '        what = `Multitone, ${s.tones.length} tone${s.tones.length === 1 ? "" : "s"}`;\n'
     "        much = `${lvl} per tone`;\n"
     "        break;\n",
     '    case "multitone":\n'
     "        what = MT_SIGNALS[s.signal] ? `Multitone, ${MT_SIGNALS[s.signal].name}` :\n"
     '            `Multitone, ${s.tones.length} tone${s.tones.length === 1 ? "" : "s"}`;\n'
     "        break;\n"),
    ("// triangle or sawtooth a; a table a times its peak; a multitone its crest factor times its rms, a sqrt(M/2) for M\n"
     "// tones.",
     "// triangle or sawtooth a; a table a times its peak; a multitone its crest factor times the rms of its tones' sum\n"
     "// (Eq. 488)."),
    ('    case "multitone": {\n'
     "        const M = Array.isArray(s.tones) ? s.tones.length : 0;\n"
     "        return s.info > 0 && M > 0 ? s.info * a * Math.sqrt(M / 2) : null;\n"
     "    }\n",
     '    case "multitone": {\n'
     "        const r = mtRmsPerPeak(s.tones);\n"
     "        return s.info > 0 && r !== null ? s.info * r * 10 ** (mtPeakDb(s.tones) / 20) : null;\n"
     "    }\n"),
    ('    return kind === "multitone" ? `Level of each tone (${unit})` : `Level (${unit})`;\n',
     "    return `Level (${unit})`;\n"),
    ('    if (kind === "multitone") return "Each tone (V rms)";\n', ""),
    ('    "(0 dBu = √0.6 V). For the sweep, each tone of a multitone (Level of each tone) and the noises (RMS level) " +\n',
     '    "(0 dBu = √0.6 V). For the sweep and the noises (RMS level) " +\n'),
    ('    "square, triangle, sawtooth, maximum-length sequence and arbitrary waveform, whose level is a peak " +\n',
     '    "square, triangle, sawtooth, maximum-length sequence, arbitrary waveform and multitone (the peak of its tones\' "'
     ' +\n    "sum), whose level is a peak " +\n'),
    ('"d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "t-freq", "t-level", "t-volts",',
     '"d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal", "t-freq",\n'
     '                       "t-level", "t-volts",'),
    ('    follow("d-freq", s.freq); follow("d-freq2", s.freq2); followField("d-level", s.level_db, levelConv(dlgUnits));\n'
     "    if (dlgUnits.volts)\n"
     '        followField("d-volts", s.level_db, voltsConv(dlgUnits, $("d-kind").value, String(s.sub), tablePeak(s.kind, s)));\n',
     '    const level = s.kind === "multitone" ? mtLevelDb(s) : s.level_db;  // a multitone\'s: the peak of the sum\n'
     '    follow("d-freq", s.freq); follow("d-freq2", s.freq2); followField("d-level", level, levelConv(dlgUnits));\n'
     "    if (dlgUnits.volts)\n"
     '        followField("d-volts", level, voltsConv(dlgUnits, $("d-kind").value, String(s.sub), tablePeak(s.kind, s)));\n'),
    ('    follow("d-tones", s.tones.map(t => t[0]).join(" "));\n    inputOptions();\n',
     '    follow("d-tones", s.tones.map(t => t[0]).join(" "));\n'
     '    follow("d-tone-db", mtRelText(mtRel(s.tones)));\n'
     '    follow("d-signal", MT_SIGNALS[s.signal] ? s.signal : "");\n'
     "    inputOptions();\n"),
    ('    const tones = $("d-tones").value.split(/[\\s,;]+/).map(parseFloat).filter(isFinite).slice(0, 4).map(f => [f, level]);\n',
     "    // a multitone: each tone's level from Tone levels and the level, the peak of the tones' sum (Section 123); the\n"
     "    // signal the list shows, if the fields still hold it\n"
     '    const signal = $("d-signal").value && mtSignalOf($("d-tones").value, $("d-tone-db").value) === $("d-signal").value ?\n'
     '        $("d-signal").value : "";\n'
     '    const tones = mtTones($("d-tones").value, $("d-tone-db").value, level, signal);\n'),
    ('            ramp_ms: num("d-ramp", 10), tones, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0),\n',
     '            ramp_ms: num("d-ramp", 10), tones, signal, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0),\n'),
    ('["d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-tones", "d-level", "d-value", "d-duty",\n',
     '["d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-tones", "d-tone-db", "d-level",\n'
     ' "d-value", "d-duty",\n'),
]
for old, new in PAIRS:
    n = s.count(old)
    if n != 1:
        sys.exit(f"{n} matches for {old[:80]!r}")
    s = s.replace(old, new)

anchor = 'if ($("d-tbl-play")) $("d-tbl-play").addEventListener("change", () => {\n'
if s.count(anchor) != 1:
    sys.exit("the event anchor not found once")
s = s.replace(anchor, (
    "// A standard signal fills the multitone's tones and their levels and goes to the gateway; tones or levels typed set\n"
    "// the list to the signal they hold, or to Custom (Section 123).\n"
    '$("d-signal").addEventListener("change", () => {\n'
    '    const key = $("d-signal").value;\n'
    "    if (MT_SIGNALS[key]) {\n"
    '        $("d-tones").value = MT_SIGNALS[key].tones.join(" ");\n'
    '        $("d-tone-db").value = mtRelText(mtSignalRel(key));\n'
    "    }\n"
    "    if (dialogOk()) { send(dialogMessage()); sentDialog(); }\n"
    "});\n"
    'for (const id of ["d-tones", "d-tone-db"])\n'
    '    $(id).addEventListener("input", () => { $("d-signal").value = mtSignalOf($("d-tones").value, $("d-tone-db").value); });\n'
) + anchor)
p.write_text(s, encoding="utf-8", newline="\n")
long = [i + 1 for i, l in enumerate(s.split("\n")) if len(l) > 120]
print("generator.js written; lines over 120:", long[:10])
