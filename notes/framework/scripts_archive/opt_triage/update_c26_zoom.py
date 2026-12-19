"""performance_review.md, "Suggested optimizations", C26: the outcome of the zoom spectrum's four remarks as the session
building the zoom set them against its build in plan Section 99.13 (commit da960084): the half-band's wording corrected,
the record in progress transformed again at every update (left to the user), the complex spectrum met by two real
transforms, no sliding DFT. Updates the claims table's row, the subsection and the paragraph on what is left for a
decision. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
p = root / "notes/framework/performance_review.md"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

pairs = [
    ("| the half-band wording holds | passed to the zoom spectrum's session |",
     "| holds: the half-band's wording, and a transform the zoom repeats | wording corrected (da960084); the repeat "
     "left to the user (plan Section 99.13) |"),
    ("""### The zoom spectrum's remarks went to the session building it (C26)

The review's four remarks on the zoom spectrum (plan Section 99) are to transform only when a new decimated sample
arrives, to use a complex transform that keeps the complex DC bin, to correct the half-band's description, and to leave
the sliding DFT for later. The half-band remark holds: a half-band filter's taps are zero at even, nonzero distances
from the centre, while plan Section 99.4 and the docstring of `zoom_design_numbers.py` say odd. All four were passed to
the session building the zoom spectrum, which owns Section 99; the wording is not corrected yet.""",
     """### The zoom spectrum's remarks: one correction, one repeated transform left to the user, two already met (C26)

The review's four remarks on the zoom spectrum (plan Section 99) are to transform only when a new decimated sample
arrives, to use a complex transform that keeps the complex DC bin, to correct the half-band's description, and to leave
the sliding DFT for later. They went to the session building the zoom, which set each against its build in plan Section
99.13 (commit da960084). The half-band remark holds: a half-band filter's taps are zero at even, nonzero distances from
the centre, and plan Section 99.4 and the description in `zoom_design_numbers.py` said odd; both are corrected, and the
code and its counts were right. The first remark holds for the record in progress only. Each completed record is
transformed once, under a window computed once when the zoom is set, but the record in progress gets its window and two
real transforms again at every update, also when no output has arrived. An output arrives every
$T_\\mathrm{out} = 2^m/f_s$, so at the update rate $r$ the same work is repeated about $r\\,T_\\mathrm{out}$ times per
output: at $m = 20$ and 48 kHz, $T_\\mathrm{out} = 2^{20}/48\\,000\\ \\mathrm{Hz} = 21.8$ s, and at the default 3 Hz that
is $3\\ \\mathrm{Hz} \\times 21.8\\ \\mathrm{s} = 66$ times. Keeping that record's line powers while its reset count, its
first output and its number of outputs stay the same would remove the repeats without changing anything shown; it is a
change to the engine, left to the user. The complex transform is met in substance: the record's real and imaginary
parts go through two real transforms, which is exact, uses the existing plans and wisdom, and costs about one complex
transform, and no mean is removed, so the centre line keeps the carrier. There is no sliding DFT."""),
    ("""(found with C7). The half-band's wording in plan Section 99.4 (C26) is with the session building the zoom spectrum.""",
     """(found with C7). The half-band's wording (C26) is corrected in plan Section 99.4 (da960084); the zoom's repeated
transform of the record in progress, 66 times per output at $m = 20$ and the default 3 Hz (plan Section 99.13), is an
engine change that also waits for the user."""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("performance_review.md: C26 updated")
