"""Append plan Section 167 (section167.md beside this script) at the end of framework_plan.md.

Refuses unless Section 166 is the plan's last section and Section 167 is absent. Keeps the plan's CRLF line ends.
Argument: the plan's path.
"""
import os
import re
import sys


def main():
    plan = sys.argv[1]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "section167.md"), encoding="utf-8", newline="") as f:
        section = f.read().replace("\r\n", "\n")
    with open(plan, encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    body = text.replace("\r\n", "\n")
    heads = re.findall(r"^## (\d+)\. ", body, flags=re.M)
    if not heads or heads[-1] != "166":
        sys.exit(f"refused: the last section is {heads[-1] if heads else 'none'}, not 166")
    if re.search(r"^## 167\. ", body, flags=re.M):
        sys.exit("refused: Section 167 already exists")
    if "\0" in body:
        sys.exit("refused: the plan holds NUL bytes (stale Drive content)")
    out = body.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"
    if crlf:
        out = out.replace("\n", "\r\n")
    with open(plan, "w", encoding="utf-8", newline="") as f:
        f.write(out)
    print(f"appended Section 167: {len(section.splitlines())} lines; plan now {len(out.splitlines())} lines")


if __name__ == "__main__":
    main()
