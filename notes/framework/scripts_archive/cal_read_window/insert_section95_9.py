"""Inserts plan Section 95.9 (section95_9.md, beside this script) before Section 96 of framework_plan.md, adds the
scripts archive's index rows for cal_read_window/ and the .gitignore line for the figure's PDF folder. Refuses when
the numbers it takes (Eqs. 379 to 386, Table 227, Figure 266, Section 95.9) are already in the plan.
Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
for taken in ["\\tag{%d}" % k for k in range(379, 387)] + ["Table 227.", "![Figure 266]", "### 95.9"]:
    assert taken not in t, taken
anchor = "\n## 96. A linear level axis for the main page's spectrum and spectrogram\n"
assert t.count(anchor) == 1
text = (here / "section95_9.md").read_text(encoding="utf-8").rstrip("\n")
t = t.replace(anchor, "\n" + text + "\n" + anchor)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8").rstrip("\n")
assert "cal_read_window/" not in r
r += """

## The Calibration page's Read against a precision of 10^-5, and why it needs no flat-top window (`cal_read_window/`, plan Section 95.9)

| Script | What it did | Status |
|---|---|---|
| `cal_read_window/cal_read_window.py` | The Read's steps in NumPy (sweep_power_spectrum, meas_spectrum's 15-bin lobe sum): the amplitude error of a noiseless tone against its place between bins for five readings (Table 227), white noise in the sum against Eqs. (382) and (383), the tone level Eq. (385) asks from the Scarlett 2i2's measured density; plain checks; Figure 266's PNG to `figures/`, its PDF to the git-ignored `research_records/cal_read_window/local/`, the output to `research_records/cal_read_window/cal_read_window_output.txt`. | Current |
| `cal_read_window/section95_9.md` | The text of plan Section 95.9 as inserted. | Historical |
| `cal_read_window/insert_section95_9.py` | Plan Section 95.9 before Section 96, these rows and the `.gitignore` line. Argument: the repository root. | Historical |
| `cal_read_window/commit_section95_9.py` | The commit of the section, the figure, the output and these scripts through a temporary index. | Historical |
"""
readme.write_text(r, encoding="utf-8")

gi = root / ".gitignore"
g = gi.read_text(encoding="utf-8")
line = "notes/framework/research_records/cal_read_window/local/\n"
after = "notes/framework/research_records/corr_lag_limit/local/\n"
assert line not in g and g.count(after) == 1
gi.write_text(g.replace(after, after + line), encoding="utf-8")
print("inserted Section 95.9, the index rows and the .gitignore line")
