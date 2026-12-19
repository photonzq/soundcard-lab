"""One-off edit of notes/framework/interfaces.md for plan Section 95.11: the `read` action's reply and the state's
`reading` gain the standard error of the averaged reading. Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/interfaces.md"
t = p.read_text(encoding="utf-8")
pairs = [
    ('and clipped when any block clipped; the reply adds ", the mean of N readings of 1 s". Refused with',
     'and clipped when any block clipped; the reply adds ", the mean of N readings of 1 s", and for $N \\ge 2$ ", '
     'standard error E ppm": the standard error of the mean relative to it, $s/(\\sqrt{N}\\,\\bar{x})$ with $s$ the '
     'sample standard deviation of the blocks\' $x_\\mathrm{rms}$ (plan Section 95.10, Eq. 387), in ppm to two '
     'significant digits, whole from 99.5 ppm up, "less than 0.001" below 0.001 ppm. Refused with'),
    ('`clipped`, `averages` (the blocks averaged, 1 for one) and `at`)',
     '`clipped`, `averages` (the blocks averaged, 1 for one), `std_error` (the relative standard error of the mean of '
     'Eq. 387, a fraction, not ppm; null for one block) and `at`)'),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8")
print("interfaces.md edited")
