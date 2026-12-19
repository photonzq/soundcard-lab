"""Plan Section 100.11, the modulation in the generator as decided (the user's answers to Tables 235 and 238), appended
after Section 100.10; and this folder's README rows brought up to date. The section adds no equation, table or figure.

The text is section100_11.md beside this script (reflowed by reflow_section100.py). Before appending, the script checks
that Section 100 is the plan's last section, with 100.10 and without 100.11.

apply_plan(text) and apply_readme(text) are also used on the committed versions of the two shared files, so that a
commit carries these changes alone (commit_section100_11.py).

Run:  python notes_modulation_decided.py      (edits ../../framework_plan.md and ../README.md in place)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_modulation_design as nm  # noqa: E402

SECTION = HERE / "section100_11.md"

ROW_REFLOW_OLD = ("named) to 120 characters, never breaking an inline math or code span; the words are unchanged. | "
                  "Historical |")
ROW_REFLOW_NEW = ("named) to 120 characters, never breaking an inline math or code span, a list item's continuation indented "
                  "by the width of its number; the words are unchanged. | Historical |")
ANCHOR = "| `modulation/commit_section100_10.py` |"
NEW_ROWS = (
    "| `modulation/section100_11.md` | The text of plan Section 100.11 as appended: the modulation in the generator "
    "as decided, one list for the build. | Historical |\n"
    "| `modulation/notes_modulation_decided.py` | Appends plan Section 100.11 after Section 100.10 and brings these "
    "rows up to date. | Historical |\n"
    "| `modulation/commit_section100_11.py` | The commit of Section 100.11 and these scripts through a temporary index, "
    "the plan and this README as the committed versions with these changes alone. | Historical |\n")


def apply_plan(text, section):
    secs = [int(x) for x in re.findall(r"^## (\d+)\.", text, re.M)]
    if max(secs) != 100 or "### 100.10 " not in text or "### 100.11 " in text:
        raise SystemExit("Section 100 is not the last, or 100.10 is missing, or 100.11 is already there")
    if not text.endswith("\n"):
        text += "\n"
    return text + "\n" + section.rstrip("\n") + "\n"


def apply_readme(text):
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
