"""Inserts plan Section 95.11 (section95_11.md, beside this script, with the run's paragraph in section95_11_run.md
when it exists), the standard error as decided and built, after Section 95.10 of framework_plan.md; brings Section
95.10's sentence on the gateway's sums in line with the code (the values kept and a second pass); adds the index rows
of the build's scripts. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
assert "### 95.11" not in t and "### 95.10 " in t
old = ("The gateway adds the squares of the $x_k$ to the sums it keeps; the blocks it takes do not change. The state's\n"
       "`reading` gains `std_error`, relative, null for one second.")
new = ("The gateway keeps the $N$ values, at most ten, and takes their spread in a second pass; the blocks it takes do\n"
       "not change. The state's `reading` gains `std_error`, relative, null for one second.")
for p in (plan, here / "section95_10.md"):
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, p
    p.write_text(s.replace(old, new), encoding="utf-8")
t = plan.read_text(encoding="utf-8")
anchor = "\n## 96. A linear level axis for the main page's spectrum and spectrogram\n"
assert t.count(anchor) == 1
text = (here / "section95_11.md").read_text(encoding="utf-8").rstrip("\n")
run = here / "section95_11_run.md"
if run.exists():
    text += "\n\n" + run.read_text(encoding="utf-8").rstrip("\n")
t = t.replace(anchor, "\n" + text + "\n" + anchor)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor_row = "| `cal_read_window/insert_section95_10.py` |"
assert r.count(anchor_row) == 1 and "edit_page_stderr.py" not in r
end = r.index("\n", r.index(anchor_row)) + 1
rows = ("| `cal_read_window/edit_page_stderr.py` | Plan Section 95.11: the reading's title with the standard error "
        "(`ppmText` in `calibration.js`) and the Input reading and Inputs information texts in `calibration.html`. "
        "Argument: the repository root. | Historical |\n"
        "| `cal_read_window/edit_checks_stderr.py` | Plan Section 95.11: the standard error's cases in "
        "`gateway/checks/calibration_check.cpp` and `frontend/checks/calibration_page_check.js`. Argument: the "
        "repository root. | Historical |\n"
        "| `cal_read_window/fix_checks_stderr.py` | Two expectations of `calibration_check.cpp` after the first run: "
        "the 10 ppm case's tolerance, which the stand-in's float32 samples set, and the clipped reading's reply. "
        "Argument: the repository root. | Historical |\n"
        "| `cal_read_window/edit_interfaces_stderr.py` | interfaces.md Section 22.4: the `read` reply's standard error "
        "and the state's `reading.std_error`. Argument: the repository root. | Historical |\n"
        "| `cal_read_window/section95_11.md`, `section95_11_run.md` | The text of plan Section 95.11 as inserted, and its "
        "paragraph on the build and the checks. | Historical |\n"
        "| `cal_read_window/insert_section95_11.py` | Plan Section 95.11 after Section 95.10, Section 95.10's sentence on "
        "the sums, and these rows. Argument: the repository root. | Historical |\n"
        "| `cal_read_window/commit_stderr.py` | The commit of the code, the checks, interfaces.md, the plan's Sections "
        "95.10 and 95.11, their figures and these scripts through a temporary index. | Historical |\n")
r = r[:end] + rows + r[end:]
readme.write_text(r, encoding="utf-8")
print("inserted Section 95.11, fixed 95.10's sentence, added the index rows")
