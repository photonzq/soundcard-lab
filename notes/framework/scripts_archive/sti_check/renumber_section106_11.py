"""Plan Section 106.11's numbers moved after another session's Section 108 had claimed Eqs. 440-444, Tables 255-260 and
Figures 330-336 first: Eq. 440 -> 445, Tables 255-258 -> 261-264, Figures 330-334 -> 337-341. Applied to Section
106.11 and the paragraph at the end of Section 47 in the plan (and nowhere else in it), to this archive's rows of
sti_check, and to the section's text and scripts in sti_check/. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = ROOT / "notes" / "framework"
HERE = NOTES / "scripts_archive" / "sti_check"
EQ = {440: 445}
TAB = {255: 261, 256: 262, 257: 263, 258: 264}
FIG = {330: 337, 331: 338, 332: 339, 333: 340, 334: 341}


def renum(text):
    def one(m, table):
        n = int(m.group(2))
        return m.group(1) + str(table.get(n, n))

    def pair(m, table):
        a, b = int(m.group(2)), int(m.group(4))
        return m.group(1) + str(table.get(a, a)) + m.group(3) + str(table.get(b, b))

    text = re.sub(r"(Figures\s+)(\d+)(\s+(?:to|and)\s+)(\d+)", lambda m: pair(m, FIG), text)
    text = re.sub(r"(Tables\s+)(\d+)(\s+(?:to|and)\s+)(\d+)", lambda m: pair(m, TAB), text)
    text = re.sub(r"(Figure\s+)(\d+)", lambda m: one(m, FIG), text)
    text = re.sub(r"(Table\s+)(\d+)", lambda m: one(m, TAB), text)
    text = re.sub(r"(Eq\.\s+)(\d+)", lambda m: one(m, EQ), text)
    text = re.sub(r"(\\tag\{)(\d+)", lambda m: one(m, EQ), text)
    return text


plan = NOTES / "framework_plan.md"
s = plan.read_text(encoding="utf-8")
a = s.index("\n### 106.11 ")
b = s.index("\n## 107. ", a)
s = s[:a] + renum(s[a:b]) + s[b:]
c = s.index("**The direct sound is cut at the start of the octave bands")
d = s.index("\n## 48. ", c)
s = s[:c] + renum(s[c:d]) + s[d:]
plan.write_text(s, encoding="utf-8", newline="\n")

readme = NOTES / "scripts_archive" / "README.md"
lines = readme.read_text(encoding="utf-8").split("\n")
mine = ("gen_sti_cross_cases.py", "sti_matlab_cross", "compare_sti_cross.py", "sti_pad_trial.py", "sti_cross_probe.py",
        "sti_cross_cut.py", "room_cut_check.cpp", "room_cut_effect.py", "room_split.py", "fig_sti_cross",
        "section106_11.md", "insert_section106_11.py")
lines = [renum(l) if l.startswith("| `sti_check/") and any(m in l for m in mine) else l for l in lines]
readme.write_text("\n".join(lines), encoding="utf-8", newline="\n")

for name in ("section106_11.md", "fig_sti_cross.py", "fig_sti_cross_fix.py", "insert_section106_11.py",
             "gen_sti_cross_cases.py", "room_cut_effect.py"):
    p = HERE / name
    p.write_text(renum(p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
print("renumbered")
