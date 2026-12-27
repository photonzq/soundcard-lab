"""Inserts plan Section 110.22 (section110_22.md beside this script) at the end of Section 110, before Section 111's
heading, refusing unless that heading occurs once, Section 110.21 stands before it and 110.22 is absent. Line ends are
kept as the plan has them.

    python append_110_22.py <path of framework_plan.md>
"""
import os
import sys

PLAN = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
HEAD_111 = "## 111. A curve fit of poles and zeros to a measured response"

with open(PLAN, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
with open(os.path.join(HERE, "section110_22.md"), encoding="utf-8") as fh:
    section = fh.read().replace("\r\n", "\n").rstrip("\n") + "\n\n"

if "\n### 110.22 " in text:
    sys.exit("the plan holds a Section 110.22 already")
at = [i for i in range(len(text)) if text.startswith("\n" + HEAD_111, i)]
if len(at) != 1:
    sys.exit(f"Section 111's heading occurs {len(at)} times, not once")
pos = at[0] + 1
if text.rfind("\n### 110.21 ", 0, pos) < text.rfind("\n## 110. ", 0, pos):
    sys.exit("Section 110.21 does not stand in Section 110 before Section 111")
text = text[:pos] + section + text[pos:]
out = text.replace("\n", "\r\n") if crlf else text
tmp = PLAN + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, PLAN)
print(f"Section 110.22 inserted before Section 111 ({section.count(chr(10))} lines, {'CRLF' if crlf else 'LF'})")
