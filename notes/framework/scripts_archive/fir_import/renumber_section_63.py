"""Main gave plan Section 62 to the engine without a device while this work was under way: the lines this branch
added that cite "Section 62" cite Section 63 instead (only lines added since the branch point, found with git diff
-U0 against origin/main, and every line of this folder's scripts). Also the input filter's two new refusals of code 91
are cut to the 31 characters a reply holds. Run once from the repository's root with the branch checked out."""
import re
import subprocess
from pathlib import Path

files = subprocess.run(["git", "diff", "--name-only", "origin/main", "HEAD"], capture_output=True, text=True,
                       check=True).stdout.split()
for rel in files:
    p = Path(rel)
    if not p.exists():
        continue
    raw = p.read_bytes().decode("utf-8")
    if "Section 62" not in raw:
        continue
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    if rel.startswith("notes/framework/scripts_archive/fir_import/"):
        added = set(range(len(lines)))
    else:
        diff = subprocess.run(["git", "diff", "-U0", "origin/main", "HEAD", "--", rel], capture_output=True,
                              text=True, check=True).stdout
        added = set()
        for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff, re.M):
            start, count = int(m.group(1)), int(m.group(2) or "1")
            added.update(range(start - 1, start - 1 + count))
    n = 0
    for i in added:
        if i < len(lines) and "Section 62" in lines[i]:
            lines[i] = lines[i].replace("Section 62", "Section 63")
            n += 1
    if n:
        s = "\n".join(lines)
        p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
        print(f"{rel}: {n} lines")

p = Path("engine/apps/engine_main.cpp")
raw = p.read_bytes().decode("utf-8")
for a, b in [('"a Gaussian width and taps together"', '"a Gaussian width and taps"'),
             ('"not every tap was staged under this load number"', '"taps not all staged"')]:
    assert raw.count(a) == 1, a
    raw = raw.replace(a, b)
p.write_bytes(raw.encode("utf-8"))
print("engine_main.cpp: the two replies cut")
