"""Inserts plan Section 159.6 (for the long term the backend on AAudio itself) from section159_6.md beside this script
at the end of framework_plan.md, inside Section 159, and its references [AD31] to [AD34] from references159_6.md into
the References list right after [AD30], before the first family that sorts after AD. Refuses, writing nothing,
unless Section 159 is the plan's last section, "### 159.6 " is absent, [AD30] exists and [AD31] does not, and the
subsection holds no numbered item. Writes only the two blocks, each with the plan's line ending; every other byte of
the plan stays as it was. No arguments.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SUB = (HERE / "section159_6.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
REFS = (HERE / "references159_6.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")

text = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
flat = text.replace("\r\n", "\n")
heads = re.findall(r"(?m)^## (\d+)\. ", flat)
if not heads or heads[-1] != "159":
    sys.exit(f"the last section is {heads[-1] if heads else None}, not 159: nothing written")
if "### 159.6 " in flat:
    sys.exit("Section 159.6 exists already: nothing written")
if not re.search(r"(?m)^- \[AD30\] ", flat) or re.search(r"(?m)^- \[AD31\] ", flat):
    sys.exit("[AD30] is missing or [AD31] exists already: nothing written")
if re.search(r"\\tag\{|^\*Table \d|^!\[Figure|^\*Figure \d", SUB, re.M):
    sys.exit("the subsection holds a numbered item: nothing written")
if not REFS.startswith("- [AD31] "):
    sys.exit("references159_6.md does not start with [AD31]: nothing written")

ref_at = text.find("## References")
nxt = re.compile(r"^## ", re.M).search(text, ref_at + 3)
at = None
for m in re.compile(r"^- \[([A-Z]+)\d+\]", re.M).finditer(text, ref_at, nxt.start() if nxt else len(text)):
    if m.group(1) > "AD":
        at = m.start()
        break
if at is None:
    sys.exit("no family after AD in the References list: nothing written")
text = text[:at] + REFS.replace("\n", nl) + nl + text[at:]
text = text.rstrip("\r\n") + nl + nl + SUB.replace("\n", nl) + nl
PLAN.write_bytes(text.encode("utf-8"))
print(f"Section 159.6 appended ({SUB.count(chr(10)) + 1} lines), {REFS.count(chr(10)) + 1} reference lines inserted")
