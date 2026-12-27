"""Appends plan Section 166 (the licences carried by the web pages: design and cases for the user) at the end of
framework_plan.md, from section166.md beside this script, in the plan's own line endings.

Refuses, writing nothing, unless the plan's last section is Section 165 and "## 166. " is absent. Every other byte of
the plan stays as it was; the section follows one blank line.

    python append_section_166.py PLAN

PLAN is the plan's path: the working file, or a copy of HEAD's text for the commit (commit_licences_notes.py).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    path = Path(sys.argv[1])
    raw = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    sections = re.findall(r"(?m)^## (\d+)\. ", t)
    if not sections or sections[-1] != "165":
        sys.exit(f"{path}: the last section is {sections[-1] if sections else None}, not 165: nothing written")
    if re.search(r"(?m)^## 166\. ", t):
        sys.exit(f"{path}: Section 166 is there already: nothing written")
    sub = (HERE / "section166.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    t = t.rstrip("\n") + "\n\n" + sub + "\n"
    path.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print(f"{path}: Section 166 appended ({sub.count(chr(10)) + 1} lines)")


if __name__ == "__main__":
    main()
