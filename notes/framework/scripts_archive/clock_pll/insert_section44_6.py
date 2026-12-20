"""Inserts plan Section 44.6 (section44_6.md, beside this script), a rate difference between a playback and a capture
device treated as a PLL problem, after Section 44.5 and before Section 45 of framework_plan.md, and the scripts
archive's index rows. Refuses when Eq. 429 or Section 44.6 is already in the plan. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
assert "\\tag{429}" not in t and "### 44.6" not in t
anchor = "\n## 45. The signal-to-noise ratio of a measured frequency response\n"
assert t.count(anchor) == 1
text = (here / "section44_6.md").read_text(encoding="utf-8").rstrip("\n")
t = t.replace(anchor, "\n" + text + "\n" + anchor)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8").rstrip("\n")
assert "clock_pll/" not in r
r += """

## A rate difference between two devices treated as a PLL problem (`clock_pll/`, plan Section 44.6)

| Script | What it did | Status |
|---|---|---|
| `clock_pll/section44_6.md` | The text of plan Section 44.6 as inserted. | Historical |
| `clock_pll/insert_section44_6.py` | Plan Section 44.6 after Section 44.5, and these rows. Argument: the repository root. | Historical |
| `clock_pll/commit_section44_6.py` | The commit of the section and these scripts through a temporary index. | Historical |
"""
readme.write_text(r, encoding="utf-8")
print("inserted Section 44.6 and the index rows")
