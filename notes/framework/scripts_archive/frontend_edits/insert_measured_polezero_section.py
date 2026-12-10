"""Inserts Section 34 of ../framework_plan.md (a map of poles and zeros for measured responses) before the References
from a drafted markdown file, and appends the references [GF5] (Tonebench's fit and its delay) and [MP1] to [MP3]
(the fitting methods); keeps the note's line ends and refuses to apply twice.

    python insert_measured_polezero_section.py <repository root> <drafted section.md>"""
import pathlib
import sys

root, draft = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
assert "## 34." not in s, "Section 34 exists already"
section = draft.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"
assert s.count("\n## References\n") == 1
s = s.replace("\n## References\n", "\n" + section + "## References\n")
s = s.rstrip("\n") + "\n" + (
    "- [GF5] breedj, Tonebench - Audio Equipment Analyzer, GitHub repository, commit\n"
    "  `299c2cc5bec9f83b17dea873c3d4487e9863b36f`, read on 10 December 2026: `web/src/response/rationalFit.ts`, lines 20–34\n"
    "  (a pure delay is not rational and comes back as spurious pole-zero pairs; the delay restored before the fit). The\n"
    "  repository states no licence.\n"
    "- [MP1] E. C. Levy, \"Complex-curve fitting\", IRE Transactions on Automatic Control AC-4(1), 37–43 (1959).\n"
    "  https://doi.org/10.1109/TAC.1959.6429401 (the paper's text was not read).\n"
    "- [MP2] C. K. Sanathanan, J. Koerner, \"Transfer function synthesis as a ratio of two complex polynomials\", IEEE\n"
    "  Transactions on Automatic Control 8(1), 56–58 (1963). https://doi.org/10.1109/TAC.1963.1105517 (the paper's text\n"
    "  was not read).\n"
    "- [MP3] B. Gustavsen, A. Semlyen, \"Rational approximation of frequency domain responses by vector fitting\", IEEE\n"
    "  Transactions on Power Delivery 14(3), 1052–1061 (1999). https://doi.org/10.1109/61.772353 (the paper's text was\n"
    "  not read).\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
