"""Moves Section 41 of framework_plan.md (the histogram of the samples), which was appended after the References, to
just before them, where the sections end. Refuses unless "## References" and "## 41. " each occur once and Section 41
comes last. Argument: the repository root.

    python histogram_plan_move.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
ref, sec = "\n## References\n", "\n## 41. "
if s.count(ref) != 1 or s.count(sec) != 1:
    raise SystemExit("the headings do not occur once each")
i, j = s.index(ref), s.index(sec)
if j < i:
    raise SystemExit("Section 41 is already before the References")
body = s[j:].rstrip("\n") + "\n"  # "\n## 41. ..." to the end
s = s[:i] + body + s[i:j].rstrip("\n") + "\n"
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Section 41 moved before the References")
