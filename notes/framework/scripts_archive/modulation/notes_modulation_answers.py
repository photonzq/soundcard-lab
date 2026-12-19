"""Plan Section 100.10, the user's first choices on modulation in the generator and the questions they open, appended
after Section 100.9; and this folder's README rows brought up to date.

The text is section100_10.md beside this script (reflowed by reflow_section100.py). Before appending, the script checks
that Section 100 is the plan's last section, that 100.10 is not there yet, and that the plan's equations stop at 399,
its tables at 236 and its figures at 276, so that Tables 237 and 238 are free; and that every row of the new tables has
as many cells as its header.

apply_plan(text) and apply_readme(text) are also used on the committed versions of the two shared files, so that a
commit carries these changes alone (commit_section100_10.py).

Run:  python notes_modulation_answers.py      (edits ../../framework_plan.md and ../README.md in place)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_modulation_design as nm  # noqa: E402

SECTION = HERE / "section100_10.md"

ROW_NUMBERS_OLD = "the folding of an unlimited square modulator; FM through a running sum."
ROW_NUMBERS_NEW = ("the folding of an unlimited square modulator; FM through a running sum, and the running sum corrected by "
                   "a symmetric FIR (Section 100.10, Table 237).")
ROW_REFLOW_OLD = ("| `modulation/reflow_section100.py` | Reflows section100.md's paragraphs and list items to 120 characters, "
                  "never breaking an inline math or code span; the words are unchanged. | Historical |")
ROW_REFLOW_NEW = ("| `modulation/reflow_section100.py` | Reflows section100.md's paragraphs and list items (or those of the file "
                  "named) to 120 characters, never breaking an inline math or code span; the words are unchanged. | "
                  "Historical |")
ANCHOR = "| `modulation/commit_section100.py` |"
NEW_ROWS = (
    "| `modulation/section100_10.md` | The text of plan Section 100.10 as appended: the user's first choices (design "
    "A, the filter first, AM with one of PM and FM, four kinds of modulating signal) and the questions they open "
    "(Tables 237 and 238). | Historical |\n"
    "| `modulation/notes_modulation_answers.py` | Appends plan Section 100.10 after Section 100.9 and brings these "
    "rows up to date; checks the numbers are free and the tables' cell counts. | Historical |\n"
    "| `modulation/commit_section100_10.py` | The commit of Section 100.10, the numbers' new part and output, and these "
    "scripts through a temporary index, the plan and this README as the committed versions with these changes alone. "
    "| Historical |\n")


def check_free(text):
    tags = [int(x) for x in re.findall(r"\\tag\{(\d+)\}", text)]
    tabs = [int(x) for x in re.findall(r"^\*Table (\d+)\.", text, re.M)]
    figs = [int(x) for x in re.findall(r"^\*Figure (\d+)\.", text, re.M)]
    secs = [int(x) for x in re.findall(r"^## (\d+)\.", text, re.M)]
    state = (max(tags), max(tabs), max(figs), max(secs))
    if state != (399, 236, 276, 100):
        raise SystemExit(f"the plan's numbers moved: equations, tables, figures, sections end at {state}")
    if "### 100.9 " not in text or "### 100.10 " in text:
        raise SystemExit("Section 100.9 missing or 100.10 already there")


def apply_plan(text, section):
    check_free(text)
    nm.check_tables(section)
    if not text.endswith("\n"):
        text += "\n"
    return text + "\n" + section.rstrip("\n") + "\n"


def apply_readme(text):
    text = nm.once(text, ROW_NUMBERS_OLD, ROW_NUMBERS_NEW)
    text = nm.once(text, ROW_REFLOW_OLD, ROW_REFLOW_NEW)
    k = text.index(ANCHOR)
    end = text.index("\n", k) + 1
    return text[:end] + NEW_ROWS + text[end:]


if __name__ == "__main__":
    section = SECTION.read_text(encoding="utf-8")
    plan = nm.PLAN.read_text(encoding="utf-8")
    readme = nm.README.read_text(encoding="utf-8")
    new_plan = apply_plan(plan, section)
    new_readme = apply_readme(readme)
    nm.PLAN.write_text(new_plan, encoding="utf-8", newline=nm.eol(nm.PLAN))
    nm.README.write_text(new_readme, encoding="utf-8", newline=nm.eol(nm.README))
    print(f"plan: {len(plan.splitlines())} -> {len(new_plan.splitlines())} lines; README: "
          f"{len(readme.splitlines())} -> {len(new_readme.splitlines())} lines")
