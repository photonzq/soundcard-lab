"""Plan Section 108, automatic refinement of a stepped sine on the FRA and Sweeps pages (the HP 3563A's auto
resolution), appended at the plan's end; reference [H14], the 3563A's operating manual, after [H13]; Section 108 named in
Table 29's row on the stepped sine with automatic resolution; and this folder's rows in scripts_archive/README.md.

The section's text is section108.md beside this script (reflowed by ../modulation/reflow_section100.py). Before
inserting, the script checks that Section 108 is not there, that Section 107 is the plan's last section, that none of
the section's numbers (Eqs. 440 to 444, Tables 255 to 260, Figures 330 to 336) is already used, and that every row of
its tables has as many cells as its header.

apply_plan(text) and apply_readme(text) are also used on the committed versions of the two shared files, so that a
commit carries these changes alone (commit_section108.py); other sessions' uncommitted edits in the working files are
kept as they are.

Run:  python notes_refinement_design.py      (edits ../../framework_plan.md and ../README.md in place)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent.parent / "framework_plan.md"
README = HERE.parent / "README.md"
SECTION = HERE / "section108.md"

H14 = ("- [H14] Hewlett-Packard, HP 3563A Control Systems Analyzer Operating Manual, Volume I, 03563-90000, February\n"
       "  1990, chapter 5, \"Using the Swept Sine Mode\": auto gain pp. 5-10 to 5-11 (Figure 5-4), auto resolution p. 5-29\n"
       "  (Figure 5-12), read from a scanned copy.\n"
       "  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V1%20Feb90.pdf\n")

ROW_OLD = ("| Stepped sine with automatic resolution or level | Partly STEPS, a level search at each frequency [M3, §3.4, "
           "pp. 48–50]; partly REW, finer level steps near a distortion limit [M6, spectrum.html] | To build | "
           "`src/fra_run.cpp` |")
ROW_NEW = ("| Stepped sine with automatic resolution or level | Partly STEPS, a level search at each frequency [M3, §3.4, "
           "pp. 48–50]; partly REW, finer level steps near a distortion limit [M6, spectrum.html] | To build | "
           "`src/fra_run.cpp`; the resolution designed in Section 108 |")

README_ROWS = """
## Automatic refinement of a stepped sine, the HP 3563A's auto resolution (`auto_refinement/`, plan Section 108)

| Script | What it did | Status |
|---|---|---|
| `auto_refinement/refinement_numbers.py` | Plan Section 108's numbers: the 3563A's test (Eq. 440) on the FRA page's default grid with each feature at 64 positions across one interval (Table 255), the threshold's cases (Table 256), four tests (magnitude, phase, trend, an extreme between two points; Eqs. 441 to 443, Table 257), and the noise margin from the FRA's SNR (Eq. 444, Table 258). Output in `../research_records/auto_refinement/refinement_numbers.txt`. | Historical |
| `auto_refinement/fig_refinement.py` | Plan Figures 330 to 336: the resonance and the notch with the points the rule adds (plots), the rule, and a flow diagram for each design of Section 108.6 (flow_style.py, its layout check passing). | Historical |
| `auto_refinement/section108.md` | The text of plan Section 108 as inserted. | Historical |
| `auto_refinement/notes_refinement_design.py` | Appends plan Section 108, reference [H14] after [H13], Section 108 named in Table 29's row, and these rows; checks the section's numbers are free and its tables' cell counts. | Historical |
| `auto_refinement/commit_section108.py` | The commit of the section, its figures, its output and these scripts through a temporary index, the plan and this README as the committed versions with these changes alone. | Historical |
"""


def check_free(text, section):
    for n in range(440, 445):
        if f"\\tag{{{n}}}" in text:
            raise SystemExit(f"Eq. {n} is already used")
    for n in range(255, 261):
        if re.search(rf"^\*Table {n}\.", text, re.M):
            raise SystemExit(f"Table {n} is already used")
    for n in range(330, 337):
        if re.search(rf"^\*Figure {n}\.", text, re.M):
            raise SystemExit(f"Figure {n} is already used")
    secs = [int(x) for x in re.findall(r"^## (\d+)\.", text, re.M)]
    if max(secs) != 107 or "## 108." in text:
        raise SystemExit(f"the plan's last section is {max(secs)}, or Section 108 is already there")
    own = (sorted(int(x) for x in re.findall(r"\\tag\{(\d+)\}", section)),
           sorted(int(x) for x in re.findall(r"^\*Table (\d+)\.", section, re.M)),
           sorted(int(x) for x in re.findall(r"^\*Figure (\d+)\.", section, re.M)))
    if own != (list(range(440, 445)), list(range(255, 261)), list(range(330, 337))):
        raise SystemExit(f"the section's own numbers are not the ones claimed: {own}")


def check_tables(section):
    lines = section.split("\n")
    bad = 0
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


def once(text, old, new):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"expected one occurrence, found {n}: {old[:70]!r}")
    return text.replace(old, new)


def apply_plan(text, section):
    check_free(text, section)
    check_tables(section)
    m = re.search(r"^- \[H13\] .*?(?=^- \[)", text, re.M | re.S)
    if not m:
        raise SystemExit("[H13] not found")
    text = text[:m.end()] + H14 + text[m.end():]
    text = once(text, ROW_OLD, ROW_NEW)
    if not text.endswith("\n"):
        text += "\n"
    return text + "\n" + section.rstrip("\n") + "\n"


def apply_readme(text):
    if "(`auto_refinement/`, plan Section 108)" in text:
        raise SystemExit("the README rows are already there")
    if not text.endswith("\n"):
        text += "\n"
    return text + README_ROWS


def eol(path):
    return "\r\n" if b"\r\n" in path.read_bytes()[:100000] else "\n"


if __name__ == "__main__":
    section = SECTION.read_text(encoding="utf-8")
    plan = PLAN.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    new_plan = apply_plan(plan, section)
    new_readme = apply_readme(readme)
    PLAN.write_text(new_plan, encoding="utf-8", newline=eol(PLAN))
    README.write_text(new_readme, encoding="utf-8", newline=eol(README))
    print(f"plan: {len(plan.splitlines())} -> {len(new_plan.splitlines())} lines; README: "
          f"{len(readme.splitlines())} -> {len(new_readme.splitlines())} lines")
