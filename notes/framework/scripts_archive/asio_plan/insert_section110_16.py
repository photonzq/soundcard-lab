"""Inserts plan Section 110.16 (step 4 as built: the ASIO host, its probe and the E2x2's driver) from section110_16.md
beside this script into framework_plan.md before Section 111, and corrects Section 110.4's remark that Thesycon's
drivers offer one buffer size only, which the probe contradicts. Refuses unless the plan's highest section, equation,
table and figure are 111, 464, 284 and 355, unless Section 110.16 is absent, Section 110.15 lies before "## 111. " and
the remark occurs once; then nothing is written. Keeps the plan's line endings.

    python insert_section110_16.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_16.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
OLD = ("Many drivers, Thesycon's among them, offer one size only, the one set in their own settings window, and report "
       "it as\nminimum, maximum and preferred at once.")
NEW = ("Some drivers offer one size only, the one set in their own settings window, and report it as minimum, maximum "
       "and\npreferred at once; the E2x2's, from Thesycon, offers every power of two from 32 to 8192 frames (Section "
       "110.16).")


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
    if "### 110.16 " in text:
        sys.exit("Section 110.16 exists already: nothing written")
    heads = [m.start() for m in re.finditer(r"(?m)^## 111\. ", text)]
    s15 = text.find("### 110.15 ")
    if len(heads) != 1 or s15 < 0 or s15 > heads[0]:
        sys.exit("Section 111's heading or Section 110.15 is not where expected: nothing written")
    if text.count(OLD) != 1:
        sys.exit(f"Section 110.4's remark occurs {text.count(OLD)} times: nothing written")
    text = text.replace(OLD, NEW)
    at = [m.start() for m in re.finditer(r"(?m)^## 111\. ", text)][0]
    text = text[:at].rstrip("\n") + "\n\n" + SECTION + "\n\n" + text[at:]
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110.16 inserted before Section 111 and Section 110.4 corrected; highest numbers:", highest(text))


if __name__ == "__main__":
    main()
