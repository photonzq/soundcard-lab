"""Inserts a subsection of plan Section 159 at the end of that section in framework_plan.md, before the next section's
heading (or at the end of the plan while 159 is the last section), and, if a references file is given, its [AD]
references into the References list right after the last [AD] entry, before the first family that sorts after AD.
Refuses, writing nothing, unless "## 159. " occurs once, the subsection's heading is absent, the subsection holds no
numbered item, and, with references, the plan's last [AD] label is the one given and the file starts with the next
one. Writes only the blocks, each with the plan's line ending; every other byte of the plan stays as it was. (Used
from Section 159.7 on; 159.5 and 159.6 had scripts of their own, written while 159 was the last section.)

Usage: python insert_subsection159.py <subsection .md> <references .md or -> <last [AD] label now, e.g. AD34>
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
sub_path, refs_path, last_label = sys.argv[1], sys.argv[2], sys.argv[3]
SUB = (HERE / sub_path).read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
REFS = None if refs_path == "-" else (HERE / refs_path).read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")

m = re.match(r"### (159\.\d+) ", SUB)
if not m:
    sys.exit("the subsection does not start with a '### 159.N ' heading: nothing written")
text = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
flat = text.replace("\r\n", "\n")
if len(re.findall(r"(?m)^## 159\. ", flat)) != 1:
    sys.exit("'## 159. ' is not in the plan exactly once: nothing written")
if f"### {m.group(1)} " in flat:
    sys.exit(f"Section {m.group(1)} exists already: nothing written")
if re.search(r"\\tag\{|^\*Table \d|^!\[Figure|^\*Figure \d", SUB, re.M):
    sys.exit("the subsection holds a numbered item: nothing written")

if REFS is not None:
    labels = [int(n) for n in re.findall(r"(?m)^- \[AD(\d+)\] ", flat)]
    want = int(last_label.removeprefix("AD"))
    if not labels or max(labels) != want:
        sys.exit(f"the plan's last [AD] label is AD{max(labels) if labels else None}, not {last_label}: nothing written")
    if not REFS.startswith(f"- [AD{want + 1}] "):
        sys.exit(f"the references do not start with [AD{want + 1}]: nothing written")
    ref_at = text.find("## References")
    nxt = re.compile(r"^## ", re.M).search(text, ref_at + 3)
    at = None
    for e in re.compile(r"^- \[([A-Z]+)\d+\]", re.M).finditer(text, ref_at, nxt.start() if nxt else len(text)):
        if e.group(1) > "AD":
            at = e.start()
            break
    if at is None:
        sys.exit("no family after AD in the References list: nothing written")
    text = text[:at] + REFS.replace("\n", nl) + nl + text[at:]

start = re.compile(r"^## 159\. ", re.M).search(text).end()
nxt_sec = re.compile(r"^## \d+\. ", re.M).search(text, start)
if nxt_sec is None:  # Section 159 is still the last one: append at the end
    text = text.rstrip("\r\n") + nl + nl + SUB.replace("\n", nl) + nl
else:  # before the next section's heading, which keeps its empty line above
    text = text[:nxt_sec.start()] + SUB.replace("\n", nl) + nl + nl + text[nxt_sec.start():]
PLAN.write_bytes(text.encode("utf-8"))
n_refs = 0 if REFS is None else REFS.count("\n") + 1
print(f"Section {m.group(1)} appended ({SUB.count(chr(10)) + 1} lines), {n_refs} reference lines inserted")
