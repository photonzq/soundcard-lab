"""Checks plan Section 159's text before it is inserted: no reference left open ("[AD?]"), every [ADn] cited in
section159.md listed in references159.md and every listed one cited, the references numbered 1..N without a gap,
every row of Tables 379 and 380 with the header's number of cells, and the numbered items exactly Tables 379-380 and
Figure 471 with the image's alt text equal to its caption's number. Prints each check's value and reference. Run from
this folder. No arguments.
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
sec = (HERE / "section159.md").read_text(encoding="utf-8")
refs = (HERE / "references159.md").read_text(encoding="utf-8")

open_refs = sec.count("[AD?")
cited = set()
for group in re.findall(r"\[(AD\d+(?:, AD\d+)*)\]", sec):
    cited.update(int(x[2:]) for x in group.split(", "))
listed = [int(n) for n in re.findall(r"(?m)^- \[AD(\d+)\] ", refs)]
print(f"open references [AD?]: {open_refs} (reference 0)")
print(f"references listed: {len(listed)}, numbered 1..N without a gap: {listed == list(range(1, len(listed) + 1))}")
print(f"cited but not listed: {sorted(cited - set(listed))} (reference [])")
print(f"listed but not cited: {sorted(set(listed) - cited)} (reference [])")

for caption, cells in (("*Table 379.", 4), ("*Table 380.", 3)):
    start = sec.index(caption)
    rows = []
    for line in sec[start:].splitlines()[1:]:
        if line.startswith("|"):
            rows.append(line)
        elif rows:
            break
    widths = [len(r.strip().strip("|").split("|")) for r in rows]
    bad = [i for i, w in enumerate(widths) if w != cells]
    print(f"{caption[1:-1]}: {len(rows)} rows incl. header and rule, rows with a cell count other than {cells}: {bad} "
          "(reference [])")

tables = re.findall(r"(?m)^\*Table (\d+)\.", sec)
figures = re.findall(r"(?m)^\*Figure (\d+)\.", sec)
alts = re.findall(r"(?m)^!\[Figure (\d+)\]\(", sec)
print(f"table captions {tables} (reference ['379', '380']); figure captions {figures} (reference ['471']); "
      f"image alt texts {alts} (reference ['471'])")
