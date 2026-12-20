"""Appends plan Section 110.12 (the user's decisions D8 and D9, the duplex thread's rule and the order of the build) from
section110_12.md beside this script to framework_plan.md. Refuses unless the plan's highest section, equation, table
and figure are 110, 448, 273 and 348 and Section 110.12 is absent; then nothing is written. Keeps the line endings.

    python insert_section110_12.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_12.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")


def highest(text):
    sec = max(int(m) for m in re.findall(r"(?m)^## (\d+)\. ", text))
    eq = max(int(m) for m in re.findall(r"\\tag\{(\d+)\}", text))
    tab = max(int(m) for m in re.findall(r"(?m)^\*Table (\d+)\.", text))
    fig = max(int(m) for m in re.findall(r"(?m)^!\[Figure (\d+)\]", text))
    return sec, eq, tab, fig


def main():
    raw = PLAN.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    got = highest(text)
    if got != (110, 448, 273, 348):
        sys.exit(f"the plan's highest numbers are {got}, not (110, 448, 273, 348): nothing written")
    if "### 110.12 " in text:
        sys.exit("Section 110.12 exists already: nothing written")
    text = text.rstrip("\n") + "\n\n" + SECTION + "\n"
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110.12 appended; highest numbers unchanged:", highest(text))


if __name__ == "__main__":
    main()
