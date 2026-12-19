"""Inserts plan Section 95.10 (section95_10.md, beside this script), the designs for the averaged reading's standard
error, after Section 95.9 and before Section 96 of framework_plan.md, and the index rows of its scripts. Refuses when
the numbers it takes (Eqs. 387 to 389, Figures 267 to 269, Section 95.10) are already in the plan.
Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
for taken in ["\\tag{%d}" % k for k in range(387, 390)] + ["![Figure %d]" % k for k in range(267, 270)] + ["### 95.10"]:
    assert taken not in t, taken
anchor = "\n## 96. A linear level axis for the main page's spectrum and spectrogram\n"
assert t.count(anchor) == 1 and "### 95.9 " in t
text = (here / "section95_10.md").read_text(encoding="utf-8").rstrip("\n")
t = t.replace(anchor, "\n" + text + "\n" + anchor)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor_row = "| `cal_read_window/commit_section95_9.py` |"
assert r.count(anchor_row) == 1 and "fig_read_stderr.py" not in r
end = r.index("\n", r.index(anchor_row)) + 1
rows = ("| `cal_read_window/fig_read_stderr.py` | Figures 267 to 269 of plan Section 95.10: a flow diagram for each way "
        "of giving the averaged reading's standard error (measured from the seconds, predicted from the noise, both); "
        "the PNGs to `figures/`, the PDFs to the git-ignored `research_records/cal_read_window/local/`. | Current |\n"
        "| `cal_read_window/section95_10.md` | The text of plan Section 95.10 as inserted. | Historical |\n"
        "| `cal_read_window/insert_section95_10.py` | Plan Section 95.10 after Section 95.9, and these rows. Argument: "
        "the repository root. | Historical |\n")
r = r[:end] + rows + r[end:]
readme.write_text(r, encoding="utf-8")
print("inserted Section 95.10 and the index rows")
