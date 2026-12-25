"""One-off edit of framework_plan.md: Section 155, the scope's trace between and around its samples and the Meters
page's true peaks (the text in section_155.md beside this script), appended after the plan's last section; and the
reference [A21], ITU-R BS.1770-4, after [A20] in the plan's reference list. Refuses to run twice, when the plan's last
section is not 154, when [A20] is not where it is expected, and when any of the section's numbers (Eqs. 545 to 553,
Tables 366 to 372, Figures 454 to 466) or [A21] is defined in the plan already.

Argument: the path of framework_plan.md.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

A20_END = "  Function and Associated Series\", Eq. 10.12.1, release 1.2.9 of 15 December 2026. https://dlmf.nist.gov/10.12"
A21 = [
    "- [A21] ITU-R, Recommendation BS.1770-4 (10/2015), \"Algorithms to measure audio programme loudness and true-peak",
    "  audio level\": Annex 2, \"Guidelines for accurate measurement of 'true-peak' level\", printed pages 16 and 17 (the",
    "  stages; 4× over-sampling from 48 to 192 kHz, proportionally less for higher incoming rates; one set of",
    "  coefficients for a 48-tap, 4-phase interpolating FIR; dB TP for meters at an over-sampled rate of at least",
    "  192 kHz); Appendix 1 to Annex 2 (informative), \"Considerations for accurate peak metering of digital audio",
    "  signals\", pages 18 to 21 (peak-sample meters' inconsistent readings, unexpected overloads, and the under-reading",
    "  and beating of tones near integer factors of the sampling frequency, p. 18; the worst under-read",
    "  $20\\log_{10}\\cos(\\pi f_\\mathrm{norm}/n)$, p. 19; its table for over-sampling ratios of 4 to 32, the lower precision",
    "  a display needs, and DC, p. 20; weighting filters, p. 21).",
    "  https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1770-4-201510-S!!PDF-E.pdf",
]


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8", newline="").read()
    if "\n## 155. " in text:
        sys.exit("Section 155 is there already")
    last = text.rfind("\n## ")
    if not text[last:].startswith("\n## 154. "):
        sys.exit("the plan's last section is not 154")
    if "- [A21] " in text:
        sys.exit("[A21] is there already")
    taken = [f"Eq. {n}" for n in range(545, 554) if f"\\tag{{{n}}}" in text]
    taken += [f"Table {n}" for n in range(366, 373) if re.search(rf"^\s*\*Table {n}\.", text, re.M)]
    taken += [f"Figure {n}" for n in range(454, 467) if re.search(rf"^\s*\*Figure {n}\.", text, re.M)]
    if taken:
        sys.exit("numbers defined in the plan already: " + ", ".join(taken))
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    at = [i for i, s in enumerate(lines) if s == A20_END]
    if len(at) != 1 or not lines[at[0] - 1].startswith("- [A20] "):
        sys.exit("[A20]'s last line not found once")
    lines[at[0] + 1:at[0] + 1] = A21
    text = nl.join(lines)
    body = (HERE / "section_155.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n").replace("\n", nl)
    text = text.rstrip("\r\n") + nl + nl + body + nl
    open(path, "w", encoding="utf-8", newline="").write(text)
    print("[A21] inserted after line", at[0] + 1, "; appended Section 155,", len(body), "characters")


if __name__ == "__main__":
    main()
