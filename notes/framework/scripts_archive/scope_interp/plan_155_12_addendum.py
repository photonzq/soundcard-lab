"""One-off edit of framework_plan.md: a paragraph at the end of Section 155.12 (the text in
section_155_12_addendum.md beside this script), the three checks that failed for reasons of their own fixed as the user
asked. Inserted lines only; refuses to run twice, and when Section 155.12 or Section 156 is not found once.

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
    body = (HERE / "section_155_12_addendum.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    body = body.split("\n")
    if body[0] in lines:
        sys.exit("the paragraph is there already")
    s12 = [i for i, s in enumerate(lines) if s.startswith("### 155.12 ")]
    s156 = [i for i, s in enumerate(lines) if s.startswith("## 156. ")]
    if len(s12) != 1 or len(s156) != 1 or not s12[0] < s156[0]:
        sys.exit("Section 155.12 or Section 156 not found once")
    end = s156[0]
    while end > 0 and lines[end - 1] == "":
        end -= 1
    lines[end:end] = [""] + body
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("paragraph inserted after line", end)


if __name__ == "__main__":
    main()
