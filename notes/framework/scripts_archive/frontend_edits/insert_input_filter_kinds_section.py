"""Inserts Section 32 of ../framework_plan.md (more kinds of filter on the input: how the input filter works, what the
generator's filter adds, the engine's needs, the readers, the shared editor, the map of poles and zeros, the decisions)
before the References from a drafted markdown file, and appends the reference [GF4] (Tonebench's pole-zero map) after
[GF3]; keeps the note's line ends and refuses to apply twice.

    python insert_input_filter_kinds_section.py <repository root> <drafted section.md>"""
import pathlib
import sys

root, draft = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
assert "## 32." not in s, "Section 32 exists already"
section = draft.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"
assert s.count("\n## References\n") == 1
s = s.replace("\n## References\n", "\n" + section + "## References\n")
gf3_end = "  https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.firwin2.html\n"
assert s.count(gf3_end) == 1
s = s.replace(gf3_end, gf3_end + (
    "- [GF4] breedj, Tonebench - Audio Equipment Analyzer, GitHub repository, commit\n"
    "  `299c2cc5bec9f83b17dea873c3d4487e9863b36f`, read on 9 December 2026: `web/src/manual/pages/views/PoleZeroViewPage.vue`,\n"
    "  lines 59–160 (the pole–zero map of the frequency-response and stepped-sine screens: axes in hertz on one scale, the\n"
    "  radius setting, the half-planes), and `web/src/response/rationalFit.ts`, lines 4–24 (the fit: Levy's linear least\n"
    "  squares with Sanathanan–Koerner reweighting, the frequency normalised by the band's geometric mean, a\n"
    "  continuous-time model). The repository states no licence.\n"))
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
