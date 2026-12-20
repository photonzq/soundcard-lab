"""Plan Section 108.9, the automatic refinement as decided (the user's answers to Table 260, and why no pass needs a new
pilot), placed at the end of Section 108; and this folder's README rows brought up to date. The subsection adds no
equation, table or figure.

The text is section108_9.md beside this script (reflowed by ../modulation/reflow_section100.py). It goes in at the end of
Section 108: before the next section's heading when one follows, else at the plan's end. The script refuses to run when
Section 108.9 is there already or Section 108.8 is missing.

apply_plan(text) and apply_readme(text) are also used on the committed versions of the two shared files, so that a
commit carries these changes alone (commit_section108_9.py).

Run:  python notes_refinement_decided.py      (edits ../../framework_plan.md and ../README.md in place)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_refinement_design as nd  # noqa: E402

SECTION = HERE / "section108_9.md"
ANCHOR = "| `auto_refinement/commit_section108.py` |"
NEW_ROWS = (
    "| `auto_refinement/section108_9.md` | The text of plan Section 108.9 as placed: the automatic refinement as decided "
    "and why no pass needs a new pilot. | Historical |\n"
    "| `auto_refinement/notes_refinement_decided.py` | Places plan Section 108.9 at the end of Section 108, and these "
    "rows. | Historical |\n"
    "| `auto_refinement/commit_section108_9.py` | The commit of Section 108.9 and these scripts through a temporary "
    "index, the plan and this README as the committed versions with these changes alone. | Historical |\n")


def apply_plan(text, section):
    if "### 108.8 " not in text or "### 108.9 " in text:
        raise SystemExit("Section 108.8 is missing or 108.9 is already there")
    start = text.index("## 108. ")
    nxt = re.search(r"^## \d+\. ", text[start + 1:], re.M)
    body = section.rstrip("\n") + "\n"
    if nxt:
        k = start + 1 + nxt.start()
        return text[:k] + body + "\n" + text[k:]
    if not text.endswith("\n"):
        text += "\n"
    return text + "\n" + body


def apply_readme(text):
    k = text.index(ANCHOR)
    end = text.index("\n", k) + 1
    return text[:end] + NEW_ROWS + text[end:]


if __name__ == "__main__":
    section = SECTION.read_text(encoding="utf-8")
    plan = nd.PLAN.read_text(encoding="utf-8")
    readme = nd.README.read_text(encoding="utf-8")
    new_plan = apply_plan(plan, section)
    new_readme = apply_readme(readme)
    nd.PLAN.write_text(new_plan, encoding="utf-8", newline=nd.eol(nd.PLAN))
    nd.README.write_text(new_readme, encoding="utf-8", newline=nd.eol(nd.README))
    print(f"plan: {len(plan.splitlines())} -> {len(new_plan.splitlines())} lines; README: "
          f"{len(readme.splitlines())} -> {len(new_readme.splitlines())} lines")
