# Tidies the multitone change in frontend/web/generator.js (plan Section 123): refills the comment and the two lists
# that wrap_generator_js.py broke at 120 characters, and sends a signal's name only with a multitone. Run from the
# repository root.
import pathlib

p = pathlib.Path("frontend/web/generator.js")
s = p.read_text(encoding="utf-8")

edits = [
    ("// shown beside it; for the others (a tone, the sweep, the noises) it gives their rms, K a / sqrt 2. A square or\n"
     "// pulse (isPulse) shows its peak to peak, 2 K a, instead (the user's\n"
     "// decision): the engine's pulse of duty d runs from -2ad to 2a(1 - d), so K a is half its peak to peak and its true\n"
     "// peak depends on the duty.\n",
     "// shown beside it; for the others (a tone, the sweep, the noises) it gives their rms, K a / sqrt 2. A square or\n"
     "// pulse (isPulse) shows its peak to peak, 2 K a, instead (the user's decision): the engine's pulse of duty d runs\n"
     "// from -2ad to 2a(1 - d), so K a is half its peak to peak and its true peak depends on the duty.\n"),
    ('                       "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal",\n'
     '                       "t-freq",\n'
     '                       "t-level", "t-volts",\n',
     '                       "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal",\n'
     '                       "t-freq", "t-level", "t-volts",\n'),
    ('["d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-tones", "d-tone-db", "d-level",\n'
     ' "d-value", "d-duty",\n'
     ' "d-phase", "d-length", "d-fade", "d-repeat", "d-period", "d-order", "d-seed", "d-ramp", "d-ring", "d-input", '
     '"d-gain",\n',
     '["d-shape", "d-sweep", "d-dist", "d-colour", "d-phases", "d-freq", "d-freq2", "d-tones", "d-tone-db", "d-level",\n'
     ' "d-value", "d-duty", "d-phase", "d-length", "d-fade", "d-repeat", "d-period", "d-order", "d-seed", "d-ramp",\n'
     ' "d-ring", "d-input", "d-gain",\n'),
    ("    // a multitone: each tone's level from Tone levels and the level, the peak of the tones' sum (Section 123); the\n"
     "    // signal the list shows, if the fields still hold it\n"
     '    const signal = $("d-signal").value && mtSignalOf($("d-tones").value, $("d-tone-db").value) === '
     '$("d-signal").value ?\n'
     '        $("d-signal").value : "";\n',
     "    // a multitone: each tone's level from Tone levels and the level, the peak of the tones' sum (Section 123); the\n"
     "    // signal the list shows, if the fields still hold it\n"
     '    const shown = $("d-signal").value;\n'
     '    const signal = kind === "multitone" && shown && mtSignalOf($("d-tones").value, $("d-tone-db").value) === shown ?\n'
     '        shown : "";\n'),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)

p.write_text(s, encoding="utf-8", newline="")
print("generator.js tidied")
