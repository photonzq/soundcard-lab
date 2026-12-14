"""This work was written as plan Section 72; main's last section was 70, so it becomes 71: the lines this branch added
that cite "Section 72" cite Section 71 (lines found with git diff -U0 against origin/main; every line of this folder's
files but this script). Run once from the repository's root, before notes_fir_block.py.
"""
import re
import subprocess
from pathlib import Path

HERE = "notes/framework/scripts_archive/fir_block/"
files = subprocess.run(["git", "diff", "--name-only", "origin/main"], capture_output=True, text=True,
                       check=True).stdout.split()
files += [str(p).replace("\\", "/") for p in Path(HERE).glob("*") if p.is_file()]
for rel in sorted(set(files)):
    p = Path(rel)
    if (not p.exists() or p.suffix in {".png", ".pdf"} or "research_records/" in rel
            or p.name == "renumber_section_71.py"):
        continue
    raw = p.read_bytes().decode("utf-8")
    if "Section 72" not in raw:
        continue
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    if rel.startswith(HERE):
        added = set(range(len(lines)))
    else:
        diff = subprocess.run(["git", "diff", "-U0", "origin/main", "--", rel], capture_output=True, text=True,
                              check=True).stdout
        added = set()
        for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff, re.M):
            start, count = int(m.group(1)), int(m.group(2) or "1")
            added.update(range(start - 1, start - 1 + count))
    n = 0
    for i in sorted(added):
        if i < len(lines) and "Section 72" in lines[i]:
            lines[i] = lines[i].replace("Section 72", "Section 71")
            n += 1
    if n:
        s = "\n".join(lines)
        p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
        print(f"{rel}: {n} lines")
