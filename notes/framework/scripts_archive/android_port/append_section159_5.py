"""Appends plan Section 159.5 (Oboe in place of AAudio itself) from section159_5.md beside this script to the end of
framework_plan.md, inside Section 159. Refuses, writing nothing, unless Section 159 is the plan's last section, no
"### 159.5 " exists yet, and the subsection holds no numbered item (no equation, table or figure). Appends only, in the
plan's line ending, after one empty line; every other byte of the plan stays as it was. No arguments.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SUB = (HERE / "section159_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")

raw = PLAN.read_bytes()
text = raw.decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
heads = re.findall(r"(?m)^## (\d+)\. ", text.replace("\r\n", "\n"))
if not heads or heads[-1] != "159":
    sys.exit(f"the last section is {heads[-1] if heads else None}, not 159: nothing written")
if "### 159.5 " in text:
    sys.exit("Section 159.5 exists already: nothing written")
if re.search(r"\\tag\{|^\*Table \d|^!\[Figure|^\*Figure \d", SUB, re.M):
    sys.exit("the subsection holds a numbered item: nothing written")
tail = "" if text.endswith(nl + nl) else (nl if text.endswith(nl) else nl + nl)
with open(PLAN, "ab") as fh:
    fh.write((tail + SUB.replace("\n", nl) + nl).encode("utf-8"))
print(f"Section 159.5 appended ({SUB.count(chr(10)) + 1} lines)")
