"""Appends Section 166.8 (the user's choices for the licences in the pages, as built) at the end of plan Section 166, from
section166_8.md beside this script, before the next section's heading or at the end of the plan, in the plan's own
line endings. Refuses, writing nothing, unless "## 166. " occurs once and "### 166.8 " is absent.

    python append_166_8.py PLAN

PLAN is the plan's path: the working file, or a copy of HEAD's text for the commit (commit_web_licences.py).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    path = Path(sys.argv[1])
    raw = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    heads = [m.start() for m in re.finditer(r"(?m)^## 166\. ", t)]
    if len(heads) != 1:
        sys.exit(f"{path}: '## 166. ' occurs {len(heads)} times: nothing written")
    if re.search(r"(?m)^### 166\.8 ", t):
        sys.exit(f"{path}: Section 166.8 is there already: nothing written")
    nxt = re.compile(r"(?m)^## \d+\. ").search(t, heads[0] + 4)
    end = nxt.start() if nxt else len(t)
    sub = (HERE / "section166_8.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    t = t[:end].rstrip("\n") + "\n\n" + sub + "\n" + ("\n" + t[end:] if nxt else "")
    path.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print(f"{path}: Section 166.8 appended ({sub.count(chr(10)) + 1} lines)")


if __name__ == "__main__":
    main()
