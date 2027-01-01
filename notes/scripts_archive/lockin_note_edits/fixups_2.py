"""Historical, applied after fixups_1.py: one long line rewrapped, the calibration sentence and the INST noise range
reworded."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
E = [
    ("""mode, 140.0, 140.7 and 140.6 dB below it. The bound lies above the noise of Table 4 for the inputs alone at every time
constant; the shorted input 1 reads $-158.1$ dBFS of noise at $\\tau = 0.1$ s, 14.0 dB under the bound of $-144.1$ dBFS. An offset adds nothing to the
readings' scatter while it stays steady, but a signal at the reference below the bound cannot be told from the
crosstalk unless the crosstalk itself is read, with the device under test removed, and subtracted.""",
     """mode, 140.0, 140.7 and 140.6 dB below it. The bound lies above the noise of Table 4 for the inputs alone at every time
constant; the shorted input 1 reads $-158.1$ dBFS of noise at $\\tau = 0.1$ s, 14.0 dB under the bound of $-144.1$
dBFS. An offset adds nothing to the readings' scatter while it stays steady, but a signal at the reference below the
bound cannot be told from the crosstalk unless the crosstalk itself is read, with the device under test removed, and
subtracted."""),
    ("""its factors lie 1.70 dB above the tone's on the microphone input, 4.26 dB below on the INST mode and 13.21 dB below
on the line input, so it was not made at these inputs' highest gains, at least not on the line input, and the files do
not record where it was. With its factor the microphone input's noise would read 1.70 dB higher,""",
     """its factors lie 1.70 dB above the tone's on the microphone input, 4.26 dB below on the INST mode and 13.21 dB below
on the line input. On the line input at least it was therefore not made at the highest gain, and the files do not
record where it was made. With its factor the microphone input's noise would read 1.70 dB higher,"""),
    ("""(Section 2), is referred back through the smaller gain. The INST mode lies near 11 nV/√Hz, and the line input between
  33 and 46 nV/√Hz, rising with frequency.""",
     """(Section 2), is referred back through the smaller gain. The INST mode lies at 11 to 12 nV/√Hz, and the line input
  between 33 and 46 nV/√Hz, rising with frequency."""),
]
for old, new in E:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:90]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
