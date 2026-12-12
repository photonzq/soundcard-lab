r"""framework_plan.md, Section 43, after sweepharm_plan.py: two inline equations rewrapped so that neither crosses a
line (the previewers' rule), the Distortion plot's own Save CSV named, and the early mention of Figure 119 dropped, so that the figures are first cited in
their order (116 to 118 by the designs, 119 by the prototype). Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("dBc and the THD, the harmonics read and those cut, and the windows; the page's Save CSV writes them beside the gated\n"
     "response.",
     "dBc and the THD, the harmonics read and those cut, and the windows; the Distortion plot's own Save CSV writes them,\n"
     "since their frequencies are not the gated response's."),
    ("\nis whole [A5, p. 6; A6, equations 10 and 33]. Figure 119 shows them for a simulated device.",
     "\nis whole [A5, p. 6; A6, equations 10 and 33]."),
    ("With the input filter on, each level is corrected by the filter at both frequencies, $\\mathrm{HD}_k\n"
     "\\lvert F(f)\\rvert / \\lvert F(kf)\\rvert$, with $F$",
     "With the input filter on, each level is corrected by the filter at both frequencies,\n"
     "$\\mathrm{HD}_k \\lvert F(f)\\rvert / \\lvert F(kf)\\rvert$, with $F$"),
    ("For the page's default sweep, 2 s from 100 Hz to 10 kHz, Eq. (143) gives $n = \\mathrm{round}(100 \\times 2 / \\ln 100)\n"
     "= 43$ cycles",
     "For the page's default sweep, 2 s from 100 Hz to 10 kHz, Eq. (143) gives\n"
     "$n = \\mathrm{round}(100 \\times 2 / \\ln 100) = 43$ cycles"),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:60]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited")
