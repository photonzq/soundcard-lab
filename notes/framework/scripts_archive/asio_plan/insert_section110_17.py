"""Inserts plan Section 110.17 (step 5 as built: the ASIO stream, its core checked with a simulated driver, and its
first runs on the E2x2) from section110_17.md beside this script into framework_plan.md before Section 111. It adds no
equation, table or figure, so that Section 111's numbers stay in reading order. Refuses unless the plan's highest
section, equation, table and figure are 111, 464, 284 and 355, Section 110.17 is absent and Section 110.16 lies before
"## 111. "; then nothing is written. Keeps the plan's line endings.

    python insert_section110_17.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_17.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")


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
    if got != (111, 464, 284, 355):
        sys.exit(f"the plan's highest numbers are {got}, not (111, 464, 284, 355): nothing written")
    if "### 110.17 " in text:
        sys.exit("Section 110.17 exists already: nothing written")
    heads = [m.start() for m in re.finditer(r"(?m)^## 111\. ", text)]
    s16 = text.find("### 110.16 ")
    if len(heads) != 1 or s16 < 0 or s16 > heads[0]:
        sys.exit("Section 111's heading or Section 110.16 is not where expected: nothing written")
    if re.search(r"\\tag\{|^\*Table \d|^!\[Figure", SECTION, re.M):
        sys.exit("the new section holds a numbered item: nothing written")
    at = heads[0]
    text = text[:at].rstrip("\n") + "\n\n" + SECTION + "\n\n" + text[at:]
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110.17 inserted before Section 111; highest numbers:", highest(text))


if __name__ == "__main__":
    main()
