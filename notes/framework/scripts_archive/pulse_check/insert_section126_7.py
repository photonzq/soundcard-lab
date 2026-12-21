# Plan Section 126.7 (section126_7.md) at the end of Section 126, before "## 127." if a later section exists, else at
# the plan's end; and the scripts index's rows of this work after insert_section126_6.py's row. Each edit is a
# function of the text, so that a commit can apply it to HEAD's text while other sessions' changes stay in the working
# tree. Run from the repository root to edit the working files.
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
ROWS = (
    "| `pulse_check/why_blep.py` | Plan Section 126.7's numbers: a 50 % square at 997 Hz with band-limited steps and "
    "naive, the oversampled naive square's remaining aliases (Eq. 495), the work a frame takes against additive "
    "synthesis, and the kernel's Kaiser design (Table 318). `--json <path>` writes them. | Current |\n"
    "| `pulse_check/fig_why_blep.py` | Figure 383: the two spectra. Argument: the numbers' JSON. | Current |\n"
    "| `pulse_check/section126_7.md` | The text of plan Section 126.7 as inserted. | Historical |\n"
    "| `pulse_check/insert_section126_7.py` | Section 126.7 at the end of Section 126 and these rows. Run from the "
    "repository root. | Historical |\n"
    "| `pulse_check/rewrap_section126_7.py` | After the insert: a line of 124 characters rewrapped in "
    "`section126_7.md` and the plan. Run from the repository root. | Historical |\n"
    "| `pulse_check/reflow_section126_7.py` | After the rewrap: the paragraph it touched reflowed at 120 "
    "characters, formulas and code spans never split. Run from the repository root. | Historical |\n")


def plan(s):
    if "\n### 126.7 " in s:
        return s
    if "\n### 126.6 " not in s:
        raise SystemExit("Section 126.6 is not there")
    text = (HERE / "section126_7.md").read_text(encoding="utf-8")
    m = re.search(r"\n## 127\. ", s)
    if m:
        return s[:m.start()].rstrip("\n") + "\n\n" + text + "\n" + s[m.start():]
    return s.rstrip("\n") + "\n\n" + text


def readme(s):
    if "pulse_check/why_blep.py" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `pulse_check/insert_section126_6.py`")]
    if len(rows) != 1:
        raise SystemExit("the README anchor row is not there once")
    return s.replace(rows[0], rows[0] + ROWS)


EDITS = {"notes/framework/framework_plan.md": plan, "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
