"""Inserts plan Sections 161.4 (the user's choices A and D1) and 161.5 (as built, and what the checks showed), the text
of section_161_5.md beside this script, after Section 161.3's recommendation. The anchor must occur exactly once, and
neither subsection may be there.

    python plan_section_161_5.py PLAN

PLAN is the plan's path (the working file, or a copy of HEAD's text for the commit).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ANCHOR = ("Recommendation: A with D1. A closes the race wherever an engine starts and leaves the launcher's start as it "
          "is; D1\nmakes every stop orderly; with both, the package check's cases 7 and 8 pass as they stand, whatever "
          "the timing.\n")


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "\n### 161.4 " in t or "\n### 161.5 " in t:
        sys.exit(f"{path}: Section 161.4 or 161.5 is there already")
    if t.count(ANCHOR) != 1:
        sys.exit(f"{path}: Section 161.3's recommendation occurs {t.count(ANCHOR)} times")
    text = (HERE / "section_161_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    t = t.replace(ANCHOR, ANCHOR + "\n" + text + "\n")
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("inserted Sections 161.4 and 161.5 into", path)


if __name__ == "__main__":
    main()
