"""One-off edit of framework_plan.md: Section 154.5, case B2 as built (the text in section_154_5.md beside this script),
inserted at the end of Section 154, before the next section's heading if one follows. Refuses to run twice. It adds
no numbered item.

Argument: the path of framework_plan.md.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in text else "\n"
    if f"{nl}### 154.5 " in text:
        sys.exit("Section 154.5 is there already")
    start = text.find(f"{nl}## 154. ")
    if start < 0:
        sys.exit("no Section 154")
    nxt = text.find(f"{nl}## ", start + 1)
    body = (HERE / "section_154_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n").replace("\n", nl)
    if nxt < 0:
        text = text.rstrip("\r\n") + nl + nl + body + nl
    else:
        head = text[:nxt].rstrip("\r\n")
        text = head + nl + nl + body + nl + text[nxt:]
    open(path, "w", encoding="utf-8", newline="").write(text)
    print("inserted Section 154.5,", len(body), "characters", "at the end" if nxt < 0 else "before the next section")


if __name__ == "__main__":
    main()
