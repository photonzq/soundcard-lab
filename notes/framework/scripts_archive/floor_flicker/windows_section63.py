"""The window change's references to its plan section moved from Section 61 to Section 63: main took Sections 61 (a
lost audio device) and 62 (an engine without a device) while this branch was open. Only the lines this branch added
change (git diff against origin/main), so main's own references to its Section 61 stay. Run from the repository root
after merging main."""
import re
import subprocess
from pathlib import Path

ROOT = Path.cwd()


def added_lines(path):
    """The line numbers, in the working file, of the lines this branch added to path."""
    diff = subprocess.run(["git", "diff", "-U0", "origin/main", "HEAD", "--", path], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout
    lines, new = set(), 0
    for line in diff.splitlines():
        hunk = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
        if hunk:
            new = int(hunk.group(1))
            continue
        if line.startswith("+") and not line.startswith("+++"):
            lines.add(new)
            new += 1
        elif line.startswith(" "):
            new += 1
    return lines


def main():
    files = subprocess.run(["git", "diff", "--name-only", "origin/main", "HEAD"], capture_output=True, text=True,
                           encoding="utf-8", check=True).stdout.split()
    total = 0
    for path in files:
        p = ROOT / path
        if not p.exists() or p.suffix in (".json", ".png", ".pdf"):
            continue
        raw = p.read_bytes().decode("utf-8")
        eol = "\r\n" if "\r\n" in raw else "\n"
        rows = raw.split(eol)
        mine = added_lines(path)
        n = 0
        for i in sorted(mine):
            if 1 <= i <= len(rows) and "Section 61" in rows[i - 1]:
                rows[i - 1] = rows[i - 1].replace("Section 61", "Section 63")
                n += 1
        if n:
            p.write_bytes(eol.join(rows).encode("utf-8"))
            print(f"{path}: {n} lines")
            total += n
    print(f"{total} lines now name Section 63")


if __name__ == "__main__":
    main()
