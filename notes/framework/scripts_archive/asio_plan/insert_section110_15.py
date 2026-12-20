"""Inserts plan Section 110.15 (step 3 as built: the duplex thread under ALSA) from section110_15.md beside this script
into framework_plan.md, after Section 110.14 and before Section 111, which another session appended meanwhile.
Refuses unless the plan's highest section, equation, table and figure are 111, 464, 282 and 355, unless Section
110.15 is absent, and unless "## 111. " occurs once and Section 110.14 lies before it; then nothing is written. Keeps
the plan's line endings.

    python insert_section110_15.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_15.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")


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
    if got != (111, 464, 282, 355):
        sys.exit(f"the plan's highest numbers are {got}, not (111, 464, 282, 355): nothing written")
    if "### 110.15 " in text:
        sys.exit("Section 110.15 exists already: nothing written")
    heads = [m.start() for m in re.finditer(r"(?m)^## 111\. ", text)]
    s14 = text.find("### 110.14 ")
    if len(heads) != 1 or s14 < 0 or s14 > heads[0]:
        sys.exit("Section 111's heading or Section 110.14 is not where expected: nothing written")
    at = heads[0]
    text = text[:at].rstrip("\n") + "\n\n" + SECTION + "\n\n" + text[at:]
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110.15 inserted before Section 111; highest numbers unchanged:", highest(text))


if __name__ == "__main__":
    main()
