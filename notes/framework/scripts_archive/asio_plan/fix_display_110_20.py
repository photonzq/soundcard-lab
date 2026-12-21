"""Puts each display equation of plan Section 110.20 on lines of its own between "$$" lines, as the notes' Markdown
previewers need (the section was first inserted with one-line "$$ ... $$" blocks): in section110_20.md beside this
script and in the section's copy in framework_plan.md, between "### 110.20 " and the next "## 111. ". Refuses if the
section's text in the plan differs from the archived one before the change. Keeps each file's line endings.

    python fix_display_110_20.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECTION = HERE / "section110_20.md"
PLAN = HERE.parents[1] / "framework_plan.md"
ONE_LINE = re.compile(r"(?m)^\$\$(.+)\$\$$")


def split(text):
    return ONE_LINE.sub(lambda m: "$$\n" + m.group(1).strip() + "\n$$", text)


def load(path):
    raw = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8").replace("\r\n", "\n"), nl


def main():
    sec, sec_nl = load(SECTION)
    plan, plan_nl = load(PLAN)
    start = plan.find("### 110.20 ")
    end = plan.find("\n## 111. ", start)
    if start < 0 or end < 0:
        sys.exit("Section 110.20 or Section 111 not found in the plan: nothing written")
    old = plan[start:end].rstrip("\n")
    if old != sec.rstrip("\n"):
        sys.exit("the plan's Section 110.20 differs from section110_20.md: nothing written")
    n = len(ONE_LINE.findall(sec))
    new = split(sec.rstrip("\n"))
    SECTION.write_bytes((new + "\n").replace("\n", sec_nl).encode("utf-8"))
    plan = plan[:start] + new + plan[start + len(old):]
    PLAN.write_bytes(plan.replace("\n", plan_nl).encode("utf-8"))
    print(f"{n} display equations put on lines of their own in both files")


if __name__ == "__main__":
    main()
