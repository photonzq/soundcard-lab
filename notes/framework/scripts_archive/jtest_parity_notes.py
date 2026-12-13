"""Plan Section 20 after the file playback and the J-test (Section 48): the counts (52 built, 1 in the engine, 14 to
build, from parity_data.py), the generator's list, the next items without the J-test, Table 29's row for dither and
test signals (built in part: the J-test; dither left), and Figure 17's caption. Each replaced text must occur once.
Run from the repository's root: python jtest_parity_notes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
PLAN = ROOT / "notes/framework/framework_plan.md"
s = PLAN.read_text(encoding="utf-8")
pairs = [
    ("""short arbitrary
waveforms (Section 48) and loudspeaker Thiele–Small parameters (Section 49): built and offered to the user""",
     """short arbitrary
waveforms, file playback from disk and the J-test (Section 48) and loudspeaker Thiele–Small parameters (Section 49):
built and offered to the user"""),
    ("""Of the 67 features, 51 are built and offered to the user.""",
     """Of the 67 features, 52 are built and offered to the user."""),
    ("""waveforms and noise, sweeps, multitones and periodic noise, maximum-length sequences, short arbitrary waveforms from
files, recordings, text or presets (Section 48), bursts and a tone locked to an
FFT bin.""",
     """waveforms and noise, sweeps, multitones and periodic noise, maximum-length sequences, short arbitrary waveforms from
files, recordings, text or presets (Section 48), long files and recordings played from disk with two or more files
kept sample-aligned (Section 48.2), the J-test in 16 and 24 bits (Section 48.3), bursts and a tone locked to an FFT
bin."""),
    ("""The remaining 15 are still to build.""", """The remaining 14 are still to build."""),
    ("""then long-term logging with alarms (9.5), limit lines with pass or fail (7.0), the dither, J-test and jitter signals
(6.5, three and a half of the four surveyed in full), the decay views of a response (6.5) and automated test runs with
reports (6.0).""",
     """then long-term logging with alarms (9.5), limit lines with pass or fail (7.0), the decay views of a response (6.5)
and automated test runs with reports (6.0)."""),
    ("""short arbitrary waveforms are built (Section 48), with the streaming playback ring for long files
planned in Section 48.2.""",
     """short arbitrary waveforms, file playback from disk and the J-test are built (Section 48)."""),
    ("""The J-test and dither signals are a
new kind of source in the generator.""",
     """Dither, the part of the
test signals' row still open, belongs to the output's conversion to the device's word length."""),
    ("""The remaining parts of rows counted as built are a zoom FFT, AM and FM in the
generator,""",
     """The remaining parts of rows counted as built are a zoom FFT, AM and FM in the
generator, dither on the output,"""),
    ("""REW, J-test [M6, siggen.html] | To build | `src/generator.cpp` |""",
     """REW, J-test [M6, siggen.html] | Built in part: the J-test, 16 and 24 bit, exact at its word length (Section 48.3); dither on the output to build | `gateway/src/arb_table.cpp` (the presets), the short tables of Section 48.1 |"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        raise SystemExit(f"expected one occurrence of:\n{a}")
    s = s.replace(a, b)
PLAN.write_text(s, encoding="utf-8")
print("plan Section 20 updated")
