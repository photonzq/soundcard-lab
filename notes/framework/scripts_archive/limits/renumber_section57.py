"""Renumbers this work's plan section from 56 to 57 after main took Section 56 (saving to disk as the user's choice):
resolves the plan's merge conflict by keeping both sections, main's first, and changes "Section 56" to "Section 57"
only in the lines this work added (found by a diff against main), so that main's own references stay. Run once from
the repository's root during the rebase."""

import re
import subprocess
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    m = re.search(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", s, flags=re.S)
    if m:
        theirs, mine = m.group(1), m.group(2)
        mine = mine.replace("## 56. The stepped sine with any number of points", "## 57. The stepped sine with any number of points", 1)
        sep = "" if theirs.endswith("\n\n") else "\n"
        s = s[:m.start()] + theirs + sep + mine + s[m.end():]
        PLAN.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
        print("conflict resolved: both sections, this work's as 57")
    diff = subprocess.run(["git", "diff", "-U0", "origin/main", "--", "."], capture_output=True, text=True,
                          encoding="utf-8").stdout
    added = {}
    current = None
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("+") and not line.startswith("+++") and current and "Section 56" in line:
            added.setdefault(current, []).append(line[1:])
    for rel, lines in added.items():
        p = Path(rel)
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        s = raw.replace("\r\n", "\n")
        n = 0
        for old in dict.fromkeys(lines):
            if s.count(old + "\n") >= 1:
                s = s.replace(old + "\n", old.replace("Section 56", "Section 57") + "\n")
                n += 1
        p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
        print(f"{rel}: {n} lines renumbered")


if __name__ == "__main__":
    main()
