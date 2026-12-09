"""Insert the filter on each generator source into the notes: interfaces.md Section 24 before its references, and
framework_plan.md Section 31 before its references, with the section's references appended to the plan's list.

The two section texts are read from Markdown files given on the command line (drafted beside this script's run, not
kept). Each anchor must occur once; a part already applied is skipped, so the script can be run again. The notes keep
the line ends they have in the checkout (CRLF where core.autocrlf is set).
Run:  python insert_gen_filter_sections.py <interfaces_section.md> <plan_section.md>
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = HERE.parent.parent
IFACE = NOTES / "interfaces.md"
PLAN = NOTES / "framework_plan.md"
CRLF, LF = "\r\n", "\n"

PLAN_REFS = """- [GF1] breedj, Tonebench - Audio Equipment Analyzer, GitHub repository, commit
  `299c2cc5bec9f83b17dea873c3d4487e9863b36f` (8 December 2026, version 0.12.1), read on 9 December 2026: `README.md`,
  "Filters in the signal path", and `src/Tonebench.App/Services/StimulusFilter.cs`, lines 1–40. The repository states
  no licence. https://github.com/breedj/tonebench-audio-equipment-analyzer/tree/299c2cc5bec9f83b17dea873c3d4487e9863b36f
- [GF2] IEC 61260-1:2014, Electroacoustics — Octave-band and fractional-octave-band filters — Part 1: Specifications,
  the base-10 mid-band frequencies (the standard's text was not read).
- [GF3] SciPy 1.18, scipy.signal.firwin2: the wanted gain on a mesh of `nfreqs` points, the inverse FFT, the first
  `numtaps` coefficients times a symmetric window; an odd `numtaps` gives a type I linear-phase filter.
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.firwin2.html
"""


def read(p):
    """The text with LF line ends, and whether the file had CRLF."""
    raw = open(p, encoding="utf-8", newline="").read()
    return raw.replace(CRLF, LF), CRLF in raw


def write(p, s, crlf):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s.replace(LF, CRLF) if crlf else s)


def insert_before_refs(text, section, marker):
    if marker in text:
        print("  already there:", marker)
        return text
    anchor = LF + "## References" + LF
    assert text.count(anchor) == 1, text.count(anchor)
    return text.replace(anchor, LF + section.rstrip(LF) + LF + anchor)


def main():
    iface_sec, _ = read(sys.argv[1])
    plan_sec, _ = read(sys.argv[2])
    for s in (iface_sec, plan_sec):
        bad = [c for c in s if ord(c) < 32 and c != LF]
        assert not bad, bad

    t, crlf = read(IFACE)
    t = insert_before_refs(t, iface_sec, "## 24. A filter on each generator source")
    write(IFACE, t, crlf)
    print("interfaces.md: Section 24 in place")

    t, crlf = read(PLAN)
    t = insert_before_refs(t, plan_sec, "## 31. A filter on each generator source")
    if "- [GF1]" not in t:
        t = t.rstrip(LF) + LF + PLAN_REFS
    write(PLAN, t, crlf)
    print("framework_plan.md: Section 31 and references [GF1] to [GF3] in place")


if __name__ == "__main__":
    main()
