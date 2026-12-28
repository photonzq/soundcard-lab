"""Inserts plan Section 159.53 (section159_53.md beside this script) at the end of Section 159, before Section 160's
heading, refusing unless that heading occurs once, Section 159.52 stands before it and 159.53 is absent. Line ends are
kept as the plan has them.

    python insert_159_49.py <path of framework_plan.md>
"""
import os
import re
import sys

PLAN = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
with open(PLAN, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
with open(os.path.join(HERE, "section159_53.md"), encoding="utf-8") as fh:
    section = fh.read().replace("\r\n", "\n").strip("\n") + "\n\n"

if re.search(r"(?m)^### 159\.53 ", text):
    sys.exit("the plan holds a Section 159.53 already")
heads = [m.start() for m in re.finditer(r"(?m)^## 160\. ", text)]
if len(heads) != 1:
    sys.exit(f"Section 160's heading occurs {len(heads)} times, not once")
before = text[:heads[0]]
if before.rfind("\n### 159.52 ") < before.rfind("\n## 159. "):
    sys.exit("Section 159.52 does not stand in Section 159 before Section 160")
text = before + section + text[heads[0]:]
out = text.replace("\n", "\r\n") if crlf else text
tmp = PLAN + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, PLAN)
print(f"Section 159.53 inserted before Section 160 ({section.count(chr(10)) - 1} lines, {'CRLF' if crlf else 'LF'})")
