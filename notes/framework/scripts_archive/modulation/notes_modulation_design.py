"""Plan Section 100, modulation in the generator (AM, FM and PM), inserted into framework_plan.md; reference [A20]
after [A19]; the [M5] entry naming the Daqarta topics of Table 228; Section 100 named beside the generator's AM and
FM in Section 20's list and in Table 29's row on modulation; and the rows of this folder in scripts_archive/README.md.

The section's text is section100.md beside this script (reflowed by reflow_section100.py). Before inserting, the
script checks that the plan's equations stop at 389, its tables at 227, its figures at 269 and its sections at 99,
so that the section's numbers (Eqs. 390 to 399, Tables 228 to 235, Figures 270 to 274) are free, and that every row of
the section's tables has as many cells as its header.

apply_plan(text) and apply_readme(text) are also used on the committed versions of the two shared files, so that a
commit carries these changes alone (commit_section100.py).

Run:  python notes_modulation_design.py      (edits ../../framework_plan.md and ../README.md in place)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # reflow_section100.py
PLAN = HERE.parent.parent / "framework_plan.md"
README = HERE.parent / "README.md"
SECTION = HERE / "section100.md"

A20 = ("- [A20] F. W. J. Olver et al., eds., NIST Digital Library of Mathematical Functions, Section 10.12, \"Generating\n"
       "  Function and Associated Series\", Eq. 10.12.1, release 1.2.9 of 15 December 2026. https://dlmf.nist.gov/10.12\n")

M5_OLD = ("- [M5] Interstellar Research, Daqarta 12 help, the topics named in Table 29, each at\n"
          "  https://www.daqarta.com/<topic>.htm (read 7 December 2026).\n")
M5_NEW = ("- [M5] Interstellar Research, Daqarta 12 help, the topics named in Table 29 (read 7 December 2026) and in Table\n"
          "  228 (read 19 December 2026), each at https://www.daqarta.com/<topic>.htm.\n")

LIST_OLD = "counted as built are a zoom FFT, AM and FM in the generator, dither on the output,"
LIST_NEW = "counted as built are a zoom FFT, AM and FM in the generator (Section 100), dither on the output,"
ROW_OLD = "AM and FM to build |"
ROW_NEW = "AM and FM to build (Section 100) |"

README_ROWS = """
## Modulation in the generator: AM, FM and PM (`modulation/`, plan Section 100)

