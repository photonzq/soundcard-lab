"""One-off edit of section_154.md (beside this script): its Figures 445 to 452 become 446 to 453, since Section 153.5
(main 430dc911) took Figure 445 while this section was being written. Every "Figure N" of the section, in captions, alt
texts and the prose, moves up by one, from the highest down so that no number is moved twice.

Run:  python renumber_figures.py
"""
import re
from pathlib import Path

PATH = Path(__file__).resolve().parent / "section_154.md"


def main():
    text = PATH.read_text(encoding="utf-8")
    before = sorted({int(n) for n in re.findall(r"Figures? (\d+)", text)})
    for n in range(452, 444, -1):
        text = re.sub(rf"(Figures? ){n}\b", rf"\g<1>{n + 1}", text)
    PATH.write_text(text, encoding="utf-8", newline="\n")
    after = sorted({int(n) for n in re.findall(r"Figures? (\d+)", text)})
    print("figure numbers before:", before)
    print("figure numbers after: ", after)


if __name__ == "__main__":
    main()
