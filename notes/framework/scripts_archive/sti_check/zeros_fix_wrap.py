"""The zeros-before-the-start fix (plan Section 109): its comments and lines wrapped to 120 characters, and the two
checks' header comments naming the new cases. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
EDITS = {
    "gateway/src/sti.cpp": [
        ("// direct sound's band energy lands in them and is counted. 0.3 s, the user's choice, leaves under 1e-9 of the energy\n"
         "// of every octave band-pass; the slowest, the 125 Hz octave's of order 8, after 278 ms (framework_plan.md, Section 109).\n",
         "// direct sound's band energy lands in them and is counted. 0.3 s, the user's choice, leaves under 1e-9 of the\n"
         "// energy of every octave band-pass; the slowest, the 125 Hz octave's of order 8, after 278 ms (framework_plan.md,\n"
         "// Section 109).\n"),
        ("        // time-reversed filtering, so that the filter's own ringing falls before the start (Section 106.5); rev[n .. np)\n"
         "        // stay zero, the silence before the start, where the energy moved ahead of the start is kept at its own times\n",
         "        // time-reversed filtering, so that the filter's own ringing falls before the start (Section 106.5);\n"
         "        // rev[n .. np) stay zero, the silence before the start, where the energy moved ahead of the start is kept\n"
         "        // at its own times\n"),
    ],
    "gateway/src/room_acoustics.cpp": [
        ("// sound's band energy lands in them; it is counted at the start (framework_plan.md, Section 109, Eq. 445, the user's\n"
         "// choices). 0.3 s leaves under 1e-9 of the energy of every octave band-pass of order 3; the slowest, 63 Hz, after 208 ms.\n",
         "// sound's band energy lands in them; it is counted at the start (framework_plan.md, Section 109, Eq. 445, the\n"
         "// user's choices). 0.3 s leaves under 1e-9 of the energy of every octave band-pass of order 3; the slowest, 63 Hz,\n"
         "// after 208 ms.\n"),
    ],
    "gateway/checks/room_acoustics_check.cpp": [
        ('    std::printf("the direct sound counted in the octaves: its energy equal to the reverberation\'s (plan Section 109)\\n");\n',
         '    std::printf("the direct sound counted in the octaves: its energy equal to the reverberation\'s "\n'
         '                "(plan Section 109)\\n");\n'),
        ("// ends before the noise; a full impulse with a direct sound: its start, its octave bands, each with the room's T, and\n"
         "// a sweep's end at the tail; the message's fields;",
         "// ends before the noise; a full impulse with a direct sound: its start, its octave bands, each with the room's T, and\n"
         "// a sweep's end at the tail; a direct sound as strong as the reverberation, counted in every octave's D50 as in the\n"
         "// broadband's (plan Section 109); the message's fields;"),
    ],
    "gateway/checks/sti_check.cpp": [
        ('                    std::snprintf(name, sizeof(name),\n'
         '                                  "octave %d, F = %.2f Hz: the pair\'s transfer, one spike\'s x |cos(pi F tau)|", k + 1, f);\n',
         '                    std::snprintf(name, sizeof(name),\n'
         '                                  "octave %d, F = %.2f Hz: the pair\'s transfer, one spike\'s x |cos(pi F tau)|",\n'
         '                                  k + 1, f);\n'),
        ("// Step 3; a decaying noise impulse against the closed form; A-21's impulse response",
         "// Step 3; a decaying noise impulse against the closed form; two equal spikes against one, the direct sound counted\n"
         "// (Section 109); A-21's impulse response"),
    ],
}
for rel, pairs in EDITS.items():
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: {s.count(old)} matches for {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")
    long = [i + 1 for i, l in enumerate(s.split("\n")) if len(l) > 120]
    print(rel, "lines over 120:", long[:12])