| Script | What it did | Status |
|---|---|---|
| `modulation/modulation_design_numbers.py` | Plan Section 100's numbers: the sidebands, peak and rms of AM (Eq. 390); the highest order of a sinusoidal PM or FM above a floor from the Bessel lines (Eq. 393, Table 229); small indices against the small-angle value and jitter as PM (Eq. 394); the band rule at 48 kHz (Eq. 395, Table 230); the shortest Kaiser-windowed Hilbert FIR for a phase-modulating block (Eq. 397, Table 231); the windowed-sinc interpolator of a variable delay (Eq. 398, Table 232); the folding of an unlimited square modulator; FM through a running sum. Output in `../research_records/modulation/modulation_design_numbers.txt` (about a minute). | Historical |
| `modulation/fig_modulation_designs.py` | Plan Figures 270 to 274: a flow diagram for each design of Section 100.7 (a box after the filter box, in each source's settings, a block with a Hilbert FIR, a variable delay) and the user's page layout (flow_style.py, its layout check passing). | Historical |
| `modulation/section100.md` | The text of plan Section 100 as inserted. | Historical |
| `modulation/reflow_section100.py` | Reflows section100.md's paragraphs and list items to 120 characters, never breaking an inline math or code span; the words are unchanged. | Historical |
| `modulation/notes_modulation_design.py` | Inserts plan Section 100 after Section 99, reference [A20] after [A19], the [M5] entry naming Table 228's Daqarta topics, Section 100 beside the generator's AM and FM in Section 20's list and Table 29, and these rows; checks the numbers are free and the tables' cell counts. | Historical |
| `modulation/fix_section100_cites.py` | Section 100's Table 234 cited before its caption and Eq. (399) where it is used, in section100.md (reflowed again) and in the plan, whose Section 100 it replaces with that text. | Historical |
| `modulation/commit_section100.py` | The commit of the section, its figures, its output and these scripts through a temporary index, the plan and this README as the committed versions with these changes alone. | Historical |
"""


def check_free(text):
    tags = [int(x) for x in re.findall(r"\\tag\{(\d+)\}", text)]
    tabs = [int(x) for x in re.findall(r"^\*Table (\d+)\.", text, re.M)]
    figs = [int(x) for x in re.findall(r"^\*Figure (\d+)\.", text, re.M)]
    secs = [int(x) for x in re.findall(r"^## (\d+)\.", text, re.M)]
    state = (max(tags), max(tabs), max(figs), max(secs))
    if state != (389, 227, 269, 99):
        raise SystemExit(f"the plan's numbers moved: equations, tables, figures, sections end at {state}")


def check_tables(section):
    bad = 0
    lines = section.split("\n")
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and re.match(r"\|(---\|)+$", lines[i + 1]):
            n = lines[i].count("|")
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                if lines[j].count("|") != n:
                    print(f"   table row {j + 1}: {lines[j].count('|') - 1} cells, header {n - 1}")
                    bad += 1
                j += 1
            i = j
        else:
            i += 1
    if bad:
        raise SystemExit(f"{bad} table rows with the wrong number of cells")


def reflow_paragraph(text, marker):
    """Reflow the paragraph holding `marker` to 120 characters (reflow_section100.py's rules), its words unchanged."""
    from reflow_section100 import tokens, wrap
    lines = text.split("\n")
    k = next(i for i, ln in enumerate(lines) if marker in ln)
    a = k
    while a > 0 and lines[a - 1].strip():
        a -= 1
    b = k
    while b + 1 < len(lines) and lines[b + 1].strip():
        b += 1
    words = " ".join(lines[a:b + 1])
    new = wrap(tokens(words), "", "")
    if words.split() != " ".join(new).split():
        raise SystemExit("the reflow changed the words")
    return "\n".join(lines[:a] + new + lines[b + 1:])


def once(text, old, new):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"expected one occurrence, found {n}: {old[:70]!r}")
    return text.replace(old, new)


def apply_plan(text, section):
    check_free(text)
    check_tables(section)
    if "## 100. " in text:
        raise SystemExit("Section 100 is already there")
    # [A20] after [A19]'s entry, which ends before the next entry
    m = re.search(r"^- \[A19\] .*?(?=^- \[)", text, re.M | re.S)
    if not m:
        raise SystemExit("[A19] not found")
    text = text[:m.end()] + A20 + text[m.end():]
    text = once(text, M5_OLD, M5_NEW)
    text = once(text, LIST_OLD, LIST_NEW)
    text = reflow_paragraph(text, LIST_NEW)
    text = once(text, ROW_OLD, ROW_NEW)
    if not text.endswith("\n"):
        text += "\n"
    return text + "\n" + section.rstrip("\n") + "\n"


def apply_readme(text):
    if "(`modulation/`, plan Section 100)" in text:
        raise SystemExit("the README rows are already there")
    if not text.endswith("\n"):
        text += "\n"
    return text + README_ROWS


def eol(path):
    """The line ending the checkout gives the file (CRLF where git converts on checkout), kept when writing."""
    return "\r\n" if b"\r\n" in path.read_bytes()[:100000] else "\n"


if __name__ == "__main__":
    section = SECTION.read_text(encoding="utf-8")
    plan = PLAN.read_text(encoding="utf-8")
    new_plan = apply_plan(plan, section)
    readme = README.read_text(encoding="utf-8")
    new_readme = apply_readme(readme)
    PLAN.write_text(new_plan, encoding="utf-8", newline=eol(PLAN))
    README.write_text(new_readme, encoding="utf-8", newline=eol(README))
    print(f"plan: {len(plan.splitlines())} -> {len(new_plan.splitlines())} lines; README: "
          f"{len(readme.splitlines())} -> {len(new_readme.splitlines())} lines")
    sys.exit(0)
