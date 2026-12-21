# The pages' scripts for plan Section 126.7: plot.js gains pulseDuty and dutyProblem, shared by both pages; the Generator
# page's source dialog (generator.js) and the main page's (app.js) follow, send and check the pulse width and its unit,
# show the duty a width gives in the duty field and take no typing there meanwhile, and refuse a duty of 0 or 100 % or
# a width not shorter than the period with their reasons. Run from the repository root.
import pathlib

HELPERS = '''
// A square set by its pulse width (framework_plan.md, Section 126.7): the duty, 0 to 1, that a width `w` in output
// samples (unit "samples") or microseconds ("us") gives at `f` Hz and the output's rate `fs` (d = w f / fs or
// w 1e-6 f), as the gateway sets it; null with no width, or in samples while the rate is not known.
function pulseDuty(w, unit, f, fs) {
    if (!(w > 0) || !(f > 0)) return null;
    const seconds = unit === "us" ? w * 1e-6 : fs > 0 ? w / fs : NaN;
    return Number.isFinite(seconds) ? seconds * f : null;
}
// Why a wave's duty or pulse width cannot be sent, or "": a square with a width needs it shorter than the period; any
// other wave a duty or symmetry strictly between 0 and 100 %, as the engine takes it.
function dutyProblem(kind, shape, dutyPct, w, unit, f, fs) {
    if (kind !== "wave") return "";
    if (Number(shape) === 0 && w > 0) {
        const d = pulseDuty(w, unit, f, fs);
        return d !== null && !(d < 1) ? "The pulse width must be shorter than the period." : "";
    }
    return dutyPct > 0 && dutyPct < 100 ? "" : "The duty or symmetry must lie between 0 and 100 %, both left out.";
}
'''

