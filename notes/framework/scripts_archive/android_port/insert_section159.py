"""Inserts plan Section 159 (what of the engine and the gateway carries over to Android) from section159.md beside
this script at the end of framework_plan.md, and its references [AD1] ... from references159.md into the plan's
References list, between the families AC and C (the list runs in alphabetical order of the families). Section 159
holds Tables 379-380 and Figure 471, the numbers claimed after Section 158's claim (Tables 377-378, Figure 470), which
may land before or after it; Section 158, if it lands later, goes before "## 159. ".

Refuses, writing nothing, unless: "## 159. " is absent; no "*Table 379.", "*Table 380." or "![Figure 471]" exists
yet; the highest section is 157 or 158; "## References" occurs once; no [AD...] entry exists; the section file holds
exactly Tables 379-380 and Figure 471 as numbered items. Inserts only the two blocks, each with the plan's line
ending (CRLF when the plan has any), and leaves every other byte of the plan as it was (no normalising of line
endings elsewhere).

    python insert_section159.py
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section159.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
REFS = (HERE / "references159.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")


def main():
    raw = PLAN.read_bytes()
    text = raw.decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    flat = text.replace("\r\n", "\n")
    heads = [int(m) for m in re.findall(r"(?m)^## (\d+)\. ", flat)]
    if 159 in heads:
        sys.exit("Section 159 exists already: nothing written")
    if max(heads) not in (157, 158):
        sys.exit(f"the highest section is {max(heads)}, not 157 or 158: nothing written")
    for item in ("*Table 379.", "*Table 380.", "![Figure 471]"):
        if item in flat:
            sys.exit(f"{item} exists already: nothing written")
    tables = re.findall(r"(?m)^\*Table (\d+)\.", SECTION)
    figures = re.findall(r"(?m)^!\[Figure (\d+)\]", SECTION)
    if tables != ["379", "380"] or figures != ["471"] or re.search(r"\\tag\{", SECTION):
        sys.exit(f"the section's numbered items are tables {tables} and figures {figures}: nothing written")
    if len(re.findall(r"(?m)^## References\s*$", flat)) != 1:
        sys.exit("'## References' is not there exactly once: nothing written")
    if re.search(r"(?m)^- \[AD\d+\]", flat):
        sys.exit("an [AD] reference exists already: nothing written")
    if not re.match(r"- \[AD1\] ", REFS):
        sys.exit("references159.md does not start with [AD1]: nothing written")

    # the references: before the first entry of a family that sorts after AD, inside the References list
    ref_at = text.find("## References")
    nxt = re.compile(r"^## ", re.M).search(text, ref_at + 3)
    end = nxt.start() if nxt else len(text)
    at = None
    for m in re.compile(r"^- \[([A-Z]+)\d+\]", re.M).finditer(text, ref_at, end):
        if m.group(1) > "AD":
            at = m.start()
            break
    if at is None:
        sys.exit("no family after AD in the References list: nothing written")
    block = REFS.replace("\n", nl) + nl
    text = text[:at] + block + text[at:]

    # the section: at the end, after one empty line
    body = text.rstrip("\r\n")
    text = body + nl + nl + SECTION.replace("\n", nl) + nl
    PLAN.write_bytes(text.encode("utf-8"))
    n_lines = SECTION.count("\n") + 1
    n_refs = len(re.findall(r"(?m)^- \[AD\d+\]", REFS))
    print(f"Section 159 appended ({n_lines} lines) and {n_refs} references inserted before the family after AD")


if __name__ == "__main__":
    main()
