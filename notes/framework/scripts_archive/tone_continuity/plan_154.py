"""One-off edit of framework_plan.md: Section 154, the tones' knob steps and what phase-continuous steps would take (the
text in section_154.md beside this script), appended after the plan's last section. Refuses to run twice, when the
plan's last section is not 153, and when any of the section's numbers (Eqs. 539 to 544, Tables 361 to 365, Figures
446 to 453) is defined in the plan already.

Argument: the path of framework_plan.md.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8", newline="").read()
    if "\n## 154. " in text:
        sys.exit("Section 154 is there already")
    last = text.rfind("\n## ")
    if not text[last:].startswith("\n## 153. "):
        sys.exit("the plan's last section is not 153")
    taken = [f"Eq. {n}" for n in range(539, 545) if f"\\tag{{{n}}}" in text]
    taken += [f"Table {n}" for n in range(361, 366) if re.search(rf"^\s*\*Table {n}\.", text, re.M)]
    taken += [f"Figure {n}" for n in range(446, 454) if re.search(rf"^\s*\*Figure {n}\.", text, re.M)]
    if taken:
        sys.exit("numbers defined in the plan already: " + ", ".join(taken))
    nl = "\r\n" if "\r\n" in text else "\n"
    body = (HERE / "section_154.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n").replace("\n", nl)
    text = text.rstrip("\r\n") + nl + nl + body + nl
    open(path, "w", encoding="utf-8", newline="").write(text)
    print("appended Section 154,", len(body), "characters")


if __name__ == "__main__":
    main()
