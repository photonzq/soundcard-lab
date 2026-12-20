"""Inserts plan Section 110.18 (the engine runs both streams on one ASIO driver with --asio, so that the slip test runs
through ASIO unchanged, and what its ten openings of 500 s showed) from section110_18.md beside this script into
framework_plan.md before Section 111. It adds no equation, table or figure, so that Section 111's numbers stay in
reading order. Refuses unless the plan's highest section, equation, table and figure are 111, 466, 285 and 357
(another session's Section 111.15 came first, with Eqs. 465 and 466, Table 285 and Figures 356 and 357),
Section 110.18 is absent and Section 110.17 lies before "## 111. "; then nothing is written. Keeps the plan's line
endings. (The results paragraph was filled into the draft by a one-off edit before this ran.)

    python insert_section110_18.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_18.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")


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
    if got != (111, 466, 285, 357):
        sys.exit(f"the plan's highest numbers are {got}, not (111, 466, 285, 357): nothing written")
    if "### 110.18 " in text:
        sys.exit("Section 110.18 exists already: nothing written")
    heads = [m.start() for m in re.finditer(r"(?m)^## 111\. ", text)]
    s17 = text.find("### 110.17 ")
    if len(heads) != 1 or s17 < 0 or s17 > heads[0]:
        sys.exit("Section 111's heading or Section 110.17 is not where expected: nothing written")
    if "RESULTS_PARAGRAPH" in SECTION or re.search(r"\\tag\{|^\*Table \d|^!\[Figure", SECTION, re.M):
        sys.exit("the new section is not finished or holds a numbered item: nothing written")
    at = heads[0]
    text = text[:at].rstrip("\n") + "\n\n" + SECTION + "\n\n" + text[at:]
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110.18 inserted before Section 111; highest numbers:", highest(text))


if __name__ == "__main__":
    main()
