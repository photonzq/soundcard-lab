"""Plan Section 106.11 (the STI cross-checked against MATLAB) moved to the plan's end as Section 109, after Section 108,
so that its Eq. 445, Tables 261 to 264 and Figures 337 to 341 come after Section 107's and Section 108's numbers in
reading order (Section 106.11 stood inside Section 106, before them). The references to Section 106.11 in the plan
(Section 47's paragraph, Section 106.10's checks), in interfaces.md Sections 13.4 and 13.6, in this archive's rows and
in the cross-check's scripts become Section 109; the text as first inserted (section106_11.md) and the scripts that
inserted and renumbered it stay as they were, as records. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = ROOT / "notes" / "framework"
HERE = NOTES / "scripts_archive" / "sti_check"
OLD_HEAD = "### 106.11 The cross-check against MATLAB on synthetic responses: the direct sound is cut at the start\n"
NEW_HEAD = "## 109. The STI cross-checked against MATLAB on synthetic responses: the direct sound is cut at the start\n"

plan = NOTES / "framework_plan.md"
s = plan.read_text(encoding="utf-8")
a = s.index("\n" + OLD_HEAD)
b = s.index("\n## 107. ", a)
block = s[a + 1:b]                       # from the heading to the blank line before Section 107
if "106.11" in block.replace(OLD_HEAD, ""):
    sys.exit("the block refers to 106.11 itself")
s = s[:a] + s[b:]
s = s.rstrip("\n") + "\n\n" + block.replace(OLD_HEAD, NEW_HEAD).rstrip("\n") + "\n"
if s.count("Section 106.11") != 3:
    sys.exit(f"plan: {s.count('Section 106.11')} references to Section 106.11, 3 expected")
s = s.replace("Section 106.11", "Section 109")
plan.write_text(s, encoding="utf-8", newline="\n")

inter = NOTES / "interfaces.md"
t = inter.read_text(encoding="utf-8")
if t.count("Section 106.11") != 2:
    sys.exit(f"interfaces.md: {t.count('Section 106.11')} references, 2 expected")
inter.write_text(t.replace("Section 106.11", "Section 109"), encoding="utf-8", newline="\n")

readme = NOTES / "scripts_archive" / "README.md"
lines = readme.read_text(encoding="utf-8").split("\n")
out = []
for line in lines:
    if line.startswith("| `sti_check/section106_11.md` |"):
        line = line.replace("The text of plan Section 106.11 as inserted.",
                            "The text of plan Section 106.11 as inserted, before it moved to Section 109.")
    elif line.startswith("| `sti_check/insert_section106_11.py` |") or line.startswith(
            "| `sti_check/renumber_section106_11.py` |"):
        pass
    elif line.startswith("| `sti_check/"):
        line = line.replace("plan Section 106.11", "plan Section 109")
    out.append(line)
    if line.startswith("| `sti_check/insert_section106_11.py` |"):
        out.append("| `sti_check/move_section106_11_to_109.py` | Plan Section 106.11 moved to the plan's end as "
                   "Section 109, after Section 108, so that its numbers run in reading order; the references to it in "
                   "the plan, interfaces.md, these rows and the cross-check's scripts. Argument: the repository root. "
                   "| Historical |")
readme.write_text("\n".join(out), encoding="utf-8", newline="\n")

for name in ("gen_sti_cross_cases.py", "sti_matlab_cross.m", "sti_matlab_cross.cpp", "compare_sti_cross.py",
             "sti_pad_trial.py", "sti_cross_probe.py", "sti_cross_cut.py", "room_cut_check.cpp", "room_cut_effect.py",
             "room_split.py", "fig_sti_cross.py", "fig_sti_cross_fix.py"):
    p = HERE / name
    p.write_text(p.read_text(encoding="utf-8").replace("Section 106.11", "Section 109"), encoding="utf-8",
                 newline="\n")
print("moved")
