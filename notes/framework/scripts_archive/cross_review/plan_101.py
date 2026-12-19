"""One-off edit of framework_plan.md: Section 101, the review of the cross-spectrum (the text in section_101.md beside
this script), appended after Section 100. Refuses to run twice, and refuses when the plan's last section is not 100.

Argument: the path of framework_plan.md.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8", newline="").read()
    if "\n## 101. " in text:
        sys.exit("Section 101 is there already")
    last = text.rfind("\n## ")
    if not text[last:].startswith("\n## 100. "):
        sys.exit("the plan's last section is not 100")
    nl = "\r\n" if "\r\n" in text else "\n"
    body = (HERE / "section_101.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n").replace("\n", nl)
    text = text.rstrip("\r\n") + nl + nl + body + nl
    open(path, "w", encoding="utf-8", newline="").write(text)
    print("appended Section 101,", len(body), "characters")


if __name__ == "__main__":
    main()
