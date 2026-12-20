"""Plan Section 106 (the STI design, section106.md) appended at the plan's end, after Section 105; the archive index's
rows for the scripts of Section 106 and the corrected row of sti_aij_a21.m; the git-ignore line for
research_records/sti_check/local/. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent


def rewrite(rel, change):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = change(raw.replace("\r\n", "\n"))
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


def plan(s):
    if "\n## 106. " in s:
        sys.exit("the plan already has a Section 106")
    if "\n## 105. " not in s:
        sys.exit("the plan has no Section 105 to follow")
    mine = {r"\\tag\{(\d+)\}": set(range(433, 438)), r"\*Table (\d+)\.": {248, 249, 250},
            r"!\[Figure (\d+)\]": set(range(308, 319))}
    for pat, nums in mine.items():
        taken = nums & {int(m) for m in re.findall(pat, s)}
        if taken:
            sys.exit(f"the plan already has {pat} {sorted(taken)}: check the numbers before inserting")
    section = (here / "section106.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    return s.rstrip("\n") + "\n\n" + section + "\n"


ROWS = """| `sti_check/sti_design_numbers.py` | Numbers of plan Section 106: the A-weighted sum of Table A.4's speech spectrum, the octave levels of the engine's periodic speech-shaped noise against it, and a Butterworth band-pass's attenuation at the next octave's centre for orders 3 to 8 with the smallest order for 42 dB. | Current |
| `sti_check/fig_sti_design.py` | Figures 308 to 312 and 314 to 318 of plan Section 106: a flow diagram for each way a level reaches the program, each octave filter and each page; the PNGs to `figures/`, the PDFs to the git-ignored `research_records/sti_check/local/`. | Current |
| `sti_check/fig_sti_calibration.py` | Figure 313 of plan Section 106 from Table 249: A-21's STI against one offset of every level. Arguments: the PNG, the PDF. | Current |
| `sti_check/renumber_section106_eqs.py` | Section 106's equations from 431-435 to 433-437 in `section106.md` before it went into the plan, after another session's Section 44.7 took Eqs. 431 and 432. | Historical |
| `sti_check/section106.md` | The text of plan Section 106 as inserted. | Historical |
| `sti_check/insert_section106.py` | Plan Section 106 at the plan's end, these rows and the git-ignore line of `research_records/sti_check/local/`. Argument: the repository root. | Historical |
"""


def readme(s):
    anchor = "| `sti_check/sti_aij_a21.m` |"
    i = s.find(anchor)
    if i < 0 or s.count(anchor) != 1:
        sys.exit("README: the row of sti_aij_a21.m is not there once")
    if "sti_check/section106.md" in s:
        sys.exit("README: the rows are already there")
    old = "and the STI with the masking taken from the speech alone. "
    new = ("the STI with the masking taken from the speech alone, the STI with every level shifted by one offset from "
           "-20 to +40 dB (plan Table 249), and without masking and threshold, without the noise, and of the "
           "response alone. ")
    j = s.index("\n", i)
    row = s[i:j]
    if row.count(old) != 1:
        sys.exit("README: the row of sti_aij_a21.m does not read as expected")
    s = s[:i] + row.replace(old, new) + s[j:]
    j = s.index("\n", i) + 1
    return s[:j] + ROWS + s[j:]


def gitignore(s):
    line = "notes/framework/research_records/sti_check/local/"
    if line in s:
        return s
    anchor = "notes/framework/research_records/corr_lag_limit/local/\n"
    if s.count(anchor) != 1:
        sys.exit(".gitignore: the anchor line is not there once")
    return s.replace(anchor, anchor + line + "\n")


rewrite("notes/framework/framework_plan.md", plan)
rewrite("notes/framework/scripts_archive/README.md", readme)
rewrite(".gitignore", gitignore)
