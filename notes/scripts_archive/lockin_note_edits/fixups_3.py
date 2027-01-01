"""Historical, applied after fixups_2.py: two paragraphs rewrapped. One more rewrap of Section 3's reserve paragraph
followed by hand."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
E = [
    ("""  (Section 2), is referred back through the smaller gain. The INST mode lies at 11 to 12 nV/√Hz, and the line input
  between 33 and 46 nV/√Hz, rising with frequency. The INST mode's shorted spectrum also carries small lines at multiples of
  8 kHz from 32 to 72 kHz, 6 to 9 dB above its floor, whose cause was not examined.""",
     """  (Section 2), is referred back through the smaller gain. The INST mode lies at 11 to 12 nV/√Hz, and the line input
  between 33 and 46 nV/√Hz, rising with frequency. The INST mode's shorted spectrum also carries small lines at
  multiples of 8 kHz from 32 to 72 kHz, 6 to 9 dB above its floor, whose cause was not examined."""),
    ("""0.6 dB at the tone's frequency and 0.1 dB, nothing distinct, at the second harmonic; its INST mode 0.9 dB at the tone's
frequency and 0.1 dB at the second harmonic. The note does not subtract the
floor from these lines to estimate them. It takes the highest bin within 2 bins of each line's place as an upper bound
on the crosstalk there, with the bin's noise counted as crosstalk: a line within 1.5 bins of that place has a bin
within half a bin of it, where the flat top reads the line's level within 0.01 dB, and no bin reads a line higher than
that. The bounds are""",
     """0.6 dB at the tone's frequency and 0.1 dB, nothing distinct, at the second harmonic; its INST mode 0.9 dB at the
tone's frequency and 0.1 dB at the second harmonic. The note does not subtract the floor from these lines to estimate
them. It takes the highest bin within 2 bins of each line's place as an upper bound on the crosstalk there, with the
bin's noise counted as crosstalk: a line within 1.5 bins of that place has a bin within half a bin of it, where the
flat top reads the line's level within 0.01 dB, and no bin reads a line higher than that. The bounds are"""),
]
for old, new in E:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:90]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