EDITS = {
    "frontend/web/plot.js": [
        ("// The numbers typed in a list field, separated by spaces, commas or semicolons.\n",
         HELPERS.lstrip("\n") + "// The numbers typed in a list field, separated by spaces, commas or semicolons.\n"),
    ],
    "frontend/web/generator.js": [
        ('                       "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal",\n'
         '                       "t-freq", "t-level", "t-volts",\n',
         '                       "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal",\n'
         '                       "d-pwidth", "d-punit", "t-freq", "t-level", "t-volts",\n'),
        ('    follow("d-signal", MT_SIGNALS[s.signal] ? s.signal : "");\n',
         '    follow("d-signal", MT_SIGNALS[s.signal] ? s.signal : "");\n'
         '    follow("d-pwidth", s.pulse_width > 0 ? s.pulse_width : "");\n'
         '    follow("d-punit", s.pulse_unit === "us" ? "us" : "samples");\n'
         '    pulseFields();\n'),
        ('    sourceUnitLabels();\n    keepInside($("src-dialog"));  // a kind with more fields can take the dialog past the '
         "window's bottom\n}\n",
         '    sourceUnitLabels();\n    pulseFields();\n    keepInside($("src-dialog"));  // a kind with more fields can take '
         "the dialog past the window's bottom\n}\n\n"
         "// A square set by its pulse width (Section 126.7): the width and its unit apply to the square alone, and while a\n"
         "// width is set the duty field shows the duty it gives, as the gateway will set it, and takes no typing.\n"
         "function pulseFields() {\n"
         '    const square = $("d-kind").value === "wave" && Number($("d-shape").value) === 0;\n'
         '    for (const id of ["d-pwidth", "d-punit"]) put($(id), "disabled", !square);\n'
         '    const w = num("d-pwidth", 0), byWidth = square && w > 0;\n'
         '    put($("d-duty"), "disabled", byWidth);\n'
         "    if (!byWidth) return;\n"
         '    const d = pulseDuty(w, $("d-punit").value, num("d-freq", 0), outputRateKnown());\n'
         '    if (d !== null && d > 0 && d < 1) put($("d-duty"), "value", String(+(d * 100).toPrecision(6)));\n'
         "}\n"),
        ("function dialogOk() {\n    if (!fieldNote(\"d-msg\", badFields(DIALOG_NUM))) return false;\n",
         "function dialogOk() {\n    if (!fieldNote(\"d-msg\", badFields(DIALOG_NUM))) return false;\n"
         '    const why = dutyProblem($("d-kind").value, $("d-shape").value, num("d-duty", NaN), num("d-pwidth", 0),\n'
         '                            $("d-punit").value, num("d-freq", 0), outputRateKnown());\n'
         "    if (why) {  // the duty's ends and a width not shorter than the period (Section 126.7)\n"
         '        $("d-msg").textContent = why;\n'
         '        $("d-msg").className = "small status-error";\n'
         "        return false;\n"
         "    }\n"),
        ('            ramp_ms: num("d-ramp", 10), tones, signal, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0),\n',
         '            ramp_ms: num("d-ramp", 10), tones, signal, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0),\n'
         '            pulse_width: num("d-pwidth", 0) > 0 ? num("d-pwidth", 0) : 0, pulse_unit: $("d-punit").value,\n'),
        (' "d-ring", "d-input", "d-gain",\n',
         ' "d-ring", "d-input", "d-gain", "d-pwidth", "d-punit",\n'),
        ('$("d-signal").addEventListener("change", () => {\n',
         "// the duty a pulse width gives, shown as it is typed and when the frequency, the unit or the shape changes\n"
         'for (const id of ["d-pwidth", "d-punit", "d-freq", "d-shape"]) $(id).addEventListener("input", pulseFields);\n'
         '$("d-shape").addEventListener("change", pulseFields);\n'
         '$("d-signal").addEventListener("change", () => {\n'),
    ],
    "frontend/web/app.js": [
        ('                       "src-tones", "src-tone-db", "src-signal"];\n',
         '                       "src-tones", "src-tone-db", "src-signal", "src-pwidth", "src-punit"];\n'),
        ('    follow("src-signal", MT_SIGNALS[s.signal] ? s.signal : "");\n',
         '    follow("src-signal", MT_SIGNALS[s.signal] ? s.signal : "");\n'
         '    follow("src-pwidth", s.pulse_width > 0 ? s.pulse_width : "");\n'
         '    follow("src-punit", s.pulse_unit === "us" ? "us" : "samples");\n'),
        ("    if (lab) lab.textContent = sourceLevelLabel($(\"src-kind\").value);\n}\n",
         "    if (lab) lab.textContent = sourceLevelLabel($(\"src-kind\").value);\n    pulseFields();\n}\n\n"
         "// A square set by its pulse width (framework_plan.md, Section 126.7): the width and its unit apply to the square\n"
         "// alone, and while a width is set the duty field shows the duty it gives, as the gateway will set it, and takes no\n"
         "// typing.\n"
         "const outputRateNow = () => (state && state.output && state.output.rate > 0 ? state.output.rate : 0);\n"
         "function pulseFields() {\n"
         '    const square = $("src-kind").value === "wave" && Number($("src-shape").value) === 0;\n'
         '    for (const id of ["src-pwidth", "src-punit"]) $(id).disabled = !square;\n'
         '    const w = num("src-pwidth", 0), byWidth = square && w > 0;\n'
         '    $("src-duty").disabled = byWidth;\n'
         "    if (!byWidth) return;\n"
         '    const d = pulseDuty(w, $("src-punit").value, num("src-freq", 0), outputRateNow());\n'
         '    if (d !== null && d > 0 && d < 1) $("src-duty").value = String(+(d * 100).toPrecision(6));\n'
         "}\n"),
        ('            ramp_ms: num("src-ramp", 10), tones, signal, channels: maskOf("src-outs"),\n',
         '            ramp_ms: num("src-ramp", 10), tones, signal, channels: maskOf("src-outs"),\n'
         '            pulse_width: num("src-pwidth", 0) > 0 ? num("src-pwidth", 0) : 0, pulse_unit: $("src-punit").value,\n'),
        ('    const m = sourceMessage();\n    // The engine reads a mask of 0 as every channel',
         '    const why = dutyProblem($("src-kind").value, $("src-shape").value, num("src-duty", NaN), num("src-pwidth", 0),\n'
         '                            $("src-punit").value, num("src-freq", 0), outputRateNow());\n'
         "    if (why) {  // the duty's ends and a width not shorter than the period (Section 126.7)\n"
         '        actionNote("src-msg", why, "small");\n'
         "        return;\n"
         "    }\n"
         '    const m = sourceMessage();\n    // The engine reads a mask of 0 as every channel'),
        (' "src-tone-db", "src-level",\n',
         ' "src-tone-db", "src-level", "src-pwidth", "src-punit",\n'),
        ('$("src-burst").addEventListener("click", () => {\n',
         "// the duty a pulse width gives, shown as it is typed and when the frequency, the unit or the shape changes\n"
         'for (const id of ["src-pwidth", "src-punit", "src-freq", "src-shape"]) $(id).addEventListener("input", pulseFields);\n'
         '$("src-shape").addEventListener("change", pulseFields);\n'
         '$("src-burst").addEventListener("click", () => {\n'),
    ],
}
for name, pairs in EDITS.items():
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    long = [i + 1 for i, line in enumerate(s.split("\n")) if len(line.rstrip("\r")) > 120]
    print(name, "written")
