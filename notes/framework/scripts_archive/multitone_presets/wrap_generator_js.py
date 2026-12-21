# Wraps three lines over 120 characters that the multitone change added to frontend/web/generator.js
# (plan Section 123). Run from the repository root.
import pathlib

p = pathlib.Path("frontend/web/generator.js")
s = p.read_text(encoding="utf-8")

edits = [
    ("// shown beside it; for the others (a tone, the sweep, the noises) it gives their rms, K a / sqrt 2. "
     "A square or pulse (isPulse) shows its peak to peak, 2 K a, instead (the user's\n",
     "// shown beside it; for the others (a tone, the sweep, the noises) it gives their rms, K a / sqrt 2. A square or\n"
     "// pulse (isPulse) shows its peak to peak, 2 K a, instead (the user's\n"),
    ('                       "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal", '
     '"t-freq",\n',
     '                       "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-tones", "d-tone-db", "d-signal",\n'
     '                       "t-freq",\n'),
    ('    $(id).addEventListener("input", () => { $("d-signal").value = mtSignalOf($("d-tones").value, '
     '$("d-tone-db").value); });\n',
     '    $(id).addEventListener("input", () => {\n'
     '        $("d-signal").value = mtSignalOf($("d-tones").value, $("d-tone-db").value);\n'
     '    });\n'),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:60]!r}")
    s = s.replace(old, new)

p.write_text(s, encoding="utf-8", newline="")
long_lines = [i + 1 for i, line in enumerate(s.split("\n")) if len(line.rstrip("\r")) > 120]
print("generator.js written; lines over 120:", long_lines)
