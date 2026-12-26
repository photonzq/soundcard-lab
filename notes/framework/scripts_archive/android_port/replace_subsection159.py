"""Replaces a subsection of plan Section 159 that framework_plan.md already holds with the text of its archived copy, and,
if a references file is given, inserts its [AD] references into the References list right after the last [AD] entry,
before the first family that sorts after AD (as insert_subsection159.py does). Refuses, writing nothing, unless the
subsection's heading occurs once, the new text holds no numbered item, and, with references, the plan's last [AD]
label is the one given and the file starts with the next one. The subsection runs from its heading to the next heading
of its level or above; everything else in the plan stays byte for byte, and the new text takes the plan's line ending.

Usage: python replace_subsection159.py <subsection .md> <references .md or -> <last [AD] label now, e.g. AD43>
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
    sys.exit("the copy does not start with a '### 159.N ' heading: nothing written")
if re.search(r"\\tag\{|^\*Table \d|^!\[Figure|^\*Figure \d", SUB, re.M):
    sys.exit("the copy holds a numbered item: nothing written")
text = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
heads = [h.start() for h in re.finditer(rf"(?m)^### {re.escape(m.group(1))} ", text)]
if len(heads) != 1:
    sys.exit(f"'### {m.group(1)} ' occurs {len(heads)} times in the plan: nothing written")

if REFS is not None:
    labels = [int(n) for n in re.findall(r"(?m)^- \[AD(\d+)\] ", text)]
    want = int(last_label.removeprefix("AD"))
    if not labels or max(labels) != want:
        sys.exit(f"the plan's last [AD] label is AD{max(labels) if labels else None}, not {last_label}: nothing written")
    if not REFS.startswith(f"- [AD{want + 1}] "):
        sys.exit(f"the references do not start with [AD{want + 1}]: nothing written")

start = heads[0]
nxt = re.compile(r"^#{2,3} ", re.M).search(text, start + 4)
end = nxt.start() if nxt else len(text)
old = text[start:end]
trail = old[len(old.rstrip("\r\n")):]  # the blank line(s) before the next heading stay as they were
text = text[:start] + SUB.replace("\n", nl) + trail + text[end:]

if REFS is not None:
    ref_at = text.find("## References")
    nxt_sec = re.compile(r"^## ", re.M).search(text, ref_at + 3)
    at = None
    for e in re.compile(r"^- \[([A-Z]+)\d+\]", re.M).finditer(text, ref_at, nxt_sec.start() if nxt_sec else len(text)):
        if e.group(1) > "AD":
            at = e.start()
            break
    if at is None:
        sys.exit("no family after AD in the References list: nothing written")
    text = text[:at] + REFS.replace("\n", nl) + nl + text[at:]

PLAN.write_bytes(text.encode("utf-8"))
n_refs = 0 if REFS is None else REFS.count("\n") + 1
print(f"Section {m.group(1)} replaced ({SUB.count(chr(10)) + 1} lines), {n_refs} reference lines inserted")
