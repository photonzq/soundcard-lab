"""One-off edit of framework_plan.md: Section 155.12, the live checks of the scope's curve and the meters' true peaks
(the text in section_155_12.md beside this script), inserted at the end of Section 155, before Section 156. Inserted
lines only; refuses to run twice, and when Section 155.11 or Section 156 is not found once.

Argument: the path of framework_plan.md.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    if any(s.startswith("### 155.12 ") for s in lines):
        sys.exit("Section 155.12 is there already")
    s11 = [i for i, s in enumerate(lines) if s.startswith("### 155.11 ")]
    s156 = [i for i, s in enumerate(lines) if s.startswith("## 156. ")]
    if len(s11) != 1 or len(s156) != 1 or not s11[0] < s156[0]:
        sys.exit("Section 155.11 or Section 156 not found once")
    end = s156[0]
    while end > 0 and lines[end - 1] == "":
        end -= 1
    body = (HERE / "section_155_12.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n").split("\n")
    lines[end:end] = [""] + body
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("Section 155.12 inserted after line", end)


if __name__ == "__main__":
    main()
