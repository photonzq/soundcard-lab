"""Inserts plan Section 44.7 (section44_7.md, beside this script), how to record the rate difference with a PLL and a
demodulator on a spare input for a correction outside the program, after Section 44.6 and before Section 45 of
framework_plan.md; points Section 44.6's closing paragraph to it; adds the index rows. Refuses when Eq. 431 or 432 or
Section 44.7 is already in the plan. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
assert "\\tag{431}" not in t and "\\tag{432}" not in t and "### 44.7" not in t and "\\tag{430}" in t
old = "post-processing out of this program. Nothing is designed or built.\n"
assert t.count(old) == 1
t = t.replace(old, "post-processing out of this program. Nothing is designed or built. Section 44.7 sets out how to record what\n"
                   "such a correction needs.\n")
anchor = "\n## 45. The signal-to-noise ratio of a measured frequency response\n"
assert t.count(anchor) == 1
text = (here / "section44_7.md").read_text(encoding="utf-8").rstrip("\n")
t = t.replace(anchor, "\n" + text + "\n" + anchor)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor_row = "| `clock_pll/commit_decision44_6.py` |"
assert r.count(anchor_row) == 1 and "section44_7.md" not in r
end = r.index("\n", r.index(anchor_row)) + 1
r = r[:end] + ("| `clock_pll/section44_7.md` | The text of plan Section 44.7 as inserted. | Historical |\n"
               "| `clock_pll/insert_section44_7.py` | Plan Section 44.7 after Section 44.6, the pointer to it in 44.6, and "
               "these rows. Argument: the repository root. | Historical |\n"
               "| `clock_pll/commit_section44_7.py` | The commit of that change through a temporary index. | Historical |\n") + r[end:]
readme.write_text(r, encoding="utf-8")
print("inserted Section 44.7, the pointer in 44.6 and the index rows")
